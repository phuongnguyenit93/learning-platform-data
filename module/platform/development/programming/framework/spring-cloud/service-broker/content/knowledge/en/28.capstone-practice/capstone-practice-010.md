# Designing a Zero-Downtime Plan Upgrade and Credential Rotation Plan

## Capstone Problem Statement

You operate a Spring Cloud Service Broker providing PostgreSQL for multiple applications. A group of customers is currently on the `standard` plan and needs to upgrade to `ha` for standby, better backups, and higher resilience. During the same window, security policy requires rotating credentials for active bindings.

Practice exercise requirements:

- Preserve the service instance and binding identities managed by the platform.
- Upgrade the plan according to the Open Service Broker API (OSB API) contract, verifying update capability and handling asynchronous execution when needed.
- Migrate data/configuration to the target infrastructure without losing provider mappings.
- Issue new credentials, distribute them to consumers, confirm consumers have switched over, and only then revoke old credentials.
- Maintain connectivity throughout cutover, with clear rollback or roll-forward paths.
- Never create duplicate databases, roles, or bindings when requests are retried or workers restart.
- Include auditing, metrics, failure-injection testing, and completion criteria.

This is a reference design for the `SPRING_CLOUD_SERVICE_BROKER` module, not a guarantee that every provider or platform supports hot rotation. Zero downtime is feasible only when the provider allows old and new credentials to coexist for an overlap window, applications can swap configurations safely, and the platform provides an appropriate way to distribute binding updates. If any condition is unmet, design a maintenance window with bounded disruption and clear communication.

## Distinguishing Three Types of Upgrades

Before planning, identify which layer is changing. A release may combine multiple layers, but their states must be tracked separately.

| Change Type | Example | Management Approach |
|---|---|---|
| Broker software upgrade | Upgrading Spring Boot or Spring Cloud Open Service Broker. | Schema compatibility, rolling deployments, API versions, and backward compatibility. |
| Service plan upgrade | `standard` to `ha`, increasing quota or adding standby. | OSB update request, `plan_updateable`, plan transition policy, and provider workflow. |
| Provider engine/platform upgrade | PostgreSQL major version, cluster topology, or storage backend. | Backups, replication, data migration, validation, and provider cutover. |
| Credential rotation | Rotating binding password, user, certificate, or token. | Credential versioning, overlap, consumer rollout, and revocation. |

Do not use a `PATCH` plan update to mask a broker software deployment; likewise, do not treat credential rotation as an automatic side effect of a plan upgrade. Separating operations helps pinpoint which step failed and whether it can be retried or requires compensation.

## Target Architecture

The design uses a stable service instance identity, an operation coordinator, and separate adapters for the provider, database, and secret manager.

```mermaid
flowchart TD
    PLATFORM["Cloud Foundry / OSB Platform"] --> API["Spring Cloud Open Service Broker API"]
    API --> COORD["Upgrade & Rotation Coordinator"]
    COORD --> LEDGER["Instance / Binding / Operation Ledger"]
    COORD --> OUTBOX["Transactional Outbox"]
    OUTBOX --> WORKER["Operation Workers"]
    WORKER --> PROVIDER["Provider Adapter / PostgreSQL Control Plane"]
    WORKER --> SECRETS["Secret Manager / KMS"]
    WORKER --> LEDGER
    PLATFORM -->|"Binding refresh / app rollout"| APP["Consumer Applications"]
    APP -->|"Credential v2"| PROVIDER
```

Responsible components:

- **OSB API layer:** validates requests, checks versions, and returns synchronous responses or `202 Accepted` per contract.
- **Upgrade coordinator:** orchestrates plan transitions, prechecks, data migration, cutover, and rollback/roll-forward.
- **Rotation coordinator:** manages credential versions per binding and tracks consumer rollout state.
- **Operation ledger:** records checkpoints, idempotency keys, provider job IDs, and state transitions.
- **Transactional outbox:** ensures operations and jobs are written in the same transaction before workers process them.
- **Provider adapter:** provisions standby/clusters, changes plans, creates roles/credentials, and inspects provider state.
- **Secret manager adapter:** creates new versions and manages ACLs, references, and rotation metadata.

Never let an API handler execute an entire long-running workflow inside a single HTTP request. For long operations, persist the operation first and let workers continue; the platform polls `last_operation`.

## Preserving Identity and the OSB Contract

An existing service instance has `instance_id`, `service_id`, `plan_id`, and a provider resource mapping. When upgrading a plan:

- Keep `instance_id` unchanged so the platform continues managing the exact same instance.
- Never reuse a service/plan ID for an offering with different semantics.
- Change the plan ID only when the broker genuinely supports that transition.
- Persist `previous_values` and the request fingerprint to validate state before updating.
- Keep the old provider resource ID in the ledger until cutover is confirmed.
- Use a stable operation ID and idempotency key across all retries.

The catalog must advertise accurate capabilities. `plan_updateable` indicates the service/plan supports plan updates in general; it does not mean every pair of plans is permitted. The broker must still validate the specific transition matrix. If a plan cannot upgrade in place, return an error per the OSB contract before side effects or design a documented alternative workflow.

If the broker supports binding rotation, advertise `binding_rotatable` only when the platform integration and provider adapter can genuinely execute a safe rotation workflow. That flag does not automatically update configuration inside running consumer processes; applications still need to receive, reload, and verify the new credentials.

## Building a Compatibility Matrix Before Upgrading Plans

Never begin a migration without knowing the differences between the current plan and target plan.

| Item | Current `standard` | Target `ha` | To Verify |
|---|---|---|---|
| PostgreSQL version | 14.x | 14.x or 16.x | Is a major version upgrade involved? |
| Topology | Single primary | Primary + standby | Replication mode and failover behavior. |
| Storage | 100 GB | 200 GB | Does the provider support online expansion? |
| Backup | Daily | PITR + longer retention | Have backups been restore-tested? |
| Endpoint | `db-01.internal` | Stable endpoint or proxy | Can DNS/VIP be preserved so consumers do not change URLs? |
| Connection quota | 100 | 300 | Does total connections across all app replicas fit? |
| Credential policy | Single binding user | Overlapping users/credentials | Does the provider allow two users or two credentials active together? |
| SLA | Best effort | HA target | Are failover drills and health checks required? |

If the plan upgrade only adds standby and increases storage, changing the database major version may not be necessary. Avoid bundling an engine version change into the same cutover unless required; each extra change adds another source of risk.

### Transition Matrix

| Current Plan | Target Plan | Policy | Result |
|---|---|---|---|
| `standard` | `ha` | Upgrade allowed | Run prechecks and upgrade workflow. |
| `ha` | `standard` | Automatic downgrade disallowed | Return appropriate update error before provider calls. |
| `standard` | `archive` | Different engine type, requires separate migration | Permitted only via supported workflow. |
| `ha` | `ha` | Same plan, parameter update only | Validate parameters and apply update. |

## Designing Operations and State Machines

Plan upgrades and rotations may run sequentially or in parallel per policy, but each must have its own operation and checkpoints. Never use a single boolean `upgrading=true` to represent all stages.

### Plan Upgrade Operation

```text
PENDING
  -> PRECHECK
  -> PREPARING_TARGET
  -> COPYING_DATA
  -> VERIFYING_TARGET
  -> CUTOVER_PENDING
  -> CUTOVER
  -> SUCCEEDED

Any non-terminal state
  -> FAILED_COMPENSATING
  -> FAILED
  -> RECONCILIATION_REQUIRED
```

| State | Entry Condition | Worker Actions |
|---|---|---|
| `PRECHECK` | Valid request and operation persisted. | Validate plan transition, quota, backups, provider health, and binding dependencies. |
| `PREPARING_TARGET` | Prechecks pass. | Create target standby/cluster, storage, or required networking. |
| `COPYING_DATA` | Target is ready. | Replicate data, monitor lag, and synchronize schemas/configurations. |
| `VERIFYING_TARGET` | Replication near convergence. | Verify row counts, appropriate checksum/consistency checks, extensions, roles, and query smoke tests. |
| `CUTOVER_PENDING` | Target meets criteria. | Wait for locks/fencing and verify no conflicting operations exist. |
| `CUTOVER` | Traffic switch authorized. | Switch endpoint/VIP/proxy or promote target, and update mapping. |
| `SUCCEEDED` | New endpoint works and mapping persisted. | Complete operation, retain old resource within rollback window. |
| `RECONCILIATION_REQUIRED` | Provider outcome undetermined. | Query provider without creating duplicate targets or cutovers. |

### Binding Rotation Operation

```text
ACTIVE_OLD
  -> NEW_CREDENTIAL_CREATED
  -> NEW_SECRET_PUBLISHED
  -> CONSUMER_REFRESH_PENDING
  -> NEW_CREDENTIAL_VERIFIED
  -> OLD_CREDENTIAL_REVOKED
  -> ROTATION_SUCCEEDED

Failure before revoke
  -> RETRY_OR_RECONCILE
Failure after revoke
  -> RECOVERY_REQUIRED
```

Rotation state must be tracked per `binding_id`. One instance may have multiple consumers; never revoke old credentials for all bindings just because one app confirmed switching over.

## Phase 1: Prechecks and Freezing Conflicting Changes

Before creating new resources, the coordinator must verify:

1. The instance exists, its state permits updates, and no conflicting mutation operation exists.
2. `previous_values.plan_id` matches the current plan in the broker ledger.
3. The target plan belongs to the same service offering and the transition is allowed.
4. The provider has required quota, capacity, and API availability.
5. The latest backup is valid and has restore evidence.
6. Replication/data migration can run on the current version.
7. All active bindings are inventoried and consumer references remain valid.
8. The provider permits credential overlap or a dual-user strategy exists.
9. The secret manager and KMS are ready, with accurate ACLs for consumers/runtime.
10. A cutover window, rollback criteria, and responsible owners are defined.

Use optimistic concurrency or resource locks to prevent two updates on the same instance from running concurrently. If an in-flight operation is detected, return `ConcurrencyError` per the OSB contract when applicable; do not start provider side effects.

### Example Async Plan Update Request

```http
PATCH /v2/service_instances/inst-orders-001?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-ha",
  "previous_values": {
    "service_id": "svc-postgresql",
    "plan_id": "plan-standard"
  },
  "parameters": {
    "storage_gb": 200,
    "backup_policy": "point-in-time"
  }
}
```

This is an illustrative request; fields and parameters must match the actual catalog/service contract. When the operation takes long and the platform accepts async, the broker persists the operation/outbox durably and returns:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "upgrade-op-9001"
}
```

If the request omits `accepts_incomplete=true` while the broker only supports async for that operation, handle it per the `AsyncRequired` error contract before creating side effects.

## Phase 2: Preparing the Target and Migrating Data

For topology or provider engine upgrades, prefer a blue-green model when supported by the provider:

1. Keep the old database as **blue/source** and continue serving traffic.
2. Provision the new database/cluster as **green/target** under the target plan.
3. Configure networking, TLS, backups, monitoring, and required provider roles.
4. Initialize the target from a consistent snapshot or backup.
5. Establish replication/CDC from source to target.
6. Monitor replication lag, transaction backlogs, and apply errors.
7. Synchronize schemas, extensions, collations, timezones, and required configurations.
8. Run read-only validation against the target.

If only expanding storage or enabling standby within the same provider resource, an in-place provider operation may be used. However, clearly establish whether the operation can be rolled back. Some storage expansions cannot shrink; some engine changes may require downtime.

### Expand-Contract for Application Schemas

If the new plan requires database schema changes used by applications, deploy using expand-contract:

- Expand: add columns/tables/indexes compatible with old code.
- Deploy code capable of reading both old and new schemas.
- Backfill data in checkpointed batches.
- Switch readers/writers to the new schema.
- Contract: drop old fields after all consumers have migrated and the rollback window ends.

Never execute destructive migrations before all applications are compatible. If the broker serves multiple consumers that cannot deploy simultaneously, maintain backward compatibility longer.

### Target Readiness Criteria

| Check | Example Criterion |
|---|---|
| Replication lag | Below agreed threshold and continuing to decrease. |
| Data consistency | Snapshot/checksum or business reconciliation passes. |
| Schema | Versions, extensions, and migration levels match. |
| Access | Required provider roles and grants exist. |
| TLS | Certificates, hostnames, and trust chains are valid. |
| Performance | Query latency and connection capacity meet targets. |
| Backup | Target has a verified backup/restore path. |
| Observability | Target metrics/logs/alerts are active. |

Do not cut over simply because the provider reports the resource `AVAILABLE`; verify actual data and serving readiness.

## Phase 3: Generating New Credentials with an Overlap Model

The goal is for old and new credentials to work concurrently long enough for consumers to switch. Two patterns are common.

### Pattern A: Two Parallel Users/Roles

If the provider does not allow two valid passwords for one user, create a new user:

| Stage | Old User | New User | Consumer |
|---|---|---|---|
| Before rotation | Active | Does not exist | Uses old user. |
| After create | Active | Active | Still uses old user. |
| Publish v2 | Active | Active | Begins switching to new user. |
| Verify | Active | Active | New connections succeed across all replicas. |
| Revoke old | Disabled | Active | Uses only new user. |

Both users must hold equivalent permissions following least privilege. With PostgreSQL, create dedicated roles/logins per binding and grant exact database/schema privileges. Never share a superuser across applications.

### Pattern B: Two Credential Versions for the Same Provider Identity

If the provider supports multiple concurrent credentials/tokens/certificates for the same identity, create a new version without invalidating the old version. Record version metadata and overlap expiration. Verify the provider genuinely accepts both simultaneously; never assume a `rotate` API retains the old credential unless provider documentation guarantees it.

### Persisting the New Secret Version

The secret manager can store versions:

```text
secret reference: broker/bindings/bind-101/credentials
version v1: active-old
version v2: active-new
```

The broker ledger stores references/versions, never passwords:

```text
binding_id: bind-101
credential_active_version: v1
credential_pending_version: v2
rotation_state: NEW_SECRET_PUBLISHED
```

Never flip `credential_active_version` to v2 before the new secret exists, ACLs are in place, and consumers have a path to receive that version. Keep both v1/v2 in the secret manager throughout the overlap window.

## Phase 4: Distributing New Credentials to Consumers

Credential rotation is complete only when consumers actually use the new credentials. Writing the secret to the secret manager alone is not enough.

### Cloud Foundry

Cloud Foundry typically delivers binding credentials via `VCAP_SERVICES`. Updating binding data and having an app process reload environment variables are two separate steps. Depending on the Cloud Foundry version and service broker integration, the platform may support different rotation flows; never assume broker-side updates automatically refresh a running process's environment.

The rollout plan must:

1. Verify whether the platform supports binding rotation for the service/plan and whether the broker advertised the corresponding capability.
2. Identify which action updates binding data and how app processes pick up new data.
3. Use rolling restarts/restages per platform workflow if environment variables must be reloaded.
4. Keep enough healthy app instances running while replacing each process.
5. Wait for readiness and verify live connections using credential v2 before advancing to the next instance.

If the platform lacks a zero-disruption binding refresh mechanism, the application must support multi-instance rollouts and the provider must keep the old credential valid throughout the transition. For single-instance apps or apps lacking readiness/rolling replacement, zero downtime cannot be promised merely by changing `VCAP_SERVICES`.

### Kubernetes

For integrations writing credentials into Kubernetes Secrets:

- If a Pod reads the Secret via environment variables, values inside the process do not auto-update; a new Pod rollout is required.
- If a Pod mounts a Secret volume, file contents update eventually via Kubernetes mechanics, yet the application must reload the file and swap connection pools safely.
- If `subPath` is used, do not rely on automatic Secret updates for that mounted file.
- If Secrets are managed by an external secrets controller, verify sync status, refresh intervals, and the secret version at the source.

Rolling updates require multiple replicas, readiness probes, and an appropriate PodDisruptionBudget. Each new Pod must build its connection pool with credential v2 and pass a smoke query before receiving traffic. Keep old Pods running until new Pods are healthy.

### Consumers Must Support Switching Credentials

Consumer applications should implement a connection pool switching mechanism:

1. Read the new credential version.
2. Create a new pool and open test connections.
3. Run a health query or least-privilege permission check.
4. Route traffic/DAOs to the new pool.
5. Drain the old pool so in-flight transactions finish.
6. Close the old pool.
7. Emit an acknowledgment signal confirming the new version is active if the integration provides an ack channel.

If an application reads credentials only at startup, perform a rolling restart instead of hot reloading. Never change the password at the provider first and figure out pool updates afterward; doing so will break new connections.

## Phase 5: Verifying Consumers and Revoking Old Credentials

Never revoke v1 merely because a single health check succeeded. Verify all consumers and replicas attached to the binding:

- Every Pod/CF process has received version v2.
- New connections using v2 succeed.
- Required queries/operations succeed under least privilege.
- Old connection pools have drained or closed their sessions.
- No traffic/connections use the old user or certificate during an observation window.
- Both the secret reference and binding ledger record v2 as active.
- An audit event records the actor/operation that initiated rotation.

Once conditions are met:

1. Switch ledger `credential_active_version=v2`.
2. Mark the rotation operation succeeded.
3. Revoke v1 at the provider.
4. Delete or disable the old secret version per retention/security policy.
5. Verify no old sessions/credentials remain on the provider.

If any consumer is still using v1, defer revocation and locate the un-updated replica/worker. Set an overlap deadline so old credentials are not retained indefinitely, while making the deadline generous enough for rollouts and backed by escalation if exceeded.

## Phase 6: Cutting Over the Plan and Endpoint

Once the target is synchronized and new credentials are ready, execute cutover in an observable sequence:

1. Throttle or briefly pause writes if the provider requires a consistency window.
2. Wait for replication lag to reach the defined threshold.
3. Fence any other operations mutating the same instance.
4. Switch the stable endpoint (proxy/VIP/DNS) to the target or promote the target per provider workflow.
5. Update the provider resource mapping and plan ID inside a single broker transaction.
6. Verify connectivity using consumer credential v2.
7. Re-enable writes and monitor errors/latency.
8. Keep the old source read-only or rollback-ready for a defined window.

If the endpoint changes, the broker must distribute the new endpoint to all associated bindings. A stable endpoint via proxy/DNS reduces the number of consumers requiring updates, though TTLs, connection pools, and DNS caches must still be accounted for. Never flip DNS and immediately decommission the source.

## Request/Response Examples and Operation Tracking

When a plan update is asynchronous, the broker returns an operation ID:

```json
{
  "operation": "upgrade-op-9001"
}
```

Platform polling:

```http
GET /v2/service_instances/inst-orders-001/last_operation?operation=upgrade-op-9001 HTTP/1.1
X-Broker-API-Version: 2.17
```

While preparing the target:

```json
{
  "state": "in progress",
  "description": "Synchronizing data to ha plan."
}
```

Upon completion:

```json
{
  "state": "succeeded",
  "description": "Instance has transitioned to ha plan."
}
```

If an update fails, the broker must accurately report whether the instance remains usable and whether the same request can be retried using the appropriate OSB API fields for update failures (`instance_usable`, `update_repeatable`). Do not include these two fields in responses for operations outside the specification's scope.

Rotation may be an internal workflow or triggered by the platform via supported capabilities/extensions. Do not invent non-standard OSB endpoints and assume every platform understands them. The rotation contract must be aligned across the broker, platform integration, and consumers.

## Operation Ledger, Idempotency, and Concurrency

Every plan upgrade or rotation must have its own operation ID. An internal table can store:

```text
broker_operation
----------------
operation_id
instance_id
binding_id
operation_type
request_fingerprint
idempotency_key
state
current_step
provider_job_id
source_resource_id
target_resource_id
credential_old_version
credential_new_version
attempt_count
lease_until
fencing_token
created_at
updated_at
```

Invariants:

- Retries of the same operation reuse the idempotency key.
- One instance cannot run two conflicting plan updates simultaneously.
- Rotations for two different bindings may run in parallel if provider quotas allow; the same binding must be serialized.
- Workers must claim operations using leases and fencing tokens.
- Queue redelivery checks terminal operation state before calling the provider.
- Provider results and broker mappings must be persisted before marking success.
- Operations with unknown outcomes transition to reconciliation rather than generating a new key.

Use a transactional outbox to commit operations alongside jobs. Never hold a database transaction open while waiting on the provider. Provider steps with side effects require checkpoints and compensation policies.

## Rollback Plan and Points of No Return

### Plan Upgrade Rollback

Before cutover, rollback is simpler because the source remains primary. After cutover, the target may have accepted new writes; you cannot simply point the endpoint back to the old source once data has diverged.

| Stage | Rollback |
|---|---|
| Precheck/preparing target | Delete the secondary target if certain it received no data/traffic worth keeping. |
| Copying data | Stop replication and clean up target; source keeps serving. |
| Verifying target | Keep source primary; fix target issues or cancel upgrade. |
| Cutover with no new writes | May point endpoint back to source if provider confirms safety. |
| Target has accepted writes | Requires reverse replication/restore/roll-forward; never do a naive DNS rollback. |
| Old resource deleted | Restore from backup or roll-forward; fast rollback may no longer be possible. |

### Credential Rotation Rollback

Before revoking v1, if v2 fails, consumers can switch back to v1 while v2 is fixed. After v1 is revoked, rollback is possible only if the provider allows recreating the old credential or issuing a replacement version. Never assume an old secret value can be recovered from hashes or the provider.

Therefore, points of no return are typically:

- The provider promoted the target and accepted new writes without reverse replication.
- The old credential was revoked and the provider disallows reactivation.
- The source resource was deleted after the rollback window.
- A schema contract dropped fields required by an older application version.

Before these points, enforce explicit preconditions and approvals. Past these points, prioritize roll-forward and reconciliation.

## Phased Rollout Plan

| Phase | Work | Completion Criterion |
|---|---|---|
| 0. Discover | Inventory instances, plans, bindings, consumers, provider resources, and secret versions. | No unidentified bindings/consumers remain. |
| 1. Precheck | Check transitions, quotas, backups, provider overlap, and app rollouts. | All preconditions pass. |
| 2. Prepare | Create target, standby, replication, and credential v2. | Target and v2 ready; source/v1 still active. |
| 3. Verify | Verify data consistency, TLS, grants, queries, and consumer readiness. | Tests pass, replication lag within threshold. |
| 4. Publish | Distribute endpoint/credential v2 to every consumer. | All consumers can use v2. |
| 5. Cutover | Switch endpoint/plan mapping and traffic. | Traffic runs on target, broker ledger persisted. |
| 6. Stabilize | Monitor errors/latency, drain old sessions. | No consumers use old endpoint/v1. |
| 7. Revoke | Revoke v1 and clean up source per retention. | No old dependencies remain; audit complete. |

If plan upgrade and rotation run in parallel, maintain a dependency graph. For example, credential v2 can be created on the target prior to cutover, while consumers switch endpoints and credentials together at one coordinated moment. Avoid scenarios where an app uses username v2 while the endpoint still points to the source lacking that user, or uses the target endpoint before credentials have been granted permissions.

## Example Dependency Graph

```mermaid
flowchart TD
    A["Precheck / lock instance"] --> B["Create HA target"]
    B --> C["Replicate data"]
    C --> D["Verify target"]
    D --> E["Create credential v2"]
    E --> F["Publish v2 to consumers"]
    F --> G["Verify all consumers"]
    G --> H["Cutover endpoint and plan mapping"]
    H --> I["Observe and drain old sessions"]
    I --> J["Revoke v1"]
    J --> K["Retire old resource after rollback window"]
    D -->|"Failure"| X["Abort target / keep source"]
    F -->|"Consumer not ready"| Y["Pause rollout; keep v1 active"]
    H -->|"Cutover failure"| Z["Rollback if no new writes; otherwise reconcile"]
```

## Pre-Production Testing

### Functional Tests

- `standard` → `ha` is accepted; unsupported transitions are rejected before provider calls.
- `previous_values` mismatching current state returns an appropriate conflict.
- `accepts_incomplete=true` creates a durable operation and returns `202`.
- Platform polling accurately receives `in progress`, `succeeded`, or `failed`.
- Service/plan capabilities in the catalog match real handlers.
- Bindings preserve exact `binding_id`, consumer references, and secret versions.

### Credential Rotation Tests

- Creating v2 does not invalidate v1 during the overlap window.
- Every app replica receives v2 and opens connections successfully.
- Consumers switch pools without prematurely closing active sessions.
- Revoking v1 occurs only after all consumers confirm.
- Rotation retries do not create orphaned users/roles or junk secret versions.
- Unbinding after rotation revokes both the active credential and dependent resources per policy.

### Failure Injection

| Injection Point | Expected Outcome |
|---|---|
| Worker dies after creating target | Retry recognizes target via idempotency/markers without creating a second target. |
| Replication lag stops decreasing | Do not cut over; source continues serving. |
| KMS/secret manager unreachable | Do not publish unreadable references. |
| One app replica fails to receive v2 | Keep v1 active, halt revocation, and investigate the replica. |
| Provider rejects credential v2 | Revert consumers to v1 or hold steady; do not cut v1. |
| Cutover timeout | Look up provider endpoint/primary state before retrying. |
| Broker DB error after provider cutover | Reconcile provider state and persist mapping; create no new resource. |
| Duplicate worker execution | Leases/fencing and idempotency prevent duplicate side effects. |
| Revoking v1 fails | Rotation may already be active but uncleaned; keep operation in cleanup-pending state. |

### Load and Compatibility Tests

- Multiple concurrent binding rotations stay within provider quotas.
- Rolling restarts do not disconnect all app replicas simultaneously.
- Platform-sent API versions remain compatible with the broker.
- Old and new broker versions both read the schema during the expand-contract window.
- DB connection pools and provider connection quotas suffice for the overlap period when both source/target and v1/v2 coexist.

## Observability and Completion Criteria

Monitor:

- Instance counts by old/new plan and upgrade state.
- Operation age, checkpoints, retry counts, and reconciliation backlog.
- Replication lag, failover status, and target health.
- Binding counts by credential version.
- Consumers that confirmed v2 vs. consumers still on v1.
- Authentication failures, connection errors, TLS errors, and provider 429/5xx responses.
- Active sessions by old/new user.
- Duration from publishing v2 to consumer verification.
- Overlap duration and rollback/roll-forward counts.

Never use passwords/tokens or full connection strings as log/metric labels. Use controlled operation IDs, binding IDs, secret versions, and provider request IDs.

Mark the capstone complete only when:

1. The instance retains the same identity and its current plan ID is the target plan.
2. The new provider resource is verified healthy and data is consistent.
3. Applications use the cut-over endpoint.
4. All active bindings hold valid credential versions.
5. All consumers/replicas have switched to the new credentials.
6. No connections/sessions use old credentials during the chosen observation window.
7. Old credentials are revoked and old secrets retired per policy.
8. Operation ledger, provider mappings, audits, and metrics are consistent.
9. The rollback window has ended or the old source is retained per operational decision.

## Practice Deliverables

Learners must produce the following documents and evidence in their practice environment:

- Plan transition matrix and list of OSB capabilities to advertise.
- Blue-green/replication diagram and dependency graph.
- Runbooks for precheck, cutover, rollback, and roll-forward.
- State machines for upgrade operations and binding rotations.
- Inventory of instances/bindings/consumers/provider resources and secret references (without secret values).
- Test evidence for credential overlap, consumer rollout, and revocation.
- Failure-injection report and reconciliation results.
- Dashboard/metric snapshots for replication lag, operation progress, and credential version adoption.
- Audit records confirming cutover and revocation timestamps.

## Final Operational Checklist

1. Plan transitions are supported and catalog flags are accurate.
2. Instance/binding identities do not change outside contract rules.
3. Backups/restores are rehearsed and the source remains rollback-ready.
4. The target is synchronized and passes validation.
5. The provider supports overlapping credentials or a dual-user strategy exists.
6. Secret v2 is stored safely with proper ACLs.
7. Consumer rollouts use readiness checks and do not replace all replicas simultaneously.
8. All consumers have verified connectivity using v2.
9. Endpoint/plan mapping is cut over in a single fenced step.
10. V1 is revoked only after zero consumers remain on it.
11. Retries and worker restarts create no duplicate resources/credentials.
12. Rollback/roll-forward conditions and points of no return are explicit.
13. Audits, metrics, and reconciliation confirm final state.

## Conclusion

Zero-downtime plan upgrades and credential rotation are related workflows that require separate state machines and checkpoints. Keep instance/binding identities stable, prepare the target via blue-green, synchronize data before cutover, create new credentials with an overlap window, distribute and verify across every consumer, and only then switch endpoints and revoke old credentials. With Spring Cloud Service Broker, the OSB API coordinates the update/binding lifecycle, while the provider adapter, secret manager, and consumer rollout determine whether the transition is truly safe. Call it zero-downtime only when every consumer maintains connectivity throughout overlap and cutover; if the platform or provider cannot support that, publish a maintenance window and bound disruption instead of promising an impossible capability.
