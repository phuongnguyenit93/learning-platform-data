# Checking Business Conditions Before Updating

In an MVC application, updating data is an operation that changes the state of the Model. Before persisting changes, the application must verify that the request is valid in the current business context: whether the actor has permission, whether the object is in a state that permits the operation, whether related data satisfies conditions, and whether the new change preserves system invariants.

This verification protects data consistency and helps the application respond clearly when an operation cannot proceed. It must be placed on the server side, within the appropriate business flow, because data sent from a browser can be tampered with and database state may have changed since the user opened the screen.

## 1. What Are Business Conditions?

Business conditions are rules that must hold true at the moment an operation is executed. They arise from how the system's operations are structured, such as:

- An order can only be confirmed when it is in pending confirmation status.
- A manager may only approve requests within their assigned scope.
- Ordered quantity must not exceed available supply.
- An account can only withdraw funds when its available balance covers the transaction.
- A registration code may only be used once.
- A locked record cannot be edited through the standard update flow.

Not all checks are of the same kind. They must be distinguished to assign responsibilities properly.

| Check Type | Question to Answer | Example |
|---|---|---|
| Format and input data validation | Is submitted data the right type, complete, and within allowed bounds? | Non-blank name, quantity is a positive integer |
| Pre-operation business conditions | Given the current state, is this operation permitted? | Only approve requests that are pending approval |
| Model invariants | After the change, is the object still in a valid state? | Non-negative balance, end date not before start date |
| Authorization check | Is the current user allowed to perform this operation on this object? | Approver belongs to the record's management group |
| Data constraints | Which integrity conditions can the database enforce? | Foreign keys, unique values, required columns |

Format validation typically starts at the request-receiving layer. Business conditions and invariants must be enforced in business processing or the Model. Authorization checks must rely on authenticated identity and server-side data. Database constraints serve as the final layer of defense for conditions expressible in data structures.

## 2. Where Should Checks Live in MVC?

An update flow typically passes through components like this:

```text
User submits update request
              |
              v
Controller receives request
              |
              v
Basic input data validation
              |
              v
Service loads Model and related data
              |
              v
Authorization and business condition checks
              |
              v
Model performs valid state change
              |
              v
Persist change within a transaction
              |
              v
Controller selects response
              |
              v
View displays result or error
```

Each component has a specific responsibility:

- **Controller** reads parameters, accepts form data or request body, validates basic format, obtains user identity from the authentication context, and calls the appropriate use case. The Controller should not contain all rules such as "which orders qualify for a refund."
- **Service or use case handler** coordinates the operation. It loads the object and related data, checks contextual permissions, invokes business rules, manages the transaction, and returns the result.
- **Model/domain object** protects invariants tied to the object itself. Instead of letting multiple places assign `status = APPROVED`, it can expose `approve()` so the object validates the allowed state itself.
- **Repository or data access layer** loads and saves objects. It should not become the sole home for all business rules.
- **Database** enforces integrity constraints such as foreign keys, unique constraints, and not-null constraints.

Some MVC frameworks allow declaring data validation directly on DTOs or Controller parameters. That is useful for format and input limits, yet it does not replace checking business rules against fresh server-side data.

## 3. Pre-Update Verification Process

### 3.1. Identify the Exact Object to Modify

Load the object by the identifier from the request while ensuring it belongs to the scope the user can access. Do not trust fields such as `ownerId`, `createdBy`, `status`, or `approved` submitted by the browser to decide permissions or current state.

For example, when updating a leave request, the server must read the request from the data store and identify the current requester. If the request does not exist, return not found according to application convention. If disclosing the existence of a record is sensitive, use a query scoped by access permissions so nonexistent records and unauthorized records are not distinguished.

### 3.2. Verify Identity and Execution Permission

Authentication answers "who is the user"; authorization answers "is this user permitted to perform this operation on this object?"

Do not infer permission from a value submitted in a form. Use server-verified identity and roles, then check the relationship with the object—for instance, whether the user is the assigned manager.

Hiding an "Approve" button on the View only makes the UI easier to use. Requests can still be crafted manually, so the Controller or service must check permissions on the server side for every invocation.

### 3.3. Check Current State and Permitted Transitions

Many operations are valid only in certain states. Model permitted state transitions rather than allowing arbitrary updates to a status field.

For example, an order lifecycle might have these transitions:

| Current Status | Operation | Next Status |
|---|---|---|
| `DRAFT` | Submit order | `SUBMITTED` |
| `SUBMITTED` | Confirm | `CONFIRMED` |
| `CONFIRMED` | Ship | `SHIPPED` |
| `SHIPPED` | Confirm delivery | `COMPLETED` |
| `DRAFT` | Cancel | `CANCELLED` |
| `SUBMITTED` | Cancel | `CANCELLED` |

A completed order should not revert to draft through the same submit operation. If the business requires editing or reversing it, design a dedicated operation with matching conditions and permissions.

### 3.4. Check Related Data and Limits

An object may be valid on its own yet invalid when combined with other data. Examples:

- Ordered quantity must fit allocatable stock.
- Appointment date must fall within an available time slot.
- An employee may only book up to their remaining leave days.
- An account cannot add members beyond its service plan limit.

Related data must be read from a trusted source and checked within the same transaction scope or appropriate synchronization mechanism. If a rule depends on a total record count or a resource that can change concurrently, simply reading a value and saving later may not be safe; use locks, conditional updates, or database constraints.

### 3.5. Protect Invariants and Uniqueness Constraints

An invariant is a condition that must always hold true for a valid Model. For instance, an invoice line cannot have a negative quantity; a date range cannot have an end date before its start date; an already approved request cannot be approved a second time.

For data requiring uniqueness, such as employee codes or usernames, checking upfront with a query helps return friendly messages. However, two requests can simultaneously check that a code does not exist yet and both attempt to insert it. Thus, the database still needs a unique constraint and the application must handle constraint violations.

### 3.6. Account for Data That May Have Changed Concurrently

Suppose two staff members open the same `PENDING` request. The first approves and saves it successfully. The second may still be viewing the stale screen and submit an approval request. If the application relies only on the state the user loaded earlier, the second operation can overwrite the new result.

Common ways to handle this:

- **Optimistic locking:** store a version on the record. On update, succeed only if the version still matches what was read. If someone updated first, the application detects the conflict and asks to reload.
- **Pessimistic locking:** lock the record in the transaction when competing operations need to be serialized. This incurs wait overhead and requires considering deadlock risk.
- **Conditional update:** execute the update statement only when the status is still the expected status, then check how many rows were actually updated.

Illustrative SQL for a conditional update:

```sql
UPDATE leave_request
SET status = 'APPROVED',
    approved_by = :actorId
WHERE id = :requestId
  AND status = 'PENDING';
```

If the updated row count is 0, the request may not exist, may no longer be pending, or may already have been processed by another request. The application must determine an appropriate response based on context and never assume the operation succeeded.

### 3.7. Perform Checks and Writes Within an Appropriate Transaction

When multiple steps must succeed together, wrap them in a transaction. For example, confirming an order may need to update order status, record payment, and create shipping data. If one step fails, changes within the transaction must roll back to avoid partial state.

Transactions do not automatically solve all concurrency conflicts. Isolation levels, locks, optimistic versions, and data constraints still need to be chosen according to business rules. For operations calling external services, do not keep a database transaction open across long network calls; design appropriate coordination mechanisms such as pending states, an outbox, or compensating workflows when needed.

## 4. Example: Approving a Leave Request

Suppose an HR system allows managers to approve leave requests. A request can only be approved when:

1. The request exists and is in `PENDING` status.
2. The actor is signed in and has approval permissions.
3. The actor is assigned as manager of the employee who submitted the request.
4. The leave period remains valid under current policy.
5. The request has not already been processed concurrently by someone else.

The flow can be placed in a service as follows. This is illustrative Java code; class names and transaction APIs depend on the project's framework:

```java
@Transactional
public void approveLeaveRequest(
        UUID requestId,
        UserId currentUserId) {

    LeaveRequest request = repository.findById(requestId)
        .orElseThrow(LeaveRequestNotFoundException::new);

    authorization.requireCanApprove(
        currentUserId,
        request.getEmployeeId()
    );

    leavePolicy.requireApprovalAllowed(request);

    request.approve(currentUserId, clock.instant());

    repository.save(request);
}
```

The Model method is responsible for protecting the state transition:

```java
public void approve(UserId approverId, Instant approvedAt) {
    if (status != LeaveStatus.PENDING) {
        throw new InvalidLeaveTransitionException(
            "Only pending requests can be approved"
        );
    }

    if (approverId == null || approvedAt == null) {
        throw new IllegalArgumentException(
            "Approver and approval time are required"
        );
    }

    this.status = LeaveStatus.APPROVED;
    this.approvedBy = approverId;
    this.approvedAt = approvedAt;
}
```

In this example:

- The Controller receives the request and invokes the service with the request ID and authenticated identity.
- The Service loads the latest data and checks permissions and leave policy.
- The Model permits transitioning only from `PENDING` to `APPROVED`.
- The transaction encloses reads and writes to maintain consistency across steps.

If the system allows two managers to act simultaneously, add optimistic locking or appropriate locks. Using `@Transactional` alone without a concurrency strategy does not guarantee two requests will not read the same stale state. With optimistic locking, the entity can have a version field:

```java
@Version
private long version;
```

When one request saves a stale version after another request has already updated it, the save fails due to a version conflict. The application must translate this error into an appropriate response and guide the user to reload data.

## 5. Responding When Conditions Are Not Met

When rejecting an update, the application should explain why the operation failed at a level the user can understand and act upon. Do not return stack traces, SQL statements, or internal details.

Common mappings in web applications:

| Scenario | Common HTTP Response | How the View Can Present It |
|---|---|---|
| Malformed input data | `400 Bad Request` or `422 Unprocessable Content` | Display error next to the input field |
| Not signed in | `401 Unauthorized` or redirect to login per app flow | Prompt to sign in |
| Signed in but lacks permission | `403 Forbidden`, or `404` when hiding resource existence | Inform user the action cannot be performed |
| Object does not exist | `404 Not Found` | Display not-found message |
| Current state does not allow operation | Usually `409 Conflict` | Note that state has changed and ask to reload |
| Version conflict or concurrent update | Usually `409 Conflict` | Inform user the data was just updated by someone else |
| Defined business rule violation | `409` or `422` depending on API contract | State the condition that must be met |

Specific HTTP codes must remain consistent with the application's API contract. For server-rendered form UIs, the application can re-render the page with submitted input and error messages. For JSON APIs, return stable error codes, messages, and relevant field info for the frontend to handle.

Distinguish expected business errors from unexpected system errors. Unmet conditions are predictable outcomes and should be represented by domain business exceptions or explicit result types. Database failures, lost connections, or programming bugs must be logged and handled at the appropriate layer.

## 6. Testing Pre-Update Conditions

Tests should verify both permitted cases and rejected cases. For leave request approval, you can check:

| Case | Expected Result |
|---|---|
| Pending request, authorized and assigned user | Status transitions to `APPROVED` |
| Cancelled request | State transition rejected |
| User without approval permission | Operation rejected, data unchanged |
| Approver not managing that employee | Operation rejected, data unchanged |
| Leave policy no longer satisfied | Operation rejected, data unchanged |
| Two requests approve the same request simultaneously | Only one update succeeds; the other receives a conflict |
| Saving a related step fails | Transaction rolls back by design |

Testing can be organized into three levels:

- **Model unit tests:** verify object methods allow or reject state transitions and always preserve invariants.
- **Unit or service tests:** verify the service checks permissions, policies, and coordinates repositories in the right order.
- **Integration tests:** verify transactions, database constraints, optimistic locking, and HTTP responses work properly under conflicts.

An important test is confirming data remains unchanged when a condition fails. Checking only that a method throws an exception is insufficient if partial data was already written beforehand.

## 7. Common Design Mistakes

### Validating Only on the UI

The frontend can help users enter valid data, yet it can never be the sole guardian of rules. Requests can be sent with other tools, or data may have already changed on the server.

### Letting Controllers Decide All Rules

When multiple Controllers perform the same operation, they easily check differently or omit conditions. Place shared rules in a service or Model so every call flow is protected.

### Trusting Status or Permissions Sent by the Client

Fields like `status`, `approvedBy`, `ownerId`, `price`, and `role` can be altered. The server must load authoritative state and derive identity from the security context.

### Checking First, Then Updating Outside Synchronization

Between check time and write time, another request can alter the data. Transactions combined with locking strategies, versions, or conditional updates bridge that gap.

### Using the Database in Place of All Business Rules

Data constraints are vital, yet many rules require context such as actor, workflow state, or current policy. Check in the service/Model and use constraints as an additional layer of defense.

### Returning Error Messages That Are Too Vague or Too Detailed

"An error occurred" does not help the user know what to do; conversely, returning query details or stack traces exposes internal information. Provide an adequate business reason while logging technical details on the server side.

## 8. Pre-Save Checklist

Before executing an important update operation, verify:

1. The object is loaded from a server-side data source and belongs to the appropriate access scope.
2. The actor's identity and permissions have been verified.
3. The current state allows the operation and the new state transition is valid.
4. Related data, limits, and invariants are all checked.
5. Client-submitted fields are not used as the source of truth for permissions or state.
6. The transaction and concurrent-update handling strategy match the level of risk.
7. Database constraints protect integrity conditions that must be guaranteed.
8. When conditions are not met, data is not partially updated and the response is clear.
9. Tests cover success, failure, and concurrent conflict cases.

## Conclusion

Checking business conditions before updating is the step that protects valid Model state. The Controller receives and validates input data, the service coordinates permissions and use case rules, the Model enforces invariants, and transactions alongside the database preserve integrity when saving. When these responsibilities are placed properly, an MVC application processes valid changes, rejects inappropriate operations, and responds consistently even when multiple users work on the same data.
