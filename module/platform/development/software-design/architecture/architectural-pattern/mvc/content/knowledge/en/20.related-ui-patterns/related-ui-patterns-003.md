# Comparing MVC and MVVM by Presentation State and Data Binding

Both MVC and MVVM help separate the user interface from business logic, but they organize interaction handling and presentation state in different ways. In MVC, the Controller receives user actions, coordinates processing, and decides the response or next View. In MVVM, the ViewModel holds presentation state and exposes actions for the View to bind to; a data-binding mechanism synchronizes state between the View and the ViewModel.

This difference is especially clear when a UI has rich local state: forms being edited, filters, tab selections, loading states, field-level errors, disabled buttons, or asynchronously updated data. MVC tends to make the request and response flow explicit in the Controller; MVVM tends to make UI state and the relationship between that state and View elements explicit.

In web applications following Model–View–Controller, the Controller typically sits at the HTTP boundary and invokes application services. MVVM commonly appears on the client side or in UI frameworks with data binding. Both approaches can coexist: the backend uses MVC to serve HTML/APIs, while the frontend uses a ViewModel to manage interactive screen state.

## 1. Reviewing MVC and MVVM

### 1.1. MVC: Model–View–Controller

MVC separates the UI into three roles:

- **Model:** the data and state that the application needs to represent. Depending on the MVC variant, the Model may be a domain model, an application model, or data prepared for the View.
- **View:** presents data and provides interaction points such as buttons, forms, and links.
- **Controller:** receives actions or requests, invokes processing, updates the Model or prepares data, and selects the appropriate View or response.

In server-side web MVC, the flow is typically:

1. The browser sends an HTTP request.
2. The Controller binds and validates input data.
3. The Controller invokes an application service.
4. The result is transformed into a Model/ViewModel.
5. The Controller selects a View name or response DTO.
6. The ViewResolver and template engine generate HTML, or the framework serializes JSON.
7. The browser receives the response.

The Controller is where interaction is coordinated at the protocol boundary. It should not contain all business rules or execute persistence queries directly.

### 1.2. MVVM: Model–View–ViewModel

MVVM keeps the Model and View but replaces the Controller with a ViewModel:

- **Model:** application data and rules, usually coming from domain/application services or an API.
- **View:** the UI declaring how state is displayed and how user actions are forwarded to the ViewModel.
- **ViewModel:** a state model dedicated to the View. It provides observable data, derived properties, loading/error states, and commands (actions) that the View can invoke.

A ViewModel is not an Entity, nor is it necessarily an API DTO. It is an adaptation layer between application data and the screen's interactive needs.

For example, an order detail page ViewModel might provide:

- `orderNumber`, `statusLabel`, `totalText`.
- `isLoading`, `loadError`, `saveError`.
- `canCancel`, computed from known state and permissions.
- `cancelCommand`, an action requesting order cancellation.
- `refreshCommand`, an action reloading data.

The View binds to these properties and commands. When the ViewModel changes state, binding updates the relevant UI parts.

### 1.3. Core Difference

MVC emphasizes **coordinating actions and selecting responses**. MVVM emphasizes **modeling presentation state and data binding**.

This does not mean MVC lacks state or MVVM lacks coordination. MVC can still use a presentation model/ViewModel and data binding; MVVM still needs to handle events and call services. The difference lies in the central role each pattern uses to structure interaction.

## 2. Interaction Flow Diagrams

### 2.1. MVC Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant V as View
    participant C as Controller
    participant A as Application Service
    participant M as Model / View Data

    U->>V: Click Cancel Order button
    V->>C: POST /orders/42/cancel
    C->>C: Bind and validate request
    C->>A: CancelOrderCommand
    A->>M: Check and update business state
    M-->>A: Result
    A-->>C: CancelResult
    C->>C: Select View or redirect
    C-->>V: 303 Redirect / response
~~~

In server-side MVC, an action usually goes through a new HTTP request. The Controller receives the request, invokes the use case, and decides the response. If Post/Redirect/Get is used, the browser then sends a GET to retrieve the updated page.

### 2.2. MVVM Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant V as View
    participant VM as ViewModel
    participant A as Application API / Service
    participant M as Model

    VM->>A: Load order details
    A->>M: Read data
    M-->>A: Order detail
    A-->>VM: DTO
    VM->>VM: Update observable state
    VM-->>V: Binding updates content

    U->>V: Click Cancel Order button
    V->>VM: cancelCommand()
    VM->>VM: Check UI state
    VM->>A: Send cancel request
    A->>M: Execute business rules
    M-->>A: Result
    A-->>VM: Success / Error
    VM->>VM: Update state
    VM-->>V: Binding updates button, label, and message
~~~

MVVM usually keeps the current page and updates part of the UI when observable state changes. However, requests to the backend must still be authenticated and validated on the server. The ViewModel only coordinates client state, not the authoritative source of business logic.

## 3. Comparing Responsibilities and Presentation State

| Aspect | MVC | MVVM |
|---|---|---|
| Primary coordinator | Controller | ViewModel |
| View role | Displays Model and sends actions to Controller | Binds to ViewModel state/commands |
| UI state | Can live in Model, form object, session, or JavaScript depending on architecture | Usually centralized in ViewModel |
| UI updates | Controller returns View/response; may re-render page or update client | Binding observes changes and updates View |
| Data binding | Can use form binding or template binding | Core mechanism, typically with observable state |
| User actions | Events/requests received by Controller | Commands or methods on ViewModel |
| Testing | Controller, Model mapping, View selection, HTTP response | State transitions, commands, computed properties, binding |
| Best suited for | Server-rendered pages, clear request/response, traditional forms | Highly interactive UIs, rich local state |
| Risks | Bloated Controller or View containing logic | Bloated ViewModel, hard-to-trace two-way binding |

Do not choose solely based on class count. An MVC application can use ViewModels and reactive binding; an MVVM application still needs a controller/router or backend MVC. Choose the pattern based on how state and interaction are actually managed.

## 4. What Does Presentation State Include?

Presentation state is the information the View needs to know what to display and what to allow the user to do at the current moment.

Example with an order detail screen:

| State Category | Examples | Authoritative Source |
|---|---|---|
| Business data | Order number, status, total amount | Backend/domain |
| Loading state | Loading, loaded, load failed | ViewModel or page state |
| Form state | Current input values, field errors | Client form state / ViewModel |
| Navigation state | Active tab, filters, current page | UI state |
| Operation state | Sending cancel request, action succeeded | ViewModel; final result confirmed by server |
| Display permissions | Whether to show cancel button | Server provides permission data; server still checks on execution |

### 4.1. Distinguishing Domain State from UI State

Domain state is state with business meaning: an order is awaiting payment, paid, shipped, or cancelled. UI state is state supporting interaction: which tab is open, whether a dialog is shown, whether a form is dirty, or whether a page is loading.

Do not place UI state into the domain just because it needs to live in an object. For example, `isDialogOpen` is not a property of an order; it belongs in a ViewModel or component state.

Conversely, do not store domain state solely on the client and treat it as authoritative. When a user sends a cancel action, the server must load or check the current order status and decide whether cancellation is allowed.

### 4.2. Who Owns State?

A helpful rule of thumb:

- The backend owns business data and business rules.
- The ViewModel owns the screen's presentation state.
- The View owns structure and rendering.
- The MVC Controller coordinates requests/responses at the web boundary.
- A form may hold the user's draft input, but that draft does not become business data until the server accepts it.

When the same value is copied to multiple places, you must define which source is authoritative and how synchronization works. Otherwise, the UI may display stale data or overwrite newer changes.

## 5. Data Binding in MVVM

Data binding connects View properties with ViewModel data or actions. Binding can update the UI when state changes and forward user actions back to the ViewModel.

### 5.1. One-way Binding

One-way binding passes data from the ViewModel to the View:

~~~text
ViewModel.statusLabel  --->  View.statusText
~~~

When `statusLabel` changes, the View displays the new label. The user does not edit this label directly through an input control.

Suitable for:

- Status labels.
- Formatted totals.
- Success/error messages.
- Button enabled/executable state.
- Read-only data.

### 5.2. Two-way Binding

Two-way binding synchronizes values in both directions:

~~~text
ViewModel.searchText  <---->  View.searchInput
~~~

When the user types, the ViewModel receives the new value; when the ViewModel changes the value, the input is updated.

Suitable for certain input fields such as search keywords, selections, or form values. However, two-way binding does not mean the client is permitted to update domain objects directly. Entered values remain a draft and require validation, confirmation, and sending a command to the backend.

### 5.3. Event/Command Binding

The View can bind actions to ViewModel commands:

~~~text
View.cancelButton  --->  ViewModel.cancelCommand
~~~

A command can have a `canExecute` state or similar property so the View knows whether to enable the button. This state only assists UX; the server must still verify permissions and business state.

### 5.4. Binding Does Not Replace Business Rules

Do not place the rule "a shipped order cannot be cancelled" solely inside a binding expression. The ViewModel can compute `canCancel` to hide or disable the button, but the application service/domain must re-check it when receiving the command.

Binding describes how data and UI stay synchronized. It is not an authorization, transaction, or data-protection mechanism.

## 6. Server-Side MVC Example with Spring MVC

In server-side MVC, the Controller receives the request, invokes the use case, puts a ViewModel into the Model, and selects a template. Forms typically submit a new HTTP request.

### 6.1. ViewModel for the Page

~~~java
public record OrderPageView(
    UUID id,
    String orderNumber,
    String statusLabel,
    String totalText,
    boolean canCancel
) {}
~~~

This is presentation data for the page, not a JPA Entity. It can be created by a mapper from the application result.

### 6.2. Controller Selects the View

~~~java
@Controller
@RequestMapping("/orders")
public class OrderPageController {

    private final GetOrderDetailUseCase getOrderDetail;
    private final CancelOrderUseCase cancelOrder;
    private final OrderPageMapper mapper;

    public OrderPageController(
            GetOrderDetailUseCase getOrderDetail,
            CancelOrderUseCase cancelOrder,
            OrderPageMapper mapper) {
        this.getOrderDetail = getOrderDetail;
        this.cancelOrder = cancelOrder;
        this.mapper = mapper;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        OrderDetail result = getOrderDetail.handle(new OrderId(id));
        model.addAttribute("order", mapper.toView(result));
        return "orders/detail";
    }

    @PostMapping("/{id}/cancel")
    public String cancel(
            @PathVariable UUID id,
            RedirectAttributes redirectAttributes) {
        cancelOrder.handle(new CancelOrderCommand(new OrderId(id)));
        redirectAttributes.addFlashAttribute(
            "notice", "Cancellation request submitted."
        );
        return "redirect:/orders/" + id;
    }
}
~~~

The Controller clearly shows the routes, invoked use cases, and selected View/redirect. In a real application, the user's identity should be obtained from the security context and passed into the command; the example omits that to focus on the MVC pattern.

### 6.3. View Renders Data

The template can bind properties of the `order` object to HTML elements, such as displaying `orderNumber`, `statusLabel`, and `totalText`. A cancel-order form is rendered only when `canCancel` is true. With Spring Security and Thymeleaf integration, a CSRF token can be added to the form according to the corresponding configuration.

The template displays the ViewModel. It does not decide cancellation rules itself; it only presents capabilities provided by the backend.

### 6.4. Characteristics of State in Traditional MVC

In server-side MVC, each form submission typically creates a new request and the server re-renders the page or redirects. A form object can hold input data and `BindingResult` holds validation errors. State such as the active tab or open dialog can be managed by JavaScript on the client.

This approach fits when interaction is primarily request/response, navigation between pages is clear, and most state is reloaded from the server. It also simplifies creating bookmarkable or shareable URLs.

## 7. Client-Side MVVM Example

For highly interactive UIs, a ViewModel can manage local state and call APIs. The following example uses reactive-style TypeScript; it illustrates MVVM roles without depending on a specific binding framework.

### 7.1. ViewModel Manages State and Commands

~~~typescript
type OrderStatus = "PENDING" | "PAID" | "SHIPPED" | "CANCELLED";

type OrderDetail = {
  id: string;
  orderNumber: string;
  status: OrderStatus;
  totalText: string;
  canCancel: boolean;
};

type OrderApi = {
  getOrder(id: string): Promise<OrderDetail>;
  cancelOrder(id: string): Promise<void>;
};

class OrderDetailViewModel {
  order: OrderDetail | null = null;
  isLoading = false;
  isCancelling = false;
  loadError: string | null = null;
  actionError: string | null = null;
  notice: string | null = null;

  constructor(
    private readonly api: OrderApi,
    private readonly orderId: string
  ) {}

  get canCancel(): boolean {
    return this.order?.canCancel === true
      && !this.isLoading
      && !this.isCancelling;
  }

  async load(): Promise<void> {
    this.isLoading = true;
    this.loadError = null;

    try {
      this.order = await this.api.getOrder(this.orderId);
    } catch {
      this.loadError = "Unable to load order details.";
    } finally {
      this.isLoading = false;
    }
  }

  async cancelCommand(): Promise<void> {
    if (!this.canCancel) return;

    this.isCancelling = true;
    this.actionError = null;
    this.notice = null;

    try {
      await this.api.cancelOrder(this.orderId);
      this.notice = "Cancellation request accepted.";
      await this.load();
    } catch {
      this.actionError = "Cannot cancel order in its current state.";
    } finally {
      this.isCancelling = false;
    }
  }
}
~~~

This is structural illustrative code. In a real reactive framework, fields need to be wrapped with observable/ref/reactive primitives so binding detects changes. If you just use a plain JavaScript class without an observation mechanism, the View will not update automatically when properties change.

The ViewModel holds state and commands; it does not access the database directly or decide business rules. The API is an adapter to the backend. `canCancel` helps control button state, while the server still checks cancellation conditions when receiving the request.

### 7.2. View Binds to State

UI pseudocode:

~~~html
<section>
  <p data-bind="visible: isLoading">Loading...</p>
  <p data-bind="text: loadError"></p>

  <h1 data-bind="text: order.orderNumber"></h1>
  <p data-bind="text: order.status"></p>
  <p data-bind="text: order.totalText"></p>

  <button
    data-bind="click: cancelCommand, enable: canCancel">
    Cancel Order
  </button>

  <p data-bind="text: notice"></p>
  <p data-bind="text: actionError"></p>
</section>
~~~

The `data-bind` syntax only illustrates the binding style, not standalone working HTML. A specific MVVM framework defines the syntax and how observables are created. The takeaway is that the View declares bindings; state logic and actions live in the ViewModel.

### 7.3. Updating Part of the UI

After `isCancelling` turns `true`, the View can disable the button and show a processing state. When the API returns a result, the ViewModel updates `notice`, `actionError`, or order data. Binding updates only the regions that depend on that state.

There is no need to reload the entire page if the experience calls for in-place feedback. However, the latest business data must still be fetched from the server or updated from a reliable response.

## 8. Handling Forms and Validation

Both MVC and MVVM must distinguish UI validation from authoritative server validation.

### 8.1. MVC

In Spring MVC:

- The request is bound to a form DTO.
- Bean Validation checks structure and constraints.
- `BindingResult` holds field-level errors.
- The Controller returns the form View if there are errors.
- The service/domain checks business rules before writing.

For example, if the user enters a quantity of 0, the Controller can return the form with an error on the `quantity` field without invoking the create-order use case.

### 8.2. MVVM

The ViewModel can validate immediately as the user types:

- Required fields have values.
- Email has a valid format.
- Quantity falls within the UI-allowed range.
- The submit button is enabled only when the form meets preliminary criteria.

On submit, the ViewModel builds a request DTO and calls the API. The server still runs validation and business rules. If the server returns errors, the ViewModel maps them to `fieldErrors` or `formError` for the View to display.

### 8.3. Do Not Treat Client Validation as Security

Users can bypass JavaScript or send requests directly. Hiding a button, disabling a button, or marking a form valid in the ViewModel does not guarantee data safety. The server must validate every request and authorize based on authenticated identity.

## 9. Handling Asynchrony and State Lifecycle

MVVM typically manages more asynchronous requests because the View does not necessarily reload the whole page. This makes state lifecycles and response ordering critical.

### 9.1. Loading, Success, and Error States

An asynchronous operation should have explicit states:

~~~text
Idle -> Loading -> Success
                 -> Error
~~~

Avoid using a single shared loading boolean for every operation. A page may be loading details while another action is submitting a form. Separating `isLoadingDetail`, `isSaving`, or modeling per-task state helps the View reflect reality accurately.

### 9.2. Out-of-Order Responses

Suppose the user changes a filter twice quickly:

1. Request A searches for keyword `"book"`.
2. Request B searches for keyword `"phone"`.
3. B returns first.
4. A returns later and overwrites the newer result.

The ViewModel needs to cancel the old request if possible, or attach a sequence/request ID to accept only responses matching the latest selection. Stale responses must not replace newer state.

### 9.3. Cancelling Operations When the View Leaves the Screen

When the user navigates away from a page, in-flight requests may no longer be needed. Frameworks may provide `AbortController` or cancellation tokens. The ViewModel should manage subscription/request lifecycles and release listeners when the View is destroyed to avoid updating unmounted components or leaking memory.

### 9.4. Avoiding Duplicate State

If a ViewModel holds `order.status`, `isCancelled`, `canCancel`, and `statusLabel` as four independent values, they can become inconsistent after an update.

Prefer storing minimal source data and computing derived properties:

~~~typescript
get isCancelled(): boolean {
  return this.order?.status === "CANCELLED";
}

get canCancel(): boolean {
  return this.order?.canCancel === true
    && !this.isCancelling;
}
~~~

In reactive frameworks, use computed/derived state to recalculate automatically when source data changes.

## 10. Data Binding and Update Loop Risks

Two-way binding is convenient, but can cause trouble if multiple components write to the same value or watchers update each other.

For example:

- Input changes `searchText`.
- A watcher automatically normalizes `searchText`.
- Another watcher updates a query parameter.
- Navigation updates the query parameter back into `searchText`.
- The two watchers continuously trigger each other.

To avoid this:

- Identify a single authoritative source of state.
- Distinguish raw input, normalized values, and API-submitted values.
- Use computed state for derived data.
- Perform side effects only in explicit commands or handlers.
- Avoid watchers mutating the exact value they observe without a stopping condition.
- Debounce search input if every keystroke does not need an immediate API call.

### 10.1. Binding Does Not Always Need to Be Two-Way

Use one-way binding for read-only data and two-way binding for editable inputs. For actions with business meaning, explicit commands are usually easier to control than binding directly into a large object.

For instance, do not two-way bind `order.status` and let the user change status via a select dropdown if the transition requires checking permissions, reasons, and current state. Use explicit commands such as `requestCancellation` or `approveOrder` to express intent.

## 11. Testing MVC and MVVM

Because state is organized differently, testing focus differs as well.

| Target | MVC | MVVM |
|---|---|---|
| Request mapping | Controller binding/validation tests | API client/request mapper tests |
| Response decision | View name, Model, status, redirect | ViewModel state after command |
| Loading state | HTTP response/PRG or client state | Loading/success/error transitions |
| Validation | `BindingResult` and server validation | Client validation + server error mapping |
| Binding | Template rendering/form binding | Observable/computed/two-way binding |
| Business rules | Application/domain tests | Still tested in backend application/domain |
| UI | Template integration/E2E | Component/binding/E2E |
| Asynchrony | Request/response and timeouts | Response ordering, cancellation, races |

### 11.1. Testing Controllers in MVC

Verify that:

- The route invokes the right use case.
- The request DTO is bound and validated.
- The right View is selected.
- The Model contains the expected ViewModel.
- Redirects, status codes, and flash messages are right.
- Errors are mapped according to the contract.

`MockMvc` is well-suited for controller tests; integration tests with a real `ViewResolver` and template engine verify that templates render successfully.

### 11.2. Testing ViewModels in MVVM

Verify state transitions and commands:

~~~typescript
it("does not send cancellation when the command is unavailable", async () => {
  const vm = new OrderDetailViewModel(api, "order-42");
  vm.order = {
    id: "order-42",
    orderNumber: "ORD-42",
    status: "SHIPPED",
    totalText: "500.000 ₫",
    canCancel: false
  };

  await vm.cancelCommand();

  expect(vm.actionError).toBeNull();
  expect(api.cancelOrder).not.toHaveBeenCalled();
});
~~~

This test verifies that the command does not send a request when the ViewModel knows the action is currently unavailable. Additional tests are needed for the case where the server rejects even if the client allowed it, to verify that API errors are mapped properly. The test snippet uses a mocked API for illustration.

### 11.3. Testing Bindings

Component tests should verify that:

- State changes update View content.
- Inputs update the corresponding ViewModel property.
- Commands are invoked when the user interacts.
- Buttons are disabled when `canExecute` is false.
- Errors and loading states are rendered.
- Components unsubscribe on unmount if listeners were registered.

Do not unit test ViewModel methods alone and assume template bindings are wired properly. You need at least some component/integration tests verifying that View and ViewModel work together.

## 12. When to Choose MVC

MVC is usually a good fit when:

- The application consists primarily of server-rendered web pages.
- Interaction flows revolve around request/response.
- Form submissions and redirects are the primary experience.
- URL routing and bookmarkability/shareability matter.
- Local screen state is relatively simple.
- You want to leverage the framework's template engine and HTTP mechanisms.

The advantage is that processing flows are easy to trace across routes, Controllers, and responses. Common pitfalls are bloated Controllers, Models overloaded with presentation data, or UI logic pushed into templates.

MVC can still support rich interactivity using JavaScript and APIs. When the client side becomes complex, client state can be organized with a pattern like MVVM without replacing the entire backend MVC architecture.

## 13. When to Choose MVVM

MVVM is usually a good fit when:

- The UI has rich local interactive state.
- Multiple UI regions need to react to the same data.
- There are filters, search, tabs, dialogs, wizards, or asynchronous updates.
- You want to test state transitions without rendering the full UI.
- The framework provides strong support for observable state, computed properties, and binding.

MVVM can reduce conditional logic in templates and centralize UI state. However, a ViewModel can grow too large if navigation, API calls, validation, caching, analytics, and business rules are all crammed into one class. Split by screen or use case, and keep domain rules on the backend/domain.

## 14. Can MVC and MVVM Be Combined?

Yes. A common web architecture uses:

- Spring MVC on the backend to receive HTTP, invoke application services, and return HTML/JSON.
- MVVM or a similar reactive model on the frontend to manage page state.
- API DTOs as the contract between frontend and backend.
- Domain/application services as the authoritative source for business rules.

~~~mermaid
flowchart TB
    subgraph Browser[Browser]
        View[View / Components]
        VM[ViewModel / UI State]
        View <--> VM
    end

    subgraph Backend[Backend Service]
        Controller[MVC Controller]
        App[Application Service]
        Domain[Domain Model]
        Repo[Repository Adapter]
        Controller --> App
        App --> Domain
        App --> Repo
    end

    VM <-->|HTTP API / DTO| Controller
~~~

In this setup, backend MVC and frontend MVVM solve two different boundaries. The backend coordinates requests and enforces business rules; the frontend manages interactive state and binding. Do not call the entire system "MVVM" just because the frontend has ViewModels, nor assume backend MVC precludes using a reactive UI.

## 15. Common Misconceptions

### Treating the ViewModel as a Domain Model

A ViewModel serves the screen and may contain translated labels, formatted strings, or display flags. A domain model holds business state and rules. Both may represent an order, yet they do not share the same responsibility.

### Assuming MVC Has No Data Binding

MVC frameworks can support form binding, model binding, or template binding. The difference in MVVM is that the ViewModel and binding typically become the central mechanism for managing state and interaction.

### Assuming MVVM Is Always Client-Side and MVC Is Always Server-Side

That is a common web deployment split, not an absolute definition. MVC and MVVM are responsibility-organization patterns; they can appear on different platforms.

### Using Two-Way Binding for All Data

Two-way binding does not fit every value. Read-only data should be one-way; business actions should be explicit commands. Broad two-way binding can make state changes hard to trace.

### Putting Business Logic in the ViewModel

A ViewModel can compute presentation state like `canShowCancelButton`, but it should not be where cancellation policy validity is decided. The server/domain must re-check it.

### Trusting Client State After Sending a Request

Clients can be tampered with, requests can be replayed, or data may have changed. Every write operation must be authenticated, authorized, and validated against current state on the server.

### Creating Too Many Intermediate Layers

You do not need a separate DTO, ViewModel, mapper, and adapter for every single case if they do not protect a meaningful boundary. Introduce layers when they clarify contracts or lifecycles, not merely to increase file count.

## 16. Quick Selection Table by UI Characteristics

| Characteristic | Suitable Direction |
|---|---|
| Data-reading pages, clear URL navigation | Server-side MVC |
| Traditional forms with submit/redirect | MVC |
| Dashboards updating multiple regions in real time | MVVM or reactive UI |
| Multi-step wizards with lots of local state | MVVM |
| Backend API serving multiple clients | MVC/Web adapter on backend; each frontend chooses its own pattern |
| Simple UI with a few dynamic interactions | MVC combined with JavaScript/component state |
| Apps with many forms and client-side validation | MVVM can help centralize form state; server still validates |

There is no rigid threshold based on screen or component count. Look at how frequently state changes, how many View parts depend on it, and how the team needs to test behavior.

## 17. State and Binding Design Checklist

1. Distinguish domain state, server state, form drafts, and UI state.
2. Identify the authoritative source for each value.
3. Keep the ViewModel dedicated to presentation needs; do not turn it into a domain model.
4. Use one-way binding for read-only data.
5. Use two-way binding selectively for inputs and drafts.
6. Use explicit commands for actions with business meaning.
7. Compute derived properties rather than storing multiple state copies that can drift out of sync.
8. Manage loading, success, error, and submitting states per operation.
9. Handle out-of-order async responses and cancel requests when appropriate.
10. Enforce validation and authorization on the server even if the client already checked them.
11. Test Controllers/HTTP contracts in MVC.
12. Test state transitions and bindings in MVVM.
13. Test integrated templates/components and critical E2E journeys.
14. Keep business rules in application/domain layers, not in bindings or templates.

## Conclusion

Both MVC and MVVM separate the UI from business logic, but organize interaction with different focal points. MVC uses a Controller to receive actions, coordinate use cases, and select a View or response. MVVM uses a ViewModel to hold presentation state, expose commands, and bind data with the View. When UI state is simple and request/response flows are clear, MVC is usually straightforward to implement; when UIs have rich local state and reactive updates, MVVM can clarify the link between state and View. The two patterns can be combined on opposite sides of a service: backend MVC protects contracts and business rules, while frontend MVVM manages the interactive experience.
