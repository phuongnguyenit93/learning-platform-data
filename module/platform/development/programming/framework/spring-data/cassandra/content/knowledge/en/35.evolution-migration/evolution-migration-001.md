# Adding, Dropping, or Repurposing Columns and Their Impact on Mapping Code in Spring Data Cassandra

In an application using **Spring Data Cassandra**, a column in Apache Cassandra exists simultaneously across multiple places: the CQL table definition, already-written data, queries from `CassandraRepository` or `CassandraTemplate`, Java entities, API responses, and business logic. When adding, dropping, or repurposing a column, editing one place and deploying immediately can cause application versions to become incompatible, misread historical data, or unintentionally overwrite data.

This lesson belongs to the **Evolution and Migration** chapter of the `SPRING_DATA_CASSANDRA` module. The focus is on controlled schema evolution, handling legacy data, and maintaining compatibility during deployment. Cassandra is a distributed database designed around **queries and partition keys**; therefore, changes that appear to affect only a single column sometimes require re-evaluating tables, read/write paths, consistency levels, backfill costs, and cluster-wide performance.

## 1. Distinguishing the Three Types of Changes

| Change Type | Example | Main Issue |
| --- | --- | --- |
| **Add column** | Add `preferred_locale text` to customer profile | Existing rows do not automatically get a value; old and new application versions must coexist |
| **Drop column** | Drop deprecated `legacy_note` | Old queries or mappings may still reference the column; data is removed from the schema |
| **Repurpose column** | `customer_tier` previously meant marketing segment, now intended for billing tier | Same name/data type but different meaning; historical data may be misinterpreted |

**Repurposing a column** is often more dangerous than changing its data type. A `text` column may still contain valid strings that carry a business meaning that is no longer accurate. For example, a value `"gold"` from a marketing campaign cannot automatically be assumed to mean the customer purchased the `"gold"` billing plan.

Four contract layers should be separated:

1. **Storage contract:** table name, column name, CQL type, partition/clustering keys, TTL, and schema characteristics.
2. **Application contract:** `@Table`, `@Column`, `@PrimaryKey`, constructors, converters, queries, and repositories.
3. **Data contract:** which values are valid, what `null` means, and which data source is authoritative.
4. **Deployment contract:** how old and new application versions read/write during a rollout.

A successful `ALTER TABLE` should not be treated as proof that migration is complete; it is only one step in the process.

## 2. Running Scenario: Customer Profile

Suppose a CRM system stores profiles by customer ID in the `crm` keyspace:

~~~sql
CREATE TABLE crm.profiles_by_id (
    customer_id uuid PRIMARY KEY,
    display_name text,
    customer_tier text,
    legacy_note text
);
~~~

Assume the table and keyspace were already managed by an earlier migration. In this example:

- `customer_id` is the partition key, enabling single-customer lookups by ID.
- `display_name` is the display name.
- `customer_tier` is the **marketing segment**, such as `bronze`, `silver`, `gold`.
- `legacy_note` is a note imported from a legacy system.

The new requirements consist of three parts:

- Add `preferred_locale` to render content in the preferred language.
- Deprecate `legacy_note` after all related screens and processing flows have been migrated.
- Add the concept of an **active billing plan**. Its meaning differs from `customer_tier`, so the old column name must not be reassigned for the new purpose.

The target design is to add two columns:

~~~sql
ALTER TABLE crm.profiles_by_id
ADD preferred_locale text;

ALTER TABLE crm.profiles_by_id
ADD billing_plan_code text;
~~~

After the transition period, the system can drop `legacy_note` and eventually `customer_tier` as well once no consumers use it:

~~~sql
ALTER TABLE crm.profiles_by_id
DROP legacy_note;
~~~

**Do not run DROP right after ADD**. The CQL statements above are illustrative operations; deployment decisions must be based on actual data, running applications, and schema agreement status.

## 3. Adding a Column: Schema Changes, Historical Data Does Not

`ALTER TABLE ... ADD` adds the column definition to the table. It **does not automatically backfill** all existing partitions/rows and does not generate a business default value for historical data.

Suppose after adding the columns, an existing row looks like:

~~~text
customer_id        = 11111111-1111-1111-1111-111111111111
display_name       = "Lan"
customer_tier      = "gold"
legacy_note        = "Imported in 2024"
preferred_locale   = null (never written)
billing_plan_code  = null (no confirmed data source yet)
~~~

There are two distinct questions:

- **Display default:** if `preferred_locale` is not set, the UI temporarily displays Vietnamese (`vi-VN`).
- **Actually stored value:** only write `preferred_locale = 'vi-VN'` once a clear migration/business rule exists.

If the application applies a `"vi-VN"` fallback in Java, that **does not mean** Cassandra has stored `"vi-VN"`. Choosing a default in code is convenient for preserving compatibility, but it does not replace a backfill step when reporting, indexing, or downstream business logic later requires an actual persisted value.

### Safety Rules When Adding Columns

1. Apply DDL **before** the new application version emits CQL referencing the new column.
2. Check schema agreement and verify that the column exists in the cluster schema according to the deployment procedure.
3. Allow application logic to handle old rows missing data, including `null`.
4. Decide whether a backfill is needed or values are only required for newly created records.
5. Set read/write rate/scope limits for the backfill process so it does not put abnormal pressure on the cluster.

Do not rely on a single successful `SELECT *` on one node to conclude that all nodes and all application instances are ready.

## 4. Direct Impact on Entity Mapping

Spring Data Cassandra uses annotations and converters to map between CQL columns and Java properties. If column names or types do not match, errors can occur when reading, writing, or converting objects.

Example **transitional** entity:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("profiles_by_id")
public class CustomerProfile {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    // Legacy data is still read during the migration phase.
    @Column("customer_tier")
    private String customerTier;

    @Column("legacy_note")
    private String legacyNote;

    // The two new columns may not exist yet on historical rows.
    @Column("preferred_locale")
    private String preferredLocale;

    @Column("billing_plan_code")
    private String billingPlanCode;

    public CustomerProfile() {
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public void setCustomerId(UUID customerId) {
        this.customerId = customerId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getCustomerTier() {
        return customerTier;
    }

    public void setCustomerTier(String customerTier) {
        this.customerTier = customerTier;
    }

    public String getLegacyNote() {
        return legacyNote;
    }

    public void setLegacyNote(String legacyNote) {
        this.legacyNote = legacyNote;
    }

    public String getPreferredLocale() {
        return preferredLocale;
    }

    public void setPreferredLocale(String preferredLocale) {
        this.preferredLocale = preferredLocale;
    }

    public String getBillingPlanCode() {
        return billingPlanCode;
    }

    public void setBillingPlanCode(String billingPlanCode) {
        this.billingPlanCode = billingPlanCode;
    }
}
~~~

Repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {
}
~~~

Keyspace configuration (Spring Boot 3.x) should point to `crm`:

~~~yaml
spring:
  cassandra:
    keyspace-name: crm
    schema-action: NONE
~~~

`schema-action: NONE` makes it clear in the example that schema changes are managed by **migrations external to the application**. Property names and auto-configuration behavior must be verified against the Spring Boot version in use. Do not let multiple application instances issue uncoordinated DDL at startup.

### Mapping and Java Type Considerations

- Prefer `String`, `Boolean`, `Integer`, or wrapper types that can represent a missing value; primitives such as `boolean` can turn historical `null` into `false` without business logic being able to tell the difference.
- For immutable entities, records, or constructor binding, update constructors, parameter names, mapping annotations, and converters. Adding a new property can make an existing constructor incompatible with legacy data.
- If using an enum for `billing_plan_code`, do not assume every historical string is a valid enum constant; handle unrecognized codes according to business policy.
- `@Transient` marks a Java property as not persisted to Cassandra, but it **does not** alter the schema or drop the column on the server.
- New columns may hold `null` on old rows; read methods must account for missing values, deleted values, and expired TTLs if the table uses TTL.

More importantly, across Spring Data Cassandra versions, how CQL is generated when `save(entity)` or `CassandraTemplate.insert/update(...)` encounters `null` properties can depend on mapping, write options, and how `null`/`UNSET` values are sent. In Cassandra, writing an **explicit null** can create a tombstone, unlike **UNSET** (not writing that column). Therefore, verify the actual generated CQL or driver behavior; do not assume "an entity with null always preserves existing data."

## 5. Risk of Reading a Partial Entity and Saving It Back

A common issue is selecting only a few columns to optimize an API:

~~~sql
SELECT customer_id, display_name, preferred_locale
FROM crm.profiles_by_id
WHERE customer_id = ?;
~~~

If this result is mapped into the **full entity** `CustomerProfile`, unloaded fields such as `customer_tier`, `legacy_note`, and `billing_plan_code` may be `null` in the Java object.

An error-prone flow:

~~~java
// Illustrates the risk, not code to deploy.
CustomerProfile partial = readOnlySomeColumns(customerId);
partial.setDisplayName("New name");
repository.save(partial);
~~~

Depending on write semantics, saving an entity with missing fields may emit CQL that touches the unloaded columns, leading to deleted/overwritten data or at least making update intent unclear.

Safer approaches:

- Use a **separate read DTO/projection** for read-only screens.
- When updating a single column, issue an **explicit UPDATE for only the columns being changed** instead of saving a partially loaded object.
- Keep write authority centralized in a service that understands the full data semantics and migration state.

Example CQL updating a single column by partition key:

~~~sql
UPDATE crm.profiles_by_id
SET display_name = ?
WHERE customer_id = ?;
~~~

This CQL statement only requests updating `display_name`. When using `CassandraTemplate` or the Java Driver, an equivalent can be built with the appropriate query/update API; verify that the generated CQL does not include unintended columns.

## 6. Repurposing a Column: Add a New Name Instead of Reinterpreting Old Data

Suppose `customer_tier = 'gold'` previously meant "customer segment for promotional campaigns." The billing department now has `billing_plan_code = 'gold'` meaning "paid service plan." Even though the two strings are identical, they can mean completely different things:

| Field | Data Source | Meaning | Owner |
| --- | --- | --- | --- |
| `customer_tier` | CRM/marketing | Promotion and customer care segmentation | Marketing |
| `billing_plan_code` | Subscription/billing system | Active paid billing plan | Billing |

If you merely rename the getter `getCustomerTier()` to `getBillingPlanCode()` in code while still mapping to the `customer_tier` column, the data will **appear type-valid** yet can drive wrong billing decisions. This is a business contract bug that simple mapping tests are unlikely to catch.

Solution:

1. Add a column with a **semantically accurate name**: `billing_plan_code`.
2. Identify the **authoritative data source** for billing.
3. Backfill `billing_plan_code` only from that source, or from a conversion rule confirmed by the business owner.
4. Allow both columns to coexist for a period, reading/writing according to separate responsibilities.
5. Update APIs, DTOs, event contracts, reports, and jobs using `customer_tier` so they do not silently infer a billing plan.
6. Only after all consumers have migrated should you consider dropping the marketing column if it is truly no longer needed.

**Do not backfill using a statement like** `UPDATE ... SET billing_plan_code = customer_tier`. Cassandra CQL does not share the same expression-based `UPDATE` model that reads one column and assigns it directly to another like some relational SQL databases, and more importantly, the conversion is not guaranteed to be valid business-wise. There must be explicit transformation logic and an appropriate migration execution strategy.

### When Is a Fallback from the Old Column Allowed?

Only when the two columns share **the exact same semantics** or have a verified one-to-one mapping. For example, renaming a language code representation from `language_code` to `preferred_locale` with the same value set: once historical data has been thoroughly evaluated, you may consider reading the new column and falling back to the old column if null during the transition period.

For **marketing tier -> billing plan**, this fallback is invalid because data correlation is not authorization for a paid plan. Instead, return an "undetermined" state, query the billing data source, or apply an approved business policy.

## 7. Expand -> Migrate -> Contract: Compatible Rollout Roadmap

Schema evolution should proceed through clear phases so multiple application versions can operate concurrently during a rolling deployment.

~~~mermaid
flowchart TD
    A["0. Inventory schema, writers, readers, and data"] --> B["1. EXPAND: ADD new columns"]
    B --> C["2. Deploy compatible code + observability"]
    C --> D["3. MIGRATE: backfill / adjust writes"]
    D --> E{"Coverage and correctness verified?"}
    E -->|No| D
    E -->|Yes| F["4. Switch read path to new column"]
    F --> G["5. Stop all old-column writers/readers"]
    G --> H["6. CONTRACT: DROP when eligible"]
~~~

A roadmap for the example:

| Phase | CQL/schema | Application | Checkpoints |
| --- | --- | --- | --- |
| 0. Baseline | Old table | Reads/writes only old fields | Historical row stats, dependencies, APIs, jobs |
| 1. Expand | `ADD preferred_locale`; `ADD billing_plan_code` | Old code still runs | Schema agreement, CQL permissions |
| 2. Compatible app | Keep both old and new columns | Reads null safely; starts writing new column from right source | Error rate, write semantics |
| 3. Migrate | Schema unchanged | Controlled backfill, data verification | Coverage, drift, retry/backoff |
| 4. Cutover | Schema unchanged | New consumers use new column; old consumers gradually retired | No remaining reliance on old column |
| 5. Contract | `DROP legacy_note` and unneeded columns | Remove old column mappings, queries, jobs | No old queries/statements left, rollback plan |

Not every `ADD` change requires a backfill. For an optional column that applies only to new data, leaving existing rows without a value can be acceptable. However, **the decision to skip backfill must be documented explicitly**, preventing future application code from treating `null` as corrupted data.

### When to Dual Write?

Dual writing is appropriate when two **semantically equivalent** representations must be maintained to support both old and new consumers. During this phase, avoid scenarios where:

- An old writer writes `old_column` without writing `new_column`.
- A new writer updates `new_column` while a consumer still reads `old_column`.
- A backfill running later overwrites a newer value.
- The two write paths use different TTLs or write timestamps.

If two columns have different meanings like `customer_tier` and `billing_plan_code`, do not "dual write the same value" just for transition convenience. Each column must be written from its proper data source.

## 8. Cassandra Backfill: Update by Partition Key, Throttle Load

Backfill is the step of populating new column data for existing rows. In Cassandra, you should not assume a single migration SQL statement can scan the entire table and update every row cheaply.

A generally more reliable approach:

1. Identify the source of the **key list** from business records, events, a controlled export, or bulk/Spark/DSBulk tooling suited to the cluster.
2. Process in small batches using the **full partition key**.
3. Use prepared statements; never concatenate CQL strings from data.
4. Apply rate limits/concurrency caps according to what the cluster can sustain.
5. Persist progress in a job system; support resuming after failures and safe re-runs.
6. Compare migrated data against the authoritative source via repeatable verification checks.
7. Monitor latency, timeouts, dropped messages, compaction, tombstones, and impact on production requests.

Example CQL to update a profile's locale:

~~~sql
UPDATE crm.profiles_by_id
SET preferred_locale = ?
WHERE customer_id = ?;
~~~

Illustrative backfill logic with Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.UUID;

public final class LocaleBackfillWriter {
    private final CqlSession session;
    private final PreparedStatement updateLocale;

    public LocaleBackfillWriter(CqlSession session) {
        this.session = session;
        this.updateLocale = session.prepare("""
            UPDATE crm.profiles_by_id
            SET preferred_locale = ?
            WHERE customer_id = ?
            """);
    }

    public void update(UUID customerId, String locale) {
        // Caller is responsible for verifying the locale source and rate limiting.
        session.execute(updateLocale.bind(locale, customerId));
    }
}
~~~

This snippet illustrates writing for **one key** only. A production job must manage retries, progress state, per-record errors, and conditions to avoid overwriting newer values. Never create a new `CqlSession` per row.

### Avoid OLTP-Style Full Table Reads

A statement like `SELECT * FROM crm.profiles_by_id LIMIT 100000` is not a complete backfill strategy: `LIMIT` does not guarantee covering all token ranges, creates no durable checkpoints, and can cause heavy load.

To process all data, use controlled distributed scanning, token-range splitting, or appropriate bulk tools. If a complete business key source exists, reading/writing by partition keys can be easier to control. Whether to use a token range scan or an export should be based on table size and actual operational tooling.

### Idempotency and Contention with Live Writers

Cassandra uses write timestamps to decide the visible value for conflicting cells. A late-arriving backfill can **overwrite newer data**, depending on the timestamp attached to the write; merely calling the same `UPDATE` multiple times does not prove a migration is safe under concurrent writes.

Risk example:

~~~text
09:00  Job reads old locale.
09:01  User changes locale from vi-VN to en-US on the new app.
09:02  Job writes vi-VN from the stale snapshot.
Result: data risks reverting to vi-VN if the job's write wins by timestamp.
~~~

Mitigate this risk by designing rollout order, source of truth, checkpoints, and reconciliation policies. Conditional updates/LWT may be considered in specific cases when compare-and-set is required, but performance, consistency, and CQL support constraints must be evaluated; do not enable LWT for every row by default.

## 9. Dropping a Column: Old Code Must Stop Using It Before DROP

The statement:

~~~sql
ALTER TABLE crm.profiles_by_id
DROP legacy_note;
~~~

changes the schema, making the column name invalid for new CQL statements referencing that column. However, many places may still reference it:

- `@Column("legacy_note")` fields in entities.
- Hand-written queries via `@Query` or `CassandraTemplate`, or repository-generated CQL.
- Prepared statements created before the schema change.
- Import/export jobs, ETL, dashboards, reports, and event consumers.
- Old application instances still running during a rolling deployment.

Therefore, two things must be done **before** dropping:

1. **Stop both read and write paths for the old column** across every running version.
2. **Verify through actual observability** that no queries/statements or jobs still need that column, rather than merely deleting a field from a Java class.

Only then should the `DROP` migration be released alongside a recovery plan. If an older application executes CQL containing a dropped column name, the query may fail with an error; a simple schema refresh cannot fix it.

### DROP Does Not Mean Physical Data Vanishes Immediately

Cassandra stores data in distributed structures (memtables/SSTables) and handles deletions via tombstones, schema metadata, and compaction. A dropped column may still have physical data in SSTables until the storage/compaction lifecycle processes it. **Do not treat ALTER TABLE DROP as an instant sensitive-data purge or assume it removes data from backups.** If the requirement is data destruction per security policy, a separate deletion/retention/backup process is required.

**Re-adding a column with the same name** after a DROP carries constraints and risks around historical data, types, and schema versions. Do not use "DROP then ADD the same name" as a routine way to change a column's meaning or type; choose a new column name and an explicit migration.

## 10. How Does Renaming or Changing Column Type Differ from Repurposing?

With many relational SQL databases, learners are accustomed to arbitrary `ALTER COLUMN ... TYPE` or `RENAME COLUMN`. Cassandra has restrictions by **version** and **column kind**, so the same approach cannot be applied mechanically.

| Goal | Typical Safe Approach | Reason |
| --- | --- | --- |
| Rename a regular data column | Add a new column name, migrate code and data, then drop the old column | Direct renaming is limited depending on column kind/version |
| Change `text` to `int` or an incompatible type | Add a new column with the right type; convert and validate data | In-place type changes should not be assumed supported/safe |
| Change business meaning of a column | Add a column with a new name/definition and use the right data source | Old strings may be CQL-type-valid yet semantically wrong |
| Change partition key | Create a **new table** designed for the query and migrate read/write paths | Partition key determines data distribution and cannot be altered like an ordinary attribute |
| Change clustering key/order | Design a new table if the query model changes | Clustering belongs to the primary key and storage order within a partition |

Some Cassandra versions permit renames in limited situations, particularly involving primary key components, but schema and query constraints still apply. Do not use rename syntax as a universal recipe without verifying the cluster version and application compatibility.

### When the Partition Key Needs to Change

Suppose a new requirement is to read many profiles by `region` while `profiles_by_id` is partitioned by `customer_id`. Adding a `region` column does not automatically make `WHERE region = ?` efficient. You need to design a table serving the new access pattern (e.g., `profiles_by_region` with an appropriate bucketing strategy), consider synchronized updates, backfill, and handling consistency across read models.

Spring Data Cassandra supports mapping multiple tables for read needs, but it does not alter Cassandra's partitioning mechanics. Evaluate partition size, hot partitions, paging, fan-out, and write amplification when evolving the model.

## 11. How Are Repositories, CassandraTemplate, and Hand-Written CQL Affected?

A migration can break some read/write paths even while others keep working. When adding/dropping columns, inspect all of the following concurrently:

| Component | Areas to Review | Consequence if Missed |
| --- | --- | --- |
| Entity `@Table`/`@Column` | Column name and type; nullability; converters; constructors | Conversion exception, unexpected nulls, wrong column in CQL |
| `@PrimaryKey` and `@PrimaryKeyClass` | Partition/clustering key compatibility | Reading wrong partition, writing/updating wrong key |
| `CassandraRepository` | Query methods, `@Query`, custom repositories | CQL referencing dropped column; outdated projections |
| `CassandraTemplate` | Query/update criteria, entity class, selected columns | Selecting/writing nonexistent columns or reading incomplete entities |
| Java Driver / `CqlSession` | Prepared CQL, bind types, row mappers | Queries or mappers referencing old column positions/names |
| DTOs and APIs | New fields, fallbacks, enums, backward compatibility | API clients misinterpret semantics or miss fields |
| Events/ETL/analytics | Message schemas, exports, reports | External pipelines still expect old data |

For example, if the entity has changed to:

~~~java
@Column("billing_plan_code")
private String billingPlanCode;
~~~

but a hand-written query still says:

~~~sql
SELECT customer_id, customer_tier
FROM crm.profiles_by_id
WHERE customer_id = ?;
~~~

then `billingPlanCode` **will not be populated** merely because the getter was renamed. The CQL must select `billing_plan_code`, the mapper must read the right column, and business logic must interpret the new semantics accurately.

### Verifying Mapping Against Real Data

Unit tests mocking a repository can confirm the service calls `save()`, but they do not prove the CQL schema matches. Integration tests against real Cassandra should:

1. Create the **pre-migration** schema and insert old sample data.
2. Run `ALTER TABLE ... ADD` against the test schema.
3. Start the new code version and verify reading rows missing the new column succeeds without error.
4. Write new values via the repository/template and read them back with independent CQL.
5. Verify migration of legacy data and unmappable edge cases.
6. Confirm no queries touch the column to be dropped before testing `DROP`.

`CassandraContainer` with Testcontainers is suitable for **single-node** schema/mapping integration tests, but it does not fully simulate schema agreement, replication, network partitions, or multi-node rolling deployments. Those aspects require an appropriate cluster environment.

## 12. Compatible Access Patterns During Transition

Consider the case where the new `preferred_locale` column has not been fully backfilled. The **read** path can apply a display fallback:

~~~java
public final class LocaleResolver {

    public String resolveForDisplay(CustomerProfile profile) {
        String stored = profile.getPreferredLocale();
        if (stored == null || stored.isBlank()) {
            return "vi-VN";  // UI default, not yet persisted data.
        }
        return stored;
    }
}
~~~

This solution is suitable if the UI rule genuinely accepts defaulting to `vi-VN`. Do not use this fallback in a report asking "which language did the customer choose," because it turns an **unknown** value into an **explicit choice**.

For `billing_plan_code`, do not fall back to `customer_tier` without proof of equivalence. The read path should consult the authoritative billing source or represent an undetermined state.

If an endpoint only needs summary information, a CQL projection query can be used:

~~~sql
SELECT customer_id, display_name, preferred_locale
FROM crm.profiles_by_id
WHERE customer_id = ?;
~~~

Remember to distinguish projections/read DTOs from full write entities. Reading a partial entity and calling `save()` without guarding unloaded fields is an easy bug to introduce during migration.

## 13. Schema Agreement, Driver Metadata, and Prepared Statements

A DDL statement returning success on one node does not mean every node and every client immediately shares the same schema view.

In Cassandra:

- Schema changes must propagate/converge across nodes; deployment workflows must check schema agreement using appropriate tooling/driver mechanisms.
- The Java Driver caches metadata for keyspaces/tables/columns and updates it when the cluster emits schema events; events or refreshes can be delayed during network issues.
- Prepared statements carry parameter/result metadata and are prepared on the server. After a schema change or node restart, prepare/reprepare errors or invalidated queries can occur.
- Refreshing client schema metadata **does not create columns**, **does not change types**, and **does not make old CQL compatible**.

A checklist when issuing DDL:

~~~text
1. Verify cluster health and valid DDL administrative privileges.
2. Execute the migration through one controlled pipeline.
3. Wait for/verify schema agreement and the actual schema.
4. Deploy/enable read-write paths using the new column.
5. Monitor CQL and mapping errors per application version.
6. Only contract (DROP) once all old consumers have stopped.
~~~

Do not run DDL from every Spring Boot pod on every startup to "ensure the table is right." This can cause contention, break version control, and mask migration errors.

## 14. TTL, Tombstones, and Consistency During Backfill

Column changes are not isolated from Cassandra's storage mechanics:

**TTL:** A column written with a TTL can expire earlier than other columns in the same row. When backfilling or dual writing, clarify whether the new value inherits the TTL or is long-lived data. Writing a new value without a TTL to a column previously governed by lifecycle rules can alter data retention.

**Tombstones:** Deleting columns or writing explicit `null` values can create tombstones. A bulk migration that repeatedly produces deletes can increase tombstone/read amplification. Avoid unnecessary full-table "wipe and rewrite" patterns.

**Write timestamps:** Cassandra uses timestamps for write conflict resolution. A backfill using an inappropriate timestamp can override more recently updated values. Define a strategy to preserve newer values under concurrent writes rather than simply assuming a re-runnable job is safe.

**Consistency level:** Choose an appropriate consistency level for both application traffic and backfill, based on replication factor and replica availability. A stronger consistency level does not by itself prevent conflicts caused by two writers updating the same cell with different timestamps.

**Partition access:** Even if a migration only adds one column, a job scanning all partitions can impact production workload latency. Tune batching, paging, and rate limits, and watch hot partitions and compaction.

To inspect existing values, CQL provides functions such as `WRITETIME(column)` or `TTL(column)` for supported column types/queries:

~~~sql
SELECT preferred_locale,
       WRITETIME(preferred_locale),
       TTL(preferred_locale)
FROM crm.profiles_by_id
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
~~~

Results must be interpreted according to value semantics and column type; do not infer from `WRITETIME` that the business data source was correct. This is a single-partition diagnostic check, not a whole-table scan/verification mechanism.

## 15. What Should Be Tested Before and After Rollout?

Both **mapping logic** and the **data transition protocol** should be tested. An example matrix:

| Application Version | Schema Version | Expectation |
| --- | --- | --- |
| Old | Old | Existing behavior remains correct (baseline) |
| Old | New column ADDED | Old code still reads/writes familiar columns |
| New compatible | New column ADDED | Reads historical rows with `null` cleanly; writes new column successfully |
| New post-cutover | Backfilled | All key read paths use semantically accurate data |
| Old | Old column DROPPED | **Never deploy this combination** if code still uses the dropped column |
| New post-contract | Old column DROPPED | No entities/queries/jobs reference the old column |

Critical test cases:

- **Old rows missing new column:** `preferred_locale` is `null`, display fallback behaves per policy.
- **Unknown values:** `billing_plan_code` contains an unrecognized code; the system handles it and logs safely.
- **Concurrent writes:** backfill and user update concurrently; new data is not reverted to the old value.
- **Mixed-version deployment:** old app and new app run simultaneously against the expanded schema.
- **Projection:** queries returning read DTOs do not inadvertently overwrite unloaded columns.
- **Interrupted migration:** job resumes from checkpoint without corrupting data.
- **TTL:** migrated data retains the expected TTL/retention.
- **Drop:** scan configs, query sources, scheduled jobs, and dashboards for remaining consumers of the old column.

If new code strictly depends on a new column, integration tests must construct the schema from the actual migration chain. A test that creates the final table directly with `CREATE TABLE` can miss DDL ordering bugs or scenarios where historical tables contain rows missing data.

## 16. Observability and Rollback During Schema Changes

Monitor the following signals throughout the rollout:

| Signal | Why It Helps |
| --- | --- |
| `InvalidQueryException` rate, unknown column/type mismatch errors | Detects application/schema incompatibility |
| Conversion/mapping errors in Spring Data | Detects broken enums, converters, constructors, or null handling |
| Percentage of rows missing the new column | Tracks migration coverage; measure via clear sampling/verification jobs |
| Drift between authoritative source and new column | Detects semantically wrong backfills |
| Cassandra request p95/p99 latency | Detects backfill load or large-column impact |
| Write/read timeouts, retries, compaction, tombstones | Detects cluster operational risks |
| Active application and migration versions | Confirms whether old consumers remain before contract |

**Rollback must be staged.** When a column has only been ADDED, you can turn off a feature flag or roll back new code while leaving the new column harmlessly in the schema. After backfill and once multiple writers have switched, rolling back may require re-syncing data or reading from the old source; plan this ahead of time. Once a column is DROPPED, do not assume running `ADD` with the same name will restore old values. Backups and event logs are only useful if a recovery procedure has been verified.

Define "stop gates" for each phase: if mapping errors spike, backfill error rates exceed thresholds, or p99 exceeds target, halt the rollout and investigate. Do not proceed to `DROP` solely because a migration job reports processing the expected record count.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding a column and assuming all rows have a default | Historical data returns `null` | Meaningful fallback or controlled backfill |
| Using Java primitives for optional columns | Cannot distinguish "unset" from default value | Use wrappers, handle null explicitly |
| Repurposing meaning while keeping column name | Type-valid yet wrong business logic | Add a new domain-named column |
| Dropping while old app versions still run | Old queries/statements fail at runtime | Remove all consumers before DROP |
| Reading a projection then calling `save()` on entity | May overwrite/erase unloaded fields | Read-only DTOs, explicit column UPDATE |
| Altering column type in place out of RDBMS habit | CQL unsupported or incompatible data | New column/table and migration |
| Unthrottled full-table backfill | Timeouts, p99 impact, disk/compaction pressure | Batching, paging, throttling, checkpoints |
| Backfilling from stale snapshot without handling concurrent writes | Overwrites newer values | Define source of truth and write strategy |
| Assuming metadata refresh fixes old queries | Errors persist | Fix CQL/entity and actual schema |
| Treating DROP as immediate physical deletion | Fails security/retention requirements | Dedicated data and backup purge processes |

## 18. Practice Exercises

**Exercise 1 — Added column missing on old rows.** The `profiles_by_id` table just added `preferred_locale`. The API wants to display Vietnamese when no choice exists, whereas reports must distinguish "never chosen" from "explicitly chose Vietnamese." How should you design this?

**Hint:** In the UI, fall back to `vi-VN`; keep the unknown state of the underlying value in reports. Only backfill if the business can confirm actual values. Do not write the fallback into every row solely for display purposes.

**Exercise 2 — Repurposing a column.** Column `customer_tier` stores `gold` for marketing, and the product team wants to use it to gate paid features. Can you rename the getter and use it right away?

**Hint:** No. Create `billing_plan_code` backed by the billing source, add validation rules, and backfill from the authoritative source. Using marketing values as billing plans risks granting unauthorized access.

**Exercise 3 — Failure after DROP.** All new pods are deployed, but an old scheduled export job still runs `SELECT legacy_note FROM ...`. After DROP, the job fails. Which step was missed?

**Hint:** Inventory all consumers outside the HTTP application: jobs, reports, ETL, hand-written queries, and prepared statements. DROP is only safe after every one of them stops using the column.

**Exercise 4 — Backfill overwrite.** A migration reads `preferred_locale` at 10:00, the customer updates it at 10:01, and the migration writes the old result at 10:02. How do you prevent data from reverting to the old value?

**Hint:** Evaluate write timestamps, the authoritative source, rollout ordering, and conditional updates where needed. Backfill must have a strategy to avoid overwriting newer data, not just idempotent retries over the same stale snapshot.

**Exercise 5 — Changing the partition key.** The system adds a requirement to read profiles by region, while the current primary key is only `customer_id`. Can you add a `region` column and call a repository query by `region` for guaranteed performance?

**Hint:** Not automatically. You need to design a table/read model tailored to the new access pattern or evaluate an index option carefully. Adding a column does not change the existing table's partition key.

## 19. Pre-Completion Migration Checklist

- [ ] Accurately identified the **business meaning** of old/new columns and the authoritative data source.
- [ ] Identified all readers/writers: entities, repositories, templates, hand-written CQL, scheduled jobs, ETL, APIs, events, and reports.
- [ ] Executed DDL ADD before new code depends on the new column; verified schema agreement.
- [ ] Updated entity mapping, constructors/converters, nullable wrappers, enums, projections, and queries appropriately.
- [ ] Distinguished display defaults from actually persisted values.
- [ ] Verified write semantics of `null` versus `UNSET`, avoiding overwriting unloaded columns.
- [ ] Backfill includes key scope, throughput limits, checkpoints, retry/backoff, and stale-write prevention.
- [ ] Checked value semantics, TTL, consistency, tombstones, and cluster performance impact.
- [ ] Tested mixed-version rollout against historical data, not only a brand-new schema.
- [ ] Measured migration coverage and drift against the authoritative source.
- [ ] Removed all consumers of old columns before `DROP`; prepared an appropriate rollback plan.
- [ ] Evaluated a new table and data migration strategy if changing partition keys or query patterns.
- [ ] Did not treat DROP as an instant physical purge or something recoverable via ADD.
- [ ] Monitored query errors, mapping errors, latency, timeouts, and metadata/schema during rollout.

**Key takeaway:** Column evolution in Spring Data Cassandra is **data contract** evolution on a distributed system. Expand the schema first, keep the application compatible, migrate data by partition key and authoritative source, switch read/write paths, and only then drop old columns. For changes in business meaning or partition key, favor new column/table models with clear names and access patterns rather than renaming getters or reinterpreting legacy data.
