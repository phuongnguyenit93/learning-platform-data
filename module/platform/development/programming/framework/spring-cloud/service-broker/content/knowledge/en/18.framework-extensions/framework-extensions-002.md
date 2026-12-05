# Reactor Mono in the Framework's Service Interfaces

Spring Cloud Open Service Broker uses Reactor to represent the results of service broker operations as publishers. Many of the framework's service interfaces accept a request model and return a type such as `Mono` containing a response model. This allows the application to compose state store reads, permission checks, cloud provider calls, and asynchronous operation handling without holding an HTTP request thread for the entire duration of I/O waiting.

With the `SPRING_CLOUD_SERVICE_BROKER` module, `Mono` is the contract between the broker's business logic and the OSB framework. Handlers should return a publisher describing all the work to be performed; the framework subscribes to execute it and converts the result into an HTTP response. Understanding how `Mono` emits a value, completes empty, emits an error, retries, and handles cancellation helps prevent creating resources twice, returning incomplete responses, or leaving tasks running out of control.

## 1. What `Mono` Is in Service Interfaces

`Mono` is a Reactor Publisher that emits at most one element and then terminates. A `Mono` publisher can:

- Emit exactly one response and then complete.
- Complete without emitting a response.
- Emit an error and then terminate.
- Emit nothing for a period of time until the data source completes.

A service interface can represent its result with a type such as:

~~~java
public interface ExampleService {
    Mono<ExampleResponse> handle(ExampleRequest request);
}
~~~

In Spring Cloud Open Service Broker, the extension points for service instances, service bindings, and last operation use reactive return types corresponding to the framework's models. Exact method names, parameters, and response types must match the dependency version used by the application; the general rule is to return a `Mono` of the response rather than constructing an HTTP response directly inside the service implementation.

`Mono` is not a thread, nor does it automatically create a new thread. It is a description of a processing pipeline. Execution typically begins when a subscriber subscribes. A scheduler is only involved when the pipeline explicitly asks to shift execution to that scheduler, such as calling a blocking API on `boundedElastic`.

## 2. Three Outcomes to Distinguish: Value, Empty, and Error

The three `Mono` outcomes carry distinct meanings:

| Outcome | Meaning in the application | Common usage |
|---|---|---|
| A value | The operation produced a valid response | Returning `CreateServiceInstanceResponse` or a binding response |
| Empty completion | There is no element to return | Optional lookups or flows explicitly designed to have no body |
| Error | The operation cannot complete according to contract | Instance not found, validation failure, backend error, or conflict |

Do not treat `Mono.empty()` as a generic way to signal "not found". For operations that require a response, completing empty can leave the framework with no body when the caller expects a response model. When an instance or binding does not exist, emit an appropriate domain/framework exception so the OSB adapter maps it to the contract-compliant HTTP response.

Conversely, do not emit an exception merely because an optional field has no value. For example, a dashboard URL may not be configured; the response mapper can omit the optional field while still returning a complete response.

## 3. `Mono` Is Typically Lazy and Executes on Subscription

Reactor operators generally build a pipeline without running the work immediately. For example:

~~~java
Mono<String> result = Mono.fromSupplier(() -> {
    System.out.println("Reading configuration");
    return "ready";
});
~~~

When the `result` variable is created, the supplier has not been called yet. The supplier executes only when a subscriber subscribes. This property allows the framework to control when execution begins and compose multiple steps into one pipeline.

The `defer` operator delays even the creation of the publisher:

~~~java
Mono<ProvisionCommand> command =
        Mono.defer(() -> Mono.just(requestMapper.toCommand(request)));
~~~

`defer` is useful when publisher creation or context reading must happen at subscription time. It also guarantees that each subscription invokes the supplier again. Therefore, if a pipeline contains side effects such as resource provisioning, multiple subscriptions may execute the work multiple times. Combine idempotency with durable state transitions; do not rely on the assumption that a `Mono` will only ever be subscribed to once.

Do not arbitrarily use `cache` to "prevent running twice". Caching can retain results and alter error semantics, lifetimes, or per-caller data. For operations that mutate resources, deduplication mechanisms must live in the application service and state store.

## 4. `map` and `flatMap`

Two operators frequently used in service implementations:

- `map` transforms one value into another via a synchronous transformation.
- `flatMap` transforms one value into another publisher and flattens that publisher into the pipeline.

Example of `map` to convert a domain result into a response:

~~~java
Mono<CreateServiceInstanceResponse> response =
        provisionService.provision(command)
                .map(responseMapper::toResponse);
~~~

Example of `flatMap` when the next step needs to call a repository or backend client returning a `Mono`:

~~~java
Mono<ServiceInstance> instance =
        instanceRepository.findById(instanceId)
                .flatMap(record ->
                        backendClient.inspect(record.resourceId())
                                .map(snapshot -> mapper.merge(record, snapshot)));
~~~

If you use `map` with a function that returns a `Mono`, the result becomes `Mono<Mono<T>>`. When chaining asynchronous work, use `flatMap` to avoid nested publishers.

Do not put blocking side effects or long-running operations inside `map` just for shorter syntax. `map` should be reserved for fast transformations that do not wait on the network and do not block the event loop.

## 5. Chaining Multiple Sequential Processing Steps

A provision request typically needs to:

1. Convert the OSB request into an internal command.
2. Authenticate the caller and resolve the tenant.
3. Look up the service definition/plan.
4. Validate parameters and entitlement.
5. Reserve quota and record the operation.
6. Call the backend or enqueue the work for a worker.
7. Convert the result into a response.

Steps with data dependencies should be chained with `flatMap` or `then`:

~~~java
public Mono<CreateServiceInstanceResponse> create(
        CreateServiceInstanceRequest request) {

    return Mono.defer(() -> {
        ProvisionCommand command = requestMapper.toCommand(request);

        return tenantResolver.resolve(request)
                .flatMap(tenant -> catalogService.findPlan(
                        command.serviceId(), command.planId())
                        .flatMap(plan -> validator.validate(
                                command, tenant, plan)
                                .then(provisionService.provision(
                                        command, tenant, plan))))
                .map(responseMapper::toResponse);
    });
}
~~~

This is an architectural example; the model and method names belong to the illustrative application. The key point is that each step runs only after the previous step's publisher emits a result or completes according to its defined semantics.

`then` is used when you only need to wait for a publisher to complete and discard its value. For example, a validator can return `Mono<Void>`; once validation completes, the pipeline proceeds to provisioning. If the validator emits an error, the provisioning step will not run.

~~~java
validator.validate(command)
        .then(quotaService.reserve(command))
        .flatMap(reservation -> operationService.start(reservation));
~~~

If the preceding publisher completes empty, `then` still continues with the subsequent publisher. This is useful for `Mono<Void>`, but be careful if the preceding publisher was expected to emit a value; in that case, use `switchIfEmpty` to turn a missing value into a meaningful error.

## 6. Combining Independent Tasks

Some independent checks can run concurrently. For example, the broker may need to read a feature policy and a quota snapshot, neither of which depends on the other's result:

~~~java
Mono<FeaturePolicy> policy = policyClient.loadPolicy(tenantId);
Mono<QuotaSnapshot> quota = quotaClient.loadQuota(tenantId);

return Mono.zip(policy, quota)
        .flatMap(tuple -> validator.validate(
                command, tuple.getT1(), tuple.getT2()));
~~~

Run tasks concurrently only when they are truly independent and the backend can handle concurrent load. Do not use `zip` to execute two commands that mutate the same resource if their ordering matters.

`Mono.zip` requires each source to emit a value. If one source completes empty, `zip` can complete without producing a tuple and subsequent steps will not run. If a source is `Mono<Void>`, use `Mono.when` for independent side effects or convert the result into a valued marker before zipping.

~~~java
return Mono.when(auditService.recordRequest(command),
                 metricsService.recordAccepted(command))
        .then(operationService.start(command));
~~~

Audit/metrics should not break the business operation if they are designed as best-effort; in that case handle their errors separately, and never silently swallow errors from required steps like reservation or authorization.

## 7. Implementing Service Interfaces Reactively

A service instance handler should orchestrate the use case and return a publisher to the framework:

~~~java
@Override
public Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request) {

    return Mono.defer(() -> {
        ProvisionCommand command = requestMapper.toCommand(request);

        return provisionApplicationService.execute(command)
                .map(responseMapper::toCreateResponse);
    });
}
~~~

For bindings, the structure is similar:

~~~java
@Override
public Mono<CreateServiceInstanceBindingResponse>
createServiceInstanceBinding(CreateServiceInstanceBindingRequest request) {

    return Mono.defer(() -> {
        CreateBindingCommand command = bindingRequestMapper.toCommand(request);

        return bindingApplicationService.create(command)
                .map(bindingResponseMapper::toResponse);
    });
}
~~~

The signatures above illustrate the typical extension point style. Verify the exact interface and generic response types in your project's Spring Cloud Open Service Broker version. Handlers should not contain all policies, SQL, or SDK calls; the application service orchestrates business logic, repositories manage state, adapters communicate with infrastructure, and mappers build responses.

## 8. `Mono` for OSB Asynchronous Operations

The `Mono` returning an HTTP response and an OSB asynchronous operation are two distinct layers:

- `Mono` represents handling the request and producing the HTTP response.
- The OSB operation represents business work that can continue after the HTTP request has finished.

If provisioning completes quickly, the handler can return a `Mono` containing a success response once the resource is confirmed.

If provisioning takes a long time and the platform sends `accepts_incomplete=true`, the broker typically persists an operation record, transitions the instance state to provisioning, and returns an accepted response containing the operation key. An independent worker continues the work. The HTTP request's `Mono` can complete as soon as the accepted response is created; it does not need to stay alive for the entire provisioning duration.

~~~java
public Mono<CreateServiceInstanceResponse> create(
        ProvisionCommand command) {

    return operationService.accept(command)
            .map(accepted -> responseMapper.toAcceptedResponse(accepted));
}
~~~

The worker processes the operation through a separate pipeline, reading the operation from the state store, performing checkpoints, calling the backend, and writing the terminal result. Do not tie the entire provisioning process to the HTTP subscription and expect the work to survive when the client disconnects or a gateway times out.

## 9. Error Handling with `onErrorMap` and `onErrorResume`

Reactor propagates errors through the pipeline as a terminal signal. When a step emits an error, subsequent steps do not run until an error-recovery or error-replacement operator is encountered.

`onErrorMap` transforms the exception type:

~~~java
return backendClient.createDatabase(command)
        .onErrorMap(BackendQuotaException.class,
                error -> new ServiceQuotaExceededException());
~~~

`onErrorResume` selects an alternative publisher:

~~~java
return catalogRepository.findPlan(serviceId, planId)
        .switchIfEmpty(Mono.error(new UnknownPlanException()))
        .onErrorResume(CatalogTemporarilyUnavailableException.class,
                error -> Mono.error(new DependencyUnavailableException()));
~~~

Do not use `onErrorResume` on a generic `Exception` to return a default success response. Doing so can turn authorization, validation, or backend errors into false successes. Only recover from well-defined error types that have a safe fallback behavior.

Do not let raw exceptions or stack traces leak into OSB responses. Keep the underlying cause in controlled internal logs and map it to a domain/framework exception with a standardized public message.

## 10. `switchIfEmpty` and Not-Found Cases

A repository may return `Mono.empty()` when no record exists:

~~~java
return instanceRepository.findById(instanceId)
        .switchIfEmpty(Mono.error(new ServiceInstanceNotFoundException()))
        .flatMap(instance -> operationService.inspect(instance));
~~~

`switchIfEmpty` runs the fallback publisher only when the source completes without emitting a value. It does not catch database errors; connection failures still travel along the error channel.

This helps distinguish three situations:

- Instance does not exist: domain not-found error.
- Cannot read state store: dependency error.
- Instance exists without an optional field: return a response with that field omitted or null according to the schema.

If a repository returns `Mono<Void>`, the presence of a value cannot be used to determine whether a record exists; use a separate query API or return a meaningful result type.

## 11. Do Not Subscribe Manually Inside a Service Handler

A serious mistake is calling `subscribe()` directly inside a service interface method:

~~~java
// Do not do this
public Mono<CreateServiceInstanceResponse> create(
        ProvisionCommand command) {

    backendClient.createDatabase(command).subscribe();
    return Mono.just(responseMapper.accepted());
}
~~~

The code above detaches the side effect from the framework-managed pipeline. The framework may receive the accepted response before the backend completes; backend errors are no longer connected to the request; cancellation and tracing can no longer track that work. If asynchronous processing is needed, persist an operation/outbox record and let an independent worker execute it.

Similarly, never call `block()`, `toFuture().join()`, or `sleep` inside a reactive handler. Those operations block threads and can exhaust the event loop, degrading throughput across the entire broker.

Return the publisher instead:

~~~java
return backendClient.createDatabase(command)
        .map(responseMapper::toCreateResponse);
~~~

The framework subscribes according to the request lifecycle. The application does not need to create its own subscription to trigger the pipeline.

## 12. Integrating Blocking Libraries

Not every library a broker uses is reactive. JPA/JDBC, some cloud SDKs, and file I/O can block. Do not invoke them directly on the event loop.

For an independent blocking task:

~~~java
return Mono.fromCallable(() -> jdbcRepository.loadInstance(instanceId))
        .subscribeOn(Schedulers.boundedElastic())
        .flatMap(instance -> backendClient.inspect(instance.resourceId()));
~~~

`fromCallable` defers invocation until subscription; `subscribeOn` shifts execution of the blocking source onto `boundedElastic`. Do not use the `parallel` scheduler for blocking I/O.

If multiple JDBC/JPA statements must share a single transaction, keep the entire blocking transaction inside one offloaded boundary as a single unit. Do not split individual repository calls across different schedulers and expect a thread-bound transaction to persist.

With R2DBC and `ReactiveTransactionManager`, you can use `TransactionalOperator` to wrap the publisher:

~~~java
return transactionalOperator.transactional(
        instanceRepository.save(instance)
                .then(operationRepository.save(operation))
                .then(outboxRepository.save(event)));
~~~

Do not assume imperative `@Transactional` automatically provides reactive transactions for arbitrary publishers. Choose a transaction manager compatible with your persistence technology and keep transaction boundaries explicit.

## 13. Timeouts and Retries

Backend calls can hang or return transient errors. `timeout` sets a time limit on a publisher:

~~~java
return backendClient.inspect(resourceId)
        .timeout(Duration.ofSeconds(5));
~~~

A timeout does not prove the backend failed to execute the side effect. For example, a database creation command may have succeeded at the provider while the response was lost. Before retrying, the broker must use an idempotency key or query the resource by ownership metadata to determine the actual outcome.

Retries apply only to classified transient errors:

~~~java
return backendClient.inspect(resourceId)
        .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
                .filter(this::isTransientFailure));
~~~

Do not automatically retry validation, authorization, or quota-exceeded errors. Do not retry resource creation or deletion commands unless the adapter is idempotent. Bound the retry count, use backoff with jitter, and record attempts in the operation state for long-running workflows.

## 14. Cancellation and Tasks with Side Effects

A reactive stream can be canceled when an HTTP client disconnects, a gateway timeout occurs, or a downstream subscriber no longer needs the result. Cancellation is a signal to stop the subscription; it does not guarantee that a command already sent to a cloud provider is canceled.

Therefore:

- For pure read operations, cancellation can usually stop unnecessary work.
- For write operations, track when the side effect was dispatched and what state needs reconciliation.
- For OSB async operations, persist the operation durably and hand it off to a worker; ending the HTTP subscription must not delete the operation.
- Do not use `doFinally` under the assumption that every cancellation means the backend rolled back.

If a pipeline creates resources directly during the request, implement compensation/reconciliation for cases where the client disconnects after the backend accepted the command but before the broker persisted state.

## 15. Reactor Context and Per-Request Information

In a reactive application, do not rely on `ThreadLocal` to pass per-request data across steps that may run on different threads. Reactor `Context` is the appropriate place to carry metadata such as correlation IDs or security context through a pipeline.

Illustrative example:

~~~java
return provisionService.provision(command)
        .contextWrite(context -> context.put("correlationId", correlationId));
~~~

Operators can switch execution between schedulers; `ThreadLocal` or MDC will not automatically preserve values as expected unless context propagation is configured. Do not store credentials or sensitive data in `Context` merely because it is convenient to access.

With reactive Spring Security, use the framework's Reactor `Context` mechanism to read `Authentication`. Do not read `SecurityContext` from an imperative `ThreadLocal` inside a reactive pipeline.

Correlation IDs should be included in logs and traces to link the request handler with the operation/worker. When handing off to a background worker, store the correlation ID in the operation record or event, because the HTTP request's Reactor `Context` does not carry over automatically into the worker's new subscription.

## 16. Designing Response Mappers and Domain Services

Avoid coupling domain services directly to HTTP response models whenever possible. A layered structure:

| Component | Responsibility |
|---|---|
| OSB service interface implementation | Receives request model and returns a `Mono` response |
| Request mapper | Converts framework requests into internal commands |
| Application service | Orchestrates validation, authorization, state, and operations |
| Domain service | Enforces plan, binding, quota, and lifecycle rules |
| Repository/client port | Declares needs for reading/writing state or calling providers |
| Infrastructure adapter | Implements persistence and cloud API calls |
| Response mapper | Converts application results into Spring Cloud OSB models |

Example:

~~~java
@Override
public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
        DeleteServiceInstanceRequest request) {

    return Mono.defer(() -> {
        DeprovisionCommand command = requestMapper.toCommand(request);

        return deprovisionApplicationService.execute(command)
                .map(responseMapper::toDeleteResponse);
    });
}
~~~

If deprovisioning is accepted asynchronously, the application service returns an accepted result containing an operation ID. The response mapper converts that result into the framework's response model. A worker continues the workflow outside the handler's subscription.

## 17. Testing `Mono` with `StepVerifier`

You do not need to subscribe manually to test a pipeline. Reactor Test provides `StepVerifier` to assert signals in order:

~~~java
StepVerifier.create(service.createServiceInstance(request))
        .assertNext(response -> {
            assertThat(response).isNotNull();
        })
        .verifyComplete();
~~~

Testing an error case:

~~~java
StepVerifier.create(service.createServiceInstance(invalidRequest))
        .expectErrorMatches(error ->
                error instanceof InvalidServiceParametersException)
        .verify();
~~~

Testing an empty case:

~~~java
StepVerifier.create(optionalLookup.findDashboardUrl(instanceId))
        .verifyComplete();
~~~

Use empty only when the use case's contract permits no value. For service interfaces that require a response, tests should verify that the publisher emits the expected response or an explicit error.

Cases to test:

- The publisher emits exactly one response and completes.
- Validation errors do not invoke the backend.
- An empty repository result is converted into a not-found error in required use cases.
- Backend errors are mapped to the expected domain/framework exception types.
- Retries occur only for transient failures and respect the maximum attempt limit.
- Timeouts after a side effect trigger reconciliation rather than creating duplicate resources.
- Cancellation does not lose durably persisted operations.
- Two subscriptions or two retried requests do not create two logical resources.
- Blocking adapters run on `boundedElastic` without blocking the event loop.

For time-dependent timeout/retry tests, use Reactor Test virtual time to avoid real-time waits. At the HTTP boundary, use `WebTestClient` to verify the framework maps response models and exceptions into the expected OSB HTTP statuses and bodies.

## 18. Observing and Operating Reactive Pipelines

Metrics to monitor:

- In-flight request count and handler completion latency.
- Ratios of `Mono` empty, success, and error outcomes per use case.
- Counts of timeouts, retries, and backend dependency failures.
- Latency of repositories and provider clients.
- Counts of accepted, running, and terminal operations.
- Counts of cancellations and tasks requiring post-cancellation reconciliation.
- `boundedElastic` utilization and queued blocking tasks.
- Transaction error or optimistic locking conflict counts.

Do not use instance ID, binding ID, tenant ID, or operation ID as metric labels with unbounded cardinality. Use bounded-cardinality metric tags such as operation type, outcome, and dependency name; specific identifiers can be recorded in controlled logs and traces.

When logging errors, do not dump full request bodies if parameters may contain passwords, tokens, or private information. Log the correlation ID, operation ID, standardized error code, and dependency name to aid investigation.

## 19. Common Mistakes

- Calling `subscribe` inside a service interface and returning a different `Mono` to the framework.
- Calling `block` or `join` on the event loop.
- Using `map` with a function that returns a `Mono`, causing nested publishers.
- Using `Mono.empty` to signal that an instance does not exist.
- Swallowing all exceptions with `onErrorResume` and returning a success response.
- Retrying resource creation commands without idempotency.
- Assuming a timeout means the backend did not execute the side effect.
- Keeping long-running provisioning inside the HTTP subscription instead of using durable operations/workers.
- Running blocking JPA/JDBC directly on the event loop.
- Splitting statements within the same blocking transaction across multiple schedulers.
- Relying on `ThreadLocal` to pass context across all schedulers.
- Assuming cancellation automatically rolls back side effects at the cloud provider.
- Writing tests with manual `subscribe` calls without verifying signals and completion.

## Conclusion

`Mono` is the reactive contract for a single result in Spring Cloud Open Service Broker's service interfaces. Handlers should build a composable pipeline, return the publisher to the framework, and let application services coordinate validation, state transitions, operations, and adapters. `map` is for synchronous transformations; `flatMap` chains asynchronous steps; `switchIfEmpty` distinguishes missing data; error operators map errors deliberately. Never call `subscribe` or `block` inside handlers, never run blocking libraries on the event loop, and never treat cancellation or timeout as a rollback. For long-running work, persist an OSB operation durably and hand it off to a worker. Combining `StepVerifier`, idempotency, and observability keeps `Mono` semantics intact even when backends fail, requests retry, or clients disconnect.
