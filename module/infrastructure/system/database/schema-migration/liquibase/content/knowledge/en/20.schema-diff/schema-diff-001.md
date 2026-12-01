# Role of snapshot, diff, and diff-changelog

## 1. Why Is Schema Comparison Needed?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; they practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A reliable migration process needs to answer one question: **does the actual database match the schema model the team intends to deploy?**

In practice, environments can diverge for many reasons:

- A DBA manually creates an index or alters a column to resolve an incident.
- A migration has run on staging but has not yet run on production.
- A deployment failed partway through or was restored from a backup.
- A development team modifies a local database outside the changelog.
- An object was created by another script, application, or administration tool.
- One environment has a different schema, permissions, extensions, or DBMS version than another.

Liquibase provides the **snapshot**, **diff**, and **diff-changelog** commands to observe and compare database state. The three commands are related but solve three distinct tasks:

- `snapshot` captures the object/schema state of a database at a point in time.
- `diff` compares two states and reports differences.
- `diff-changelog` generates a changelog containing deployable changes aimed at bringing the target database closer to the reference database.

These tools help detect **schema drift** and produce input for review. They do not replace a controlled changelog, do not by themselves prove business data is correct, and do not turn an auto-generated changelog into a migration that is safe to run immediately.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role and output of snapshot, diff, and diff-changelog.
2. Distinguish the reference database (`reference/source`) from the target database (`target`).
3. Choose the right comparison direction so you do not generate a reversed changelog.
4. Use JSON/YAML snapshots to save schema state and compare offline.
5. Understand which object types are compared, schema scope, and limitations by DBMS/version/edition.
6. Review auto-generated changelogs before committing to source control or deploying.
7. Detect schema drift across dev, staging, production, and the desired model.
8. Integrate diff checks into Spring Boot or CI/CD without automatically applying unapproved changes.

## 2. General Model: snapshot, diff, and diff-changelog

| Tool | Primary Input | Output | Purpose |
|---|---|---|---|
| `snapshot` | A connected target database | Description of object/schema state, in JSON, YAML, or text | Save a state baseline for later comparison |
| `snapshot-reference` | Reference database via `--reference-url` | Description of source database state | Save a baseline of the authoritative source |
| `diff` | Reference and target, or snapshot/offline database | Report of missing, unexpected, changed objects | Observe differences, detect drift |
| `diff-changelog` | Reference and target, or snapshot/offline database | Report and changelog with generated changesets | Create a draft to synchronize target with reference |
| `generate-changelog` | An existing database | Changelog describing the database baseline | Bring an existing database under initial Liquibase management |

You can visualize it as:

```mermaid
flowchart TD
    A["Reference database: desired model"] --> D["diff / diff-changelog"]
    B["Target database: actual state"] --> C["snapshot"]
    C --> D
    D --> E["diff: difference report"]
    D --> F["diff-changelog: draft changelog"]
    F --> G["Manual review and testing"]
    G --> H["Deploy only after approval"]
```

`snapshot` stores a **structural description of the database** at the time of capture; it is not a backup of data rows and does not replace backups, storage snapshots, or point-in-time recovery (PITR). A JSON snapshot can help Liquibase compare objects without an online connection to the captured database, but it cannot update itself automatically as the database changes later.

### 2.1. Distinguish Snapshot from Backup

| Liquibase Snapshot | Database Backup |
|---|---|
| Describes objects/schemas that Liquibase can introspect | Stores data and structure using the DBMS/platform backup mechanism |
| Supports comparing schemas across points in time | Supports restoring data/objects according to backup policy |
| Can be JSON/YAML/text | Uses dedicated restore formats and tools |
| Cannot recover lost rows | Can recover rows/data if the backup is complete and valid |
| Does not replace RPO/RTO | Is a component of an RPO/RTO plan |

The name "snapshot" is easily confused with storage or database engine snapshots. In this lesson, `snapshot` is a **Liquibase database inspection command**, not an operation to create a production recovery copy.

## 3. Reference and Target: Determine Comparison Direction Before Running

This is the most important point when using `diff` and `diff-changelog`.

- `--reference-url`: the source/reference database, used as the baseline for comparison.
- `--url`: the target database compared against the source; this is where Liquibase directs the generated changes.

Suppose:

- **Reference** is the dev database updated with the standard changelog and representing the desired schema.
- **Target** is the staging database to be compared and synchronized with dev.

If staging is missing a table that exists in dev, the diff report records that object as **Missing** on target. If staging has a table that does not exist in dev, that object is **Unexpected** on target.

```text
REFERENCE / SOURCE
  Desired schema
  Table orders
  Column status
  Index idx_orders_status
          |
          | compare
          v
TARGET
  Actual schema
  Table orders
  Missing column status
  Has legacy index idx_orders_legacy
```

When using `diff-changelog` in this direction, Liquibase generates a changelog to resolve those differences so target moves closer to reference. If you swap the two URLs by mistake, the changelog may describe changes in the opposite direction.

### 3.1. Three Types of Differences in a Diff Report

| Type | Meaning | Example |
|---|---|---|
| **Missing** | Object exists in reference but not in target | Reference has table `orders`, target does not yet |
| **Unexpected** | Object exists in target but not in reference | Target has table `tmp_debug`, reference does not |
| **Changed** | Same object exists in both, but definitions differ | Column `status` has a different type or attribute |

Keep in mind: a `Changed` entry indicates that the objects differ; it does not necessarily describe the full SQL statements needed to alter the object. `diff-changelog` can generate changesets that address most differences supported by Liquibase, but the result must be reviewed.

### 3.2. Sync Direction Is Not a Business Decision

A database having an "Unexpected" object does not automatically mean that object should be dropped. It may have been intentionally created by a DBA, an extension, a monitoring tool, or another application. Likewise, a "Missing" object does not automatically mean it should be created immediately: target may be at a different deployment stage or the object may not yet be permitted to appear.

**Do not treat a diff report as an automatic database cleanup command.** Decide which reference is the source of truth, which objects are within management scope, and which differences are acceptable.

## 4. `snapshot`: Capture Database State at a Point in Time

The `snapshot` command collects the current state of the database configured with `--url`. When run without a file format, it may display a text description to STDOUT. When you need to reuse it for comparisons, generate a structured snapshot such as JSON or YAML.

Example creating a JSON snapshot of the target database:

```bash
liquibase \
  --url="jdbc:postgresql://target-host:5432/orders" \
  --username=inspection_user \
  --output-file=target-snapshot.json \
  snapshot \
  --snapshot-format=json
```

Example creating a snapshot of the reference database:

```bash
liquibase \
  --reference-url="jdbc:postgresql://reference-host:5432/orders" \
  --reference-username=inspection_user \
  --output-file=reference-snapshot.json \
  snapshot-reference \
  --snapshot-format=json
```

These illustrative commands use common CLI option names in Liquibase 5.x. Verify the exact syntax for your installed version with `liquibase snapshot --help` or `liquibase snapshot-reference --help`. Credentials should be supplied through your environment's secure mechanism; never place real passwords in shell history or changelog files.

### 4.1. JSON, YAML, or Text?

| Format | When to Use | Limitations |
|---|---|---|
| JSON | Saving snapshots to reuse in diff/diff-changelog | Files can be large and need version management |
| YAML | When a more human-readable yet structured format is desired | Need to check parser and version compatibility |
| TXT/STDOUT | Quick inspection or saving a report for manual reading | Not suitable as a snapshot input for later comparison |

A text snapshot printed to the terminal is useful for quick inspection, but if you need to compare later, save it in a machine-readable format. JSON is the common choice in snapshot/offline workflows.

### 4.2. Snapshots Are Valid Only for the Time of Capture

Snapshots do not automatically track the database. If a DBA modifies a table, Liquibase runs `update`, or another application/tool alters an object after the snapshot was taken, the snapshot file still reflects the **old state**.

Example:

1. 09:00 capture `target-snapshot.json`.
2. 09:30 DBA manually adds an index.
3. 10:00 use the 09:00 snapshot to compare against reference.
4. The diff result cannot reflect the index added at 09:30 because the snapshot was not updated.

Tag snapshots with timestamp, environment, DBMS/version, schema scope, commit, and comparison purpose. Do not treat a stale snapshot as the live state of production.

### 4.3. Which Objects Does Snapshot Capture?

Liquibase collects object types supported by its version, edition, database platform, permissions, and snapshot configuration. Typically this can include catalogs, schemas, tables, columns, primary keys, foreign keys, indexes, unique constraints, sequences, and views; stored logic objects such as functions, procedures, triggers, or packages may depend on edition/DBMS.

Never assume a snapshot includes everything in the database. Before using the result as evidence, verify:

- Which schemas/catalogs are included.
- Which object metadata the connecting user has permissions to read.
- Which object types are supported.
- Which object types are filtered out or ignored.
- Whether cross-schema references exist that are not fully snapshotted.
- Whether object names are case-sensitive or require preserving schema case.

### 4.4. Snapshots Do Not Contain Copies of Business Data

A schema snapshot is not a dump of `orders` with all order rows. It helps compare structure and metadata; it does not prove two tables have the same row count or the same values.

Some versions/editions may provide data-type comparison capabilities or separate additional features. Check supported features and diff types rather than inferring them from the existence of a JSON snapshot. If data reconciliation is needed, design invariant queries, data validation, or dedicated data-checking tools.

## 5. `diff`: Report Differences Between Two States

`diff` compares reference and target, which can be two online databases or a database with a snapshot/offline database. It is useful for:

- Checking whether a target database diverges from the standard schema model.
- Detecting missing or unexpected objects.
- Identifying objects with the same name but different definitions.
- Verifying the result of a deployment.
- Tracking manual changes made outside Liquibase.
- Comparing two snapshots of the same database taken at different times.

Example comparing two PostgreSQL databases:

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --reference-username=inspection_user \
  --url="jdbc:postgresql://staging-host:5432/orders" \
  --username=inspection_user \
  diff
```

In this example, dev is reference and staging is target. The output reports differences grouped by selected object types and version capabilities.

### 5.1. How to Read the Report

Suppose the abbreviated output is:

```text
Missing:
  Column: app.orders.status
  Index: app.idx_orders_status

Unexpected:
  Table: app.debug_orders

Changed:
  Column: app.customers.email
```

This can be interpreted as:

- Staging is missing the `orders.status` column and `idx_orders_status` index present in reference.
- Staging has a `debug_orders` table not found in reference.
- Column `customers.email` exists in both, but its attributes differ.

This is an illustrative example of categorization, not actual execution output. For `Changed`, inspect the metadata details to know exactly which type, default, nullability, or other attribute differs. Do not conclude "only varchar length differs" if the report does not provide that evidence.

### 5.2. `diff` Does Not Generate a Deployable Changelog

`diff` primarily produces a difference report. It is not a tool that automatically fixes target and does not replace changeset review. When you need to generate a draft of changes, use `diff-changelog` after confirming the right source/target direction.

### 5.3. Object Types and Comparison Scope

You can restrict object types via `--diff-types` and filter objects by name using include/exclude parameters if supported by your version.

Example comparing only tables, indexes, and views:

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --url="jdbc:postgresql://staging-host:5432/orders" \
  --diff-types=tables,indexes,views \
  diff
```

When scoping down, the result only answers questions within the selected scope. You cannot conclude two schemas are completely identical if you excluded functions, triggers, constraints, or other schemas.

Some diff types may require a specific Liquibase edition or version. For example, stored logic types, functions, procedures, triggers, check constraints, or data comparison may differ between Community and Secure. Check the supported list for your specific DBMS/edition.

### 5.4. Limitations on Object Attributes

Not all attributes of every DBMS are compared completely. Introspection capabilities of the JDBC driver and Liquibase can vary. Liquibase documentation also notes certain cases where diff does not check datatype lengths; therefore, if column length is a critical requirement, verify metadata directly and add dedicated tests.

In particular, never assume a "no differences" report proves everything is identical at the database engine level. It only indicates that **no differences were detected in the object types and attributes inspected by the tool under the current configuration**.

## 6. `diff-changelog`: Generate a Draft Changelog from Differences

`diff-changelog` both reports differences and generates a changelog containing deployable changesets to resolve **most** differences between reference and target that Liquibase supports.

Example:

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --reference-username=inspection_user \
  --url="jdbc:postgresql://staging-host:5432/orders" \
  --username=inspection_user \
  --changelog-file=generated-staging-sync.yaml \
  diff-changelog
```

In this example:

- Dev is the desired schema source.
- Staging is the target database.
- The generated changelog aims to bring staging closer to dev.
- The output file is a **draft requiring review**, not a command to update staging.

### 6.1. What an Auto-Generated Changelog May Contain

Depending on object types and DBMS, the output may describe creating missing objects, modifying objects with differing definitions, or handling unexpected objects so target aligns with reference. Change types may include create/modify/drop table, column, index, constraint, sequence, or view if supported.

Never guess every exact changeset that will be generated. Open the output file and inspect every change, especially:

- `dropTable`, `dropColumn`, or unexpected object drop operations.
- `modifyDataType`, nullability/default/constraint changes.
- Foreign keys that can affect table creation order and existing data.
- Views/functions/triggers depending on DBMS and edition.
- Generated schema names / default schema.
- Changes that can lock tables or cause downtime.
- Differences that Liquibase cannot represent automatically.

### 6.2. A Generated Changelog Does Not Mean a Business-Correct Changelog

Suppose staging has a table `app.manual_audit` that reference does not have. Diff may mark this table as unexpected. A sync changelog might propose dropping the table so target matches reference.

However, that table may have been created by the security team and may still be in use. **Making staging look identical to reference in terms of objects is not always the right goal.** You must verify origin, owner, and business purpose before approving a drop.

### 6.3. Review the Generated File Before Deployment

A review process should include:

1. Confirm reference and target direction is correct.
2. Confirm schema/catalog and object scope.
3. Read all changesets, not just the count.
4. Classify destructive DDL and changes that can affect data.
5. Inspect generated SQL using the appropriate preview command.
6. Add preconditions, rollbacks, contexts/labels, or split changesets if needed.
7. Test on a cloned database or disposable environment.
8. Re-run diff after testing to verify the goal.
9. Promote into the official changelog only after review and approval.

Liquibase can generate part of the deployable changesets, but some objects and dependencies cannot be fully represented automatically. Generated definitions may need manual edits or supplementary scripts.

### 6.4. Avoid Accidentally Appending to an Active Changelog

If the output changelog file already exists, command behavior may append changesets to the existing file as described in the version documentation. Use a separate, clearly named draft file for each comparison, inspect it before running, and never point directly at the managed production changelog.

Do not use a diff output file as the official root changelog before reviewing changeset identity, paths, ordering, and rollback capability.

## 7. Distinguishing `diff-changelog` from `generate-changelog`

These two commands are easily confused because both generate a changelog:

| Criterion | `generate-changelog` | `diff-changelog` |
|---|---|---|
| Input databases | One existing database | Reference and target (or corresponding snapshot/offline database) |
| Purpose | Create a baseline describing database state to start managing it with Liquibase | Create a delta to synchronize target with reference |
| Question | "What objects are in the existing database?" | "Where does target differ from reference, and what changes are needed to sync?" |
| Scope | Baseline of the introspected database | Differences within the diff scope |
| Usage | Onboarding a legacy database into Liquibase | Synchronizing environments or detecting drift |

For example, a project with a legacy database not yet using Liquibase can use `generate-changelog` to create an initial baseline. Once a standard changelog process is in place and you want to compare staging against a reference, `diff` or `diff-changelog` is more appropriate.

**Do not use generate-changelog as a delta** between two environments. It describes the state of a single database and does not mean it only contains the latest changes.

## 8. Comparing Two Live Databases vs. Using an Offline Snapshot

### 8.1. Direct Comparison

Pros:

- Fetches metadata directly from both databases at runtime.
- No separate snapshot file management needed.
- Suitable when both environments can be safely accessed in the same inspection session.

Cons:

- Requires connection permissions and JDBC drivers for both sides.
- If a database changes during introspection, results may reflect two slightly different points in time.
- Connections to production require strict permission and network controls.
- Repeated runs can be slow on large databases.

### 8.2. Comparing with a Snapshot / Offline Database

Pros:

- No direct connection needed to the snapshotted database at comparison time.
- Snapshots can be stored as point-in-time state evidence.
- An older snapshot can be compared against an online database or another snapshot.
- Can reduce comparison time when one side is already saved as a snapshot.

Cons:

- Snapshots can become stale compared to the current database.
- Requires storing the file, source metadata, and exact schema scope.
- Contains no objects outside the snapshot scope.
- A snapshot is not a data backup and cannot restore a database.

### 8.3. Example Using a Target Snapshot as the Offline Side

Capture the target snapshot:

```bash
liquibase \
  --url="jdbc:postgresql://staging-host:5432/orders" \
  --username=inspection_user \
  --output-file=staging-snapshot.json \
  snapshot \
  --snapshot-format=json
```

Compare online reference with target snapshot:

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --reference-username=inspection_user \
  --url="offline:postgresql?snapshot=staging-snapshot.json" \
  --changelog-file=generated-staging-sync.yaml \
  diff-changelog
```

In this pattern, the snapshot belongs to target, so it is passed to the `--url` parameter. If the snapshot belongs to reference, it must be placed in `--reference-url` using the offline URL. **Putting the snapshot on the wrong side reverses the comparison meaning.**

The offline URL syntax takes the form `offline:<dbms-short-name>?snapshot=<path>`; the DBMS short name and path must match the snapshot. Verify syntax against your Liquibase version and database platform.

## 9. Selecting Scope: Schema, Catalog, and Object Types

A database can have multiple schemas, with identical table names across schemas. Without fixing the scope, diff may compare the wrong objects or skip objects that need inspection.

### 9.1. Defining Schema/Catalog

You need to know:

- The default schema of the connecting user.
- Which schemas to compare on reference and target.
- Whether system schemas or extension-managed schemas should be excluded.
- Whether object names collide across schemas.
- Whether schemas should be included in the generated changelog.

Parameters such as `--schemas`, `--reference-schemas`, `--default-schema-name`, `--reference-default-schema-name`, or `--include-schema` may apply depending on the command and version. Check exact spelling and schema ordering when using multiple schemas.

### 9.2. Selecting Object Types

A diff filter can focus on object types that need review, for example:

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --url="jdbc:postgresql://staging-host:5432/orders" \
  --diff-types=tables,columns,indexes,foreignkeys,views \
  diff
```

Filtering objects reduces noise and can improve performance. However, if you exclude sequences, triggers, or functions, you cannot conclude those components are synchronized. Liquibase documentation lists supported diff types and edition availability by version; do not assume all values exist across all editions.

### 9.3. Metadata Read Permissions

A user lacking permissions may not see objects created by another user. The diff result may then report objects as missing or omit them. Before concluding drift, verify the inspection account has the necessary metadata read permissions on both sides.

Use read-only privileges for inspection commands whenever appropriate. Do not grant production DDL permissions just to compare schemas if unnecessary.

## 10. Technical Limitations and What Diff Does Not Prove

### 10.1. Does Not Replace Business Data Verification

Schema diff primarily compares metadata/objects. By default, it does not check:

- Whether two tables have the same row count.
- Whether individual record values match.
- Whether totals, balances, or business states are accurate.
- Whether records are missing or duplicated by business key.
- Whether data has been backfilled according to the right mapping.

Some features/editions may support data comparison within certain limits; verify exact behavior before relying on it. When data verification is needed, add invariant queries, data reconciliation, or dedicated tools.

### 10.2. Does Not Verify All Runtime Behavior

Two schemas can look identical while the application still behaves differently because:

- Privileges/grants, roles, or session configurations differ.
- Extensions, collations, timezones, or database parameters differ.
- Data and execution plans differ.
- Triggers/functions may not be fully snapshotted/diffed.
- DBMS or driver versions differ.
- Caches, CDC, ETL, or message consumers differ.

Diff is one layer of evidence, not an integration test.

### 10.3. Not Every Object Is Automatically Represented

Liquibase may not support or fully compare certain objects/attributes depending on DBMS/edition/version. Some differences require manual SQL. For example, current documentation notes limitations around checking datatype lengths in diff-changelog; if that attribute matters, inspect metadata directly.

### 10.4. Cross-DBMS Does Not Mean Business-Equivalent Schemas

Liquibase can compare different database types in some cases, but datatype mappings and DBMS features can differ. For instance, `NUMBER`, `DECIMAL`, `TIMESTAMP WITH TIME ZONE`, or JSON types do not have identical semantics everywhere. A changelog generated from one DBMS may not run verbatim on another DBMS.

If portability is a goal, review datatype mappings, defaults, generated columns, sequences/identities, indexes, constraints, and platform-specific SQL. Never use a cross-DBMS diff report as automatic proof of successful conversion.

## 11. Workflow for Detecting Schema Drift

**Schema drift** is the divergence between an actual database and the organization's approved model/schema. Sources of drift include manual operations, undeployed migrations, restoring from the wrong point in time, or changes made outside the pipeline.

### 11.1. Choosing a Reliable Reference Source

A good reference is typically:

- A database created/updated from a reviewed changelog on a specific commit/tag; or
- A standard environment approved and tightly controlled by the organization; or
- A snapshot of the reference at a clearly recorded point in time.

Do not automatically treat production as the authoritative source just because it is live. Production may contain manual hotfixes that have not yet been brought back into source control.

### 11.2. Checking Staging/Production

Periodic workflow:

1. Pin the commit and Liquibase version.
2. Identify the reference model and target database.
3. Capture a snapshot or connect directly.
4. Run `diff` with the approved schema/object scope.
5. Classify missing/unexpected/changed items.
6. Investigate each difference and identify its owner.
7. Bring valid changes into a controlled changelog.
8. For unauthorized drift, plan remediation and verification.

### 11.3. Drift Can Be Valid or Invalid

| Situation | Assessment | Action |
|---|---|---|
| DBA hotfix index to mitigate an incident, approved | Potentially valid, but not yet managed via changelog | Bring change into source control and sync history appropriately |
| Debug table created personally in production | Potentially invalid | Investigate owner, dependencies, and data before cleaning up |
| Staging missing a constraint compared to reference | Possible missed deployment | Check changesets and existing data before adding |
| Production has a new column not in Git | Drift requiring explanation | Identify source of change; do not auto-drop |
| Differences caused by filter/schema scope | Possible misconfigured comparison | Re-run with correct scope and parameters |

**Never automatically fix drift just because diff detected it.** First determine which state is correct and whether the change serves an operational purpose.

## 12. Full Hands-On Workflow: From Snapshot to diff-changelog

Suppose dev is reference and staging is target. The goal is to determine whether staging is missing objects compared to the standard schema and generate a draft changeset for review.

### Step 1: Pin Versions and Connections

Record:

- Commit/tag containing the standard changelog.
- Liquibase, JDBC driver, and DBMS versions.
- Reference/target database URLs.
- Schemas/catalogs and users.
- Diff types and include/exclude filters.
- Snapshot timestamp and comparison timestamp.

Use protected credentials; do not write passwords into changelogs, snapshots, or public reports.

### Step 2: Sync Reference with Reviewed Changelog

If reference is a dev database managed by Liquibase, update it with the standard changelog before capturing a snapshot. If reference does not reflect the approved model, diff will compare target against the wrong state.

### Step 3: Capture Target or Reference Snapshot

Example snapshotting target to JSON:

```bash
liquibase \
  --url="jdbc:postgresql://staging-host:5432/orders" \
  --username=inspection_user \
  --output-file=staging-snapshot.json \
  snapshot \
  --snapshot-format=json
```

You can also capture reference if you want two-sided evidence or to use a snapshot as offline input.

### Step 4: Run diff First to Understand Scope

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --url="offline:postgresql?snapshot=staging-snapshot.json" \
  diff
```

Review each Missing/Unexpected/Changed section and confirm the direction is right. If the report contains out-of-scope objects, investigate schemas and permissions before drawing conclusions.

### Step 5: Generate a Draft Changelog if Needed

```bash
liquibase \
  --reference-url="jdbc:postgresql://dev-host:5432/orders" \
  --url="offline:postgresql?snapshot=staging-snapshot.json" \
  --changelog-file=generated-staging-sync.yaml \
  diff-changelog
```

The output is a draft based on the target snapshot. Do not apply it directly to staging just because file generation succeeded. Open the changelog and inspect DDL, dependencies, schemas, and any drop/modify operations.

### Step 6: Review and Test on a Disposable Database

- Add preconditions or adjust ordering if needed.
- Inspect generated SQL with the appropriate preview command.
- Verify rollback for each change.
- Apply to a clone/disposable database with representative data.
- Run smoke tests and check dependent objects.
- Verify no out-of-scope operations exist.

### Step 7: Commit Approved Changes to Source Control

Select appropriate changesets, stable ID/author/path values, contexts/labels if needed, rollbacks, and comments explaining intent. Never commit an unreviewed auto-generated file containing unrelated changes.

### Step 8: Re-run diff After Deployment

After the official changelog is deployed to staging, re-run `diff` with the same scope. Having no remaining differences outside accepted exceptions is stronger evidence of schema alignment. Still perform post-deployment data and application verification.

## 13. Treating diff-changelog Output as a Draft

Auto-generated changelogs should be treated as **unreviewed source code**. Do not write them directly into the production root changelog or run them automatically from a pipeline.

A good review process:

1. Save output to a separate draft file per comparison.
2. Inspect metadata of each changeset: ID, author, path, context/label if any.
3. Read every change and its corresponding SQL.
4. Verify object names, schemas, and default schema.
5. Check all destructive or potentially data-losing changes.
6. Check dependency ordering: tables before foreign keys, objects before views/functions referencing them.
7. Add preconditions, rollbacks, and data checks if missing.
8. Run `validate` and `update-sql` on the reviewed changelog.
9. Test deployment/rollback in a non-production environment.
10. Commit to source control and review like a normal migration.

### 13.1. Do Not Use Auto-Generated Changelogs to Overwrite History

If target has manual changes, creating a new changeset to "make it look the same" does not automatically reconcile Liquibase history. Inspect `DATABASECHANGELOG`, checksums, `EXECTYPE`, and how changes were applied. In particular, if an object was manually created by a DBA without being recorded by Liquibase, running a changeset that creates that object may fail because the object already exists.

Options like `changelog-sync` or marking changesets as ran affect history and must follow a dedicated process after verifying the actual schema; they are not substitutes for diff review.

### 13.2. Generated Changesets May Lack Rollbacks

A changelog generated to synchronize schemas does not necessarily have rollbacks suitable for production data. For example, dropping a column may be generated from an object difference, yet its rollback only recreates an empty column. For changes carrying data-loss risk, design a separate recovery source or reject the operation until an approved plan exists.

## 14. Common Discrepancies and False Positives

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Many objects reported missing even though they exist in the database | User lacks metadata privileges or schema scope is wrong | Check permissions, default schema, and schema list |
| Unexpected objects reported | Target has valid objects not in reference | Verify owner and purpose before dropping |
| Same object reported as changed | Datatype, default, quoting, or attribute differs | Inspect detailed metadata on both DBMSs |
| Diff does not detect different datatype length | Version introspection/comparison limitation | Query metadata directly and write post-checks |
| Snapshot does not match current database | Snapshot is stale after object changes | Re-capture, attach timestamp/commit |
| Generated changelog goes the wrong way | Reference and target were swapped | Confirm source/target before running |
| Changelog contains unwanted DROP | Target has objects outside reference | Investigate dependencies and origin; do not auto-apply |
| Functions/triggers not visible | Edition, DBMS, or diff-types does not support them | Check supported object list and add manual checks |
| Output too large/slow | Scope too broad, too many schemas/objects | Select required schemas and diff types |
| Diff reports differences between dev and prod despite identical changelog | Manual changes or different history | Compare metadata, history, and live database state |
| diff-changelog file has duplicate changesets | Re-running on old output file or appending | Use a new draft file and review IDs/content |
| Diff does not reflect differing data | Schema diff is not data reconciliation | Use separate data checks |

### 14.1. Diagnose in Order

1. Confirm URLs, DBMS, database, schemas, and users on both sides.
2. Confirm reference/target are not swapped.
3. Verify the snapshot is recent and matches the DBMS.
4. Confirm schema/object filters and metadata read privileges.
5. Check which object types/attributes your Liquibase version supports.
6. Manually compare metadata on critical objects.
7. Only then conclude drift or approve an auto-generated changelog.

## 15. Integrating Snapshot/Diff Checks in CI/CD

Snapshot and diff can serve as a periodic quality gate, especially when an organization wants to detect manual changes outside changelogs.

### 15.1. Suggested Pipeline

```mermaid
flowchart TD
    A["Select reviewed changelog commit"] --> B["Update reference model"]
    B --> C["Snapshot target / reference"]
    C --> D["Diff with approved scope"]
    D --> E{"Unplanned differences?"}
    E -- "No" --> F["Archive report and continue"]
    E -- "Yes" --> G["Classify drift + owner"]
    G --> H{"Approved to synchronize?"}
    H -- "No" --> I["Stop, investigate"]
    H -- "Yes" --> J["Generate draft diff-changelog"]
    J --> K["Review, test, validate, update-sql"]
    K --> L["Deploy via migration pipeline"]
    L --> M["Re-diff and post-verify"]
```

Do not fail the pipeline automatically on every difference: some out-of-scope objects may legitimately exist. However, maintain a reviewed allowlist/denylist with owners and expiration dates for exceptions. Avoid an unbounded allowlist that defeats the purpose of drift detection.

### 15.2. Archiving Evidence

An inspection record may include:

- Commit/tag of the reference changelog.
- Target environment, DBMS/version, and snapshot timestamp.
- Schemas/catalogs and diff types.
- Counts of Missing/Unexpected/Changed items.
- List of differences and owners.
- Links to reviews or approval decisions.
- Draft changelog (if any) and review status.
- Post-sync diff results.

Snapshots/reports can expose schema, table, column names, and internal structure. Treat them as internal artifacts; restrict read permissions and retention periods. Never record passwords or credentials in output.

### 15.3. Never Auto-Deploy Every Diff

A pipeline can automatically open a pull request or produce a draft changelog artifact, but should never automatically apply every difference to production. An unexpected object may hold critical data; a datatype change may lose data; a drop may cause downtime.

Only changes that have been reviewed, conditioned, equipped with rollback/recovery, and approved should enter the `update` step.

## 16. Hands-On Exercise: Synchronizing Staging with Reference

**Context:** The team has a dev database as reference and staging as target. Dev has:

- Table `app.orders` with columns `order_id`, `status`.
- Index `idx_orders_status`.
- View `app.v_order_summary`.

Staging has table `app.orders` but is missing column `status`, missing the index, and has an outdated view. Staging also has table `app.manual_audit` created by the operations team.

### 16.1. Pre-Run Analysis

Diff results may show:

- `status` and the index as Missing on staging.
- The view as Changed.
- `manual_audit` as Unexpected on staging.

However, you cannot conclude `manual_audit` should be dropped just because reference lacks it. You need to identify which team owns the table, whether it holds operational data, and whether any system uses it. If the table must be kept, the team must decide how to manage it or adjust scope/reference; do not generate an automatic drop changelog.

### 16.2. Choosing the Right Direction

`reference-url` points to dev, `url` points to staging. The generated changelog aims to bring staging closer to dev within the selected object scope. If the two URLs are swapped, the result could generate changes to pull dev toward staging — the opposite of the goal.

### 16.3. Review and Testing

1. Capture staging snapshot.
2. Run diff with the proper scope.
3. Generate diff-changelog into a separate draft file.
4. Review adding the column, index, and updating the view.
5. Re-examine any operation that could drop objects.
6. Check existing data before adding constraints or changing types.
7. Apply on a staging clone.
8. Run application tests and re-run diff.
9. Commit approved changesets to the repository and deploy through the pipeline.

### 16.4. Completion Criteria

The exercise is complete only when:

- Reference/target direction is explained accurately.
- Differences are classified and assigned owners.
- Unexpected tables are not automatically dropped.
- Generated changelog is reviewed and tested.
- Post-deployment diff shows no drift outside approved exceptions.
- Data and application behavior are verified separately, not solely via schema diff.

## 17. Self-Check Questions

1. What type of information does Liquibase `snapshot` store? Why is it not a data backup?
2. What is the difference between `snapshot` and `snapshot-reference`?
3. When reference has an object that target lacks, does diff report Missing or Unexpected?
4. How does `diff` differ from `diff-changelog` in output and purpose?
5. Why can swapping `--reference-url` and `--url` generate a reversed changelog?
6. Why does an auto-generated changelog require reviewing every changeset?
7. Is `generate-changelog` suited for onboarding a legacy database or syncing deltas between two environments?
8. If a snapshot was created before a manual change, does it still reflect the current database?
9. Why is diff insufficient to prove business data is identical?
10. When diff reports an unexpected table, why shouldn't you drop it immediately?
11. What could prevent an object from appearing in diff results even though it exists in the database?
12. Why should timestamp, commit, and schema scope be stored alongside a snapshot?

## 18. Key Principles to Remember

- **Snapshot** is a point-in-time record of object/schema state, not a data copy for restoration.
- **Diff** is a comparison report between reference and target; understand Missing, Unexpected, and Changed clearly.
- **Diff-changelog** creates a draft changelog resolving most supported differences; it does not guarantee business correctness automatically.
- **Generate-changelog** builds a baseline from one existing database, different from a delta between two databases.
- Always establish reference as the authoritative source and target as the environment to compare/sync.
- Save JSON/YAML snapshots if reusing them; attach timestamps and scope to avoid stale snapshots.
- Verify schemas, catalogs, metadata read permissions, and diff types before drawing conclusions.
- Check edition, DBMS, and version because supported objects/attributes vary.
- Never substitute schema diff for data reconciliation, backups, integration tests, or runtime checks.
- Review DROP/ALTER changes and dependencies in auto-generated changelogs.
- Never send diff-changelog output straight to production; review, test, inspect SQL, and get approval.
- Re-run diff after deployment to verify the schema within selected scope, then verify data and application behavior separately.
- Store reports/snapshots as internal artifacts because they can reveal database structure.

**Conclusion:** Snapshot, diff, and diff-changelog form Liquibase's toolkit for observing and analyzing schema differences. Snapshot preserves a structural baseline; diff identifies missing, unexpected, or changed state; diff-changelog proposes a set of changesets to align target with reference. Their value depends on choosing the right authoritative source, the right comparison direction, the right object scope, and manually reviewing output. Combined with controlled changelogs, data verification, and CI/CD workflows, teams can detect schema drift early and turn database differences into reviewable, testable, traceable changes.
