# Choosing the Reference Database and Target Database

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes with Liquibase using **changelog**, **changeset**, **precondition**, **checksum**, and deployment history; we practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Schema Diff** chapter focuses on a foundational decision when using Liquibase **diff** or **diff-changelog**: choosing the right **reference database** and **target database**.

These two connections serve distinct roles. Reference is the authoritative state the team wants to compare against; target is the database being checked against that state and is usually the database that would receive changes if the team generates and applies a changelog from the diff result. Swapping the two sides reverses the meaning of the report and can generate a changelog that destroys existing objects.

The goal is to know how to choose a reliable reference source, identify the right target, configure both connections, scope schemas properly, read diff results, review the generated changelog, and protect the target database before deployment.

## 1. How Do Reference and Target Differ?

Liquibase compares two database states:

- **Reference database**: the side providing the desired structure for comparison. This can be a verified development database, a standard database built from a changelog, or a reviewed baseline database.
- **Target database**: the side being compared against the reference. This is typically the environment under inspection or the destination that will receive changes after the team reviews the generated changelog.

You can visualize it as:

~~~text
REFERENCE DATABASE                     TARGET DATABASE
Desired state                          Current state to compare
        |                                         |
        +-------------------+---------------------+
                            |
                            v
                       Liquibase diff
                            |
                            v
             Report of matching/different/missing/extra objects
                            |
                            v
                  Review comparison results
                            |
                 If changes for target are needed
                            |
                            v
                    diff-changelog
                            |
                            v
                  Review generated changelog
                            |
                            v
                  update-sql / validate / test
                            |
                            v
                 Update target only after approval
~~~

Rule to remember: **diff-changelog generates a changelog designed to move target closer to reference**. Therefore, before running, ask yourself: *"If I apply the generated changes to target, will target become more like reference, or the other way around?"*

For example, suppose reference has table **customer** and target does not: the report states the table exists in reference and is missing in target; a changelog targeting target can create the customer table. Conversely, if target has table **legacy_customer** that reference lacks, a changelog targeting target may propose dropping that extra table. This is why destructive changes must be reviewed.

## 2. Choosing a Reliable Reference Database

A reference should not be chosen simply because it is the newest environment or has the most data. It must represent the **desired and verified schema state**.

Common reference sources:

| Source | When Appropriate | What to Check |
|---|---|---|
| Development database | The team develops schemas here and changes are reviewed | Are there experimental changes, manual objects/data, or uncommitted migrations? |
| Accepted staging database | Staging ran the exact release and passed verification | Does staging have its own drift or configuration differing from production? |
| Database built from changelog | You want to treat migration source code as the authoritative source | Can the changelog build cleanly on the exact DBMS/version with all objects? |
| Approved baseline database | Taking over a legacy system whose standard schema is inventoried | Does the baseline have evidence and version control? |
| Sanitized production copy | You want structural comparison close to production reality | Does the copy match version/schema, redact sensitive data, and avoid unplanned edits? |

A good reference has these traits:

- Verified as the target schema state.
- Uses the same DBMS or a DBMS pair with a tested comparison/conversion strategy.
- Has well-understood schemas, catalogs, object names, and naming conventions.
- Contains no unrecorded experimental or manual changes.
- Traceable to a release, changelog commit, or baseline process.
- Read account has privileges to inspect required metadata so Liquibase builds a complete snapshot.

**Never assume production is always the reference.** Production may contain drift, DBA hotfixes, ad-hoc objects, or environment-specific configurations not yet captured in the changelog. If you use production as the reference and generate a changelog for development, the team may accidentally pull out-of-band hotfixes back into source code without understanding why.

Conversely, development is not automatically authoritative either: a developer might create a table or index directly for testing. Choose it only after confirming that state is what you intend to promote to other environments.

## 3. Choosing a Target Database Aligned with Your Goal

Target is the side being evaluated and usually the destination for changes if you apply a diff-generated changelog. Choose target based on your operational question:

- Want to know where staging diverges from the standard schema? Reference is the standard schema; target is staging.
- Want to generate a changelog to bring a legacy database to the new standard? Reference is the reviewed new state; target is the legacy database.
- Want to check whether production has drifted from a release? Reference is the expected release state; target is production or a production copy.
- Want to inspect a newly provisioned database? Reference is the standard schema; target is the new database.

Before running, verify the **exact host, port, database, catalog, schema, and role** of target. Do not rely solely on connection names like `prod`, `stage`, or `dev`; query the actual identity of the database.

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

If connecting through a proxy or managed service, some values may not reflect the configured physical hostname. Cross-check against environment identity details provided by infrastructure.

**Diff does not automatically modify the target database.** The `diff` command only reports differences; `diff-changelog` writes changelog content; the database is only modified when the team executes an apply command such as `update` with a reviewed changelog. Even so, choosing the wrong target remains dangerous because the team could generate a changelog aimed at the wrong database or apply it to the wrong place later.

## 4. Comparison Direction and Reading Results

Suppose reference is the latest standard schema and target is staging under inspection. Diff results generally fall into three groups:

| Result Group | Meaning | Example |
|---|---|---|
| **Only in reference** | Desired object not yet present in target | Reference has table invoice, target does not |
| **Only in target** | Target has an object absent from reference | Target has table tmp_customer_test |
| **In both, but different** | Object exists on both sides with differing definitions | Column status has a different datatype or index attributes differ |

Exact group headings may vary by Liquibase version and report format. When reading output, always verify **which side is reference and which is target** from the report header.

Examples:

- Reference has column `customer.status VARCHAR(30)`, target lacks it -> consider adding the column to target.
- Reference has FK `fk_order_customer` with `ON DELETE RESTRICT`, target has the same FK with `ON DELETE CASCADE` -> this is a behavioral difference that could cause data loss if changed without business alignment.
- Reference lacks table `legacy_customer`, target has it -> may be leftover clutter, or may be a separate table managed by another application; do not drop automatically.
- Both have sequence `invoice_id_seq` with different increment/cache values -> check ORM requirements and ID generation behavior before adjusting.

Never interpret "only in target" as "must definitely be dropped." Diff detects technical differences; deciding which objects should exist belongs to design, ownership, and business requirements.

## 5. Configuring Both Liquibase Connections

With Liquibase CLI, common properties include:

- `url`, `username`, `password`: **target** connection.
- `reference-url`, `reference-username`, `reference-password`: **reference** connection.
- `driver` or JDBC classpath: required driver for the respective DBMS.
- Schema/catalog properties: limit or specify metadata scope compared.

Illustrative CLI flags example:

~~~shell
liquibase \
  --url="jdbc:postgresql://target-host:5432/customer_db" \
  --username="target_reader" \
  --reference-url="jdbc:postgresql://reference-host:5432/customer_db" \
  --reference-username="reference_reader" \
  diff
~~~

This example intentionally omits real passwords. In CI/CD, supply credentials through a secret store or runner security mechanism; avoid putting passwords in Git, command history, or logs visible to unauthorized users.

You can use a properties configuration file for each connection:

~~~properties
url: jdbc:postgresql://target-host:5432/customer_db
username: target_reader
reference-url: jdbc:postgresql://reference-host:5432/customer_db
reference-username: reference_reader
driver: org.postgresql.Driver
~~~

Check credential passing, property names, and config file placement against your CLI version. If using separate properties files, ensure `url` or `reference-url` cannot be accidentally overwritten when a pipeline switches stages.

### Why Have Two Separate Read Accounts?

Reference and target may belong to different security zones. Separating connection details helps:

- Clearly distinguish which account accesses the authoritative source and which accesses the inspected environment.
- Grant minimal metadata read privileges without needing DDL rights for diff operations.
- Avoid using production credentials on developer workstations.
- Revoke privileges or rotate secrets independently.
- Maintain audit logs without exposing credentials.

For `diff`, accounts typically only need to read schema metadata and object definitions. When generating a changelog and later applying it, the target update account needs corresponding alter privileges. Do not share a single superuser account merely to avoid permission errors.

## 6. Choosing Schema and Catalog for Accurate Scope

A common source of false differences is comparing **different schemas** or **different catalogs** unintentionally.

For example, reference uses schema `app` and target uses schema `customer`. Without proper scoping or mapping, Liquibase may report many objects as "only on one side" even though both schemas represent the same application.

Before running diff, determine:

1. **Catalog/database**: which database is connected on each side?
2. **Schema**: are you comparing only application schemas or system schemas as well?
3. **Default schema**: what default search path does each connecting account have?
4. **Different schema names**: do reference and target intentionally use different names?
5. **Metadata privileges**: can the account see all objects, or are some hidden?
6. **Object ownership**: which schemas are managed by the Liquibase application, and which belong to extensions or other services?

Liquibase offers options to constrain schemas/catalogs, such as target and reference schema scope. Exact option names can vary by version. Do not specify a schema only for target while forgetting the reference schema, or vice versa.

For instance, when reference uses `public` and target uses `app`, decide whether those are two equivalent namespaces or an actual difference. If equivalent, configure scope/mapping as supported by the tool and DBMS; if intentionally different, avoid generating a changelog just to rename schemas unintentionally.

## 7. Compare Only Managed Objects in Scope

A database may contain many objects not owned by your application: admin tables, extensions, monitoring schemas, platform audit tables, DBA-managed objects, or objects belonging to another service.

Including everything in diff creates noisy reports. Define a clear **scope**:

| Scope | Should It Be Compared? | Reason |
|---|---|---|
| Application business tables | Usually yes | Belong to the module-managed schema |
| Business PK/FK/unique/indexes | Yes | Affect integrity and performance |
| Application views/functions/triggers | Yes if managed in changelog | Can affect application behavior |
| Liquibase metadata tables | Usually excluded from business comparison | Tool history, not application schema |
| DBMS system tables | Usually no | Managed by the DBMS |
| Extensions or extension objects | Depends on ownership and deployment strategy | May depend on privileges or versions outside changelog |
| Temporary/experimental tables | Excluded from standard schema | Avoid generating unwanted changes |

Liquibase supports mechanisms to filter objects, diff types, schemas, and catalogs depending on version. Use supported filters and record them in your pipeline; never rely on "object not appearing in output" to conclude it does not exist if the account lacks permission to see it.

In particular, excluding an object from diff means **not checking that object during this comparison**, not that the objects are equivalent.

## 8. Examples of Choosing Reference/Target for Three Scenarios

### Scenario A: Aligning Staging to an Accepted Release Schema

- **Reference:** database built from a reviewed release changelog or an accepted standard database.
- **Target:** staging under inspection.
- **Goal:** find missing, extra, or differently defined objects in staging.
- **Action:** read the diff; verify whether each difference is drift or intentional config; generate changelog entries only for needed changes.

Do not pick staging as the reference simply because it is actively used for testing. If staging has manual hotfixes, it may no longer represent the standard release.

### Scenario B: Baselining a Legacy Database

- **Reference:** standard schema built from a verified baseline changelog.
- **Target:** existing legacy database running the application.
- **Goal:** understand where the legacy database diverges from the baseline.
- **Action:** classify differences before planning a baseline or forward-fix.

Do not run `diff-changelog` and immediately apply everything. A legacy database may contain extra objects used by other systems; an auto-generated changelog could propose dropping them.

### Scenario C: Checking Production for Drift

- **Reference:** target schema of the currently running release or upcoming release, depending on the audit question.
- **Target:** production or a production copy.
- **Goal:** detect changes made outside changelogs, missing objects, or differing configurations.
- **Action:** prefer read-only reporting; verify hotfixes/DBA changes and ownership before creating drift-remediation migrations.

If the goal is purely auditing, stop at `diff` and archive the report. There is no need to generate a changelog or apply an update.

## 9. Running `diff` and `diff-changelog`

After confirming both connections and schema scope, the basic command is:

~~~shell
liquibase diff
~~~

This command compares reference with target and reports differences for object types supported by your Liquibase version. It does not apply schema changes automatically.

To generate a changelog describing changes needed for target to move toward reference:

~~~shell
liquibase diff-changelog
~~~

This command typically writes the changelog to the file specified by the changelog-file option or CLI configuration. **Do not let output overwrite an active managed master changelog** without a dedicated review process and separate artifact storage. In labs, use a separate output file in a test environment; creating that file must follow project permissions and repository conventions.

Suggested sequence:

~~~shell
liquibase --version
liquibase validate
liquibase diff
liquibase diff-changelog
~~~

The `validate` command checks the existing changelog; it does not replace reviewing the newly generated changelog. If `diff-changelog` outputs a new changelog, verify it parses/validates under the proper configuration and inspect the SQL it generates before applying.

**Never run `update` immediately after `diff-changelog`** just because file generation succeeded. An auto-generated changelog is a technical proposal, not an approved design decision.

## 10. Reading a Sample Diff Report

Suppose a comparison yields:

~~~text
Reference: customer_schema_reference
Target:    customer_schema_stage

Objects missing from target:
  Table: invoice
  Column: customer.status
  Index: idx_order_created_at

Objects unexpected in target:
  Table: tmp_customer_import

Objects with differences:
  Column: customer.email
    Reference: VARCHAR(320), NOT NULL
    Target:    VARCHAR(255), NOT NULL

  Foreign key: fk_order_customer
    Reference: ON DELETE RESTRICT
    Target:    ON DELETE CASCADE
~~~

How to analyze it:

1. **invoice missing in target:** you may need to create the table, but first check whether target has an equivalent table under a different name, whether data backfilling is required, and what FKs depend on it.
2. **customer.status missing:** determine default/nullability and how old/new application versions handle it before adding.
3. **idx_order_created_at missing:** check columns, query workload, uniqueness, and index creation strategy for large tables.
4. **tmp_customer_import only in target:** could be a temporary staging table, owned by another service, or leftover object; do not auto-drop.
5. **email length differs:** widening VARCHAR is usually lower risk than narrowing, but check DBMS limits, ORM validation, and existing data.
6. **ON DELETE differs:** this is a behavioral difference that can trigger cascading deletes or reject deletions. A business decision is needed before changing it.

Diff tells you where two states differ; it does not know **why** they differ or which side is right. Each difference should be categorized as: drift to fix, intentional difference, out-of-scope object, or connection/permission/schema-mapping error.

## 11. Why Can `diff-changelog` Generate Destructive Changes?

If reference is the standard state and target has extra objects, a changelog targeting target may propose **dropping** those objects so target matches reference more closely.

Example:

- Reference does not have table `legacy_customer`.
- Target has table `legacy_customer`.
- Diff detects this table exists only in target.
- A changelog generated to make target match reference may contain `dropTable`.

That might be the right behavior if the table is truly test debris. But if the table holds historical data or is used by another batch job, applying it will cause data loss or system outage.

Review all potentially destructive changes:

- `dropTable`, `dropColumn`, `dropView`, `dropSequence`.
- Dropping or altering constraints/indexes that affect uniqueness and integrity.
- Narrowing datatypes, precision, length, or nullability.
- Changing defaults, sequences, or identities that could break ID generation flows.
- Altering functions/procedures/triggers that can change business logic.
- Dropping extensions, types, or objects with dependencies.

If you do not want certain change types proposed or applied automatically, constrain the diff scope and review output manually. Never assume a generated changelog is "safe because Liquibase generated it."

## 12. What Diff Does Not Tell You

Schema diff is not a full check of application state. Understand its limits:

- **Does not compare all row data** like a data replication reconciliation tool. Tables with identical schemas but different data can still report as structurally equivalent.
- **Does not prove existing data satisfies new constraints.** For example, adding UNIQUE can fail if target contains duplicate values.
- **Does not prove application compatibility.** ORMs, queries, stored procedures, runtime privileges, and business behavior require separate testing.
- **Does not guarantee all DBMS-specific objects are fully compared.** Triggers, packages, extensions, partitions, policies, or specialized objects may have support limits depending on DBMS/version.
- **Does not guarantee identical sequence runtime state.** Sequence configuration and allocated/current values must be verified separately.
- **Does not evaluate locks, DDL duration, or system load.** A small change in the report can still rewrite/lock a massive table.
- **Does not prove an unseen object does not exist.** An account lacking metadata privileges can produce an incomplete snapshot.

Therefore, combine diff results with data queries, metadata checks, application tests, and operational review.

## 13. Different DBMS or Version Between Reference and Target

Comparing two databases of different DBMSs can help during platform migration, but results are more complex than same-DBMS comparisons.

For example, PostgreSQL and Oracle differ in:

- Datatypes and how precision/scale are represented.
- Sequences/identities and auto-generated key mechanisms.
- Schemas/catalogs and case-insensitive naming behavior.
- Functions/procedures, triggers, and packages.
- Index methods, partial indexes, expression indexes.
- Deferrable constraints and referential behavior.
- Default expressions, timestamps/time zones, and collations.

A difference may stem from **DBMS semantics**, not drift that needs fixing. A changelog generated from diff does not automatically translate all SQL logic and platform-specific objects accurately.

Even on the same DBMS across different major versions, metadata or supported features can differ. Use the same version when checking for schema drift; if the goal is a DBMS upgrade, treat diff as one analysis input and run additional compatibility tests.

## 14. Access Privileges and Snapshot Quality

Liquibase must read metadata from both databases. If reference or target only allows viewing a subset of objects, the diff report will be incomplete.

Read accounts need appropriate privileges to inspect:

- Lists of schemas/tables/views/sequences.
- Column definitions, defaults, constraints, and indexes.
- Definitions of functions/procedures/triggers that the team needs to compare.
- Required DBMS catalog metadata.
- Schemas specified in the diff scope.

Never grant DDL rights solely to run diff. Even when `diff-changelog` generates a file, database connections can usually remain read-only; file write permission belongs to the CLI execution environment. When moving to `update`, target requires an account with privileges to modify the corresponding objects.

**If a snapshot is incomplete, fix permissions or scope before drawing conclusions.** Do not add bulk objects to exclusion filters just to shorten the report without knowing whether they sit outside your ownership.

## 15. Diff Filters and Object Scope

A project may only want to compare business schemas rather than the entire catalog. Depending on version, Liquibase provides options to restrict:

- Reference and target schemas/catalogs.
- Object types compared (diff types).
- Included or excluded objects.
- Connection properties and default schemas.

Verify exact syntax via `liquibase diff --help` for your CLI version. When standardizing a pipeline, record all filters so future runs are reproducible.

Conceptual example:

~~~text
REFERENCE_SCOPE:
  catalog: customer_db
  schema: app
  object_types: tables, columns, primary_keys, foreign_keys, indexes

TARGET_SCOPE:
  catalog: customer_db
  schema: app
  object_types: tables, columns, primary_keys, foreign_keys, indexes
~~~

This illustrates scope definition, not CLI syntax. Both sides should be configured consistently for the comparison goal. If reference uses schema `app` and target uses `public`, define the mapping explicitly; do not use filters to hide unintended differences.

Do not blindly exclude Liquibase metadata or system objects without thought. Metadata tables are not part of the business schema and are normally excluded from diff, but application objects whose names resemble system objects still warrant inspection.

## 16. Safe Workflow for Generating and Applying `diff-changelog`

A practical workflow:

1. **Lock down reference:** obtain the standard schema from a reviewed release/commit or accepted database.
2. **Lock down target:** verify the database/schema under comparison; record environment and purpose.
3. **Confirm DBMS/version:** decide whether you are checking drift or migrating platforms.
4. **Verify permissions and scope:** ensure snapshots on both sides are complete and filters are symmetric for the goal.
5. **Run diff:** read all differences; classify drift, intentional differences, and out-of-ownership objects.
6. **Generate diff-changelog:** save output separately for review; do not overwrite the master changelog.
7. **Review changesets:** inspect destructive SQL, dependency order, preconditions, datatypes, sequences, and rollbacks.
8. **Validate and preview SQL:** check the generated changelog with appropriate tools, then generate planned SQL for target.
9. **Test on an isolated database:** use a clone or test database on matching DBMS/version, verifying data and application behavior.
10. **Approve and update:** apply to target only after policy-compliant approval.
11. **Postflight:** re-run diff or metadata/postcondition queries to confirm target is aligned with the desired state.
12. **Archive evidence:** record commit/reference release, target identity, CLI version, filters, diff report, approved changelog, and update outcome.

A successful diff only means Liquibase could read and compare what it saw. A successful update also requires post-verification to confirm the actual outcome.

## 17. Complete CLI Configuration Example for PostgreSQL

Suppose:

- Reference is database `customer_reference` on the reference host.
- Target is database `customer_stage` on the staging host.
- Both use business schema `app`.
- Liquibase CLI and the PostgreSQL JDBC driver are installed and version-pinned.

Properties configuration (illustrative, no real passwords):

~~~properties
url: jdbc:postgresql://stage-host:5432/customer_stage
username: liquibase_reader_stage
reference-url: jdbc:postgresql://reference-host:5432/customer_reference
reference-username: liquibase_reader_reference
driver: org.postgresql.Driver
default-schema-name: app
reference-default-schema-name: app
~~~

Then run commands matching your verified CLI version:

~~~shell
liquibase diff
liquibase diff-changelog
liquibase validate
liquibase update-sql
~~~

In practice, specify a separate output changelog file for `diff-changelog` and the appropriate changelog file for validate/update-sql. Never let changelog generation overwrite an existing master changelog. If sharing a properties file across environments, make sure target/reference URLs cannot be mis-assigned when a pipeline moves between stages.

After review and testing, when executing update, the target URL must still point to the approved staging instance. If switching target to production, re-run target verification gates, SQL review, and corresponding approvals; never reuse staging approval.

## 18. Wrong-Direction Scenario and Its Consequences

Suppose reference is the accepted standard schema, and target is production missing an index.

**Right direction:**

~~~text
Reference = standard schema (has index)
Target    = production (missing index)

diff:
  index exists only in reference

diff-changelog:
  proposes creating index on target
~~~

**Reversed direction:**

~~~text
Reference = production (missing index)
Target    = standard schema (has index)

diff:
  index exists only in target

diff-changelog:
  may propose dropping index from target so target matches reference
~~~

Without checking headers and comparison direction, the team can generate a changelog that works against their goal. That is an orientation error, not a Liquibase bug.

A quick self-check before every command:

1. Explicitly state: "reference is the state I want to move toward."
2. Explicitly state: "target is the database being compared and that may receive changes."
3. Pick a hypothetical difference (e.g., reference lacks a table that target has) and predict what `diff-changelog` will propose.
4. Run only when the prediction matches your intent.

## 19. Integrating into CI/CD and Spring Boot

Diff usually fits best as a **read-only** job in a pull request or environment-verification pipeline. A changelog generated from diff should be a reviewable artifact, not an uncontrolled auto-deploy step.

Reference CI/CD flow:

~~~text
Changelog commit / release candidate
          |
          v
Resolve reference and target identities
          |
          v
Check credentials + DBMS versions + schema scope
          |
          v
Liquibase diff (read-only)
          |
          v
Review difference report
          |
          v
Optional: diff-changelog to a separate artifact
          |
          v
Review generated changesets + validate + update-sql
          |
          v
Test on isolated database
          |
          v
Approval
          |
          v
Update target
          |
          v
Postflight diff + schema/data/application checks
~~~

Operational rules:

- Pull requests can diff a test database against a database built from the changelog to catch missing migrations.
- Staging can be compared against the standard release prior to promotion.
- Production diff should run read-only on a schedule or before release; differences must be classified and approved.
- If generating `diff-changelog`, archive the output alongside the report and commit/review via repository workflow; never let a pipeline auto-commit or apply destructive changes without review.
- Reference and target secrets must be provisioned separately; logs must never expose credentials.
- Pin Liquibase version, JDBC driver, DBMS version, and filters so results are reproducible.

With Spring Boot, Liquibase typically manages schemas via changelogs at application startup or in a dedicated job. **Diff should not run silently on every application startup** to decide schema edits automatically. Diff is an analysis and proposal tool; applying changes still belongs to a controlled migration workflow.

## 20. Checklist for Choosing Reference and Target

Before running diff:

- [ ] Reference is the reviewed target schema state, with a clear release/commit or baseline.
- [ ] Target is the exact database to inspect or update.
- [ ] Explicitly verified: "diff-changelog will steer target toward reference."
- [ ] Confirmed host, port, database/catalog, schema, and DBMS/version on both sides.
- [ ] Reference and target accounts have necessary metadata read privileges; avoid DDL credentials for read-only work when unnecessary.
- [ ] Schema/catalog mapping is defined so namespaces are not mismatched.
- [ ] Object filters/diff types are reviewed and reproducible.
- [ ] Clear understanding of whether out-of-ownership objects, extensions, and metadata are in scope.
- [ ] Acknowledged diff limits: schema objects only, does not replace data comparison or application tests.
- [ ] Ran diff and classified every difference.
- [ ] Generated changelog saved separately, with DROP/ALTER/constraints/indexes/sequences and rollbacks reviewed.
- [ ] Validated, inspected SQL, and tested on an equivalent DBMS/version.
- [ ] Updated target only after approval; followed by postflight diff/metadata/data checks.
- [ ] Archived evidence: reference, target, filters, CLI version, report, and outcome.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, choosing the right reference and target determines the entire meaning of a schema diff result. Reference must represent a trustworthy desired state; target must be the database actually being audited or brought into alignment. By understanding comparison direction, metadata limits, schema scope, and the risks of auto-generated changelogs, teams can use **diff** to detect drift and **diff-changelog** to produce reviewable, testable migration proposals deployed consistently via Spring Boot or CI/CD.
