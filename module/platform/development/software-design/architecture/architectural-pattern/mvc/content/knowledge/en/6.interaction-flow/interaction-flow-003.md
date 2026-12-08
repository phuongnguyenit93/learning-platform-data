# Delete and Action Confirmation Flow

In the **MODEL_VIEW_CONTROLLER** module, deletion is an interaction flow with direct impact on data and is often difficult to reverse. The user selects an object, requests deletion, reviews related details, confirms intent, and sends a request to the Controller. The Controller checks permissions and coordinates the use case; the Model and persistence layer execute the deletion policy; and the outcome is returned so the UI can update.

This lesson belongs to the **Interaction Flow** chapter. The focus is on designing the complete deletion flow from the UI to the server: confirming the right object, distinguishing cancellation from confirmation, protecting endpoints, handling conflicts and errors, and choosing between soft delete and permanent deletion. A confirmation dialog is only one part of the workflow; correctness must still be guaranteed on the server side.

## 1. Why Does Deletion Need a Dedicated Flow?

Deletion typically carries greater consequences than a routine read or update. Users can click accidentally, pick the wrong row, misunderstand the deletion scope, or be unaware that data is referenced by other objects. The system must also handle repeated requests, invalid permissions, concurrent data changes, and storage constraints.

For example, in a library application, a user wants to remove a book from the catalog. Before deleting, the system needs to know:

- Did the user select the right book?
- Is the book currently borrowed or referenced by other transactions?
- Does the user have permission to delete books belonging to this library?
- Is the policy to hide it from the catalog, move it to trash, or delete it permanently?
- Can it be restored within a given timeframe?
- If another user just changed the book's status, is the delete request still valid?

A clear deletion flow helps users understand the consequences while enabling the server to protect data integrity. UI confirmation never replaces authentication, authorization, or business rule validation.

## 2. Steps of the Deletion Flow

A typical deletion flow consists of:

1. The user selects an object and initiates the delete action.
2. The UI displays identifying details of the object along with the consequences of the action.
3. The user selects **Cancel** or **Confirm delete**.
4. If canceled, the dialog closes and data remains unchanged.
5. If confirmed, the UI sends an intentional request to the delete endpoint.
6. The server routes the request to the Controller, authenticates the identity, and checks object-level permissions.
7. The Application Service verifies business conditions and executes the deletion policy inside a transaction.
8. The Repository and database persist the changes or return a constraint error.
9. The Controller returns the result; the UI updates the list and notifies the user.

~~~mermaid
flowchart TD
    A["User selects Delete"] --> B["UI resolves the exact object"]
    B --> C["Display confirmation dialog"]
    C --> D{"User decides"}
    D -- "Cancel" --> E["Close dialog, keep data unchanged"]
    D -- "Confirm" --> F["Send delete request"]
    F --> G["Router and Controller"]
    G --> H["Authentication and authorization"]
    H --> I{"Allowed?"}
    I -- "No" --> J["Return appropriate error"]
    I -- "Yes" --> K["Check business rules"]
    K --> L{"Can delete?"}
    L -- "No" --> M["Return conflict or business error"]
    L -- "Yes" --> N["Execute delete in transaction"]
    N --> O["Commit and return result"]
    O --> P["Update UI, notify user"]
~~~

This flow describes a synchronous request. If deletion must process many resources or run in the background, the server can return an accepted status and the UI needs to track progress separately.

### 2.1. Distinguishing Selecting Delete, Confirming, and Executing

These three steps serve different purposes:

- **Selecting Delete** indicates the user is initiating an intent. No data changes have occurred yet.
- **Confirming** indicates the user has reviewed the details and wishes to proceed. This is a UI-level decision.
- **Executing deletion** is a server-side action performed after verifying permissions and rules. Only the server can decide whether the request is permitted to complete.

Never delete data immediately when the user clicks a trash icon and ask for confirmation afterward. Similarly, never treat a confirmed dialog as proof that the user has permission to delete.

### 2.2. Canceling Must Have No Side Effects

The **Cancel** button must only close the dialog or return the UI to its previous state. It must not send a delete request, update the database, or create a "deleted" record.

If the UI calls an API to load details for confirmation, it must be strictly a read request. Opening the dialog must not mutate business state. This is especially important when users open a dialog and close it, press Escape, or click outside.

## 3. Designing the Confirmation Dialog

A confirmation dialog serves to help users recognize the exact action about to occur. A dialog that only asks "Are you sure?" usually lacks sufficient context for a meaningful decision.

A good dialog should include:

- **Specific target:** name or code of the record about to be deleted.
- **Consequence:** whether data will be hidden, moved to trash, or permanently deleted.
- **Impact scope:** whether related records will also be deleted.
- **Recoverability:** whether it can be restored and within what timeframe.
- **Two clear choices:** Cancel and Confirm delete; the confirm button should have a label describing the action.
- **In-progress state:** disable the confirm button or show a progress indicator to avoid sending multiple requests from repeated clicks.

Example:

~~~text
Delete book?

You are about to move "Clean Code" (code BK-1042) to the trash.
The book will no longer appear in the regular catalog.
You can restore the book within 30 days.

[Cancel]  [Move to trash]
~~~

If the system deletes permanently, the message must explicitly state that. If the operation cascades to deleting multiple related items, the dialog must explain the impact scope in clear language.

### 3.1. Dialogs Must Support Keyboards and Screen Readers

When the dialog opens, focus should move inside the dialog, typically to the heading or a safe action such as Cancel. Users must be able to move focus via keyboard; upon closing the dialog, focus should return to the trigger button that opened it.

Provide an accessible name, dialog role, title, and appropriate description. Escape should close the dialog and be treated as cancellation. Do not set initial default focus on the destructive delete button for high-impact actions, as users may press Enter out of habit.

On touch interfaces, Cancel and Confirm buttons should be adequately sized and spaced to reduce accidental taps. Red can indicate a destructive action, but color must not be the sole signal; the action label must be explicit.

### 3.2. Enhanced Confirmation for High-Risk Operations

For bulk deletions, account deletion, irreversible data removal, or deletions in administrative systems, stronger confirmation may be required:

- Re-typing the object's name or a specified phrase.
- Re-entering a password or re-authenticating for high-risk actions.
- Displaying the count of affected records and impact scope.
- Requiring approval from a user with a privileged role.
- Generating a preview for bulk operations.

Multi-step confirmation is not necessary for every operation. The level of confirmation should be proportional to the consequences, recoverability, and irreversibility.

## 4. From UI to Controller

Once the user confirms, the UI sends the delete request. For APIs, the common convention is HTTP DELETE on the resource-identifying URL:

~~~http
DELETE /api/books/1042
Authorization: Bearer <access-token>
~~~

With HTML forms, browsers directly support only GET and POST in the form's `method` attribute. Applications can use POST to an endpoint clearly expressing delete intent, or use a framework-supported method override mechanism. Regardless of representation, the server must verify CSRF if authentication relies on session cookies.

Example POST form:

~~~html
<form method="post" action="/books/1042/delete">
  <input type="hidden" name="_csrf" value="framework-issued-csrf-token" />
  <button type="submit">Confirm delete</button>
</form>
~~~

In a real application, the CSRF token must be generated and validated by the framework's security mechanism; never hardcode a static string as in this illustrative snippet.

### 4.1. Controller Only Receives and Coordinates

A Spring MVC Controller can map a DELETE request to an action:

~~~java
@RestController
@RequestMapping("/api/books")
public class BookController {
    private final BookApplicationService books;

    public BookController(BookApplicationService books) {
        this.books = books;
    }

    @DeleteMapping("/{bookId}")
    public ResponseEntity<Void> delete(@PathVariable UUID bookId) {
        books.delete(bookId);
        return ResponseEntity.noContent().build();
    }
}
~~~

The Controller receives the identifier, invokes the use case, and selects the response. It does not run SQL statements directly, delete files directly, or decide every business rule itself. The Application Service can load the Aggregate, verify conditions, ask the repository to delete or mark as deleted, and complete the transaction.

In HTML MVC, the action typically redirects to the list after successful deletion:

~~~java
@PostMapping("/{bookId}/delete")
public String delete(
    @PathVariable UUID bookId,
    RedirectAttributes redirect
) {
    books.delete(bookId);
    redirect.addFlashAttribute("message", "Book moved to trash");
    return "redirect:/books";
}
~~~

This abbreviated example omits error handling. In a real application, errors such as not found, insufficient permissions, or inability to delete due to business constraints must be mapped to appropriate responses or messages.

### 4.2. Never Perform Deletion via GET

Never create a route like `GET /books/1042/delete` that deletes immediately upon opening the URL. Browsers, crawlers, link previews, or prefetching mechanisms may automatically send GET requests. Users might also accidentally reopen a link from history or bookmarks.

GET must preserve safe read semantics. Data-mutating operations must use appropriate methods such as DELETE or POST/PATCH per the contract. The confirmation dialog is a UI step preceding the mutating request, not a reason to turn deletion into a GET.

## 5. Server-Side Permission and Business Rule Checks

A delete request can be sent directly using HTTP tools without opening the UI. Therefore, the server must independently verify all critical conditions.

### 5.1. Authentication and Object-Level Authorization

Authentication identifies who is sending the request. Authorization verifies whether that person is allowed to delete that specific object. Permission checks must bind to the actual object, organization, or data scope.

For instance, a staff member may have permission to delete books belonging to their branch, but not books belonging to another branch. Checking only an `ADMIN` or `STAFF` role at the Controller level may be insufficient if permissions also depend on ownership or organizational scope.

Do not rely on showing the Delete button only to certain roles. The UI only assists user experience; authoritative access control must happen on the server.

### 5.2. Checking Current State

An object may have changed since the confirmation dialog was opened. For example, a user opens confirmation to delete a book with no active loans; meanwhile, someone else creates a loan transaction. When the delete request reaches the server, the initial condition is no longer true.

The Application Service or Model must re-check current state at execution time. Never rely on a stale preview result as proof that the operation remains valid.

### 5.3. CSRF and Forged Requests

If the application uses cookies automatically sent with requests, an external site may attempt to trick the browser into sending a delete request under the logged-in user's identity. For HTML forms and session cookies, enable CSRF tokens or equivalent protections.

For APIs using bearer tokens explicitly attached by the client in headers, the CSRF risk model differs from auto-sent cookies; however, tokens, CORS, and access controls must still be secured per the authentication design. Never disable CSRF globally just because some API endpoints exist.

## 6. Choosing a Deletion Policy: Soft, Hard, or Archive

The word "delete" can represent several data policies. Both UI and API must accurately reflect the chosen policy.

| Policy | Implementation | When Appropriate | Considerations |
|---|---|---|---|
| Soft delete | Mark `deletedAt`, `deletedBy`, or deleted status | Need recovery, auditing, or preserving historical references | Regular queries must filter out deleted records |
| Hard delete (permanent) | Remove record from primary storage | Data is no longer needed and has no retention constraints | Hard to recover; must handle associations and backups |
| Archive | Move to an inactive status or archival storage | Need to retain history while removing from daily workflows | Must define read permissions and retention periods |
| Hide / Unpublish | Change visibility or public status | User wants to stop showing item while keeping data active | Should not be mislabeled as delete if data remains intact |

### 6.1. Soft Delete

Soft delete typically updates fields such as `deletedAt`, `deletedBy`, and status. The record remains in the database, but ordinary queries exclude it.

Advantages include recoverability, history retention, and avoiding broken references. However, it requires consistent design:

- Repositories exclude deleted records by default in standard queries.
- A trash screen uses a dedicated query to view and restore items.
- Unique constraints must account for whether deleted data allows reusing business keys.
- Reports and aggregate queries must define whether deleted records are included.
- Cleanup schedules and who can permanently purge records must be defined.

Do not merely add a `deleted_at` column and leave every query to remember it ad hoc. A single query forgetting the filter condition can cause deleted records to reappear unexpectedly.

### 6.2. Hard Delete

Hard delete removes the record from the primary database. Before executing, understand its relationships:

- **RESTRICT / NO ACTION:** the database rejects deletion while referencing records exist.
- **CASCADE:** deleting the parent record automatically deletes child records.
- **SET NULL:** references in child records are set to null if the schema allows.
- **Business-level handling:** the application service may require completing or canceling related objects before deleting.

Never choose CASCADE merely for convenience. Deleting a book should not accidentally wipe out loan history, invoices, or audit records if that data must be retained. Deletion policies must stem from data semantics and retention requirements.

Deleting a database record also does not automatically remove attached files, cache copies, search indexes, or data in external systems. These resources require a proper cleanup process, potentially running asynchronously.

### 6.3. Archiving and Hiding Data

Sometimes users say "delete" when their actual intent is to stop displaying something. For example, a discontinued book needs to be hidden from the catalog while transaction history remains queryable. In that case, `archived` or `unpublished` status expresses intent more accurately than deletion.

Button labels and messages must reflect actual behavior. Never say "permanently deleted" if data is merely marked hidden; likewise, never say "moved to trash" if the server irreversibly purged it.

## 7. Transactions, Constraints, and Concurrency Handling

Deleting an object can affect multiple records. The Application Service must define the unit of work that must remain consistent and execute it within an appropriate transaction.

For example, deleting a category may require detaching products, recording an audit event, and marking the category as deleted. If one step fails, the transaction must roll back changes within the same consistency boundary.

However, transactions alone do not prevent all race conditions. One request may read a state, and another request may modify the data before the delete commits. You may need:

- Optimistic locking via a version field to detect if a record changed.
- Pessimistic locking when short-scoped exclusive locks are needed.
- Atomic conditional updates, e.g., delete only if current status is still `DRAFT`.
- Foreign key and unique constraints in the database.
- Bounded retry policies for recoverable conflicts.

If versions mismatch, the server can return `409 Conflict` or a message prompting the user to reload. Never automatically proceed with deletion using stale data, as it may overwrite another valid modification.

### 7.1. Deleting Multiple Objects

Bulk deletion must clearly identify the list of IDs and count. Before confirming, the UI should show how many items are selected and the impact scope. The server must check permissions on every single item, because a list of IDs might include records the user is not allowed to delete.

If the operation can complete atomically, a single transaction with reasonable size limits can be used. If the list is very large or involves external tasks, process via batch/job, track progress state, and report clearly which items succeeded or failed. Never report "all deleted" if only part was processed.

### 7.2. Deleting Resources Outside the Database

An object may reference files in object storage or records in a search index. Database operations and external services cannot always be wrapped in a single ACID transaction.

A common pattern is marking the delete request in the database and writing an outbox event in the same transaction. A worker consumes the event to delete files or update the search index; operations must support retries and idempotency. The UI can display a "deleting" state until background work finishes.

## 8. Responses After Deletion

The Controller must return a result matching the client type and deletion policy.

| Outcome | API | HTML MVC |
|---|---|---|
| Delete succeeded | `204 No Content` or `200` with representation | Redirect to list and display notice |
| Background job accepted | `202 Accepted`, with tracking URL if needed | Redirect to status page |
| Not found | `404 Not Found` | Not-found page/message |
| Unauthorized | `403 Forbidden` or `404` per concealment policy | Access denied page |
| Blocked by constraints | `409 Conflict` | Display reason and next steps |
| Stale data / changed | `409 Conflict` or `412 Precondition Failed` | Prompt to reload and re-confirm |
| Invalid request | `400 Bad Request` | Return form or error page |

### 8.1. Not Found and Repeated Requests

HTTP DELETE has idempotent semantics: sending the same request multiple times should not produce unintended additional side effects. This does not strictly mandate returning the exact same status code every time. The first call may return 204; subsequent calls may return 404 because the resource is gone, or return 204 if the API defines repeated deletion as success.

Choose a consistent contract and document it. With soft delete, re-submissions can recognize the record is already deleted and avoid overwriting audit metadata outside policy. For background delete jobs, use a job ID or idempotency key to avoid spawning duplicate cleanup tasks.

### 8.2. Messages Must Not Disclose Sensitive Data

Messages should clearly state the outcome the user needs to know. Never expose SQL queries, table names, stack traces, or internal details when an operation fails. Internal logs can capture correlation IDs, actor identity, target object, and technical cause in accordance with security policy.

For insufficient permissions, messages must follow application policy. Some systems return 404 to avoid revealing resource existence; if chosen, apply this consistently across endpoints.

## 9. Restoration and Undo

When using soft delete, the system can offer restoration capabilities. Two common UX patterns are:

- **Immediate Undo:** right after deletion, the UI shows a notification with an Undo button for a short window.
- **Trash bin:** users visit a separate screen to browse and restore deleted records.

Undo must not merely flip the UI state. It must invoke a restore endpoint, verify permissions, check whether the record is still within the retention window, and confirm current state permits restoration.

For example, if an ISBN was reused by another record after the old book was soft-deleted, restoring it may violate a unique constraint. The server must return a meaningful error guiding the user rather than overwriting the new record.

With permanent deletion, Undo is normally impossible. Recovery can only rely on backups or dedicated archival mechanisms, so never advertise an Undo button if the system cannot guarantee execution.

## 10. Example UI Confirmation Flow

The pseudocode below illustrates holding the selected object, showing confirmation, and sending the request only upon user confirmation. This is a conceptual example; real applications should use an appropriate UI framework and state management mechanism.

~~~javascript
async function requestDelete(book) {
  const confirmed = await showConfirmDialog({
    title: "Delete book?",
    message: "Do you want to move " + book.title + " to trash?",
    confirmLabel: "Move to trash",
    cancelLabel: "Cancel"
  });

  if (!confirmed) {
    return;
  }

  setDeleteState(book.id, "pending");

  try {
    const response = await fetch("/api/books/" + book.id, {
      method: "DELETE",
      headers: {
        "Accept": "application/json"
      }
    });

    if (!response.ok) {
      throw new Error("Delete failed: " + response.status);
    }

    removeBookFromList(book.id);
    showMessage("Book moved to trash");
  } catch (error) {
    showError("Unable to delete book. Please reload and try again.");
  } finally {
    setDeleteState(book.id, "idle");
  }
}
~~~

This snippet only illustrates client-side flow. If the application authenticates via session cookies, the request must include a CSRF token as required by the framework. Never place secret tokens in the URL. The client must also prevent re-submission while pending and retain data to restore the UI if the server returns an error.

### 10.1. UI State While Request Is Running

After the user confirms, the delete button should transition to a processing state. Disable the confirm button and show a spinner or label such as "Deleting…". When the server returns success, remove the row from the list or update its status. On error, preserve data on screen and display recovery guidance.

If the user can open multiple dialogs or select multiple rows, pending state should be tied to the specific object or batch. Do not use a global flag that inadvertently disables the entire list while deleting a single row.

## 11. Common Design Mistakes

| Symptom | Consequence | Improvement |
|---|---|---|
| Deleting immediately on icon click without review | Easy to delete the wrong object | Show confirmation with object name and code |
| Dialog only asks "Are you sure?" | User does not understand consequences | State deletion policy, scope, and recoverability |
| Relying only on client-side confirmation | Direct requests can still delete data | Verify permissions and rules on the server |
| Using GET to delete | Crawlers/prefetching can trigger the action | Use DELETE or POST with CSRF |
| Only hiding Delete button by role | Endpoint can still be called directly | Object-level authorization per resource |
| Using CASCADE without checking related data | Can lose history or required records | Explicitly define relationship and retention policy |
| Soft delete but forgetting query filters | Deleted records reappear | Standardize default queries and trash screen |
| Not handling repeated requests | Duplicate audits or cleanup jobs | Design idempotency and delete state handling |
| Not handling concurrency | Deleting an object just modified or in use | Check version/state inside a transaction |
| Deleting database row but forgetting files/cache/index | Orphaned data or stale search results | Use outbox/cleanup jobs with retry |
| UI removes row before server confirms | UI shows false success when server rejects | Confirm state only after success response or use optimistic UI with rollback |

## 12. Testing the Delete and Confirmation Flow

Testing should cover UI decisions, Controller requests, and data changes in the business layer.

### 12.1. UI Testing

- Dialog opens for the exact selected object.
- Name, code, and consequences display accurately.
- Selecting Cancel or pressing Escape sends no delete request.
- Selecting Confirm sends the right ID and HTTP method.
- Confirm button is disabled while the request is processing.
- Success updates the list and displays a notification.
- Errors retain data or restore UI state.
- Focus is managed properly on dialog open and close.

### 12.2. Controller and Security Testing

- Valid DELETE request maps to the right action.
- GET to the delete URL does not mutate data.
- Unauthenticated users cannot perform the action.
- Authenticated but unauthorized users receive a rejection response.
- Users cannot delete objects outside their permitted scope.
- Requests missing CSRF tokens are rejected when using session cookies.
- Malformed or non-existent IDs are handled per contract.

### 12.3. Business and Storage Testing

- Deletable objects transition to the expected state.
- Referenced objects are rejected or handled per defined policy.
- Soft-deleted items can be restored within the retention window.
- Permanent deletion handles foreign keys and related data properly.
- Concurrent requests do not break integrity.
- Re-sending DELETE conforms to the idempotency contract.
- Transaction rolls back when a mandatory step fails.
- Outbox/cleanup jobs support retries without duplicate side effects.

## 13. Delete Operation Design Checklist

- [ ] UI clearly identifies the target object before opening confirmation.
- [ ] Dialog describes consequences, scope, and recoverability.
- [ ] Cancel closes only the dialog and sends no data-mutating request.
- [ ] Confirm sends to the right endpoint, with the right ID and HTTP method.
- [ ] GET is never used for deletion.
- [ ] Server authenticates, authorizes, and checks object-level permissions.
- [ ] Model or use case checks current state and business rules.
- [ ] Soft delete, hard delete, archive, and retention policies are clearly defined.
- [ ] Data relationships, transactions, and concurrency are handled.
- [ ] Repeated requests, errors, and async operations have clear response contracts.
- [ ] UI indicates success only after a trustworthy server response.
- [ ] Tests cover cancel, confirm, permissions, CSRF, errors, restore, and repeated requests.

A safe deletion flow combines three things: the user understands the exact object and consequences before confirming; the Controller routes the request to the right use case; and the server validates permissions and data policies before mutating state. When these three parts align, deletion becomes predictable, testable, and aligned with the application's data lifecycle.
