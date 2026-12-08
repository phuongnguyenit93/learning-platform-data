# Classifying Business State, Session State, and UI State

## 1. Why Does State Need to Be Classified?

An MVC application manages multiple types of state at the same time. An order details page may display the business state of the order (`PENDING`, `SHIPPED`), the user's session state (logged in, currently going through the checkout flow), and UI state (loading, active tab, selected filter).

These states may appear on the same screen, yet they differ in meaning, ownership, lifecycle, and storage location. If they are mixed into a single object or all stored in the session, the system easily runs into problems such as business data being lost when the session expires, the UI displaying stale information, or users being able to alter critical state simply by modifying browser-side data.

In MVC, three main groups should be distinguished:

- **Business State:** state that is meaningful to the operation of the system and protected by business rules, such as an order awaiting payment or already shipped.
- **Session State:** temporary information tied to a user's interaction session, such as a login session identifier or an incomplete multi-step form's progress.
- **UI State:** information serving how the screen is currently displayed and interacted with, such as the selected tab, an open filter panel, or loading data.

Proper classification helps determine storage location, synchronization strategy, authorization checks, and how state is restored when a new request arrives.

## 2. Comparing the Three State Groups

| Criterion | Business State | Session State | UI State |
|---|---|---|---|
| Meaning | Reflects business truth or progress | Maintains context across requests within an interaction session | Controls how the screen displays and responds |
| Owner | Business domain or aggregate | Session management mechanism and temporary use case | View or UI component |
| Lifecycle | Follows the lifecycle of the business object/process | Follows the session; may expire or end early | Follows the component, page, or interaction |
| Common storage | Database, event store, or authoritative business system | HTTP session, session store, or temporary store with TTL | Browser memory, component/store, URL, or local storage depending on needs |
| Source of truth | Server-side business system | Session store or configured authentication mechanism | Usually the client; some state is reconstructed from the server |
| Trust level | Enforced by business rules and permissions | Must be authenticated, bounded, and checked per user | Untrusted for security or business decisions |
| Examples | Order paid, account locked | User logged in, temporary checkout step | Open modal, current page, selected filter |

The three groups are not necessarily three completely physically separate kinds of data. A business state may be copied into a session or cache for fast reads, and the UI may hold a display copy of it. However, a copy does not automatically become the source of truth. It is necessary to know which component has authority to decide and update that value.

## 3. Business State

### 3.1. Characteristics

Business state describes which stage an object or process is currently in according to domain rules. It usually outlives a single request or a single login session.

Examples:

- Order: `DRAFT`, `PENDING_PAYMENT`, `PAID`, `SHIPPED`, `DELIVERED`, `CANCELLED`.
- Refund request: `REQUESTED`, `APPROVED`, `PROCESSING`, `COMPLETED`, `REJECTED`.
- Account: `ACTIVE`, `SUSPENDED`, `CLOSED`.
- Support ticket: `OPEN`, `IN_PROGRESS`, `RESOLVED`, `CLOSED`.

Business state affects which actions are permitted. For example, a delivered order may no longer be cancellable online; a suspended account cannot perform transactions; a completed refund request should not be processed again.

### 3.2. Who Is Allowed to Change It?

The Domain Model or domain policy needs to protect valid transitions. The Controller should not blindly assign state based on a field sent by the client.

For example, the following request is unsafe if bound directly to an entity:

```json
{
  "orderId": 42,
  "status": "PAID"
}
```

The client must not decide on its own that an order has been paid. Instead, the client submits an intent such as `confirmPayment` or the payment system sends a verified event. The Application Service orchestrates the use case; the Model checks the conditions and updates the state based on trusted results.

### 3.3. Modeling State Transitions

Not every state can transition to every other state. Represent valid transitions explicitly.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit
    PENDING_PAYMENT --> PAID: payment confirmed
    PENDING_PAYMENT --> CANCELLED: cancel allowed
    PAID --> SHIPPED: dispatch
    SHIPPED --> DELIVERED: delivery confirmed
    DRAFT --> CANCELLED: discard
    DELIVERED --> [*]
    CANCELLED --> [*]
```

This diagram is a simplified example. Real-world rules may add refunds, failed deliveries, payment expiration, or manual processing. Each transition should define:

- Which actions are allowed in the current state?
- Which user or system has permission to request the action?
- Which data preconditions must be satisfied?
- Which operations must be executed together within a transaction?
- Which events are emitted after a successful state transition?

Domain Model example:

```java
public enum OrderStatus {
    DRAFT,
    PENDING_PAYMENT,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}

public class Order {
    private OrderStatus status;

    public void markPaid(PaymentConfirmation confirmation) {
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new InvalidOrderTransitionException(status, "PAID");
        }
        if (!confirmation.isVerifiedFor(this)) {
            throw new InvalidPaymentConfirmationException();
        }
        status = OrderStatus.PAID;
    }

    public void ship() {
        if (status != OrderStatus.PAID) {
            throw new InvalidOrderTransitionException(status, "SHIPPED");
        }
        status = OrderStatus.SHIPPED;
    }
}
```

This example assumes `PaymentConfirmation` has already been verified by a payment adapter. The Model does not trust a `status` string sent by the browser; it receives proof or typed data from a trusted processing flow.

### 3.4. Persistence and Consistency

Business state is usually persisted durably so it still exists after the user closes the browser or the session expires. A database is the common source of truth; some systems use an event store or a dedicated business system.

When multiple requests modify the same object concurrently, it is necessary to guard against lost updates or state transitions based on stale information. Techniques may include:

- Optimistic locking with a version field.
- Pessimistic locking when locking within a transaction is needed.
- Conditional atomic updates, such as updating only when the current status is still `PENDING_PAYMENT`.
- Idempotency keys or safe handling of duplicate events.

Do not check state only in the UI and assume it is still valid when the user clicks a button. The server must load or verify the current state inside the use case itself.

## 4. Session State

### 4.1. Characteristics and Purpose

HTTP does not inherently remember previous requests. A session is an application-layer mechanism that links multiple requests belonging to the same interaction session. In web applications, the server typically creates a session and sends a session identifier via a cookie; subsequent requests send the cookie so the server can restore context.

Session state may contain:

- The session identifier and authentication information according to the framework's mechanism.
- Short-term contextual information such as locale or temporary UI preferences.
- Progress of an incomplete multi-step form.
- A temporary anonymous shopping cart, if the product defines its lifecycle as session-scoped.
- Navigation information or flash messages across a redirect.

The session should not become the sole storage location for business data that needs to persist long-term. For example, once an order has been created, the order must exist independently of the session that created it.

### 4.2. Session Lifecycle

```mermaid
flowchart TD
    A[Client sends first request] --> B[Server creates session]
    B --> C[Return session identifier cookie]
    C --> D[Client sends subsequent request with cookie]
    D --> E[Server restores session]
    E --> F[Read/update session data]
    F --> G{Logged out, expired, or revoked?}
    G -->|No| D
    G -->|Yes| H[Terminate and destroy session]
```

A session may end due to user logout, inactivity timeout, revocation after a security event, or operational policy. When a session expires, temporary data in the session may be lost; persisted business data must still be retained.

### 4.3. Example of Saving Multi-Step Form Progress

A registration flow may consist of contact information, an address, and a confirmation step. Before completion, data may be held temporarily in the session or in a draft store with a TTL.

```java
public class RegistrationDraft {
    private String email;
    private String displayName;
    private String deliveryAddress;

    public void updateAddress(String deliveryAddress) {
        this.deliveryAddress = deliveryAddress;
    }

    // Getters and methods to update other steps
}

@Controller
@SessionAttributes("registrationDraft")
public class RegistrationController {
    private final RegistrationApplicationService registrationService;

    public RegistrationController(
            RegistrationApplicationService registrationService) {
        this.registrationService = registrationService;
    }

    @ModelAttribute("registrationDraft")
    public RegistrationDraft createDraft() {
        return new RegistrationDraft();
    }

    @PostMapping("/registration/address")
    public String saveAddress(
            @Valid @ModelAttribute("addressForm") AddressForm form,
            BindingResult errors,
            @ModelAttribute("registrationDraft") RegistrationDraft draft,
            RedirectAttributes attributes) {
        if (errors.hasErrors()) {
            return "registration/address";
        }
        draft.updateAddress(form.deliveryAddress());
        attributes.addFlashAttribute("message", "Address saved temporarily.");
        return "redirect:/registration/review";
    }

    @PostMapping("/registration/complete")
    public String complete(
            @ModelAttribute("registrationDraft") RegistrationDraft draft,
            SessionStatus sessionStatus) {
        registrationService.complete(draft);
        sessionStatus.setComplete();
        return "redirect:/registration/done";
    }
}
```

This snippet illustrates a draft that can be updated in the session and calls `SessionStatus.setComplete()` after the use case finishes successfully. The types `AddressForm` and `RegistrationApplicationService` are simplified to focus on the session lifecycle. In a real application, you must clearly define how steps are merged, expiration time, how the draft is cleared after completion, and how multiple tabs are handled. Do not store JPA-managed entities or large objects in the session without a clear reason.

When the user confirms registration, the Application Service needs to re-validate the data and business rules before creating a persistent record. A session draft is only temporary data, not proof that the business process has completed.

### 4.4. Sessions and Authentication

A session can be tied to login state, but an arbitrary session attribute set by the application should not be treated on its own as proof of access rights. Use the framework's authentication and authorization mechanisms.

Important measures:

- Use random, unpredictable session identifiers and protect them over HTTPS.
- Configure `Secure`, `HttpOnly`, and `SameSite` cookie attributes appropriately.
- Rotate the session ID after authentication or privilege elevation to mitigate session fixation.
- Destroy or revoke the session on logout and when responding to security events.
- Do not store passwords, unnecessary access tokens, or plaintext sensitive data in the session.
- Enforce authorization checks per resource and action on the server side.
- Protect state-changing requests with CSRF protection when cookies are sent automatically.

## 5. UI State

### 5.1. Characteristics

UI state describes how a View or component is currently behaving. It typically has a short lifecycle and can change continuously as the user interacts without changing business state.

Examples:

- Whether the "Orders" or "Payment" tab is currently selected.
- Whether a confirmation modal is open or closed.
- Which status filter is currently applied.
- Current page and sort order of a table.
- `loading`, `success`, `empty`, or `error` state of a data region.
- Values the user is currently typing before submitting a form.
- An item in a list currently selected to view details.

UI state is commonly kept in component state, a client-side store, the URL query string, or local storage depending on needs. It does not need to be saved to the business database unless there is an explicit requirement for recovery or sharing.

### 5.2. Example of Component State

```typescript
type LoadState<T> =
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "empty" }
  | { status: "error"; message: string };

type OrderListUiState = {
  selectedStatus: "ALL" | "PENDING" | "SHIPPED";
  page: number;
  sortBy: "createdAt" | "total";
  detailsPanelOpen: boolean;
  result: LoadState<OrderSummary[]>;
};
```

The View uses this state to decide whether to display a spinner, data table, empty message, or error. `detailsPanelOpen` and `selectedStatus` are UI state. `OrderSummary.status` is business data returned by the server. Both types may appear together in a component, but they should not be confused.

A component can update UI state when the user opens a panel:

```typescript
function openDetails(state: OrderListUiState): OrderListUiState {
  return { ...state, detailsPanelOpen: true };
}
```

This change only controls the UI. It must not be used to assert that the user has permission to view the order; the API must still check permissions.

### 5.3. UI State That Can Live in the URL

Some state should be represented in the URL so it can be bookmarked, shared, or restored on page reload:

- Search keywords.
- Filters and sort order.
- Current page.
- Independently navigable tabs.

For example, `/orders?status=SHIPPED&page=2&sort=createdAt` describes how the list is viewed. Upon reloading the page, the client can restore the selections from the URL.

Do not put sensitive data, session identifiers, or secrets into the URL. URLs routinely appear in browser history, server logs, analytics, and can be shared.

## 6. One Screen Can Contain All Three State Groups

Example of a checkout screen:

| Information on Screen | State Group | Authoritative Source |
|---|---|---|
| Whether the order has been paid | Business | Order/Payment service and verified data |
| Temporary shipping address the user is entering | Session or draft state | Session/draft store after input validation |
| User is logged in | Session/authentication | Security context or identity provider |
| Current step of the wizard | UI state or session workflow depending on recovery requirements | Client store or session/draft store |
| "Pay" button is disabled because a request is in flight | UI state | Component state |
| Payment result confirmed by the payment gateway | Business | Verified payment provider and server-side system |

Illustrative interaction flow:

```mermaid
flowchart TD
    A[User opens checkout] --> B[Restore session and draft]
    B --> C[View renders current step]
    C --> D[User submits information]
    D --> E[Controller binds and validates]
    E --> F[Application Service checks business rules]
    F --> G[Domain Model updates state when valid]
    G --> H[Repository persists business state]
    H --> I[Response returns result]
    I --> J[View updates UI state]
```

When payment succeeds, only confirm the order status after the payment result has been authenticated according to the integration contract. A UI button changing to "Paid" or the browser receiving an untrusted callback is not enough to alter business state.

## 7. Choosing Where to Store State

The storage location should match the lifecycle and recovery requirements:

| Need | Suggested Storage | Reason |
|---|---|---|
| Order status, account, transaction | Database or authoritative business system | Requires durability, authorization checks, and consistency |
| Login identity and session context | Session store or managed token mechanism | Needs to link requests across the session lifetime |
| Multi-step draft needing recovery after closing the browser | Server-side draft store with TTL or persistent storage as required | Can be safely recovered and managed with expiration |
| Open tab, modal, hover, focus state | In-memory component state | Short-lived, no durability needed |
| Shareable filter, page, search keyword | URL query string | Bookmarkable and navigable via browser history |
| Long-lived UI preferences such as theme | User profile or local storage depending on scope | Can be restored across visits |

Do not pick a storage location solely based on framework convenience. Ask how long the data needs to exist, who needs to read it, whether it needs to be shared across devices, whether it is sensitive, and what happens when it expires.

## 8. Synchronizing State Between Client and Server

The client often keeps a copy of data so the UI stays responsive. That copy can become stale because another user updated the data or a background job changed the state.

Some synchronization principles:

- The server is the source of truth for business state.
- The UI may use optimistic updates for fast feedback, but must revert or refresh if the server rejects the change.
- Use version, ETag, or timestamp to detect changed data if the contract supports it.
- After critical operations, update the UI from the server-confirmed response.
- For continuously changing data, use polling, Server-Sent Events, or WebSocket as required; final state still needs server verification.
- Do not assume one tab's session or local storage is always synchronized with another tab.

For example, an optimistic update on a favorite button can flip the icon immediately, then send the request. If the server returns an error, the UI restores the old value and displays a message. For payments or fund transfers, do not display a completed state before the server confirms it.

## 9. Multiple Tabs, Multiple Devices, and Multi-Instance Applications

Session and UI state can run into race conditions:

- A user opens two tabs and edits the same draft.
- Two requests from the same session hit two different application instances.
- The session is revoked while a request is in flight.
- One device updates an order while another device still displays the old status.

In a multi-instance system, do not assume session data in one machine's memory will be available on another machine. A shared session store or appropriate routing mechanism can be used; fault tolerance and consistency must be evaluated.

For multi-tab drafts, a separate draft ID per flow can be used instead of a single session attribute that gets overwritten. For business updates, use optimistic locking or a conflict mechanism to prevent one tab from overwriting newer data from another tab.

Sticky sessions can keep a client's requests on the same instance, but they do not replace designing a resilient session store when an instance fails or redeploys.

## 10. Security and State Ownership

Classifying state is also a way to identify which data is trusted and who is allowed to modify it.

- Do not accept `businessStatus`, `role`, `ownerId`, or `isAdmin` from the client as authoritative values.
- Do not trust UI state or local storage data to make access control decisions.
- Do not treat a session identifier as data that can be placed in logs or URLs.
- Bind drafts to the appropriate user or session; check permissions when reading and completing the draft.
- Delete or expire temporary data according to policy, especially if it contains personal information.
- Use CSRF protection when sessions are authenticated via cookies and requests modify state.
- Enforce per-resource authorization on the server side, even if the UI already hides the action.

A valid session only proves that the request belongs to an authenticated session under the application's mechanism; it does not automatically prove the user is permitted to modify every order or account.

## 11. Testing State and Lifecycle

Each state group requires appropriate types of tests:

| Scope | Cases to Test | Expected Outcome |
|---|---|---|
| Business state | Valid and invalid state transitions | Only permitted transitions occur; invariants are preserved |
| Business state | Two concurrent update requests | Newer state is not overwritten and unintended duplicate processing does not occur |
| Session state | Subsequent request sends the correct session cookie | Session context is properly restored |
| Session state | Expiration, logout, or revocation | Session data is no longer usable; business data remains intact |
| Session state | Multiple tabs updating a draft | Clear merge rules or conflict detection exist |
| UI state | Loading, success, empty, and error | View renders the correct state for each outcome |
| UI state | Page reload or Back/Forward navigation | Restorable state is retrieved from the URL or chosen source |
| Security | Client tampers with status or permission fields | Server rejects or ignores unauthorized data |
| Integration | Session expires mid-flow | User is prompted to re-authenticate; operation leaves no partial corrupt data |

Unit tests for the Domain Model do not require starting a web server. Session tests need to verify cookies and session lifecycle. UI tests need to verify rendering and interactions. Integration tests verify the boundaries working together.

## 12. Common Design Mistakes

1. **Storing business state exclusively in the session:** when the session expires, critical data can be lost.
2. **Letting the client send the final state:** users can tamper with the request to bypass state transition rules.
3. **Putting UI state into the Domain Model:** attributes like `modalOpen` or `activeTab` pollute the business model.
4. **Using the session for everything:** the session bloats, becomes hard to scale across instances, and easily retains sensitive data too long.
5. **Treating UI state as the source of truth:** the UI may display stale state or be tampered with by the user.
6. **Not handling multiple tabs:** one workflow can overwrite another's draft.
7. **Not defining expiration for temporary data:** drafts and session data persist longer than necessary.
8. **Optimistic sync without rollback:** the UI reports success even though the server rejected or failed the request.
9. **Not protecting concurrent state transitions:** two requests can both pass checks based on stale state.

## 13. Process for Classifying a New State

When adding a new state field, answer in order:

1. Does it describe business truth, session context, or presentation behavior?
2. Which component has authority to decide the value?
3. How long does the value need to persist?
4. Does it need to be restored after closing the browser, logging out, or restarting the server?
5. Does it need to be shared across tabs, devices, or other users?
6. Is the data sensitive or does it affect access permissions?
7. What happens if the value is stale, tampered with, or lost?
8. At which layer do transitions, expiration, synchronization, or authorization need to be tested?

For example, `order.status` is business state; `checkoutDraftId` may belong to session/workflow; `isPaymentDialogOpen` is UI state. If you want users to resume checkout after several days or on another device, the draft may need to become a persistent resource with clear ownership and expiration, rather than living only in an HTTP session.

## 14. Conclusion

Business state, session state, and UI state serve three distinct purposes. Business State reflects progress meaningful to the business domain and must be protected and persisted according to the resource's lifecycle. Session State maintains temporary context across requests and can expire. UI State controls how the View renders and interacts, typically living within the scope of a component or page.

Determine the source of truth, owner, lifecycle, and security requirements before choosing a storage location. The server must validate all business changes; the session should hold only necessary context; UI state must not be used as proof of authorization or transaction outcomes. Properly separating these three groups makes an MVC application easier to scale, recover, and test.
