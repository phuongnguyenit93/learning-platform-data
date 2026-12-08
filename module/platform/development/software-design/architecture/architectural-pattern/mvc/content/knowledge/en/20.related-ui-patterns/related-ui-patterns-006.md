# Relationship Between MVC and Component-Based UI Architecture

MVC (Model–View–Controller) and component-based UI architecture address two related questions at different levels. MVC organizes how an application receives requests, coordinates business logic, and builds responses. Component architecture organizes the user interface into small building blocks with clear responsibilities, inputs, and interaction patterns. A web application can use MVC on the server and components in the browser at the same time.

For example, Spring MVC can receive `POST /orders`, invoke an application service, and return JSON or HTML. In the browser, React or Vue can break the checkout page into `OrderForm`, `AddressFields`, `OrderSummary`, and `SubmitButton`. The server-side Controller remains responsible for authenticating requests, checking permissions, and coordinating use cases; client-side components handle presentation, manage UI state, and emit interaction events.

Therefore, do not view a component as a miniature Controller or assume a component tree replaces all of MVC. The two approaches complement one another when data contracts, state ownership, and event flows are clearly defined.

## 1. Two Ways of Organizing at Two Levels

### 1.1. MVC Organizes Request Flow and Application Responsibilities

In an MVC web application:

- **Model** represents business state and rules, typically coordinated by application services.
- **View** presents data as HTML or another appropriate response format.
- **Controller** receives requests, validates boundary data, invokes use cases, and selects responses.

MVC separates how an application processes an operation from how that operation is presented. A use case can be invoked from an HTML Controller, an API Controller, or another adapter without putting business logic into the View.

### 1.2. Component Architecture Organizes the UI Tree

Component architecture splits the UI into composable pieces. Each component typically has:

- Presentation or UI structure.
- Inputs, often called props or parameters.
- Local state if the component needs to manage its own interactions.
- Events or callbacks to signal user intent.
- Lifecycle rules and composition of child components.

For example, an order detail page might be divided into `OrderPage`, `OrderHeader`, `OrderStatusBadge`, `OrderLineList`, `ShippingAddressCard`, and `CancelOrderDialog`. Each component focuses on a meaningful UI region.

### 1.3. Not a One-to-One Mapping

| MVC | Component-Based UI | Common Relationship |
|---|---|---|
| Controller | Page/container component or client-side controller | May coordinate a UI flow together, though server Controllers handle HTTP and server-side permissions |
| View | Component tree | A component tree is how a View is constructed; one View may consist of many components |
| Model | Domain data, application state, or client state | UI state may reflect part of the Model, but is not a trustworthy copy of the domain |
| Application service | API client or frontend service | Frontend services call endpoints; application services execute server-side use cases |
| View Model / DTO | Props and component data | DTO/View Model is the data contract; props are how data passes through the component tree |

A component can hold markup, state, and event handlers without becoming an entire MVC implementation. A frontend framework may supply a router, services, stores, or dependency injection, yet specific organization still depends on application architecture. React primarily provides a component model and does not impose a complete MVC architecture.

## 2. Patterns for Combining MVC and Component UI

There are three common implementation styles. Choosing among them depends on interactivity needs, SEO, UI complexity, and operational capacity.

### 2.1. Server-Rendered MVC with Template Fragments

The Controller processes requests and returns a View Model. The template engine renders HTML on the server. Layouts, fragments, partials, or template components are used to reuse UI pieces.

```mermaid
flowchart TD
    B[Browser] -->|HTTP request| C[Spring MVC Controller]
    C --> S[Application Service]
    S --> M[Domain Model / Repository]
    M --> S
    S --> V[View Model]
    V --> T[Template + layout + fragments]
    T -->|HTML| B
```

In this approach, components are typically template blocks rendered alongside the page, such as alert fragments, form fields, or pagination controls. Interactions usually trigger a new request, a redirect, or some supplemental JavaScript.

Thymeleaf fragment example:

```html
<!-- fragments/status.html -->
<span th:fragment="badge(label, kind)"
      th:class="|status-badge status-badge--${kind}|"
      th:text="${label}">
  Processing
</span>
```

Page using the fragment:

```html
<td>
  <div th:replace="~{fragments/status :: badge(
      ${order.statusLabel}, ${order.statusStyle})}"></div>
</td>
```

`statusStyle` should be mapped from an application-controlled set of values, never taking CSS class names directly from user input. The fragment receives prepared presentation data in the View Model; it does not query the database or decide business permissions itself.

**Best suited when:** pages are primarily content and forms, server HTML is desired, request/response flows are straightforward, and client-side interactivity is moderate.

### 2.2. MVC Backend with a Component-Based SPA Frontend

The server provides an API. Controllers receive HTTP requests, invoke application services, and return DTOs/JSON. The frontend is a separate component application managing the UI tree, client-side routes, and interaction state.

```mermaid
flowchart LR
    U[Browser]
    subgraph FE[Component-based frontend]
      P[Page component]
      F[Form / List / Dialog components]
      A[API client]
      P --> F
      P --> A
    end
    subgraph BE[MVC backend]
      C[REST Controller]
      S[Application Service]
      D[Domain Model]
      R[Repository]
      C --> S --> D
      S --> R
    end
    U --> P
    A -->|HTTP JSON| C
    C -->|DTO / error response| A
```

Here there are two trees of responsibility:

- The client-side component tree coordinates UI state, renders data, and emits events.
- The server-side MVC flow authenticates, authorizes, enforces invariants, persists data, and returns results.

Components must not treat client state as a trusted data source. For instance, displaying the "Cancel Order" button does not prove the user has permission to cancel. The server must re-verify permissions and order state on the request.

**Best suited when:** the UI has rich interactivity, multiple regions update independently, a desktop-like experience is desired, or multiple screens share components.

### 2.3. MVC with Server-Side Rendering and Hydration

Some applications render components to HTML on the server first, then hydrate on the client to attach event handlers and continue interactions. The backend can use MVC for routing and supplying data; the UI framework handles component rendering on both server and client.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as MVC Controller / SSR entry
    participant S as Application Service
    participant R as Component Renderer
    participant UI as Client UI runtime
    B->>C: GET /products/42
    C->>S: Load product page data
    S-->>C: Page DTO / View Model
    C->>R: Render component tree with data
    R-->>C: HTML + hydration data
    C-->>B: HTML response
    B->>UI: Parse HTML and load client bundle
    UI->>UI: Hydrate components and attach handlers
```

SSR can improve initial content display time and help crawlers, but increases requirements around the rendering environment, server/client data synchronization, and hydration handling. Avoid rendering mismatched markup between the two environments due to current timestamps, random values, locales, or inconsistent data.

**Best suited when:** initial populated HTML, SEO, or strong perceived performance is needed alongside client-side component interactivity.

## 3. Defining Responsibility Boundaries

When MVC and component UI coexist, define where each decision is made.

| Responsibility | Appropriate Owner | Example |
|---|---|---|
| Receiving HTTP requests and validating input | Server Controller / web boundary | Bind JSON, path variables, form fields |
| Access permissions and invariants | Server security, application service, Model | Can the user cancel the order? |
| Fetching and persisting data | Application service and repository | Read order, update status |
| Data contract over the network | API DTO / View Model | `OrderResponse`, `CancelOrderRequest` |
| Page structure and visual components | UI component tree or server template | Header, list, dialog, form field |
| Transient interaction state | Client-side component or state store | Open dialog, selected tab |
| Durable business state | Server Model and database | Order status, account balance |
| Navigation | Server router, client router, or combined | `/orders/42` |
| Error messages | Server emits codes/results; UI presents | Field error, global alert |

A useful rule is keeping decisions affecting correctness and security on the server. Components can hide buttons, run preliminary checks, and improve UX, yet the server remains the final verifier.

## 4. Data Flow, Props, and Events

Component trees typically pass data down from parent to child components via props, while events from child components bubble up to parents via callbacks or events. This keeps data flow traceable.

Example:

```mermaid
flowchart TD
    P[OrderPage: owns page state]
    P -->|order props| H[OrderHeader]
    P -->|lines props| L[OrderLineList]
    P -->|open / busy props| D[CancelOrderDialog]
    D -->|onConfirm event| P
    P -->|cancel command via API| API[MVC Controller]
    API --> S[Application Service]
    S --> DB[(Database)]
    API -->|result / error DTO| P
```

Child components do not need to know about repositories, databases, or entity structures. They receive prepared data and emit events expressing intent, such as `onCancelRequested(orderId)`.

### 4.1. React Component Example

```jsx
function CancelOrderButton({ disabled, onRequestCancel }) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onRequestCancel}
    >
      Cancel Order
    </button>
  );
}

function OrderActions({ order, onCancel }) {
  const canOfferCancel = order.status === "PENDING";

  if (!canOfferCancel) return null;

  return (
    <CancelOrderButton
      disabled={order.cancelPending}
      onRequestCancel={() => onCancel(order.id)}
    />
  );
}
```

This illustrates a presentation component. `canOfferCancel` only decides whether to display the action in the UI based on server-returned data. The cancel-order endpoint must still verify identity, ownership, and current state; clients cannot grant themselves permission by altering props.

### 4.2. State Ownership

Avoid storing the same state in multiple places without a synchronization rule. For instance, if both `OrderPage` and `CancelOrderDialog` keep their own copies of `order.status`, they may display conflicting values after a request finishes.

Identify:

- Which state serves only one component, such as dialog open/closed.
- Which state needs sharing within a UI region, such as filters and current page.
- Which server state needs refetching or updating after a mutation.
- Which data is merely a temporary cache that can become stale.

Lift state to the nearest common parent when multiple components need to share it; use a state store or query cache when the sharing scope is wide and clearly justified. Do not copy the entire domain model into a global client store if only one screen needs a slice of data.

## 5. Connecting API DTOs to Component Props

An API DTO is the network contract between frontend and backend. Props are the internal contract between parent and child components. The two contracts can be related, yet should not automatically share the exact same structure.

For example, the API returns:

```json
{
  "id": "42",
  "orderNumber": "ORD-1042",
  "status": "PENDING",
  "total": {
    "amount": "1250000.00",
    "currency": "VND"
  },
  "actions": {
    "cancelAllowed": true
  }
}
```

The frontend can map this into UI-specific props:

```ts
type OrderSummaryProps = {
  numberLabel: string;
  statusText: string;
  formattedTotal: string;
  showCancelAction: boolean;
};
```

A frontend mapper can format currency and status by locale. However, `showCancelAction` is solely a presentation hint. The server must still verify permissions and status upon receiving a cancel command.

### 5.1. Avoid Passing Entities Directly to Components

ORM entities often contain relationships, internal fields, and persistence details. Returning entities directly from APIs or passing them deep into the component tree couples the UI to the storage model. Use DTOs/View Models with only the required fields.

### 5.2. Modeling Null, Loading, and Empty States

Components need to know what state the data is in. `null`, an empty list, and unloaded data should not be treated as the same case.

An explicit state model might look like:

```ts
type LoadState<T> =
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "empty" }
  | { status: "error"; code: string; message: string };
```

In server-rendered MVC, similar states can be represented via View Models and template conditions. In an SPA, the page component typically coordinates this state and passes the necessary state down to child components.

## 6. Forms and Validation Across Both Architectures

Forms are where MVC and component UI collaborate most visibly. Components manage interactions like typing, immediate error display, and submit state. The server Controller binds the request, validates structure, and the application service checks business rules.

### 6.1. Client-Side Validation Improves Experience

Components can check email format, required fields, or length before sending a request. This helps users correct errors quickly without waiting for a round trip.

However, client-side validation can be bypassed or altered. The server must re-validate all input and enforce critical rules. Never treat component validation results as proof that a request is valid.

### 6.2. Server Returns Structured Errors

An API can return errors in a structured shape:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Please check your input.",
  "fieldErrors": [
    {
      "field": "shippingAddress",
      "code": "VALIDATION_REQUIRED",
      "message": "Shipping address cannot be blank."
    }
  ]
}
```

The form component can map `fieldErrors` to the matching fields and display `message`. The client should rely on stable `code` values for behavior rather than matching prose strings. For multilingual APIs, the server may return localized messages or return codes for a frontend message catalog; the contract should specify this clearly.

### 6.3. Submit State and Duplicate Requests

When the user clicks submit, the component can transition to a `submitting` state, disable the button, and show progress. On success, the page updates data or navigates; on error, the form preserves relevant inputs and shows errors.

Disabling a button only reduces accidental repeats from the UI. The server still needs safe duplicate-request handling for order creation, payment, or transfers, such as idempotency keys and data constraints.

## 7. Navigation and Route Splitting

Server-rendered MVC apps usually use server-side routing: each request navigates to a Controller and receives new HTML or a redirect. SPAs usually use a client router to swap page components without reloading the entire document; API requests still go to server-side Controllers.

| Aspect | Server MVC | Component SPA |
|---|---|---|
| Primary navigation | HTTP request/redirect | Client router and history |
| Data loading | Controller/query service before rendering | Page component or data loader calls API |
| Back/forward | Browser navigates documents or URLs | Router syncs URL and UI state |
| 404 | Server Controller/error route | Client not-found route, while API still has its own 404 |
| Access control | Server checks each request | UI may hide routes/actions; server still checks permissions |

In hybrid setups, agree on URLs and route ownership. One route might have the server return an HTML shell while the client router handles sub-routes; API routes need a clear namespace or convention to prevent collisions.

## 8. Security When Components Call an MVC Backend

Component architecture does not alter server-side security responsibilities.

- Do not trust `userId`, `role`, `ownerId`, price, or status sent by the client when the server must determine them.
- Check authorization on the server for every operation and resource.
- For cookie-based authentication, protect state-changing requests with CSRF tokens per security configuration.
- Configure CORS strictly for required origins; CORS does not replace authorization.
- Escape untrusted content when rendering HTML; do not use raw HTML rendering mechanisms without reliable sanitization.
- Do not embed secrets or access tokens in frontend bundles; anything in the browser can be inspected by users.
- Do not cache personalized responses under a key shared across users or tenants.

Hiding a component or action button is purely a UI decision. Users can still call endpoints directly with external tools. The server must reject unauthorized requests even when the UI hides the button.

## 9. Testing Components and MVC at Each Boundary

Testing should verify components and the MVC backend at appropriate layers.

| Layer | Target | Example |
|---|---|---|
| Component unit test | Props, events, and local state | Button calls `onCancel` when clicked; dialog closes on confirmed success |
| Component integration test | Multiple components collaborating | Form shows server error on the matching field |
| MVC slice test | Controller, binding, validation, status, and DTO | `MockMvc` verifies invalid request returns 400/422 |
| Service/domain test | Invariants and business permissions | Shipped order cannot be cancelled |
| API integration test | JSON contract and persistence | Response after save reflects updated state |
| E2E test | User flow across browser and server | Open order, click cancel, confirm, see updated status |

### 9.1. Testing Props and Events

Child components should be tested with concrete inputs. Verify rendered content, disabled states, and callbacks invoked upon user interaction. Avoid testing implementation details like hook names or internal state structures unless part of the component contract.

### 9.2. Testing Form Integration

You can mock the API client to return a `VALIDATION_FAILED` error, then assert that the form displays the error on the corresponding field. A separate backend test using `MockMvc` verifies that the Controller actually returns the expected error code and structure. Together, these tests verify both sides of the same contract.

### 9.3. Testing Authorization on the Server

An E2E test can verify that a button does not appear for an unauthorized user, but an API test sending a direct request is still required to verify the server returns 403 or 404 according to policy. Never conclude an endpoint is secure solely from UI component behavior.

## 10. Organizing Source Code When Combining MVC and Components

For template-based server MVC, Views can be organized by layouts, fragments, and features:

```text
src/main/
├── java/com/example/orders/
│   ├── web/OrderController.java
│   ├── application/OrderQueryService.java
│   └── domain/Order.java
└── resources/templates/
    ├── layout/main.html
    ├── fragments/
    │   ├── alert.html
    │   └── pagination.html
    └── orders/
        ├── list.html
        └── detail.html
```

For a separate component frontend, files can be grouped by feature:

```text
src/
├── app/
│   ├── router/
│   └── providers/
├── features/orders/
│   ├── api/ordersApi.ts
│   ├── pages/OrderDetailPage.tsx
│   ├── components/OrderSummary.tsx
│   ├── components/CancelOrderDialog.tsx
│   └── model/orderTypes.ts
└── shared/ui/
    ├── Button.tsx
    ├── Dialog.tsx
    └── FieldError.tsx
```

These illustrate layouts for two separate deployment artifacts. You do not need to force them into the same directory tree if server and frontend are managed as independent projects. What matters is keeping the API contract well managed and keeping components independent of backend persistence layers.

### 10.1. Shared UI and Feature Components

`shared/ui` fits generic components such as `Button`, `Dialog`, or `TextField` containing no order-specific rules. Feature components like `CancelOrderDialog` can understand order business states and language while still invoking callbacks or API clients across defined boundaries.

Do not place critical business logic inside shared UI component libraries. A `Button` should not decide whether a user may cancel an order; it merely renders disabled state and emits events based on props.

## 11. Performance and Maintainability

Components promote reuse, yet too many tiny components or fragmented state can make the UI tree hard to follow. Server-rendered MVC reduces client-side JavaScript, though it re-renders whole pages for some interactions. SPAs reduce full document navigation overhead, yet must manage bundles, API calls, caches, and state synchronization.

Key criteria to weigh:

- **Bundle size:** ship only necessary code; split by route or lazy load components where beneficial.
- **Render counts:** avoid unnecessary state changes and overly broad component-tree updates.
- **API request count:** batch appropriate data; avoid having every component fetch the same endpoint independently.
- **Server-state caching:** define staleness lifetimes and invalidation; never treat client cache as authoritative data.
- **SSR/hydration:** keep initial data and markup consistent between server and client.
- **Deployment complexity:** weigh running two runtimes, build pipelines, routing, and logging when separating frontend and backend.

Do not switch to an SPA just because components feel more modern. If pages are mainly forms and content, server-rendered MVC with fragments can be simpler. If the UI has many independent interactions and complex state, a dedicated component frontend can offer substantial benefits.

## 12. Common Mistakes

**Treating a component as a Controller.** Components typically manage UI interaction; server Controllers handle HTTP and invoke use cases. Mixing the two blurs security and business boundaries.

**Putting all business logic into components.** The UI may perform preliminary checks, yet rules affecting data integrity must execute in the server Model/application service.

**Passing ORM entities directly to components or JSON responses.** The UI becomes coupled to persistence and may receive extraneous data. Use DTOs/View Models.

**Letting child components fire uncontrolled API calls.** Components become hard to reuse and prone to duplicate requests. Establish data ownership in page/container components or a query layer.

**Splitting components too finely.** Deep component trees and prop drilling obscure data flow. Extract based on meaningful responsibilities and real contracts.

**Duplicating the same state across components.** Different UI regions can drift out of sync. Define a single state owner and pass data down.

**Believing hiding a button equals authorization.** Endpoints can still be called directly. The server must check authorization every time.

**Using one DTO across API, domain, and props.** Layers have distinct lifecycles and needs. Share structures only when contracts genuinely align and have a clear owner.

**Ignoring network errors and async states.** Components built only for the happy path cannot explain timeouts, retries, or validation errors. Model loading, empty, success, and error states.

**Choosing an SPA without needing complex interactivity.** A separate frontend adds routing, state, build, security, and operational work. Choose based on real requirements.

## 13. Choosing an Appropriate Model

| Need | Typically Suitable Approach |
|---|---|
| Content pages, forms, and simple navigation | Server MVC with templates and fragments |
| Multiple independently updating UI regions, rich interactivity | MVC backend + SPA component frontend |
| Need initial HTML, SEO, and post-load interactivity | MVC/API combined with SSR and hydration |
| Multiple clients such as web, mobile, and partner integrations | MVC/API backend with stable DTOs; each client owns its UI |
| Small team, straightforward product | Favor architectures with fewer operational moving parts and simpler deployment |

There is no single right model for every application. You can start with server MVC and make only one interactive UI region a component when the need arises. You can also adopt an SPA right away if product requirements demand rich client state. Keep server contracts clean so presentation can evolve without rewriting business logic.

## 14. Checklist for Designing MVC with Component UI

When designing a screen or feature, ask:

1. Which responsibilities does MVC handle on the server, and which does the component tree handle on the client?
2. Does each component represent a meaningful UI block with clear inputs?
3. Which parent component owns shared state and server state?
4. Do API payloads use stable DTOs/View Models without leaking internal entities?
5. Do components only emit intent, or are they executing critical business rules?
6. Is client validation re-checked on the server?
7. Does the server authenticate identity, verify permissions, and enforce invariants for every action?
8. Are loading, empty, success, validation error, business error, and network error states modeled?
9. Are API error codes and messages clear enough for components to map to the UI?
10. Do server and client routes follow clear, non-conflicting conventions?
11. Are CSRF, CORS, output escaping, and private data caching handled properly?
12. Are there tests covering components, MVC controllers, API contracts, and critical E2E flows?
13. Does SSR/hydration or an SPA deliver enough value to justify its operational cost?

## Conclusion

MVC and component-based UI architecture complement each other because they organize two different levels. MVC divides request handling, business logic, and response responsibilities; component architecture breaks the View into blocks with explicit inputs, state, and events. In server-rendered MVC, layouts and fragments enable UI reuse; in an SPA, the component tree consumes APIs exposed by an MVC backend; in SSR, components can render on the server and hydrate on the client. Whichever approach is chosen, the server must still own business decisions and security, while components focus on presentation and interaction. Clear DTO contracts, state ownership, event flows, and boundary-specific testing let both architectures work together without blurring responsibilities.
