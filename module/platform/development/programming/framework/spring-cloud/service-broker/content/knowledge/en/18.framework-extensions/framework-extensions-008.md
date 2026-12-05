# Event Flows for Binding Creation, Deletion, and Operation Status Queries

## 1. Event Flows in the Service Binding Lifecycle

A service binding connects a service instance to an application or consumer. When creating a binding, the service broker may issue a username/password, API key, token, certificate, endpoint, or access permissions. When deleting a binding, the broker revokes the corresponding credentials and permissions. If the operation is processed asynchronously, the platform also polls the status query endpoint until the operation completes.

Spring Cloud Open Service Broker provides an *event flow* mechanism to extend three points in request processing:

- **Initialization flow:** runs during request initialization, before the core business logic executes.
- **Completion flow:** runs after the service succeeds and builds a response.
- **Error flow:** runs when request processing encounters an error.

With the `SPRING_CLOUD_SERVICE_BROKER` module, event flows are useful for attaching cross-cutting tasks such as auditing, tracing, metrics, recording correlation IDs, tracking processing time, and updating observability systems. They let you extend the framework's processing flow without stuffing all auxiliary logic into `ServiceInstanceBindingService`.

Event flows are hooks running inside the broker application. They are not a message broker, do not spawn background workers on their own, and do not replace the business logic of issuing credentials, revoking credentials, or querying operation status.

## 2. Three Phases of an Event Flow

Each request type can have up to three flow groups corresponding to three phases:

```mermaid
flowchart TD
    Request[OSB binding request]
    Init[Initialization flows]
    Service[ServiceInstanceBindingService]
    Decision{Service method succeeded?}
    Complete[Completion flows]
    Error[Error flows]
    Response[HTTP response]
    Request --> Init --> Service --> Decision
    Decision -->|Yes| Complete --> Response
    Decision -->|No| Error --> ErrorResponse[Error response]
```

| Phase | Timing | Examples of suitable work |
|---|---|---|
| Initialization | Before invoking create/delete/get-last-operation logic. | Create a trace span, record request start, attach correlation ID, increment start metrics. |
| Completion | After the service method returns a successful response. | Record outcome metrics, audit response status, record processing duration, emit observability events. |
| Error | When the service method or processing pipeline emits an error. | Record error code, measure failure rate, create failure audit entry, trigger threshold alerts. |

Flows receive the OSB request model and, in the completion phase, also receive the response model. Error flows receive the `Throwable`. Each method returns `Mono<Void>` so the framework can compose reactive work into the processing pipeline.

Do not interpret a completion flow as "all asynchronous tasks have completed". For async create/delete binding requests, the service method may return an `async=true` response as soon as the operation is accepted. That request's completion flow only confirms the HTTP request was processed and the response was created; it does not confirm that a worker has finished issuing or revoking credentials.

## 3. Three Event Flow Registries for Bindings

Spring Cloud Open Service Broker 4.4.1 provides three dedicated registries for the binding lifecycle:

| Registry | Tracked request | Purpose |
|---|---|---|
| `CreateServiceInstanceBindingEventFlowRegistry` | `CreateServiceInstanceBindingRequest` | Hooks for binding creation requests. |
| `DeleteServiceInstanceBindingEventFlowRegistry` | `DeleteServiceInstanceBindingRequest` | Hooks for binding deletion requests. |
| `AsyncOperationServiceInstanceBindingEventFlowRegistry` | `GetLastServiceBindingOperationRequest` | Hooks for polling async create/delete status requests. |

Each registry has three corresponding flow types:

- `...InitializationFlow`
- `...CompletionFlow`
- `...ErrorFlow`

Concrete interface names match the request type. For example, create binding has `CreateServiceInstanceBindingInitializationFlow`, `CreateServiceInstanceBindingCompletionFlow`, and `CreateServiceInstanceBindingErrorFlow`. Delete binding and last-operation retrieval also have their own interface sets.

```mermaid
flowchart TB
    Create[PUT service_bindings/{binding_id}]
    Delete[DELETE service_bindings/{binding_id}]
    Poll[GET service_bindings/{binding_id}/last_operation]
    CreateRegistry[CreateServiceInstanceBindingEventFlowRegistry]
    DeleteRegistry[DeleteServiceInstanceBindingEventFlowRegistry]
    AsyncRegistry[AsyncOperationServiceInstanceBindingEventFlowRegistry]
    Create --> CreateRegistry
    Delete --> DeleteRegistry
    Poll --> AsyncRegistry
```

Do not use service-instance registries to register hooks for bindings. For example, `CreateServiceInstanceEventFlowRegistry` tracks instance provisioning, whereas `CreateServiceInstanceBindingEventFlowRegistry` tracks granting access to a specific consumer.

## 4. Event Flows for Creating a Binding

The platform calls `createServiceInstanceBinding()` when an application requests a connection to a service instance. Spring converts the HTTP request into a `CreateServiceInstanceBindingRequest` and invokes the `ServiceInstanceBindingService` implementation.

Create flow interfaces:

| Interface | Method | Data received |
|---|---|---|
| `CreateServiceInstanceBindingInitializationFlow` | `initialize(request)` | `CreateServiceInstanceBindingRequest` |
| `CreateServiceInstanceBindingCompletionFlow` | `complete(request, response)` | Request and `CreateServiceInstanceBindingResponse` |
| `CreateServiceInstanceBindingErrorFlow` | `error(request, throwable)` | Request and the raised error |

### 4.1. Suitable Work in Each Phase

**Initialization** can record the start time, service instance ID, binding ID, platform ID, and trace context. Do not log credentials or full parameters if they may contain sensitive data.

**Completion** can record that the binding was created or that the request was accepted asynchronously. If the response has `async=true`, metrics should distinguish "request accepted" from "binding ready". Final completion state is determined via last-operation polling.

**Error** can record the normalized error code, exception type, and processing duration. Never convert a failed request into success by swallowing the error inside an event flow.

### 4.2. Example of Creating a Flow Bean

Framework event flow interfaces define default methods; therefore, the example uses an anonymous class to override the method:

```java
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.service.events.flows.CreateServiceInstanceBindingInitializationFlow;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Mono;

@Configuration
class CreateBindingEventConfiguration {

    @Bean
    CreateServiceInstanceBindingInitializationFlow createBindingAuditStart(
            BindingAuditService auditService) {
        return new CreateServiceInstanceBindingInitializationFlow() {
            @Override
            public Mono<Void> initialize(CreateServiceInstanceBindingRequest request) {
                return auditService.recordStarted(
                        request.getServiceInstanceId(),
                        request.getBindingId(),
                        request.getPlatformInstanceId());
            }
        };
    }
}
```

`BindingAuditService` is an internal application service. The flow bean returns the audit service's `Mono<Void>` so the work enters the reactive pipeline. Never call `.subscribe()` inside a flow; the framework is responsible for subscribing to the request pipeline.

## 5. Event Flows for Deleting a Binding

When the platform calls `deleteServiceInstanceBinding()`, the broker must revoke the credentials and permissions issued specifically for that binding. Spring converts the request into `DeleteServiceInstanceBindingRequest`.

Delete flow interfaces:

| Interface | Method | Data received |
|---|---|---|
| `DeleteServiceInstanceBindingInitializationFlow` | `initialize(request)` | `DeleteServiceInstanceBindingRequest` |
| `DeleteServiceInstanceBindingCompletionFlow` | `complete(request, response)` | Request and `DeleteServiceInstanceBindingResponse` |
| `DeleteServiceInstanceBindingErrorFlow` | `error(request, throwable)` | Request and the raised error |

Examples of work:

- Initialization: record the revoke request, start a trace span, and save the start timestamp.
- Completion: record that the broker finished handling the request or accepted an asynchronous operation.
- Error: record provider errors, timeouts, or inability to revoke credentials.

Do not put the entire revocation logic inside a completion flow. Credential revocation business logic must live in `deleteServiceInstanceBinding()` or an application service it calls. The completion flow only performs auxiliary work after the service method returns a response.

Example of a failure-recording flow:

```java
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.service.events.flows.DeleteServiceInstanceBindingErrorFlow;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Mono;

@Configuration
class DeleteBindingEventConfiguration {

    @Bean
    DeleteServiceInstanceBindingErrorFlow deleteBindingFailureAudit(
            BindingAuditService auditService) {
        return new DeleteServiceInstanceBindingErrorFlow() {
            @Override
            public Mono<Void> error(
                    DeleteServiceInstanceBindingRequest request, Throwable error) {
                return auditService.recordFailure(
                        request.getServiceInstanceId(),
                        request.getBindingId(),
                        error.getClass().getSimpleName());
            }
        };
    }
}
```

The example logs only a normalized exception class name. Never log `error.getMessage()` directly if the message might contain internal URLs, SQL, credentials, or provider-returned data.

## 6. Event Flows for Querying Operation Status

If binding creation or deletion can return an asynchronous response, the broker must implement `getLastOperation()` on `ServiceInstanceBindingService`. The platform polls the endpoint:

```http
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation
```

Spring maps the request to `GetLastServiceBindingOperationRequest`. The corresponding registry is `AsyncOperationServiceInstanceBindingEventFlowRegistry`.

| Interface | Method | Data received |
|---|---|---|
| `AsyncOperationServiceInstanceBindingInitializationFlow` | `initialize(request)` | `GetLastServiceBindingOperationRequest` |
| `AsyncOperationServiceInstanceBindingCompletionFlow` | `complete(request, response)` | Request and `GetLastServiceBindingOperationResponse` |
| `AsyncOperationServiceInstanceBindingErrorFlow` | `error(request, throwable)` | Request and the raised error |

Example completion flow recording polling status:

```java
import org.springframework.cloud.servicebroker.model.binding.GetLastServiceBindingOperationRequest;
import org.springframework.cloud.servicebroker.model.binding.GetLastServiceBindingOperationResponse;
import org.springframework.cloud.servicebroker.service.events.flows.AsyncOperationServiceInstanceBindingCompletionFlow;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Mono;

@Configuration
class BindingOperationEventConfiguration {

    @Bean
    AsyncOperationServiceInstanceBindingCompletionFlow bindingOperationMetric(
            BindingMetrics metrics) {
        return new AsyncOperationServiceInstanceBindingCompletionFlow() {
            @Override
            public Mono<Void> complete(
                    GetLastServiceBindingOperationRequest request,
                    GetLastServiceBindingOperationResponse response) {
                return metrics.recordPoll(
                        request.getServiceInstanceId(),
                        request.getBindingId(),
                        response.getState());
            }
        };
    }
}
```

`BindingMetrics` is an illustrative internal component. If metric labels have high cardinality, such as binding ID or instance ID, consider recording those IDs in traces/logs instead of using them as metric labels.

## 7. Distinguishing Request Event Flows from Asynchronous Work

Three separate flows must be distinguished:

1. Create/delete binding requests processed by `ServiceInstanceBindingService` and their corresponding event flows.
2. Long-running work such as creating users, issuing tokens, or revoking ACLs performed by the application service/worker and tracked in the operation store.
3. `GET` last-operation requests handled by `getLastOperation()` and `AsyncOperationServiceInstanceBindingEventFlowRegistry`.

```mermaid
sequenceDiagram
    participant P as Platform
    participant C as Broker controller
    participant F as Create binding event flows
    participant S as Binding service
    participant DB as Operation store
    participant W as Background worker
    participant A as Async last-operation flows
    P->>C: PUT service_bindings/{binding_id}
    C->>F: Initialization
    C->>S: createServiceInstanceBinding()
    S->>DB: Save operation IN_PROGRESS
    S-->>C: async=true, operation ID
    C->>F: Completion
    C-->>P: 202 Accepted
    W->>DB: Update operation state
    P->>C: GET .../last_operation
    C->>A: Initialization
    C->>S: getLastOperation()
    S->>DB: Read operation state
    DB-->>S: IN_PROGRESS / SUCCEEDED / FAILED
    S-->>C: Last-operation response
    C->>A: Completion
    C-->>P: State response
```

Event flows are not where operation state is stored. State must be persisted durably in a database or shared store so polling requests hitting another replica can still read it. Event flows only observe and extend each individual request in the pipeline.

For async unbinding, a successful last-operation response must set `deleteOperation(true)` together with `OperationState.SUCCEEDED`; the framework maps that case to HTTP `410 Gone`. The last-operation completion event flow is invoked only after that response is constructed; it does not decide the success state itself.

## 8. Registering Flows as Spring Beans

Spring Cloud Open Service Broker supports two common ways to register event flows.

### 8.1. Declaring Beans for Individual Flows

This fits when you want to keep each hook as an independent component. The framework discovers beans by interface and adds them to the matching registry.

Example bean declared in `@Configuration`:

```java
@Bean
CreateServiceInstanceBindingCompletionFlow createBindingCompletionAudit(
        BindingAuditService auditService) {
    return new CreateServiceInstanceBindingCompletionFlow() {
        @Override
        public Mono<Void> complete(
                CreateServiceInstanceBindingRequest request,
                CreateServiceInstanceBindingResponse response) {
            return auditService.recordAccepted(
                    request.getServiceInstanceId(), request.getBindingId());
        }
    };
}
```

You can declare multiple flows implementing the same interface when responsibilities are independent, such as one flow for auditing and another for metrics. Give beans meaningful names to avoid confusion when inspecting the Spring application context.

### 8.2. Autowiring Registries and Registering Directly

The application can also inject the three registries:

```java
CreateServiceInstanceBindingEventFlowRegistry createRegistry;
DeleteServiceInstanceBindingEventFlowRegistry deleteRegistry;
AsyncOperationServiceInstanceBindingEventFlowRegistry asyncRegistry;
```

Then call `addInitializationFlow()`, `addCompletionFlow()`, or `addErrorFlow()` to register flows. The `add...` methods return `Mono<Void>`, so ensure registration executes during an appropriate initialization lifecycle phase. Never issue scattered `.subscribe()` calls inside request handlers or on every new binding.

### 8.3. Avoiding Accidental Replacement of Auto-configuration

The framework auto-configures the registries and collects flow beans. If the application declares a new bean of the same registry type, that bean can replace the auto-configured registry. When that happens, other flow beans may no longer be registered as expected.

Only create a custom registry bean when you truly want full control over the registry and know exactly which flows must be preserved. For adding auditing, metrics, or tracing, declaring individual flow beans is usually simpler and safer.

## 9. Choosing the Right Work for Each Hook

| Need | Suitable hook | Reason |
|---|---|---|
| Audit incoming request start | Initialization | Request context is available before service processing. |
| Start trace span or attach correlation | Initialization | Covers the main processing duration. |
| Record success response metric | Completion | Response is available to classify outcome. |
| Record async request accepted | Completion | Can read the async flag and operation ID from the response. |
| Audit provider failures | Error | Request and exception are available. |
| Count polling requests | Async initialization/completion | Separates polling from create/delete requests. |
| Track returned operation states | Async completion | Has access to the last-operation response. |
| Log errors reading operation store | Async error | Receives polling request and exception. |

Do not use event flows to:

- Issue credentials in place of `createServiceInstanceBinding()`.
- Revoke credentials in place of `deleteServiceInstanceBinding()`.
- Create or update operation state in place of workers/application services.
- Return HTTP responses directly or alter controller status codes.
- Execute non-idempotent tasks without an operation key.

Business tasks belong in the service/application layer. Event flows only add cross-cutting behavior across requests and should not become a second lifecycle orchestrator.

## 10. Handling Errors Inside Event Flows

Error flows are useful for recording failures, yet an error flow itself can fail. For example, the audit database might be temporarily unavailable at the exact moment a provider rejects credential creation.

Principles:

1. Never let a metric-recording error mask the original business exception.
2. Never throw a new context-free exception when you only meant to record a secondary error.
3. Distinguish failures of the primary operation from failures of telemetry/auditing.
4. Normalize error codes and exception types; avoid putting stack traces or secret details into responses.
5. If auditing must be durable for compliance, design an outbox or durable audit path inside the application service instead of relying solely on a best-effort hook.

Example of safe error recording:

```java
@Override
public Mono<Void> error(
        CreateServiceInstanceBindingRequest request, Throwable error) {
    return auditService.recordFailure(
            request.getServiceInstanceId(),
            request.getBindingId(),
            error.getClass().getSimpleName());
}
```

If the audit service cannot write, the decision to continue or fail the request must follow explicit system policy. Do not blindly convert every audit failure to `Mono.empty()` if auditing is mandatory; likewise, do not let a non-critical telemetry failure discard a binding result.

## 11. Reactive Flows and Execution Order

Event flow interfaces use Reactor `Mono<Void>`. Return a publisher representing the work to complete rather than calling blocking tasks directly on reactive threads.

Example:

```java
@Override
public Mono<Void> initialize(CreateServiceInstanceBindingRequest request) {
    return auditRepository.insertStartedEvent(
            request.getServiceInstanceId(), request.getBindingId());
}
```

If an audit library only offers a blocking API, offload the blocking portion to an appropriate scheduler or isolate it in a dedicated adapter. Never call `block()` inside an event flow, as it can stall the WebFlux event loop.

The registry holds the list of flows and exposes them as a `Flux`. Do not rely on execution order across multiple independent flows if business logic requires strict ordering. If step B must strictly run after step A, combine them inside a single flow or application service with an explicit `then()` chain.

Keep each flow short, reasonably timed out, and fault-tolerant. Avoid calling slow management providers inside completion flows if doing so unnecessarily delays the platform response.

## 12. Idempotency, Concurrency, and Security

Platforms may retry create/delete binding requests after timeouts or connection drops. Event flows may also run multiple times for valid retried requests. Therefore:

- Use `binding_id`, `instance_id`, and `platformInstanceId` as appropriate correlation keys.
- Never assume each request arrives only once.
- Use idempotency keys for audit events or outboxes to prevent uncontrolled duplicate event writes.
- Never issue or revoke credentials inside telemetry flows.
- Never log passwords, API keys, tokens, certificate private keys, or full credentials maps.
- Restrict read access to logs, traces, and audit stores.
- Do not use binding IDs as metric labels if binding counts are large and continuously growing.

Request objects can contain parameters or context sent by the platform. Log only normalized fields needed for operations. `originatingIdentity` or tenant context data can be sensitive; apply corresponding masking and retention policies.

## 13. Testing Event Flows

Tests should cover every registry and phase, while verifying hooks do not alter binding business behavior.

| Case | Expected verification |
|---|---|
| Create binding succeeds | Initialization and completion flows are called with the right request/response. |
| Create binding fails | Error flow receives the right request and exception. |
| Delete binding succeeds | Delete initialization/completion flows are invoked. |
| Delete binding fails | Delete error flow records the appropriate failure. |
| Create returns async | Completion flow records request accepted; does not mark credentials ready prematurely. |
| Delete returns async | Completion flow distinguishes accepted from revocation completed. |
| Poll last operation | Async initialization/completion flows receive the right request and response. |
| Poll last operation fails | Async error flow is invoked. |
| Multiple flows of same type | Each flow is registered and executed per configuration; no reliance on unguaranteed ordering. |
| Audit service fails | Pipeline behavior follows the chosen audit error policy. |
| Broker restart | Event flow beans are re-configured; operation state is still read from persistence. |
| Secret protection | No credentials appear in logs, metrics, or descriptions. |

Unit tests can invoke flow methods directly with builder-constructed request/response models. Integration tests should send HTTP requests through the auto-configured controller to verify the framework actually uses the registry.

Example initialization flow test:

```java
StepVerifier.create(flow.initialize(request))
        .verifyComplete();

verify(auditService).recordStarted(
        request.getServiceInstanceId(), request.getBindingId(),
        request.getPlatformInstanceId());
```

The example above assumes Reactor Test and Mockito. Verify both side effects and publisher completion; checking only that a method was called is not enough to prove the reactive operation finished.

## 14. Common Design Mistakes

- **Using the wrong registry:** registering create/delete binding hooks into service-instance registries. Use the registries with `Binding` in their names.
- **Confusing completion with async completion:** completion of a DELETE request may only mean the broker returned `202`; final revocation status is observed in last-operation flows.
- **Putting core business logic inside event flows:** scatters credential issuance/revocation and makes testing difficult. Keep business logic in `ServiceInstanceBindingService` and application services.
- **Creating unnecessary custom registries:** can replace auto-configuration and drop other flow beans. Prefer declaring dedicated flow beans.
- **Calling `subscribe()` arbitrarily:** creates detached work outside the pipeline, making errors and lifecycles hard to control. Return `Mono<Void>` for the framework to orchestrate.
- **Relying on ordering across multiple flows:** flows in a registry are merged into a `Flux`; when ordering matters, combine logic in a single clear flow.
- **Logging secrets in audits:** can leak credentials through logs or monitoring tools. Log only IDs and normalized status codes.
- **Not testing error flows:** leaves provider errors unrecorded or lets audit failures break request behavior.

## 15. Implementation Checklist

1. Use `CreateServiceInstanceBindingEventFlowRegistry` for create.
2. Use `DeleteServiceInstanceBindingEventFlowRegistry` for delete.
3. Use `AsyncOperationServiceInstanceBindingEventFlowRegistry` for last-operation polling.
4. Select initialization, completion, and error hooks matching the exact stage to extend.
5. Keep credential issuance/revocation logic inside `ServiceInstanceBindingService` or application services.
6. Return `Mono<Void>` and never call `block()` or `subscribe()` outside the pipeline.
7. Register individual flow beans when only adding specific hooks.
8. Only create custom registry beans when intentionally replacing auto-configuration.
9. Keep durable operation state separate from event flows.
10. Design auditing, metrics, and tracing with idempotency, masking, and retention.
11. Test success, error, async accepted, last operation, and multi-replica scenarios.
12. Monitor flow duration, flow errors, polling counts, and operation latency.

## 16. Principles to Remember

- Event flows are reactive hooks for the initialization, completion, and error phases of binding requests.
- Create, delete, and last-operation polling have three dedicated registries.
- `CreateServiceInstanceBindingEventFlowRegistry` tracks binding creation.
- `DeleteServiceInstanceBindingEventFlowRegistry` tracks binding deletion.
- `AsyncOperationServiceInstanceBindingEventFlowRegistry` tracks async operation status queries.
- Each flow receives the corresponding request model; completion also receives the response, and error receives the `Throwable`.
- Event flows do not replace service methods or background workers that issue or revoke credentials.
- Flow beans are auto-discovered by the framework; custom registries can replace auto-configuration.
- Use reactive pipelines, idempotency, and masking so event flows remain safe across multi-replica deployments.

## References

- [Spring Cloud Open Service Broker 4.4.1 – Service Binding Event Flow Configuration](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#service-binding-event-flow-configuration): how to autowire registries, register flow beans, and configure create/delete/last-operation.
- [CreateServiceInstanceBindingEventFlowRegistry – API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/events/CreateServiceInstanceBindingEventFlowRegistry.html): registry for create binding and its three flow groups.
- [DeleteServiceInstanceBindingEventFlowRegistry – API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/events/DeleteServiceInstanceBindingEventFlowRegistry.html): registry for delete binding.
- [AsyncOperationServiceInstanceBindingEventFlowRegistry – API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/events/AsyncOperationServiceInstanceBindingEventFlowRegistry.html): registry for polling binding last operations.
- [EventFlowRegistry – API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/events/EventFlowRegistry.html): the `addInitializationFlow`, `addCompletionFlow`, and `addErrorFlow` methods.
- [Open Service Broker API v2.17](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md): contract for create binding, delete binding, and last-operation polling.
