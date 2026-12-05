# Decommissioning a Broker and Handing Over Active Resources

A service broker may stop being developed or operated while service instances it provisioned are still serving production applications. Deleting the deployment or deregistering the broker too early can destroy the ability to update, bind, unbind, deprovision, read operation status, or revoke credentials. Backend resources continue existing with no component knowing how to manage them; that is an orphaned resource state, which can cause ongoing costs, security risks, or data loss.

In the **SPRING_CLOUD_SERVICE_BROKER** module, retirement must be treated as a controlled migration. Operations teams must inventory instances and bindings, stop accepting new workloads per plan, finish or reconcile in-flight operations, transfer ownership of state and provider resources to a replacement broker, maintain platform compatibility during the transition period, and only then remove the old broker. The goal is to ensure active resources always have a clear owner throughout the entire process.

## 1. Distinguishing Broker Retirement, Service Retirement, and Plan Retirement

Different retirement scopes exist. Without scoping precisely, cleanup actions can impact services outside the planned retirement.

| Scope | Meaning | What must be preserved |
|---|---|---|
| Retiring a plan | Disallow new instances on that plan | Existing instances still need retrieve, policy-permitted updates, bind/unbind, and deprovision |
| Retiring a service offering | Accept no new provisions for the service | Existing instances and bindings must be managed until migrated or reclaimed |
| Retiring a provider/backend | Stop provisioning new resources on the old provider | May require migrating data/resources or keeping the old adapter for cleanup |
| Replacing broker implementation | Move API and logic from old broker to new broker | ID mappings, state, operations, and ownership must be handed over |
| Removing broker from platform | Delete broker registration or endpoint from platform | Must verify whether the platform still needs to call the broker for existing instances |
| Retiring the entire product | End service and contract | Requires notice, data exports, deprovisioning, credential revocation, and retention |

Stopping catalog publication of a plan is not the same as deprovisioning instances. Deregistering a broker from the platform also does not prove provider resources were deleted. These actions have distinct lifecycles and impacts.

### The OSB API Does Not Define a Universal Broker Handover Endpoint

The Open Service Broker API defines contracts for catalog, provision, update, bind, unbind, deprovision, and last operation. This contract does not provide a portable operation to transfer ownership of all instances from broker A to broker B or for a platform to automatically import state from a new broker.

Therefore, retirement workflows must coordinate platform capabilities, broker implementations, provider APIs, and operational tooling. Cloud Foundry, Kubernetes integrations, or internal platforms may have specific rules for deregistration and service instance migration. Verify behavior on the exact running version before changing registrations.

## 2. Invariants That Must Never Be Broken

Throughout handover, maintain the following invariants:

1. Every existing service instance must have a clearly accountable broker or operations team.
2. Every active binding must have a path to revoke credentials and update consumers.
3. Every accepted operation must reach a terminal outcome or a tracked reconciliation state.
4. Two brokers must never write lifecycle state for the same instance concurrently without fencing/ownership mechanisms.
5. Never delete provider resources solely because broker registration was removed.
6. Never delete state stores or secret references before confirming handover/retention.
7. Never lose the ability to deprovision or respond to security incidents during the transition period.
8. Every decision to retain, move, export, or delete data must have an audit trail and an owner.

Use one control question per instance: **if the platform sends DELETE or a user needs to revoke a binding right now, which system will handle it and which provider resource will it locate?** Without a concrete answer, that instance has not yet been handed over.

## 3. Choosing the Right Handover Strategy

Not every broker retirement requires moving backend resources. You can keep resources in place and transfer only management ownership, or migrate both data and resources to another provider.

| Strategy | Approach | Suitable when | Main risks |
|---|---|---|---|
| In-place ownership transfer | New broker takes over existing provider resources and state | Provider resources stay unchanged; APIs are compatible | Missing mappings/state or both brokers acting concurrently |
| Shared state cutover | New broker uses the same state store after fencing | Same schema or safe migration already exists | Schema compatibility and dual writers |
| Export/import state | Snapshot metadata and import into new store | Separate databases or platform switches | Inconsistent snapshots; missing bindings/operations |
| Blue-green broker | New broker runs alongside; traffic shifts per scope | Need low downtime and rollback | Both brokers receiving requests or using different secrets |
| Backend resource migration | Create new resources, migrate data, switch consumers | Changing provider/region/engine | Downtime, data consistency, credential rotation |
| Customer-managed handover | Export data and guide customers to migrate themselves | Compatibility cannot be maintained or service is ending | Customers must coordinate multiple steps |

### In-Place Handover

The new broker takes over existing resource IDs, keeps required instance ID/plan mappings, and continues serving the API. This is typically the lowest-impact option when provider APIs and data models remain compatible.

### Backend Migration

The new broker provisions new resources, migrates data and bindings, and only then retires old resources. A consistency strategy such as replication, change data capture, write freezes, or maintenance windows is required. Never treat importing broker metadata as having migrated backend data.

### Customer Handover

If customers must migrate themselves to another service, provide exports, end-of-life schedules, new connection string instructions, overlap windows, data verification steps, and old resource teardown dates. Never keep old credentials active indefinitely just so customers can fall back.

## 4. Complete Inventory Before Announcing Retirement

Start with a traceable inventory pulled from the state store, provider inventory, and platform records. Do not merely count service instances.

### Data to Inventory

| Group | Data |
|---|---|
| Catalog | Service IDs, plan IDs, bindable, schemas, capabilities, dashboard URL/client, and contract versions |
| Instance | External instance ID, internal ID, service/plan ID, tenant, platform registration, region, lifecycle state |
| Binding | Binding ID, parent instance, consumer identity, credential reference, binding state |
| Operation | Operation ID, type, state, retry count, provider operation ID, created/updated timestamps |
| Provider resource | Resource ID, account/project, region, network, encryption keys, tags, and dependencies |
| Credential | Secret reference/version, expiry, rotation state, scope, and consumers requiring updates |
| Quota | Used, reserved, limit, reservation owner, and quota needed for cleanup |
| Data | Backups, retention, encryption, replication, export formats, and data owner |
| Platform | Broker registrations, endpoints, authentication, platform ID, service access, and visibility |
| Contract | SLAs, support contacts, migration notices, legal holds, and termination deadlines |

Reconcile three sources:

- Broker state store: instances, bindings, operations, and ownership.
- Provider inventory: resources that actually exist, including resources without broker records.
- Platform inventory: service instances/bindings the platform believes are provisioned.

Discrepancies across sources must be resolved before cutover. For instance, a database on the provider with no broker instance record may be an orphan; an ACTIVE broker instance with no provider resource may be state drift. Never automatically delete or ignore mismatched records.

### Resource Grouping

Every instance should be classified into a bucket:

- ACTIVE_AND_IN_USE: actively serving consumers.
- IDLE_OR_UNUSED: no active consumer, yet still retained by customers.
- PROVISIONING_OR_UPDATING: has non-terminal operations.
- DEPROVISIONING: teardown in progress.
- FAILED_OR_UNKNOWN: provider outcome undetermined.
- MIGRATION_REQUIRED: requires moving resources/data.
- HANDOVER_READY: meets all conditions for the new broker to take ownership.
- RETIREMENT_BLOCKED: subject to legal hold, provider errors, missing mappings, or unconfirmed owner.

These buckets support risk-based planning rather than handling all instances with one bulk command.

## 5. Designing Retirement States

Manage broker retirement via a persisted, audited workflow. Example:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ANNOUNCED
    ANNOUNCED --> PROVISION_FROZEN
    PROVISION_FROZEN --> DRAINING
    DRAINING --> HANDOVER_READY
    HANDOVER_READY --> CUTOVER
    CUTOVER --> READ_ONLY
    READ_ONLY --> DEREGISTERED
    DEREGISTERED --> CLEANED
    DRAINING --> RETIREMENT_BLOCKED
    HANDOVER_READY --> RETIREMENT_BLOCKED
    RETIREMENT_BLOCKED --> DRAINING
    RETIREMENT_BLOCKED --> HANDOVER_READY
    ANNOUNCED --> ACTIVE: cancel retirement
    PROVISION_FROZEN --> ACTIVE: rollback before cutover
~~~

| State | Meaning | Key behavior |
|---|---|---|
| ACTIVE | Broker operates normally | Catalog and lifecycle operations per policy |
| ANNOUNCED | Retirement schedule published | Notifications, inventory, and migration support |
| PROVISION_FROZEN | No new provisions accepted for retired scope | Existing instances continue being served |
| DRAINING | Waiting for operations to finish and handling retries | No new workloads accepted; cleanup continues |
| HANDOVER_READY | Snapshots, mappings, and owners verified | Ready to transfer authority |
| CUTOVER | New broker assumes write authority | Old broker is fenced |
| READ_ONLY | Old broker serves lookup/reconciliation per plan | No new mutations created |
| DEREGISTERED | Registration removed from platform | Data retained for retention and incident handling |
| CLEANED | Retention ended and permitted artifacts deleted | Only after confirming resources/credentials |

This is an internal state machine, not mandatory OSB API states. Record transition timestamps, actors, reasons, service/plan/platform scope, and check results. If retirement is canceled before cutover, you can revert to ACTIVE after verifying catalog and request routing. After cutover, rollback requires an explicit reverse ownership transfer.

## 6. Scheduling and Communicating with Users

Retirement impacts platform operators, tenant administrators, application teams, support, and provider teams. Notices should include:

- Affected services/plans/platforms.
- Cutoff date for new provisions.
- Cutoff date for updates or configuration changes if applicable.
- Cutover window and potential disruption duration.
- Final date for bind/unbind or deprovision via the old broker.
- Replacement options and compatibility conditions.
- How to export data, back up, and verify restores.
- How to switch connection credentials and consumer configurations.
- Support contacts, escalation paths, and incident channels.
- Deletion date for resources/credentials if customers take no action.

Notices must distinguish the plan end-of-sale date from the end-of-support date for active instances. If customers do not need to migrate because the new broker takes over in place, state that clearly and specify any changes consumers must still make, if any.

Never commit to migration durations before testing against representative data and provider resources. For stateful services, define downtime, RPO, RTO, and how write traffic is handled during cutover.

## 7. Freezing New Provisions While Still Serving Old Instances

This phase is frequently implemented incorrectly. Once provisioning is frozen, the broker may still need to handle:

- GET catalog or catalog filtering per platform policy.
- Retrieve instance if supported by the broker.
- Last operation for in-flight operations.
- Bind/unbind during the announced transition window.
- Updates if permitted by policy and non-conflicting.
- Deprovision so customers can terminate resources.
- Retries/reconciliation for already-accepted operations.

You do not necessarily have to keep every capability open until the final day; decisions must follow the plan and platform contract. However, shutting down all endpoints immediately after freezing provisions can leave the platform unable to unbind/deprovision or poll operation results.

### Broker Lifecycle Gate

A policy state can be added in the application service:

~~~java
public Mono<Void> assertProvisionAllowed(
        String serviceId,
        String planId) {

    return retirementPolicy.currentState(serviceId, planId)
        .flatMap(state -> {
            if (state == RetirementState.ACTIVE
                    || state == RetirementState.ANNOUNCED) {
                return Mono.empty();
            }

            return Mono.error(
                new ServiceOfferingRetiredException(serviceId, planId)
            );
        });
}
~~~

This example illustrates internal policy only. Explicitly decide whether ANNOUNCED still permits provisioning. Under PROVISION_FROZEN, reject new provision requests before reserving quotas or calling the provider. Do not leave the catalog advertising a plan as provisionable while the backend rejects requests without consistent notices or error mapping.

For deprovision, do not apply the same gate as provision. Resource reclamation rights should generally remain open throughout retirement unless an alternative verified cleanup workflow exists.

## 8. Draining In-Flight Operations

Before transferring ownership, identify all in-flight operations and bring them to a safe conclusion.

1. Block creation of new operations within the frozen scope.
2. List ACCEPTED, QUEUED, IN_PROGRESS, and RETRY_WAIT operations.
3. Identify worker owners, leases, retry schedules, and provider operation IDs.
4. Wait for normal operations to finish within the time budget.
5. For overdue operations, check provider state before retrying.
6. Route unknown outcomes to the reconciliation queue.
7. Confirm no worker still holds a lease or writes state for instances being transferred.
8. Record final states and operation history into the handover snapshot.

Never purge job queues or reset operations to FAILED just to clear the inventory. A timed-out create may have already succeeded on the provider; if the new broker lacks the provider operation ID or idempotency key, retries can provision duplicate resources.

### Drain Completion Criteria

A scope should transition to HANDOVER_READY only when:

- No operations remain in flight, or all remaining operations have an assigned takeover owner.
- No messages remain stranded in retry queues/DLQs.
- Worker leases are released or fencing tokens invalidated.
- Unknown provider outcomes are reconciled or have a handling plan.
- The state store and provider inventory are reconciled.
- Bindings and credentials have clear states.
- The snapshot carries a version, checksum, and creation timestamp.

If an operation cannot drain, convert it into a tracked blocker with an owner and deadline—never silently ignore it.

## 9. Handing Over the State Store and Mappings

The state store is the map showing which resources the broker manages and how to call providers. Missing even one auxiliary table during handover can break deprovisioning or credential revocation.

### Data That Must Be Transferred

- Instance identities and external IDs.
- Internal IDs and tenant/platform ownership.
- Service IDs, plan IDs, and catalog versions.
- Provider resource IDs and provider accounts/regions.
- Normalized provision parameters, excluding secrets.
- Binding records and secret references.
- Operation history, last operation states, and provider operation IDs.
- Idempotency keys/fingerprints and prior request outcomes.
- Quota reservations and cleanup responsibilities.
- Dashboard references, metadata, and audit correlations.
- Retirement/handover status and ownership versions.

Never export secret values into CSV files or regular artifacts. Transfer secrets via secret manager replication, encrypted vault exports, or controlled credential rotation workflows. Snapshots containing sensitive data must be encrypted, access-restricted, and logged by recipient.

### Versioning Snapshots

Example snapshot manifest:

~~~json
{
  "snapshot_version": 3,
  "source_broker": "broker-v1",
  "target_broker": "broker-v2",
  "created_at": "2026-11-27T10:00:00Z",
  "scope": {
    "platform_id": "cf-prod-a",
    "service_ids": ["svc-postgresql"]
  },
  "instance_count": 128,
  "binding_count": 294,
  "operation_count": 0,
  "checksum": "sha256:..."
}
~~~

This manifest is illustrative. Snapshots require a schema version, source/target identities, scope, record counts, checksums, encryption metadata, and validation status. Never put credential values inside manifests.

The new broker must validate the snapshot before importing: supported version, valid checksum, duplicate keys, foreign keys, provider account references, and required fields. Imports should be idempotent so re-runs after errors do not duplicate records.

## 10. Preventing Two Brokers from Managing the Same Resource

Blue-green deployments can leave both old and new brokers running simultaneously. If both accept requests or run workers, they can trigger competing operations, delete resources being updated, or overwrite state.

Ownership/fencing mechanisms are required:

- Each instance has an owner broker ID.
- Each ownership transfer increments an ownership epoch/version.
- Workers execute an operation only if the job's epoch still matches the current epoch.
- Database updates use compare-and-set or optimistic locking.
- Leases carry expiries and fencing tokens; only the lease holder may write.
- The old broker is blocked from writing after cutover.
- Provider calls carry idempotency keys where supported by the provider.

Record example:

~~~java
public record ResourceOwnership(
    UUID instanceId,
    String ownerBrokerId,
    long ownershipEpoch,
    Instant transferredAt
) {}
~~~

When the new broker takes over, a transaction updates `ownerBrokerId` and increments `ownershipEpoch`. Old workers holding a lower epoch must abort before mutating state. Checking only whether an old process is running is insufficient; an old worker can resume after a network partition or long GC pause.

If old and new brokers use separate state stores, enforce a cutover point with explicit fencing. Never let both write independently hoping eventual consistency will resolve conflicts.

## 11. Preserving ID and OSB Contract Compatibility

Platforms and consumers may store service instance IDs, binding IDs, service IDs, and plan IDs. Changing these values arbitrarily can leave platforms unable to locate resources or route requests to the wrong broker.

### Preserve IDs When Possible

When service semantics stay unchanged, prioritize keeping these stable:

- Service ID.
- Plan ID.
- External instance ID.
- Binding ID.
- Operation identity or mapping to a new operation.
- Dashboard URL/reference if users bookmarked it.

Stable IDs minimize platform-side changes. However, keeping IDs does not guarantee full service/plan implementation compatibility. The new broker must understand metadata and parameters created by the old broker.

### When IDs Must Change

If a service or plan changes semantics, create explicit mappings:

| Old ID | New ID | Rule |
|---|---|---|
| svc-postgresql-v1 | svc-postgresql-v2 | Map only if resources and API contracts are compatible |
| plan-standard-v1 | plan-standard-v2 | Check capacity, pricing, backups, and SLAs |
| old-instance-id | internal-instance-id | Keep external ID or map without losing uniqueness |
| old-binding-id | new-binding-id | Maintain consumer references and revocation paths |

The OSB API provides no generic operation for platforms to swap an instance's service ID/plan ID on their own. If platform-stored IDs must change, use the platform's migration workflow or require provisioning a new service instance and moving consumers via a supported process.

Never return a new service ID for an old instance in responses just to hide an incomplete mapping.

## 12. Handing Over Provider Resources Without Creating Duplicates

If provider resources still exist, the new broker should adopt them by their existing provider resource IDs rather than provisioning new ones.

Handover must verify:

- The resource ID actually exists.
- The resource sits in the right account/project/region.
- The resource belongs to the expected tenant/platform scope.
- Owner tags/labels are updated per policy.
- Networking, encryption keys, and IAM permissions remain valid.
- The provider API version is supported by the new broker.
- The new broker holds credentials with sufficient permissions to manage and clean up.
- Resource state matches the state store.
- Quota reservations and billing ownership have transferred.

An import/attach adapter can use provider APIs to read the resource and create mapping records. Never use a create operation in place of attach when the provider resource already exists; this prevents creating a second database, cluster, or bucket.

If the provider does not support ownership transfer, you may need account sharing, new IAM roles, or resource migration. That is a provider-specific decision and must be tested beforehand.

## 13. Handing Over Active Consumer Bindings and Credentials

Bindings typically contain credentials or connection details currently used by applications. This is the highest-risk area for outages if rotated or revoked at the wrong moment.

### Options

1. **Keep credentials unchanged:** the new broker takes over secret references and management authority for existing credentials.
2. **Credential overlap:** create new credentials, keep old and new valid briefly, update consumers, and then revoke old ones.
3. **Rebind/recreate bindings:** create new bindings via platform workflows, update applications, and then unbind old bindings.
4. **Customer-managed migration:** supply details and schedules so applications update secrets/connections themselves.

Never put plaintext credentials inside snapshots. Transfer secret references or use secret manager replication. The new broker must prove it can read/rotate/revoke credentials before assuming binding ownership.

### Safe Rotation Sequence

~~~mermaid
sequenceDiagram
    participant Old as Old Broker
    participant New as New Broker
    participant SM as Secret Manager
    participant App as Consumer
    participant DB as Provider

    Old->>New: Hand over binding metadata and secret reference
    New->>SM: Verify read access to current version
    New->>DB: Verify current credential
    New->>DB: Create new credential if needed
    New->>SM: Store new version
    New-->>App: Deliver updated details via platform workflow
    App->>DB: Connect using new credential
    New->>DB: Verify new activity
    New->>DB: Revoke old credential
~~~

Never revoke the old credential immediately after creating a new one. Confirm consumers have switched over and can connect. If the platform manages binding credential distribution, perform rotation through the platform's workflow so apps receive updates properly.

When a service retires completely, revoke active credentials and certificates, remove temporary tokens, update firewalls/IAM, and confirm no consumers still use old endpoints.

## 14. Protecting Data and Backups During Migration

For stateful databases, object storage, or message brokers, metadata migration and data migration are two separate workstreams.

### Data Plan

- Identify data owner, data classification, and retention.
- Choose full backup, snapshot, replication, or change data capture.
- Define RPO/RTO and downtime per plan.
- Encrypt data in transit and at rest.
- Verify encryption keys are usable by the new broker/provider.
- Run checksums or record-count validation.
- Test restoring into an isolated environment.
- Schedule a cutover window and freeze writes if needed.
- Prepare a rollback or forward-fix plan.
- Define when the old copy may be deleted.

When using replication, measure replication lag before shifting write traffic. When freezing writes, confirm consumers stop writing to the source or use a verified dual-write/CDC mechanism. Do not compare file counts alone; verify schemas, indexes, transaction logs, and critical business data.

### Do Not Delete the Source Copy Too Soon

Keep source backups/snapshots through the agreed retention window. Delete only after owners confirm target data completeness, applications work, the rollback window has expired, and legal holds allow it. Broker retirement is not grounds for bypassing data retention policies.

## 15. Cloud Foundry Integration When Retiring a Broker

Cloud Foundry manages service broker registrations and their advertised services/plans. Behavior around broker deregistration, visibility, instance dependencies, and service lifecycles can depend on the Cloud Controller/CAPI version and how operators run the foundation.

A safe process:

1. List broker registrations and service offerings on the foundation.
2. Identify remaining service instances, bindings, and async operations.
3. Verify how the running Cloud Controller version behaves when a service broker is deleted or services/plans change.
4. Freeze new provisions per plan and verify Apps Manager/CLI stop advertising retired offerings.
5. Keep broker endpoints and authentication active while the platform still needs to invoke lifecycle APIs.
6. When replacing a broker, update registrations or routing in a controlled way; verify existing instances route to an implementation holding their state.
7. Verify binding credentials and app environments after cutover.
8. Deregister the old broker only when no instances still require it or a platform-supported transfer mechanism has completed.
9. Retain audit logs and exported records per retention policy.

Never assume deleting a broker registration automatically deletes provider resources, transfers instances to a new broker, or preserves deprovision capabilities. Before running deregister/delete commands in production, test behavior on a foundation running the same version and inspect inventory results.

### Dashboard and Service Access

If the broker provides a dashboard URL or Dashboard SSO, hand over:

- Dashboard hostname and TLS certificate.
- UAA/dashboard client registration.
- Redirect URIs and secret rotation.
- Instance reference mappings.
- Permission checks and ownership scopes.
- Audit, session, and access policies.

Never let the old dashboard display management access after ownership moves to the new broker. The dashboard must look up the current owner or redirect to the new UI using verified mappings.

## 16. Kubernetes and Operator-Based Platform Integration

If the broker is invoked via a Kubernetes controller/operator, removing the deployment too early can leave resource finalizers stuck or prevent cleanup.

Check:

- Remaining Custom Resource instances.
- Related ServiceBindings or Secrets.
- Finalizers requiring controller handling.
- CRD versions and conversion webhooks.
- Admission webhooks and service endpoints.
- RBAC/service accounts of old and new controllers.
- Namespaces, cluster scope, and owner references.
- Reconciling queues/jobs.
- Secret references and provider credentials.
- Helm release/operator subscriptions and uninstall order.

### Finalizers

A finalizer typically holds a resource in deletion-pending state until the controller completes cleanup. Deleting the controller first can leave resources stuck in Terminating indefinitely. Before uninstalling:

1. Stop creating new Custom Resources per policy.
2. Let the controller process them or transfer finalizer responsibility to the new controller.
3. Verify provider resources were transferred or reclaimed.
4. Confirm no finalizers remain owned by the old controller.
5. Delete CRDs/webhooks only after no custom resources still need them.

Never strip finalizers in bulk just to let a namespace or Helm release terminate. Removing finalizers without cleaning up the provider leaves backend resources orphaned.

### CRD Version Handover

If the new broker/operator uses a different CRD schema, version conversion or data migration is required. Verify all stored objects are read/written by the new version; verify webhooks remain available throughout migration. Never remove an old CRD version until all objects are converted and clients no longer use that version.

## 17. Designing a Blue-Green Cutover

A cutover can be broken into steps:

~~~mermaid
flowchart TD
    A["Inventory and baseline"] --> B["Deploy new broker in shadow mode"]
    B --> C["Import snapshot and validate"]
    C --> D["Verify provider access and permissions"]
    D --> E["Freeze writes on old broker"]
    E --> F["Drain operations and release leases"]
    F --> G["Transfer ownership epoch"]
    G --> H["Route requests to new broker"]
    H --> I["Smoke test lifecycle and polling"]
    I --> J["Keep old broker read-only during retention window"]
    J --> K["Deregister and clean up upon approval"]
~~~

### Shadow Phase

The new broker reads snapshots or provider inventory without writing resources. Compare retrieve results, plan mappings, binding metadata, and operation states against the old broker. Never allow a shadow broker to call real creates/deletes.

### Freeze and Fencing

At cutover time:

- Disable new mutating requests on the old broker by scope.
- Drain operations.
- Stop/release worker leases.
- Increment the ownership epoch in a transaction.
- Switch routing.
- The new broker verifies the epoch before every write.
- The old broker rejects mutations if it no longer owns the epoch.

### Smoke Tests

Run on a canary instance or test tenant:

- Retrieve instance.
- Read last operation.
- Bind/unbind if the workflow permits.
- Update a non-destructive attribute if available.
- Verify provider identity and quotas.
- Deprovision a dedicated test resource.
- Confirm audits and metrics record the new broker.

Never use a production resource serving live applications to test deprovisioning.

## 18. Rollback and Forward Recovery

Rollback must be designed before cutover. Once the new broker accepts writes, the old broker cannot simply be switched back on because state and provider resources may have changed.

### Rollback Conditions

- The new broker has not made irreversible changes or a reconciliation path exists.
- Snapshots/CDC are sufficient for the old broker to read the new state.
- Ownership epochs can be transferred back safely.
- Old provider credentials remain valid or can be reissued.
- Routing can revert.
- No in-flight operation loses its owner.

### Rollback Procedure

1. Freeze mutations on the new broker.
2. Drain/reconcile newly created operations.
3. Export delta state and provider mappings from the new broker.
4. Import deltas into the old broker or prepare a recovery broker.
5. Transfer the ownership epoch back to the designated owner.
6. Update routing and verify reads/operations.
7. Reopen mutations by scope.
8. Declare an incident and monitor reconciliation.

If resources were already altered by the new broker, fixing forward on the new broker may be safer than rolling back. Never transfer authority back to an old broker that cannot understand the new schema or provider state.

## 19. Broker Removal and Final Cleanup

Execute deregistration and cleanup only after proving:

- No instances still require the old broker, or the platform moved routing/ownership via a supported mechanism.
- No bindings still require credential cleanup.
- No operations remain in flight, or remaining ones have a new owner.
- Provider inventory is reconciled with the state store.
- Quota reservations and billing responsibilities have transferred.
- Backups/exports are verified.
- Platform operators and service owners approve.
- Monitoring shows no alerts for instances/workers belonging to the old broker.
- Retention/legal holds allow data deletion.

After deregistration, retain packages/configs needed for recovery or investigation per retention policy. Revoke broker API credentials, provider service accounts, certificates, dashboard clients, webhook secrets, and network allowlists in stages. Before revoking, verify no other workload shares those credentials.

Never delete a secret store namespace or database schema just because a deployment scaled to zero. Cleanup must be driven by inventory and owner sign-off.

## 20. Responsibility Assignment Table

Retirement typically spans multiple teams. A simple RACI prevents ownership gaps:

| Task | Broker team | Platform team | Provider team | Service owner |
|---|---|---|---|---|
| Inventory instances/bindings | R | C | C | A |
| Freeze provisions | R | A/C | C | I |
| Drain operations | R/A | I | C | I |
| Export/import broker state | R/A | C | C | I |
| Provider resource transfer | C | I | R/A | C |
| Consumer credential migration | R | C | C | A |
| Platform routing/deregistration | C | R/A | I | I |
| Data validation/acceptance | C | I | R | A |
| Final cleanup | R | C | R | A |
| Audit/retention sign-off | R | C | C | A |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Adapt to your organization. Every resource/tenant needs a concrete owner; never sign off handover solely at the project level without per-instance accountability.

## 21. Example Retirement Registry in the Broker

Retirement state can be managed in the database:

~~~java
public enum RetirementState {
    ACTIVE,
    ANNOUNCED,
    PROVISION_FROZEN,
    DRAINING,
    HANDOVER_READY,
    CUTOVER,
    READ_ONLY,
    DEREGISTERED,
    CLEANED,
    BLOCKED
}

public record BrokerRetirementScope(
    String platformId,
    String serviceId,
    Set<String> planIds,
    RetirementState state,
    Instant effectiveAt,
    String targetBrokerId,
    long ownershipEpoch
) {}
~~~

Services use the registry to check allowed actions:

~~~java
public Mono<Void> assertActionAllowed(
        BrokerAction action,
        RetirementState state) {

    if (state == RetirementState.ACTIVE) {
        return Mono.empty();
    }

    if (action == BrokerAction.DEPROVISION
            || action == BrokerAction.UNBIND
            || action == BrokerAction.GET_LAST_OPERATION) {
        return Mono.empty();
    }

    if (state == RetirementState.PROVISION_FROZEN
            || state == RetirementState.DRAINING) {
        return Mono.error(new ServiceOfferingRetiredException());
    }

    return Mono.error(new BrokerRetiredException());
}
~~~

This is policy pseudocode. In practice, distinguish update/retrieve/bind according to transition windows and platform behavior. Deprovision/unbind generally must remain supported for cleanup, yet stay open only when the broker retains sufficient state/provider access and valid authorization.

The retirement registry should store actor, timestamp, reason, target broker, scope, and policy version. All state transitions should be conditional so two operators cannot advance states in unintended orders.

## 22. Testing the Handover Plan

Do not test only that the new broker boots successfully. Test the entire ownership transfer path and failure modes.

| Test case | How to execute | Expected outcome |
|---|---|---|
| Inventory completeness | Compare broker DB, platform, and provider inventory | Discrepancies listed with assigned owners |
| Provision freeze | Send provision after cutoff | Rejected per contract without calling provider |
| Existing deprovision | Send DELETE for an old instance | Valid owning broker executes cleanup |
| In-flight operation | Cut over while operation is running | Drains or transfers owner without losing the job |
| Unknown provider outcome | Simulate timeout after create | Reconciles before retry; no duplicate resources |
| Snapshot checksum | Flip one byte in snapshot | Import is rejected |
| Snapshot schema version | Import unsupported version | Halts before writing state |
| Duplicate import | Import the same snapshot twice | Idempotent; no duplicate records |
| Ownership fencing | Old worker runs after cutover | Stale epoch is rejected |
| Dual writer | Both brokers send mutations | Only current owner can write |
| Binding credentials | Transfer secret reference | New broker reads and verifies it |
| Credential rotation | Candidate fails or consumer not yet switched | Old credential is not revoked prematurely |
| Provider attach | Import existing resource | No new resource created |
| Cloud Foundry deregistration | Test on same-version foundation | Behavior and dependencies verified |
| Kubernetes finalizers | Old controller stops during delete | Finalizer handled by owning controller |
| CRD conversion | Upgrade stored object version | No fields or references lost |
| Rollback | Error after canary cutover | Ownership/routing reverts cleanly |
| Final cleanup | Inventory shows no old owners | Only eligible artifacts deleted |
| Security audit | Perform transfer/revoke | Actor, target, reason, and correlation logged |
| Recovery drill | Restore snapshot and provider mappings | Recovers within defined RTO |

Tests should use fake providers or sandboxes with dedicated resources. Never use production resources serving live applications as fixtures for deprovision tests.

## 23. Pre-, During-, and Post-Cutover Checklist

### Before Cutover

- [ ] Retirement scope and cutoff dates approved.
- [ ] Platform/provider behavior verified for exact versions.
- [ ] Instance, binding, operation, and resource inventory complete.
- [ ] Every resource/tenant has an assigned owner.
- [ ] New broker has catalog/plan compatibility and provider access.
- [ ] Snapshots/exports checksum-verified and test-imported.
- [ ] Credentials and secret references handed over securely.
- [ ] Backups, RPO/RTO, rollback, and support windows defined.
- [ ] Alerts and dashboards distinguish old vs. new brokers.

### During Cutover

- [ ] New provisions frozen for the target scope.
- [ ] Operations drained or handed off to a new owner.
- [ ] Worker leases and fencing tokens verified.
- [ ] State imports and provider resource mappings verified.
- [ ] Ownership epoch transferred atomically.
- [ ] Routing to the new broker verified.
- [ ] Smoke tests for retrieve, bind/unbind, polling, and cleanup passed.
- [ ] Consumer credentials work after cutover.

### After Cutover

- [ ] New broker is the sole owner of each resource.
- [ ] No operations or queue messages left stranded.
- [ ] Quotas, billing, auditing, and monitoring transferred.
- [ ] Old broker is read-only/fenced.
- [ ] Old platform registration removed only after dependencies end.
- [ ] Old provider credentials, certificates, and dashboard clients revoked on schedule.
- [ ] Backups/retention preserved per policy.
- [ ] Owners confirm service health and close the incident window.

## 24. Common Mistakes When Retiring a Broker

| Mistake | Consequence | Mitigation |
|---|---|---|
| Deleting deployment before inventorying | Nowhere left to find resource IDs and credential references | Inventory and export first |
| Assuming deregistering broker cleans up resources | Provider resources become orphaned | Verify platform/provider behavior and clean up separately |
| Removing catalog and shutting down all endpoints | Old instances cannot unbind/deprovision | Maintain lifecycle paths until cutoff |
| Moving state while forgetting operations | Last operation and retries lose consistency | Hand over operation history/queues |
| Two brokers writing the same resource | State races and destructive actions | Ownership epochs and fencing |
| Importing without bindings | Consumers still hold credentials broker cannot revoke | Reconcile binding inventory |
| Revoking old secrets too early | Applications lose connectivity | Credential overlap and consumer verification |
| Moving metadata without moving data | Apps see resource yet data is missing | Separate data migration/validation |
| Deleting controller before finalizers | Kubernetes resources stuck Terminating forever | Transfer finalizer responsibility first |
| Deleting CRDs too early | Lose ability to read/migrate objects | Convert and verify objects first |
| Running old broker concurrently without fencing | Dual writers and duplicate provider calls | Shadow reads, freeze, epoch cutover |
| Having no rollback | Single cutover error prolongs outage | Rehearse rollback or forward recovery |
| Deleting backups/secret stores immediately | Lose recovery or incident response capability | Enforce retention and sign-off |
| Leaving no owner after handover | Resources lack anyone accountable | Assign owners and SLAs per scope |

## 25. Principles to Remember

Retiring a service broker is a transfer of operational responsibility, not just shutting down an application. Service instances and bindings may continue operating long after the broker stops accepting new provisions. Ensure every resource retains an owner, state, provider mapping, credential path, and cleanup capability.

When operating **SPRING_CLOUD_SERVICE_BROKER**, uphold these principles:

- Distinguish retiring a plan, service offering, backend provider, and broker registration.
- Do not assume the OSB API has a portable broker handover endpoint.
- Inventory and reconcile broker state, platform records, and provider resources.
- Freeze new provisions by scope while maintaining lifecycle operations needed by existing instances.
- Drain/reconcile operations before cutover.
- Transfer state, bindings, operations, idempotency mappings, and provider resource identities.
- Use ownership epochs/fencing to prevent dual writers.
- Keep service/plan/instance/binding IDs stable when semantics allow.
- Hand over credentials through secret managers and revoke only after verifying consumers/providers.
- Separate metadata migration from data migration.
- Verify Cloud Foundry registration behavior and Kubernetes finalizer/CRD lifecycles on real versions.
- Maintain rollback or forward-recovery plans, runbooks, audits, and owner sign-off.
- Deregister, revoke credentials, and delete state only once all dependencies are resolved.

A controlled retirement plan brings the old broker down safely while customer services keep running, access remains governed, and no orphaned resources or unmanaged credentials are left behind.
