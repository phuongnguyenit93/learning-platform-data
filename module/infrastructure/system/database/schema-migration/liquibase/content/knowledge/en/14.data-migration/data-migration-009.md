# Keeping Test Data Separate and Preventing Sensitive Data Leaks with Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. The goal is not only executing verified migrations and rollbacks, but also safely coordinating across multiple environments, Spring Boot, and CI/CD. In the **Data Migration** chapter, a strict requirement is **never letting test data land in production and never letting real data—especially sensitive data—leak into less-protected environments**.

Liquibase helps manage versioning and execution order of changes, but **it does not automatically detect sensitive data, does not anonymize data, and does not guarantee on its own that a migration runs only in a safe environment**. Those guarantees must come from environment isolation architecture, changelog conventions, changeset filtering, access control, data-handling workflows, and independent verification.

## 1. Distinguishing Three Data Categories in Migrations

Before designing changesets, classify data by purpose. Calling every data change "seed data" makes it easy to bundle demo records alongside production-required data.

| Data Category | Examples | Allowed in Production? | Management Approach |
|---|---|---|---|
| **Business reference data** | Order status catalog, supported currency codes, approved default config tables | Yes, when genuinely required by the system | Shared changelog, versioning, reviews, and compatibility checks |
| **Test fixture/synthetic data** | Fake customers, simulated orders, boundary data for validation tests | No | Separate changelog/fixtures, mandatory filters, isolated test databases |
| **Real production data** | Customer profiles, real orders, payment history, credentials or tokens | Never copied verbatim to test by default | Strict access control; export only processed, approved subsets when truly needed |

Distinguish clearly between **schema migrations**, **required business data migrations**, and **test data initialization**. A changeset adding PENDING to a lookup table used by the production app has completely different semantics from a changeset inserting a "fake customer" account for UI testing.

Sensitive data is not limited to national IDs, emails, or phone numbers. It also includes addresses, health records, transactions, internal notes, user-identifying event logs, credentials, API keys, access tokens, session tokens, and data linkable to individuals when combined with other sources.

## 2. Two Leak Directions to Prevent

There are two distinct failure modes, both capable of occurring inside a migration pipeline.

**Direction A – test data enters production:** a changeset creating demo admin accounts, fake orders, or dummy config records accidentally runs during a production release. That data can corrupt reports, trigger emails/webhooks, open authentication holes, or cause the app to process bogus actions.

**Direction B – production data leaves its security boundary:** a backup/snapshot is copied verbatim into dev, test, a personal laptop, or a CI environment lacking equivalent protection. Real data can end up in repositories, logs, build artifacts, error screenshots, object storage, or third-party tools.

| Risk | Example | Impact |
|---|---|---|
| Test seed runs in production | Test changelog included in production root | Fake records, demo accounts, corrupted state, and side effects |
| Wrong database URL used | Test pipeline connects to production database | Live INSERT/UPDATE/DELETE and unintended structural changes |
| Production copied to test | Unscrubbed snapshot restored on QA server | Exposes real data to broad users and tools |
| SQL leaked in logs | SQL logging prints INSERTs with customer emails/details | Sensitive data persisted in CI logs or observability tools |
| Fixtures contain secrets | Tokens, passwords, or personal emails hardcoded in YAML/CSV | Leaked via Git, artifacts, and backups |
| External services called in test | Test fixtures trigger real emails or real payments | Side effects outside test scope |
| Test data lingers too long | QA DB lives for months with broad accounts | Expands attack surface and misuse risk |

Therefore, safe design controls **ingress**, **egress**, **access permissions**, **connection targets**, **data generation workflows**, and **deletion lifecycles**.

## 3. Separate Environments at the Infrastructure Level Before Splitting Changelogs

The strongest safeguard is not a Liquibase context flag, but separating actual infrastructure resources.

One organizational layout:

~~~text
Source control
  |
  +-- Shared business changelogs
  |
  +-- Test-only fixture changelogs
  |
  v
CI/CD with role-separated stages
  |
  +-- Dev/Test
  |   +-- Dedicated database/cluster
  |   +-- test-migrator account
  |   +-- Synthetic data
  |   +-- Mail/SMS/payment sandbox
  |
  +-- Staging
  |   +-- Dedicated database
  |   +-- Anonymized/synthetic data
  |   +-- Restricted roles and network access
  |
  +-- Production
      +-- Dedicated database/cluster
      +-- prod-migrator account
      +-- Approved changelogs only
      +-- No test fixtures imported
~~~

Essential principles:

1. **Separate connections:** production URLs, databases, credentials, and service accounts are never shared with test.
2. **Least privilege:** test roles have zero write permissions on production; the production migrator has permissions scoped strictly to approved migrations.
3. **Network isolation:** test runners cannot reach production over normal network paths without special controlled mechanisms.
4. **Protect secrets:** credentials live in a secret manager or secure CI mechanism; never commit them in changelogs, committed properties files, or logs.
5. **Separate artifacts:** test-only fixtures and scripts should not be packaged or shipped inside production artifacts when unneeded.
6. **Never use real data for "quick tests":** prefer synthetic data; if a representative copy is needed, scrub it before granting test access.

Separating schemas within **the same database using one broad role** is weaker than separating databases/clusters. Merely changing schemaName does not prevent wrong connection strings or unauthorized reads of sensitive data.

## 4. Separate Production and Test Changelogs Using an Allowlist

Illustrative project layout—**for reference only**, not a requirement to create these files in the current exercise:

~~~text
db/changelog/
  core/
    schema.yaml
    reference-data.yaml
  test/
    fixtures.synthetic.yaml
  db.changelog-prod.yaml
  db.changelog-test.yaml
~~~

The production changelog **includes only changes permitted in production**:

~~~yaml
# db.changelog-prod.yaml
databaseChangeLog:
  - include:
      file: db/changelog/core/schema.yaml
  - include:
      file: db/changelog/core/reference-data.yaml
~~~

The test changelog includes the exact same business migrations, plus fixtures:

~~~yaml
# db.changelog-test.yaml
databaseChangeLog:
  - include:
      file: db/changelog/core/schema.yaml
  - include:
      file: db/changelog/core/reference-data.yaml
  - include:
      file: db/changelog/test/fixtures.synthetic.yaml
~~~

This establishes a **positive boundary (allowlist)**: the production root never references test fixtures. Even if a context flag is missing or misconfigured, fixture files are simply not in the changelog tree executed by the production root.

Verify relative file resolution per your Liquibase version's include behavior and runtime environment; the paths above illustrate a layout resolved from the project root.

### 4.1. Why Not Use includeAll on Every Folder?

includeAll is convenient for loading a changelog folder, yet if the same directory holds both business changesets and test fixtures, a newly added file can automatically slip into the next deployment unnoticed by reviewers.

Safety rules:

- Production root points only to approved directories or files.
- Never point includeAll at a broad directory mixing test, demo, sample, and production files.
- Carefully evaluate changeset ordering and path stability when reorganizing files.
- Maintain a CI check verifying the production root never references fixture paths.
- In multi-module projects, define who owns the root changelog and who may add includes.

Separate changelogs do not replace database isolation, but they eliminate the risk of pulling in test data through a context misconfiguration.

## 5. Context Filters Are an Extra Defense Layer, Not a Security Boundary

Liquibase supports changeset-level contextFilter conditions and runtime context filters. Example test changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-2026-001-seed-fixture
      author: qa-team
      contextFilter: "@test"
      changes:
        - insert:
            schemaName: app
            tableName: demo_customer
            columns:
              - column:
                  name: fixture_key
                  value: FIXTURE-2026-0001
              - column:
                  name: display_name
                  value: TEST_PERSON_0001
              - column:
                  name: email
                  value: test-person-0001@example.invalid
~~~

The **@** prefix in a contextFilter like @test requires the runner to explicitly select that matching context; it helps prevent a test changeset from running when no context is supplied. Verify exact semantics with your Liquibase version and test via status/update-sql on a test database.

However, if a production pipeline intentionally or accidentally runs the **test root** while passing the test context, the changeset still executes. Therefore:

- Use an **allowlist-only production root**.
- Use contextFilter: "@test" on fixture changesets.
- Pass explicit contexts from the runner rather than relying on defaults.
- Verify the target database before running update.
- Use permissions, network policies, and preconditions to block cross-environment mistakes.
- Never treat contextFilter as an access-control boundary; the DBMS enforces permissions.

For **labels**, also verify behavior when no label filter is provided. Never assume a changeset labeled test is automatically excluded when an update runs without a label filter. If you use labels, test both filtered and unfiltered paths while still keeping separate roots.

### 5.1. Never Use Contexts to Create Conflicting Definitions for the Same Changeset

A changeset with a fixed id/author/file path whose SQL varies by environment makes history and results hard to reconcile. Test fixtures belong in separate changesets—never edit a production reference-data changeset to inject test records into the same change.

Production and test changelogs should share **valid schema and reference-data history**; only test fixtures are appended separately. Never use contexts as an excuse for production missing required business migrations.

## 6. Fail-Closed Environment Preconditions

An additional safeguard is a precondition verifying the database really is a test environment. For example, in PostgreSQL assume a DBA or provisioning script created table control.environment_guard containing one row environment_code = 'test' on the test database. This table must be managed outside fixtures and writable only by privileged roles.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-2026-002-guarded-seed
      author: qa-team
      dbms: postgresql
      contextFilter: "@test"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: control
            tableName: environment_guard
        - sqlCheck:
            expectedResult: "1"
            sql: |
              SELECT CASE WHEN EXISTS (
                SELECT 1
                FROM control.environment_guard
                WHERE environment_code = 'test'
              ) THEN 1 ELSE 0 END
      changes:
        - insert:
            schemaName: app
            tableName: demo_customer
            columns:
              - column:
                  name: fixture_key
                  value: FIXTURE-2026-0002
              - column:
                  name: display_name
                  value: TEST_PERSON_0002
              - column:
                  name: email
                  value: test-person-0002@example.invalid
~~~

This guard does not replace resource isolation. It is merely an **independent sentinel** that halts on mismatched config. Ensure:

- The guard table is created ahead of time by provisioning or admin processes, never by the test fixture itself.
- Normal migration accounts cannot set environment_code to test in production.
- Production databases contain no valid test guard value.
- If the table is missing or the query errors, the precondition stops with HALT.
- sqlCheck is tested on the target DBMS; this example targets PostgreSQL.
- Fixture data enters the database only after verifying database URL, user, schema, and environment.

**Never use onFail: MARK_RAN to mask a failed guard.** With MARK_RAN, Liquibase may record the changeset without executing it, muddying history and hiding misconfigurations. For environment guards, HALT is the safe choice.

## 7. Design Purely Synthetic Fixtures

Safe fixtures should be generated from fake data, never copied verbatim from customers or employees. Synthetic data means values crafted so they **belong to no real person**, while matching application structural constraints.

Core requirements:

1. **Zero real personal info:** clearly fake names like TEST_PERSON_0001, email addresses under `.invalid`, customer keys prefixed with FIXTURE.
2. **Reproducible:** re-running produces the exact same dataset, or uses a fixed random seed if generators involve randomness.
3. **Referentially consistent:** foreign keys from fake orders to fake customers point to valid fake records.
4. **Edge cases included:** valid NULLs, long strings, Unicode characters, boundary timestamps, and rare business statuses.
5. **Right-sized:** small sets for smoke tests, larger sets for performance tests; never pack millions of rows into one small changeset.
6. **Never trigger real external systems:** email, SMS, payment, shipping, analytics, and webhooks must point to sandboxes or mocks.
7. **Cleanable:** fixtures tagged with fixture_key or a dedicated namespace can be reset/deleted without damaging other data.
8. **No dangerous default accounts:** never commit real passwords, live tokens, or demo admin privileges into production environments.

Domains like example.invalid illustrate reserved non-deliverable domains. Never use email addresses that look fake yet actually belong to a real deliverable mailbox.

### 7.1. Fake Data Must Not Contact Real External Systems

A fake email can still cause a notification service to attempt real delivery. Therefore:

- Configure mail/SMS gateways to sandbox or sink mode.
- Block unauthorized webhooks and outbound traffic from test.
- Use payment provider sandboxes, never live tokens.
- Tag test transactions/accounts in payloads and telemetry.
- Write tests verifying no real messages are sent or real charges made.

Synthetic data design solves only part of the problem; application side effects must also be controlled.

## 8. Using insert, loadData, and sql to Create Test Data

Liquibase provides change types such as insert and loadData alongside sql/sqlFile. Each fits different fixture scales and shapes.

| Creation Method | Best Fit | Risks to Control |
|---|---|---|
| insert in YAML/XML | A few fixed, easily reviewed records | Accidentally copying fixtures into production changelogs |
| loadData from CSV | Hundreds or thousands of simple structured synthetic rows | CSV bundled into wrong artifact, bad encoding, data leaks if non-synthetic |
| sql/sqlFile | Complex relational/computed test data or DBMS-specific seeds | Hard to roll back, low portability, SQL logs may dump full payloads |
| Generator / test setup code | Large datasets needing random seeds or flexible scenarios | Drift between tests and changelogs, harder lifecycle and log control |
| Scrubbed production copy | Testing traits hard to synthesize | Re-identification, residual sensitivity, sharing/retention scope |

Example using loadData in a test fixture:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-2026-003-load-fixtures
      author: qa-team
      contextFilter: "@test"
      changes:
        - loadData:
            schemaName: app
            tableName: demo_customer
            file: fixtures/demo_customer.synthetic.csv
            relativeToChangelogFile: true
            encoding: UTF-8
            separator: ","
~~~

The CSV path in this example is **illustrative**, not a file to create in this assignment. In real use, the file must contain reviewed **synthetic data** packaged specifically for test environments. Never point loadData at a raw CSV exported from production.

If test data has foreign keys, load parents before children; when cleaning up, delete in reverse safe order. Verify types, NULLs, CSV escaping, Unicode characters, and that the database actually wrote the expected row count.

## 9. Valid Reference Data Differs from Test Data

A catalog like order_status holding NEW, PAID, CANCELED is business data the application needs in every environment. It can live in the shared changelog with explicit id/author:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: ref-2026-001-order-status
      author: db-team
      changes:
        - insert:
            schemaName: app
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: NEW
              - column:
                  name: description
                  value: Newly created
~~~

This snippet assumes order_status already exists and code has no duplicate. In practice, check unique constraints, existing rows, preconditions, and versioned catalog update strategies.

The distinction is that **NEW carries real business meaning**, whereas TEST_PERSON_0001 exists solely for testing. They must never share the same release boundary.

If reference data changes, create a new changeset to modify it. Never edit an executed changeset or alter historical CSV contents and run clear-checksums to silence checksum errors.

## 10. When Production-Like Data Is Needed: Synthetic First, Scrubbed Real Data Second

Synthetic data covers most unit/integration tests, though occasionally teams must test distributions, cardinality, value diversity, or performance. When synthetic data falls short, consider an approved **de-sensitized dataset generation workflow**.

### 10.1. Anonymization, Pseudonymization, and Masking Are Not the Same

| Technique | Characteristics | Security Caveats |
|---|---|---|
| Synthetic generation | Generates fresh records unrelated to real individuals | Preferred for testing; still avoid accidentally generating real contact info |
| Masking | Hides or replaces part of a displayed field | Masking a few characters is rarely sufficient protection |
| Pseudonymization | Replaces identifiers with linkable codes via a separate mapping | Still re-identifiable; never treat as non-sensitive data |
| Anonymization | Transforms data to prevent personal identification within acceptable risk | Must evaluate linkage/re-identification risk across the entire dataset |
| Aggregation | Retains group-level statistics only | Small groups or rare outliers can still reveal individuals |

Hashing emails or phone numbers with a plain hash function **does not guarantee anonymity**: input domains are predictable and vulnerable to brute-force lookups, cross-source linkage, or inference from remaining attributes. Secret-keyed tokenization does not automatically render natural data harmless either; guard mapping keys, restrict access, and assess re-identification risk.

### 10.2. Workflow for Extracting and Publishing Processed Data

~~~text
Protected Production
        |
        v
Approve purpose, fields, scope, and retention
        |
        v
Access-restricted processing zone
        |
        v
Drop unnecessary fields + transform sensitive data
        |
        v
Verify foreign keys, representativeness, and re-identification risk
        |
        v
Verify zero secrets/tokens or prohibited data
        |
        v
Publish test dataset under protection policy
        |
        v
Store audit metadata + purge intermediate data
~~~

Minimum steps:

1. Document the **testing purpose** and why synthetic data is insufficient.
2. Select only required tables, fields, and time windows; drop logs, free-form text, and surplus payloads.
3. Remove or replace names, emails, phones, addresses, tokens, and direct identifiers.
4. Address indirect identifiers such as exact timestamps, postal codes, rare transaction histories, and linkable combinations.
5. Preserve referential integrity via controlled mappings when tests require foreign keys.
6. Delete or invalidate all secrets, tokens, passwords, keys, sessions, and live credentials.
7. Validate the output dataset with rules and independent review; never rely on a naive regex replace.
8. Transfer data over approved encrypted channels with restricted access and retention expiry.
9. Purge intermediate copies, temp files, logs, and snapshots once no longer needed.
10. Record approvals, transformation pipeline version, and access scope.

This is a **data-governance workflow outside changelogs**, not a changeset executed directly on production to "mask and copy." Never grant Liquibase test pipelines permission to extract production data directly without formal design and approval.

## 11. Where Sensitive Data Can Leak Outside the Database

Migration authors often assume an isolated test database is enough. In reality, intermediate tools and artifacts are common leak vectors.

| Surface | Example Risk | Mitigation |
|---|---|---|
| Changelogs/SQL/CSVs in Git | INSERTs containing real emails, API keys, addresses | Commit synthetic data only; PR reviews and secret scanning |
| Console/CI logs | Printing full SQL containing sensitive literals | Limit logging, mask values, enforce access and retention |
| update-sql / rollback-sql artifacts | Generated SQL files hold literal data or recovery scripts | Never publish openly; review inside secure zones |
| JDBC URLs and properties files | Passwords embedded in URLs or plaintext on disk | Secret managers, redaction, and file permissions |
| Database snapshots/backups | Test backups actually contain production data | Encrypt, inventory, restrict access, set TTL, purge securely |
| Error reporting | Exceptions print SQL with bound/literal values | Strip sensitive details; lock down observability systems |
| Debug outputs | Screenshots, support tickets, manual exports | Scrub before sharing |
| Container images | Fixture CSVs or dumps copied into release images | Exclude from production artifacts and scan images |
| Object storage | Temp CSVs/dumps left with overly broad permissions | Private buckets, TTLs, auditing, and download policies |
| Network and external services | Tests send notifications to real customers | Sandboxes, mocks, and outbound allowlists |

### 11.1. SQL Previews Are Not Safe to Publish by Default

Commands such as:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

help inspect impact before deploying. However, update-sql can contain verbatim INSERT/UPDATE values when changelogs use literals. If real data slipped into a migration, archiving preview output in CI artifacts or pasting it into tickets creates yet another leak copy.

Therefore, **put only synthetic data in changelogs**, restrict log read access, and decide whether to retain SQL previews based on data classification. Never mistake checksums, encodings, or compression for content security.

### 11.2. Secrets and Test Data Are Two Separate Problems

Database passwords belong in a secret manager or protected environment variables. Yet hiding the database password **does not protect** a CSV holding real customer data. Conversely, customer data may be fully synthetic while the pipeline still leaks database credentials in logs.

Control both: infrastructure secrets and dataset contents.

## 12. Spring Boot: Profiles Must Select the Right Changelog and Database

Spring Boot can run Liquibase automatically at startup. Example **test profile** configuration used in a test environment with its own datasource:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://test-db.internal:5432/commerce_test
    username: test_runtime
    password: ${TEST_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-test.yaml
    contexts: test
    user: test_migrator
    password: ${TEST_LIQUIBASE_PASSWORD}
~~~

Example **production profile**:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://prod-db.internal:5432/commerce
    username: prod_runtime
    password: ${PROD_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-prod.yaml
    contexts: prod
    user: prod_migrator
    password: ${PROD_LIQUIBASE_PASSWORD}
~~~

These hosts, users, and environment variables are **illustrative values**, not real connection details. In actual deployments, verify the final URL, active profile, root changelog, and permissions after Spring Boot merges all config sources.

Points to remember:

- spring.liquibase.change-log selects the root changelog loaded; **production must point to a root that excludes test fixtures**.
- spring.liquibase.contexts is only a secondary filter, not a substitute for choosing the right root and database.
- If using separate Liquibase credentials, verify the migration role's connectivity and permissions; the runtime datasource may hold narrower privileges.
- Having a profile file in the repository does not guarantee that profile is active at runtime.
- Never allow production to fall back to a test profile or pick up a dangerous default datasource.
- With multiple instances, all instances must agree on root changelog, contexts, and metadata tables; Liquibase locks do not fix an instance connected to the wrong database.
- If CI/CD already executes migrations separately, consider disabling automatic runtime Liquibase per system design so only one actor executes migrations.

## 13. CI/CD: Designing Release Gates Against Accidental Fixtures

A pipeline can enforce ordered gates:

~~~text
PR / commit
    |
    v
Check files and data contents (synthetic/secret scan)
    |
    v
Confirm root changelog per environment
    |
    v
Load URL/credentials from secure store
    |
    v
Verify target environment and migration role permissions
    |
    v
Liquibase validate / status / update-sql
    |
    v
Review pending changesets + SQL preview
    |
    v
Approve update
    |
    v
Liquibase update
    |
    v
Verify data, history, logs, and side effects
~~~

### 13.1. Recommended Verification Gates

| Gate | Test Environment | Production |
|---|---|---|
| Root changelog | Permitted to include synthetic fixtures | Core schema and valid reference data **only** |
| Context | Explicitly passes test | Explicitly passes prod |
| Connection | Test DB/cluster only | Prod DB/cluster only |
| Credentials | test_migrator, zero production access | prod_migrator with least privilege |
| Input data | Synthetic or approved scrubbed dataset | No fixtures imported |
| Precondition | Guard confirming test environment | Guard confirming production environment if needed |
| SQL preview | Contains zero real PII/secrets | Reviewed SQL only; zero fixture INSERTs |
| Post-check | Fixtures present within scope, sandbox side effects | Zero test fixtures; reference data valid |

For production, a helpful **negative assertion** inspects all changesets in the effective changelog and rejects test-only IDs/paths. Do not check only top-level filenames: inspect nested includes, contexts, and final resolved config.

When deployments require human approval, approvers should see the target database (redacted of secrets), root changelog, pending changesets, change counts, and proof of zero fixtures.

### 13.2. Failures Must Fail Closed

When environment identity is unknown, guard tables are missing, contexts are unexpectedly empty, secrets are absent, or URLs fall outside the allowlist, the pipeline must **halt** instead of picking a "close enough" default.

Never grant a test job standby production privileges just to simplify config. Never use onFail: CONTINUE or MARK_RAN to bypass failed guards. Secret management and access control are part of security architecture, not mere README conventions.

## 14. Rollback, Fixture Cleanup, and Repeatability

Test fixtures may need to run repeatedly whenever a clean database is provisioned. Liquibase tracks history by id, author, and changelog path; an executed insert changeset **does not re-run** on subsequent updates unless intentional re-run settings are configured.

For clean, reproducible tests:

- Prefer **fresh test databases/containers** per major test suite or pipeline run where feasible.
- Give fixture changesets stable IDs; never edit history once deployed.
- To reset fixtures, spin up a new test database or run a dedicated cleanup workflow.
- Never enable runAlways/runOnChange on non-idempotent INSERTs, as that creates duplicates.
- When foreign keys exist, clean children before parents and guard non-fixture records.
- Avoid broad DELETEs like wiping an entire customer table just to clean 10 test rows.

Example rollback targeting only a keyed synthetic record:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-2026-004-one-fixture
      author: qa-team
      contextFilter: "@test"
      changes:
        - insert:
            schemaName: app
            tableName: demo_customer
            columns:
              - column:
                  name: fixture_key
                  value: FIXTURE-2026-004
              - column:
                  name: display_name
                  value: TEST_PERSON_0004
              - column:
                  name: email
                  value: test-person-0004@example.invalid
      rollback:
        - delete:
            schemaName: app
            tableName: demo_customer
            where: "fixture_key = 'FIXTURE-2026-004'"
~~~

This assumes fixture_key is unique, no duplicate existed prior, and no child records cause FK errors. A DELETE rollback can lose data if the key is not truly unique or if records were modified after seeding. Test only in isolated test environments and review rollback-sql beforehand.

More importantly, rolling back fixtures **does not remediate leaked real data**. If sensitive production data is discovered in test, follow security incident response: isolate, revoke access/sharing, locate copies, purge/revoke per policy, and evaluate notification obligations.

## 15. Post-Migration Data Verification

Beyond Liquibase commands, inspect the physical database and business data. Illustrative PostgreSQL queries (run only against existing test tables/schemas):

### 15.1. Verify Fixtures in Test

~~~sql
SELECT COUNT(*) AS fixture_count
FROM app.demo_customer
WHERE fixture_key LIKE 'FIXTURE-%';
~~~

Match against expected counts. For small fixtures, verify no emails exist outside the reserved fake domain:

~~~sql
SELECT COUNT(*) AS unexpected_email_count
FROM app.demo_customer
WHERE fixture_key LIKE 'FIXTURE-%'
  AND email NOT LIKE '%@example.invalid';
~~~

This query does not prove the entire database is PII-free; it checks only the email rule for tagged fixture rows.

### 15.2. Verify Zero Fixtures in Production

In production, if demo_customer is part of the shared schema:

~~~sql
SELECT COUNT(*) AS forbidden_fixture_count
FROM app.demo_customer
WHERE fixture_key LIKE 'FIXTURE-%';
~~~

The expected result is 0. If the table is **test-only and absent in production**, its absence is itself a valid post-condition; do not query a nonexistent table—verify schema catalogs and boundaries by design.

Beyond data rows, inspect Liquibase history to ensure zero test-seed changesets appear in DATABASECHANGELOG. Start with:

~~~bash
liquibase history
liquibase status --verbose
~~~

Remember that history and status reflect execution/selection under current config, **not a substitute for reading live data**. A skipped changeset does not prove nobody manually inserted fixtures into production.

### 15.3. Verify Integrity and Side Effects

After loading fixtures, verify:

1. Zero orphaned foreign keys.
2. Zero duplicate identifiers or illegal NULLs.
3. Row counts and status distributions fall within expected bounds.
4. Tests triggered zero real emails, real SMS, real payments, or production webhooks.
5. Zero test events entered analytics, data warehouses, or production reporting streams.
6. Zero real personal data appeared in run logs or artifacts.
7. Temporary databases and datasets have explicit deletion TTLs.

## 16. Hands-On Lab: Separating Reference Data and Fixtures by Environment

**Goal:** build a Liquibase scenario where the same schema serves production and test, while only test receives fake customer seeds. All files and SQL below are learning examples; never run against production.

### Step 1. Prepare Shared Business Schema

Assume core migrations create demo_customer:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: core-001-create-demo-customer
      author: db-team
      changes:
        - createTable:
            schemaName: app
            tableName: demo_customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: fixture_key
                  type: VARCHAR(64)
                  constraints:
                    nullable: false
                    unique: true
              - column:
                  name: display_name
                  type: VARCHAR(128)
                  constraints:
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
~~~

This is illustrative: in real designs, you do not have to put a fixture_key column on a production customer table. You can use a separate fixture schema/table or a product-appropriate tagging strategy.

### Step 2. Create Test Fixtures in a Separate Changelog

~~~yaml
databaseChangeLog:
  - changeSet:
      id: test-2026-005-demo-customer
      author: qa-team
      contextFilter: "@test"
      changes:
        - insert:
            schemaName: app
            tableName: demo_customer
            columns:
              - column:
                  name: fixture_key
                  value: FIXTURE-LAB-001
              - column:
                  name: display_name
                  value: TEST_PERSON_LAB
              - column:
                  name: email
                  value: test-person-lab@example.invalid
~~~

In a real project, this changeset must live inside a fixture changelog included **exclusively** by the test root. If your organization requires a guard, add a HALT precondition as shown in Section 6.

### Step 3. Preview Planned SQL on Test

Using the properly configured test connection and test root:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-test.yaml --context-filter=test validate
liquibase --changelog-file=db/changelog/db.changelog-test.yaml --context-filter=test status --verbose
liquibase --changelog-file=db/changelog/db.changelog-test.yaml --context-filter=test update-sql
~~~

Confirm the test root contains the fixture, INSERT SQL uses strictly synthetic values, the target connection is the test database, and zero real personal data exists.

### Step 4. Verify Production Negatively

**Never run update with the test root on production.** To verify safe release mechanics, use a separate simulated production database (holding zero real data) and the production root:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-prod.yaml --context-filter=prod validate
liquibase --changelog-file=db/changelog/db.changelog-prod.yaml --context-filter=prod status --verbose
liquibase --changelog-file=db/changelog/db.changelog-prod.yaml --context-filter=prod update-sql
~~~

Confirm neither changeset test-2026-005-demo-customer nor fixture INSERT SQL appears in the plan. If it appears, halt and fix the root changelog; never solve it merely by toggling contexts.

### Step 5. Deploy to Test Database and Reconcile

Once config is verified, on the authorized test database run:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-test.yaml --context-filter=test update
liquibase --changelog-file=db/changelog/db.changelog-test.yaml --context-filter=test history
~~~

Verify FIXTURE-LAB-001 appears exactly once with no side effects outside the sandbox. On the simulated production database, run the matching flow with the production root and confirm the fixture does not exist.

### Step 6. Document Lessons Learned

Record in your lab notes:

- Which root changelog each environment used.
- Shared changesets vs. test-only changesets.
- Whether contextFilter prevented execution when contexts were omitted.
- How preconditions and database guards behaved when misconfigured.
- Why excluding fixtures from the production root is stronger than relying on contexts alone.
- Which checks detect test data entering production.
- Which logs/artifacts can expose SQL/data and how to restrict them.

Never use a real production database to test intentional failure scenarios. Wrong URLs, mismatched contexts, or guard failures must be tested strictly in isolated sandboxes.

## 17. Incident Scenarios and Response Procedures

### Scenario A: Fixtures Discovered in Production

1. Identify which rows are fixtures, which changeset created them, and when.
2. Block upcoming deployments if the pipeline still risks including fixtures.
3. Assess side effects: emails, payments, notifications, analytics, billing, or downstream syncs.
4. Back up and preserve required incident evidence before modifying anything.
5. Author a conditional corrective changeset deleting only verified fixture rows—never delete broadly by fake-looking names.
6. Check foreign keys and external impacts irreversible via DELETE.
7. Fix root changelogs, permissions, and CI gates to prevent recurrence.

### Scenario B: Production Data Appears in a Test Database

1. Isolate the dataset and suspend access/sharing immediately.
2. Trace data origin, transfer path, and any users or systems with access.
3. Locate copies across backups, logs, CI artifacts, object storage, reports, and downstream systems.
4. Trigger security incident response and applicable governance notifications.
5. Delete/revoke data per policy; confirm backups and artifacts expire or are purged properly.
6. Replace with synthetic data or an approved scrubbed dataset.
7. Add controls, tests, and document root cause.

Never declare an incident closed merely because a test table was dropped; data may already reside in logs or backups.

## 18. Common Misconceptions

| Misconception | Reality to Understand |
|---|---|
| "Having a test context means it can never run in prod" | Running the wrong root/context still selects fixtures; separate roots, permissions, and DBs |
| "Omitting context makes Liquibase skip all contextual changesets" | Never assume this; use `@test` and verify your version/configuration |
| "Using fake names in test data is enough" | Emails/phones/IDs may still belong to real people or hit real systems |
| "Hashing emails provides complete anonymization" | Vulnerable to dictionary lookups or linkage, especially over small domains |
| "A dedicated test DB makes production snapshots safe" | Access controls, backups, logs, and retention are often weaker than production |
| "Liquibase automatically masks PII in SQL previews" | Raw SQL and INSERTs can print literals verbatim |
| "All seed data is test-only" | Some reference data is mandatory for production |
| "MARK_RAN safely skips wrong-environment seeds" | Records execution history without running, masking orchestration bugs |
| "Rolling back seeds fixes any leak" | Data may already have been copied, logged, or transmitted externally |
| "A secret manager solves all data risks" | It protects credentials; it does not scrub datasets containing PII |

## 19. Pre-Release Checklist

- [ ] Separated production-required reference data from test-only fixtures.
- [ ] Production root **excludes** fixture changelogs and test data files.
- [ ] Contexts/labels defined intentionally; fixtures use appropriate mandatory constraints.
- [ ] Not relying solely on context filters to prevent cross-environment runs.
- [ ] Dev/test/prod isolate databases or resources, URLs, credentials, and permissions.
- [ ] Pipeline verifies target database, schema, root changelog, and pending changesets before update.
- [ ] Fail-closed guards/preconditions configured where appropriate, never bypassed with MARK_RAN.
- [ ] Fixtures generated from synthetic data with identifying keys and zero real PII.
- [ ] Any production-derived data formally approved, minimized, transformed, and assessed for re-identification risk.
- [ ] Tests never connect to real email/SMS/payment/webhook endpoints.
- [ ] Zero passwords, tokens, or sensitive data committed in YAML, SQL, CSV, or properties files.
- [ ] Logs, SQL previews, CI artifacts, database backups, and error screenshots have restricted access and retention.
- [ ] Fixtures are reproducible and cleanable under controlled procedures.
- [ ] Reviewed validate, status, and update-sql using each environment's exact connection and config.
- [ ] Negative assertions confirm production contains zero fixtures or test changesets.
- [ ] Post-verified integrity, live data, Liquibase history, and side effects.
- [ ] Incident response procedure ready if sensitive data or fixtures land in the wrong environment.
- [ ] Deployed changesets are never edited; data changes use new verified changesets.

## 20. Conclusion

**Keeping test data separate and preventing sensitive data leaks is a systems architecture problem, not just setting contextFilter in Liquibase.** Clearly separate reference data from synthetic fixtures; keep the production root changelog an allowlist excluding test files; isolate databases, permissions, and networks; and make preconditions fail closed when environment checks fail.

Liquibase continues to provide changelogs, changesets, checksums, and deployment history for verifiable change management. Yet access controls, real data, logs, SQL previews, backups, and downstream integrations require dedicated security governance. Combining synthetic data, pre/post-migration checks, controlled rollbacks/cleanup, and consistent CI/CD gates lets teams develop and test safely without polluting production or leaking sensitive information.
