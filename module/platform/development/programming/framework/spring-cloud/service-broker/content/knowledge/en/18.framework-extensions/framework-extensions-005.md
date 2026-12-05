# `EventFlowRegistry` and the Initialization, Completion, and Error Phases

Spring Cloud Open Service Broker allows extending OSB request processing using event flows. Instead of embedding every auxiliary action directly inside the service that handles provision, update, deprovision, or binding, the application can register flows that run before processing, after a successful response is created, or when an error occurs. These extension points are managed by **EventFlowRegistry** and specialized registries for each request type.

In the **SPRING_CLOUD_SERVICE_BROKER** module, event flows are useful for auditing, metrics, shared precondition checks, recording outcomes, and handling auxiliary tasks. The three phases — **initialization**, **completion**, and **error** — have different inputs and execution timing. Understanding that boundary prevents the application from confusing HTTP request hooks with the true lifecycle of asynchronous tasks, repeating side effects, or accidentally masking business errors.

## 1. What Is `EventFlowRegistry`?

**EventFlowRegistry** is the abstract base class in the package:

~~~java
org.springframework.cloud.servicebroker.service.events
~~~

It manages typed groups of flows for a specific request type. In the Javadoc, the class has the generic signature:

~~~java
EventFlowRegistry<I, C, E, R, S>
~~~

Where:

| Parameter | Meaning |
|---|---|
| `I` | Initialization flow type |
| `C` | Completion flow type |
| `E` | Error flow type |
| `R` | Request type received by the flows |
| `S` | Corresponding response type |

The registry provides registration methods:

- `addInitializationFlow(...)`
- `addCompletionFlow(...)`
- `addErrorFlow(...)`

And methods to retrieve the flows for the framework to execute per request:

- `getInitializationFlows(request)`
- `getCompletionFlows(request, response)`
- `getErrorFlows(request, throwable)`

The registration methods return the reactive type `Mono<Void>`; the flow-retrieval methods are represented by `Flux<Void>` in the library API. Exact signatures and generic types depend on the Spring Cloud Open Service Broker version used by your application.

**`EventFlowRegistry` is a base class**, not a single registry that the application instantiates for all operations. The framework provides subclasses typed to concrete request/response models. Applications typically inject the specialized registry matching the operation they want to extend.

## 2. Specialized Registries

The common registries are divided across the service instance and service binding lifecycles:

| Registry | Tracked request | Purpose |
|---|---|---|
| `CreateServiceInstanceEventFlowRegistry` | Create service instance | Hooks around provisioning |
| `UpdateServiceInstanceEventFlowRegistry` | Update service instance | Hooks around updates |
| `DeleteServiceInstanceEventFlowRegistry` | Delete service instance | Hooks around deprovisioning |
| `AsyncOperationServiceInstanceEventFlowRegistry` | Fetch instance last operation status | Hooks around polling requests |
| `CreateServiceInstanceBindingEventFlowRegistry` | Create binding | Hooks around binding |
| `DeleteServiceInstanceBindingEventFlowRegistry` | Delete binding | Hooks around unbinding |
| `AsyncOperationServiceInstanceBindingEventFlowRegistry` | Fetch binding last operation status | Hooks around polling binding operations |

Some versions also provide **EventFlowRegistries**, an object that aggregates the specialized registries and provides accessors to retrieve each one. It helps centralize configuration when an application manages multiple flow groups.

Not every broker needs to register all seven registries. If a broker does not support binding or has no asynchronous operations, there is no need to create flows for those phases. Choose registries based on the endpoints and capabilities the broker actually implements.

## 3. Three Phases in the Request Lifecycle

A request is routed by the framework through these general phases:

~~~mermaid
flowchart TD
    A["Platform sends OSB request"] --> B["Initialization flows"]
    B --> C["ServiceInstanceService / BindingService"]
    C --> D{"Processing succeeded?"}
    D -->|Yes| E["Completion flows"]
    E --> F["Return response to platform"]
    D -->|No| G["Error flows"]
    G --> H["Forward error to exception handler"]
~~~

The three phases serve distinct purposes:

- **Initialization:** runs before the service method to perform preparation work or shared checks.
- **Completion:** runs after the service method produces a successful response, receiving both the request and the response.
- **Error:** runs when request processing throws an error, receiving the request and the `Throwable`.

Each flow is an independent reactive component. A flow typically returns `Mono<Void>` because it performs side effects or checks without replacing the business response. The response is still produced by the `ServiceInstanceService` or `ServiceInstanceBindingService` implementation.

Do not treat the three phases as three states of a service instance. They are hook points in the request-processing pipeline. States such as `PROVISIONING`, `ACTIVE`, `DEPROVISIONING`, or `FAILED` must still be managed by the broker's domain service and state store.

## 4. Initialization Flow

An initialization flow runs before the framework calls the primary service method for the corresponding operation. Interfaces are named after the request type, for example:

- `CreateServiceInstanceInitializationFlow`
- `UpdateServiceInstanceInitializationFlow`
- `DeleteServiceInstanceInitializationFlow`
- `CreateServiceInstanceBindingInitializationFlow`
- `DeleteServiceInstanceBindingInitializationFlow`
- `AsyncOperationServiceInstanceInitializationFlow`

The handler method is typically named `initialize(...)`, accepts the corresponding request, and returns `Mono<Void>`.

### Suitable Tasks for Initialization

An initialization flow can handle:

- Recording the request ID or correlation ID into an audit context.
- Recording incoming request metrics by operation type.
- Checking a shared operational precondition before calling the service.
- Attaching trace/log context from framework-authenticated request metadata.
- Enforcing a shared policy used across multiple service methods.
- Creating a processing start timestamp to correlate with completion/error.

For example, suppose a broker wants to record when the platform requests provisioning to measure processing duration:

~~~java
@Bean
CreateServiceInstanceInitializationFlow provisionStartAudit(
        BrokerAuditService auditService) {

    return request -> auditService.recordStarted(
        "PROVISION",
        request.getServiceInstanceId()
    );
}
~~~

This is an illustrative example. `BrokerAuditService` is an application-built service returning `Mono<Void>`.

### Initialization Does Not Replace Domain Validation

An initialization flow should not become the sole place where parameters, quotas, or ownership are validated. Conditions that determine whether a resource may be created must be checked inside the domain service immediately before performing mutating operations.

The reason is that domain services may be invoked by workers, internal jobs, or other paths that bypass the OSB endpoint. If validation lives only in an initialization flow, other call paths could skip those checks.

The request model passed to an initialization flow is read-only input. If you need to construct a normalized command or transform business data, do it inside the application/domain service; do not use event flows as a mechanism to silently mutate requests.

## 5. Completion Flow

A completion flow runs after the service method succeeds and produces a response. The interface receives both the request and the response:

~~~java
Mono<Void> complete(Request request, Response response);
~~~

Concrete interfaces carry the corresponding types, for example:

- `CreateServiceInstanceCompletionFlow`
- `UpdateServiceInstanceCompletionFlow`
- `DeleteServiceInstanceCompletionFlow`
- `AsyncOperationServiceInstanceCompletionFlow`
- `CreateServiceInstanceBindingCompletionFlow`
- `DeleteServiceInstanceBindingCompletionFlow`

### Suitable Tasks for Completion

Completion flows fit auxiliary work after an outcome is produced:

- Recording a success audit event.
- Recording metrics based on the response or operation state.
- Emitting notifications to observability systems.
- Recording the correlation ID and request finish timestamp.
- Updating an aggregate metric that does not govern resource correctness.
- Sending data to reporting or analytics systems.

Example:

~~~java
@Bean
CreateServiceInstanceCompletionFlow provisionCompleted(
        BrokerAuditService auditService) {

    return (request, response) -> auditService.recordCompleted(
        "PROVISION",
        request.getServiceInstanceId()
    );
}
~~~

The example does not need to read the entire response to record the audit entry. When you need a specific response field, check the getters in the model version you are using; the key point is that a completion flow can observe both the request and the generated response.

### Completion Does Not Mean the Backend Has Finished

This is an easy point to misunderstand when the broker supports asynchronous operations.

If `createServiceInstance()` returns a response with `async=true`, the create operation's completion flow runs right after the broker constructs the async-accepted response. It does **not** mean the backend database or cluster is ready.

Example:

1. The platform sends a PUT provision request.
2. The broker saves the instance in `PROVISIONING`, creates an operation, and enqueues a worker.
3. The service method returns a response with `async=true`.
4. The provision request's completion flow runs after that response is constructed.
5. The worker continues calling the provider and may finish several minutes later.

True worker completion must be recorded by the worker/domain workflow, operation store, or internal application events. Never use the HTTP request's completion flow as a substitute for a backend completion callback.

Similarly, the completion flow for `getLastOperation()` runs after the broker handles a polling request and produces a status response. It is not a callback announcing that a background operation just transitioned from `IN_PROGRESS` to `SUCCEEDED`.

## 6. Error Flow

An error flow is invoked when request processing emits an error. The interface receives the request and the error:

~~~java
Mono<Void> error(Request request, Throwable error);
~~~

Specialized interfaces include:

- `CreateServiceInstanceErrorFlow`
- `UpdateServiceInstanceErrorFlow`
- `DeleteServiceInstanceErrorFlow`
- `AsyncOperationServiceInstanceErrorFlow`
- `CreateServiceInstanceBindingErrorFlow`
- `DeleteServiceInstanceBindingErrorFlow`
- `AsyncOperationServiceInstanceBindingErrorFlow`

### Suitable Tasks for Error Flows

An error flow can:

- Record a failure audit entry with the operation and resource ID.
- Record error metrics by request type or exception category.
- Send operational alerts with sensitive information redacted.
- Record trace IDs for finding detailed logs.
- Record a failed preparation step to assist reconciliation.
- Perform safe auxiliary cleanup when that cleanup is independent and idempotent.

Example:

~~~java
@Bean
CreateServiceInstanceErrorFlow provisionFailed(
        BrokerAuditService auditService) {

    return (request, error) -> auditService.recordFailed(
        "PROVISION",
        request.getServiceInstanceId(),
        error.getClass().getSimpleName()
    ).onErrorResume(auditFailure -> {
        // Do not let audit logging failures mask the original provision error.
        return Mono.empty();
    });
}
~~~

The example logs the exception class name instead of the full message to limit leaking provider details or sensitive data. Specific logging formats must comply with the broker's security policy.

### Do Not Turn Errors into Success

An error flow is an error hook, not a mechanism to automatically retry or convert exceptions into success responses. When a flow simply writes an audit entry and completes, the original error from the service method still needs to be handled by the framework through OSB API exception mapping.

If an error flow throws an unhandled error of its own, the secondary error can complicate handling or obscure the root cause. Keep error flows simple, give them appropriate fallbacks, and never let logging or notifications alter business outcomes.

### Background Worker Errors Are a Separate Scope

Once a request has returned `202 Accepted` and a worker runs independently, failures occurring minutes later are outside the original HTTP pipeline. Error flows attached to request event registries do not automatically catch exceptions from workers or message consumers.

Workers must persist operation status, classify backend errors, apply retries/compensation, and update instances themselves. The platform receives the outcome via the `last_operation` endpoint when polling. If hooks are needed for workers, use the application's own event/job mechanism or a dedicated message-processing pipeline.

## 7. Specialized Registries for Service Instances

Four registry groups are commonly used for instances:

### Create Service Instance

`CreateServiceInstanceEventFlowRegistry` coordinates:

- `CreateServiceInstanceInitializationFlow`
- `CreateServiceInstanceCompletionFlow`
- `CreateServiceInstanceErrorFlow`

These flows can record request start, audit accepted/succeeded responses, and log errors when create request handling fails.

### Update Service Instance

`UpdateServiceInstanceEventFlowRegistry` uses three corresponding interfaces:

- `UpdateServiceInstanceInitializationFlow`
- `UpdateServiceInstanceCompletionFlow`
- `UpdateServiceInstanceErrorFlow`

Updates can change plans or parameters. Flows can record old/new plan IDs and outcomes, while validating changes and updating resources remains the responsibility of the domain service.

### Delete Service Instance

`DeleteServiceInstanceEventFlowRegistry` provides hooks around deprovisioning:

- `DeleteServiceInstanceInitializationFlow`
- `DeleteServiceInstanceCompletionFlow`
- `DeleteServiceInstanceErrorFlow`

Initialization can record the deprovision request; completion records the response; error flows record errors. Deleting backend resources, confirming deletion, and keeping tombstones remain part of deprovisioning logic.

### Get Last Operation

`AsyncOperationServiceInstanceEventFlowRegistry` applies to requests querying asynchronous operation status. Its interfaces are:

- `AsyncOperationServiceInstanceInitializationFlow`
- `AsyncOperationServiceInstanceCompletionFlow`
- `AsyncOperationServiceInstanceErrorFlow`

Initialization can record polling metrics; completion records the response state; error flows record errors while reading state. Do not call long-running provider APIs or re-run provisioning inside polling hooks. This endpoint should return status from the operation store quickly, consistently, and repeatably.

## 8. Specialized Registries for Service Bindings

Bindings have a separate lifecycle from service instances and therefore have their own registries.

### Create Binding

`CreateServiceInstanceBindingEventFlowRegistry` uses:

- `CreateServiceInstanceBindingInitializationFlow`
- `CreateServiceInstanceBindingCompletionFlow`
- `CreateServiceInstanceBindingErrorFlow`

Hooks can record the binding ID, instance ID, and bind outcome. Never write passwords, tokens, or full credentials to audit logs.

### Delete Binding

`DeleteServiceInstanceBindingEventFlowRegistry` uses:

- `DeleteServiceInstanceBindingInitializationFlow`
- `DeleteServiceInstanceBindingCompletionFlow`
- `DeleteServiceInstanceBindingErrorFlow`

Hooks record the unbind request and revocation result. Actually revoking users/tokens must be performed by the binding service; an error flow should never delete a binding record while credentials remain active.

### Last Binding Operation

`AsyncOperationServiceInstanceBindingEventFlowRegistry` wraps requests fetching the status of async bind/unbind operations. It follows the same three phases, but with binding-specific request/response types.

The corresponding flow interfaces are:

- `AsyncOperationServiceInstanceBindingInitializationFlow`
- `AsyncOperationServiceInstanceBindingCompletionFlow`
- `AsyncOperationServiceInstanceBindingErrorFlow`

Do not reuse the service instance last-operation registry for service bindings just because the two operations have similar names. Inject the exact concrete registry so the compiler catches mismatched request types.

## 9. Registering Flows as Spring Beans

A straightforward way to configure flows is declaring beans of the flow interface types. Spring Cloud Open Service Broker's auto-configuration detects flow beans and adds them to their corresponding registries.

Example:

~~~java
@Configuration
public class BrokerEventFlowsConfiguration {

    @Bean
    CreateServiceInstanceInitializationFlow createAuditStart(
            BrokerAuditService auditService) {
        return request -> auditService.recordStarted(
            "PROVISION",
            request.getServiceInstanceId()
        );
    }

    @Bean
    CreateServiceInstanceCompletionFlow createAuditSuccess(
            BrokerAuditService auditService) {
        return (request, response) -> auditService.recordCompleted(
            "PROVISION",
            request.getServiceInstanceId()
        );
    }

    @Bean
    CreateServiceInstanceErrorFlow createAuditFailure(
            BrokerAuditService auditService) {
        return (request, error) -> auditService.recordFailed(
            "PROVISION",
            request.getServiceInstanceId(),
            error.getClass().getSimpleName()
        );
    }
}
~~~

Flow interfaces are functional interfaces in the corresponding APIs, so lambdas can be used if the dependency signature allows. If a method signature differs in your version, implement an anonymous class explicitly defining `initialize`, `complete`, or `error`.

Advantages of using beans:

- Flow configuration is separated from business services.
- Dependencies are injected via constructor or method parameters.
- Spring manages lifecycle and dependencies.
- Auto-configuration wires flow beans into the matching registries automatically.
- Individual flows are easy to test independently.

Bean names should clearly describe the operation and phase. Avoid declaring two identical flows due to duplicate configuration imports, which can cause the same audit record to be written twice.

## 10. Registering Flows Directly via `EventFlowRegistry`

If dynamic registration is needed or you prefer centralized per-registry configuration, inject the specialized registry and call its `add` methods.

Conceptual example:

~~~java
@Configuration
public class DirectRegistryConfiguration {

    public DirectRegistryConfiguration(
            CreateServiceInstanceEventFlowRegistry registry,
            BrokerAuditService auditService) {

        registry.addInitializationFlow(request ->
            auditService.recordStarted(
                "PROVISION",
                request.getServiceInstanceId()
            )
        ).subscribe();
    }
}
~~~

In the API, `addInitializationFlow`, `addCompletionFlow`, and `addErrorFlow` return `Mono<Void>`. The example above illustrates one-time registration during application initialization; follow the initialization and subscription lifecycle pattern appropriate for your library version.

Never call `add...Flow()` inside a per-request handler. Registries are usually shared singletons in the application context; adding a flow on every request causes the hook list to grow continuously and causes an action to execute repeatedly.

If multiple flows must be registered, compose the `add` publishers reactively and subscribe once during configuration. Never call `block()` or `subscribe()` inside a flow itself to wait for work; flows must return a publisher for the framework to manage.

## 11. Do Not Accidentally Replace Auto-configuration

Spring Cloud Open Service Broker provides auto-configuration for the registries. The reference documentation notes that you can:

1. Inject a registry and add flows directly.
2. Declare beans for individual flows so the framework discovers them automatically.
3. Declare a new registry bean, though doing so overrides the corresponding auto-configured registry.

Be cautious with the third option. If you declare a custom registry bean, the application must provide the complete list of flows and required configuration itself. A new registry containing only one flow can drop other flow beans or expected auto-configured behavior.

In most cases, use typed flow beans or inject the default registry. Replace a registry only when you have a clear requirement for how flows are collected, stored, or dispatched, and have tested the entire pipeline.

## 12. Reactive Flows and Error Handling

Framework flows use Project Reactor. Methods return `Mono<Void>`, so work executes only when the publisher is subscribed to in the framework pipeline or subscribed to properly during registration.

Example of a flow calling a reactive audit service:

~~~java
@Bean
DeleteServiceInstanceCompletionFlow deleteAudit(
        BrokerAuditService auditService) {

    return (request, response) ->
        auditService.recordCompleted(
            "DEPROVISION",
            request.getServiceInstanceId()
        );
}
~~~

Key principles:

- Return a publisher from the method; never call `block()` inside a flow.
- Avoid calling `subscribe()` manually inside `initialize`, `complete`, or `error`; doing so detaches the task from the pipeline and prevents the framework from awaiting the result.
- Do not perform blocking I/O on the WebFlux event loop.
- Enforce timeouts for external audit/notification systems.
- Use bounded retries for transient errors and only for safe side effects.
- Use idempotency keys for auxiliary events that might be repeated.
- If a flow is non-essential and the auxiliary system fails, explicitly decide whether the request should still proceed.

If an initialization flow enforces a mandatory precondition, its error can prevent the service method from being called. If auditing is strictly best-effort, handle audit errors according to policy rather than letting an audit system outage break provisioning.

Completion flows are also part of the response-handling pipeline. A failure in notifications or analytics should not discard a completed provisioning result. For tasks that must not fail the request, prefer writing to an outbox within the business transaction and delivering notifications in a separate worker.

## 13. Dividing Responsibilities Between Flows and Domain Services

Not all logic belongs in event flows.

| Task | Appropriate place | Reason |
|---|---|---|
| Validating parameters against the plan | Domain/application service | Business precondition for provision/update |
| Checking tenant ownership | Security/domain service | Must apply across all call paths |
| Creating backend resources | Provider adapter/domain workflow | Core operation of the service |
| Persisting operations and state | State store/domain service | Requires transactions and durability |
| Auditing incoming requests | Initialization flow | Shared pre-processing hook |
| Auditing responses | Completion flow | Has access to both request and response |
| Logging pipeline errors | Error flow | Receives request and `Throwable` |
| Retrying background jobs | Worker/job processor | Outside the initial HTTP lifecycle |
| Reconciling backend after timeout | Domain workflow/worker | Requires state and idempotency |
| Non-critical notifications | Completion flow or outbox worker | Chosen based on reliability needs |

A useful rule of thumb: if the broker must guarantee an action so that resources and the state store remain consistent, that action belongs in the domain workflow with transactions, idempotency, and reconciliation. Event flows are best suited for cross-cutting concerns and auxiliary side effects.

## 14. Example Provision Pipeline with All Three Phases

Suppose the platform sends a PostgreSQL provision request:

1. The controller receives the OSB request and the framework builds the request model.
2. The initialization flow records request start and trace ID.
3. `ServiceInstanceService.createServiceInstance()` validates parameters, saves the instance/operation, and initiates provisioning.
4. The service method returns a synchronous response or `async=true`.
5. The completion flow records the generated response.
6. The controller returns the response to the platform.
7. If request processing throws an error, the error flow records the error and the framework maps the exception to an OSB response.
8. If provisioning is asynchronous, the worker continues independently; the worker updates the operation when the backend succeeds or fails.
9. The platform calls `last_operation`; initialization/completion/error flows from `AsyncOperationServiceInstanceEventFlowRegistry` wrap the polling request.

Diagram:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant C as OSB Controller
    participant R as EventFlowRegistry
    participant S as ServiceInstanceService
    participant DB as State Store
    participant W as Worker

    P->>C: PUT service_instances/{id}
    C->>R: Initialization flows
    R-->>C: Mono<Void> completed
    C->>S: createServiceInstance(request)
    S->>DB: Save instance + operation
    S-->>C: Response async=true
    C->>R: Completion flows(request, response)
    R-->>C: Mono<Void> completed
    C-->>P: 202 Accepted
    W->>DB: Load pending operation
    W->>W: Provision backend
    W->>DB: Persist success/failure
    P->>C: GET last_operation
    C->>R: Async initialization flows
    C->>S: getLastOperation(request)
    S->>DB: Read operation state
    S-->>C: Operation response
    C->>R: Async completion flows
    C-->>P: Operation state
~~~

If an error occurs inside the service method, the pipeline executes the corresponding error flow. If the worker fails after `202` has already been returned, the worker updates the operation and the platform receives that status when polling; the original PUT request's error flow does not run retroactively.

## 15. Managing Side Effects and Idempotency

Event flows can be triggered during requests that the platform retries after a timeout or when users repeat operations. Never assume each flow executes only once across the entire business lifecycle.

For example, if a completion flow sends an email every time a create request returns a response, retrying the same instance can send duplicate emails. If an error flow creates a support ticket every time an error is observed, the same request could open multiple tickets.

Design side effects with:

- Correlation IDs or request identities.
- Operation IDs and resource IDs.
- Idempotency keys for notifications or audit events.
- Unique constraints for recorded events.
- An outbox when events must be published reliably.
- Clear, bounded retry policies.
- Sufficient logging for reconciliation without exposing secrets.

For critical auditing, record audit events inside the transaction or outbox alongside the state transition. Completion flows can emit supplementary metrics or notifications, but should never be the sole place recording evidence of a critical resource change.

## 16. Security When Implementing Event Flows

Flows receive the request model and sometimes the response or exception. These objects can contain parameters, context, credentials, or sensitive backend details.

Follow these rules:

- Never serialize entire requests or responses into logs.
- Never log passwords, tokens, private keys, connection URIs containing credentials, or sensitive secret references.
- Log only fields needed for correlation: operation type, verified platform scope, instance/binding ID, and trace ID.
- Redact exception messages coming from providers if they may include endpoints, accounts, or request payloads.
- Never allow event flows to bypass authentication or authorization checks in service methods.
- Restrict permissions of audit/notification clients.
- Never send raw parameters to analytics systems without filtering data first.
- Control retention and read access for audit records.

Error flows require particular caution: a `Throwable` can carry a cause chain, request URLs, provider response bodies, or tokens. Logging the error type name and correlation ID is generally safer than shipping full stack traces to external systems.

## 17. Testing Each Phase

Test flows both in isolation and through integration tests against OSB endpoints.

| Case | How to test | Expected result |
|---|---|---|
| Initialization succeeds | Send a valid request | Hook runs before the service method |
| Initialization fails | Have the hook return an error | Service method is not treated as succeeding |
| Completion succeeds | Service method returns a response | Hook receives the exact request and response |
| Error in service method | Mock service throws an exception | Error flow receives the exact request and error |
| Completion fails | Audit/notification client fails | Behavior matches policy; business outcome preserved if hook is best-effort |
| Error flow fails | Audit backend is down | Secondary failure does not mask root cause by design |
| Multiple flows | Register multiple hooks of the same type | All expected hooks execute |
| Bean discovery | Declare a typed flow bean | Auto-configuration adds it to the matching registry |
| Custom registry | Declare a custom registry bean | Verify required flows are not lost |
| Request retry | Resend the same OSB request | Audits/notifications do not duplicate beyond policy |
| Async create | Accepted response, worker runs later | Completion flow runs after accepted response; worker manages outcome separately |
| Worker fails after `202` | Make provider fail after returning accepted | Operation store transitions to failed; do not expect original HTTP error flow to run |
| Last operation polling | Send GET polling request | Async registry runs around the status-read request |
| Binding create/delete | Send bind and unbind | Correct binding registries are invoked |
| Secret redaction | Use requests containing secrets | No secrets appear in logs/audits |
| Reactive execution | Use `StepVerifier` or `WebTestClient` | Publishers complete properly with no abandoned tasks |

In unit tests, mock the audit service to assert invocation order and arguments. In integration tests, verify OSB responses, invocation counts per flow, and exception mapping. Do not merely verify that the Spring context starts; verify that flows are actually registered and invoked by the registry.

## 18. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Confusing `EventFlowRegistry` with a general-purpose event bus | Wrong abstraction registered and lifecycle misunderstood | Use specialized registries per request type |
| Mixing up instance and binding registries | Flows never run or receive wrong types | Inject the exact concrete registry |
| Putting all provisioning business logic into initialization | Other call paths bypass the logic | Keep business logic in domain services |
| Thinking completion means the backend is ready | Async status marked incorrectly | Distinguish accepted response from worker completion |
| Thinking error flows catch background worker failures | Operations may remain un-updated | Workers must manage their own errors and operation state |
| Calling `subscribe` inside each flow | Tasks detach from pipeline, errors hard to track | Return `Mono` to the framework |
| Calling `block` on the WebFlux event loop | Blocks requests and lowers throughput | Use reactive clients or an appropriate scheduler |
| Registering flows per request | The same hook is added repeatedly | Register once at application initialization |
| Declaring a new registry bean accidentally | Overrides auto-configuration and drops other flows | Use typed flow beans or the default registry |
| Error flow logging raw `Throwable` | Leaks secrets or provider details | Apply redaction and log by correlation |
| Completion flow executing primary business transactions | Difficult to guarantee consistency | Put state changes inside domain transactions/outboxes |
| Auxiliary flow failure breaking requests | Audit/analytics outages disrupt provisioning | Explicitly choose critical vs. best-effort and handle errors |

## 19. Principles to Remember

**EventFlowRegistry** is Spring Cloud Open Service Broker's extension point for attaching reactive flows to the OSB request-processing pipeline. The base class manages three typed flow groups: initialization, completion, and error. Subclass registries define concrete request/response types for provision, update, deprovision, bind, unbind, and last operation.

When implementing in **SPRING_CLOUD_SERVICE_BROKER**, remember:

- Initialization runs before the service method and receives the request.
- Completion runs after the service method produces a response and receives both request and response.
- Error runs when the request pipeline fails and receives the request and `Throwable`.
- Completion of an async response only means the broker constructed an accepted response; it does not confirm the backend job finished.
- Worker failures after HTTP `202` must be written to the operation store by the worker; HTTP error flows do not track workers automatically.
- Use the specialized registry matching the request type.
- Flows can be registered via typed Spring beans or by calling `add...Flow` on the registry.
- Do not create a new registry bean unless intentionally replacing auto-configuration.
- Keep flows reactive, avoiding blocking calls and duplicated side effects.
- Let domain services manage validation, resources, transactions, and lifecycle state.
- Protect requests, responses, and `Throwable` objects from leaking secrets in logs/audits.

When responsibilities are divided properly, event flows make it clean to add auditing, metrics, and shared hooks without cluttering service methods. The broker retains clear provision, update, deprovision, and binding workflows that are testable, recoverable, and consistent in production.

## References

- [Spring Cloud Open Service Broker Reference — Event Registry](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [EventFlowRegistry Javadoc](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/events/EventFlowRegistry.html)
- [CreateServiceInstanceEventFlowRegistry Javadoc](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/events/CreateServiceInstanceEventFlowRegistry.html)
