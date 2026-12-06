# Idempotency and Preventing Duplicate Resource Creation on Request Retries

In an Internal Developer Platform (IDP), developers can submit requests to create databases, namespaces, buckets, queues, or deployment environments via portal, CLI, or API. These operations often take several seconds or minutes because the workflow must evaluate policies, call cloud providers, configure permissions, and update the service catalog. While waiting, browsers can time out, network connections can drop, or users may click the submit button multiple times. The client may not know whether the first request was already processed and sends it again.

If every submission triggers a new operation, the system may provision multiple databases, create multiple namespaces, or launch identical workflows. Consequences include higher costs, orphaned resources, inconsistent configurations, and uncertainty over which resource is the official outcome. Conversely, if the system rigidly blocks every similar request, users might fail to create a valid new resource when they genuinely intend to start another provisioning run.

Idempotency and deduplication solve two related yet distinct problems. Idempotency ensures that resending the same operation intent produces no unintended side effects. Deduplication detects and handles duplicate requests or resources according to business rules. An IDP needs to combine them with durable state storage, concurrency control, safe retries, and reconciliation against external provisioning systems.

## 1. Scenarios Causing Duplicate Resource Creation

A self-service request can be re-sent for many reasons:

- The user clicks Submit twice because the UI does not respond immediately.
- The browser or CLI times out even though the server is still processing.
- The client loses connectivity after the server received the request but before receiving the response.
- An API gateway or proxy retries the request per network policy.
- The user refreshes the page and resubmits the form.
- A workflow worker restarts and the queue redelivers the message.
- An event is redelivered after a consumer fails to acknowledge processing in time.
- A provisioning step succeeded at the provider, but the workflow failed to record the result in the internal database.

For example, a developer requests a PostgreSQL database for `order-service` in the staging environment. The IDP accepts the request, calls the provider to create the database, and waits for the result. The database is created, but the response from the provider or from the IDP is lost in transit. The user only sees a timeout. If they resubmit it as a new request, the IDP could create a second database.

The difficulty is that a timeout does not mean the operation failed. It only means the client did not receive a result within the wait window. The system needs a way for the client to ask about the same operation again and receive the same result, even if initial processing has already finished or is still running.

## 2. What Is Idempotency?

An operation is idempotent when executing it once or repeating it multiple times with the same intent leads to the same final state without creating unintended extra business effects.

Examples:

- Setting a resource's state to Ready multiple times keeps it in the Ready state.
- Resending a resource creation request with the same idempotency key returns the same operation and the same resource.
- Requesting to assign a team as owner of a service that already belongs to that team does not create duplicate owner records.

A non-idempotent operation can produce extra side effects on each run:

- Every call to the create-database API spawns a new instance.
- Every processing pass of an event sends another notification email.
- Every run of a permission-grant step creates another duplicate policy binding.

Idempotency does not mean every similar request must return the exact same response in all circumstances. It means the same operation identifier, same scope, and same request content must be handled under a consistent contract.

### 2.1. How Do Idempotency and Deduplication Differ?

| Concept | Core Question | Typical Mechanism | Example |
|---|---|---|---|
| Idempotency | What happens if the same operation is resent? | Idempotency key, persisted results, and operation state | Retrying a database creation request returns the existing operation |
| Request deduplication | Do two requests with different IDs represent the same business request? | Business key, request fingerprint, uniqueness rules | Two tabs submit the same request for a DB on the same service/environment |
| Resource uniqueness | Are multiple resources of this kind permitted within this scope? | Unique constraint, natural key, policy | Each service has only one primary database in staging |
| Event deduplication | Will a redelivered message be processed twice? | Event ID, inbox table, processed marker | Consumer applies the `ResourceProvisioned` event only once |

An idempotency key handles retries of the same intent. It does not by itself stop two clients from creating the same resource using two different keys. To prevent business-level duplicates, add a business key or appropriate uniqueness constraint.

## 3. Distinguishing Request ID, Idempotency Key, Operation ID, and Resource ID

These identifiers often appear together but serve different purposes:

| Identifier | Created By | Scope | Purpose |
|---|---|---|---|
| Request ID | Gateway or server | A single HTTP transport call | Traces one HTTP call |
| Idempotency key | Client or server per contract | One retried business intent | Identifies resends of the same operation |
| Operation ID | IDP | One workflow handling a request | Tracks long-running progress |
| Resource ID | IDP or resource manager | One logical resource | References the created resource |
| Provider resource ID | Cloud/provider | One physical object | Maps to the actual infrastructure resource |
| Correlation ID | Calling system or workflow | A related processing chain | Joins logs, events, and execution steps |

A retry carries a new request ID while keeping the same idempotency key. Those retries point to the same operation ID and ultimately the same resource ID. If an operation intentionally creates a new resource, the client generates a new idempotency key.

Do not use the request ID as the idempotency key because each retry usually gets a new request ID. Likewise, do not use the resource ID as the operation ID: a single resource can go through many operations such as provision, resize, rotate credentials, and delete.

## 4. Designing an Idempotency Key

An idempotency key is a token representing a single operation intent. The client generates the key once when the user confirms the action and preserves it across all retries of that intent.

A good key should be:

- Unique within the defined scope.
- Sufficiently random to avoid collisions and resist guessing.
- Free of passwords, tokens, personal data, or sensitive business details.
- Sent verbatim across retries.
- Governed by a published retention period.
- Bound to the caller, tenant, operation type, and request content.

You can use a UUID or a random string with sufficient entropy. Avoid deriving keys solely from service names or timestamps, as valid requests can collide or external parties could guess them.

### 4.1. Key Scoping

Keys must be partitioned so one tenant cannot accidentally or intentionally claim another tenant's key. A storage scope can be:

**tenant ID + principal ID + operation type + idempotency key**

Depending on the security model, you may use tenant and client application instead of individual principal. What matters is that the scope remains stable across retries and prevents one user's request from retrieving another user's operation outcome.

For example, two teams could both use the string `create-db-001`, but scoping by tenant and principal keeps them from colliding. The IDP must still verify access permissions to the operation when returning results.

### 4.2. Sending the Key in the API

A database creation API can use a header:

~~~http
POST /platform/v1/resources/databases
Idempotency-Key: 7b4e1b7e-2f5b-4e6d-9f6c-8a7a3c5e9d10
Content-Type: application/json
~~~

~~~json
{
  "serviceId": "svc-order",
  "environmentId": "env-staging",
  "engine": "postgresql",
  "size": "small",
  "backupPolicy": "standard"
}
~~~

The client must reuse this exact key on retry because it does not know how far the first request progressed. If the user changes `size` from `small` to `medium`, that is a different intent; the client must generate a new key or prompt the user to confirm creating a new operation.

### 4.3. A Key Is Not Authentication Proof

An idempotency key only identifies an operation. It does not replace an access token, session, request signature, or authorization. When a client resends a key, the server must still authenticate the caller and verify permission to view the corresponding operation or resource.

Never allow anyone who merely knows a key to fetch responses containing endpoints or resource details. Response replay must be protected by the same authorization rules as regular operation queries.

## 5. Request Fingerprinting and Detecting Key Misuse

The server must verify whether a resent request genuinely matches the original content. A request fingerprint can be created by normalizing the payload and hashing the canonical representation.

A fingerprint typically includes:

- HTTP method or operation type.
- API version.
- Tenant and business scope.
- Resource type and outcome-determining attributes.
- Canonicalized body.
- Headers that affect semantics.

Do not include volatile fields that do not affect business semantics—such as request timestamp or trace ID—in the fingerprint. Otherwise, retries of the same intent could produce different fingerprints.

For example, these two JSON payloads have different field ordering but identical content:

~~~json
{"serviceId":"svc-order","size":"small","engine":"postgresql"}
~~~

~~~json
{"engine":"postgresql","serviceId":"svc-order","size":"small"}
~~~

If you hash raw JSON strings, the two payloads will have different hashes. Canonicalization must normalize key order, number representation, default values, and syntactic differences that do not change meaning.

Core rules:

- Same scope, same key, same fingerprint: return the existing operation or result.
- Same scope, same key, different fingerprint: reject with a conflict error.
- Different key but same business identity: apply deduplication or uniqueness rules.

Example response when a key is reused with different content:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
~~~

~~~json
{
  "code": "IDEMPOTENCY_KEY_REUSED",
  "message": "The idempotency key was already used for a different payload.",
  "operationId": "op-01J9A2B3"
}
~~~

The server must never silently treat a new request as the old operation if the content differs, as the user might believe they created a resource with the new configuration while the system returns the old one.

## 6. Persisting Idempotency Records Durably

Keys cannot be stored solely in the memory of a single API instance. When a server restarts, a request routes to another instance, or a worker runs on another node, local memory is no longer a shared source of truth.

The IDP must store idempotency records in durable storage, typically alongside the operation store. A record can contain:

| Field | Meaning |
|---|---|
| `scope` | Tenant, principal/client, and operation type |
| `key` | Idempotency key |
| `request_hash` | Fingerprint of the normalized payload |
| `operation_id` | Operation created for this intent |
| `resource_id` | Logical resource once identified |
| `state` | Processing state |
| `response_status` | HTTP status or result code to replay |
| `response_body/reference` | Stored result or safe reference |
| `created_at` | Intake timestamp |
| `expires_at` | Expiration timestamp per policy |
| `last_updated_at` | Most recent update timestamp |

A unique constraint on the `scope` and `key` pair is critical so two concurrent requests cannot each create separate records. Checking and then inserting in two separate steps introduces a race condition.

Illustrative schema:

~~~sql
CREATE TABLE idempotency_record (
    scope_key       VARCHAR(256) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    operation_id    VARCHAR(64) NOT NULL,
    resource_id     VARCHAR(64),
    state           VARCHAR(32) NOT NULL,
    response_status INTEGER,
    response_body   JSON,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_key, idempotency_key),
    UNIQUE (operation_id)
);
~~~

This schema is illustrative only. A production system must specify response encryption, read access controls, indexes for pruning expired records, payload size limits, and sensitive-data storage rules. You can store a response reference instead of the full body if the output contains permission-sensitive data or should not be kept long.

### 6.1. Recording the Key Before External Side Effects

A safe sequence is typically:

1. Authenticate the request and validate the schema.
2. Normalize the payload and compute the fingerprint.
3. Within a transaction, attempt to create the idempotency record along with the operation in the `Accepted` state.
4. If the key already exists, read the existing record and compare fingerprints.
5. If the key is new, commit the record before any worker executes side effects.
6. The worker picks up the operation and executes the workflow.

Persisting the record before calling the provider creates a durable reference point. If the API instance crashes after commit, another worker can still locate the operation and proceed.

Never keep a database transaction open across cloud provider calls. Providers can take many seconds or time out; long transactions hold locks and hurt scalability. Use operation state and workers to decouple intake from long-running execution.

## 7. Handling Two Concurrent Requests

A common bug is checking for a key first and then creating the resource:

1. Request A queries and does not find the key.
2. Request B also queries and does not find the key.
3. Both A and B call the provider.
4. Two resources are created before the system detects a duplicate.

This is a race condition. An in-memory lock on one server is insufficient when the API runs multiple replicas. Synchronization must happen at the data layer or via a distributed coordinator with appropriate reliability.

Common safeguards include:

- Unique constraint or atomic insert for the idempotency record.
- Transactions to create the record and operation consistently.
- Row locks or compare-and-swap on state transitions.
- Time-bounded leases/locks for the worker executing an operation.
- Fencing tokens or versions so a stale worker cannot overwrite a newer worker's result.
- Unique constraints on business keys if business rules permit only one resource in a given scope.

For example, Request A wins the insert. Request B hits a unique conflict, reads A's record, compares the fingerprint, and returns the same operation ID. Only the worker bound to that operation is permitted to proceed with provisioning.

### 7.1. Locks Do Not Replace Durable State

Distributed locks help reduce multiple workers processing the same operation, yet a lock can expire while an old worker is still running or temporarily disconnected from the lock service. Relying solely on locks still allows two workers to execute side effects.

Operations need a version or fencing token. When a worker acquires a new lease, the token increments; state updates must verify the active token. Target systems should also receive an idempotency token if supported. With providers that do not support fencing, combine external IDs, tags, and reconciliation to avoid duplicates.

## 8. State Machine for an Idempotent Request

A provisioning operation often runs long and may be retried across multiple layers. A state machine clarifies when a request has been accepted, when the resource is being created, and when the result has been verified.

| State | Meaning | Handling When Same Key Is Received |
|---|---|---|
| Accepted | Request is valid and recorded | Return the same pending operation |
| Validating | Checking policy, quota, and dependencies | Return the same operation |
| Provisioning | Calling provider or configuring resource | Return the same operation; do not start a new workflow |
| Reconciling | External outcome is unclear; reconciling | Return the same operation and verifying status |
| Succeeded | Resource is ready and recorded | Replay the success result |
| Failed | Operation ended with a confirmed error | Replay the error or guide creating a new operation per policy |
| Cancelled | Cancelled per rules | Replay the cancelled status |
| NeedsAttention | Cannot self-verify or requires human intervention | Return the same operation and support guidance |

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Provisioning: Policy passes
    Validating --> Failed: Policy or quota fails
    Provisioning --> Succeeded: Provider confirms and inventory updated
    Provisioning --> Reconciling: Timeout or unclear outcome
    Reconciling --> Succeeded: Matching resource found
    Reconciling --> Provisioning: Confirmed not created, safe retry
    Reconciling --> NeedsAttention: Unable to determine outcome
    Provisioning --> Failed: Confirmed terminal error
    Accepted --> Cancelled: Cancelled before side effect
    Validating --> Cancelled: Cancelled before side effect
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
    NeedsAttention --> [*]
~~~

Not every state needs to be exposed externally with the same granularity. However, the server must persist enough internal state to handle retries, investigation, and resuming workflows after restarts.

### 8.1. In-Progress Request

If the same key arrives while the operation is still `Accepted`, `Validating`, or `Provisioning`, the server does not create a new operation. It can return `202 Accepted` with the operation ID and status polling URL:

~~~http
HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-01J9A2B3
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-01J9A2B3",
  "state": "Provisioning",
  "resourceId": null
}
~~~

The client can poll `GET /operations/op-01J9A2B3` or keep resending the request with the same key per contract. Both refer to the same operation.

### 8.2. Completed Request

If the operation is already `Succeeded`, the server returns the stored result or the current state of that same resource. The response can include an `Idempotency-Replayed: true` header so the client knows it received a replayed result.

Never call the provider again just to reconstruct the response. If the resource was deleted after the operation succeeded, retrying the old key must still not recreate the resource. The user must submit a new intent with a new key to create a new resource.

### 8.3. Failed Request

The contract must distinguish pre-side-effect errors from uncertain outcomes:

- Validation or policy failures prior to calling the provider can be saved as the terminal result for that key. If the user fixes the payload, they generate a new key.
- Transient failures prior to side effects can allow the workflow to keep retrying within the same operation.
- Timeouts after issuing a command to a provider must transition to `Reconciling` rather than jumping to failure.
- Verified terminal errors can replay the same error outcome when the old key is retried; a fresh attempt requires a new key.

Rules must be published so clients do not automatically generate a new key on every network error, spawning parallel operations.

## 9. Business-Key Deduplication

An idempotency key only recognizes retries of a single intent. Users can accidentally submit two requests with different keys that both target the same logical resource.

Examples:

- Two browser tabs submit the form to create a database for `order-service` in staging.
- A pipeline and a developer simultaneously initialize a namespace for the same application.
- An automation script resends a request but generates a new key after a timeout.

If business rules dictate only one primary database per service/environment pair, the IDP needs a business key such as:

**tenant + resource type + service ID + environment ID + role**

This uniqueness constraint prevents two requests with different idempotency keys from creating a logical resource that is not allowed to have multiple instances.

### 9.1. Choosing the Right Business Key

A business key must reflect business rules rather than just a name string:

| Case | Candidate Business Key | Note |
|---|---|---|
| One primary database per service/environment | tenant, service ID, environment ID, role | Replicas or shards need distinct roles |
| One namespace per application/environment | tenant, cluster ID, application ID, environment ID | Namespace display name may vary |
| One bucket per storage purpose | tenant, service ID, data purpose | Multiple buckets may exist by classification |
| One preview environment per pull request | repository ID, pull request number, lifecycle scope | Different pull requests are different resources |
| One permission grant request per principal | tenant, principal ID, target ID, permission set | Consider duration and approvals |

Do not make the unique key overly broad. If a service legitimately needs multiple databases for `primary`, `analytics`, and `archive` roles, a key consisting only of service ID and environment ID will block valid resources.

### 9.2. Unique Constraints at the Data Store

Checking a business key with a query before inserting still suffers from race conditions. If two concurrent requests both observe no existing resource, both can insert a record.

Enforce the rule with a unique constraint or atomic operation at the authoritative data store. When a conflict occurs, the API should return the existing resource if the caller has permission, or a conflict error with guidance if requests cannot be merged.

~~~sql
CREATE UNIQUE INDEX one_primary_database_per_service_env
ON platform_resource (
    tenant_id,
    service_id,
    environment_id,
    resource_role
)
WHERE resource_type = 'database'
  AND lifecycle_state IN ('Requested', 'Provisioning', 'Ready');
~~~

This is an illustrative example. Index predicates must suit the database engine and lifecycle rules. When a resource is deleted or archived, the organization must decide whether the business key can be reused, requires a cooldown period, or needs approval.

## 10. Provider Reconciliation When Outcomes Are Unclear

A major challenge is that the IDP and cloud providers rarely share a single transaction. The IDP may persist an operation to its database, call a provider to create a resource, and crash before storing the provider ID. Upon restart, the IDP does not know whether the command succeeded.

This cannot be solved merely by retrying the HTTP request. The system must reconcile against actual state at the provider.

### 10.1. Using Provider Idempotency Tokens

If the provider supports client tokens or idempotency tokens, the IDP should pass a stable token derived from the operation. Every retry of that operation reuses the same token so the provider recognizes the duplicate command.

The provider token should be persisted alongside the operation so a new worker can resume with it. Never generate a fresh token on each worker retry.

### 10.2. Attaching Metadata to Locate Created Resources

If the provider lacks idempotency tokens, the IDP can attach tags or labels when creating the resource:

- Platform operation ID.
- Platform resource ID.
- Appropriate tenant or project ID.
- Resource fingerprint or correlation ID.

After a timeout, the controller searches for resources carrying matching metadata. If exactly one resource is found and its configuration checks out, it links the provider ID to the existing record instead of creating a new one.

If multiple resources share the same operation ID, the workflow should transition to `NeedsAttention` or a controlled cleanup process. Never delete a resource solely by name, as it might belong legitimately to another operation.

### 10.3. When No Resource Is Found

Not finding a resource right after a timeout does not prove the provider never created it. Provider APIs may have eventual consistency or delayed inventory views. Use retry/backoff and a bounded reconciliation window. Only after confirming non-existence under defined criteria should the worker reissue the provisioning command.

~~~mermaid
flowchart TD
    A["IDP sends create resource command"] --> B{"Provider response received?"}
    B -- "Yes" --> C["Save external ID and verify"]
    B -- "Unclear / timeout" --> D["Move operation to Reconciling"]
    D --> E["Lookup by provider token or platform tags"]
    E --> F{"Resource found?"}
    F -- "Yes, exactly one" --> G["Link existing resource"]
    F -- "Yes, multiple" --> H["NeedsAttention and exception handling"]
    F -- "Not found yet" --> I["Retry lookup with backoff"]
    I --> J{"Sufficient evidence not created?"}
    J -- "No" --> I
    J -- "Yes" --> K["Retry command with same provider token"]
    K --> B
    C --> L["Operation Succeeded"]
    G --> L
~~~

## 11. Idempotency in Multi-Step Workflows

A provisioning request may span multiple steps: quota check, network rule creation, database creation, secret configuration, catalog registration, and notifications. The entire workflow cannot always run inside a single transaction.

Each step needs its own state, inputs/outputs, and retry policy. Step keys can be derived from:

**operation ID + step name + step version**

Examples:

| Step | Side Effect | Safe Retry Strategy |
|---|---|---|
| Validate quota | Reads data | Can rerun against the same snapshot or re-check per policy |
| Reserve quota | Updates quota | Record a reservation keyed by unique operation ID |
| Create database | Calls provider | Use provider token or reconcile by tags |
| Configure access | Creates role/binding | Use deterministic name/ID and check state before creating |
| Register catalog | Writes catalog entry | Upsert by platform resource ID |
| Publish event | Sends message | Transactional outbox with stable event ID |
| Notify owner | Sends notification | Use notification key or accept controlled at-least-once |

Never assume retrying the entire workflow is safe. If the database was already created but catalog registration failed, the workflow should resume at the catalog step or reconcile—not rerun database creation blindly.

### 11.1. Sagas and Compensation

For workflows with multiple side effects, a Saga can coordinate steps and compensating actions upon failure. For instance, if quota was reserved and the database created but networking failed, the system may retain the resource for troubleshooting or delete it per policy.

Compensation is not an atomic rollback. A database that was created and may already hold data cannot simply be treated as if it never existed. Compensating actions must be designed around business rules, audited, and may require approval.

## 12. Event Deduplication and Transactional Outbox/Inbox

Workflows often emit events for inventory, audit, notifications, and downstream systems to update state. A message broker may redeliver an event if a consumer fails to acknowledge in time. Consumers must handle duplicates.

### 12.1. Transactional Outbox

If the IDP marks a resource `Ready` and then publishes an event, two failures can happen:

- Database commit succeeds, but event publishing fails.
- Event publishing succeeds, but the database transaction rolls back.

A transactional outbox solves this by writing the resource change and the outbox event inside the same database transaction. A separate publisher reads the outbox and sends messages. Even if the publisher sends duplicates, consumers still deduplicate by event ID.

### 12.2. Inbox or Processed-Event Table

A consumer can record processed event IDs in the same transaction as its business update:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(128) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

When receiving an event, the consumer tries inserting the `consumer_name` and `event_id` pair. If it already exists, the message is a duplicate and side effects are skipped. Recording the marker and updating business data must share the same transaction to avoid marking an event processed when the business change failed to commit.

Outbox/inbox makes at-least-once delivery much safer. It does not magically provide global exactly-once semantics across distributed systems; each side effect still needs an idempotent contract or reconciliation mechanism.

## 13. HTTP Semantics and API Contracts

The API must specify how keys and responses behave in every scenario:

| Scenario | Recommended Behavior |
|---|---|
| New key, valid payload | Create operation, return `202` or `201` per contract |
| Same key, same payload, operation running | Return same operation, typically `202` |
| Same key, same payload, operation completed | Replay saved result |
| Same key, different payload | `409 Conflict` |
| Missing key on endpoint requiring idempotency | `400 Bad Request` |
| Expired key | Per policy; never silently recreate if duplicate risk exists |
| Key from another scope | Do not leak record; treat as new key in scope or reject per policy |
| Business key already exists | Return existing resource or conflict per business rules |

### 13.1. Status Codes and Responses

For long-running actions, `202 Accepted` fits when the server accepted the operation but has not completed it. Responses should include:

- Operation ID.
- Current state.
- Status polling link.
- `Retry-After` if the client should poll.
- Resource ID once known.

When a request repeats after completion, the server can replay the original status code and body or return a response referencing the current operation. Consistency of contract and avoiding new side effects are what matter.

### 13.2. Headers and TTL

The API can publish idempotency record retention via docs or response metadata. TTL must exceed any reasonable client retry window and align with operation duration. For high-value resource provisioning, retain operation history or tombstones longer than the hot key window.

Never delete an in-flight record solely because its TTL elapsed. Unfinished operations must continue being tracked until reaching a terminal state or manual intervention.

## 14. Managing Expired Keys and Re-Creation Operations

Too short a TTL causes late retries to create a second resource. Too long a TTL inflates storage and can block legitimate reuse of keys. Separate the lifetimes:

- **Hot idempotency window:** how long responses and keys are kept for normal retries.
- **Operation history:** how long operation logs and resource links are retained for traceability.
- **Business uniqueness lifetime:** how long business rules prevent duplicate logical resources.
- **Tombstone period:** how long traces of deleted keys or resources remain to stop stale retries from unexpectedly recreating objects.

When a key expires, the server needs explicit rules. For completed operations, keep a tombstone holding key hash, fingerprint, operation ID, and resource ID to catch late retries. Simply deleting the entire record causes stale requests to look brand new.

When users genuinely want a new resource after deleting an old one, they must initiate a new intent with a new key and satisfy the business uniqueness policy. If rules permit only one resource per service/environment, recreation may require confirming the old resource has ended its lifecycle.

## 15. User Experience on Request Retries

Idempotency needs support from the UI, not just the backend.

Portals and CLIs should:

- Generate a key when the user confirms a new action.
- Preserve the key across all retries of that same action.
- Display statuses: Accepted, Processing, Verifying, Completed, or Needs Support.
- On timeout, guide users to check the existing operation instead of clicking create again.
- If the payload changes, explain that this is a new request requiring a new key.
- Provide an operation page showing history, resource ID, and failed step.
- Prevent simultaneous duplicate submissions from multiple buttons or UI events.

Disabling the Submit button after the first click reduces double-clicks, but that is only a UX polish. The backend must still enforce idempotency because requests can be resent by proxies, workers, or other clients.

### 15.1. Behavior on Disconnection

If a client loses connectivity after sending a request:

1. Keep the same idempotency key and payload.
2. When reconnected, resend the request with the same key or query the operation if its ID is already known.
3. If the server returns an in-progress operation, continue monitoring it.
4. If the server returns a saved success result, display the same resource.
5. If the server returns a conflict due to a different fingerprint, clearly show that the key belongs to another request and ask the user to review.

Never auto-generate a new key on every background retry. Doing so defeats backend deduplication.

## 16. Security and Privacy

Idempotency records may contain tenant, principal, payload hash, resource ID, and response references. Protect them as internal operational data.

Principles to enforce:

- Scope keys by tenant and appropriate principal/client.
- Check authorization on every operation read or replay.
- Never store raw secrets or tokens in request body snapshots.
- Hash or strip sensitive fields before fingerprinting if they do not affect semantics.
- Never put keys into URLs, public logs, or unnecessary analytics.
- Bound key length and format to prevent storage abuse.
- Rate-limit new key creation and operation lookups.
- Enforce retention and access controls on idempotency records.
- Audit key conflicts, abnormal retries, and cross-scope access attempts.

If a payload includes a secret affecting resource configuration, the fingerprint must distinguish values without storing plaintext secrets. Use HMAC with a securely managed key to produce stable fingerprints instead of storing raw values or dictionary-crackable hashes.

## 17. Measuring Idempotency and Deduplication Effectiveness

A system can implement idempotency and still misbehave if provider reconciliation is slow or business keys are wrong. Metrics to track include:

| Metric | Meaning |
|---|---|
| Idempotency replay rate | Share of requests recognized as retries of existing operations |
| Key/payload conflict rate | Share of same key with different fingerprint |
| Concurrent duplicate attempts | Count of concurrent requests competing for a key or business key |
| Duplicate resource incidents | Actual duplicate resources detected |
| Provider reconciliation rate | Share of timeouts requiring provider reconciliation |
| Reconciliation success rate | Share of timeouts where outcome was successfully found/verified |
| Stuck operation count | Operations remaining in intermediate states past thresholds |
| Idempotency storage growth | Volume of retained records and tombstones |
| Retry success rate | Share of retries completing without duplicate side effects |
| Business uniqueness conflict rate | Share of requests blocked because logical resource already exists |

Break down metrics by resource type, provider, client, and environment. A high replay rate may signal unstable networks or overly short UI timeouts; a high conflict rate may reflect clients misusing keys or forms mutating payloads during retries.

## 18. Testing Idempotency

Testing must cover the request API, workflow, database, and provider adapter. Key scenarios:

1. Send a request with a new key and confirm only one operation is created.
2. Resend the same key and payload after completion; confirm same operation and resource ID.
3. Resend the same key while the operation is running; confirm no new worker or resource is spawned.
4. Reuse the same key with a different payload; confirm conflict error and no second side effect.
5. Send two concurrent requests with the same key; confirm unique constraint lets only one record win.
6. Send two different keys with the same business key; confirm uniqueness policy is enforced.
7. Simulate a timeout after the provider created the resource but before the IDP saved the external ID; confirm reconciliation finds the existing resource.
8. Restart a worker mid-workflow; confirm the operation resumes from durable state.
9. Redeliver the same event multiple times; confirm the consumer applies side effects only once.
10. Test key expiration, tombstones, and late retries.
11. Test that keys from another tenant cannot read the operation outcome.
12. Delete the resource and resend the old key; confirm it does not automatically recreate the resource.

### 18.1. Failure-Window Testing

A valuable test simulates crashes in specific windows:

- Before the idempotency record is committed.
- After the record commits, before the worker picks up the operation.
- After the provider creates the resource, before saving the external ID.
- After the resource is recorded, before publishing the event.
- After the consumer updates data, before acknowledging the message.

Upon every restart, the system must converge to a valid state: one logical resource, the exact number of physical resources dictated by business rules, and one traceable operation outcome.

## 19. End-to-End Example: Creating a Database with Safe Retries

Suppose the Commerce team requests a PostgreSQL database for `order-service` in staging. Business rules allow one primary database per service and environment.

**Step 1: Client forms intent.** The portal generates idempotency key `K1` and submits the request with service ID, environment ID, engine, and size.

**Step 2: IDP intake.** The API authenticates the user, validates schema and permissions, computes fingerprint `H1`, and creates an idempotency record alongside operation `OP1` in one transaction. A unique constraint guarantees only one record exists for the scope and key `K1`.

**Step 3: Business uniqueness check.** The IDP checks whether a primary database already exists for that service/environment pair. If not, it reserves the business key so another request cannot create a duplicate.

**Step 4: Provisioning.** The worker sends a command to the provider with a token tied to `OP1`, while attaching the platform resource ID and operation ID to the resource's metadata.

**Step 5: Client timeout.** The database is created, but the response never reaches the browser. The portal keeps key `K1` and resends the same request.

**Step 6: Replay.** The API finds record `K1`, confirms the fingerprint is still `H1`, and returns operation `OP1` in `Provisioning` or `Succeeded`. No new operation is created.

**Step 7: Reconciliation.** If the previous worker crashed before storing the provider ID, a new worker looks up the resource by provider token or tags, verifies the configuration, and binds the external ID to the existing logical resource.

**Step 8: Completion.** The IDP updates the resource to `Ready`, emits an event via outbox, and returns the resource ID to the portal. Subsequent retries with `K1` return the same outcome.

If another user sends key `K2` requesting a primary database for the same service/environment, the business uniqueness constraint detects a conflict. The IDP can return the existing resource if the caller is authorized and the request is equivalent, or return `409 RESOURCE_ALREADY_EXISTS` with guidance to view the current resource.

## 20. Common Pitfalls

- **Generating a new key per retry:** the server treats each submission as a new intent and can create multiple resources.
- **Only disabling the Submit button in the frontend:** proxies, CLIs, or workers can still resend requests.
- **Storing keys in one API instance's memory:** restarts or load balancing erase recognition.
- **Checking key before inserting non-atomically:** two concurrent requests can both pass the check.
- **Using idempotency keys instead of business uniqueness:** two different keys can still create the same logical resource.
- **Returning old results when the same key is sent with a different payload:** users mistakenly assume their updated configuration was applied.
- **Blindly retrying the provider after timeouts:** a resource created before a lost response gets created a second time.
- **Marking `Failed` before knowing what the provider did:** subsequent retries may produce duplicate side effects.
- **Purging idempotency records too early:** late retries are no longer recognized.
- **Leaving operations in `Provisioning` forever:** missing reconciliation or timeout policies.
- **Treating distributed locks as the sole guarantee:** expired leases can leave old workers executing side effects.
- **Skipping event deduplication:** consumers may emit duplicate notifications or apply updates twice.
- **Skipping authorization checks on replay:** someone holding a key without permissions can read resource details.
- **Assuming exactly-once by default:** distributed systems require designing for at-least-once delivery with idempotent side effects and reconciliation.

## 21. Implementation Roadmap in an IDP

Platform teams can build this capability step by step:

1. **Classify operations:** identify which APIs produce side effects and which operations need idempotency and business uniqueness.
2. **Define the contract:** specify key format, scope, TTL, fingerprint, replay responses, and conflict errors.
3. **Design persistence:** create idempotency records, operation records, unique constraints, and retention rules.
4. **Build the state machine:** define states, transitions, retry policies, and reconciliation.
5. **Integrate providers:** use client tokens, tags, or external lookups to determine provisioning outcomes.
6. **Protect multi-step workflows:** step keys, outbox/inbox, sagas, and compensation when needed.
7. **Update clients:** preserve keys across retries, display operation state, and never generate new keys on timeout.
8. **Test concurrency and failure windows:** simulate double submits, timeouts, crashes, and event replays.
9. **Roll out by resource group:** start with high-cost or hard-to-reclaim operations.
10. **Monitor and refine:** track replays, conflicts, duplicate resources, stuck operations, and reconciliation.

Prioritize operations creating costly or hard-to-reclaim resources such as databases, storage, networking, and production environments. Once the contract stabilizes, apply the same model to permission grants, pipeline creation, catalog registration, and other workflows.

## 22. Conclusion

Idempotency allows the same operation intent to be resent repeatedly without creating extra business side effects. Deduplication and business uniqueness stop requests with different keys from creating duplicate logical resources. Both mechanisms must be backed by clearly scoped keys, request fingerprints, durable records, unique constraints, and a state machine capable of resuming after restarts.

In an IDP, provider calls and multi-step workflows cannot always live inside a single transaction. Consequently, the system needs provider tokens or metadata for reconciliation, outbox/inbox patterns for events, per-step retry design, and cautious handling of uncertain states. When the portal, API, workers, and provider adapters all honor this contract, users can safely retry requests after timeouts or disconnects without accidentally creating extra resources.
