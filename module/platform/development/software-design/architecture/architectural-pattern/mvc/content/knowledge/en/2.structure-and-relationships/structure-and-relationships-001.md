# Core Responsibilities of Model, View, and Controller

In the **MODEL_VIEW_CONTROLLER** module, we learn how to organize an application according to Model–View–Controller (MVC) to separate state and business logic, presentation, and interaction handling. This separation helps developers trace the request flow, define data contracts between parts, and systematically handle forms, errors, security, and testing in web applications.

MVC does not require an application to have exactly three classes or three directories named Model, View, and Controller. It is a division of **responsibilities**. A project can implement each responsibility with multiple classes, packages, or components; what matters is that each part has a clear purpose and does not take over another part's work.

## 1. What Problem Does MVC Solve?

As a small application grows, a single request-handling function can easily end up doing everything: reading form data, validating input, applying business rules, querying the database, building HTML, and deciding page navigation. Writing code this way may seem fast at first, but it causes changes in the UI to affect business logic, and changes in business rules to force edits in HTTP-handling code.

MVC divides those concerns into three roles:

| Component | Question the component is responsible for answering | Focus |
| --- | --- | --- |
| **Model** | What data and rules does the application manage? | State, domain-meaningful data, and business behavior |
| **View** | How should information be presented to the user? | HTML, UI templates, formatting, and data display |
| **Controller** | How should the application respond to the interaction just received? | Receiving requests, coordinating processing, and selecting responses |

The three parts collaborate to complete a usage flow. They are not three copies of the same data, nor should they all decide the same rule.

## 2. Model: Managing State and Business Rules

The Model represents data and behavior that are meaningful to the application. The Model answers questions such as: what states an order can have, how the total amount is calculated, when an order is confirmed, or whether a user meets the conditions to perform an operation.

### Primary Responsibilities

- **Represent domain concepts.** For example: **Order**, **OrderLine**, **Product**, **Account**, **Money**, or **Booking**. These objects express concepts the application needs to manage, not merely columns in a database table.
- **Hold and transition valid state.** The Model defines the current state, allowed operations, and state transition conditions. A cancelled order should not be confirmed again if business rules do not allow it.
- **Enforce business rules.** A rule such as "an order must have at least one product before it can be confirmed" belongs to business logic. If this rule is placed only in a controller, another flow might accidentally bypass it.
- **Provide behavior or data access capabilities for application flows.** Depending on the architecture, the Model part can include domain objects, application services, repository interfaces, and state-management components. Storage details are usually placed behind a boundary so business rules do not depend directly on SQL or a specific database management system.

### Model Is Not Synonymous with the Database

A record in the **orders** table may contain **id**, **status**, **created_at**, and foreign keys. That is how it is stored. The Model also expresses the meaning of the data and the valid actions on that data.

Similarly, a class with only fields and getters/setters does not necessarily represent a full Model. If all rules reside in controllers or orchestration services, data objects can become passive "data bags." That is not automatically wrong in every architecture, but the development team needs to place rules in a consistent place so every calling flow is protected.

### Example: Order Rules

~~~java
public final class Order {
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(Product product, int quantity) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be changed");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        lines.add(new OrderLine(product, quantity));
    }

    public Money total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(Money.zero(), Money::add);
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

The example above shows that the Model protects the order's state itself. The Controller can request order confirmation, without having to calculate the total or check every state transition condition itself. In a real application, types like **OrderLine**, **Money**, **OrderStatus**, and the order persistence mechanism are defined to fit the business domain.

## 3. View: Presenting Information and Capturing Interactions

The View is responsible for turning prepared data into content that the user can read or interact with. In web applications, the View is usually an HTML template, an HTML page, a UI component, or a formatted response structure for a client.

### Primary Responsibilities

- **Present data.** Display product names, order status, messages, and necessary information in an appropriate layout.
- **Format for the user.** For example, display dates and times in the selected time zone, format monetary amounts, or translate technical statuses into human-readable labels.
- **Represent UI states.** The View can display error messages attached to form fields, loading states, or empty states based on the provided data.
- **Provide interaction points.** Forms, buttons, and links generate the next request. The View describes the actions the user can perform; the Controller receives and processes the corresponding request.

The View should focus on presentation. It should not query the database directly, decide on its own whether the user has permission to confirm an order, or execute pricing rules itself. If a template has to contain many business conditions, the presentation layer is taking on too many responsibilities.

### Data Passed into the View

The View typically receives a prepared dataset, sometimes called a **view model** or **presentation model**. This can be a dedicated object containing only the fields needed for display, for example:

~~~java
public record OrderPageData(
        String orderNumber,
        String statusLabel,
        String formattedTotal,
        List<OrderLinePageData> lines
) {}
~~~

The View does not need to know which table the data was retrieved from, where calculations were performed, or what kind of database the system uses. It only needs a data contract clear enough for presentation.

For example, a template can use the fields above:

~~~html
<h1>Order <span th:text="${page.orderNumber}"></span></h1>
<p>Status: <span th:text="${page.statusLabel}"></span></p>
<p>Total: <span th:text="${page.formattedTotal}"></span></p>
~~~

This is an example template using Thymeleaf syntax. With React, Vue, JSP, or another technology, the form of the View differs, but the presentation responsibility remains similar.

## 4. Controller: Receiving Requests and Coordinating

The Controller is the entry point for external interactions and translates those interactions into application actions. In web MVC, interactions usually arrive as HTTP requests: visiting a URL, submitting a form, selecting a filter, or clicking a button.

### Primary Responsibilities

- **Receive and interpret requests.** Identify the route, HTTP method, path parameters, query parameters, headers, and body data.
- **Validate data at the input boundary.** Check formats, required fields, length limits, or data types. These checks ensure the request has a valid structure before proceeding deeper into processing.
- **Coordinate the use case.** Call the application service or Model behavior matching the user's intent. The Controller decides which operation to invoke, but should not contain all the business rules itself.
- **Select the response.** After processing, the Controller decides which page to return, which URL to redirect to, or returns JSON with the appropriate HTTP status code.
- **Translate errors into appropriate responses.** Input errors can return the user to the form with messages; missing resources can become HTTP 404; business errors can be mapped to understandable responses.

The Controller is usually the layer closest to HTTP. Therefore, it can know about routes, sessions, cookies, status codes, and request/response formats. The Model should not have to depend on these details to enforce business rules.

### The Controller Should Not Become a Container for Business Logic

A controller with hundreds of lines calculating prices, checking inventory, updating multiple states, and building queries is hard to read and hard to test. Those operations should be moved to Model behavior or an application service named after the use case.

The Controller can still perform coordination. For example, it receives **CreateOrderRequest**, calls **PlaceOrderUseCase**, and then selects the order details page. Coordination is the Controller's responsibility; the conditions for an order to be valid are the business layer's responsibility.

## 5. How the Three Components Collaborate in a Request

Consider the scenario where a user submits an order creation form. A typical flow might proceed as follows:

1. The user opens the order creation page. The browser sends a **GET /orders/new** request.
2. The Controller receives the request and selects the form View. The View displays the input fields.
3. The user fills in the information and submits the form. The browser sends **POST /orders**.
4. The Controller reads the data, validates input structure and format, and then calls the order creation use case.
5. The business layer uses the Model to check rules, create the order, and request persisting the new state through the appropriate storage mechanism.
6. Upon success, the Controller selects a redirect response to the detail page. The next request fetches the necessary data, and the View presents the order.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant C as Controller
    participant M as Model / use case
    participant V as View

    User->>Browser: Open order creation form
    Browser->>C: GET /orders/new
    C->>V: Request form render
    V-->>Browser: HTML form
    User->>Browser: Enter and submit data
    Browser->>C: POST /orders
    C->>C: Validate input structure
    C->>M: Call order creation use case
    M->>M: Apply business rules
    M-->>C: Order creation result
    C-->>Browser: Redirect to detail page
    Browser->>C: GET /orders/{id}
    C->>M: Retrieve order data
    M-->>C: Business data
    C->>V: Provide presentation data
    V-->>Browser: Order details HTML
~~~

The diagram illustrates one common implementation, not a mandatory protocol for every MVC application. An application can return JSON instead of HTML; in that case, the client uses the JSON data to update the UI. The responsibility boundaries can still remain the same: the Controller handles communication, the Model executes business logic, and the UI layer handles presentation.

## 6. Data Contracts Between Components

Components need to exchange data, but should not depend on each other's internal details. Data contracts define what information is sent across a boundary and the meaning of each field.

| Contract | Common exchange direction | Purpose |
| --- | --- | --- |
| Request DTO / Form object | Client → Controller | Describes data submitted by the user |
| Command / use case parameters | Controller → Model or application service | Expresses the action to be performed |
| Domain object / business result | Model → Controller | Returns results with business meaning |
| View model / response DTO | Controller → View or client | Provides only the data needed for presentation |

Not every project needs a separate type for every row. For a small application, some structures may be shared as long as boundaries remain clear. However, passing ORM objects or full entities directly into templates or APIs can expose internal fields, create coupling to the storage structure, and cause database changes to impact the UI.

A practical rule is to send across each boundary only the data needed for the receiving component's job. The Controller does not need to pass the entire HTTP request into the Model; the View does not need to receive a database connection; the Model does not need to know which template is displaying the result.

## 7. Placing Validation, Errors, and Security in the Right Place

A request often goes through several kinds of checks. It is necessary to distinguish their purposes to avoid putting every condition into the same layer.

- **Input structure validation** belongs at the Controller boundary or binding/validation layer: whether a field is present, whether a quantity has a valid format, or whether a string exceeds its limit.
- **Business invariant checks** must be protected in the Model or use case: an empty order cannot be confirmed, a balance cannot be negative if business rules forbid it, or a booking cannot overlap according to defined rules.
- **Access control checks** need to be enforced at the boundary protecting the use case or resource. Hiding a button in the View only improves UX; it does not prevent direct requests to the endpoint.
- **Error presentation** belongs to the response and View: messages should be understandable and must not expose stack traces, SQL queries, tokens, or internal data.

An important business rule should not be checked only in the UI or in a single endpoint. The same use case may be called from the web, an API, a background job, or another internal flow. Placing the rule in the business layer ensures all call paths enforce the same condition.

## 8. Signs of Poor Responsibility Separation

| Sign | Problem | Corrective direction |
| --- | --- | --- |
| Controller calculates prices, updates states, and queries data itself | Controller holds business logic and storage details | Move rules into the appropriate Model, use case, or service; let Controller coordinate |
| View calls the database or decides business rules itself | UI depends on infrastructure and domain logic | Prepare data before rendering; pass an explicit view model |
| Model depends on request, session, or template | Business logic is coupled to protocol and UI | Move HTTP and presentation details out of the Model |
| The same rule is duplicated across multiple controllers | Flows can handle the rule inconsistently | Centralize the rule at a single enforcement point in Model/use case |
| View receives an entire persistence entity with many internal fields | Presentation contract is too broad | Create a response DTO or view model containing only needed data |

Design should not be judged solely by class count or file length. A short controller can still call a service holding too many responsibilities; a Model with many classes can still be tangled if classes have circular dependencies. Trace a specific change: if merely changing how dates are displayed requires modifying business rules, the boundaries may be poorly drawn.

## 9. Testing by Responsibility

The MVC separation helps identify the right types of tests:

- **Model:** unit tests for calculations, state transitions, and business invariants. For example, confirming an empty order must be rejected.
- **Controller:** tests for request/response, data binding, HTTP status codes, redirects, invoking the right use case, and error mapping. Dependencies can be replaced with mocks or fakes where appropriate.
- **View:** tests for rendered content and presentation states with various inputs, such as an order with multiple lines, an empty list, or form errors.
- **Flow integration:** tests where a request travels through Controller, Model, and View or serializer to verify that contracts between parts work together.

You do not need to test the same rule at every layer in the same way. A rule should have focused tests where it is owned; integration tests verify that components connect properly.

## 10. How to Determine Responsibilities During Design

When adding a feature, describe each decision and ask yourself:

1. Does this decision concern data meaning or business rules? Place it in the Model or use case.
2. Does this decision concern display, labels, layout, or formatting? Place it in the View or presentation component.
3. Does this decision concern requests, parameters, HTTP methods, coordination, and responses? Place it in the Controller.
4. Is this decision input validation or a business invariant? Validate input at the boundary; protect invariants in the business layer.
5. Do multiple flows need the same rule? Put the rule in one shared place instead of copying it into each Controller.

For example, with an order cancellation feature: the View shows the Cancel button when appropriate; the Controller receives the cancel request and authenticates the caller; the use case checks permissions and coordinates the operation; the Model protects the state transition condition; the Controller returns the response; the View displays the new status or an error message. This division allows each part to be changed and tested with fewer cross-cutting impacts.

## Conclusion

The Model manages state and protects business rules; the View presents information and provides interaction points; the Controller receives requests, coordinates use cases, and selects responses. When these three responsibilities have clear boundaries, a web application is easier to update in UI, extend in processing flows, and test piece by piece. Use MVC as a principle for organizing responsibilities, while adjusting the number of classes and implementation style to the actual complexity of the application.
