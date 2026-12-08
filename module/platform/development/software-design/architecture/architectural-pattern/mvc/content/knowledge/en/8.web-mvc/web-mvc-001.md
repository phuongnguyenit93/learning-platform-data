# Differences Between Web MVC and Classic Interactive MVC

Model–View–Controller (MVC) is a way of organizing software into three responsibilities: managing application state and rules, presenting information, and receiving then interpreting user interactions. However, MVC is used across many different environments. A desktop application that continuously interacts with the user has a different lifecycle and data exchange model than a web application that handles requests over HTTP.

Therefore, web MVC inherits the idea of separating Model, View, and Controller, but the way the three components collaborate has changed according to the request–response environment, the browser, the network, and the server. Understanding this difference helps design proper boundaries, avoiding bringing desktop application thinking into web Controllers or treating every class named Model as the same kind of object.

This lesson places web MVC in the broader context of the Model–View–Controller architecture, focusing on the interaction lifecycle, the role of each component, state management, and how web frameworks implement this pattern.

## 1. Objectives

After this lesson, you can:

- Explain the continuous interaction flow in classic MVC and the request–response flow in web MVC.
- Compare the roles of Model, View, and Controller in both environments.
- Understand the impact of HTTP, statelessness, and the network boundary on the request lifecycle.
- Distinguish the Domain Model from the Model object used to pass data to the View in a web framework.
- Describe how a web Controller routes requests, binds data, invokes business logic, and selects a response.
- Recognize when a web application also has browser-side MVC or an SPA architecture.
- Choose testing approaches suited to each component and interaction flow.

## 2. Classic Interactive MVC

MVC originated in the context of applications with graphical user interfaces and a running interactive process. The user clicks a button, types on the keyboard, drags and drops, or selects an item; the application receives the event, updates state, and refreshes the relevant parts of the interface.

In the classic organization, the three components typically collaborate as follows:

- **Model** manages the state and rules of the application. It does not need to know whether that state is presented using a window, a chart, or a table.
- **View** reads state from the Model and presents it to the user. A single Model can be displayed by multiple Views.
- **Controller** receives input events and translates them into appropriate actions on the Model or controls how the View responds.

A common characteristic is that the Model sends notifications when state changes. Views observing the Model can receive the notification and update their corresponding display. The Observer or publish–subscribe mechanism is often used to reduce direct coupling between the Model and View.

### 2.1. Event Flow in an Interactive Application

Consider a desktop application displaying an account balance. The user clicks the refresh button; the Controller handles the event and asks the Model to load or update data; when state changes, the View observing the Model updates the balance.

~~~mermaid
sequenceDiagram
    actor User as User
    participant View as View
    participant Controller as Controller
    participant Model as Model

    User->>View: Click refresh button
    View->>Controller: Forward UI event
    Controller->>Model: Request balance update
    Model->>Model: Update state
    Model-->>View: Notify state changed
    View->>Model: Read new balance
    View-->>User: Display balance
~~~

This flow takes place within the same application or the same process environment. There is no need to create an HTTP request for every button click. The View and Controller can exist for the entire duration the window is open; the Model can also be observed by multiple Views.

### 2.2. A Model Can Serve Multiple Views

Suppose an inventory management application has a Model containing stock quantities. The same Model can be presented by:

- A table listing quantities by product.
- A chart showing inventory levels over time.
- A warning label when stock drops below a threshold.
- A detail window for the currently selected product.

When the stock quantity changes, the relevant Views can be notified and updated. This prevents business state from being duplicated into separate copies across each screen.

Not every variant of classic MVC uses the exact same notification mechanism. Some designs let the View actively read the Model when needed; some frameworks combine Controller and View in their own way. Observer is a common implementation choice, not the sole mandatory condition for a design to be called MVC.

### 2.3. Lifecycle and State

Classic interactive applications usually have a continuous event loop. UI objects can hold state such as cursor position, selected item, unsaved content, focus state, and animation state.

The Model typically lives in the process's memory or is accessed through service objects within the same application. Data can be persisted to files or a database, but UI interactions do not need to reinitialize the entire flow for every event.

This creates a sense of immediate feedback: an event enters the Controller, state changes, the View updates, and the user continues interacting on the same screen.

## 3. MVC on the Web

A web application introduces a network boundary between the browser and the server. The user interacts with HTML, CSS, and JavaScript in the browser; when it needs to communicate with the server, the browser sends an HTTP request. The server processes the request and returns an HTTP response.

In the common server-rendered web MVC model:

- **Controller** receives the request by route and HTTP method, converts input data into parameters or a request object, invokes business logic, and decides the response type.
- **Model** represents the data and business rules that the request needs to use. Depending on the framework, the name Model may refer to a group of business objects, data serving the View, or the entire data layer of the application.
- **View** is typically a template or a mechanism for creating a representation. For an HTML UI, the View combines the provided data to generate HTML sent back to the browser.

The browser displays the response and continues receiving interactions. A subsequent action may send a new request to the server.

### 3.1. Request–Response Flow

For example, a user opens the create order page, enters data, and submits the form:

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Router as Router / Dispatcher
    participant Controller as Controller
    participant Service as Application Service
    participant Model as Domain Model
    participant View as Template View

    User->>Browser: Open create order page
    Browser->>Router: GET /orders/new
    Router->>Controller: Route request to action
    Controller->>View: Request form rendering
    View-->>Browser: HTML response
    Browser-->>User: Display form

    User->>Browser: Enter data and submit
    Browser->>Router: POST /orders
    Router->>Controller: Route request to action
    Controller->>Controller: Bind and validate input
    Controller->>Service: Invoke use case
    Service->>Model: Enforce business rules
    Model-->>Service: Business result
    Service-->>Controller: Operation result
    Controller-->>Browser: Redirect or response
    Browser->>Router: GET result page (if redirected)
    Router->>Controller: Handle new request
    Controller->>View: Prepare display data
    View-->>Browser: HTML response
    Browser-->>User: Display result
~~~

Unlike classic interaction, submitting a form creates a separate request. The server processes the request, generates a response, and finishes that execution. If using the Post/Redirect/Get (PRG) pattern, the response after POST instructs the browser to navigate to another URL using GET; this GET is a new request.

### 3.2. Routes and HTTP Methods Determine the Entry Point

In a desktop application, the Controller usually receives events from a specific UI component such as a button or menu. In a web application, a router or dispatcher typically selects a Controller action based on the URL, HTTP method, and sometimes content type or other routing conditions.

For example:

| Request | Common Purpose | Controller Action |
|---|---|---|
| GET /orders | View order list | Display list |
| GET /orders/42 | View specific order | Display details |
| GET /orders/new | Open form | Display form |
| POST /orders | Create new order | Process creation data |
| GET /orders/42/edit | Open edit form | Display edit form |
| POST /orders/42 or PUT /orders/42 | Update order per API contract | Process update |
| DELETE /orders/42 | Delete or cancel resource per contract | Process deletion request |

These routes are illustrative examples. Frameworks may support method override from HTML forms or use different HTTP methods depending on conventions. What matters is that the URL and method form the communication contract of the entry point.

### 3.3. How a Web Controller Handles a Request

A web Controller typically performs a sequence of tasks:

1. Receive the request selected by the router.
2. Read path variables, query parameters, headers, cookies, or body according to the contract.
3. Bind data into parameter types or a request DTO.
4. Validate structure and input constraints.
5. Authenticate and check access permissions per application configuration.
6. Invoke a use case or application service.
7. Choose an appropriate View, redirect, or response body.
8. Return the response to the client.

The Controller should keep an orchestration role. If it directly contains all pricing rules, state transitions, business authorization checks, and data access, the Controller will bloat and become hard to reuse. Business rules should reside in the Domain Model or appropriate use cases.

## 4. Comparing the Roles of Model, View, and Controller

The names of the three components are preserved, but the execution context changes how they collaborate.

| Aspect | Classic Interactive MVC | Server-Rendered Web MVC |
|---|---|---|
| Entry point | Keyboard, mouse events, UI interactions | HTTP request routed by URL and method |
| Controller | Interprets events and controls actions in the UI | Handles requests, binds data, invokes business logic, and selects the response |
| Model | Application state and rules in an interactive environment | Data and business rules used during request processing; may coordinate repositories/services |
| View | Active UI object reading Model state | Template or representation generator, typically producing HTML for the response |
| View updates | Can receive notifications from the Model and update directly | Usually renders a new response; partial updates via AJAX or realtime mechanisms |
| Communication | Usually within the same process | Has a network boundary between client and server |
| Lifecycle | Can span the lifetime of a window or interactive session | Each request has its own processing lifecycle; the browser maintains the interactive session |
| Temporary state | Can be held directly in UI objects or the Model | Must be explicitly managed in the browser, session, token, server, or data store |
| Responsiveness | Usually occurs within an event loop | Depends on network round trips and server processing time |

This table describes two common forms. Frameworks and MVC variants may divide responsibilities differently. When reading a specific framework, examine its execution flow and contract rather than relying solely on class names.

## 5. Key Changes When Moving to the Web Environment

### 5.1. UI Events Are Translated into Requests

In a classic interactive application, a button click can directly call a Controller method in the same process. In a web application, the browser can handle some events entirely on the client side; when it needs the server to perform business logic, the browser sends a request.

For example:

- Selecting a tab may only change the UI inside the browser.
- Typing into a search box may filter a list on the client.
- Clicking "Save order" usually sends a POST to the server.
- Clicking "Cancel order" sends a request for the server to check permissions and state, then execute the business logic.

Not every event in the browser needs a request. Distinguishing presentation actions from actions requiring server data or rules helps reduce round trips and keeps responsibilities in the right place.

### 5.2. HTTP Is Stateless at the Protocol Level

HTTP does not automatically maintain business state between two requests. The server cannot assume by default that the next request comes from the same user, the same window, or the same Controller object that handled the previous request.

If state needs to be maintained across interactions, the application must choose explicit mechanisms:

- **Database:** stores durable business data such as orders, profiles, and workflow state.
- **Session:** holds a limited amount of temporary state tied to a user session, typically via a session cookie.
- **Cookie:** stores small pieces of information on the browser side according to appropriate security and size policies.
- **Token:** carries authentication information or references to state per the system's design.
- **Hidden fields or URLs:** pass necessary data between steps, though all values must still be treated as untrusted data and re-validated.
- **Browser state:** holds UI state such as the active tab, text currently being typed, or expanded items.

HTTP statelessness does not mean a web application has no state. It means the protocol does not automatically preserve business context between requests; the application must intentionally reconstruct or look up that context.

### 5.3. Controller Lifecycle and Shared Objects

In some classic applications, a Controller can live alongside the View and hold information for the interactive session. In a web framework, an action is typically invoked to handle a specific request.

Note that the lifecycle of a Controller object depends on the framework. For instance, Spring MVC manages Controllers as singletons by default; the same instance can serve many concurrent requests. Therefore, do not store request-specific or user-specific data in mutable instance fields of a Controller. Request data should live in method parameters, local variables, or components with an appropriate scope and synchronization.

### 5.4. Web Views Are Typically Generated Representations

In classic interactive MVC, the View is usually a UI object living in memory that updates when the Model changes. In server-side web MVC, a template is typically executed to produce an HTML response. Once the request ends, that render pass is complete; the browser receives the HTML and builds the DOM for display.

If the Model changes afterward, the already-sent HTML page does not automatically change. The browser needs to send a new request, fetch updated data, or receive updates through a realtime mechanism such as WebSocket or Server-Sent Events.

This explains why a server-rendered web page is often viewed as a snapshot of the data at the time the response was generated, rather than a View directly observing a Model object on the server.

### 5.5. The Network Boundary Changes Error Handling

Within the same desktop process, a Controller can immediately receive an exception or method return value. On the web, a request can time out, lose connection, be retried, or receive an error response from the server.

The application needs to distinguish:

- Input data errors.
- Business rule errors.
- Authentication or authorization errors.
- Conflicts caused by changed state.
- Network or infrastructure errors.

For write operations, duplicate requests, transactions, and idempotency must be considered. The browser failing to receive a response does not prove the server did not execute the operation.

## 6. Web MVC Example with Spring MVC

Spring MVC is an example of a pattern where a Controller receives HTTP requests, coordinates with the business layer, and chooses a template or response body. The example below illustrates a server-rendered order creation flow.

~~~java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/new")
    public String showForm(org.springframework.ui.Model viewModel) {
        viewModel.addAttribute("form", new CreateOrderForm());
        return "orders/new";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors,
            org.springframework.ui.Model viewModel) {

        if (errors.hasErrors()) {
            return "orders/new";
        }

        OrderId id = orderService.create(
            new CreateOrderCommand(form.getProductCode(), form.getQuantity())
        );

        return "redirect:/orders/" + id.value();
    }

    @GetMapping("/{id}")
    public String show(
            @PathVariable UUID id,
            org.springframework.ui.Model viewModel) {

        viewModel.addAttribute("order", orderService.getDetails(id));
        return "orders/detail";
    }
}
~~~

Types such as `CreateOrderForm`, `CreateOrderCommand`, `OrderId`, and `OrderService` represent application contracts or components whose declarations are omitted to focus on the MVC flow.

This example can be read step by step:

- `GET /orders/new` asks the Controller to prepare data for displaying the form.
- The `orders/new` template generates HTML and returns it to the browser.
- `POST /orders` sends form data to the `create` action.
- Binding and validation check the data before invoking business logic.
- `OrderService` executes the use case and returns the order identifier.
- The Controller redirects to the detail URL.
- `GET /orders/{id}` reads the necessary data and renders the detail page.

In this example, the parameter `org.springframework.ui.Model` is an object carrying attributes for the View. It is not synonymous with the business Domain Model. Naming the variable `viewModel` helps avoid confusion when reading the code.

A Controller can return a template name, a redirect, or a response body depending on the endpoint type. For an API, an action can return a JSON DTO instead of an HTML View name. The idea of separating responsibilities remains useful even when the representation is not an HTML page.

## 7. Browser-Side MVC and SPA Applications

Modern web applications do not always render all HTML on the server. A Single-Page Application (SPA) usually loads an initial HTML shell and JavaScript; the client then controls navigation, updates the DOM, and sends requests to an API to fetch or write data.

In this case, two MVC boundaries—or variants close to MVC—can exist:

1. **Server side:** Controller/API endpoint receives HTTP requests, invokes business logic, and returns JSON or another representation.
2. **Browser side:** UI components receive user events, update client-side state, and re-render UI regions.

~~~mermaid
flowchart LR
    subgraph Browser["Browser"]
        View["View / Components"]
        ClientController["Client Controller / Router"]
        ClientState["Client State"]
        View -->|"User events"| ClientController
        ClientController -->|"Updates"| ClientState
        ClientState -->|"Renders"| View
    end

    subgraph Server["Server"]
        Route["API Router"]
        ApiController["API Controller"]
        UseCase["Application Service"]
        Domain["Domain Model"]
        Route --> ApiController
        ApiController --> UseCase
        UseCase --> Domain
    end

    ClientController <-->|"HTTP request / JSON response"| Route
~~~

Several points need to be distinguished:

- Client-side state can hold data for the UI, but it is not a trusted source for security or business rules.
- The API Controller still needs authentication, authorization, input validation, and use case invocation.
- The Browser View can update immediately when state changes without reloading the entire page.
- Critical data still needs to be validated and persisted on the server side.
- Not every SPA is organized using MVC; many applications use MVVM, Flux, Redux, or other component-based organizations.

An SPA does not eliminate HTTP request–response when calling APIs. It adds a browser-side interaction loop, while communication between the browser and the server still crosses the network boundary.

## 8. Comparing State Management Approaches

State is one of the differences with the greatest impact on design.

| State Type | Classic Interactive Application | Web Application |
|---|---|---|
| Business state | Can reside in an in-memory Model and be persisted when needed | Usually read/written through application services and data stores |
| UI state | Resides in View or Controller objects | Resides in DOM, JavaScript state, forms, or URLs |
| Login state | Can be tied to the running application session | Cookies/sessions or tokens per the authentication mechanism |
| Multi-step state | Can be kept in an interactive session object | Sessions, database drafts, tokens, or validated client data |
| Concurrent state | Usually handled in-process or via synchronization | Multiple requests and users can update the same resource |
| State after closing UI | May be lost if unsaved | Can be restored from server, URL, or browser storage depending on design |

A web application should not treat the session as a storage place for all business data. Sessions are suitable for certain temporary state and user context, whereas critical data needs its own persistence, authorization, expiration, and concurrency policies.

Similarly, never trust data sent back by the client just because the server previously generated it. Hidden fields, query parameters, and local storage can all be modified. The server must verify permissions, state, and validity at processing time.

## 9. Consequences for Design and Testing

### 9.1. Separation of Responsibilities

When designing web MVC:

- Keep the Controller focused on HTTP, binding, orchestration, and response selection.
- Place business rules in the Domain Model or use cases.
- Use DTOs or form models to define allowed input and output data.
- Use Views or templates to present data.
- Use repositories or appropriate adapters to access persisted data.
- Do not store request or user state in shared Controller fields.

These boundaries allow the same use case to be invoked from a web form, an API, a background job, or a message consumer without duplicating business rules.

### 9.2. Testing Classic Interactive MVC

Test groups usually focus on:

- Model: state, behavior, and invariants.
- Controller: input events are translated into appropriate actions.
- View: Model data is presented accurately.
- Interaction: when the Model changes, the View updates according to the designed mechanism.

Test doubles for the Model or event emitters can be used to test the Controller and View without spinning up the full UI.

### 9.3. Testing Web MVC

In a web application, the HTTP contract and network boundary must also be tested:

- The router selects the right Controller based on URL and method.
- Binding and validation produce the right results.
- The Controller invokes the use case with normalized data.
- The response has the appropriate status, headers, redirect, or body.
- The View is rendered with the right attributes.
- Business errors and system errors are translated into safe responses.
- Authentication, authorization, and CSRF are checked in relevant flows.

With Spring MVC, `MockMvc` can verify request mappings, models, views, and responses without opening a real HTTP port. Integration tests remain necessary for components such as the database, security, and server configuration.

### 9.4. Testing SPA Applications

In addition to testing the server API, SPAs need to verify:

- Components render accurately according to client state.
- User events update state properly.
- Client-side navigation and URLs behave consistently.
- Loading, success, empty, and error states are presented properly.
- Failed or timed-out requests do not leave the UI in an unrecoverable state.
- Permissions and business rules are still enforced by the server.

Component tests should not be seen as a replacement for API tests or end-to-end integration tests.

## 10. Common Misconceptions

### Web MVC Is Identical to Desktop MVC

Both preserve the idea of separating Model, View, and Controller, but the environment and lifecycle differ. Desktop typically has a continuous event loop and active Views; server-side web MVC typically processes a request and generates a response.

### HTTP Statelessness Means the Application Has No State

HTTP does not automatically store business context across requests. Applications can still use sessions, cookies, tokens, databases, or browser state. What matters is identifying where state is stored and who is authorized to change it.

### Web Controllers Are Where All Business Logic Lives

A Controller is the entry point of the web protocol. It should not become the place holding all system rules. Moving business logic into use cases and the Domain Model improves reuse, testability, and consistency across entry points.

### Model Is Always a Single Class

In web frameworks, the word "Model" may refer to the data object passed to the View, the Domain Model, a read model, or the data layer of the application. You must inspect the framework API's context to know exactly which class is being discussed.

### View Is Just the Browser

The browser is the display and interaction environment. In server-side MVC, the View is typically a server-side template producing HTML; in an SPA, client-side components may play the role of the View. A JSON response is also a representation exposed by an API, even though it is not an HTML template.

### Every Browser Interaction Must Send a Request

Many actions such as opening a tab, collapsing a panel, or filtering an already-loaded list can be handled on the client. Only send a request when server data, confirmation, or action is required.

### The Model Automatically Updates Every View on the Web

An HTML response that has already been sent does not change automatically when server data changes. To update an open interface, the client needs to reload, call an API, poll, or receive notifications through a realtime mechanism.

## 11. Process for Choosing an MVC Organization for a Web Application

When designing a feature, follow these steps:

1. **Identify where interaction takes place.** Is the user interacting on a desktop application, a server-rendered HTML page, or an SPA?
2. **Identify entry points.** Are they UI events, routes and HTTP methods, or API endpoints?
3. **Identify state.** Which parts are UI state, which parts are business data, and which parts must persist across multiple requests?
4. **Place rules in the Model or use cases.** Ensure the same business logic does not depend on a single Controller.
5. **Define request and response contracts.** Use form models/DTOs and representations suited to the client.
6. **Choose how to render or update the View.** Server-side templates, client-side components, or a combination of both?
7. **Design handling for duplicate and concurrent requests.** Consider transactions, versioning, idempotency, and access permissions.
8. **Test along the boundaries.** Test business logic, routing, binding, responses, Views, and integration flows.

Before finishing, ask yourself:

- Is the Controller receiving internal events or HTTP requests?
- Can requests be handled independently without relying on Controller state fields?
- What data needs to be stored between requests, and where is it stored?
- Is the View updated from a new response or from client state?
- Does the Domain Model depend on templates, HTTP, or JavaScript?
- Can the same use case be invoked from an API or background job?
- Have network errors, duplicate requests, and concurrent updates been considered?

## 12. Conclusion

Classic interactive MVC organizes a continuous event loop: the Controller receives actions, the Model changes state, and the View can be notified to update immediately within the application. Web MVC preserves the idea of separating responsibilities but places them into an HTTP request–response flow: a router selects a Controller, the Controller invokes business logic and chooses a response, and the View typically generates a representation sent back to the browser.

Differences in lifecycle, state, and the network boundary affect how Controllers, Views, storage, and testing are designed. When these points are clearly understood, you can build server-rendered applications or SPAs while keeping business rules independent, communication contracts clear, and the interactive experience consistent.
