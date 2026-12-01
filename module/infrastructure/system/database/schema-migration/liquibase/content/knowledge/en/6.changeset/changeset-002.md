# Changeset Identifiers and the Role of File Paths

## 1. Why changeset identification determines migration safety

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using **changelogs** and **changesets**. Learners need to understand preconditions, checksums, deployment history, verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. All of these rest on one premise: Liquibase must accurately identify which changesets have already been applied to the database and which ones are new.

A changeset is the unit of change tracked by Liquibase in history. The same SQL statement can appear in two different changesets; conversely, a single changeset can contain multiple operations. For this reason, Liquibase does not identify a changeset by checking whether a table or column already exists. It uses the changeset's **identifier** to match against the history table in the database.

A seemingly minor mistake—renaming a changelog file, changing an `include` path, or altering `id` or `author` after deployment—can make Liquibase treat an old changeset as never run. If that changeset creates a table, adds a column, seeds data, or deletes data, the result can be a migration failure, duplicate data writes, or an unexpected schema state.

After this lesson, you will be able to distinguish identifiers from checksums, read how Liquibase records history, design stable changeset identifiers, and safely handle changelog file relocations.

## 2. The identifier is the combination of id + author + changelog path

Liquibase identifies a changeset by three components:

| Component | Value source | Role |
|---|---|---|
| `id` | The `id` attribute in the changeset | Distinguishes the changeset from others within the same author and file scope |
| `author` | The `author` attribute in the changeset | Distinguishes the author or owning team of the changeset |
| Changelog path | Logical path of the file containing the changeset, or `logicalFilePath` if configured appropriately | Distinguishes changesets located in different changelog files |

You can think of the identifying key as:

```text
IDENTITY = (id, author, changelogFilePath)
```

For example, the changelog `db/changelog/changes/010-create-customer.yaml` contains:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-customer
      author: platform
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: full_name
                  type: varchar(200)
```

The logical identity of this changeset can be represented as:

```text
(010-create-customer, platform, db/changelog/changes/010-create-customer.yaml)
```

This is an illustrative example: the actual path value recorded by Liquibase depends on how resources are resolved and how paths are configured at runtime. Do not guess the `FILENAME` value in history; inspect it directly on the deployed database.

### 2.1. id and author do not have to be globally unique across the repository

The following two changesets share the same `id` and `author` but belong to different paths:

```text
(001-init, platform, db/changelog/customer.yaml)
(001-init, platform, db/changelog/inventory.yaml)
```

Liquibase can treat them as two different changesets because the path component differs. However, choosing collision-prone IDs makes log searches, reviews, error reporting, and file moves harder. A naming convention carrying business context, such as `20261119-01-create-customer`, is usually easier to govern than repeating `1` in multiple places.

Within the same file, two changesets with the same `id` and `author` typically produce a duplicate identifier, causing validation or deployment issues. Do not reuse the same `id` to represent two versions of a migration. A new change requires a new changeset.

### 2.2. id is not necessarily the execution order

The `id` value is part of the identity, not a counter that Liquibase uses to automatically sort all changesets. Liquibase traverses the changelog tree in declaration/include order, barring special ordering mechanisms. Thus, a changeset with `id: 100` can be processed before a changeset with `id: 20` if the changelog declares it that way.

You may use date prefixes or sequence numbers to help human readers, but execution order must still be managed through changelog structure and appropriate execution conditions. Changing an `id` just to "make numbers look neat" after deployment alters its identity.

## 3. The DATABASECHANGELOG table stores identification history

Liquibase records executed or validly marked changesets in the `DATABASECHANGELOG` table of the target database. Key columns typically include:

| Column | Meaning for identification |
|---|---|
| `ID` | The `id` value in the changeset |
| `AUTHOR` | The `author` value |
| `FILENAME` | Logical path used to identify the changeset |
| `DATEEXECUTED` | Timestamp when the change was recorded |
| `ORDEREXECUTED` | Recorded execution order |
| `EXECTYPE` | Execution status type, such as `EXECUTED`, `MARK_RAN`, `RERAN` |
| `MD5SUM` | Checksum of the changeset content stored by Liquibase to detect modifications |

Read-only query example:

```sql
SELECT ID, AUTHOR, FILENAME, MD5SUM, DATEEXECUTED, EXECTYPE
FROM DATABASECHANGELOG
WHERE ID = '010-create-customer'
ORDER BY DATEEXECUTED;
```

Check the actual `FILENAME` column before changing changelog layout. The path in this column is part of the identity Liquibase relies on, not merely a comment to help readers locate the file.

During an `update` run, Liquibase reads the changelog and matches the `(id, author, logical path)` tuple against history. If the tuple is already recorded and no re-run attribute applies, the changeset is normally skipped. If the tuple has not appeared yet, Liquibase may treat the changeset as new and queue it for execution, after evaluating filters and preconditions.

The `DATABASECHANGELOGLOCK` table is a lock mechanism for coordinating concurrent migrations; it **does not replace** `DATABASECHANGELOG` and does not determine changeset identity.

## 4. How can a changelog path alter identity?

Suppose the initial deployment has this layout:

```text
db/
└── changelog/
    ├── master.yaml
    └── changes/
        └── 010-create-customer.yaml
```

The root file `master.yaml` loads the changeset with:

```yaml
databaseChangeLog:
  - include:
      file: changes/010-create-customer.yaml
      relativeToChangelogFile: true
```

After the migration runs, history may record:

```text
ID                  AUTHOR    FILENAME
010-create-customer platform  db/changelog/changes/010-create-customer.yaml
```

Now the team moves the file to `db/changelog/releases/v1/010-create-customer.yaml` and updates the `include` to point to the new location. Without configuration preserving the logical path, Liquibase may perceive a new tuple:

```text
(010-create-customer, platform, db/changelog/releases/v1/010-create-customer.yaml)
```

The two tuples differ in the third component. Even though the YAML content and `id`/`author` remain unchanged, Liquibase may treat the change as never run. If it attempts to recreate the `customer` table, the migration can fail because the table already exists. For changes that can run repeatedly yet are not idempotent, the risk is even higher.

Changes likely to affect identity include:

- Renaming or moving files containing changesets.
- Changing changelog directory layout and how `include`/`includeAll` are used.
- Switching how changelogs are supplied from external files to classpath resources, causing a different logical path to be resolved.
- Adjusting search path configuration or changelog entrypoints, altering the recorded resource name.
- Setting `logicalFilePath` to a value that does not match the historical value.

**What you must verify is the `FILENAME` value stored by Liquibase**, not just the path shown in an editor or the absolute physical path on disk.

## 5. Using logicalFilePath to preserve identity when moving files

`logicalFilePath` lets you specify the logical path used to identify a changeset rather than relying solely on the changelog's current physical location. This is a critical mechanism when reorganizing directories while preserving deployed migration history.

Suppose the changeset was originally recorded with the logical path:

```text
db/changelog/changes/010-create-customer.yaml
```

After moving the file to the `releases/v1` folder, you can configure the logical path at the changeset level as shown below:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-customer
      author: platform
      logicalFilePath: db/changelog/changes/010-create-customer.yaml
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: full_name
                  type: varchar(200)
```

The new physical location is then used to load the content, while `logicalFilePath` supplies the old logical path for the changeset's identity. The example value is only valid if it **matches exactly** the historical path that was stored. If `DATABASECHANGELOG` contains a prefix or different spelling, you must base it on the actual record.

### 5.1. Safe steps to move a changelog

1. Read history on deployed databases; record the exact `ID`, `AUTHOR`, and `FILENAME` of affected changesets.
2. Determine the new physical location and update `include`/`includeAll` so Liquibase loads the right file.
3. Keep `id`, `author`, and the executed migration content unchanged; only add logical path configuration matching the old value if needed.
4. Run `validate` and inspect `status --verbose` using the exact root changelog and a test database with representative history.
5. Check `update-sql`: old changesets must not appear as "new" operations merely because of a directory move.
6. When multiple environments have differing histories, compare actual `FILENAME` values in each environment before rolling out path changes.

`logicalFilePath` does not automatically fix all prior history. If the same changeset was deployed under **different logical paths** across environments, a single new value might not match both. In that case, you need a verified synchronization plan rather than manually editing the history table or assigning an arbitrary shared logical name.

Depending on the changelog format and Liquibase version, `logicalFilePath` can be configured at different scopes. The example above uses the changeset level to clearly show a single identifier. When applying it at the changelog level or using special `include` mechanisms, verify the syntax supported by your Liquibase version and test the resulting identity resolution.

### 5.2. Why not use clearCheckSums to fix path errors?

`clearCheckSums` deals with stored checksum values. It does not turn a new logical path into the old one, nor does it merge differing identifiers. Therefore, running it when Liquibase misidentifies a changeset due to a `FILENAME` change will not address the root cause.

Similarly, never delete rows from `DATABASECHANGELOG` to force Liquibase to re-run; doing so erases historical evidence without undoing schema or data changes already present in the database.

## 6. Distinguishing identity from checksum

These are two distinct mechanisms that work together:

| Mechanism | Question Liquibase needs to answer | If changed |
|---|---|---|
| Identity: `id + author + file path` | "Is this a changeset already recorded in the database?" | May be treated as a new changeset |
| Changeset checksum | "Has the content of this identified changeset changed since history was saved?" | May trigger a checksum validation error or re-run behavior depending on configuration |

For example, if you keep the path, `id`, and `author` unchanged but modify a `createTable` operation in an already-executed changeset, Liquibase may report a checksum mismatch error. Conversely, if you keep the entire content identical while changing `id`, `author`, or logical path, Liquibase may treat it as a new changeset; identical checksums do not imply identical identity.

Two commonly used attributes:

- `runOnChange: true`: allows an already-recorded changeset to re-run when checksum-affecting content changes under Liquibase's checksum rules. More suitable for certain recreatable objects, such as views or stored procedures, when intentionally designed.
- `runAlways: true`: instructs Liquibase to re-run the changeset during matching updates even if its identifier already exists in history.

Both operate within the context of **a properly identified changeset**. They are not solutions for fixing broken identifiers, arbitrarily editing executed files, or resolving conflicts caused by path changes.

Rule of practice: once a structural/data changeset has run in a shared environment, treat both its content and identity as immutable. To fix bugs or extend the schema, create a new changeset with a new identifier.

## 7. Naming conventions for id and author in a development team

A good convention reduces collisions and makes history easy to trace. You can use the format:

```text
<date-or-version>-<sequence>-<action>-<target>
```

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-create-customer
      author: platform
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
```

You can put a ticket or request code at the start of `id` if the team has a consistent naming system. `author` can be an individual account or a team identifier, provided it is stable and traceable. Do not change `author` just because a project owner transfers teams; doing so alters the identity of recorded changesets.

Key principles:

1. Never reuse the same `(id, author, FILENAME)` tuple for two different changes.
2. Do not edit `id` to reflect a new order, and do not change `author` to update ownership.
3. Use descriptive enough IDs so others can locate changesets from logs and pull requests.
4. Split out a new changeset whenever a deployed schema needs modification, even for tiny fixes.
5. When merging branches, review `id`/`author` conflicts within the same file or across files that will share the same logical path.
6. When using Liquibase formatted SQL changelogs, apply the same identity rules: declare `--changeset author:id` and keep the corresponding logical path stable.

Sequence numbers in `id` help readers follow progression, but they do not replace Liquibase dependency handling. Declaration order in the changelog tree, environment filters, and preconditions still govern which changes are processed.

## 8. Identity, preconditions, and dependencies between changesets

A changeset often depends on objects created by a prior changeset. When identifiers stay stable, Liquibase can track history accurately and certain preconditions can reference previously executed changesets.

For example, a `changeSetExecuted` precondition can verify the existence of a specific history entry:

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-create-orders
      author: platform
      preConditions:
        - onFail: HALT
        - changeSetExecuted:
            id: 010-create-customer
            author: platform
            changeLogFile: db/changelog/changes/010-create-customer.yaml
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
```

This precondition illustrates that the path also matters when referencing another changeset's history. If the old logical path changes, the condition may no longer locate the executed record accurately. In other situations, preconditions checking tables/columns directly may be preferable because they verify actual schema state. Both approaches should be evaluated based on migration goals.

Preconditions do not manage change ordering on their own; they only evaluate conditions before applying a changeset. If a table-creation changeset is missing, halting the migration is safer than arbitrarily marking it `MARK_RAN`.

## 9. Interaction with include, classpath, and multiple environments

You can picture a path chain:

```text
CLI / Spring Boot
      |
      v
Root changelog (changeLogFile / spring.liquibase.change-log)
      |
      +--> include changes/010-create-customer.yaml
      |        |
      |        +--> changeset (id, author, logical file path)
      |
      +--> include changes/020-create-orders.yaml
               |
               +--> changeset (id, author, logical file path)
```

In Liquibase CLI, the root changelog can be resolved via `--changelog-file` and the search path configuration. In Spring Boot, the root changelog is commonly configured as a classpath resource:

```yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

A changelog can use relative references:

```yaml
databaseChangeLog:
  - include:
      file: changes/010-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-create-orders.yaml
      relativeToChangelogFile: true
```

Using a stable directory layout lowers the risk of Liquibase seeing different logical paths across the IDE, packaged JAR, and CI/CD. Even so, `relativeToChangelogFile: true` only controls how the included file is located; do not assume it guarantees `FILENAME` remains unchanged across all entrypoint or resource accessor changes.

If one environment previously ran Liquibase CLI with a different logical path than an environment running Spring Boot, inspect `DATABASECHANGELOG` history on both before unifying deployment methods. A single target database must be controlled so subsequent updates do not alter identifiers solely due to switching migration runners.

Using contexts, labels, or the `dbms` attribute to select changes per environment does not directly alter a changeset's identifier. However, filters can cause the set of deployed changes to differ across databases. Never assume "staging has run" means production shares the exact same history; check each database individually.

## 10. Pre-deployment verification scenario

Suppose the team needs to move `010-create-customer.yaml` into `releases/v1` after the changeset has already run on staging. Verify in this sequence:

1. **Capture current history state**: query `ID`, `AUTHOR`, `FILENAME`, and `MD5SUM` of the changeset on staging.
2. **Move physically and update includes**: ensure the new file is discovered from the root changelog.
3. **Preserve identifiers**: if the logical path would change, configure `logicalFilePath` to match the prior `FILENAME` exactly.
4. **Validate the changelog**: run `liquibase validate` using the exact deployment connection and root changelog.
5. **Check pending changesets**: run `liquibase status --verbose`. Changeset `010-create-customer` must not appear as pending solely due to moving the file.
6. **Inspect SQL before execution**: run `liquibase update-sql` and confirm it does not regenerate `CREATE TABLE customer`.
7. **Compare environments**: inspect production history if it previously used a different configuration.
8. **Deploy under control**: use a reviewed pipeline; after updating, verify history, changeset counts, and schema state.

The illustrative commands share standardized connection, changelog, and search path configuration:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
```

This example does not require executing a live migration just to study it; what matters is knowing what to check when a real environment permits operations. Before the `update` step, confirm the target database, credentials, contexts/labels, and exact changelog file the command accesses.

If `status` or `update-sql` shows an old changeset becoming pending, halt deployment and investigate the identification mismatch. Do not try to work around it by adding `if not exists` to SQL statements or changing `onFail` to `MARK_RAN` without understanding the history.

## 11. Common errors

| Symptom | Likely cause to check | How to handle |
|---|---|---|
| Liquibase tries to recreate an existing table | `id`, `author`, or `FILENAME` of an old changeset changed | Compare the current tuple against `DATABASECHANGELOG`; restore the logical identity |
| Checksum error after editing YAML | Deployed changeset content was modified while its identifier stayed the same | Restore historical changeset or create a new changeset; evaluate `runOnChange` only when appropriate |
| A changeset is flagged as a duplicate identifier | Two declarations share the same tuple, or a file is included twice | Check `id`/`author`, logical path, includes, and changelog scope |
| Staging runs normally, production resolves differently | Two databases were previously run with different paths or loading mechanisms | Read actual `FILENAME` on both and design a verified synchronization approach |
| Renamed file and ran `clearCheckSums`, still failing | Logical path is part of identity, separate from checksum | Fix file identification rather than using checksum resets as a substitute |
| Precondition `changeSetExecuted` fails | Referenced `changeLogFile` differs from the logical path in history | Compare against `FILENAME` and review the condition's intent |
| Rollback targets a different set of changes than expected | Changelog, history, or identifiers diverged | Inspect `DATABASECHANGELOG` and identify exact changesets/tags before rolling back |

A path change can cause a migration to be applied twice in history terms, yet the database only has one actual schema state. Therefore, never treat deleting or editing history rows as a way to undo a change. Rollbacks must be carried out using appropriate procedures and rollback definitions, accounting for irreversible data changes.

## 12. Checklist when reviewing a changeset

- [ ] The changeset has a clear, stable, traceable `id` and `author`.
- [ ] There are no duplicate identifier tuples in the changelog set to be deployed.
- [ ] Files containing changesets and `include` structures have predictable paths.
- [ ] Already-executed changesets have not had their `id`, `author`, or migration content modified.
- [ ] If moving a changelog, `logicalFilePath` matches the actual `FILENAME` that must be preserved.
- [ ] Checksum is not confused with identity, and `clearCheckSums` is not used to fix path issues.
- [ ] CLI, Spring Boot, and CI/CD all resolve the same changelog set and valid resource references.
- [ ] `DATABASECHANGELOG` has been checked across relevant environments, especially before changing directory layout.
- [ ] `validate`, `status --verbose`, and `update-sql` do not report old changesets as unexpectedly pending.
- [ ] Rollback steps are planned against actual history, without assuming every database ran the exact same changesets.

The `(id, author, changelogFilePath)` identifier is the link connecting a declaration in source code to a history record in the database. Keeping all three components stable enables Liquibase to distinguish new migrations from deployed ones, verify checksums against the right target, coordinate multiple environments, and plan updates or rollbacks reliably.
