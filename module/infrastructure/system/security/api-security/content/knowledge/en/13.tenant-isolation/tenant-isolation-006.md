# Tenant Migration Without Data Leakage

Tenant migration is the process of moving a tenant's data and workloads from one storage location or environment to another. For example, a system may move a tenant from a shared database to a dedicated shard, change storage regions, isolate a large tenant from an existing cluster, or consolidate infrastructure after refactoring.

Throughout this process, data boundaries between tenants must remain intact. Users of tenant A must never read tenant B's data because records were copied to the wrong place, routes point to the wrong database, caches serve stale data, jobs run with overly broad privileges, or the application temporarily reads from both source and target. A migration is technically successful when data has moved; a secure migration must also prove that access controls and isolation remain accurate before, during, and after cutover.

This lesson falls within API Security: request routing, tenant resolution, object-level authorization, data protection, testing, and monitoring must all stay consistent while infrastructure changes. `tenantId` is a server-determined security context, not a value a client can pick to reach a data store.

## 1. Defining the Scope of Tenant Migration

Before designing, identify exactly what will be moved. A tenant typically holds data across multiple places:

- Business records in databases: customers, orders, invoices, transactions, and configurations.
- Files in object storage: images, documents, exports, and backups.
- Search indexes, caches, materialized views, and analytics data.
- Messages, events, scheduled tasks, and pending background jobs.
- Secrets, encryption keys, integration credentials, and webhook configurations.
- Control metadata such as tenant-to-shard mappings, migration states, and routing versions.

Moving the database while forgetting search indexes or object storage can still leak data. For example, an API reads invoices from the new database but fetches PDFs from the old bucket using a client-supplied object key. Therefore, inventory data per tenant and per data type, and identify the owner of each system.

Common migration types:

| Migration Type | Example | Risks to Control |
|---|---|---|
| Shared database to another shared database | Moving a tenant between two PostgreSQL clusters | Copying the wrong tenant, missing records, stale routing updates |
| Shared database to dedicated database | Extracting a large tenant into its own database | Overly broad migration privileges, app reading wrong source/target during transition |
| Shard to shard | Load balancing or repartitioning | Out-of-sync old/new shard mappings, requests hitting wrong shard |
| Region to region | Moving a tenant to another geographic region | Replication, residency, encryption keys, and backups |
| Changing tenant ownership or merging tenants | Moving a workspace to another organization | Ownership changes, sharing relationships, and user data |

Do not assume every migration type shares the same rules. When changing the tenant owner or legal entity as well, explicitly define consent, ownership, retention, and new access permissions. Moving storage location does not automatically imply transferring data ownership.

## 2. Security Principles Throughout Migration

Uphold the following principles in every phase:

1. **Trusted tenant context:** the application determines the tenant from an authenticated principal, domain mapping, or protected control plane. Never use `tenantId` in the request as an authorization source.
2. **Least privilege:** migration workers may read only the designated source tenant and write only to the corresponding target tenant; credentials are time-bound and revoked upon completion.
3. **Isolation by construction:** queries, copies, queues, caches, and object storage all carry explicit tenant scope.
4. **Atomic routing decisions:** switching traffic to the target must use explicit versions or states, preventing two app nodes from routing the same tenant via conflicting mappings.
5. **No unverified cutover:** switch traffic only after data, relationships, indexes, and access controls have been reconciled.
6. **Auditable operations:** every start, copy, cutover, rollback, or source deletion records actor, tenant, timestamp, and outcome.
7. **Safe failure:** when tenant or mapping cannot be resolved, reject or safely pause requests; never fall back to a default database that may contain other tenants.

## 3. Secure Migration Flow Model

The process can be divided into phases: preparation, initial data copy, change synchronization, verification, cutover, monitoring, and cleanup. Migration state must be managed in a trusted control plane.

```mermaid
flowchart TD
    A[Approve migration for tenant T] --> B[Inventory data and dependencies]
    B --> C[Provision target and least-privilege access]
    C --> D[Snapshot tenant T data at source]
    D --> E[Tenant-scoped copy to target]
    E --> F[CDC / sync new changes]
    F --> G[Reconcile data, relations, indexes, and files]
    G --> H{Checks and isolation tests PASS?}
    H -->|No| I[Keep source as serving origin]
    I --> J[Investigate and fix discrepancies]
    J --> F
    H -->|Yes| K[Brief freeze or confirm write position]
    K --> L[Switch routing version to target]
    L --> M[Smoke test and monitor tenant T]
    M --> N{Stable?}
    N -->|No| O[Rollback per verified plan]
    N -->|Yes| P[Read-only source, retention, then secure deletion]
```

This diagram is a reference model. Small systems can use a maintenance window and pause writes during copying. Large systems needing minimal downtime usually benefit from snapshots paired with Change Data Capture (CDC). Either way, there must never be a window where the application does not know which data source is authoritative or reads concurrently from both without consistency rules.

## 4. Resolving Tenants from the Control Plane, Not the Client

Applications often need a control table or service mapping tenants to databases, shards, or regions. Example:

| tenant_id | storage_location | routing_version | migration_state |
|---|---|---:|---|
| `tenant-A` | `shard-01` | 12 | `ACTIVE` |
| `tenant-B` | `db-tenant-B` | 4 | `ACTIVE` |
| `tenant-C` | `shard-03` | 7 | `MIGRATING` |

This mapping is sensitive data because it dictates where the application reads and writes. Only the control plane or authorized components may modify it. Never expose endpoints allowing clients to submit `storage_location` or `shard_id`.

Request handling flow should be:

1. Authenticate token and construct principal.
2. Determine tenant context from a verified claim or server-side membership lookup.
3. Verify the caller is authorized to act in that tenant.
4. Read the routing mapping from the control plane/cache with appropriate version and TTL.
5. Select the right data source and enforce object/function authorization within the tenant scope.

Pseudocode example:

```java
TenantId tenantId = tenantContext.requireCurrentTenant();
TenantRoute route = tenantRouting.resolve(tenantId);

if (!route.isAvailableForApplicationTraffic()) {
    throw new TenantTemporarilyUnavailableException();
}

TenantDataSource dataSource = dataSourceRegistry.require(route.location());
return invoiceRepository.forTenant(dataSource)
        .findVisibleTo(tenantId, principal.subject(), invoiceId);
```

This is pseudocode, not a specific Spring API. The key takeaway is that tenant context and routing are server-determined; repositories still scope queries by tenant and object permissions. Knowing the target database does not mean the caller can read all data inside that database.

## 5. Data Isolation in Schemas and Queries

With a shared database/shared schema, every tenant-scoped table should include `tenant_id` and queries must filter by tenant. Use composite keys or unique constraints containing the tenant to prevent cross-tenant links.

Example:

```sql
CREATE TABLE invoice (
    tenant_id UUID NOT NULL,
    invoice_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id)
);

CREATE TABLE invoice_line (
    tenant_id UUID NOT NULL,
    invoice_id UUID NOT NULL,
    line_id UUID NOT NULL,
    description VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id, line_id),
    FOREIGN KEY (tenant_id, invoice_id)
        REFERENCES invoice (tenant_id, invoice_id)
);
```

The composite foreign key ensures an invoice line cannot reference another tenant's invoice through this relation. Related tables must also be reviewed: attachments, payments, audits, outbox, addresses, and join tables.

Every tenant-scoped query must include tenant context:

```sql
SELECT invoice_id, status, amount
FROM invoice
WHERE tenant_id = :trusted_tenant_id
  AND invoice_id = :invoice_id;
```

`trusted_tenant_id` must come from the security context/control plane, not from a JSON body. Avoid creating repository methods taking only `invoice_id` if they can retrieve out-of-scope records. Build tenant-aware repositories or require passing tenant context to reduce the chance of missing predicates.

With database-per-tenant, separate databases add an infrastructure boundary but do not eliminate authorization. A connection pool or credential may still reach multiple databases; misrouting or using the wrong connection can still cause leaks. Database privileges and connection mappings must be scoped accordingly.

## 6. Row-Level Security and Its Limitations

PostgreSQL Row-Level Security (RLS) can add a protective layer in the database. Example policy based on session tenant context:

```sql
ALTER TABLE invoice ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_policy ON invoice
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
```

The application must safely set tenant context per transaction/connection, e.g., using `SET LOCAL app.tenant_id = ...` inside a transaction. Never leave long-lived session state on pooled connections without guaranteed resets; tenant A can accidentally leave context behind for tenant B's request. Explicitly test behavior when the setting is missing or empty: the policy must deny access, not expose the entire table.

RLS limitations to understand:

- Database owners, roles with `BYPASSRLS`, or superusers can bypass policies depending on PostgreSQL configuration/privileges. The runtime application should never connect using a role with bypass privileges.
- Migration roles may require broader privileges than runtime roles; isolate them and scope them per tenant/job.
- RLS does not replace function permission checks, business-level object authorization, or input validation.
- Test through the real connection pool and real transactions, not just single SQL statements in a console.

RLS is defense in depth. If your architecture uses database-per-tenant or schema-per-tenant, still verify that routing and connection credentials cannot point to another tenant.

## 7. Granting Tenant-Scoped Privileges to Migration Workers

A migration worker is a privileged workload. It can read large amounts of data and write to new locations, so its credentials must be purpose-built.

Do not use a DBA account or a production application credential capable of reading/writing all tenants for a simple copy script. Instead:

- Grant read access only on the approved source tenant and write access on the corresponding target.
- Use workload identities or short-lived credentials; never store passwords in scripts, config files, or logs.
- Separate roles for source reading, target writing, and control-plane routing updates where possible.
- Restrict DDL/administrative privileges; grant only when schema migration genuinely requires them.
- Bind the job to an approved `migration_id`, `tenant_id`, source, target, and schema version.
- Audit every credential issuance, start, retry, pause, cutover, and revocation.
- Revoke temporary credentials immediately once the migration completes or is canceled.

Workers must verify that the job's tenant matches the tenant of every batch read and written. Never allow a command-line flag or untrusted message to alter `tenant_id` mid-flight.

Example job contract:

```json
{
  "migrationId": "mig-2026-041",
  "tenantId": "tenant-C",
  "source": "shard-03",
  "target": "db-tenant-C",
  "routingVersionExpected": 7,
  "schemaVersion": 24
}
```

The job must look up the approved migration record in the control plane. Never trust a JSON message by itself as authorization to migrate a tenant.

## 8. Copying Data with Explicit Tenant Scope

When copying from a shared database, every source query must filter by tenant:

```sql
SELECT tenant_id, invoice_id, customer_id, status, amount
FROM invoice
WHERE tenant_id = :approved_tenant_id
ORDER BY invoice_id;
```

When writing to a shared target database, preserve the tenant key or use an approved mapping:

```sql
INSERT INTO target_invoice (
    tenant_id, invoice_id, customer_id, status, amount
)
VALUES (
    :approved_tenant_id, :invoice_id, :customer_id, :status, :amount
);
```

If the target is a dedicated database that does not store `tenant_id`, still store tenant metadata in the control plane and bind that database strictly to the right tenant. Never rely on a client-supplied database name.

Copy controls:

- Read in bounded batches with explicit tenant predicates.
- Avoid `SELECT *` if schemas contain sensitive fields or columns excluded from migration scope.
- Preserve parent-child relationships using verified mappings; never join records solely by ID if IDs are not globally unique.
- Use parameterized queries; avoid concatenating tenant IDs into dynamic SQL.
- Encrypt source-target connections and protect snapshots/temporary files.
- Never log raw rows, payloads, or secrets.
- Attach migration IDs and checkpoints so retries do not duplicate or mix batches.

If data transformations are required, version and test transformations separately. A mapping bug in `tenant_id`, `customer_id`, or foreign keys can create cross-tenant links even when row counts match.

## 9. Synchronizing Changes While the System Remains Live

Snapshot copying can take a long time. Meanwhile, the application continues receiving writes. Without change synchronization, the target will miss updates occurring after the snapshot.

Two common strategies:

| Strategy | Approach | Security and Consistency Conditions |
|---|---|---|
| Maintenance window | Pause tenant writes, copy data, verify, then switch routing | Must reject or queue writes during freeze; clear communication and auditing |
| Snapshot + CDC | Copy snapshot then replay changes from transaction log/outbox to target | CDC must filter by right tenant, preserve required ordering, prevent replay, and track replication lag |

Avoid ad-hoc dual-writes where the application writes independently to both source and target without a consistency protocol. A request might succeed at source and fail at target, or vice versa. If dual-write is necessary during transition, require outbox/idempotency, a designated authoritative origin, and error/replay handling rules.

With CDC, consumers must verify the tenant of each event. A shared topic may carry events from multiple tenants; partitioning by tenant maintains ordering but does not grant permissions. Consumer filters and target writes must still verify tenant identity.

Monitor checkpoints, lag, retry/dead-letter counts, and apply status. Never cut over while unapplied changes remain or before proving the target has caught up with the source.

## 10. Managing Migration State and Routing Versions

Model migrations as a state machine with valid transitions. Example:

| State | Meaning | Application Traffic Behavior |
|---|---|---|
| `ACTIVE_SOURCE` | Tenant active on source | Route only to source |
| `COPYING` | Copying snapshot | Source remains authoritative serving origin |
| `CATCHING_UP` | Applying CDC | Source remains serving origin; target not read by normal requests |
| `READY_TO_CUTOVER` | Reconciliation passed, awaiting cutover | Keep source; permit only approved cutover operations |
| `CUTOVER` | New routing version points to target | New requests use target per new mapping version |
| `STABILIZING` | Post-cutover monitoring | Target is serving origin; source write privileges restricted |
| `COMPLETED` | Migration finished | Only target remains in active routing |
| `ROLLBACK` | Recovering per plan | Switch back to authoritative origin via verified procedure |

Each state transition requires preconditions and authorized actors. For example, `COPYING` cannot jump straight to `COMPLETED`; it must pass reconciliation and cutover. Use compare-and-swap or transactions to update state and routing version, preventing two operators/jobs from cutting over concurrently.

Applications may cache mappings. Each mapping should carry a version; requests or connection pools must detect stale versions and refresh/invalidate when the control plane changes routes. If one node still uses the old mapping after cutover, it may write to source while another writes to target. When a version cannot be verified, temporarily reject or safely retry rather than picking a database arbitrarily.

## 11. Cutting Over Without Creating a Cross-Access Window

Before cutover, clearly establish which source is authoritative. A common procedure:

1. Confirm target has received the full snapshot and CDC through the final checkpoint.
2. Pause or fence new writes to the migrating tenant's source.
3. Wait for in-flight transactions to finish and confirm replication lag is zero or within approved bounds.
4. Run final reconciliation, including relationships, constraints, and record counts.
5. Update routing mapping and version atomically.
6. Refresh/invalidate routing caches and connection pools by version.
7. Run smoke tests using a principal belonging to that tenant and negative tests using another tenant's principal.
8. Monitor errors and audits; keep source read-only or fenced during the stabilization window.

Never let normal requests try source and then fall back to target if an object is not found in the first location. Such fallback logic can turn a routing bug into a probing vector or leak another tenant's data. If fallback reads are ever needed during transition, rules must be strictly scoped to the tenant, explicitly justified, and never expand caller permissions.

## 12. Controlling Object Storage, Search, Cache, and Analytics

Tenant migration is not limited to moving database tables. Handle every dependency under the same tenant mapping:

### Object Storage and Files

- Copy only the approved tenant's prefix/bucket.
- Verify object metadata, checksums, and file-to-record links.
- Use a role permitted only to read the source prefix and write the target prefix.
- Never allow clients to specify arbitrary buckets or object keys to fetch files.
- Reissue pre-signed URLs for the new location; restrict lifetimes and permissions.
- Revoke or invalidate old URLs per policy at cutover.

### Search Indexes

- Indexed documents must include a tenant identifier or be placed in tenant-separated indexes.
- Rebuild/reindex within tenant scope; do not run a cluster-wide export query and filter afterward.
- Switch alias/index routing only after verifying counts and tenant filters.
- Confirm query APIs always enforce tenant filters server-side.

### Cache

- Clear or namespace caches by tenant and routing version.
- Never key solely on object ID if responses depend on principal/tenant.
- Invalidate stale caches at cutover and whenever permissions/owners change.
- Test that two tenants calling the same route never receive each other's responses.

### Analytics and Reporting

- Verify partitions, row-level filters, and dashboard access permissions.
- Ensure exports or materialized views do not retain copies beyond retention limits.
- Verify aggregates, totals, and reports never sum data across tenants by mistake.

## 13. Message Queues and Background Jobs During Migration

Queues may hold jobs created before migration that execute after cutover. An old job might embed the source database location or object reference. If workers ignore routing versions, they may write to a fenced origin or read out-of-tenant data.

Message designs should carry tenant ID, object reference, job ID, and schema version; never self-asserted credentials or permissions. Workers must:

- Authenticate service identity.
- Verify the message came from a trusted producer and preserve integrity.
- Verify the tenant/object falls within the granted job scope.
- Resolve the current location from the control plane instead of trusting source addresses in old messages.
- Use idempotency to handle retries and duplicate events.
- Pause or safely retry if the tenant is in a cutover/fenced state.
- Never use a service account able to read all tenants when a job requires only one tenant.

For long-running jobs like exports, decide whether permissions are evaluated at job creation time or execution time. Document this policy; if permissions are revoked between those two points, behavior must align with product and security requirements.

## 14. Reconciling and Proving Data Was Not Mixed

Comparing total row counts is insufficient. Two tenants could be mixed while total row counts stay identical. Reconcile per tenant and per dataset.

Checks to include:

- Row counts per table and `tenant_id`.
- Checksums/hashes over normalized key sets and contents per batch/partition.
- Foreign keys, unique constraints, and parent-child relationships.
- Monetary totals, transaction counts, statuses, and business invariants.
- File counts, metadata, checksums, and record links.
- Search document counts, tenant filters, and index aliases.
- Outbox/CDC checkpoints, event sequences, and unprocessed event counts.
- Checks confirming zero records from other tenants exist in a dedicated tenant target, and zero records for this tenant are missing in target.

Simple reconciliation query example:

```sql
SELECT tenant_id, COUNT(*) AS invoice_count,
       SUM(amount) AS invoice_amount
FROM invoice
WHERE tenant_id = :approved_tenant_id
GROUP BY tenant_id;
```

Compare identical queries across source and target. For large datasets, split by key ranges or partitions and record checkpoints and per-batch checksums. Normalize timezones, decimal precision, nulls, and serialization order before comparing hashes.

Store reconciliation results alongside migration ID, source/target, schema version, timestamp, metrics, and verifier. Never cut over if unexplained discrepancies exist.

## 15. Rolling Back Without Creating Two Writable Sources

Rollback must be designed before cutover. The critical question is: once target has accepted write requests, how will new data return to source?

Common strategies:

- **Rollback before enabling writes on target:** switch routing back to source if target has received no production writes; this is the simplest case.
- **Reverse CDC:** after cutover, stream changes from target back to source to enable fallback; requires tenant filtering, loop prevention, and ordering.
- **Forward fix:** if data has already changed on target and cannot be safely reversed, fix issues on target and continue operating there rather than forcing a return to source.
- **Maintenance/freeze:** for sensitive operations, pause writes while deciding and syncing to avoid split-brain.

Never enable independent writes in both locations after cutover without a properly designed replication protocol. Two authoritative sources can receive conflicting updates or leak data when routing becomes inconsistent.

During rollback, update the routing version, fence the location that is no longer authoritative, invalidate caches, handle pending jobs, and verify access controls before reopening traffic. Rollback is never just swapping a connection string.

## 16. Protecting Data and Cleaning Up the Old Source

Snapshots, temporary files, logs, and CDC streams can all contain sensitive data. Apply these controls:

- Encrypt data in transit and at rest; use keys aligned with tenant/region policies.
- Restrict access to snapshots and staging files; configure automatic deletion deadlines.
- Never log raw data, tokens, secrets, or personal payloads.
- Control backups, replicas, temporary exports, and dead-letter queues.
- Audit who read, copied, or deleted data during migration.
- Verify data residency, retention, and legal hold requirements before deleting the source.

After stabilization, the source can be set read-only, kept for the approved retention period, and then securely deleted. Before deletion, confirm no active traffic, jobs, backup policies, or valid dependencies still require the source. Source deletion requires approval and evidence; never rush deletion to hide migration discrepancies.

If using envelope encryption or per-tenant keys, verify the target can properly decrypt data and keys are transferred/delegated via proper procedures. Never copy key material into logs or config files. In some models, re-encrypting data with a target key is preferable to transferring raw source keys.

## 17. Testing Tenant Isolation Before and After Cutover

Tests must run against both source and target, as well as through real application routing. Seed tenants A and B with recognizable synthetic data records.

| Scenario | Outcome to Verify |
|---|---|
| User A reads A's object before migration | Succeeds per policy |
| User A reads B's object before migration | Rejected; no data in response |
| Copy tenant A to target | Only A's data is copied into the designated target scope |
| Worker receives tenant A job whose event contains tenant B | Job rejected or quarantined; B's data is not copied |
| Target holds object IDs from both A and B | User A can read only A's object even if knowing B's ID |
| A's routing mapping is unupdated or stale | Request handled safely; never falls back to arbitrary shard |
| Tenant A is `MIGRATING` | Write requests fenced, queued, or rejected per defined policy |
| Tenant A after cutover | New requests hit target and still enforce owner/permission checks |
| User A accesses search/files/cache after cutover | Never receives tenant B data or revoked source data |
| Job created before cutover runs after cutover | Worker resolves new route and maintains tenant scope |
| Rollback | Only one authoritative source; post-cutover writes handled properly |
| Migration credential expired/revoked | Worker can no longer access source/target |

Add negative database tests: attempt inserting a child row with a different `tenant_id` from its parent; attempt queries without tenant context; attempt using the runtime role to access another tenant; test connection pool reuse after another tenant's request. If using RLS, test with the real role and real transactions.

## 18. Monitoring Migration and Detecting Leaks

Track technical metrics:

- Rows/files/events copied and remaining.
- CDC lag, checkpoints, retries, dead-letter queues, and apply errors.
- Routing versions per application instance.
- Requests failing due to tenant mappings or migration states.
- `401`, `403`, `404` rates and query errors after cutover.
- Queries hitting shards/databases that do not match mappings.
- Cache hits/misses and invalidations per tenant.
- Requests or jobs continuing to hit source after source fencing.

Audit logs should record migration ID, tenant ID, source/target, actor or workload identity, operation, routing version, checkpoint, and outcome. Never log record contents or credentials. Alert whenever a job touches an out-of-scope tenant, an app instance uses a stale route version beyond threshold, source receives writes after cutover, or a principal exhibits cross-tenant access patterns.

Operations teams need a runbook specifying who can pause, resume, cut over, or roll back. These actions must require permission verification, justification, current state checks, and correlation IDs for traceability.

## 19. Checklist Before Completing Tenant Migration

- [ ] Tenant data scope and all dependencies have been inventoried.
- [ ] Tenant identity and routing mappings are resolved/modified only by a trusted control plane.
- [ ] Migration workers use short-lived credentials scoped to the right tenant/source/target.
- [ ] Snapshots, CDC, and batch copies all filter by tenant; no full-table copy filtered client-side.
- [ ] Schemas, foreign keys, RLS, or database routing are verified against the real architecture.
- [ ] Writes during migration follow explicit rules: freeze, CDC, or verified dual-write protocol.
- [ ] Routing states/versions use a state machine, atomic cutover, and stale-cache handling.
- [ ] Reconciliation of rows, relationships, files, events, search, and business invariants PASSED.
- [ ] Cross-user/cross-tenant tests ran across source, target, and application routes.
- [ ] Caches, object storage, search, analytics, and background jobs migrated or invalidated properly.
- [ ] Rollback defines handling for post-cutover writes and guarantees a single authoritative origin.
- [ ] Snapshots, staging files, backups, and logs are protected; source retention/deletion is approved.
- [ ] Auditing, alerting, and runbooks for pause/cutover/rollback are ready.
- [ ] Temporary credentials have been revoked upon migration completion.

## Conclusion

Tenant migration must preserve access boundaries while data, routing, and workloads change locations. Resolve tenants from the security context/control plane, scope all copy operations by tenant, use least-privilege migration identities, synchronize changes cleanly, and cut over only after reconciliation and isolation tests pass. Databases, object storage, search, caches, queues, and background jobs must all follow the same tenant mapping. When routing is versioned, rollback is prepared, and old origins are fenced on time, migration can finish without opening cross-tenant access paths.
