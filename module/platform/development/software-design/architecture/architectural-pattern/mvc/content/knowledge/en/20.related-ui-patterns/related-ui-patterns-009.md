# Criteria for Choosing a Pattern Based on Interaction Complexity

When building web interfaces, **Model–View–Controller (MVC)** is a common organization for separating interaction intake, state/data, and presentation. However, MVC is not the only option. Depending on screen and interaction-flow complexity, teams may use Page Controller, Front Controller, Application Controller, Model–View–Presenter (MVP), Model–View–ViewModel (MVVM), or Presentation–Abstraction–Control (PAC). These patterns solve problems at different scopes and can be combined.

The key is choosing a pattern based on **actual interaction complexity**: a page that merely displays data and handles one simple form needs minimal coordination machinery; a multi-step workflow, multi-state screen, synchronized multi-region UI, or multi-client system needs clearer boundaries and state management. Too little structure bloats Controllers or components; too many patterns on a simple screen increase class count, call indirection, and maintenance cost.

This lesson classifies related UI patterns, explains each pattern's scope, compares how state and interaction coordination are structured, and lays out a needs-based selection process. Examples use web applications and Java/Spring on the server, while also addressing client-side UI frameworks.

## 1. Starting from Interaction Complexity

UI complexity is not determined solely by component count or lines of code. A screen with few buttons yet many interdependent states can be harder to design than a long page that simply displays data.

Consider these dimensions:

- **Number of actions:** can users view, create, edit, delete, or trigger multiple conditional actions?
- **Number of states:** does the UI have loading, empty, validation error, success, conflict, offline, or indeterminate states?
- **Cross-region relationships:** does changing one region update another, or do multiple panels reflect the same data?
- **Multi-step flows:** can users move forward, go back, save drafts, or resume a workflow?
- **Coordination:** are there multiple use cases, permissions, navigation rules, or async tasks to orchestrate?
- **Reusability:** do multiple screens share workflows or presentation logic?
- **Testability:** must interaction logic be tested independently of DOM, HTTP, or framework?
- **Client scope:** is the UI server-rendered, browser-based, or accompanied by mobile/API clients?

Some examples:

| Interaction Level | Examples | Typical Structural Needs |
|---|---|---|
| Simple | Detail page, edit form with few fields | Clear Controller and View; separate validation and services |
| Moderate | List with filters, sorting, pagination, multiple actions | Clear route/use-case coordination, ViewModel, and URL state |
| Complex | Multi-step wizard, forms with cross-field dependencies | State machine or workflow service, draft state, step validation |
| Highly interactive | Dashboard with independently updating panels, drag-and-drop | Component state, event handling, and suitable presenter/view-model |
| Very complex | Multi-tab workspace, offline, real-time, or multiple clients | Explicit state/use-case boundaries, deliberate sync and conflict handling |

These levels are guidelines, not a rigid scale. Examine the number of states and their relationships before deciding on a pattern.

## 2. UI Pattern Groups Solve Different Problems

The pattern names frequently mentioned alongside MVC are not all direct replacements for MVC. They fall into three groups:

1. **Request/navigation coordination patterns:** Page Controller, Front Controller, and Application Controller.
2. **Presentation responsibility-splitting patterns:** MVC, MVP, MVVM, and PAC.
3. **View-construction patterns:** Template View, Transform View, and Two-Step View.

An application can use Front Controller to accept requests, Page Controller to handle individual pages, Application Controller to coordinate workflows, and an MVC/MVP/MVVM variant to organize screen interactions. Choose patterns by the concrete problem, not by name alone.

## 3. Page Controller: One Controller per Page

**Page Controller** organizes processing logic by individual page or endpoint. One Controller is responsible for receiving that page's requests, fetching data, handling actions, and selecting a response.

Example in Spring MVC:

```java
@Controller
class ProductPageController {

    private final ProductQueryService products;

    ProductPageController(ProductQueryService products) {
        this.products = products;
    }

    @GetMapping("/products/{id}")
    String detail(@PathVariable String id, Model model) {
        model.addAttribute("product", products.getDetail(id));
        return "products/detail";
    }
}
```

Each page has its own Controller or a clearly scoped group of handlers. Page Controller fits when:

- Each page has a relatively independent request flow.
- Coordination logic is not overly complex.
- Actions map cleanly to URLs and HTTP methods.
- You want an easy way to locate where a specific page is handled.

The advantage is simplicity, clarity, and natural alignment with server-rendered MVC. When one page accumulates too many actions or multiple pages share complex workflows, the Controller can bloat. At that point, extract use cases/application services or a dedicated coordinator.

Page Controller does not mean placing all business logic inside Controllers. It only describes organizing entry points per page; Controllers should still delegate business rules to the application/domain layer.

## 4. Front Controller: A Single Shared Request Entry Point

**Front Controller** funnels requests through a central handler before dispatching to the appropriate target. The central hub can handle cross-cutting concerns such as:

- Route mapping and handler selection.
- Protocol-level authentication and authorization.
- Logging, tracing, and correlation IDs.
- Locale, encoding, and shared metadata.
- Exception mapping or cross-cutting pipeline steps.

In Spring MVC, `DispatcherServlet` is a classic Front Controller. It receives requests and coordinates handler mappings, handler adapters, converters, and view resolvers to execute handlers.

```mermaid
flowchart TD
    R[HTTP Request] --> F[Front Controller / DispatcherServlet]
    F --> X[Filters and interceptors]
    X --> M[Handler Mapping]
    M --> C[Page Controller / Handler]
    C --> S[Application Service]
    S --> D[Domain and Repository]
    C --> V[View or Response DTO]
    V --> F
    F --> O[HTTP Response]
```

Front Controller fits when many routes require a common pipeline and the system needs consistent handling of cross-cutting concerns. It avoids duplicating shared request setup across every Page Controller.

Do not turn a Front Controller into a "super Controller" holding logic for every page. Its role is pipeline orchestration and request dispatching; use-case logic still belongs in the appropriate handlers/application services.

## 5. Application Controller: Coordinating Use Cases or Workflows

**Application Controller** coordinates actions at the application level. It receives a presentation request and decides which use case to run, which step comes next, or which response/view to select. It is especially useful when multiple pages or entry points execute a shared workflow.

For example, an order creation workflow might involve:

1. Selecting a customer.
2. Selecting products and quantities.
3. Confirming the shipping address.
4. Reviewing and submitting the order.

An Application Controller or workflow coordinator can track the current step, check transition conditions, and decide the next step. Core rules such as inventory, pricing, or order status must still be checked in the business layer.

### How Do Page Controller and Application Controller Differ?

| Criterion | Page Controller | Application Controller |
|---|---|---|
| Scope | One page or endpoint | A use case/workflow that may span multiple pages |
| Responsibility | Handles page requests | Coordinates actions and next steps |
| Reusability | Usually tied to a specific page | Can be shared across multiple entry points |
| Best suited for | CRUD, detail pages, simple forms | Wizards, approval flows, multi-step workflows |
| Risk | Page controller bloats | Coordinator becomes an oversized hub if it absorbs business logic |

Not every multi-step form needs an Application Controller. If each step is simple and workflows are not shared, Page Controllers plus application services may suffice. Add a coordinator only when it clarifies state transitions or removes real duplication.

## 6. MVC: Controller Coordinates, Model Holds State, View Presents

MVC fits applications with clear request/response interaction flows. The Controller receives input and invokes use cases; the Model represents data/state; the View presents results.

In server-rendered web MVC, a request typically produces a new HTML response. State can live in the URL, request, session, or backend. The View renders from data prepared by the Controller.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser / View
    participant Controller
    participant Model as Model / Application
    participant Store as Repository

    User->>Browser: Submit form
    Browser->>Controller: HTTP POST
    Controller->>Controller: Bind and validate input
    Controller->>Model: Invoke use case
    Model->>Store: Read/write data
    Store-->>Model: Result
    Model-->>Controller: Result / View data
    Controller-->>Browser: Redirect or render View
    Browser-->>User: Display result
```

MVC is usually a natural choice when:

- Each action corresponds to a clear request and response.
- The server can render HTML or return DTOs to clients.
- Interactive state is managed via URL/request/session or a bounded state store.
- Presentation logic does not rely heavily on multiple components synchronizing instantaneously.

If a UI only needs ordinary forms and lists, MVC is usually enough. There is no need to add Presenters or MVVM-style ViewModels merely to rename existing classes.

## 7. MVP: Presenter Drives View Through an Explicit Contract

**Model–View–Presenter (MVP)** separates presentation logic from the View using a Presenter. The View is typically an interface the Presenter calls to display data or state. The Presenter receives events from the View, calls the Model/service, and decides what the View should show.

High-level flow:

```mermaid
flowchart LR
    U[User] --> V[View]
    V --> P[Presenter]
    P --> M[Model / Service]
    M --> P
    P --> V
    V --> U
```

Java pseudocode example:

```java
interface LoginView {
    void showLoading();
    void showError(String message);
    void showHome();
}

class LoginPresenter {
    private final LoginView view;
    private final LoginService loginService;

    LoginPresenter(LoginView view, LoginService loginService) {
        this.view = view;
        this.loginService = loginService;
    }

    void submit(String username, String password) {
        view.showLoading();
        try {
            loginService.login(username, password);
            view.showHome();
        } catch (InvalidCredentialsException ex) {
            view.showError("Incorrect username or password.");
        }
    }
}
```

This example only illustrates the relationship between Presenter and View; real-world async handling, loading states, and errors must be designed according to the framework.

MVP fits when:

- Presentation logic has many branches and must be tested independently of the UI framework.
- The View can be easily swapped or mocked.
- Multiple actions must be coordinated while keeping the View thin.
- Desktop/mobile apps or UI frameworks do not provide convenient data binding.

The drawback is that the Presenter can accumulate too much logic and become hard to maintain. If the Presenter calls View methods for every minor detail, the View contract bloats and the two sides become tightly coupled.

## 8. MVVM: ViewModel Supplies State for the View

**Model–View–ViewModel (MVVM)** places a ViewModel between the Model and View. The ViewModel provides presentation data and state in a bindable form. The View observes changes on the ViewModel and updates the UI via data binding or reactive state.

```mermaid
flowchart LR
    M[Model / Services] <--> VM[ViewModel]
    VM <-->|Data binding / observation| V[View]
    U[User interaction] --> V
```

A ViewModel may contain:

- Values currently displayed in a form.
- Loading, success, and error states.
- Prepared options for dropdowns.
- Commands or actions the View can trigger.
- Formatted data or display flags.

A ViewModel should not replace the Domain Model or make authoritative business decisions. It organizes state and actions for the UI; services/domain remain responsible for use cases and invariants.

TypeScript pseudocode example:

```typescript
type ScreenState =
  | { kind: "loading" }
  | { kind: "ready"; name: string; canSave: boolean }
  | { kind: "error"; message: string };

class ProfileViewModel {
  state: ScreenState = { kind: "loading" };

  constructor(private readonly profileService: ProfileService) {}

  async load() {
    try {
      const profile = await this.profileService.getCurrent();
      this.state = {
        kind: "ready",
        name: profile.name,
        canSave: true
      };
    } catch {
      this.state = {
        kind: "error",
        message: "Unable to load profile. Please try again."
      };
    }
  }
}
```

This is a conceptual model not tied to a specific reactive framework. In a real app, state changes must notify the View through the framework's or state library's observation mechanism.

MVVM fits when:

- The UI has rich state that must stay synchronized across multiple components.
- The framework has strong data binding or reactive observation support.
- Presentation logic needs separation from the DOM or component tree.
- The UI has many async states, dependent filters, and interactive validation.

MVVM can become heavy if every tiny component gets its own ViewModel, or if the ViewModel turns into a mirror of the entire backend. Introduce ViewModels when they help organize meaningful presentation state and behavior.

## 9. PAC: Dividing UI into Collaborating Agents

**Presentation–Abstraction–Control (PAC)** organizes a UI system into agents. Each agent has:

- **Presentation:** visual rendering and local interaction intake.
- **Abstraction:** data and state managed by the agent.
- **Control:** coordination between Presentation and Abstraction, plus communication with other agents.

PAC typically fits large, hierarchical UIs or UIs with multiple relatively independent interactive regions. For example, an operations console might have a map, device list, charts, and alert table. Each region owns its state yet coordinates through an agent hierarchy.

```mermaid
flowchart TD
    Root[Root Agent]
    Root --> A[Agent A: Map]
    Root --> B[Agent B: Device List]
    Root --> C[Agent C: Alerts]
    A --- B
    B --- C
    A --> AP[Presentation / Abstraction / Control]
    B --> BP[Presentation / Abstraction / Control]
    C --> CP[Presentation / Abstraction / Control]
```

PAC can break a huge UI into self-managed pieces, yet the overhead of inter-agent coordination, state synchronization, and event flow can be high. For typical dashboards, component architecture with state management is often simpler.

## 10. View-Construction Patterns

Beyond coordination and responsibility-splitting patterns, some patterns focus on how representations are produced.

### Template View

Template View uses a predefined template structure and inserts data into designated slots. Thymeleaf, JSP, and many template engines support this approach.

It fits server-rendered HTML, well-structured pages, and content driven by a Model/ViewModel. Templates should focus on presentation and avoid embedding complex business rules.

### Transform View

Transform View converts source data into a representation via a transformation step. For example, a serializer transforms a DTO into JSON or XML. This suits API responses, feeds, and exports.

### Two-Step View

Two-Step View splits page rendering into two stages: building a generic logical representation, then applying a layout/theme or final transformation step. It is helpful when many pages share layouts or require multiple skins/formats from the same data.

These patterns do not replace MVC. They describe how the View or response is produced after the Controller and application layer have prepared the data.

## 11. Comparing the Key Patterns

| Pattern | Focus | Where Presentation Logic Lives | When Appropriate |
|---|---|---|---|
| Page Controller | Per-page/endpoint handling | Each page's Controller and related services | Independent pages, simple-to-moderate flows |
| Front Controller | Shared request pipeline | Central entry point and specialized handlers | Multiple routes needing uniform cross-cutting handling |
| Application Controller | Workflow/use-case coordination | Application coordination layer | Multi-step or multi-page workflows |
| MVC | Separating input, state/model, and presentation | Controller, Model, and View by role | Request/response and server-rendered UI |
| MVP | Separating presentation logic from View | Presenter | UI needing independent tests with a simple View |
| MVVM | Syncing state between View and ViewModel | ViewModel and data binding | Reactive UIs with interconnected state |
| PAC | Splitting large UI into collaborating agents | Control/Abstraction of each agent | Hierarchical UIs with many independent regions |
| Template View | Rendering representations from templates | Template engine | Server-rendered HTML |
| Transform View | Transforming data into representations | Serializer/transformer | JSON, XML, exports |

Several patterns operate at different levels and can appear together in one application. For example, Spring's `DispatcherServlet` is a Front Controller; each endpoint uses a Page Controller; a multi-step workflow is coordinated by an Application Service; Thymeleaf templates act as Template Views.

## 12. Server-Rendered MVC or Single-Page Application?

Choosing between server-rendered UI and an SPA affects where state is managed and how interactions are coordinated, though it is not a direct choice between MVC and MVVM.

### Server-Rendered MVC

The server receives requests and renders HTML on each navigation or form submission. Suitable when:

- Content can be generated cleanly from request/response.
- SEO, initial page load, and functioning with minimal JavaScript matter.
- Form and navigation flows are relatively linear.
- The team prefers keeping interaction logic on the backend.

### SPA

An SPA loads a client application, then updates content and routes inside the browser without reloading the entire document on every navigation. Suitable when:

- Interactions are continuous and multiple UI regions update independently.
- The client must manage complex state or offline behavior.
- There are many async operations and rapid screen transitions.
- There is a backend API designed as an independent contract.

SPAs typically use component architecture alongside an MVVM variant, unidirectional data flow, or a state management library. Even then, the server must still enforce authentication, authorization, validation, and business rules; client state is never the source of truth.

### Comparison

| Criterion | Server-Rendered MVC | SPA |
|---|---|---|
| Navigation | New request or redirect | Client router and history API |
| Rendering | Primarily on server | Primarily in browser |
| UI state | URL, request, session, and some client state | Components/stores/view-models |
| Validation | Server is authoritative; client may assist | Fast client feedback; server still verifies |
| Real-time updates | Possible, but requires additions | Often more convenient when UI updates continuously |
| Initial load | Can return complete HTML | Must load bundle and initialize app, unless SSR/hydration |
| Complexity | More backend coordination | More complex client state, routing, and API contracts |

Hybrid setups are possible: the server renders initial content and hydrates components, or an SPA is used only for one highly interactive area within a server-rendered app.

## 13. Criteria for Selecting Patterns by Complexity

Instead of starting with pattern names, identify interaction characteristics and pick the minimal mechanism that satisfies them.

| Problem Signal | Pattern/Mechanism to Consider | Rationale |
|---|---|---|
| Each URL has one handler and simple forms | Page Controller + MVC | Minimal coordination, easy to follow |
| Many routes need shared auth, logging, and exception pipeline | Front Controller | Centralizes cross-cutting request handling |
| Multiple pages participate in one workflow | Application Controller/workflow coordinator | Manages steps and transitions in one place |
| Rich presentation logic, yet View must stay simple and mockable | MVP | Presenter can be tested independently of View |
| Many components react to shared state and framework supports binding | MVVM or reactive ViewModel | State is observable and cleanly synchronized |
| UI has many independent, hierarchical, collaborating regions | PAC or component architecture with boundaries | Scopes state and coordination per region |
| Many pages share layouts/themes | Template View or Two-Step View | Reuses representation construction |
| API needs JSON/XML per contract | Transform View/serializer | Decouples data from representation |
| Content and forms are primarily request/response | Server-rendered MVC | Simpler state and navigation |
| Continuous interactive UI, rich client state | SPA with MVVM/unidirectional state | Fits component lifecycles and client state |

### Decision Questions

1. **Can each action be modeled as an independent request?** If yes, Page Controller/MVC is usually enough.
2. **Do multiple requests belong to one multi-step workflow?** If yes, consider Application Controller or a workflow state machine.
3. **Is there presentation logic needing UI-independent testing?** If yes, MVP or a ViewModel can help.
4. **Do multiple components need to observe the same state?** If yes, MVVM or unidirectional state flow may fit.
5. **Are there multiple independent UI regions that must coordinate?** If yes, separate components/agents and define event contracts.
6. **Must content be shareable/bookmarkable/navigable by URL?** If yes, keep navigation state in the URL rather than hiding it all in component memory.
7. **Which logic is truly business logic?** Put it in application/domain layers; never let Presenters or ViewModels become authoritative decision makers.
8. **Does the pattern reduce overall complexity?** If it only adds interfaces and pass-through layers without useful boundaries, hold off.

## 14. Selection Examples for Three Scenarios

### Scenario A: Profile Update Form

The user opens a profile page, edits name and email, submits the form, and sees a success message or validation errors. Linear interaction, little coupled state.

Appropriate choice:

- Server-rendered MVC with Page Controller.
- Form Object/Request DTO for binding and validation.
- Application service to update the profile.
- ViewModel to re-render the form and errors.
- Post/Redirect/Get after successful save.

No need to add MVP, MVVM, or Application Controller when there is no substantial interactive logic.

### Scenario B: Multi-Step Registration Wizard

The user steps through personal info, verification, plan selection, and confirmation. They can go back, save drafts, experience session expiry, or resume after logging in.

Choices to consider:

- Application Controller/workflow service to coordinate steps.
- State machine describing valid transitions.
- Server-side draft state with ID, access permissions, and expiry.
- ViewModel or MVP/MVVM if individual steps have rich local interaction.
- Server validation per step and full validation before final completion.

Do not let a ViewModel decide that registration is complete or skip the verification step. The backend must confirm workflow state.

### Scenario C: Operations Control Dashboard

The dashboard shows a map, charts, a device list, and alerts. Multiple regions update independently from real-time data; users can filter, select, and trigger actions.

Choices to consider:

- SPA/component architecture for independent UI region updates.
- MVVM or unidirectional data flow for observable state management.
- Split state by feature/panel and define event contracts.
- Application Services/APIs for use cases; backend verifies permissions and state.
- PAC only if an agent hierarchy genuinely helps manage many interactive regions.

Do not adopt PAC merely because a dashboard has multiple panels. Component boundaries with a simple store/event model may be sufficient.

## 15. Avoid Choosing Patterns by Trend

Common selection mistakes:

### Using MVVM for Every Screen

Static pages or simple forms become heavy with extra ViewModels, bindings, and state abstractions. Use MVVM when state and interaction genuinely benefit from it.

### Using MVC While Letting the Controller Handle Everything

MVC does not mean Controllers hold business logic. Controllers should coordinate requests; application/domain layers handle use cases and rules.

### Using Application Controller for Every Button Click

A workflow coordinator helps when multiple steps must coordinate. For independent actions, it often adds pure pass-through boilerplate.

### Using Front Controller as a Bucket for All Logic

Front Controller should manage the shared pipeline and dispatch requests. Feature-specific logic belongs in the appropriate handlers and use cases.

### Using MVP While the Presenter Knows Too Much About Concrete Views

Presenters become hard to reuse and test if they depend on DOM, widgets, or frameworks. Define the View contract at the behavioral level needed.

### Using ViewModel as Domain Model

ViewModels serve state and presentation. Never use them as the source of truth for permissions, pricing, inventory, or business status.

### Splitting Too Many Components/Agents

Every extra boundary adds state-passing, event, and error-handling overhead. Split only when components have relatively independent responsibilities and lifecycles.

## 16. Evolving Patterns in Stages

You do not need to predict every bit of complexity upfront. Structure can evolve as real needs emerge.

```mermaid
flowchart TD
    A[Simple page] --> B[Page Controller + MVC]
    B --> C{Multiple routes need a shared pipeline?}
    C -- Yes --> D[Front Controller]
    C -- No --> E{Multi-step workflow?}
    D --> E
    E -- Yes --> F[Application Controller / Workflow]
    E -- No --> G{Complex presentation logic or state?}
    F --> G
    G -- Need UI-independent View logic tests --> H[MVP or Presenter]
    G -- Rich reactive state --> I[MVVM / Unidirectional State]
    G -- Multiple coordinated UI regions --> J[Component boundaries / PAC when needed]
```

This diagram suggests a problem-driven thought process, not a mandatory roadmap. A system may get a Front Controller from its framework from day one while individual screens stay simple. You can also combine server-side MVC with MVVM inside a client widget.

### Refactor When Specific Signals Appear

- Controllers grow long coordinating multiple use cases: extract application services/workflows.
- Views accumulate state conditionals: introduce a ViewModel or Presenter.
- Multiple components manually sync the same data: centralize state in a bounded store or ViewModel.
- UI logic is hard to test because it is coupled to DOM: extract presentation logic from the View.
- Multiple routes duplicate middleware: use a pipeline/Front Controller or shared framework config.
- Pages construct responses identically: extract shared templates/transformers.

Refactoring should preserve observable behavior, be backed by tests on critical flows, and extract only the part causing friction.

## 17. Testing According to the Chosen Pattern

Patterns shape where logic lives, so they also shape testing strategy.

| Pattern | Testing Focus |
|---|---|
| Page Controller/MVC | Routing, binding, validation, status, ViewModel, and redirects |
| Front Controller | Shared pipeline, filters/interceptors, exception mapping, tracing, and security |
| Application Controller | Workflow transitions, permissions, next steps, and resume/cancel cases |
| MVP | Presenter with mock View contract and fake services |
| MVVM | ViewModel state transitions, commands, async loading, and binding contracts |
| PAC | Agent isolation, event contracts, coordination, and inter-agent state updates |
| Template View | Rendering accurate data, output escaping, accessibility, and layout |
| Transform View | Schema/serialization, content types, and compatibility |

You do not need to test framework internals. Test the behaviors the pattern organizes. For instance, with MVVM, verify the ViewModel transitions from loading to success/error; with Application Controller, verify users cannot skip mandatory steps.

## 18. Evaluation Criteria After Choosing a Pattern

After implementation, check:

- Can you locate where an action is handled without tracing through excessive layers?
- Does state have one clear owner, or is it duplicated across View, Controller, session, and store?
- Are business rules enforced on the backend/domain?
- Can the View change without modifying business logic?
- Can presentation logic be tested independently at the appropriate level?
- Do multiple components communicate through explicit contracts?
- Are loading, empty, error, retry, conflict, and cancellation cases handled?
- Does the pattern reduce duplication or coupling?
- Are class count, boilerplate, and coordination overhead justified by the benefits?

If a pattern forces a small change to touch many files and pass through layers that add no value, revisit the boundaries. Good architecture makes common changes clear and controllable.

## Conclusion

UI patterns related to MVC solve problems at different levels. Page Controller organizes per-page handling; Front Controller provides a shared request pipeline; Application Controller coordinates workflows; MVC separates input, state, and presentation; MVP extracts presentation logic into a Presenter; MVVM manages state through a ViewModel; PAC splits large UIs into collaborating agents; Template/Transform/Two-Step View structure representation generation.

Choose patterns based on state count, coupling between UI regions, workflow steps, reuse needs, and testability. Simple pages usually need only MVC with Page Controllers. Multi-step workflows may call for Application Controllers or state machines. Complex reactive UIs may fit MVP, MVVM, or component state architectures. A pattern creates value only when it clarifies responsibilities and lowers the cost of change; do not add layers merely to follow a design trend.
