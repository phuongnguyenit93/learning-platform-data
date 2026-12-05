# Evaluating the choice of populator, application task, or migration tool

## 1. The problem: creating data with different responsibilities

An application using Spring Data may need to load sample catalogs when running locally, add business configuration after a release, or transform legacy data into a new structure. All three involve writing data, yet their requirements for execution timing, re-runnability, and change history differ widely.

Within the scope of Spring Data Commons, distinguish three options:

- **Repository populator** reads input data, determines object types, and writes through repositories. This fits small, static datasets typically used for demos or development environments.
- **Application task** is application-orchestrated Java code that can invoke repositories, business services, and other components. This fits initialization requiring calculations, conditions, or custom workflows.
- **Migration tool** manages versioned data or structural changes and records execution history. This fits controlled upgrades, especially in production environments.

Repositories, CRUD, and domain-type metadata are shared abstractions. They do not make transactions, upserts, locking, index creation, or migrations identical across all data stores. Decisions must rest on business requirements and the capabilities of the actual Spring Data module and datastore.

### Cross-cutting scenario

A learning management system has three needs:

1. Local development needs some customers and courses so developers can test pagination, sorting, and queries.
2. Deployment environments need default configuration records created when absent, with values depending on application settings.
3. A new release needs to populate a `normalized_email` field for existing customer records and add a unique constraint when ready.

Do not default to the same mechanism for all three needs. A local dataset, computing defaults, and upgrading live operational data have different lifecycles.

## 2. Classify the work before picking a tool

| Work category | Example | Primary requirements | Usually suitable option |
| --- | --- | --- | --- |
| Fixtures or demo data | A few customers to exercise search screens | Readable, reproducible, environment-isolated | Populator or test data loader |
| Conditional initialization | Creating per-tenant default configuration | Business rules, re-run and concurrency control | Application task |
| Versioned reference data | Adding a mandatory status code for a new release | Change ordering, deployment history | Migration or task with an equivalent ledger |
| Structural changes | Adding columns, indexes, constraints | Datastore-specific capabilities, deployment compatibility | Migration tool suited to the datastore |
| Large-scale backfill | Recomputing a field across millions of records | Chunking, checkpoints, load throttling, resumability | Dedicated task, optionally coordinated with migration |

Reference data does not automatically mean demo data. If a record must exist in production for a new application version to function properly, adding it requires clear deployment ownership and verifiability.

Also separate **data initialization** from **creating storage structures**. A repository populator does not replace tools creating tables, collections, indexes, or constraints. Framework SQL script initialization is yet another option; do not call every startup data-loading mechanism a repository populator.

## 3. Repository populator: loading objects through repositories

### 3.1. Processing flow

A repository populator follows a high-level flow:

```text
Data resource
    -> read and convert into domain objects
    -> identify repository managing that domain type
    -> invoke save operation via repository
    -> datastore performs write per module mapping and semantics
```

The key point is that populators operate at the object and repository level. They do not play the same role as a SQL runner or a database versioning system.

Sample JSON data for a Jackson-based populator reader might look like:

```json
[
  {
    "_class": "com.example.learning.Customer",
    "id": "demo-customer-001",
    "name": "Lan",
    "email": "lan@example.test"
  },
  {
    "_class": "com.example.learning.Customer",
    "id": "demo-customer-002",
    "name": "Minh",
    "email": "minh@example.test"
  }
]
```

In this mechanism, `_class` supplies type information so the reader instantiates the right object. That is metadata for the populator input; do not assume every datastore persists a `_class` field in the same way. Metadata stored in the backend depends on the module's converters and mappings.

The `Customer` type must have a registered repository, valid mapping configuration, and be instantiable by the reader. The JSON snippet illustrates input only; it is not a complete runnable setup. How factories, readers, and resources are registered must match the active Spring Data version and JSON/XML libraries.

### 3.2. When to use it

A populator is valuable when data is relatively small, low on business logic, managed alongside source code, and reloadable in short-lived environments. For instance, a local dataset helps developers observe derived queries, projections, or `Pageable` behavior against known records.

For tests, check when fixtures load and how they are cleaned up. Tests sharing the same Spring context or datastore can interfere with each other if both mutate fixtures. Having the right initial record count does not guarantee individual tests are isolated.

### 3.3. Guarantees a populator does not provide on its own

- **No built-in migration history:** a successful load does not implicitly record change versions, checksums, or operational logs.
- **Not inherently idempotent:** reloading may insert records, update records, or fail depending on IDs, new-entity detection, constraints, and repository implementation.
- **No automatic single transaction across all resources:** transaction scope depends on callers and the actual transaction manager. A mid-run failure may leave earlier writes behind.
- **No business dependency ordering solely from a JSON list:** relationships across objects need matching mappings, load ordering, or dedicated workflows.
- **No automatic multi-instance synchronization:** if multiple application replicas load concurrently, handle conflicts and races at the right layer.

Fixed IDs identify fixture items, yet do not prove reload safety. For example, an entity with a pre-assigned ID may be classified by a repository as new or existing under different metadata rules. Understand your module's new-entity detection; do not assume `save` is a uniform upsert across all datastores.

If reloading an object carrying default values, saving can also overwrite user-modified fields. Consequently, demo populators should be enabled explicitly in environments permitted to use sample data.

## 4. Application tasks: flexible yet must manage their own lifecycle

### 4.1. Role of an application task

An application task fits when creating data requires reading configuration, computing values, calling business services, or handling per-tenant logic. In Spring Boot applications, `ApplicationRunner` is an integration point to invoke initialization logic after the context is built. `ApplicationRunner` belongs to Spring Boot, not Spring Data Commons.

The example below illustrates a local task calling a dedicated service:

```java
@Configuration
@Profile("local")
class LocalSeedConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "app.seed",
        name = "enabled",
        havingValue = "true"
    )
    ApplicationRunner seedDefaults(DefaultSettingsInitializer initializer) {
        return args -> initializer.ensureDefaults();
    }
}
```

```yaml
# Illustrative configuration for local environment
app:
  seed:
    enabled: true
```

Configuration snippets omit imports and service bean declarations. `DefaultSettingsInitializer` should be a separate bean to hold business logic and, when needed, apply transactions through an appropriate proxy. Do not place the entire initialization flow inside a constructor or rely on internal self-invocation expecting transaction annotations to take effect.

### 4.2. Define the write policy before implementing

Suppose a repository manages settings:

```java
interface SettingRepository extends CrudRepository<Setting, String> {
    Optional<Setting> findByCode(String code);
}
```

`Setting` is a domain object mapped per the active module; the example assumes no universal annotations or ID types across all datastores. Derived query methods must also be supported by the module in use.

Application logic can be described in pseudocode:

```text
ensureDefaults():
    read desired configuration
    look up record by business key "course.page-size"
    if absent:
        create record with default value
    if present:
        preserve operator-modified value
    record outcome and skip reason
```

Distinguish three policies:

| Policy | On re-run | Risk to manage |
| --- | --- | --- |
| Create only when missing | Keeps existing data intact | Race between check and create |
| Sync to desired state | Updates data differing from config | Overwrites valid manual edits |
| Versioned one-time transition | Skips once that step completed | Needs history and post-failure resume logic |

The third policy approaches a migration. If built yourself in Java, the application must supply required capabilities such as change step IDs, state tracking, coordination locks, and completion verification.

### 4.3. Idempotency does not mean concurrency safety

A `findByCode` then `save` pattern may work when a single process runs twice sequentially. It can still create duplicates when two processes both observe the record is absent.

```text
Instance A: look up -> not found
Instance B: look up -> not found
Instance A: create record
Instance B: also creates record
```

Depending on the datastore, combine one or more safeguards:

- Constraints or unique indexes on business keys.
- Conditional writes or atomic upserts when the datastore supports the exact needed semantics.
- Coordination locks or leader selection so only one process runs the task.
- Catching duplicate-key errors and re-reading the record created by another process.

Do not catch all exceptions and treat them as success. Connection errors, mapping errors, and other data violations must be handled separately. In transactional stores, a write error can render the current transaction unusable; re-reading or retrying must sit at an appropriate transaction boundary.

### 4.4. Large datasets need resumable tasks

Do not load all data via `findAll()` and mutate in memory when record counts are large. Use pagination, stable sorting, or keyset/ID-cursor queries to process in chunks, depending on API and module support.

If the task updates the very field used to filter unprocessed rows, offset pagination can skip records as the result set shrinks. A stable-key cursor or repeatedly taking the first batch of unprocessed items may fit better. Every strategy must still account for new writes arriving concurrently.

Long-running tasks should maintain checkpoints, processed counts, retry rules, and completion conditions. These usually belong outside startup so a large backfill neither delays readiness nor repeatedly fails application boot.

## 5. Migration tools: managing versioned evolution

### 5.1. Capabilities to look for

A suitable migration tool usually provides or helps build:

- An ordered list of changes or explicit dependency relationships.
- History of applied changes per environment.
- Mechanisms to detect edits to already-applied content, depending on migration type and config.
- Coordination to prevent multiple processes from executing the same change step simultaneously.
- Operational output and error reporting, plus integration into deployment pipelines.

Not every tool offers identical rollback, transaction, or checksum mechanics. For instance, Flyway and Liquibase are common in relational database ecosystems; support for a specific datastore, edition, extension, and change type must be verified for the chosen tool. Do not assume a SQL runner manages every Spring Data repository.

### 5.2. Example of a versioned data change

In an application using a relational database, a migration step might add a mandatory status code:

```sql
-- Illustrative example of a versioned migration step.
-- Assumes table course_status already exists.
INSERT INTO course_status (code, label)
VALUES ('ARCHIVED', 'Archived');
```

If managed as a run-once versioned migration, the tool relies on history to know it was applied. The `INSERT` statement itself is not idempotent if executed directly a second time. Those are two separate protection layers: **execution management** and **statement semantics**.

You still need a unique constraint on `code` and handling for data created outside migrations. Migration history cannot fix data altered manually. When compatibility with pre-existing data is required, use preconditions or statements suited to your dialect and system policy.

For changes already applied in shared environments, it is standard practice to create a subsequent migration to correct data rather than quietly editing an old migration. Editing history, repairing, or marking skipped must follow the tool's workflow and be verified separately.

### 5.3. Transactions and rollbacks have practical limits

You cannot assume all DDL and DML roll back together. Transactional support for structural changes depends on the database; some tools also scope transactions in their own way.

Nor is rolling back the application equivalent to rolling back data. Once users have written data under a new schema, reverting to an old binary may not be safe. An upgrade plan should define:

1. Whether old and new versions can run side by side during the transition window.
2. Which data can be restored from backups or pre-migration snapshots.
3. When to use forward corrective migrations.
4. Which operations are irreversible without data loss.

A commonly useful rollout pattern is adding compatible structures first, running a controlled backfill, switching the application to use the new structure, and only dropping the old structure once dependencies are gone.

## 6. Evaluation matrix for the three options

| Criterion | Repository populator | Application task | Migration tool |
| --- | --- | --- | --- |
| Primary input | Resources describing domain objects | Java code and configuration | Tool-specific scripts or changesets |
| Goes through repository | Yes, in the repository populator mechanism | Optional, chosen by author | Not required; often operates directly on the datastore |
| Complex business logic | Limited, easily exceeds purpose | Flexible | Tool-dependent; avoid unwieldy changelogs |
| Change history | Must be added separately | Must be added separately | Core capability of suitable tools |
| Re-runnability | Depends on data and save semantics | Must be designed | Depends on migration type and history |
| Multiple instances | Needs separate mechanism | Needs separate mechanism | Usually coordinated; verify guarantee scope |
| Schema/index changes | Not its primary responsibility | Can call datastore-specific APIs | Suitable if tool supports that datastore |
| Large backfills | Usually unsuitable | Suitable with chunking and checkpoints | Can coordinate; consider load and transactions |
| Independence from entity versions | Coupled to domain types and mappings | Coupled if using current entities | Can decouple from entities using stable scripts/APIs |
| Typical use cases | Demos, small fixtures | Conditional initialization, business processing | Release-driven schema and data evolution |

This matrix does not replace checking the specific module. For example, `CrudRepository` offers a shared CRUD API yet specifies no distributed lock, provides no unique index itself, and does not turn writes across two datastores into a shared transaction.

A risk of writing migrations through repositories is that old migration code may depend on entities modified in newer releases. When provisioning a fresh environment and replaying full history, old migrations may no longer remain compatible. If choosing that route, keep stable data models and access layers per change step instead of blindly reusing the latest entity for all historical versions.

## 7. Decision workflow

Answer these questions in order:

1. **Is the data allowed to appear in production?** If demo-only, clearly scope environments and prefer simple, reproducible mechanisms.
2. **Is this a mandatory versioned upgrade step?** If yes, prefer migrations or an equivalent mechanism with history and coordination.
3. **Does it need computation, service calls, or per-tenant decisions?** If yes, an application task usually beats static data files.
4. **How many records are involved, and can it run within a deployment window?** Large data may need an independent backfill rather than holding a long transaction.
5. **What state do re-runs, concurrent runs, and mid-run failures leave behind?** Until answered, the design is not ready for operations.
6. **What does the datastore support?** Specify transactions, uniqueness, conditional writes, DDL, and locking mechanisms required by your approach.

Mechanisms can be combined. What to avoid is letting two mechanisms own the same dataset without boundaries. For example, a migration adding a new status label while a runner always syncs back to an old list makes post-deploy state unpredictable.

## 8. Applying to the three scenarios

### 8.1. Local dataset for learning Repositories

**Choice:** populator with data resources managed alongside the application.

**Rationale:** small data, fixed values, and recreatable environments. Developers need stable records to exercise CRUD, derived queries, pagination, sorting, and projections.

**Deployment conditions:** enable via local profile/config; ensure target datastore is right; structure IDs and relationships to match the module; decide whether reloads update or fail. If the goal is starting from a clean state, design datastore recreation separately rather than embedding broad wipes into normal startup.

**Verification:** sample data appears completely; re-runs produce no out-of-policy effects; production does not enable the demo loader.

### 8.2. Per-tenant default configuration

**Choice:** application task or tenant-onboarding workflow.

**Rationale:** values depend on configuration and current state. Tenants may be created long after startup, so a startup runner alone is not a complete trigger point.

**Deployment conditions:** business key such as `(tenant_id, code)` with matching duplicate protection; distinguish defaults from user-edited values; configure transactions and retries per module; define who may trigger the task.

**Verification:** re-invoking does not overwrite edited settings; two processes initializing the same tenant do not create duplicates; mid-run failures can resume per policy.

### 8.3. Adding `normalized_email` to live operational data

**Choice:** migration to manage structural changes and rollout milestones, paired with a backfill task if volume is large.

**Rationale:** this is production data evolution needing ordering and observability. Normalization may encounter duplicate or invalid emails, so you cannot simply add a unique index expecting all legacy data to comply.

**Illustrative sequence:**

1. Define normalization rules and conflict resolution.
2. Add a field/column compatible with the currently running application version.
3. Deploy logic writing normalized values on new or updated records.
4. Backfill old data in batches, with checkpoints and concurrency handling so stale reads do not overwrite fresh writes.
5. Audit missing, invalid, and duplicate records under business rules.
6. Create the constraint/index once preconditions are satisfied and the datastore supports it.
7. Switch queries to the new field and remove the old structure in an appropriate future release.

Do not force this entire process into a populator just because it ultimately writes customer objects.

## 9. Relationship to auditing, callbacks, and queries

If data is written through repositories, callbacks, events, or auditing may participate depending on module, configuration, and write path. Do not assume bulk operations, direct updates, or migration scripts trigger the exact same mechanisms.

For example, `@CreatedDate`, `@LastModifiedDate`, or actor metadata do not carry meaning automatically just because data was inserted at startup. Verify whether auditing is enabled, what the time source is, and what `AuditorAware` returns when no user is logged in. For direct-write migrations, if business rules require audit columns, scripts or tasks must populate them per policy.

Projections are useful for reading a subset of fields for verification or reconciliation; they do not automatically become domain objects saveable by a populator. Likewise, derived queries or Query by Example can help look up existing records, yet do not make check-then-write atomic and do not replace unique constraints/indexes.

When reconciling page by page, use stable ordering and account for concurrent changes. If total record counts are needed, weigh count-query costs; not every task needs to load a `Page` with total element counts for every batch.

## 10. Verifying the approach before adoption

An initialization approach should have defined outcomes for these scenarios:

| Scenario | Outcome to establish |
| --- | --- |
| Fresh datastore with no data | Required data and structures are present |
| Re-run on completed state | Skips or updates per policy, with no unintended duplicates |
| Existing user-modified data | Preserved or migrated under approved rules |
| Mid-process failure | Completed work is identifiable; resume or recovery path exists |
| Two instances running concurrently | No corrupt state from race conditions |
| Upgrade from prior version's data | Steps run in right order and remain compatible |
| Provisioning a fresh environment from full history | Old migrations still execute with current code and tools |

Minimum operational telemetry should include task or migration identifier, target datastore/tenant, data version, start/end timestamps, counts created/updated/skipped/failed, and checkpoints if applicable. Avoid logging personal data or secrets merely to prove initialization ran.

With multiple datastores, track each store's state independently and handle cases where one succeeds and another fails. A transaction on one repository does not span a repository on a different datastore.

## 11. Applied exercise

An application has 30 demo records, 12 business codes required in production, and 2 million records needing a new search field populated.

Design an approach for each data group, clarifying:

1. Which mechanism owns creating or transforming the data.
2. Activation conditions and the person/process owning execution.
3. Policy on re-runs and when data has already been modified.
4. How concurrency races across multiple instances are prevented.
5. How completion is detected, errors are handled, and interrupted runs resume.

A sound design uses a populator for demo data, migrations for versioned mandatory catalogs, and a migration paired with a checkpointed backfill task for large data. If choosing another approach, demonstrate that it still satisfies history, correctness, and operational requirements.

## 12. Conclusion

Choose a repository populator when loading a small, static set of objects in an environment with controllable lifecycle. Choose an application task when needing business logic, runtime conditions, or resumable workflows. Choose a migration tool when managing versioned evolution of schemas and data.

Spring Data Commons unifies how repositories and many data-access operations are expressed. Responsibility for re-runnability, deduplication, coordination, transactions, auditing, and upgradeability still must be engineered around your actual module and datastore.
