# Handling Version Changes and Application Compatibility

> **Chapter:** Shared Services  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product helping developers create services, provision resources, and deploy via golden paths; integrating service catalog, software templates, self-service APIs, guardrails, operations, and measuring developer experience.  
> **Focus:** Managing version changes across databases, caches, queues/event streams, object storage, provider APIs, client libraries, and binding contracts; ensuring applications can upgrade, operate, and transition along supported paths.  
> **Convention:** Version names, APIs, engines, support schedules, and numbers in this lesson are hypothetical examples for design illustration; they are not a compatibility matrix or commitment from any specific vendor.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish versions across **offering, provider adapter, engine, protocol, client/driver, data schema, API contract, and runtime**.
2. Explain backward compatibility, forward compatibility, wire compatibility, source/binary compatibility, behavioral compatibility, and data-format compatibility.
3. Build a compatibility matrix linking service offerings, engine/provider versions, applications, drivers/SDKs, schemas, and environments.
4. Design an IDP version policy covering supported, deprecated, end-of-support, end-of-life, and exceptions.
5. Distinguish patch/minor/major upgrades from configuration changes or data migrations; never rely solely on SemVer numbers to gauge risk.
6. Design database schema migrations using expand-contract, backward-compatible reads/writes, and data handling plans.
7. Manage versions for message/event schemas, consumers/producers, and object formats without breaking older consumers.
8. Evaluate changes to protocols, authentication, TLS, IAM, endpoints, quotas, and provider behavior.
9. Organize phased rollouts, canaries, compatibility tests, rollbacks/forward-fixes, and post-release observation.
10. Manage shared services with multiple consumers, assess blast radius, and schedule safe upgrades.
11. Design deprecation/communication/migration assistance so developers have adequate time to transition.
12. Measure compatible workload share, upgrade completion, incidents, version drift, and retention of legacy versions.
13. Define responsibilities across application owners, platform owners, DBA/SRE, security, and providers.
14. Build golden paths helping developers select supported versions, upgrade, and verify applications keep working after changes.

## 1. Why Are Version Changes a Product Capability?

A developer provisions PostgreSQL or a queue via the IDP and deploys an application cleanly. Months later, the platform needs to upgrade the engine for security patches, update provider APIs, refresh default drivers, or retire an aging version.

If the IDP merely swaps provider config and rolls out, applications can break because:

- SQL behavior, extensions, or default configurations changed.
- Drivers are no longer compatible with the new engine or TLS policy.
- Message producers emit a new schema that older consumers fail to parse.
- New consumers expect a field in messages that older producers do not emit yet.
- Cache serialization formats shift while two app versions read/write concurrently.
- Object keys, metadata, or compression formats change in ways older batch jobs do not understand.
- IAM auth, certificates, endpoints, or token audiences change.
- A shared instance upgrades while several teams still run older client versions.
- Rolling back an application cannot undo altered schemas or transformed data.
- The catalog still lets users provision instances on unpatched versions.

This is a **cross-component contract governance** problem, not simply "pick the latest version."

### 1.1. Versions That Can Appear in a Single Journey

Example: `order-api` using PostgreSQL:

| Layer | Example Version | Primary Owner |
| --- | --- | --- |
| Service offering | postgresql-production-v2 | Platform product owner |
| Provider adapter/IaC module | db-module-4.3 | Platform engineering |
| Managed engine | PostgreSQL 16.x | DBA/provider/platform |
| Database schema | orders-schema-27 | Application/data owner |
| SQL driver | JDBC 42.x or equivalent client | Application team |
| Runtime | Java 21 | Application team/platform runtime |
| TLS/auth profile | tls-policy-3, IAM profile | Platform/security |
| Backup format/policy | backup-policy-5 | Data platform/SRE |
| Application release | order-api-2026.12 | Application team |

A change at any layer can impact others. Upgrading the engine may not force an immediate schema change, yet might require upgrading drivers or updating auth. Upgrading an offering may alter presets, quotas, or support contracts even when the engine stays unchanged.

### 1.2. A Newer Version Is Not Automatically Better for Every Consumer

A new release may:

- Fix CVEs or correctness bugs.
- Improve performance or add features.
- Remove unsafe legacy behavior.
- Change defaults or protocols.
- Increase CPU/memory requirements or licensing costs.
- Require irreversible schema migrations.
- Break compatibility with an older driver still used by many apps.

The IDP must know **who is impacted and why** before changing a default or retiring a version.

## 2. Classifying Compatibility Types

### 2.1. Core Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Backward compatibility** | Does the new component support older clients/data contracts? | New engine still accepts old SQL/client behavior |
| **Forward compatibility** | Can older components ignore/handle data produced by the new component? | Old consumer ignores optional new event field |
| **Wire compatibility** | Can both sides communicate over protocol/network? | Old driver completes TLS handshake and DB protocol with new server |
| **Source compatibility** | Does old source code compile with the new library? | SDK removes deprecated methods |
| **Binary compatibility** | Do pre-built artifacts run against the new library/runtime? | ABI/API binary signatures change |
| **Behavioral compatibility** | Do identical requests preserve meaning and side effects? | Default isolation/transaction semantics change |
| **Data-format compatibility** | Can old and new data be read/written accurately? | JSON/Avro/Protobuf/serialized cache payloads |
| **Operational compatibility** | Do runbooks, backups, monitoring, and IAM still work? | Restore tool fails on new engine version |
| **Policy compatibility** | Does the new version comply with data/security policies? | Mandatory TLS/auth profile supported |

### 2.2. Backward and Forward Compatibility Depend on Role

For producers and consumers:

- **Backward-compatible producer change:** older consumers still understand newly emitted messages.
- **Forward-compatible consumer change:** newer consumers still understand existing older messages.
- A change can satisfy one direction while breaking the other.

For instance, adding an optional field to a JSON message is usually safer than changing a field's type or meaning. Still, strict consumers may reject unknown fields; thus **"adding a field is always safe" is not a universal rule**.

### 2.3. Semantic Versioning Is a Signal, Not Proof

SemVer uses `MAJOR.MINOR.PATCH` to signal API change intent by project convention. However:

- Providers may not follow SemVer strictly.
- A patch release can change behavior due to security hardening.
- Minor releases can alter default configs or require migrations.
- APIs may stay stable while engine data formats still need upgrades.
- Client versions often carry their own compatibility matrices.
- Managed services may auto-apply patches without allowing exact build pinning.

Thus the IDP must combine version labels with **release notes, compatibility matrices, tested combinations, policies, and risk classification**.

### 2.4. Compatibility Is More Than "The App Started Successfully"

An application can start up while:

- Writing corrupted data due to serialization or transaction changes.
- Dropping events or processing duplicates.
- Failing to recover after failover.
- Falling back to auth no longer allowed by policy.
- Executing queries that breach latency SLOs.
- Producing backups incompatible with older restore tools.

Compatibility criteria must evaluate **correctness, security, reliability, and performance**, not merely process health.

## 3. Separating Offering, Engine, and Application Versions

The IDP should let users select **supported offering versions**, without necessarily exposing every internal provider build.

| Version Dimension | Example | Changes Can Impact |
| --- | --- | --- |
| Offering contract | postgresql-dev-standard/v2 | Scope, defaults, quotas, support, APIs |
| Provider adapter | managed-db-adapter/v5 | Provision/update/backup operations |
| IaC/operator | module/chart/controller release | Reconciliation and resource lifecycles |
| Engine/server | PostgreSQL 15 → 16 | SQL, extensions, query planner, auth |
| Protocol | wire protocol/TLS/auth | Handshakes, connection behavior |
| Client/driver | JDBC/Node/Python drivers | Encoding, pooling, retries, auth |
| Schema | database schema v27 → v28 | Tables, constraints, migrations |
| Data serialization | message/object format v1 → v2 | Payload decoding and replay |
| Runtime | JVM/Node/Python | SDK support, TLS, native dependencies |
| Policy bundle | backup/IAM/network policy | Permissions, capacity, security baselines |

### 3.1. A Single Release Can Compose Multiple Versions

A PostgreSQL Production v2 offering might pin engine major 16, a provider-managed patch range, adapter v5, backup policy v4, and TLS profile v3. Users should see what affects their contract and how each piece updates.

Do not expose every internal module hash in the UI; keep those details in metadata/audits for investigation.

### 3.2. Pinning vs. Managed Patching

Two distinct decisions exist:

- **Pin major/minor:** keep a stable compatibility line for a window while receiving policy-governed patches.
- **Pin exact patch:** tight control yet risks missing security fixes and increases toil.
- **Provider-managed patch window:** provider applies patches within published bounds.
- **Automatic major upgrade:** higher risk, usually requiring migrations and consumer validation.

Offerings must clarify which versions users choose, which parts platform/provider manage automatically, notification timelines, and valid deferral rights.

### 3.3. The Catalog Must Display Supported Versions

Illustrative metadata example:

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceOffering
metadata:
  id: postgresql-production-standard
  version: "2"
spec:
  engine:
    family: postgresql
    supportedMajors: [15, 16]
    recommendedMajor: 16
    patching: provider-managed-with-notice
  clientCompatibility:
    testedDrivers:
      - family: jdbc
        range: "42.x"
      - family: node-postgres
        range: "8.x"
  schema:
    migrationMode: application-owned
  dataProtection:
    backupPolicy: postgres-production-v4
  lifecycle:
    deprecatedVersions:
      - major: 14
        endOfSupport: "2027-06-30"
  support:
    owner: platform-data
~~~

This structure is illustrative. Ranges and dates must be verified against vendor/provider lifecycles, release plans, and operational capacity before publication.

## 4. Compatibility Matrix: Knowing Which Applications Are Affected

Never upgrade a shared service based solely on one sample application. A single service instance can have many consumers, each with its own driver, runtime, schema, and release cadence.

### 4.1. A Minimal Matrix

| Resource/Offering | Engine Version | App/Consumer | Client/Driver | Schema/Protocol | Status |
| --- | --- | --- | --- | --- | --- |
| db-orders-prod | PostgreSQL 15 | order-api | JDBC 42.x | orders schema 27 | Supported/tested |
| db-orders-prod | PostgreSQL 15 | billing-worker | JDBC 42.x | billing schema 12 | Supported/tested |
| queue-media | Broker 3.x | media-worker | client 2.x | event v1 | Supported |
| queue-media | Broker 3.x | media-api | client 1.x | event v1 | Legacy but supported |
| cache-catalog | Cache engine 7.x | catalog-api | client 5.x | payload v2 | Supported |
| bucket-invoices | Object API profile 2 | invoice-service | SDK 3.x | invoice format v4 | Supported |

Real matrices should pull from the service catalog, deployment inventory, binding records, and dependency metadata. A manual spreadsheet may work at first, yet turns stale quickly without owner updates.

### 4.2. Compatibility Status Classification

- **Tested:** combination tested in recorded environments/versions.
- **Supported:** combination covered by support contract, with owner/runbook.
- **Compatible by contract:** meets standards yet every patch combination has not been tested.
- **Deprecated:** still runs yet disallowed/discouraged for new use; has a migration deadline.
- **Unsupported:** outside support scope; may run without guarantees.
- **Blocked:** violates policy/security or known incompatibility.
- **Unknown:** insufficient inventory/evidence; requires review.

Never treat `Unknown` as `Compatible` merely because no errors have surfaced yet.

### 4.3. Tracing Consumers Before Changes

An IDP can build a dependency graph:

~~~mermaid
flowchart TD
    O["Offering: PostgreSQL Production v2"] --> R["Instance: db-orders-prod"]
    R --> B1["Binding: order-api"]
    R --> B2["Binding: billing-worker"]
    B1 --> A1["Deployment: order-api 2026.12"]
    B2 --> A2["Deployment: billing-worker 2026.11"]
    A1 --> D1["JDBC driver 42.x / schema 27"]
    A2 --> D2["JDBC driver 42.x / schema 12"]
    R --> P["Backup policy v4 / IAM profile v3"]
~~~

Before changing engines, the platform team can discover all consumers, versions, owners, and criticality. If the graph is incomplete, state uncertainty explicitly and enrich inventory.

### 4.4. Shared Resource Considerations

For a shared DB/cluster, checking only the instance's primary app owner is insufficient when multiple bindings exist. Upgrading the engine could break an older consumer lacking an active deployment yet running as a scheduled job or DR process.

Inventory across:

- Active and relevant historical bindings.
- Runtime deployments and batch/scheduled jobs.
- Client/driver versions inside images/artifacts.
- Schemas and message versions still read.
- Backup/restore tool compatibility.
- Monitoring agents/exporters/operators.
- Support owners and approvers.

## 5. Version Policy in the Service Catalog

Offerings must specify **version lifecycles** and expected developer actions.

### 5.1. Version Lifecycle States

| State | Meaning | New Provisioning | Support |
| --- | --- | --- | --- |
| **Preview** | Experimental, bounded | Eligible pilot teams only | Best effort or per pilot |
| **Supported** | Tested with owner/runbook | Permitted within scope | Per support contract |
| **Recommended** | Current preferred release | Default for new workloads | Supported |
| **Deprecated** | Discouraged; migration window active | Blocked or restricted for new use | Migration plan available |
| **End of Support** | No longer under standard support | Disallowed for new use | Policy-governed exceptions only |
| **End of Life (EOL)** | Outside operational contract | No new creation/extensions | Migration/retirement may be forced |
| **Blocked** | Carries risk or violates policy | Disallowed within scope | Incident/security process |

### 5.2. Deprecated Differs from EOL

**Deprecated** is the notice and transition window. **EOL** is the published end of support. A version might keep running past EOL, yet its operational, security, and vendor-support risk profile has shifted.

Never mark a version EOL without prior notices, consumer inventory, a migration path, and escalation for teams unable to switch in time.

### 5.3. Version Lifecycle Metadata

~~~yaml
# Example version lifecycle metadata for a service catalog.
versionPolicy:
  currentRecommended: "16"
  supported:
    - version: "15"
      supportUntil: "2027-06-30"
    - version: "16"
      supportUntil: "2028-06-30"
  deprecated:
    - version: "14"
      deprecatedAt: "2026-12-01"
      endOfSupport: "2027-06-30"
  blocked:
    - version: "13"
      reason: "outside-security-support-window"
  migration:
    guide: "docs/postgresql/upgrade-14-to-16"
    assistedPath: "platform-data-help"
~~~

Dates and versions here are illustrative. Real catalogs must pull deadlines from provider lifecycles, security policies, and platform-owner decisions.

### 5.4. Time-Bound Support Exceptions

An app unable to upgrade immediately due to vendor dependencies, business freezes, or large data migrations may request an exception. Exceptions require:

- Owner and rationale.
- Specific version/resource.
- Risk assessment and compensating controls.
- Expiration date.
- Transition plan.
- Authorized approver.
- Auditing and periodic review.

Exceptions must never become a permanent path to keep unsafe versions alive forever.

## 6. Assessing Risk of Version Changes

Not all version changes carry equal risk.

### 6.1. Change Categories

| Category | Example | Risks to Inspect |
| --- | --- | --- |
| Patch | CVE fixes, small bug fixes | Behavioral shifts, restarts, compatibility |
| Minor | New features, protocol enhancements | Defaults, resource usage, client behavior |
| Major | Breaking engine/API/protocol changes | Schemas, drivers, data formats, migrations |
| Security hardening | Higher TLS minimum, new auth rules | Client certificates, legacy clients |
| Default change | Isolation/timeout/retention changes | Behavior shifts even at same version |
| Provider API retirement | Deprecated API endpoints/versions removed | IaC/operator provisioning and lifecycles |
| Data format migration | Serialized payload v1 → v2 | Old data, dual readers/writers, rollbacks |
| Offering contract change | Quotas/support/scope changes | Costs, user expectations, policies |

### 6.2. Change Impact Record

An upgrade proposal should capture:

- Initiator and purpose of the change.
- Source/target versions and release notes.
- Affected resources, tenants, bindings, and applications.
- Compatibility assumptions and evidence.
- Security/data-policy impact.
- Backup/restore, migration, and rollback/forward-fix strategies.
- Downtime/failover/maintenance needs.
- Cost/operational impact.
- Test plan, rollout cohorts, and success/abort criteria.
- Communications, owner, approvals, and support coverage.

### 6.3. Do Not Rely Only on Release Notes

Release notes are vital yet insufficient. Check:

- Vendor upgrade guides and breaking-change docs.
- Client/driver compatibility matrices.
- Known issues and extension/plugin matrices.
- Runtime/JDK/OS/container support.
- Managed-service restrictions at the provider.
- IaC/provider plugin/operator compatibility.
- Security advisories and deadlines.
- Which features/configurations are actively used internally.

## 7. Database Engine and Driver Compatibility

Databases span multiple compatibility layers: server engine, SQL semantics, extensions, schemas, migration frameworks, drivers, ORMs, connection pools, TLS, and auth.

### 7.1. Database Compatibility Matrix

| Component | Questions Before Upgrading |
| --- | --- |
| Engine major | Are there breaking changes, removed features, or planner shifts? |
| Engine minor/patch | Are there security fixes, bug fixes, or behavioral changes? |
| Extensions | Do extension versions support the target engine? |
| SQL syntax/behavior | Do queries, collations, transactions, or type behaviors change? |
| Driver | Does the driver support target protocol/auth/TLS? |
| ORM | SQL generation, type mapping, and transaction semantics? |
| Connection pool | Reset, prepared statements, failover, timeouts? |
| Schema migration tool | Does it support target engine and rollback paths? |
| Backup/restore | Are backup formats/PITR/restore tools compatible? |
| Monitoring agent | Metrics queries, exporters, and permissions? |

### 7.2. Engine Upgrades Differ from Schema Migrations

You can upgrade PostgreSQL without altering application schemas, and run schema migrations without upgrading the engine. Both need independent change records and validation, even when coordinated.

**Do not bundle too many changes into one window** if diagnosing failures becomes hard. For high-risk transitions, upgrade drivers first, then engine, then schemas in compatible steps.

### 7.3. Drivers Need Lifecycle Management

For a Java app using JDBC:

- Does the driver version support the target server engine?
- Do auth/TLS requirements change?
- Does the connection pool handle reconnects/failovers cleanly?
- Do prepared statements/cursors change behavior?
- Are there runtime-specific known issues?
- Does the new driver require different compile/runtime libraries?
- Can the new driver deploy safely against the old server during transition?

Never upgrade driver, engine, and schema simultaneously without comprehensive testing and clear rollbacks.

### 7.4. Connection Pools and Failover

After engine upgrades/failovers, open connections may reset. Applications need:

- Bounded retries with backoff.
- Handling unknown transaction commit outcomes.
- Avoiding blind write retries without idempotency.
- Refreshing pools/connections as needed.
- Observability into connection churn, errors, and latency.
- Readiness/liveness checks that do not trigger restart storms.

A "compatible" driver can still misbehave if the application's retry semantics are unsafe.

## 8. Database Schema Migrations: Expand-Contract

Schema changes frequently break deployments when multiple app versions run concurrently.

### 8.1. Why Expand-Contract?

Suppose `order-api` currently reads `customer_name` and wants to switch to `customer_display_name`.

Renaming the column immediately before deploying the new app breaks older running instances. Deploying the new app first breaks before the column exists.

**Expand-contract** breaks changes into compatible phases:

1. **Expand:** add new schema structures while older apps keep working.
2. **Migrate:** backfill/dual-write or sync data per plan.
3. **Switch:** new app reads/writes the new schema.
4. **Observe:** verify all consumers transitioned.
5. **Contract:** remove old schema structures once zero consumers remain.

~~~mermaid
flowchart LR
    A["Schema v1: old column"] --> B["Expand: add new column"]
    B --> C["App v1 + v2 coexist"]
    C --> D["Backfill / dual-write / validate"]
    D --> E["Switch reads to new column"]
    E --> F["All consumers migrated"]
    F --> G["Contract: remove old column"]
~~~

### 8.2. A Migration Example

**Step 1 — Expand**

~~~sql
ALTER TABLE orders ADD COLUMN customer_display_name TEXT;
~~~

Older apps still use `customer_name`. Check lock duration and impact on large tables.

**Step 2 — Backfill**

~~~sql
UPDATE orders
SET customer_display_name = customer_name
WHERE customer_display_name IS NULL;
~~~

On large tables, use batching/chunking, throttling, progress tracking, lock checks, and resumability—never run one massive update unassessed.

**Step 3 — Dual-Write or Transition**

New app versions can write both columns during transition, or use another tested sync mechanism. Dual-writes must handle partial failures and prevent conflicting sources of truth.

**Step 4 — Switch Reads**

Deploy consumers reading the new column; monitor data accuracy and error rates. Keep compatibility with older app instances still running during rollout.

**Step 5 — Contract**

Drop the old column only once inventory/deployments prove no consumer needs it, backup/recovery plans exist, and the change is approved.

### 8.3. Expand-Contract Is Not Always Trivial

- Type changes may require casting and validation.
- Unique constraints may require concurrent index strategies.
- Foreign keys can hold long locks/validations.
- Backfills can spike IO/replication lag.
- Dual-writes can diverge.
- Sync triggers add overhead and are hard to remove cleanly.
- Some engines do not perform operations as online as expected.

Design around actual engines and data volumes; never treat expand-contract as a universal automated command.

### 8.4. Schema Rollbacks Have Limits

Rolling back an application works while the schema retains old columns. Once contract drops old columns or data transformations discard info, reverting to older apps may be unsafe.

Distinguish:
- **Application rollback:** reverting to the previous binary/release.
- **Schema rollback:** reversing migrations, often infeasible.
- **Data restore:** recovering from backups/PITR.
- **Forward fix:** repairing current state via a subsequent migration.

Never promise one-click rollbacks for destructive migrations.

## 9. Message Schemas and Queue/Event Compatibility

Producers and consumers typically deploy independently, and messages can sit long in queues/streams/DLQs. Version compatibility therefore matters even more than simultaneous deploys.

### 9.1. Schema Changes

| Change | Compatibility Impact | What to Watch |
| --- | --- | --- |
| Add optional field | Usually easier | Do consumers reject unknown fields? |
| Add required field | Can break older consumers | Defaults/backfill and producer rollout |
| Remove field | Breaks consumers still reading it | Deprecation windows and usage inventory |
| Rename field | Usually breaking | Dual fields/aliases/transforms |
| Change type | High risk | Parsers, precision, overflow, nulls |
| Change semantics | Schema unchanged yet business logic breaks | Contracts/docs/versioning |
| Change enum values | Exhaustive consumer switches may fail | Unknown-value handling |
| Change partition key | Affects ordering/distribution | Repartitioning and business semantics |

### 9.2. Producer-First or Consumer-First?

No single order fits all changes. One common pattern:

1. Deploy new consumers able to read both old and new messages.
2. Verify new consumers handle existing messages cleanly.
3. Deploy producers emitting the new field/format.
4. Monitor consumer groups and message versions.
5. Wait out retention/replay windows or process older data.
6. Retire the old format once inventory and policy allow.

If a change demands new producers first, use bridges/dual-reads or compatible schema contracts. What matters is that **every pair of versions coexisting during rollout shares a compatible intersection**.

### 9.3. JSON Event Example

Message v1:

~~~json
{
  "eventType": "OrderCreated",
  "orderId": "ord-101",
  "customerId": "cus-22"
}
~~~

Message v2 adding an optional field:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "ord-101",
  "customerId": "cus-22",
  "salesChannel": "mobile"
}
~~~

Older consumers ignore the new field if parsers tolerate unknown fields. Yet strict-schema consumers will fail even on added fields. Run contract tests against real consumer parsers.

### 9.4. Schema Registries and Compatibility Rules

When using a schema registry, pick compatibility rules matching the registry/format semantics—such as backward, forward, full, or transitive modes where supported. Never pick `BACKWARD` merely because the name sounds safe.

Clarify:
- Producer/consumer versions and coexistence windows.
- Compatibility needed with all prior schemas or only the immediately preceding one?
- How long older messages persist?
- Can replay read very old schemas?
- Do consumers handle unknown fields/enum values gracefully?
- Who approves breaking changes?
- Do schema artifacts have versions, owners, and release notes?

### 9.5. Queue Retries and DLQs Are Part of Migration

A new consumer may fail parsing v1 messages and route them into the DLQ. If rollouts ignore DLQs, teams assume compatibility succeeded while older messages silently pile up.

Post-upgrade, monitor:
- Backlog by schema version.
- Retry rates and DLQ growth.
- Consumer lag.
- Deserialization errors.
- Message age and retention.
- Replay behavior and idempotency.

## 10. Event Streams: Schemas, Ordering, and Consumer Offsets

Event streams retain messages longer than queues and serve multiple independent consumers. Schema upgrades can disrupt consumers deployed by completely different teams.

### 10.1. Contracts to Govern

- Topic/stream identifiers and partitioning keys.
- Event schema versions and compatibility rules.
- Producer SDKs/serializers.
- Consumer SDKs/deserializers.
- Consumer group/offset lifecycles.
- Ordering guarantees and retry semantics.
- Retention/compaction and replay windows.
- Schema registry availability and access policies.
- Event ownership and deprecation workflows.

### 10.2. Partitioning Changes Can Break Behavior

Changing partition keys or partition counts changes event distribution, relative ordering, consumer assignments, and throughput. Exact semantics depend on the streaming platform.

Do not test serialization alone. Test business invariants when events for the same entity arrive under altered schedules.

### 10.3. Replay After Schema Changes

If new consumers only understand schema v3 while retention still holds v1 messages, replaying from the beginning fails. Mitigations:

- Consumers support reading multiple versions.
- Transform/reprocess via versioned pipelines.
- Spin up a new stream and migrate consumers.
- Keep compatibility adapters during transition.
- Accept bounded replay windows if policy permits and document it.

Never delete schema v1 from the registry just because current producers moved to v3.

## 11. Cache Serialization and Protocol Compatibility

Caches have shorter data lifetimes than databases yet can hold serialized payloads read/written concurrently by multiple app versions.

### 11.1. Common Breakage Points

- JSON field/type/default changes.
- Incompatible binary serialization across runtimes/libraries.
- Cache key format changes.
- Prefix/namespace changes.
- TTL or eviction default shifts.
- Compression/encoding changes.
- Client protocol or auth changes.
- Cluster topology/partitioning changes.

### 11.2. Versioned Cache Keys

An app migrating from `product:123` to `v2:product:123` must specify:

- Does app v1 still read old keys?
- Does app v2 read new keys or fall back to old keys?
- Is short-term dual-write used?
- When are old keys removed?
- If the cache flushes/evicts, can keys rebuild?
- Do multiple apps share the keyspace?

Key versioning separates payloads yet does not automatically prevent races between writers and readers.

### 11.3. Cache Compatibility Strategy

For reproducible caches:
1. Introduce a new key namespace.
2. Deploy readers supporting the new format with fallback if needed.
3. Switch writers to the new format.
4. Monitor hit/miss rates and source DB load.
5. Let old TTLs expire or invalidate carefully within scope.
6. Remove compatibility paths once zero old consumers remain.

If caches hold sessions/locks/critical state, manage them like stateful datastores rather than relying on simple cache flushes.

## 12. Object Storage: Formats, Metadata, and API Compatibility

Object storage APIs stay stable while internal object payloads are application-defined. Changing JSON, Parquet, Avro, image codecs, compression, encryption metadata, or key naming breaks batch jobs and legacy consumers.

### 12.1. Version Dimensions

- Object schema/format version.
- Serialization/compression/codecs.
- Key/path naming conventions.
- Metadata/tag contracts.
- Encryption algorithms/key IDs/references.
- Multipart upload/client SDK behavior.
- Lifecycle/retention/replication profiles.
- Presigned URL signing/expiration rules.
- Manifest/index formats and data catalogs.

### 12.2. Version in Object Metadata

Illustrative metadata:

~~~json
{
  "contentType": "application/json",
  "metadata": {
    "data-contract": "invoice-v3",
    "producer-service": "invoice-service",
    "created-at": "2026-12-01T10:00:00Z"
  }
}
~~~

Metadata helps consumers pick parsers or migration tools. However, providers enforce metadata size and character limits; verify them and never store secrets/PII in object metadata.

### 12.3. Never Overwrite Old Formats Without a Plan

A batch job might scan objects written 3 years ago. If writers switch from v1 to v2 without versioning paths or manifests, older readers fail or misparse.

Patterns:
- Versioned prefixes or explicit schema metadata.
- Readers supporting both old and new formats.
- Batch backfills/migrations with checksums and progress tracking.
- Dual-read/dual-write where needed with one clear source of truth.
- Retaining older objects long enough for recovery.
- Contracting/deprecating only after all consumers migrate.

## 13. Client Libraries, SDKs, and Runtime Dependencies

Server upgrades can stay compatible while older client SDKs lack support for new auth/protocols. Conversely, newer SDKs can alter defaults and shift app behavior.

### 13.1. Inventory to Collect

| Component | Details |
| --- | --- |
| Runtime | Java/Node/Python/.NET versions, OS/base images |
| Driver/SDK | Packages, versions, transitive dependencies |
| Protocol | TLS, authentication, compression, wire protocols |
| Configuration | Timeouts, pool sizes, retries, serialization |
| Native dependencies | SSL libraries, libc, image codecs |
| Build/deploy | Lockfiles, SBOMs, image digests, releases |
| Support owner | Team upgrading and verifying |

### 13.2. Lockfiles and Reproducible Builds

Never let arbitrary builds pull unpinned latest dependencies directly into production. Use:

- Lockfiles or pinned dependency constraints.
- Container image digests/reproducible builds.
- SBOMs/vulnerability scans per security workflow.
- Automated dependency-update tooling (Renovate/Dependabot).
- CI tests and staged rollouts.
- Artifact provenance/version metadata.

Pinning dependencies does not mean keeping vulnerable versions forever. Enforce upgrade policies and remediation deadlines for security fixes.

### 13.3. Newer SDKs Can Change Default Behavior

For instance, an SDK changing its default retry count from 1 to 3 can amplify load or trigger duplicate side effects. Drivers changing default TLS verification, pool sizes, or timeouts also alter runtime behavior.

Read migration guides and test **behavioral changes**, not merely compilation.

## 14. Provider API, IaC Module, and Operator Compatibility

IDPs depend on provider APIs, Terraform/provider plugins, Helm charts, Kubernetes operators, or automation wrappers. These form part of the compatibility chain too.

### 14.1. Versions to Pin and Govern

- Cloud provider API versions/deprecations.
- Terraform/OpenTofu provider plugin versions.
- Module versions and input/output schemas.
- Kubernetes API and cluster versions.
- Helm chart/operator/controller versions.
- CRD schemas and conversion webhooks.
- Backup/monitoring agents.
- Policy engine versions and policy bundles.
- Workflow runtime/action definitions.

### 14.2. CRD/Operator Upgrades

Operators can alter CRD schemas or reconciliation logic. Verify:

- CRD upgrade order relative to controllers.
- Stored object versions and conversions.
- Field defaulting/pruning.
- Rollback compatibility of CRDs/controllers.
- Backup/restore of custom resources.
- Supported cluster API versions.
- Controller permissions and admission policies.

Never upgrade production operators merely because a newer chart version exists; test on representative clusters and resources.

### 14.3. IaC State and Module Migrations

When modules rename resource addresses, inputs, or provider schemas, IaC state may need migration/imports. Upgrading a Terraform module is not a simple version bump if resource identities shift.

Require:
- Changelogs and upgrade guides.
- Plan output reviews.
- State backups before migrating.
- `moved`/import/state mappings where needed.
- Drift detection.
- Blocking automatic destructive replacements on stateful data.
- Rollback plans and owner approvals.

## 15. Compatibility in Service Bindings and Security Profiles

Service upgrades can alter authentication or binding contracts:

- Password auth shifting to workload identity.
- Raising minimum TLS version.
- Changing certificate authorities/hostnames.
- Changing IAM action names or role mappings.
- Changing token audiences/lifetimes.
- Changing private DNS endpoints.
- Changing secret reference paths/formats.
- Changing connection string parameters.

### 15.1. Coexisting Binding Versions

A migration strategy can support `binding-v1` and `binding-v2` concurrently:

1. IDP creates new bindings or adds compatible fields.
2. Runtime apps update to consume v2.
3. Probe connections using the new identity.
4. Monitor consumer usage and auth errors.
5. Revoke v1 once zero consumers remain.
6. Remove legacy endpoints/secrets per policy.

Never rotate/break all credentials immediately before apps release compatible updates, unless an emergency security incident forces immediate revocation.

### 15.2. Security Fixes Can Break Older Clients

For example, raising minimum TLS or disabling weak ciphers can lock out legacy clients. That is why runtime/driver inventory is needed before rolling out changes.

For severe vulnerabilities, security risk may force blocking older versions sooner than normal deprecation schedules. Use clear incident communications, migration support, and decision logs.

## 16. A Pragmatic IDP Compatibility Policy

A policy should do more than list versions; it must define owners and permitted actions.

### 16.1. Sample Rules

- New offerings default to tested recommended versions.
- Only versions in the supported matrix can be created via self-service.
- Deprecated versions are blocked for new resources; existing ones get migration deadlines.
- End-of-support requires an owner migration plan or time-bound exception.
- Critical security issues can move versions directly to `blocked` via incident process.
- Major engine upgrades require compatibility assessment and separate rollouts.
- Patches can be provider-managed if published in the offering contract.
- Client/driver compatibility is specified in supported ranges.
- Breaking data/schema changes need versioned migration plans.
- Shared resources require consumer inventories and blast-radius approvals.
- Backup/restore tools must support target engines and version formats.
- Exceptions require owner, expiry, risk acceptance, and compensating controls.

### 16.2. Compatibility Exception Record

~~~yaml
apiVersion: platform.example.org/v1
kind: CompatibilityException
metadata:
  id: exception-order-api-db15
spec:
  resourceId: db-orders-prod
  application: order-api
  currentVersion: "15"
  targetVersion: "16"
  reason: "Vendor driver dependency pending"
  riskOwner: team-orders
  approvedBy: platform-data-change-board
  compensatingControls:
    - private-network-only
    - restricted-database-role
    - enhanced-monitoring
  expiresAt: "2027-03-31"
  migrationPlan: "docs/orders/postgresql-16-migration"
  reviewDate: "2027-01-15"
~~~

Never use exceptions to legitimize a version blocked for unacceptable risk. Alternatives like workload isolation, provider migration, or disabling features may be necessary.

## 17. Pre-Release Compatibility Testing

Large version matrices explode combinatorially. You need not test every client version across every environment, yet must select combinations by risk and support contracts.

### 17.1. Test Layers

| Test Type | Purpose |
| --- | --- |
| Unit/serialization tests | Parse/encode old and new payloads |
| Contract tests | Producer/consumer/API agreements |
| Integration tests | Drivers ↔ real engines/providers or representative test envs |
| Compatibility matrix tests | Supported combinations |
| Migration tests | Schema/data transforms and resumability |
| Upgrade tests | Source → target version path |
| Restore tests | Source backups → target engine/apps |
| Security tests | TLS/auth/IAM/negative permissions |
| Performance tests | Latency, throughput, resource profiles |
| Failure tests | Reconnects, retries, partial rollouts, failovers |
| End-to-end tests | Golden paths and business outcomes |

### 17.2. Testing Old and New Versions Concurrently

Rollouts routinely run two app versions simultaneously. Tests must confirm:

- App v1 works with post-expand schemas/engines.
- App v2 works with post-expand schemas/engines.
- Producer v1 and consumer v2 interoperate where needed.
- Producer v2 and consumer v1 interoperate if rollout order allows.
- Rolling back app v2 to v1 stays safe within the published window.
- Old messages/objects remain readable.
- Old restore points remain recoverable.

Testing only with all components on the newest version misses coexistence risks.

### 17.3. Test Data Must Be Representative

Test datasets should include:
- Nulls, missing fields, legacy enum values, boundary numbers.
- Unicode/encodings, timezones, and numeric precision.
- Near-realistic volumes, indexes, and data skew.
- Legacy messages in queues/streams/DLQs.
- Objects with varying versions/metadata.
- Transaction/lock/concurrency patterns.
- Credential expiry/rotation and network blips.

Never use a tiny clean dataset to certify production data migrations as safe.

### 17.4. Restore and Upgrade Tests Are Coupled

An engine upgrade might pass while older backups fail to restore onto the target version. A post-upgrade backup might be unreadable by legacy recovery tools.

Test:
- Restoring source backups to source version.
- Upgrading the restored instance per runbook.
- Backing up target version and restoring to target.
- Permissions, extensions, keys, and monitoring in both directions.
- Downgrade limitations when version drops are unsupported.

## 18. Phased Rollouts: Canaries, Waves, and Guardrails

### 18.1. A Rollout Path

~~~mermaid
flowchart LR
    A["Compatibility review"] --> B["CI + integration matrix"]
    B --> C["Internal test environment"]
    C --> D["Canary / low-risk cohort"]
    D --> E["Observe errors, latency, correctness"]
    E --> F{"Abort criteria met?"}
    F -->|Yes| G["Pause / mitigate / recovery plan"]
    F -->|No| H["Wave rollout"]
    H --> I["Verify each cohort"]
    I --> J["Complete + deprecate old version"]
~~~

### 18.2. Choosing Canary Cohorts

A good canary should:
- Have an engaged owner watching metrics and responding.
- Represent real workloads without excessive blast radius.
- Support rollback or forward-fix per plan.
- Carry enough traffic/data to expose behavioral shifts.
- Not be an atypical outlier whose results fail to generalize.
- Have backup/restore and support coverage ready.

Never pick the most critical production workload solely to "test in reality" without guardrails.

### 18.3. Abort Criteria Should Be Quantitative When Possible

Examples:
- Error/auth/serialization rates exceed approved thresholds.
- p95/p99 latency or queue lag breaches SLOs.
- Abnormal database replication lag/locks/deadlocks.
- Growing DLQ counts or schema parse failures.
- Data integrity/business invariant mismatches.
- Backup/restore verification failures.
- CPU/memory/storage past safety thresholds.
- Out-of-cohort tenants affected.

Thresholds must reflect baselines and tiers. Never rely on "roll back if things look wrong" as your sole operational rule.

### 18.4. Pausing and Rolling Back Differ

You may **pause** waves to investigate without reverting versions if a migration is irreversible. You may **roll back the app** while keeping an expanded schema. You may have to **forward-fix** instead of downgrading the engine. Change plans must spell out each path.

## 19. Rollback, Forward-Fix, and Data Migration

### 19.1. Comparing Strategies

| Strategy | Use When | Risks |
| --- | --- | --- |
| Application rollback | New binary fails while data/schema stay compatible | Drivers/configs or external side effects |
| Configuration rollback | New defaults/flags cause errors | Data already written under new semantics |
| Schema rollback | Migration can reverse safely | Transformed/lost data |
| Engine downgrade | Officially supported by provider/engine | Often unsupported or very risky |
| Forward-fix | Repair state via new release/migration | Requires deep understanding of current state and data |
| Restore | Recover from backups/PITR | Data loss, downtime, consistency, and side effects |

### 19.2. Example Schema Where Simple Rollback Fails

If a migration merges two columns and drops original values, reverting to app v1 cannot recover original data. Before contract, keeping old columns preserves rollback options. Post-contract requires restores or forward-fix data reconstruction.

### 19.3. Message/Event Migrations

Once producer v2 emits events with new semantics, rolling back producer v1 does not fix messages already on the wire. Consumers may have to keep reading both v1 and v2 throughout the retention window. Replays require idempotency.

### 19.4. Never Mask Bugs with Blind Rollbacks

After a rollback:
- Identify data written while the new version ran.
- Reconcile queues, downstream side effects, and external APIs.
- Verify IAM/secrets/certificates.
- Check monitoring and backups.
- Record incident/change evidence.
- Decide whether to retry the upgrade after fixes or design a fresh migration.

## 20. Deprecation and End-of-Life as a Product Process

A version cannot be retired simply by deleting a dropdown option while applications still depend on it.

### 20.1. Deprecation Lifecycle

1. **Announce:** publish rationale, affected versions, and timeline.
2. **Inventory:** identify instances, bindings, app owners, and dependencies.
3. **Plan:** provide target versions, compatibility matrices, and migration guides.
4. **Enable:** supply tooling, sandboxes, office hours, or assisted paths.
5. **Remind:** send milestone reminders and track per-owner status.
6. **Enforce:** block new creations/extensions per policy.
7. **Retire:** handle remaining resources per authority.
8. **Verify:** confirm zero remaining consumers or valid time-bound exceptions.
9. **Close:** retain audits and update catalogs/runbooks.

### 20.2. Example Notification Milestones

| Milestone | Action |
| --- | --- |
| T-180 days | Announcement, impact inventory, migration guide |
| T-120 days | Review owner plans, support testing |
| T-90 days | Block new creation if policy allows |
| T-60 days | Remind lagging owners, review exceptions |
| T-30 days | Escalations, change windows, risk reviews |
| EOL | End standard support; authorized exceptions only |
| Post-EOL | Verify cleanup/migration, security posture, and audits |

This timeline is illustrative. Real schedules depend on vendor EOL dates, risk levels, migration effort, and support obligations.

### 20.3. Never Issue Deadlines Without Migration Paths

A deprecation notice must contain:
- Actionable migration guide link.
- Supported target combinations.
- Tools to detect affected versions/consumers.
- Compatibility testing instructions.
- Support contacts and escalation channels.
- Expected cost/downtime if any.
- How to request a time-bound exception.
- Create-block date, EOL date, and post-EOL enforcement actions.

## 21. Version Compatibility in Shared Services

Shared resources complicate compatibility because a single upgrade impacts many consumers.

### 21.1. Upgrading a Shared Database/Cluster

Before upgrading:
- Inventory every database/schema and binding.
- Identify application/driver/extension versions.
- Locate scheduled jobs and low-frequency consumers.
- Check backup/restore tools.
- Assess maintenance/failover impact.
- Test against representative schemas and data volumes.
- Notify all owners and confirm exceptions.

If one consumer stays incompatible, options include:
- Keeping the shared cluster on the older version within support windows.
- Moving that consumer to a dedicated instance.
- Upgrading its driver/app first.
- Providing a compatibility bridge where suitable.
- Blocking the upgrade pending a risk decision.

Never force one tenant onto an unready migration solely because most peers are ready without a policy and support plan.

### 21.2. Shared Brokers and Schema Lifecycles

A broker upgrade can impact:
- Client protocol versions.
- Consumer group behavior.
- Topic/partition/retention configs.
- Schema registry versions.
- ACL/IAM profiles.
- Monitoring/connector versions.
- DLQ/replay behavior.

Teams release on different cadences. The platform must provide compatibility windows and visibility into lagging clients.

### 21.3. Shared Object Storage

API endpoints may stay stable while:
- Lifecycle rule behavior shifts.
- IAM policy evaluation changes.
- SDK signing behavior evolves.
- Encryption key policies change.
- App-managed object formats change.
- Versioning/retention semantics affect deletions.

Never lump everything into "S3-compatible so no migration tests needed."

## 22. Service Catalog and Developer Experience for Upgrades

### 22.1. What the Catalog Must Surface

- Instance current version vs. recommended version.
- Supported/deprecated/EOL status.
- Affected apps/bindings (scoped by viewer permissions).
- Compatibility matrices or tested ranges.
- Upgrade paths, downtime/maintenance assumptions.
- Backup/restore prerequisites.
- Migration guides, runbooks, and support routes.
- Deadlines, owners, and exception status.
- Operation status and validation results.

### 22.2. Example Version Details Page

What a developer sees:

~~~text
Offering: PostgreSQL Production Standard
Current engine: 15.x
Recommended engine: 16.x
Status: Supported -> migration recommended
Client check: JDBC 42.x tested
Schema: orders v27
Backup: policy postgres-production-v4
Upgrade mode: Assisted / scheduled change
Potential impact: connection reset during failover
Required actions:
  1. Verify driver and extension compatibility
  2. Run migration rehearsal
  3. Confirm backup/restore readiness
  4. Schedule change with owner
Support: platform-data-help
~~~

Details must reflect real inventory; never display "tested" based merely on a shallow smoke check.

### 22.3. Templates Should Generate Safe Version Constraints

A template can:
- Select the recommended offering.
- Pin dependency/driver versions in lockfiles.
- Generate suitable migration workflows.
- Create contract tests and health checks.
- Attach owner/criticality metadata.
- Register compatibility/dependency refs in the catalog.

Templates should neither pin old engine versions forever nor silently upgrade every dependency without review.

## 23. Roles and Decision Rights for Version Changes

| Activity | Application Owner | Platform Service Owner | DBA/SRE | Security | Provider |
| --- | --- | --- | --- | --- | --- |
| Pick initial version | States workload/client constraints | Provides supported offerings | Evaluates engines | Reviews policies | Publishes versions |
| Compatibility matrix | Declares app/driver/schema | Aggregates catalog | Checks engine/restore | Checks security | Documents limits |
| Schema migrations | Owns app/data | Provides golden paths | Advises DB impact | Reviews sensitive data | Engine semantics |
| Engine upgrades | Tests business flows | Orchestrates changes/comms | Runbooks/backups/upgrades | Reviews security | Provider operations |
| Message schemas | Producer/consumer owners | Contract tooling/catalog | Broker/schema support | Data-access reviews | Registry/broker |
| Deprecation | Builds migration plan | Notices and deadlines | Assists upgrades | Decides blocks when needed | EOL lifecycle |
| Exceptions | States rationale/risk acceptance | Evaluates scope | Technical advice | Approves per authority | Does not auto-approve |
| Rollback/recovery | Validates business/data | Coordinates | Executes recovery | Guardrails | Backend support |

Changes often involve multiple contributors, yet require **one accountable change owner** coordinating and **one application/data owner** confirming business impact.

## 24. Case Study: Upgrading PostgreSQL and Event Contracts for an Order Platform

**Hypothetical context:** Dai Duong Company has 20 application teams. The platform team operates production PostgreSQL, a shared event broker, and object storage. Team-orders runs `order-api`, `billing-worker`, and `analytics-consumer`.

Current state:
- PostgreSQL engine 15.
- JDBC driver 42.x.
- Orders schema v27.
- `OrderCreated` event schema v1.
- `billing-worker` consumes v1 events and queries a database view.
- `analytics-consumer` replays events across a 30-day retention window.
- Production backup/restore policy v4.

Goal: upgrade PostgreSQL engine to 16, migrate schema to v28, and add `salesChannel` to events.

### 24.1. Dependency Inventory

| Consumer | DB Driver/Schema | Event Contract | Impact Level |
| --- | --- | --- | --- |
| order-api | JDBC 42.x / schema 27 | Producer v1 | High |
| billing-worker | JDBC 42.x / view 12 | Consumer v1 | High |
| analytics-consumer | Read-only driver / schema 27 | Replay v1 | Medium |
| reporting-job | JDBC 42.x / legacy query | No events | Scheduled, easy to miss |

Key detail: `reporting-job` has zero continuous HTTP traffic yet still depends on the old schema. Inventories must cover scheduled jobs.

### 24.2. Change Sequence

1. Test engine 16 against drivers, extensions, and backup restores.
2. Upgrade drivers/apps per compatibility matrix where needed.
3. Expand schema to v28 while preserving old structures.
4. Backfill and verify data.
5. Deploy consumers supporting both event v1 and v2.
6. Deploy producers emitting optional `salesChannel`.
7. Monitor consumer lag, parse errors, DLQs, and data invariants.
8. Upgrade engine via canary/change window.
9. Verify app connections, query latency, and backup/restore readiness.
10. Switch reads to schema v28; wait out legacy consumers.
11. Contract old schema and deprecate event v1 once retention/replay windows clear.

### 24.3. Failure Scenario

After the engine upgrade, `order-api` runs fine yet the end-of-day `reporting-job` fails due to a legacy driver/SQL behavior quirk. Checking only HTTP health would have wrongly declared success while reporting broke.

Response:
- Record consumer impact; hold off contracting schema.
- Use compatibility inventory to locate the owner.
- Restore the job using a compatible driver/query per plan.
- If engine downgrade is unsupported, forward-fix/migrate the consumer.
- Verify whether any data/reports were missed.
- Add scheduled-job checks to preflight checklists.

### 24.4. A Post-Pilot Decision

Suppose 10 consumer combinations were tested:
- 8 passed integration/contract tests.
- 1 fixed a driver/TLS issue pre-rollout.
- 1 scheduled job lacked a clear owner and could not be verified.

Do not roll out broadly simply because 90% passed. **An ownerless consumer is a blind spot**; resolve ownership and compatibility proof before contracting/deprecating older versions.

## 25. Metrics and Scorecards for Version Lifecycle

### 25.1. Outcome Metrics

| Metric | Definition |
| --- | --- |
| Supported-version adoption | Share of workloads on supported versions |
| Compatibility coverage | Share of consumer combinations with inventory/test evidence |
| Upgrade completion | Share of upgrade operations reaching verified terminal state |
| Upgrade lead time | Time from notice/eligibility to verified completion |
| Change failure rate | Changes triggering incidents/rollbacks/forward recovery |
| Version drift | Resource/app versions diverging from desired/recommended policy |
| Deprecated exposure | Workloads still running deprecated/EOL versions |
| Security remediation time | Time to remediate vulnerable versions |
| Restore compatibility | Share of backup/restore combinations drill-tested |
| Consumer breakage | Post-upgrade parse/auth/driver errors |
| Manual toil | Steps/handoffs requiring platform intervention |
| Exception age | Age of exceptions and on-time expiration rate |

### 25.2. Metric Segmentation

Segment by:
- Resource type: DB/cache/queue/stream/object storage.
- Shared vs. dedicated.
- Engine/provider/adapter version.
- Application/runtime/driver.
- Offering tier/environment.
- Upgrade class: patch/minor/major/security.
- Migration type: schema, data format, protocol, auth.
- Cohort/canary/wave.
- Consumer criticality and owner.

A module-wide upgrade success average can conceal a single provider adapter or event consumer failing consistently.

### 25.3. Compatibility SLI

A useful metric definition:

> Percentage of consumer/resource combinations in the supported inventory that executed the mandatory compatibility suite against the target release and passed all connectivity, auth, data-contract, and app smoke checks within the evaluation window.

Publish:
- Exact denominator combinations.
- Whether scheduled/low-frequency consumers are included.
- Mandatory tests vs. sampled tests.
- Whether missing telemetry counts as unknown or pass.
- Metric owner and remediation path.

### 25.4. Parallel Guardrails

- Zero critical workloads lacking clear owners.
- Zero security-blocked versions accepting new resources.
- Zero schema contractions while old consumers remain.
- Zero data or message loss from migrations.
- No SLO/latency/lag breaches beyond published bounds.
- Backup/restore and rollback paths verified per risk level.
- Exceptions carry expiration dates and risk owners.
- Complete change audits and support communications.

## 26. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Always using `latest` | Client/engine compatibility drift | Tested recommended versions |
| Treating SemVer major/minor as total risk | Ignores provider behavior and data migrations | Change impact assessment |
| Upgrading servers before inventorying consumers | Breaks legacy apps | Dependency graph and compatibility matrix |
| Testing only new apps against new engines | Misses coexistence/rollback bugs | Cross-version old/new matrix |
| Upgrading driver, engine, and schema together | Hard root-cause isolation | Independent staged changes |
| Destructive schema change in one deploy | Running old app instances fail | Expand-contract |
| Dropping event fields as soon as producers upgrade | Old consumers/replays fail | Deprecation window and schema inventory |
| Assuming optional fields are always backward-compatible | Strict parsers may reject them | Contract tests with real consumers |
| Ignoring scheduled jobs | Infrequent jobs break quietly | Inventory batch/cron/DR consumers |
| Ignoring DLQs after schema upgrades | Unparseable messages pile up | Monitor parse errors/replays |
| Flushing caches on format change | Stampedes or lost sessions | Versioned keys, staged readers/writers |
| Overwriting object formats in place | Old batch consumers fail | Versioned formats/prefixes |
| Upgrading provider plugins without checking IaC state | Resource replacement or drift | Plan reviews/state migrations |
| Upgrading operators without checking CRD conversions | Dropped fields/broken reconciliation | CRD/controller compatibility tests |
| Skipping backup/restore checks post-upgrade | Unusable recovery paths | Version-aware restore drills |
| Calling app rollback a schema rollback | Irreversible data/schema breaks | Forward-fix/restore plans |
| Sending a single email for EOL | Owners miss notices, old versions linger | Inventories, reminders, migration tooling |
| Allowing unlimited creation on deprecated versions | Mounting technical debt | Server-side policy enforcement |
| Granting exceptions without expiration | Legacy versions persist forever | Time-bound exceptions and reviews |
| Upgrading shared clusters without tenant notice | Massive blast radius | Consumer inventory and wave rollouts |
| Hardening security without testing legacy clients | Connection outages | Runtime/driver/TLS matrices |
| Treating passing compilation as compatibility | Runtime behavior still fails | Integration, data, performance tests |
| Watching only process health | Business flows or scheduled jobs fail | End-to-end and business validation |
| Skipping changelogs/audits | Hard investigations | Versioned change records |
| Leaving target support unowned | Developers lack escalation paths | Catalog owners/support routes |

## 27. Practice Exercise: Planning a Shared-Service Upgrade

**Hypothetical context:** A company with 14 application teams shares PostgreSQL 15 and a message broker. The IDP manages the service catalog, bindings, Terraform modules, backup policies, and deployment inventory. The platform team needs to upgrade PostgreSQL to 16 and deprecate event schema v1 within 6 months.

Initial inventory:
- 12 application consumers have owners.
- 1 weekend reporting job lacks an identified owner.
- 8 consumers run JDBC 42.x, 3 run older drivers, 1 uses an ORM with unknown version constraints.
- 5 producers emit event schema v1.
- 9 consumers read schema v1; one replays up to 90 days.
- Backup policy runs daily snapshots yet lacks a post-upgrade restore drill.
- One production application holds an exception to remain on the older engine until quarter-end.

### 27.1. Tasks

1. Draw a dependency graph spanning database, bindings, apps, drivers, schemas, provider adapters, and backup policies.
2. Distinguish relevant compatibility types: wire, behavioral, data-format, schema, operational, and security.
3. Build a compatibility matrix classifying tested/supported/deprecated/unknown/blocked.
4. Propose a supported-version policy and deprecation schedule with communications/exceptions.
5. Create a preflight checklist for engine 15 → 16.
6. Plan expand-contract for schema v27 → v28.
7. Design event v1 → v2 migration across 9 consumers on differing cadences.
8. Explain why the weekend reporting job poses risk despite lacking daily traffic.
9. Recommend upgrade order across drivers, consumers, producers, engine, and schema; state assumptions.
10. Define canary cohort, wave plan, abort criteria, and validation metrics.
11. Distinguish app rollback, schema rollback, engine downgrade, and forward-fix.
12. Define how to handle backup/restore compatibility pre- and post-upgrade.
13. Draft a deprecation notice with dates, owner actions, migration guide, and support route.
14. Propose how to govern provider plugin/Terraform module/CRD versions.
15. Define 6 outcome metrics and 6 guardrails.
16. Handle the production app exception and the ownerless consumer.
17. State closing criteria to mark the migration complete and remove legacy versions.

### 27.2. Solution Hints

- **Do not start with the engine upgrade.** Establish ownership, complete inventory, and verify driver/extension matrices first.
- The ownerless reporting job is **unknown**, never assumed compatible.
- Upgrade consumers to read both v1/v2 before producers emit v2, where contracts allow.
- Keep old schema columns during coexistence; contract only after every consumer and scheduled job switches.
- Verify backup restores on the target engine and older recovery points, not just snapshot jobs.
- Exceptions need risk owners, controls, expiration dates, and migration plans.
- If engine downgrade is unsupported, prepare a forward-fix/recovery plan.
- Never deprecate event v1 before clearing the 90-day replay window and legacy consumers.
- Define success via app/business validation, not merely provider operation status.

## 28. Checklist for Publishing Version and Compatibility Contracts

| Question | Required Evidence |
| --- | --- |
| Are offering/engine/adapter/client/schema versions separated? | Clear metadata and ownership |
| Are supported version ranges sourced? | Vendor docs, tested combinations, policies |
| Does the recommended version have rationale? | Security/support/performance |
| Is a dependency inventory maintained? | Apps, runtimes, drivers, schemas, bindings |
| Do shared resources have full consumer inventories? | Scheduled/batch/DR consumers |
| Were compatibility types evaluated? | Wire, source, behavioral, data, operational |
| Are release notes/breaking changes captured? | Change impact records |
| Are version policy states defined? | Preview/supported/deprecated/EOL/blocked |
| Are EOL dates and migration paths published? | Owners, guides, deadlines, support |
| Is there an exception process? | Risk owners, controls, expiration |
| Were DB engine/drivers/extensions tested? | Integration matrix |
| Do schema migrations use expand-contract? | Coexistence, backfill, contract gates |
| Do event schemas have consumer compatibility? | Producer/consumer tests and replay windows |
| Are cache serialization/key formats versioned? | Old/new read/write strategy |
| Are object formats/metadata versioned? | Backfills, readers, and retention |
| Are provider/IaC/operator/CRD versions compatible? | Plan, conversion, and state tests |
| Were TLS/auth/IAM/network changes checked? | Security/client compatibility tests |
| Are backup/restore tools compatible? | Source/target restore rehearsals |
| Do rollouts use canaries/waves? | Cohorts, owners, and observation |
| Are abort criteria specific? | Error/latency/lag/data-integrity limits |
| Is rollback genuinely feasible? | Data/schema/engine constraints |
| Is there a forward-fix/recovery plan? | Decision path when downgrade fails |
| Do changes carry approvals and audits? | Actor, owner, policy, operation ID |
| Are developers notified early enough? | Notices, migration guides, office hours |
| Are support owners and escalations clear? | Catalog/runbooks |
| Are metrics tracked per tenant/consumer? | Compatibility coverage, version drift |
| Is EOL enforced server-side? | Not merely hiding UI options |
| Are migrations verified against business behavior? | Smoke tests/invariants |
| Are old versions retired only after dependencies clear? | Inventories and owner sign-off |
| Do catalogs/templates default to recommended versions? | Golden paths and generated metadata |

## 29. Key Takeaways

- **Version compatibility is a multi-layer contract** spanning offering, provider adapter, engine, protocol, client/driver, schema, serialization, runtime, IAM/TLS, and backup tooling.
- Distinguish backward, forward, wire, source/binary, behavioral, data-format, and operational compatibility. An app starting cleanly does not prove data and business behavior remain valid.
- SemVer is a signal, never a substitute for release notes, compatibility matrices, integration tests, and change-impact reviews.
- An IDP needs a **resource → binding → application → runtime/driver/schema** dependency inventory to know who is affected before changing anything.
- Supported, recommended, deprecated, EOL, blocked, and unknown must carry clear meanings, owners, deadlines, support, and migration paths.
- Database upgrades require checking engines, extensions, drivers, ORMs, connection pools, backups/restores, and schemas; use expand-contract for schema migrations when appropriate.
- Queues/event streams require managing producer/consumer coexistence, schema versions, replay windows, offsets, DLQs, and idempotency.
- Caches and object storage also hold compatibility contracts: keys/serialization, TTLs, object formats, metadata, encryption, and lifecycles.
- Provider API, IaC module, operator, and CRD upgrades can impact resource state; run plan/state/CRD conversion tests.
- Roll out via canaries/waves with clear abort criteria, consumer-level metrics, and validation. Separate app rollback, schema rollback, engine downgrade, and forward-fix.
- Deprecation is a product workflow: notices, inventories, migration guides, support, time-bound exceptions, enforcement, and verification.
- A mature IDP lets developers **see which versions are supported, know if their apps are compatible, know what to do during upgrades, and know who owns failures**.

**Self-check question:** A shared PostgreSQL instance upgrades its engine cleanly and all HTTP health checks stay green, yet a weekend batch job uses an old driver and a consumer still replays legacy event schemas. How would you define upgrade completion criteria, preserve compatibility windows, and verify evidence before retiring the old version?
