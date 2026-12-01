# Controlled Checksum Acceptance with validCheckSum

## 1. Objectives and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Learners need to practice verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson belongs to the **Checksums and History** chapter and focuses on the **validCheckSum** attribute: when a checksum that differs from the value recorded in the database can be accepted in a controlled manner, how to declare it, how to verify it, and the limits of this mechanism.

A checksum mismatch usually signals that the current changeset content differs from what Liquibase recorded at deployment time. However, not every difference is a SQL error, nor should every differing checksum be accepted. If `validCheckSum` is used without control, an environment can remain on an old schema while the source changelog describes a new schema.

After this lesson, you will be able to:

- Explain checksums, the `MD5SUM` field, and their relationship to `DATABASECHANGELOG`.
- Distinguish **checksum mismatch**, **changeset identity mismatch**, and **schema drift**.
- Use `validCheckSum` to accept a specific verified checksum.
- Understand checksum version prefixes and why real values must be obtained from the exact Liquibase version.
- Distinguish `validCheckSum` from `clear-checksums`, `runOnChange`, and `runAlways`.
- Establish a review and verification workflow across environments while keeping migration history explainable.

## 2. What Is a Liquibase Checksum?

A **checksum** is a value Liquibase computes from changeset content according to Liquibase's rules and checksum version. When a changeset executes, Liquibase stores the checksum in the **MD5SUM** column of the **DATABASECHANGELOG** table along with its identifier and execution history metadata.

On subsequent runs, Liquibase compares the checksum computed from the current changelog with the stored checksum. If they are incompatible under the active version's validation rules, Liquibase may raise a **checksum validation failed** error.

~~~text
Current changelog source
        |
        v
Liquibase computes current checksum
        |
        v
Compare against DATABASECHANGELOG.MD5SUM
        |
        +-- Matches or accepted --> continue
        |
        +-- Does not match      --> report checksum validation error
~~~

Checksums help detect certain changes to deployed changeset content. They are one part of history-consistency protection—**not a SQL copy, a log of every statement executed, or a security signature for the entire database**.

### 2.1. Checksums Do Not Prove the Schema Is Currently Correct

A matching checksum indicates that the inspected changeset content matches the historical value per Liquibase's mechanism. It does not prove that:

- No DBA altered tables using SQL outside Liquibase.
- Another job did not modify data after migration.
- Indexes are healthy or constraints are currently enforced.
- Business data satisfies new rules.
- Every environment has identical schema and data.

To verify database state, combine `DATABASECHANGELOG` with DBMS system catalogs, reconciliation queries, `validate`, previewed SQL, and business testing.

### 2.2. Checksums Are Not a Security Tool

Do not use Liquibase checksums as a release-origin authentication mechanism, digital artifact signature, or protection against users with database modification privileges. Access control, change control, Git reviews, artifact signing, and auditing must be managed separately.

## 3. What Does DATABASECHANGELOG Store?

`DATABASECHANGELOG` is the history table managed by Liquibase. A row typically contains changeset identification and tracking details such as:

- **ID:** the changeset's `id` value.
- **AUTHOR:** the declared author of the changeset.
- **FILENAME:** the changelog path used for identification.
- **DATEEXECUTED:** the timestamp recorded for execution.
- **ORDEREXECUTED:** the historical execution order.
- **EXECTYPE:** execution type such as `EXECUTED`, `RERAN`, or `MARK_RAN`.
- **MD5SUM:** the recorded checksum.
- **TAG:** tag if the changeset is associated with a deployment milestone.
- Other descriptive, deployment, or tracking fields depending on the Liquibase version.

Exact field names and details vary across versions; when investigating, inspect the environment's actual `DATABASECHANGELOG` schema.

**Changeset identity** is generally based on the combination of **id + author + changelog path**; if `logicalFilePath` is used, the logical path may be used instead of the physical path. The checksum is part of content verification, not the sole identifier of a changeset.

This gives rise to two distinct questions:

1. Is Liquibase finding the right changeset in history?
2. Is the current changeset content acceptable compared to the stored checksum?

`validCheckSum` only relates to the second question. It does not fix wrong IDs, authors, or identifying paths.

## 4. Why Can Checksums Differ?

A checksum mismatch can occur in many situations:

| Cause | What may have happened | Investigation direction |
|---|---|---|
| Edited SQL/changes in an already-run changeset | Intended execution content changed | Compare Git and release history |
| Changed change type or checksum-affecting attributes | Liquibase hashes the changeset content differently | Determine whether the change affects SQL or semantics |
| Differences from Git branches or merges | An environment ran a different version of the content | Reconcile commits/artifacts across environments |
| Liquibase upgrade | Checksum rules/version updated or recomputed | Check version prefix and release documentation |
| Included files or logical paths restructured | May affect changeset identity rather than only checksum | Check ID, author, FILENAME, and `logicalFilePath` |
| Manual edits or out-of-band changes | Source and deployment history are out of sync | Investigate change origin and actual schema |

Do not immediately conclude that Liquibase has a bug. A checksum mismatch is usually a helpful signal that change history needs inspection.

### Distinguish Three Problem Categories

- **Checksum mismatch:** the changeset is identified, but the current checksum is not accepted.
- **Identity mismatch:** Liquibase no longer recognizes the old changeset due to a different id, author, or path.
- **Schema drift:** actual schema/data differs from the state expected by the changelog.

`validCheckSum` can address a well-understood checksum mismatch; it does not fix an identity mismatch or schema drift.

## 5. What Is validCheckSum Used For?

**validCheckSum** allows declaring one or more specific checksums that Liquibase is permitted to treat as valid for a changeset. When the checksum currently stored in `DATABASECHANGELOG` is in the accepted list under supported syntax and version rules, Liquibase can pass that checksum verification step.

The purpose is to **accept an investigated and approved historical difference**, not to tell Liquibase to re-run the changeset and not to ignore arbitrary migration errors.

Illustrative YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: schema-team
      validCheckSum: "8:CHECKSUM_DA_XAC_MINH"
      changes:
        - createTable:
            tableName: feature_flag
            columns:
              - column:
                  name: flag_key
                  type: VARCHAR(100)
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

`8:CHECKSUM_DA_XAC_MINH` is purely an **illustrative placeholder**, not a real checksum, and must not be copied into projects. Replace it with the real checksum gathered from the error, history, or corresponding tool of your active Liquibase version.

This example shows where `validCheckSum` is placed in a changeset. Exact syntax and how multiple values are represented may depend on changelog format and Liquibase version; run `validate` and test on your project's Liquibase version.

### What Does validCheckSum NOT Mean?

- It does not mean the old SQL changes will re-run.
- It does not automatically fix schema or data.
- It does not rewrite changeset source into a newly executed history.
- It does not guarantee the checksum will be accepted across every Liquibase version.
- It does not replace backups, rollbacks, or forward fixes.
- It does not fix changeset identification errors caused by changing ID, author, or path.

**It is strictly a declared exception in checksum verification.**

## 6. When Can validCheckSum Be Considered?

Consider it only after determining **why the old checksum differs from the current checksum** and proving that accepting the difference does not distort migration semantics.

Situations that may be evaluated:

1. **A content difference proven not to alter database outcome**, yet producing a different checksum under a specific version's calculation rules.
2. **A set of environments with known, approved historical checksums**, where actual database contents have been verified equivalent.
3. **A valid historical adjustment requiring upgrade continuity**, where old `DATABASECHANGELOG` rows cannot be manually altered.
4. **A Liquibase upgrade or checksum-version handling** verified against release documentation, where the team needs to accept a specific checksum to support transition.

These cases are not a license to freely edit deployed changesets. Evidence and an accountable reviewer are required.

### Cases Where It Should Not Be Used

- SQL in an old changeset changed logically and the current database has not received the new change.
- The edit changes column types, constraints, indexes, seed data, or business rules.
- It is unknown which environment ran which content.
- The checksum mismatch appears alongside uninvestigated signs of schema drift.
- The sole goal is making a pipeline turn green.
- A new changeset is the proper fix, but the team wants to avoid adding history.

If the changed content has a real effect on the database, **creating a new changeset** is usually the right direction. `validCheckSum` cannot replace a needed migration.

## 7. How to Obtain the Right Checksum

Do not calculate checksums yourself with external MD5 tools or guess values from YAML content. Liquibase uses its own version-specific checksum rules, which may include a version prefix and content normalization.

Reliable sources for investigation include:

- The value in the **MD5SUM** field of the corresponding changeset row in `DATABASECHANGELOG`.
- The current or expected checksum reported in the Liquibase error message.
- Output from the Liquibase tool matching the running version, when that version provides a checksum command or display option.
- Saved prior deployment logs and changelog artifacts.

Illustrative error message example:

~~~text
Validation Failed:
  1 changesets check sum
  path/to/changelog.yaml::2026-11-19-001::schema-team
  was: 8:CHECKSUM_CU
  but is now: 8:CHECKSUM_MOI
~~~

This is **simulated data to explain how to read the error**. In practice:

- **was** usually indicates the checksum recorded in history.
- **but is now** indicates the checksum computed from the current changelog.
- The path, ID, and author help identify the changeset.
- The version prefix must be preserved when using a checksum as a `validCheckSum` value.

Do not copy a checksum from another database just because the changeset name matches. Two environments may have run different content or have different history; verify each environment.

## 8. Version Prefixes in Checksums

Liquibase checksums can follow the general form:

~~~text
<checksum-version>:<checksum-value>
~~~

Illustrative example:

~~~text
8:abc123...
~~~

The leading number indicates the **checksum algorithm/format version** used by Liquibase, not the application version or release number. As Liquibase evolves its checksum calculation across versions, the same changeset can be processed under a different checksum version.

Therefore:

- Do not strip the version prefix when writing `validCheckSum` if the format expects it.
- Do not replace the prefix with the Liquibase product version number.
- Do not assume checksums begin with a fixed digit across all versions.
- Do not compare only the string after the prefix while ignoring the underlying calculation method.
- When upgrading Liquibase, test checksum behavior on a database with history before upgrading production.

**The version prefix is technical checksum metadata.** Take the value from the actual error or active Liquibase tool, not from documentation examples.

## 9. validCheckSum Does Not Re-Run the Changeset

Suppose a changeset was deployed and `DATABASECHANGELOG` stores the old checksum. Current source has a new checksum, and the team has proven the difference is acceptable. When declaring `validCheckSum` containing the old checksum, Liquibase can accept that history.

This **does not mean** the statements inside the changeset are executed again.

~~~text
Initial deployment:
  changeset 001 --> creates column status_code
  DATABASECHANGELOG.MD5SUM = old checksum

Later source has a new checksum:
  Liquibase compares current checksum against history
  old checksum is accepted by validCheckSum
  --> continues checking other changesets
  --> does not re-run changeset 001 just because of validCheckSum
~~~

If a database has never run this changeset, Liquibase processes it under normal update flow using the current source content. Therefore, divergence can arise between an old database that ran earlier content and a fresh database built from current source if the difference actually affects the result.

That is why `validCheckSum` must be restricted to differences proven equivalent, or paired with a new migration plan to bring older databases to the current state.

## 10. How validCheckSum and clear-checksums Differ

These two mechanisms are frequently misused when facing checksum mismatches.

| Criterion | validCheckSum | clear-checksums |
|---|---|---|
| How it works | Declares specific accepted checksums for a changeset | Clears stored checksum values across the scope of the Liquibase command |
| Scope | Tied to the declaring changeset | Typically affects stored checksums in the database's DATABASECHANGELOG |
| Purpose | Controlled acceptance of a historical exception | Instructs Liquibase to recompute checksums on the next eligible update |
| Re-runs SQL of executed changesets? | Not just from declaring validCheckSum | No; does not automatically re-run already-recorded changesets |
| Modifies schema/data? | No | No |
| Risk | Accepting the wrong checksum and masking differing content | Broad impact; can erase old checksum evidence |
| Proper use | Only for specific verified checksums | Only in justified, controlled checksum-maintenance procedures |

**`clear-checksums` is not a "stronger" version of `validCheckSum`.** It does not fix SQL, restore data, or bring the schema back to what the changelog describes.

If only a single changeset has an investigated difference, `validCheckSum` expresses a narrower intent. If the issue involves a checksum algorithm change during a Liquibase version upgrade, follow official upgrade guidance rather than running `clear-checksums` broadly on your own.

## 11. validCheckSum vs. runOnChange and runAlways

| Mechanism | Meaning | Is it a way to accept an old checksum? |
|---|---|---|
| **validCheckSum** | Accepts declared checksums for a changeset | Yes, purposefully |
| **runOnChange** | Allows the changeset to re-run when content changes per Liquibase rules | No |
| **runAlways** | Allows the changeset to run on every eligible update | No |
| **clear-checksums** | Clears stored checksums so Liquibase recomputes them on the next workflow | No |

`runOnChange` usually suits objects designed for replaceable definitions, such as certain views or stored procedures, where source edits must be redeployed. It is not a general choice for released DDL/DML changesets.

`runAlways` suits operations explicitly designed to run on every update; do not use it for non-idempotent operations such as seed `INSERT`s that could duplicate data.

`validCheckSum` only handles checksum verification. If the team wants a changeset to re-run, a different mechanism and goal—along with specific impact evaluation—are required.

## 12. Distinguishing Checksum Mismatch from Path Changes

Liquibase identifies a changeset by ID, author, and changelog path or `logicalFilePath`. Suppose:

~~~text
Before moving:
  db/changelog/legacy/customer.yaml
  id: 2026-11-19-001
  author: schema-team

After moving:
  db/changelog/releases/2026-11/customer.yaml
  id: 2026-11-19-001
  author: schema-team
~~~

Even though content and checksum are identical, changing the path can cause Liquibase to recognize it as a different changeset if the logical path is not preserved. This is an **identity issue**, not merely a checksum mismatch.

`validCheckSum` cannot fix this issue. When restructuring deployed files, review `logicalFilePath` for your Liquibase version, preserve the old identifier, and test on a database with `DATABASECHANGELOG` before applying.

Do not use `validCheckSum` to treat a changeset that is being misidentified as new, because it does not restore the historical identifier.

## 13. Example of Controlling an Old Checksum

Suppose a changeset creates the `report_order_summary` view. A team released the changeset content, then edited a comment or made a content adjustment verified not to alter the actual view definition, yet the checksum computed by the active version differs.

After gathering the old checksum from `DATABASECHANGELOG` and verifying equivalent actual SQL/schema, the team might consider declaring:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-010
      author: reporting-team
      validCheckSum: "8:CHECKSUM_CU_DA_XAC_MINH"
      changes:
        - createView:
            viewName: report_order_summary
            replaceIfExists: true
            selectQuery: >
              SELECT status, COUNT(*) AS total
              FROM purchase_order
              GROUP BY status
~~~

`CHECKSUM_CU_DA_XAC_MINH` is a placeholder and must be replaced with the verified real checksum. `createView` and `replaceIfExists` also depend on Liquibase/DBMS support; verify with your specific version.

Pay special attention: if the `SELECT` logic actually changed, accepting the old checksum **does not update the view on existing databases**. In that case, create a new changeset to update the view, or use `runOnChange` if the object and workflow were designed for it. Never use `validCheckSum` to pretend an old database received new content.

## 14. Can Multiple Checksums Be Declared?

In some Liquibase formats and versions, a changeset can accept multiple known checksums. When doing so, declare them using the officially supported syntax of your changelog format.

One conceptual representation:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-011
      author: schema-team
      validCheckSum:
        - "8:CHECKSUM_CU_A"
        - "8:CHECKSUM_CU_B"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: migrated_at
                  type: TIMESTAMP
~~~

The checksums in this example are placeholders. Before using a list, confirm YAML syntax and support in your exact Liquibase version. Do not assume XML, YAML, JSON, and all distributions accept identical syntax.

**Each value added to the list widens the accepted historical set.** Therefore, every checksum needs its origin, corresponding environment, reason, and approver. Do not add a checksum to the list just because some arbitrary pipeline reported a mismatch.

## 15. Checksum Mismatch Investigation Workflow

When a pipeline reports checksum validation failed, do not edit the changelog immediately. Follow this sequence:

### Step 1: Identify the Exact Changeset

Record:

- Changelog path or `logicalFilePath`.
- ID and author.
- The **was** checksum in the error.
- The **but is now** checksum in the error.
- Liquibase, driver, and DBMS versions.
- Git commit/artifact used in the prior deployment and the current one.

### Step 2: Reconcile Source History

- Inspect Git history for that exact changeset.
- Compare released source content against current source.
- Determine whether SQL, change type, attributes, or structure changed.
- Check whether the change came from a merge conflict, cherry-pick, or release branch.

### Step 3: Verify the Actual Database

- Inspect `DATABASECHANGELOG`.
- Inspect the DBMS schema/catalog.
- Verify affected views, constraints, indexes, or data.
- Look for manual changes outside Liquibase if evidence exists.

### Step 4: Classify the Difference

| Classification | Example | Resolution direction |
|---|---|---|
| Checksum differs only, actual outcome equivalent with evidence | Verified change that does not alter migration outcome | May consider `validCheckSum` |
| SQL content genuinely needs to change | Adding a constraint, changing an expression, fixing data | Create a new changeset |
| Difference caused by path/identity change | Moving a changelog file | Handle `logicalFilePath`/identifier |
| Database drift from manual DBA or app edits | Schema diverges from source | Investigate and write drift-reconciliation migration |
| Difference from Liquibase/checksum version upgrade | Prefix or checksum recomputed | Follow version guidance, test on a copy |
| Executed content cannot be determined | Missing historical artifact/logs | Stop and gather evidence; do not accept guessed checksums |

### Step 5: Review the Decision

A `validCheckSum` change needs a clear justification, exact checksums, affected environments, proof of equivalence, and a post-acceptance verification plan.

## 16. Safe Workflow for Using validCheckSum

The following workflow can be applied once the situation is confirmed genuinely appropriate:

1. **Capture evidence:** save the error message, old/new checksums, commit, Liquibase version, and database details.
2. **Verify old content:** locate the changelog artifact that ran in the environment holding the old checksum.
3. **Compare content:** determine whether the edit is outcome-neutral or altered SQL/migration semantics.
4. **Inspect schema/data:** confirm actual state across every affected environment.
5. **Obtain exact checksums:** take values from history or error output; preserve the version prefix.
6. **Scope narrowly:** accept only known checksums; do not widen with wildcards or vague approvals.
7. **Add `validCheckSum`:** place it in the right changeset using version-supported syntax.
8. **Git review:** require database and release owners to review reason, checksums, and environments.
9. **Validate and test on copies:** test both a database holding the old checksum and a fresh database.
10. **Post-verify:** confirm Liquibase passes checksum checks and the actual schema still satisfies requirements.

If Step 3 reveals a business-logic SQL change, **stop using `validCheckSum` as the sole resolution**. Create a new changeset or an explicit transition plan.

## 17. Multiple Environments with Different Checksums

An application may have DEV, TEST, STAGING, and PRODUCTION. Each database has its own `DATABASECHANGELOG`. If environments ran different artifacts in the past, checksums for the same changeset may not match.

Example:

| Environment | Stored checksum | Current source | Investigation status |
|---|---|---|---|
| DEV | Checksum B | Checksum C | Known that DEV ran an experimental branch |
| STAGING | Checksum C | Checksum C | Matches |
| PRODUCTION | Checksum A | Checksum C | Must verify previously released artifact |

This table is illustrative only. Never add A and B to `validCheckSum` without knowing what content each represents.

A multi-environment workflow:

- Gather actual checksums from each environment.
- Reconcile Git commits and artifacts that actually ran.
- Distinguish harmless differences from actual SQL differences.
- If multiple historical checksums are proven equivalent, consider accepting the exact needed values using supported syntax.
- If an environment genuinely did not receive a SQL change, create a new changeset to bring it to the desired state.
- Afterward, deploy the same reviewed artifact to subsequent environments.

Never treat a successful run in DEV as proof that checksums are properly handled for production.

## 18. validCheckSum and Checksum Versions During Liquibase Upgrades

When upgrading Liquibase, checksum calculation can change according to the **checksum version**. Values stored in `MD5SUM` may carry a version prefix, for example in the form:

~~~text
<version>:<checksum>
~~~

Some Liquibase versions can recognize older checksums and recompute/update them under the new version's workflow. Exact behavior must be checked in the upgrade documentation and tested.

Before upgrading:

1. Record the current and target Liquibase versions.
2. Back up or snapshot a test database with real `DATABASECHANGELOG` history.
3. Run `validate`/`status` on the current version to establish baseline state.
4. Run the new Liquibase version against the copy.
5. Check checksum logs, failing changesets, and changes in `MD5SUM`.
6. Verify schema/data did not change unexpectedly.
7. Add `validCheckSum` only if a specific checksum needs acceptance with valid justification.

**Do not use `validCheckSum` as a substitute for a Liquibase upgrade plan.** Different checksum versions do not automatically mean the changeset's SQL changed; conversely, identical checksum versions do not prove identical content if checksum values differ.

## 19. validCheckSum and Rollback

`validCheckSum` does not declare a rollback and does not directly alter reversal SQL. It only governs whether Liquibase accepts the changeset's checksum.

When rolling back:

- Liquibase still identifies changesets via history and rollback targets.
- Rollback uses the declared rollback steps or the change type's automatic rollback capability.
- Accepting a changeset with `validCheckSum` does not supply a missing rollback.
- If old and new SQL contents differed, verify which version the actual database applied before rolling back.
- Do not assume `validCheckSum` makes rollback identical across environments.

For example, a changeset adds a column with a `DROP COLUMN` rollback. If environment A created the column using old content and environment B using new content, verify structure and data before rolling back. An accepted checksum cannot tell you what data the column holds or whether the application uses it.

## 20. Risks of Overly Broad Checksum Acceptance

Even a specific checksum requires review. Accepting too many values or using unrestricted acceptance mechanisms where supported can strip the team's ability to detect unintended changeset edits.

Risks include:

- Actual SQL changes get treated as valid.
- Older environments retain a different schema than newer environments.
- A mistaken changeset edit is masked instead of being deployed via a new changeset.
- Reviewers lose track of which checksum corresponds to which artifact.
- The pipeline passes `validate` while the database fails business requirements.
- Rollback and recovery become hard to explain because environments ran different content.

**Only accept checksums with clear provenance and the narrowest possible scope.** If you cannot explain why a checksum exists, do not add it to `validCheckSum`.

## 21. Review Checklist for validCheckSum

| Question | Required evidence |
|---|---|
| Is the changeset identified accurately? | ID, author, filename/`logicalFilePath` |
| Where did the old checksum come from? | `DATABASECHANGELOG` or saved Liquibase error |
| Where did the new checksum come from? | Current error or exact-version Liquibase tool |
| Is the version prefix preserved? | Full checksum string |
| How do old and new contents differ? | Git diff / released artifact diff |
| Are SQL and database outcomes equivalent? | Schema/catalog and data checks |
| Is a new changeset needed instead? | Evaluation of logic/DDL/DML impact |
| Which environments are affected? | DEV/STAGING/PRODUCTION history |
| Is the `validCheckSum` syntax supported by our version? | `validate` and testing |
| Is there an audit trail for reviewers/auditors? | Ticket, commit, reviewer, justification |
| Is there post-acceptance verification? | `DATABASECHANGELOG` and schema/data |
| Is `validCheckSum` being used to hide drift? | Investigation of changes outside Liquibase |

If any critical question lacks an answer, keep the pipeline halted and investigate further.

## 22. Practice Scenarios

### Scenario A: Only One Checksum Differs After a SQL-Neutral Change

A table-creation changeset was deployed to production. The team made a content edit verified not to change the SQL/database definition on the active Liquibase version. Production reports a checksum mismatch.

**Handling:**

1. Retrieve the old checksum from `DATABASECHANGELOG` and the new checksum from the error.
2. Inspect the source diff and verify the edit does not change migration outcome.
3. Inspect the actual schema in production.
4. With sufficient evidence, add `validCheckSum` with the exact old checksum.
5. Validate and test on a copy of production before deploying.

Do not assume all comments/whitespace are ignored or yield identical checksums; rely on actual results from your version.

### Scenario B: SQL Edited to Add a New Constraint

The original changeset only created a table. After running in production, the team edited the old changeset directly to add a `CHECK` constraint. Liquibase reports a mismatch.

**Handling:** do not use `validCheckSum` to accept the old checksum and conclude production now has the `CHECK` constraint. Create a new changeset to add the constraint, check existing data, and deploy in order.

### Scenario C: An Environment Holds a Checksum from an Old Branch

DEV has checksum A, STAGING has B, PRODUCTION has C. The team does not know how the branches diverged.

**Handling:** stop bulk-accepting checksums. Collect the artifact/commit from each environment, compare content and actual schema, and classify the differences. Only after proving a specific checksum is equivalent should `validCheckSum` be considered; if logic differs, a state-reconciling migration is needed.

### Scenario D: Changelog Path Changed

A changeset is moved from `db/changelog/legacy.yaml` to `db/changelog/releases/v2.yaml`. ID and author remain unchanged, yet Liquibase treats it as a new changeset.

**Handling:** this is an identity/path issue. `validCheckSum` will not solve it. Review `logicalFilePath` per your Liquibase version and test on a database with history before deploying.

## 23. Recommended CI/CD Workflow

A checksum-governance pipeline can be divided into steps:

1. **Freeze artifact:** record commit, changelog, Liquibase version, and DBMS.
2. **Validate:** check changelog structure and detectable errors upfront.
3. **Status/history:** determine which changesets are considered ran or pending.
4. **Capture mismatch:** if any, save ID, author, path, old/new checksums, and environment.
5. **Classify:** checksum-only, identity/path, schema drift, or changed SQL.
6. **Review decision:** `validCheckSum`, new changeset, `logicalFilePath` handling, or drift runbook.
7. **Test on copies:** include both a fresh database and a database with real history.
8. **Update-sql:** preview the SQL changes that will execute.
9. **Deploy:** use only the reviewed artifact; do not alter source between environments.
10. **Post-verify:** confirm `DATABASECHANGELOG`, schema, data, and constraints/indexes.
11. **Preserve evidence:** accepted checksum, justification, ticket, commit, and reviewer.

Typical Liquibase commands once connection and changelog are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

These commands assist verification and deployment; they do not decide on their own whether a checksum mismatch is harmless. **A `validCheckSum` decision requires human review and evidence.**

## 24. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Copying checksum from another environment | Accepts non-equivalent history by mistake | Get the checksum for the exact changeset/database |
| Dropping the version prefix | Invalid format or lost version information | Preserve the full checksum string |
| Using `validCheckSum` to accept new SQL | Old database never receives new logic | Create a new changeset |
| Using `validCheckSum` to fix a path change | Changeset identity remains broken | Handle `logicalFilePath` |
| Running `clear-checksums` for every mismatch | Wipes old checksum evidence broadly | Use only under controlled upgrade procedures |
| Treating checksums as security signatures | Misjudges level of protection | Use separate artifact controls and auditing |
| Adding every checksum seen in logs | Expands exceptions without provenance | Add only verified and approved checksums |
| Thinking `validCheckSum` re-runs SQL | Database keeps its old state | Use a new changeset or proper re-run mechanism |
| Skipping actual schema checks | Masks drift | Reconcile catalog and data |
| Testing only fresh databases | Misses old production history | Test databases with `DATABASECHANGELOG` |
| Editing already-run changesets to save one changeset | Loses reproducible history | Preserve history; append a new migration |

## 25. Key Takeaways

**validCheckSum** is a mechanism for controlled acceptance of a specific checksum on a changeset. It is useful when a historical difference has been investigated, the exact checksum is known, and evidence confirms acceptance does not hide a schema/data change that must be deployed.

Three principles to uphold:

1. **Investigate before accepting:** distinguish checksum mismatch, identity mismatch, and schema drift; obtain checksums from history or exact-version Liquibase output.
2. **Keep acceptance narrow and evidenced:** keep the version prefix, declare only verified values, review environment scope, and document the reason.
3. **Never substitute for a migration:** if SQL or data semantics must change, create a new changeset; `validCheckSum` does not re-run SQL, `clear-checksums` does not fix the database, and checksums do not prove business state.

When combining immutable changelogs, managed `DATABASECHANGELOG`, schema/data checks, and reviewed CI/CD workflows, a team can handle checksum differences while maintaining transparent, reproducible deployment history.
