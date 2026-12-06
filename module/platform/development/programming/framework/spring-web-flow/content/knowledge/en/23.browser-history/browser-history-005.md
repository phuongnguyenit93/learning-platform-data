# Duplicating tabs and reusing the same execution key

In a **Spring Web Flow (SWF)** application, the URL of a running screen typically carries information to resume the current flow execution. When a user **duplicates a browser tab (Duplicate tab)**, the browser copies the URL and session cookie into the new tab. If the URL contains an execution key, both tabs may reference **the same flow execution and the same snapshot**. The user thinks they opened two independent journeys, when in reality they are operating on the same server-side context.

This scenario easily causes bugs in multi-step flows: Tab A selects service X, Tab B selects service Y; Tab A confirms first, and then Tab B sends another event from the old URL. The outcome depends on whether the snapshot is still retained, how the repository handles concurrent requests, and how the business service protects the transaction. Without clear design, users may see data change unexpectedly, hit an expired execution, or submit a write operation multiple times.

This lesson belongs to the **Browser History** chapter of the `SPRING_WEB_FLOW` module. It focuses on the relationship between **tabs, HTTP sessions, flow execution keys, and execution snapshots**, how to recognize when a new tab is reusing an old execution, how to create an independent flow execution, and how to protect non-repeatable operations. Examples use Spring Web Flow with Spring MVC; repository and URL details must be verified against your application's exact version/configuration.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why Duplicate tab can copy the **execution URL/key**, rather than automatically creating a new flow execution.
2. Distinguish browser tabs, HTTP sessions, flow executions, flow conversations, and snapshots.
3. Describe what can happen when two tabs send events from the same execution key.
4. Distinguish a flow start URL from a flow continuation URL.
5. Design a "Start new journey" link to create an independent execution.
6. Understand the impact of browser Back, refresh, duplicate submit, and snapshot retention.
7. Protect write operations using idempotency, transactions, unique constraints, and data version checks.
8. Write test scenarios for two tabs, concurrent requests, old keys, and expired sessions.

The goal is not to forbid users from opening multiple tabs. The application must **make clear which tab is resuming which journey**, allow intentional creation of new journeys, and protect business logic when old requests are resent.

## 2. Four concepts to keep separate

| Concept | What is it? | Shared between two tabs? |
| --- | --- | --- |
| **Browser tab** | An open page in the browser with its own URL and navigation history | Each tab is a separate UI instance |
| **HTTP session** | Server session referenced by the browser via a cookie/session identifier | Usually shared across tabs of the same origin |
| **Flow execution** | One run of a flow, including state and journey data | Can be referenced by multiple tabs if the URL key is copied |
| **Execution snapshot/continuation** | Saved state for resuming or backtracking per repository mechanism | Can be referenced by URLs of multiple tabs |

Key point: **two tabs do not mean two sessions, and two identical URLs do not mean two independent executions**. Browsers normally send the same session cookie across tabs for the same website. If the URL also contains the same execution key, both tabs can access the same flow execution.

### 2.1. What does the execution key identify?

Web Flow uses an execution key to identify which flow execution to resume. In a snapshot-based repository model, the key typically carries info identifying the execution and corresponding snapshot/continuation. Specific parameter names and string formats are implementation details; a common example looks like:

~~~text
/booking?execution=e1s4
~~~

`e1s4` is only an **illustrative example**, not a format the application should generate or parse itself. Always use the URL provided by Web Flow, typically via the `flowExecutionUrl` variable in views.

The execution key:

- Helps Web Flow locate the right execution/snapshot to process the next request.
- Is not a user identifier, booking ID, or authentication token.
- Does not by itself prove the requester has permission to view or edit business data.
- Can become invalid when the execution/snapshot is evicted, ended, or the session/repository no longer holds the data.

### 2.2. Diagram of two tabs pointing to one execution

~~~mermaid
flowchart TD
    S["Browser HTTP session"] --> A["Tab A"]
    S --> B["Tab B: Duplicate tab"]
    A --> U["URL containing execution key K"]
    B --> U
    U --> R["Flow execution repository"]
    R --> E["Same execution / snapshot referenced"]
~~~

Tab A and Tab B have separate browser histories, yet their initial URLs can point to the same execution key. **Client-side history and server-side flow state are two different things.**

## 3. Flow start URL vs. flow continuation URL

This is the most important distinction for handling tabs:

| URL type | Example | Meaning |
| --- | --- | --- |
| **Flow start URL** | `/booking` | Sends a request to the flow handler to start a new execution, per mapping configuration |
| **Flow continuation URL** | `/booking?execution=...` | Resumes an existing execution/snapshot |
| **Business resource URL** | `/reservations/RSV-1001` | Reads a saved booking from the database, with separate authorization |

In Spring MVC integration, `FlowHandlerMapping` maps a URL to a flow ID, and `FlowHandlerAdapter` hands the request off to `FlowExecutor`. A request to a flow start URL without an execution key typically creates a new execution; a request to the URL provided by `flowExecutionUrl` resumes the running execution.

~~~mermaid
flowchart TD
    A["GET /booking"] --> B["FlowHandlerMapping locates booking flow"]
    B --> C["FlowExecutor starts new execution"]
    C --> D["Render first view-state"]
    D --> E["flowExecutionUrl has execution key"]
    E --> F["POST event next/confirm"]
    F --> G["Resume current execution"]
~~~

**Do not strip the execution parameter from a running URL yourself to start a new flow.** Use the flow start URL defined by the application, such as `/booking`, or an explicit link to the endpoint that starts a new journey. Never rewrite the execution key string with JavaScript.

## 4. What happens on Duplicate tab?

Suppose the user is on the `review` screen of a booking flow:

~~~text
Tab A:
  /booking?execution=K
  draft.serviceId = 101
  state = review

Duplicate tab

Tab B:
  /booking?execution=K
  draft.serviceId = 101
  initial referenced state = review
~~~

When duplicating a tab, the browser typically copies the **current URL** and keeps sending the session cookie. It does not ask Web Flow to create a new flow execution. Hence both tabs can read and send requests based on the same saved state.

### 4.1. Two tabs do not get independent data copies just because the UI was duplicated

When a user edits an input in Tab A without submitting, that change lives only in Tab A's DOM. Tab B does not automatically see unsubmitted content. However, once Tab A submits, the data is bound into the server-side execution and produces the next state. Tab B still keeps the old URL/key, and when it sends a request, the server processes it according to the repository's semantics and the snapshot referenced by that key.

Thus there are two state layers:

- **Client state:** unsubmitted inputs, scroll position, form controls, per-tab history.
- **Server flow state:** objects in scopes, current state/snapshot, message context, and received flow data.

Do not assume one tab's client state automatically syncs to another tab; nor assume server state is cloned per tab.

### 4.2. Example of a two-tab conflict

~~~mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant R as Flow repository
    A->>R: POST event next with key K
    R-->>A: Processes snapshot K, returns next view/key K1
    Note over B: Tab B still keeps URL key K
    B->>R: POST event confirm with key K
    R-->>B: Outcome depends on whether snapshot K is still valid and repository policy
~~~

After Tab A transitions states, Tab B does not automatically change its URL to A's new key. When B sends its old request, possibilities include:

1. The repository still retains the old snapshot and allows restoring it; B continues from that historical state.
2. The snapshot was evicted or the execution ended; B receives an error that the execution/snapshot no longer exists.
3. The request is rejected because the event is invalid in the restored state or due to concurrency controls.
4. The system restores an old continuation and creates another history branch per the snapshot mechanism.

**Do not assert a single outcome across all applications.** Exact behavior depends on the `FlowExecutionRepository` type, snapshot policy, lock/concurrency handling, history configuration, and Web Flow version. Test against the real repository used in production.

## 5. Execution snapshots, continuations, and browser history

Web Flow supports continuing a flow across multiple HTTP requests and provides a mechanism to store execution state for history/back navigation. In a snapshot-based repository, a URL can point to a specific snapshot of an execution. When the flow changes state, a new continuation URL is emitted for the next state.

One way to visualize it:

~~~mermaid
flowchart LR
    K0["Key K0<br/>enterDetails"] --> K1["Key K1<br/>chooseService"]
    K1 --> K2["Key K2<br/>review"]
    K2 --> K3["Key K3<br/>completed"]
    K2 -. "Browser Back / old continuation" .-> K1
~~~

The diagram shows the conceptual history relationship; it does not guarantee every transition produces a key matching that notation or that every snapshot is kept forever. Repositories bound the number of executions/snapshots and can evict old history.

### 5.1. What do snapshots help with?

- Allow a flow to continue across new HTTP requests.
- Support returning to prior states within the retained history window.
- Keep flow data per execution instead of resending all data via query strings.
- Allow Web Flow to restore the corresponding state upon receiving a valid continuation key.

### 5.2. What do snapshots NOT guarantee?

- Do not create an independent execution for each duplicated tab.
- Do not synchronize URLs/keys across tabs.
- Do not lock business records or guarantee two confirmation requests cannot happen simultaneously.
- Do not guarantee every old key remains usable indefinitely.
- Do not replace service-layer authorization, validation, idempotency, or transactions.

### 5.3. History limits

The flow executor/repository can limit the number of stored executions and snapshots. When limits are exceeded, old snapshots may be evicted. Common XML namespace configuration is the `flow-execution-repository` element with execution/snapshot limit attributes; exact bean/API names must be checked against your version.

Illustrative configuration example:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="30"/>
</webflow:flow-executor>
~~~

The XML snippet above must be verified against your project's schema and active configuration; `5` and `30` are only examples, not default recommendations. Increasing snapshot limits can make sessions/repositories consume more memory, especially when `flowScope` holds large objects.

## 6. Creating an independent flow execution for a new tab

If a user wants to open **a new journey**, the application must send them to the **flow start URL**, not the continuation URL of the current execution.

Example when flow ID `booking` is mapped to `/booking`:

~~~html
<!-- Continue open flow: use the execution URL provided by Web Flow -->
<form method="post" th:action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_next">Continue</button>
</form>

<!-- Start a new flow execution -->
<a th:href="@{/booking}" target="_blank" rel="noopener">
    Open a new booking
</a>
~~~

The second link points to the flow start URL with no execution key. When the user opens the link, `FlowHandlerMapping` resolves the flow ID and `FlowExecutor` starts a new execution per application configuration. Both executions may still live inside **the same HTTP session**, yet each execution has its own draft and history.

### 6.1. Comparing the two ways of opening a tab

| Action | URL copied/opened | Expected result |
| --- | --- | --- |
| Duplicate tab from a running screen | Continuation URL with key | New tab references current execution/snapshot |
| Ctrl+L then paste current URL | Continuation URL with key | Still references that execution/snapshot |
| Open link `/booking` | Start URL without key | Creates a new execution per flow mapping |
| Click "Open new run" with `target="_blank"` | Start URL in new tab | New execution, same session if cookie is sent |
| Use receipt URL `/reservations/123` | Business resource URL | Reads persisted record, does not start a new flow |

### 6.2. Where should "Start a new journey" links be placed?

- On the completion page, so the user can start another booking.
- On dashboards or listing pages, where the user intentionally creates a new transaction.
- On expired execution error pages, to start a clean journey again.
- In a separate tab if the product allows working on multiple tasks in parallel.

Do not point a "Start new journey" link to `flowExecutionUrl`; that only resumes the old execution. If navigating within the same tab, a start URL link still creates a new execution, though the user will leave the old view. Consider whether to save drafts or provide a way back.

### 6.3. Should you try to auto-detect duplicated tabs?

Browsers do not send a standardized "this tab is a duplicate" identifier in HTTP requests. The server typically sees only cookies, URLs, headers, and bodies. A request with an old execution key could equally come from:

- A duplicated tab.
- A bookmark or saved user link.
- Browser Back/Forward.
- Refresh or retry.
- A request resent after a network error.

Therefore, **do not rely on guessing Duplicate tabs to decide transaction permissions or validity**. Flow and service design must tolerate repeated/stale requests per policy.

If the product genuinely needs to limit a user to one active execution, model that rule on the server using business status, expirations, and explicit locking/leasing. Never use a JavaScript tab ID as a security control; users can alter or omit it.

## 7. Scenario of two tabs using the same execution key

Suppose a service-booking flow has states:

~~~mermaid
stateDiagram-v2
    [*] --> search
    search --> choose: find
    choose --> review: next
    review --> completed: confirm
    completed --> [*]
~~~

The user finds service A, proceeds to `review`, then duplicates the tab:

| Time | Tab A | Tab B |
| --- | --- | --- |
| Initially | URL key K, state `review`, selected A | Not open yet |
| Duplicate | Still at K | Also opens URL K, referenced state is `review` |
| A clicks Confirm | Sends `confirm` event with K | Still keeps URL K |
| A receives result | May move to new key or end-state | Does not automatically receive A's new URL |
| B clicks Back/Confirm | Does not directly alter Tab A's DOM | Sends request based on old key/snapshot |

Tab B does not have an "independent copy" of the flow merely because it has its own DOM. Both requests point into related execution history. If snapshot K is still retained, B may restore the old state; if not, B may receive an expired execution error. If requests A and B run concurrently, repository locking may serialize or reject one request; verify against your configuration.

### 7.1. Two different users are not the same as two tabs

Two tabs in the same browser normally share a session cookie; two users with different sessions normally have different execution repositories/contexts. However:

- Same execution key with a **different session** does not mean the second user is allowed to access the first user's execution.
- If the repository is stored server-side in the session, the key cannot find the execution in the new session.
- If using a custom repository or distributed storage, ensure keys are bound to the proper conversation/session and principal.
- Every access to business data still requires authorization in the service.

Do not treat the execution key as a secret bearer token that replaces login. It is part of flow routing/restoration, not an access policy.

### 7.2. Can the draft fork?

With a continuation/snapshot repository, a request from an old key may restore an old snapshot if it is still valid. From the user's perspective, this can look like two branches starting from the same point. However, **do not design business logic assuming every repository allows forking**, or that every fork is completely isolated.

Treat snapshots as Web Flow's navigation/history mechanism, not independent versions of a business transaction. If you need to create two distinct bookings, open two new executions from the start URL so each draft has its own identity.

## 8. Browser Back, Forward, refresh, and repeated submit

Common browser actions do not share the same semantics:

| Action | Browser side | Web Flow side to watch |
| --- | --- | --- |
| Back button inside form | Sends `back` event if form has a dedicated button | Runs the defined transition |
| Browser Back | Goes to previous URL/snapshot in history | May restore old snapshot or hit expired key |
| Browser Forward | Reopens next URL in history if present | Snapshot may still exist or may have been evicted |
| Refresh GET view | Resends current GET URL | May re-render the corresponding snapshot/execution |
| Refresh POST page | Browser may prompt to resubmit | PRG reduces POST resends, but does not replace idempotency |
| Double-click submit | May send two requests close together | Repository and service must handle concurrency/retries |
| Duplicate tab | Copies URL/cookie | Can reuse execution key and same session |

### 8.1. PRG reduces but does not eliminate duplicate requests

Post/Redirect/Get transitions the browser from POST to GET after the flow pauses at a view-state. This helps with refreshing after submit: users normally reload the GET page instead of resending the POST form.

Even so, PRG does not protect against cases where:

- Two POST requests are both sent before the redirect completes.
- Another tab resends an old key.
- A client retries because it did not receive the response.
- The user opens the same continuation URL in another tab.
- An action already committed, yet the flow has not finished rendering the result.

Therefore, operations with side effects must be designed to be idempotent or have appropriate anti-duplication controls.

### 8.2. History policy and irreversible transitions

Web Flow supports history controls on transitions in supporting versions. For a sensitive operation or one that should not be revisited and re-executed, you can consider a history policy like `invalidate` according to your active schema/version. Yet this is strictly **flow history management**; it does not undo or protect transactions already written to the database.

If a user returns to an old snapshot after a booking was already confirmed, the service must still read the current booking status and reject an invalid confirmation command. Do not rely on deleting snapshots as the sole line of defense.

## 9. Preventing business operations from executing twice

Execution keys and idempotency keys serve two different purposes:

| Key | Used for | Should NOT be used for |
| --- | --- | --- |
| **Flow execution key** | Resuming a flow execution/snapshot | Preventing duplicate bookings or authenticating users |
| **Idempotency key** | Identifying a business command that may be resent | Navigating states/views |
| **Business ID** | Identifying a created booking | Identifying an open snapshot |
| **HTTP session ID** | Associating requests with a session | Serving as a unique key per tab |

### 9.1. Generating an idempotency key on the server

When starting a booking journey, the server generates a random request ID and keeps it in the draft of **that execution**:

~~~java
public class BookingDraft implements java.io.Serializable {
    private final String requestId = java.util.UUID.randomUUID().toString();
    public String getRequestId() {
        return requestId;
    }
}
~~~

If two tabs share one execution, they can reference this same draft and request ID. When sending duplicate confirmation commands, the service recognizes them as the same business request. If the user opens a new flow via the start URL, the new draft gets a new request ID, matching a new booking.

**Do not bind the request ID from the form.** If clients can alter the ID themselves, they can break idempotency or intentionally create multiple requests. The request ID must be generated, stored, and verified on the server.

### 9.2. Unique constraint in the database

A common approach is a unique constraint scoped by user and request ID:

~~~sql
ALTER TABLE reservation
ADD CONSTRAINT uq_reservation_user_request
UNIQUE (user_id, request_id);
~~~

Table/field names must be adapted to your schema. Database constraints are the final safeguard preventing two concurrent transactions from creating two records for the same command. Simply checking with a `SELECT` before `INSERT` is not enough because both transactions can read "does not exist yet."

### 9.3. Service pseudocode

~~~java
@Transactional
public ConfirmationReceipt confirm(ConfirmCommand command) {
    String userId = currentPrincipal.requireUserId();

    // If the same request already committed, return the existing receipt.
    var existing = reservationRepository
        .findByUserIdAndRequestId(userId, command.requestId());
    if (existing.isPresent()) {
        return existing.get().toReceipt();
    }

    // Check permissions, status, price, and capacity at commit time.
    var slot = slotRepository.findForUpdate(
        command.serviceId(), command.visitDate());
    validateCanReserve(userId, slot, command);

    // Create reservation with UNIQUE(user_id, request_id).
    return reservationRepository.save(
        createReservation(userId, slot, command)).toReceipt();
}
~~~

This is **Java-like pseudocode**; repositories, principal lookup, exceptions, and business methods must be provided by the application. To handle two concurrent requests with the same request ID, catch the unique conflict at an appropriate transaction boundary, roll back the losing transaction, and then read back the committed receipt. Do not continue using a transaction marked rollback-only.

### 9.4. Side effects outside the database

If confirm sends email, charges payment, or calls an external provider, a database transaction does not automatically make those side effects exactly-once. Use the provider's idempotency key if available, a transactional outbox, or compensating workflows; do not send a "success" email before knowing the transaction committed.

## 10. Concurrent requests and flow execution locking

Two tabs can send requests almost simultaneously. Separate two kinds of concurrency:

1. **Flow-layer concurrency:** two requests simultaneously resuming the same execution/snapshot.
2. **Business-layer concurrency:** two requests simultaneously trying to book a slot, update a record, or process payment.

The flow repository may have an execution locking mechanism to prevent two concurrent requests from mutating the same in-memory flow object. However, details of locking, snapshot restoration, and handling later-arriving requests depend on implementation/version. Even if the flow repository serializes requests, the service/database must still protect business invariants because:

- Multiple distinct executions may try to book the same slot.
- Another API/controller may invoke the same service.
- A retry request may arrive after the execution has already changed.
- External side effects are outside flow locks.

### 10.1. Illustrating two requests with the same key

~~~mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant Repo as Flow repository
    participant Service as Booking service
    participant DB as Database
    par Request A
        A->>Repo: POST confirm with key K
        Repo->>Service: Process event/action
        Service->>DB: Confirmation transaction
        DB-->>Service: Commit
        Service-->>Repo: Receipt
        Repo-->>A: Response/next key
    and Request B
        B->>Repo: POST confirm with key K
        Note over Repo: May wait on lock, restore snapshot,<br/>or reject per repository policy
        Repo-->>B: Result depends on key status
    end
~~~

The diagram does not guarantee Request B always waits or always errors. You must test your actual repository. What must be guaranteed is that **even if B is processed again, the service does not create a second booking**.

### 10.2. Avoid side-effecting actions in steps users can return to

States such as `search`, `choose`, and `review` should mainly read data or validate inputs. Do not submit payments, create bookings, deduct inventory, or send emails inside an action that history/refresh can re-run without idempotency protection.

An easy-to-control design:

~~~mermaid
stateDiagram-v2
    [*] --> search
    search --> choose: find
    choose --> review: next
    review --> confirmAction: confirm
    confirmAction --> completed: committed
    confirmAction --> review: rejected / needs consent
    completed --> [*]
~~~

`confirmAction` is where the transactional service is invoked. Even though the action is placed solely after the confirm event, the service must still be idempotent and check current status in the database.

### 10.3. Optimistic locking for edited data

If a flow keeps a draft based on an entity others can modify, consider a version field:

~~~java
@Entity
public class Booking {
    @Id
    private Long id;

    @Version
    private long version;
}
~~~

This is a JPA snippet; imports must match your application's Jakarta/Java EE generation. When one tab submits a stale version after another tab updated it, optimistic locking can detect the conflict. Error handling should ask the user to reload data; never silently overwrite newer changes with an old snapshot.

## 11. Sessions, login, and security when multiple tabs share a key

Same-origin tabs usually send the same session cookie. Therefore, duplicating a tab does not create a new identity, nor an independent login session.

### 11.1. The execution key is not an authentication credential

Never treat `execution=...` as proof the user is authorized to view a booking. On every sensitive operation:

- Obtain the principal from the current request's Spring Security context.
- Verify permissions on the specific booking/service/resource inside the service.
- Verify current status and business rules inside the transaction.
- Do not trust `userId`, `ownerId`, prices, or roles from hidden fields.
- Do not store passwords, access tokens, or authentication secrets in `flowScope`.

An old execution key URL sent after logging out and logging in with another account must be handled according to the current session/security policy. Even if the repository finds an execution, that still does not grant permission over the previous user's data.

### 11.2. CSRF and POST events

Events like `next`, `back`, `confirm`, and `cancel` are typically submitted via POST forms. If the application uses session cookies, enable appropriate Spring Security CSRF protection and ensure forms include the token. Duplicating a tab can copy HTML containing an old token; the token may still be valid or expired depending on the CSRF/repository mechanism. Never disable CSRF because a request carries an execution key.

### 11.3. Do not place sensitive data in URLs

Execution URLs can show up in:

- Browser history and bookmarks.
- Access logs, reverse proxy logs, tracing.
- `Referer` headers when navigating to another origin if policy permits.
- Screenshots or links shared by users.

Do not attach emails, phone numbers, access codes, secret values, or personal data to execution keys/query strings. Use HTTPS, configure an appropriate `Referrer-Policy`, and avoid logging raw URLs if queries could contain unnecessary data.

## 12. When an old execution key is no longer valid

A tab can sit open for hours before sending an event. Meanwhile, the session may expire, the execution may end, or old snapshots may be evicted.

### 12.1. Common causes

| Cause | What happens |
| --- | --- |
| HTTP session timeout | Session-backed repository no longer holds the execution |
| Flow already ended | Execution no longer accepts further events |
| Snapshot limit exceeded | Old continuations may be evicted |
| Application restart/deploy | In-memory repository may lose state |
| User logs out or switches accounts | Session/security context changed |
| Inconsistent distributed repository | Request hitting another node cannot find the snapshot |
| Truncated or edited URL | Key cannot be parsed/looked up properly |

Errors may surface via exceptions such as `NoSuchFlowExecutionException` or `FlowExecutionRestorationFailureException` depending on version and failure point. Handle them in an appropriate exception handler rather than relying on a single exception name for all cases.

### 12.2. UX when an old tab expires

Messages should clearly state the flow has expired and allow starting over:

~~~text
This operation session is no longer available.
If you already confirmed earlier, please check your reservations list.
If you have not confirmed yet, please start a new booking.
~~~

If a confirm operation may have committed while the response was lost, **look up by idempotency key or created booking before asking the user to submit a new request**. Do not automatically convert an old POST request into a new flow and re-run the action; doing so can trigger side effects a second time.

### 12.3. Restarting without losing business state

An expired flow execution can be recreated from scratch, while committed business data must remain in the database. Design:

1. Separate unconfirmed drafts from saved reservations.
2. Provide an endpoint to query booking status for authorized users.
3. Use the idempotency key to look up uncertain commit outcomes.
4. When resuming a draft after timeout is required, persist drafts durably with owner, expiry, and authorization; do not rely on flow snapshots indefinitely.

## 13. UI patterns to help users avoid using the wrong execution

A flow can present two clear actions:

~~~html
<!-- Continue the exact current execution -->
<form method="post" th:action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_next">Continue</button>
</form>

<!-- Start a new execution, optionally in another tab -->
<a th:href="@{/booking}" target="_blank" rel="noopener">
    Open a new booking in another tab
</a>
~~~

This is a UI snippet; the `/booking` endpoint must be mapped by `FlowHandlerMapping` to the corresponding flow ID. If the flow is mounted under a context path or custom `FlowUrlHandler`, use the actual URL generated by the application.

### 13.1. When should opening a new tab be allowed?

- The user needs to compare two services or book two separate appointments.
- Staff members handle multiple independent customers.
- The user wants to keep the current review page open while starting another booking.

In those cases, each new launch requires **a new execution and draft**, with its own request ID. Do not copy the current URL and expect Web Flow to automatically create an independent clone.

### 13.2. When should staying in the same tab be encouraged?

- Simple workflows that do not need two concurrent drafts.
- Users could easily confuse two bookings or two targets.
- Journeys containing irreversible operations where focus on one transaction is needed.

You can display a warning before leaving the page if unsaved data exists. Still, UI warnings only improve UX; the server must safely handle old keys and repeated requests.

### 13.3. Do not "lock tabs" with JavaScript as a security measure

JavaScript can warn users when they open another tab or leave a page, yet browsers do not provide a trustworthy tab identifier to the server. Users can disable scripts, send HTTP requests directly, or open external links. Do not use `localStorage`, `sessionStorage`, or `window.name` as proof of access rights or duplicate-booking protection.

If you need to cap active flows, enforce the rule on the server and communicate conflicts with clear messages; always keep transactions/idempotency for concurrent requests.

## 14. Structuring flows to tolerate old tabs

A flow can keep input data in `flowScope`, yet that data is only **one execution's draft**. When a user returns to an old snapshot or a tab submits a delayed event, decide which fields can be reused and which must be re-read from the server.

| Data type | Appropriate storage | When handling a request from an old key |
| --- | --- | --- |
| Search keywords | `flowScope` | Can be reused to re-run search results |
| User-chosen date | `flowScope` | Revalidate in case the date has expired |
| Selected `serviceId` | `flowScope` | Re-read service, check status/permissions |
| Displayed price | Quote DTO in flow | Reconcile with current price; do not trust old quotes forever |
| Owner/user identity | Spring Security context and service | Obtain principal from the current request |
| Remaining capacity | Database/catalog | Re-read at commit time |
| Confirmed booking | Database | Check status and idempotency |

Do not treat flow snapshots as a reliable replica of the database. A snapshot reflects flow state at one point in time; business data may have changed since then.

### 14.1. Place side effects after an explicit confirmation step

An easy-to-control flow can be structured as:

~~~xml
<view-state id="review" view="booking/review">
    <transition on="back" to="choose" bind="false"/>
    <transition on="confirm" to="commitBooking"/>
</view-state>

<action-state id="commitBooking">
    <evaluate expression="bookingActions.confirm(draft)"/>
    <transition on="success" to="completed"/>
    <transition on="unavailable" to="choose"/>
</action-state>
~~~

This is an illustrative snippet; it needs an action wrapper returning the proper outcomes and a transactional service. Placing the action after the `confirm` event makes the boundary clear, yet **does not guarantee the action runs only once** under duplicated tabs, retries, or old snapshots. Idempotency remains the service/database's responsibility.

### 14.2. When the user edits a choice in another tab

If two tabs truly share the same execution, one tab may submit draft changes while the other still displays old client data. When the second tab submits:

- Do not assume the form body reflects the latest draft.
- Revalidate required fields and current state rules.
- If stale data/conflicts are detected, show a message and ask the user to reload or start a new execution.
- Do not silently overwrite newer changes with values from an old form.

If business workflows require concurrent editing of a persisted record, use version fields/optimistic locking or a controlled update process. Flow snapshots are not a real-time collaborative synchronization mechanism.

## 15. Testing Duplicate tab and execution keys

To test properly, use the same browser session and perform real actions across two tabs. Unit testing an isolated service does not prove browser history behavior; testing a flow with a mock repository does not prove production snapshot retention.

### 15.1. Manual reproduction procedure

1. Log in and open the flow using its start URL, e.g. `/booking`.
2. Step forward once so the browser shows a continuation URL with an execution key.
3. Use the browser's Duplicate tab command.
4. Observe the URLs in both tabs; confirm they share the same continuation key at duplication time.
5. In Tab A, select a service or submit the `next` event; record the new URL/key after the response.
6. Without reloading Tab B, send an event from Tab B using its old URL/key.
7. Record the outcome: snapshot restored, request rejected, or execution gone.
8. Repeat with two near-concurrent requests (e.g., double-click or an HTTP test tool).
9. Inspect the database: no duplicate bookings, capacity not exceeded, final state consistent.
10. Open the start URL `/booking` in a third tab; verify it creates a new execution and an isolated draft.

Never use real customer data to test request replay or race conditions. Use dedicated test databases/accounts.

### 15.2. Minimum test matrix

| ID | Scenario | Outcome to verify |
| --- | --- | --- |
| B01 | First GET to start URL | New flow execution begins in initial state |
| B02 | Duplicate tab while in a view-state | New tab initially has the same continuation URL/key |
| B03 | Tab A submits and receives new key | Tab B's URL does not automatically change to follow A |
| B04 | Tab B sends event from old key while snapshot exists | Restoration/branching behavior matches repository |
| B05 | Tab B sends old key after snapshot is evicted | Expired execution error is handled gracefully |
| B06 | Two requests with same key run near concurrently | Lock/repository policy works without state corruption |
| B07 | Two tabs submit confirm with same request ID | Only one booking; retry receives same receipt |
| B08 | Two new executions have different request IDs | Can create two independent bookings if business rules allow |
| B09 | Browser Back after transition | Result matches snapshot/history policy |
| B10 | Refresh after redirected POST | Does not create a second side effect |
| B11 | Double-click confirm button | Idempotency protects the transaction |
| B12 | Logout in Tab A, send old key in Tab B | Permissions evaluated against current session/principal |
| B13 | Same key with different session cookie | Cannot access other session's execution if repository is session-scoped |
| B14 | Session timeout in Tab B | Displays restart/lookup guidance |
| B15 | Exceed snapshot retention limit | Old key exhibits expected behavior and is handled |
| B16 | Open start URL in a new tab | Creates a new execution, independent draft |
| B17 | Client tampers with `serviceId`/`ownerId` | Service authorization and validation reject invalid data |
| B18 | POST missing CSRF token | Spring Security blocks per policy |
| B19 | Commit succeeds but response is lost | Retry looks up existing booking via idempotency key |
| B20 | Multiple nodes handle same session/execution | Repository/session store stays consistent or errors cleanly |

### 15.3. Observing logs

To analyze two tabs, use a request correlation ID and structured logs including:

- Flow ID and state ID (if safely obtainable).
- Event/action outcome: success, stale, unavailable, expired.
- Business request ID in properly masked/hashed form.
- Processing duration and node instance.
- Transaction outcome: committed, rejected, conflict.

Do not log raw session IDs, CSRF tokens, access tokens, or full URLs if queries could contain sensitive data. Execution keys should also follow your system's logging policy; log only when genuinely needed and consider masking.

## 16. Common pitfalls and fixes

| Symptom | Possible cause | Fix direction |
| --- | --- | --- |
| Duplicate tab sees identical data | URL points to same execution key | Use start URL if independent journeys are needed |
| Tab A advances, Tab B stays on old URL | Each tab has its own URL history | Do not expect URLs to auto-sync; handle stale keys |
| Tab B reports flow execution does not exist | Snapshot/session expired or was evicted | Show message, allow restarting/looking up booking |
| Tab B reverts to old data | Old snapshot still retained by repository | Service re-reads business data and checks version |
| Two confirms create two bookings | Missing idempotency/unique constraint | Server-generated request ID, unique key, and transaction |
| Booking created despite user seeing error | Commit succeeded but response/flow failed | Look up by idempotency key; do not retry with new key |
| Two tabs overwrite each other | Sharing execution or stale entity | Separate executions, use optimistic locking/version |
| Start link resumes old flow | Link points to `flowExecutionUrl` | Use flow start URL without an execution key |
| Start link opens flow but loses old draft | User navigated away from old execution | Open start URL in new tab or warn before leaving |
| Logout yet old key still finds snapshot | Repository and session policies out of sync | Check session invalidation and service authorization |
| Only Node A finds execution | Repository/session not properly shared in cluster | Configure sticky sessions or suitable distributed repository |
| Browser Back re-invokes write operation | Action has non-idempotent side effect | Isolate commit and protect with idempotency/database |

### 16.1. Distinguishing execution errors from business errors

- **Execution error:** flow/snapshot not found, bad key, session expired. User needs to restart or recover the execution if supported.
- **Business error:** service sold out, booking already confirmed, user unauthorized. Execution may still be valid; flow should display a message and an appropriate next path.
- **Uncertain outcome:** database may have committed while response was lost. Before creating a new command, query by idempotency key.

Do not map every error to "flow expired." Distinguish them so you never ask a user to re-book an already successful booking.

## 17. Practice exercises

### Exercise A — prove two tabs share an execution key

Create a `booking` flow with two view-states `details` and `review`. Open `review`, duplicate the tab, and compare the URLs of both tabs. Send the `back` event from Tab A and then try continuing Tab B. Record states and exceptions according to your active repository.

**Pass when:** you can explain which URL/key was sent, which tab received a new response, and why the other tab did not auto-update.

### Exercise B — add a button to create a new execution

Add a `/booking` link with `target="_blank"` on the review page. Open the new tab and verify the flow registry creates a new execution, empty draft, and new request ID. Close the new tab and continue the old tab; verify neither execution loses the other's data.

**Pass when:** you distinguish sharing an HTTP session from having independent executions.

### Exercise C — prevent double confirm

Add a server-generated request ID to the draft. Create a unique constraint `(user_id, request_id)`. Send two near-concurrent confirm requests with the same key and verify only one reservation exists. Resend after simulating a lost first response; the service returns the old receipt.

**Pass when:** the race test runs against a real database or production-equivalent database integration, not just a mock repository.

### Exercise D — stale keys and snapshot retention

Adjust the snapshot limit in the test environment, perform multiple transitions, keep an old tab open, and submit a request from the aged key. Observe exceptions/responses, then build a user recovery path.

**Pass when:** no data leaks, no unintended new bookings are created, and there is a link to start a new flow.

### Exercise E — security on account switch

Open a flow as User A, duplicate the tab, log out in one tab and log in as User B. Send a request from the remaining tab. Verify the current principal, session lifecycle, and record permissions; do not rely on the execution key to grant access.

## 18. Implementation checklist

- [ ] Distinguish flow start URLs from continuation URLs.
- [ ] Forms in view-states use the execution URL provided by Web Flow.
- [ ] Links creating a new journey go to the start URL without carrying old execution keys.
- [ ] Never assume Duplicate tab creates an independent execution.
- [ ] Tested snapshot restoration and stale keys with the real repository.
- [ ] Verified execution/snapshot limits and their impact on session/memory.
- [ ] Critical business data is re-read from the service/database at commit time.
- [ ] Side-effecting actions are placed after an explicit confirmation event.
- [ ] Execution keys are never used for authentication/authorization.
- [ ] CSRF is protected on POST events.
- [ ] Services check principal, permissions, status, and version.
- [ ] Idempotency keys are generated server-side and never bound from the client.
- [ ] Database has appropriate unique constraints and concurrency-safe transactions.
- [ ] External side effects have idempotency/outbox or compensating mechanisms.
- [ ] Expired flows show a clear message and a path to start over.
- [ ] Committed bookings can be looked up independently of flow executions.
- [ ] Tests cover two tabs, concurrent requests, browser Back, refresh, and session timeout.
- [ ] Logs do not contain tokens, session IDs, or unnecessary personal data.

## 19. Self-check questions

**1. Does Duplicate tab automatically create a new flow execution?** No. If the copied URL contains a continuation key, the new tab can resume the same execution/snapshot.

**2. Do two tabs in the same session mean the same flow execution?** No. One session can hold multiple executions; check the execution key/URL.

**3. Which URL must be used to open a new flow?** Use the start URL mapped by `FlowHandlerMapping` to the flow ID, not a continuation URL containing an execution key.

**4. Why does Tab B still send the old key after Tab A advances a step?** Each tab has its own URL history; the server does not automatically update URLs in other tabs.

**5. Is a request from an old key always rejected?** No. The snapshot may still exist and be restored, or it may have been evicted; behavior depends on the repository/history policy and version.

**6. Does an execution key replace an idempotency key?** No. An execution key navigates the flow; an idempotency key identifies a repeatable business command.

**7. Does PRG prevent double-clicks or two tabs confirming together?** Not sufficiently. You need an idempotent service, transactions, and database constraints.

**8. Can you rely on JavaScript to know which tab is a duplicate?** You should not. The server does not receive a standardized, trustworthy tab identity from the browser.

**9. What if a flow expires while the booking might already have committed?** Look up by business ID/idempotency key before asking to issue a new command.

**10. Why must you test on a production-like repository?** Snapshot retention, locking, session storage, and clustering can make old-key behavior differ between simple tests and production.

## 20. References

1. [Spring Web Flow Reference Guide 3.0.2](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — Flow execution, continuation, flow execution repository, snapshot/history, executor, and repository configuration.
2. [Spring Web Flow API 3.0.2](https://docs.spring.io/spring-webflow/docs/3.0.2/api/) — `FlowExecutionKey`, `FlowExecutionRepository`, `FlowExecutionLock`, and related APIs.
3. [Spring Web Flow 2.5.1 Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — for comparing behavior in the Spring 5/Web Flow 2.5 line.
4. [Spring Web Flow 4.0.2 Reference Guide](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/) — for comparing the Spring 7/Web Flow 4 line.
5. [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — protecting POST forms that use session cookies.
6. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object-level authorization; combined with unique constraints and transactions at the data layer.

**Key takeaway:** Duplicate tab normally copies the continuation URL and cookies, so it can reuse **the same flow execution key**. To obtain an independent journey, open the flow using the **start URL** to create a new execution. Regardless of whether two tabs use the same or different executions, booking state must still be protected in the service/database via authorization checks, transactions, versioning, and idempotency; snapshots/history only support flow navigation and restoration.
