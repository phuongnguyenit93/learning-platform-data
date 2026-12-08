# Query Operations and State-Changing Operations

In an MVC web application, the Model is responsible for providing data and enforcing business rules. Interactions with the Model typically fall into one of two groups: **queries** to read information and **state-changing operations** to move the application into a new state.

Distinguishing these two groups makes request flows easier to understand, helps pinpoint where to place transactions, error handling, and data protection, and helps developers spot a common design flaw: a request that appears read-only yet silently mutates data, or a Controller that directly edits state while bypassing the Model's rules.

## 1. Two Types of Operations in the Model

### 1.1. Query: Reading and Returning Information

A query asks the application to provide information at a point in time. Examples:

- Fetching details of an order.
- Finding a user's pending tasks.
- Counting unread notifications.
- Calculating the shopping cart total for display.
- Searching products by keyword and filters.

A query may read from multiple tables, join data, or compute derived results. What matters is that it does not alter business state observable by other requests. The result can be a domain object, a projection, or a DTO tailored for the View.

For example, a task list query might return only the ID, title, and status of each task. The View only needs these fields for display; it does not need the entire persistence object along with all internal associations.

### 1.2. State-Changing Operation: Asking the Application to Perform an Action

A state-changing operation is commonly called a command. It asks the application to perform an action that changes business state. Examples:

- Creating an order.
- Transitioning a task's status from in progress to completed.
- Updating a shipping address.
- Cancelling a reservation.
- Recording a payment.

A command must obey business rules. Not every data update request is valid: a shipped order may not be cancellable; a closed task may not be reopened to in progress; a user may only modify resources they have permission to act upon.

A command typically receives input describing intent, checks conditions, performs changes inside a transaction, and returns an execution outcome. That outcome may be an identifier, a new status, or a data version. Reading full details after the change can be handled by a separate query.

### 1.3. Comparing the Two Operation Types

| Criterion | Query | State-Changing Operation (Command) |
|---|---|---|
| Purpose | Provide information | Perform an action |
| Business effect | Does not change business state | Changes state if valid |
| Input | Search criteria, filters, identifier, pagination | Intent to change and required data |
| Output | Data for reading or presentation | Execution result, identifier, or status |
| Rules to check | Scope of data permitted to view, query criteria | Permissions, transition validity, business invariants |
| Transaction | Usually read-only transaction when consistency is needed | Usually write transaction for atomic changes |
| Example | View task details | Mark task as completed |

Both types require access control checks. Permission to view an order and permission to cancel an order are two distinct permissions. Never assume read-only data does not require authorization checks.

## 2. Query Flow and State-Changing Flow in MVC

The Controller receives the request, translates input into the appropriate operation in the Model, and decides how to build the response. The Model executes the query or handles the command according to its contract.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Controller"]
    B --> C{"Operation type?"}
    C -->|"Read"| D["Query in Model"]
    D --> E["Repository / data source"]
    E --> D
    D --> F["DTO or result data"]
    C -->|"Change"| G["Command in Model"]
    G --> H["Check permissions and business rules"]
    H --> I["Write transaction"]
    I --> J["Repository / data source"]
    J --> K["Command result"]
    F --> L["Controller builds response"]
    K --> L
    L --> M["View or HTTP response"]
~~~

Both flows pass through the Controller and use the Model, yet their processing differs:

- For a query, the Controller supplies read criteria. The Model retrieves data and returns results for the View to present.
- For a command, the Controller forwards the intent to change. The Model checks rules, performs the change, and returns the outcome. The Controller converts the outcome into an appropriate response.

Do not let the View call repositories directly or mutate domain objects itself. The View only needs data to display and to submit user requests. The Controller is the request entry point; the Model is where application rules are protected.

## 3. Organizing Operations in the Model

### 3.1. Placing Operations Where Ownership Lies

In a small application, queries and state-changing operations can reside in the same application service. As features grow, query services and command services can be separated to clarify intent and transaction policies.

For example:

- `TaskQueryService` provides task lists and task details.
- `TaskCommandService` handles creating, updating, and transitioning task statuses.
- `TaskRepository` provides object retrieval and persistence.
- `Task` protects the state transition rules of an individual task.

Separating the two services helps readers see which operations are read-only and which can mutate data. This is a code organization choice, not a mandate to create two separate modules, two databases, or two deployable services.

### 3.2. Returning Data Suited to the View's Needs

Do not return an entire persistence object for every screen. A list page may only need ID, title, status, and updated date. A detail page may additionally need description and assignee.

Dedicated DTOs or projections can be defined for query results:

~~~java
public record TaskSummary(
    long id,
    String title,
    String status
) {}

public record TaskDetails(
    long id,
    String title,
    String description,
    String status,
    String assigneeName
) {}
~~~

Such query results establish a clear contract. The View does not need to know table schemas or internal relationships. It also prevents accidentally returning sensitive fields such as internal codes, credentials, or data the user is not permitted to see.

A DTO for a View does not always match a domain object. Domain objects prioritize protecting state and rules; DTOs prioritize supplying data tailored to a specific read purpose.

### 3.3. Commands Express Intent to Change

Command input should express the action the user wants to perform, such as `ChangeTaskStatus` or `CancelOrder`. Naming like this is clearer than a generic `updateData` method.

~~~java
public record ChangeTaskStatusRequest(
    TaskStatus status
) {}

public record ChangeTaskStatusResult(
    long taskId,
    String currentStatus
) {}
~~~

A command should not include fields the user is not authorized to determine themselves, such as owner ID, server-computed totals, or admin privileges. Those values must be derived from authenticated identity and trusted business data on the server side.

### 3.4. State Transition Rules Belong in the Model

A command may be invoked from multiple places: a web page, an API, a background job, or another processing flow. If a rule lives only in the Controller of one screen, other flows can bypass that rule.

For example, a task can only transition to done when it is in progress. This rule should be enforced inside the domain object or business service:

~~~java
enum TaskStatus {
    OPEN,
    IN_PROGRESS,
    DONE,
    CANCELLED
}

final class Task {
    private final long id;
    private TaskStatus status;

    Task(long id, TaskStatus initialStatus) {
        if (initialStatus == null) {
            throw new IllegalArgumentException("Invalid initial status");
        }
        this.id = id;
        this.status = initialStatus;
    }

    long id() {
        return id;
    }

    TaskStatus status() {
        return status;
    }

    void changeStatus(TaskStatus target) {
        if (target == null) {
            throw new IllegalArgumentException("Invalid target status");
        }

        boolean allowed = switch (status) {
            case OPEN -> target == TaskStatus.IN_PROGRESS
                || target == TaskStatus.CANCELLED;
            case IN_PROGRESS -> target == TaskStatus.DONE
                || target == TaskStatus.CANCELLED;
            case DONE, CANCELLED -> false;
        };

        if (!allowed) {
            throw new IllegalStateException("Cannot transition to requested status");
        }

        status = target;
    }
}
~~~

This example illustrates only a few state transitions. In a real application, states and transitions can be represented by a rule table or a state machine if the workflow is complex. Regardless of the approach, rules must be verified in the Model before persisting the new state.

## 4. Mapping Queries and Commands to HTTP

In web applications, HTTP methods typically suggest the kind of operation a request performs:

| Method | Common Purpose | Characteristics |
|---|---|---|
| GET | Read a list or detail | Safe by HTTP semantics and idempotent |
| HEAD | Read resource metadata | Safe, returns no response body |
| POST | Create a resource or perform an action | Typically non-idempotent |
| PUT | Create or replace resource state at a URI | Idempotent by HTTP semantics |
| PATCH | Partially modify a resource | Idempotency depends on how the operation is defined |
| DELETE | Delete a resource | Idempotent by HTTP semantics |

`GET` should not be used to change state. For instance, a `/tasks/42/complete` path invoked via `GET` could be triggered unintentionally by browsers, proxies, or automated crawlers. A state-changing action should use an appropriate method such as `POST` or `PATCH`.

Idempotent means that executing the same request multiple times produces the same target state as executing it once. This is especially important when network failures leave the client uncertain whether the server processed the request. `PUT` is often suitable when the client sends the desired state of a resource. A command like "increment quantity by one" sent via `PATCH` may not be idempotent because each submission adds another unit.

For non-idempotent `POST` operations such as creating a payment or booking, the system may need an idempotency key to recognize repeated submissions of the same intent. The server stores the outcome under that key and returns the corresponding result when a valid duplicate request arrives. This mechanism must be designed alongside user scoping, key retention period, and transaction handling.

Although the HTTP method hints at request intent, the Controller must still call the right operation in the Model. Switching `POST` to `PATCH` does not automatically make business logic safe or valid.

## 5. Example: Viewing a Task and Changing Task Status

Consider a task management feature. Users can view details of a task and transition a task from in progress to completed.

### 5.1. Detail Query

The query service fetches only the data required for display. The query predicate simultaneously restricts resources the user is allowed to see.

~~~java
@Service
class TaskQueryService {
    private final TaskRepository repository;

    TaskQueryService(TaskRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    TaskDetails getDetails(long taskId, long actorId) {
        return repository.findDetailsVisibleTo(taskId, actorId)
            .orElseThrow(TaskNotFoundException::new);
    }
}
~~~

The method name `findDetailsVisibleTo` indicates that lookup is already scoped to visibility permissions. Returning 404 when a resource does not exist or is not visible to the user avoids disclosing the resource's existence. The response policy must stay consistent with the application's security requirements.

The `readOnly` attribute on the transaction signals read intent and can help the framework or persistence provider optimize execution. It does not replace designing read-only queries and is not a security mechanism preventing all mutations across every configuration.

### 5.2. State-Changing Operation

The command service checks permissions, loads the object, asks the Model to apply rules, and completes the change within a transaction:

~~~java
@Service
class TaskCommandService {
    private final TaskRepository repository;

    TaskCommandService(TaskRepository repository) {
        this.repository = repository;
    }

    @Transactional
    ChangeTaskStatusResult changeStatus(
        long taskId,
        long actorId,
        TaskStatus target
    ) {
        Task task = repository.findForUpdateByIdAndOwnerId(taskId, actorId)
            .orElseThrow(TaskNotFoundException::new);

        task.changeStatus(target);

        return new ChangeTaskStatusResult(
            task.id(),
            task.status().name()
        );
    }
}
~~~

Here, the repository looks up the task within the user's scope and locks or tracks the record according to the application's concurrency strategy. The domain object's `changeStatus` method decides whether the transition is valid. The write transaction ensures the change is saved as a unit of work: if an error occurs before commit, the change must roll back.

This snippet omits ORM mapping details, repository definitions, and exception handling. With JPA, an entity managed in a persistence context can be flushed when the transaction commits; calling `save` explicitly after every mutation is not always required. Exact persistence mechanics depend on the data access technology.

### 5.3. Controller Dispatching Both Operations

A REST-style Controller can map the query to `GET` and the status change to `PATCH`:

~~~java
@RestController
@RequestMapping("/tasks")
class TaskController {
    private final TaskQueryService queries;
    private final TaskCommandService commands;

    TaskController(
        TaskQueryService queries,
        TaskCommandService commands
    ) {
        this.queries = queries;
        this.commands = commands;
    }

    @GetMapping("/{id}")
    TaskDetails details(
        @PathVariable long id,
        @AuthenticationPrincipal AppUser actor
    ) {
        return queries.getDetails(id, actor.id());
    }

    @PatchMapping("/{id}/status")
    ChangeTaskStatusResult changeStatus(
        @PathVariable long id,
        @RequestBody ChangeTaskStatusRequest request,
        @AuthenticationPrincipal AppUser actor
    ) {
        return commands.changeStatus(
            id,
            actor.id(),
            request.status()
        );
    }
}
~~~

The Controller does not modify the `status` field itself. It retrieves the user identity from the authentication context, translates the request into a business call, and returns the result. If using HTML Views instead of JSON, the Controller can return a template name or redirect after the command succeeds. The Model still remains responsible for rules and state.

In this example, `ChangeTaskStatusRequest` must be defined and validated for input data. If the submitted status does not belong to the valid value set, the Controller or binding layer can return an input error. If the status is syntactically valid yet violates state transition rules, the Model rejects the operation.

## 6. Transactions, Consistency, and Concurrency Handling

### 6.1. Transactions Enclosing a Business Operation

A command often consists of multiple steps that must succeed or fail together. For example, confirming an order may require updating order status, recording order lines, and creating an internal payment record. If only part is saved, data state can become inconsistent.

Database transactions group related changes into an atomic unit. The transaction boundary is typically placed on the application service executing the use case, enclosing the necessary reads and data writes.

Do not open a transaction and hold it open while the user fills out a form or waits for confirmation. Transactions should be short, wrapping the server-side work that must execute consistently.

### 6.2. Queries Need a Consistent View of Data

A detail page may need to read information across multiple tables. If queries run at different points in time while data is changing, results may reflect different points in time. When the business requires a consistent snapshot of data, choose an appropriate transaction isolation level and query strategy.

For large lists, queries should limit fetched columns, paginate, and sort deterministically. Improperly loaded associations can introduce N+1 query issues or fetch far more data than the View needs. This is a read-path performance concern; measure and optimize based on actual queries.

### 6.3. Two Requests May Modify the Same Resource Simultaneously

Suppose two managers open the same task. The first marks it completed; the second cancels the task based on stale data. If both commands write without concurrency control, one update can overwrite the other.

Common approaches include:

- **Optimistic locking:** store a version number on the record. On update, write only if the version still matches; if another request updated it first, the current operation receives a conflict.
- **Pessimistic locking:** lock the record during the transaction when conflicting updates must be serialized.
- **Conditional updates:** update only while the current status still satisfies the condition, such as transitioning only from `IN_PROGRESS` to `DONE`.

With optimistic locking in JPA, a version field can be annotated with `@Version`. When a conflict is detected, the Controller can return HTTP `409 Conflict` and prompt the user to reload the data. Automatic retries are appropriate only when business rules allow and a clear conflict-handling strategy exists.

### 6.4. Side Effects Outside the Transaction

A command sometimes needs to send an email, emit a notification, or call a payment service. These side effects do not automatically participate in the database transaction. If an email is sent before the transaction commits and the transaction then rolls back, users may receive a notification for a change that was never persisted.

For important side effects, record an event or outbox row in the same transaction as the business change, then let a separate process dispatch notifications after commit. This reduces the risk of lost events or premature notifications. Do not hold a database transaction open while waiting on an external network service.

## 7. Input Validation, Access Control, and Errors

Both queries and commands require validation, though their validation purposes differ.

- **Input validation:** verifies data types, formats, required fields, and length limits. Can be performed in the Controller or request-binding layer.
- **Business rule checks:** verify whether the operation is valid given the current state. Must be enforced inside the Model or business service.
- **Access control checks:** verify which resources the user can view or modify. Must apply to both queries and commands.
- **Consistency checks:** verify data has not changed in a way that invalidates the current operation. May require transactions, locks, or version checks.

Never trust permission or status values sent by the browser. The server must identify the user from an authenticated session or token, load resources within permitted scope, and apply rules before saving.

Errors should be translated into appropriate responses:

| Scenario | Common Response |
|---|---|
| Malformed request or missing required field | `400 Bad Request` or `422 Unprocessable Content` per API convention |
| Resource not found or not visible within user's scope | `404 Not Found` |
| Authenticated but lacking permission to perform operation | `403 Forbidden`, if policy permits disclosing resource existence |
| State transition violates business rules | `409 Conflict` or business error mapped per API contract |
| Stale data version | `409 Conflict` |
| Unexpected error | `500 Internal Server Error` with an appropriate tracking ID |

Responses to users should explain what they can do next. Do not return stack traces, SQL queries, or internal configuration details in responses. Technical details should be logged in a controlled manner for diagnostics.

## 8. Distinguishing CQS and CQRS

The Command–Query Separation (CQS) principle encourages each method-level operation to focus on one purpose: either returning information or requesting a state change. Under a strict reading of CQS, a command does not simultaneously return query data; in application services, an execution outcome such as an identifier or new version can still be returned without mixing detailed reads into the command. For example, `getTaskDetails` reads data; `completeTask` performs a change. This distinction makes method contracts easier to understand and test.

Command Query Responsibility Segregation (CQRS) extends the separation of read and write responsibilities to the architectural level. In a CQRS system, the read model and write model can be designed separately, even using different storage structures to serve distinct requirements.

Not every MVC application needs CQRS. Many applications can share a single database and the same Model system, simply keeping query and command methods distinct. CQRS adds data synchronization, operational, and eventual consistency costs; adopt it only when read and write demands genuinely diverge significantly.

At a high level, they can be distinguished as:

| Approach | Scope of Separation | Consequence |
|---|---|---|
| CQS | Purpose of a method | Each method focuses on either reading or mutating |
| Separating query and command in the Model | Service groups or use cases | Clearer contracts, permissions, and transactions |
| CQRS | Architectural read and write models | Can have separate data models and deployment paths |

## 9. Testing Queries and Commands

The two operation types call for different test cases.

### 9.1. Testing Queries

- Returns accurate data when the resource exists and the user has permission to view it.
- Does not return data belonging to other users or organizations.
- Handles empty results properly.
- Filters, pagination, and sorting work accurately.
- Leaves business state unchanged after the query.

### 9.2. Testing Commands

- Applies changes when input data and current state are valid.
- Rejects disallowed state transitions.
- Rejects unauthorized users.
- Leaves no partial changes when a transaction fails.
- Handles two competing requests on the same resource properly.
- Dispatches or records side effects at the proper commit boundary.

Unit tests for the Model can verify state transition rules without running a web server. Integration tests verify that transactions and repositories behave properly. Controller tests verify HTTP methods, binding, access control, and error mapping. For critical flows, request-to-response tests verify the contract across components.

## 10. Key Takeaways

Queries supply information and do not alter business state. Commands express intent to perform an action and must obey the application's rules, access controls, and transaction policies.

In MVC, the Controller receives requests and dispatches operations; the Model executes queries or guards state changes; the View presents results. Queries should return just enough data for reading needs. Commands should express clear intent, validate conditions, and perform atomic updates when required.

Separating these two kinds of operations prevents read requests from accidentally mutating data, keeps business rules from scattering into the UI, and brings clarity to concurrency handling, error handling, and testing. CQS is a practical starting principle; CQRS is a broader architectural option needed only when read and write models have genuinely distinct requirements.
