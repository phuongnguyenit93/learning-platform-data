# Registering Flows via Registries or Event Flow Beans

Spring Cloud Open Service Broker allows extending service instance and service binding processing workflows with event flows. Rather than placing all auxiliary logic inside `ServiceInstanceService` or `ServiceInstanceBindingService`, the application can register flows that run at well-defined stages: before request processing, after successful processing, or when an error occurs.

There are two primary ways to register them: inject a framework-configured registry and add flows directly, or declare each flow as a Spring bean. The framework automatically detects these beans and adds them to the corresponding registry. The second approach is generally easier to read, easier to test, and fits Spring Boot configuration naturally; the first is useful when conditional registration or programmatic registry customization is needed.

In the **SPRING_CLOUD_SERVICE_BROKER** module, event flows can be used for policy checks, auditing, attaching correlation metadata, emitting metrics, synchronizing secondary state, or performing post-processing tasks. This lesson explains registry structure, flow types, configuration with both approaches, extending service instances and bindings, and key considerations around reactive execution, errors, execution order, and testing.

## 1. Event Flows Are a Framework Extension Point

A service broker receives OSB API requests and routes them to service implementations. For example, provision requests enter `createServiceInstance()`, and bind requests enter `createServiceInstanceBinding()`. These methods remain the place where primary business logic lives: validating requests, calling providers, persisting state, and building responses.

Event flows add auxiliary steps around that process. The framework supplies registries and wrappers to run registered flows at each stage of a request.

An event flow does not replace `ServiceInstanceService` or `ServiceInstanceBindingService`. If the broker needs to create a database, provision a user, or reclaim a resource, that business work must still happen inside the service implementation or a coordinator invoked by the service. Event flows fit extension logic with clear boundaries, such as:

- Checking policies before starting an operation.
- Recording audit events when an operation succeeds or fails.
- Emitting metrics or trace annotations.
- Recording correlation IDs and operational metadata.
- Updating tracking or notification systems.
- Running supplementary checks that compose into the reactive pipeline.

Do not turn flows into the home for an entire provisioning workflow. When logic involves multiple steps, separate transactions, or recovery after restarts, place it in a dedicated service/coordinator and let the flow call a clean API.

## 2. The Three Phases of an Event Flow

Each operation type can have three flow groups:

| Flow group | Timing | Main parameters | Common purpose |
|---|---|---|---|
| Initialization flow | Before the service processes the request | Request | Policy checks, context preparation, recording start |
| Completion flow | After the service succeeds | Request and response | Success auditing, metrics, metadata synchronization |
| Error flow | When processing encounters an error | Request and `Throwable` | Error logging, alerting, storing recovery details |

Flow interfaces return Reactor `Mono<Void>`. This allows the framework to compose them into the reactive pipeline and await flow completion using its execution mechanism.

Conceptual flow:

~~~mermaid
flowchart TD
    Request["OSB API request"] --> Init["Initialization flows"]
    Init --> Service["Service implementation"]
    Service -->|Success| Completion["Completion flows"]
    Service -->|Error| Error["Error flows"]
    Completion --> Response["Return response"]
    Error --> Failure["Propagate operation failure"]
~~~

Initialization flows suit pre-business checks. Completion flows receive both request and response so they can record the outcome. Error flows receive the `Throwable` to classify errors and persist needed context.

Flows should not construct OSB responses in place of the service implementation. Completion flows mainly handle post-processing; if business logic or responses need to change, do so inside the service implementation using the framework-supported APIs.

## 3. Available Registries

The framework provides dedicated registries per operation type. Each registry manages the corresponding initialization, completion, and error flows.

| Operation | Registry |
|---|---|
| Create service instance | `CreateServiceInstanceEventFlowRegistry` |
| Update service instance | `UpdateServiceInstanceEventFlowRegistry` |
| Delete service instance | `DeleteServiceInstanceEventFlowRegistry` |
| Query instance last operation | `AsyncOperationServiceInstanceEventFlowRegistry` |
| Create service binding | `CreateServiceInstanceBindingEventFlowRegistry` |
| Delete service binding | `DeleteServiceInstanceBindingEventFlowRegistry` |
| Query binding last operation | `AsyncOperationServiceInstanceBindingEventFlowRegistry` |

For instance, `CreateServiceInstanceEventFlowRegistry` only accepts flows meant for creating instances. Do not register a `CreateServiceInstanceBindingInitializationFlow` into the instance-creation registry; the two interface families have different request types and lifecycles.

A registry provides the methods:

- `addInitializationFlow(...)`
- `addCompletionFlow(...)`
- `addErrorFlow(...)`

The flow-addition methods return `Mono<Void>`. Registries also expose methods returning matching flows for a request and response as `Flux<Void>` for the framework to execute.

The framework auto-configures default registries when the application uses the Spring Cloud Open Service Broker starter and appropriate Spring Boot configuration. Thus, you normally only need to inject a registry or declare flow beans; there is no need to instantiate a new registry manually.

## 4. Approach 1: Injecting a Registry and Registering Flows Directly

This approach fits when you want to register flows programmatically, such as choosing flows based on configuration or centralizing registration in a single configuration class.

Example registering three flows for service instance creation:

~~~java
@Configuration
public class InstanceFlowRegistryConfiguration {

    @Bean
    ApplicationRunner registerCreateInstanceFlows(
            CreateServiceInstanceEventFlowRegistry registry,
            ProvisionPolicy provisionPolicy,
            BrokerAuditService auditService) {

        return args -> registry
            .addInitializationFlow(
                new CreateServiceInstanceInitializationFlow() {
                    @Override
                    public Mono<Void> initialize(
                            CreateServiceInstanceRequest request) {
                        return provisionPolicy.validate(request);
                    }
                })
            .then(registry.addCompletionFlow(
                new CreateServiceInstanceCompletionFlow() {
                    @Override
                    public Mono<Void> complete(
                            CreateServiceInstanceRequest request,
                            CreateServiceInstanceResponse response) {
                        return auditService.recordProvisionAccepted(
                            request, response);
                    }
                }))
            .then(registry.addErrorFlow(
                new CreateServiceInstanceErrorFlow() {
                    @Override
                    public Mono<Void> error(
                            CreateServiceInstanceRequest request,
                            Throwable error) {
                        return auditService.recordProvisionFailure(
                            request, error);
                    }
                }))
            .subscribe();
    }
}
~~~

`ProvisionPolicy` and `BrokerAuditService` are application-defined components. The example uses `ApplicationRunner` to perform registration once at application startup. The `Mono` chain is subscribed so the add-flow operations actually execute; never repeat registration per request.

You can register individual flow groups if you only need one or two phases. It is not mandatory to define all three — initialization, completion, and error.

### Note on Registration Timing

Flow registration is startup configuration, not a per-request side effect. Never add a flow to a registry every time `createServiceInstance()` executes, because the registry can accumulate duplicate registrations and a single request will trigger the flow multiple times.

Do not instantiate a registry with `new` inside a service or controller. Inject the Spring-managed registry so flows are attached to the framework's active pipeline.

## 5. Approach 2: Declaring Event Flows as Spring Beans

The second approach is creating beans of the concrete flow interface types. Spring Cloud Open Service Broker automatically discovers these beans and adds them to their corresponding registries.

This is usually the simplest configuration style because:

- Each flow can live in its own bean.
- Dependencies are injected directly via constructor or method parameters.
- Profiles or conditional configurations can be used.
- Unit tests are easy to write per flow.
- You do not need to call `add...Flow()` manually.

Example:

~~~java
@Configuration
public class ProvisionEventFlowBeans {

    @Bean
    CreateServiceInstanceInitializationFlow validateProvisionPolicy(
            ProvisionPolicy policy) {

        return new CreateServiceInstanceInitializationFlow() {
            @Override
            public Mono<Void> initialize(
                    CreateServiceInstanceRequest request) {
                return policy.validate(request);
            }
        };
    }

    @Bean
    CreateServiceInstanceCompletionFlow auditProvisionSuccess(
            BrokerAuditService auditService) {

        return new CreateServiceInstanceCompletionFlow() {
            @Override
            public Mono<Void> complete(
                    CreateServiceInstanceRequest request,
                    CreateServiceInstanceResponse response) {
                return auditService.recordProvisionAccepted(
                    request, response);
            }
        };
    }

    @Bean
    CreateServiceInstanceErrorFlow auditProvisionFailure(
            BrokerAuditService auditService) {

        return new CreateServiceInstanceErrorFlow() {
            @Override
            public Mono<Void> error(
                    CreateServiceInstanceRequest request,
                    Throwable error) {
                return auditService.recordProvisionFailure(
                    request, error);
            }
        };
    }
}
~~~

The key detail is the return type of each `@Bean` method. The framework uses the interface type to identify the flow and place it into the matching registry. The bean name only helps readers understand the purpose; method names do not substitute for the interface type.

If multiple beans implement the same flow type, all of them can be added to that registry. For flows with ordering dependencies, do not assume execution order based merely on method declaration order in a file. Group sequential steps into a single flow/coordinator or use an ordering mechanism supported by your Spring version and verify it explicitly with tests.

## 6. Comparing the Two Registration Approaches

| Criterion | Direct registration via registry | Declaring event flow beans |
|---|---|---|
| Configuration style | Inject registry and call `add...Flow()` | Declare beans with flow interface types |
| Auto-discovery | No; application registers explicitly | Yes; framework discovers beans by type |
| Runtime conditions | Flexible when selecting flows in code | Can use `@Profile` / conditional beans |
| Dependency injection | Pass dependencies when constructing flows | Spring injects dependencies naturally |
| Clarity | Registry and registrations grouped in one class | Each flow represented as a dedicated bean |
| Common risk | Forgetting to subscribe to registration `Mono` or registering repeatedly | Multiple beans of the same type without controlled ordering |

Prefer event flow beans for static Spring Boot application configurations. Use the registry directly when programmatic registration is genuinely needed or when registration must be orchestrated in code. Do not use both approaches for the same flow if doing so would execute a task twice.

## 7. Flow Examples for Instance Update and Delete

Update and delete registries use their own interfaces. Example of a pre-check flow before updating a plan:

~~~java
@Bean
UpdateServiceInstanceInitializationFlow validatePlanChange(
        PlanChangePolicy policy) {

    return new UpdateServiceInstanceInitializationFlow() {
        @Override
        public Mono<Void> initialize(
                UpdateServiceInstanceRequest request) {
            return policy.validate(
                request.getServiceInstanceId(),
                request.getPlanId(),
                request.getPreviousValues());
        }
    };
}
~~~

A completion flow can record the audit entry:

~~~java
@Bean
UpdateServiceInstanceCompletionFlow recordPlanChange(
        BrokerAuditService auditService) {

    return new UpdateServiceInstanceCompletionFlow() {
        @Override
        public Mono<Void> complete(
                UpdateServiceInstanceRequest request,
                UpdateServiceInstanceResponse response) {
            return auditService.recordPlanChange(
                request, response);
        }
    };
}
~~~

For deleting an instance, an initialization flow can check legal holds or binding states; a completion flow records reclamation; an error flow records recovery context if the provider refuses deletion.

~~~java
@Bean
DeleteServiceInstanceErrorFlow recordDeleteFailure(
        BrokerAuditService auditService) {

    return new DeleteServiceInstanceErrorFlow() {
        @Override
        public Mono<Void> error(
                DeleteServiceInstanceRequest request,
                Throwable error) {
            return auditService.recordDeprovisionFailure(
                request.getServiceInstanceId(), error);
        }
    };
}
~~~

These flows do not replace update or deprovision logic. The service implementation remains responsible for updating provider resources and business state.

## 8. Registering Flows for Service Bindings

Service bindings have separate registries because requests and responses carry consumer data, binding IDs, and credentials.

Example of a completion flow after creating a binding:

~~~java
@Bean
CreateServiceInstanceBindingCompletionFlow auditBindingCreated(
        BindingAuditService auditService) {

    return new CreateServiceInstanceBindingCompletionFlow() {
        @Override
        public Mono<Void> complete(
                CreateServiceInstanceBindingRequest request,
                CreateServiceInstanceBindingResponse response) {
            return auditService.recordBindingCreated(
                request.getServiceInstanceId(),
                request.getBindingId());
        }
    };
}
~~~

An initialization flow can verify tenant policy before creating a binding. An error flow can log an error code and binding ID to aid reconciliation.

For deleting a binding, flows can record the revoke request and reclamation result. However, deleting credentials or revoking users at the provider must still occur in `deleteServiceInstanceBinding()` or a coordinator it invokes; an error flow should never delete a binding record while credentials remain valid.

Never write credentials, passwords, tokens, or private keys into audit events. Event flows should record only identifiers and required outcomes; secrets are managed through a secret manager with restricted access.

## 9. Event Flows for Last-Operation Queries

When provision, update, or deprovision runs asynchronously, the platform may call `getLastOperation()` repeatedly to poll status. The framework provides `AsyncOperationServiceInstanceEventFlowRegistry` for event flows around this query operation.

Example initialization flow:

~~~java
@Bean
AsyncOperationServiceInstanceInitializationFlow auditLastOperationPoll(
        OperationAuditService auditService) {

    return new AsyncOperationServiceInstanceInitializationFlow() {
        @Override
        public Mono<Void> initialize(
                GetLastServiceOperationRequest request) {
            return auditService.recordPoll(
                request.getServiceInstanceId());
        }
    };
}
~~~

Completion flows can record the returned operation status; error flows can record errors encountered while querying status.

Do not use last-operation flows to re-run provisioning or delete resources. Because the platform may poll repeatedly, these flows must be lightweight, idempotent, and free of repeated side effects. Operation status should be read from a durable data store or authoritative source.

For asynchronous binding operations, the framework has a separate registry, `AsyncOperationServiceInstanceBindingEventFlowRegistry`, along with `AsyncOperationServiceInstanceBindingInitializationFlow`, `AsyncOperationServiceInstanceBindingCompletionFlow`, and `AsyncOperationServiceInstanceBindingErrorFlow`.

## 10. Distinguishing Default Registries from Custom Registry Beans

Spring Cloud Open Service Broker auto-configures the required registries and event service components. When an application declares a registry bean of the same type, that custom configuration can replace the auto-configured registry.

This matters because a registry is not just an empty holder. A registry constructor takes lists of initialization, completion, and error flows. If you declare a registry bean yourself without wiring existing flow beans into those lists, those flows may no longer be registered.

Only create a custom registry bean when you need to alter how the registry is constructed or control the flow set at a low level. If your goal is simply adding a hook, inject the default registry and call `add...Flow()`, or declare flow beans.

Before overriding a registry, verify:

- Which registry is currently auto-configured.
- Which flow lists must be preserved.
- Whether existing flow beans are wired into the new registry.
- Which registry the service event wrappers are using.
- Whether integration tests confirm all required flows are invoked.

Do not declare a registry bean merely as a convenience for injecting an object. Doing so can unintentionally alter the framework's default configuration.

## 11. Reactive Execution and Error Handling

Event flows return `Mono<Void>`, so internal logic must build and return a publisher rather than executing work outside the pipeline.

Correct:

~~~java
@Override
public Mono<Void> initialize(CreateServiceInstanceRequest request) {
    return policyService.validate(request)
        .then(auditService.recordStart(request));
}
~~~

Avoid calling `subscribe()` inside a flow:

~~~java
@Override
public Mono<Void> initialize(CreateServiceInstanceRequest request) {
    auditService.recordStart(request).subscribe();
    return Mono.empty();
}
~~~

The second approach prevents the framework from awaiting audit completion and hides errors from that task. Return `Mono` so the framework manages execution and errors.

If a dependency uses a blocking API, isolate blocking I/O onto an appropriate scheduler instead of blocking an event-loop thread. Never call `block()` on the reactive request path.

### Errors in Each Flow Type

- A failing initialization flow can prevent the service operation from proceeding; use it for validation or mandatory preconditions.
- A failing completion flow can cause the pipeline to report an error even though the core business operation succeeded. Decide clearly which post-processing actions are mandatory.
- An error flow must avoid masking the original cause. For non-critical telemetry, log the secondary error and complete the flow safely. For mandatory cleanup or auditing, persist durable work with retry support.

For example, if emitting a metric fails, the broker should normally not turn a provision into an error just because the metrics backend is temporarily unavailable. Conversely, if an initialization flow detects a locked tenant and returns an error, the broker must stop the request before creating resources.

Do not use an error flow as the sole place to compensate for critical side effects. If cleanup can take time or needs recovery after restarts, create a durable operation or task inside the coordinator.

## 12. Designing Idempotent Flows Without Duplicate Side Effects

Some events may fire during retried requests. Last-operation events in particular can run many times due to platform polling.

Therefore:

- Write audit records with deduplication keys or stable event IDs when needed.
- Do not create provider resources inside a completion flow if the service already did so.
- Do not send repeated notifications without an idempotency key.
- Do not use an initialization flow to make irreversible state changes if the request can be retried.
- Do not assume a completion flow executes only once system-wide.
- Do not rely on static fields or local memory for deduplication across multiple replicas.

If a flow must produce side effects, persist a durable operation/reference and use an idempotency key. Event flows are hooks into the pipeline; they do not provide exactly-once guarantees to external systems by themselves.

## 13. Managing Order When Multiple Flows Exist

A single registry can contain multiple initialization, completion, or error flows. However, do not rely on bean declaration order in a configuration file to express business dependencies.

For example, if flow B needs data produced by flow A, there are two options:

1. Combine A and B into one orchestrating flow returning a sequential reactive chain.
2. Use an ordering mechanism supported by your framework/Spring version and test the actual execution order in the application.

Do not treat multiple independent flows as a workflow engine when they are tightly coupled. When multiple steps require retries, checkpoints, transactions, or compensation, use a service coordinator/Saga and have the event flow invoke the coordinator at the appropriate lifecycle stage.

## 14. Enabling Flows by Profile or Configuration Conditions

Spring beans allow conditional flow registration per environment. For example, enable a metrics flow only when metrics are enabled in configuration:

~~~java
@Configuration
public class OptionalFlowConfiguration {

    @Bean
    @ConditionalOnProperty(
        name = "broker.events.metrics-enabled",
        havingValue = "true")
    CreateServiceInstanceCompletionFlow provisionMetricsFlow(
            BrokerMetrics metrics) {

        return new CreateServiceInstanceCompletionFlow() {
            @Override
            public Mono<Void> complete(
                    CreateServiceInstanceRequest request,
                    CreateServiceInstanceResponse response) {
                return metrics.recordProvisionSuccess(request);
            }
        };
    }
}
~~~

In this example, the bean is created only when the property equals `true`. When disabled, the registry does not receive this flow. This is a convenient way to toggle auxiliary integrations across environments without managing registries manually.

You can use `@Profile` for flows meant only for development or testing. Never let a test-only flow be component-scanned into production.

## 15. Testing Event Flows

Test at two levels: individual flow behavior and verifying the framework actually invokes the flow during the request lifecycle.

### Unit Tests

Verify that the flow receives the expected request, calls auxiliary services with the right data, and returns a `Mono` that completes or errors as expected.

Example with an initialization flow:

~~~java
@Test
void validateProvisionRequest() {
    CreateServiceInstanceInitializationFlow flow =
        new CreateServiceInstanceInitializationFlow() {
            @Override
            public Mono<Void> initialize(
                    CreateServiceInstanceRequest request) {
                return policyService.validate(request);
            }
        };

    StepVerifier.create(flow.initialize(validRequest))
        .verifyComplete();
}
~~~

This illustrative example should live in a test class with the appropriate dependencies and fixtures. For policy failures, verify the publisher emits the expected exception and does not invoke the provider.

### Integration Tests

Boot the Spring application context with the real event flow configuration, send requests through broker endpoints or invoke the service event wrappers, and verify:

- Flow beans are discovered and registered.
- Initialization flows run before core business logic.
- Completion flows run only after a successful response.
- Error flows receive the expected error.
- Flows are not registered twice on context startup.
- Flows are not enabled when the profile/property does not match.
- Default registries remain active when the application only adds flow beans.
- Binding flows are not accidentally registered into instance registries.

If declaring a custom registry bean, integration tests must confirm all required default flows or flow beans are still preserved.

### Testing Errors and Reactive Lifecycles

Use `StepVerifier` or appropriate Reactor testing utilities to verify completion, error, and cancellation. Simulate slow or failing dependencies to confirm flows do not block the event loop and do not lose the original error.

For last-operation flows, send multiple polling requests and confirm auditing/metrics do not trigger duplicate business side effects.

## 16. Common Implementation Mistakes

**Registering flows on every request.** The registry accumulates duplicate flows and later requests run the hook multiple times. Register once in startup configuration.

**Forgetting to subscribe to the `Mono` returned by `add...Flow()`.** Adding the flow never executes unless the publisher is subscribed to. In direct configuration, execute the registration chain at startup; or use flow beans so the framework discovers them automatically.

**Creating unnecessary new registries.** Custom registries can replace auto-configuration and drop other flows. Use the default registries unless replacement is genuinely needed.

**Putting all business logic into event flows.** Flows become difficult to test and trace. Keep business logic in services/coordinators, and use flows only for clean extension hooks.

**Calling `subscribe()` inside a flow.** The framework does not await completion and errors become hard to observe. Return `Mono<Void>` to the framework.

**Logging credentials in audits.** Events may be forwarded to logs or centralized systems. Record only identifiers, statuses, and sanitized error codes.

**Not handling flow errors.** A telemetry failure can fail requests unexpectedly; conversely, a policy failure should block requests. Clearly distinguish mandatory errors from auxiliary errors.

**Assuming execution order across multiple beans.** Declaration order is not a business contract. Combine dependent steps into a single flow or coordinator.

**Using last-operation flows to re-run provisioning.** Platforms can poll many times. Last-operation flows should only query and observe status.

## 17. Selection Guidelines for Spring Cloud Service Broker

For standard configurations, declare event flows as Spring beans using their concrete interfaces. The framework discovers and adds them to the corresponding registries automatically. This keeps configuration aligned with Spring Boot dependencies, profiles, and conditions.

Use registries directly when programmatic registration is needed or when the active set of flows depends on runtime startup configuration. Inject the framework-provided registry and register exactly once. Only declare a custom registry bean when you genuinely need to alter auto-configuration structure and have ensured all required flows stay registered.

Use initialization flows for pre-business checks, completion flows for post-processing successful outcomes, and error flows for recording or coordinating error handling. Keep flows reactive, idempotent, and free of credential leaks. For multi-step workflows, retries, or compensation, delegate to a durable coordinator instead of scattering logic across independent hooks.

Clean registration lets a service broker extend instance and binding lifecycles while preserving the clear responsibilities of `ServiceInstanceService`, `ServiceInstanceBindingService`, and provider adapters. As a result, cross-cutting policies such as auditing, metrics, and validation can be integrated consistently across operations.

## References

- [Spring Cloud Open Service Broker Reference – Event Flow Configuration](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#example-event-flow-configuration)
- [CreateServiceInstanceEventFlowRegistry API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/events/CreateServiceInstanceEventFlowRegistry.html)
- [EventFlowRegistry API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/events/EventFlowRegistry.html)
