# Trying to Apply the Same MVC Variant to Every Type of UI

MVC is a way of organizing responsibilities, not a single implementation template suitable for every screen and every platform. A website that mainly displays content and forms can work well with server-side Controllers and HTML templates. A dashboard with multiple independently updating regions may require client-side UI components and state. Mobile apps have their own screen lifecycles, navigation, and offline capabilities; desktop apps may need to separate Views from presentation logic for easier testing.

A common mistake is picking one familiar MVC variant and applying it unchanged to every UI. When that happens, server-rendered pages can get turned into unnecessarily complex SPAs; conversely, highly interactive interfaces get forced into sending requests and re-rendering the entire page for every single action. Mobile apps can end up designed like miniature websites, while frontend components get stuffed with business logic that should have been protected on the server.

With the Model–View–Controller module, the goal is cleanly separating state and business logic, presentation, and interaction handling. To preserve that goal, choose how presentation is organized based on the UI type while keeping critical business rules in the application and domain layers. Multiple variants can coexist within the same platform as long as they follow clear use case and data contracts.

## 1. MVC Is a Principle of Separation, Not a Fixed Framework

The three core roles of MVC are commonly interpreted as follows:

- **Model:** state and rules of the application or business domain. In layered applications, the business Model is usually coordinated by application services and repositories.
- **View:** how data and state are presented to the user.
- **Controller:** receives interactions or requests, orchestrates operations, and selects presentation output.

Different platforms implement these three roles differently. A web framework might have a Controller receiving HTTP requests and returning templates. A client-side UI framework might organize interfaces via components, state stores, and event handlers. A desktop app might use controllers/presenters to respond to widget events. Sharing the same terminology does not mean lifecycles, data flows, or deployment boundaries are identical.

### 1.1. Distinguishing MVC Variants from Neighboring Patterns

Several terms are often grouped together even though they describe different aspects:

| Organization | What It Describes | Example |
|---|---|---|
| Page Controller | Each page or group of pages has its own coordinating controller | Order list page controller |
| Front Controller | A single central entry point receives requests and dispatches to the right handler | `DispatcherServlet` in Spring MVC |
| Server-rendered MVC | Server processes requests and renders HTML Views | Spring MVC with Thymeleaf |
| Client-side MVC | UI runs on the client, with client-side model/view/controller roles | Some early JavaScript frameworks or client architectures organized as MVC |
| MVP | Presenter coordinates View via an interface, often suited for UIs needing independent presentation tests | Desktop or mobile apps |
| MVVM | View binds to a ViewModel and state/commands | Many desktop and mobile frameworks |
| Component-based UI | UI composed of components with props, state, and events | React, Vue, Angular |

Page Controller and Front Controller primarily describe server-side request routing. MVP and MVVM are presentation patterns related to MVC, not merely alternative names for MVC. Component-based UI describes how interfaces are composed; a component app can pair with an MVC backend without claiming to be client-side MVC.

### 1.2. What Should Stay Consistent

Regardless of the chosen variant, these principles remain helpful:

- Business rules and invariants must be enforced on the server or authoritative domain.
- Views should not access databases directly or hold critical business logic.
- Controllers/Presenters orchestrate instead of becoming containers for all business logic.
- Data crossing boundaries should have clear contracts such as commands, DTOs, or View Models.
- UI state must have a defined owner.
- Errors, access permissions, and transactions must be handled at layers with sufficient context and authority.

## 2. Why One Variant Does Not Fit Every Interface

Interfaces differ in how users interact, where state lives, how navigation works, and execution environments.

| UI Type | Key Characteristics | Typical Architectural Needs |
|---|---|---|
| Content/form website | Request/response, page navigation, minimal client state | Server-rendered MVC and templates |
| CRUD admin portal | Forms, tables, filtering, pagination, some dynamic interactions | Server MVC or hybrid with small components |
| Highly interactive SPA | Multiple independently updating regions, client state, client routing | API backend paired with component architecture and state/query layer |
| Mobile app | App/screen lifecycle, stack navigation, offline, push, device hardware | Platform presentation pattern like MVVM/MVP with API backend |
| Desktop app | Widget events, multiple windows, local state, OS integration | MVC/MVP/MVVM depending on framework and data-binding level |
| Kiosk or specialized device | Custom inputs, long-lived session state, unstable connectivity | State machine/presentation controller paired with domain services |
| Realtime UI | Continuous events, partial updates, long-lived connections | UI components, event streams, and state synchronization models |

Applying the exact same organization across all of these cases usually leads to one of two extremes: an architecture too heavy for the need, or an architecture incapable of managing interactions cleanly.

## 3. Server-Rendered MVC Variant Fits Request/Response

For content sites, registration forms, simple admin pages, or internal tools, server-rendered MVC is often a clean fit. The Controller receives an HTTP request, invokes a use case, builds a View Model, and returns a template. The browser receives HTML and navigates via new requests or redirects.

```mermaid
flowchart TD
    B[Browser] -->|GET /orders| C[OrderPageController]
    C --> S[OrderQueryService]
    S --> M[Domain / Repository]
    M --> S
    S --> VM[OrderListViewModel]
    VM --> V[Thymeleaf template]
    V --> H[HTML response]
    H --> B
```

Spring MVC example:

```java
@Controller
@RequestMapping("/orders")
public class OrderPageController {
    private final OrderQueryService orders;

    public OrderPageController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping
    public String list(Model model) {
        model.addAttribute("page", orders.getFirstPage());
        return "orders/list";
    }
}
```

This variant fits when most actions can be expressed as HTML requests and responses. Templates can reuse layouts and fragments; validation errors can re-render forms; successes can use Post/Redirect/Get.

### 3.1. Signs to Choose Server-Rendered MVC

- Pages primarily display content, data tables, or forms.
- Each action completes cleanly in a single explicit request.
- Little complex interactive state needs to live on the client.
- SEO, initial HTML delivery, and compatibility with standard browsers are priorities.
- The team wants to minimize runtimes, build pipelines, and client-side state management.

### 3.2. When Server-Rendered MVC Is Over-Applied

If a screen has realtime tables, multiple independent panels, drag-and-drop, concurrent editing, or continuous interactions, re-rendering the entire page after every event feels sluggish and loses transient state. In those cases, add interactive components only where needed, or move that specific feature to an API + client UI.

You do not need to rewrite an entire website as an SPA just because one screen is highly interactive. Content pages can stay in server-rendered MVC while client components are used only for features that need them.

## 4. API Backend and Component Frontend Variant Fits SPAs

SPAs often need multiple UI regions updating independently, interactive state persisting across API calls, and client-side routing. In this model, the MVC backend still plays a clear role: Controllers receive API requests, application services run use cases, and the server returns DTOs. Frontend components organize Views, state, and events on the client.

```mermaid
flowchart LR
    subgraph Client[Browser SPA]
      P[OrderPage]
      F[OrderForm / OrderTable]
      Q[Query cache / UI state]
      A[API client]
      P --> F
      P --> Q
      P --> A
    end
    subgraph Server[MVC backend]
      C[REST Controller]
      S[Application Service]
      D[Domain Model]
      R[Repository]
      C --> S --> D
      S --> R
    end
    A -->|HTTP JSON| C
    C -->|DTO / error response| A
```

### 4.1. What Needs to Be Managed on the Client

- UI state: open/closed dialogs, active tabs, text currently being typed.
- Server state: data fetched from APIs, fetch timestamps, caching, and invalidation.
- Navigation state: routes, query parameters, and browser history.
- Async state: loading, success, empty, error, retries, and cancelled requests.
- Component composition: props, events, and state ownership.

These are concerns a traditional server-rendered Controller does not solve automatically for an SPA. Forcing all state through new requests or trying to mimic page controllers on the client can tangle data flow.

### 4.2. What Must Never Move to the Client

The client can validate inputs for better UX and hide unavailable actions. However, access permissions, trusted values, invariants, and transactions must be verified on the server. A component showing a "Cancel Order" button does not mean the server will accept the cancellation command.

### 4.3. Do Not Call APIs Arbitrarily from Every Component

If every child component calls APIs on its own, a single page can fire duplicate requests, scatter error states, and make caches hard to sync. Designate a page/container or query layer responsible for fetching data, then pass data down to child components. Let a component fetch data itself only when it has an independent boundary and an explicit loading contract.

## 5. Mobile and Desktop Have Distinct Presentation Lifecycles

Mobile and desktop apps are not merely websites displayed on smaller screens. They have different lifecycles, navigation, events, and operational capabilities.

For example, mobile may need to:

- Preserve form state when the app moves to the background and returns.
- Restore screens after the OS recreates an Activity/View Controller.
- Navigate via stacks or tabs.
- Handle camera, location, push notifications, and device permissions.
- Sync data offline and submit later when connectivity returns.

Desktop may need to:

- Manage multiple windows, tabs, or panels.
- Integrate keyboard shortcuts, menus, clipboard, and the file system.
- Preserve state when users resize or rearrange windows.
- Update UI on events from hardware devices or background tasks.

### 5.1. When to Consider MVP or MVVM

MVP can be useful when you want a Presenter coordinating the View via an interface, making presentation logic testable without booting the UI framework. MVVM fits when the platform supports data binding and you want the View observing state/commands on a ViewModel.

You do not have to choose MVP or MVVM merely because an app is mobile or desktop. Look at what component, state, and binding models the framework already provides, and how consistently the team can use them. Pick the pattern suited to the platform's lifecycle and tooling.

### 5.2. Avoid Stuffing Platform Logic into the Domain Model

The Domain Model should not depend on Activities, Views, widgets, or lifecycle callbacks. Logic such as checking whether an order can be cancelled belongs in the domain/application service. The ViewModel or Presenter translates results into screen-appropriate state.

## 6. Hybrid Interfaces: Combining Server Rendering and Components

The choice is not always "all server" or "all SPA". Many applications use server-rendered MVC for most pages while adding interactive components to selected areas. Another option is server-side rendering components and hydrating them on the client.

```mermaid
flowchart TD
    B[Browser] --> C[Server MVC Controller]
    C --> S[Application Service]
    S --> VM[Page View Model]
    VM --> T[HTML layout + server template]
    T --> H[HTML shell]
    H --> B
    B --> JS[Load component bundle]
    JS --> U[Hydrate / mount interactive components]
    U --> API[API endpoints]
    API --> S
```

For example, an order management page can render headers, basic info, and navigation on the server, while mounting advanced filter panels or realtime tables as components. That way, only regions with high interactivity incur client-state complexity.

### 6.1. Benefits and Costs of Hybrid Interfaces

Benefits:

- Keeps initial HTML and navigation simple for most pages.
- Increases interactivity in targeted areas without converting the entire system.
- Enables reusing APIs across other clients.

Costs:

- Requires unifying authentication/sessions between HTML and APIs.
- Requires managing bundles, dependencies, and frontend builds.
- Requires deciding which data comes from the initial View Model versus API calls.
- Can introduce two state mechanisms and two error-handling paths on the same page.
- Requires testing both server-rendered boundaries and component hydration.

Hybrid interfaces pay off only when boundaries are clearly designed. If each region creates its own state store and calls APIs differently, the page becomes harder to maintain than a unified SPA.

## 7. Choose Variants by Interaction Type, Not by Trend

Before deciding, describe how users interact and how state changes.

| Criterion | Server-rendered MVC | SPA/Component UI | MVP/MVVM or Platform Presentation Pattern |
|---|---|---|---|
| Interaction | Page-level request/response | Multi-region updates, continuous async | App/widget events and lifecycle |
| Primary state | Server + form/request; minor client state | Client-side UI state and server state | ViewModel/Presenter and screen state |
| Navigation | Server routes, redirects | Client router paired with APIs | Platform navigation framework |
| Initial HTML/SEO | Natural | Requires SSR/prerender if critical | Usually not a primary goal |
| Offline | Requires custom mechanisms | Can design client caching/sync | Can integrate local storage and sync |
| Testing | Controllers, templates, integration | Components, state, API contracts, E2E | Presenter/ViewModel and lifecycle tests |
| Operations | One web runtime may suffice | Adds bundles, APIs, and state caches | Adds UI-platform-specific structure |

A few guiding questions:

1. Do users frequently update multiple regions without navigating pages?
2. Must interactive state persist longer than one request?
3. Are offline support or background sync required?
4. Must content be crawlable or visible from the initial HTML?
5. Do multiple different clients share the same API?
6. What router, binding, and navigation mechanisms does the UI platform already provide?
7. Can the team operate additional runtimes or build pipelines?
8. Can use cases and Models remain independent of the presentation choice?

There is no single answer for every application. Choose the least complex pattern that meets established requirements, then expand only for features with demonstrated need.

## 8. Example Variant Choices for Three Screens

### 8.1. Profile Update Form

The screen has a few fields, validation, and a save button. The user submits the form and sees the outcome. Server-rendered MVC usually suffices:

- GET displays the form with a View Model.
- POST binds and validates data.
- Application service checks permissions and saves changes.
- Errors return to the form with field errors.
- Success redirects via Post/Redirect/Get.

Converting this simple screen into an SPA adds a router, API client, client state, and error handling without commensurate value.

### 8.2. Admin Table with Filtering and Quick Updates

The screen has combined filters, sorting, pagination, multi-row selection, status updates, and background status display. SPA or hybrid can work:

- Backend MVC provides query/command APIs.
- Page component owns filter and selection state.
- Query layer loads paged data and manages cache.
- Child components display the table, filters, and dialogs.
- Server still verifies permissions and state for every command.

If only one small region updates dynamically, hybrid may suffice instead of converting the entire page into an SPA.

### 8.3. Mobile App Requiring Offline Support

A mobile app needs to save drafts offline, sync later, and restore state when suspended by the OS. MVVM or a presentation architecture matching the mobile framework helps separate View lifecycle from state and commands.

The backend still supplies shared APIs and use cases. The client keeps drafts or offline caches, yet upon sync the server must verify versions, permissions, and invariants; conflicts need an explicit policy instead of silent overwrites.

## 9. Pitfalls When Forcing One Variant Across All UIs

### 9.1. Using Server Page Controllers for Every Interaction

Every minor action sends a request and re-renders the entire page. Transient state such as active tabs, selections, or in-progress typing can be lost; slow networks degrade the experience. Use interactive components or endpoints for regions that genuinely require independent updates.

### 9.2. Converting Every Page to an SPA Unnecessarily

A simple content page has to download bundles, initialize a router, and call APIs before displaying. The team must operate additional client state, build pipelines, authentication flows, and network error handling. Keep server-rendered MVC when it already fits well.

### 9.3. Treating a REST Controller as Another View Variant

A REST Controller returns data representations, typically JSON; it does not render user UI. An API is a communication adapter. Clients can use React, mobile, or another system to present that data.

### 9.4. Forcing Mobile UI to Mirror Website Navigation Structure

Mobile has navigation stacks, lifecycles, and device interactions. Copying website page structure verbatim produces awkward flows and hard-to-restore state. Share use cases/APIs, not necessarily the exact same screen tree.

### 9.5. Putting All State into One Global Store

Global state couples components, makes update origins hard to trace, and risks stale data. Promote state only to the scope that needs sharing; local state belongs near the component that owns it. Server state should have separate caching/invalidation from UI state.

### 9.6. Letting Views or Components Decide Business Rules

Hiding buttons, validating forms, or disabling actions only improves UX. Clients can be modified or APIs called directly. The server must enforce authentication, authorization, and invariants for every request.

### 9.7. Sharing One Model Across All Layers

Persistence entities, Domain Models, API DTOs, and View Models serve different purposes. Using one class for everything ties UI to the database schema, leaks fields, and makes contract evolution hard. Map through DTOs/View Models per use case.

### 9.8. Duplicating Use Cases per UI

HTML Controllers and API Controllers writing order creation or cancellation logic twice will gradually diverge in rules. Have adapters invoke the same application service; each adapter handles only its interface's input/output.

### 9.9. Using One Error-Handling Style for Every Client

HTML forms need to preserve valid inputs and attach errors to fields; APIs need status codes with error codes/DTOs; mobile may need retry or offline states. Error codes and rules can be shared, yet presentation must match the client.

### 9.10. Over-Sharing Components Across Platforms

A button token or color palette can be shared in a design system, yet full web screens do not necessarily translate directly to mobile. Share components when semantics, behavior, and environments are compatible; sharing use cases and data contracts usually brings more value than forcing one shared UI tree.

## 10. Keeping the Business Model Independent of UI Variants

The ability to support multiple UIs depends on Models and use cases not being locked into one presentation framework.

```mermaid
flowchart TD
    W[Web MVC Controller] --> A[Application Use Cases]
    S[SPA API Controller] --> A
    M[Mobile API Adapter] --> A
    D[Desktop Adapter] --> A
    A --> DM[Domain Model]
    A --> P[Repository Ports]
    P --> DB[(Persistence adapters)]
```

Adapters can differ while calling the same use cases. The application service accepts structured commands/queries, checks permissions, and coordinates transactions. The Domain Model enforces business rules. Results are mapped by adapters into View Models, JSON DTOs, or platform-appropriate state.

### 10.1. Using Commands/Queries with Business Intent

A command like `CancelOrderCommand` should express the intent to cancel an order, without containing template or component names. Queries like `GetOrderDetailsQuery` return data needed by the use case; adapters can map it into separate presentation structures.

### 10.2. Never Let the Domain Depend on UI Frameworks

The Domain Model should not import Spring MVC `Model`, React components, Android Activities, or desktop widgets. Those frameworks belong at the UI boundary. Keeping dependencies pointing inward toward application/domain lets you change UIs without rewriting business rules.

### 10.3. Authorizing by Resource and Use Case

Do not check permissions only in the HTML Controller and assume the API is safe because it shares the database. Every adapter must pass through appropriate authorization policies. Application services can accept authenticated actor/context and verify business permissions; web security remains responsible for authenticating requests.

## 11. Evolving Architecture According to Real Needs

You do not need to lock in one variant for the entire product lifecycle upfront. You can evolve feature by feature:

1. Start with server-rendered MVC for simple interactive pages.
2. Standardize application services, commands/queries, and View Models so business logic does not depend on templates.
3. Identify a region with high interaction needs or multiple clients needing data.
4. Create API DTOs and endpoints for that use case while keeping the application service unchanged.
5. Add frontend components for the interactive region; define state ownership and error handling.
6. Measure performance and operational complexity after the change.
7. Expand the new model to other features only when benefits are clear.

If an SPA becomes overly complex, content pages can move back to SSR or server-rendered MVC. If an MVC page has just one highly interactive widget, mount a dedicated component rather than rewriting the entire system.

### 11.1. Evaluation Criteria After Changes

- Number of user steps and time to complete tasks.
- Initial content display time and interaction latency.
- Request count, bundle size, and rendering cost.
- Validation, network, and server error rates.
- Ability to recover state across refreshes, navigation, or lost connectivity.
- Difficulty of testing and maintaining components/use cases.
- Deployment, monitoring, and multi-client support costs.

Do not measure success solely by component count, endpoint count, or adopting a new framework. The goal is serving interactions with clear responsibility boundaries and reasonable cost.

## 12. Testing by UI Variant

Different variants require different test suites, yet all must verify use cases and invariants on the server.

| Scope | Server-rendered MVC | SPA/Component | Mobile/Desktop |
|---|---|---|---|
| Presentation | Controller/View names, templates, and HTML | Props, events, state, component rendering | Presenter/ViewModel and UI state |
| Input | Binding, validation, form errors | Client validation and API error mapping | Form state, commands, and platform validation |
| Navigation | Routes, redirects, PRG | Client router, history, and deep links | Navigation stack, lifecycle restoration |
| Server contract | Controller/service integration | API DTOs, status codes, authorization | API DTOs, offline/sync conflicts |
| End-to-end | Browser forms and page flows | Browser interactions and APIs | UI automation on device/emulator |

Do not use component unit tests to prove server authorization. Do not use Controller tests to prove mobile UI restores state after process death. Choose tests at the right boundary.

### 12.1. Testing Shared Use Cases

Write unit/integration tests for application services and Domain Models to ensure invariants do not depend on UIs. Each adapter then has its own tests for request/response mapping and errors.

### 12.2. Testing UI States

For SPA or mobile, test loading, empty, success, error, retry, and state restoration. For server-rendered MVC, test templates with data, empty states, validation errors, and business errors. These states reflect different lifecycles and should not be forced into a single assertion pattern.

## 13. Checklist for Choosing an MVC Variant

Before deciding how to organize an interface, ask:

1. Is the UI mainly request-based content/forms, or does it involve continuous interaction?
2. Which state must survive across requests, routes, or app lifecycles?
3. Who owns state: server, page/container, component, or ViewModel?
4. Are initial HTML, SEO, offline mode, realtime updates, or device integrations required?
5. What router, binding, component, and lifecycle mechanisms does the platform already provide?
6. Does the server expose stable use cases/APIs for multiple UIs to share?
7. Are View Models, API DTOs, and Domain Models separated by purpose?
8. Are access permissions and invariants enforced on the server?
9. Does error handling fit HTML, APIs, and native UIs?
10. Are caching, navigation, and state synchronization clearly defined?
11. Does the test suite cover the platform's real lifecycles and interactions?
12. Are runtime, build, deployment, and operational costs proportional to the benefits?
13. Can it be adopted per feature and evolved gradually instead of converting the entire application?

## Conclusion

Trying to force the same MVC variant onto every type of UI usually makes the architecture either over-complicated or incapable of supporting how users interact. Server-rendered MVC fits request/response content and forms; SPAs require components, client state, and API contracts; mobile/desktop apps must respect platform lifecycles and presentation mechanisms; hybrid interfaces can combine server rendering with components in highly interactive areas. Whatever the choice, keep business rules and access control on the server/domain, separate View Models from DTOs and entities, define state ownership, and test at the proper boundaries. Pick variants based on interaction needs and operational costs per feature, not out of a desire to apply one uniform mold across the entire product.
