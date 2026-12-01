# Detecting Schema Drift from Out-of-Band Changes

A production database can keep running normally even after its structure has diverged from the changelog in the repository. A DBA might add an index to resolve a performance incident, a hotfix might alter a column type directly, or an operational script might create a trigger outside the Liquibase pipeline. These changes are sometimes necessary during emergencies, yet if they are not recorded and brought back under management, environments gradually diverge in structure. This is **schema drift**: the actual schema diverges from the managed or accepted standard state.

This lesson belongs to the **Schema Diff** chapter of the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module. The module aims to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on identifying drift caused by out-of-band changes, using Liquibase to compare schemas, verifying root causes, and bringing valid changes back into migration history.

## 1. What Is Schema Drift?

Schema drift occurs when the real database structure differs from the structure the team expects based on released changelogs, an approved baseline, or a trusted reference database.

A few examples:

- The changelog created `customer.email VARCHAR(80)`, yet a DBA directly altered it to `VARCHAR(255)`.
- An index was manually added in production with no corresponding changeset.
- A foreign key was dropped to handle a data incident and never recreated.
- A trigger or stored procedure body was edited directly, causing behavior to diverge from staging.
- A column was dropped outside Liquibase, while `DATABASECHANGELOG` still marks the column-creating changeset as `EXECUTED`.
- A database was restored from an older backup, losing recent migrations while monitoring history was not updated.

Schema drift is not always an erroneous change. Some manual changes may be valid hotfixes. The problem is that **the change has not been verified, recorded in the managed source, or synchronized across environments**.

### 1.1. Three States to Distinguish

| Concept | Description | Example |
|---|---|---|
| **Desired schema** | Structure accepted by the team as the target, expressed via changelog/baseline or a controlled reference. | A fresh database built from the release changelog. |
| **Actual schema** | Structure physically existing in the database under inspection. | Production at inventory time. |
| **Recorded migration history** | Changesets Liquibase recorded in `DATABASECHANGELOG`. | `001`, `002` marked `EXECUTED`. |

These three states can fall out of alignment. For instance, history records `002` as executed, yet a DBA dropped the column created by `002`. Liquibase may still treat `002` as completed; `status` does not automatically detect the dropped column. You must compare the actual schema against a reference source.

### 1.2. Drift Differs from Pending Changesets

- **Pending changeset:** a changeset within current changelog scope not yet recorded in database history.
- **Schema drift:** actual structure diverging from reference structure, even when all changesets are recorded.

Therefore, `status` reporting zero pending changesets **does not prove the schema has no drift**. Conversely, having pending changesets is not necessarily drift: they may simply be planned new changes awaiting release.

## 2. Sources That Create Drift

| Out-of-Band Change Source | Symptom | Risk |
|---|---|---|
| Direct DBA hotfix | Added index, altered column, dropped constraint. | Changelog and production diverge. |
| Manually executed SQL | Scripts run from a console without committing to the repository. | Impossible to trace who executed it, when, and why. |
| ORM auto-updating schema | Hibernate or another framework adds/alters columns automatically. | Structure changes outside reviewed changesets. |
| Admin tools or extensions | Created triggers, sequences, views, extensions. | Certain objects absent from baseline. |
| Database restore/clone | Restored schema from an old snapshot or another environment. | Lost migrations or unintended leftover objects. |
| DBMS configuration differences | Different collation, default schema, extensions, versions, or native types. | Diff reports differences even without hotfixes. |
| Mid-flight failed migration | Auto-committed DDL or non-transactional changeset left partial objects behind. | History does not mark success, yet schema changed partially. |
| Changes from another app sharing the DB | Another service owns part of the schema. | Easy to misidentify valid objects as drift of the current service. |

Not every difference is a violation. Before fixing anything, determine **object ownership**: the current Liquibase service, the DBA, another application, or the database platform. A shared database can host multiple schema zones with different owners.

## 3. Why Do Checksums and `status` Fail to Detect All Schema Drift?

Liquibase uses `DATABASECHANGELOG` to track processed changesets and checksums to detect certain edits in changeset definitions. Those mechanisms do not continuously inspect the entire live schema against the changelog.

Example:

1. Changeset `001` creates table `customer_record` and is recorded as `EXECUTED`.
2. A DBA runs `ALTER TABLE customer_record DROP COLUMN email` directly.
3. No new changeset is added to `DATABASECHANGELOG`.
4. The changelog in Git remains unchanged; the checksum for `001` still matches what was executed.
5. `status` will not list `001` as pending because history still records it as executed.

In this situation:

- **Checksum** tells you whether the changeset definition changed in a way Liquibase detects.
- **History** tells you Liquibase recorded processing the changeset.
- **Schema comparison** tells you how live objects actually differ from reference.

Never use `clearCheckSums` to cure schema drift. That command handles stored checksums; it does not restore dropped columns, missing indexes, or edited triggers.

## 4. Choosing a Reliable Reference Source

To detect drift, compare the actual schema against a **reference schema**. Result quality depends directly on choosing the right reference.

### 4.1. Common Reference Sources

| Source | When Appropriate | Risk |
|---|---|---|
| Fresh database built from released changelog | Want to see the exact schema produced by the current changelog. | May lack valid DBMS/version differences or config data. |
| Tested and approved staging database | Want to compare production against a standard environment. | Staging itself may have drifted or lack accepted hotfixes. |
| Separately managed snapshot/reference database | Want a controlled schema baseline reusable across pipelines. | Snapshot can lag behind newer releases. |
| Reviewed changelog/baseline built into a temp DB | Want a reference reproducible from version control. | Requires matching DBMS, version, extensions, and key settings. |

**Never assume development is a good reference.** Developers may have run experimental SQL, ORMs may have auto-updated schemas, or environment-specific objects/data may cause development to differ from production.

### 4.2. Reference Must Share the Same Technical Context

Before diffing, verify:

- Same DBMS type and compatible version.
- Same target schemas/catalogs, or an explicit schema mapping.
- Same extensions, collations, encodings, and metadata-affecting features.
- Same Liquibase version, JDBC driver, and relevant extensions.
- Accounts have required metadata read privileges on both reference and target.
- Compared object scope matches application ownership.

If reference is PostgreSQL while target is Oracle, do not treat every physical datatype difference as drift. When multi-DBMS support is required, compare against the **schema contract and business semantics**, not raw type strings alone.

## 5. Using Liquibase `diff` to Detect Differences

Liquibase provides commands to compare a database/reference such as `diff` and generate a changelog from differences such as `diff-changelog`. Comparison direction semantics are crucial:

- **Reference database:** the state treated as standard.
- **Target database:** the database being inspected or the database that may receive updates.
- `diff`: reports differences between reference and target.
- `diff-changelog`: generates a changelog expressing differences in a direction that can bring target closer to reference, depending on object types and support.

Conceptual CLI example:

~~~bash
liquibase \
  --reference-url=jdbc:postgresql://localhost:5432/customer_reference \
  --reference-username=reference_reader \
  --url=jdbc:postgresql://localhost:5432/customer_production \
  --username=drift_reader \
  diff
~~~

This illustrative example uses an approved reference and production as target. A read-only account is appropriate for drift detection if metadata privileges suffice. Credentials must come from secure secret/config sources; never put passwords in commands or logs.

Parameter names, reference config syntax, and CLI flags can vary across versions. Some releases use older invocation styles or command names. Check `liquibase diff --help` for your project's pinned version before wiring into a pipeline.

### 5.1. Reading Diff Results

A diff report may group differences by object type:

| General Result | Example | Investigation Question |
|---|---|---|
| Object only in reference | Reference has index `idx_customer_email`, target does not. | Was the index dropped manually or has target missed a migration? |
| Object only in target | Target has table `legacy_import_tmp`, reference does not. | Is this temporary clutter, another service's object, or a valid hotfix? |
| Object in both with differing attributes | Column `email` has differing length. | Does the difference affect data or the application? |
| Object definition differs | View/function/trigger body differs. | Which logic is the approved version? |
| Cannot compare or unreadable | User lacks privileges or DBMS lacks snapshot support for object. | Is the diff scope missing data? |

Exact section labels and formatting depend on object type, DBMS, and Liquibase version. Never conclude "no drift" if logs show some objects could not be snapshotted or compared.

### 5.2. Diff Direction Is Not an Auto-Fix Direction

If reference is the standard schema and target is production, an object present only in target may be represented as an object to remove so target matches reference. Yet that object might hold real data or belong to another service. **A diff report has no authority to decide which objects get dropped.**

Before using `diff-changelog`, verify reference and target point in the right direction. Swapping the two URLs can generate changesets in the opposite direction.

## 6. Example: Detecting a Manually Altered Column

Suppose the released changelog created the table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: db-team
      changes:
        - createTable:
            tableName: customer_record
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(80)
                  constraints:
                    nullable: false
~~~

Later, a DBA widens the column length in production via direct SQL:

~~~sql
ALTER TABLE customer_record
ALTER COLUMN email TYPE VARCHAR(255);
~~~

The SQL above is PostgreSQL syntax. Other DBMSs have their own type-altering syntax. The changelog and `DATABASECHANGELOG` still record the old state, while the actual schema has `VARCHAR(255)`.

### 6.1. Comparing Against a Reference Database

Build or select a PostgreSQL reference built from the released changelog (`email` column is `VARCHAR(80)`), then diff against production. If both databases share the same schema and proper metadata permissions, the report can surface the column length difference.

Diff tells you **a difference exists**, yet does not answer:

- Which hotfix ticket prompted the DBA's change?
- Does production data contain emails longer than 80 characters?
- Is 255 an approved new requirement?
- What type do staging and other tenants currently have?
- Does the current application assume length 80 in validation or APIs?

This is the business and operational investigation step.

### 6.2. Bringing a Valid Hotfix into History

If widening to 255 is a valid requirement, keep changeset `001` immutable and create a new changeset, for example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-expand-customer-email
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_record
        - columnExists:
            tableName: customer_record
            columnName: email
      changes:
        - modifyDataType:
            tableName: customer_record
            columnName: email
            newDataType: VARCHAR(255)
~~~

This is an example changeset for an existing state with column `email` and a requirement to standardize at length 255. If production already has 255 from the hotfix, the new changeset running on production may require no physical change; however, Liquibase still needs to record history via a clear process. Never assume a repeated `modifyDataType` is always harmless across every DBMS.

On staging or fresh databases still at `VARCHAR(80)`, changeset `002` performs the type expansion. Once deployed uniformly, the changelog becomes the new source of truth. Verify application behavior, data, SQL preview, and rollback (shrinking back to 80 could lose data).

### 6.3. When the Hotfix Is Unacceptable

If the 255 change was unintended and no values exceed 80 characters, the team can plan schema restoration via a new migration or an approved remediation process. Before narrowing, check maximum string lengths, truncation/rounding behavior, and active writers. Never run a narrowing statement just to clear a diff report.

## 7. Generating `diff-changelog` and Reviewing Before Use

Conceptual CLI example:

~~~bash
liquibase \
  --reference-url=jdbc:postgresql://localhost:5432/customer_reference \
  --url=jdbc:postgresql://localhost:5432/customer_test \
  diff-changelog \
  --changelog-file=build/drift-candidate.yaml
~~~

`diff-changelog` can produce a changelog containing changes to move target closer to reference. This output is a **review candidate**, not an automatic patch authorized for deployment.

Review every generated changeset:

- Is the change direction right? Are reference and target swapped?
- Are there unwanted table, column, index, or constraint creations/drops?
- Could dropping or narrowing a column lose data?
- Does it touch objects outside the service's scope?
- Are triggers, routines, privileges, or extensions missing?
- Is the SQL portable and right for the target DBMS?
- Is dependency ordering correct?
- Is rollback feasible and data-preserving?

Never send `diff-changelog` output straight to production just because generation succeeded. Review it like a normal migration pull request, test on a database with representative structure and data, run `validate`, and inspect SQL previews.

## 8. Filtering Comparison Scope to Reduce Noise

A database can hold system objects, extension objects, shared schemas, or objects owned by other services. Comparing everything without scoping can return many unrelated differences.

Factors to control:

| Filter/Scope | Purpose | Watch Out For |
|---|---|---|
| Schema/catalog | Restrict to application-owned schemas. | Default user schemas may vary across environments. |
| Include/exclude objects | Select appropriate tables, views, sequences, indexes, or object types. | Overly broad exclusions can hide real drift. |
| Object owner | Compare only service-owned objects. | Shared objects may have multiple business owners. |
| DBMS features | Identify extensions, types, or native features. | Version differences are not always manual changes. |
| Liquibase metadata | Avoid treating history/lock tables as business schema. | Do not exclude metadata if your goal is auditing those admin tables themselves. |

Liquibase offers options for schemas, catalogs, object types, and include/exclude filters depending on version. Check exact syntax via the running command's help; never apply one generic filter list blindly across every release or extension.

### 8.1. Avoiding Noise from Schema Names

For instance, reference uses schema `app` while target uses `customer_prod`. Diff can report many missing/extra objects unless matching schemas or mappings are configured. Before investigating table by table, verify:

- Reference schema and target schema.
- Default schema and current user schema.
- Whether objects with identical names sit in different schemas.
- Whether auto-generated index or constraint names differ.

If differences stem solely from intentional schema naming configs, document the mapping rather than creating drop/create changesets to force identical names.

## 9. Limitations of Schema Diff

Diff is a metadata tool, not a complete analyzer of application behavior.

### 9.1. Not Equivalent to Data Diff

Two databases can share identical tables, columns, and indexes yet hold different data:

- One environment has 100 million rows, the other has 10 rows.
- One table has duplicate or orphan records.
- Reference data is missing.
- A backfill completed only partway.

Schema diff alone does not prove data contents match. To detect data drift, use invariant queries, counts, batch checksums, source reconciliation, or dedicated data comparison tools. Never pull full production datasets onto developer laptops just to run schema diff.

### 9.2. Not Every Object Is Fully Snapshotted

Comparison coverage depends on DBMS, user privileges, Liquibase Core, extensions, and object types. Differences easily missed or incompletely represented include:

- Procedure/function or trigger bodies with complex native syntax.
- Privileges, roles, ownership, and default privileges.
- Extensions, partitions, synonyms, policies, or DBMS-proprietary object types.
- Expression indexes, partial indexes, operator classes, or storage parameters.
- Materialized views and refresh state.
- Collations, charsets, tablespaces, or instance settings.

Inspect snapshot warnings and command logs. If critical objects could not be read or compared, **never conclude the database has no drift**.

### 9.3. Differences Caused by Version and Normalization

Two instances of the same DBMS on different versions may render metadata or default expressions differently. Liquibase normalizes some attributes, yet cannot guarantee eliminating every discrepancy. Auto-generated constraint/index names, metadata ordering, or type rendering can also yield differences needing interpretation.

Comparing across identical DBMS/versions minimizes noise. When impossible, explicitly define accepted differences and check semantics rather than merely diffing output text.

## 10. Scheduled Drift Detection in CI/CD

Drift can emerge months after a release. A one-off manual diff is insufficient without a recurring workflow and clear remediation owners.

Recommended inspection flow:

~~~mermaid
flowchart TD
    A[Select approved changelog and reference] --> B[Verify DBMS, version, schema, and privileges]
    B --> C[Snapshot/diff reference against target]
    C --> D{Differences found?}
    D -->|No| E[Archive result and timestamp]
    D -->|Yes| F[Classify object and owner]
    F --> G{Valid hotfix?}
    G -->|Yes| H[Write new changeset to record it]
    G -->|No| I[Investigate and plan remediation]
    H --> J[Review, validate, SQL preview, and test]
    I --> J
    J --> K[Deploy under control]
    K --> L[Re-diff and verify schema/data]
    L --> E
~~~

### 10.1. When Should You Run It?

- After a direct DBA hotfix.
- Prior to a release containing significant DDL.
- After a database restore, clone, or refresh.
- On a recurring schedule for production or audited databases.
- After taking over a database from another team or onboarding legacy into Liquibase.

Frequency should reflect change velocity, risk, and snapshot cost. On very large databases, schema snapshots are usually lighter than data diffs, yet metadata load and access permissions still require evaluation.

### 10.2. Pipelines Need a Reproducible Reference

A trustworthy reference should be built from a released changelog commit using the exact Liquibase version and matching DBMS config, or pulled from a tightly controlled standard environment. Never arbitrarily pick a mutating development database as the baseline.

Archive evidence:

- Changelog commit/version and Liquibase Core/driver versions.
- DBMS/version and compared schemas.
- Snapshot timestamp and redacted reference/target identifiers.
- List of differing objects and filters used.
- Classification decision, approver, and remediation changeset.

Never store passwords, tokens, or sensitive data inside diff artifacts.

## 11. Bringing Valid Manual Changes Back Into Process

Not every hotfix must be reverted. If a DBA added an index to resolve an incident and the team decides to keep it, bring that change into version control:

1. Gather the rationale, executor, timestamp, and original SQL.
2. Inspect the current object across all relevant environments.
3. Determine whether the change can be expressed via Liquibase change types or requires native SQL.
4. Create a new changeset with stable ID/author/path.
5. Test from both a hotfix-free database and a database that already has the hotfix.
6. Choose an appropriate history sync strategy if target already holds the DBA-created object.
7. Update operational docs and enforce that future changes flow through the agreed process.

### 11.1. Avoid Creating a Changeset That Collides with Existing Objects

Suppose production already has index `idx_customer_email` created by a DBA, while staging does not. Adding a `createIndex` changeset and running it directly on production may fail because the index already exists. An `indexExists` precondition with `MARK_RAN` can be considered in a verified baseline/onboarding design, provided you compare the full actual index definition (columns, order, uniqueness, predicate, expression, schema). Matching names alone is not enough.

Another strategy is separating index-creation changesets for environments lacking it while recording equivalent state in production via an approved baseline procedure. Test on both a production copy and staging before release. Never directly edit history just to force a command through.

### 11.2. If the Hotfix Is Invalid

If an out-of-band change is rejected:

- Assess whether the object can be safely dropped or reverted.
- Identify data or applications already depending on the object.
- Write a new remediation changeset against the real state.
- If a restore is required, verify backups and recovery plans.
- Never use `diff-changelog` to auto-drop objects without confirming ownership.

## 12. Workflow for Investigating Unexpected Drift

When diff detects differing objects, proceed in order:

### Step 1 — Verify the Comparison

Check that reference/target point in the right direction, DBMS matches, database/schema match, and tool versions match. Verify filters, object types, default schema, and snapshot privileges.

### Step 2 — Identify Object and Ownership Scope

Record object name, object type, schema, differing attributes, and responsible service/owner. If the object belongs to another system, coordinate with its owner before changing anything.

### Step 3 — Cross-Check History

Search related changesets in `DATABASECHANGELOG`, checking ID/author/FILENAME/EXECTYPE/MD5SUM and release commits. Liquibase history does not reflect unrecorded manual SQL.

### Step 4 — Trace Origin

Check DBMS audit logs, hotfix tickets, DBA scripts, pipeline logs, ORM changes, and restore timestamps. Never guess who made a change solely from diff output.

### Step 5 — Assess Impact

Check data, index usage, query plans, locks, dependencies, privileges, and application versions. An extra index might cause no functional bug yet consume storage; a missing foreign key might allow orphan rows.

### Step 6 — Choose Action

| Classification | Resolution Path |
|---|---|
| Valid hotfix to keep | Author a new changeset describing the accepted state and sync environments. |
| Unintended reversible change | Author a remediation changeset or tested restore procedure. |
| Intentional config/DBMS difference | Document mapping/exception and adjust comparison scope. |
| Object owned by another service | Confirm owner, exclude from scope if appropriate, track via owner's workflow. |
| Insufficient diff evidence | Gather fuller snapshots, metadata privileges, or manual inspection before concluding. |

### Step 7 — Post-Remediation Verification

Re-run diff across the identical scope and cross-check history against live schema. If the change touches data, run separate invariant/data-validation queries. Archive results and decisions so future audits know why an exception was accepted.

## 13. Combining with Spring Boot and Schema Change Governance

In a Spring Boot application, Liquibase can run at startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/master.yaml
~~~

If Hibernate/JPA is also configured to auto-update schemas, such as `ddl-auto=update`, drift can occur outside the changelog. Establish a single authoritative owner for DDL, use schema validation, and manage changes through Liquibase.

Coordination principles:

- Runtime application accounts hold only necessary runtime privileges; migration accounts hold separate DDL privileges.
- DBA hotfixes require a ticket, script, verification, and a follow-up step to bring them back into the changelog.
- Diff pipelines need references built from released artifacts or managed standard databases.
- `DATABASECHANGELOGLOCK` coordinates Liquibase runs, yet cannot block DBAs or other apps from running direct SQL.
- After deployment, inspect history, schema, and application behavior—not just `status`.

## 14. Verified Hands-On Exercise

**Context:** a customer service manages table `customer_record` with Liquibase. The changelog creates `email VARCHAR(80)` and an index on email. An administrator widens the column directly in production to `VARCHAR(255)`.

### Phase A — Build Reference and Target

1. Provision a PostgreSQL test database from the released changelog; this is reference.
2. Create a target copy from a state sharing identical migration history.
3. On target, run the hotfix SQL widening `email` to `VARCHAR(255)`.
4. Verify history did not change merely because manual SQL ran.

### Phase B — Detect Drift

1. Run `liquibase diff` with reference and target in the right direction.
2. Check whether the report highlights the column type difference.
3. Cross-check column metadata using DBMS-appropriate queries.
4. Run `status` and observe why the old changeset still appears deployed.
5. Record diff limitations and attributes requiring extra verification.

### Phase C — Bring Hotfix into Changelog

1. Leave the initial table-creation changeset untouched.
2. Add a new `modifyDataType` changeset to standardize length at 255.
3. Run `validate`, `status --verbose`, and `update-sql` against reference/target.
4. Test from both a fresh database and a database that already has the hotfix.
5. Confirm zero data loss, verify apps can read/write emails longer than 80 characters, and confirm history shows the new changeset.

### Phase D — Verify Convergence

1. Provision a fresh test database from the complete changelog.
2. Apply forward changesets onto the hotfixed target via a verified workflow.
3. Re-run diff between the new standard reference and target.
4. Reconcile schema and data separately.
5. Document intentionally accepted differences.

### Passing Criteria

- Able to explain why `status` and checksums do not automatically catch all schema drift.
- Used the right reference/target when running diff.
- Distinguished valid drift, unintended drift, and configuration differences.
- Knows how to review `diff-changelog` before applying.
- Captured valid hotfix in a new changeset without editing historical changesets.
- Produced post-remediation diff results and data/application checks.

## 15. Checklist for Detecting and Handling Schema Drift

- [ ] Reference schema clearly identified with owner and version/commit.
- [ ] Reference and target share DBMS/version or differences are explained.
- [ ] Verified JDBC URL, database, schema, catalog, and metadata privileges.
- [ ] Verified reference/target direction before running `diff-changelog`.
- [ ] Object scope and include/exclude filters documented.
- [ ] Reviewed snapshot warnings and uncomparable object types.
- [ ] Distinguished schema drift from pending changesets and data drift.
- [ ] Cross-checked `DATABASECHANGELOG`, checksums, and deployment history.
- [ ] Identified owner and origin of every discrepancy.
- [ ] Never dropped objects or applied `diff-changelog` output straight to production.
- [ ] Valid hotfixes captured in new changesets; legacy history preserved untouched.
- [ ] Rejected changes have a verified remediation/restore plan.
- [ ] Tested on representative databases and across all supported environments.
- [ ] Post-remediation diff re-run and schema/data/behavior verified.
- [ ] Recurring schedule, archived reports, and clear drift remediation owners established.

## 16. Self-Check Questions

1. What is schema drift? Why can a valid hotfix still create drift?
2. How do desired schema, actual schema, and migration history differ?
3. Why does `status` reporting zero pending changesets fail to prove the schema has not drifted?
4. Does a changeset's checksum detect a DBA directly dropping a column?
5. By what criteria should a reference database be chosen?
6. In Liquibase diff, what roles do reference and target play?
7. Why can swapping reference and target generate dangerous changesets?
8. Can `diff-changelog` replace migration review? Why or why not?
9. How does schema diff differ from data diff?
10. Which object types may not be snapshotted or compared completely?
11. How do you distinguish drift from intentional DBMS configuration differences?
12. When a DBA adds a valid index in production, what must be done so environments converge?
13. Why shouldn't you automatically drop objects found only in target?
14. How do you organize periodic drift checks in CI/CD without arbitrarily using development as the reference?

## Conclusion

Detecting schema drift requires comparing the **live schema against a trustworthy reference**, not merely inspecting changeset history or checksums. Liquibase `diff` and `diff-changelog` help identify and describe differences, yet results must be classified by owner, root cause, data impact, and DBMS before making fixes. Accepted hotfixes must be brought back into the changelog via new changesets; invalid changes require verified remediation or restoration. Combining periodic diffs, SQL reviews, `DATABASECHANGELOG` reconciliation, and data/application checks enables `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to keep environments aligned and maintain traceable deployment history.
