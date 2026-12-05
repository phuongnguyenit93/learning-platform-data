# Preserving service_id, plan_id, instance_id, and binding_id Across Upgrades

A service broker implementing the Open Service Broker API (OSB API) must preserve service and resource identities across their entire lifecycle. The platform stores the identifiers accepted by the broker to invoke subsequent operations such as provision, update, bind, unbind, deprovision, and last_operation. If an upgrade alters how these IDs are generated, normalized, or stored, the platform may no longer find existing instances, bindings may fail to revoke properly, or the broker may provision duplicate provider resources.

The four identifiers that must be preserved are:

- **service_id:** identifier of a service in the catalog.
- **plan_id:** identifier of a service plan belonging to a service.
- **instance_id:** identifier of a service instance used by the platform in lifecycle operations.
- **binding_id:** identifier of a specific binding between an instance and a consumer.

These IDs are part of the public contract between the platform and the broker. They must remain stable across application upgrades, database schema changes, provider adapter changes, deployment region shifts, or internal refactoring. The broker may rename classes, database tables, provider resource IDs, or configuration structures, but it must retain the ability to interpret identifiers previously sent by the platform.

This lesson explains how to manage public and internal IDs, keep the catalog compatible, evolve service plans, migrate data without losing mappings, execute rolling upgrades, handle bindings and credentials, and build tests proving a new broker version can still manage resources created by an older version.

## 1. Why Must Identifiers Remain Stable?

Suppose the platform has provisioned a PostgreSQL instance:

~~~text
service_id   = postgres-service
plan_id      = postgres-production
instance_id  = 7b2e...
binding_id   = 9a41...
~~~

The broker stores the mapping between the instance ID and the resource ID returned by the provider. An application creates a binding and receives credentials. Months later, the broker is upgraded to use a new provider adapter, a new database schema, and a new resource naming convention.

If the new version looks up instances only by provider resource ID while the platform still calls using the old instance ID, the broker will fail to find the resource. If the broker changes a plan ID because its display name changed, the old catalog and existing instances may lose their association. If a binding ID is regenerated during credential rotation, a platform unbind call may fail to revoke the old binding.

Consequences may include:

- The platform calls deprovision, but the broker returns not found.
- An existing instance is recreated instead of being recognized.
- A plan currently in use by instances disappears from the catalog.
- Binding records no longer point to the old credentials or provider attachment.
- Unbind fails to revoke access.
- In-flight operations lose their link to the instance after migration.
- Application rollback cannot read data written under the new schema.

ID stability is not just keeping the same string in a response. The broker must preserve both the relationships and semantics of IDs across every layer: catalog, request handlers, database, operation journal, provider mapping, binding store, audit logs, and API responses.

## 2. Distinguishing the Four OSB Identifiers

| Identifier | Scope | Role | When created |
|---|---|---|---|
| service_id | Broker catalog | Selects service type | When defining a service in the catalog |
| plan_id | A service in the catalog | Selects service configuration/tier | When defining a plan |
| instance_id | A service instance on the platform | Identifies a provisioned resource | When the platform requests provision |
| binding_id | A binding belonging to an instance | Identifies a consumer binding | When the platform requests bind |

service_id and plan_id typically appear in the catalog and are sent back by the platform when creating or updating an instance. instance_id and binding_id appear in the URLs and requests of lifecycle operations.

Do not use a single shared ID field for all four concepts. Each has a different lifecycle and uniqueness scope. One service has many plans; one plan has many instances; one instance can have many bindings.

~~~mermaid
flowchart TD
    S[service_id: postgres-service] --> P1[plan_id: small]
    S --> P2[plan_id: production]
    P2 --> I1[instance_id: instance-A]
    P2 --> I2[instance_id: instance-B]
    I1 --> B1[binding_id: app-binding]
    I1 --> B2[binding_id: report-binding]
~~~

Changing a plan does not mean changing the service ID. Rotating a password does not mean creating a new binding ID. Replacing a provider resource does not mean the platform should receive a new instance ID.

## 3. Treat Public IDs as Opaque Identifiers

The broker should treat IDs sent by the platform as opaque strings: use them strictly as identifiers without inferring internal structure from the string contents.

Avoid:

- Splitting an instance ID on hyphens to infer tenant or region.
- Converting the entire ID to lowercase if the contract does not specify it.
- Truncating the ID to fit a database column.
- Parsing an old prefix and regenerating the ID in a new format.
- Using a service or plan display name as its ID.
- Replacing the platform's ID with a provider resource ID in responses.

Two strings differing only in letter case may be treated as distinct IDs depending on the contract and how the platform generates IDs. The broker must preserve the exact value received and choose appropriate database collation/comparison types. Do not normalize values on your own without verified compatibility rules.

If you need an internal ID with a custom format, generate a separate internal UUID and store a mapping between the public ID and the internal ID. Never force public IDs to conform to an internal format.

## 4. Keeping service_id Stable in the Catalog

service_id is the public identifier of a service. Display names, descriptions, icons, or metadata may change, but a service ID already used by the platform must remain unchanged.

Catalog example:

~~~json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "Managed PostgreSQL",
      "description": "Managed relational database",
      "bindable": true,
      "plans": []
    }
  ]
}
~~~

If the display name changes from "Managed PostgreSQL" to "PostgreSQL Database", the broker should keep id as postgres-service if it remains contractually the same service.

Changing service_id can cause the platform to treat it as an entirely new service. Existing instances still reference the old service ID; the broker must continue handling them. If the old ID is removed from the catalog or is no longer recognized, operations such as update, bind, or deprovision may fail to execute properly.

When a service must be replaced, determine whether it is a metadata change or a new product with different semantics. If it is a new product, add a new service ID and retain the old service ID for existing instances during a support period. Never reuse an old ID for a different kind of service.

## 5. Keeping plan_id Stable Across Name and Configuration Changes

plan_id identifies a specific plan within a service. A plan may carry a display name, description, pricing, quotas, limits, and technical specifications.

Example:

~~~json
{
  "id": "postgres-production",
  "name": "Production",
  "description": "Production database with backup",
  "free": false,
  "bindable": true
}
~~~

If only the display name or description changes, you can usually keep the same plan ID. However, if semantics change substantially—such as storage size, SLA, backup policy, or connection limits—evaluate whether it is still the same plan or requires a new plan ID.

A plan ID must not be reused for a configuration so different that platforms or operators can no longer tell which terms an existing instance has. The same plan ID string across two broker versions must preserve compatible semantics or have an explicit migration.

Cases:

| Change | Handling approach |
|---|---|
| Display name change | Keep plan ID |
| Description or documentation update | Keep plan ID |
| Metadata update with no provisioning impact | Keep plan ID if contract permits |
| Increasing default quota for new instances | Assess compatibility; do not silently mutate old resources |
| Fundamental storage tier or SLA change | Consider a new plan ID |
| Retiring a plan from sale | Stop new provisioning per policy while continuing to manage old instances |
| Switching underlying provider while preserving semantics | Keep plan ID if mapping and operations are compatible |

Do not use the plan name as a database key. Names can change for localization or branding; plan ID is the stable identifier.

## 6. Retiring a Plan Without Losing Existing Instances

A plan may no longer be offered to new customers while still being used by many existing instances. Deleting the plan from the entire data model can leave the broker unable to update or deprovision those instances.

Distinguish among:

- **Selectable for new instances:** whether the platform can pick the plan for new provisions.
- **Existing instances supported:** the broker still recognizes and manages instances using the plan.
- **Update target:** whether the plan is allowed as the target of an update.
- **Deprecated:** the plan has been superseded, yet mappings must still be maintained.
- **Retired:** the plan no longer accepts new provisions; old instance lifecycles remain supported per policy.

The OSB catalog cannot always express all of these internal governance states directly. The broker may need internal configuration to retain the old plan for handling existing instances while restricting new provisioning according to platform capabilities and the implemented contract.

If removing an old plan from the catalog, check how the platform and framework handle instances still referencing that plan. One option is keeping the old entry in a compatible state during the migration window. If the platform does not support deprecation states, the broker needs an appropriate catalog publishing policy while still maintaining internal lookups by the old ID.

Never delete a plan record simply because the plan is no longer selectable for new provisions.

## 7. Preserving instance_id Throughout the Entire Lifecycle

instance_id is the identifier the platform uses for a service instance. The broker must use this exact ID to look up the instance across provision retries, updates, last_operation, and deprovision.

The service instance table should store the public ID independently of the provider resource ID:

~~~sql
CREATE TABLE service_instance (
    internal_id UUID PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    service_id VARCHAR(255) NOT NULL,
    plan_id VARCHAR(255) NOT NULL,
    tenant_ref VARCHAR(255) NOT NULL,
    provider_key VARCHAR(100) NOT NULL,
    provider_resource_id VARCHAR(512),
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_service_instance_public_id
        UNIQUE (service_instance_id)
);
~~~

This is an illustrative schema. If the broker serves multiple platforms or scoped ID namespaces, the uniqueness constraint may need to include broker/platform scope. That scope must be defined by the contract and implementation; never prepend a tenant to the public ID and return that modified ID to the platform.

internal_id is the internal key. service_instance_id is the public ID. provider_resource_id is the ID from the provider. None of these three values may overwrite another.

When switching providers, the broker can update the provider key and resource mapping after a controlled migration, while the platform continues using the old instance ID.

## 8. Preserving binding_id and Its Relationship to the Instance

A service instance can have multiple bindings. Each binding must keep its own ID and stay linked to the right instance:

~~~sql
CREATE TABLE service_binding (
    internal_id UUID PRIMARY KEY,
    binding_id VARCHAR(255) NOT NULL,
    service_instance_id VARCHAR(255) NOT NULL,
    state VARCHAR(40) NOT NULL,
    provider_binding_ref VARCHAR(512),
    secret_reference VARCHAR(512),
    credential_version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_binding_public_id
        UNIQUE (binding_id),
    CONSTRAINT fk_binding_instance
        FOREIGN KEY (service_instance_id)
        REFERENCES service_instance(service_instance_id)
);
~~~

The binding unique constraint may need platform/broker scope if IDs are not globally unique in a deployment. Ensure queries always verify both the binding ID and instance ID from the request path; do not look up a binding by a single ID string while ignoring its parent relationship.

A binding ID must not be changed when:

- A password is rotated.
- A provider endpoint changes.
- A secret is moved from a Kubernetes Secret to an external secret manager.
- A workload rolls out.
- The broker changes how credentials are encrypted.
- A provider adapter is replaced while the binding remains active.

If credentials or a provider-side binding reference must change, update the internal mapping and credential version while keeping the binding ID known to the platform.

## 9. Do Not Use a Provider Resource ID Instead of instance_id

Providers may return resource IDs such as db-7f8a, a Kubernetes UID, or an ARN. These belong to the provider system and can change during migration, recreation, or provider swaps.

Do not return a provider resource ID as instance_id to the platform. The broker needs a mapping layer:

| OSB Public ID | Internal ID | Provider reference |
|---|---|---|
| instance-123 | UUID-A | cloud-a/db-7f8a |
| instance-456 | UUID-B | cluster-2/namespace/db-456 |
| binding-789 | UUID-C | cloud-a/user/u-91 |

When migrating a database from provider A to provider B, the public instance ID stays the same. The broker updates the provider reference only after the migration succeeds and the new resource is verified.

Mappings must be persisted durably, audited, and support recovery. If the broker stores provider IDs only in memory or derives them from resource names, a restart or provider change can break the link.

## 10. Preserving Identifiers Across Schema Migrations

Broker upgrades often entail schema changes. For example, the service_instance_id column may be renamed, widened, retyped, or split into a separate mapping table.

Migrations must preserve both values and uniqueness. A safe workflow typically uses expand-and-contract:

1. **Expand:** add new columns/tables while old code still works.
2. **Backfill:** copy old data to the new structure, optionally in batches.
3. **Dual read or dual write:** during the transition period, code reads/writes compatibly with both structures as planned.
4. **Verify:** compare row counts, ID values, relationships, and constraints.
5. **Switch:** switch code to the new structure.
6. **Contract:** drop old columns/tables only after all running versions no longer depend on them.

Example adding an internal UUID column while preserving the public ID:

~~~sql
ALTER TABLE service_instance
    ADD COLUMN internal_id UUID;

UPDATE service_instance
SET internal_id = gen_random_uuid()
WHERE internal_id IS NULL;
~~~

UUID generation syntax depends on the database. For large tables, backfills should be batched while monitoring locks, replication lag, and transaction logs. Never run a long-running migration in production without assessing impact.

Never regenerate public IDs during a backfill. Existing data is the source of truth for the IDs the platform already uses.

## 11. Checking ID Lengths and Data Types

ID columns must accommodate every value previously accepted. Widening a column is generally much safer than shrinking it.

Pitfalls to avoid:

- Converting a VARCHAR to a shorter column and truncating the tail.
- Switching to a UUID type when the platform may send non-UUID IDs.
- Changing collation in a way that alters case sensitivity.
- Using a numeric type for IDs that may contain letters or symbols.
- Adding prefixes or suffixes when reading legacy data.
- Applying trimming or normalization not specified in the contract.
- Creating a new unique index without resolving existing duplicates first.

If retyping is needed, keep the public ID column as a sufficiently long string. You can add an internal UUID as a technical key instead of forcing public IDs into an internal format.

Before migrating, profile maximum lengths, existing characters, duplicates, and nulls. After migrating, compare datasets or checksums in batches to catch discrepancies.

## 12. Creating Aliases When Internal Identifiers Must Change

Sometimes a broker must change internal structures or merge data from multiple systems. If an old internal ID must map to a new internal ID, use an alias/reference table rather than changing public IDs.

Example:

~~~sql
CREATE TABLE resource_id_alias (
    alias_type VARCHAR(40) NOT NULL,
    legacy_id VARCHAR(255) NOT NULL,
    internal_id UUID NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (alias_type, legacy_id)
);
~~~

This table can map legacy provider references or internal keys. For public OSB IDs, prefer keeping the public ID column itself stable; use aliases only when a genuine migration requirement exists.

Never let one alias point to multiple resources. Never reuse a legacy ID for a new resource. If aliases must be maintained long term, enforce ownership, uniqueness, and auditing.

## 13. Catalog Versioning and Compatibility

The catalog is the contract the platform reads to learn which services and plans can be used. When the broker upgrades, the catalog may add metadata, revise descriptions, or introduce plans, while preserving entries that existing instances depend on.

Maintain a catalog snapshot or fixture per release to verify:

- Old service IDs still exist or have an explicit support policy.
- Old plan IDs can still be recognized.
- Attributes such as bindable, plan_updateable, and metadata are not changed unintentionally.
- New plans have distinct IDs.
- No ID is reused for different semantics.
- Catalog responses remain structurally valid and compliant with the API version.
- Retired services/plans do not break the ability to deprovision old instances.

A compatibility test can compare the catalog from the previous version and the new version to check the ID sets:

~~~java
assertThat(newCatalog.serviceIds())
        .containsAll(previousCatalog.requiredServiceIds());

assertThat(newCatalog.planIdsFor("postgres-service"))
        .containsAll(previousCatalog.requiredPlanIds());
~~~

This is an illustrative assertion. Some plans may be retired by policy; tests should check a list of IDs required to be maintained rather than forcing every historical ID to exist forever.

## 14. Never Silently Change Plan Semantics

Keeping the same plan ID while changing execution configuration can affect existing instances even though the ID did not change.

For example, the production plan previously provisioned 200 GiB of storage and 14-day backups. An upgrade changes defaults to 100 GiB and 7-day backups. Old instances still carry the production plan ID, yet the semantics have diverged.

Distinguish among:

- Changes applying only to new instances.
- Display metadata changes.
- Policy changes for existing instances.
- Changes requiring an OSB update operation.
- Incompatible changes requiring a new plan ID.

Do not automatically apply new plan configurations to every old instance simply because the broker restarted or reloaded the catalog. If instance migration is needed, establish a separate plan, operation state, auditing, and result tracking.

For plan updates, verify the broker's update capability and rules. If a plan does not allow updates, do not silently switch plans to match a new configuration.

## 15. Preserving In-Flight Operations Across Upgrades

A broker may be upgraded while provision or deprovision operations are still running. The operation journal must store enough data for the new version to resume processing.

An operation record should retain:

- The broker's operation ID.
- Associated service instance ID and binding ID.
- Operation type.
- Source/target plan IDs if applicable.
- Provider key and provider operation ID.
- Request fingerprint or sanitized payload snapshot.
- State, attempt count, lease, and version.
- Schema/event version needed to interpret old messages.

New workers must be able to read operations created by old versions. If old events remain on a message queue, new consumers must understand the old event schema or apply a compatible conversion step.

Never delete old operations during deployment. Never change an operation ID just because ID generation code changed. If a provider operation ID is deprecated, preserve the mapping or migration state so workers know how to finish in-progress operations.

## 16. Preserving Binding Credentials When Changing Secret Storage

A broker may move from storing credentials in a database to a secret manager, or a Kubernetes controller may migrate from direct Secrets to External Secrets Operator/CSI.

The binding ID must still stay the same. Only the secret storage location and reference change.

Example before migration:

~~~text
binding_id = binding-456
secret_reference = db-row:binding-456
credential_version = 1
~~~

After migration:

~~~text
binding_id = binding-456
secret_reference = vault://broker/bindings/binding-456
credential_version = 1
~~~

The workflow should:

1. Read old credentials under controlled permissions.
2. Write to the new secret store.
3. Verify the new secret reference is accessible.
4. Update the binding mapping inside a transaction.
5. Verify the workload can still connect.
6. Revoke or delete the old copy per retention policy.
7. Emit an audit event containing no secrets.

Never create a new binding ID merely because the secret store changed. If credentials are rotated, increment the credential version in the binding record while preserving the binding ID.

## 17. Swapping Provider Adapters Without Changing Public Identity

When moving from provider A to provider B, the broker may need to create a new resource and update its mapping. This is a resource migration, not an OSB ID change.

A general workflow:

1. Look up the instance by public instance ID.
2. Check plan, state, and migration eligibility.
3. Create the target resource using the new adapter.
4. Migrate data or configuration per policy.
5. Verify the target resource is healthy.
6. Update the provider reference and adapter key in a transaction.
7. Keep service ID, plan ID, and instance ID unchanged if service semantics remain identical.
8. Tear down the old resource after confirming the cutover.
9. Update binding credentials or endpoints under a controlled procedure.
10. Record operation history and audit logs.

Never update the mapping to the new provider before the target resource is verified. If migration fails, the broker must know which resource owns the instance and prevent both providers from being treated as active simultaneously.

If the new provider has different semantics, SLAs, or capabilities, evaluate whether a new plan ID or service ID is needed. Keep IDs only when the service contract remains compatible.

## 18. Rolling Upgrades and Concurrent Multi-Version Execution

In a rolling deployment, old and new versions run concurrently for a period. Both read/write the database and may process shared queues.

Ensure:

- The new schema remains compatible with old code during the expand phase.
- New code can read old data.
- New events do not crash old workers if sharing a queue.
- Public ID normalization does not change between the two versions.
- Unique constraints and transactions protect both versions.
- Catalog responses do not oscillate across replicas in ways that confuse the platform.
- One operation cannot be claimed simultaneously by both versions.

You can deploy in this order:

~~~text
1. Deploy schema expand
2. Deploy backward-compatible version N+1 code
3. Wait for all version N replicas to stop
4. Run backfill/verification
5. Switch readers/writers to the new schema
6. Deploy schema contract in a later release
~~~

If the new version writes a format the old version cannot read, a rolling upgrade can cause intermittent errors depending on which replica handles a request. Avoid incompatible data format changes within the same concurrent runtime window.

## 19. Controlled Data Migration Workflow

A migration plan should include clear phases:

**Before migration**

- Take a backup and verify restore works.
- Count service instances, bindings, and operations.
- Export lists of public IDs and critical relationships.
- Check for duplicate IDs, nulls, lengths, and character sets.
- Capture a catalog snapshot.
- Identify active operations.
- Identify provider mappings and secret references.
- Finalize rollback criteria.

**During migration**

- Add new schema structures using expand-and-contract.
- Backfill in resumable batches.
- Use transactions or checkpoints so re-runs do not create duplicates.
- Dual-write if needed, with metrics detecting drift.
- Do not change public IDs.
- Temporarily restrict conflicting operations if the migration requires data locks.

**After migration**

- Compare row counts and checksums.
- Verify uniqueness and foreign keys.
- Verify instance/plan/service mappings.
- Verify binding-to-instance mappings.
- Check in-flight operations.
- Test reading and deprovisioning a test resource using an old ID.
- Monitor error rates and not-found rates.
- Contract the old schema only after confirming all replicas and workers have switched over.

Do not rely solely on the migration tool reporting success. Verify data against business invariants.

## 20. Rolling Back After the New Version Has Written Data

Rolling back the application does not automatically roll back the schema or data. If the new version has already written new columns, new formats, or new event schemas, the old version may fail to read them.

Key principles:

- Keep the schema backward-compatible throughout the rollback window.
- Never drop old columns immediately when deploying new code.
- Use dual-write or compatibility views when necessary.
- Do not emit new event versions that old consumers cannot parse while old consumers are still running.
- Retain legacy mappings long enough for rollback and recovery.
- Have a forward-fix plan if new data cannot be safely downgraded.

If a migration has already modified provider resources or rotated credentials, rolling back code cannot automatically revert provider state. Compensating migrations or controlled reconciliation are required. Never run a down migration that destroys public ID mappings just to revert the schema.

## 21. Preserving IDs When Changing Normalization or Collation

Some legacy systems may have stored IDs after trimming, lowercasing, or substituting characters. During an upgrade, changing normalization rules can cause two previously distinct IDs to collide or an old ID to become unfindable.

Before making changes:

1. Document current rules across the API, application, and database.
2. Inspect the actual set of stored IDs.
3. Check for collisions if new normalization were applied.
4. Determine the exact casing/format sent by the platform.
5. Test exact queries against historical IDs.
6. Design aliases or compatibility lookups if legacy data was previously transformed.
7. Switch only with a complete plan and tests.

Never automatically lowercase IDs in new code if the old version did not. Never alter a unique index collation without analyzing collisions first.

If the system already lost information due to earlier normalization, resolve it via verified mappings; original strings cannot be reconstructed by guessing.

## 22. Maintaining Uniqueness and Avoiding ID Reuse

An ID used for a resource should not be reused for another resource after deprovision. If an old ID is reused, a retried request or delayed message may inadvertently affect the new resource.

Consider:

- Unique constraints or tombstones for deleted IDs.
- Retaining deprovisioned records for an appropriate retention window.
- Not deleting operation history immediately after deprovision.
- Keeping old binding IDs to recognize unbind retries if required by the contract.
- Never reusing service/plan IDs for different semantics.
- Checking ID collisions against active and still-valid historical records during data imports.

A tombstone can store the public ID, resource type, deletion timestamp, and minimal audit reference. There is no need to retain secrets or full historical payloads inside a tombstone.

## 23. Cross-Version Compatibility Testing

Upgrade tests must use data created by the old version. A test suite that only creates fresh data with current code will fail to catch bugs reading historical data.

Maintain sanitized database fixtures or snapshots from the previous release. Upgrade test steps:

1. Initialize the database with version N schema.
2. Seed sample services, plans, instances, bindings, and operations.
3. Upgrade the schema to version N+1.
4. Start the version N+1 broker.
5. Call catalog and verify service/plan IDs.
6. Call last_operation for an old operation.
7. Call bind/unbind or update for supported scenarios.
8. Call deprovision on a fixture instance.
9. Verify provider mappings and secret references.
10. Verify IDs are unchanged and no duplicate resources were created.

A minimum matrix:

| Data created on version N | Action on version N+1 | What to verify |
|---|---|---|
| Catalog service/plan | GET catalog | IDs and semantics are preserved |
| ACTIVE instance | Update or deprovision | Instance ID resolves accurately |
| PROVISIONING instance | Recovery worker | Old operation continues processing |
| ACTIVE binding | Unbind | Binding ID and provider reference remain valid |
| Binding credentials | Secret lookup/rotation | Binding ID stays the same; secret is accessible |
| Deleted instance | Retry deprovision | Neither creates nor deletes the wrong resource |
| Old outbox event | New consumer processes | Event schema is supported |

## 24. Catalog Snapshot and Contract Testing

Create a golden fixture for each release's catalog. When the catalog changes, tests compare IDs and key attributes.

Example:

~~~java
@Test
void catalogKeepsExistingServiceAndPlanIds() {
    var catalog = catalogService.getCatalog();

    assertThat(catalog.services())
            .extracting(ServiceDefinition::id)
            .contains("postgres-service");

    var postgres = catalog.requireService("postgres-service");

    assertThat(postgres.plans())
            .extracting(PlanDefinition::id)
            .contains("postgres-production");
}
~~~

Beyond IDs, verify:

- Whether `bindable` remains accurate.
- Whether `plan_updateable` matches intended semantics.
- Whether platform-required metadata stays compatible.
- Whether retired services/plans still handle existing instances.
- That the catalog contains no duplicate IDs.
- That new IDs do not accidentally overwrite old IDs.

Snapshot tests should not require every description or metadata field to remain immutable. Separate identity and contract-critical fields from mutable fields such as descriptions or display names.

## 25. Testing Database Mappings and Migrations

For every ID, tests should verify both uniqueness and relationships:

~~~sql
SELECT service_instance_id, COUNT(*)
FROM service_instance
GROUP BY service_instance_id
HAVING COUNT(*) > 1;

SELECT binding_id, COUNT(*)
FROM service_binding
GROUP BY binding_id
HAVING COUNT(*) > 1;

SELECT b.binding_id
FROM service_binding b
LEFT JOIN service_instance i
  ON i.service_instance_id = b.service_instance_id
WHERE i.service_instance_id IS NULL;
~~~

These queries catch duplicates and orphaned bindings. Add checks for:

- Service ID and plan ID resolve in the catalog registry.
- Provider mapping is non-null for instances requiring a provider resource.
- Operations link to the right instance.
- Bindings link to the right instance and tenant scope.
- IDs before and after migration have identical values.
- No IDs were truncated or unintentionally normalized.

Checks can run in batches for large tables. Results should be saved in a migration report so operators can reconcile them.

## 26. Rolling Upgrade and Mixed-Version Testing

In multi-replica environments, test when old and new versions run side by side.

Scenario:

1. Start broker replicas N and N+1 against the same database.
2. Send a provision request through replica N.
3. Send an update or last_operation request through replica N+1.
4. Create a binding on N+1 and unbind on N.
5. Read the catalog from both replicas.
6. Publish an event from N and process it with worker N+1.
7. Ensure the same public ID is interpreted identically.
8. Complete the rollout and verify final state.

If the two versions return catalogs with differing IDs, the platform may receive results depending on load balancer routing. Catalog identity must therefore be checked during the mixed-version phase.

Never use a local cache as the sole source of truth for ID mappings. If caching has versioning or invalidation, verify it after migration and rollout.

## 27. Example: Upgrading Providers While Keeping IDs

Suppose a production PostgreSQL instance moves from provider A to a Kubernetes operator.

Before migration:

~~~json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-production",
  "instance_id": "instance-123",
  "provider": "cloud-a",
  "provider_resource_id": "db-7f8a"
}
~~~

After successful migration:

~~~json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-production",
  "instance_id": "instance-123",
  "provider": "kubernetes-postgres",
  "provider_resource_id": "orders-db/uid-98c2"
}
~~~

Public IDs stay unchanged because the platform still manages the same logical service instance and plan semantics. Only the provider mapping changed.

If the migration changes database engine, SLA, backups, or binding capabilities incompatibly, the broker must evaluate a new plan ID or service ID. Never preserve IDs at all costs when product semantics have genuinely changed.

## 28. Post-Upgrade Observability and Alerting

After deployment, watch for signals indicating broken ID mappings:

- Sudden spikes in instance not-found rates.
- Increased binding not-found errors after rollout.
- Provision retries creating extra provider resources.
- Deprovision failing due to missing mappings.
- Unexpected changes in catalog service/plan IDs.
- Old operations getting stuck or ignored by workers.
- Growing count of orphaned bindings.
- Provider resources lacking instance mappings.
- Unusual shifts in 409 or 404 responses.
- Increases in foreign key or unique constraint errors.

Metrics should be tagged by operation type, broker version, and provider; avoid using high-cardinality public IDs or tenant IDs as labels. Logs/traces can include IDs for traceability, with proper access controls and redaction.

Compare pre- and post-rollout baselines and configure alert thresholds for not-found rates, duplicate conflicts, operation lag, and reconciliation backlogs.

## 29. Safe Upgrade Procedure

A practical workflow may include:

1. Lock down the list of service IDs and plan IDs currently used by the platform.
2. Export lists of instance IDs, binding IDs, and active operations.
3. Capture a catalog snapshot and mapping data.
4. Check schemas, column lengths, collations, and uniqueness.
5. Design an expand-and-contract migration.
6. Add new code capable of reading old data.
7. Test upgrading fixtures from the previous version.
8. Test catalog, update, bind, unbind, and deprovision using old IDs.
9. Test rolling upgrades and compatible event schemas.
10. Run the migration in staging with production-like data.
11. Take a backup and verify restore before production.
12. Deploy incrementally and monitor error rates.
13. Reconcile mappings after rollout.
14. Contract the old schema only after the rollback window closes and all workers are upgraded.
15. Retain audit logs, migration reports, and a forward-fix plan.

Avoid bundling public ID changes, provider swaps, schema changes, and full credential rotation into a single deployment without a compelling reason. Breaking changes into small steps helps isolate the root cause if part of a migration fails.

## 30. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Old instance returns 404 after deploy | New code queries by provider ID or new ID format | Preserve public ID mappings and compatibility lookups |
| Unexpected new service appears in catalog | Changed service ID when intending only a rename | Keep ID, change metadata |
| Instance no longer has a valid plan | Deleted a plan still in use | Retire plan for new provisions while keeping old instance management |
| Unbind cannot find binding | Binding ID was regenerated during secret rotation | Keep binding ID and increment credential version |
| Two instances point to the same provider resource | Backfill mapping skipped uniqueness checks | Enforce unique constraints and reconciliation |
| Intermittent 404s during rolling deploy | Old/new replicas normalize IDs differently | Use uniform ID rules and mixed-version tests |
| Workers fail on old operations | Incompatible event schema or operation mapping | Use versioned events and backward-compatible consumers |
| Rollback cannot read the database | Contract migration executed too early | Expand-and-contract and enforce a rollback window |
| Deprovision deletes the wrong resource | ID reuse or stale provider mapping | Use tombstones, generation IDs, and version checks |
| Secret lost when switching storage | Binding-to-secret-reference mapping not backfilled | Verify secret references before switching |
| Plan ID stays the same while resources change semantics | Silent plan modification | Introduce a new plan ID or run a controlled migration |

## 31. Pre-Release Compatibility Checklist

**Public identity**

- [ ] Existing service IDs remain recognized.
- [ ] Existing plan IDs retain accurate semantics or have a clear migration.
- [ ] Instance IDs are stored intact and unique within the right scope.
- [ ] Binding IDs stay unchanged across rotations and provider changes.
- [ ] Public IDs are not lowercased, trimmed, truncated, or arbitrarily parsed.
- [ ] Provider resource IDs are separated from OSB instance IDs.
- [ ] Deprovisioned IDs are not reused against policy.

**Catalog and plans**

- [ ] Catalog snapshot confirms service/plan IDs that must be preserved.
- [ ] Retired plans remain available for managing existing instances.
- [ ] New plans use distinct IDs.
- [ ] Display name changes do not change IDs.
- [ ] Plan semantic changes are evaluated and communicated properly.

**Database and migrations**

- [ ] Backup and restore tests exist.
- [ ] Migrations follow expand-and-contract.
- [ ] Backfills do not alter public IDs.
- [ ] Unique constraints and foreign keys are verified.
- [ ] Bindings, operations, and provider mappings remain properly linked.
- [ ] No IDs are truncated or collide due to collation.
- [ ] Rollback window is maintained before contracting the old schema.

**Runtime compatibility**

- [ ] Old operations are read and recovered by new workers.
- [ ] Message/event schemas are compatible during rolling upgrades.
- [ ] Mixed-version tests have passed.
- [ ] last_operation works for old operations.
- [ ] Bind/unbind/deprovision work with IDs created before the upgrade.
- [ ] Provider migrations preserve public identities when semantics do not change.
- [ ] Metrics/alerts exist for not-found errors, duplicates, and mapping drift.

Preserving service_id, plan_id, instance_id, and binding_id is essential for the platform to continue managing previously created resources after every broker upgrade. Treat public IDs as opaque contracts, separate them from internal keys and provider resource IDs, keep catalogs and plans compatible, migrate schemas using expand-and-contract, and test with real data from the prior version. When mappings, operations, bindings, and secret references are all preserved, the broker can change implementations or providers without losing the service identities managed by the platform.
