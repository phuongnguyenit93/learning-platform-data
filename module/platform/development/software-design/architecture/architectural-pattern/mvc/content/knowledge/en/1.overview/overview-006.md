# Distinguishing UI Architectural Patterns from System-Wide Architecture

## Goal

MVC (Model–View–Controller) organizes how an application receives interactions, processes related data, and produces responses for users. It helps separate state and business logic, presentation, and input coordination into understandable and testable responsibilities.

However, MVC addresses only a specific architectural scope. System-wide architecture must also define the major components of a product, boundaries between them, how they communicate, how data is stored, how the system is deployed, and how the system satisfies requirements such as security, scalability, and reliability.

Understanding these two scopes helps choose the right tool for the right decision: using MVC to organize the interaction flow of a web application while placing that application inside an overall architecture suited to the product.

## 1. Two Concepts at Two Different Scopes

### UI Architectural Pattern

A UI architectural pattern describes how to organize software that directly serves interactions with users or with a programming interface. It answers questions such as:

- Which component receives requests from the browser?
- Which data is passed into processing and which data is used for display?
- Where are business rules invoked?
- Who decides response content and how errors are presented?
- How can request handling and display be tested separately?

MVC is an architectural pattern commonly used at this scope. It divides responsibilities into Model, View, and Controller. Each component has its own role, yet they collaborate to complete an interaction.

In web applications, MVC is typically implemented along a request–response flow: the Controller receives an HTTP request, invokes appropriate processing, prepares data, and returns a View or a response representation such as JSON. This implementation can differ from some classic MVC descriptions where the View observes Model changes and updates when state changes.

### System-Wide Architecture

System-wide architecture describes the structure and technical decisions governing the entire product. It answers broader questions:

- Which applications, services, processes, or modules make up the system?
- Where do responsibility boundaries and data ownership lie?
- Do components communicate over HTTP, RPC, queues, or events?
- Is the system deployed as one application, multiple services, or multiple processes?
- How must load, latency, availability, resilience, and security requirements be met?
- How do components depend on each other and how are changes released?

For example, a product might be built using a layered monolith, modular monolith, or microservices architecture. Each choice determines how the system is partitioned and deployed. Inside a module or a service, the development team can still use MVC to organize request reception and response handling.

### Quick Comparison

| Aspect | UI Architectural Pattern such as MVC | System-Wide Architecture |
|---|---|---|
| Scope | An interaction flow, a UI application, or a request-handling layer | The entire product and its operational components |
| Key Question | Who receives input, coordinates processing, and presents results? | What parts make up the system and how do they collaborate? |
| Organizational Units | Model, View, Controller, and supporting components | Applications, services, modules, data stores, integration gateways, queues, and infrastructure |
| Typical Decisions | Controller structure, form contracts, view models, error responses | Service boundaries, protocols, data ownership, deployment, and scaling |
| Directly Targeted Qualities | Maintainability, testability, and changeability of interaction flows | Overall performance, reliability, security, scalability, and operations |
| Example | Spring MVC handling a course registration request | A learning platform comprising a web app, payment service, notification service, and databases |

The two scopes are related but do not replace each other. An MVC decision does not itself decide whether the system must use microservices, which database to use, or where to deploy.

## 2. How Does MVC Organize an Interaction?

The three components of MVC can be understood through their responsibilities and boundaries.

### Model — State and Data-Related Rules

The Model represents data the application works with and business rules tied to that data. In a course registration application, concepts such as Course, Student, Registration, and Class Capacity belong to the business domain.

The Model should not be understood simply as a class mapped directly to a database table. Depending on the framework and application organization, the word "model" can be used for several kinds of objects:

- Domain model representing business concepts and rules.
- Persistence entity representing stored data.
- Request DTO or form object receiving user-submitted data.
- View model containing just the data a screen needs to present.

These objects may relate to one another, but they do not have to be the same class. Using a single object for every purpose easily leaks storage structure to the UI and makes HTTP contracts depend on internal details.

### View — Presenting Results

The View is responsible for representing data to the user or caller. For server-rendered web applications, the View may be an HTML template. For APIs, the response representation may be JSON. For single-page application UIs, the View portion usually resides in the frontend and may call APIs from a separate backend.

The View should focus on presentation. It should not query the database itself or enforce rules such as checking whether a class still has open seats. When needing to show error messages, the View receives prepared error information and renders it in context.

### Controller — Receiving and Coordinating

The Controller receives interactions, turns input into structured data, invokes the appropriate use case or service, and chooses the response to return. In web MVC, a controller is typically bound to routes or HTTP endpoints.

The Controller can perform boundary input validation, but should not become the place holding all business logic. Rules such as student limits, enrollment prerequisites, or fee calculations should be handled in the business/domain layer or an application service so they can be reused across multiple interface types.

### Typical Request–Response Flow

A course registration request may pass through the following steps:

    Browser
        |
        | POST /registrations
        v
    Router / Dispatcher
        |
        v
    RegistrationController
        |
        | validate input structure, call use case
        v
    RegistrationService
        |
        | apply business rules
        v
    Domain Model / Repository
        |
        | processing result
        v
    RegistrationController
        |
        | prepare View Model or response DTO
        v
    View / JSON Serializer
        |
        v
    HTTP Response

This flow shows MVC coordinating a single interaction. It does not describe how the database is deployed, how the payment service communicates, or how the system is partitioned when load increases.

## 3. Placing MVC Inside a Larger Architecture

Consider a learning platform with capabilities to browse courses, register, pay, and send notifications. There are several ways to organize the whole system:

- With a layered monolith, features can live together in one application, separated into presentation, business, and data access layers.
- With a modular monolith, features are divided into modules with clear boundaries while still deployed as a single unit.
- With microservices, registration, payment, and notification can be independently deployed services, each owning its data and communicating via APIs or events.

In all three options, the web portion receiving requests can still use MVC. For instance, `RegistrationController` receives a registration request and calls `RegistrationService`. That Service may be a class in the same application or a component communicating with a remote registration service. That choice belongs to system-wide architecture.

    User
        |
        v
    Web Application
      [MVC: Controller / View / Model]
        |
        v
    Application Service
        |
        +------> Course Module ------> Course Database
        |
        +------> Registration Service -> Registration Database
        |
        +------> Payment Service ------> Payment Provider
        |
        +------> Notification Service -> Message Queue

The diagram illustrates only one possible organization. In a monolith, modules and data stores may live in the same process or database. In a distributed system, they may be deployed and operated independently. MVC imposes neither option.

MVC must also be distinguished from frontend/backend architecture. A single-page frontend may use its own UI organization pattern in the browser while the backend provides a REST API. The backend may use MVC to organize controllers and response parts, or use another organization. The name MVC in a framework does not mean the entire frontend, backend, and infrastructure follow the exact same MVC structure.

## 4. Example: Processing a Course Registration Form

Suppose a learner submits a registration form containing a course ID and a student ID.

**At the MVC scope**, the development team needs to decide:

1. Which Controller receives the POST request and binds form data?
2. What fields, data types, and constraints does the input contract have?
3. Which business component confirms the course has space and the student is eligible?
4. On success, does the application redirect or return JSON?
5. On failure, how are field errors and business errors displayed?

A simplified Spring MVC controller might look like this:

    @Controller
    @RequestMapping("/registrations")
    class RegistrationController {
        private final RegistrationService service;

        RegistrationController(RegistrationService service) {
            this.service = service;
        }

        @PostMapping
        String register(
                @Valid @ModelAttribute RegistrationForm form,
                BindingResult errors,
                Model viewModel) {

            if (errors.hasErrors()) {
                return "registrations/new";
            }

            service.register(form.studentId(), form.courseId());
            return "redirect:/registrations/success";
        }
    }

This is an abbreviated example illustrating responsibility boundaries. `RegistrationForm` is the contract receiving data from the form. The Controller receives and checks input errors, then calls `RegistrationService`. The Service and domain model are responsible for applying registration rules. The View displays the form or result.

**At the system-wide architecture scope**, different questions emerge:

- Does `RegistrationService` run inside the same web application or as an independent service?
- Is seat availability managed in the course service or the registration service?
- Is payment called synchronously or emitted as an event for later processing?
- If payment succeeds but the response is lost, how does the system avoid recording duplicate registrations?
- How is registration data backed up, monitored, and deployed?

The Controller should not resolve these distributed decisions itself. It calls a use case through a clear contract; the overall architecture decides which component provides the contract and how the call is executed.

## 5. Data Contracts, Errors, Security, and Testing at the Right Layer

Distinguishing architectural scopes helps put each responsibility in the right place.

| Concern | Inside the MVC Flow | At the System-Wide Scope |
|---|---|---|
| Data contracts | Form/request DTOs, view models, response DTOs, and validation rules | API contracts between services, event schemas, and version compatibility policies |
| Error handling | Input errors, business errors to report to users, HTTP error mapping | Retries, timeouts, circuit breakers, cross-service failure handling, and error observability |
| Security | Input validation, action permission checks, CSRF, output escaping | Service identities, secret management, network segmentation, access policies, and auditing |
| Testing | Unit tests for controller/service, validation and view rendering tests | Contract tests between services, integration tests, load tests, and resilience tests |

The layers need to work together. For example, the controller can verify the user is logged in and allowed to invoke the action; the application service still needs to ensure business rules are enforced even if the action is called from another interface. The View must escape data when displaying to avoid code injection. At the system level, credentials between services and secret management must be designed coherently.

A common layering approach is:

- Controller handles protocol and UI input.
- Application service coordinates the use case.
- Domain model enforces core business rules.
- Repository or adapter handles access to storage systems or external services.
- View or serializer builds the response representation.

Specific structure can vary by framework. What matters is clear contracts and responsibilities, not class count or package names.

## 6. Common Misconceptions

**"Using MVC means the system already has a complete architecture."**  
Incorrect. MVC helps organize part of the interaction flow. The system still needs decisions on layering, modules, data, integration, deployment, and operations.

**"The Model is the database."**  
Inaccurate. The Model is a concept of application state and rules. Persistence entities are only one representation of data; request DTOs and view models serve different purposes.

**"The Controller should contain all business logic because it receives the request."**  
This approach bloats controllers, making them hard to reuse and hard to test. Controllers should coordinate; business rules belong in appropriate domain or application services.

**"Having three MVC components means having exactly three packages or three classes."**  
MVC is a way of dividing responsibilities, not a rigid rule about directory structure. A system can have many controllers, many views, many models, and supporting classes.

**"MVC decides whether the application is a monolith or microservices."**  
No. That is a system-wide architectural decision. Either a monolith or a service inside a microservices system can organize its interface portion using MVC.

## 7. How to Determine Which Scope a Decision Belongs To

When reviewing a change, identify the question that the change needs to answer:

- If the question is "what data does the form accept?", "which controller handles this route?", "how does the screen show errors?", or "what data does the view need?", that is usually a decision within the MVC scope.
- If the question is "which service owns registration data?", "does payment communicate via API or events?", "how is a service deployed independently?", or "how does the system tolerate faults when a service goes down?", that is a decision at the system-wide architecture scope.
- If a decision touches both scopes, clearly describe the contract between them. For example, MVC may return a "processing" status to the user while the system architecture decides registration processing runs asynchronously via a queue.

This distinction helps avoid putting infrastructure details into controllers or letting the UI decide rules belonging to business logic and the system.

## Conclusion

MVC is an architectural pattern that organizes responsibilities in an interaction flow: the Controller receives and coordinates, the Model represents state along with related rules, and the View presents results. System-wide architecture defines the broader structure of the product, component boundaries, communication, data, deployment, and operational qualities.

MVC can be part of a layered monolith, modular monolith, or microservices architecture. When designing web applications, use MVC to clarify the path of requests and responses while making decisions about services, data, and operations at the proper system-wide architecture scope.
