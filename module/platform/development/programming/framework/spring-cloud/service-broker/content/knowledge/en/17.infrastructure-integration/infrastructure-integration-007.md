# Reconciling OSB Operations with Asynchronous Provider Job IDs

When a platform requests creating, updating, or reclaiming a service instance, the service broker may need to call an infrastructure provider's API. Many providers do not complete immediately within the initial HTTP request. They accept the request, launch a background job, and return a job ID for the client to track. Meanwhile, the Open Service Broker API (OSB API) also has its own asynchronous mechanism: the broker returns an acceptance response for the operation and provides an operation ID for the platform to query `last_operation`.

These two identifiers serve two distinct contracts. The **broker operation ID** is the identifier published by the broker to the platform under the OSB API. The **provider job ID** is the internal identifier returned by the provider to the broker to track work in the infrastructure. The broker must persist the mapping between them, monitor the provider job, translate states into the OSB model, and only report success once actual results are verified.

With `SPRING_CLOUD_SERVICE_BROKER`, this mapping is part of durable state. It lets the broker resume tracking after restarts, handle callbacks or polling, prevent duplicate retries, reconcile when provider responses are lost, and return consistent results to the platform.

## 1. Two Operation Layers in an Asynchronous Flow

An asynchronous flow has two parties tracking work:

- The OSB platform tracks the operation accepted by the broker.
- The broker tracks the job created or accepted by the provider.

For example, the platform sends a PostgreSQL provision request. The broker validates the request, records operation `op-301`, and calls the provider. The provider returns job `job-8842`. The broker saves the mapping `op-301` → `job-8842`, a worker monitors the provider job, and updates the operation. The platform only knows `op-301`; it does not need to call the provider API or understand the provider's job format.

```mermaid
sequenceDiagram
    participant P as OSB Platform
    participant B as Service Broker
    participant DB as Operation Store
    participant X as Provider API
    participant W as Broker Worker
    P->>B: Provision (accepts_incomplete=true)
    B->>DB: Save broker operation op-301
    B->>X: Create database (idempotency key)
    X-->>B: Provider job ID job-8842
    B->>DB: Save op-301 -> job-8842
    B-->>P: 202 Accepted, operation=op-301
    W->>X: GET job-8842
    X-->>W: RUNNING
    W->>DB: Update operation state
    P->>B: GET last_operation?operation=op-301
    B-->>P: state=in progress
    W->>X: GET job-8842
    X-->>W: SUCCEEDED
    W->>DB: Verify resource and mark completed
    P->>B: GET last_operation?operation=op-301
    B-->>P: state=succeeded
```

The broker is the intermediary layer that translates states and guards the boundary between the platform and the provider. Never expose the provider job ID externally as if it were the OSB operation ID.

## 2. Distinguishing Identifier Types

A request can cross multiple systems and receive multiple distinct codes. Name and persist each type separately:

| Identifier | Created By | Used By | Scope |
|---|---|---|---|
| `service_instance_id` | Platform | Platform and broker | OSB service instance |
| `operation_id` | Broker | Platform and broker | One OSB operation on an instance |
| `provider_job_id` | Provider | Broker and provider | One asynchronous job at the provider |
| `provider_resource_id` | Provider | Broker and provider | Actual resource created/managed |
| `provider_request_id` | Provider or gateway | Request tracing support | Single HTTP/API call; may not represent a durable job |
| `correlation_id` | Broker or observability system | Logs, traces, and internal components | Correlates traces across multiple services |
| `idempotency_key` | Broker | Broker and provider if supported | Identifies the same business request on retries |

Not every provider returns all of `job_id`, `resource_id`, and `request_id`. Some APIs return a resource ID immediately while the resource state is still `CREATING`; other APIs return an operation URL; still others return only a request token used to query status. Adapters must understand each provider's semantics and normalize them into an internal model.

A provider job ID may only be unique within an account, region, or resource type. Therefore, the mapping should also store the provider name, account/project, region, resource type, and API version needed to call the right query endpoint.

## 3. Broker Operation ID as the Contract with the Platform

When the platform sends an operation with `accepts_incomplete=true` and the broker accepts background processing, the broker returns HTTP `202 Accepted`. The response may include an `operation` field for the platform to send back when calling the `last_operation` endpoint.

Example:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "op-301"
}
```

`op-301` belongs to the broker's namespace. The broker must keep it stable throughout the operation lifecycle and be able to use it to look up status after a process restart. The platform does not need to know `job-8842`, provider query URLs, or internal accounts.

Under the OSB API, `last_operation` returns protocol states such as `in progress`, `succeeded`, or `failed`. The broker can maintain more granular internal states, but must map them to supported OSB values. Never return raw provider strings like `RUNNING`, `DONE`, or `ERROR` if they are not part of the OSB vocabulary.

## 4. Provider Job ID as an Internal Integration Detail

The provider job ID is used to call job-tracking APIs or cancel a job if the provider supports it. This identifier does not replace the broker operation ID because:

- The platform lacks permissions or credentials to call the provider.
- The provider may change its API, ID format, or query rules.
- One broker operation may spawn multiple provider jobs.
- A provider job may expire past retention while the broker still needs to retain the OSB outcome.
- A provider may return a request ID meant only for tracing, not a pollable job ID.

The broker should keep the provider job ID inside the adapter/persistence layer. When supporting multiple providers, the domain model uses a shared `ProviderOperationReference`, while the adapter translates it into provider-specific URLs, headers, and states.

## 5. Durable Mapping Between the Two Operations

The mapping must be persisted before a worker starts polling. A minimal record can include:

| Field | Meaning |
|---|---|
| `broker_operation_id` | ID returned to the platform |
| `service_instance_id` | Instance being modified by the operation |
| `operation_type` | `PROVISION`, `UPDATE`, or `DEPROVISION` |
| `provider_name` | Adapter/provider to use |
| `provider_account_id` | Target account/project/subscription |
| `provider_region` | Region/zone/cluster if applicable |
| `provider_job_id` | Job ID returned by the provider |
| `provider_request_id` | Request trace ID if available |
| `provider_resource_id` | Resource ID if already assigned |
| `provider_state` | Normalized raw provider state |
| `broker_state` | Broker's internal state |
| `osb_state` | State returned for `last_operation` |
| `idempotency_key` | Retry key for commands sent to the provider |
| `created_at`, `updated_at` | Creation/update timestamps |
| `next_poll_at`, `attempt_count` | Schedule and provider query attempt count |
| `last_error_code`, `last_error_summary` | Filtered error for diagnostics |

Not every column is required for every provider. Non-applicable fields can be null, provided semantics remain clear. If one broker operation spawns multiple provider jobs, use a child `provider_operation` table with a foreign key to `broker_operation` rather than overwriting the previous provider job ID.

### Data Constraints

- `broker_operation_id` is unique within the broker scope.
- A provider job reference must be qualified with provider/account/region if IDs are not globally unique.
- Active operations must be locked or claimed so multiple workers do not poll and update concurrently.
- Provider resource mappings must bind to the exact instance and tenant.
- Terminal states should record `completed_at` and never be overwritten back to an in-progress state by another worker.

## 6. Normalizing Provider States to OSB

Providers may use states such as `PENDING`, `ACCEPTED`, `QUEUED`, `RUNNING`, `IN_PROGRESS`, `SUCCEEDED`, `DONE`, `FAILED`, `CANCELLED`, `DELETING`, or many proprietary states. The broker needs a mapping table per adapter.

Mapping example:

| Provider state (illustrative) | Broker state | OSB `last_operation` |
|---|---|---|
| `PENDING`, `ACCEPTED`, `QUEUED` | `QUEUED` | `in progress` |
| `RUNNING`, `RESIZING`, `CREATING` | `IN_PROGRESS` | `in progress` |
| `SUCCEEDED`, `DONE`, `COMPLETED` | `VERIFYING` before confirming resource | Do not rush to return `succeeded` |
| Provider job completed and resource reached desired state | `SUCCEEDED` | `succeeded` |
| `FAILED`, non-retryable terminal error | `FAILED` | `failed` |
| `CANCELLED`, `ABORTED` | Per policy: `FAILED` or internal canceled state | Usually maps to `failed` if the operation did not achieve its goal |
| Unknown state | `UNKNOWN`/`RECONCILING` | Usually keeps `in progress` during reconciliation, then concludes |

Never map provider states mechanically. `COMPLETED` may simply mean the provider finished its workflow while the resource still needs health checks or has not reached the target configuration. The broker only transitions the OSB state to `succeeded` once business completion criteria are verified.

If a provider returns a new state unrecognized by the adapter, do not assume success. Keep the operation in a reconciliation state, emit metrics/logs, and enforce an operational timeout so the platform does not poll `in progress` forever.

## 7. One Broker Operation May Span Multiple Provider Jobs

Provisioning a composite service may require creating a network, firewall rules, database, backup policy, and DNS record. The provider might return one job per step or a composite job. The broker operation is the overarching business unit; provider jobs are the underlying execution steps.

Example:

```mermaid
flowchart TD
    O[Broker operation op-301] --> N[Provider job: network]
    O --> F[Provider job: firewall]
    O --> D[Provider job: database]
    O --> B[Provider job: backup policy]
    O --> S[Provider job: DNS]
    N --> A[Aggregate operation state]
    F --> A
    D --> A
    B --> A
    S --> A
    A --> R[OSB last_operation]
```

The broker must define dependencies and completion conditions. For instance, the database is only created after the network is ready; DNS is only updated once the database endpoint exists. If a step fails, the workflow can retry that step, run compensation for completed steps, or leave resources in an intervention-required state.

Never mark the operation `succeeded` when only one of several provider jobs has completed. Verify all mandatory steps and the final resource state.

## 8. How Do Provider APIs Return Job IDs?

Each provider has its own protocol. Common patterns include:

| Provider Response Pattern | How the Broker Proceeds |
|---|---|
| HTTP `202` with JSON `jobId` | Save job ID; poll endpoint per provider documentation |
| HTTP `202` with `Location` header | Save validated/normalized operation URL and poll per provider contract |
| HTTP `201` with resource ID, resource in `CREATING` | Save resource ID and query resource status |
| HTTP `200` with final result | Verify resource and complete if business criteria are met |
| Response has `requestId` but no job endpoint | Use for tracing; use another provider mechanism to determine outcome |
| Webhook/callback | Authenticate callback, deduplicate events, and update operation |

Do not assume every HTTP `202` returns a field named `jobId`, or that every `Location` header is safe to call directly. The adapter must validate response schemas, allowed hosts/paths, authentication, and endpoint semantics. Never call an arbitrary URL from a provider response if doing so could introduce SSRF or cross trust boundaries.

## 9. Polling Provider Jobs

When a provider supports polling, workers query the job using `provider_job_id` or the operation URL. Use a polling schedule with backoff instead of polling tightly.

Example strategy:

- Poll faster in the first few seconds if the provider usually finishes quickly.
- Gradually widen the interval between polls for long-running jobs.
- Add jitter so multiple workers do not hit the provider in lockstep.
- Honor `Retry-After` or rate limits if returned by the provider.
- Stop polling upon reaching a terminal state or when the operation moves to manual reconciliation.
- Enforce a maximum deadline to detect stuck jobs or unresponsive providers.

Pseudocode example:

```java
Duration nextDelay(int attempt, Duration retryAfter) {
    if (retryAfter != null) {
        return retryAfter;
    }

    long baseSeconds = Math.min(60, 2L * (1L << Math.min(attempt, 5)));
    long jitterSeconds = ThreadLocalRandom.current().nextLong(0, 4);
    return Duration.ofSeconds(baseSeconds + jitterSeconds);
}
```

This is an illustrative algorithm; cap the exponent, total duration, and poll count per real policy. Never sleep a worker while holding a database transaction or long-lived lock. Persist `next_poll_at`, release the lease, and let the scheduler/queue trigger the next check.

## 10. Callbacks from Providers

Some providers send webhooks when a job changes state. Callbacks can reduce polling, but do not completely replace reconciliation: webhooks can arrive late, duplicate, arrive out of order, or be dropped.

Upon receiving a callback, the broker must:

1. Verify the provider's webhook signature, mTLS, or authentication mechanism.
2. Check timestamps/nonces to mitigate replay risks.
3. Look up the provider job mapping within the appropriate account/tenant scope.
4. Deduplicate by event ID or version so duplicate callbacks cause no side effects.
5. Process events in valid order; never let a stale callback overwrite a newer state.
6. Re-read job/resource state from the provider if the payload is untrusted or lacks a reliable version.
7. Update the broker operation and write an audit log.

A callback is merely a signal that a change may have occurred. If a provider webhook lacks signatures or strong authentication, never treat the callback payload as sole proof to mark `succeeded`.

## 11. The Gap When the Provider Accepts a Job Before the Broker Persists the Job ID

This is a critical failure window:

1. The broker sends `CreateDatabase` to the provider.
2. The provider accepts it and creates `job-8842`.
3. The connection drops before the broker receives the response, or the process crashes before writing the job ID.
4. The broker operation still exists without a `provider_job_id`.

If the broker blindly resends the resource creation command, the provider may create a second database. To recover, design for this when sending the request:

- Generate a stable idempotency key from the broker operation ID or request fingerprint.
- Pass the key to the provider if supported by the API and reuse the exact key on retries.
- Attach the broker operation ID or instance ID to resource metadata/tags if supported by the provider.
- On timeout, query the provider by idempotency key/tag before resending the create command.
- Persist the normalized request payload and provider account/region for reconciliation.
- If it cannot be determined whether the provider accepted the command, move the operation to `RECONCILING` instead of immediately recreating.

A provider request ID only aids lookup if the provider supports searching by that ID. Never assume a request ID is equivalent to an idempotency key.

## 12. Retries, Idempotency, and Indeterminate Errors

The broker must distinguish retrying status queries from retrying resource-creating/mutating commands.

| Scenario | Recommended Behavior |
|---|---|
| `GET` provider job times out | Retry polling with backoff; `GET` typically causes no side effects |
| Provider returns `429` | Respect rate limits/`Retry-After` and slow down |
| Provider returns `5xx` during poll | Bounded retry; keep state indeterminate |
| Create command times out before receiving job ID | Look up by idempotency key/tag before resending |
| Provider reports job failed due to quota | Mark terminal failure or wait for condition change per policy; do not retry infinitely |
| Provider reports job does not exist | Check retention, account/region, and resource state before concluding |
| Duplicate callback | Deduplicate by event ID/version |
| Two workers poll/update same operation | Use leases, optimistic locking, or atomic claims |

Idempotency must be enforced in both the broker and the provider adapter. A broker operation may be processed multiple times due to message redelivery, yet the business outcome should occur only once. If the provider does not support idempotency, the adapter must perform read-before-retry and reconciliation.

## 13. Timeouts and Reconciliation

A provider job may run longer than the broker expected. When the deadline expires, do not automatically mark it failed if the provider is still running or the state is unclear. Distinguish:

- **Job still running:** keep tracking with adjusted polling intervals and deadline.
- **Job failed:** map the error and determine whether retry is possible.
- **Job not found:** check provider retention, account, region, and resource tags.
- **Provider API unreachable:** keep state indeterminate, alert, and perform bounded retries.
- **Job completed but resource is not in desired state:** run a verify/repair step or mark failed per policy.
- **Resource exists but job ID is missing:** search by broker tag or provider resource reference to reconnect the mapping.

Reconciliation can query both the job and the resource. Job state answers whether the provider workflow finished; resource state answers what state the actual resource is currently in. Both states may diverge briefly under eventual consistency.

Never automatically delete a resource just because a job returns `NOT_FOUND`. The job record may have aged past retention while the resource still exists. Verify resource ID, tags, account, and ownership before cleanup.

## 14. Mapping Provider Errors to OSB Errors

When a provider job fails, the broker must convert technical errors into platform-appropriate descriptions without leaking internal data.

| Provider Error | Internal Handling | `last_operation` |
|---|---|---|
| Quota exhausted | Persist normalized provider error code and suggest remediation conditions | `failed`, concise description |
| Region unavailable | Do not retry infinitely; allow user to choose another region if applicable | `failed` |
| Permission denied | Check provider account/role; alert operations | `failed` |
| Rate limit | Retry polling/commands safely with backoff | `in progress` while retries remain |
| Provider outage | Keep operation in progress within retry policy window | `in progress`, clear decision after deadline |
| Partially created resource | Run compensation or move to intervention-required state | `in progress` during recovery, then `failed` if unresolved |

`description` must not expose provider stack traces, credentials, administrative URLs, or sensitive account IDs. Internal logs can retain protected error codes and correlation IDs for operator tracing.

## 15. Java Model Example for Operation Mapping

An internal model can separate broker operations and provider operations:

```java
public record BrokerOperation(
        String operationId,
        String instanceId,
        OperationType type,
        BrokerOperationState state,
        String requestFingerprint) {
}

public record ProviderOperationReference(
        String provider,
        String accountId,
        String region,
        String jobId,
        String requestId,
        String resourceId) {
}

public enum OsbOperationState {
    IN_PROGRESS,
    SUCCEEDED,
    FAILED
}
```

The records above are illustrative models. A real persistence model needs timestamps, leases, attempt counts, error summaries, API versions, and a one-to-many relationship if a broker operation orchestrates multiple provider jobs.

### Provider Adapter

```java
public interface ProviderJobClient {

    ProviderJobSnapshot getJob(
            ProviderOperationReference reference);

    ProviderResourceSnapshot getResource(
            ProviderOperationReference reference);
}

public record ProviderJobSnapshot(
        String jobId,
        String rawState,
        boolean terminal,
        String errorCode,
        String safeMessage) {
}
```

The adapter is responsible for calling the right provider endpoint, authenticating, parsing the response, and converting it into an internal snapshot. The application service should not assemble provider URLs from raw `jobId` strings or depend on vendor-specific JSON responses.

## 16. Worker Updating the Broker Operation

Workers can pick up operations due for polling, claim them with a short lease, call the provider outside a transaction, and persist results using optimistic locking.

Illustrative pseudocode:

```java
public void process(BrokerOperationRecord operation) {
    if (!operationRepository.claim(operation.id(), workerId, leaseDuration)) {
        return;
    }

    try {
        ProviderJobSnapshot job = providerJobClient.getJob(
                operation.providerReference());

        ProviderResourceSnapshot resource = null;
        if (job.terminal() && isProviderSuccess(job.rawState())) {
            resource = providerJobClient.getResource(
                    operation.providerReference());
        }

        OperationDecision decision = stateMapper.map(job, resource);
        operationRepository.applyDecision(
                operation.id(), operation.version(), decision);
    } catch (TransientProviderException ex) {
        operationRepository.scheduleRetry(
                operation.id(), nextPollAt(operation.attemptCount()),
                safeErrorCode(ex));
    } finally {
        operationRepository.releaseLease(operation.id(), workerId);
    }
}
```

This is pseudocode; adjust transaction and lease semantics to match your persistence technology. Never hold a database transaction open while calling a provider. When updating, check the version/lease so callbacks or other workers cannot overwrite a newer state. If a worker crashes before `finally`, the lease must expire automatically.

## 17. Integrating with Spring Cloud Open Service Broker `last_operation`

In Spring Cloud Open Service Broker, the `getLastOperation()` handler (or equivalent API for your library version) should read from the broker operation store. It should not call the provider directly on every platform polling request.

Responsibility split:

- Provider poller/callback updates `provider_state` and `broker_state`.
- State mapper decides whether the operation has finished.
- Operation store persists `osb_state`, safe description, and update timestamp.
- `last_operation` adapter reads the record and maps it into the framework's response model.

Pseudocode example:

```java
public Mono<GetLastServiceOperationResponse> getLastOperation(
        GetLastServiceOperationRequest request) {

    return operationRepository.find(
                    request.getServiceInstanceId(),
                    request.getOperation())
            .switchIfEmpty(Mono.error(new OperationNotFoundException()))
            .map(operation -> GetLastServiceOperationResponse.builder()
                    .state(operation.osbState().wireValue())
                    .description(operation.safeDescription())
                    .build());
}
```

Model names, accessors, and return types must match the Spring Cloud Open Service Broker version in use. The example underscores the rule that polling endpoints only read persisted state, without executing provider jobs or creating new operations.

## 18. Securing Provider Job References

A provider job ID itself might not be secret, yet the job-query endpoint usually requires provider credentials and can reveal resource details. The broker must:

- Store provider account/project, region, and resource scope alongside the job ID.
- Avoid putting provider job IDs, admin URLs, or provider tokens into OSB responses unless necessary.
- Encrypt or restrict access to sensitive provider references per policy.
- Authenticate callbacks via signatures/mTLS and validate against replay.
- Allow only authorized workers to poll or cancel jobs.
- Never allow clients to supply an arbitrary `provider_job_id` for the broker to query; only use mapped and ownership-verified references.
- Mask tokens and sensitive payloads in logs/traces.
- Validate host/path of provider operation URLs before calling them to prevent SSRF.

The broker operation ID is not a credential either. When the platform calls `last_operation`, the broker must still authenticate the platform and verify that the operation belongs to the right instance/tenant.

## 19. Observability and Alerting

To operate multi-layer workflows, logs and metrics must correlate broker operations with provider jobs without leaking sensitive information.

Useful log fields:

- `brokerOperationId`, `serviceInstanceId`, `operationType`.
- `providerName`, `providerAccountAlias`, controlled `providerJobId`.
- `correlationId`, `attempt`, `providerState`, `brokerState`.
- Timestamps for request intake, provider acceptance, polls, and completion.
- Normalized error codes, without raw secrets or unfiltered response bodies.

Metrics to monitor:

- Count of broker operations currently `in progress` by provider and operation type.
- Time from broker acceptance to provider job completion and to resource readiness.
- Count of jobs exceeding deadlines or not found.
- Provider polling error rates, HTTP 429s, and 5xxs.
- Queue lag, expired leases, retry counts, and reconciliation backlog.
- Count of operations in `UNKNOWN`/`RECONCILING` state.
- Rate of provider jobs succeeding while resource verification fails.

Alert when operations exceed duration thresholds per service type, when provider job IDs are unusually missing, or when many operations fail reconciliation. A long job is not always an error; alert thresholds should be grounded in real latency distributions and provider SLAs.

## 20. Testing Mapping and Recovery

Testing must cover the divergence between the two operation layers:

| Scenario | What to Verify |
|---|---|
| Provider returns job ID | Broker operation / provider job mapping is persisted durably |
| Provider returns resource ID without job | Adapter tracks resource state properly |
| Provider returns request ID instead of job | Does not mistakenly use request ID as polling key |
| Broker restart | Worker resumes polling from persisted mapping |
| Timeout after provider acceptance | Idempotency key/tag finds job/resource without duplicates |
| Provider job `RUNNING` | OSB `last_operation` returns `in progress` |
| Provider job `COMPLETED` but resource not ready | Broker does not return `succeeded` yet |
| Provider job `FAILED` | OSB operation transitions to `failed` with safe description |
| Unknown provider state | Moves to reconciliation, never treated as success |
| Duplicate or out-of-order callback | Deduplicated and never overwrites newer state |
| One operation with multiple provider jobs | Completes only when all mandatory steps reach terminal state |
| Two workers process concurrently | Lease/version prevents conflicting updates |
| Job exceeds retention | Broker still returns persisted outcome or reconciles resource per policy |

Maintain contract tests for each provider adapter using response fixtures, integration tests against provider sandboxes where available, and fault injection for timeouts/crashes. Test `last_operation` independently to verify the endpoint serves persisted state even when the provider is temporarily unreachable.

## 21. Common Design Mistakes

**Using the provider job ID as the OSB operation ID:** leaks provider details and couples the platform contract to the provider. Generate a separate broker operation ID.

**Saving only the broker operation ID:** workers cannot resume polling the provider after a restart. Persist the provider job reference and its scope.

**Treating a request ID as a job ID:** a request trace ID may not support status queries. Adapters must understand response semantics.

**Marking `succeeded` as soon as the provider job reports completed:** the resource may not be ready or in its desired state yet. Verify the resource before finishing the operation.

**Immediately retrying create commands after a timeout:** the provider may already have accepted the command. Look up by idempotency key/tag before resending.

**Polling too aggressively:** triggers rate limits and increases provider costs. Use backoff, jitter, and `Retry-After`.

**Letting callbacks overwrite newer states:** late stale events can regress an operation from succeeded back to running. Use event versions, trusted timestamps, or re-read from the provider.

**Storing only one provider job ID per operation:** multi-resource workflows will overwrite earlier jobs. Use a one-to-many relationship and aggregate state.

**Deleting mappings as soon as the provider job expires past retention:** the broker loses data for auditing or reconciliation. Retain final outcomes and provider resource mappings under a separate retention policy.

## 22. Implementation Sequence for a Service Broker

When integrating providers with asynchronous tasks, follow this sequence:

1. Identify which OSB operations may run asynchronously and when the platform accepts `accepts_incomplete`.
2. Generate broker operation IDs independent of all provider identifiers.
3. Design the operation store and provider operation mapping with account/region/resource scopes.
4. Build adapters distinguishing job IDs, resource IDs, request IDs, and operation URLs.
5. Pass idempotency keys or broker resource tags when calling providers.
6. Persist provider job references immediately upon response; cover timeout/crash windows with lookups and reconciliation.
7. Build pollers or callback handlers with authentication, deduplication, backoff, and leases.
8. Normalize provider states to broker states and then to OSB `last_operation` states.
9. Verify the actual resource before marking an operation succeeded.
10. Test restarts, duplicates, out-of-order callbacks, provider outages, job retention, and multi-job workflows.
11. Configure metrics/logs/alerts and retention for operations and provider references.

When the broker keeps broker operation IDs separate from provider job IDs, stores durable mappings, and verifies resource state before concluding operations, the platform can rely on a stable OSB contract while the broker absorbs individual provider differences. This forms the foundation for safely integrating asynchronous cloud APIs, Kubernetes control planes, and long-running infrastructure workflows.
