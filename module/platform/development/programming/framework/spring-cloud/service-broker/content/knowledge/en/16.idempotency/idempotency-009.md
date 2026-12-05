# Recovery Mechanism After a Failure Between Calling the Provider and Saving State

## The Problem of Two Systems Outside One Transaction

A service broker typically has to coordinate two independent state stores:

- The broker's own data store holding service instances, bindings, operations, and mappings to provider resources.
- The provider system that actually creates, updates, or deletes databases, clusters, queues, volumes, or credentials.

When a broker provisions a PostgreSQL instance, it may call the provider API to create the database and then write `provider_resource_id` and `READY` state into its internal database. These two actions do not reside in the same ACID transaction. The provider may have created the database successfully, yet the broker stops before saving the result. Upon restart, the broker sees only an unfinished operation and cannot be certain how far the provider progressed.

If the broker blindly re-issues the create command, a second database, duplicate credentials, or unexpected billing charges can appear. If the broker declares failure and ignores the created resource, that resource becomes an orphan. Therefore, recovery must rely on **idempotency, durable operation traces, and reconciliation with the provider**.

In the `SPRING_CLOUD_SERVICE_BROKER` module, provision, update, deprovision, and binding operations all need to handle this scenario. Spring Cloud Open Service Broker provides the Open Service Broker API (OSB API) integration layer; the application must still design the coordination mechanism between internal state and provider-side effects.

## Why Can't We Rely on a Single HTTP Call?

Suppose the broker sends a resource-creation request and waits for the provider response. Several outcomes can occur:

1. The broker process stops before sending the request.
2. The provider receives the request but has not finished executing it.
3. The provider creates the resource, but the response is lost on the network.
4. The broker receives a successful response, but crashes before committing to the database.
5. The broker commits to the database, but loses connectivity before acknowledging the job or responding to the platform.

In cases 3 and 4, the broker cannot deduce the provider outcome merely from a request timeout or an incomplete internal transaction. **A timeout does not prove the provider did not execute the operation.** This is the single most important insight when designing retries.

No ordinary transaction automatically spans both the broker's database and the provider's API. Without both systems participating in a shared distributed transaction protocol, the broker cannot guarantee a resource-creation command runs strictly once using local transactions alone. The practical goal is an *effectively once* outcome: requests may be resent, but the same business intent does not produce unintended duplicate resources.

## Four Recovery Principles

| Principle | How to Apply | Benefit |
|---|---|---|
| Record intent before calling provider | Persist the operation and work to perform in a local transaction. | The broker knows the request was accepted even if a worker crashes. |
| Use a stable idempotency key | Every retry of the same intent reuses the same provider idempotency key. | The provider can return the existing result instead of creating a new resource. |
| Look up before re-executing | Search for the resource by key, deterministic name, or operation marker. | Detects side effects that already occurred before the broker saved the result. |
| Reconcile on uncertain states | Compare the operation record against actual state on the provider. | Restores mappings and avoids mistakenly creating or deleting resources. |

These principles must work together. Having an operation log without a way to identify the provider resource still makes recovery difficult after a lost response. Having an idempotency key without persisting it stably can cause a retry after restart to accidentally generate a new key.

## Writing the Operation and Outbox Before Calling the Provider

When receiving an OSB API request, the broker should record the business intent in its database before executing side effects. For asynchronous operations, a transactional outbox can save the operation and the event to process within the same transaction.

Example provision intake transaction:

1. Validate `instance_id`, `service_id`, `plan_id`, and parameters.
2. Compute the provision intent fingerprint and determine a stable operation key.
3. Create an operation record in `PENDING` state.
4. Create an outbox record containing the provision command for a worker to process.
5. Transition the instance to internal state `PROVISIONING`.
6. Commit a single database transaction.
7. After commit, a worker reads the outbox and calls the provider.

```mermaid
flowchart TD
    R["OSB request"] --> V["Validate and create intent"]
    V --> TX["Broker DB transaction"]
    TX --> OP["Save PENDING operation"]
    TX --> OB["Save outbox event"]
    TX --> ST["Instance = PROVISIONING"]
    OP --> COMMIT["Commit"]
    OB --> COMMIT
    ST --> COMMIT
    COMMIT --> W["Worker reads outbox"]
    W --> P["Call provider with stable key"]
    P --> REC["Persist provider result and state"]
```

The transactional outbox guarantees that persisting the operation and enqueuing the job into the outbox either commit together or roll back together. It prevents situations where the broker saved the operation without dispatching a job, or dispatched a job without a corresponding operation record.

The outbox does not by itself solve the transaction gap between broker and provider. A worker can still call the provider successfully and crash before marking the event complete. Therefore, the worker must be able to receive the event again and execute safely using an idempotency key or reconciliation.

## Idempotency Keys Must Remain Stable Across Retries and Restarts

An idempotency key represents a specific business intent. The broker must persist that key before calling the provider and reuse it across every retry of the same operation.

A key can be constructed from components:

```text
provider_idempotency_key = HMAC(
    broker_secret,
    provider_name | operation_type | resource_id | operation_id
)
```

This is an illustrative formula. `operation_id` must be generated and persisted once when the broker accepts the intent, never regenerated each time a worker retries. If the provider restricts key length or format, the broker must encode the digest into a compliant format.

The key scope must distinguish distinct valid operations. For example:

- Retrying the same provision for the same `instance_id` must reuse that provision operation's key.
- A new update on an existing instance must get a new operation ID, even if it is the same kind of update as a prior one.
- Deprovision gets its own key rather than reusing the provision key.
- Each binding has its own operation based on the `(instance_id, binding_id)` pair and operation type.

Do not construct keys solely from `instance_id` and `operation_type`, because one instance can have multiple valid updates. Conversely, do not generate a new random UUID on each retry, as the provider will treat each attempt as a separate request.

If the provider supports `Idempotency-Key`, the broker sends that stable key in the header or field prescribed by the provider. Providers typically retain the result of the first request and return the corresponding result upon receiving the same key again. The provider's key retention window also matters: if the broker retries after the provider has expired the key, the broker must look up the resource before issuing another create command.

## Using Deterministic Resource Identifiers When the Provider Lacks Idempotency Keys

Not every provider offers an idempotency API. In that case, the broker can derive a deterministic resource name from broker IDs and attach markers for lookup.

Example:

```text
instance_id:       inst-orders-001
provider_name:     pg-prod-a
provider_resource: broker-inst-orders-001
operation_marker:  broker-op-provision-8f31
```

The broker can use the name `broker-inst-orders-001` when requesting database creation and attach a tag/label `broker-operation-id=...` if supported by the provider. When retrying after a failure, the broker looks up by name or marker first:

- If the resource does not yet exist, proceed to create it.
- If the resource already exists and the marker matches, recognize it as the result of the prior operation and persist the mapping.
- If the resource exists but the marker or configuration mismatches, stop automatic execution and handle the conflict/reconciliation.

A deterministic name is not absolute proof that the resource belongs to the operation. Verify provider account, project, tenant, owner tags, and key attributes before adopting that resource as the broker's own. Never hijack a resource with a colliding name created by another user or system.

If the provider lacks idempotency keys, lacks a lookup API, and also disallows attaching markers, the broker cannot reliably distinguish "provider did not execute" from "provider executed but response was lost." For creation operations with heavy side effects, place the operation into `RECONCILIATION_REQUIRED` or a manual queue instead of blindly retrying.

## Critical Scenario: Provider Succeeded but Broker Has Not Saved State

This is the most common failure window. The sequence may unfold as follows:

```mermaid
sequenceDiagram
    participant B as Broker worker
    participant P as Provider
    participant DB as Broker database
    B->>DB: Read PENDING operation + idempotency key K
    B->>P: Create resource, key K
    P-->>B: Success, resource R-123
    Note over B: Process crashes before persisting
    Note over DB: Operation remains CALLING_PROVIDER
    B->>DB: After restart, re-read operation and key K
    B->>P: Look up key K or retry with same key K
    P-->>B: Return resource R-123
    B->>DB: Save provider_resource_id=R-123
    B->>DB: Operation=SUCCEEDED, instance=READY
```

Recovery workflow:

1. A new worker picks up the non-terminal operation.
2. It reads the stored provider idempotency key and provider request metadata.
3. It queries the provider by key, operation marker, or deterministic resource name if supported by the API.
4. If a matching result is found, it verifies configuration and ownership.
5. It persists `provider_resource_id`, outcome, and instance state in a local transaction.
6. It marks the operation `SUCCEEDED` and finishes the job.

If the provider supports idempotency keys without a separate lookup API, the worker can retry the same request with the same key per the provider contract. When the provider returns the stored response, the broker proceeds to persist the result. Never generate a new key for this retry.

## Recovery Matrix by Crash Point

| Failure Point | Broker Trace | Safe Recovery |
|---|---|---|
| Before intake transaction | No operation/outbox exists yet. | Platform retries request; broker accepts it as new. |
| After committing operation/outbox, before worker calls provider | Operation `PENDING`, outbox unfinished. | Worker reads outbox again and begins processing. |
| During provider call, outcome unknown | Operation `CALLING_PROVIDER`. | Look up by key/marker; if still undetermined, reconcile. |
| Provider created resource, response lost | Broker lacks provider ID. | Retry with same provider key or search by marker/deterministic name. |
| Broker received response, crashed before persisting | Operation still non-terminal. | Reuse key or lookup to retrieve result and save mapping. |
| Broker committed result, crashed before acking job | Operation already terminal, message may be redelivered. | Worker reads terminal operation and completes message without calling provider. |
| Provider executed partial workflow | Operation has a checkpoint or is at a specific step. | Reconcile per step; resume or compensate per workflow. |

Every crash point must leave a durable trace sufficient for a worker to know which operation and which provider call it is recovering. If the broker fails to persist request identity, keys, or checkpoints, distinguishing a retry from a new request after restart becomes very hard.

## Designing Operation Records and Checkpoints

An operation record can store:

```text
broker_operation
----------------
operation_id
resource_type
resource_id
operation_type
request_fingerprint
provider_name
provider_idempotency_key
provider_resource_id
provider_request_reference
state
step_name
attempt_count
lease_until
last_error_code
started_at
updated_at
completed_at
```

These fields are a suggested internal model. `provider_request_reference` can be a request/job ID returned by the provider; storing the full payload is not always necessary. `step_name` and `attempt_count` help workers resume multi-step workflows. `lease_until` allows reclaiming jobs held by a worker when its process dies.

Internal states may include:

| State | Meaning |
|---|---|
| `PENDING` | Operation persisted, provider not called yet. |
| `CALLING_PROVIDER` | Worker is calling the provider or prior call outcome is undetermined. |
| `PROVIDER_CONFIRMED` | Side effect confirmed on provider; persisting result in broker. |
| `RECONCILIATION_REQUIRED` | Outcome cannot be determined via ordinary retries. |
| `SUCCEEDED` | Result durably persisted and instance state updated. |
| `FAILED` | Operation failed and failure outcome recorded. |

These are internal states, not the OSB API `last_operation` `state` values. When responding to `last_operation`, the broker maps non-terminal states to `in progress`, success to `succeeded`, and failure to `failed` strictly per contract.

## Transactional Outbox and Re-Runnable Workers

Workers should treat messages from the outbox/queue as potentially delivered multiple times. Do not assume the queue delivers strictly once. A safe worker needs to:

1. Receive `operation_id` from the message.
2. Acquire a lease or lock on the operation to prevent multiple workers from executing simultaneously.
3. Read the operation; if already `SUCCEEDED` or `FAILED`, ack the message and finish.
4. If non-terminal, use the persisted provider key to look up or continue execution.
5. Persist the result and state within a transaction.
6. Ack the message only after the result has been durably persisted.

Pseudo-SQL example for claiming an operation:

```sql
UPDATE broker_operation
SET lease_until = :new_lease,
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state NOT IN ('SUCCEEDED', 'FAILED')
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
```

The worker proceeds only if the claim succeeds. In a multi-replica system, a fencing token or monotonically increasing revision is needed so an old worker cannot overwrite a new worker's result after a lease expires. Leases alone without fencing can still let a stalled worker send commands after another worker has taken over the operation.

## Request Fingerprints and Detecting Different-Intent Retries

Idempotency does not mean every request with the same `instance_id` is identical. An instance can have one provision, multiple updates, and one deprovision. The broker must determine whether two requests share the same intent or request two different changes.

A request fingerprint can be built from normalized data:

```text
fingerprint = HMAC(
    broker_secret,
    operation_type | resource_id | service_id | plan_id | canonical_parameters
)
```

When receiving a request matching an existing key:

- If the fingerprint matches and the operation is running, return the corresponding acceptance/operation result.
- If the fingerprint matches and the operation has completed, return a consistent result per the OSB API contract.
- If the resource matches but the fingerprint differs, determine whether it is a valid new operation or conflicts with a running operation; never merge two different intents into one.

Canonicalization must be deterministic: sort object keys, normalize data types, and handle defaults consistently. Do not store plaintext passwords/tokens merely to compare fingerprints. For sensitive parameters, use HMAC with a secret or fingerprint non-sensitive attributes sufficient to distinguish requests.

## Applying to Provision, Update, Binding, and Deprovision

Each operation type has distinct side effects and recovery strategies:

| Operation | Side Effect | Recovery Strategy |
|---|---|---|
| Provision | Creates a new resource. | Stable idempotency key, deterministic name/marker, lookup before re-creating. |
| Update | Modifies current configuration or plan. | Persist desired state and revision; read provider state before re-applying. |
| Bind | Creates credentials, role, grant, or policy. | Key by `(instance_id, binding_id)`; look up credential/resource by binding marker. |
| Unbind | Revokes credentials or permissions of a binding. | Verify whether permissions are already revoked; repeat revocation safely. |
| Deprovision | Deletes the instance resource. | Verify resource existence; delete by saved resource ID and treat already-deleted state as idempotent success if provider permits. |

For multi-step updates, a saga or workflow checkpoint can be used. For example, a configuration change involves expanding a volume, updating database config, and restarting. If the restart step fails after the volume already expanded, the broker must persist completed steps, evaluate actual state, and resume or run controlled compensation. Not every change can be rolled back safely; compensation is a new business action, not an automatic transaction reversal.

For deprovision, the provider may return "not found" when retrying deletion of a resource deleted on the previous attempt. Once the broker verifies the resource belonged to the operation, its non-existence can be treated as reaching the target state. Never treat every `404` as success if the URL or resource ID could be mis-scoped.

## Example Coordinator Recovering via Idempotency Key

The pseudocode below illustrates a provision flow. Class names and signatures represent an internal domain design, not fixed APIs of Spring Cloud Open Service Broker:

```java
public Mono<Void> processProvision(String operationId) {
    return operationRepository.findById(operationId)
            .switchIfEmpty(Mono.error(new OperationNotFoundException()))
            .flatMap(operation -> {
                if (operation.isTerminal()) {
                    return Mono.empty();
                }

                return provider.findByIdempotencyKey(
                                operation.providerIdempotencyKey())
                        .flatMap(existing -> verifyOwnershipAndConfiguration(
                                existing, operation))
                        .switchIfEmpty(Mono.defer(() ->
                                provider.createResource(
                                        operation.desiredConfiguration(),
                                        operation.providerIdempotencyKey())))
                        .flatMap(resource -> transactionOperator.transactional(
                                instanceRepository.attachProviderResource(
                                        operation.resourceId(), resource.id())
                                .then(operationRepository.markSucceeded(
                                        operationId, resource.id()))))
                        .then();
            });
}
```

This snippet only describes the concept. In a real implementation, `findByIdempotencyKey` and `createResource` depend on provider capabilities; `switchIfEmpty` must only create a new resource after the lookup has completed and confirmed no resource exists. Add leases/fencing, error handling, timeouts, fingerprint verification, and proper transaction boundaries. Never keep a database transaction open while calling the provider.

If the provider lacks a lookup-by-idempotency-key API, replace the lookup step with searching by resource name or persisted marker. If neither capability exists, transition to reconciliation rather than assuming safe retries.

## Reconciliation When the Outcome Remains Unknown

Reconciliation is the process of comparing broker state against actual provider state to resolve discrepancies. It is especially critical when:

- The provider timed out with no definitive response.
- The provider completed, yet the broker had not persisted it.
- A worker died right after a side effect.
- The provider executed only part of a workflow.
- An operation exceeded its deadline, yet the resource materialized late.

A reconciliation workflow can include:

1. Querying overdue operations or operations in `RECONCILIATION_REQUIRED`.
2. Looking up the provider by idempotency key, provider job ID, resource name, or ownership marker.
3. Verifying the resource belongs to the right broker, tenant, and operation.
4. Comparing actual configuration against the stored desired state.
5. If the resource matches and the operation completed, updating the mapping and marking the operation succeeded.
6. If the resource does not yet exist, retrying with the same key when the provider guarantees idempotency.
7. If only partially completed, resuming from the checkpoint or running defined compensation.
8. If ownership or outcome cannot be verified, retaining the intervention-required state rather than arbitrarily deleting or creating resources.

```mermaid
flowchart TD
    O["Non-terminal / overdue operation"] --> Q["Query provider by key, job ID, or marker"]
    Q --> F{"Resource found?"}
    F -->|"Yes"| V["Verify owner and desired state"]
    V --> M{"Matches?"}
    M -->|"Yes"| S["Persist mapping and SUCCEEDED"]
    M -->|"No"| C["RECONCILIATION_REQUIRED / conflict handling"]
    F -->|"No"| I{"Is idempotent retry safe?"}
    I -->|"Yes"| R["Retry with same key"]
    I -->|"No"| C
```

Reconciliation should run periodically and can also be triggered immediately upon detecting a timeout. Limit query counts, apply backoff, and cap load on the provider so an outage does not trigger a storm of lookup requests.

## Protecting Data and Recovery Traces

Operation records and the outbox assist recovery, yet they can hold sensitive data. Apply these principles:

- Never store plaintext passwords, tokens, or private keys in the outbox or logs.
- Store only provider credential references or secret IDs; actual secrets live in a secret store.
- Restrict read permissions on operation payloads and the outbox to appropriate service accounts.
- Encrypt sensitive data at rest and in transit.
- Do not treat idempotency keys as credentials; keys are technical identifiers and still require protection per system policy.
- Retain enough audit records to trace who/what initiated an operation, while applying retention and masking rules.
- Use HMAC or controlled hashing when generating fingerprints from data containing secrets.

Do not log full request bodies merely to investigate retries. Log `operation_id`, `resource_id`, provider request references, attempt counts, state transitions, and normalized error codes instead.

## Testing Crash Windows

A meaningful idempotency test must inject failures at points between calling the provider and persisting state, not merely send the same request twice under normal operation.

| Injection Point | Expectation After Restart/Retry |
|---|---|
| After writing outbox, before worker picks up job | Job gets processed once worker recovers. |
| After provider receives request, before returning response | Broker looks up/retries with same key and creates no duplicate resource. |
| After provider creates resource, before broker persists ID | Broker locates the exact resource and persists the mapping. |
| After persisting result, before acking queue | Worker reads terminal operation and does not call provider again. |
| Two workers claim the same operation | Lease/fencing or unique constraint prevents duplicate side effects. |
| Provider times out yet resource was still created | Operation routes to reconciliation, never retries with a new key. |
| Provider completes only part of an update workflow | Broker resumes from checkpoint or compensates per policy. |

Key assertions:

1. Only one provider resource exists for one provision intent.
2. Every retry of the same operation uses the same provider idempotency key.
3. The final `provider_resource_id` matches the verified resource.
4. The operation is never marked `SUCCEEDED` before results and mappings are persisted.
5. Worker restarts do not lose operations or leave unrecoverable jobs.
6. Operations with undetermined outcomes remain in reconciliation state rather than automatically flipping to succeeded.
7. New requests with different fingerprints are not mistakenly merged into an old operation.

## Implementation Checklist

1. Operations are persisted before calling the provider.
2. Outbox and operation commit in the same transaction when enqueuing jobs.
3. Provider idempotency keys are generated once and stored durably.
4. Retries do not generate new keys for the same operation.
5. The broker supports lookup by provider key, resource name, or marker where feasible.
6. Workers use leases/fencing for safe multi-replica execution.
7. Terminal operations are checked before calling the provider.
8. Provider timeouts are treated as unknown outcomes, never assumed failures.
9. Provider resource mappings and operation states are persisted in a local transaction.
10. Reconciliation exists for overdue operations or unknown outcomes.
11. Multi-step updates have checkpoints and compensation policies.
12. Fingerprints distinguish same-intent retries from valid new requests.
13. Secrets are never written in plaintext to the outbox, fingerprint logs, or application logs.
14. Crash-injection tests cover points between provider calls and persistence.

## Conclusion

Failures occurring between when a provider executes a side effect and when a broker persists state represent a critical boundary of idempotency. The broker must persist operations beforehand, use stable provider keys, design re-runnable workers, look up resources after timeouts, and reconcile when outcomes remain uncertain. With Spring Cloud Open Service Broker, these mechanisms belong in the domain coordinator, repositories, outbox, and provider adapters so provision, update, binding, and deprovision operations can recover after restarts without creating duplicate resources or corrupting platform state.
