# Migrating Legacy OSB Systems While Preserving Resources and Connection Details

In the **SPRING_CLOUD_SERVICE_BROKER** module, a broker may be replaced or migrated from a legacy platform to a new deployment running on Kubernetes. Reasons can include upgrading Spring Cloud Open Service Broker, changing the management database, switching provider adapters, consolidating multiple brokers, or modernizing infrastructure. Even when software and runtime environments change, already-provisioned service instances still exist at providers and applications still need to connect using existing binding information.

Therefore, OSB migration must preserve both **lifecycle ownership** and **data connection paths**. The new broker must continue recognizing the exact service instances and bindings created by the platform; locate the corresponding provider resources; securely retain or transfer credentials; and prevent retries from creating extra new resources. Merely deploying a new broker with the same catalog does not automatically transfer platform state or adopt ownership of existing resources.

The guiding principle is **adopt existing resources instead of re-provisioning them**. The new broker ingests metadata and mappings of existing resources, verifies provider state, and then becomes the sole authority handling lifecycle operations. This lesson covers planning, inventorying, migrating metadata and credentials, cutting over to Kubernetes, testing, rolling back, and safely decommissioning the legacy system.

## 1. Defining the Exact Migration Scope

Before migrating, identify what is changing. An OSB system has multiple independent layers:

| Component | Examples | Needs migration? |
|---|---|---|
| Broker application | Legacy Spring Boot broker | Replaced by the new broker |
| OSB endpoint/registration | Broker URL called by the platform | Can change endpoint or keep behind a gateway |
| Catalog | Service ID, plan ID, schemas, capabilities | Must remain compatible or have a transition plan |
| Instance registry | Instance ID, service ID, plan ID, lifecycle state | Must be migrated or rebuilt with verification |
| Binding registry | Binding ID, consumer, principal, and credential reference | Must be migrated to manage bindings accurately |
| Provider resources | Databases, Redis, queues, buckets, cluster resources | Usually kept in place, not recreated |
| Secrets | Usernames, passwords, certificates, tokens | Must be preserved or rotated per plan |
| Operations | In-flight provision/update/deprovision | Must finish or be handed off under control |
| Quota/usage/billing | Reservations, usage, cost attribution | Must preserve continuity and auditing |
| Audit history | Actor, tenant, action, and timestamp | Migrated or archived in queryable storage |

Not all data must reside in the same new database. Some parts such as provider resources can remain at the cloud provider; secrets can live in a vault; historical audits can be archived. However, the new broker must have mappings and access permissions to those data sources.

Distinguish **control plane** migration from **data plane** migration. The control plane includes the broker API, catalog, registry, operation store, and policies. The data plane includes databases, queues, buckets, endpoints, and credentials actively used by applications. Replacing the control plane does not necessarily require moving the data plane.

## 2. Why Must Existing Instances Not Be Re-Provisioned?

Every service instance created by a platform has a stable identifier within the OSB platform scope. The broker stores the mapping from instance ID to provider resource ID. If the new broker treats an existing instance ID as a brand-new provision request, it may create a second database or queue.

Risks of re-provisioning:

- Application data sits in the old resource while the new broker creates an empty resource.
- New endpoints or hostnames cause applications to connect to the wrong database.
- New credentials do not match credentials currently used by workloads.
- Billing and quotas are double-counted.
- The platform tracks one instance ID while the broker manages two provider resources.
- Deprovision from the platform might delete the wrong resource—either the old one or the new one.
- Existing bindings are no longer recognized by the new broker, preventing safe unbinding or rotation.

Migration must use an internal **adoption/import** workflow: locate the existing resource, verify ownership, link it to the existing instance ID, and persist the new mapping. Never run the normal create-provider-resource flow for an instance that already has a backing resource.

## 3. Preserving OSB Identifiers

The platform continues using identifiers generated prior to migration. The new broker must preserve or accurately map the following identifiers:

| Identifier | Role | Migration requirement |
|---|---|---|
| Service ID | Selected offering | Keep stable or maintain a compatible mapping |
| Plan ID | Selected service tier | Preserve semantics and support for existing resources |
| Service instance ID | Instance identifier from platform | Preserve verbatim |
| Binding ID | Binding identifier from platform | Preserve verbatim |
| Operation ID/token | Asynchronous operation identifier | Transfer active operations or complete before cutover |
| Tenant/platform context | Ownership scope | Preserve verified mappings |
| Provider resource ID | Actual resource at provider | Unchanged if the resource stays in place |

If the platform sends an existing instance ID to the new broker, the broker must locate the right instance record. Never generate new IDs or ask users to recreate services just because the broker backend changed.

An internal composite key should include the platform namespace if the broker serves multiple foundations:

~~~text
platform_instance_id + service_instance_id
platform_instance_id + service_instance_id + binding_id
~~~

This prevents collisions when multiple platforms happen to generate identical instance IDs or binding IDs.

## 4. Building an Inventory Before Migrating

Migration is safe only when the broker knows exactly what exists. The inventory should be compiled from the legacy registry, platform inventory, and provider inventory, and then reconciled.

An instance record needs at minimum:

| Field | Purpose |
|---|---|
| `platform_instance_id` | Platform/foundation owning the instance |
| `instance_id` | OSB ID from the platform |
| `tenant_id` | Verified tenant |
| `service_id`, `plan_id` | Offering and plan |
| `provider_type` | Provider type |
| `provider_account`/`project` | Provider account scope |
| `provider_resource_id` | Actual resource ID |
| `external_resource_key` | Lookup name/label |
| `endpoint_reference` | Endpoint or DNS reference |
| `lifecycle_state` | Verified state |
| `created_at`, `updated_at` | Lifecycle timestamps |
| `last_operation_id` | Most recent operation if any |

Binding inventories also need binding ID, consumer identity, provider principal ID, permission profile, credential reference, revocation status, and creation timestamp. Never export plaintext passwords or private keys into inventory files.

### 4.1. Three-way reconciliation

Compare three sources:

1. **Legacy broker registry:** which instances/bindings the broker believes exist.
2. **Platform inventory:** which service instances/bindings the platform believes were created.
3. **Provider inventory:** which resources actually exist in infrastructure.

Example:

| Source | Instance | Provider resource |
|---|---|---|
| Legacy broker | `instance-7f3a` | `pg-orders-991` |
| Platform | `instance-7f3a` | Does not store provider ID |
| Provider | `pg-orders-991` | Database `orders` |

The three sources must be joined by reliable mappings. If the provider holds resources missing from the broker registry, verify ownership before importing. Do not automatically claim any resource whose name merely resembles an instance ID.

### 4.2. Categorizing before migration

Classify the inventory into groups:

- `ACTIVE` with complete mapping.
- `ACTIVE` but missing provider resource ID.
- `PROVISIONING`/`UPDATING`/`DEPROVISIONING`.
- `FAILED` while provider resource still exists.
- `DEPROVISIONED` or tombstone.
- `ACTIVE` binding with retrievable credentials.
- `ACTIVE` binding where provider cannot re-read the secret.
- Orphaned resources or unclear ownership.

Groups with in-flight operations or unclear ownership must be resolved separately. Never cut over an instance in an indeterminate state.

## 5. Choosing a Cutover Strategy

Three common strategies exist. The choice depends on scale, data synchronization capability, and acceptable downtime.

| Strategy | Approach | Advantages | Risks/costs |
|---|---|---|---|
| Big-bang | Freeze mutations, migrate entire registry, switch endpoint once | Simple procedure, avoids two brokers writing concurrently | Requires a maintenance window, large blast radius |
| Phased migration | Migrate by tenant, platform, or service group | Smaller blast radius, enables canarying | Requires per-group routing and ownership |
| Proxy cutover | Keep old URL, gateway routes requests to new broker | Minimal registration changes on platform | Gateway becomes critical, must preserve semantics and auth |

No strategy guarantees zero downtime automatically. If requests must continue arriving during migration, design a mechanism to enforce a single writer, sync mutations, and hand off active operations.

### 5.1. Choosing by controllability

- With few instances and an available maintenance window, big-bang is usually easiest to control.
- With many tenants or foundations, phased migration lets you validate each group.
- If changing broker URLs on the platform is hard, proxy cutover keeps the endpoint stable while switching backends.
- If legacy and new registry databases cannot stay consistently synchronized, prefer freezing mutations over ad-hoc dual writes.

## 6. Single-Writer Rule During Transition

Two brokers simultaneously permitted to process provision, update, bind, unbind, and deprovision on the same instance can create race conditions. For instance, the old broker receives DELETE while the new broker receives PATCH. Both could call the provider for the same resource.

Establish a crisp ownership handoff point:

1. Place the old broker into maintenance/read-only mode or block mutations for the migrating group.
2. Wait for in-flight requests to finish or capture transferable operation state.
3. Sync the final snapshot and any changes made prior to the freeze.
4. Migrate registry records and secret references.
5. Verify the new broker can read all mappings.
6. Grant mutation permissions to the new broker.
7. Shift platform traffic to the new broker.
8. Monitor and ensure only one writer owns each resource namespace.

If using a gateway, routing rules must ensure each instance is handled by only one backend at a time. Never rely on round-robin load balancing between the old and new brokers.

## 7. Migrating Metadata and Normalizing Schemas

The new broker may use a different database schema than the old broker. Define a migration mapping from the legacy schema to the new canonical model.

A canonical instance record might contain:

~~~json
{
  "platform_instance_id": "cf-prod",
  "instance_id": "instance-7f3a",
  "tenant_id": "tenant-payments",
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "provider": {
    "type": "postgresql",
    "account_id": "cloud-account-01",
    "resource_id": "pg-orders-991",
    "external_key": "broker-pg-orders-991"
  },
  "lifecycle_state": "ACTIVE",
  "migration_state": "ADOPTED"
}
~~~

This is an illustrative internal record, not an OSB response. The new schema must retain fields for lifecycle, ownership, provider mapping, and auditing. If legacy fields are no longer used, do not drop them immediately before confirming no workflow still relies on them.

### 7.1. Keep raw values or store only normalized values?

For legacy context, parameters, or metadata, it may be necessary to keep both:

- Normalized values used by the new broker for policies.
- A compatibility snapshot for auditing or recovery.
- Source schema version and migration timestamp.

Do not retain raw payloads indefinitely if they contain PII or secrets. Keep only what is needed, encrypt it, and enforce retention policies.

### 7.2. Migration scripts must be idempotent/rerunnable

Each migration record should carry a source key, target key, migration batch ID, and status. If a job reruns, it must recognize already-migrated records and avoid creating duplicates.

Example states:

~~~text
PENDING -> VALIDATED -> IMPORTED -> ADOPTED
                    \-> NEEDS_REVIEW
                    \-> FAILED
~~~

Mark a record `ADOPTED` only after the provider resource is verified and the new broker can manage the instance properly.

## 8. Preserving Provider Resources and Connection Endpoints

The goal is keeping existing data plane resources intact. For databases, Redis, or message brokers, the new broker must continue referencing the exact resource IDs and endpoints applications already use.

Connectivity can be preserved in several ways:

- Keep the provider resource's hostname and port unchanged.
- Keep DNS aliases or stable endpoints pointing to the existing resource.
- Keep proxy/gateway endpoints and switch backends only after verification.
- Keep certificate chains and trust roots currently used by workloads.
- Keep firewall rules, private network routes, and allowlists.
- Keep database names, virtual hosts, buckets, or namespaces.

Do not change hostnames or rotate certificates in the same step as cutover unless necessary. If endpoint changes are unavoidable, provide an overlap period so workloads update configuration and verify connectivity before retiring the old endpoint.

Example of what an existing binding returns:

~~~json
{
  "hostname": "orders-db.internal.example",
  "port": 5432,
  "database": "orders",
  "sslmode": "verify-full"
}
~~~

The new broker should preserve identical connection values if the provider resource has not changed. If the hostname is a broker-managed DNS alias, transfer DNS management authority without dropping records or unexpectedly changing TLS identity.

## 9. Preserving Credentials and Binding Information

Bindings typically carry the highest migration risk because credentials have already been distributed to applications and may be in continuous active use.

Inventory:

- Binding ID and instance ID.
- Consumer/app/workload reference.
- Provider principal or key ID.
- Username, password, token, or certificate reference.
- Permission profile and ACLs.
- Endpoint, database, virtual host, or schema.
- Credential rotation status and expiration.
- Where secrets are currently stored: vault, encrypted database, platform secrets, or external secret store.

### 9.1. Prefer transferring secret references

If the old and new brokers share the same secret manager, transfer access permissions to the same secret path/reference. No secret value needs to be exported from the vault. Update policies so the new broker reads the right secrets, and revoke the old broker's access after cutover.

If using two different vaults, replicate secrets over an encrypted channel using a least-privilege identity. Each secret needs checksum/version metadata or verification via a connection test that never logs secrets.

### 9.2. When secret values must be transferred

If the provider does not allow re-reading passwords and secrets reside only in the old store, transfer values via a controlled secret migration procedure:

1. Use a dedicated service identity authorized to read only the target secret set.
2. Transmit over encrypted channels and never write to logs or unprotected temporary files.
3. Encrypt using the target secret store's keys.
4. Verify the new broker can retrieve and decrypt them.
5. Verify metadata/versions and link to the right bindings.
6. Revoke unneeded copies or access permissions per policy.
7. Audit the transfer without recording secret values.

Never put passwords into migration reports, shell history, console output, or plain CSV files.

### 9.3. Do not mass-rotate unnecessarily

When replacing only the broker control plane, preserving existing credentials usually lowers downtime risk. Rotation can be a separate project once cutover stabilizes.

If security requires rotation, do it per binding or per consumer group, with overlap if supported by the provider, testing new connections before revoking old credentials. Never rotate shared credentials without an inventory of all active consumers.

## 10. Keeping the Catalog and OSB Semantics Compatible

The platform has persisted service IDs and plan IDs from the legacy catalog. The new broker must publish a catalog compatible with existing instances.

Items to verify:

- Service IDs and plan IDs are still recognized.
- Descriptions, schemas, and parameters do not unexpectedly alter semantics.
- `bindable`, `plan_updateable`, and retrieval capabilities accurately reflect implementation.
- Legacy plans remain supported for existing instances, even if new provisions on those plans are disabled.
- The new broker understands persisted legacy contexts and parameters.
- Updates and deprovisions of existing instances still follow the contract.
- Existing bindings can still be unbound or retrieved per advertised capabilities.

Do not remove a plan from the catalog simply because you want to stop new provisions if the platform or broker needs that plan ID to update/deprovision existing instances. Use a policy rejecting new provisions while continuing lifecycle support for existing resources.

Catalog metadata does not hold instance state or secrets. Migrating the catalog does not replace migrating the instance/binding registries.

## 11. Handling In-Flight Operations

Before cutover, list all active `PROVISIONING`, `UPDATING`, `DEPROVISIONING`, `BINDING`, or `UNBINDING` operations.

Two options exist:

- **Drain before cutover:** wait for operations to finish or reach terminal states, then take the migration snapshot.
- **Hand off operations:** only if the new broker understands the state machine, operation tokens, request payloads, provider request IDs, retry counts, and outbox/queue semantics.

Draining is generally lower risk. If handoff is required, operation records must preserve the exact identifiers the platform uses to poll, or maintain a compatible mapping. Never create a new operation that invalidates old tokens still referenced by the platform.

An operation record should carry:

| Field | Purpose |
|---|---|
| `operation_id`/token | Preserves linkage to `last_operation` requests |
| `instance_id` and platform scope | Owning resource |
| `operation_type` | Provision, update, deprovision, or binding action |
| `request fingerprint` | Detects retries |
| `state` | Confirmed state |
| `provider_request_id` | Queries progress at the provider |
| `next_retry_at`, `attempt_count` | Resumes retries on schedule |
| `outbox`/`event state` | Prevents lost or duplicate jobs |
| `created_at`, `updated_at` | Preserves timeline and timeout policies |

New workers must check provider state before resuming side effects. Never re-run an entire job simply because queues were recreated in the new system.

## 12. Cutting Over to Kubernetes

When the new broker runs on Kubernetes, migrate both the application and control-plane dependencies:

- Deployment/StatefulSet or suitable workload.
- Service and Ingress/Gateway.
- TLS certificates and trust configuration.
- Registry database and schema migrations.
- Secret manager integration.
- Queue/event broker if using async operations.
- Provider credentials and Kubernetes/cloud RBAC.
- NetworkPolicies, egress rules, and DNS.
- Monitoring, logging, tracing, and alerting.

Never embed provider credentials in images or plaintext manifests. Use protected Kubernetes Secrets or an external secret manager, namespace-scoped RBAC, and workload identity when supported by the provider.

### 12.1. Organizing namespaces and service accounts

The new broker should have a dedicated service account with least privilege. If the broker manages resources across multiple namespaces, consider per-namespace permissions or a tightly scoped controller.

Illustrative RBAC example for a managed namespace:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: service-broker
  namespace: broker-system
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: broker-resource-manager
  namespace: tenant-payments
rules:
  - apiGroups: [""]
    resources: ["services", "persistentvolumeclaims", "secrets"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: broker-resource-manager
  namespace: tenant-payments
subjects:
  - kind: ServiceAccount
    name: service-broker
    namespace: broker-system
roleRef:
  kind: Role
  name: broker-resource-manager
  apiGroup: rbac.authorization.k8s.io
~~~

This is only an illustrative RBAC example. Do not apply it verbatim to every broker. Restrict resource types, verbs, namespaces, and secret access to actual requirements. If the broker does not need to read Secrets directly, do not grant that permission.

### 12.2. Verifying readiness before shifting traffic

The new broker should accept mutations only when:

- Database schemas are migrated and repositories are readable.
- Secret references resolve cleanly.
- Provider adapters can connect.
- Catalog and API version policies have been verified.
- Workers/queues can resume operations or are properly drained.
- Authentication and authorization are configured.
- Readiness probes reflect actual serviceability, not merely process liveness.

Liveness probes must not call providers or perform side effects. Readiness can verify minimal dependencies and the broker's migration state.

## 13. Phased Migration Workflow

A practical workflow can proceed in phases:

### Phase A — Discovery and freeze plan

1. Inventory brokers, platform registrations, tenants, instances, bindings, and operations.
2. Reconcile the broker registry with platform and provider inventories.
3. Verify catalog compatibility.
4. Identify secret sources and retrieval capability.
5. Choose big-bang, phased, or proxy cutover.
6. Set go/no-go criteria, freeze windows, and owners for every step.

### Phase B — Preparing the new broker

1. Deploy the new broker on Kubernetes in non-mutating mode.
2. Configure the database, vault, queues, and provider adapters.
3. Migrate schemas and catalog models.
4. Run trial imports on a snapshot.
5. Verify instance/binding/provider mappings.
6. Verify credentials via controlled connection tests.
7. Run contract tests and security tests.

### Phase C — Final sync and ownership transfer

1. Enable maintenance/read-only mode on the old broker for the target scope.
2. Drain or record in-flight operations.
3. Sync final deltas.
4. Verify no old writers or workers are modifying resources.
5. Mark adopted batches/records.
6. Grant vault and provider access to the new broker.
7. Switch routing or broker registrations.

### Phase D — Canary and expansion

1. Select a low-risk tenant or instance group.
2. Test catalog, retrieve, bind, unbind, and lifecycle operations on the new broker.
3. Monitor error rates, provider calls, latency, and connection success.
4. Expand batch by batch.
5. Keep the old broker in non-mutating mode with audit lookup intact during the rollback window.

### Phase E — Completion and decommissioning the legacy system

1. Verify the entire inventory is adopted.
2. Reconcile quotas, billing, and provider resource mappings.
3. Confirm no requests or workers still hit the old broker.
4. Revoke the old broker's provider credentials.
5. Archive audits and migration manifests.
6. Remove old registrations/deployments per confirmed procedures.
7. Delete legacy data only after retention periods and operational sign-off.

## 14. Rolling Back Without Losing Resource Management

Rollback must be designed before cutover. Merely switching traffic back to the old broker can be unsafe if the new broker already created bindings, updated plans, or altered provider resources.

Principles:

- Before the new broker accepts mutations, rollback is straightforward: revert to the old broker because state has not diverged.
- After the new broker accepts mutations, changes must be reverse-synced or backed by a shared canonical registry.
- Never let the old broker resume on a stale snapshot and run DELETE/UPDATE on modified resources.
- Retain operation history and provider request IDs for investigation.
- If secrets were rotated, the old broker must not keep returning stale secrets.
- If DNS or certificates changed, rollback must preserve compatible endpoints or provide a reverse transition procedure.
- When safe reverse sync is impossible, keeping traffic on the new broker and fixing forward is usually lower risk.

A state marker can track ownership:

~~~text
OLD_BROKER_ACTIVE
MIGRATION_FROZEN
NEW_BROKER_ADOPTED
NEW_BROKER_ACTIVE
ROLLBACK_PENDING
ROLLBACK_COMPLETED
~~~

Each instance should have an owner epoch or version so the old broker cannot write after ownership transfers. A monotonically increasing fencing token lets the database/provider coordinator reject mutations from brokers holding stale epochs.

## 15. Idempotency and Safe Adoption

Migration scripts may rerun after failures. The new broker may also receive retried requests from the platform right after cutover. Thus adoption must be idempotent.

An adoption key can include:

~~~text
platform_instance_id + instance_id + provider_resource_id
~~~

Procedure:

1. Look up the instance by composite platform/resource key.
2. If already `ADOPTED` with an identical mapping, return the existing result.
3. If the instance does not exist yet, create an import reservation.
4. Verify provider resource ID, tenant owner, and external key.
5. Persist the mapping inside a transaction.
6. Mark `ADOPTED` after checking provider state.
7. If a mapping exists with a different provider resource, transition to `NEEDS_REVIEW` instead of overwriting.

Never treat a similar name as sufficient proof to adopt. Cross-check multiple attributes: account/project, resource ID, tags, region, service type, tenant mapping, and persisted metadata.

## 16. Pre- and Post-Cutover Testing

Tests must prove applications stay connected and the new broker manages existing resources properly.

| Category | Test | Expected result |
|---|---|---|
| Catalog | GET catalog from new broker | Compatible service/plan IDs and capabilities |
| Instance adoption | Look up legacy instance ID | Resolves exact legacy provider resource |
| Binding adoption | Look up legacy binding ID | Resolves exact principal and secret reference |
| Connection | Application uses existing credentials | Connects cleanly to the same endpoint |
| Provision retry | Retry an adopted instance | Does not create a second provider resource |
| Bind retry | Retry an existing binding | Does not create duplicate principals/credentials |
| Unbind | Delete an existing binding | Revokes exact principal per policy |
| Deprovision | Delete an existing instance | Deletes only the matching provider resource |
| Async operation | Poll active token | Returns accurate state or operation was drained |
| Tenant isolation | Another tenant accesses legacy ID | Rejected |
| Secret security | Logs/traces during migration | Contain no plaintext secrets |
| Provider inventory | Before/after comparison | Resource counts and IDs are not duplicated |
| Rollback | Transfer ownership before mutations | Old broker serves from a consistent snapshot |
| Reconciliation | Compare broker/platform/provider | Zero unclassified mismatches |

One critical test takes a live running workload, leaves its connection configuration untouched, cuts over the broker control plane, and confirms the workload still reads/writes data. This verifies the data plane and credentials remained intact—not merely that the broker API returns HTTP 200.

## 17. Post-Migration Observability

After cutover, monitor these metrics:

- OSB request success rates by endpoint.
- Provision/update/deprovision errors.
- Count of adopted instances and bindings.
- Count of orphaned resources or mapping mismatches.
- Application connection success rates.
- Count of new resources created by the provider adapter.
- Count of requests still handled by the old broker.
- Stuck operations or anomalous retries.
- Secret retrieval failures.
- Quota, usage, and billing reconciliation discrepancies.

In particular, any new provider resource creations during migration must be accounted for. If the operation should only be adopting existing resources while database or principal counts spike, halt the rollout and investigate duplicate provisioning.

Propagate correlation IDs from platform requests through the broker application, workers, provider adapters, and audit events. Never place secrets or raw credentials in trace attributes.

## 18. Common Migration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Deploying a new broker and letting the platform re-provision | Creates duplicate resources and loses old data links | Import/adopt existing resources |
| Changing instance IDs or binding IDs | Platform cannot locate existing resources | Preserve OSB identifiers |
| Migrating only the instance table, skipping binding/secret mappings | Applications lose connectivity or cannot unbind | Migrate bindings and credentials with the registry |
| Transferring secrets via plaintext files | Credential exposure | Vault-to-vault transfer and encryption |
| Letting two brokers accept mutations concurrently | Race conditions, accidental deletes/updates | Single-writer and fencing |
| Ignoring in-flight operations | Lost polling state or repeated provider side effects | Drain or hand off operations |
| Changing hostnames/certificates simultaneously | Workload disconnects | Keep endpoints or migrate separately with overlap |
| Removing legacy plans from catalog | Existing instances cannot be updated/deprovisioned | Preserve lifecycle compatibility |
| Rolling back to a stale registry | Old broker mutates wrong resources | Reverse sync or keep new broker as owner |
| Decommissioning the old broker too early | Loss of audits and recovery paths | Retention, archiving, and sign-off |
| Adopting by similar resource name | Claims another tenant's resource by mistake | Verify provider ID, account, tags, and ownership |

## 19. Legacy OSB to Kubernetes Migration Checklist

Before cutover, confirm:

- [ ] Complete inventory of instances, bindings, operations, and provider resources exists.
- [ ] Every instance has a verified platform scope, tenant owner, and provider mapping.
- [ ] Service IDs and plan IDs remain compatible with the platform.
- [ ] New broker understands legacy metadata schemas and parameters.
- [ ] Instance IDs and binding IDs are preserved.
- [ ] Credentials are transferred via a secure secret manager or covered by a rotation plan.
- [ ] Endpoints, DNS, ports, TLS, and firewall rules remain functional.
- [ ] In-flight operations are drained or have a handoff plan.
- [ ] Only one broker is permitted to mutate each resource namespace.
- [ ] Migration scripts are rerunnable and have a state manifest.
- [ ] Provider resources are adopted, never re-provisioned.
- [ ] Kubernetes service accounts and RBAC follow least privilege.
- [ ] New broker has readiness checks and dependency configuration.
- [ ] Canary plan, go/no-go criteria, and rollback plan exist.
- [ ] Connection tests from active workloads pass after cutover.
- [ ] Reconciliation covers broker registry, platform inventory, and provider inventory.
- [ ] Old broker is retired only after confirming zero requests/workers and archived data.

Migrating a legacy OSB system to a new broker on Kubernetes is a control-plane ownership handoff while preserving the data plane. Keeping instance IDs, binding IDs, provider resources, endpoints, and credentials intact enables applications to keep running; inventorying, adoption, single-writer enforcement, idempotency, and reconciliation allow the new broker to take over resources in a controlled way. When cutover and rollback are designed in phases, Spring Cloud Service Broker can change its runtime infrastructure without forcing customers to recreate services or alter live connections.
