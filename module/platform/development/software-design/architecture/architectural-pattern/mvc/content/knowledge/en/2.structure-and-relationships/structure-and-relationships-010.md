# Criteria for Identifying Boundary Violations

In an application built on the **Model–View–Controller (MVC)** pattern, the Model manages application state and rules, the View is responsible for presentation, and the Controller receives interactions and coordinates the processing flow. These three roles must collaborate to complete a request, so calling each other or exchanging data is normal. Problems arise when one role starts owning work belonging to another role, depends on another part's implementation details, or causes a local change to ripple across multiple components.

Identifying boundary violations is an essential step when designing and evaluating MVC. Looking only at package or class names, we might see separate `controller`, `model`, and `view` folders while responsibilities inside remain tangled. Conversely, an application with few classes can still have healthy boundaries if each component has a clear purpose and communicates through stable contracts.

This lesson presents criteria you can use to inspect source code, trace a request, spot abnormal signs, and decide where responsibilities should be moved. Examples focus on Java web applications, forms, error handling, security, and testing in MVC.

## 1. What Do Boundaries Mean in MVC?

A boundary is the dividing line of responsibility, decision-making authority, and dependency between components. It answers three questions:

1. Which component is responsible for a decision or rule?
2. Which details of another component is a given component allowed to know?
3. Through what data and contracts do components exchange information?

For example, when a user submits an order creation form:

- The Controller knows which URL the HTTP request arrived from, which parameters were sent, and which web response to return.
- The Model or business service decides whether the order is valid, how prices are calculated, and which state transitions are allowed.
- The View decides how to present order info, form fields, and error messages.

The Controller needs to invoke business logic and receive results to respond. The View needs to receive data supplied by the Controller. This collaboration is not a boundary violation. A violation occurs when the Controller decides discount policies itself, the View queries inventory itself, or the Model has to know `HttpServletRequest` to enforce ordering rules.

A normal responsibility flow can be visualized as follows:

~~~mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Interaction / request| C[Controller]
    C -->|Command / input data| M[Model and business logic]
    M -->|Business result| C
    C -->|Presentation data| V
    V --> U
    M <--> R[Repository / data store]
~~~

The diagram generalizes a web application. Frameworks may organize details differently: some frameworks let the View send requests to the Controller through the browser, while some provide a Model object for the Controller to pass data to the View. What must be preserved is that business responsibilities do not get tied to UI details or the HTTP protocol.

## 2. Core Criteria for Evaluating Boundaries

No single metric is sufficient to declare an MVC design good or bad. Combine the criteria below and observe their practical impact.

### 2.1. Responsibility and Reasons to Change

A component should focus on a cohesive set of related responsibilities. When a class changes frequently for unrelated reasons, that is a sign responsibilities are mixed.

For example, `OrderController` changes when:

- URLs or HTTP methods change.
- Pricing calculation rules change.
- Database table structures change.
- HTML layouts change.

A Controller that has to change for all those reasons is likely doing too much. A Controller may need adjustments when request contracts or coordination change, but it should not become the owner of pricing policies and storage details.

Ask yourself: **If only one business rule changes, which components are forced to change?** If the answer frequently includes multiple Controllers and Views, the rule may be in the wrong place or duplicated.

### 2.2. Depth of Dependency on Another Component's Details

A component with clear boundaries should depend on necessary contracts without needing to know how another component performs its internal work.

Signs of overly deep dependency include:

- The Model directly accepts `HttpServletRequest`, `HttpSession`, or web-framework-specific data types.
- The View invokes repositories or opens database connections itself.
- The Controller directly manipulates table structures, SQL statements, or ORM mapping details.
- Business logic produces HTML, template names, or HTTP status codes.
- Multiple classes must access each other's internal fields to complete one operation.

Using an interface or DTO does not automatically create a good boundary. That contract also needs to be stable, meaningful, and expose only the data the caller actually needs.

### 2.3. Centralization of Data and Rules

Important state requires a consistent place of management. If the same rule is implemented across multiple Controllers, multiple Views, or multiple entry channels, those copies can diverge.

For example, the rule that an order can only be cancelled when in `PENDING` status should be protected by the Model or business service. If the website checks this condition while the API updates the status directly without checking, the application has two conflicting interpretations of the same rule.

Ask: **If a rule changes, is there one clear place to update and test it?** If you have to hunt down multiple copies or rely on the UI hiding an action button, data and business boundaries may be wrong.

### 2.4. Data Contracts Between Components

Data crossing a boundary needs a clear shape and meaning. Web requests, business objects, ORM records, and display data serve different purposes.

For example:

| Data | Purpose | Component typically using it |
|---|---|---|
| Request parameter | Raw data sent by client | HTTP boundary / Controller |
| Form object or request DTO | Input contract listing fields the client is allowed to send | Binding and validation |
| Command | Business intent turned into structured data | Business service / Model |
| Entity or domain object | State and rules of the business domain | Model |
| View model | Data prepared for presentation | Controller and View |

Not every application needs all five object types. A small application can share some data types. The criterion is avoiding letting presentation data or HTTP details accidentally become the long-term contract of the Model.

For instance, do not send an entire entity with many internal fields to the browser just because the View needs to display the order name and status. A view model containing only needed fields generally reduces coupling and prevents unintended data leaks.

### 2.5. Ownership of Side Effects and Transactions

Operations such as writing to the database, sending emails, publishing events, updating stock, or calling external services are all side effects. Clearly define which component coordinates them and which scope must remain consistent.

The Controller should not split a business operation into separate discrete writes if doing so breaks atomicity. The Model or application service is usually where the use case and transaction boundary are coordinated.

For example, creating an order may need both reserving stock and saving the order. If those two operations succeed or fail independently, the application might create an order without reserving inventory. Defining transaction boundaries, handling contention, and recovering from errors belong to business and storage design—not left to chance by how a Controller returns a response.

### 2.6. Independent Testability

Good boundaries make it possible to test one responsibility without booting the entire system.

- Order state transition rules can be tested using domain objects and input data.
- Controllers can be tested with mocked services to verify coordination, binding, and responses.
- Views can be tested with sample data to verify display and output escaping.
- Integration tests can confirm repositories and transactions work properly with the database.

If testing a simple pricing rule requires spinning up a Servlet container, template engine, database, and session, that indicates the rule depends on too many details.

### 2.7. Trust and Security Boundaries

An architectural boundary is also where data crosses from a less-trusted zone into an application-controlled zone. Data from the browser is not trustworthy merely because it was bound into a Java object.

Questions to ask:

- Which fields are permitted to come from the client?
- Which fields must be re-derived from trusted server sources?
- Where are resource access permissions checked?
- Where is dynamic data escaped before being inserted into HTML?
- How are queries parameterized in the data access layer?

Hiding a button in the View does not replace server-side permission checks. Input DTOs restrict which fields are bound, but do not replace authentication, authorization, or business rule checks.

## 3. Common Signs of Boundary Violations

The signs below are **code smells** to start an investigation, not rigid rules declaring a design wrong on sight. Consider frequency, complexity, and impact when changes occur.

### 3.1. Fat Controller: Controller Contains Business Logic

The Controller contains many conditional branches, pricing formulas, business authorization rules, queries, and data updates. Request-handling methods grow so long that the main flow becomes hard to spot.

Example:

~~~java
@PostMapping("/orders")
public String create(OrderForm form) {
    Product product = productRepository.findById(form.getProductId())
            .orElseThrow();

    if (product.getStock() < form.getQuantity()) {
        return "orders/out-of-stock";
    }

    BigDecimal total = product.getPrice()
            .multiply(BigDecimal.valueOf(form.getQuantity()));

    if (form.getCouponCode() != null
            && form.getCouponCode().equals("SAVE10")) {
        total = total.multiply(new BigDecimal("0.90"));
    }

    Order order = new Order(product, form.getQuantity(), total);
    orderRepository.save(order);
    product.setStock(product.getStock() - form.getQuantity());

    return "redirect:/orders/" + order.getId();
}
~~~

The Controller above reads data, checks stock, calculates discounts, creates an order, and mutates stock. These rules are hard to reuse in an API or background job, and hard to test independently.

The corrective direction is to move the order-creation operation into a business service. The Controller keeps request reception, converting data into a command, invoking the service, and choosing the response.

### 3.2. Smart View: View Decides Business Logic Itself

The View does not merely present data; it also:

- Computes final prices or applies coupon codes itself.
- Decides on its own whether the user is allowed to perform an action.
- Calls repositories or queries data.
- Mutates business state itself when the user clicks a button.

A conditional expression to show or hide an element based on data already provided by the Controller is normal. The problem arises when the View becomes the place deciding whether a rule is valid. For example, a View can hide the cancel button when the status does not permit cancellation to improve UX, but the Model must still reject invalid cancel commands.

### 3.3. Anemic Model or Model Serving Only as Pass-Through

Another sign is Model classes containing only getters/setters or raw data, while all rules are pushed into Controllers or a catch-all utility class. This can make business state vulnerable to being mutated from many places.

However, do not conclude that every entity with little behavior is wrong. Some applications use transaction scripts or application services with simple entities and still maintain sound boundaries. Evaluate whether rules are centralized, protected, and tested consistently, rather than forcing every entity to have many methods.

### 3.4. Model Depends on HTTP or UI

If a business class needs to know URLs, sessions, cookies, templates, or HTTP status codes to decide whether an operation is allowed, presentation details have leaked into the Model.

Improper example:

~~~java
public Order create(HttpServletRequest request) {
    String customerId = request.getSession()
            .getAttribute("customerId").toString();
    // Execute order creation rules...
}
~~~

The Model should receive business-meaningful data such as `customerId` and `CreateOrderCommand`. The Controller or authentication layer at the web boundary is responsible for extracting identity from the request context and passing verified details into the use case.

### 3.5. Controller or View Knows Storage Structure Too Deeply

The Controller writes SQL, manually manages transactions, or directly accesses internal ORM fields to build responses. The View receives a large entity and traverses deep into lazy-loaded relationships, causing unexpected extra queries during rendering.

Consider moving data access into repositories and preparing display data in the appropriate coordination layer. Avoid letting templates accidentally decide when data is loaded from the database.

### 3.6. Rules Duplicated Across Multiple Entry Points

The website, API, and background job each have separate code snippets to calculate prices or check order statuses. Changing one rule requires updating multiple places.

This indicates the rule lacks a clear owner. Consolidate the rule into a Model or business service that all entry points can share.

### 3.7. Business Errors Coupled to HTTP Responses

The Model returns `HttpServletResponse`, status 404, or HTML strings to indicate a product-not-found error. This makes the same business logic difficult to reuse from an API, background job, or another application.

The Model should express results or errors using application-meaningful concepts, such as `ProductNotFound` or `OrderRuleViolation`. The Controller maps those errors to HTTP statuses, error pages, or JSON depending on the entry channel.

### 3.8. Circular Dependencies and Cascading Changes

For instance, the Controller calls a View helper, the View helper calls back into a business service, and the service calls a web component to read the session. A small change can force edits across many classes and introduce circular dependencies.

Trace the dependency graph. Coordination components at the web boundary can call into business logic; the Model should not call back up to the Controller or View. When external information is needed, pass it via parameters or an appropriate interface.

## 4. Distinguishing Valid Collaboration from Boundary Violations

Not every cross-component interaction is a problem. MVC is inherently a pattern coordinating multiple roles.

| Scenario | Assessment | Reason |
|---|---|---|
| Controller calls `OrderService.create(command)` | Valid | Controller coordinates and passes business command |
| Controller receives result and prepares view model | Valid | That is data intended for the response |
| View renders provided validation errors | Valid | View presents validation results |
| View hides button based on provided permissions or status | Valid as UX support | Server must still check permissions and rules when receiving commands |
| Model uses repository to read and save state | Valid | Model needs a persistence mechanism to fulfill the use case |
| Model reads `HttpServletRequest` directly | Violation sign | Business logic depends on web protocol |
| View calls repository to fetch prices | Violation sign | Presentation owns data access |
| Controller calculates discount policy itself | Violation sign | Business rule lives at the request boundary |
| ORM entity returned straight to API without reviewing fields | Needs evaluation | May leak data and couple API contract to storage structure |

The key distinction is **who holds decision-making authority**. The Controller can validate request format to report errors early, but the Model must still protect business invariants. The View can hide an inappropriate action, but the server must reject the command if a client crafts the request manually.

## 5. Diagnostic Example: An Ordering Feature

Suppose an application has three ways to create orders: a web page, a mobile app API, and a file-import batch job. After some time, the team notices each flow has a slightly different formula for computing the total amount.

### Step 1: Trace the Same Use Case

Draw out the processing flows of all three entry points and mark where each rule is executed. If the web flow calculates discounts in the Controller, the API calculates them in a separate helper, and the background job calculates them in a batch processor, the rule has been fragmented.

~~~mermaid
flowchart TD
    W[Web Controller] --> W1[Calculate discount]
    A[API Controller] --> A1[Calculate different discount]
    B[Batch Import] --> B1[Calculate custom discount]
    W1 --> D[(Order Repository)]
    A1 --> D
    B1 --> D
~~~

The diagram shows three entry points each owning the same rule separately. As a result, persisted data can be inconsistent even for the same product and coupon code.

### Step 2: Determine Where the Rule Belongs

Discount policy is a business rule. Place it in a shared business component, such as `PricingPolicy` used by `OrderService`. Controllers and the batch processor only pass appropriate input data.

~~~mermaid
flowchart TD
    W[Web Controller] --> S[Order Service]
    A[API Controller] --> S
    B[Batch Import] --> S
    S --> P[Pricing Policy]
    S --> R[(Order Repository)]
~~~

### Step 3: Establish Clear Input Contracts

Each entry point can have its own DTO because request shapes differ. After format validation and identity verification, they convert into a shared command with business meaning.

~~~java
public record CreateOrderCommand(
        String customerId,
        String productId,
        int quantity,
        String couponCode
) {}
~~~

The command does not need to know whether data arrived from an HTML form, JSON, or a CSV file. It expresses the intent to create an order with the details required by business logic.

### Step 4: Move Rules Into the Business Service

~~~java
public class OrderService {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final PricingPolicy pricingPolicy;

    public OrderReceipt create(CreateOrderCommand command) {
        Product product = products.getRequired(command.productId());

        if (!product.canSupply(command.quantity())) {
            throw new OrderRuleViolation("out_of_stock");
        }

        Money total = pricingPolicy.calculate(
                product,
                command.quantity(),
                command.couponCode()
        );

        Order order = Order.create(
                command.customerId(),
                product,
                command.quantity(),
                total
        );
        orders.save(order);

        return new OrderReceipt(order.getId(), total);
    }
}
~~~

This code illustrates boundaries. In a system with multiple concurrent writes or inventory updates, add appropriate transactions, oversell prevention, and contention handling. Checking stock naively before saving can hit race conditions if multiple requests run simultaneously.

### Step 5: Let Each Controller Convert the Result Into Its Own Response

The web flow can redirect to the order detail page. The API can return JSON with status 201. The batch processor can record outcomes per data row. Different response styles do not alter how prices are calculated or how orders are created.

This is the expected outcome when boundaries are clear: multiple entry points share business logic while preserving communication styles tailored to each channel.

## 6. Criteria for Reviewing Data Crossing Each Boundary

When inspecting a request flow, examine how data transforms at each leg.

### From Client to Controller

- Accept only fields permitted by the feature.
- Convert types and check formats, size limits, and required fields.
- Authenticate identity and check server-side permissions against the target resource.
- Do not trust prices, roles, owners, or sensitive statuses declared by the client.

### From Controller to Model

- Convert raw data into commands or business-meaningful parameters.
- Do not pass `HttpServletRequest`, template objects, or UI details down into the Model.
- Pass authenticated actor details if business logic needs to know who is performing the action.
- Let the Model re-verify business invariants, even when the Controller already ran validation.

### From Model to Data Store

- Repositories are responsible for query details and persistence mapping.
- Use parameterized queries rather than concatenating input data into SQL.
- Define transaction boundaries for operations requiring consistency.
- Account for concurrency, locks, or conditional updates when multiple requests mutate the same state.

### From Controller to View

- Provide just enough data for the screen.
- Use a view model when display structure differs from business entities.
- Translate errors into messages and error codes suitable for the communication channel.
- Ensure the View escapes dynamic data according to the proper HTML context.

## 7. Practical Process for Finding and Fixing Boundary Violations

You do not need to start by renaming or moving classes en masse. Pick a concrete feature and follow this sequence.

1. **Choose a user flow:** for example creating an order, updating a profile, or cancelling an order. Record the request, outcome, and side effects.
2. **Trace the data path:** from URL and parameters, through Controller, Model, repository, and finally to View or response.
3. **Mark decision points:** note which class decides business rules, which merely passes data, and which presents.
4. **Look for wrong-way dependencies:** look for HTTP types in the Model, queries in Views, business rules in Controllers, and circular dependencies.
5. **Assign one owner per rule:** pick the place matching the rule's meaning, then have entry points call that shared spot.
6. **Establish data contracts:** separate request data, business commands, and presentation data when purposes clearly differ.
7. **Move one responsibility at a time:** keep external behavior stable while moving rules or side effects into the right component.
8. **Test at each boundary:** verify business rules, Controller coordination, View rendering, and storage integration.
9. **Re-evaluate changes:** would a similar business change still force edits across multiple screens or multiple entry points?

When refactoring, keep a working path after every small change. That makes it easier to spot which step introduced a bug and avoids shifting too many responsibilities at once.

## 8. Quick Inspection Matrix

The table below can be used during code reviews or when auditing an MVC module.

| Question | Sign of good boundary | Sign needing investigation |
|---|---|---|
| What does the Controller do? | Receives, converts, coordinates, and selects response | Contains formulas, policies, or complex queries |
| What does the View do? | Presents prepared data and errors | Decides business rules or reads data itself |
| What does the Model do? | Protects application state and rules | Depends on HTTP, HTML, or templates |
| How does data cross layers? | Explicit contracts by purpose | Entities, request data, and view data mixed together |
| Where do rules live? | Clear owner shared across channels | Duplicated across multiple entry points |
| How are side effects coordinated? | Clear place managing transactions and errors | Data writes scattered across Controllers or Views |
| Can it be tested independently? | Rules testable without a web server | Every test must boot the full application |
| Where is security enforced? | Server-side permission checks, escaped output, safe queries | Relies on UI or client-supplied data |

Do not use this table as a mechanical scorecard. A single smell may be an intentional trade-off in a small application. Prioritize issues causing real bugs, inconsistent rules, or wide-spreading edits.

## 9. Common Misconceptions When Evaluating Boundaries

### "Each Role Must Be a Single Class"

MVC describes architectural roles, not class counts. The Model can consist of entities, services, repositories, and policies. Controllers can span multiple classes grouped by feature. Views can include many templates and components. What matters is that each part has clear responsibilities and contracts.

### "Separating Packages Means Separating Responsibilities"

A class named `OrderService` inside package `model` can still depend on `HttpServletRequest`. A template in package `view` can still invoke a repository. Inspect actual content and dependency direction, not just folder structure.

### "Controller Must Contain Zero Logic"

The Controller needs coordination logic: choosing response branches, converting request data, handling binding errors, and picking redirects or views. What to avoid is letting the Controller own business policies and storage details.

### "Validation Only Needs to Happen Once"

Validation at the request boundary checks whether data has valid structure and format. The Model must still protect business invariants because a use case can be called from multiple channels. These two checks serve different purposes.

### "DTOs Are Always Better Than Entities"

DTOs are useful when external contracts differ from internal state or when restricting sent/received data. In a very small app, sharing a data type may be reasonable. Base the decision on coupling risk, security, and cost of change—not class count.

## 10. Checklist Before Concluding a Boundary Violation

Before proposing a refactor, confirm the following:

- [ ] Traced an actual request flow from input to response.
- [ ] Distinguished request format checks from business rules.
- [ ] Identified the owner of each important rule and state.
- [ ] Checked whether the Controller depends too deeply on storage or business policies.
- [ ] Checked whether the View accesses data or decides business logic.
- [ ] Checked whether the Model depends on HTTP, sessions, or presentation details.
- [ ] Reviewed whether DTO, command, and view model contracts match their purposes.
- [ ] Identified where transactions and related side effects are managed.
- [ ] Reviewed access permissions, untrusted data, and output escaping.
- [ ] Identified how to test each responsibility separately after adjustments.

## Conclusion

MVC boundaries are considered clear when each component holds appropriate responsibilities and decision authority, depends only on needed contracts, exchanges data purposefully, and can be tested within a reasonable scope. Signs such as Fat Controller, Smart View, Model depending on HTTP, queries inside templates, duplicated rules, and business errors tied to HTTP codes all signal a need for deeper investigation. Trace a request flow, identify decision points and data ownership, and then move each responsibility back to its proper component. Evaluating based on change impact and actual behavior keeps MVC effective at separating business logic, presentation, and interaction handling as the application grows.
