# Upgrading Liquibase, JDBC, and Extensions with Compatibility Testing

## 1. Why Upgrade the Entire Toolchain as a System?

In the DATABASE_SCHEMA_MIGRATION_LIQUIBASE module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. For migrations to run reliably, teams must also verify changes, prepare rollbacks, coordinate across environments, and integrate with Spring Boot or CI/CD. When upgrading Liquibase, changing only the core library version may not be enough: the JDBC driver, extensions, Java runtime, Spring Boot, and the DBMS all participate in parsing changelogs, generating SQL, connecting, executing, and recording history.

An incompatible combination of versions can cause a variety of failures:

- The application fails to start because an extension cannot find a Liquibase core API or class.
- The JDBC driver does not support the Java runtime, DBMS, or authentication mode in use.
- Generated SQL differs from before in data types, quoting, defaults, sequences, or DDL syntax.
- Old changelogs no longer parse or validate the way they used to.
- Checksums are recomputed or changesets are identified differently after changing versions.
- Migrations succeed on a fresh database but fail when upgrading from an existing schema.
- A plugin/extension pulls in a conflicting JDBC driver or transitive library.

Therefore, an upgrade requires a **compatibility matrix, testing against a representative real database state, a release plan, and a fallback path**. The goal is to prove the new toolchain executes both existing and upcoming migrations correctly before introducing it to production.

## 2. Components to Include in the Compatibility Matrix

### 2.1. Liquibase Core

Liquibase core is responsible for reading changelogs, building change objects, evaluating preconditions/contexts/labels, generating SQL, executing changesets, calculating checksums, and managing history. When upgrading versions, check:

- YAML, XML, JSON, and formatted SQL changelog syntax currently in use.
- Change types and attributes present in older changesets.
- SQL generation per DBMS and DBMS version.
- Transaction, lock, retry, and error-handling behavior.
- Checksum calculation/matching and updates to DATABASECHANGELOG.
- Changes to commands, configuration, logging, and APIs used by the application.

Do not test only new changelogs. A change in the parser or SQL generator can affect hundreds of legacy changesets even when the changelog source has not changed.

### 2.2. JDBC Driver

The JDBC driver translates JDBC calls into the database's native wire protocol. Verify:

- The driver supports the running Java runtime.
- The driver supports the operating DBMS server version.
- The driver supports the environment's authentication, TLS, certificates, and connection properties.
- Metadata returned by the driver to Liquibase is accurate: data types, schemas, catalogs, constraints, sequences, generated columns, and object names.
- Transaction, auto-commit, batching, timeout, network retry, and exception SQLState behavior.
- Changes in timezone handling, timestamp precision, UUID, JSON, decimal, and Unicode.

A newer driver may fix bugs while also changing metadata or connection defaults. An older driver may still connect yet fail to recognize features of a newer server. Never infer compatibility merely because the application opens a connection.

### 2.3. Extensions and Plugins

Extensions can add change types, parsers, generators, preconditions, output formats, or platform integrations. Extensions typically depend on Liquibase core APIs and may pull in additional libraries.

For each extension, verify:

- Which Liquibase core versions the extension version supports.
- Whether the extension supports your target Java runtime and DBMS.
- Whether it uses SPI/ServiceLoader to register change types or services.
- Which dependencies it pulls in—especially Liquibase core, JDBC drivers, logging, and XML/YAML/JSON libraries.
- Whether migration or configuration changes are needed when upgrading the extension.
- Whether its license, security advisories, and release cadence are acceptable.

Never upgrade an extension independently if its documentation requires pairing with a specific Liquibase core version.

### 2.4. Platform and Integration Components

| Component | Details to Lock Down | Reason |
|---|---|---|
| Java runtime | Vendor, major version, patch/runtime image | Affects bytecode, TLS, class loading, and JDBC |
| Spring Boot | Application version and dependency management | Governs Liquibase auto-configuration and dependency management |
| Liquibase core | Current version and target version | Parser, SQL generator, checksums, APIs |
| JDBC driver | Artifact, version, DBMS/server version | Connectivity and metadata |
| Extension | Artifact, version, core compatibility | Additional change types/services |
| DBMS | Engine, edition, version, compatibility level | SQL dialect and capabilities |
| Build tool | Maven/Gradle wrapper and dependency lock/management | Reproducibility of the dependency graph |
| Runtime image | JDK, OS, CA certificates, timezone data | Differences between local and production |

A Spring Boot upgrade can transitively change the Liquibase or JDBC driver version managed by its BOM. Inspect the actual dependency graph rather than just reading directly declared versions.

## 3. Building a Compatibility Matrix Before Editing Dependencies

### 3.1. Record the Current State

Create an inventory of the running version set:

| Component | Current | Target | Verification Source |
|---|---|---|---|
| Java | Example 17 | Example 21 | Runtime image and pipeline |
| Spring Boot | Currently released version | Target version | BOM / release notes |
| Liquibase core | Currently released version | Target version | Dependency tree |
| JDBC driver | Current artifact and version | Target version | Dependency tree, vendor matrix |
| Extension A/B | Current version | Compatible version | Extension documentation |
| DBMS | Engine and server version | Keep unchanged or upgrade separately | Database inventory |
| Changelog | Format and change types used | Unchanged or migrated | Changelog repository |

Example versions in this table are not version recommendations. Fill in your application's actual values and verify against each component's release documentation.

### 3.2. Verify Pairwise Dependencies

Do not ask only "Does Liquibase version X run on Java Y?" Verify all pairwise relationships:

1. Liquibase core with Java runtime.
2. Liquibase core with each extension.
3. JDBC driver with Java runtime.
4. JDBC driver with DBMS server version and authentication/TLS mode.
5. Spring Boot with managed or overridden Liquibase core.
6. Spring Boot with datasource pool and JDBC driver.
7. Extensions with other transitive libraries in the application.
8. Liquibase SQL generator with every DBMS/edition/version in the deployment matrix.

Record the exact source of confirmation: release notes, compatibility matrices, vendor documentation, resolved issues, or internal test runs. If documentation does not confirm a pair, flag it as requiring testing rather than extrapolating from an adjacent pair.

### 3.3. Distinguish Officially Supported vs. Internally Observed Compatibility

A combination might run in one test without being in a vendor's supported matrix. Track two separate statuses:

- **Supported:** official documentation confirms the combination is within supported scope.
- **Verified internally:** the team executed required test scenarios on that combination.

For production, aim for both official support evidence and internal test results. An officially unconfirmed combination may still be accepted under organizational risk policy, provided that decision is documented.

## 4. Managing Versions in Maven, Gradle, and Spring Boot

### 4.1. Pin Versions and Avoid Floating Dependencies

Never let versions depend on `latest`, wildcards, or repositories that mutate artifacts over time. Pin versions of:

- Liquibase core.
- JDBC driver.
- Every extension.
- Build plugins participating in changelog validation/generation.
- Supporting libraries overridden outside the BOM.

If the Spring Boot BOM manages a version, let the BOM manage it when suitable. When an override is necessary, document the reason, verify compatibility, and centralize the override to avoid conflicting declarations.

### 4.2. Inspect the Dependency Graph

With Maven, use:

~~~bash
mvn dependency:tree
~~~

With Gradle, use:

~~~bash
./gradlew dependencies
~~~

Look for:

- Multiple versions of Liquibase core appearing simultaneously.
- An extension pulling in a different Liquibase core version.
- Multiple JDBC drivers for the same DBMS.
- Logging/YAML/XML libraries downgraded or upgraded to unintended versions.
- Excluded or overridden dependencies dropping a required service provider.

Archive the dependency graph output in the upgrade record or CI artifacts. Use the Maven/Gradle wrapper and the same repository settings as the pipeline so results are reproducible.

### 4.3. Managing Versions via BOM

The Spring Boot dependency management BOM coordinates versions across many libraries. When upgrading Spring Boot, managed versions may shift. Check:

- The Liquibase version selected by the BOM.
- The JDBC driver version selected by the BOM or declared by the project.
- Connection pool and logging libraries.
- Whether plugin/runtime dependencies share a classpath or are isolated.

Never override a dependency just to grab the latest release without checking related dependencies. If the Liquibase CLI in CI/CD differs from the Liquibase library inside Spring Boot, actively verify both environments share identical changelog parsing and SQL semantics.

## 5. Extensions: Checking APIs and Classpath

### 5.1. Read Extension Release Notes

Maintain a compatibility table for each extension:

| Item | Question |
|---|---|
| Liquibase core | Which core versions was the extension built/tested against? |
| Java | Which Java version do its bytecode and APIs require? |
| DBMS | Which engines/versions do its change types support? |
| Changelog | Did YAML/XML/SQL structure or attributes change? |
| Runtime | Does it require new service providers, resources, or properties? |
| Dependencies | Does it pull extra libraries or create version conflicts? |
| Security | Are there patches or CVEs to address? |

If an extension publishes no compatibility matrix, read release notes/source and test inside a real application. Never assume an extension is compatible merely because Maven/Gradle resolved its dependencies.

### 5.2. Check ServiceLoader and Resources

Some extensions register components via the Java Service Provider Interface (SPI). During application packaging, shading, minimization, or repackaging can drop or overwrite service metadata files. Symptoms typically include Liquibase failing to recognize a change type, database implementation, or service even though the JAR appears in the dependency tree.

Verify:

- The extension JAR contains the required service descriptor.
- Packaging preserves service descriptors when merging/repackaging JARs.
- The runtime classloader sees the right classes and resources.
- Two extensions do not register conflicting implementations for the same service.

Test on the packaged production-like artifact—not only inside an IDE where the classpath differs.

### 5.3. Distinguish Classpath Errors from SQL Errors

If Liquibase reports a missing change type or class, first check the dependency graph, API versions, and ServiceLoader. If the change type is recognized yet the SQL is invalid or rejected by the database, check the SQL generator, DBMS/version, driver, and permissions. Diagnosing the right layer keeps you from editing changelogs to work around a classpath issue.

## 6. JDBC Drivers: Connecting Successfully Is Not Enough

### 6.1. Verify Connections and Metadata

After upgrading a driver, check:

- Connectivity to the exact host, port, database/catalog, and schema.
- TLS, certificate chain, hostname verification, and authentication.
- `DatabaseMetaData` returns the expected product name/version and driver name/version.
- Required catalogs, schemas, tables, columns, indexes, primary keys, and foreign keys are listed accurately.
- Data types and default expressions are recognized as expected.
- Transactions, isolation, auto-commit, and batching behave properly.

Liquibase relies heavily on JDBC metadata across many operations. A driver can connect fine while returning subtly different metadata, causing `diff`, preconditions, snapshots, or change types to behave incorrectly.

### 6.2. Data Types Requiring Dedicated Testing

| Data Group | Test Scenarios |
|---|---|
| Timestamp/date | UTC, offsets, session timezones, DST, and precision |
| Decimal/numeric | Precision, scale, rounding, boundary values, and overflow |
| UUID/GUID | Round-trip, binary/text representation, and metadata |
| JSON | Encoding, native type, retrieval, and default expressions |
| Boolean | `true`/`false`/NULL mapping between driver and DBMS |
| Unicode | Multi-byte characters, collation, byte vs. character length |
| Binary/LOB | Large payloads, streaming, and transactions |
| Generated/identity | Metadata, sequences, and auto-generated values |

If the application uses the `java.time` API, test both Hibernate/JPA mappings and raw JDBC. Never assume a driver upgrade preserves identical handling of `Timestamp`, `OffsetDateTime`, `Instant`, or `LocalDateTime`.

### 6.3. Networking, Timeouts, and Retries

A new driver may alter default socket timeouts, login timeouts, keepalives, retries, or network error handling. Test:

- Database starting more slowly than expected.
- Connection dropping mid-metadata read.
- Long-running migrations holding connections/transactions.
- Failover or proxy node switching.
- Timeouts occurring during non-transactional DDL.

Never automatically retry a non-idempotent changeset just because the driver threw a connection error. Before retrying, determine whether the database already executed the statement and cross-check DATABASECHANGELOG along with object state.

## 7. Upgrading Liquibase Without Corrupting Changeset History

### 7.1. Test on a Database Clone

Before changing versions in production, create a clone with:

- The same DBMS engine/edition/version or an approved representative version.
- Schema and data sufficient to exercise preconditions, constraints, indexes, and data migrations.
- Existing DATABASECHANGELOG and DATABASECHANGELOGLOCK tables.
- Equivalent contexts, labels, parameters, and schema settings.

Do not test solely on an empty database. A fresh database validates the greenfield path, not upgrading a system carrying years of history across many releases.

### 7.2. Check Checksums and Already-Deployed Changesets

Checksums are tied to changeset content and how a given Liquibase version computes them. When upgrading Liquibase, watch for:

- Whether old changesets are still recognized as already executed.
- Whether new checksum mismatches appear.
- Whether checksum version/format upgrades occur that Liquibase must handle.
- Whether `validCheckSum` is intentionally in use.
- Whether any changeset was edited after already deploying to an environment.

Never treat `clearCheckSums` as a routine step for every upgrade. That command forces Liquibase to recompute checksums; it does not fix broken changeset content and does not prove migrations are safe. Use it only after understanding the root cause, testing on a database clone, getting approval, and knowing the exact historical impact.

If a checksum mismatch comes from editing an already-deployed changeset, prefer restoring the released content or creating a new changeset for the desired change. Never alter production history just to get `update` past validation.

### 7.3. Check Locks and Partial-Run State

If a prior process stopped mid-migration, a lock or partially executed DDL may remain depending on the DBMS. Before upgrading:

1. Confirm no old Liquibase runner remains active.
2. Inspect DATABASECHANGELOGLOCK and logs from the previous run.
3. Identify the last recorded changeset.
4. Reconcile actual objects against changeset SQL.
5. Release locks only via an approved procedure after confirming no process holds the lock.

Never delete or edit lock rows casually. Never run two Liquibase versions concurrently against the same metadata schema without explicitly verifying coordination.

## 8. Step-by-Step Upgrade Workflow

### Step 1: Define the Goal and Scope Changes

State the upgrade reason clearly: security patches, newer Java/DBMS support, generator bug fixes, a required extension, or a Spring Boot platform upgrade. Keep the change set small and attributable. Whenever possible, avoid upgrading Liquibase core, JDBC driver, DBMS, and Spring Boot simultaneously; separating major changes makes isolating test failures straightforward.

### Step 2: Read Release Notes and Compatibility Matrices

Read notes for every release between current and target—not just the final version. Look for:

- Breaking changes and removed APIs.
- SQL generator or change type changes.
- Checksum/parser/configuration changes.
- Security patches.
- Minimum Java or DBMS requirements.
- JDBC authentication, TLS, or metadata changes.
- Corresponding extension version requirements.

Document which items directly affect your active changelogs.

### Step 3: Update Dependencies on a Dedicated Branch

Pin target versions, adjust BOM/overrides intentionally, and inspect the dependency graph. Verify only one Liquibase core exists at runtime alongside the right driver and compatible extensions. Package the artifact to catch resource/classpath issues early.

### Step 4: Run Static Changelog Validation

Run `validate` using the exact target Liquibase version and extension classpath. Check the master changelog as well as all includes, parameters, contexts, labels, and formatted SQL. Validation does not replace running against a real database.

### Step 5: Generate SQL and Review Diffs

Run `update-sql` for every supported DBMS/version. Compare old and new SQL, focusing on:

- Data types, precision, and defaults.
- Identifier quoting/casing/schema qualification.
- Identity/sequence, index, and constraint definitions.
- DDL transaction boundaries.
- Native SQL or `modifySql`.
- Statements generated by extensions.

A SQL difference is not automatically a bug; determine whether it preserves semantics and satisfies operational requirements.

### Step 6: Test Against a Database with History

Restore a representative database clone and run `status`, `update-sql`, and `update` with the new version. Verify:

- Already-deployed changesets do not re-run.
- Pending changesets are selected accurately.
- Checksums and history are handled as expected.
- Post-update schema/data are accurate.
- Locks are released.
- Logs contain no unexplained errors or warnings.

### Step 7: Test Against an Empty Database

Create a fresh database and execute the full changelog from scratch. This catches hidden dependencies on pre-existing objects, manual schemas, or migrations that only work when upgrading from a specific state.

### Step 8: Test Application Integration

Start the Spring Boot application using the exact runtime image, datasource, driver, and Liquibase configuration. Verify health checks, repositories, transactions, queries, routines, connection pools, and data mappings.

### Step 9: Rehearse Deployment and Fallback

Rehearse the exact pipeline, credentials, target, approvals, timings, and observability steps. Prepare to revert to the old artifact/dependencies if the migration has not run; if the migration already ran, evaluate forward-fix or controlled rollback.

### Step 10: Release with Monitoring

Pick an appropriate window and monitor the migration job, duration, locks, SQL errors, executed changeset count, and application health. Expand rollout only after post-migration checks pass.

## 9. Required Compatibility Test Suite

### 9.1. Minimum Matrix

| Scenario | Empty DB | DB with History | Goal |
|---|---:|---:|---|
| Validate changelog | Yes | Yes | Parser and extensions recognize everything |
| Status/update-sql | Yes | Yes | Correct changeset selection and SQL |
| Full update | Yes | Yes | Fresh install and upgrade paths |
| Checksum/history | Insufficient | Yes | Preserve history and changeset identity |
| Rollback or forward-fix | Yes | Yes | Recover/adjust state |
| Metadata/permissions | Yes | Yes | Driver and user read/write properly |
| Application smoke test | Yes | Yes | Real JDBC mappings and queries |
| Lock/concurrency | Yes | Yes | Multiple runners do not corrupt state |

### 9.2. Testing per DBMS

If the product supports PostgreSQL, MySQL, SQL Server, and Oracle, run the test suite on each supported engine/version. H2 or mock databases help with basic app tests, but never prove compatibility for production DDL, metadata, locking, or data types.

| Layer | PostgreSQL | MySQL | SQL Server | Oracle |
|---|---|---|---|---|
| JDBC connection/TLS | Test | Test | Test | Test |
| Metadata snapshot | Test | Test | Test | Test |
| SQL generation | Test | Test | Test | Test |
| Fresh install | Test | Test | Test | Test |
| Upgrade from history | Test | Test | Test | Test |
| Rollback/forward-fix | Test | Test | Test | Test |
| Spring Boot runtime | Test | Test | Test | Test |

Every pipeline branch need not run on every commit if cost is high, yet every supported DBMS must have a scheduled cadence and clear pass criteria before release.

### 9.3. Use Ephemeral Databases and Representative Data

Containerized/ephemeral databases enable repeatable testing, provided the image/version matches the target environment. For features unavailable in test images, use a suitable DBMS environment. Datasets must be rich enough for preconditions, constraints, backfills, indexes, and migration performance to exhibit realistic behavior.

Testing must not merely check whether `update` exits with code 0. Verify schema metadata, row counts, column types, defaults, indexes, constraints, execution types, checksums, and application reads/writes afterward.

## 10. Compatibility Testing for Specific Extensions

For each extension, build a small isolated test:

1. Declare the pinned extension version in the dependency graph.
2. Verify Liquibase discovers the extension/service after packaging.
3. Parse changelogs containing extension change types or attributes.
4. Run `validate` and `update-sql` on each extension-supported DBMS.
5. Run `update` on an ephemeral database.
6. Inspect generated metadata, objects, and data.
7. Test rollback if the extension supports rollback, or validate a forward-fix.
8. Verify the extension works inside the production-like runtime image.

If an extension provides custom change types, never assume Liquibase can auto-generate rollback SQL. Read the extension's documentation and verify actual rollback SQL. If an extension relies on unstable internal APIs, pin core and extension versions as a tested pair.

## 11. Compatibility Between Spring Boot and Liquibase

### 11.1. Auto-Configuration and Dependency Management

Spring Boot auto-configures Liquibase when the dependency is present and datasource conditions match. When upgrading Spring Boot, check:

- Whether `spring.liquibase.*` properties remain supported and bind properly.
- Which Liquibase version the BOM selects.
- Whether the JDBC datasource/connection pool initializes before Liquibase as expected.
- Whether a dedicated Liquibase datasource is selected as intended.
- Whether custom `SpringLiquibase` beans or `@LiquibaseDataSource` conflict with auto-configuration.
- Whether `spring.liquibase.enabled` is toggled accurately in jobs vs. runtime.

If migrations run in a separate CI/CD job, the runtime application can disable Liquibase auto-run once the pipeline updates the schema. Configuration must stay consistent across local, test, and production; avoid letting local startup migrations mask issues that a standalone pipeline would hit.

### 11.2. Never Mix Two Liquibase Versions Accidentally

A project might run Liquibase CLI in pipelines and the Liquibase library in the application. Keep both synchronized or intentionally aligned:

- Same core and extension versions whenever possible.
- Same master changelog and SQL resources.
- Same contexts, labels, parameters, and schemas.
- Same DBMS driver or a verified driver combination.

If the CLI runs a newer version while application startup runs an older version, the exact same changelog can parse or generate SQL differently. Log exact versions in pipeline logs and artifacts.

## 12. Rollback Planning for Toolchain Upgrades

### 12.1. Distinguish Dependency Rollback from Database Rollback

There are two types of rollback:

- **Toolchain rollback:** reverting to the previous artifact/container image, Liquibase core, driver, and extensions.
- **Database rollback:** reversing changesets or repairing modified schema/data.

Rolling back the toolchain does not automatically undo already-executed migrations. If the newer Liquibase version updated the schema or history, running the older version afterward might be unsafe. Before release, verify whether the older version can still read the new history, checksums, and schema.

### 12.2. Choose Forward-Fix When Needed

DDL on some DBMSs can implicitly commit or fail to roll back atomically. A changeset can execute partially before failing. If the database already changed, a forward-fix is sometimes safer than full rollback. Determine:

- Which changesets were recorded in DATABASECHANGELOG.
- Which SQL executed before the failure.
- Actual current objects and data.
- Which driver/Liquibase version produced that state.
- Whether old/new applications are compatible with the current schema.

Never manually edit checksums or delete history rows to force re-execution. Record the state and write an intentional corrective changeset.

### 12.3. Expand–Contract for Applications

When upgrading tooling alongside schema/application changes, prefer backward-compatible steps:

1. Expand: add new columns/tables/indexes while older applications still run fine.
2. Deploy applications capable of reading/writing both old and new structures where needed.
3. Backfill and verify data.
4. Cut traffic over to the new logic.
5. Contract: drop old structures in a later release once zero consumers remain.

Never bundle a Liquibase upgrade, JDBC driver swap, and breaking schema change into one indivisible step without testing and a recovery plan.

## 13. Post-Upgrade Observability

During the first run with the upgraded toolchain, monitor:

- Liquibase version, Java version, JDBC driver, and extension versions in startup/job logs.
- Database product/version reported by the driver.
- Total pending changesets and executed changeset count.
- Duration of each changeset and total migration time.
- Lock waits, connection timeouts, deadlocks, and SQL exceptions.
- Checksum validation, preconditions, and warnings.
- Post-migration schema/data state.
- Application health checks and query errors after rollout.

Never log passwords, access tokens, or JDBC URLs with credentials. Logs should link release, commit, migration job, and database target without leaking secrets.

Define release halt thresholds ahead of time: for example, migration exceeding expected duration, lock held too long, unexpected changeset count, SQL errors, or failed smoke tests. Base thresholds on each system's characteristics rather than one universal number for every database.

## 14. Common Issues and Diagnostics

| Symptom | Layer to Check First | Remediation |
|---|---|---|
| Custom change type not found | Extension/classpath/SPI | Check dependency tree, service descriptors, and packaging |
| `NoSuchMethodError` or `ClassNotFoundException` | Core-extension API or duplicate dependency versions | Align versions, remove conflicting transitive dependencies |
| Cannot connect to database | JDBC driver, TLS, authentication, network | Check driver/server matrix and connection properties |
| Connects, but snapshot misses objects | JDBC metadata, catalog/schema permissions | Inspect metadata API and grants |
| SQL preview differs from old version | SQL generator, DBMS version, extension | Review SQL diff and test on real DBMS |
| Checksum mismatch after upgrade | Changeset edited or checksum calculation changed | Compare against released source and test on clone |
| Passes on empty DB, fails on existing DB | Upgrade path, preconditions, real data | Test from history snapshot and representative dataset |
| Liquibase lock not released | Old process, timeout, or mid-migration failure | Verify process and object state before handling lock |
| Spring Boot runs Liquibase twice | Auto-configuration and custom beans | Inspect beans, datasources, and lifecycle |
| Works locally, fails in CI | Different JDK, classpath, DBMS, profile, or version | Use wrapper/image/config matching pipeline |

When diagnosing, collect full versions, dependency graph, SQL previews, secret-scrubbed logs, DATABASECHANGELOG state, and object metadata. Never change multiple components simultaneously before isolating the root cause.

## 15. Release Checklist for a New Version Bundle

- [ ] Current/target versions recorded for Java, Spring Boot, Liquibase core, JDBC driver, extensions, and DBMS.
- [ ] Compatibility matrix and release notes confirmed for every dependency pair.
- [ ] Dependencies pinned; no `latest` or floating versions used.
- [ ] Dependency graph free of duplicate Liquibase core or conflicting JDBC drivers.
- [ ] Extensions compatible with core/Java/DBMS and SPI resources preserved after packaging.
- [ ] Packaged artifact tested on a production-like runtime image.
- [ ] Master changelog and all includes validated with the target version.
- [ ] `update-sql` reviewed for every supported DBMS/version.
- [ ] `update` tested from both an empty database and a realistic database with history.
- [ ] Checksums, DATABASECHANGELOG, locks, and execution types verified.
- [ ] Data types, defaults, identifiers, constraints, indexes, and JDBC metadata verified.
- [ ] Transactions, timeouts, retries, TLS, authentication, and connection pooling tested.
- [ ] Application integration/smoke tests passed with the new driver and schema.
- [ ] Migration pipeline rehearsed with verified credentials/target.
- [ ] Separate toolchain rollback and database recovery plans ready.
- [ ] Forward-fix ready if DDL committed or migration partially applied.
- [ ] Observability logs/metrics and release-halt thresholds in place.

**Conclusion:** upgrading Liquibase, JDBC drivers, and extensions modifies the entire migration execution chain. Build a version matrix, verify APIs/classpath, JDBC metadata, and SQL generation; then test both fresh installs and upgrades from history on every supported DBMS. Keep dependencies reproducible, protect checksums and history tables, plan toolchain rollbacks separately from database rollbacks, and release with monitoring. This discipline ensures DATABASE_SCHEMA_MIGRATION_LIQUIBASE continues managing schema and data reliably as Java, Spring Boot, drivers, Liquibase, and extensions evolve.
