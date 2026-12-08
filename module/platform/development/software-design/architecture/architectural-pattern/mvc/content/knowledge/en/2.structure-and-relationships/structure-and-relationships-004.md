# Relationship Between View and Model in MVC Variants

## 1. Why Examine the View–Model Relationship?

In MVC, the **Model** holds state and business rules, while the **View** presents that information to the user. The two components must collaborate so the UI reflects the current state of the application. However, the way they exchange data varies depending on the deployment environment and MVC variant.

In a long-lived desktop UI, the View can observe the Model and refresh itself whenever the Model changes. In a server-side web application, each HTTP request usually creates a new processing turn: the Controller fetches data and passes it to a template to build HTML. In a browser-side web application, the Model often outlives a single request and can emit notifications when state changes.

Therefore, when designing the View–Model relationship, three questions must be answered:

1. How does the View obtain data from the Model?
2. How does the View know when the Model changes?
3. When the user interacts, do changes pass through the Controller or synchronize directly via binding?

The core goal is to keep the Model independent of UI details while ensuring the View always receives accurate data and can only request valid changes.

## 2. Dependency Principles Between View and Model

The View–Model relationship may allow the View to read data from the Model, but it should not make the Model depend on a specific screen or presentation technology.

- The View is allowed to read state or receive a prepared dataset from the Model.
- The View can subscribe to change notifications if the MVC variant uses an observation mechanism.
- The Model should not generate HTML, call display functions, manipulate widgets, or reference a specific View directly.
- State changes must follow business rules. An interaction on the View does not mean the data is valid or has been persisted successfully.

Overview diagram:

```mermaid
flowchart LR
    U[User] --> V[View]
    V --> C[Controller]
    C --> M[Model]
    M -. Change notification .-> V
    V -. Read data .-> M
```

The diagram illustrates an observation-based implementation: the View reads data and can receive notifications from the Model; user actions are forwarded to the Controller. Not every MVC framework implements both arrows between View and Model. In server-side web MVC, data is usually passed one way from Controller to View during each request.

## 3. Classic MVC: View Observes Model

In the classic MVC organization commonly associated with Smalltalk-80, a View can attach to a Model and observe the Model's state. When the Model changes, it notifies its observers; the View receives the notification, reads the new state, and updates its presentation.

### 3.1. The Observer Mechanism

This relationship is typically implemented using the **Observer** design pattern:

1. The View registers with the Model to receive notifications.
2. The Controller receives user input and asks the Model to perform a change.
3. The Model checks rules and updates state if valid.
4. The Model notifies all observing Views.
5. Each View reads the new data and updates its display.

```mermaid
sequenceDiagram
    actor User as User
    participant View
    participant Controller
    participant Model
    User->>View: Perform action
    View->>Controller: Send event
    Controller->>Model: Request change
    Model->>Model: Check rules and update state
    Model-->>View: Notify change
    View->>Model: Read new state
    Model-->>View: Return data
    View->>User: Display new state
```

For example, a product management screen might have two Views: one displaying the list and one displaying details of the selected product. When the Controller asks the Model to update the price, the Model emits a notification. Both Views can read the new state and update their respective displays. The Model does not need to know how many Views are observing it.

### 3.2. Pseudocode Example

The following example illustrates the idea without depending on a specific UI library:

```java
interface ModelListener {
    void modelChanged();
}

class ProductModel {
    private String name;
    private final List<ModelListener> listeners = new ArrayList<>();

    void addListener(ModelListener listener) {
        listeners.add(listener);
    }

    void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid product name");
        }

        this.name = newName;
        for (ModelListener listener : listeners) {
            listener.modelChanged();
        }
    }

    String getName() {
        return name;
    }
}

class ProductView implements ModelListener {
    private final ProductModel model;

    ProductView(ProductModel model) {
        this.model = model;
        model.addListener(this);
    }

    @Override
    public void modelChanged() {
        render(model.getName());
    }

    private void render(String name) {
        System.out.println("Product name: " + name);
    }
}
```

In this example, the Model only knows the `ModelListener` contract, not the concrete `ProductView`. The View subscribes and reads the product name again upon notification. In a real application, you must also handle unsubscribing when the View closes, synchronizing on the proper UI thread, and avoiding notifications when state has not changed.

### 3.3. Benefits and Caveats

Observer allows multiple Views to reflect the same state while reducing direct coupling between the Model and each View. However, this mechanism requires managing subscription lifecycles. If a destroyed View is still referenced by the Model, memory leaks can occur. If a single change triggers multiple consecutive notifications, the UI may perform redundant updates or display intermediate states.

## 4. Server-Side MVC: Controller Passes Data to View

In web applications rendering HTML on the server, the View–Model relationship is typically **one turn per request**. A View template does not stay alive continuously to observe a Model object in server memory. Instead, the Controller calls the business layer to retrieve data, prepares display attributes, and selects a View.

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Service / Model]
    C --> D[(Repository / Database)]
    D --> C
    C --> B
    B -->|Data for View| E[View template]
    E --> F[HTML response]
```

Example with Spring MVC:

```java
@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping
    public String list(Model viewModel) {
        List<ProductListItem> products = productService.findAllForDisplay();
        viewModel.addAttribute("products", products);
        return "products/index";
    }
}
```

In this example, `org.springframework.ui.Model` is an object holding attributes that the View template will use. It usually acts as a data container passed from Controller to View. This is not necessarily the Domain Model, nor does it mean the template is directly observing business objects.

The `products/index` template can iterate over the `products` attribute to display the list. Once the server generates HTML and sends the response, the processing turn ends. When the user reloads or navigates to another page, the browser sends a new request and the Controller prepares data for the new turn.

With this style of MVC, the View typically receives prepared data instead of calling repositories directly or deciding business rules itself. Separating `ProductListItem` from the persistence entity also limits the data exposed to the UI, avoiding accidental display of internal fields.

## 5. Browser-Side MVC: Long-Lived Model and State-Driven View Updates

In applications running primarily in the browser, the Model and View typically persist throughout the user's interaction with the screen. The View can subscribe to change events, use a pub/sub mechanism, or receive data from a state manager. When the Model changes, the View re-renders the relevant UI parts.

```mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Event| C[Controller]
    C -->|Update command| M[Model / Store]
    M -->|State changed| V
    V -->|Render| U
```

For example, in a shopping cart screen:

1. The View displays current items and quantities.
2. The user clicks the button to increase quantity.
3. The View sends an `increaseQuantity(productId)` event to the Controller.
4. The Controller invokes the cart update behavior in the Model.
5. The Model checks valid quantity, updates state, and emits a notification.
6. The View receives the new state and re-renders the quantity and total price.

Some frameworks support data binding to synchronize data and UI automatically. Whether using Observer, pub/sub, or binding, you must clearly establish where input validation, business rules, and error handling live. The UI updating automatically when a variable changes only proves the displayed data changed; it does not prove the action was accepted or durably saved by the server.

## 6. Comparing View–Model Connection Approaches

| Connection approach | How View receives data | How View knows data changed | Common environments |
|---|---|---|---|
| Direct read / state polling | View reads Model state when needed | View is explicitly told to render or re-queries | Simple UIs, some classic MVC setups |
| Observer / Pub-sub | View reads Model after receiving event | Model or store emits notifications | Desktop UI, client-side MVC |
| Controller passes data | Controller prepares data and passes it to View | New request triggers a new render turn | Server-side web MVC |
| Data binding | Framework links data properties to UI | Binding engine tracks changes | Some UI and web frameworks |

There is no single mandatory synchronization mechanism for all MVC applications. Choose the connection approach based on UI lifecycle, real-time update needs, state complexity, and data flow controllability.

## 7. Distinguishing Domain Model, View Model, and Framework Model Objects

The name *Model* is often used at multiple layers. Without distinguishing them, teams easily couple Views to internal data structures or mistake an intermediary object for the entire business model.

| Object type | Responsibility | Should View depend on it directly? |
|---|---|---|
| Domain Model | State and rules of the business domain | Can read needed data, but should limit coupling to internal structure |
| View Model / Presentation Model | Provides data and state tailored specifically for the UI | Yes; this is usually the contract closest to the View |
| Framework request Model | Container of attributes Controller passes to template, e.g., `org.springframework.ui.Model` | View template reads the attributes placed inside |
| Entity / ORM Model | Data representation mapped to persistence mechanism | Avoid letting View depend on it directly if it may expose data or trigger data access behavior |

For example, the Domain Model `Order` may contain line items, total-calculation rules, and cancellation behavior. An order detail View might only need `orderNumber`, `items`, `formattedTotal`, and `canCancel`. An `OrderDetailViewModel` containing exactly these fields prevents the UI from having to know the entire internal structure of `Order`.

## 8. One-Way and Two-Way Binding

**One-way binding** carries data from Model to View. When state changes, the View updates accordingly. When the user wants to modify data, they dispatch a separate action through a Controller or command handler. This makes the change flow explicit and easy to inspect.

**Two-way binding** synchronizes in both directions: changes to the Model update the View, while input actions on the View can update the bound data property. This is convenient for forms and interactive UIs, but requires defining commit timing, validation rules, and error handling. Never let two-way binding write directly into sensitive fields or business invariants.

For example, a product name input field can display the current value and record what the user is typing into a form object. When the user clicks Save, the Controller sends that data to the business layer. The business layer checks whether the name is valid before updating the Domain Model. Thus, temporary form input state is not confused with accepted business state.

Two-way binding is a framework data-synchronization technique; by itself, it does not turn an application into MVVM. Classify an architecture based on the actual roles of the Model, View, and coordinator, rather than merely whether binding is present.

## 9. Choosing the Right Connection Approach

When designing a feature, consider the following criteria:

- **View lifecycle:** Is the View created and destroyed per request, or does it persist across an interactive session?
- **Change frequency:** Does data need instant updates when multiple components observe it simultaneously?
- **Number of Views:** Is one Model used by multiple screens or multiple UI regions?
- **State complexity:** Do loading, error, temporary input, and persisted data states need separate management?
- **Testability:** Can Model rules be tested without launching a UI, and can the View be verified using mock data?
- **Security boundaries:** What data is permitted to reach the View, and what data may only change via authenticated and authorized actions?

For server-rendered HTML pages, having the Controller pass a DTO or View Model to a template is usually sufficient. For desktop apps or browser UIs requiring continuous responsiveness, Observer or a state subscription mechanism may fit better. For forms with two-way binding, use a dedicated form object and only update the business Model after validation and rule checks.

## 10. Common Design Mistakes

1. **Model directly depending on a specific View:** e.g., Model calls `view.refresh()` or instantiates UI components. This makes the Model hard to reuse and test independently.
2. **View accessing the database directly:** the View becomes a place holding queries and business logic, making processing flows hard to control.
3. **View mutating business state directly:** UI operations can bypass validation, authorization, or Model invariants.
4. **Confusing template data with Domain Model:** Spring MVC's `Model` object is a holder for View attributes, not synonymous with the entire domain model.
5. **Failing to unsubscribe Observers:** closed Views remain referenced by the Model and continue receiving events.
6. **Using two-way binding for every field:** can cause sensitive data or read-only fields to be updated unintentionally.
7. **Treating UI state as persistence results:** the UI showing success before server confirmation can give the impression that data was saved even when the request failed.

## 11. Testing the View–Model Relationship

Tests can be divided according to the contracts between components:

| Scope | What to verify |
|---|---|
| Model | Update rules work properly; invalid state is rejected; events fire only when notifiable changes occur |
| Observer / Store | View subscribes to events, updates properly, and unsubscribes at end of lifecycle |
| Controller | Input events are mapped accurately to business actions; errors translate into appropriate responses |
| View | Displays data accurately, handles empty, loading, and error states; contains no business rules itself |
| Integration | Model changes produce the right response or UI across the entire flow |

For example, you can test the Model renaming a product with valid and invalid names without building any UI. A View test can use dummy data to verify that name and price are displayed correctly. For applications using Observer, also test that the View unsubscribes to ensure it stops receiving events after closing.

## 12. Conclusion

The relationship between View and Model in MVC depends on the UI lifecycle and how the application synchronizes state. Classic MVC often lets the View observe the Model; server-side MVC usually has the Controller prepare data for the View on each HTTP request; browser-side MVC may use Observer, pub/sub, or data binding to update the UI continuously.

Regardless of the mechanism chosen, the Model must remain independent of presentation technology, the View should only display data and send user intent, and business changes must pass through validated processing paths. Clearly distinguishing Domain Model, View Model, and framework Model objects makes data contracts clearer, safer, and easier to test.
