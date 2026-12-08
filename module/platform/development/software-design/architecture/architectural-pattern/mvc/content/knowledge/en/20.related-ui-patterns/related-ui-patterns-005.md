# Comparing MVC and Unidirectional Data Flow

## Objectives

Model–View–Controller (MVC) and Unidirectional Data Flow (UDF) both help structure UI applications, yet they emphasize two different aspects. MVC divides responsibilities among Model, View, and Controller. UDF prescribes how events, state, and the UI change in a single traceable direction.

In web applications, MVC typically appears on the server: a request enters the Controller, the Controller calls business logic and fetches data, and the View generates HTML to return to the browser. UDF is commonly used in multi-state interactive UIs: the user emits an action, update logic produces new state, and the View renders from the new state. Both approaches can be combined within the same system.

This lesson compares responsibility models, request and state flows, event and side-effect handling, testability, complexity, and use cases. Examples use Spring MVC on the server and reducers in the browser.

After completing this lesson, learners can:

- Distinguish MVC and UDF by design goal.
- Describe the request flow in MVC and the action–state–view flow in UDF.
- Explain the roles of Controller, Model, View, action, reducer, and store.
- Identify the strengths, limitations, and costs of each approach.
- Avoid confusing MVC with two-way data binding.
- Combine MVC on the backend with UDF on the frontend.
- Choose an organization suited to the scale and interactivity of an application.

## 1. Two Approaches Answering Two Different Questions

MVC answers the question: **Into which components should an application split UI and business responsibilities?**

UDF answers the question: **In what sequence does an event change state and update the UI?**

The two questions are related, not identical. A system can use MVC to organize the server side while using UDF to manage state in an SPA. Therefore, do not treat the two concepts as mutually exclusive frameworks.

### MVC: Separation of Responsibilities

MVC organizes an application around three roles:

- **Model** manages data, state, and business behavior.
- **View** presents data to the user.
- **Controller** receives interactions or requests, coordinates processing, and selects a response.

In a server-rendered web app, a request typically passes through a Controller, invokes an application service or Model, and passes data to a template. The View generates HTML and sends it back to the browser.

### UDF: Prescribing State Update Direction

UDF structures UI updates as an explicit cycle:

1. The user generates an event.
2. The event is represented as an action or message.
3. Update logic processes the action and produces a new state.
4. The View renders from the new state.
5. Subsequent interactions emit new actions.

State flows down to the View; the View emits events up to update logic. State data is not mutated arbitrarily from multiple places.

    User event
        |
        v
      Action
        |
        v
    Update / Reducer
        |
        v
      New State
        |
        v
       View
        |
        +---- render UI
        |
        +---- new user event ----> Next action

UDF usually makes the source of state changes easier to pinpoint. When the UI displays incorrect data, the team can inspect the current state and the action that produced it.

## 2. MVC Flow in a Web Application

A server-side Spring MVC application typically follows a request–response flow:

    Browser
       |
       | HTTP request
       v
    DispatcherServlet / Router
       |
       v
    Controller
       |
       v
    Application Service
       |
       v
    Domain Model / Repository
       |
       v
    Application Result / View Model
       |
       v
    Controller
       |
       v
    View Template
       |
       | HTML response
       v
    Browser

For example, when a user submits a profile update form:

1. The browser sends `POST /profiles`.
2. Spring Security checks authentication, authorization, and CSRF according to configuration.
3. `DispatcherServlet` routes to the Controller.
4. The Controller receives form data and validation results.
5. The Controller calls the application service to update the profile.
6. The service invokes the domain model and repository.
7. The Controller selects a redirect or View.
8. The template renders the result into HTML.

The Controller is the place to receive requests and coordinate, not to hold all business rules. The Model/domain protects invariants; the application service orchestrates use cases; the repository handles persistence.

### A Controller Example

    @Controller
    @RequestMapping("/profiles")
    public class ProfileController {
        private final UpdateProfile updateProfile;

        public ProfileController(UpdateProfile updateProfile) {
            this.updateProfile = updateProfile;
        }

        @PostMapping
        public String update(
                @Valid @ModelAttribute ProfileForm form,
                BindingResult errors,
                @AuthenticationPrincipal AppPrincipal principal) {

            if (errors.hasErrors()) {
                return "profiles/edit";
            }

            updateProfile.execute(
                    new UpdateProfileCommand(
                            principal.userId(),
                            form.displayName()));

            return "redirect:/profiles/me";
        }
    }

The example shows the Controller receiving input, handling binding errors, and calling the use case. Rules governing who may update a profile and how state changes belong in the application/domain layer. View templates do not write directly to the database.

### Request–Response Does Not Mean Sending the Entire Model to the Browser

The server typically sends only a View Model or DTO containing the data needed for display. Internal entities may contain information that should not be exposed. The View does not need to know the full persistence structure.

## 3. UDF Flow in Interactive UIs

In UDF, the View does not mutate shared state directly. The View dispatches an action expressing intent; a reducer or update function takes the current state and the action and returns a new state.

    View
      |
      | dispatch(action)
      v
    Store / Update
      |
      | reducer(state, action)
      v
    New State
      |
      | subscribe / render
      v
    View

For example, a shopping cart with item quantities. The user clicks the increase quantity button:

- The View dispatches an `INCREASE_QUANTITY` action with `productId`.
- The reducer finds the item and returns a new state with `quantity` incremented by one.
- The store publishes the new state.
- The View re-renders the quantity.

### A Simple Reducer

    const initialState = {
      items: [
        { id: "book-1", name: "Java Basics", quantity: 1 }
      ]
    };

    function cartReducer(state, action) {
      switch (action.type) {
        case "INCREASE_QUANTITY":
          return {
            ...state,
            items: state.items.map(item =>
              item.id === action.productId
                ? { ...item, quantity: item.quantity + 1 }
                : item
            )
          };

        case "DECREASE_QUANTITY":
          return {
            ...state,
            items: state.items.map(item =>
              item.id === action.productId
                ? { ...item, quantity: Math.max(1, item.quantity - 1) }
                : item
            )
          };

        default:
          return state;
      }
    }

The reducer takes `state` and `action`, then returns a new state. It does not call APIs, write to local storage, or mutate the old state in place. Such side effects are organized in a separate effect or middleware mechanism.

### View Renders from State

    function Cart({ state, dispatch }) {
      return state.items.map(item => (
        <div key={item.id}>
          <span>{item.name}</span>
          <span>{item.quantity}</span>
          <button onClick={() =>
            dispatch({
              type: "INCREASE_QUANTITY",
              productId: item.id
            })
          }>
            +
          </button>
        </div>
      ));
    }

The View reads state and dispatches actions. It does not compute and write directly into a shared state variable. When state changes, the framework re-renders the UI parts depending on that state.

## 4. Comparing Change Flows in MVC and UDF

The same "increase item quantity" action can be organized in two ways.

### In Server-Side MVC

1. The user clicks the increase button.
2. The browser sends a POST to the server.
3. The Controller receives the product ID and quantity or increment intent.
4. The application service loads the cart and checks permissions.
5. The domain model increments quantity according to rules.
6. The repository saves state.
7. The Controller redirects or renders a new View.
8. The browser receives new HTML.

### In Client-Side UDF

1. The user clicks the increase button.
2. The View dispatches an action.
3. The reducer produces the new cart state.
4. The View renders the new quantity immediately in the browser.
5. If server persistence is required, an effect sends a command/API request.
6. The result from the server becomes a subsequent action to update state.

| Aspect | Server-Rendered MVC | Client-Side UDF |
|---|---|---|
| Input event | HTTP request | UI event/action |
| Coordination site | Controller and application service | Store, reducer/update, and effect |
| Primary state | Typically lives on server/database or session | Typically has a state copy in client store |
| UI update | Server renders HTML and returns response | View re-renders from new state |
| Communication | Request–response | Action–state–view; may call APIs |
| Interactivity | Usually involves a round trip to the server | Can update immediately on the client |
| Business control | Server/domain is authoritative | Client may predict UI; server still confirms business rules |
| Best suited for | Forms, content pages, server-driven workflows | Multi-state UIs, continuous interaction |

This table compares two common arrangements; it does not imply MVC requires a round trip for every interaction or that UDF must run entirely on the client.

## 5. MVC Does Not Mean Two-Way Data Binding

A common misconception is that MVC always has two-way data flow. That is inaccurate.

MVC describes the roles and relationships of Model, View, and Controller. Depending on the framework, the View may observe the Model, the Controller may receive events from the View, or the framework may provide automatic binding. Those mechanisms are implementation choices, not mandatory definitions of MVC.

### What Is Two-Way Binding?

Two-way data binding synchronizes a value between a UI control and a variable/model:

- When the model changes, the control displays the new value.
- When the user edits the control, the model updates via binding.

This mechanism is convenient for simple forms, but if many controls and components mutate the same shared state, identifying the source of a change can become harder.

### MVC Can Use UDF

A Controller can receive an event, invoke Model behavior, and then the View renders the new state. That is an explicitly directed update flow inside an MVC application.

Conversely, a UDF application can still split code into model/state, view, and controller-like event handlers. Therefore, you should not conclude that an application with a Controller cannot use UDF.

## 6. Comparing State Ownership and Placement

State is data that can change and affect the UI or behavior.

In a server-side MVC application, the authoritative data source usually lives on the server: database, domain model, session, or application service. The browser sends intent and input data; the server validates and returns the result. Some transient state like menu open/closed state can live in the browser.

In client-side UDF, the store or component state holds the state copy the UI is rendering. The server remains the authoritative source for important business data. The client store may hold a copy or projection of server data for responsive UI feedback.

| State Type | Typically Appropriate Location | Examples |
|---|---|---|
| Authoritative business state | Server/domain/database | Balances, ownership, order status |
| Session/authentication | Server session or identity provider; browser holds credentials safely | Logged-in identity |
| Transient UI state | Component or client store | Selected tab, open modal |
| Form draft | Client form state or server session depending on needs | Unsaved input |
| Server data cache | Query cache/client store or server cache | Recently fetched product list |

### Avoiding Two Competing Writers

If the client treats `quantity` as final while the server enforces inventory rules, the two sides can diverge. The client can show an optimistic preview, but the server must confirm the business result and return accepted state.

A useful principle is distinguishing:

- **Optimistic state:** temporary state for immediate UI responsiveness.
- **Confirmed state:** state accepted by the server.

If the request fails, the client must roll back or resynchronize from the server.

## 7. Handling Side Effects in UDF

Reducers should be deterministic functions: given the same state and action, they return the same result without making network calls or mutating external systems. Side effects such as HTTP requests, timers, local storage, or analytics should be handled separately.

A data-loading flow might look like:

    User clicks Refresh
           |
           v
    dispatch(LOAD_ITEMS)
           |
           v
    Effect calls API
           |
           +---- success ----> dispatch(LOAD_ITEMS_SUCCEEDED)
           |
           +---- failure ----> dispatch(LOAD_ITEMS_FAILED)
                                  |
                                  v
                              New State
                                  |
                                  v
                                 View

State can represent loading status:

    const initialState = {
      items: [],
      status: "idle",
      error: null
    };

    function reducer(state, action) {
      switch (action.type) {
        case "LOAD_ITEMS":
          return {
            ...state,
            status: "loading",
            error: null
          };

        case "LOAD_ITEMS_SUCCEEDED":
          return {
            items: action.items,
            status: "succeeded",
            error: null
          };

        case "LOAD_ITEMS_FAILED":
          return {
            ...state,
            status: "failed",
            error: action.message
          };

        default:
          return state;
      }
    }

The effect performs the fetch and dispatches outcome actions. The reducer does not call `fetch` itself. Thus, state transitions can be tested independently of the network.

### Handling Out-of-Order Requests

If the user fires two search requests in quick succession, the response for the older request may arrive after the newer one. If the reducer accepts every response blindly, stale results can overwrite fresh data.

A `requestId` or query key can help:

- `LOAD_STARTED` action carries `requestId`.
- `LOAD_SUCCEEDED` action carries the same `requestId`.
- The reducer applies the result only if `requestId` still matches the active request.

This prevents state from being updated by outdated responses.

## 8. Handling Side Effects in MVC

Server-side MVC also involves side effects, typically coordinated inside the Controller/application service and infrastructure layer.

For instance, a place-order request might:

1. Controller receives the command.
2. Application service checks permissions and orchestrates the use case.
3. Domain model calculates values and enforces invariants.
4. Repository persists the order inside a transaction.
5. Outbox records an event in the same transaction.
6. A worker sends notifications after commit.
7. Controller returns a redirect or response.

The Controller should not call an email provider before persistence succeeds or hold the entire transaction itself. Side effects must sit at proper boundaries to ensure reliability.

### Key Difference

UDF separates side effects from reducers to keep state transitions pure and testable. MVC typically separates side effects from the View/Controller via application services, gateways, repositories, and event handling.

Both can manage side effects cleanly when boundaries are well designed. Do not assume UDF has no side effects or that MVC always runs side effects directly inside Controllers.

## 9. Comparing Testability and Debugging

### Testing MVC

Testing can be layered:

- Unit tests for domain rules and application services.
- Controller/MVC tests for binding, validation, routing, and responses.
- Template tests for rendered output.
- Integration tests for repositories, transactions, and security.
- End-to-end tests for complete browser flows.

A Controller test can verify that a valid POST calls the use case and redirects to the detail page. A separate unit test verifies that the domain rejects the action when conditions are unmet.

### Testing UDF

You can test:

- Reducers with state/action pairs.
- Selectors or derived state.
- Effects with mocked APIs.
- Components rendering given state.
- Interactions dispatching actions.
- Integrated flows from event to API result and new state.

Example reducer test:

    test("increases quantity for the selected item", () => {
      const next = cartReducer(initialState, {
        type: "INCREASE_QUANTITY",
        productId: "book-1"
      });

      expect(next.items[0].quantity).toBe(2);
      expect(initialState.items[0].quantity).toBe(1);
    });

The test confirms that a new state is produced and the old state is not mutated in place.

### Debugging

In MVC, you can trace a request ID through the Controller, service, repository, and response. Bugs are usually found by identifying which request, use case, and layer failed.

In UDF, you can inspect the action history, before/after state, and applied reducers. When state transitions are recorded clearly, reproducing UI bugs is often easier.

| Criterion | MVC | UDF |
|---|---|---|
| Key test units | Controller, use case, domain, repository, View | Reducer, effect, selector, component |
| Inputs | HTTP request, principal, Model | State and action |
| Flow observability | Request trace/logs | Action history/state transitions |
| Business testing | Usually concentrated on server/domain | Client tests do not replace server tests |
| Integration pitfalls | Binding, routing, persistence, rendering | Async effects, stale responses, state synchronization |

## 10. Complexity and Organizational Cost

MVC can be very concise for server-rendered applications. A Controller receives a form, invokes a use case, and renders a template. If a page has minimal interactive state, a global store or complex action system is unnecessary.

UDF can make multi-state apps more predictable, yet introduces concepts like actions, reducers, stores, selectors, and effects. For simple forms, those layers can lengthen code without proportional benefit.

### When MVC Becomes Hard to Manage

An MVC application can run into trouble if:

- Controllers contain too much logic.
- Views access repositories or mutate data directly.
- Models share mutable state without rules.
- Multiple layers mutate the same state.
- Business rules are duplicated across Controllers.

The fix is usually clarifying application services, domain models, DTOs, and persistence boundaries—not necessarily replacing the entire application with UDF.

### When UDF Becomes Hard to Manage

A UDF application can run into trouble if:

- Every tiny piece of state is pushed into a global store.
- Actions and reducers are split too granularly.
- Side effects sit inside reducers.
- Multiple stores hold copies of the same data out of sync.
- State updates pass through too many intermediate layers.
- Reducers contain business logic that the server must also enforce.

The fix is properly scoping state, grouping actions by use case, and keeping authoritative business logic on the server.

## 11. Example Combining Backend MVC and Frontend UDF

An order management application can use Spring MVC to expose a REST API and a React reducer to manage UI state.

    Browser UI
       |
       | user event
       v
    Action / Dispatch
       |
       v
    Reducer / Client State
       |
       +---- render View
       |
       +---- Effect / API client
                  |
                  | HTTP request
                  v
             Spring MVC
                  |
                  v
              Controller
                  |
                  v
           Application Service
                  |
                  v
             Domain Model
                  |
                  v
               Database
                  |
                  v
             HTTP response
                  |
                  v
         API result action
                  |
                  v
             Reducer
                  |
                  v
             New UI state

Both sides have distinct responsibilities:

- UDF manages UI state and the interaction cycle in the browser.
- Spring MVC receives requests and orchestrates use cases on the server.
- The domain model enforces authoritative business rules.
- The database stores durable state.
- API responses bring server outcomes back to the client.
- The reducer updates client state from confirmed results.

### Spring MVC API Example

    @RestController
    @RequestMapping("/api/cart")
    public class CartController {
        private final ChangeCartQuantity changeCartQuantity;

        public CartController(ChangeCartQuantity changeCartQuantity) {
            this.changeCartQuantity = changeCartQuantity;
        }

        @PatchMapping("/items/{itemId}")
        public CartResponse changeQuantity(
                @PathVariable UUID itemId,
                @RequestBody ChangeQuantityRequest request,
                @AuthenticationPrincipal AppPrincipal principal) {

            CartResult result = changeCartQuantity.execute(
                    new ChangeCartQuantityCommand(
                            principal.userId(),
                            itemId,
                            request.quantity()));

            return CartResponse.from(result);
        }
    }

The server reads the user ID from the principal, never trusting a user ID sent by the client. The application service checks permissions, inventory, and cart rules before returning the confirmed result.

### Client-Side Action Example

    const action = {
      type: "CHANGE_QUANTITY_REQUESTED",
      itemId: "item-42",
      quantity: 3,
      requestId: "req-100"
    };

Effect calling the API:

    async function changeQuantityEffect(action, dispatch) {
      dispatch({
        type: "CHANGE_QUANTITY_STARTED",
        requestId: action.requestId
      });

      try {
        const response = await api.patch(
          "/api/cart/items/" + action.itemId,
          { quantity: action.quantity }
        );

        dispatch({
          type: "CHANGE_QUANTITY_SUCCEEDED",
          requestId: action.requestId,
          cart: response.data
        });
      } catch (error) {
        dispatch({
          type: "CHANGE_QUANTITY_FAILED",
          requestId: action.requestId,
          message: "Unable to update cart."
        });
      }
    }

The reducer updates state from the server result. If the server rejects due to out-of-stock or invalid permissions, the client displays an error and resynchronizes state. Never treat prices, ownership, or inventory sent by the browser as trustworthy data.

### Why Is This Combination Useful?

Users get responsive interactions without full-page server re-renders after every action. The server still retains business rules and authoritative data. Each side has clear boundaries and can be tested independently.

## 12. Comparing Choices Across Application Types

| Scenario | Server-Rendered MVC | Client-Side UDF |
|---|---|---|
| Content pages, articles, landing pages | Suitable, simple, easy to render on server | Often overkill if interactivity is low |
| Basic admin forms | Suitable with binding, validation, and redirects | Useful if forms have lots of dynamic state |
| Continuously updating dashboards | May require added AJAX or polling | Well-suited when multiple widgets share state |
| Multi-step editors | Can use sessions and server workflows | Well-suited for drafts, undo, and step state |
| Instant interactive shopping cart | Can be handled with request/response | Great for optimistic UI, though server confirms |
| Offline-first applications | Requires added client state and sync mechanisms | Usually better suited to local state and sync |
| Apps with SEO and server-driven content | Often advantageous | Can combine with server rendering/hydration |

No option is universally superior. Consider state complexity, interactivity level, SEO needs, offline capabilities, team skill set, and how the system manages authoritative data.

## 13. Misconceptions to Avoid

### "MVC Is Two-Way Data Flow"

MVC defines Model, View, and Controller responsibilities. A framework may support two-way binding, but that is not a mandatory requirement of MVC.

### "UDF Is a Specific Framework"

UDF is a way to organize event and state flow. Redux, reducer patterns, or MVI architectures apply similar principles in different ways.

### "UDF Needs No Backend Checks"

Client state can be tampered with by users or scripts. The server must still enforce authentication, authorization, validation, concurrency, and business rules.

### "MVC Cannot Build Interactive UIs"

MVC can combine JavaScript, AJAX, WebSockets, or frontend components. The question is choosing an appropriate state-management strategy, not that MVC forbids dynamic interaction.

### "Using a Global Store Always Makes Apps Easier to Maintain"

A global store is only helpful when state is genuinely shared or needs centralized observation. Local state belonging to one component does not belong in an app-wide store.

### "Reducers Can Call APIs Directly"

If a reducer performs network calls or mutates external systems, results are no longer pure and become hard to test. Place side effects in effects or middleware.

### "Client and Server Must Keep Identical State"

The client typically keeps a projection tailored for UI rendering. The server may hold fuller data and is the authoritative source. You need sync rules, conflict handling, and stale-state management rather than assuming both copies always match.

## 14. Combining Both Approaches Without Tangling Responsibilities

A combined architecture can be divided into three zones:

**Backend MVC/application layer**

- Receives HTTP requests.
- Authenticates and authorizes.
- Converts inputs into commands/queries.
- Executes use cases and domain rules.
- Persists data and returns responses.

**Frontend UDF**

- Receives events from users.
- Dispatches actions.
- Manages UI state.
- Coordinates async requests through effects.
- Renders Views from state.

**API Contract**

- Defines request/response DTOs.
- Uses stable error codes.
- Specifies operation semantics and idempotency.
- Defines pagination, versioning, and conflicts.
- Never lets the client dictate privileged data.

### Practical Rules

- The backend is the authoritative source for critical business data.
- The frontend store manages state needed for the UI experience.
- Controllers do not become containers for all business rules.
- Reducers do not become places to perform I/O.
- Views only present state and emit events.
- API contracts must be clear enough for both sides to evolve independently.
- When the server rejects or returns a newer version, the client must synchronize state with the response.

## 15. Selection Process

When designing a new feature, ask these questions in order:

1. Is the feature mainly displaying content and handling request–response forms?
2. Do multiple UI components need to share state?
3. Do users need immediate UI updates before the server responds?
4. Are there requirements for offline mode, undo/redo, optimistic updates, or multi-source synchronization?
5. Which rules must be confirmed by the server?
6. Which state belongs solely to the UI and which state is business data?
7. Can state-change flows be tested independently of the UI?
8. Is the cost of stores/actions/effects justified by actual complexity?

If the app consists mostly of forms and content pages, server-rendered MVC is usually a reasonable starting point. If the UI has rich interactive state and multiple components reacting in sync, UDF can make update flows easier to reason about. For larger apps, MVC on the backend with UDF on the frontend is often a natural choice.

## 16. Design and Testing Checklist

### For MVC

- Controllers receive requests and coordinate use cases.
- Business rules live in the appropriate domain/application layer.
- Views only render supplied data.
- View Models/DTOs restrict exposed data.
- Authentication, authorization, and validation are enforced on the server.
- Side effects and transactions have clear boundaries.
- Controllers, use cases, Views, and persistence have appropriate tests.

### For UDF

- State has clear ownership.
- Views dispatch actions instead of mutating shared state arbitrarily.
- Reducers/updates produce new state deterministically.
- Side effects reside in effects or middleware.
- Async responses handle stale requests and errors.
- Local state is not pushed into a global store unnecessarily.
- Reducers, effects, and components are tested separately.

### For Combined Architectures

- The backend remains the authoritative source for business logic.
- API contracts have clear request, response, and error semantics.
- The client handles optimistic state and rolls back on server rejection.
- Never trust client-supplied IDs, roles, prices, or tenants.
- Client state is synchronized after conflicts or newer responses.
- Logs/traces can correlate client actions with server requests without logging sensitive data.

## Conclusion

MVC and Unidirectional Data Flow address complementary concerns. MVC divides responsibilities among Model, View, and Controller; UDF prescribes a state-update cycle from action to new state and then View rendering. Server-side MVC usually fits request–response flows, forms, and content pages. UDF is valuable when UIs have rich interactive state, asynchronous updates, or need traceable state history.

The two approaches can coexist. A UDF frontend can call a Spring MVC backend; the backend continues to authenticate, authorize, execute use cases, and persist authoritative data. When each side keeps its proper responsibilities, the UI remains responsive while business rules stay protected and clearly testable.
