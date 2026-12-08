# Comparing MVC and MVP by Presentation Coordination Responsibility

In the **MODEL_VIEW_CONTROLLER** module, an application is structured to separate state and business rules, presentation, and interaction handling. MVC is a widely used UI architectural pattern for web applications: the Controller receives a request or event, coordinates processing, and selects how to return the result via a View. A related pattern is **Model–View–Presenter (MVP)**, in which a Presenter sits between the View and the Model to coordinate screen behavior.

Both MVC and MVP aim to reduce direct coupling between the user interface and business logic. The key difference lies in where presentation coordination logic lives and how the View communicates with that coordinator. In MVC, the Controller typically receives input and decides which response or View to display. In MVP, the View typically forwards events to the Presenter; the Presenter calls the Model/service and then updates the View through an interface.

There is no single MVC definition that applies to every framework. Some variants allow the View to observe the Model; other variants have the Controller coordinate most interactions. MVP also has variants such as Passive View and Supervising Controller. Therefore, when comparing them, you must specify which variant is being discussed rather than relying solely on the pattern name.

## 1. Three Foundational Components

Both MVC and MVP share three core concepts:

- **Model:** the state, data, and business rules that the application must protect. In a web application, the Model may include domain objects, application services, repositories, and related contracts. The Model is not synonymous with a database table or a JPA entity.
- **View:** the presentation layer that the user sees and interacts with, such as an HTML page, form, desktop screen, or mobile UI component.
- **Presentation coordinator:** receives interactions from the View, invokes the necessary Model/services, and decides what state the View should display. This component is the Controller in MVC and the Presenter in MVP.

The goal is to keep business rules independent of UI details. For example, the rule that an order cannot be cancelled after it has been delivered must be enforced in the Model or use case, regardless of whether the operation is initiated from an MVC web page, an MVP app, or an API.

## 2. How MVC Coordinates Interactions

In traditional MVC, the Controller receives input, interprets the action, invokes the Model or application layer, and selects the View/response. The View presents the supplied data. Depending on the variant, the View may read the Model or simply receive a view model prepared by the Controller.

High-level flow:

~~~mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Event or request| C[Controller]
    C -->|Invoke use case| M[Model]
    M -->|Result| C
    C -->|View model / response| V
    V --> U
~~~

In a server-side MVC web application, the browser sends an HTTP request to the Controller. The Controller calls a service, puts data into the model for the View, and returns a template name or response body. The view engine renders HTML from that data.

Example with Spring MVC:

~~~java
@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductQuery productQuery;

    public ProductController(ProductQuery productQuery) {
        this.productQuery = productQuery;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        ProductDetailView page = productQuery.getDetail(id);
        model.addAttribute("page", page);
        return "products/detail";
    }
}
~~~

The Controller receives the path parameter, calls the query service, places **ProductDetailView** into Spring's model, and selects the template. The template displays the provided fields:

~~~html
<h1 th:text="${page.name}">Product name</h1>
<p th:text="${page.description}">Product description</p>
<p th:text="${page.price}">Product price</p>
~~~

The Controller does not need to build individual HTML tags manually. Nor does the View need to query the database itself or decide pricing rules. This is a common MVC implementation in web applications.

## 3. How MVP Coordinates Interactions

In MVP, the View typically implements an interface that the Presenter can call. The View receives user actions and forwards events to the Presenter. The Presenter coordinates the Model/services and tells the View to update via the interface methods.

High-level flow:

~~~mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Raise event| P[Presenter]
    P -->|Invoke use case| M[Model]
    M -->|Result| P
    P -->|Call display methods| V
    V --> U
~~~

For example, a product detail screen might define this interface:

~~~java
public interface ProductView {
    void showLoading();
    void showProduct(String name, String description, String price);
    void showError(String message);
    void hideLoading();
}
~~~

The Presenter coordinates loading the data:

~~~java
public final class ProductPresenter {
    private final ProductView view;
    private final ProductQuery productQuery;

    public ProductPresenter(ProductView view, ProductQuery productQuery) {
        this.view = view;
        this.productQuery = productQuery;
    }

    public void load(long productId) {
        view.showLoading();
        try {
            ProductDetail product = productQuery.getDetail(productId);
            view.showProduct(
                    product.name(),
                    product.description(),
                    product.formattedPrice()
            );
        } catch (ProductNotFoundException exception) {
            view.showError("Product not found.");
        } finally {
            view.hideLoading();
        }
    }
}
~~~

The View implements the interface using a concrete UI framework:

~~~java
public final class ProductScreen implements ProductView {
    private final ProductPresenter presenter;

    public ProductScreen(ProductQuery productQuery) {
        this.presenter = new ProductPresenter(this, productQuery);
    }

    public void onScreenOpened(long productId) {
        presenter.load(productId);
    }

    @Override
    public void showLoading() {
        // Show loading indicator
    }

    @Override
    public void showProduct(String name, String description, String price) {
        // Update UI components
    }

    @Override
    public void showError(String message) {
        // Display error message
    }

    @Override
    public void hideLoading() {
        // Hide loading indicator
    }
}
~~~

The Presenter does not need to know whether the View is built with JavaFX, Android Views, or another UI library. It only knows the **ProductView** interface. In a real project, Presenter creation and View attachment may be managed by dependency injection or the framework lifecycle; the example above focuses on the coordination relationship.

## 4. Main Difference: Who Owns Presentation Coordination Logic?

The central distinction is not what data the Model holds, but which component is responsible for reacting to events and updating the UI.

| Responsibility | MVC | MVP |
| --- | --- | --- |
| Receiving input | Controller receives requests or events from the View/framework | View receives user actions and calls the Presenter |
| Screen coordination | Controller coordinates requests, actions, and responses | Presenter coordinates the screen's interaction flow |
| Calling Model/services | Typically done by the Controller or an application layer invoked by the Controller | Typically done by the Presenter calling use cases/services |
| Updating the UI | Controller supplies a model/view model or response; View renders | Presenter calls methods on the View interface |
| Coordinator dependencies | Controller typically depends on the web framework and request/response contracts | Presenter can depend on the View interface without depending on a UI toolkit |
| Testing presentation logic | Test the Controller and request/response flow | Test the Presenter with a fake/mock View |

In web MVC, the Controller is usually tied to the HTTP protocol: routes, path variables, form binding, sessions, status codes, and navigation. In MVP, the Presenter is usually tied to the lifecycle and behavior of a single screen: loading data, responding to button clicks, toggling loading states, and displaying errors.

This distinction is typical rather than absolute. A client-side MVC implementation can have a Controller rich in UI logic; an MVP implementation can let the View handle simple bindings. What matters is examining the actual contracts and responsibilities of each component.

## 5. Two Common MVP Variants

### Passive View

In **Passive View**, the View has as little logic as possible. The View mainly displays data and forwards events. The Presenter decides the content, loading state, error messages, enabled/disabled state, and the sequence of interaction steps.

The advantage is that the Presenter can be unit tested almost completely without initializing a UI framework. The disadvantage is that the View interface can grow many methods and the Presenter can become large if a single screen contains too much functionality.

### Supervising Controller

In **Supervising Controller**, the View may take on simple tasks such as data binding or displaying properties directly. The Presenter focuses on complex presentation logic, coordinating multiple data sources, or handling interactions that require decisions.

This variant reduces the number of methods declared on the View interface, but part of the display logic resides in the View, requiring additional UI testing. It serves as a middle ground between a completely passive View and a View that handles too much business logic on its own.

## 6. MVC Also Has Multiple Ways to Organize View and Model

MVC should not be treated as a single rigid diagram. Common implementations include:

- **Server-side MVC:** The Controller handles HTTP requests, prepares a model for a template, and returns HTML. Spring MVC is a classic example.
- **Client-side MVC:** The Controller coordinates events in an application running in the browser; View and Model may be managed by a client-side library.
- **Model-observing View:** The View subscribes to Model changes and updates itself when data changes.
- **Controller-mediated View:** The Controller actively fetches data and provides a presentation structure to the View.

In modern web applications, the View usually receives a dedicated **ViewModel/DTO** rather than accessing domain entities directly. This helps control returned data, avoid exposing internal fields, and reduce coupling between templates and storage structures.

Therefore, when a team says they are "using MVC", it is worth clarifying what the Controller is responsible for, whether the View is allowed to read the Model, and where presentation logic resides. A pattern name alone is insufficient to describe codebase boundaries.

## 7. Example of the Same Action in MVC and MVP

Suppose the user clicks the **Add to Cart** button. The system needs to check whether the product is still available for sale, add the product to the cart, and update the displayed item count.

### MVC Organization

1. The user submits a form or request to the add-item route.
2. The Controller receives the product ID and quantity and checks binding/validation.
3. The Controller invokes the AddToCart use case.
4. The use case checks business rules and updates the cart.
5. The Controller selects a redirect or response DTO.
6. The View renders the updated cart state.

~~~java
@PostMapping("/cart/items")
public String addToCart(
        @Valid @ModelAttribute("form") AddCartItemForm form,
        BindingResult result,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirectAttributes) {

    if (result.hasErrors()) {
        return "cart/edit";
    }

    cartService.addItem(
            principal.userId(),
            form.productId(),
            form.quantity()
    );
    redirectAttributes.addFlashAttribute("message", "Added to cart.");
    return "redirect:/cart";
}
~~~

The Controller is responsible for the HTTP boundary, binding, and navigation. The use case is responsible for the rules of adding items. The View displays the message and the cart.

### MVP Organization

1. The View receives the button-click event and calls the Presenter.
2. The Presenter sets the loading state and invokes the AddToCart use case.
3. The use case checks business rules and updates the cart.
4. The Presenter tells the View to show success or an error.
5. The View updates the count and notification message.

~~~java
public interface CartView {
    void setAdding(boolean adding);
    void showCartCount(int count);
    void showMessage(String message);
    void showError(String message);
}

public final class CartPresenter {
    private final CartView view;
    private final AddToCartUseCase addToCart;
    private final CartQuery cartQuery;
    private final UserId currentUser;

    public CartPresenter(
            CartView view,
            AddToCartUseCase addToCart,
            CartQuery cartQuery,
            UserId currentUser) {
        this.view = view;
        this.addToCart = addToCart;
        this.cartQuery = cartQuery;
        this.currentUser = currentUser;
    }

    public void addItem(ProductId productId, int quantity) {
        view.setAdding(true);
        try {
            addToCart.execute(currentUser, productId, quantity);
            int count = cartQuery.getItemCount(currentUser);
            view.showCartCount(count);
            view.showMessage("Added to cart.");
        } catch (ProductUnavailableException exception) {
            view.showError("This product cannot be added to the cart right now.");
        } finally {
            view.setAdding(false);
        }
    }
}
~~~

The MVP example illustrates a directly interactive screen, not a replacement for HTTP authorization. In an application with a backend, the server must still authenticate identity and check permissions; never trust a `currentUser` sent by the client. The Presenter coordinates the UI, while the use case/server enforces business rules.

## 8. Comparing Testability

### Testing MVC

In an MVC web application, testing can happen at multiple levels:

- Unit tests for services/use cases to verify business rules.
- Unit tests for mappers or ViewModel builders.
- Web/controller tests to verify routes, binding, validation, status codes, redirects, and data passed to the View.
- Integration tests to verify the flow through repositories and the database.

For example, Spring MockMvc can verify that a Controller returns the expected View and model attributes, but you should not put all business rules into the Controller just to make them easier to test. Rules should be tested in the layer that owns them.

### Testing MVP

Presenters are generally easy to unit test because you can pass in a fake View:

~~~java
final class FakeCartView implements CartView {
    int cartCount;
    boolean adding;
    String message;
    String error;

    public void setAdding(boolean adding) {
        this.adding = adding;
    }

    public void showCartCount(int count) {
        this.cartCount = count;
    }

    public void showMessage(String message) {
        this.message = message;
    }

    public void showError(String message) {
        this.error = message;
    }
}
~~~

Tests can call the Presenter and assert that View methods are invoked with the expected results. For instance, when a product is no longer available, the Presenter must instruct the View to display an error and turn off the loading state.

MVP does not eliminate the need for real UI testing. UI/integration tests are still needed to verify that the View wires events properly, renders state accurately, and manages lifecycle correctly.

## 9. Comparing Coupling and Modifiability

| Criterion | MVC | MVP |
| --- | --- | --- |
| UI boundary | View is often tied to framework routes, templates, or response contracts | View is abstracted behind an interface |
| Changing UI framework | May require changing Controller/View adapters and templates | Can keep the Presenter if the View interface and use cases remain stable |
| Glue code volume | Usually fewer dedicated interfaces per View | Can involve many View interfaces and methods |
| Complex presentation logic | Risk of accumulating too much logic in the Controller | Has a clear central home in the Presenter |
| Testing screen logic | Depends on how well the Controller is decoupled from the framework | Presenter is usually easy to test independently |
| Fit for HTTP | Very natural because the Controller handles requests/responses | Possible, but requires an extra HTTP adapter if MVP is chosen for web UI |
| Lifecycle management | Web framework typically manages requests and Controllers | Must manage Presenter/View attach, detach, and callbacks |

MVP can reduce coupling between presentation logic and the UI toolkit, but the View interface is also a contract that must be maintained. If a screen has dozens of small methods and many states, the Presenter can become an oversized coordinator class. Split screens or use cases when responsibilities grow beyond a manageable scope.

MVC is usually simpler for web request/response flows. However, a Controller can still turn into a "God Controller" if it handles business validation, queries, multi-service orchestration, and response formatting all in a single method. The solution is to keep Controllers thin, move business logic into use cases, and use clear DTOs/ViewModels.

## 10. Handling Forms, Validation, and Errors

In server-side MVC, the Controller is typically the entry point for forms:

- Binding maps request data into a form object.
- Validation checks format and input constraints.
- The Controller returns the View along with field-level or global errors.
- The use case checks business rules after the data passes validation.
- Business outcomes are mapped to messages or responses.

In MVP, the View passes user input to the Presenter. The Presenter may coordinate display-level checks such as required fields, button states, or messages. Business rules must still be checked in the use case/Model so that every client complies with them.

MVP should not be taken to mean the Presenter must hold all validation. Checks can be divided as follows:

| Check Type | Appropriate Location |
| --- | --- |
| Basic input format, length, required fields | Form DTO/validator or entry boundary |
| Immediate UI feedback | View/Presenter depending on UX needs |
| Business rules and consistency | Use case/Model |
| Resource access permissions | Server-side authorization |
| Mapping errors to the UI | Controller in MVC or Presenter in MVP |

Error messages must be clear and must not leak stack traces, SQL, or internal details. For APIs, return a stable error DTO; for HTML forms, display errors on the appropriate fields and preserve non-sensitive input values.

## 11. UI State and Lifecycle

Web MVC typically leverages the request lifecycle: temporary data is prepared in a request model, the View renders the response, and the request ends. State that must persist across multiple requests is stored in a session, database, or explicitly scoped storage mechanism.

MVP typically ties a Presenter to the lifecycle of a View or screen. In desktop/mobile applications, you must manage:

- When the View is created, how the Presenter attaches to the View.
- When the View is destroyed or navigated away from, whether the Presenter is detached.
- Whether asynchronous callbacks might update a destroyed View.
- Which screen data needs to be retained across device rotation or state restoration.
- Whether in-flight tasks can be cancelled or their results ignored when the user leaves the screen.

If a Presenter holds a reference to a destroyed Activity, Fragment, or View, the application may suffer memory leaks or out-of-lifecycle UI updates. Use attach/detach interfaces, lifecycle-aware components, or framework-appropriate cancellation mechanisms.

## 12. Navigation and Multiple Screens

In web MVC, navigation is typically expressed via routes, redirects, or responses. A Controller can return a View name, redirect URL, or API response. Navigation is part of the HTTP and browser contract.

In MVP, a Presenter may ask a navigation service or router to transition to another screen. Avoid having the Presenter instantiate a concrete Activity or Window directly if the goal is to keep it independent of the UI framework. Instead, define a navigation interface or emit a navigation intent for an outer layer to execute.

When an application has multiple screens, avoid having the Presenter of screen A call the Presenter of screen B directly. Navigation should go through a shared mechanism to manage history, parameters, permissions, and lifecycle.

## 13. When to Choose MVC

MVC is usually a good fit when:

- The application primarily handles HTTP requests/responses.
- The web framework already provides routing, Controllers, model binding, and view rendering.
- Each request can be handled as a relatively independent unit.
- Server-rendered Views or API responses are the primary output.
- Presentation logic is not overly complex and the Controller can be kept thin.

Suitable examples include admin panels, data management systems, server-rendered e-commerce websites, and REST APIs using Controllers as HTTP adapters.

## 14. When to Choose MVP

MVP is usually a good fit when:

- Screens have rich interactions and state that changes based on events.
- You want to test UI coordination logic without launching a UI framework.
- Screen logic needs to be decoupled from Android Views, JavaFX, or a specific toolkit.
- Multiple UI elements need to react according to a well-defined interaction flow.
- The View can be represented by an interface with swappable implementations.

Examples include multi-step data entry screens, desktop applications, mobile applications, or screens with multiple loading/error/empty/success states.

MVP is not automatically the better choice for every web application. If most of the work is simply receiving a request, invoking a use case, and returning a response, adding a Presenter and View interface for every page can introduce many classes without commensurate benefit.

## 15. Can MVC and MVP Be Combined?

A system can use MVC at the HTTP boundary and use a Presenter inside a complex UI component. For example, a Controller serves the web page or endpoint, while an interactive client-side widget uses an MVP-like structure to manage its own state.

The key is not letting two coordination layers share ownership of the same decision. If both the Controller and Presenter independently decide validation, navigation, and state, the flow becomes split and hard to test.

A sensible division of responsibilities:

- The Controller handles the HTTP protocol, request validation, binding, and response.
- The Presenter coordinates interactive state for a client-side screen or widget.
- The use case/Model owns business rules and data consistency.
- The View only presents data and forwards interactions according to a defined contract.

If a client-side Presenter calls an API, the backend must still perform validation and authorization. Never treat browser-side logic as a data protection boundary.

## 16. Quick Decision Table

| Question | Recommendation |
| --- | --- |
| Is the main flow HTTP request → use case → HTML/JSON? | MVC is usually more natural |
| Does the screen have many states and interactions to coordinate? | Consider MVP |
| Do you want to unit test screen logic with a fake View? | MVP Passive View has an advantage |
| Does the framework already provide good Controllers and binding? | Leverage MVC first |
| Are there many Presenter classes just forwarding a single call? | Re-evaluate whether MVP is adding value |
| Does the Controller contain many business rules? | Extract use cases/Model; switching to MVP is not strictly necessary |
| Do you need to swap UI toolkits while keeping interaction logic? | MVP with a View interface may fit well |

Do not choose a pattern merely for its popularity. Examine where presentation logic currently lives, interaction complexity, testability, and the cost of maintaining contracts between components.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| MVC always has the View read the Model directly | Depends on the variant; server-side MVC typically passes a model/view model to a template |
| MVP is just renaming Controller to Presenter | A Presenter typically coordinates the View via an interface and owns specific screen responsibilities |
| The Presenter contains all business logic | Business rules still belong in the Model/use case; the Presenter coordinates interaction |
| MVP does not need UI testing | Tests are still needed to verify that the View wires events and renders properly |
| MVC is only for websites | MVC is also used in many types of UI applications |
| Using MVP automatically makes code maintainable | Overly large interfaces and Presenters also create coupling and boilerplate |
| Hiding a button in the View is sufficient for security | The server must still authenticate and check permissions |
| You can replace MVC with MVP to fix a bloated Controller | First extract business logic out of the Controller and define coordination responsibilities properly |

## 18. Process for Choosing and Organizing Code

When designing a screen or feature, follow this sequence:

1. Identify the application type and interaction boundary: HTTP request/response or a long-lived interactive screen.
2. List the events, states, and outcomes the UI must support.
3. Separate which logic is business logic and which logic only coordinates presentation.
4. Place business rules in the Model/use case, never in the View.
5. If using MVC, keep the Controller focused on requests, binding, coordination, and responses.
6. If using MVP, keep the View interface small enough and let the Presenter coordinate screen states.
7. Clearly define who owns validation, error messages, navigation, and loading states.
8. Test business logic independently; test the Controller or Presenter at its proper boundary.
9. Add UI/integration tests for critical user flows.
10. Review responsibilities whenever a Controller, Presenter, or View interface grows too large.

For a Spring MVC web application, it is common to start with thin Controllers, clear use cases, and dedicated ViewModels. Only consider MVP for UI parts with complex interactions that need independent coordination and testing. This approach keeps the architecture aligned with actual flows and avoids adding classes without clear responsibilities.

## Conclusion

Both MVC and MVP separate the Model from presentation, but they place coordination responsibility in different spots. MVC uses a Controller to receive requests/events and select a response or View; MVP uses a Presenter to coordinate screen interactions and update the View via an interface. MVC typically fits web request/response flows, while MVP is useful when screen interaction logic is complex and needs independent testing. Regardless of the chosen pattern, business rules and permission checks must remain in the server-side Model/use cases, while the View solely presents data according to a clear contract.
