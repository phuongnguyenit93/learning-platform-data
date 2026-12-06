# Resubmitting Requests Causes Duplicates Due to Missing Idempotency Controls

> **Chapter:** Pitfalls and Incidents  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) helps developers create services, provision resources, and deploy via a service catalog, templates, self-service APIs, policy guardrails, and golden paths. Provisioning typically flows through asynchronous APIs, queues, workers, and providers. When a client times out, users refresh or resend the request because they do not know whether the previous attempt was processed. If the platform lacks idempotency controls, a single intent to create a service/database/namespace can spawn multiple resources, extra costs, and duplicated side effects. Idempotency ensures the same intent is processed safely across retries and duplicate deliveries.

## 1. Symptoms: One Click Creates Two or More Resources

A developer clicks "Create database." The portal spins for a long time and reports a timeout. Unsure whether the request reached the server, the developer clicks again. The second attempt returns `202` and the portal shows a successful operation. Minutes later, two nearly identical databases appear in the cloud account; one has a backup policy and the other does not. The catalog references only one resource while billing doubles.

Common manifestations:

- One submission spawns multiple operations for the same intent.
- Page refreshes resend create requests.
- Clients retry after timeouts even though the server already persisted the operation.
- Queue redelivery causes workers to call provider create again.
- Two workers process the same request concurrently.
- Lost provider responses prevent the adapter from knowing the resource was created.
- Browser double-clicks generate two distinct idempotency contexts.
- API gateways retry `POST` calls without an idempotency contract.
- Developers recreate resources because the portal does not show prior status.
- Resources share similar names yet differ in IDs, owners, or configuration.
- Cleanup accidentally deletes a resource actively used by another workload.
- Billing increases even though the catalog records only one resource.

The issue is not that users click multiple times. Distributed systems naturally redeliver requests, messages, or callbacks; responses can be lost after side effects occur. Provisioning APIs must be designed so retries do not repeat unintended side effects.

**Idempotency turns retries from a risky action into a controlled recovery mechanism.**

## 2. Idempotency, Retry, and Deduplication Solve Different Problems

These concepts are related, yet not interchangeable.

| Concept | Question | Mechanism |
|---|---|---|
| Retry | Should the operation be attempted again? | Error classification policy, backoff, deadline |
| Deduplication | Have we seen this event/request before? | Event ID, unique key, inbox/dedup store |
| Idempotency | Does executing the same intent multiple times produce the same logical outcome? | Stable key, atomic record, deterministic behavior |
| Reconciliation | Did the prior side effect already occur? | Provider lookup and desired/observed comparison |
| Compensation | What if a workflow created partial side effects? | Authorized compensating action |

### Retry Is Not Automatically Safe

Retry merely repeats a call. If a create endpoint is not idempotent, retrying can create extra resources. If the provider outcome is unclear, reconcile before retrying.

### Deduplication Alone Is Insufficient

Event ID deduplication prevents reprocessing the exact same message, yet two requests with different event IDs can still express the same intent. Idempotency must identify business intent and handle concurrency.

### Idempotency Does Not Mean Ignoring Every Subsequent Request

The same key with the same payload should return the existing operation's result. The same key with a different payload must be flagged as a conflict; never silently return an old result for a different request.

## 3. Why Responses Get Lost After Side Effects Already Occurred

A request traverses multiple components. No single atomic transaction spans the browser, gateway, IDP database, queue, worker, and provider.

### Classic Timeout Scenario

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as IDP API
    participant DB as Operation Store
    participant W as Worker
    participant P as Provider
    C->>A: POST create
    A->>DB: Persist operation
    DB-->>A: Commit
    A-->>C: 202 Accepted
    C--xA: Response lost / client timeout
    W->>P: Create resource
    P-->>W: Resource created
    W->>DB: Store provider resource ID
    Note over C: Client cannot know whether first request succeeded
    C->>A: Retry POST
    A->>DB: Lookup idempotency key
    DB-->>A: Existing operation
    A-->>C: Same operation ID and current state
~~~

The client only knows no response arrived. It cannot tell whether the server never received the request, persisted it, enqueued it, the provider created the resource, or the worker updated the operation.

### Ambiguous Outcomes

After a timeout at the provider boundary, possible outcomes include:
- Request never reached the provider.
- Provider rejected before any side effect.
- Provider accepted and is processing.
- Resource created, response lost.
- Resource partially created before provider errored.
- Provider finished, yet inventory is not yet consistent.

Never classify every timeout as failure. Maintain `Unknown`/`Reconciling` until evidence clarifies.

## 4. Create APIs Must Support Idempotency Keys

The client generates a stable key per business intent and sends that key on every retry.

### Reference Request

~~~http
POST /v1/databases
Idempotency-Key: 7f3a9c2e-9d4f-4c21-a65e-3b2f6a1e9c10
Content-Type: application/json
~~~

~~~json
{
  "serviceId": "svc-invoice-api",
  "environment": "staging",
  "profile": "managed-postgres-private",
  "name": "orders"
}
~~~

### Contract Specifications

- Header/field carrying the idempotency key and valid format.
- Key scope: tenant, principal, operation type, or endpoint.
- Request fingerprint used to detect differing payloads.
- Key and result retention duration.
- Behavior for new key, duplicate key with matching payload, and duplicate key with differing payload.
- Behavior when operation is running, completed, or failed.
- Behavior upon key expiry.
- Authorization during replay or operation queries.
- Whether response status/body remain consistent.
- Handling of provider idempotency and unknown outcomes.

### Return the Same Operation Reference

If a key was already used with the same request fingerprint, the API returns the existing operation ID and current state. Never create a new operation merely because the client resent the request.

## 5. Generate Keys per Business Intent, Not per Click

Keys must be generated once per logical action and preserved across retries.

### Key Generation Sources

- Client generates a UUID when the user initiates a submission and keeps it until a clear outcome returns.
- Server issues a key when accepting a pre-identified workflow.
- SDK/CLI generates a key and preserves it inside the retry context.
- Platform issues an operation token when the client already has a stable draft/request ID.

### Never Generate a New Key per Retry

If a browser refresh causes the frontend to mint a new UUID, the server sees a brand-new request. Keys must live in client state/drafts or be server-issued upfront; generate a new key only when the user intentionally starts a distinct intent.

### Keys Are Not Business IDs

An idempotency key identifies a single intent submission within a scope and time window. Service IDs or resource names have longer lifecycles and can be used to look up resources, yet should not blindly replace idempotency keys. Two valid updates to the same service need two separate operations.

## 6. Key Scoping: Preventing Cross-Tenant/Principal Collisions and Replays

A key is meaningful only within its defined scope. The same key string from two different tenants must never resolve to the same operation.

### Recommended Scope

- Tenant/account/project.
- Authenticated principal or authorized client.
- Operation type/capability.
- API version or resource namespace where semantics differ.

### Unique Constraint

You can define a unique key on the tuple `(tenant_id, principal_scope, operation_type, idempotency_key)`. Choosing `principal_scope` requires considering delegation: if a user submits on behalf of a team, retries from an authorized workload/SDK may need to resolve to the same authorized client scope. Document and test the scope explicitly.

### Never Use Keys as Credentials

A key is not a bearer token and does not prove authorization to view an operation. Every replay/status lookup must still authenticate and authorize the caller by tenant, resource, and operation scope.

## 7. Request Fingerprints: Same Key Must Represent Same Content

If the same idempotency key arrives with a different payload, the API must detect the change. Otherwise, the server might return an old operation for a new request or apply the wrong configuration.

### Fingerprints Must Canonicalize

Hash the business-meaningful fields:
- Resource type and capability.
- Target service, tenant, and environment.
- Resource name/profile/region.
- Normalized configuration intent.
- Requested dependencies and policy-relevant options.

Exclude fields that change per submission without altering intent:
- Request timestamp.
- Trace/correlation ID.
- Retry counter.
- Client IP/user-agent unless used as policy input.
- Presentation fields such as locale.

### Canonicalization

Normalize JSON field ordering, default values, enum casing, whitespace, and numeric/unit representations before hashing. Define clear semantics for omitted fields versus explicit defaults; otherwise, two logically identical payloads may look different.

### Conflict Response

Same key with a different fingerprint should return a conflict (e.g., `409`) with a reason code like `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`. Avoid leaking sensitive old payload contents; guide the caller to mint a new key if this is genuinely a new intent.

## 8. Persistence Must Be Atomic with Claiming the Key

Checking for a key and then inserting the operation in two steps without a transaction or unique constraint creates a race condition.

### Race Condition

Two concurrent requests with the same key:
1. Request A looks up the key and finds nothing.
2. Request B looks up the key and also finds nothing.
3. Both create operations.
4. Two workers execute provider creates.
5. Two resources get created.

### Mitigation

- Unique constraint in the datastore on scope + key.
- Insert the idempotency record and operation in a single transaction.
- Commit request fingerprint and operation ID together.
- On insert conflict, read the existing record and compare fingerprints.
- Only one operation is authorized to launch side effects.
- Use state/version guards when claiming steps.

### Avoid Check-Then-Act

An in-memory mutex fails across multiple API replicas or process restarts. Distributed locks can supplement, yet unique constraints and transactional state provide durable guarantees.

### Example Operation Creation Transaction

~~~sql
BEGIN;

INSERT INTO idempotency_records (
  tenant_id, principal_scope, operation_type,
  idempotency_key, request_fingerprint, operation_id,
  state, created_at, expires_at
)
VALUES (
  :tenant, :principal, 'database.create',
  :key, :fingerprint, :operation_id,
  'ACCEPTED', CURRENT_TIMESTAMP, :expires_at
);

INSERT INTO operations (
  operation_id, tenant_id, operation_type, state, state_version
)
VALUES (
  :operation_id, :tenant, 'database.create', 'QUEUED', 1
);

INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload
)
VALUES (
  :event_id, :operation_id, 'ProvisionDatabaseRequested', :payload
);

COMMIT;
~~~

The unique constraint on scope/key acts as the arbiter when two transactions race. The transaction losing the unique conflict reads the committed record, compares fingerprints, and returns the canonical operation. If inserting the operation or outbox fails, the entire transaction rolls back so the API never returns `Accepted`.

This example illustrates the transaction boundary; schema, isolation level, and syntax must match your datastore. Never rely on a TTL-based distributed lock as the sole guarantee that side effects run once.

## 9. What Must an Idempotency Record Store?

The record must be sufficient to recognize prior requests, return stable results, and handle in-flight operations.

| Field | Purpose |
|---|---|
| `tenant`/`principal` scope | Partition keys |
| `operationType` | Distinguish semantics |
| `idempotencyKey` | Client/server-issued key |
| `requestFingerprint` | Verify equivalent payloads |
| `operationId` | Canonical operation |
| `initialResponse`/`status` | Replay response contract |
| `createdAt`/`expiresAt` | Retention window |
| `state`/`version` | Concurrency control |
| `resourceRefs` | Link side effects |
| `lastOutcome`/`responseRef` | Return known status |
| `source`/`client` metadata | Investigation and abuse detection |

Do not store raw secrets/tokens or entire sensitive payloads in the idempotency store. Persist normalized safe fields, digests, and references to protected request records.

### Never Purge Records While Operations Are Running

TTL expiration must not delete a key while the operation is `Pending`/`Running`/`Unknown`. If purged early, a retry could spawn a new operation while the first side effect remains unresolved.

## 10. Replay Responses Must Be Consistent and Authorized

When the same key is resubmitted, the API should return the same operation reference. The body may reflect the latest state if the contract specifies so.

### Two Valid Response Patterns

- **Replay original response:** return initial status/body along with the operation URL to query state.
- **Replay current operation view:** return the existing operation ID with current state.

Pick one pattern and document it explicitly. Never return `202` on the first call and `201` on replay if that leads clients to think a second resource was just created.

### Authorization Remains Mandatory

Before returning the operation ID/resource reference:
- Authenticate caller.
- Verify tenant/principal scope.
- Authorize access to the operation and resource.
- Redact fields per permissions.
- Audit replay/status access as needed.

Knowing an idempotency key does not grant access to data or resources.

## 11. TTL and Retention: Keep Keys Across the Entire Retry Window

Idempotency records must outlive the window during which clients, gateways, queues, and providers can retry or return delayed results. Too short a TTL loses the ability to recognize old requests.

### Sizing the Retention Window

Account for:
- Client retry durations and how long users might return to the page.
- Gateway/proxy retry windows.
- Queue retention, visibility timeouts, and DLQ replays.
- Provider operation duration and eventual consistency.
- Workflow deadlines and manual recovery windows.
- Business risk if resources are duplicated.

### Expiration Does Not Erase Side Effects

After a key expires, the resource may still exist. Retain operation/resource mappings longer than the idempotency response cache for auditing and reconciliation. You can purge response bodies while keeping a compact tombstone with key digest, fingerprint, operation/resource references, and expiry markers per policy.

### Do Not Reuse Keys

Clients should never reuse old keys for new intents. The server should define expiry behavior and prevent old keys from being reused while prior operations still carry active side effects. For destructive/high-cost operations, enforce long retention or business-level uniqueness guards.

## 12. Handling Concurrent Requests and Double-Submits

Double-clicks or multiple browser tabs can fire the same intent nearly simultaneously. Disabling the UI submit button helps cut errors, yet is not a correctness mechanism.

### Server-Side Concurrency Controls

- Unique constraint on idempotency scope.
- Transactional insert for key + operation.
- Compare-and-swap/state version when claiming operations.
- Per-resource locks when providers require serialization.
- Worker leases and fencing tokens.
- Atomic state transitions before calling side effects.

### One Request Wins, Others Replay

When two requests with the same key arrive concurrently:
1. One transaction creates the idempotency record and operation.
2. The other hits the unique constraint conflict.
3. The server reads the committed record.
4. Compares fingerprints and authorization scope.
5. Returns the same operation reference if equivalent.
6. Returns conflict if payloads differ.

### UI Still Needs Guardrails Against Accidental Clicks

Disable Submit while the request is in flight, show the operation as soon as a response arrives, and keep the key in the draft. If the response is lost, the UI must allow retrying with the same key or querying the operation rather than generating a fresh key.

## 13. Exactly-Once End-to-End Is Difficult to Guarantee

Queues generally provide at-least-once or at-most-once delivery within specific scopes. Many systems claim exactly-once, yet those semantics usually hold only within a single transaction boundary.

### Distinguishing Guarantees

- At-most-once: messages are never reprocessed, yet may be lost.
- At-least-once: messages retry until acked; duplicates are possible.
- Effectively-once: deliveries may repeat, yet idempotent processing ensures logical side effects occur once.
- Exactly-once: requires defining exact boundaries; never implicitly spans databases, queues, and provider APIs.

### Practical Design

Accept duplicate deliveries and combine stable event IDs, idempotent consumers, transactional state, provider idempotency tokens, and reconciliation. Never rely on a single queue flag to claim resources are created only once.

### Side Effects Outside Transactions

If a worker updates a database and calls a cloud API, no distributed transaction spans both. If cloud creation succeeds yet the DB commit fails, the retrying worker must find the already-created resource before calling create again. That is why idempotency is needed at every boundary.

## 14. Transactional Outbox and Inbox Patterns

Outbox guarantees message intent commits in the same business transaction. Inbox/dedup stores track messages already processed by consumers.

### Outbox Flow

1. API opens a transaction.
2. Inserts idempotency record.
3. Inserts operation.
4. Inserts outbox event containing operation reference.
5. Commits.
6. Publisher reads outbox and dispatches to broker.
7. Publisher marks delivered after acknowledgement.

If the transaction fails to commit, no `Accepted` is returned. If the broker fails temporarily post-commit, the publisher retries with the same event ID.

### Inbox/Consumer Flow

Consumer processes messages in a transaction:
- Insert event ID into inbox under a unique constraint.
- Check operation/step state.
- Claim step by version/lease.
- Persist execution intent/checkpoint.
- Commit, then execute side effect per worker protocol.

An inbox record does not replace provider idempotency; it only stops the same event from logically executing twice within the consumer's store.

## 15. Idempotency Across Provider Boundaries

The IDP API may be idempotent while adapters still spawn duplicates by invoking provider create multiple times. Propagate idempotency context across every capability boundary.

### Priority Order

1. Use a provider idempotency token if the API supports it.
2. Use a deterministic client token/resource request ID if supported.
3. Use a stable resource name in the right namespace and verify ownership.
4. Look up resources by operation tags/references before creating.
5. Reconcile unknown outcomes before retrying.
6. If outcome remains indeterminable, stop automation and route to manual review.

### Keep Provider Tokens Stable

Provider idempotency tokens must be derived from operation/step identity and preserved across retries. Never mint a new token on every attempt. Persist provider request IDs and token references in step records for debugging.

### Adapter Contract

Adapters must declare idempotency support, token scope, retention, duplicate response semantics, lookup APIs, consistency windows, and error mappings. The orchestrator chooses retry behavior per capability instead of assuming all providers act alike.

### Example: Step-Stable Provider Token

~~~text
logicalOperation = op-271
stepIdentity = database.create
providerToken = HMAC(platformKey, tenantId || logicalOperation || stepIdentity)
~~~

The token is generated once and persisted in the step record. Every retry of the same step reuses the token. If the operation is replanned into a new side effect, generate a fresh step identity tied to the version/plan revision; never reuse an old token for a different intent.

HMAC prevents directly exposing internal IDs if provider logs are widely shared. Key material must be managed separately, and rotation must preserve lookups for still-active operations. Never leak secret keys to clients or logs.

## 16. Deterministic Resource Identity and Ownership Tags

When providers lack idempotency tokens, deterministic naming and resource tags help locate prior side effects. However, stable names alone do not guarantee collision freedom.

### Resource Identity

Derive logical resource keys from tenant, service, environment, capability, and logical name. Provider names can be derived from normalized/hashed keys to satisfy naming constraints.

### Ownership Metadata

Attach tags/labels:
- Platform service ID.
- Tenant/environment.
- Operation ID.
- Capability/profile.
- Owner team ID.
- Creation timestamp/template version.

### Verify Before Reusing

If a resource name already exists:
- Compare tenant, service owner, and operation reference.
- Check resource type/profile/configuration.
- Verify provider ID and lifecycle.
- Reuse only when ownership and desired intent match.
- If owner/tenant or configuration differs, return conflict and require review.

Never equate "same name" with "same resource." Avoid taking over or deleting another team's resource merely due to a naming collision.

## 17. Retry Policies Across Client, SDK, Gateway, and Worker

Multiple layers can retry independently. If each layer retries without sharing keys or deadlines, provider calls can multiply exponentially.

### One Shared Retry Budget

- Client sends the same idempotency key.
- SDK retries per retryable status/network errors.
- Gateway does not arbitrarily retry `POST` calls without an idempotency contract.
- Workers retry steps according to classification and provider semantics.
- Reconcilers handle unknown outcomes rather than running infinite retry loops.
- All layers honor the operation deadline and retry budget.

### Backoff and Jitter

Use exponential backoff with jitter, maximum delay, maximum attempts, and an overall deadline. Respect `Retry-After`. Never auto-retry hard quota limits, policy denials, or validation errors.

### Retries Must Never Alter Intent

Never silently change region, profile, size, network exposure, or backup policy to force a request to succeed. If a request must change, create a new intent/operation or replan with fresh policy/approval.

## 18. HTTP Semantics and Error Responses for Idempotency

APIs should use consistent status and reason codes so clients know whether to replay, fix the payload, or wait on the operation.

| Scenario | Suggested HTTP | Behavior |
|---|---:|---|
| New request accepted async | 202 | Return operation ID |
| Synchronous request complete | 200/201 per resource contract | Return resource/result |
| Same key, same payload | 200/202 per replay contract | Return existing operation |
| Same key, different payload | 409 | Conflict, no side effects |
| Invalid payload | 400/422 | Fix request, do not retry |
| Unauthorized/forbidden | 401/403 | Do not retry with same credentials |
| Rate limited | 429 | Retry per `Retry-After` if safe |
| Provider unavailable pre-acceptance | 503 | Retry with same key per contract |
| Outcome unclear post-acceptance | 202/current operation state | Query/reconcile, do not mint new key |

### Error Body

Error responses should include a stable code, safe message, operation ID if created, retryable flag, `retryAfter`, correlation ID, and next action. Never expose provider stack traces or sensitive request payloads.

### Document Replay Semantics

If a replay returns `200` for an in-flight operation, the body must clearly show the operation is still `Running`/`Queued`. The replay HTTP status must never be misread as resource completion.

## 19. Idempotency in Multi-Step Workflows

A service creation operation can create a repository, namespace, identity, database, DNS, and monitoring. Idempotency must apply both at the operation level and at each step.

### Two Key Levels

- Operation key identifies the overall service creation intent.
- Step key identifies a specific side effect within the operation, e.g., `op-271/database/create`.

Step keys should remain stable across worker retries while differing across distinct capability/resource actions.

### Step Completion Protocol

1. Claim step with state version.
2. Resolve provider idempotency token.
3. Look up existing side effects if prior outcome is unclear.
4. Call provider only if confirmed necessary.
5. Persist provider request/resource references.
6. Verify postconditions.
7. Mark step `Succeeded` with evidence.
8. Unlock downstream dependencies only after commit.

### Partial Failure and Full-Operation Replay

When a client replays an operation key, return the same operation and continue from its current state. Do not rerun every step from the beginning. The orchestrator resumes only incomplete steps under dependency/state guards.

## 20. Destructive Actions and Non-Idempotent Business Operations

Not every action can be safely repeated. Resource creation, billing charges, key rotation, notifications, event publishing, and deletion carry different semantics.

### Action Categories

- Naturally idempotent: setting a field to a specific value.
- Conditionally idempotent: create with a provider token or deterministic identity.
- Non-idempotent: incrementing counters, charging payments, appending events, rotating keys that generate new secrets.
- Destructive: delete, revoke, purge, destroy database.

### Use Desired-State APIs Where Suitable

`Set replicas = 3` is usually more idempotent than `Increase replicas by 1`. `Ensure policy binding exists` retries more safely than `Append a new binding`. Desired-state APIs help controllers converge toward a deterministic target.

### Destructive Actions Need Dedicated Guards

Even if `DELETE` is idempotent in HTTP semantics, the side effect still needs ownership, dependency, retention, and approval verification. Retrying a delete after timeout must look up resource state to avoid deleting a newly recreated resource of the same name.

### External Side Effects

Emails, webhooks, billing events, and notifications can fire multiple times. Use outboxes, stable event IDs, and consumer deduplication; if downstream lacks support, publish at-least-once semantics and design idempotent receivers.

## 21. Incident 1: Double-Click Creates Two Databases

### Symptoms

A developer clicks Create twice because the button looks unresponsive. Two requests carry different idempotency keys because the frontend generates a key per click. Two operations run and two databases appear.

### Root Cause

- Frontend generated keys per HTTP attempt instead of logical intent.
- Submit button lacked a pending state.
- API lacked business uniqueness checks for service/environment/logical name.
- Workflow failed to reconcile existing resources.
- Catalog retained only the reference of the last operation to finish.

### Recovery

1. Locate both operations by tenant, service, environment, and timestamp.
2. Verify resource IDs, owner, config, data, and consumers.
3. Select the canonical resource per owner/approval; do not pick by name alone.
4. Switch traffic/connections to the canonical resource if needed.
5. Back up/verify data before cleaning up duplicates.
6. Delete the redundant resource under destructive approval and cost policy.
7. Fix frontend key lifecycle and add appropriate server-side uniqueness guards.

### Prevention

Generate keys when starting an intent and hold them across double-clicks/retries. The server must still enforce unique constraints, business keys, and provider reconciliation.

## 22. Incident 2: Timeout After Create Leads Client to Retry and Provider Creates a Duplicate

### Symptoms

An IDP worker calls the provider to create a database. The provider creates the resource, yet the response times out. The worker classifies it as a transient failure and retries with a new token. A second resource is created.

### Root Cause

- Timeout treated as definitive failure.
- Provider idempotency token changed per attempt.
- Provider request reference was not saved before awaiting the result.
- Adapter lacked a lookup/reconciliation path.
- Retry policy failed to distinguish unknown outcomes.

### Recovery

- Stop step retries and place the operation in `Reconciling`.
- Query the provider via request token, tags, and deterministic resource name.
- Identify which resource belongs to the operation and which is in use.
- Verify backups, data, and consumers before cleanup.
- Update canonical resource mappings and audit evidence.
- Resume the workflow only after duplicates are resolved.

### Prevention

Provider tokens must stay stable per operation/step. Timeouts after side effects transition to `Unknown`; reconcilers look up before retrying. Never mint a new token merely because the attempt count incremented.

## 23. Incident 3: Queue Redelivery Reruns Side Effect After Worker Crash

### Symptoms

A worker creates a namespace successfully and crashes before acknowledging the message. The queue redelivers; another worker calls create namespace again. Depending on the adapter, the provider returns a conflict or creates a namespace with a different suffix.

### Root Cause

- Consumer did not deduplicate events.
- Worker did not claim steps with leases/state versions.
- Provider resource ID was not persisted immediately upon response.
- Provider create lacked an idempotency token.
- Reconciler did not detect unrecorded side effects.

### Recovery

1. Locate the event ID, operation ID, and execution attempts.
2. Query the provider by stable resource name, tags, and owner.
3. Determine the canonical resource.
4. Update the operation step via conditional state transition.
5. Queue any duplicate for cleanup review if present.
6. Reprocess messages only after dedup/lease guards are fixed.
7. Verify downstream steps execute logically once.

### Prevention

Use at-least-once consumers with idempotent processing, leases/fencing, stable provider tokens, and provider reconciliation. Never rely on ack timing to guarantee single execution of side effects.

## 24. Incident 4: Idempotency Key Reused with a Different Payload

### Symptoms

A developer creates a staging database using key `K`, then edits the profile to production while the frontend keeps key `K`. The API returns the old staging operation. The developer assumes the production request succeeded and proceeds to deploy.

### Root Cause

- Key stayed bound to the form/session too long.
- API did not persist request fingerprints.
- Same key with a differing payload was treated as a valid duplicate.
- UI did not surface conflicts.
- API replayed the old operation without displaying target/configuration.

### Recovery

- Halt downstream deployments assuming the production database exists.
- Inspect the old operation and request fingerprint.
- Confirm actual resources/environments.
- If production is a new intent, mint a new key and operation after authorization.
- Update the UI to show the request summary attached to the key.
- Audit misuse of the key and check related requests.

### Prevention

Same key with a different fingerprint must return `409` conflict. Meaningful changes to intent require a new key; replays must surface the linked operation/resource target.

## 25. Runbook for Suspected Duplicate Creation

### Triage

1. Collect resource/service/tenant references and timeframe.
2. Find operations sharing the logical intent, idempotency scope, and request fingerprint.
3. Compare operation IDs, event IDs, attempts, and provider request IDs.
4. Query provider inventory for resources matching tags/name/owner.
5. Identify the canonical resource and actual consumers.
6. Assess data, traffic, access, backup, and cost impact.
7. Stop retries/worker concurrency from spawning further side effects.
8. Decide whether to keep/reuse, migrate, or clean up per owner and approval.
9. Update catalog and operation mappings.
10. Reconcile dependency, identity, network, and monitoring references.
11. Revoke excess credentials/resources per policy.
12. Document the incident, root cause, evidence, and remediation owner.

### Before Deleting a Duplicate Resource

- Verify exact tenant and owner.
- Check whether workloads/consumers are connected.
- Compare data and creation timestamps.
- Check backup/restore and retention.
- Confirm the resource is not a shared dependency.
- Confirm destructive approval and rollback/restore plans.

Identical names do not prove a resource is safe to delete.

## 26. Testing Idempotency and Retry Behavior

Tests must prove the same intent creates no duplicate side effects across client retries, concurrent requests, queue redelivery, and provider timeouts.

### API/Key Matrix

| Case | Test | Expected Outcome |
|---|---|---|
| I01 | New request with new key | One operation created |
| I02 | Same key/same payload | Returns same operation |
| I03 | Same key/different payload | `409`, no new operation created |
| I04 | Same key from another tenant | Independent scope, no operation leak |
| I05 | Two concurrent requests with same key | One canonical operation |
| I06 | Client timeout then retry | No duplicate side effect |
| I07 | Key expires while operation runs | Record is not purged |
| I08 | Replay by unauthorized principal | Deny, no resource leak |
| I09 | Canonical JSON with reordered fields | Equivalent fingerprint |
| I10 | Omitted default vs explicit default | Clearly defined semantics |

### Worker/Provider Matrix

| Case | Test | Expected Outcome |
|---|---|---|
| W01 | Queue duplicate delivery | One logical step effect |
| W02 | Worker crashes after provider create | Reconciles existing resource |
| W03 | Provider timeout, response lost | `Unknown`, then lookup before retry |
| W04 | Provider idempotency token replay | Same provider operation/resource |
| W05 | Provider lacks token support | Deterministic lookup/ownership guard |
| W06 | Two workers claim same step | Lease/fencing grants one valid owner |
| W07 | DB commit fails after provider success | Recovery creates no new resource |
| W08 | DLQ replay | State guard prevents duplicates |
| W09 | Same name, different owner | Conflict, no takeover |
| W10 | Destructive retry | Ownership/dependency/approval revalidated |

### End-to-End Chaos Test

In a provider sandbox, issue a create request, drop responses at multiple boundaries, kill workers after provider success, redeliver messages, and retry from the client. Verify only one logical resource exists and the operation timeline captures all attempts, provider references, and reconciliation evidence.

## 27. Observability: Catching Duplicates Before Costs and Blast Radius Grow

Idempotency needs telemetry across the API, datastore, queue, worker, and provider adapters.

### Key Metrics

- Idempotency hit rate: replays over total requests.
- Key fingerprint conflict count.
- Concurrent key conflict count.
- Duplicate operations prevented.
- Duplicate provider resources detected.
- Unknown provider outcome count/age.
- Retry attempts per operation/step.
- Provider idempotency token reuse/failures.
- Queue redelivery and DLQ replay rates.
- Idempotency record lookup latency.
- Expired key reuse attempts.
- Orphan/duplicate resource counts.
- Duplicate cleanup cost/time.
- False positive conflict rate.

### Alerts

Alert when:
- A duplicate provider resource is confirmed.
- Unknown outcomes breach deadlines.
- The idempotency store or unique constraint is unavailable.
- Key fingerprint conflicts spike abnormally.
- Queue redeliveries or retry rates surge.
- Idempotency records are purged before operations turn terminal.
- Provider adapters create resources lacking operation/tag references.
- Cleanup backlog or duplicate costs exceed thresholds.

### Audit and Privacy

Log key digests/references instead of raw keys if keys could leak via logs. Persist operation/resource IDs, fingerprint digests, scope, outcome, and reason. Never log secrets or entire sensitive payloads.

## 28. Roadmap for Implementing Idempotency in an IDP

### Phase A — Side-Effect Inventory

- Catalog create/update/delete actions across APIs, workers, and provider adapters.
- Classify naturally/conditionally/non-idempotent actions.
- Baseline current duplicates, retries, timeouts, and unknown outcomes.
- Identify provider idempotency/lookup capabilities.
- Pick high-volume/high-risk journeys to pilot.

**Deliverable:** Side-effect inventory and idempotency coverage baseline.

### Phase B — Standardize API and Persistence

- Define key format/scope/fingerprint.
- Add unique constraints and transactional operation records.
- Lock down replay response and conflict semantics.
- Set TTL/retention and key lifecycles.
- Add outbox/inbox and contract tests.
- Update SDK/portal to preserve keys across retries.

**Deliverable:** Safe API replay and stable operation identity.

### Phase C — Harden Worker and Provider Boundaries

- Add leases, fencing, and state version guards.
- Pass stable provider tokens.
- Use deterministic resource identities/tags.
- Add lookup-before-create and reconciliation.
- Classify unknown outcomes, retries, and compensation.
- Rehearse duplicate deliveries, timeouts, and worker crashes.

**Deliverable:** Logical side effects do not repeat across repeated deliveries/retries.

### Phase D — Operate and Scale

- Set SLOs for duplicate prevention and unknown-outcome recovery.
- Track duplicate resources/costs.
- Expand idempotency per capability.
- Build runbooks and incident reviews.
- Version API/adapter contracts and migrations.
- Periodically review TTLs, retention, and provider limits.

**Deliverable:** Idempotency becomes a default property of self-service APIs and workflows.

## 29. Anti-Patterns and Maturity Signals

| Anti-Pattern | Symptom | Improvement |
|---|---|---|
| New key per retry | Retries create new operations | Preserve key per logical intent |
| UI-only protection | Disabled button yet API duplicates | Server-side atomic uniqueness |
| Check then insert | Concurrent requests spawn two operations | Unique constraints/transactions |
| Timeout means failure | Retrying create immediately | Unknown outcome + reconcile |
| Token per attempt | Provider fails to deduplicate retries | Stable provider token |
| Event ID as intent key | Two submissions with different event IDs create duplicate resources | Business intent idempotency |
| Exactly-once assumption | Queue redelivery creates duplicates | Effectively-once processing |
| TTL too short | Key vanishes before operation finishes | Lifecycle/retry-window retention |
| Same key, new payload | Replays wrong prior request | Fingerprint + `409` |
| Name equals identity | Reuses another team's resource | Stable ID + ownership verification |
| Blind cleanup | Deletes shared/active resources | Owner/data/dependency review |
| Unbounded retry | Retry storms and quota exhaustion | Retry budget, backoff, deadline |

### Maturity Progression

1. **No protection:** every request executes independently.
2. **Client mitigation:** UI/SDK curb double-clicks and retries.
3. **API idempotency:** keys, scopes, fingerprints, and replay contracts.
4. **Atomic operation store:** unique constraints, transactions, and concurrency guards.
5. **Provider-aware:** stable provider tokens, deterministic identity, and lookups.
6. **Recoverable workflow:** outbox/inbox, leases, reconciliation, and partial recovery.
7. **Measured reliability:** SLOs, duplicate detection, chaos tests, and incident learning.

Evaluate maturity per side-effect boundary. An API accepting keys while its provider adapter remains unsafe still cannot guarantee against duplicate resources.

## 30. Acceptance Checklist: Resubmitting Requests Creates No Unintended Side Effects

- [ ] API defines clear idempotency contracts for every create/update action.
- [ ] Keys are generated per logical intent and preserved across all retries.
- [ ] Keys are scoped by tenant/principal/operation semantics.
- [ ] Keys are never used as credentials or authorization proofs.
- [ ] Request fingerprints canonicalize meaningful fields properly.
- [ ] Same key/same payload returns the same operation reference.
- [ ] Same key/different payload returns a clear conflict.
- [ ] Key + operation persist atomically.
- [ ] Unique constraints prevent concurrent duplicate requests.
- [ ] UI/SDK preserve keys across timeouts/refreshes.
- [ ] Replay response semantics are documented.
- [ ] Status/replay lookups still authenticate and authorize.
- [ ] TTL never purges records while operations remain active/unknown.
- [ ] Retention covers client, queue, provider, and recovery windows.
- [ ] Queue consumers deduplicate events and handle at-least-once delivery.
- [ ] Workers enforce leases, fencing, and state version guards.
- [ ] Provider tokens remain stable across attempts.
- [ ] Adapters implement lookup/reconciliation for unknown outcomes.
- [ ] Deterministic resource identities include tenant/owner verification.
- [ ] Resources sharing a name are never assumed to be the same resource.
- [ ] Retry classification separates transient, permanent, and unknown.
- [ ] Retries enforce backoff, jitter, maximum attempts, and deadlines.
- [ ] Gateways do not retry `POST` calls lacking a contract.
- [ ] Outbox/inbox protect database-message boundaries.
- [ ] Partial failures resume from incomplete steps.
- [ ] Destructive/non-idempotent actions carry dedicated guards and approvals.
- [ ] Compensation is audited and never deletes shared resources.
- [ ] Metrics detect duplicates, conflicts, retry storms, and unknown outcomes.
- [ ] Tests cover concurrent submits, lost responses, worker crashes, and provider timeouts.
- [ ] Runbooks identify canonical resources and safe cleanup.

### Conclusion

**Resubmitting requests causing duplicates due to missing idempotency controls** is a common result of treating each HTTP request or queue delivery as a brand-new intent. In asynchronous provisioning systems, responses can drop after operations persist or providers create resources; clients and workers must retry to recover. Without end-to-end idempotency, a single self-service action can spawn duplicate resources, permissions, bills, and conflicting catalog state.

A trustworthy IDP requires **logical-intent keys, scopes and request fingerprints, atomic persistence, replay contracts, adequate retention, outbox/inbox, worker leases, provider idempotency tokens, deterministic resource identities, reconciliation, and bounded retry policies**. When the same intent is recognized consistently across client, API, queue, worker, and provider, retries proceed safely without duplicating side effects or eroding developer trust in self-service.
