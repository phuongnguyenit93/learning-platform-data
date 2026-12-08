# Designing Input Data by Action

In a task management application, users can create a task, change its title, assign an owner, mark it complete, or search a list. These actions all act on the same **Task** concept, yet each action requires different input data.

If the application uses a single `Task` object to receive every request, clients can send extra fields outside the update permissions of the current action. A request meant only to rename a title could accidentally overwrite the status, creator, or assignee. An assignment form might end up having to send both description and due date even though the user did not edit them.

In MVC, the Controller is the boundary that receives data from the UI or API clients. Therefore, each action should have an **input data contract** describing exactly what the client is allowed to send, which data is required, which is optional, and how the application will validate it. Designing contracts per action reduces coupling to the storage structure, limits the update surface area, and clarifies responsibilities across View, Controller, Service, and Model.

## 1. What Is an Input Data Contract?

An input data contract is an agreement between the client and the application regarding the data sent to perform an operation. For an MVC web application, this contract is typically expressed through:

- HTTP method and URL of the action.
- Data source: path variable, query parameter, form field, JSON body, or multipart upload.
- Field names, data types, formats, and value constraints.
- Required fields, optional fields, and the meaning when a field is omitted or has a `null` value.
- Data validation rules and permissions to perform the action.
- How the application responds when data is valid or invalid.

For example, the create-task action may take title, description, and due date. The complete-task action may need no body at all: the task ID is in the URL, while the actor's identity is obtained from the authenticated session. The assign action needs the assignee's ID, but does not need to accept the requester's `ownerId`.

An input contract is not a mirror of a database table. It is designed around the purpose of the operation and the actual needs of the client.

## 2. Why Design Data per Action?

A single resource can have many actions with different permissions and rules. Splitting contracts by action brings several concrete benefits.

**Accept only necessary data.** The rename-title action accepts only the title. Clients cannot accidentally re-submit unrelated fields.

**Restrict modifiable fields.** The Controller does not bind the entire request into an entity, reducing the risk of mass assignment—where a client adds fields like `status`, `createdBy`, or `isAdmin` to alter data unexpectedly.

**Express rules clearly.** Creation may require a title; assignment requires a valid assignee; completion requires the task to be in a state that permits transition.

**Evolve independently.** Adding a field to the create operation does not force changes to update or search contracts.

**Test easily.** Each action can independently test required fields, invalid data, permissions, and outcomes.

For instance, a single class accepting all task fields might result in an API like this:

```json
{
  "title": "Prepare report",
  "description": "Compile monthly metrics",
  "status": "COMPLETED",
  "ownerId": 7,
  "createdBy": 1,
  "assigneeId": 9
}
```

Meanwhile, a request to complete a task only needs the resource identifier:

```http
POST /api/tasks/42/complete
```

If the action needs an additional note, the body only needs to contain that field. The client does not have to re-send the entire task state.

## 3. Distinguishing Input Data from Models and Storage Entities

The three types of objects usually have different structures:

| Object | Purpose | Example Fields |
|---|---|---|
| Request DTO / Form object | Receive data the client is allowed to send for an action | `title`, `description`, `dueDate` |
| Domain Model | Represent business state and rules | `TaskId`, `TaskStatus`, `complete()` behavior |
| Persistence entity | Map data to storage structure | `id`, `version`, `created_at`, `deleted_at` |

A Request DTO should not contain every field of an entity. Fields like server-generated IDs, creation timestamps, storage versions, creator, or admin flags are typically controlled by the application. If an action genuinely lets the client choose an assignee, the DTO can accept `assigneeId`; the Service must still verify that the user exists and the caller has permission to assign.

In Spring MVC, `org.springframework.ui.Model` is an attribute container passing data to the View. It is neither a request DTO nor a Domain Model. These objects have similar names but distinct responsibilities.

```mermaid
flowchart LR
    V[View / API client] -->|Form or JSON| D[Request DTO]
    D --> C[Controller]
    C -->|Structurally validated command| S[Application Service]
    S --> M[Domain Model]
    M <--> R[Repository]
    R <--> DB[(Database)]
    S --> O[ViewModel / Response DTO]
    O --> C
    C --> V
```

The flow above shows input data crossing the HTTP boundary and being converted into a business request. The Model and Repository decide how state is represented, modified, and persisted. The response DTO or ViewModel is constructed separately for display needs.

## 4. Start with the Resource's Action List

Before creating DTOs, list the actions clients are permitted to execute and the data actually required for each action.

Example for the Task resource:

| Action | Request | Primary Input Data | Server-Controlled Fields |
|---|---|---|---|
| Create task | `POST /tasks` | Title, description, due date | ID, creator, creation time, initial status |
| Edit content | `PUT /tasks/{id}` or `PATCH /tasks/{id}` | Content fields allowed to edit | ID, creator, version, status if outside this action |
| Assign | `POST /tasks/{id}/assign` | Assignee ID | Actor, assignment time, assignment permission |
| Complete | `POST /tasks/{id}/complete` | Possibly no body or only completion note | Completer, completion time, new status |
| Cancel | `POST /tasks/{id}/cancel` | Cancellation reason if required by business | Canceller, cancellation time, new status |
| Search | `GET /tasks` | Keyword, filters, page, page size | Data viewing permissions and query limits |

This table is the starting point for identifying request DTOs. Not every URL needs its own DTO class if contracts are genuinely identical, yet one class should not be shared just because actions affect the same entity.

## 5. Designing DTOs for Specific Actions

### Creation

Creating a task requires the fields the user is permitted to decide at creation time. Example:

```java
public record CreateTaskRequest(
        @NotBlank(message = "Title must not be blank.")
        @Size(max = 200, message = "Title must be at most 200 characters.")
        String title,

        @Size(max = 1000, message = "Description must be at most 1000 characters.")
        String description,

        @FutureOrPresent(message = "Due date cannot be in the past.")
        LocalDate dueDate) {
}
```

The DTO does not accept `id`, `createdBy`, `createdAt`, or `status`. The Service retrieves the creator from the authentication context, generates the ID, and sets the initial status according to application rules.

### Content Editing

If `PUT` is used with semantics of replacing the entire editable representation, the request should specify all fields belonging to that content:

```java
public record ReplaceTaskContentRequest(
        @NotBlank @Size(max = 200) String title,
        @Size(max = 1000) String description,
        LocalDate dueDate) {
}
```

The Controller takes `id` from the URL and passes the required data to the Service:

```java
@PutMapping("/{id}/content")
public ResponseEntity<TaskResponse> replaceContent(
        @PathVariable long id,
        @Valid @RequestBody ReplaceTaskContentRequest request,
        @AuthenticationPrincipal AppUserPrincipal actor) {

    ReplaceTaskContentCommand command = new ReplaceTaskContentCommand(
            new TaskId(id), request.title(), request.description(),
            request.dueDate(), new UserId(actor.userId()));
    TaskResponse result = taskService.replaceContent(command);
    return ResponseEntity.ok(result);
}
```

`ReplaceTaskContentCommand` is the use case's input type, which can be defined separately in the application layer. This conversion keeps the Service independent of HTTP annotations or JSON structure.

If only partial modification is desired, use `PATCH` or a specific action endpoint. The contract must clearly state which fields may be absent and the meaning of `null`.

### Assignment

Assignment needs to know who is assigned. The actor performing the operation is taken from the authenticated identity:

```java
public record AssignTaskRequest(
        @NotNull @Positive Long assigneeId) {
}
```

```java
@PostMapping("/{id}/assign")
public ResponseEntity<TaskResponse> assign(
        @PathVariable long id,
        @Valid @RequestBody AssignTaskRequest request,
        @AuthenticationPrincipal AppUserPrincipal actor) {

    TaskResponse result = taskService.assign(
            id, request.assigneeId(), actor.userId());
    return ResponseEntity.ok(result);
}
```

`assigneeId` is user-selected data and can be accepted from the client. `actor.userId()` is the actor's identity and must come from the authentication context, without trusting an `actorId` field in JSON. The Service must verify that the assignee exists, belongs to an allowed scope, and the caller has permission to assign.

### Completion

If no additional data is needed, the complete endpoint does not need a request DTO:

```java
@PostMapping("/{id}/complete")
public ResponseEntity<Void> complete(
        @PathVariable long id,
        @AuthenticationPrincipal AppUserPrincipal actor) {

    taskService.complete(id, actor.userId());
    return ResponseEntity.noContent().build();
}
```

If business rules require a note upon completion, add only that field:

```java
public record CompleteTaskRequest(
        @Size(max = 500) String note) {
}
```

There is no need to send `status: "COMPLETED"` to request completion. The action itself and the rules inside the Model determine the new status.

### Searching and Filtering

List-reading criteria usually reside in query parameters:

```http
GET /api/tasks?status=IN_PROGRESS&assigneeId=9&page=0&size=20
```

They can be grouped into a query object:

```java
public record TaskSearchCriteria(
        String keyword,
        TaskStatus status,
        Long assigneeId,
        @Min(0) int page,
        @Min(1) @Max(100) int size) {
}
```

If received directly via `@RequestParam`, defaults can be declared right at the Controller boundary:

```java
@GetMapping
public Page<TaskResponse> search(
        @RequestParam(required = false) String keyword,
        @RequestParam(required = false) TaskStatus status,
        @RequestParam(required = false) Long assigneeId,
        @RequestParam(defaultValue = "0") @Min(0) int page,
        @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {

    return taskQueryService.search(
            new TaskSearchCriteria(keyword, status, assigneeId, page, size));
}
```

For `GET` requests, do not rely on a body to pass filters. Define defaults for `page` and `size`, cap the maximum size, and verify whether the user is permitted to view the requested dataset. If using a query object, configure the binder or constructor to apply the same defaults.

## 6. Choosing the Right Data Source for Each Field

Not every value needed for an action belongs in the JSON body. Data placement is part of the contract.

| Source | Used For | Example |
|---|---|---|
| Path variable | Resource identifier or action on a resource | `/tasks/42/complete` |
| Query parameter | Filters, sorting, pagination, or read options | `?status=OPEN&page=0` |
| Form field | Input entered from an HTML form | `title`, `description` |
| JSON body | Structured data for an API or complex operation | `{"assigneeId":9}` |
| Header | Request metadata or protocol control | `If-Match`, `Idempotency-Key`, `Accept` |
| Authentication context | Verified identity and permissions | Logged-in user ID |
| Multipart part | File and accompanying metadata | Attachment file and description |

Resource identifiers are typically placed in the URL so the request has an explicit target. User-entered change data goes into the body or form. Protocol metadata goes into headers. Sender identity comes from the authentication mechanism. Do not let clients decide security values just because they are easy to send in JSON.

## 7. Distinguishing Required, Optional, Omitted, and Null Fields

A good contract clearly defines the meaning of each input state.

| Field State | Meaning to Specify |
|---|---|
| Required | Request missing the field is rejected |
| Optional on create | Missing field uses a default value or remains empty per business rules |
| Omitted on partial update | Keeps the current value unchanged |
| Present with `null` | May mean clearing the value, setting to empty, or being rejected |
| Empty string | May be treated as an empty value or invalid; do not automatically equate with omitted |

Example with `PATCH /tasks/42/content`:

```json
{
  "description": null
}
```

If the contract follows JSON Merge Patch (RFC 7396), an omitted field means keep as-is, while `null` means remove the corresponding value. If the API uses a custom PATCH DTO, it must define and document these same semantics. A standard Java DTO with nullable fields may fail to distinguish an omitted field from a field explicitly sent as `null` after deserialization.

When all three states must be distinguished, you can use one of these approaches:

- Use JSON Merge Patch and implement the format's rules properly.
- Use a wrapper that explicitly represents `absent`, `null`, and `value`.
- Split actions into specific endpoints, such as `PATCH /tasks/{id}/description` to set or clear the description under a simpler contract.

Do not guess the meaning of `null` from how the framework binds data. The contract must explicitly state what the client sends and how the server interprets it.

## 8. Multi-Layer Validation

Data checking is not just putting annotations on a DTO. Each layer serves a different purpose.

### Syntax and Type Checking

At the HTTP boundary, the framework checks whether data can be converted. For example, `id=abc` cannot be converted to `long`, or malformed JSON cannot be deserialized into a DTO.

### Structural and Field Validation

Bean Validation checks standalone conditions such as requiredness, length, format, and numeric bounds:

```java
public record CreateTaskRequest(
        @NotBlank @Size(max = 200) String title,
        @Email String notificationEmail,
        @Min(1) @Max(100) int priority) {
}
```

Class-level validation can be used for conditions involving multiple fields, such as end date being after start date. For HTML forms, `BindingResult` helps the Controller return the form with per-field errors. For APIs, validation errors can be converted into a structured error response.

### Business Validation

A value can have the right type and format yet still be invalid under business rules. Examples:

- The assignee does not belong to the project.
- The task is already cancelled and cannot be completed.
- The user is not allowed to modify another team's task.
- The due date violates project policy.

These rules must be checked in the corresponding Service, Model, or policy. Do not place them only in the View or DTO annotations, because the same business logic can be invoked from multiple client types.

### Storage Constraints

Unique constraints, foreign keys, not-null constraints, and transactions at the database serve as the final layer protecting data integrity. They do not replace UI or business validation; they protect data even under concurrent requests or other write paths entering the system.

```mermaid
flowchart TD
    A[HTTP input] --> B[Parse and convert]
    B --> C[Validate DTO / Form]
    C --> D[Authenticate and authorize]
    D --> E[Check business rules]
    E --> F[Transaction and storage constraints]
    F --> G[Response]
```

Steps can interleave depending on the application. For example, checking resource access permissions often requires loading data first before deciding; the diagram shows the necessary validation layers rather than imposing a single technical order.

## 9. Mapping DTOs to Commands and Models

Request DTOs belong to the communication boundary. The Service should receive an explicit business request rather than depending directly on Servlet requests or JSON structures.

Example command:

```java
public record CreateTaskCommand(
        String title,
        String description,
        LocalDate dueDate,
        UserId actorId) {
}
```

Controller converts DTO to command:

```java
@PostMapping
public ResponseEntity<TaskResponse> create(
        @Valid @RequestBody CreateTaskRequest request,
        @AuthenticationPrincipal AppUserPrincipal actor) {

    CreateTaskCommand command = new CreateTaskCommand(
            request.title().trim(),
            request.description(),
            request.dueDate(),
            new UserId(actor.userId()));

    TaskResponse response = taskService.create(command);
    URI location = URI.create("/api/tasks/" + response.id());
    return ResponseEntity.created(location).body(response);
}
```

In this example, the Controller performs a simple conversion and adds the authenticated identity. In larger systems, a mapper or application facade can handle conversion. String normalization should follow agreed domain rules; do not arbitrarily trim or alter data if whitespace is meaningful.

Service orchestrates business logic:

```java
@Transactional
public TaskResponse create(CreateTaskCommand command) {
    User creator = userRepository.getRequired(command.actorId());
    Task task = Task.create(
            command.title(),
            command.description(),
            command.dueDate(),
            creator.id());

    taskRepository.save(task);
    return taskMapper.toResponse(task);
}
```

The Model establishes initial state and protects invariants. The Repository persists the Model. The Response DTO is built according to the return contract and does not need to match the request DTO.

## 10. Data Contracts for HTML Forms and APIs

An action may be invoked from an HTML form or a JSON API. Both interfaces can share business logic, but they do not have to share the exact same input class.

### Form Object for HTML

With page-rendering Spring MVC, `@ModelAttribute` binds form fields to a form object:

```java
public class CreateTaskForm {
    @NotBlank
    @Size(max = 200)
    private String title;

    @Size(max = 1000)
    private String description;

    private LocalDate dueDate;

    // Getters and setters.
}
```

```java
@PostMapping("/tasks")
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppUserPrincipal currentUser,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "tasks/form";
    }

    TaskResponse created = taskService.create(new CreateTaskCommand(
            form.getTitle(), form.getDescription(), form.getDueDate(),
            new UserId(currentUser.userId())));
    redirectAttributes.addFlashAttribute("notice", "Task created.");
    return "redirect:/tasks/" + created.id();
}
```

When validation fails, re-rendering the form preserves user-entered data and displays field-level errors. On success, Post/Redirect/Get causes the browser to send a fresh `GET` request to view the result. The CSRF token is handled by the application's security mechanism, not as a business field on `CreateTaskForm`.

### Request DTO for JSON API

For APIs, `@RequestBody` reads JSON and a message converter transforms it into a DTO:

```java
@PostMapping(value = "/api/tasks", consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<TaskResponse> create(
        @Valid @RequestBody CreateTaskRequest request,
        @AuthenticationPrincipal AppUserPrincipal actor) {

    TaskResponse response = taskService.create(new CreateTaskCommand(
            request.title(), request.description(), request.dueDate(),
            new UserId(actor.userId())));
    return ResponseEntity
            .created(URI.create("/api/tasks/" + response.id()))
            .body(response);
}
```

Form objects and JSON DTOs can be identical if contracts match, or different because HTML needs to maintain form state, input formatting, or UI fields. What matters is that both translate into a use case with clear rules.

## 11. Error Contracts Are Also Part of the Data

Clients need to know which field failed and why a request was rejected. Do not simply return a generic error string or stack trace.

An API error response might look like:

```json
{
  "type": "https://example.invalid/problems/validation",
  "title": "Invalid data",
  "status": 400,
  "detail": "Some fields need review.",
  "errors": [
    {
      "field": "title",
      "code": "NotBlank",
      "message": "Title must not be blank."
    }
  ]
}
```

This is an illustrative structure; the actual schema must be agreed upon with clients. With Spring Framework's `ProblemDetail` support, extension properties like `errors` can be added to represent field errors. With other versions or contracts, a dedicated error DTO can be used.

Common error categories:

| Error Type | Example | Typical Response |
|---|---|---|
| Malformed syntax or unconvertible request | Malformed JSON, non-numeric ID | `400 Bad Request` |
| Field validation failure | Missing title, length exceeded | `400` or `422` per API contract |
| Unauthenticated | Expired login session | `401 Unauthorized` or login redirect for HTML apps |
| Insufficient permission | Not permitted to assign another team's task | `403 Forbidden` or `404` per resource disclosure policy |
| Resource not found | ID does not exist | `404 Not Found` |
| State conflict | Completing a cancelled task | `409 Conflict` |
| Unexpected error | Database unavailable | `500 Internal Server Error` with reference ID |

User-facing messages should be understandable and never disclose internal data. Logs may record necessary technical details, but must avoid recording tokens, passwords, or unnecessary personal data.

## 12. Protecting Contracts from Mass Assignment and Forged Data

Mass assignment occurs when an application automatically binds client data into an object with more properties than the client is permitted to modify. If a Controller directly accepts an entity, requests may include fields outside the form.

Dangerous example:

```java
@PostMapping("/tasks/{id}")
public String update(@PathVariable long id, @ModelAttribute TaskEntity entity) {
    taskRepository.save(entity);
    return "redirect:/tasks/" + id;
}
```

This snippet has multiple issues: the entity may contain sensitive fields; input data is not restricted per action; the URL ID and entity ID may be inconsistent; business rules can be bypassed.

Safer design:

- Accept a form object or request DTO containing only modifiable fields.
- Take the resource identifier from the path and verify the resource exists.
- Take the actor from the authentication context, never trusting an `actorId` sent by the client.
- Check permissions on the resource on the server.
- Call business behaviors rather than arbitrarily assigning status fields.
- Do not return sensitive data in response DTOs.

For example, to complete a task, the client calls the `complete` endpoint; the Model checks the current state and performs a valid transition. Clients cannot force the status to `COMPLETED` merely by sending a value in JSON.

## 13. Controlling Concurrent Updates and Duplicate Submissions

Input data design must account for multiple requests affecting the same resource.

### Optimistic Locking

If two users edit a task concurrently, the second request might be based on stale data. A version can be used in the entity and update contract:

```json
{
  "title": "Prepare new report",
  "version": 5
}
```

The server accepts the update only if the current version is still `5`. If the data has changed, the server returns a conflict and the client reloads or prompts the user to resolve it. In HTTP, `ETag` and `If-Match` can express version conditions at the protocol layer. Whichever mechanism is chosen, the version semantics must be explicit and checked on the server.

### Idempotency for Operations at Risk of Duplication

A `POST` request may be re-sent due to multiple clicks by a user, client retries, or network drops losing a response after the server already processed it. For actions whose side effects should not repeat, an `Idempotency-Key` or unique request ID can be supported. The server stores the result tied to the key within an appropriate scope and returns the previous result upon receiving the same operation again.

Not every form needs an idempotency key. Apply it to actions where executing twice causes wrong or costly effects, while still protecting rules in the Service and database.

## 14. Compatibility and Contract Evolution

Data contracts change as business needs evolve. Changes must be evaluated for their impact on existing clients.

| Change | Typical Impact | Handling Strategy |
|---|---|---|
| Add optional field | Usually compatible if old clients can ignore it | Provide default value and document meaning |
| Add required field | Can break old clients | Transition period, new version, or default rule |
| Rename or remove field | Usually breaks current clients | Support old field during transition or version contract |
| Change data type | May cause client deserialization failures | Use new field or new version |
| Change meaning of `null` | Prone to data update bugs | Document and test semantics clearly |
| Add enum value | Old clients may not recognize it | Design clients to tolerate unknown values or version |

Useful principles:

- Prefer adding optional fields with clear meanings.
- Do not silently change the meaning of published fields.
- Standardize date-time formats, time zones, decimals, and enums.
- Provide request/response examples and error descriptions for each action.
- Use API versioning when breaking changes cannot be rolled out in phases.
- Test contracts between client and server before releasing major changes.

## 15. Testing Input Data Contracts

Tests should cover both valid cases and the ways clients might send unexpected data.

### Testing DTOs and Validation

Verify required fields, lengths, formats, numeric limits, cross-field conditions, and null/omitted cases.

### Testing Controllers

With Spring MVC, `MockMvc` can verify that requests bind properly and error responses are structured:

```java
@WebMvcTest(TaskApiController.class)
class TaskApiControllerTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void rejectsBlankTitle() throws Exception {
        mockMvc.perform(post("/api/tasks")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"title":" ","description":"Description"}
                    """))
            .andExpect(status().isBadRequest());
    }
}
```

This example illustrates testing validation at the MVC boundary. Real tests need to mock dependencies used by the Controller and assert the specific error schema per the application's contract.

### Testing Services and Models

Verify business rules, permissions, current state, transactions, and behavior on duplicate requests or concurrent updates. Do not rely solely on DTO tests to conclude that business rules are protected.

### Compatibility Testing

Save valid request, response, and error examples as contract fixtures. When modifying a DTO, run tests to detect whether older clients could be affected. In multi-service systems, consumer-driven contract testing can verify that both provider and consumer comply with the agreement.

## 16. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using one huge DTO for all actions | Unrelated fields get submitted and updated unintentionally | Split DTOs per action or group truly identical contracts |
| Accepting ORM entities directly | Mass assignment and coupling to storage structure | Use request DTOs or form objects |
| Client sends `actorId` or `createdBy` | Identity or creator can be forged | Retrieve identity from authentication context |
| Client sends arbitrary new status | State transition rules bypassed | Create action endpoints and invoke Model behavior |
| Undefined `null` and omitted fields | Partial updates yield unpredictable results | Define clear semantics or use standard patch formats |
| Validating only in the browser | Direct requests can bypass checks | Validate on server and check business rules |
| Sharing the same DTO for request and response | Internal fields exposed, hard to evolve independently | Separate request DTO and response DTO |
| Ignoring versions or duplicate requests | Lost updates or operations executed multiple times | Use optimistic locking and idempotency when needed |
| Changing contracts without checking old clients | Existing clients break | Run contract tests and deploy compatible changes |

## 17. Process for Designing an Input Contract for an Action

When adding an MVC feature, you can follow this sequence:

1. Identify the action and the resource it affects.
2. List the information the client genuinely needs to supply to perform the action.
3. Determine which data comes from URL, query, body, header, and authentication context.
4. Categorize required, optional, read-only, server-controlled, and omittable fields.
5. Define data types, formats, limits, and the meaning of `null`.
6. Create a Request DTO or Form object containing only permitted input fields.
7. Validate structure at the Controller boundary; check permissions and business rules in their respective layers.
8. Convert data into a command/query for the Service to process without HTTP dependencies.
9. Choose a dedicated response DTO or ViewModel for the client.
10. Test valid data, missing fields, wrong types, forged fields, conflicts, and compatibility.

Designing input data by action makes the contract accurately reflect what the user is requesting. Each request carries only the necessary data; the Controller guards the HTTP boundary; the Service orchestrates the use case; the Model protects rules and state. When request DTOs, commands, and response DTOs are clearly delineated, the MVC application is safer, easier to test, and able to evolve without forcing all UIs to depend on internal data structures.
