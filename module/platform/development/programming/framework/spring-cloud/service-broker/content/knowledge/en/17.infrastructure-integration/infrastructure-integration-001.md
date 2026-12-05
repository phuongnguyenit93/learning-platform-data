# Designing Adapter Interfaces for Each Service Provider

A Spring Cloud service broker can provide the same type of service across multiple infrastructure providers. For example, PostgreSQL can run on a cloud provider's managed database service, on Kubernetes via an operator, or on an internal platform. Each provider has its own API, resource model, authentication method, operation states, and error rules.

If all those differences are placed inside the Open Service Broker API (OSB API) handler, the business code becomes directly coupled to each provider SDK and API. When adding a new provider, many parts of the broker must change; when a provider changes its API, provision, update, binding, and deprovision logic can suffer cascading impacts.

A provider adapter solves this problem by placing a stable business interface between the service broker and each provider. The OSB layer handles the contract with the platform; the application service orchestrates the lifecycle; the provider adapter translates business commands into specific API calls and normalizes the results into a model that the broker understands.

This lesson explains how to design the adapter interface, define the boundary between the common model and provider specifics, select an adapter by service plan, handle capabilities, errors, idempotency, and asynchronous operations, as well as organize testing so providers can be swapped without breaking the broker's business logic.

## 1. Why Is a Provider Adapter Needed?

Suppose the broker provides PostgreSQL with `small` and `production` plans. There are two infrastructure implementations:

- Provider A exposes a REST API to create a database instance, returning a resource ID and an operation ID.
- Provider B provides a Kubernetes operator; the broker creates a Custom Resource and tracks its status via the Kubernetes API.

For the same OSB provision request, the two providers execute differently. Provider A may need a project ID, region, and instance class. Provider B needs a namespace, Custom Resource name, storage class, and Kubernetes context.

If the handler calls each SDK directly, the code can gradually turn into:

~~~java
if (providerName.equals("provider-a")) {
    // Call Provider A's REST API
} else if (providerName.equals("provider-b")) {
    // Create Custom Resource on Kubernetes
} else if (providerName.equals("internal")) {
    // Call the internal infrastructure API
}
~~~

This approach forces the handler to know too much about the infrastructure. Each branch may have different retry, timeout, authentication, and error handling rules. Adding a new provider increases complexity across every place with branching logic.

With an adapter, the application service only works with a single common contract:

~~~text
OSB Handler
    |
    v
Application Service
    |
    v
Provider Adapter Interface
    |
    +---- Provider A Adapter ---- Provider A API
    |
    +---- Provider B Adapter ---- Kubernetes API
    |
    +---- Internal Adapter ------ Internal Platform API
~~~

The application service does not need to know whether the provider uses REST, an SDK, or a Kubernetes client. It simply sends commands using the business model and receives results according to the defined contract.

Adapters help:

- Isolate provider-specific SDKs, endpoints, and data types.
- Keep OSB logic independent of any specific provider.
- Normalize provision, update, binding, and deprovision results.
- Apply consistent retry, timeout, and error mapping policies.
- Test broker business logic using a fake adapter.
- Add or replace providers within a well-defined scope of changes.

An adapter does not make all providers identical. It creates an intentional boundary so the shared layer only depends on the capabilities that the broker actually needs.

## 2. Defining Responsibility Boundaries

Before designing the interface, it is necessary to decide which layer owns each type of logic.

| Component | Responsibility |
|---|---|
| OSB Handler | Receives OSB requests, validates protocol structure, and creates commands |
| Application Service | Orchestrates state machine, quota, tenant, operation, and transaction |
| Provider Adapter | Translates commands into provider API calls and normalizes results |
| Provider SDK/HTTP Client | Performs technical communication with external systems |
| Repository | Stores instance mappings, operations, and bindings |
| Operation Worker | Runs long-running tasks, retries, and updates status |
| Adapter Registry/Resolver | Selects an adapter based on service, plan, or provider profile |

Important rules:

- Handlers should not contain SDK class names or provider-specific response types.
- Provider adapters should not decide what HTTP status the OSB platform should receive.
- The application service owns state transitions and broker lifecycle policies.
- The repository stores the mapping between the OSB ID and the provider resource ID.
- Adapters only transform data and execute provider operations within the scope of the contract.
- Secrets are retrieved through a secret management mechanism; avoid passing plaintext credentials through multiple layers unnecessarily.

For example, a provider returns HTTP 409 when a resource already exists. The adapter can translate this result into a `ProviderConflictException`. The application service decides whether it is an acceptable idempotent retry, a conflicting request to reject, or a state requiring reconciliation. Finally, the OSB handler maps the business result into a response according to the OSB contract.

## 3. Designing a Provider-Neutral Business Model

The shared contract should use service broker domain data types instead of exposing SDK data types.

Example of a neutral provision command:

~~~java
public record ProvisionResourceCommand(
        String serviceInstanceId,
        String serviceId,
        String planId,
        String tenantId,
        String providerAccount,
        String region,
        String idempotencyKey,
        Map<String, Object> parameters) {
}
~~~

This model holds the data that the application service needs to pass to the provider. In a production application, replace `Map parameters` with a schema-backed DTO or a parameter type already validated by service/plan. A `Map` is only appropriate when the adapter needs to support a controlled open set of parameters.

A provision result can be represented as:

~~~java
public record ProviderResourceReference(
        String provider,
        String account,
        String region,
        String resourceId,
        String resourceName) {
}

public record ProviderOperationReference(
        String operationId,
        ProviderOperationState state) {
}

public enum ProviderOperationState {
    ACCEPTED,
    IN_PROGRESS,
    SUCCEEDED,
    FAILED,
    UNKNOWN
}

public record ProvisionSubmission(
        ProviderResourceReference resource,
        ProviderOperationReference operation) {
}
~~~

Resource reference and operation reference are separated because a provider may create the resource immediately while still running additional configuration, or only return an operation ID before a resource ID exists.

Avoid using a single generic `id` string for instance, resource, and operation. Identifiers have different scopes and are used at different stages of the lifecycle.

## 4. Defining the Minimal Contract of ProviderAdapter

A general interface can provide the operations the broker needs:

~~~java
public interface ProviderAdapter {

    ProviderKey key();

    ProviderCapabilities capabilities();

    Mono<ProvisionSubmission> provision(
            ProvisionResourceCommand command);

    Mono<ProviderOperationStatus> getOperation(
            ProviderOperationReference operation);

    Mono<ProviderResourceSnapshot> getResource(
            ProviderResourceReference resource);

    Mono<ProviderOperationReference> update(
            UpdateResourceCommand command);

    Mono<ProviderOperationReference> deprovision(
            DeprovisionResourceCommand command);

    Mono<BindingSubmission> bind(
            BindResourceCommand command);

    Mono<Void> unbind(
            UnbindResourceCommand command);
}
~~~

This is an illustrative contract at the application layer. Data type names, method signatures, and the use of `Mono` should match the project's reactive or imperative architecture. If an adapter uses a blocking SDK, do not pretend the call has become non-blocking just by wrapping it in a `Mono`; isolate blocking I/O on an appropriate scheduler or use a reactive client.

Not every provider supports all operations. Interfaces can be split by capability to avoid an overly large contract:

- `ProvisioningProvider`: create and look up resources.
- `UpdatingProvider`: update resources.
- `BindingProvider`: create and revoke bindings.
- `DeprovisioningProvider`: delete resources.
- `OperationTrackingProvider`: track asynchronous provider tasks.

Splitting interfaces is useful when there are many types of backing services with different capabilities. However, avoid over-fragmenting to the point where the application service has to manually assemble too many interfaces. Start with the operations actually needed and expand when meaningful differences arise.

## 5. Capabilities Are Part of the Contract

One provider may support provision and deprovision but not plan updates. Another provider may support binding credentials but not volume attachments.

The broker needs to know capabilities before invoking an operation. You can define:

~~~java
public record ProviderCapabilities(
        boolean supportsUpdate,
        boolean supportsAsyncProvision,
        boolean supportsAsyncUpdate,
        boolean supportsAsyncDeprovision,
        boolean supportsBinding,
        boolean supportsVolumeMount,
        boolean supportsLogDrain,
        boolean supportsIdempotencyKey) {
}
~~~

The application service uses capabilities to check request feasibility:

- If a plan allows updates but the adapter does not support update, the broker must determine a compatibility policy or reject the operation.
- If the platform does not accept asynchronous operations but the provider only offers an async API, the broker must decide whether to wait for completion within a timeout limit or return an error per OSB.
- If a service advertises `bindable` but the adapter does not support binding, the catalog and implementation are inconsistent.
- If the broker advertises `volume_mount` or `syslog_drain`, both an adapter and a platform capable of executing that capability are required.

Provider capabilities and the capabilities published in the OSB catalog are two different layers. The catalog reflects the capabilities that the broker provides to the platform after considering the plan, provider, and policy. Never publish raw provider capabilities directly without verifying what the broker has implemented.

## 6. Selecting an Adapter by Service and Plan

A broker can connect to multiple providers. Adapter selection should be based on a stable routing configuration, typically tied to service ID, plan ID, or provider profile.

Example configuration:

~~~yaml
broker:
  provider-routing:
    - service-id: postgres-service-id
      plan-id: postgres-small-plan-id
      adapter: cloud-postgres
      account: development-account
      region: ap-southeast-1

    - service-id: postgres-service-id
      plan-id: postgres-production-plan-id
      adapter: managed-postgres
      account: production-account
      region: ap-southeast-1

    - service-id: redis-service-id
      plan-id: redis-cache-plan-id
      adapter: kubernetes-redis
      account: cluster-main
      region: local
~~~

This configuration is an internal application namespace, not a standard OSB API field. It allows the broker to map catalog selections to actual providers and resource scopes.

The resolver can accept service ID and plan ID:

~~~java
public interface ProviderAdapterResolver {
    ProviderAdapter resolve(String serviceId, String planId);
}
~~~

The resolver needs to verify a unique configuration for each service/plan pair. If no adapter is found or there is a duplicate configuration, the broker should fail early at startup or reject requests with a clear configuration error. Do not automatically pick a default adapter with broader permissions.

Do not allow clients to send an adapter name or provider account and trust them directly. These values must come from managed configuration and be validated against tenant policy.

## 7. Normalizing Resource Mapping

Providers return resource IDs according to their own rules. The adapter needs to convert that ID into a `ProviderResourceReference`, and the broker stores the mapping with the OSB service instance.

Examples:

| Provider | Native Identifier | Common Mapping |
|---|---|---|
| Cloud database API | db-7f8a | provider resource ID |
| Kubernetes | namespace/name or UID | provider resource ID |
| Internal platform | allocationKey | provider resource ID |
| Object storage | bucket ARN or bucket ID | provider resource ID |

The mapping also needs to retain the provider key, account/project, region, or cluster if the resource ID is only unique within that scope.

Example mapping entity:

~~~java
public record ProviderResourceReference(
        String provider,
        String account,
        String region,
        String resourceId,
        String resourceName) {
}
~~~

The broker uses the OSB instance ID to look up the internal record, then retrieves the provider reference to call the adapter. Do not require the platform to know the provider's resource ID.

If the adapter must generate a deterministic resource name, store both the name and the resource ID returned by the provider. The name can help with lookup after a timeout; the returned ID remains the preferred identifier when calling APIs if the provider supports it.

## 8. Idempotency Across the Adapter

The platform may retry provision or deprovision. Workers may also receive redelivered messages. The adapter needs to support calling the provider safely under retries.

Commands should carry an idempotency key generated by the application service. For example:

~~~text
service-instance-id : operation-type : operation-generation
~~~

The provider adapter forwards the key to the corresponding header or request token if the provider supports it.

The contract should specify:

- The same key with the same request content must return an equivalent result.
- The same key with a different payload must be detected as a conflict.
- The adapter does not generate a new key on every retry.
- If the provider does not support idempotency, the adapter needs to look up by tag/name or return an `UNKNOWN` result for application service reconciliation.
- Do not retry create when it has not been determined whether the previous call succeeded.

Example command:

~~~java
public record ProvisionResourceCommand(
        String serviceInstanceId,
        String serviceId,
        String planId,
        String tenantId,
        String idempotencyKey,
        ResourceProfile profile) {
}
~~~

The adapter can use the idempotency key in the provider's API request while also attaching `serviceInstanceId` to tags or metadata to look up if the broker loses the response.

Idempotency should be enforced across multiple layers: the broker database, operation worker, and provider adapter. Having a key in the interface alone is not enough if the provider does not support it or the adapter does not use it.

## 9. Normalizing Asynchronous Operation States

Providers may return different states:

- Provider A: `PENDING`, `RUNNING`, `AVAILABLE`, `ERROR`.
- Provider B: `Accepted`, `Reconciling`, `Ready`, `Failed`.
- Provider C: task ID with results only available after polling.

The adapter translates them into a common state model understood by the application service:

| Common State | Meaning |
|---|---|
| ACCEPTED | The provider has accepted the operation |
| IN_PROGRESS | The task is still running |
| SUCCEEDED | The task has completed according to provider criteria |
| FAILED | The provider confirmed the operation failed |
| UNKNOWN | The result cannot be determined yet |

`UNKNOWN` is critical. A timeout or connection loss does not mean the operation failed. The adapter should not convert every exception into `FAILED` if the provider might have executed side effects.

When the provider has an operation ID, the adapter stores or returns a `ProviderOperationReference` so the worker can call `getOperation`. If the provider does not have an operation endpoint, the adapter can check resource state or use an appropriate callback/watch mechanism.

The OSB operation ID remains managed by the broker. The adapter should not let the platform depend directly on the provider's task ID.

## 10. Normalizing Provider Errors

Each provider has different HTTP statuses, exception classes, and error codes. The application service needs a common taxonomy to decide whether to retry, reject, or escalate to an operator.

Examples of failure kinds:

~~~java
public enum ProviderFailureKind {
    VALIDATION,
    NOT_FOUND,
    CONFLICT,
    QUOTA_EXCEEDED,
    AUTHENTICATION,
    AUTHORIZATION,
    RATE_LIMITED,
    TEMPORARY_UNAVAILABLE,
    TIMEOUT_UNKNOWN,
    UNSUPPORTED,
    INTERNAL
}
~~~

A standardized exception can contain:

~~~java
public class ProviderException extends RuntimeException {

    private final ProviderFailureKind kind;
    private final String providerCode;
    private final boolean retryable;

    public ProviderException(
            ProviderFailureKind kind,
            String providerCode,
            boolean retryable,
            String safeMessage,
            Throwable cause) {
        super(safeMessage, cause);
        this.kind = kind;
        this.providerCode = providerCode;
        this.retryable = retryable;
    }

    public ProviderFailureKind kind() {
        return kind;
    }

    public String providerCode() {
        return providerCode;
    }

    public boolean retryable() {
        return retryable;
    }
}
~~~

The adapter is responsible for converting technical provider errors into common error types. The application service decides retry policies and state transitions. The OSB handler maps business errors into responses according to the OSB contract.

Examples:

| Provider Error | Normalized Error | Suggested Behavior |
|---|---|---|
| HTTP 400 due to invalid parameters | VALIDATION | Do not retry |
| HTTP 404 when looking up resource | NOT_FOUND | Check mapping and state |
| HTTP 409 because resource already exists | CONFLICT | Look up and verify idempotency |
| HTTP 429 | RATE_LIMITED | Retry according to Retry-After/backoff |
| HTTP 503 | TEMPORARY_UNAVAILABLE | Bounded retry |
| Timeout after sending create | TIMEOUT_UNKNOWN | Reconcile before recreating |
| HTTP 401/403 | AUTHENTICATION/AUTHORIZATION | Stop automatic retries, alert |
| API does not support update | UNSUPPORTED | Reject based on capability |

Do not include raw response bodies, credentials, or sensitive internal endpoints in messages returned to the platform. Normalized provider error codes and correlation IDs can be stored for investigation.

## 11. Managing Configuration and Secrets Per Provider

Adapters often need endpoints, accounts, projects, regions, credentials, or client certificates. These values should be managed outside code and separated by provider profile.

Example configuration without secrets:

~~~yaml
broker:
  providers:
    cloud-postgres:
      base-url: https://api.provider-a.example
      account: development-account
      region: ap-southeast-1
      credential-reference: secret://broker/provider-a/dev
    kubernetes-redis:
      cluster: cluster-main
      namespace: service-broker
      credential-reference: secret://broker/kubernetes/main
~~~

`credential-reference` is a reference to a secret manager, not a standard URI. The application must use the appropriate integration to fetch credentials when needed.

Do not:

- Commit API keys or passwords into Git.
- Write credentials into logs when initializing an adapter.
- Pass secrets through command or event payloads if only a secret reference is needed.
- Allow OSB requests to arbitrarily specify a provider account or cluster.
- Use a single credential with full cloud administrator privileges if the adapter only needs permission to create one resource type.

Grant least-privilege permissions to each adapter and separate accounts by environment or tenant when policy requires it.

## 12. Versioning the Adapter Contract

The provider adapter contract is an internal API of the broker. When adding fields or changing semantics, consider the impact on all existing adapters.

Several principles:

- Add optional fields when possible to maintain compatibility.
- Do not change the meaning of a field already used by adapters.
- Use separate command/result types for operations with different semantics.
- Mark capabilities explicitly rather than inferring them from whether a method exists.
- When a breaking change is necessary, bump the contract version and update all adapters in a controlled release.
- Test old adapters against the new application service before releasing.

Do not create a giant interface containing dozens of nullable methods just so every provider implements the same contract. If a provider does not support volume mount, do not return an empty list and leave the application service guessing whether it is unsupported or currently has no volumes. Capabilities must express this clearly.

## 13. Adapter Registry and Dependency Injection in Spring

Spring can manage multiple adapter implementations as beans. A registry builds a map keyed by provider key:

~~~java
@Component
public class ProviderAdapterRegistry {

    private final Map<ProviderKey, ProviderAdapter> adapters;

    public ProviderAdapterRegistry(List<ProviderAdapter> candidates) {
        this.adapters = candidates.stream()
                .collect(Collectors.toUnmodifiableMap(
                        ProviderAdapter::key,
                        Function.identity()));
    }

    public ProviderAdapter require(ProviderKey key) {
        ProviderAdapter adapter = adapters.get(key);
        if (adapter == null) {
            throw new IllegalStateException(
                    "No provider adapter configured for " + key.value());
        }
        return adapter;
    }
}
~~~

Example implementation:

~~~java
@Component
public class CloudPostgresAdapter implements ProviderAdapter {

    @Override
    public ProviderKey key() {
        return new ProviderKey("cloud-postgres");
    }

    @Override
    public ProviderCapabilities capabilities() {
        return new ProviderCapabilities(
                true, true, true, true,
                true, false, false, true);
    }

    // The provision, update, bind, and deprovision methods
    // call Provider A's dedicated client.
}
~~~

This is an illustrative structure; the remaining methods need to be implemented according to the actual contract. If two beans share the same provider key, the registry should fail fast rather than letting the outcome depend on injection order.

The application service can inject `ProviderAdapterResolver` or `Registry`. Do not inject all provider SDKs directly into the business service.

## 14. Mapping Service Plans to Provider Resource Profiles

A service plan describes the product choice seen by the platform. A provider resource profile describes how that choice is executed on the provider.

Example for the same `production` plan:

| Plan Attribute | Provider A | Kubernetes Provider B |
|---|---|---|
| CPU | Instance class db-optimized-2 | CPU request/limit |
| Memory | Memory tier 8 GiB | Memory request/limit 8 GiB |
| Storage | Managed storage 200 GiB | PVC 200 GiB |
| Backup | 14-day retention | 14-day snapshot policy |
| Connections | Parameter group | Database config/connection pool |

The adapter translates the common profile into provider-specific configuration. Avoid exposing provider-specific fields in the catalog if users do not need to choose them.

If two providers do not have equivalent capabilities, the broker needs to decide whether to publish the same plan or split them into separate plans/services. Do not label two completely different configurations with the same `production` name if their SLAs, capacities, or behaviors differ significantly.

## 15. Retry, Timeout, and Rate Limiting in the Adapter

The adapter is a natural boundary for enforcing provider communication policies:

- Connection timeout and response timeout.
- Retries for transient errors.
- Exponential backoff and jitter.
- Respecting `Retry-After` when the provider enforces rate limits.
- Circuit breaker when the provider repeatedly fails.
- Bulkhead so a slow provider does not exhaust all workers.
- Concurrency limits per account or region.

However, retry policies should not be blindly applied to every adapter method. Safe read requests must be distinguished from create/delete requests with side effects.

Examples:

| Operation | Conditional Retry |
|---|---|
| GET resource | Generally safe to retry on transient errors |
| GET operation | Can retry with backoff |
| POST create | Only retry safely when idempotency or lookup is available |
| PATCH update | Depends on semantics and version/concurrency |
| DELETE resource | Must ensure idempotency or handle NOT_FOUND appropriately |
| Bind creating credentials | Requires idempotency by binding ID |
| Unbind | Must determine outcome if the provider revoked before timeout |

A timeout after a resource creation command should yield an `UNKNOWN` result if it cannot be determined whether the provider processed it. The application service can schedule reconciliation instead of retrying blindly.

## 16. Observability and Correlation Across Layers

When a provision fails, operators need to connect the OSB request to the operation, adapter, and provider request.

Propagate correlation metadata end-to-end:

- `service_instance_id`.
- broker `operation_id`.
- provider key.
- provider account/region.
- provider operation ID.
- request correlation ID.
- attempt number.

Do not put secrets or sensitive parameter data into metric labels. Logs should record normalized provider error codes, call duration, outcome, and correlation IDs.

Useful metrics:

- Request count and latency per provider/operation.
- Error count by failure kind.
- `UNKNOWN` timeout count.
- Retry count and rate-limit count.
- In-flight operation count per provider.
- Provider completion time for provision/update/deprovision.
- Unreconciled resource mapping count.

Do not use provider resource IDs or tenant IDs as metric labels if cardinality can become very high. Those IDs belong in access-controlled logs or trace attributes according to data policy.

## 17. Shared Contract Testing for Every Adapter

A new adapter must satisfy the same rules that the application service relies on. A shared contract test suite can be built.

Examples of test groups:

| Group | What to Verify |
|---|---|
| Provision | Returns a valid resource reference or operation reference |
| Idempotency | Repeating the same key does not create a second resource |
| Update | Updates only the matching resource mapping and version |
| Deprovision | Retries do not accidentally delete a different resource |
| Binding | Binding ID attaches to the right instance and tenant |
| Unbind | Revokes the right binding without deleting the underlying instance |
| Async operation | Operation states are normalized |
| Error mapping | Provider errors map to the right failure kind |
| Capability | Declarations match the operations actually supported |
| Security | Does not unintentionally log or return credentials |

An abstract contract test can be defined to run against a fake provider or test fixture. Each adapter has its own integration test suite against the provider's sandbox to verify real APIs, permissions, networking, and retry behavior.

Do not merely mock all provider calls and consider the adapter tested. Mocks do not detect differences in payloads, pagination, eventual consistency, or real API error codes.

## 18. Example Provision Flow Through an Adapter

Suppose the platform sends a provision request for PostgreSQL `production`. The broker routes the plan to `cloud-postgres`.

1. The OSB handler converts the request into a `ProvisionCommand`.
2. The application service validates the tenant, quota, and plan.
3. The provider resolver selects `CloudPostgresAdapter` from configuration.
4. The application service creates the operation and instance state.
5. The adapter receives `ProvisionResourceCommand` along with the idempotency key.
6. The adapter calls the Provider A API.
7. The provider returns a provider resource ID and an operation ID.
8. The adapter normalizes the result into `ProvisionSubmission`.
9. The application service saves the mapping and continues tracking the operation.
10. Once the provider confirms the database is ready, the broker marks the instance `ACTIVE`.
11. The OSB layer returns the appropriate status to the platform.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant O as OSB Handler
    participant A as Application Service
    participant R as Adapter Resolver
    participant D as Provider Adapter
    participant V as Provider API
    participant DB as Broker Database
    P->>O: Provision request
    O->>A: ProvisionCommand
    A->>DB: Save instance and operation
    A->>R: Resolve(service, plan)
    R-->>A: CloudPostgresAdapter
    A->>D: ProvisionResourceCommand
    D->>V: Provider create request
    V-->>D: Resource ID + Provider operation ID
    D-->>A: ProvisionSubmission
    A->>DB: Save mapping and operation
    A-->>O: Accepted/completed result
    O-->>P: OSB response
~~~

If the provider is Kubernetes, the application service still calls the same contract. The Kubernetes adapter can create a Custom Resource, store namespace/name/UID, and track the operator's `Ready` status. The differences stay inside the adapter.

## 19. Common Design Mistakes

| Symptom | Cause | Remedy |
|---|---|---|
| Application service has many provider-specific if/else branches | Missing resolver or adapter boundary | Move routing and API-specific logic into adapters |
| Interface has many uncontrolled Map fields | Trying to model every provider with one generic payload | Use typed commands/results and schema-validated extensions |
| Adapter returns raw SDK responses | Provider model leaks into the application service | Map to a neutral domain model |
| Provider does not support update yet handler still calls it | Capabilities are not modeled | Check capabilities before executing operations |
| Create timeouts are retried and create duplicates | Missing idempotency or reconciliation | Use keys, tags, and lookup |
| All provider errors become INTERNAL | Missing error taxonomy | Normalize failure kinds and retryability |
| Provider operation ID is returned directly to the platform | Mixing internal and OSB IDs | Use a separate broker operation ID |
| Secrets appear in logs | Adapter logs entire requests/responses | Redact and log safe metadata |
| Adding a provider unintentionally changes the catalog | Catalog is tightly coupled to SDK config | Separate catalog policy and provider routing |
| Unit tests pass while integration fails | Only mocking the provider | Add contract and sandbox integration tests |

## 20. Workflow for Adding a New Provider

This can be carried out in sequence:

1. Identify the backing service and lifecycle operations the broker needs to support.
2. Build the provider's capability matrix.
3. Determine provider account, region, credential, and network requirements.
4. Design or reuse neutral commands/results.
5. Implement the adapter and transform SDK requests/responses.
6. Normalize error mapping, operation states, and resource references.
7. Add service/plan-to-adapter routing configuration.
8. Add idempotency, timeouts, retries, and rate limits.
9. Write contract tests and sandbox integration tests.
10. Verify the catalog advertises capabilities accurately for the target platform.
11. Test provision, update, bind, unbind, and deprovision.
12. Enable the provider per environment and monitor metrics before expanding.

Do not promote a new provider to production just because the catalog can display the plan. The entire lifecycle, failure recovery, and access permissions must be tested.

## 21. Provider Adapter Design Checklist

- [ ] The adapter contract uses the broker's domain model without depending on provider SDKs.
- [ ] Responsibilities across handler, application service, adapter, and repository are separated.
- [ ] A resolver selects adapters by service/plan from trusted configuration.
- [ ] Provider capabilities are explicitly declared and checked before invocation.
- [ ] Service plans are mapped to appropriate resource profiles.
- [ ] Resource ID, operation ID, and binding ID are kept distinct.
- [ ] Idempotency keys remain stable across retries.
- [ ] `UNKNOWN` results are handled when provider timeouts have unclear outcomes.
- [ ] Provider operations are normalized for worker tracking.
- [ ] Provider errors are converted into a common failure taxonomy.
- [ ] Retries, timeouts, rate limits, and circuit breakers have clear policies.
- [ ] Secrets are retrieved from a secret manager and never appear in logs.
- [ ] The adapter contract is versioned and compatibility-tested.
- [ ] Shared contract tests and per-provider integration tests are in place.
- [ ] Metrics and correlation IDs trace requests across layers.

A provider adapter creates a stable boundary between the service broker and concrete infrastructure. The OSB handler receives the platform's contract; the application service manages lifecycle rules and state; the adapter translates commands to the provider API and normalizes results. With clear capabilities, durable mappings, idempotency, an error taxonomy, and shared testing in the contract, a broker can support multiple providers without letting SDK differences leak into business logic.
