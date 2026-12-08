# Role of the Application Service in a Use Case

## Objectives

In the MVC architecture, the Controller receives requests and the View presents results. The Model holds state and business rules. When an operation needs to coordinate multiple steps such as loading data, checking permissions, invoking domain behavior, persisting changes, and producing a return result, the application needs a clear place for orchestration. That place is commonly called an Application Service.

An Application Service represents a use case that the system provides to users or other systems. It connects the communication boundary with the Model/domain and infrastructure ports such as repositories, without replacing the business rules of the domain. A good Application Service makes the workflow, transaction boundaries, and operation outcome explicit.

This lesson explains the role of the Application Service in MVC, how to organize a use case, how to coordinate the domain and persistence, how to handle transactions, access control, errors, and side effects, along with testing strategies. Examples use Java and Spring for illustration.

After completing this lesson, learners can:

- Explain what a use case is and the role of an Application Service.
- Distinguish an Application Service from a Controller, Domain Service, and Repository.
- Design commands, queries, and results for a use case.
- Coordinate loading data, checking permissions, invoking the domain, and saving changes.
- Define transaction boundaries and how to handle side effects.
- Map application errors to MVC or API responses.
- Test a use case independently of the web layer and database.

## 1. A Use Case Is the Unit of Behavior Provided by the Application

An application is not merely a collection of screens or data tables. It provides meaningful actions for users: placing an order, registering for a course, approving a request, making a payment, updating a profile, or cancelling a reservation.

Each such action is a use case. A use case describes a goal that an actor wants to achieve and how the application coordinates steps to accomplish that goal.

For example, the "Register for Course" use case might include:

1. Receiving the registration request and the learner's identity.
2. Loading the course and the learner's profile.
3. Checking whether the learner has permission to register in the current context.
4. Asking the domain to validate registration conditions.
5. Creating the registration and updating related state.
6. Persisting the changes within a single transaction.
7. Returning the registration result to the Controller.
8. Emitting necessary information for follow-up tasks after the data has been successfully committed.

The Controller should not implement all of these steps on its own. If an endpoint contains logic to load multiple repositories, inspect state, mutate entities, and save data, it is taking on the responsibility of a use case.

An Application Service provides a clearly named entry point such as `RegisterForCourse`. The Controller invokes that method to fulfill the user's goal.

## 2. Where Does the Application Service Sit in the MVC Architecture?

MVC separates the responsibilities of handling interaction, managing the Model, and presenting the View. In a real-world application, an application layer typically sits between the Controller and the domain to coordinate use cases.

    Browser / API Client
            |
            | HTTP request
            v
        Controller
            |
            | command / query
            v
      Application Service
            |
            | orchestrates use case
            +--------------------+
            |                    |
            v                    v
       Domain Model         Repository Port
            |                    |
            | behavior           | save / load
            v                    v
       Domain Result       Persistence Adapter
            |                    |
            +---------+----------+
                      |
                      v
              Application Result
                      |
                      v
                  Controller
                      |
              View Model / DTO
                      |
                      v
                HTML / JSON

Each component has distinct responsibilities:

| Component | Primary Responsibility |
|---|---|
| Controller | Receive HTTP requests, bind input, coordinate security at the boundary, and build responses |
| Application Service | Orchestrate a use case, determine call sequence, transaction boundaries, and outcomes |
| Domain Model | Protect invariants and execute business behavior |
| Domain Service | Execute business rules that do not naturally belong to a specific entity or value object |
| Repository | Provide a contract to load and save aggregates or data |
| Persistence Adapter | Implement the repository using an ORM, SQL, or a specific storage system |
| View / API Serializer | Transform presentation data into HTML, JSON, or another representation |

The Application Service belongs to the application layer. It knows what the use case needs to coordinate, but should not depend on HTTP protocol details, a template engine, or specific SQL statements.

### The Controller Invokes the Use Case Instead of Orchestrating the Whole Flow

A Controller can be as concise as the following:

    @PostMapping("/courses/{courseId}/registrations")
    public String register(
            @PathVariable UUID courseId,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirectAttributes) {

        RegisterForCourseResult result =
                registerForCourse.execute(
                        new RegisterForCourseCommand(
                                principal.userId(),
                                courseId));

        redirectAttributes.addFlashAttribute(
                "message", "Registration successful");

        return "redirect:/registrations/" + result.registrationId();
    }

The Controller extracts the ID from the route and the identity from the security context. It turns them into a command, invokes the use case, and chooses the redirect. It does not check seat availability itself, mutate course state, or write to repositories.

For a JSON API, another Controller can invoke the same use case and map the result into a response DTO. Thus, a single application behavior can serve multiple interfaces without duplicating rules.

## 3. Responsibilities of an Application Service

An Application Service is not a dumping ground for all logic. It has a fairly specific set of responsibilities.

### Orchestrating Use Case Steps

It determines the required sequence: loading data, checking application-level conditions, invoking domain behavior, persisting changes, and returning a result.

For example, to place an order, an Application Service might load the customer, load the requested products, invoke the domain to create the order, save the order, and record an event to publish after the transaction. Calculating the final price or enforcing order invariants still belongs to the domain or a dedicated component.

### Defining Transaction Boundaries

A use case often requires multiple persistence operations to be committed together. The Application Service is the natural place to define the transaction boundary, because it knows the complete set of operations that belong to the same business goal.

For instance, creating a registration may require saving a `Registration` and updating the reserved seat count. If both changes must succeed or fail together, they must be in the same transaction or an explicitly designed consistency mechanism.

### Coordinating Infrastructure Ports

An Application Service may call repositories, payment gateways, notification ports, or data read ports. It should depend on interfaces/contracts defined by the application so that concrete implementations can change.

### Determining Actor Context and Use Case Permissions

A use case often needs to know who is performing the action. The Controller should obtain the identity from the authenticated principal and pass an actor ID or an appropriate context. The Application Service can coordinate permission checks on resources or call a policy service.

Do not take identity or roles from a client-supplied request field and trust that value.

### Returning Structured Results

A use case should return a result sufficient for the delivery layer to decide on the response. The result may contain the new resource ID, status, or data needed for the next step. Do not return an HTTP `ResponseEntity` directly from an Application Service because that couples the application layer to Spring MVC.

## 4. What an Application Service Should Not Own

Clear boundaries make use cases easier to change and test.

| Task | More Suitable Place |
|---|---|
| Checking whether an order can transition to a new state | Domain Model |
| Calculating pricing, discount rules, or business limits | Domain Model / Domain Service |
| Converting a path string to a UUID | Web binding / Controller boundary |
| Choosing an HTML template or HTTP status | Controller / presentation layer |
| Writing SQL and managing ORM mappings | Persistence Adapter |
| Rendering email content from a UI template | Notification Adapter or notification presentation |
| Deciding whether a transaction must commit or rollback | Application Service and transaction infrastructure |

An Application Service may query the domain or request it to perform behavior, but should not duplicate domain rules as a chain of `if` statements. If rules are duplicated across multiple use cases, they will easily drift when policies change.

### Application Service and Domain Service

Their names may sound similar, but their purposes differ.

**Application Service** orchestrates a use case. It knows which aggregate an action needs to load, which methods to invoke, what to persist, and what result to return.

**Domain Service** expresses a business rule that does not naturally fit an entity or value object. It operates on domain concepts and should not control HTTP or application transactions.

For example, `RegisterForCourse` can be an Application Service. A `RegistrationPolicy` can be a Domain Service if deciding registration eligibility requires coordinating multiple domain concepts.

### Application Service and Repository

A Repository provides the ability to load/save aggregates or query according to a contract. It does not decide the complete use case. The Application Service calls the repository in the required sequence, while the repository should not know about Controllers or Views.

### Do Not Turn an Application Service into a God Service

A class with dozens of unrelated methods such as `RegisterCourse`, `SendInvoice`, `UpdateProfile`, `ExportReport`, and `CancelSubscription` is usually bundling too many use cases together. You can organize them by action or business capability, such as `RegistrationService`, `ProfileService`, and `BillingService`.

There is no need to create a service class for every CRUD line if it only performs meaningless pass-through forwarding. Create an abstraction when it represents an application behavior, real orchestration, or a valuable boundary.

## 5. Designing Commands, Queries, and Use Case Results

A Command represents a request to change state. A Query represents a request to read data. Separating the two clarifies intent and side-effect permissions.

### Command

A command should contain the data needed to execute the use case:

    public record RegisterForCourseCommand(
            UUID actorId,
            UUID courseId) {
    }

`actorId` represents the user authenticated at the communication boundary. `courseId` is the requested resource. Do not pass the entire HTTP request, session, or servlet objects into a command.

A command should not carry fields that the client is not allowed to decide, such as `registrationStatus`, `createdAt`, or `approvedBy`.

### Result

A use case can return a result object:

    public record RegisterForCourseResult(
            UUID registrationId,
            RegistrationStatus status) {
    }

The result does not have to be the entire entity. It only needs to provide the information the caller needs to complete the response or next control flow.

If the operation does not need to return data, `void` or a simple result type can be used. If there are multiple expected business outcomes, they can be represented using an explicit result type or exceptions according to application convention.

### Query

A query can be represented by a separate record:

    public record GetCourseDetailsQuery(UUID courseId) {
    }

An Application Service or query handler calls a query port and returns a projection/read model. For complex read operations, a dedicated query service can be used to optimize queries without loading the full aggregate.

### Commands and Queries Are Not HTTP DTOs

A request DTO describes the contract sent by the client. A command/query describes the internal request of the application layer. The two may look similar in small applications, but they do not have to be identical.

For example, an API request might accept a string `courseCode`, which the Controller parses into a UUID before creating a command. The command does not need to know whether the client sent JSON or an HTML form.

## 6. Java Example: Course Registration Use Case

The following example shows an Application Service coordinating repositories, a domain model, and a transaction. Interfaces are illustrative contracts; actual implementations depend on the system.

### Domain Model

    public final class Course {
        private final UUID id;
        private final int capacity;
        private int registeredCount;
        private boolean registrationOpen;

        public Course(
                UUID id,
                int capacity,
                int registeredCount,
                boolean registrationOpen) {
            this.id = id;
            this.capacity = capacity;
            this.registeredCount = registeredCount;
            this.registrationOpen = registrationOpen;
        }

        public void registerOne() {
            if (!registrationOpen) {
                throw new RegistrationClosedException();
            }

            if (registeredCount >= capacity) {
                throw new CourseFullException();
            }

            registeredCount++;
        }

        public UUID id() {
            return id;
        }
    }

`Course` protects its own conditions. Callers cannot increment `registeredCount` arbitrarily; they must invoke the `registerOne()` behavior. The domain model is where invariants—such as disallowing registration when closed or full—are maintained.

In a real application, concurrency must be considered when multiple registration requests arrive simultaneously. An in-memory check is not enough to protect capacity if concurrent transactions read the same remaining seats and update together. Transactions and concurrency will be discussed in later sections.

### Repository Port

    public interface CourseRepository {
        Optional<Course> findById(UUID courseId);
        void save(Course course);
    }

    public interface RegistrationRepository {
        boolean existsByCourseAndStudent(
                UUID courseId,
                UUID studentId);

        void save(Registration registration);
    }

Repository interfaces express the needs of the application/domain. Implementations can use JPA, JDBC, or another storage service.

### Command and Result

    public record RegisterForCourseCommand(
            UUID actorId,
            UUID courseId) {
    }

    public record RegisterForCourseResult(
            UUID registrationId,
            RegistrationStatus status) {
    }

### Application Service

    @Service
    public class RegisterForCourse {
        private final CourseRepository courses;
        private final RegistrationRepository registrations;
        private final RegistrationAccessPolicy accessPolicy;

        public RegisterForCourse(
                CourseRepository courses,
                RegistrationRepository registrations,
                RegistrationAccessPolicy accessPolicy) {
            this.courses = courses;
            this.registrations = registrations;
            this.accessPolicy = accessPolicy;
        }

        @Transactional
        public RegisterForCourseResult execute(
                RegisterForCourseCommand command) {

            accessPolicy.checkCanRegister(
                    command.actorId(),
                    command.courseId());

            Course course = courses.findById(command.courseId())
                    .orElseThrow(CourseNotFoundException::new);

            boolean alreadyRegistered =
                    registrations.existsByCourseAndStudent(
                            command.courseId(),
                            command.actorId());

            if (alreadyRegistered) {
                throw new DuplicateRegistrationException();
            }

            course.registerOne();

            Registration registration = Registration.create(
                    command.courseId(),
                    command.actorId());

            courses.save(course);
            registrations.save(registration);

            return new RegisterForCourseResult(
                    registration.id(),
                    registration.status());
        }
    }

The code illustrates the separation of responsibilities:

- The Application Service determines the execution sequence of the use case.
- The access policy checks permissions in the business context.
- Repositories load the required data.
- `Course` enforces capacity and open-registration invariants.
- `Registration` creates a valid registration object.
- The transaction wraps the changes that need to commit together.
- The result returns the ID and status to the Controller.

This example assumes the repositories and domain objects participate in the same persistence context or are saved within the same transaction manager. If data resides across independent systems, a single database transaction cannot guarantee atomicity across those systems; an appropriate distributed workflow must be designed.

### Controller Invoking the Use Case

    @PostMapping("/courses/{courseId}/registrations")
    public ResponseEntity<RegistrationResponse> register(
            @PathVariable UUID courseId,
            @AuthenticationPrincipal AppPrincipal principal) {

        RegisterForCourseResult result = registerForCourse.execute(
                new RegisterForCourseCommand(
                        principal.userId(),
                        courseId));

        RegistrationResponse response =
                new RegistrationResponse(
                        result.registrationId(),
                        result.status().name());

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(response);
    }

The Controller receives data from HTTP, extracts the actor ID from the principal, invokes the use case, and maps the result to a response DTO. The Application Service does not need to know whether the response is returned as JSON, HTML, or to another client.

## 7. Transaction Boundaries Belong to the Use Case

A transaction defines the group of storage operations that must commit or roll back together. This boundary usually coincides with a use case or an application unit of work.

For example, when registering for a course, creating the `Registration` and updating the used seat count may need to succeed together. If only one operation is persisted, data can become inconsistent.

With Spring, `@Transactional` can be placed on the Application Service method:

    @Transactional
    public RegisterForCourseResult execute(
            RegisterForCourseCommand command) {
        // load aggregates, invoke domain, persist changes
    }

This frees the Controller from managing transactions. The Controller only invokes the use case; the application layer decides the scope of work.

### Choosing the Transaction Scope

A transaction should cover the persistence operations that require consistency. A transaction that is too small can leave partial state; a transaction that is too large holds locks longer, reduces throughput, and increases contention.

Avoid keeping a transaction open while:

- Waiting for user input.
- Sending an email over the network.
- Calling an external API with unpredictable response times.
- Waiting for a background task to complete.
- Returning a response and waiting for the client to process it.

Complete the necessary data updates within the transaction, then handle side effects using an appropriate mechanism.

### Rollback and Exceptions

In Spring, the default rollback rules for `@Transactional` roll back on unchecked exceptions and `Error`; checked exceptions do not automatically trigger rollback unless configured. If a use case uses a checked exception to represent an error that requires rollback, declare `rollbackFor` or choose an appropriate exception type.

Do not catch and swallow an exception inside a transaction if the operation has failed. When an exception is handled and the method finishes normally, the transaction may commit unless marked rollback-only. Clearly define which errors trigger a rollback and which are expected business outcomes.

### Transactions Do Not Replace Invariants

Database constraints such as unique constraints, foreign keys, and check constraints remain important. The domain model protects rules at the object level; transactions guarantee atomicity for a group of changes; database constraints protect data even when multiple processes access it concurrently.

## 8. Handling Concurrency and Consistency

Multiple requests can execute the same use case concurrently. For instance, only one seat remains in a course while two learners attempt to register at nearly the same time.

If two transactions both read `registeredCount = 9` with `capacity = 10`, both may see an available seat and increment to 10 or overwrite each other depending on how saves are performed. Checking a rule in a separately loaded entity does not by itself resolve race conditions.

Common mechanisms include:

- Optimistic locking with a version column to detect conflicting updates.
- Pessimistic locking when records must be locked during processing.
- Atomic updates or conditional statements at the database level.
- Unique constraints to prevent duplicate registrations.
- Bounded retries when conflicts can be resolved by retrying.

For example, a JPA entity can use:

    @Version
    private long version;

If two transactions update the same version, one transaction can fail with an optimistic locking exception. The Application Service or error-handling layer can map the conflict to an appropriate outcome, or retry if the operation is safe and policy allows.

Do not automatically retry every use case. If an operation has external side effects or is not idempotent, retrying can produce duplicate outcomes. Understand how far the transaction has committed and design idempotency accordingly.

## 9. Coordinating Side Effects: Email, Messages, and Events

A use case may need to send a confirmation email, publish an event, or call another system. These are side effects, and their timing is critical.

### Do Not Send Email Before Data Commits

If an email is sent while the transaction can still roll back, the recipient may receive confirmation for a registration that was never saved. Calling external services inside a transaction also prolongs connection and lock hold times.

A simple approach is to execute side effects after transaction commit via an appropriate callback or event listener. However, in-memory callbacks can lose events if the process crashes right after commit but before sending.

### Transactional Outbox

When high reliability is required, an outbox record can be written in the same transaction as the business change. A worker reads the outbox and sends messages to the broker or external adapter.

    Application Service
          |
          | transaction
          v
      Database
       |     |
       |     +--> Outbox record
       |
       +--> Business data
                  |
                  | commit
                  v
             Outbox Worker
                  |
                  v
             Message Broker
                  |
          +-------+-------+
          |               |
          v               v
      Email Adapter   Analytics

Because business data and the outbox record are saved in the same transaction, the application will not end up in a state of "registered without an event to publish" just because the process stopped between the two operations. The worker can retry if an error occurs.

An outbox typically provides at-least-once delivery, so consumers must process duplicate messages idempotently. Retries, dead-letter queues, or failure states must be monitored so notifications are not silently dropped.

### Domain Events and Integration Events

A domain event expresses something meaningful within the domain, such as `RegistrationCompleted`. An integration event is a published contract for other systems to consume. The two may be related but do not have to be identical: integration events typically require stable schemas, versioning, and avoiding exposure of internal domain structures.

An Application Service can collect domain events after domain behavior executes and forward them to the event-publishing mechanism. The domain model does not need to know about a specific broker or email provider.

## 10. Idempotency for Retryable Operations

HTTP clients may resend requests due to timeouts, dropped connections, or users clicking a button multiple times. A data-creating use case such as payment or registration must consider duplicate handling.

Idempotency means executing the same request multiple times produces the same business effect as executing it once, according to the defined contract.

Some implementation approaches:

- The client sends an idempotency key for a creation or payment operation.
- The server stores the key along with the processing outcome within a user/use-case scope.
- Unique constraints prevent creating two duplicate records for the same business key.
- When receiving a key that has already been processed, the server returns the stored result instead of producing side effects again.

Not every operation requires an idempotency key. `PUT` and `DELETE` have idempotent semantics in HTTP, though the implementation still needs to ensure appropriate behavior. `POST` is typically not idempotent by default, so critical operations need an explicit contract for retries and duplicate requests.

## 11. Error Handling in the Application Layer and Mapping in the Controller

An Application Service should express use case errors using meaningful application exceptions or results, rather than returning HTTP status codes directly.

Example errors may include:

- `CourseNotFoundException`: the course does not exist.
- `RegistrationClosedException`: the registration period is closed.
- `CourseFullException`: no seats remain.
- `DuplicateRegistrationException`: the learner is already registered.
- `AccessDeniedException` or a dedicated authorization error: the actor is not permitted to perform the operation.

The Controller or exception advice maps them to appropriate representations:

| Application Error | Typical API Response | HTML UI Handling |
|---|---|---|
| Course not found | 404 Not Found | 404 page or not-found message |
| Registration closed | 409 Conflict or error code per contract | Display reason and course status |
| Course full | 409 Conflict | Inform that the course is full |
| Duplicate registration | 409 Conflict or return existing result per policy | Redirect to existing registration |
| Insufficient permissions | 403 Forbidden or 404 per disclosure policy | Access denied page or login page |

Structural validation errors are usually handled at the request boundary before the use case is invoked. Business errors arise only after the application/domain checks actual state.

Do not include stack traces, SQL statements, or internal details in responses. You can log them with a correlation ID to assist investigation.

### Result Type or Exception?

If an outcome is a normal branch of the use case—such as "already registered previously" and the API wants to return the existing registration—it can be represented by a result type. If the operation violates a precondition making it impossible to complete the goal, a dedicated exception may also be appropriate.

Choose a consistent convention. Avoid using exceptions for every normal control-flow branch if a result object makes intent clearer; also avoid building an overly complex `Result` structure for a simple use case.

## 12. Read Use Cases and Query Services

Not every use case mutates data. Read operations such as viewing order details, searching courses, or viewing registration history can also be organized as query services.

For example:

    public record GetRegistrationDetailsQuery(
            UUID actorId,
            UUID registrationId) {
    }

    public record RegistrationDetailsResult(
            UUID id,
            String courseTitle,
            String status,
            Instant createdAt) {
    }

    @Service
    public class GetRegistrationDetails {
        private final RegistrationQueryRepository registrations;
        private final RegistrationAccessPolicy accessPolicy;

        public GetRegistrationDetails(
                RegistrationQueryRepository registrations,
                RegistrationAccessPolicy accessPolicy) {
            this.registrations = registrations;
            this.accessPolicy = accessPolicy;
        }

        @Transactional(readOnly = true)
        public RegistrationDetailsResult execute(
                GetRegistrationDetailsQuery query) {

            accessPolicy.checkCanView(
                    query.actorId(),
                    query.registrationId());

            return registrations.findDetails(query.registrationId())
                    .orElseThrow(RegistrationNotFoundException::new);
        }
    }

A query service can return a projection optimized for a screen or API. It does not necessarily have to load the full aggregate if only a few fields are needed for display.

### Command–Query Responsibility Segregation (CQRS)

Some systems separate the write model and read model more explicitly. This is the CQRS approach: the command model handles state changes, while the query model is optimized for reads. CQRS is not mandatory for every MVC application and does not imply using two databases or a message broker.

In small applications, the same domain model and database can serve both reads and writes. Only separate the models when query requirements, performance, or complexity genuinely demand it.

## 13. Application Services in MVC and APIs

A use case can be invoked from multiple adapters:

- Server-side Controllers receiving HTML forms.
- REST Controllers receiving JSON.
- Consumers receiving messages from a broker.
- Scheduled background jobs.
- CLIs or internal admin tools.

All of them can invoke the same Application Service if the use case semantics are the same. Each adapter is responsible for converting input data into a command and mapping the result into its own response format.

    HTML Form Controller ----\
                              \
    REST API Controller -------> RegisterForCourse
                              /
    Message Consumer --------/

The use case should not know whether the caller is a browser, mobile app, or message consumer. This allows application behavior to be reused without pulling protocol dependencies into the application layer.

However, do not force every adapter to use the same DTO. Form objects, JSON requests, and message schemas may have different structures, versioning, and compatibility rules. Translate them into explicit internal commands.

## 14. Testing Application Services

Because an Application Service should not depend on HTTP or templates, use cases can be tested without starting a web server.

### Unit Testing with Fake or Mock Ports

In-memory fake repositories or mocks can be used to verify the sequence and outcome. For example:

    @Test
    void registersStudentWhenCourseHasCapacity() {
        UUID studentId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        Course course = new Course(
                courseId,
                10,
                4,
                true);

        CourseRepository courses = new InMemoryCourseRepository(course);
        RegistrationRepository registrations =
                new InMemoryRegistrationRepository();

        RegisterForCourse useCase = new RegisterForCourse(
                courses,
                registrations,
                new AllowRegistrationAccess());

        RegisterForCourseResult result = useCase.execute(
                new RegisterForCourseCommand(studentId, courseId));

        assertEquals(RegistrationStatus.CONFIRMED, result.status());
        assertTrue(registrations.existsByCourseAndStudent(
                courseId,
                studentId));
    }

This is an illustrative example; fake repositories and policies need to be implemented in tests. The test focuses on the use case outcome without needing to check HTTP statuses or HTML content.

### Cases to Test

| Scenario | What to Verify |
|---|---|
| Course exists and has seats | Registration is created and state is updated |
| Course does not exist | Not-found error is raised; no registration is saved |
| Registration is closed | Domain rejects; no changes are made |
| Course is full | Domain rejects; seat count does not exceed capacity |
| Learner already registered | No duplicate record is created |
| Actor lacks permission | Use case rejects before mutating data |
| Save failure | Transaction rolls back as configured |
| Repeated request with same idempotency key | No duplicate business effect is produced |
| Notification failure | Data is committed and outbox/retry handles per policy |

### Integration Testing

Unit tests do not prove that transactions, ORM mappings, unique constraints, or locking behave as expected. Integration tests with an appropriate database can be added to verify:

- Transaction commit and rollback.
- Optimistic/pessimistic locking.
- Unique constraints preventing duplicate registrations.
- Outbox records written alongside business data.
- Query projections returning accurate data.
- Actual Spring transaction manager configuration.

### Controller Testing

Controller tests verify the HTTP contract: requests are bound properly, the use case is invoked, and status/redirect/body are appropriate. There is no need to repeat all business rules in Controller tests.

Separating test layers helps the team pinpoint whether a failure lies in the use case, web adapter, or persistence layer.

## 15. Signs an Application Service Is Poorly Designed

Consider refactoring when:

- The Controller directly calls multiple repositories and coordinates transactions itself.
- The Application Service contains calculations and business rules that belong in the domain.
- The domain model only has getters/setters while all decisions live in the service.
- A single service contains unrelated use cases.
- The Application Service returns `ResponseEntity`, template names, or HTTP types.
- The use case accepts `HttpServletRequest`, `HttpSession`, or web framework objects.
- Transactions stay open across network calls or long-waiting operations.
- Emails are sent before data commits.
- A critical operation can be executed repeatedly without an idempotency policy.
- Unit tests require starting a database and web server for every scenario.

A refactoring workflow:

1. Document the goal and steps of the use case.
2. Extract input data into commands/queries.
3. Move business rules back into entities, value objects, or domain services.
4. Define repository/gateway ports according to the needs of the use case.
5. Place transactions around data modifications that require consistency.
6. Move side effects to post-commit mechanisms or an outbox when reliability is needed.
7. Return internal results and let the Controller map them to HTTP or a View.
8. Write unit tests for the use case and integration tests for transactions/persistence.

Do not judge an Application Service solely by line count or dependency count. Evaluate whether it expresses a clear application goal and coordinates steps within the right boundaries.

## 16. Checklist When Designing an Application Service

Before completing a use case, verify:

- Class/method names express a specific application action.
- Input commands/queries contain only necessary data.
- Actor identity is obtained from an authenticated context.
- Business rules are enforced by the domain model or domain service.
- Repositories are invoked through appropriate contracts.
- Transactions wrap the exact changes that require atomicity.
- Side effects do not prolong transactions or send notifications before commit.
- Concurrency and idempotency policies match the operation's risk.
- Application errors do not depend on HTTP status codes.
- Results do not depend on View templates or response frameworks.
- Unit tests cover the use case and integration tests cover critical persistence behaviors.

## Conclusion

An Application Service orchestrates a use case: it accepts a command or query, loads required data, coordinates access control, invokes domain behavior, manages transaction boundaries, and returns a result to the caller. In MVC, the Controller translates requests into use case calls; the View or API adapter transforms results into appropriate representations.

An Application Service does not replace the Domain Model, Repository, or Controller. It connects those components in a meaningful sequence. When boundaries are kept clear, business rules have an owner, transactions have understandable scopes, side effects are controlled, and use cases can be tested independently of the web interface.
