# Distinguishing Business State and Presentation State

In the **MODEL_VIEW_CONTROLLER (MVC)** architecture, an application is organized to separate application state and rules, data presentation, and interaction reception and coordination. This module helps learners trace request flows, design data contracts, and handle forms, errors, security, and MVC testing in web applications. To maintain those boundaries, we must first distinguish two kinds of state that often appear together on the same screen: **business state** and **presentation state**.

An order detail page may display the status "Confirmed", a "Cancel order" button, an active "History" tab, and a message "Changes saved". These pieces of information appear together in the UI, but they do not share the same meaning. "Confirmed" reflects the real lifecycle of the order. The active tab only describes how the user is currently viewing the page. The success message only serves as feedback for an action that just occurred. Combining everything into one object or persisting them the same way easily introduces bugs in consistency, security, and testability.

## 1. The Two Concepts and Their Purposes

### Business State

**Business state** is the set of facts meaningful to the operation of the system and business objects. It answers questions such as: what stage is the order in, has the invoice been paid, is the account locked, or has the refund request been approved.

Business state typically has the following characteristics:

- Meaningful independently of any specific screen. An order remains in the confirmed state whether the user views it on a website, a mobile app, or a report.
- Changed by valid business actions. For example, an order transitions from `DRAFT` to `CONFIRMED` when confirmation conditions are met.
- Subject to domain rules and invariants. A paid order might not be cancellable through the standard flow.
- Usually needs to be persisted so subsequent requests, other users, or background processes can read the same result.
- Can affect authorization for subsequent actions, financial obligations, workflows, or data of other objects.

Business state typically resides in the domain model, is manipulated through an application or domain service layer, and is persisted through a repository. A database can store that state, but a database column alone does not fully define business rules. For instance, the column `status = 'PAID'` indicates the current value; the rule "a paid order cannot be cancelled directly" must be protected in business logic.

### Presentation State

**Presentation state** describes how data is organized, displayed, or interacted with in a specific UI context. It answers questions such as: which tab the user has open, which column the list is sorted by, what the current page number is, whether a content section is expanded, or which message the UI needs to display.

Examples of presentation state:

- Active tab: `DETAILS`, `HISTORY`, or `PAYMENTS`.
- Filters, search keywords, sort order, and page number of a list.
- Expanded or collapsed state of a content section.
- Values currently being typed in a form before the user submits it.
- Success messages, displayable error messages, status labels, and badge styles.
- Loading state, disabled state of a button, or empty state of a UI region.

Presentation state usually has a shorter lifecycle and depends on the screen, request, session, or device. Depending on requirements, it can be kept in the URL, request, session, browser memory, or a ViewModel created for the current render. Some UI preferences such as language, default page size, or light/dark mode may be persisted long-term per user profile. Being persisted long-term does not automatically turn a UI preference into business state; we must consider the meaning and rules governing that data.

### Quick Comparison

| Criterion | Business state | Presentation state |
|---|---|---|
| Primary question | What condition is the object or workflow in? | How is the user currently viewing or interacting? |
| Scope of meaning | Independent of a single screen | Tied to a presentation or interaction context |
| Where typically managed | Domain Model, application service, repository | ViewModel, request, URL, session, or browser-side state |
| Change rules | Domain rules, permissions, and business invariants | Navigation, display, and interaction behavior |
| Persistence | Usually requires durable storage | Usually temporary; may be saved for UX |
| Examples | Order confirmed, invoice paid | Active tab, active filter, success message |
| Consequence when wrong | Business data and workflows lose consistency | Confusing UI or broken user experience |

The two kinds of state are related but not interchangeable. The UI usually reads business state to decide what to present; UI interactions can send a request that changes business state. However, the fact that a user sees a button or changes a field on screen does not mean the business change has been accepted.

## 2. Where the Two Kinds of State Sit in MVC

In MVC, the **Model** represents the data and behavior that the application needs to manage. In a web application with a clear business domain, the Model part may include the domain model, application services, and data access components. The **View** is responsible for presenting data. The **Controller** receives requests, turns input data into appropriate calls, coordinates processing, and chooses the response result.

The important boundary lies not in class names, but in responsibilities:

- The domain model and business services protect business state and state transition rules.
- A ViewModel or presentation DTO packages prepared data for a specific View.
- The Controller translates between the HTTP protocol, input data, and application operations; the controller should not become the home for all business rules.
- The View displays data and captures interactions; it is not an authoritative source for confirming a business transaction.

Do not assume everything named `Model` is a database entity, or that all data sent to the View is business state. A ViewModel can contain both data read from the business domain and presentation state such as the active tab, a notice, or a flag deciding whether to display an action. A ViewModel is a data contract serving presentation; it does not become a domain object just because it contains business data.

## 3. Example: Order Detail Page

Suppose the system has an `Order` object with business states:

```java
enum OrderStatus {
    DRAFT,
    CONFIRMED,
    PAID,
    CANCELLED
}
```

An order can be confirmed, paid, or cancelled according to conditions defined by the business domain. These states must remain consistent whether requests arrive from the detail page, a mobile app API, or a background job.

Meanwhile, the detail page may need presentation data such as:

```java
// Example uses record, requiring Java 16 or later.
record OrderDetailViewModel(
    String orderNumber,
    String statusLabel,
    String statusBadgeStyle,
    boolean showCancelAction,
    String activeTab,
    String notice
) {}
```

`statusLabel` and `statusBadgeStyle` are how the UI expresses business state. `activeTab` and `notice` are presentation state. `showCancelAction` is a hint for the View on whether to display the action; it is not proof that a cancellation request will be accepted.

A mapper can convert domain data into a ViewModel:

```java
final class OrderDetailMapper {

    OrderDetailViewModel toViewModel(
            Order order,
            boolean userMayRequestCancellation,
            String activeTab,
            String notice) {

        String label = switch (order.getStatus()) {
            case DRAFT -> "Draft";
            case CONFIRMED -> "Confirmed";
            case PAID -> "Paid";
            case CANCELLED -> "Cancelled";
        };

        String badgeStyle = switch (order.getStatus()) {
            case DRAFT -> "neutral";
            case CONFIRMED -> "info";
            case PAID -> "success";
            case CANCELLED -> "muted";
        };

        boolean showCancelAction =
                userMayRequestCancellation
                && order.getStatus() != OrderStatus.PAID
                && order.getStatus() != OrderStatus.CANCELLED;

        return new OrderDetailViewModel(
                order.getNumber(),
                label,
                badgeStyle,
                showCancelAction,
                activeTab,
                notice
        );
    }
}
```

This snippet illustrates that one business value can be represented by multiple presentation fields. `OrderStatus.CONFIRMED` is mapped to the label "Confirmed" and badge style `info`. The label and badge style can change according to language or UI design without changing the order's state.

In practice, the condition for showing an action should be computed from permission policies and current state on the server side. If the View hides the cancel button, that is only a UX aid. When receiving a cancel request, the system must still verify permissions and business conditions again.

## 4. Flow of Reading and Changing State

### When Displaying a Page

When a user opens the detail page, the controller receives the order ID along with presentation parameters such as tab or subpage. The application queries the order, checks view permissions, and then the mapper creates the ViewModel for the View.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as OrderController
    participant Service as Application Service
    participant Repository as OrderRepository
    participant Mapper as ViewModel Mapper
    participant View as View

    User->>Browser: Open detail page, select History tab
    Browser->>Controller: GET /orders/42?tab=history
    Controller->>Service: Get order details and check permissions
    Service->>Repository: Find order 42
    Repository-->>Service: Order with business state
    Service-->>Controller: Permitted data
    Controller->>Mapper: Map Order + tab + notice
    Mapper-->>Controller: OrderDetailViewModel
    Controller->>View: Render ViewModel
    View-->>Browser: Rendered HTML
```

In this flow, `Order` supplies business data. `tab=history` is navigation/presentation state. The Mapper combines them to produce data for the View. Changing tabs does not alter the order's state and usually does not require writing a business transaction to the database.

### When the User Submits an Action

Suppose the user selects "Cancel order". The browser sends a request carrying the cancellation intent. The Controller parses the request and calls the application service. The service loads the current state, checks permissions, instructs the business object to perform the state transition, and persists the result within an appropriate transaction.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as OrderController
    participant Service as OrderApplicationService
    participant Order as Order
    participant Repository as OrderRepository

    User->>Browser: Select Cancel order
    Browser->>Controller: POST /orders/42/cancel
    Controller->>Service: cancel(orderId, currentUser)
    Service->>Repository: Read latest order
    Repository-->>Service: Current Order
    Service->>Service: Check permissions and policy
    Service->>Order: cancel()
    Order->>Order: Check state transition conditions
    Order-->>Service: CANCELLED state
    Service->>Repository: Save changes
    Repository-->>Service: Commit succeeded
    Service-->>Controller: Operation result
    Controller-->>Browser: Redirect to detail page
    Browser->>Controller: GET /orders/42
```

An action on the UI only produces a **request** for a business change. State only changes after the server validates the request, checks permissions, applies rules, and persists successfully. If the order is already paid or the user lacks permission to cancel, the service must reject the operation and return an appropriate result.

For applications using the Post/Redirect/Get pattern, the controller can redirect to the detail page after handling the POST. A short message such as "Order has been cancelled" can be passed via a flash attribute or equivalent mechanism. That message is presentation state; it does not replace the persisted `CANCELLED` state.

## 5. Handling Forms and Errors at the Right Boundary

Data entered by the user into a form is initially request data. It is not yet accepted business state. For example, a user submits a new shipping address. The application needs to distinguish at least three steps:

1. **Read and validate input format:** is a required field filled in, is the email properly formatted, is the quantity a positive number. Errors at this step are typically attached to form fields and displayed directly in the View.
2. **Check business rules:** is the address within the delivery area, is the order still allowed to change its address, does the quantity exceed inventory limits. These rules must be enforced on the server side in the appropriate business layer.
3. **Record changes:** only when all necessary conditions are satisfied does the application update business state and commit the transaction.

We can distinguish three error groups as follows:

| Error type | Example | Primary owner | Common presentation |
|---|---|---|---|
| Input data error | Missing full name, invalid email format | Request input binding/validation | Field-level error next to input |
| Business rule error | Order already paid so it cannot be cancelled | Domain Model or application service | Business notice, updated page state |
| Infrastructure error | Cannot connect to database | Infrastructure layer and app error handling | Generic error page or retryable message |

Error information placed into the ViewModel for display is presentation data. However, the decision of whether an operation is valid must come from server-side checks. Never rely on JavaScript marking a form valid or disabling a submit button to skip backend validation.

## 6. Where Should State Be Stored?

Do not decide storage location merely based on whether data appears on the screen. Ask what the data means, who needs to reuse it, how long it must live, and whether it affects business logic.

| Data type | Usually suitable storage | Reason |
|---|---|---|
| Order status, paid amount | Database via repository and transaction | Must be consistent across requests, users, and processes |
| Shareable/bookmarkable active tab | Query parameter in URL | Allows reloading or sharing the exact viewing context |
| List filter keywords | Query parameter or browser-side state | Depends on navigation UX and reload requirements |
| Expanded content section | UI memory or local storage | Usually serves only the device-local experience |
| Post-redirect notice | Short-lived flash/session | Only needs to survive across the next navigation |
| Preferred language or theme | User profile or browser-side setting | May persist across sessions, but is not order state |

These are common choices, not rigid rules. For example, filters might need to be saved in a profile if the product requires restoring preferences across multiple devices. Conversely, an active tab should not be saved in the order's database record if that choice has no meaning to other users.

A useful principle is to **store data where its lifecycle and scope match its meaning**. Business state must have a reliable source of truth. Presentation state can be reconstructed from the URL, request, or business data when needed; not every UI state needs to be persisted.

## 7. Security and Consistency

The boundary between the two kinds of state is also a security boundary. The browser lies outside the server's trust zone. Users can modify HTML, call endpoints directly, alter hidden inputs, or replay stale requests after data has changed.

Therefore:

- Do not trust `status`, `price`, `ownerId`, or permission-deciding fields sent from the browser. The server must read authoritative data and apply the corresponding rules.
- Do not treat `showCancelAction = false` in the ViewModel as endpoint protection. The cancel endpoint must independently authenticate the user and verify permissions on the resource.
- Do not allow the View to set business state directly by sending a string like `status=PAID`. Accept a meaningful command, such as `confirmOrder`, and let the service and domain model decide valid state transitions.
- Re-check current state when processing a command. A user might open a page while the order is `CONFIRMED`, but before they submit the cancel command, another process has already paid the order.
- For concurrent operations, use transactions and appropriate concurrency control mechanisms, such as optimistic locking with a version field, to avoid overwriting newer changes.
- For state-changing forms, apply platform-appropriate request protection, such as CSRF tokens for web apps using session cookies.

These checks protect business state even when presentation state is stale, tampered with, or produced by an invalid request.

## 8. Error-Prone Design Patterns

### Putting UI State into Business Entities

If an `Order` entity has fields like `selectedTab`, `isExpanded`, or `lastToastMessage`, the domain model becomes coupled to how a specific screen is constructed. These properties do not help determine whether an order is valid and generally should not be persisted with the entity. Move them to a ViewModel or UI management mechanism.

### Letting the UI Decide Business State

If the frontend switches a label from "Unpaid" to "Paid" immediately after the user clicks a button, the UI may display success even if the transaction is rejected or fails. Optimistic UI can be used for quick feedback, but there must be a mechanism to sync with the authoritative server result and roll back when the operation fails.

### Using Session as the Source of Truth for Business Logic

Sessions are suitable for holding temporary user data, but should not be the sole place storing order status, payments, or resource ownership. Sessions can expire, be created across multiple devices, or fall out of sync with background processes. Business data needs to be managed by the business layer and an appropriate data store.

### Putting All Rules in Controllers

A controller can check for missing request fields or perform type conversion. However, if the rule "cannot cancel a paid order" exists only inside one controller, another endpoint can accidentally bypass it. That rule needs to be protected in the business domain or a shared application service.

### Passing Entities Directly to the View

Passing an entire entity into a template can couple the View to the domain structure, accidentally trigger unneeded data relationships, or expose internal fields. A ViewModel explicitly selects which fields may be presented, how they are formatted, and what interaction data belongs to the page.

## 9. Testing Both Kinds of State

Distinguishing states properly helps choose the right test level:

| Area to test | What to verify | Appropriate test type |
|---|---|---|
| Domain Model | Valid state transitions, rejecting invalid transitions, preserving invariants | Unit test |
| Application service | Permission checks, repository coordination, transactions, and command results | Unit test or integration test |
| Mapper/ViewModel | Labels, display styles, tabs, notices, and presentation flags mapped accurately | Unit test |
| Controller | Reading requests, validation, calling the right service, returning appropriate view/redirect and status codes | MVC/controller test |
| Persistence integration | Business state saved and read back consistently | Integration test |
| UI flow | User sees accurate information, errors, and interactive states | Browser/end-to-end test |

For example, testing the order cancellation rule should invoke the domain model or application service to prove a paid order cannot be cancelled. A mapper test should verify that a `PAID` order is translated into the "Paid" label and hides the cancel action. These two tests verify different responsibilities; a UI test cannot replace domain rule tests.

## 10. Process for Determining Which State Category a Field Belongs To

When designing a new field, ask these questions in order:

1. **If the UI changes, does this value still have meaning?** If yes, it is likely business data. Payment status remains meaningful even if the application switches from a website to a mobile app.
2. **Does this value affect business decisions or actions?** If yes, it must be managed and checked on the server side in the appropriate business layer.
3. **Does it only describe how the user is currently viewing or interacting?** If yes, it is usually presentation state, such as a tab, filter, or expanded section.
4. **Who needs to reuse it and for how long?** The answer helps choose among URL, request, session, browser storage, user profile, or business database.
5. **Can the server derive this value from an authoritative source?** If yes, consider deriving it instead of storing duplicates. For example, the label "Paid" should be generated from `OrderStatus.PAID` rather than stored in a separate label column.

A concept may need representation across multiple layers, but each layer must have a clear role. For example, `OrderStatus` is the business value; `statusLabel` is the presentation; a `cancel` request is the user's intent; the command result determines the next business state.

## Conclusion

Business state describes the truth and lifecycle of objects in the system; presentation state describes how a UI context displays or supports user interaction with that truth. In MVC, the business layer is responsible for protecting rules and mutating business state, while the ViewModel and View are responsible for organizing data for the presentation experience. The Controller connects both sides via requests and processing results.

Keeping this boundary prevents business logic from depending on a single screen, stops the UI from becoming the source of truth, handles errors and permissions consistently, and enables testing each responsibility at the proper level.
