# Responsibilities Provided by Platforms vs. Boundaries You Must Design

Web frameworks typically provide built-in mechanisms for building **Model–View–Controller (MVC)** applications: URL routing, HTTP request intake, data binding, handler invocation, View rendering, response serialization, and error handling. As a result, development teams do not have to reimplement all web communication infrastructure from scratch.

However, a framework only provides mechanisms and conventions. It does not decide your product's business boundaries, what data clients are permitted to send, which use cases should exist, who is authorized to perform an action, how far a transaction extends, or which Model fits a given screen. Those decisions remain the development team's design responsibility.

This lesson maps MVC responsibilities across several popular web platforms—Spring MVC, ASP.NET Core MVC, Django, Ruby on Rails, and Express. The goal is to distinguish what the framework provides out of the box, what requires configuration, and what must be explicitly designed, thereby avoiding confusing framework usage with having a clean application architecture.

## 1. Frameworks Provide Mechanisms; Applications Define Meaning

An MVC framework typically solves recurring technical problems:

- Receiving requests and choosing handlers based on URL, HTTP method, headers, or route constraints.
- Converting data from paths, query strings, forms, or bodies into parameters/objects.
- Performing type conversion and triggering validation per configuration.
- Providing dependency injection to instantiate and wire objects.
- Invoking Controllers/actions and processing results.
- Rendering templates or serializing data into JSON/XML.
- Running shared middleware, filters, interceptors, or hooks.
- Mapping exceptions to HTTP responses.
- Integrating sessions, cookies, authentication, authorization, and persistence through appropriate components.

These mechanisms standardize the HTTP lifecycle. Yet a framework cannot know on its own whether a paid order can be canceled, whether a user is allowed to edit a specific record, which fields may be updated, or whether two business steps must share the same transaction.

### Distinguishing Three Kinds of Responsibilities

| Responsibility Kind | Examples | Who Decides? |
|---|---|---|
| Platform mechanisms | Route matching, model binding, template rendering, DI | Provided by framework; team configures and uses |
| Application technical conventions | Package boundaries, DTOs, service interfaces, exception mapping | Development team designs on top of framework |
| Product/business rules | Pricing, ownership, order state, approval conditions | Product and development teams define; domain/application enforce |

Do not infer that because a framework offers a feature, an architectural boundary is automatically solved. For example, a framework can bind a request into an object, yet the team must still decide whether that object is a Form Object, Request DTO, or Domain Entity.

## 2. Mapping MVC onto a General HTTP Lifecycle

Class names and APIs differ across platforms, yet many MVC applications follow a similar high-level flow:

```mermaid
flowchart TD
    A[HTTP Request] --> B[Middleware / Filter]
    B --> C[Router / Handler Mapping]
    C --> D[Controller / View Function / Action]
    D --> E[Bind and Convert Input]
    E --> F[Validation at boundary]
    F --> G[Application Service / Use Case]
    G --> H[Domain Model and Policy]
    G --> I[Repository / Data Access]
    I --> J[(Database or external service)]
    G --> K[Result / DTO / ViewModel]
    K --> L[View Renderer / Serializer]
    L --> M[HTTP Response]
```

This is a general flow; not every framework executes steps in the exact same order or uses the same terms. Some frameworks bind data before invoking an action; some include automatic validation; some require middleware or external libraries. The common thread is that the framework handles most HTTP plumbing, while the application defines the meaning of actions and data.

## 3. Spring MVC: DispatcherServlet, Controller, and View

Spring MVC uses the Front Controller pattern. `DispatcherServlet` receives requests and coordinates components to locate handlers, invoke them, and produce responses.

### What Spring MVC Provides

- `DispatcherServlet` as the main request entry point.
- `HandlerMapping` to locate the handler matching a request.
- `HandlerAdapter` to invoke handlers of supported types.
- `@Controller` and `@RestController` to declare handlers.
- `@PathVariable`, `@RequestParam`, `@ModelAttribute`, and `@RequestBody` for data binding.
- `HttpMessageConverter` to read/write bodies such as JSON.
- `WebDataBinder`, `ConversionService`, and Bean Validation integration for binding, conversion, and validation.
- `Model`, `ModelAndView`, `ViewResolver`, and template engines for server-rendered Views.
- `@ExceptionHandler` and `@ControllerAdvice` for centralized error handling.
- Interceptors and Servlet Filters for cross-cutting request logic.
- Spring container for dependency injection and bean lifecycle management.

Some mechanisms require matching dependencies or configuration. For instance, `@Valid` requires a Bean Validation provider; rendering Thymeleaf requires template engine integration; authentication/authorization is typically added via Spring Security.

### Controller Example

```java
@Controller
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService queryService;
    private final ConfirmOrderUseCase confirmOrder;

    OrderController(
            OrderQueryService queryService,
            ConfirmOrderUseCase confirmOrder) {
        this.queryService = queryService;
        this.confirmOrder = confirmOrder;
    }

    @GetMapping("/{id}")
    String detail(@PathVariable UUID id, Model model) {
        model.addAttribute("order", queryService.getDetail(id));
        return "orders/detail";
    }

    @PostMapping("/{id}/confirm")
    String confirm(
            @PathVariable UUID id,
            Principal principal,
            RedirectAttributes redirectAttributes) {
        confirmOrder.execute(new ConfirmOrderCommand(
                new OrderId(id), principal.getName()));
        redirectAttributes.addFlashAttribute(
                "notice", "Order confirmed.");
        return "redirect:/orders/" + id;
    }
}
```

The framework provides annotation routing, `UUID` binding, `Model`, redirects, and dependency injection. The development team still must define `OrderQueryService`, `ConfirmOrderUseCase`, commands, policies, repositories, and `confirm()` rules.

### Boundaries You Must Design in Spring

- Choosing separate Form Objects/Request DTOs instead of binding directly to entities.
- Placing use cases and business rules in application/domain layers.
- Deciding whether repository interfaces belong in application/domain or another package layout.
- Determining transaction boundaries and concurrency handling.
- Standardizing error responses, error codes, and user messages.
- Defining which ViewModel belongs to which page and what data may be shown.
- Selecting how state is managed via URLs, sessions, flash attributes, or client state.

Spring offers many ways to implement these decisions, yet it does not pick the right boundaries for your product automatically.

## 4. ASP.NET Core MVC: Routing, Model Binding, and Action Results

ASP.NET Core MVC organizes requests through a middleware pipeline, endpoint routing, and controller actions. Controllers typically inherit from `Controller` or use `ControllerBase` for APIs.

### What the Platform Provides

- Middleware pipeline processing requests in configured order.
- Endpoint Routing selecting endpoints by route and constraints.
- Controllers/actions and attribute routing such as `[Route]`, `[HttpGet]`, `[HttpPost]`.
- Model binding extracting data from routes, queries, forms, headers, or bodies per configuration.
- Model validation and `ModelState` recording binding/validation errors.
- Action results such as `View()`, `RedirectToAction()`, `Ok()`, `NotFound()`, and `BadRequest()`.
- Razor Views, layouts, partials, and Tag Helpers for server-rendered HTML.
- Built-in dependency injection in the host.
- Filters and middleware for cross-cutting concerns.
- Authentication/authorization middleware and policy framework.

### Controller Example

```csharp
[Route("orders")]
public class OrdersController : Controller
{
    private readonly IOrderQueryService _queries;
    private readonly IConfirmOrderUseCase _confirm;

    public OrdersController(
        IOrderQueryService queries,
        IConfirmOrderUseCase confirm)
    {
        _queries = queries;
        _confirm = confirm;
    }

    [HttpGet("{id:guid}")]
    public async Task<IActionResult> Details(Guid id)
    {
        var model = await _queries.GetDetails(id);
        return model is null ? NotFound() : View(model);
    }

    [HttpPost("{id:guid}/confirm")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Confirm(Guid id)
    {
        await _confirm.Execute(id, User);
        return RedirectToAction(nameof(Details), new { id });
    }
}
```

This example illustrates action results and route constraints. In real projects, pass identity into use cases via a proper abstraction rather than coupling the domain to `ClaimsPrincipal`.

### ModelState and Validation

With ordinary MVC Controllers, actions can check `ModelState.IsValid` and re-render the View when data is invalid. With API Controllers marked `[ApiController]`, ASP.NET Core can automatically return 400 when model state is invalid under default configuration. Tests need to know which Controller type and configuration an endpoint uses.

```csharp
public class CreateOrderRequest
{
    [Required]
    [StringLength(120)]
    public string Reference { get; set; } = "";
}
```

Data Annotations support input validation. Rules such as "an order can only be confirmed while still in Draft state" still belong in application/domain logic, not as a property of model binding.

### Boundaries You Must Design

- Should request models and domain entities be kept separate?
- Along which features are application services and repositories organized?
- Where is resource-level authorization checked?
- How are transactions and concurrency handled?
- How are business errors translated into Problem Details or View errors?
- Are ModelState errors, business rule errors, and infrastructure errors distinguished?

## 5. Django: URLconf, View, Model, and Template

Django typically describes its architecture as **MTV (Model–Template–View)**. Terminology different from traditional MVC can cause confusion: a Django View usually plays a role similar to a Controller in MVC, while Templates play the presentation role.

### Concept Mapping

| General MVC | Django | Role |
|---|---|---|
| Controller | View function or class-based view | Receives requests, coordinates processing, and returns responses |
| Model | Django Model/ORM | Represents data and persistence operations; may hold some domain logic |
| View | Template | Renders context into HTML |
| Router | URLconf (`urls.py`) | Maps URLs to views |
| Form Object/Input validation | Django Form or ModelForm | Binds and validates form data |
| Middleware | Django middleware | Cross-cutting request/response processing |

### View Example

```python
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

@require_GET
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("customer"),
        pk=order_id,
    )
    return render(request, "orders/detail.html", {"order": order})
```

URLconf maps the URL to the view:

```python
from django.urls import path
from . import views

urlpatterns = [
    path("orders/<int:order_id>/", views.order_detail, name="order-detail"),
]
```

The framework provides URL dispatching, request/response objects, an ORM, a template engine, middleware, form validation, and authentication primitives. The development team still decides query services, use cases, policies, transaction boundaries, and how domain logic is organized.

### Notes on Models and Validation

Django Models are tightly coupled to the ORM in common usage. You can place certain domain behaviors and methods on Models, but do not assume all business logic belongs inside `models.py`. Django Forms/ModelForms support binding and validation; calling `save()` does not mean every `full_clean()` step runs automatically in all cases. Explicitly verify the application's validation path.

Django ORM assists with querying and storage, yet it does not determine aggregate boundaries, resource ownership, or multi-step business workflows.

## 6. Ruby on Rails: Convention over Configuration

Ruby on Rails provides an explicit convention-based MVC structure:

- Router in `config/routes.rb` maps requests to controllers/actions.
- Controllers receive requests, filter parameters, and coordinate.
- Active Record Models map data and provide validations/callbacks/associations.
- View templates and partials render HTML.
- Middleware, callbacks, and framework conventions support cross-cutting concerns.

### Route and Controller Example

```ruby
# config/routes.rb
resources :orders, only: [:index, :show, :create] do
  post :confirm, on: :member
end
```

```ruby
class OrdersController < ApplicationController
  def show
    @order = Order.find(params[:id])
  end

  def create
    @order = Order.new(order_params)

    if @order.save
      redirect_to @order, notice: "Order created."
    else
      render :new, status: :unprocessable_entity
    end
  end

  private

  def order_params
    params.require(:order).permit(:reference, :customer_id)
  end
end
```

Rails provides routing, parameter handling, strong parameters, Active Record, validations, and template conventions. `permit` restricts which attributes can be mass-assigned; it does not replace authorization or domain rules.

### Boundaries You Must Design

- When is Active Record Model logic still manageable, and when are domain/service objects needed?
- Are callbacks hiding side effects or obscuring transaction ordering?
- Does a multi-step workflow need an application service?
- Where are record-level permissions checked?
- Should queries and response DTOs/ViewModels be separated from Active Record objects?

Rails promotes conventions for rapid development. Nevertheless, conventions do not automatically prevent fat controllers, fat models, or overly tangled callback chains.

## 7. Express: Minimalist Framework Where the Team Chooses Many Boundaries

Express provides a minimalist router and middleware layer for Node.js. It does not impose a full MVC structure or a specific ORM.

### What Express Provides

- `app` and `Router` for declaring routes.
- Middleware for processing requests/responses.
- `req`, `res`, and `next` for reading input, producing responses, and passing control forward.
- Error-handling middleware.
- Template engine integration via the view engine mechanism.
- Extensibility via ecosystem packages.

Parts such as ORMs, validation, dependency injection, authentication, DTO mapping, application services, and domain models are usually chosen from libraries or structured by the team.

### Route Example

```javascript
const express = require("express");
const router = express.Router();

router.get("/orders/:id", async (req, res, next) => {
  try {
    const order = await orderQueryService.getDetail(req.params.id);
    if (!order) {
      return res.status(404).json({ code: "ORDER_NOT_FOUND" });
    }
    return res.json(order);
  } catch (error) {
    return next(error);
  }
});

module.exports = router;
```

This is a minimal example. Real applications need `req.params.id` validation, authentication, authorization, rate limiting, and appropriate error mapping. Do not assume `req.params.id` is a valid UUID merely because the route matched.

### Express Requires Application-Defined Boundaries

A common layout:

```text
src/
├── routes/          # URL mapping and HTTP handlers
├── controllers/     # Convert HTTP input into use case calls
├── application/     # Use cases and orchestration
├── domain/          # Entities, value objects, policies
├── repositories/    # Read/write ports or abstractions
├── infrastructure/  # DB clients, ORMs, and adapters
├── validators/      # Schema and input validation
└── views/            # Templates if server-rendered
```

This is one option, not a mandatory Express structure. Express offers flexibility, but the team must establish conventions, error flows, dependency wiring, and test boundaries on its own.

## 8. Comparing Responsibilities Across Platforms

| Responsibility | Spring MVC | ASP.NET Core MVC | Django | Rails | Express |
|---|---|---|---|---|---|
| Router/dispatch | DispatcherServlet + HandlerMapping | Middleware + Endpoint Routing | URLconf | Rails Router | Router |
| Handler | `@Controller` method | Controller action | View function/class | Controller action | Route callback/handler |
| Input binding | `@PathVariable`, `@RequestParam`, `@ModelAttribute`, `@RequestBody` | Model Binding | Request object, Forms | `params`, form helpers | `req.params`, `req.query`, `req.body` via middleware |
| Conversion/validation | ConversionService, WebDataBinder, Bean Validation | Model binding, Data Annotations, ModelState | Form/ModelForm, validators | Strong Parameters, Active Model validations | Typically separate middleware/packages |
| View rendering | ViewResolver, Thymeleaf/JSP | Razor | Django Template | ERB/Haml/Slim | Integrated template engine via adapter |
| JSON response | Message converters | Formatters/JSON serialization | JsonResponse/DRF if used | `render json` | `res.json` |
| Dependency injection | Spring container | Built-in DI container | Self-organized structure/services or libraries | Conventions/initializers and libraries | Self-chosen or libraries |
| Persistence | Optional Spring Data/JPA/JDBC | EF Core or other libraries | Django ORM | Active Record | No ORM imposed |
| Exception handling | `@ControllerAdvice`, resolvers | Exception middleware/filters | Middleware/exception handlers | `rescue_from` and exception handling | Error middleware |
| Cross-cutting pipeline | Filters, interceptors, AOP | Middleware, filters | Middleware | Middleware/callbacks | Middleware |

This table describes common mechanisms rather than an exhaustive list. Frameworks allow replacing or extending components; versions, packages, and configuration can alter behavior.

## 9. Frameworks Do Not Decide Model Boundaries

The word "Model" can refer to multiple kinds of objects:

| Type | Purpose | Example |
|---|---|---|
| Domain Model | Business state, behavior, and invariants | `Order`, `Money` |
| Persistence Model | Maps database tables/records and storage relationships | JPA entity, Django model, Rails Active Record |
| Request/Form Model | Receives data from clients | `CreateOrderRequest`, Django Form |
| Response DTO | API return data contract | `OrderResponse` |
| ViewModel/Presentation Model | Data tailored for a single screen | `OrderDetailViewModel` |
| Framework View Model | Rendering data container | Spring `Model`, Razor view model convention |

In small applications, one class may wear multiple hats if change drivers remain aligned. When input, persistence, and business logic have distinct lifecycles, sharing one object for everything easily breeds coupling and mass assignment risks.

### Questions You Must Answer

- Which fields are clients permitted to submit?
- Which fields are server-determined, such as owner, role, price, or status?
- Which data needs syntactic validation versus business rules?
- Which data does the View need, and should fields be hidden based on permissions?
- Can an ORM entity be serialized directly without exposing relationships?
- When the database schema changes, must the API contract and Domain Model change simultaneously?

Frameworks can bind into any designated class, yet the team must select the right class and restrict updatable fields.

## 10. Frameworks Do Not Create an Application Layer Automatically

Many frameworks permit calling repositories or ORMs directly from Controllers/View functions. That is convenient for simple CRUD, yet it does not mean all logic belongs inside handlers.

An Application Service/use case can:

- Coordinate multiple domain/repository operations.
- Check permissions in business context.
- Manage transaction boundaries.
- Call external services as part of a workflow.
- Translate outcomes into a meaningful application result.
- Ensure the same use case can be invoked from web, API, batch jobs, or message handlers.

Example:

```java
@Service
class ConfirmOrderService implements ConfirmOrderUseCase {

    private final OrderRepository orders;
    private final OrderPermissionPolicy permissions;

    @Transactional
    public void execute(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        permissions.checkCanConfirm(command.actorId(), order);
        order.confirm();
        orders.save(order);
    }
}
```

The framework manages dependency wiring and transaction integration via annotations/configuration. The team still decides what the use case does, which policies apply, and which operations fall inside the transaction.

Not every endpoint needs a service class that merely forwards calls. Introduce an application boundary when it groups a meaningful action, protects rules, or enables sharing across multiple adapters.

## 11. Data Binding Does Not Replace Validation and Authorization

Model binding converts request data into objects. It proves neither that data is valid for business purposes nor that the sender has permission to modify the target object.

Example request:

```json
{
  "displayName": "Lan",
  "email": "lan@example.com",
  "role": "ADMIN",
  "ownerId": "user-900"
}
```

If the use case only allows editing name and email, the request DTO should expose only those two fields. The server must obtain the actor and owner from the authenticated context or authoritative data, then check permissions before writing.

| Check | Question | Common Location |
|---|---|---|
| Binding/conversion | Can the string convert to UUID/int/date? | Web framework/converter |
| Input validation | Is the field blank or out of range? | Form Object/Request DTO validator |
| Business rule | Is the order in a state permitting edits? | Application/domain |
| Authorization | Is the current user permitted to modify this order? | Security policy/application service |
| Persistence constraint | Does the data violate unique/FK/check constraints? | Database and data layer |

Do not treat validation annotations or strong parameters as authorization mechanisms. They answer different questions.

## 12. Authentication, Authorization, and Middleware/Filters

Frameworks generally offer pipelines for cross-cutting concerns. Yet the team must define policies and enforcement points.

- Authentication establishes the sender's identity.
- Authorization determines whether that identity may perform an action or access a resource.
- CSRF protection guards state-changing requests under cookie-based authentication where applicable.
- Rate limiting throttles request frequency.
- Logging/tracing records request flows and correlation IDs.
- Input size limits and upload policies protect system resources.

Middleware/filters/interceptors fit cross-cutting policies or protocol checks. Resource-specific permissions often require business data and should be verified in application/domain policies. For example, a filter may confirm the user is logged in; the use case must still confirm that user is permitted to approve that specific order.

Never hide a button in the View and assume users cannot hit the endpoint. Every state-changing operation must enforce authorization on the server.

## 13. Exception Handling and Error Contracts

Platforms all provide ways to centralize exception handling, yet teams must define the mapping from application errors to HTTP responses.

| Error Type | Typical Response | Required Content |
|---|---|---|
| Binding/conversion | 400 | Error code and invalid field |
| Validation | 400 or 422 per contract | Per-field errors and guidance to fix |
| Unauthenticated | 401 or login redirect | Re-authentication guidance |
| Insufficient permission | 403 or 404 per policy | Safe information, avoiding over-disclosure |
| Not found | 404 | Stable error code and next action |
| State conflict | 409 | Guidance to reload latest version or resolve conflict |
| Unexpected error | 500 | Generic message and correlation/reference ID |

Spring provides `@ControllerAdvice`; ASP.NET Core provides exception-handling middleware and filters; Django provides middleware and custom error handlers; Rails provides `rescue_from`; Express uses error-handling middleware. Regardless of mechanism, responses must be consistent and must never leak stack traces, SQL, or secrets.

## 14. Templates, ViewModels, and Response Serialization

Frameworks provide template engines or JSON serializers, yet the application still decides what data enters the View.

### Server-Rendered Views

The Controller or view function prepares a ViewModel/context and invokes a template. Templates should focus on presentation:

```html
<h1 th:text="${order.reference}">ORD-42</h1>
<p th:text="${order.statusLabel}">Processing</p>
```

Views should not query the database or compute business rules themselves. Required data should be prepared ahead of rendering to prevent lazy loading and redundant queries.

### JSON Responses

Serializers transform objects into representations. Returning raw ORM entities risks circular references, lazy loading issues, exposing internal fields, or breaking API contracts when persistence schemas change. Response DTOs control public fields and keep API contracts stable.

### Data Formatting

Currency, date/time, and translated label formatting can live in presentation mappers/formatters. The domain should hold meaningful values such as `Money` or `Instant`; ViewModels can hold `"1.250.000 ₫"` or locale-formatted date strings when required by the UI.

## 15. State and Request Lifecycle

Frameworks commonly supply session, cookie, flash message, or client state integrations. Teams must decide which state belongs in the URL, request, session, browser storage, or database.

| State | Typical Place | Rationale |
|---|---|---|
| Shareable filter, sort, pagination | URL query | Bookmarking, refreshing, and Back/Forward |
| Recently submitted form with validation errors | Request/Form Object and ViewModel | Retain valid inputs during error re-render |
| Post-redirect notice | Flash attribute/short-lived session | Only needed on the very next request |
| Short wizard | Session or persisted draft with ID | Retain data across multiple requests |
| Local UI state | Component/ViewModel/browser state | Does not necessarily need server persistence |
| Order status | Domain Model/database | Authoritative business data |

Do not treat the session as a dumping ground for all data or hidden fields as proof of ownership. Frameworks provide storage mechanisms; the application defines lifecycle, scope, expiry, and re-verification upon retrieval.

## 16. Persistence and ORMs: Frameworks Do Not Replace Domain Modeling

Spring Data JPA, Entity Framework Core, Django ORM, and Rails Active Record all map objects to databases. They vary in offering repository-like APIs, query builders, migrations, or change tracking.

However:

- An ORM entity is a persistence model; it is not automatically a suitable Domain Model.
- Associations/relationships do not automatically define aggregate boundaries.
- Lazy/eager loading does not automatically solve N+1 queries or View data requirements.
- Database transactions do not decide which operations a use case must span.
- Unique/FK/check constraints protect storage integrity, yet do not replace domain policies and behavior.
- The Repository pattern is not mandatory if the framework/ORM already provides an adequate abstraction; however, data access boundaries must remain clear.

Choose abstraction depth according to complexity and change requirements. A small CRUD feature can use an ORM directly through a service; a rule-heavy domain may benefit from separate Domain Models and repository ports.

## 17. Testing: Frameworks Provide Tools; Teams Define Contracts

Platforms supply test utilities, yet teams must decide what needs verification.

| Platform | Common Tools | Appropriate Scope |
|---|---|---|
| Spring MVC | MockMvc, `@WebMvcTest`, `@SpringBootTest` | Routing, binding, validation, filters, exception handlers, and integration |
| ASP.NET Core | `WebApplicationFactory`, TestServer, integration tests | Routing, model binding, middleware, DI, and HTTP contracts |
| Django | Django test client, `TestCase`, `RequestFactory` | URLconf, views, forms, middleware, and responses |
| Rails | Rails integration/controller tests, request specs | Routes, params, validations, callbacks, and responses |
| Express | Supertest and Node test frameworks | Routers, middleware, handlers, and error responses |

Essential test categories:

- Valid path/method routes and invalid routes.
- Proper source binding and invalid type conversions.
- Validation success, failure, and boundary values.
- Requests containing out-of-contract fields cannot mutate internal data.
- Authentication, authorization, and CSRF per the application model.
- Exception mapping returning proper statuses and error bodies.
- Use case is invoked properly on valid input and skipped when rejected.
- Persistence and transactions are tested at the right layer.
- Views/responses include only permitted fields and escape untrusted content.

Do not stop at testing that the framework boots or a route returns 200. Verify the contracts clients depend on and the boundaries protecting data.

## 18. Choosing a Framework by Built-in Mechanisms and Needed Boundaries

When evaluating a platform, use these questions:

| Question | Why It Matters |
|---|---|
| Do the router and request pipeline fit the endpoint count? | Determines entry point structure and cross-cutting concerns |
| Does model binding control data sources and types? | Reduces input bugs and mass assignment risk |
| Does validation integrate well with error responses? | Helps produce consistent input contracts |
| Do DI and configuration support test boundaries? | Makes swapping dependencies and testing use cases easier |
| Do templates/serializers fit the UI style? | Shapes how Views and API responses are built |
| Are security primitives suitable? | Reduces configuration risks for authentication/authorization |
| Does persistence integration fit data and transaction needs? | Affects mapping, querying, and consistency |
| Are route/request testing tools available at the right level? | Helps safeguard HTTP contracts |
| Are the ecosystem and conventions sustainable? | Impacts onboarding and long-term operations |

Do not pick a framework simply because it has the most features. A minimalist framework fits teams wanting to define their own boundaries; a batteries-included framework accelerates delivery yet requires understanding its conventions and lifecycle thoroughly.

## 19. Process for Mapping a Requirement onto a Platform

When implementing an MVC feature, proceed in sequence:

1. **Identify the user action:** view, create, update, delete, or execute which workflow?
2. **Design the HTTP contract:** path, method, query, headers, content type, and response.
3. **Choose the handler mechanism:** Controller/action/view function/route callback per framework.
4. **Select the input model:** Form Object, Request DTO, or command; accept only permitted fields.
5. **Define binding and validation:** conversions, field constraints, nested validation, and errors.
6. **Identify the use case:** which application service orchestrates the action?
7. **Place domain rules:** which entity, value object, or policy protects invariants?
8. **Define persistence boundaries:** which repository/ORM/DAO reads/writes data and where transactions sit?
9. **Prepare the output model:** ViewModel/Response DTO containing strictly the fields to present.
10. **Choose error mapping and security:** status codes, authentication, authorization, CSRF, and logging.
11. **Write tests by boundary:** routing, binding, validation, use case, persistence, and response.

Frameworks can automate many steps, yet defining accurate contracts and responsibilities must come before relying on annotations or conventions.

## 20. Common Misconceptions

### Having an MVC Framework Means the Architecture Is Automatically Clean

Frameworks supply default structure, yet a Controller can still hold all SQL and business logic; a Model can still accept arbitrary client fields; a View can still query the database. Explicit boundaries must still be designed.

### An ORM Entity Is Always the Domain Model

An entity can serve as both persistence model and domain model in small projects. When lifecycles, rules, and schemas diverge, separating those roles becomes necessary.

### Model Binding Means Data Is Valid

Successful binding only means the framework transferred data into parameters/objects. It does not prove business rules or authorization succeeded.

### Middleware/Filters Can Replace All Permission Checks

Middleware fits authentication and global policies. Resource-specific permissions usually require use cases and business data.

### Having Dependency Injection Means Having Layered Architecture

DI constructs and wires objects. It does not automatically prevent Controllers from depending directly on databases or Domain Models from depending on HTTP.

### Having a Repository Means Persistence Is Completely Decoupled

Repositories create meaningful abstractions only when contracts and dependencies are placed properly. If an interface merely wraps a single ORM call with no benefit, an extra layer may be unnecessary.

### Framework Exception Handling Is Enough

Exception handlers provide an error-mapping hook. The team must still define error codes, statuses, messages, logging, and non-disclosure policies.

## Conclusion

Spring MVC, ASP.NET Core MVC, Django, Rails, and Express all provide mechanisms for receiving requests, routing, binding data, and producing responses, though integration depth and terminology vary. Spring MVC has `DispatcherServlet` and handler mappings; ASP.NET Core has middleware/endpoint routing and model binding; Django uses URLconf, View functions/classes, and Templates under MTV; Rails leans heavily on MVC conventions and Active Record; Express offers minimalist routing and middleware leaving many choices to the team.

Frameworks handle plumbing and expose extension points. The development team must define Request DTOs, ViewModels, use cases, Domain Models, repository boundaries, transactions, authorization, state lifecycles, and error contracts. By clearly separating platform mechanisms from architectural decisions and product rules, applications can leverage their framework while preserving boundaries that remain testable, maintainable, and adaptable.
