# Limits of MVC Regarding Integration and Deployment Decisions

Model–View–Controller (MVC) helps organize how a web application receives requests, processes state, and presents results. This pattern clarifies the roles of Controller, Model, and View, yet it does not answer every architectural question of a system: how the application calls external services, how data is synchronized, whether it deploys as one or many units, where load scales, how network failures are handled, and who owns the data.

For web applications, MVC is one piece of a larger picture. A Controller can call an application service, the service can access a database or invoke another API, and the View can be server-rendered or receive data from a separate frontend. Those decisions require additional architectural principles and operational mechanisms.

This lesson defines the scope of MVC, analyzes the issues MVC does not solve on its own, and presents how to combine MVC with integration contracts, synchronous/asynchronous communication, transaction management, security, fault tolerance, deployment, and observability. The goal is to know when MVC is sufficient for the web layer and when another architectural decision is required.

## 1. What problem does MVC solve?

MVC is a pattern for organizing interaction inside an application. Its three core roles are typically understood as:

- **Model:** represents the state and behavior the application needs to process. Depending on the implementation, the Model can include domain objects, application data, or view models.
- **View:** presents data to the user, typically as HTML, a template, or another representation.
- **Controller:** receives input, translates requests into application calls, and selects the appropriate response.

In a Spring MVC application, a request typically passes through `DispatcherServlet`, gets routed to a Controller, and the Controller calls an application service. The result is placed into the model to render a View or serialized into a response body for an API.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Router as MVC Dispatcher
    participant C as Controller
    participant A as Application Service
    participant V as View / Response

    User->>Router: HTTP request
    Router->>C: Route and bind input
    C->>A: Invoke use case
    A-->>C: Result
    C->>V: Prepare model / response
    V-->>User: HTTP response
~~~

MVC prevents HTTP intake, business rules, and presentation code from piling into one spot. However, this diagram only describes a single flow inside the application. It does not specify where the Application Service stores data, which services it calls, how long transactions last, or what infrastructure the application runs on.

## 2. MVC is not the overall system architecture

MVC is a pattern at the interaction and presentation boundary. It does not by itself decide:

- Whether the application is a monolith, modular monolith, or microservices.
- Whether inner layers use layered architecture, hexagonal architecture, or clean architecture.
- Which database is used and which module owns which data.
- Whether integrated systems communicate via HTTP, message brokers, files, or another protocol.
- Whether multi-step workflows use transactions, Sagas, or eventual consistency.
- Whether the application runs on one machine, multiple instances, or multiple deployment regions.
- How the system handles timeouts, retries, circuit breakers, and dependency outages.
- How secrets, configuration, observability, and releases are managed.

A system can use MVC in a monolith, inside each service of a microservices setup, or inside a backend-for-frontend. Therefore, the question "should we use MVC?" does not replace "how is the system organized and operated?".

| Question | Does MVC solve it directly? | Additional decision / mechanism |
|---|---|---|
| Which Controller receives a routed request? | Yes | Framework routing and dispatcher |
| How does the Controller convert input into an application call? | Yes | Binding, DTOs, and application services |
| How is data presented? | Yes | Views, templates, or response serializers |
| Which database is used? | No | Persistence architecture |
| How are other services called? | No | Integration architecture |
| How do transactions work across multiple systems? | No | Transaction design, Saga, outbox |
| How many deployment units is the app split into? | No | Deployment architecture |
| How does it stay resilient when dependencies go down? | No | Resilience patterns |
| How are requests traced across the system? | No | Logging, metrics, and distributed tracing |

## 3. Decoupling web flows from integration decisions

Controllers should know the HTTP protocol and the use cases they serve. They should not directly manage every detail of external services, such as URLs, auth headers, retries, error translation, and response parsing.

Example of a Controller calling an HTTP client directly:

~~~java
@PostMapping("/orders")
public String createOrder(@ModelAttribute OrderForm form) {
    // Controller directly calls payment service, handles HTTP itself,
    // parses responses, and decides retries itself.
    paymentHttpClient.postForEntity(
            "https://payments.internal/charge",
            form,
            PaymentResult.class
    );
    return "redirect:/orders";
}
~~~

The snippet above mixes web responsibilities with integration communication. Whenever the payment endpoint changes, timeouts occur, or the provider must be swapped, the Controller must change as well.

You can place a port or application service in between:

~~~java
@PostMapping("/orders")
public String createOrder(
        @Valid @ModelAttribute("form") OrderForm form,
        BindingResult errors,
        RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        return "orders/create";
    }

    OrderId orderId = createOrderUseCase.execute(form.toCommand());
    redirect.addFlashAttribute("notice", "Order created.");
    return "redirect:/orders/" + orderId.value();
}
~~~

The application use case orchestrates business logic. An integration adapter handles calling the payment provider:

~~~java
public interface PaymentGateway {
    PaymentResult authorize(PaymentCommand command);
}
~~~

~~~java
@Component
public class HttpPaymentGateway implements PaymentGateway {
    private final PaymentHttpClient client;

    public HttpPaymentGateway(PaymentHttpClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentCommand command) {
        // Convert internal command into provider request,
        // execute HTTP call with configured timeout, and map response/errors.
        return client.authorize(command);
    }
}
~~~

This condensed example shows the Controller knows only the use case. HTTP details, provider authentication, error code mapping, and telemetry belong to the integration adapter. This is one way to combine MVC with ports and adapters; not every project needs an interface for every call.

## 4. Integration contracts do not emerge automatically from MVC Models or DTOs

A form DTO or View Model is designed for screen needs. It is not automatically a suitable contract for a public API or another service.

For instance, an order creation form may contain:

- The product code the user selected.
- Quantity.
- Entered shipping address.
- Notes displayed on the order.

However, a payment provider requires a different contract containing a merchant reference, amount in minor units, currency, idempotency key, and callback URL per the provider's protocol.

Do not send a raw `OrderForm` or `Order` entity to an external system. Define separate request/response types for integration:

~~~java
public record PaymentAuthorizationRequest(
        String merchantReference,
        long amountMinorUnits,
        String currency,
        String idempotencyKey
) {}

public record PaymentAuthorizationResponse(
        String providerReference,
        PaymentProviderStatus status
) {}
~~~

An integration contract must clarify:

- Required fields, data types, limits, and units of measurement.
- Versioning and compatibility rules.
- Authentication and authorization to call.
- Timeouts, errors, retries, and idempotency.
- Security rules and prohibited data.
- Status meanings and how to handle indeterminate responses.

## 5. API versioning and cross-system compatibility

An MVC framework can map routes and serialize responses, but it does not manage contract lifecycles with clients or integrated systems on its own.

When an API is consumed by a standalone frontend, mobile app, or partner, consider:

- Is adding a new field compatible with old clients?
- Which consumers are impacted by renaming or removing a field?
- Will a new enum value break older clients during parsing?
- Should versioning live in the URL, header, or media type?
- How long before deprecating and sunsetting old versions?
- Are contract tests in place to verify producer and consumer?

Prefer backward-compatible changes whenever possible, such as adding optional fields. For breaking changes, plan versioning, migration windows, and consumer notifications.

Do not use persistence entities as API contracts. Entities can change for database optimization, whereas APIs must remain stable for client needs.

## 6. Synchronous and asynchronous communication

MVC usually processes a single HTTP request/response. However, a use case may need to call another service immediately or submit work to be processed later.

### 6.1. Synchronous communication

In synchronous communication, the caller waits for a result from the callee. HTTP/REST and gRPC are commonly used this way.

Suitable when:

- An immediate result is needed to decide the response.
- The operation is short and has clear time bounds.
- Dependencies have appropriate availability.
- The user needs to know the outcome before proceeding.

Limitations:

- Latency accumulates across multiple calls.
- Slow dependencies can tie up request threads or resources.
- Dependency failures can cause the use case to fail.
- Long call chains increase temporal availability coupling.

### 6.2. Asynchronous communication

In asynchronous communication, the application sends a message or event and processes the outcome later. The HTTP request can return `202 Accepted` along with a job ID.

Suitable when:

- Tasks take a long time.
- Immediate results are not needed on the same request.
- Queue buffering is needed to absorb traffic spikes.
- You want to decouple sender and processor availability.

Example:

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as MVC Controller
    participant A as Application Service
    participant Q as Message Broker
    participant W as Worker

    User->>C: POST /reports
    C->>A: requestReport(command)
    A->>Q: Publish ReportRequested
    Q-->>A: Accepted
    A-->>C: Job ID
    C-->>User: 202 Accepted + Job ID
    Q->>W: Deliver message
    W->>W: Generate report
    W->>Q: Publish ReportReady
~~~

When returning `202`, the UI needs a way to check job status or receive completion notifications. Do not return `202` if the message has not yet been durably accepted according to system guarantees.

## 7. MVC does not solve consistency across multiple systems

An ordering operation may involve Ordering, Inventory, and Payment. Each system can have its own database or transaction. A local database transaction does not automatically guarantee all steps succeed or roll back together.

For example:

1. Create order.
2. Reserve inventory.
3. Request payment.
4. Confirm order.

If payment succeeds but the application fails before updating the order, state across systems can become inconsistent. This is a consistency and workflow coordination problem, not a Controller problem.

Approaches:

- **Saga:** split the workflow into steps with compensating actions on failure.
- **Transactional outbox:** store data changes and events to publish in the same local transaction, then have a publisher dispatch the events.
- **Idempotency:** ensure duplicate processing does not create duplicate side effects.
- **Reconciliation:** reconcile states across systems when indeterminate outcomes occur.
- **State machine:** model valid workflow states and transitions.

~~~mermaid
flowchart TD
    A[Create order: PENDING] --> B[Reserve inventory]
    B --> C{Reserved?}
    C -->|No| D[Order REJECTED]
    C -->|Yes| E[Authorize payment]
    E --> F{Payment result}
    F -->|Approved| G[Order CONFIRMED]
    F -->|Declined| H[Release inventory]
    F -->|Unknown / timeout| I[Reconcile payment status]
    H --> J[Order PAYMENT_FAILED]
    I --> G
    I --> H
~~~

The Controller only initiates the use case and returns an appropriate status. The application layer or process manager coordinates steps, persists state, and handles compensation.

## 8. Data ownership and persistence boundaries

MVC does not determine database schemas or data write permissions. If multiple parts of an application modify the same table or share entities, a change in one part can cause unintended side effects elsewhere.

Principles:

- Identify the module or service owning each data group.
- Only the owner updates the state of that data.
- Provide query APIs or read models for consumers needing read access.
- Do not pass ORM entities across integration boundaries.
- Use DTOs or event schemas with explicit contracts.
- For cross-domain reporting, design projections/read models rather than letting every part query internal tables freely.

A modular monolith can share a physical database while enforcing table ownership by module. In microservices, each service typically owns its data and communicates via APIs/events instead of directly querying another service's database.

## 9. Deployment decisions lie outside MVC

MVC does not require an application to deploy under a specific topology. An MVC system can run:

- Inside a monolithic process.
- Inside a modular monolith with multiple business modules.
- Across multiple identical instances behind a load balancer.
- Inside a microservice as part of a distributed system.
- With a separate frontend and an MVC backend providing APIs.

Choosing a topology depends on scale, independent deployment needs, team structure, isolation levels, operational capability, and cost.

| Deployment style | Characteristics | Key trade-offs |
|---|---|---|
| Monolith | Single build/deploy unit | Simple initial operations, but parts can become coupled |
| Modular monolith | Single deploy unit, clear module boundaries | Keeps deployment simple with better code control; boundaries must be enforced |
| Microservices | Multiple independent deploy units | Independent scaling/releases; increases network, consistency, and operational complexity |
| Separate frontend + MVC API | UI and backend deploy independently | Client flexibility; requires managing APIs, CORS, auth, and versioning |

Do not split into microservices simply because an MVC Controller grew large. First identify whether the issue lies in Controller responsibilities, business boundaries, or genuine independent deployment needs.

## 10. Scaling load and session state

An MVC application running multiple instances behind a load balancer must account for state across requests.

If sessions are stored only in one instance's memory:

- The first request may hit instance A and create a session.
- The next request hitting instance B will not find the session.
- Users can be logged out or lose state.

Options:

- Use a shared session store such as Redis.
- Use sticky sessions where appropriate, while understanding limitations when instances fail or scale.
- Design the application to be stateless and store required state in databases/caches.
- Use properly designed tokens for APIs, along with revocation and expiration mechanisms.

~~~mermaid
flowchart LR
    U[Browser] --> LB[Load Balancer]
    LB --> A[MVC Instance A]
    LB --> B[MVC Instance B]
    A --> S[(Shared Session Store)]
    B --> S
    A --> DB[(Database)]
    B --> DB
~~~

MVC does not automatically make an application stateless. You must decide what data belongs in requests, sessions, caches, or databases and how instances share it.

## 11. Resilience when calling dependencies

When an MVC application calls external APIs, networks can be slow, disconnect, or return errors. Never let a request wait indefinitely.

Commonly needed mechanisms:

- **Timeouts:** bound connection and response wait times.
- **Retries:** retry transient errors under a bounded policy.
- **Circuit breaker:** temporarily stop calling a failing dependency to avoid overloading systems.
- **Bulkhead:** isolate resource pools per dependency group.
- **Fallback:** provide a safe alternative behavior when appropriate.
- **Rate limiting:** cap request rates to protect services.

Retries must be used carefully. If a payment creation request reached the provider but the response was lost, retrying without idempotency can create duplicate transactions. Retries are only safe for idempotent operations or operations with idempotency mechanisms.

Fallbacks should not fabricate success outcomes either. If a payment cannot be confirmed, the UI should show an indeterminate status and guide the user to check again rather than claiming definite failure.

HTTP client timeouts must be configured in the integration adapter. Exact values depend on SLAs, networks, dependencies, and UX; no single number fits every API.

## 12. Security and trust boundaries

MVC frameworks can assist with authentication, authorization, CSRF, and safe binding, yet they do not automatically define the full security policy of the system.

Questions to answer:

- Do requests arrive from browsers, mobile apps, partners, or internal services?
- Is identity verified at a gateway or inside the application?
- How are permissions checked at endpoints and on individual objects?
- Where are external service secrets stored and rotated?
- What data is allowed to cross organizational boundaries?
- How are callbacks/webhooks verified for signatures and replay protection?
- Which origins and headers does CORS permit?
- Do logs/traces scrub tokens and personal data?

A request authenticated at the Controller still requires resource-level authorization checks in the application/domain layer. Do not trust user IDs, tenant IDs, or roles sent by the client. Do not forward user credentials to external services unless required by the contract.

For webhooks, verify signatures or provider-specified authentication mechanisms, check timestamps/nonces if applicable, and handle duplicate events idempotently. Relying solely on hard-to-guess URLs is not sufficient authentication.

## 13. Observability across integration boundaries

Logs inside a Controller can show that a request entered the application, but they are not enough to explain delays at a payment provider or worker. Combine:

- **Logs:** contextualized events with correlation IDs.
- **Metrics:** error rates, latency, throughput, queue depth, and retry counts.
- **Distributed traces:** request paths across services and dependencies.

Requests should propagate trace context across HTTP clients and message brokers when supported. Business correlation IDs can link separate traces of a long-running workflow.

Do not use trace IDs or user IDs as high-cardinality metric labels. Do not place tokens, passwords, session IDs, or unnecessary PII into logs, span attributes, or baggage.

MVC can emit request logs at the web boundary, while instrumentation for databases, HTTP clients, queues, and workers must be configured separately. Observability is a cross-cutting capability, not solely a Controller feature.

## 14. Environment-specific configuration and secrets

Payment provider URLs, database credentials, API keys, timeouts, and feature flags should not be hard-coded in Controllers or domain models.

Separate:

- Non-secret application configuration such as timeouts, base URLs, and feature settings.
- Secrets such as API keys, private keys, passwords, and certificates.
- Configurations per development, testing, staging, and production environments.

Principles:

- Use appropriate environment/configuration providers or secret managers.
- Never commit secrets to source control.
- Have processes to rotate and revoke credentials.
- Never write secrets to logs or error responses.
- Validate required configuration at application startup.
- Avoid letting weak default values be used in production.

Controllers should not know how secrets are fetched. Integration adapters receive configured dependencies from the composition root or framework.

## 15. Safe deployments and schema changes

MVC does not govern release procedures. When an application has multiple instances or multiple services, deployments can occur while requests are actively in flight.

Database migrations must stay compatible with both old and new application versions during rollout windows. A common strategy is expand-and-contract:

1. Add new columns or structures while old code continues working.
2. Deploy code capable of reading/writing new and old structures in phases.
3. Backfill data if needed.
4. Switch all flows to the new structure.
5. Remove old structures only after all instances/consumers have stopped using them.

Similarly, API/event contracts must evolve compatibly before deleting fields or changing meanings. Do not deploy multiple components simultaneously assuming everything updates at the exact same instant.

## 16. Backend-for-Frontend and MVC

When web, mobile, and partner interfaces have differing requirements, an MVC backend can expose a common API or use a Backend-for-Frontend (BFF) tailored to each client type.

A BFF is a backend layer that optimizes responses and coordinates data for one interface type. It can use MVC Controllers to receive HTTP, though a BFF is not a mandatory part of MVC.

A BFF may be warranted when:

- Web and mobile need different payloads.
- The UI needs to aggregate data from multiple services.
- You want to keep tokens/service credentials on the server.
- You need to reduce round-trips from clients.
- Different clients require separate caching or rate-limiting policies.

Do not create a BFF if it merely proxies requests without clear composition, security, or client-optimization benefits. An unnecessary middle tier increases latency and operational components.

## 17. Choosing complementary mechanisms for real problems

| Problem | Mechanism to consider | Role of MVC |
|---|---|---|
| Controller contains business logic | Application service / domain model | Receives and coordinates requests |
| External API calls are hard to swap | Integration ports and adapters | Invokes use cases |
| API changes break clients | Versioning and contract tests | Exposes HTTP contracts |
| Async multi-system workflows | Saga, outbox, idempotency | Starts use cases and returns status |
| Slow requests due to dependencies | Timeouts, circuit breakers, async | Returns appropriate responses |
| Multi-instance session loss | Shared session store or stateless design | Processes requests per provided state |
| Modules access each other's data | Data ownership and module APIs | Uses application contracts |
| Hard to debug cross-service errors | Correlation IDs, logs, metrics, traces | Attaches context at the HTTP boundary |
| Releases break schemas/APIs | Expand-and-contract, compatibility policies | Maintains compatible routes/responses |
| Different clients need different payloads | BFF or API composition | Acts as client HTTP adapter |

Do not apply every pattern just because it exists. Choose mechanisms based on concrete failure modes, business requirements, and operational costs.

## 18. Example combining MVC with integration architecture

An ordering application can be organized as follows:

~~~mermaid
flowchart TB
    UI[Browser / Mobile] --> GW[Gateway / MVC Web Adapter]
    GW --> APP[Order Application Use Case]
    APP --> DOM[Order Domain]
    APP --> CAT[Catalog Port]
    APP --> INV[Inventory Port]
    APP --> PAY[Payment Port]
    APP --> REPO[Order Repository Port]
    CAT --> CATAPI[Catalog Adapter]
    INV --> INVAPI[Inventory Adapter]
    PAY --> PAYAPI[Payment Adapter]
    REPO --> DB[(Order Database)]
    CATAPI --> CATSVC[Catalog Service]
    INVAPI --> INVSVC[Inventory Service]
    PAYAPI --> PAYSVC[Payment Provider]
    APP --> OUT[Outbox / Event Publisher]
    OUT --> Q[Message Broker]
    Q --> W[Background Worker]
    GW -. telemetry .-> OBS[Logs / Metrics / Traces]
    APP -. telemetry .-> OBS
    CATAPI -. telemetry .-> OBS
    PAYAPI -. telemetry .-> OBS
~~~

In this design:

- The MVC web adapter handles HTTP, binding, validation, and responses.
- The Application use case orchestrates the ordering workflow.
- The Domain protects order state and rules.
- Ports describe the application's integration needs.
- Adapters translate internal contracts into external service protocols.
- The Repository persists state owned by Ordering.
- Outbox/message broker supports asynchronous work.
- Observability links logs, metrics, and traces across boundaries.

The diagram is an architectural example, not a mandatory setup. A small application may not yet need a gateway, broker, or separate services. Add components only when actual requirements justify their cost.

## 19. Workflow for making decisions outside MVC's scope

When a new requirement arrives, follow this sequence:

1. **Define web behavior:** which request does the user send and what response is expected?
2. **Define the use case:** which business rules must be protected?
3. **Identify dependencies:** which data or actions belong to other systems?
4. **Choose communication style:** is an immediate result needed or can it be processed asynchronously?
5. **Define consistency:** is there a local transaction or a multi-step workflow needing compensation?
6. **Define data ownership:** who writes and who only reads?
7. **Identify failure modes:** timeouts, retries, duplicates, partial failures, and fallbacks.
8. **Define trust boundaries:** where are identity, secrets, data, and call permissions verified?
9. **Choose topology:** single deployment unit or independent scaling/release?
10. **Define operations:** metrics, logs, traces, alerts, and recovery procedures.
11. **Test contracts and flows:** verify success, error, and indeterminate outcomes.

This workflow keeps MVC in its proper place: it organizes HTTP communication, while integration and deployment decisions are made based on system requirements.

## 20. Common design mistakes

### Treating MVC as a complete architecture

Having Controllers, Models, and Views does not mean the system has proper data boundaries, transactions, integrations, or operations. Identify what MVC does not cover.

### Letting Controllers call every external service directly

Controllers become coupled to URLs, authentication, retries, and response formats of each provider. Place integration adapters at the appropriate layer.

### Using View DTOs as universal API contracts

View Models serve screens; API contracts serve consumers. The two may look alike in simple cases, yet should not be assumed identical by default.

### Holding transactions open while calling external services

Slow network calls can hold database connections and locks for too long. Consider transaction boundaries, outbox, or Sagas.

### Retrying every error

Retrying non-idempotent operations can create duplicate data or transactions. Classify errors and set explicit retry limits.

### Using a message broker when async is unnecessary

Brokers add operational, retry, ordering, and deduplication overhead. If a use case needs an immediate result and calls are simple, synchronous communication may fit better.

### Assuming horizontal scaling only requires adding instances

Local sessions, local caches, temporary files, and in-memory background jobs can cause instances to behave inconsistently. Design shared state and resources properly.

### Using trace IDs as authentication tokens

Trace context is for observability, not granting access. Authentication and authorization must still be checked independently.

### Splitting microservices just because the app is large

Class or Controller count is not the sole criterion. Establish reasons around ownership, scaling, releases, security, or operations before splitting.

## 21. Checklist for reviewing MVC limits and architectural decisions

- [ ] MVC handles only request intake, coordination, and presentation.
- [ ] Business rules live in the appropriate domain/application layer.
- [ ] Controllers do not contain provider-specific communication details.
- [ ] Integration contracts are separated from form DTOs, View Models, and ORM entities.
- [ ] APIs/events have clear versioning and compatibility rules.
- [ ] Synchronous/asynchronous communication is chosen per use case needs.
- [ ] Multi-system transactions and consistency have explicit designs.
- [ ] Retries are bounded and applied safely with appropriate idempotency.
- [ ] Data has owners; other modules go through public contracts.
- [ ] Deployment topology is based on concrete operational requirements.
- [ ] Sessions and state are designed for the expected instance count.
- [ ] Timeouts, circuit breakers, bulkheads, and fallbacks are considered per dependency.
- [ ] Authentication, authorization, and secrets have clear trust boundaries.
- [ ] Logs, metrics, and traces correlate across services.
- [ ] Schema migrations and API releases stay compatible with running versions.
- [ ] Tests cover contracts, failure modes, duplicates, and partial failures.

## Conclusion

MVC organizes web interaction flows across requests, business logic, and presentation, but it does not decide the integration or deployment architecture of an entire system. Concerns such as API contracts, synchronous/asynchronous communication, multi-database consistency, data ownership, scaling, resilience, security boundaries, and observability must be addressed through complementary architectural decisions. Keep Controllers focused on HTTP and use cases, place integrations in adapters with clear contracts, design transactions and failure modes around business requirements, and pick topologies matching actual operational needs. Understanding MVC's limits lets teams apply the pattern within its proper scope and avoid expecting it to solve problems outside the presentation layer.
