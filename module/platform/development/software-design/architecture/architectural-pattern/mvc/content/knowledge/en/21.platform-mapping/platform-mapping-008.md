# Equivalent Roles in Rails, Django, and ASP.NET Core MVC

MVC is a way of separating responsibilities among receiving interactions, processing data/business logic, and presenting results. Modern web frameworks implement this idea using different terminology, conventions, and mechanisms. Therefore, when moving from one platform to another, map **actual roles** rather than merely looking for classes named Model, View, or Controller.

Ruby on Rails and ASP.NET Core MVC use MVC naming fairly directly. Django commonly calls its architecture MTV (Model–Template–View): a Django View handles requests and produces responses, so in role it is close to a Controller in MVC; Django's Template is the part corresponding to the View. ASP.NET Core MVC has explicit Controllers and Razor Views, yet the word Model is used broadly across many data types such as domain models, input models, and view models.

In the **MODEL_VIEW_CONTROLLER** module, learners need to trace request flows, design data contracts, handle forms, errors, security, and test web applications. Comparing these three platforms reveals the architectural responsibilities that remain constant even as naming and code syntax change.

## 1. Role Map Across the Three Platforms

| Role in MVC | Ruby on Rails | Django | ASP.NET Core MVC |
|---|---|---|---|
| Request intake and coordination | Controller inheriting from `ApplicationController` or `ActionController::Base` | View function or class-based view | Controller inheriting from `Controller` or `ControllerBase` |
| Presentation layer | ERB/Haml templates, partials, layouts | Django Templates, includes, base templates | Razor Views `.cshtml`, partials, layouts |
| Business/data model | Typically Active Record models or POROs | Django Models/ORM and business objects | Domain models/entities, application models |
| Form/request data mapping | `params`, Strong Parameters | Request data, Form/ModelForm | Model Binding, Input Models |
| Input validation | Active Model validations, custom validation | Form validation, validators, model/database constraints | Data Annotations, custom validation, ModelState |
| Common data access | Active Record | Django ORM | EF Core, DbContext |
| Routing | `config/routes.rb` | URLconf (`urls.py`) | Endpoint/conventional/attribute routing |
| Data contract for View/API | Instance variables, presenters/serializers/DTOs as needed | Context dictionary, forms, serializers/DTOs as needed | ViewModels, action results, DTOs |
| Error handling | Rescue/exception handling, `rescue_from`, error pages | Exception middleware, handlers, HTTP responses | Exception middleware, filters, Problem Details |

This table describes common conventions, not mandatory rules for every project. Rails allows dedicated service objects or domain objects; Django does not force all business logic into Models; ASP.NET Core MVC does not require using EF Core or the Repository pattern.

## 2. Rails: Convention-Driven MVC

**Ruby on Rails** organizes web applications around MVC and uses conventions to connect routes, controller actions, models, and views. For a resource such as Task, Rails typically places related files in familiar directories:

~~~text
app/
  controllers/
    tasks_controller.rb
  models/
    task.rb
  views/
    tasks/
      index.html.erb
      show.html.erb
      new.html.erb
      _form.html.erb
config/
  routes.rb
~~~

Conventions allow the framework to infer the view corresponding to a controller action. For example, `TasksController#index` typically renders `app/views/tasks/index.html.erb` unless another template or redirect is specified.

### 2.1. Routes Mapping URLs to Controller Actions

In `config/routes.rb`:

~~~ruby
Rails.application.routes.draw do
  resources :tasks, only: [:index, :show, :new, :create]
end
~~~

Rails generates resourceful routes:

| HTTP Method | Path | Controller Action | Meaning |
|---|---|---|---|
| GET | `/tasks` | `index` | Task list |
| GET | `/tasks/:id` | `show` | Task details |
| GET | `/tasks/new` | `new` | Show form |
| POST | `/tasks` | `create` | Create task |

Routes are responsible for recognizing endpoints and forwarding requests to actions. They are not Models, Views, or an appropriate place for complex business rules.

### 2.2. Controller Receiving Requests and Selecting Responses

~~~ruby
class TasksController < ApplicationController
  def index
    @tasks = current_user.tasks.order(created_at: :desc)
  end

  def new
    @task = Task.new
  end

  def create
    @task = current_user.tasks.new(task_params)

    if @task.save
      redirect_to task_path(@task), notice: "Task created."
    else
      render :new, status: :unprocessable_entity
    end
  end

  private

  def task_params
    params.require(:task).permit(:title, :due_date)
  end
end
~~~

The Controller:
- Reads data from requests via `params`.
- Uses Strong Parameters to permit only accepted fields.
- Calls Models or services to perform operations.
- Selects template rendering or redirects.
- Returns appropriate status codes.

`current_user` in the example is an application-provided method, typically coming from an authentication mechanism. Creating the task through `current_user.tasks` scopes the owner to the current user; never take an arbitrary owner ID from a form and trust it as a valid identity.

Controllers should stay thin. When a use case involves multiple steps, external service integrations, or complex rules, move orchestration into a service object or application layer.

### 2.3. Model Commonly Uses Active Record

~~~ruby
class Task < ApplicationRecord
  belongs_to :user

  validates :title, presence: true, length: { maximum: 120 }

  enum status: {
    open: 0,
    in_progress: 1,
    done: 2
  }

  def complete!
    raise "Only open tasks can be completed" unless open?

    update!(status: :done)
  end
end
~~~

Active Record combines data mapping with object behavior. Models can declare associations, validations, scopes, and business methods.

Rails conventions often place substantial persistence and validation responsibilities in Active Record models. As a domain grows more complex, domain objects, policies, or services can be extracted to avoid turning models into "fat models." Choose boundaries based on actual complexity; not every method needs its own service class.

Database constraints remain necessary for invariants such as uniqueness or foreign keys. Rails validations improve user feedback, but they do not replace constraints when concurrent requests write simultaneously.

### 2.4. View Uses ERB and Partials

`app/views/tasks/index.html.erb`:

~~~erb
<h1>Task List</h1>

<% if @tasks.empty? %>
  <p>No tasks yet.</p>
<% else %>
  <ul>
    <% @tasks.each do |task| %>
      <li>
        <%= link_to task.title, task_path(task) %>
        <span><%= task.status.humanize %></span>
      </li>
    <% end %>
  </ul>
<% end %>
~~~

ERB allows embedding Ruby into templates. Use partials such as `_form.html.erb` to reuse forms between creation and edit pages. Views should focus on markup and presentation; they should not issue multiple queries or hold business state-transition rules.

Rails automatically escapes normal content when rendering ERB using safe output tags. Do not use `raw` or `html_safe` on untrusted content without proper context-aware sanitization.

### 2.5. Forms, Validation, and Errors

Forms typically submit data to controllers. Strong Parameters control mass assignment; Active Record validations check data before saving. When `save` fails, the controller re-renders the form and the View can inspect `@task.errors` to display errors.

Strong Parameters are not authorization. Permitting a `:status` field does not mean the user is authorized to transition states freely. Sensitive operations require policies/use cases to check permissions and current state.

Rails supports CSRF protection for web forms via authenticity tokens. State-changing endpoints should use appropriate HTTP methods and retain CSRF protection according to application configuration.

## 3. Django: MTV and the Controller Equivalent

Django commonly refers to its architecture as **Model–Template–View (MTV)**. The term "View" in Django refers to the component that receives requests, executes processing, and returns responses. Thus, when compared with traditional MVC:

- Django Model corresponds to Model.
- Django Template corresponds to View.
- Django View functions/classes fulfill a role close to Controller.

This is an important terminology difference. Do not conclude that Django lacks a Controller merely because the framework calls its request handlers Views.

An application structure might look like this:

~~~text
project/
  config/
    urls.py
  tasks/
    models.py
    views.py
    urls.py
    forms.py
    templates/
      tasks/
        task_list.html
        task_form.html
~~~

### 3.1. URLconf Maps URLs to Django Views

`tasks/urls.py`:

~~~python
from django.urls import path
from . import views

app_name = "tasks"

urlpatterns = [
    path("", views.task_list, name="list"),
    path("new/", views.task_create, name="create"),
]
~~~

The project URLconf can include the app's URLconf:

~~~python
from django.urls import include, path

urlpatterns = [
    path("tasks/", include("tasks.urls")),
]
~~~

URLconf maps paths and parameters to view functions or class-based views. It plays the routing role equivalent to Rails routes and ASP.NET Core routing.

### 3.2. Django View Functions Handle Requests

~~~python
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from .models import Task

@login_required
def task_list(request):
    tasks = (
        Task.objects
        .filter(owner=request.user)
        .order_by("-created_at")
    )

    return render(
        request,
        "tasks/task_list.html",
        {"tasks": tasks},
    )
~~~

The `task_list` function receives an `HttpRequest`, queries data, and returns an `HttpResponse` via `render`. In terms of responsibility, this is equivalent to a Controller action in MVC.

Django provides class-based views such as ListView or CreateView to encapsulate common flows. Choosing function-based or class-based views depends on complexity and extensibility needs; both serve as request-handling mechanisms.

### 3.3. Django Models and ORM

~~~python
from django.conf import settings
from django.db import models

class Task(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        DONE = "done", "Done"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=120)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)
~~~

Django Models declare fields, relationships, and data metadata; the ORM provides QuerySets for querying. Model methods or managers can hold related behavior, while multi-step use cases can live in separate service/application modules.

One detail to remember: calling `Model.save()` does not automatically run `full_clean()` in all cases. To run model validation, invoke it explicitly or use Forms/ModelForms and appropriate mechanisms. Database constraints remain the final safeguard for uniqueness, foreign keys, and schema-level invariants.

### 3.4. Templates Correspond to Views

`tasks/templates/tasks/task_list.html`:

~~~django
<h1>Task List</h1>

{% if tasks %}
  <ul>
    {% for task in tasks %}
      <li>
        {{ task.title }}
        <span>{{ task.get_status_display }}</span>
      </li>
    {% endfor %}
  </ul>
{% else %}
  <p>No tasks yet.</p>
{% endif %}
~~~

Django Templates use their own syntax to display variables, iterate, and evaluate conditions. Templates should focus on presentation; avoid putting database queries or business logic into arbitrary template tags.

Autoescaping is enabled by default in standard template contexts. Never use `safe` on user-controlled content unless you have guaranteed proper sanitization.

### 3.5. Forms and ModelForms

Django has a Form system for binding and validating data. ModelForm can generate a form from a Django Model:

~~~python
from django import forms
from .models import Task

class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title"]
~~~

View handling GET and POST:

~~~python
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

@login_required
def task_create(request):
    if request.method == "POST":
        form = TaskForm(request.POST)

        if form.is_valid():
            task = form.save(commit=False)
            task.owner = request.user
            task.save()
            return redirect("tasks:list")
    else:
        form = TaskForm()

    return render(
        request,
        "tasks/task_form.html",
        {"form": form},
    )
~~~

The Form handles binding and validation; the View function coordinates the request and decides the response. `owner` is assigned from `request.user`, never taken from client-submitted input.

Django provides CSRF middleware and the `{% csrf_token %}` template tag for web POST forms. For access control, use decorators, mixins, permissions, or dedicated policies. Successful authentication does not automatically mean a user can view every object; querysets must still be scoped by owner/tenant or appropriate permissions.

## 4. ASP.NET Core MVC: Controllers, Razor Views, and Multiple Kinds of Models

ASP.NET Core MVC uses MVC terminology directly. Controllers process requests and return Action Results; Razor Views render HTML; Model is a broad term covering data that actions receive or pass to Views.

A common structure:

~~~text
Controllers/
  TasksController.cs
Models/
  Task.cs
  CreateTaskInputModel.cs
  TaskListViewModel.cs
Views/
  Tasks/
    Index.cshtml
    Create.cshtml
    _TaskForm.cshtml
Data/
  AppDbContext.cs
~~~

Large projects can organize by feature and separate Application/Domain/Infrastructure. The MVC framework does not require all Model types to sit inside a single folder named Models.

### 4.1. Routing and Controller Actions

In application configuration:

~~~csharp
var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllersWithViews();

var app = builder.Build();

app.UseRouting();
// Register appropriate authentication schemes in the service container.
app.UseAuthentication();
app.UseAuthorization();

app.MapControllerRoute(
    name: "default",
    pattern: "{controller=Home}/{action=Index}/{id?}");

app.Run();
~~~

Conventional routing maps URLs by controller/action. ASP.NET Core also supports attribute routing using `[Route]`, `[HttpGet]`, `[HttpPost]`, and matching attributes.

Authentication and authorization middleware ordering must be configured properly. Routing only selects the endpoint; authorization policies must still be enforced on the server.

### 4.2. Input Models and Model Binding

ASP.NET Core Model Binding converts data from route, query string, and forms into action parameters; request bodies are typically read through input formatters when a source such as `[FromBody]` is specified or inferred by API configuration. Create Input Models describing precisely the fields clients are permitted to send:

~~~csharp
using System.ComponentModel.DataAnnotations;

public sealed class CreateTaskInputModel
{
    [Required]
    [StringLength(120)]
    public string Title { get; set; } = "";
}
~~~

Do not bind directly to entire domain entities when clients are only permitted to modify a few fields. Input Models reduce the risk of overposting, where clients supply extra sensitive properties such as OwnerId, Status, or IsAdmin.

### 4.3. Controller Calling Application Services

~~~csharp
[Authorize]
public sealed class TasksController : Controller
{
    private readonly ITaskService _tasks;
    private readonly ICurrentUser _currentUser;

    public TasksController(
        ITaskService tasks,
        ICurrentUser currentUser)
    {
        _tasks = tasks;
        _currentUser = currentUser;
    }

    [HttpGet]
    public async Task<IActionResult> Index(
        CancellationToken cancellationToken)
    {
        var result = await _tasks.GetList(
            _currentUser.UserId,
            cancellationToken);

        var rows = result
            .Select(task => new TaskRowViewModel(
                task.Id,
                task.Title,
                task.StatusLabel))
            .ToList();

        var model = new TaskListViewModel(
            rows,
            rows.Count == 0);
        return View(model);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> Create(
        CreateTaskInputModel input,
        CancellationToken cancellationToken)
    {
        if (!ModelState.IsValid)
        {
            return View(input);
        }

        await _tasks.Create(
            input.Title,
            _currentUser.UserId,
            cancellationToken);

        return RedirectToAction(nameof(Index));
    }
}
~~~

`ICurrentUser` in the example is an application-defined abstraction for retrieving the authenticated identity; it is not a mandatory built-in type of ASP.NET Core. Assume `ITaskService.GetList` returns a collection with `Id`, `Title`, and `StatusLabel` properties; the Controller maps them into ViewModel rows. `ITaskService` represents an application service. The Controller neither writes SQL directly nor decides state-transition rules.

### 4.4. ViewModels and Razor Views

ASP.NET Core commonly distinguishes:
- Domain entity: business model.
- Input Model: data received from forms/requests.
- ViewModel: data prepared for Razor Views.
- DTO: exchange contract across layers or APIs.

ViewModel example:

~~~csharp
public sealed record TaskRowViewModel(
    Guid Id,
    string Title,
    string StatusLabel);
    
public sealed record TaskListViewModel(
    IReadOnlyList<TaskRowViewModel> Tasks,
    bool IsEmpty);
~~~

Razor View `Views/Tasks/Index.cshtml`:

~~~cshtml
@model TaskListViewModel

<h1>Task List</h1>

@if (Model.IsEmpty)
{
    <p>No tasks yet.</p>
}
else
{
    <ul>
    @foreach (var task in Model.Tasks)
    {
        <li>
            @task.Title
            <span>@task.StatusLabel</span>
        </li>
    }
    </ul>
}
~~~

Razor performs HTML encoding for ordinary expressions. Be cautious with `Html.Raw` as it bypasses encoding; do not render untrusted HTML as safe content.

### 4.5. Validation and ModelState

Data Annotations such as `[Required]` and `[StringLength]` are used by Model Validation. After model binding and validation, the Controller checks `ModelState.IsValid`. If invalid, the action can return the View along with the Input Model so the user can fix errors.

`[ValidateAntiForgeryToken]` protects POST actions with an antiforgery token. `[Authorize]` requires an authenticated request per the corresponding policy. The two solve different problems: antiforgery prevents forged browser requests; authorization checks permission to perform an action.

EF Core is commonly used for data access via `DbContext`, though ASP.NET Core MVC does not mandate EF Core or a specific Repository abstraction. In applications with many use cases, application services and data access abstractions keep HTTP separated from persistence.

## 5. Comparing Processing Flows for the Same Use Case

Consider the use case of creating a task with a required title and setting its owner to the logged-in user:

~~~mermaid
flowchart TD
    A["User sends POST /tasks"] --> B["Routing selects request handler"]
    B --> C{"Platform"}
    C --> R["Rails: TasksController#create"]
    C --> D["Django: task_create view"]
    C --> N["ASP.NET: TasksController.Create"]
    R --> V["Bind + validate + authorize"]
    D --> V
    N --> V
    V --> S["Application / Model operation"]
    S --> P["Persistence"]
    P --> O["Redirect or response"]
    O --> H["View renders result"]
~~~

| Step | Rails | Django | ASP.NET Core MVC |
|---|---|---|---|
| Select handler | Rails router | URLconf | Endpoint routing |
| Read input | `params` | `request.POST` and Form | Model Binding |
| Validate input | Strong Parameters + Active Model validation | Form/ModelForm validation | Model Validation + ModelState |
| Assign identity | Current user from authentication layer | `request.user` | Claims/principal via abstraction |
| Execute use case | Model/service object | View calls Model/service | Controller calls application service |
| Common persistence | Active Record | Django ORM | EF Core/DbContext |
| Success response | Redirect/render | Redirect/render | RedirectToAction/View/ActionResult |
| Validation failure response | Re-render template with errors | Render template with form errors | Return View with ModelState |

Method names and file locations differ, yet the design questions remain identical: who may submit which fields, what verifies permissions, where business rules live, what operations a transaction wraps, and what data the View receives?

## 6. Comparing Form Binding and Validation

Forms are where differences across frameworks show up clearly:

| Aspect | Rails | Django | ASP.NET Core MVC |
|---|---|---|---|
| Request data | `params` | `request.POST` / `request.GET` | Model Binding |
| Form object | Typically Model or Form Object | Form / ModelForm | Input Model / ViewModel |
| Allowed fields | Strong Parameters | Declare `fields` in Form/ModelForm | Select properties on Input Model |
| Validation | Active Model validations | Field/Form/Model validation as invoked | Data Annotations/custom validation |
| Error output | `errors` on object | `form.errors` | `ModelState` |
| Re-render | `render :new` or template | `render(request, template, context)` | `return View(input)` |

Commonality: input errors must be routed back to the form while preserving user-editable data. Difference: each framework provides its own objects, lifecycle, and validation APIs.

Do not confuse input validation with business rules. For example, a title of valid length does not prove the user is permitted to create tasks in a specific project. Application services must still verify permissions and domain models must still protect state.

## 7. Comparing Models and the Data Access Layer

All three frameworks offer popular ORMs, though the degree of coupling between Model and persistence differs:

| Platform | Common Mechanism | Architectural Note |
|---|---|---|
| Rails | Active Record | Model usually maps directly to a table and holds validations/associations |
| Django | Django ORM | Model declares schema/relationships; queries via Manager/QuerySet |
| ASP.NET Core | EF Core | Entities and DbContext; can use repositories or query via application services |

An ORM does not automatically produce a good domain architecture. An entity can be strictly a persistence structure; domain behavior can live in entities, domain services, or the application layer depending on organization.

When business logic grows complex:
- Keep business rules independent of HTTP.
- Scope transactions to use cases.
- Place queries where tenant/owner filtering can be controlled.
- Use DTOs/ViewModels instead of returning raw entities to UIs.
- Use database constraints for invariants requiring concurrent protection.

Rails Active Record models commonly integrate persistence and validation. Django Models also describe schema and can contain methods/managers. EF Core can map domain entities or separate persistence entities. Do not force all three platforms into identical class structures; preserve the same responsibility principles.

## 8. Security: Equivalent Responsibilities

API names differ, yet core security requirements remain identical:

| Goal | Rails | Django | ASP.NET Core MVC |
|---|---|---|---|
| Authentication | Authentication framework/gem or app mechanism | Authentication middleware, `request.user` | Authentication middleware, ClaimsPrincipal |
| Authorization | Policy/authorization logic in app | Permissions, decorators, mixins, or policies | `[Authorize]`, policies/authorization services |
| Form CSRF protection | Authenticity token | CSRF middleware and `{% csrf_token %}` | Antiforgery token and `[ValidateAntiForgeryToken]` |
| Mass assignment/overposting protection | Strong Parameters | Form declaring permitted fields | Input Model restricting properties |
| XSS | ERB auto-escaping by default in normal contexts | Template autoescape by default | Razor HTML encoding |
| Data scoping | Scopes/queries by current user and policy | QuerySets scoped by owner/tenant | Queries scoped by user/tenant and authorization |

Checkpoints across every platform:

1. Never trust client-submitted owner IDs, roles, or tenant IDs.
2. Check permissions on specific resources, not merely whether the user is logged in.
3. Scope queries by owner/tenant to prevent cross-tenant or cross-user data access.
4. Use parameterized queries/ORM query APIs; avoid string-concatenated SQL.
5. Apply output encoding and never mark untrusted HTML as safe.
6. Enforce CSRF protection on cookie-authenticated state-changing browser requests.
7. Never expose internal exceptions, SQL, or stack traces to users.

Hiding a button in a View is not authorization. Clients can still invoke the endpoint directly. The server must verify permissions in every use case.

## 9. Error Handling and HTTP Responses

All three platforms can render HTML, redirect, or return JSON, though mechanisms live in different places.

- **Rails:** controllers can render templates or redirect; exceptions can be handled locally, via `rescue_from`, or via application-level error handling.
- **Django:** views return HttpResponse/redirects; exception middleware and error handlers handle request-scoped errors.
- **ASP.NET Core MVC:** controllers return IActionResult; exception middleware, exception filters, or Problem Details can standardize errors.

Validation errors usually require re-rendering the form. Not-found errors may return 404. Business conflicts may return 409 for APIs or a notice page for HTML. Unexpected errors require safe responses and internal logging.

Do not turn every exception into 200 or expose internal error messages. HTTP contracts should stay consistent across endpoints.

## 10. Testing Across Platforms

| Test Type | Rails | Django | ASP.NET Core |
|---|---|---|---|
| Model/service unit tests | Minitest or RSpec | Django TestCase/Python test tools | xUnit/NUnit/MSTest |
| Controller/request tests | Controller/Integration tests | Test Client with URLs/views | Controller unit tests or MVC integration |
| Integration tests | Rails integration/system tests | TestCase, TransactionTestCase | WebApplicationFactory/TestServer |
| Database tests | Test database, transactional fixtures | Test database and transaction tests | Test database, EF Core provider/containers |
| UI tests | System tests with browser drivers | Browser/E2E tools | Browser/E2E tools |

The name of the testing framework matters less than the test boundary:

- Model/domain tests verify business rules.
- Request/Controller tests verify routing, binding, status, and responses.
- Repository integration tests verify queries and constraints against a suitable database.
- Security tests verify users cannot access resources outside their permissions.
- Browser tests verify forms and critical interactive flows.

When testing transactions or locking, use a database engine compatible with production. SQLite, in-memory providers, or mocks may not reproduce production database behavior faithfully. Especially with EF Core, the InMemory provider is not a relational database; it does not verify SQL translation, foreign keys, or real RDBMS transaction semantics.

## 11. Transferable Concepts When Switching Platforms

When moving from Rails to Django or ASP.NET Core MVC, carry over the mindset of separating responsibilities:

- The Controller-equivalent receives requests and chooses responses.
- Views/Templates/Razor only present prepared data.
- Models/domain hold state and business rules.
- Form/input models are input contracts.
- ViewModels/DTOs are output contracts.
- Repositories/ORMs handle persistence.
- Authentication establishes identity; authorization checks permissions.
- Transactions wrap use cases requiring atomicity.
- Tests are placed at the boundaries needing verification.

What must be relearned are the concrete APIs and conventions:
- Rails: routes, controller callbacks, params, Strong Parameters, Active Record, partials, and Rails testing.
- Django: URLconf, function/class-based views, Form/ModelForm, QuerySets, middleware, and Django testing.
- ASP.NET Core: routing, dependency injection, model binding, ModelState, filters/middleware, Razor, and WebApplicationFactory.

Do not carry class or package naming verbatim from one framework to another and assume equivalence. Identify responsibilities first, then choose the platform's idiomatic mechanism.

## 12. Choosing a Platform and Level of Abstraction

All three frameworks support building server-rendered MVC applications. Framework choice depends on language, ecosystem, team skills, required integrations, operations, and product needs.

| Criterion | Rails | Django | ASP.NET Core MVC |
|---|---|---|---|
| Language | Ruby | Python | C# |
| Style | Strong conventions, batteries included | Full-featured framework, explicit apps and URLconf | Deep integration with .NET, DI, and middleware |
| Common ORM | Active Record | Django ORM | EF Core |
| Templates | ERB and alternatives | Django Templates | Razor |
| Convention strengths | Resourceful routing, convention over configuration | Apps, URLconf, Form/ModelForm, admin ecosystem | Strong typing, DI, middleware, model binding |
| Trade-offs to watch | Active Record can accumulate too many responsibilities in models | View functions/classes can bloat without an application boundary | Must explicitly design Input Models, ViewModels, and service boundaries |

No framework guarantees good architecture automatically. Conventions speed up development, yet dependencies, access permissions, transactions, and model/controller complexity still require discipline.

### 12.1. When to Add a Service/Presenter Layer?

You can add an application or presenter layer when:
- An operation spans multiple steps or repositories.
- Business logic is invoked from web, background jobs, and message handlers.
- Explicit transaction boundaries are needed.
- Presentation logic is reused or needs isolated unit testing.
- Controllers/View functions begin accumulating complex business branches.
- The domain needs isolation from the ORM or framework.

Do not add a layer merely to rename a method and forward calls. Abstractions should protect meaningful boundaries.

## 13. Common Mistakes When Comparing Frameworks

| Mistake | Why It Is Wrong | Correct Understanding |
|---|---|---|
| Django View is MVC's View | Django Views receive requests and return responses | It is close to the Controller role; Django Templates align with View |
| Rails Model is only a database row | Active Record models carry associations, validations, and behavior | Can hold domain behavior, though fat models should be avoided |
| ASP.NET Core Model is a single Model class | The term Model spans multiple data shapes | Distinguish entities, input models, view models, and DTOs |
| ORMs automatically enforce authorization | Valid queries can still return another owner's data | Scope queries and enforce authorization |
| Form validation replaces domain validation | Use cases can be invoked from multiple entry points | Protect invariants in domain/application layers |
| Strong Parameters/Model Binding is authorization | They only control field binding, not permission | Check permissions by user and resource |
| Views can make final permission decisions | Clients can call endpoints directly | Server verifies permissions in use cases |
| Every project must use the Repository pattern | Framework ORMs already provide a persistence abstraction | Add repositories only when they create useful boundaries |
| Mock tests prove the database works | Mocks do not execute SQL or constraints | Use integration tests with an appropriate database |

## 14. Process for Reading a New MVC Codebase

When starting with an unfamiliar framework or project, read in this order:

1. Find route/URL mappings to see where requests enter.
2. Open the controller action or Django view invoked by the route.
3. Identify where input data is bound and validated.
4. Trace calls into application services, model methods, or use cases.
5. Locate the ORM/repositories and how queries are scoped by owner/tenant.
6. Identify templates/ViewModels/serializers used to produce responses.
7. Inspect error handlers, authentication, authorization, and CSRF.
8. Locate tests covering requests and persistence.
9. Redraw the request flow using the framework's actual component names.

Once the flow is mapped, evaluate whether responsibilities sit in the right places: are Controllers holding business logic? Are templates querying the database? Are Models coupled to HTTP? Do queries filter by the right user? Do tests hit a real database where needed?

## 15. Key Takeaways

Rails and ASP.NET Core MVC use MVC terminology fairly directly. Django uses MTV: Django Views receive requests and return responses, thereby fulfilling a Controller-like role; Django Templates correspond to Views. This is the single most important terminology difference when comparing the three platforms.

Rails commonly uses Active Record for Models and conventions to wire routes/controllers/templates. Django uses URLconf, function/class-based views, Models, Form/ModelForm, and Templates. ASP.NET Core MVC uses routing, Controllers, Model Binding, ModelState, Razor Views, and commonly pairs with EF Core for persistence. Each framework has its own APIs, yet all require separating input contracts, business logic, storage, and presentation.

When switching platforms, retain the core principles: Controller-equivalents coordinate HTTP; Views only present; Models/domain protect rules; application services coordinate complex use cases; ORMs/repositories manage persistence; servers enforce permissions; and transactions and tests protect data consistency. Mapping responsibilities before mapping class names helps you read and design MVC applications on any platform.
