# Creating Snapshots for Comparison and State Tracking

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; we practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Schema Diff** chapter focuses on creating a **snapshot** to record a database's structural state at a point in time, using snapshots as comparison evidence, and tracking state across deployments.

Snapshots help answer questions such as: which tables, columns, keys, and indexes existed in the database before a release? After migration, which objects appeared or changed? Does staging still match the accepted standard schema? Where did a manual DBA change cause the database to drift from the changelog?

In Liquibase, a snapshot is a structured representation of the database objects the tool can read at capture time. Snapshots are useful for schema comparison, inventorying, baselining, and drift investigation. However, **a snapshot is not a database backup, not a copy of business data, and cannot restore a database on its own**. Understand this boundary clearly before introducing snapshots into a release workflow.

## 1. What Is a Snapshot?

A **schema snapshot** is a structured record of database metadata state at a point in time. Depending on the DBMS, Liquibase version, access privileges, and configured scope, a snapshot can describe objects such as:

- Catalogs and schemas.
- Tables, columns, datatypes, nullability, and defaults.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Indexes, indexed columns, uniqueness, and certain index attributes.
- Views and view definitions.
- Sequences along with supported configuration attributes.
- Functions, procedures, triggers, synonyms, types, or other specialized objects if supported by the snapshot generator.

One way to visualize it:

~~~text
Database at time T
       |
       v
Liquibase reads metadata via JDBC/DBMS
       |
       v
Snapshot generator
       |
       v
Structured snapshot
       |
       +--> Save artifact for traceability
       |
       +--> Use as inventory evidence
       |
       +--> Support diff / baseline analysis
       |
       +--> Compare before and after release
~~~

A snapshot describes what the tool can observe and represent; it does not necessarily cover every internal DBMS attribute. Some objects may be unsupported, filtered out, hidden by permissions, or normalized in Liquibase's own way.

**A snapshot is a structural capture, not a capture of full runtime state.** It does not replace checking data, effective privileges, locks, replication, active transactions, or application behavior.

## 2. Distinguishing Snapshot, Backup, Changelog, and DATABASECHANGELOG

These concepts are related but solve different problems:

| Concept | What Does It Record? | What Is It Used For? | Can It Restore the Database Itself? |
|---|---|---|---|
| **Schema snapshot** | Readable structure/object metadata | Inventorying, comparison, state tracking | No |
| **Backup / physical backup** | Data and structure via DBMS backup mechanism | Restoring a database or part of it | Potentially, via restore workflow |
| **PITR / transaction log backup** | State recoverable to a timestamp/log position | Incident recovery | Yes, if configured and logs remain intact |
| **Liquibase changelog** | Desired changes declared as changesets | Versioning migrations | Not directly; may contain rollbacks |
| **DATABASECHANGELOG** | History of changesets recorded as processed by Liquibase | Tracking migrations, checksums, and order | No |
| **Git tag / release artifact** | Source code and changelog version | Code/release traceability | No |

For example, a snapshot tells you the `invoice` table has a `status VARCHAR(30)` column, but it does not contain all `invoice` rows. If a migration accidentally deletes data, a snapshot cannot recover lost rows. You need backups/PITR or an appropriate data recovery source.

Conversely, a backup can restore a database but does not necessarily tell you which change came from which changeset. `DATABASECHANGELOG` provides migration traceability but does not prove the actual schema is still intact if someone manually altered the database after Liquibase ran.

A sound governance process combines these forms of evidence rather than forcing one mechanism to replace all others.

## 3. What Tasks Do Snapshots Serve?

### Saving Pre- and Post-Release State

Capturing a snapshot before applying migrations establishes the initial state baseline. After `update` and postflight checks, capturing a new snapshot enables analyzing what changed.

### Detecting Schema Drift

Comparing current state against an approved standard snapshot helps identify objects added, dropped, or modified outside the changelog. For instance, production shows an index manually created by a DBA that is absent from the changelog.

### Establishing a Baseline

When onboarding a legacy database, a snapshot helps inventory existing state and cross-check against a baseline changelog before using `changelog-sync`. It supplies structural evidence so the team can decide which changesets truly match what already exists.

### Supporting Incident Investigation

If a migration causes an error, before-and-after snapshots can help the team see which objects changed. Still, combine them with Liquibase logs, `DATABASECHANGELOG`, data queries, application logs, and backups.

### Multi-Environment Governance

Snapshots of development, staging, and production can be archived alongside a release ID for cross-comparison. If environments have intentional configuration differences, explicitly document acceptable differences rather than expecting byte-for-byte identical snapshots.

## 4. Capturing a Snapshot with Liquibase

Liquibase provides the CLI **snapshot** command to generate a snapshot representation from the configured database. Depending on version and distribution, the command may support writing output to a file via an output-file option.

Illustrative example:

~~~shell
liquibase --url="jdbc:postgresql://db-host:5432/customer_db" --username="snapshot_reader" snapshot --output-file="artifacts/customer-schema.json"
~~~

This example omits real passwords. In CI/CD, supply credentials through a secret store or runner security mechanism. Exact option names, argument positions, and output formats must be confirmed for your installed Liquibase version via CLI help and accompanying documentation. Never assume all versions share identical options or snapshot formats.

Before capturing:

1. Confirm the exact URL, database, schema, and role.
2. Determine the schema/object scope to capture.
3. Verify metadata read privileges.
4. Pin Liquibase and JDBC driver versions.
5. Confirm no other DDL migration is modifying the schema concurrently.
6. Record the release/commit or reason for taking the snapshot.

After capturing:

- Verify the command exits successfully.
- Verify the artifact was created, is non-empty, and parses cleanly in the version's format.
- Confirm the snapshot covers the intended database/schema and scope.
- Spot-check representative objects against DBMS metadata.
- Store the artifact in versioned storage or artifact storage with a retention policy.
- Attach provenance: timestamp, environment, DBMS/version, Liquibase/JDBC versions, commit, and filters.

If your Liquibase version's snapshot command prints directly to console instead of a file, use the supported output mechanism or capture the artifact via a reviewed pipeline. Do not write ad-hoc snapshot parsing scripts without verifying the format.

## 5. Identifying the Exact Database and Capture Time

A snapshot is only useful when you know where it came from and when it was created. Before capturing, verify database identity via a DBMS query.

PostgreSQL example:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS connected_role,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    current_setting('server_version') AS server_version;
~~~

The result should match the approved target. If running through a proxy or managed service, server address may not correspond directly to the hostname in the JDBC URL; cross-check infrastructure metadata.

A snapshot should carry an explicit capture timestamp, preferably normalized to UTC in storage systems. Distinguish among:

- **Capture start time**.
- **Capture end time**.
- **Release or migration point** the snapshot represents.
- **Artifact storage and verification time**.

Reading metadata can take time, and not every DBMS guarantees that an entire snapshot reflects a consistent transactional snapshot if the schema changes concurrently. Therefore, avoid running parallel DDL during capture; if strict consistency is needed, coordinate a maintenance window or DBMS-appropriate snapshot/metadata locking.

Do not record passwords, tokens, or full connection strings in snapshot metadata or artifact filenames.

## 6. Snapshots Do Not Automatically Contain Business Data

A Liquibase snapshot primarily captures schema metadata. Do not expect it to contain row contents such as:

- Customer names, emails, or addresses.
- Invoice amounts and statuses.
- Recorded transactions.
- Individual record values needed for recovery.
- Complete runtime sequence state or database caches.

Some sequence metadata such as start value, increment, min/max, cache, or cycle may be supported by the snapshot generator, but that does not mean the snapshot records the exact current issued value or the last number consumed by the application. Behavior depends on the DBMS and snapshot generator.

When data verification is needed, create separate **data assertions**, such as row counts, NULL counts, orphan counts, or business checksums. Do not embed sensitive data inside snapshots merely as evidence; prefer aggregated verification results.

When data recovery is needed, use backups/PITR or appropriate data storage mechanisms. Schema snapshots only support before/after structural analysis.

## 7. Access Privileges and Snapshot Completeness

Liquibase must read metadata through JDBC and DBMS catalogs/system views. The snapshot account should have necessary read privileges on schemas/objects within comparison scope, without needing DDL rights if it is only taking snapshots.

Privilege groups to verify:

- Privileges to view schemas, tables, columns, and constraints.
- Privileges to view indexes, sequences, and views.
- Privileges to read function/procedure/trigger metadata if required.
- Privileges to view objects in schemas outside the default schema.
- Catalog privileges appropriate to the DBMS.
- Privileges to access metadata managed by extensions or specialized features.

A snapshot missing objects may be caused by:

1. The account lacking metadata read privileges.
2. The schema falling outside the selected scope.
3. The object type not being supported by the snapshot generator.
4. The object being excluded by a filter.
5. The DBMS/version representing metadata differently.
6. The object genuinely not existing.

Never conclude an object does not exist solely because it is absent from a snapshot. Verify permissions, schema, and filters; if needed, use an approved inspection account or query DBMS metadata directly.

**Do not use a superuser account by default for every snapshot.** A dedicated read account reduces risk and proves the snapshot was captured within known privilege boundaries.

## 8. Choosing Schema and Object Scope

A database may contain business schemas, admin schemas, Liquibase metadata tables, system objects, and extensions. Snapshotting everything can produce huge, noisy artifacts; snapshotting too narrowly misses critical differences.

Define a scope list:

| Object Group | Example | Decision |
|---|---|---|
| Business schemas | app, billing, customer | Usually include |
| Tables and columns | invoice, customer, payment | Include |
| Constraints and indexes | PK, FK, unique, check, index | Include |
| Views/functions/triggers | application-owned logic | Include if managed |
| Sequences/identities | ID generators | Include if relevant |
| Liquibase metadata | DATABASECHANGELOG, DATABASECHANGELOGLOCK | Usually exclude from business schema snapshot |
| System objects | internal DBMS catalogs | Exclude from application scope |
| Extensions/external objects | extensions, DBA-managed objects | Based on ownership and policy |

If using filters, record the exact filter used at capture time. Two snapshots can only be compared meaningfully when scopes match. Snapshot A covering `app` and `billing` while Snapshot B covers only `app` creates scope differences rather than true drift.

Depending on version, Liquibase provides parameters to select schemas/catalogs or object types for snapshot/diff. Verify actual supported options; do not copy flags across versions without checking.

## 9. Naming and Storing Traceable Snapshots

Artifact names should convey environment, release, timestamp, and scope. Example:

~~~text
customer-prod-before-release-2.4.1.json
customer-prod-after-release-2.4.1.json
customer-staging-release-2.4.1.json
~~~

Avoid generic names like `latest.json` that get continually overwritten if historical traceability is needed. You can store external metadata alongside the artifact in your storage system:

~~~yaml
artifact:
  name: customer-prod-after-release-2.4.1
  environment: production
  database: customer_db
  schema_scope:
    - app
  captured_at_utc: "2026-11-19T10:30:00Z"
  release_id: "customer-service-2.4.1"
  changelog_commit: "<reviewed-commit>"
  dbms: "PostgreSQL"
  dbms_version: "16"
  liquibase_version: "<pinned-version>"
  jdbc_driver_version: "<pinned-version>"
  filters: "application schemas; exclude Liquibase metadata"
  purpose: "post-deployment schema evidence"
~~~

This is an illustrative metadata template, not a mandatory Liquibase JSON snapshot structure, and does not require creating extra files in labs. Organizations can store these fields in an artifact catalog, pipeline metadata, or release record.

Artifacts should be protected from tampering after acceptance. You can use immutable artifact storage, versioning, or SHA-256 checksums generated by the storage/pipeline system. A file checksum detects whether the artifact was altered, though it does not prove the original snapshot was complete or the source database was correct.

## 10. Before- and After-Migration Snapshots

A release workflow can capture snapshots at two points:

~~~text
Release candidate
     |
     v
Preflight + target verification
     |
     v
SNAPSHOT BEFORE
     |
     v
Review SQL / Liquibase update
     |
     v
Postflight schema + data + app
     |
     v
SNAPSHOT AFTER
     |
     v
Compare / review / archive evidence
~~~

The before-snapshot provides the starting state. The after-snapshot provides the resulting state. When comparing them, the team can verify whether the migration created the expected tables/columns/constraints/indexes and whether any unplanned objects appeared.

Do not expect two snapshots to differ strictly by the exact objects listed in the changesets. Some DBMSs modify metadata automatically; migrations may create supporting sequences or indexes; operators may perform other valid changes during the deployment window. Every difference must be classified.

A post-release report should include:

- Added objects.
- Dropped objects.
- Objects with changed definitions.
- Unrelated or pre-approved differences.
- Objects that could not be compared due to DBMS/permission limits.
- Additional data/application checks required.

## 11. Using Snapshots with `diff` and `diff-changelog`

Liquibase can compare a reference database with a target using the **diff** command. During this process, the tool gathers metadata snapshots from both sides to analyze differences.

Example:

~~~shell
liquibase --url="jdbc:postgresql://target-host:5432/customer_stage" --username="diff_reader" --reference-url="jdbc:postgresql://reference-host:5432/customer_reference" --reference-username="reference_reader" diff
~~~

**diff** produces a difference report and does not apply DDL to the database. Results depend on reference/target direction: reference is the desired state, target is the side being compared.

The **diff-changelog** command can generate a changelog describing changes needed to bring target closer to reference:

~~~shell
liquibase --url="jdbc:postgresql://target-host:5432/customer_stage" --username="diff_reader" --reference-url="jdbc:postgresql://reference-host:5432/customer_reference" --reference-username="reference_reader" diff-changelog
~~~

The generated changelog is only a technical proposal; save output separately, review DROP/ALTER/constraint/index changes, and test on a compatible database before updating.

Snapshot artifacts serve as stored state evidence and can support comparison workflows. Directly using a snapshot as an offline input/reference, if needed, depends on capabilities and formats supported by your specific Liquibase version. Never assume an arbitrary JSON snapshot file can be passed into every `reference-url` option. When comparing saved snapshots, use the exact snapshot/offline mechanism documented for your version or build a reference database from a verified changelog.

## 12. Snapshot and `generate-changelog` Differ

Two operations are frequently confused:

- **snapshot**: records a representation of current database state.
- **generate-changelog**: creates changesets describing current database structure to bring it under Liquibase management.

Example commands:

~~~shell
liquibase snapshot --output-file=artifacts/customer-schema.json
liquibase generate-changelog --changelog-file=db/changelog/baseline.yaml
~~~

Output file syntax and options must be verified per version. A snapshot is not a changelog and does not imply changesets have been applied.

**generate-changelog** can build a changelog from an existing database, but its output needs review: object names, dependency order, DBMS-specific SQL, rollbacks, and which objects should be managed. Never run `generate-changelog` on production and automatically apply its output back onto the same database.

When onboarding an existing database, snapshot aids inventory and comparison; `generate-changelog` produces a baseline proposal; `changelog-sync` can record corresponding changesets once the actual schema is proven equivalent. The three steps serve distinct purposes and require control.

## 13. Snapshot Is Not the Sole Evidence Alongside `DATABASECHANGELOG`

A release should combine snapshots with Liquibase history:

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted,
    orderexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

This query assumes metadata resides in the `public` schema; adjust to match your actual configuration.

`DATABASECHANGELOG` answers: which changesets has Liquibase recorded? A snapshot answers: which schema objects were observed at capture time? Both sources should align logically, yet neither replaces the other.

For example, a changeset creating an index appears in `DATABASECHANGELOG`, but a DBA later dropped the index. A fresh snapshot will omit the index even though history marks the changeset as executed. That is a sign of schema drift.

Conversely, a snapshot shows an index exists while `DATABASECHANGELOG` has no changeset creating it. The index may have been created manually or by another tool. The team must decide on baselining/reconciliation instead of running blind updates.

Never manually edit `DATABASECHANGELOG` just to make a snapshot "match." Find the root cause and create a migration or adjust history through an official reviewed process.

## 14. Snapshots Across Multiple Environments

Development, staging, and production may differ due to configuration, DBMS version, features, or data. Snapshots aid comparison but should not enforce that every difference is an error.

Example:

| Environment | Role | Snapshots to Store |
|---|---|---|
| Development | Where schemas are developed | Snapshots before/after major changes or release candidates |
| Integration test | Verifies changelogs from a clean database | Post-update state snapshot if evidence is needed |
| Staging | Simulates production and acceptance | Snapshots before/after release candidates |
| Production | Live serving state | Snapshots before/after critical migrations, per ops policy |
| Tenant database | Per-tenant isolated state | Artifacts tagged with tenant/database identity and release |

If production has DBA-managed specialized objects, document ownership and reason for divergence. If tenants have separate schemas, snapshots must tag the exact tenant/schema; never overwrite a single generic filename that obscures which tenant it came from.

Use identical object scopes and filters when comparing. If staging and production differ in DBMS or version, some differences may be platform characteristics rather than schema drift.

## 15. Snapshots and Schema Drift Detection

**Schema drift** is the divergence between actual database state and the desired/recorded state in changelogs or standard snapshots. Causes may include:

- Manual DBA changes without creating a changeset.
- Partially executed migrations.
- Deployed hotfixes not yet backported.
- An environment missing a changeset or using different filters.
- An application/ORM auto-generating DDL outside Liquibase.
- Objects dropped or modified by another tool.
- Snapshots taken with insufficient privileges or incomplete scope.

A drift detection workflow:

1. Select the approved standard snapshot or reference database.
2. Verify target identity, DBMS/version, and schema scope.
3. Capture a current snapshot or run diff across both databases.
4. Classify missing, unexpected, and changed objects.
5. Cross-check `DATABASECHANGELOG`/checksums and release commits.
6. Identify valid changes, hotfixes, out-of-ownership objects, or errors.
7. Create forward-fix changesets or update the baseline process if needed.
8. Test and capture a new snapshot after remediation.

Do not automatically generate and apply `diff-changelog` for every drift item. An extra table might hold data that must be preserved; a differing constraint might reflect a business decision; an index absent from reference might have been added to handle production load. Humans must review the meaning of each difference.

## 16. Snapshots and DBMS-Specific Objects

Snapshot generators do not necessarily represent every object across every DBMS identically. Inspect objects critical to your system:

- **PostgreSQL:** sequences, extensions, partitions, policies/RLS, functions, triggers, materialized views, and index methods.
- **Oracle:** packages, synonyms, sequences, materialized views, triggers, and proprietary datatypes.
- **SQL Server:** schema-bound objects, stored procedures, triggers, sequences, identities, and index options.
- **MySQL:** engine/table options, triggers, routines, events, and collations.
- **SQLite:** limitations on object types and constraint/index representation.

This list illustrates potential differences to examine; actual snapshot support depends on Liquibase version, DBMS, JDBC driver, and extensions. If an object is missing, verify privileges and support before concluding it does not exist.

For critical objects not fully snapshotted, supplement with DBMS metadata queries or specialized checks. Explicitly document what lies outside snapshot scope so reports do not create a false impression of complete database inventory.

## 17. Snapshots and Sequences: Do Not Confuse Configuration with Runtime State

Sequences typically generate IDs for tables. A snapshot may represent certain definition attributes such as increment, min/max, cycle, or cache depending on DBMS/generator, but never assume it stores sufficient runtime state to restore a sequence.

In PostgreSQL, you can inspect configuration via metadata:

~~~sql
SELECT
    schemaname,
    sequencename,
    start_value,
    min_value,
    max_value,
    increment_by,
    cycle,
    cache_size
FROM pg_sequences
WHERE schemaname = 'public'
  AND sequencename = 'invoice_id_seq';
~~~

If you need to inspect issued-value state and current data, use a dedicated procedure that accounts for caching, concurrent writers, and `nextval`/`setval` semantics. Never call `nextval` just to "check" because it consumes a value; never use a snapshot to reset sequences in production.

## 18. Security and Retention of Snapshots

Snapshots can contain database names, schemas, tables, columns, role names, view/function definitions, or sensitive structural information. Even without row data, artifacts can expose internal architecture.

Retention policies should specify:

- Who is authorized to capture production snapshots.
- Who is authorized to read or download artifacts.
- Which storage system, region, and retention duration apply.
- Whether encryption in transit and at rest is required.
- Whether immutable/versioned retention is required for auditing.
- How expired artifacts are purged per security policy.
- How credentials and connection strings are stripped from metadata/logs.

Do not commit production snapshots to public repositories or share them broadly without reviewing contents. Use artifact storage with appropriate access controls and attach release IDs for traceability.

If generating a SHA-256 checksum for a snapshot file, store the checksum in artifact metadata or a provenance system. A checksum proves the current file matches the hashed file; it does not prove the snapshot source was the right database or that capture was complete.

## 19. Before- and After-Migration Snapshots in CI/CD

A pipeline can capture snapshots before and after critical migrations:

~~~text
Build changelog artifact
        |
        v
Resolve database target + schema scope
        |
        v
Preflight identity / permissions / history
        |
        v
Snapshot BEFORE
        |
        v
Review update-sql + approval
        |
        v
Liquibase update
        |
        v
Postflight DATABASECHANGELOG + schema + data
        |
        v
Snapshot AFTER
        |
        v
Compare expected changes / review drift
        |
        v
Store evidence with release ID
~~~

Before- and after-snapshots should be created using the same Liquibase/JDBC versions and identical scope/filters if meaningful comparison is the goal. If DBMS/JDBC versions change between captures, document it clearly because metadata representations may differ.

Gates should halt the release when:

- The exact database/schema cannot be verified.
- The snapshot is incomplete or unreadable.
- The changelog/SQL has not been reviewed.
- Postflight checks fail.
- Diff reveals unplanned destructive changes.
- The artifact cannot be traced to a release commit.

You do not need to snapshot after every minor changeset if cost is disproportionate. Trigger snapshots per release, by risk tier, or before/after destructive migrations. What matters is a clear, consistent policy.

## 20. Runbook When a Snapshot Differs from Expected State

When a new snapshot differs from the standard snapshot:

1. **Verify source:** are database, schema, DBMS/version, timestamp, and role correct?
2. **Verify scope:** do schemas/filters/object types match the standard snapshot?
3. **Check completeness:** are metadata privileges missing or object types unsupported?
4. **Cross-check history:** which changesets ran, are checksums abnormal, or are there unbackported hotfixes?
5. **Classify drift:** missing object, extra object, differing definition, intentional difference, or snapshot error.
6. **Identify owner:** does the object belong to the application, DBA, extension, or another service?
7. **Choose action:** create a forward-fix, update a reviewed baseline, retain a justified difference, or restore from backup during an incident.
8. **Re-snapshot after remediation:** verify the new state and archive with release evidence.

Never run `update` solely to make a diff disappear. An auto-generated changelog can drop objects or narrow datatypes; every change must be evaluated for data impact, dependencies, performance, and application compatibility.

## 21. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Snapshot missing tables | Wrong schema scope or lacking metadata privileges | Check target identity, schema, and privileges |
| Snapshot contains many unfamiliar objects | System/metadata schemas included in scope | Define ownership and filters clearly |
| Before/after snapshots differ wildly | Liquibase/JDBC/DBMS version or filter changed | Standardize versions and scope |
| Artifact unreadable | Truncated output, failed command, or wrong format | Check exit code, logs, and format for version |
| Diff reports extra objects | Reference/target reversed or out-of-ownership objects | Verify direction and ownership |
| Snapshot matches but app fails | Snapshot does not verify data/runtime/privileges completely | Add smoke tests, data assertions, and privilege checks |
| DATABASECHANGELOG says ran but object missing | Post-migration drift or partial failure | Inspect actual schema and logs, create forward-fix |
| Snapshot cannot restore data | Confused snapshot with backup | Use backup/PITR or data recovery source |
| Sequence keeps issuing unexpected IDs | Snapshot does not fully represent runtime sequence state | Inspect sequence via metadata and DBMS-specific procedure |

## 22. End-to-End Practical Workflow

Suppose the billing application is preparing release 2.4.1 on PostgreSQL:

**Step 1 — Prepare:** identify changelog commit, Liquibase/JDBC versions, target database/schema, and the metadata-reading snapshot account.

**Step 2 — Capture before-snapshot:** run the snapshot command using syntax verified for your CLI version; save artifact with release and environment in its name.

**Step 3 — Verify artifact:** confirm file is non-empty, readable, and contains critical objects such as `invoice`, `customer`, FKs, and indexes; record provenance and filters.

**Step 4 — Review migration:** run `validate`, `status`, and `update-sql`; inspect changesets with destructive impact or long-running locks.

**Step 5 — Update on test database:** run migration on a clone or compatible test database, followed by data and application postflight checks.

**Step 6 — Production approval:** confirm backup/PITR, maintenance window, privileges, and migration owner.

**Step 7 — Run update:** monitor logs, `DATABASECHANGELOGLOCK`, duration, and errors.

**Step 8 — Capture after-snapshot:** only after update and postflight succeed, capture a fresh snapshot with identical scope/filters.

**Step 9 — Compare:** classify added/dropped/modified objects; verify only reviewed changes occurred with no unexpected drift.

**Step 10 — Archive evidence:** attach before/after snapshots, release ID, commit, DBMS/version, Liquibase/JDBC versions, logs, SQL review, and postflight results to the release record.

If the `update` step fails, do not capture an after-snapshot and declare the release finished. First verify actual state, handle partial failure, and decide between retry, rollback, or forward-fix.

## 23. Checklist for Creating and Storing Snapshots

- [ ] Verified exact database, schema, DBMS/version, and connection account.
- [ ] Defined purpose: baseline, pre-release, post-release, drift audit, or investigation.
- [ ] Pinned Liquibase/JDBC versions and snapshot command syntax.
- [ ] Defined schema/object scope and filters.
- [ ] Ensured sufficient metadata privileges without unnecessary DDL rights.
- [ ] Avoided concurrent DDL that could make the snapshot inconsistent.
- [ ] Verified the artifact is created, non-empty, and readable.
- [ ] Attached provenance: UTC timestamp, environment, release/commit, DBMS/version, and filters.
- [ ] Stored artifact in storage with proper access controls and retention.
- [ ] If integrity checks are needed, stored artifact checksum and provenance source.
- [ ] Distinguished snapshot from backup, changelog, and `DATABASECHANGELOG`.
- [ ] Did not use snapshot as evidence in place of data assertions or application tests.
- [ ] Compared before/after snapshots using identical scope and compatible tools.
- [ ] Reviewed every difference, especially DROP/ALTER/constraints/indexes.
- [ ] Captured and archived after-snapshot only once post-migration state is verified.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, a snapshot is valuable structural evidence when tied to the exact database, timestamp, tool version, and object scope. Use snapshots for inventory, comparison, and drift detection; combine them with changelogs, `DATABASECHANGELOG`, data checks, smoke tests, and backup/PITR for complete visibility. When before/after snapshots are captured consistently and stored with release evidence, the team can explain how the database changed, which changes were expected, and which differences need investigation before moving forward.
