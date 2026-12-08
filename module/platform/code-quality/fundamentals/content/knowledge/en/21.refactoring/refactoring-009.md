# Controlling Changes to APIs and Persisted Data

A team wants to rename the field `displayName` to `preferredName` because the new name expresses the domain more clearly. In Java code, IDE refactoring might rename it in minutes. However, legacy API consumers still send `displayName`; database records still sit in the `display_name` column; some old application instances have not been replaced yet. If a new version is deployed reading only `preferred_name`, the system may fail to find data, overwrite old values, or break active clients.

This is why **refactoring** must govern **externally observable contracts** and **persisted data**. In the **Refactoring** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on changing internal structure while protecting committed behavior. The topic aligns with the module goal: understanding the properties that determine whether source code is **reliable, understandable, and easy to change**.

**Core principle:** changing internal structure does not grant permission to arbitrarily alter APIs or render old data unreadable. When an external contract must change, that is an **intentional behavior change or migration**, requiring its own compatibility plan and verification evidence.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **pure refactoring**, API changes, and persisted-data migrations.
2. Recognize compatibility dimensions: Java source, binary, HTTP/JSON, data, and multi-version coexistence.
3. Apply the **expand–migrate–contract** technique when renaming fields or storage structures.
4. Design adapters and transitional APIs so legacy callers keep working during migration.
5. Determine rollout ordering, rollback points, and risks when old/new instances read and write concurrently.
6. Write Java/JUnit 5 tests and data checks required before contracting schemas.
7. Build a deployment checklist preventing data loss, semantic drift, and broken public contracts.

## 1. Distinguishing Three Types of Changes

**Pure refactoring** changes internal structure while preserving observable behavior under the contract. For example, extracting customer-name validation from a controller into a value object while keeping the HTTP response identical.

**API changes** impact how consumers invoke and receive outputs: method signatures, endpoint names, JSON fields, error codes, validation conditions, or semantics. Depending on consumer versions, they can be compatible or breaking.

**Persisted-data migrations** alter how existing data is represented or used: renaming columns, splitting tables, converting monetary units, changing date formats, or changing event schemas and persistent cache payloads.

| Change Type | Example | Key Question |
| --- | --- | --- |
| Internal refactoring | Move validation into `PreferredName`. | Does public behavior stay identical? |
| Java API | Add `changePreferredName(...)`, temporarily keep `changeDisplayName(...)`. | Can old callers still compile/run? |
| HTTP/JSON | V2 returns `preferredName` instead of `displayName`. | How are V1 clients still supported? |
| Database | Add column `preferred_name`, later drop `display_name`. | How do old records and old instances read/write? |
| Semantic data change | Convert `amount` from major currency to minor units. | How is old data distinguished and converted accurately? |

A single pull request might touch all three types, yet you should **clarify each contract, each verification step, and rollout order**, rather than calling it all "cleanup rename".

### Affected Boundaries

```mermaid
flowchart LR
    C["HTTP / SDK Client"] --> API["API adapter"]
    API --> APP["Java application service"]
    APP --> REPO["Repository adapter"]
    REPO --> DB[("Persisted data")]
    OLD["Old app instance"] --> DB
    EXT["External consumer"] --> C
```

When code inside APP changes, unit tests may suffice if behavior stays intact. Yet if API, REPO, or DB also change, you must verify **boundaries with independent consumers**. One DB table may be shared concurrently by multiple app versions during rolling deployments; one JSON field may have been relied on by external SDKs for years.

## 2. Compatibility Must Be Defined Precisely

**Compatibility** is not an absolute property of a change. It always ties to **who is consuming**, **which version**, **which environment**, and **which committed behavior**.

| Compatibility Type | Question | Risk Example |
| --- | --- | --- |
| **Source compatibility** | Does old caller source code still compile after library updates? | Deleting or renaming a public method. |
| **Binary compatibility** | Do pre-compiled callers still link/run against the new library? | Changing JVM method descriptors or deleting a method called by old bytecode. |
| **Behavioral compatibility** | For valid old inputs, do outputs, errors, and side effects obey the old contract? | Keeping signature yet turning `null` into an exception or altering money units. |
| **Wire/API compatibility** | Do old consumers still understand HTTP, JSON, gRPC, or events? | Removing JSON fields, changing error codes, or changing enum semantics. |
| **Stored-data compatibility** | Can the new version read old data, and vice versa when needed? | Reading only the new column before data is backfilled. |
| **Deployment compatibility** | Can old and new versions run concurrently during transition? | Old instances write only old column; new instances read only new column. |

**Binary compatibility differs from source compatibility.** A Java library update may allow old source to recompile cleanly while pre-built bytecode fails linkage if required descriptors changed. Keeping overloads with exact old signatures mitigates one risk, yet must be verified against the public API surface and actual release process.

**Semantic contracts matter more than field names.** If `preferredName` is merely a new name for the exact same value, semantics stay intact. If the new name shifts from "full legal name" to "chosen nickname", copying old values may be wrong; business decisions on conversion and missing data are required.

## 3. Running Example: Renaming `displayName` to `preferredName`

Suppose a customer profile application currently has:

```sql
-- PostgreSQL, illustrative legacy schema.
CREATE TABLE customer_profiles (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);
```

The V1 application accepts/returns JSON:

```json
{
  "id": 42,
  "displayName": "Minh Anh"
}
```

New requirement: **rename the concept in code and V2 interface to `preferredName`**, while in this lesson **semantics remain the exact same display name**. Renaming must not lose existing record values and must not break V1 consumers during their support window.

### Example Invariants and Assumptions

1. `id` is a positive customer identifier.
2. Name must not be `null` or whitespace-only; maximum 200 characters per example rules.
3. Names are normalized by stripping leading/trailing whitespace before writing.
4. While V1 API remains supported, `displayName` must reflect **the exact same value** as `preferredName` within the agreed semantics.
5. Records must never lose names due to interleaved old and new deployments.
6. Customer-provided names are protected data; avoid dumping real records into migration logs needlessly.

If existing production data contains names longer than 200 or whitespace-only, **you cannot simply add validation and call it a behavior-preserving refactoring**. You must profile data, identify exceptions, and execute an approved cleanup plan.

## 4. Changing Java APIs Without Immediately Breaking Callers

Instead of deleting the old method, add the clearer new API and have the old method delegate to it.

### Value Object Holding Shared Rules

**`PreferredName.java` (Java 17):**

```java
public record PreferredName(String value) {
    public PreferredName {
        if (value == null) {
            throw new IllegalArgumentException("Name is required");
        }
        value = value.strip();
        if (value.isEmpty() || value.length() > 200) {
            throw new IllegalArgumentException("Invalid preferred name");
        }
    }
}
```

The record constructor normalizes the value and checks the contract; `record` generates accessor `value()`. In internationalized applications, measuring length via `String.length()` counts UTF-16 code units, **not automatically equivalent to user-perceived characters or database bytes**. Length policies must align across Java, API, and DB; this example uses a simple limit to focus on migration.

### Application Port and Dual Signatures

**`ProfileRepository.java`:**

```java
interface ProfileRepository {
    void updatePreferredName(long customerId, String normalizedName);
}
```

**`ProfileService.java`:**

```java
import java.util.Objects;

public final class ProfileService {
    private final ProfileRepository repository;

    public ProfileService(ProfileRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public void changePreferredName(
            long customerId, PreferredName preferredName) {
        if (customerId <= 0) {
            throw new IllegalArgumentException("Invalid customer ID");
        }
        Objects.requireNonNull(preferredName, "preferredName");
        repository.updatePreferredName(
                customerId, preferredName.value());
    }

    /** @deprecated Use changePreferredName instead. */
    @Deprecated(since = "2.0", forRemoval = false)
    public void changeDisplayName(long customerId, String displayName) {
        changePreferredName(customerId, new PreferredName(displayName));
    }
}
```

The old method still exists with the **exact same name and parameter types**, giving legacy callers a migration path. `since = "2.0"` is a placeholder version; real applications must use matching release versions.

This is a **Java API-level adapter**. It does not yet solve data residing in the `display_name` column; repository adapters and DB rollout order must be handled separately.

### JUnit 5 Verifying Old and New Behavior

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ProfileServiceTest {
    static final class FakeRepository implements ProfileRepository {
        final Map<Long, String> names = new HashMap<>();
        int writes;

        @Override
        public void updatePreferredName(long id, String normalizedName) {
            writes++;
            names.put(id, normalizedName);
        }
    }

    @Test
    void newApiNormalizesAndPersistsName() {
        FakeRepository repo = new FakeRepository();
        ProfileService service = new ProfileService(repo);

        service.changePreferredName(
                42L, new PreferredName("  Minh Anh  "));

        assertEquals("Minh Anh", repo.names.get(42L));
        assertEquals(1, repo.writes);
    }

    @Test
    @SuppressWarnings("deprecation")
    void oldApiDelegatesToSameContract() {
        FakeRepository repo = new FakeRepository();
        ProfileService service = new ProfileService(repo);

        service.changeDisplayName(42L, "  Minh Anh  ");

        assertEquals("Minh Anh", repo.names.get(42L));
        assertEquals(1, repo.writes);
    }

    @Test
    void invalidNameFailsBeforeRepositoryWrite() {
        FakeRepository repo = new FakeRepository();
        ProfileService service = new ProfileService(repo);

        assertThrows(IllegalArgumentException.class,
                () -> service.changePreferredName(
                        42L, new PreferredName(" ")));
        assertEquals(0, repo.writes);
    }

    @Test
    void invalidIdFailsBeforeRepositoryWrite() {
        FakeRepository repo = new FakeRepository();
        ProfileService service = new ProfileService(repo);

        assertThrows(IllegalArgumentException.class,
                () -> service.changePreferredName(
                        0L, new PreferredName("Minh Anh")));
        assertEquals(0, repo.writes);
    }
}
```

These tests protect **the service contract**: normalizing names, keeping the legacy path, and not writing on invalid inputs. They **do not verify** whether a pre-compiled JAR still runs against the new library version; add artifact-level compatibility checks if Java APIs are distributed as libraries.

## 5. Changing JSON APIs: Version and Adapt Before Altering External Schemas

If HTTP V1 publishes `displayName`, changing the response field to `preferredName` directly on V1 can break legacy clients. Strict parsers reject unknown fields; even lenient parsers fail to find removed fields.

To illustrate, maintain **two response adapters**:

```java
record ProfileDomain(long id, PreferredName preferredName) {}

record ProfileResponseV1(long id, String displayName) {}
record ProfileResponseV2(long id, String preferredName) {}

final class ProfileResponses {
    static ProfileResponseV1 toV1(ProfileDomain profile) {
        return new ProfileResponseV1(
                profile.id(), profile.preferredName().value());
    }

    static ProfileResponseV2 toV2(ProfileDomain profile) {
        return new ProfileResponseV2(
                profile.id(), profile.preferredName().value());
    }
}
```

Conceptual endpoint example:

```text
GET /api/v1/profiles/42
  → { "id": 42, "displayName": "Minh Anh" }

GET /api/v2/profiles/42
  → { "id": 42, "preferredName": "Minh Anh" }
```

This is an **illustrative contract sketch**, not a full controller. HTTP adapters must still define error codes, authorization, validation, and concrete serialization. Defining a `record` does not guarantee every framework automatically uses those exact field names or exposes V1/V2 without proper configuration.

### When Is a New Endpoint Version Needed?

A new version helps when changing part of a **public contract** that old consumers cannot handle. Yet versioning is not the only option. Transitional approaches include:

- Keeping the old field name on V1 while using the new name internally in the domain.
- Adding the new field in responses if old consumers safely ignore unknown fields and a precedence rule exists for both fields.
- Providing separate V1/V2 adapters with a clear deprecation schedule.

**Avoid returning two potentially conflicting fields** without specifying which is authoritative. For requests containing both `displayName` and `preferredName`, enforce a clear rule: reject if they differ, or accept only one format per API version. Never pick arbitrarily based on parser order.

Do not delete V1 merely because V2 tests are green. Confirm **supported consumers** have migrated to V2 or V1 continues to be served via adapters.

## 6. Why Renaming a DB Column Is a Migration, Not a Simple Rename?

Suppose the DB still has `display_name`. This command:

```sql
-- DO NOT apply directly if old app instances
-- are still reading or writing display_name.
ALTER TABLE customer_profiles
    RENAME COLUMN display_name TO preferred_name;
```

In a single-version environment with scheduled downtime, a rename might work. Yet in a **rolling deployment**, there is a window where old and new versions access the DB concurrently:

- Old instances query `display_name` → fail after rename.
- New instances query `preferred_name` → fail if new code deploys before schema.
- Active transactions may suffer from schema locks, long migrations, or stale connections.

Thus, you must **define the sequence of changes and which versions coexist**, not just SQL syntax.

## 7. Expand–Migrate–Contract for Persisted Data

A common strategy splits changes into phases:

**Expand** — extend the schema without breaking old code.  
**Migrate** — move data and callers onto the new structure and verify results.  
**Contract** — drop old structures only after no consumers depend on them.

```mermaid
flowchart TD
    A["Schema V1: display_name"] --> B["Expand: add nullable preferred_name"]
    B --> C["Transitional app: read old source, write both"]
    C --> D["Retire old writers, backfill/reconcile"]
    D --> E["Switch reads to new source, keep dual-writing"]
    E --> F["Verify old apps/consumers no longer need old column"]
    F --> G["Contract: constrain new column, drop old column"]
```

### Phase A — Backward-Compatible Schema Expansion

**PostgreSQL** SQL example:

```sql
ALTER TABLE customer_profiles
    ADD COLUMN preferred_name VARCHAR(200);
```

The new column initially **allows `NULL`** because existing rows have no value in it yet. Old instances knowing only `display_name` keep running because the old column remains untouched.

**Note:** even an `ALTER TABLE` considered a "simple column add" can acquire metadata locks, interact with active transactions, or impact large tables. Safety depends on DB engine, version, table size, and load; test execution plans/locking in a suitable environment rather than assuming every DDL migration is zero-downtime.

### Phase B — Transitional Code Reads Old, Writes Both

While **old-only writers** (old instances writing only `display_name`) remain alive, keep the old column as the **authoritative read source**. New instances update both columns in the same transaction:

```sql
-- Example update operation inside the new repository adapter.
UPDATE customer_profiles
SET display_name = :name,
    preferred_name = :name
WHERE id = :customer_id;
```

`:name` and `:customer_id` are **illustrative parameter-binding placeholders** for DB access libraries, not literal SQL syntax accepted directly in a PostgreSQL console. In Java JDBC, use `PreparedStatement` with `?` placeholders.

Crucial: **both columns should update atomically within the same transaction**. If updating the old column succeeds while updating the new column fails in another transaction, the system creates inconsistent state.

During this phase:

- Old instances: read/write `display_name`.
- New instances: **read `display_name`**, yet when writing, update both `display_name` and `preferred_name`.
- Do not treat `preferred_name` as the primary read source yet, because old instances can still update only the old column and leave the new value stale.

**Important warning:** this transition assumes all name writes flow through the same DB and application rules. If ETLs, background jobs, triggers, admin scripts, or other services write to the old column, treat them as **old writers** too and plan their migration.

### Phase C — Retire Old Writers and Backfill

After confirming no writers write solely to `display_name`, synchronize historical data to the new column. Example:

```sql
UPDATE customer_profiles
SET preferred_name = display_name
WHERE preferred_name IS DISTINCT FROM display_name;
```

PostgreSQL's `IS DISTINCT FROM` compares `NULL` values safely. The statement is **re-runnable** and skips rows already matching; it is value-idempotent under the assumption both columns must match identically.

However, **do not blindly run one giant `UPDATE` on a huge production table**. It can trigger log/replication lag, row locks, bloat, I/O spikes, or request degradation. Consider:

- Backfilling by **stable ID batches** with rate limiting.
- Monitoring remaining mismatched rows, transaction duration, and replica lag.
- Testing pause/resume recovery after failures.
- Ensuring active writers populate both fields with identical rules.
- Accounting for MVCC, isolation, and locking behavior in the DB engine.

If an old-only writer still runs during backfill, a row can receive an update to `display_name` after backfill passed it, leaving `preferred_name` stale. **Never assume a single backfill pass suffices** while old-only writers remain.

### Phase D — Reconcile and Switch Read Source

Verify consistency:

```sql
SELECT COUNT(*) AS mismatched_rows
FROM customer_profiles
WHERE preferred_name IS DISTINCT FROM display_name;
```

Expected count is **0** after old-only writers are gone and backfill completes, assuming identical name semantics. Check rules for nulls, whitespace, Unicode, and invalid legacy rows discovered during profiling.

Once conditions hold:

- New apps switch to **reading `preferred_name`**.
- While rollback capability to the old version is still desired, continue **writing both**.
- Add metrics/alerts to catch drift between the two columns early.
- Verify V1 endpoints still retrieve accurate names via domain and adapters even as storage shifts.

Switching the read source deserves its own verification gate; never casually bundle it into the same release that drops the old column.

### Phase E — Contract Schema

Once all supported readers/writers/ETLs/jobs have migrated, backfilled, and verified data, enforce constraints:

```sql
ALTER TABLE customer_profiles
    ALTER COLUMN preferred_name SET NOT NULL;
```

Afterward, **in a separate release** and once certain no code needs the old column:

```sql
ALTER TABLE customer_profiles
    DROP COLUMN display_name;
```

This is a **breaking step for old DB binaries/code**. After this step, you cannot assume rollback works by redeploying the old app version: old code querying `display_name` will fail. Recovery requires its own plan—forward-fix, safe schema/data restoration, or rolling back only while the old column still exists.

You do not have to drop the column immediately after switching reads. Keeping the column temporarily is an acceptable cost in exchange for rollback safety or protection for slow-moving consumers.

## 8. Concrete Rollout Schedule and Non-Reversible Steps

| Step | Schema | Permitted App Instances | Name Read Source | Write Behavior |
| --- | --- | --- | --- | --- |
| 0 — Baseline | `display_name` only | V1 | `display_name` | Old column only. |
| 1 — Expand | Both, `preferred_name` nullable | V1 and transitional V2 | Old column | V1 writes old; V2 writes both. |
| 2 — Retire old writers | Both | Transitional V2 | Old column | All supported writers write both. |
| 3 — Backfill and verify | Both, data matched | Transitional V2 | Old column | Write both; reconcile via queries. |
| 4 — Switch reads | Both | Read-new V2 | New column | Keep writing both if rollback needed. |
| 5 — Contract | New column as durable source | Versions not touching old column | New column | New column only. |

**Critical condition:** step 4 is safe only if no instance or tool can update **solely the old column**. If such a writer persists, reading `preferred_name` can return stale values even though both columns initially backfilled cleanly.

In multi-region systems, long-running workers, queue consumers, or hard-to-upgrade instances, never rely solely on "deployment says completed". Verify active versions and **actual writer behavior** via inventory, telemetry, or reconciliation checks.

### Must You Always Dual-Write?

Not every migration fits dual-writing. Some systems choose:

- **Database triggers** syncing both columns (trading off logic in DB, overhead, and harder rollback management).
- **Single write source with compatible read views/adapters**.
- **Maintenance window swap** if downtime is allowed and consumers are few.
- **Event/versioned projections** when data spans multiple stores.

Choose based on scale and contracts. Dual-writing to **two independent systems** cannot be assumed atomic like updating two columns in one DB transaction; it requires idempotency, outbox, retries, reconciliation, or other consistency mechanisms.

## 9. Harder Cases: When Data Semantics Also Change

Renaming a field with identical semantics is relatively simple. Yet many migrations **lack a universally valid transformation for every row**.

### Splitting One Field Into Multiple Fields

Example legacy data:

```text
full_name = "Nguyen Thi Minh Anh"
```

You want `given_name` and `family_name`. You cannot always split accurately by whitespace alone: naming structures vary by language, culture, and user input. `split(" ")` can corrupt data without throwing an exception.

Options include:

1. Keep `full_name` for display during transition.
2. Add new fields as **nullable** or flagged `unverified`.
3. Populate new fields only from trusted sources or user confirmation.
4. Design UI/APIs to prompt for missing details when required.
5. Never drop old data before conversion rules and reconciliation finish.

### Changing Monetary Units

An integer `price` column without explicit units can be interpreted differently across versions. When migrating from major units to minor currency units, determine:

- Which columns/fields hold old vs. new units?
- Does the conversion/rounding formula **lose information**?
- Are converted rows tagged with a version?
- How do you prevent applying conversion **twice** on job retries?
- Can old app instances still read it?

For example, a multi-currency system cannot assume every value is "cents". Units and math rules must be captured in schemas, domain types, and API contracts, not inferred from a generic field name.

### Persistent Data Is More Than SQL Tables

These artifacts also need compatibility plans:

| Storage | Error-Prone Changes | Mechanisms to Consider |
| --- | --- | --- |
| Relational DB | Changing columns, constraints, enums, indexes. | Phased migrations, backfills, reconciliation, rollback plans. |
| JSON in DB / files | Renaming fields or formats. | Versioning, decoders supporting old schemas, idempotent migrators. |
| Event logs / message queues | Consumers replaying old events with new schemas. | Event versioning, schema compatibility, upcasters where suitable. |
| Persistent caches | Changing keys, structures, or TTLs. | Namespace/version keys, controlled invalidation, cache-miss checks. |
| Search indexes / read models | New mappings differing from source documents. | Reindex with diff checks, repeatable rebuilds. |
| Backups / snapshots | Snapshots using old schemas. | Test restore/migration from real backups in isolated environments. |

Especially with event replay, new app versions must handle **events already emitted in the past** or provide clear upcasting. Updating only the current producer does not erase old events.

## 10. Safe Repeatability, Transactions, and Mid-Run Failures

Migrations can halt due to lost connections, process crashes, or timeouts. If every retry duplicates records or transforms data a second time, a routine operational glitch becomes severe data corruption.

### Properties a Backfill Job Needs

- **Resumable:** uses stable keys or cursors and tracks progress properly.
- **Safely re-runnable:** the same row is never wrongly transformed twice.
- **No lost updates:** interacts cleanly with concurrent live writers.
- **Bounded impact:** small batches, timeouts, and reasonable I/O budgets.
- **Observable:** reports total rows, remaining rows, errors, drifted rows, and throughput.
- **Exception handling:** invalid rows are categorized rather than silently dropped.

For example, a column-rename backfill `SET preferred_name = display_name` is relatively easy to re-run **when semantics match and all writers already dual-write**. Yet if a migration "adds 10 to balances" or "multiplies by 100 to convert units", re-running the same statement corrupts data. That requires version states or explicit conversion guards, not just a repeated `UPDATE`.

### Reconciliation Metrics

For same-semantics renames, useful checks include:

```sql
-- Rows still missing data in the new column.
SELECT COUNT(*)
FROM customer_profiles
WHERE preferred_name IS NULL;

-- Rows mismatched after all writers dual-write.
SELECT COUNT(*)
FROM customer_profiles
WHERE preferred_name IS DISTINCT FROM display_name;
```

A count of 0 **does not prove all apps use the new API**. It only confirms data state at query time. Supplement with caller, writer, deployment, and end-to-end checks.

### Backups Are Necessary, Yet Insufficient Alone

Before potentially lossy migrations, ensure backup/recovery aligns with system RPO/RTO. However, "having backups" does not substitute for **rehearsing restores** and knowing which new writes would be lost if rolling back after live traffic continued.

## 11. Multi-Layer Migration Testing

Unit tests on `PreferredName` verify validation, yet they do not know whether old and new DB columns match. Layer your evidence.

| Verification Layer | Expectation | How to Test |
| --- | --- | --- |
| **Domain/unit** | Non-empty normalized name, old Java API callable. | JUnit 5 with fake repository. |
| **HTTP contract** | V1 still returns `displayName`, V2 returns `preferredName`; errors/permissions unchanged unexpectedly. | Contract tests or HTTP integration tests. |
| **Repository** | On write, both columns update atomically during transition. | Integration tests on the same DB engine deployed in production. |
| **Migration DDL** | New schema applies cleanly over old schema with realistic data shapes. | Migration test starting from prior schema in isolated DB. |
| **Backfill** | Old rows convert accurately, re-runs stay safe, invalid rows handled. | Representative fixtures, idempotency tests, stop/resume tests. |
| **Mixed-version** | Coexisting V1/V2 never lose names; read switch is safe. | Mixed deployment tests, read/write reconciliation. |
| **Operational** | Migration stays within lock, latency, and replication-lag budgets. | Load/rehearsal tests and DB monitoring. |
| **Rollback/forward-fix** | Recovery plan works at each phase. | Rehearsal on isolated snapshot with concurrent writes. |

### Testing Both API Versions Expose Consistent Data

A pure Java test can confirm both response adapters map from the same domain model:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ProfileResponsesTest {
    @Test
    void v1AndV2ExposeSameNameSemantics() {
        ProfileDomain domain = new ProfileDomain(
                42L, new PreferredName("  Minh Anh  "));

        ProfileResponseV1 v1 = ProfileResponses.toV1(domain);
        ProfileResponseV2 v2 = ProfileResponses.toV2(domain);

        assertEquals(42L, v1.id());
        assertEquals(42L, v2.id());
        assertEquals("Minh Anh", v1.displayName());
        assertEquals("Minh Anh", v2.preferredName());
    }
}
```

This test proves **mapping inside Java**, not that real JSON frameworks serialize properly, endpoints route right, or DB migration finished. Real HTTP/JSON integration tests remain necessary when external consumers rely on that contract.

### Mixed-Version Scenarios to Test Before Rollout

```text
Given DB has both display_name and preferred_name
And   V1 writer is active, transitional V2 reads old column
When  V1 updates customer 42's name to "An"
Then  V2 reads "An" from the old column
And   temporary divergence of preferred_name from display_name
      is not yet treated as final data

Given no V1 writers remain, V2 dual-write is active
And   backfill is complete
When  checking all records
Then  preferred_name == display_name
And   V2 switching reads to the new column produces identical results
```

This is a **verification scenario per transition design**, not syntax of a specific framework. Accepting temporary drift while V1 writers exist **must never carry over into later phases** without reconciliation.

### Sample Datasets Must Include Tough Cases

- Names with leading/trailing whitespace and Unicode characters.
- Values near length limits, empty strings, and unusual legacy data.
- Customers never updated after the new column was added.
- Rows continuously updated while migration runs.
- Rows migrated before job crash; then re-run.
- Tenants/regions with distinct policies if supported.

Testing only one freshly created `"Alice"` row in the new schema never proves the migration handles real legacy data.

## 12. Never Change Contracts via Silent Refactoring

Some edits look like code cleanup yet actually change what callers observe:

| Seemingly Small Edit | Risk of Behavior Change |
| --- | --- |
| Changing `int` to `long` in Java signature. | Method descriptor changes; pre-compiled binary callers may fail to link. |
| Renaming a required JSON field. | Old clients fail parsing or lose data. |
| Replacing `null` with empty string. | Breaks clients distinguishing "unknown" from "present value". |
| Changing timezone or date format. | Same string can represent a different instant. |
| Changing monetary representation constants. | Can misinterpret units on all historical records. |
| Adding new validation onto legacy data. | Existing records may fail to load or update. |
| Converting synchronous actions to events. | Completion timing, errors, and ordering change. |
| Changing fallback logic on upstream errors. | Observable values or side effects may differ. |

For every change, decide: **behavior-preserving refactoring**, **confirmed bug fix**, or **approved contract change**? All three labels can ship in one release, yet each must be reviewed and tested distinctly so consumers are never surprised.

## 13. Phase-by-Phase Rollback Conditions

Rollback does not mean "redeploy old artifact" in every situation. Old versions may fail to understand data written by new versions, dropped schemas, or newly structured events.

| Phase | Reversibility | Condition |
| --- | --- | --- |
| Added nullable column only. | Usually easier. | Old code ignores new column; DDL compatibility verified. |
| V2 dual-write, old column intact. | Can roll back to V1 under old contract. | V2 keeps `display_name` complete without writing values V1 cannot parse. |
| Backfilled, old column not yet dropped. | Usually still has a rollback path. | Old values remain valid and read/write rules do not conflict. |
| Changed data semantics. | Harder, possibly irreversible. | Requires viable reverse migration or forward-fix. |
| Dropped old column. | Cannot simply run old V1 binary. | Requires schema/data recovery process or deploying a new forward-fix. |

Even with both columns intact, rollback can be unsafe if V2 starts writing **new values V1 cannot represent**. This example intentionally preserves identical name semantics to minimize risk; real domain shifts require deeper compatibility planning.

### Identify the "Point of No Return" Before Release

Before the contract phase, verify:

1. Old readers/writers, background jobs, and direct DB consumers have zero remaining dependencies.
2. Data is migrated and reconciled; zero unresolved failed rows remain.
3. New instances run stably against the new column.
4. A rehearsed recovery/forward-fix plan exists for the live system.
5. Data and application owners approved the timing to drop the old structure.

A **re-runnable** migration is not automatically **reversible**. Distinguish idempotency from reversibility.

## 14. Process for Controlling API and Data Changes

### Step 1 — Document Scope and Sources of Truth

Inventory **API consumers** (Java callers, HTTP clients, event consumers) and **data readers/writers** (apps, jobs, ETLs, scripts, reporting systems). Never conclude a column is unused simply because references vanished in one repository.

### Step 2 — Define Before/After Contracts

Record:

- Old and new shapes of Java methods/HTTP payloads/DB schemas.
- Values with identical semantics vs. values needing conversion.
- Cases for `null`, empty values, historical data, and invalid values.
- Behavior when old/new versions run concurrently.
- Retention duration for legacy APIs and retirement criteria.

### Step 3 — Choose a Valid Rollout Sequence

Break into **expand**, **migration**, and **contract**. For zero-downtime systems, test all relevant upgrade/rollback sequences. For smaller systems with maintenance windows, simpler procedures must still verify data and recovery.

### Step 4 — Build Evidence Before Changing

Add baseline behavioral tests and consumer contract tests. Test migrations starting from **old schemas populated with data**, not only fresh empty DBs. Assess real-data fit via controlled statistics without copying sensitive data into tests.

### Step 5 — Deploy and Monitor Phase by Phase

Each phase needs transition gates:

- Expand complete, old binaries still running cleanly.
- Transitional V2 live, new writers dual-writing.
- Old-only writers gone; backfill allowed to conclude.
- Reconciliation clean, new column eligible as read source.
- Consumers free of old dependencies; contract phase permitted.

### Step 6 — Deliberately Clean Up Compatibility Shims

After the support window, remove legacy Java overloads, V1 endpoints, or old DB columns **if relevant consumers actually migrated**. You do not need to drop all three on the same day; each breaking cleanup needs its own checks and rollback readiness.

## 15. Pull Request and Deployment Checklist

| Verification Question | Minimum Evidence Needed |
| --- | --- |
| Is this refactoring or a behavior change? | Before/after contracts and change decision. |
| Do old Java callers still work? | Signature/source tests; binary compatibility if published as library. |
| Can old HTTP clients still read responses? | Contract tests per supported version. |
| Is old data still readable? | Schema upgrade tests from old schema snapshots/fixtures. |
| Can two app versions coexist safely? | Mixed-version tests and read/write matrix. |
| Is the migration safely re-runnable? | Idempotency/restart tests and checkpoints. |
| Is there risk of overwriting data? | Authoritative source defined per phase; old writers audited. |
| Was unusual legacy data inspected? | Summary stats, exception cases, handling policy. |
| Is production impact bounded? | Batching, lock/lag/latency limits, alerts, stop triggers. |
| Can each phase roll back? | Plan and rehearsal; point of no return identified. |
| Does anyone still depend on old schema? | Inventory of consumers, background jobs, ETLs, dashboards, owners. |
| Are removal criteria clear for old fields/columns? | Contract phase criteria, review date, approver. |

If a cell lacks an answer, work does not automatically halt; yet recognize it as an **uncontrolled risk** and weigh whether proceeding with a breaking step is safe.

## 16. Common Mistakes

**"IDE rename succeeded, so the change is safe."** IDEs only update references they understand; JSON fields, pre-built libraries, SQL scripts, reports, and external services may still depend on old names.

**"Schema migration passed on an empty DB, so we're good."** Production DBs have data, nulls, schema history, and active writers. Test upgrading from realistic populated schemas.

**"Adding the new column and dropping the old one in one migration saves effort."** Rolling deploys will crash old instances. Split expand–migrate–contract when continuous availability is required.

**"Dual-writing means both columns always match."** Old-only writers can update the old column alone; rows can drift until old writers retire and backfill/reconciliation finish.

**"One backfill pass suffices without checking."** Jobs can abort, skip rows, or race live writers; use idempotency, drift counts, and progress tracking.

**"Same column type means data transfers accurately."** Matching types do not prove matching semantics; confirm units, formats, missing cases, and conversion rules.

**"V2 endpoint is live, so V1 can be deleted."** Consumers may not have upgraded yet. Enforce support policies, telemetry, and deprecation schedules.

**"We have backups, so we can roll back anytime."** Restoring snapshots can lose recent writes; emitted events/new schemas may require forward-fixing instead of reverting binaries.

**"One SQL statement in a transaction never hurts production."** DDLs, massive updates, and index builds can lock tables or overload I/O. Evaluate per engine and live load.

**"Refactoring needs no business tests since it's just a rename."** Adapters can mis-map fields, new normalization can reject legacy data, and rollout order can cause lost updates.

## 17. Self-Check Questions

**Question 1.** Why can renaming `display_name` to `preferred_name` with a single `RENAME COLUMN` fail during a rolling deployment?

*Hint:* Old instances still query the old column name while new instances require the new name. You need a schema phase compatible with both versions or a controlled downtime window.

**Question 2.** During the phase where V1 writes `display_name` and V2 writes both, which column should V2 prefer reading per the example plan?

*Hint:* Read the old column until certain no old-only writers remain. Reading the new column too early can return stale data after a V1 update.

**Question 3.** `UPDATE preferred_name = display_name` finished and mismatched rows equal 0. Can the old column be dropped immediately?

*Hint:* Not enough. Confirm zero remaining readers/writers/jobs depend on it, all deployed instances use the new column, and a recovery plan exists past the breaking step.

**Question 4.** Keeping a Java overload with the old signature while changing semantics from "display name" to "legal name"—is that compatible?

*Hint:* Not by default. Source/binary signatures may match, yet the behavioral contract changed and can break callers.

**Question 5.** Why should you avoid splitting `full_name` into `given_name` and `family_name` solely on whitespace?

*Hint:* Names follow diverse cultural conventions and lack a single universal split rule. You need business rules, verified data, or an explicit unverified transition state.

**Question 6.** A job converting money units by multiplying by 100 reruns after crashing. What is the risk?

*Hint:* The same rows may be multiplied a second time. You need version/state markers or guards guaranteeing each row converts once per contract.

**Question 7.** Why is `ProfileResponsesTest` insufficient to prove HTTP V1 works properly?

*Hint:* It only tests Java mapping; serialization, routing, status codes, authorization, and real data at the HTTP boundary still need verification.

**Question 8.** After dropping the old column, the old app version fails to run. Can you roll back simply by redeploying the old artifact?

*Hint:* No. The schema broke the old binary's contract. You need a forward-fix or a separately verified schema/data recovery process.

## Key Takeaways

- **True refactoring preserves committed behavior**; changes to Java APIs, HTTP schemas, or persistent data may be migrations needing separate management.
- **Compatibility spans many layers:** source, binary, wire, stored data, semantics, and multi-version coexistence.
- **Expand–migrate–contract** enables phased change: expand first, migrate and reconcile, and contract only after legacy consumers move.
- **Always state the authoritative data source per phase.** Dual-writing cannot rescue stale reads if old writers still update only the old column.
- **Backfills must be safely re-runnable, observable, and safely stoppable**, especially over live data receiving writes.
- **Rollback has phase-dependent limits**; a safely repeatable migration is not automatically reversible.
- **Evidence must cross multiple layers**: unit, HTTP contract, repository, schema migration, mixed-version, load/operational, and restore/forward-fix rehearsals.

**Question before changing APIs or schemas:** "At every point during rollout, which versions still read/write which data, which contracts must continue holding, and what evidence lets us remove old compatibility shims without losing data or breaking consumers?"
