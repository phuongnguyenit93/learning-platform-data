# Avoiding Labeling MVC Based Only on Folder or Class Names

In the **MODEL_VIEW_CONTROLLER** module, determining whether an application actually uses Model–View–Controller (MVC) must rely on how components collaborate when handling interactions. A folder named `controllers`, a class ending in `Controller`, or a package named `model` is not enough to prove the architecture applies MVC. Names can suggest where to begin looking, yet evidence must come from actual responsibilities, control flow, how data is passed, and the relationship between interaction intake and presentation.

This lesson belongs to the **Related UI Patterns** chapter. Its focus is avoiding classifying architecture based on folder or class names. We will learn how to trace a feature flow, identify Model, View, and Controller roles by behavior, distinguish MVC from MVP, MVVM, Page Controller, and Front Controller, and separate UI patterns from layered architecture and Hexagonal Architecture. Examples use Java/Spring web applications to show that a system may carry the name Spring MVC while its internal structure still requires behavioral evaluation.

## 1. Names Are Not Architectural Proof

Class and package names are helpful signposts for reading source code. They are not sufficient proof of how the system is organized.

For example:

- A package named `controllers` might hold classes that merely map URLs to services while UI and state are organized differently.
- A `UserController` class might be a REST endpoint returning JSON, a thin HTTP adapter, or a class containing queries, business rules, and data formatting together.
- A `model` package might contain only JPA entities, request DTOs, or passive data classes.
- A `views` folder might contain templates, yet those templates might call services or access data directly.
- A project using a framework with MVC in its name can still organize business logic using layered architecture, Hexagonal Architecture, or a hybrid structure.

A system should be called MVC only when you can point to the corresponding responsibilities and how they collaborate in an interaction flow. Each role does not have to live in a single class or fixed folder name. One role can span multiple classes, and a framework can supply part of the mechanism out of the box.

### 1.1. Distinguishing Three Kinds of Information

When reading a project, separate:

| Type of Information | Examples | Value During Evaluation |
|---|---|---|
| Naming | `UserController`, `model/`, `views/` | Hints at where to look |
| Framework mechanisms | `@Controller` annotation, router, template engine | Shows what capabilities the framework supplies |
| Actual behavior | Receiving requests, coordinating use cases, accessing model, building responses | Evidence for identifying responsibilities and architectural patterns |

An annotation can confirm a class is registered as a controller by the framework, but does not tell you whether the class respects proper responsibilities. A class named `Controller` that runs queries, computes business rules, and builds HTML itself may have become a catch-all block with too many responsibilities.

## 2. Identifying MVC by Responsibilities and Relationships

MVC is commonly described by three roles:

- **Model:** manages or represents state and rules of the application domain that the UI works with.
- **View:** presents information to users and provides interaction points.
- **Controller:** receives actions, interprets input, and coordinates state changes or response selection.

Concrete implementation varies by framework and MVC variant. In server-side web MVC, the Controller typically receives HTTP requests, calls the application/service layer, prepares data, and selects a View or response. In other MVC variants, the Model may emit change notifications and the View subscribes to observe them. Therefore, do not force a single call diagram onto every system.

What to look for are identifiable responsibilities and their relationships:

1. There is a component receiving external actions or input.
2. There is a data/state and rules portion that actions modify or read from.
3. There is a part presenting data or results to the user.
4. The interaction flow has clear enough boundaries to distinguish action intake, data processing, and display.

~~~mermaid
flowchart LR
    User["User"] --> View["View"]
    View -->|"Actions / input"| Controller["Controller"]
    Controller -->|"Read or request change"| Model["Model"]
    Model -->|"Data / state"| Controller
    Controller -->|"Select data and response"| View
    View -->|"Display result"| User
~~~

This is a high-level diagram for identifying responsibilities, not a mandatory call contract. Some implementations let the View observe the Model directly; some server-side implementations have the Controller prepare the Model and then render the View.

### 2.1. Model Is Not Synonymous with Database or JPA Entities

The Model is not just a folder of persistence-annotated classes. It can include:

- Business state such as orders, accounts, and carts.
- Rules and behaviors governing that state.
- Services or components querying/updating data according to system design.
- Data types used to exchange information with presentation.

In multi-layered web apps, distinguish domain models, persistence entities, request DTOs, and ViewModels. A JPA entity may be part of the data model, yet seeing an `@Entity` annotation alone does not mean it represents the entire MVC Model.

Nor must the Model persist data directly itself. It can rely on repositories or services to load state from databases, caches, or external systems. The Model role is defined by the data semantics and rules it represents, not its physical storage location.

### 2.2. View Is Not Synonymous with Any HTML File

The View is the part responsible for presenting data and interaction outcomes. It can be produced by:

- Server-side templates such as Thymeleaf, JSP, or FreeMarker.
- Browser-side components.
- A renderer or presenter class.
- JSON representations for clients in a broader web architecture.

However, a static HTML file does not automatically prove an application uses MVC. You must determine who prepares its data, who decides what content is displayed, and how actions from the UI return into the processing flow.

In server-side MVC, templates typically receive a Model/ViewModel from the Controller. If a template queries the database directly or executes business rules itself, presentation boundaries have mixed with data processing.

### 2.3. Controller Is Not Just a Class with a `Controller` Suffix

The Controller is responsible for receiving and coordinating interactions. It can:

- Receive HTTP requests or events.
- Bind and validate input data at the protocol level.
- Invoke the appropriate use case or service.
- Select a View, redirect, or response.
- Translate errors into protocol-appropriate responses.

A Controller should not absorb full business logic, complex queries, ad-hoc transaction management, or formatting of every HTML fragment. If a class named `Controller` holds most business rules and persistence code, its name no longer reflects proper responsibility boundaries.

## 3. Tracing a Feature Instead of Reading Package Names

A reliable way to identify MVC is to pick a concrete feature and trace it from input interaction to final response.

For example, a book search feature:

1. The user enters a keyword and submits the form.
2. The request hits a route or handler.
3. The intake component binds the keyword and decides which use case to call.
4. The use case or Model/query service reads data.
5. Results are converted into UI-appropriate data.
6. The View renders the list, empty state, or errors.
7. The user picks a book or changes a filter, triggering the next interaction.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Controller as Intake Component
    participant Service as Use Case / Model Service
    participant Repository as Repository
    participant DB as Database
    participant View as View / Template

    User->>Browser: Submit search keyword
    Browser->>Controller: GET /books?keyword=java
    Controller->>Controller: Bind and validate input
    Controller->>Service: search(keyword)
    Service->>Repository: Find matching books
    Repository->>DB: Query
    DB-->>Repository: Results
    Repository-->>Service: Result list
    Service-->>Controller: Search result
    Controller->>View: Model/ViewModel
    View-->>Browser: HTML
    Browser-->>User: Display list
~~~

This diagram helps spot roles in a web MVC variant. If the actual flow differs, record what is truly happening rather than forcing source code into an idealized diagram.

### 3.1. Traces to Look For in Source Code

| Question | Traces You Might Find |
|---|---|
| Where does interaction start? | Route, handler, event listener, form action |
| Who receives input? | Controller, action handler, router callback |
| Who coordinates the action? | Controller calling service/use case or handling commands |
| Where do state and rules live? | Domain objects, model services, repository/query layers |
| Who prepares data for the UI? | Controller, presenter, view-model mapper |
| Who renders the result? | Template, component tree, renderer |
| How do data changes return to the UI? | Redirect, response, observable state, data binding, events |
| Where are errors turned into UI output? | Exception handler, form binding, error state, error boundary |

Not all traces live in a single file. Follow calls, return values, and dependencies across classes.

### 3.2. Trace One Success Flow and One Error Flow

Reading only the happy path can miss where validation and errors are handled. Trace at least:

- A valid request returning data.
- A request with invalid input.
- A request with missing resource or insufficient permissions.
- An empty state.
- An update operation modifying data and UI.

These flows expose whether the Controller only coordinates or holds too much logic, whether the View accesses data outside its contract, or whether the Model depends on the UI.

## 4. Example: Appropriate Class Name, Violated Behavior Boundaries

Consider a class named `BookController`:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final JdbcTemplate jdbc;

    @GetMapping
    public String list(
        @RequestParam String keyword,
        Model model
    ) {
        var books = jdbc.query(
            "select * from books where title like ?",
            (rs, row) -> new Book(
                rs.getLong("id"),
                rs.getString("title")
            ),
            "%" + keyword + "%"
        );

        var visibleBooks = books.stream()
            .filter(book -> book.isPublished())
            .sorted(Comparator.comparing(Book::title))
            .toList();

        model.addAttribute("books", visibleBooks);
        return "books/list";
    }
}
~~~

The class has the annotation and `Controller` name, yet it directly performs multiple jobs: persistence querying, status filtering, sorting, and View selection. The snippet also has technical issues: wildcard-concatenated queries must handle special characters per search contract; using entities directly can couple the Controller deeply to persistence.

From this short snippet alone, you cannot conclude the whole app is not MVC—Views and Models may still exist elsewhere. However, you can conclude this Controller carries responsibilities well beyond receiving and coordinating requests.

A cleaner organization:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final SearchBooksUseCase searchBooks;

    public BookController(SearchBooksUseCase searchBooks) {
        this.searchBooks = searchBooks;
    }

    @GetMapping
    public String list(
        @RequestParam(defaultValue = "") String keyword,
        Model model
    ) {
        var result = searchBooks.search(keyword);
        model.addAttribute("books", result.items());
        model.addAttribute("keyword", keyword);
        return "books/list";
    }
}
~~~

A use case or service handles the search:

~~~java
@Service
public class SearchBooksService implements SearchBooksUseCase {
    private final BookRepository books;

    public SearchBooksService(BookRepository books) {
        this.books = books;
    }

    public SearchBooksResult search(String keyword) {
        var normalized = keyword == null ? "" : keyword.trim();
        var items = books.findPublishedByTitle(normalized);
        return new SearchBooksResult(items);
    }
}

public record SearchBooksResult(List<Book> items) {}
~~~

The second example clarifies boundaries: the Controller turns the request into a use-case call, the service coordinates the query, and the View receives data to render. This is one implementation style; not every application must have these exact interfaces or classes.

## 5. What Do Annotations and Framework Names Tell Us?

Frameworks typically supply conventions and mechanisms to implement a pattern. Yet a framework name does not prove every part of an application adheres to that pattern.

### 5.1. Spring MVC and `@Controller`

Spring MVC provides `DispatcherServlet`, handler mapping, argument resolvers, Controllers, `Model`, and `ViewResolver`. A class annotated with `@Controller` tells the framework it is a request-handling component in Spring's MVC mechanism.

However:

- `@Controller` does not prove the Controller only coordinates.
- Spring MVC's `Model` is a data carrier for View rendering; it is not synonymous with a domain model.
- `@ResponseBody` or `@RestController` can return JSON instead of a View template name.
- A Spring MVC application can still organize services, repositories, domain layers, and adapters using other architectural styles.
- You must inspect how Controllers invoke business logic, where data is prepared, and how responses are built.

Spring MVC is a web framework supporting an MVC request-processing model. An application built on it can simultaneously apply layered architecture or Hexagonal Architecture.

### 5.2. Packages `controller/model/view` Are Not Enough

The following layout only reveals how the author named folders:

~~~text
src/main/java/
  controller/
  model/
  service/
  repository/
src/main/resources/
  templates/
~~~

To confirm responsibilities, inspect dependencies and call flows:

- Do Controllers call repositories directly?
- Do services hold business rules or merely forward calls?
- Is `model` made of persistence entities, domain objects, or ViewModels?
- Do templates call services themselves or embed query logic?
- Are there separate Controllers for HTML, REST, and messaging?

Folder names can guide navigation, not replace analysis.

## 6. Distinguishing MVC from MVP and MVVM

MVC, MVP, and MVVM all seek to separate UI from data and control logic. They can look similar in some projects because frameworks and real-world codebases are not uniform.

| Criterion | MVC | MVP | MVVM |
|---|---|---|---|
| Primary coordinator | Controller | Presenter | ViewModel |
| View role | Displays, emits interactions | Usually passive view calling Presenter | Binds data and commands to ViewModel |
| How UI updates | Varies by variant; Controller/Model/View collaborate | Presenter updates via View interface | Data binding or observer/reactive state |
| View depends on | May know Model or receive data from Controller | Usually depends on View interface | Usually binds to ViewModel |
| Testing | Test Controller/Model/View flow | Presenter easily tested via mock View | ViewModel easily tested without UI framework |
| Identifying signs | Controller receives/coordinates and View displays Model | Presenter holds presentation logic and calls View interface | ViewModel exposes state/commands for binding |

No single diagram represents what every framework calls MVC, MVP, or MVVM. Use these traits as comparative clues, then confirm through actual behavior.

### 6.1. MVP: Presenter Drives View via an Interface

In MVP, the View is usually an interface or passive component. The Presenter receives interactions from the View, calls the Model/service, and actively tells the View to update.

~~~mermaid
flowchart LR
    User["User"] --> View["View"]
    View -->|"Event / callback"| Presenter["Presenter"]
    Presenter --> Model["Model / Service"]
    Model --> Presenter
    Presenter -->|"Call View methods"| View
~~~

Common signs:

- The Presenter holds presentation logic.
- The Presenter depends on a View interface.
- The View forwards events to the Presenter.
- The Presenter calls methods like `showBooks`, `showError`, or `setLoading`.

If a class named `BookController` actually acts like a Presenter—receiving events from a View and calling a View interface to update it—evaluate behavior before calling it an MVC Controller.

### 6.2. MVVM: View Binds to ViewModel

In MVVM, the ViewModel exposes state and commands; the View binds to them. When the ViewModel updates state, the UI updates via data binding or a reactive mechanism.

~~~mermaid
flowchart LR
    User["User"] --> View["View"]
    View <-->|"Data binding / commands"| VM["ViewModel"]
    VM --> Model["Model / Services"]
    Model --> VM
~~~

Common signs:

- The ViewModel has no direct dependency on concrete widgets or templates.
- The View binds to properties/state and commands.
- State changes are observed by the framework to update the UI.
- Presentation logic lives in the ViewModel rather than a Controller.

A class named `UserModel` may actually be a ViewModel if it holds display state, commands, and presentation logic. The name `Model` is insufficient to classify it as a domain model or MVC Model.

### 6.3. Hybrid Architectures Exist

An application can use MVC on the server and MVVM on the client:

- Spring MVC receives requests and renders initial pages.
- Browser-side JavaScript uses ViewModels or stores to manage interactive state.
- REST endpoints return JSON for subsequent updates.

Do not force the whole system under one label if different UI layers use different organizations. Describe it accurately: server-side web flows use MVC; a client-side widget uses a reactive/MVVM-like model.

## 7. Page Controller and Front Controller Are Not Synonymous with MVC

These two terms often appear alongside MVC web systems, yet they describe different responsibilities.

### 7.1. Page Controller

Page Controller is an organization where one controller or handler processes requests for a specific page or group of pages. It can serve as a variant or implementation of the Controller role in MVC.

Signs:

- Handler is tied to a specific page or endpoint.
- It coordinates fetching data and choosing a template.
- Each page may have its own controller.

Page Controller does not dictate how the Model and View are organized. A system using Page Controllers can still be MVC if the corresponding roles exist.

### 7.2. Front Controller

Front Controller is a single shared entry point receiving requests and dispatching them to appropriate handlers. It typically handles routing, middleware, authentication, logging, or shared pipeline steps.

~~~mermaid
flowchart TD
    Request["HTTP Request"] --> Front["Front Controller / Dispatcher"]
    Front --> Route{"Select handler"}
    Route --> A["Books Controller"]
    Route --> B["Orders Controller"]
    Route --> C["Account Controller"]
    A --> Response["View / Response"]
    B --> Response
    C --> Response
~~~

Front Controller can coexist with MVC. For example, Spring's `DispatcherServlet` receives requests and routes them to handlers/controllers. It does not replace all of Model, View, and Controller; it is a framework-level intake dispatcher.

### 7.3. Why Is the Name `Controller` Easily Confused?

In systems with Front Controllers, Page Controllers, REST Controllers, and Presenters, many classes may contain the word `Controller`. They do not necessarily share the same role.

Ask:

- Is this class a shared entry point or a handler for a specific feature?
- Which protocol does it accept?
- Which components does it call to execute business logic?
- Does it render a View or return a representation?
- Does it hold presentation state and logic?

The answers reveal its actual role.

## 8. MVC Is Not Synonymous with Layered Architecture

Layered Architecture organizes an application by responsibility or technical layers, such as presentation, application, domain, and infrastructure. MVC focuses on receiving interactions, managing Model state, and presenting Views.

Both models can be combined:

~~~mermaid
flowchart TB
    subgraph Presentation["Presentation Layer"]
      C["MVC Controller"]
      V["View / Template"]
    end
    subgraph Application["Application Layer"]
      S["Use Case / Service"]
    end
    subgraph Domain["Domain Layer"]
      M["Domain Model"]
    end
    subgraph Infrastructure["Infrastructure Layer"]
      R["Repository Adapter"]
      DB["Database"]
    end
    C --> S
    S --> M
    S --> R
    R --> DB
    C --> V
~~~

In this diagram, MVC appears primarily in the presentation layer; the other layers organize application logic and infrastructure. Never say layered architecture is a type of MVC or that MVC replaces layered architecture.

A project may have `controllers`, `services`, `repositories`, and `entities` packages. That indicates technical layering; to verify MVC, you must still trace relationships among Controller, Model, and View.

## 9. MVC and Hexagonal Architecture Lie on Different Axes

Hexagonal Architecture focuses on the application core, ports, adapters, and dependency direction. MVC focuses on interaction and presentation organization. A web Controller can simultaneously be an inbound adapter in Hexagonal Architecture and the Controller in an MVC flow.

| Question | MVC | Hexagonal Architecture |
|---|---|---|
| Who receives user actions? | Controller | Inbound adapter calling inbound port |
| Who presents results? | View | Presentation/HTTP adapter |
| Where is business logic? | In the Model or related business components depending on variant | In the application/domain core |
| How is the database accessed? | Possibly via repositories/services | Via outbound ports and adapters |
| Dependency focus | Separating intake, data, and presentation | Adapters depend on core abstractions |

You cannot conclude an application uses Hexagonal Architecture merely because repository interfaces exist. Nor can you conclude it uses MVC merely because Controller classes exist. Both must be verified by inspecting actual boundaries and dependency directions.

## 10. Process for Evaluating a Codebase

When tasked with determining whether an application uses MVC, apply a repeatable process.

### Step 1: Pick a Use Case with Clear Interaction

Choose a feature with observable input and output, such as:

- Searching books.
- Updating a profile.
- Creating an order.
- Logging in.
- Viewing transaction details.

Do not start by counting packages named `model` or `controller`.

### Step 2: Find the Entry Point

Identify the initial request, route, event, or callback. Record which class the framework dispatches to and where input is bound.

### Step 3: Trace Incoming Data

Identify the request DTO, form object, command, or query created. Check who validates input at the protocol level and who enforces business rules.

### Step 4: Trace State Processing

Locate the services, domain objects, repositories, or state stores called. Note which components hold rules, which only read/write data, and which are persistence details.

### Step 5: Trace Outgoing Data

Identify what result the Controller receives, whether a ViewModel is built, and which template or component renders. Check whether the View directly accesses services or repositories.

### Step 6: Trace Follow-Up Interactions

When the user clicks a button, changes a filter, or submits a form, which components handle the new request/event? Is state kept on the server, in the URL, in session, or on the client? Do updates respect the same boundaries?

### Step 7: Compare Behavior Against Neighboring Patterns

If the View calls a Presenter and the Presenter drives the View via an interface, consider MVP. If the View binds to a ViewModel's state/commands, consider MVVM. If a central handler simply dispatches to page controllers, that indicates Front Controller combined with specific handlers.

### Step 8: Record Conclusions and Evidence

Do not merely write "uses MVC." Describe:

- Which scope uses MVC.
- Which components fulfill the Controller, Model, and View roles.
- Which interaction flows were traced.
- Whether other patterns are mixed in.
- Which evidence is still insufficient to conclude.

## 11. Evidence Matrix for Classification

Use the following table when reviewing a module:

| Criterion | Strong Evidence | Weak or Insufficient Evidence |
|---|---|---|
| Controller | Receives input, coordinates use cases, selects View/response | Only has a class name ending in `Controller` |
| Model | Represents state/rules used by the interaction flow | Only has a `model` package or JPA entities |
| View | Renders provided data and raises interactions | Only has a `templates` folder or HTML files |
| Relationships | Actions can be traced from View through Controller to Model processing and back to results | Classes exist without clear interaction links |
| Separation | Intake, data processing, and presentation have identifiable boundaries | One class does everything; templates fetch data directly |
| Variant | Flow matches a specific MVC variant and is clearly described | Relies only on framework name or marketing docs |

Not every project has an ideal structure. An application may follow MVC while exhibiting boundary violations. In that case, a more accurate description is "organized along MVC lines, though the Controller currently contains queries and business logic," rather than dismissing the pattern outright.

### 11.1. Confidence Levels of Conclusions

Conclusions can be recorded at three confidence levels:

- **Sufficient evidence:** traced input, coordination, Model/state, and View/response flows across representative features.
- **Partial evidence:** observed some roles, but have not yet verified how they collaborate or only inspected part of the system.
- **Insufficient evidence:** saw only package names, annotations, or conventions without tracing execution flows.

Writing this way lets other reviewers see what has been verified versus what remains a hypothesis.

## 12. Common Misclassification Pitfalls

| Hasty Claim | Why It Is Insufficient | How to Verify |
|---|---|---|
| Has a `controller` package, so it is MVC | The package may just be HTTP adapters | Trace Controller to Model and View |
| Has JPA entities, so entities are the MVC Model | Entities describe persistence mappings | Identify the state/rules the UI actually uses |
| Has a `views` folder, so it is MVC | Templates may not participate in a controller–model flow | Identify who prepares data and selects templates |
| Uses Spring MVC, so all modules follow MVC | The framework may be used purely for HTTP/REST | Evaluate per flow and per module |
| REST Controller returning JSON proves a classic View | JSON serialization differs from traditional template Views | Describe the response adapter and representation accurately |
| Has a Presenter role but named `Controller` | Its actual role may be MVP | Check dependencies on a View interface and update calls |
| Has a `ViewModel`, so it is MVVM | A ViewModel may just be a template DTO | Check data binding, commands, and observers |
| Has `DispatcherServlet`, so it is the sole MVC Controller | It is a framework-level Front Controller/dispatcher | Trace downstream handlers and responsibilities |
| Service calls repository, so it is the Model | The service may just be an application/use-case layer | Distinguish domain behavior, application orchestration, and persistence |
| Project name contains MVC, so architecture is MVC | Project names do not reflect every flow | Inspect code and runtime behavior |

## 13. Improving Naming After Identifying Roles

Good names help readers understand responsibilities, but only when names match behavior. After analyzing the codebase, you can rename classes to reduce confusion:

- Use `BookPageController` for book page handlers when distinguishing from REST controllers.
- Use `BookRestController` or `BookApiController` for API adapters.
- Use `SearchBooksUseCase` or `BookQueryService` for application operations.
- Use `BookJpaEntity` for persistence entities.
- Use `BookListViewModel` for data prepared for templates.
- Use `BookPresenter` for classes truly fulfilling the Presenter role in MVP.
- Use `BookViewModel` for state/command classes bound by Views in MVVM.

You do not need long suffixes on every class. Names should reflect the primary responsibility and avoid misleading readers into inferring the wrong pattern. If one class holds multiple responsibilities, split the class rather than merely renaming it.

### 13.1. Packages Should Reflect Meaningful Boundaries

A feature-oriented layout might look like:

~~~text
books/
  web/
    BookPageController.java
    BookRestController.java
    BookListViewModel.java
  application/
    SearchBooksUseCase.java
    SearchBooksService.java
  domain/
    Book.java
    BookPublicationPolicy.java
  persistence/
    BookJpaEntity.java
    BookJpaRepository.java
~~~

This structure is just one suggestion. A project might place templates in `resources/templates/books` and adapters in another package. No folder name proves MVC on its own; packages merely express the boundaries the team has defined.

## 14. Testing to Confirm Responsibilities

Tests also serve as evidence of boundaries, though test names alone are not enough. Look at what a test isolates and which contract it verifies.

| Test Type | Evidence It Can Provide |
|---|---|
| Controller test | Requests bind properly, use cases are called, and the expected View/response is selected |
| Model/domain test | Rules and state transitions work independently |
| View/template test | Data renders accurately, escaping works, and UI structure fits |
| Presenter test | Input events trigger the right calls on the View interface |
| ViewModel test | State and commands operate independently of the UI framework |
| Integration test | Adapters wire up properly and request flows work end to end |
| End-to-end test | Users complete tasks through the real interface |

Example Controller test in Spring:

~~~java
@WebMvcTest(BookController.class)
class BookControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    SearchBooksUseCase searchBooks;

    @Test
    void rendersBookList() throws Exception {
        given(searchBooks.search("java"))
            .willReturn(new SearchBooksResult(List.of()));

        mockMvc.perform(get("/books").param("keyword", "java"))
            .andExpect(status().isOk())
            .andExpect(view().name("books/list"))
            .andExpect(model().attributeExists("books"));
    }
}
~~~

This is an abbreviated example; result types and mock setup must match the concrete application. The test demonstrates that the Controller acts as a web adapter: it accepts requests, calls a use case, and selects a View. It does not by itself prove the entire application adheres to MVC.

### 14.1. Tests Can Expose Broken Boundaries

If a Controller test requires booting a real database just to check a View name, the Controller may depend too deeply on infrastructure. If a template test has to invoke a repository, the View may be fetching data directly. If a domain test must construct an `HttpServletRequest`, the domain may depend on the web protocol.

These are signals to inspect dependencies, not absolute rules. Some integration tests need real infrastructure to verify wiring; what matters is that unit tests for each responsibility can still focus on its own contract.

## 15. Hard-to-Classify Edge Cases

### 15.1. One Class Both Receives Requests and Contains Business Logic

Small apps may place validation and some logic inside Controllers. That does not automatically erase every MVC trait, yet it shows blurred boundaries. Record the actual responsibility split rather than forcing a "pure MVC" label.

### 15.2. View Updates Model Directly

Some MVC variants allow Views or UI elements to interact directly with the Model, particularly in desktop apps or observer-based frameworks. That does not automatically turn the app into MVP or MVVM. Check who coordinates actions and how Views receive updates.

### 15.3. No Separate Template View

A REST API may return JSON and let the client render the UI. On the server, the Controller still acts as an HTTP adapter calling the Model/use case, without a traditional template View. Describe it as a web/API architecture reflecting how it is actually structured, rather than declaring the whole flow classic MVC simply because it uses Spring MVC.

### 15.4. Client-Side SPA

An SPA may contain routers, components, stores, services, and views. A router is not automatically a Controller; a store is not automatically a Model; a component is not automatically an MVC View. Examine state flow, event handling, data binding, and where presentation logic lives. Many SPAs in practice are closer to MVVM or unidirectional data flow than classic MVC.

### 15.5. Framework Scaffolding or Conventions

Generators can scaffold Controllers, Models, and Views with standard names. That is a starting point, not a guarantee that extended code preserves boundaries. As a project evolves, inspect whether new custom hooks, callbacks, services, and templates introduce overlapping responsibilities.

## 16. Evaluation Checklist Before Labeling MVC

- [ ] Selected one or more representative use cases rather than looking only at folder structure.
- [ ] Located entry points and identified who receives input.
- [ ] Traced the component coordinating actions.
- [ ] Identified the state, data, and rules used by the interaction flow.
- [ ] Located the View or response-presentation mechanism.
- [ ] Identified how data passes from processing to presentation.
- [ ] Checked error flows, empty states, and update operations.
- [ ] Distinguished Controller from Front Controller, Page Controller, and Presenter.
- [ ] Distinguished Model from JPA entities, DTOs, and ViewModels.
- [ ] Checked whether the View directly accesses services/repositories.
- [ ] Determined whether the system uses pure MVC, an MVC variant, or a combination with other patterns.
- [ ] Supported the conclusion with evidence and stated scope/confidence level.

Do not turn this checklist into a rigid rule demanding every app have exactly three classes with three fixed names. The goal is to identify responsibilities and relationships, then assess whether the separation matches the application's complexity.

## 17. Writing Verifiable Architectural Conclusions

A good conclusion cites evidence rather than merely applying a label.

Example of an insufficient conclusion:

> The project uses MVC because it has `controller`, `model`, and `view` packages.

Example of a verifiable conclusion:

> The book search flow uses Spring MVC in the web layer. `BookController` accepts query parameters, calls `SearchBooksUseCase`, and puts the result into `Model` for the `books/list` template to render HTML. Search rules live in the application service and data is queried via a repository. Thus, the book page flow follows an MVC organization in the presentation layer, while internal business logic is layered separately.

If mixed:

> The order management page uses server-side Controller and View following MVC. Several client-side updates use component state and data binding closer to MVVM. Both organizations coexist within distinct scopes.

If evidence is lacking:

> The codebase has `controller` and `model` packages, yet relationships between those classes and Views have not been traced in execution flows. There is not enough evidence yet to conclude the whole module applies MVC.

Writing this way enables other team members to review, verify, and update conclusions as the system evolves.

## 18. Common Mistakes When Evaluating Architecture

| Evaluation Mistake | Harm | Remedy |
|---|---|---|
| Relying on `Controller` suffix | Mislabels Presenters or other handlers | Inspect inputs, dependencies, and outputs |
| Equating Model with database entities | Ignores domain behavior and other state | Identify data semantics and rules |
| Equating View with HTML files | Overlooks renderers/components and data flow | Trace where data is presented |
| Relying on framework name | Overgeneralizes across the entire system | Evaluate per module/use case |
| Treating Front Controller as all of MVC | Confuses dispatcher with feature controllers | Trace downstream handlers after dispatch |
| Calling every ViewModel MVVM | Confuses presentation DTOs with state/command binding | Check data binding and commands |
| Treating every service as Model | Mixes application orchestration with domain model | Distinguish use cases, domain, and persistence |
| Ignoring error flows | Misses validation/error boundaries | Trace both error and success requests |
| Forcing one MVC variant onto all frameworks | Misjudges valid implementations | State the specific variant and scope |
| Renaming without splitting responsibilities | Cleaner names, yet tangled structure remains | Refactor dependencies and behaviors |

## 19. Summary of How to Identify

To determine whether part of an application is organized as MVC, start from a concrete interaction. Locate the component receiving input, trace where actions are coordinated, identify the state and rules involved, and find where results are presented. Then compare those relationships with MVC and neighboring patterns such as MVP, MVVM, Page Controller, and Front Controller.

Package names, class names, and annotations are merely clues. They may be accurate, misleading, or simply reflect framework conventions. Architectural conclusions must rest on execution flows, responsibilities, and dependency directions. By stating both scope and supporting evidence, teams avoid mislabeling and gain a solid basis for improving design.
