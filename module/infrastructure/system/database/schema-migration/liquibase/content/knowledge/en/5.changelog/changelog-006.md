# Managing `logicalFilePath` When Moving or Renaming Files

In Liquibase, moving a changelog from a `changes/` folder to `archive/`, renaming a file, or reorganizing an `include` tree can alter the **changeset identifier** even when the SQL content has not changed. If Liquibase fails to recognize a changeset that has already been deployed, it may attempt to re-run `createTable`, `addColumn`, or `insert` operations, causing errors or duplicate data. The `logicalFilePath` attribute solves this problem by keeping a **stable identifier path** while allowing the file's physical path to change.

This lesson belongs to the **Changelog** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. Within the goal of managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history, `logicalFilePath` is a mechanism for preserving historical continuity when reorganizing source code. It is also essential knowledge for verifying migrations, designing rollbacks, coordinating across development, staging, and production, and operating with Spring Boot or CI/CD.

## 1. Core Problem: The Path Is Also Part of Identity

Liquibase normally identifies a changeset by a triplet:

| Component | Example | Meaning |
|---|---|---|
| `id` | `001-create-customer` | Changeset identifier chosen by the author. |
| `author` | `db-team` | Author name or owning team. |
| Changelog identifier path | `db/changelog/changes/001-customer.xml` | Value Liquibase uses to distinguish changesets that share the same `id` and `author` across different changelogs. |

When a changeset succeeds, Liquibase records these values in `DATABASECHANGELOG`, typically in the `ID`, `AUTHOR`, and `FILENAME` columns, along with `DATEEXECUTED`, `EXECTYPE`, `MD5SUM`, and other metadata. On the next `update`, Liquibase uses the triplet to match against history. A changeset that already ran under the old identifier is skipped under normal execution rules; an identifier absent from history may be treated as unexecuted.

Suppose the application initially referenced the file:

```text
db/changelog/changes/001-customer.xml
```

In a deployed database, history holds an illustrative record:

| ID | AUTHOR | FILENAME | EXECTYPE |
|---|---|---|---|
| `001-create-customer` | `db-team` | `db/changelog/changes/001-customer.xml` | `EXECUTED` |

Later, the team moves the file to:

```text
db/changelog/archive/001-customer.xml
```

If Liquibase uses the new path as the identifier, it searches for the triplet `001-create-customer`, `db-team`, `db/changelog/archive/001-customer.xml` and **does not find** a matching row. The file may be treated as a new changeset. For instance, a `createTable customer` operation may run again and fail because the table already exists. Worse, a data insert without a unique constraint can re-insert duplicate rows silently without raising an error.

`logicalFilePath` allows declaring that the file resides at the new path while still carrying the old identifier name:

```text
Current physical path: db/changelog/archive/001-customer.xml
Identifier path:       db/changelog/changes/001-customer.xml
```

Because `id`, `author`, and the identifier path still match history, Liquibase recognizes the already-deployed changeset.

> **Important distinction:** `logicalFilePath` only changes the **logical identifier** Liquibase uses for the changeset. It does not physically move files on disk, does not change the path needed in `include`, does not alter SQL statements, and does not automatically migrate existing rows in `DATABASECHANGELOG`.

## 2. Two Path Types That Must Be Managed Independently

| Concept | What Is It Used For? | What Happens When It Changes? |
|---|---|---|
| **Physical path** | Locating and reading the XML, YAML, JSON, or formatted SQL file in the repository/classpath. | You must update `include`, `includeAll`, classpath, or the root changelog path accordingly. |
| **Logical file path** | Forming the `FILENAME` component in the changeset identity triplet. | If it differs from prior history, Liquibase may identify the changeset as an undeployed item. |

Both paths may match when a changelog is first created. They can diverge after moving or renaming files. In a stable project, the logical path should be treated as a **durable identity**, whereas physical location may shift with source organization.

### 2.1. Why Not Rely Solely on `id` and `author`?

Many teams use identifiers such as `001`, `002`, or `create-table` across different files. If Liquibase checked only `id` and `author`, two changesets in separate changelogs could collide. Adding the identifier path lets Liquibase distinguish them. Consequently, changing the identifier path has real impact on deployment history.

### 2.2. Why Can Checksums Not Solve a Path Change?

Checksums verify the content of an already-recorded changeset; the identity triplet locates which changeset was recorded. If the triplet fails to match, keeping identical SQL or checksums does not tell Liquibase this is the old changeset. Commands like `clearCheckSums` and settings like `validCheckSum` serve specific checksum purposes and **are not replacements for `logicalFilePath` when file identifiers change**.

A visual view:

```mermaid
flowchart TD
    A[Read changeset from new changelog] --> B[Extract id, author, and logical file path]
    B --> C{Triplet in DATABASECHANGELOG?}
    C -->|No| D[Evaluated as unrecorded changeset]
    C -->|Yes| E[Compare checksum and re-run attributes]
    E -->|No re-run needed| F[Skip per history]
    E -->|Valid runAlways or runOnChange| G[Consider re-execution]
    E -->|Invalid checksum| H[Report validation error]
```

This diagram shows the identity decision flow; Liquibase also applies context, label, DBMS, preconditions, and other rules. Changesets intentionally using `runAlways` or `runOnChange` must be checked separately because they can re-run even when identity has not changed.

## 3. Safe Process for Moving a Deployed Changelog

The running example uses an XML file previously located at `db/changelog/changes/001-customer.xml`, later moved to `db/changelog/archive/001-customer.xml`. Assume we have verified that `FILENAME` stored across active databases is indeed the old path.

### Step 1: Confirm the Recorded Identity in the Database

Read existing history with a read-only query:

```sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
WHERE ID = '001-create-customer'
  AND AUTHOR = 'db-team';
```

Record the **exact literal** value of `FILENAME`. This is the value that must be preserved. Do not guess it by glancing at the file location in an IDE, because classpath loading, working directory, or `relativeToChangelogFile` can affect the path Liquibase stored. Check across every database requiring compatibility; filesystem paths do not always match `FILENAME` in history.

### Step 2: Move the File and Update the Include Path

Assume the root changelog is `db/changelog/master.xml` with relative includes. Before moving:

```xml
<include file="changes/001-customer.xml" relativeToChangelogFile="true"/>
```

After moving the file into `archive/`, update **the path used to load the file** to:

```xml
<include file="archive/001-customer.xml" relativeToChangelogFile="true"/>
```

`relativeToChangelogFile="true"` indicates the include path resolves relative to the changelog containing the declaration. Even after updating the include, you must preserve the old identifier path with `logicalFilePath` inside the moved file.

### Step 3: Declare logicalFilePath Using the Old Historical Path

In the XML file **at the new location** `db/changelog/archive/001-customer.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd"
    logicalFilePath="db/changelog/changes/001-customer.xml">

    <changeSet id="001-create-customer" author="db-team">
        <createTable tableName="customer_record">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="display_name" type="VARCHAR(120)"/>
        </createTable>
    </changeSet>

</databaseChangeLog>
```

In this example:

- `archive/001-customer.xml` is where Liquibase **reads the file** via `include`.
- `logicalFilePath="db/changelog/changes/001-customer.xml"` is the value Liquibase uses as the **identifier path** for the changeset.
- `id="001-create-customer"` and `author="db-team"` remain unchanged.
- Already-executed changes keep their exact content; do not modify them just because the folder changed.

If the project uses YAML, JSON, or formatted SQL, the concept is identical, though attribute placement must follow the respective syntax and Liquibase version. The example below illustrates declaring `logicalFilePath` at the changeset level in a YAML changelog when the version in use supports this syntax:

```yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-email
      author: db-team
      logicalFilePath: db/changelog/changes/002-customer.yaml
      changes:
        - addColumn:
            tableName: customer_record
            columns:
              - column:
                  name: email
                  type: VARCHAR(255)
```

The `logicalFilePath` value in the YAML example is only valid if it reflects the path previously recorded by Liquibase for that specific changeset. The examples use different IDs to illustrate syntax rather than forming a migration sequence to run directly. Run `validate` using the project's pinned Liquibase version to confirm the attribute is supported at that level.

### Step 4: Verify Before Deploying

After moving, run with the exact Liquibase version, JDBC driver, and extensions of the target environment:

```bash
liquibase --changelog-file=db/changelog/master.xml validate
liquibase --changelog-file=db/changelog/master.xml status --verbose
liquibase --changelog-file=db/changelog/master.xml update-sql
```

This illustrates modern CLI syntax; some Liquibase versions use slightly different command names or flags. Supply connection details and credentials from current configuration/secrets. On a fully deployed database with no truly new changesets, `status` must not suddenly list old changesets merely because they moved. The SQL review output must also not contain table creation, column additions, or data changes from old changesets again.

If an old changeset shows up as unexecuted, **stop**, inspect `ID`, `AUTHOR`, `FILENAME`, and how `logicalFilePath` was applied before running `update`. Never test `update` on production just to see if it errors out.

### Step 5: Test Against Two Database States

Test against both a database with existing history and a fresh database:

| Test Database | Expectation |
|---|---|
| **Database with prior migrations executed** | Liquibase recognizes the changesets in `DATABASECHANGELOG` and does not re-execute normal changes. |
| **Fresh database, empty history** | Liquibase runs changesets in valid order; new records use the declared logical identifier. |
| **Database with partial migration history** | Already-executed changesets are skipped; genuinely pending changesets are selected properly per the changelog. |

After testing, inspect history again. Properly renaming or moving a file does not generate a second `EXECUTED` entry for an already-completed changeset. For changesets intentionally configured to re-run (`runAlways`, `runOnChange`), evaluate results under their specific execution policy.

## 4. Choosing the Declaration Scope for `logicalFilePath`

Where `logicalFilePath` can be set may depend on the Liquibase version and changelog format. Generally there are two ways of thinking: **one identifier for the entire changelog file**, or **a separate identifier per changeset**. Settings on `include`/`includeAll` must also be checked against version-specific documentation, because logical path propagation and inheritance have evolved across releases.

### 4.1. Changelog Level: Suitable When Moving an Entire File

When simply moving `001-customer.xml` while keeping all changesets inside it intact, setting `logicalFilePath` on the `databaseChangeLog` declaration is usually simplest. Changesets in the file continue carrying the same old identifier path. Ensure the file previously had a single uniform identifier path.

Example matching scenario:

```text
Before:  db/changelog/changes/001-customer.xml
After:   db/changelog/archive/001-customer.xml
Logical: db/changelog/changes/001-customer.xml
```

### 4.2. Changeset Level: Useful When Splitting or Merging Files

When consolidating changesets from different files into one file, each changeset may need to preserve a different `FILENAME` value. If your Liquibase version supports `logicalFilePath` at the changeset level, you can set individual values per changeset matching historical records. If your version does not support it or configuration gets hard to manage, keeping small changelog files with their own `logicalFilePath` and including them is often easier to verify.

Example of two changesets from two old files:

| Changeset | Logical Path to Preserve |
|---|---|
| `create-customer` in `changes/customer.xml` | `db/changelog/changes/customer.xml` |
| `create-order` in `changes/order.xml` | `db/changelog/changes/order.xml` |

Do not assign one new `logicalFilePath` to both if doing so alters identifiers recorded previously. Conversely, do not casually share one logical path across multiple files if they contain overlapping `id`/`author` pairs, as that risks identity collisions.

### 4.3. Avoid Overly Broad Scope

A master changelog may contain dozens of `include` and `includeAll` directives. Setting `logicalFilePath` too high in the hierarchy or configuring inheritance without understanding version behavior can accidentally alter identities for many changesets. Only use broad scope after thoroughly verifying how Liquibase propagates the attribute down to child changelogs.

With `includeAll`, adding, removing, or renaming files can also affect load order. Verify both **execution order** and **identifier paths**. `logicalFilePath` does not preserve order when filenames or include structures change; those are two separate responsibilities.

## 5. Renaming, Moving, and Repository Reorganization Scenarios

| Scenario | Action to Control |
|---|---|
| Renaming an already-executed changelog | Update include or entry point; set `logicalFilePath` to the old `FILENAME`. |
| Moving a file to another folder | Update file load path; keep old logical identity intact. |
| Moving an entire changelog directory | Check every affected `FILENAME`; preserve individual identities for deployed files. |
| Splitting one file into multiple files | Preserve each changeset's identity; consider changeset-level attributes or keeping wrapper includes. |
| Merging multiple old files | Avoid assigning one logical path to all changesets if old history has different `FILENAME` values. |
| Moving from filesystem to classpath/JAR | Verify new resource path and keep logical path matching old history. |
| Switching from `include` to `includeAll` | Check ordering, filtering rules, and identity of every changeset. |
| Renaming or moving a *never-executed changelog* | May pick a new logical path before first deployment, provided it stays consistent across environments. |

A helpful rule is **choosing the logical identifier before the first run and keeping it stable from then on**. If you know upfront that a file will move frequently, the team can assign a fixed logical path right when creating the changelog. This value acts as a conventional identifier path and does not necessarily have to point to a file on disk.

## 6. Maintaining Consistency Across Environments

A commit may deploy to development first, staging next, and production last. During that window, one environment may have executed a changeset from the old path while another deploys for the first time from the new path. Every environment must observe **the same logical identity** for the same changeset.

### 6.1. Pre-Move Verification Matrix

| Check | Development | Staging | Production |
|---|---|---|---|
| `ID`/`AUTHOR` record already exists? | Check | Check | Check |
| What is the old `FILENAME`? | Record verbatim | Record verbatim | Record verbatim |
| New changelog loads cleanly? | `validate` | `validate` | `validate` before update |
| Are old changesets flagged as new? | `status`/SQL review | `status`/SQL review | `status`/SQL review |
| Post-update metadata accurate? | Query history | Query history | Query history |

If all three environments recorded the same old `FILENAME`, a single `logicalFilePath` preserving that exact value serves the entire pipeline. On an empty database, Liquibase records that logical identifier when the changeset executes for the first time.

### 6.2. When History Already Differs Across Environments

Situations can arise where the same changeset was recorded under different `FILENAME` values due to earlier path changes. A single `logicalFilePath` value usually cannot simultaneously match divergent records. In such cases, investigate each environment's history, verify the actual schema, and plan a verified identity-reconciliation step.

Never casually edit `DATABASECHANGELOG` directly or mass-apply `MARK_RAN`/`changelogSync` to force all environments to look alike. Such actions alter deployment evidence and can mask out-of-sync schemas. If an organization decides to intervene in metadata, require backups, approvals, a recovery plan, and a way to verify every changeset against database state.

## 7. Interaction with Preconditions, Checksums, `runOnChange`, and Rollback

`logicalFilePath` solves **identification**; other changeset attributes retain their own responsibilities:

| Mechanism | Relationship with `logicalFilePath` |
|---|---|
| `preConditions` | Checks conditions before execution; does not prove a changeset previously ran under an old filename. |
| `MD5SUM`/checksum | Detects definition changes in recorded changesets; does not replace the identity triplet. |
| `runOnChange` | May re-run when content changes per Liquibase rules; keeping logical path ties re-runs to the old changeset record. |
| `runAlways` | May run on every qualifying update; absence from the new-changesets list does not guarantee it won't run. |
| `rollback` | Needs to match the exact executed changeset and corresponding rollback definition; preserving identity keeps changelog-to-history mapping consistent. |
| `clearCheckSums` | Operates on stored checksums; does not alter `FILENAME` in history. |
| `changelogSync` | Records changesets without executing changes; requires schema verification and must not be used for routine path fixes. |

In particular, **a table-exists precondition is not a fallback substitute for logical path**. For instance, if Liquibase sees an old changeset as new and a precondition chooses `MARK_RAN` upon seeing the table already exists, history gains a second identifier for the same operation. The schema may look fine at that moment, yet future auditing and rollbacks become complicated.

Similarly, rollback does not simply look for any reversible SQL statement. Liquibase relies on history and the current changelog to determine which changeset to roll back. If identity shifts due to moving files, that matching can break. Before moving a file with critical rollbacks, test both the forward update path and the rollback path on a test database.

## 8. Integration with Spring Boot, CLI, and CI/CD

In Spring Boot, changelogs are typically loaded from the classpath, for example:

```yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/master.xml
    enabled: true
```

When moving a child changelog, update the include path in master and ensure the new file is present inside the packaged artifact. `logicalFilePath` preserves historical identity, yet **does not help Liquibase find a file missing from the JAR**. If you move the root changelog itself, also update `spring.liquibase.change-log` to point to its new physical location.

With the CLI or Maven/Gradle plugins, note that working directory, resource paths, and classpath can differ from the application runtime. When running the same changelog through both mechanisms, inspect actual `FILENAME` values to avoid having the application and pipeline recognize the same changeset under two different paths.

When changing file layout, a CI/CD workflow should:

1. Use the exact pinned Liquibase version, JDBC driver, and extensions.
2. Read `DATABASECHANGELOG` from the test environment to list old `FILENAME` values that must be preserved.
3. Move files and update resource load paths.
4. Add `logicalFilePath` at the appropriate scope without altering deployed changeset contents.
5. Run `validate`, `status`, and SQL preview to catch unexpected changesets.
6. Test upgrading on a database copy with real history, then test building a fresh database.
7. Cross-check `DATABASECHANGELOG` before and after, especially `ID`, `AUTHOR`, `FILENAME`, `EXECTYPE`, and `MD5SUM`.
8. Release the exact verified commit and artifact; monitor logs on the next `update`.

If multiple Spring Boot instances boot concurrently, `DATABASECHANGELOGLOCK` prevents concurrent migrations in the same database, though it does not fix identity mistakes. Therefore, logical path changes must be verified before rolling out across multiple instances.

## 9. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `status` re-lists already-executed changesets | Identity triplet mismatch, especially `FILENAME`. | Cross-check history and `logicalFilePath` value. |
| `update` tries to create an existing table | Old changeset recognized as new after path change. | Stop deployment, fix identity, and re-review SQL. |
| Error: changelog not found | `include`/classpath still points to old physical path. | Update file load path; `logicalFilePath` does not fix this. |
| Only one environment treats changeset as new | Environments recorded different historical `FILENAME` values. | Inspect each database and plan appropriate reconciliation. |
| `validate` reports checksum changed | Changeset content changed or a discrepancy needs investigation. | Compare definition and history; do not use `clearCheckSums` as a quick fix. |
| Two changesets collide on identity | Shared logical path conflicts with matching `id`/`author`. | Restore individual identities matching each changeset's history. |
| After switching to `includeAll`, migration order differs | File load order changed; logical path does not control order. | Revisit include organization and sorting rules. |
| Rollback cannot locate the right changeset | Current logical path mismatches history or changelog lacks old definition. | Restore changeset recognition and safely test rollback. |

A very useful diagnostic signal is **a difference between the current path and `DATABASECHANGELOG.FILENAME`**. That difference is not automatically an error if `logicalFilePath` is configured properly. Conversely, identical current paths across machines do not guarantee identical history across environments.

## 10. Verified Hands-On Exercise

The goal is proving that renaming or moving a changelog **does not cause Liquibase to re-run an already-deployed changeset**.

### Phase A: Establish Initial History

1. Create an empty test database.
2. Create changelog `db/changelog/changes/001-customer.xml` with changeset `001-create-customer`, author `db-team`, performing `createTable`.
3. Include this changelog in `master.xml`, and run `validate` and `update`.
4. Query `DATABASECHANGELOG` to record exact `ID`, `AUTHOR`, `FILENAME`, `MD5SUM`, and `EXECTYPE`.
5. Verify the `customer_record` table was created properly.

### Phase B: Move the File

1. Move `001-customer.xml` into `db/changelog/archive/`.
2. Update the include in `master.xml` so Liquibase reads the new location.
3. Declare `logicalFilePath` equal to the exact `FILENAME` value recorded in Phase A.
4. Keep `id`, `author`, and the changes section of the changeset unchanged.
5. Run `validate`, `status`, and `update-sql` against the database from Phase A.

**Expected outcome:** no statement recreating `customer_record` appears from the old changeset; the changeset is not treated as a new migration. If table-creation SQL appears, inspect identity before proceeding.

### Phase C: Verify Re-Deployability

1. On the database from Phase A, re-run `update` only after SQL review confirms no unexpected operations.
2. Query `DATABASECHANGELOG` and confirm no new identifier was added for the old changeset.
3. Create a second test database and apply the changelog at its new location from an empty state.
4. Compare `ID`, `AUTHOR`, and `FILENAME` of the same changeset across both databases; they must match via the logical path.
5. Test rollback in the test environment if an appropriate rollback is declared, verifying no unintended data loss occurs.

### Passing Criteria

- New changelog location is found and parsed successfully.
- Already-executed changeset is not treated as new solely from moving or renaming the file.
- `DATABASECHANGELOG.FILENAME` continues reflecting the old logical identifier on the deployed database.
- A fresh database runs migrations from scratch and records the same logical identifier.
- No manual edits to the history table or `clearCheckSums` calls were needed to mask path differences.
- Evidence exists from `validate`, `status`, SQL preview, and history queries on test databases.

## 11. Self-Check Questions

1. Why can Liquibase not rely solely on `id` and `author` to identify a changeset?
2. Which column value in `DATABASECHANGELOG` must be read before choosing `logicalFilePath` for a deployed file?
3. After moving a file, why must `include` still be updated even though `logicalFilePath` is declared?
4. How does `logicalFilePath` differ from `clearCheckSums` in purpose and impact?
5. When merging two files with different historical `FILENAME` values, what risk arises if only one file-level logical path is used on the new file?
6. What should be done if staging and production already stored two different `FILENAME` values for the same changeset?
7. Why must both an already-migrated database and an empty database be tested after moving changelogs?
8. Under which `runAlways` or `runOnChange` conditions can a changeset re-run even when logical path stays unchanged?
9. Why does `logicalFilePath` not guarantee execution order when switching to `includeAll`?
10. In Spring Boot, what extra step is required if the root changelog itself moves to a different directory on the classpath?

Keeping `logicalFilePath` stable means keeping changeset identity stable across repository reorganizations. When you know how to check `DATABASECHANGELOG`, update include paths, and verify on both existing and fresh databases, a team can reshape changelog layouts while maintaining reliable deployment history for Liquibase.
