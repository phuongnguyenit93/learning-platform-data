# Invalid Checksum After Edits or Upgrades

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Checksums allow Liquibase to detect when an already-deployed changeset differs from its current content. When a checksum does not match, Liquibase typically halts validation to avoid proceeding with an ambiguous migration history.

This lesson belongs to the **Troubleshooting** chapter and focuses on `Validation Failed` or similar errors indicating that the stored checksum of a changeset differs from the checksum Liquibase computes from the current changelog. Causes may include someone editing an old changeset, modifying a referenced SQL file, moving a changelog, deploying different artifacts across environments, or upgrading Liquibase and changing how checksums are calculated. You must distinguish these causes before choosing a remedy, because they carry different implications and risk levels.

## 1. What Is a Checksum in Liquibase?

A checksum is a value Liquibase computes from a changeset's content according to the rules of the running Liquibase version. Liquibase stores this value in the `MD5SUM` column of the `DATABASECHANGELOG` history table when the changeset executes. On subsequent runs, Liquibase recomputes the checksum from the current changeset and compares it against the stored historical value.

The purpose is to protect the immutability of migration history:

- An already-executed changeset is expected to retain its exact execution content.
- If the content changes, Liquibase detects it and requires operators to investigate.
- Teams can distinguish new changes (new changesets) from modifications to an already-deployed change.
- Histories across dev, test, staging, and production can be reconciled by ID, author, filename, and checksum.

A checksum is not a raw copy or hash of the entire changelog file. Liquibase computes it from the changeset's content and internal rules; certain formatting or metadata differences may be handled differently depending on changelog format and version. Therefore, never compute a raw file MD5 yourself to compare against `MD5SUM`.

## 2. Where Does Liquibase Store Checksums?

Deployment information is stored in the `DATABASECHANGELOG` table. Useful columns during investigation include:

| Column | Meaning |
|---|---|
| `ID` | Changeset ID |
| `AUTHOR` | Author declared in the changeset |
| `FILENAME` | Changelog path used by Liquibase for identification |
| `MD5SUM` | Stored checksum |
| `EXECTYPE` | Recorded execution type, such as `EXECUTED`, `RERAN`, or `MARK_RAN` |
| `DATEEXECUTED` | Timestamp when execution was recorded |
| `ORDEREXECUTED` | Execution order in history |
| `DEPLOYMENT_ID` | Identifies the deployment batch if the version/config records this field |

Table name, schema, and case sensitivity depend on Liquibase configuration and the DBMS. The example query below uses default table names:

```sql
SELECT
    id,
    author,
    filename,
    md5sum,
    exectype,
    dateexecuted,
    orderexecuted
FROM databasechangelog
WHERE id = 'DB-4821-add-customer-status'
  AND author = 'customer-platform';
```

Verify which database/schema you are connected to before reading history. An empty result may mean you are looking at the wrong database, the history schema is configured elsewhere, or the changeset has never been recorded in that environment.

## 3. Reading a Checksum Mismatch Message

The message may look like:

```text
Validation Failed:
  1 changesets check sum
  db/changelog/changes/DB-4821-add-customer-status.yaml::
  customer-platform::DB-4821-add-customer-status
  was: 8:OLD_CHECKSUM
  but is now: 8:NEW_CHECKSUM
```

Key details:

- `was`: the checksum currently stored in `DATABASECHANGELOG`.
- `but is now`: the checksum computed from the current changeset.
- The prefix before the colon is Liquibase's checksum format/algorithm version, not an application version or changeset sequence number.
- The ID, author, and path identify which changeset requires investigation.

If both checksums share the same prefix yet differ in value, the content Liquibase hashes has likely changed. If the prefixes differ, examine version/checksum algorithm changes before concluding the changelog was edited. You cannot look at two strings alone and declare the root cause.

## 4. Common Causes

| Cause | Symptom | Verification Direction |
|---|---|---|
| Edited a deployed changeset | SQL/change type in file differs from old artifact | Compare commits and released artifacts |
| Edited an `sqlFile` resource | YAML unchanged, yet external SQL changed | Compare referenced file across artifacts |
| Changed formatted SQL | Content or changeset directives differ | Review entire SQL file and parser version |
| Different artifacts across environments | Same release name, yet checksums differ | Compare commits, digests, and deployment packages |
| Moved/renamed changelog | `FILENAME` or logical path differs | Compare path in `DATABASECHANGELOG` with current changelog |
| Upgraded Liquibase | Checksum prefix or computed value changed | Check old/new versions and release notes |
| Changed dependency/extension | Parser or custom change behaves differently | Compare classpath, extensions, and versions |
| Manual history edit | `MD5SUM` or metadata mismatches artifact | Inspect audit logs and history table write privileges |

A formatting change may not alter the checksum in some cases, yet you should never rely on that to edit old files. Checksum rules can vary by changelog format and version. Always cross-check actual content against the deployed artifact.

## 5. Safe Investigation Workflow

Before running any state-modifying commands, preserve evidence and answer in sequence:

1. In which database, schema, job, and Liquibase version did the error occur?
2. Which changeset failed? How many changesets have mismatches?
3. In which environments and with which artifact did that changeset already run?
4. How does the current content differ from the deployed commit/artifact?
5. Were there changes to SQL/CSV files, includes, properties, extensions, or `logicalFilePath`?
6. Did the error appear after content edits or immediately after a Liquibase upgrade?
7. Do other environments share the same checksum and history?

Do not start with `clear-checksums`, do not edit `DATABASECHANGELOG` directly, and do not add a new checksum value just to get the pipeline green. Those actions can erase traces of the original cause.

### 5.1. Collect Version and Deployment Configuration

Record:

- Actual Liquibase version of the CLI or Spring Boot dependency.
- JDBC driver and loaded extensions/custom changes.
- DBMS, server version, and history schema configuration.
- Master changelog, context/label/DBMS filters, and passed properties.
- Commit, tag, artifact digest, and release timestamp.
- Exact command or job executed, plus the full error message.

Do not inspect only the build file version. The CLI on the runner, build plugin, and runtime dependency may differ. Identify the exact binary/classpath that executed the failing migration.

### 5.2. Reconcile History in DATABASECHANGELOG

Query the exact rows by ID and author, then compare `FILENAME`, `MD5SUM`, `EXECTYPE`, and deployment timestamps. If multiple records exist for the same changeset due to configuration or abnormal history, inspect all of them rather than picking a single row.

Compare that data across environments:

| Environment | Stored Checksum | Artifact/Commit | Liquibase Version |
|---|---|---|---|
| Dev | Recorded | Recorded | Recorded |
| Test | Recorded | Recorded | Recorded |
| Staging | Recorded | Recorded | Recorded |
| Production | Recorded | Recorded | Recorded |

If production and staging hold different checksums when the team expected the same release, halt further rollouts until the discrepancy is explained.

## 6. Determining Whether an Old Changeset Was Edited

Fetch the exact artifact that ran in the failing environment. Do not treat the current working tree as the baseline unless you prove it matches the deployed artifact.

Check:

- `id`, `author`, change payload, SQL, and changeset attributes.
- `preConditions`, `rollback`, `runOnChange`, `runAlways`, `context`, and `label`.
- Files referenced by `sqlFile`, `loadData`, `loadUpdateData`, or `include`.
- File path and `logicalFilePath`.
- Changes introduced by merge, rebase, cherry-pick, or conflict resolution.
- Line ending/encoding differences and how the running version's parser handles the file.

If a changeset has already been deployed to at least one environment, treat it as immutable. Any new business requirement should become a new changeset so all environments apply the same ordered history.

### 6.1. Case: Only SQL/Change Content Was Edited

Old changeset example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-4821-add-customer-status"
      author: "customer-platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
```

If someone changes `VARCHAR(20)` to `VARCHAR(40)` after the changeset already ran, Liquibase detects a checksum mismatch. The right fix is usually restoring the old content and adding a new changeset using `modifyDataType` after assessing the DBMS, data, and application compatibility.

Never edit `MD5SUM` in the database to match the new content. Doing so hides the fact that the actual database may still have the old column type.

### 6.2. Case: A Referenced SQL File Was Modified

Suppose the YAML stays untouched:

```yaml
changes:
  - sqlFile:
      path: sql/DB-4900-backfill-customer.sql
      relativeToChangelogFile: true
```

However, `DB-4900-backfill-customer.sql` was edited after running. You must compare the SQL file itself between the old and new artifacts. A change outside the YAML file can still alter the checksum or execution behavior according to the Liquibase version and format.

For already-backfilled data, editing the SQL and rerunning it can overwrite newer values or process rows a second time. If the outcome needs correction, create a clearly scoped and guarded forward-fix plan.

## 7. Distinguishing Checksum Mismatch from Changelog Path Changes

Liquibase constructs changeset identity from `id`, `author`, and the changelog path (or logical path). If a file is moved or renamed, Liquibase may treat the changeset as a brand-new identity absent from history rather than merely reporting a different checksum.

Read `FILENAME` in `DATABASECHANGELOG` and compare it against the current path. If refactoring is necessary, `logicalFilePath` can help maintain logical identity in supported versions/formats, but test it against a database copy with real history.

Never change `id`, `author`, or logical path to dodge an error. Never add a new `include` pointing to the same changeset via another path without understanding its impact on identity and execution order.

## 8. When a Checksum Mismatch Appears After Upgrading Liquibase

Liquibase can change how checksums are calculated between versions. The `MD5SUM` value carries a checksum version prefix; a different prefix can reflect a new calculation scheme. Some versions handle checksum upgrades automatically during validation/update, while specific scenarios or edits require deliberate handling.

Perform these steps:

1. Record the exact old and new Liquibase versions.
2. Read the release notes/migration notes for checksum, parser, changelog format, and extension changes.
3. Use the exact already-deployed artifact to test on a database copy containing the corresponding `DATABASECHANGELOG`.
4. Run validation and observe the computed checksums, error messages, and metadata updates.
5. Check whether the checksum mismatch affects many changesets or only a single edited changeset.
6. Verify that extensions/custom changes and the JDBC driver are compatible with the new version.
7. Standardize on a single Liquibase version across CI, rehearsal, and production.

Do not conclude every post-upgrade mismatch is harmless. An upgrade can coincide with changelog edits; separate the two causes using artifacts, commits, and concrete history.

### 8.1. The Checksum Prefix Is Not the Liquibase Version Number

For example, `8:...` and `9:...` indicate the checksum mechanism version, not whether the Liquibase CLI is `8.x` or `9.x`. Never infer the binary version from this prefix. Check the version directly from the CLI/runtime and consult the corresponding release notes.

### 8.2. Avoid Upgrading Liquibase Simultaneously with Changelog Changes

Whenever possible, separate the two types of changes:

- Release A: upgrade Liquibase/driver/extensions while keeping changelogs unchanged.
- Release B: modify migration content for business requirements.

This separation makes it clear why a checksum changed. If they must be combined, rehearse with the exact artifact and new version on a copy of production history, and save the comparison results.

## 9. Remediation by Root Cause

| Investigation Finding | Recommended Action to Consider |
|---|---|
| Old changeset edited unintentionally | Restore content from the deployed artifact/commit; add a new changeset for needed changes |
| Referenced SQL file edited | Restore old resource; create a new SQL file and new changeset for new logic |
| Different artifacts across environments | Halt rollout; identify the canonical artifact, digest, and release source; deploy the unified verified artifact |
| Only the file path changed | Reconcile `FILENAME`; test `logicalFilePath` per version and format before release |
| Intentional checksum upgrade | Test per version upgrade guide on a clone; normalize checksums only after verifying content is untouched |
| Changeset designed to change and rerun | Verify `runOnChange`, idempotency, and impact of rerunning |
| History edited manually or signs of tampering | Halt deployment, preserve evidence, and investigate privileges and audit logs with DBA/security |

Do not choose an action simply because it makes the `update` command stop failing. What must be restored is consistency between **migration content, database history, and actual schema/data state**.

## 10. Restoring an Unintentionally Edited Changeset

Recommended procedure:

1. Pause Liquibase jobs in the affected environments.
2. Save the error message, `DATABASECHANGELOG` rows, current artifact, and deployed artifact.
3. Identify the last commit containing the valid changeset.
4. Restore the exact changeset content and all referenced resource files.
5. Verify whether `id`, `author`, and `FILENAME`/`logicalFilePath` match history.
6. Run `validate`, `status`, and SQL preview on a database clone.
7. If schema/data changes are needed, create a new changeset with a new ID and separate rollout plan.
8. After verification, release the unified artifact across environments.

If the old changeset already executed with modified content in one environment, you cannot merely restore the file and assume all databases match. Inspect actual schema and data in every environment; compensating migrations may be needed to bring them into alignment.

## 11. When Should clear-checksums Be Used?

The `clear-checksums` command clears stored checksum values in `DATABASECHANGELOG` on the target database. On the next `update`, Liquibase recalculates checksums for already-recorded changesets and writes the new values according to the current version/configuration. This command affects the database's entire checksum history, not just one specific changeset.

It may be considered when:

- The team has verified that historical changeset content is intact.
- The true cause is a checksum mechanism change from a Liquibase upgrade and the version's upgrade process calls for normalization.
- It has been tested on a database clone with equivalent history.
- Approval, a deployment window, and before/after records are in place.

Never use it simply because:

- A single changeset was edited unintentionally.
- You do not know which artifact ran.
- You want to bypass a validation error in production.
- You want to legitimize unreviewed SQL changes that were already executed.

### 11.1. Command Example and Impact Scope

Depending on CLI version, the command may be invoked as:

```bash
liquibase --defaults-file=liquibase.properties clear-checksums
```

This is a **metadata-modifying** command on the target database. Verify `url`, `defaultSchemaName`, `liquibaseSchemaName`, credentials, and master changelog before running. Never test it on production just to see how it reacts.

`clear-checksums` does not fix changeset content, does not alter schema, and does not restore data. Nor does it prove the new checksum is right. Because of its broad blast radius, do not run it if only a single unexplained changeset has an issue.

## 12. Is validCheckSum a Fix?

Liquibase supports declaring accepted checksums on a changeset via `validCheckSum`. This mechanism can be useful in intentional cases, yet it is not a default fix for checksum mismatches.

Illustrative YAML syntax example (the value must be a verified checksum of that specific changeset):

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-4821-add-customer-status"
      author: "customer-platform"
      validCheckSum: "8:VERIFIED_PREVIOUS_CHECKSUM"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
```

When an old checksum is accepted, Liquibase treats that checksum as valid per the declaration. This **does not cause an already-executed changeset to rerun** to apply new logic. If the change genuinely requires altering schema or data, create a new changeset.

Never use wildcard/`ANY` values to accept every checksum in production. Never add a guessed checksum or one copied from an unknown environment. If there is a legitimate reason to accept multiple checksums, document the artifact, version, environment, rationale, and approver.

## 13. How Do runOnChange and runAlways Differ?

These two attributes control changeset execution behavior, not general-purpose checksum error fixes:

| Attribute | Behavior | Suitable Use Cases |
|---|---|---|
| `runOnChange: true` | Reruns changeset when content changes the checksum per Liquibase rules | View/procedure/function definitions kept in sync with source |
| `runAlways: true` | Runs changeset on every applicable Liquibase update | Intentionally repeatable, safe operations |
| Default | Already-executed changeset does not rerun just because a new update runs | One-time migrations such as creating tables or adding columns |

Example of `runOnChange`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-5201-replace-customer-summary-view"
      author: "reporting-team"
      runOnChange: true
      changes:
        - createView:
            viewName: customer_summary
            replaceIfExists: true
            selectQuery: |
              SELECT id, status
              FROM customer
```

This is an illustrative example; verify the change type and `replaceIfExists` support for your DBMS/version. Never use `runOnChange` for non-idempotent data migrations or DDL with hard-to-repeat side effects. A minor view tweak may fit, whereas an additive balance `UPDATE` changeset usually does not.

`runAlways` demands even greater caution because it reruns on every applicable update. If you merely want to fix an already-deployed changeset, never turn on `runAlways` to mask a mismatch.

## 14. Verification Workflow Using Liquibase Commands

Once the cause is identified and you have a candidate artifact to test, you can use the following commands. Option syntax may vary by CLI version:

```bash
# Check changelog structure and certain rules
liquibase --defaults-file=liquibase.properties validate

# View pending changesets
liquibase --defaults-file=liquibase.properties status

# Generate expected SQL without executing migration
liquibase --defaults-file=liquibase.properties update-sql

# View deployment history
liquibase --defaults-file=liquibase.properties history
```

These commands assist verification, yet do not replace comparing deployed artifacts and actual schema/data state. `update-sql` can still hit a validation error before generating SQL; treat that as a signal to investigate further, not a reason to disable validation.

Some versions include a command to compute a changeset's checksum, often called `calculate-checksum`. How changeset identifiers are passed and command capabilities depend on the CLI version. Run `liquibase help calculate-checksum` or consult documentation for your installed version to confirm syntax; never compute checksums manually with external MD5 tools.

## 15. Things You Should Not Do to Bypass Checksum Mismatches

The following practices make history untrustworthy or conceal database state:

- Editing `MD5SUM` directly in `DATABASECHANGELOG`.
- Deleting `DATABASECHANGELOG` rows so Liquibase reruns the changeset.
- Running `clear-checksums` without knowing the root cause and scope.
- Adding wildcard/`ANY` `validCheckSum` across changesets.
- Disabling validation or ignoring errors via global configuration.
- Using `changelog-sync`/`mark-next-changeset-ran` to mark an unexecuted change as ran.
- Modifying the ID/author/path of a deployed changeset.
- Editing SQL inside a production artifact directly on a runner without commit/review.
- Rolling back blindly just to clear a checksum error.

If unauthorized edits to the history table are suspected, preserve evidence, inspect database privileges and audit logs, and coordinate with DBA/security. Never rewrite history just to make status appear clean.

## 16. Quick Decision Matrix

| Verified Situation | Next Action |
|---|---|
| Old changeset content edited, yet schema deployed per old version | Restore old content/artifact; add a new changeset if changes are needed |
| Old `sqlFile` resource edited | Restore old resource; create a new SQL file and new changeset |
| Only artifacts differ across environments | Halt rollout, select canonical artifact, and deploy uniformly after reconciliation |
| Only file path changed | Reconcile `FILENAME`; test preserving `logicalFilePath` on a clone |
| Checksum changed due to confirmed version upgrade | Rehearse per release guide; consider controlled checksum normalization |
| View/procedure changeset designed with `runOnChange` | Verify edit, rerun safety, and DBMS behavior |
| Changeset checksum differs, yet change intentionally accepted without rerun | Consider specific `validCheckSum` after review; confirm logic needs no rerun |
| Origin unknown or signs of tampering | Halt deployment and investigate; do not alter metadata to silence alerts |

## 17. Preventing Checksum Mismatches in Teams

### 17.1. Keep Deployed Changesets Immutable

- Never edit SQL, change types, or seed data in an already-executed changeset.
- Never replace referenced SQL/CSV files after deployment.
- Never arbitrarily change `id`, `author`, `filename`, or `logicalFilePath`.
- Add new requirements as new changesets.
- When intentional view/procedure updates are needed, evaluate `runOnChange` and dedicated review rules.

### 17.2. Use the Exact Same Artifact Across Environments

Build one artifact from a reviewed commit and promote that exact artifact through test, staging, and production. Do not rebuild from a mutable branch per environment when aiming for the same release. Record digest, commit, and Liquibase version in the deployment log.

### 17.3. Pin Liquibase and Dependency Versions

Manage consistently:

- Liquibase CLI or runtime dependency.
- JDBC driver.
- Liquibase extensions/custom changes.
- Java runtime and parser/resource accessor configuration.
- Master changelog and resource files.

Version upgrades require rehearsal on a copy of production history, reading release notes, and verifying checksum/validation behavior prior to broad rollout.

### 17.4. Review Historical Changes in Pull Requests

CI can warn when a pull request modifies legacy changelog files or already-released resources. Combine `CODEOWNERS`, migration directory protection rules, and approval workflows. CI does not automatically know every changeset executed on every database; pair it with release/metadata records to distinguish new changesets from historical ones.

## 18. Practical Scenario: Mismatch After Upgrading Liquibase

Suppose staging reports:

```text
was: 8:ABC...
but is now: 9:XYZ...
```

while production has not reported errors yet. Work against a clone of staging:

1. Record the Liquibase versions running in staging and production.
2. Confirm both use the same commit, artifact, and resource files.
3. Query `DATABASECHANGELOG` for `ID`, `AUTHOR`, `FILENAME`, `MD5SUM`, and `DATEEXECUTED`.
4. Compare the changeset and referenced SQL files against the deployed artifact.
5. Review release notes on checksum versions, parsers, and extensions.
6. Run `validate` and `status` using the exact new Liquibase version on the clone.
7. Check whether mismatches appear on other changesets as well.
8. If content was not modified and the checksum-version cause is clear, follow the corresponding upgrade guide; consider `clear-checksums` only after rehearsal and approval.
9. Run `update-sql` and verify no unexpected business migrations appear.
10. Save before/after results before planning version promotion.

If the changeset file is found to differ from the production artifact, halt the checksum upgrade procedure and handle it as an unintended content modification. Never use a Liquibase upgrade to legitimize an unexplained edit.

## 19. Checksum Troubleshooting Checklist

- [ ] Recorded the full error, changeset ID, author, filename, and both checksums.
- [ ] Verified actual database/schema and Liquibase version used by the job.
- [ ] Read the matching row in `DATABASECHANGELOG` without editing it directly.
- [ ] Compared the current artifact against the deployed artifact/commit.
- [ ] Checked referenced SQL/CSV files, includes, properties, and logical file paths.
- [ ] Identified which environments have already executed the changeset.
- [ ] Distinguished content edits, path changes, dependency changes, and checksum algorithm upgrades.
- [ ] If old content was edited unintentionally, restored the deployed version.
- [ ] If logic needs changing, created a new changeset or used `runOnChange` intentionally.
- [ ] Used specific `validCheckSum` or `clear-checksums` only with clear cause, testing, and approval.
- [ ] Did not delete history rows, edit `MD5SUM` via SQL, or disable validation to bypass errors.
- [ ] Ran `validate`/`status`/`update-sql` on a clone with equivalent history.
- [ ] Confirmed schema, data, and metadata are consistent before continuing rollout.
- [ ] Recorded decision, evidence, approver, and artifact digest.

**Conclusion:** A checksum mismatch signals that current changeset content and Liquibase history no longer match under the active checksum rules. Verify the artifact, `DATABASECHANGELOG`, referenced SQL files, paths, and Liquibase version before acting. Restore old changesets if modified unintentionally; use new changesets for business changes; only normalize or accept old checksums once the cause is clear and verified. An evidence-based approach keeps `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` deployment history trustworthy across environments and pipelines.
