# Restricting Fields Accepted from Users

In an MVC application, data from a browser or API client is untrusted, even when the UI displays only a specific set of fields. Users can modify HTML, call endpoints directly, or send extra properties that the form does not provide. Therefore, the Controller must explicitly define **which fields the endpoint is allowed to accept**, and then convert that data into an appropriately scoped command for the application service and Model to process.

Restricting input fields prevents *mass assignment* vulnerabilities (also called over-posting): a client submits extra sensitive attributes to attempt to alter data that the feature was not meant to allow, such as `ownerId`, `role`, `approved`, `balance`, or `status`. The fundamental principle is to accept only the fields needed for the specific action; system-managed values must be obtained from the authenticated context or determined by server-side business logic.

## Why Should You Not Bind the Entire Request to the Model?

Suppose a task-editing page displays only two fields: `title` and `description`. The entity in the application also has properties `ownerId`, `status`, `approved`, and `createdAt`. If the Controller binds the request directly into the entity, a client can send those extra fields even though they do not appear in the form.

Example of a valid UI-driven request:

```http
POST /tasks/42
Content-Type: application/x-www-form-urlencoded

title=Hoan+thanh+tai+lieu&description=Cap+nhat+noi+dung
```

However, a client can manually craft an expanded request:

```http
POST /tasks/42
Content-Type: application/x-www-form-urlencoded

title=Hoan+thanh+tai+lieu&description=Cap+nhat+noi+dung&ownerId=1&approved=true&status=COMPLETED
```

If the binding mechanism or property copying accepts every matching field, sensitive data can be overwritten. Hiding fields in HTML does not stop forged requests; `hidden` fields are also client-controlled and are not trustworthy evidence.

### How Does Mass Assignment Happen?

Mass assignment occurs when an application maps a client-controlled set of properties into an object that has more attributes than the endpoint intends to allow. Risks commonly stem from:

- binding requests directly into entities or persistence objects;
- exposing public setters for sensitive attributes;
- copying all properties via reflection or utilities such as `BeanUtils.copyProperties` without an allowlist;
- accepting an arbitrary `Map<String, Object>` or JSON and updating object properties by name;
- allowing nested property paths or collection indices without restriction;
- sharing a single DTO across multiple operations with different update permissions.

The consequences can include users changing ownership, approval status, roles, or financial data. This is an input-control and write-permission issue; it can lead to privilege escalation or unauthorized data modification.

## The Allowlist Principle: Explicitly Declare Accepted Fields

For each endpoint, define an allowlist containing the fields required for the action. Fields not on the list must never be used to update state.

For example, a task-editing feature may accept:

| Field | Accepted? | Trusted Source / Handling |
|---|---|---|
| `title` | Yes | Request; check length and content |
| `description` | Yes | Request; limit size and encode when displaying |
| `dueDate` | Yes, if supported by feature | Request; parse and check date rules |
| `ownerId` | No in standard edit form | Determined by business logic or a separate transfer use case |
| `status` | No in standard edit form | Changed via dedicated business actions like complete or cancel |
| `approved` | No | Approval workflow with separate permissions |
| `createdAt` | No | Managed by server and storage system |
| `role` | No | User administration with separate permission checks |

The allowlist must be defined per use case, not just per entity. The same object may have multiple actions: regular users can edit `title` and `description`, managers can assign tasks, and approvers can change approval status. Do not create one "update everything" DTO and use it across all endpoints.

## Use Dedicated Request DTOs or Form Objects

The easiest way to enforce control in MVC is to create an input DTO containing only the fields the endpoint is permitted to accept. A DTO is a communication contract at the web boundary; it is not a domain entity and should not contain all properties of the storage object.

Java example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateTaskRequest(
        @NotBlank @Size(max = 120) String title,
        @Size(max = 2000) String description) {
}
```

The Controller converts the DTO into a clearly scoped command:

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskController {
    private final UpdateTaskUseCase updateTask;

    public TaskController(UpdateTaskUseCase updateTask) {
        this.updateTask = updateTask;
    }

    @PutMapping("/{id}")
    public ResponseEntity<Void> update(
            @PathVariable long id,
            @Valid @RequestBody UpdateTaskRequest request,
            Principal principal) {

        updateTask.handle(new UpdateTaskCommand(
                new TaskId(id),
                request.title(),
                request.description(),
                principal.getName()));

        return ResponseEntity.noContent().build();
    }
}
```

`UpdateTaskRequest` has no `ownerId`, `status`, `approved`, or `createdAt`, so those properties cannot be mapped from JSON through this DTO. The Controller takes the identity from `Principal`; the use case verifies whether that user has permission to edit the task and applies domain rules before saving.

Separating `UpdateTaskRequest`, `UpdateTaskCommand`, and `Task` distinguishes three contracts: client-submitted data, the application request to execute, and domain state. In small applications, the DTO and command may have identical structures, yet keeping the boundary remains valuable if it protects write permissions or avoids framework coupling.

### Do Not Use Response DTOs as Request DTOs

Responses typically contain more fields than requests, such as `id`, `ownerName`, `statusLabel`, `createdAt`, or `canEdit`. If you reuse a response DTO for update operations, clients could resubmit display-only or server-managed fields.

Design both directions separately:

```java
public record TaskResponse(
        long id,
        String title,
        String description,
        String status,
        String ownerName,
        Instant createdAt) {
}

public record UpdateTaskRequest(
        @NotBlank @Size(max = 120) String title,
        @Size(max = 2000) String description) {
}
```

Responses provide data for display; requests contain only data the user is permitted to modify via that endpoint. Do not rely on UI-hiding annotations instead of separating DTOs.

## Restricting Binding in Spring MVC

When using `@ModelAttribute`, Spring MVC can bind request parameters to an object's properties. If a form object has multiple properties with setters, restrict which fields are permitted to bind. `WebDataBinder#setAllowedFields` supports declaring a binding allowlist.

```java
@Controller
@RequestMapping("/tasks")
public class TaskFormController {

    @InitBinder("form")
    void configureFormBinder(WebDataBinder binder) {
        binder.setAllowedFields("title", "description", "dueDate");
    }

    @PostMapping("/{id}/edit")
    public String update(
            @PathVariable long id,
            @Valid @ModelAttribute("form") UpdateTaskForm form,
            BindingResult errors,
            Principal principal) {

        if (errors.hasErrors()) {
            return "tasks/edit";
        }

        taskService.update(
                new TaskId(id), form.getTitle(), form.getDescription(),
                form.getDueDate(), principal.getName());
        return "redirect:/tasks/" + id;
    }
}
```

The name in `@InitBinder("form")` must match the model attribute name. Fields outside the allowlist are blocked from binding. This serves as an extra layer of protection for form objects; dedicated DTOs with only a few permitted fields remain the primary design choice.

If you need to detect when a client sent a blocked field, `BindingResult` provides `getSuppressedFields()`. The application can log the event or return an error per API policy. Never log sensitive field values. The presence of suppressed fields does not automatically prove an attack, as a client might send extra data due to an integration bug.

```java
String[] suppressed = errors.getSuppressedFields();
if (suppressed.length > 0) {
    // Record blocked field names per the application's logging policy.
}
```

For complex forms, also control nested paths and collections. Do not allow arbitrary binding such as `user.roles[0].name` or `task.owner.permissions` unless the endpoint has a specific use case for those modifications. The allowlist should specify the exact required paths and avoid broad wildcards.

## Restricting Fields When Receiving JSON

With `@RequestBody`, frameworks typically use Jackson or an equivalent message converter to decode JSON into a DTO. Having a DTO that contains only permitted properties is the primary safeguard:

```java
public record ChangeTaskTitleRequest(
        @NotBlank @Size(max = 120) String title) {
}
```

The title-change endpoint accepts only `title`:

```java
@PatchMapping("/{id}/title")
public ResponseEntity<Void> changeTitle(
        @PathVariable long id,
        @Valid @RequestBody ChangeTaskTitleRequest request,
        Principal principal) {

    taskService.changeTitle(
            new TaskId(id), request.title(), principal.getName());
    return ResponseEntity.noContent().build();
}
```

If a client sends extra `ownerId` or `approved`, those properties do not exist on the request DTO. Depending on JSON configuration, the library either ignores or errors on undeclared properties. Choose and test a consistent policy: failing on unknown properties catches clients sending invalid contracts; ignoring them can aid version compatibility but must not create the impression that the field was applied. Either way, unknown fields must never be copied into the entity.

Some Jackson annotations can adjust property read/write permissions, such as `@JsonProperty(access = READ_ONLY)`. They are useful for serialization contracts where appropriate, but you should not use an entity as a request object and rely on annotations to protect every endpoint. A separate input DTO is easier to review and less dependent on serializer configuration.

## Server-Managed Fields

Certain fields must be determined from trusted server-side sources rather than taken from the request:

| Field | Appropriate Source |
|---|---|
| `ownerId` or `createdBy` | Authenticated identity or authorized transfer rule |
| `createdAt`, `updatedAt` | Server clock and storage mechanism |
| `role`, `permissions` | Administrative workflow and authorization policy |
| `approvedBy`, `approvedAt` | Authenticated approver and server timestamp |
| `balance`, `totalPrice` | Server-side calculation rules and transactions |
| `status` | Specific business action, not an arbitrary form setter |

For example, when creating a task, the service receives the creator from the authenticated identity:

```java
public TaskId create(CreateTaskCommand command, UserId actorId) {
    User actor = userRepository.findById(actorId)
            .orElseThrow(UserNotFoundException::new);

    Task task = Task.create(taskIdGenerator.nextId(), command.title(), actor.id());
    taskRepository.save(task);
    return task.id();
}
```

The client does not send `createdBy` in `CreateTaskRequest`. The Controller or authentication layer extracts `actorId` from the verified principal and passes it into the use case. The Service still checks whether the actor has permission to create tasks in the corresponding scope.

## Allowlists Do Not Replace Authorization

Restricting fields only answers the question "which attributes does this endpoint accept?". It does not answer "is this user permitted to modify this resource?". A request containing only `title` could still try to edit someone else's task by changing `id` in the URL.

Therefore, separate checks are needed:

- **Endpoint permission:** is the user allowed to call this feature?
- **Object permission:** is the user allowed to view or edit the specific task with the ID in the URL?
- **Field permission:** is the user allowed to modify that specific field in this context?
- **State rules:** is the object in a state that permits the action?

For example, a regular user may edit `title` and `description`, a team lead may change `assigneeId` via a dedicated assignment use case, and only an authorized approver may invoke the approval endpoint. Do not put all fields into a single shared DTO and simply hide buttons in the View.

## PUT, PATCH, and the Meaning of Missing Fields

Field restrictions must be paired with an explicit update contract:

- **PUT:** typically represents replacing the entire resource representation per the endpoint contract. If a required field is missing, the server must handle it per the published replacement convention.
- **PATCH:** represents partial modification. Define clearly whether an omitted field means keep unchanged, and whether a `null` field means clear the value or is rejected.

With PATCH, do not use a DTO where every `null` field is treated as "unchanged" if clients need the ability to explicitly set a field to `null`. You need a representation carrying presence state (present/absent), an appropriate wrapper, or a well-defined patch format. Allow only property paths on the allowlist and reject operations targeting sensitive fields.

For example, the endpoint `PATCH /tasks/42/title` accepting only a `title` field has a simpler contract than a generic JSON patch endpoint covering every property of the entity. Narrow endpoints simplify permission checks, validation, and testing.

## Controlling Collections and Nested Objects

Nested requests can expand the write scope unexpectedly. Example:

```json
{
  "title": "Update documentation",
  "assignee": {
    "id": 7,
    "roles": ["ADMIN"]
  },
  "comments": [
    { "id": 91, "approved": true }
  ]
}
```

If the endpoint is only meant to rename the title, it should not accept this entire graph. If the feature genuinely needs to change the assignee, define a separate request accepting only `assigneeId`, verify assignment permission, and load the assignee from the system. If the feature adds a comment, use a separate endpoint and DTO; comment approval requires another use case.

For collections, limit element counts, validate each element, and specify allowed operations: add, remove, reorder, or full replacement. Never trust child IDs in a payload as proof that the child object belongs to the parent object. The Repository or service must verify that relationship before modifying data.

## Practices to Avoid

- **Binding entities directly:** enables requests to write to fields not meant for users.
- **Using overly broad DTOs:** DTOs containing every entity property blur the scope of write permissions.
- **Sharing request and response DTOs:** read-only response fields accidentally become update inputs.
- **Copying all properties:** `copyProperties` or reflection without an allowlist can overwrite sensitive fields.
- **Accepting arbitrary maps:** client-controlled keys can become property names for updates.
- **Relying on hidden inputs or disabled fields:** clients can edit or resubmit those values.
- **Relying on View annotations:** hiding fields is not server-side control.
- **Treating allowlists as authorization:** valid fields can still be sent by a user lacking permission on the resource.
- **Allowing arbitrary path patching:** JSON Patch or similar mechanisms must restrict operations and paths, especially for nested properties.

## Testing Allowlists and Preventing Mass Assignment

Tests must prove both that allowed fields work and that disallowed fields do not alter state. For task updates, you can use this matrix:

| Request | Expected Outcome |
|---|---|
| Send valid `title` and `description` | Both fields are updated |
| Also send `ownerId` | Field is not updated; request rejected or extra field ignored per contract |
| Send `status=COMPLETED` via edit-description endpoint | Status remains unchanged |
| Send `approved=true` | Cannot self-approve |
| Change URL ID to another user's task | Rejected by object permission check |
| Send nested path like `owner.roles[0]` | Not bound if outside allowlist |
| Send collection exceeding limit | Request rejected prior to business processing |

Integration tests should reload the object after the request to verify that `ownerId`, `status`, and `approved` did not change. Checking only for a 200 or 400 response is insufficient; check persisted state to catch cases where the server returned success yet wrote unintended data.

With Spring MVC, use MockMvc to send a form containing both allowed and blocked fields, then verify `BindingResult`, service calls, and object state. For JSON endpoints, send a payload with extra properties and verify the unknown-property policy and use case outcome. Add object-level authorization tests to ensure URL IDs do not allow cross-user access.

## Process for Determining Allowed Fields for an Endpoint

When designing an input contract, follow this sequence:

1. **Identify the action:** is the endpoint creating, editing description, assigning, approving, or changing status?
2. **List genuinely needed fields:** include in the DTO only fields required to execute that action.
3. **Classify data sources:** which fields are client-supplied, server-derived, or read-only?
4. **Define validation:** types, lengths, value ranges, element counts, and cross-field rules.
5. **Define permissions:** who can call the endpoint, who can modify the object, and who can alter each sensitive field?
6. **Convert into a command:** map explicitly from request DTO to command; avoid bulk property copying.
7. **Protect in Model/service:** state rules and business permissions must be checked regardless of which channel invokes the use case.
8. **Test extra fields:** submit sensitive attributes and verify they do not change data.

A secure data contract describes precisely what users are allowed to send for an action. When DTOs are narrowly scoped, binding is restricted, server-managed values come from trusted sources, and permissions are checked independently, the Controller can translate requests into clear commands without unintentionally expanding user write privileges.
