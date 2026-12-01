# Testing Extensions Across Target Liquibase Versions

## 1. Purpose and Context

Liquibase can be extended to support custom change types, preconditions, database implementations, SQL generators, parsers, snapshot generators, or specialized integrations. Extensions typically run in-process alongside Liquibase core, using the APIs and extension discovery mechanisms of the active core version. Therefore, an extension that works on a developer workstation is not guaranteed to behave properly when deployed with another Liquibase version, a different classpath, or a different DBMS.

Testing an extension across target versions must answer three questions:

1. Can the extension load and link cleanly against every Liquibase version declared as supported?
2. Does the extension produce correct behavior across every supported DBMS, JDBC driver, and Java runtime?
3. Does the packaged artifact running in real environments discover the extension properly, avoid dependency conflicts, and preserve migration history accuracy?

A passing unit test run proves only a fraction of the picture. You must combine API compatibility testing, discovery, parsing/serialization, SQL generation, real-database integration, rollback, upgrade, and packaged artifact verification.

This lesson belongs to the **Extensions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's objective is mastering schema and data change management with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **testing extensions across target Liquibase versions**.

After this lesson, you should be able to:

1. Define the target compatibility matrix of core, Java, DBMS, and JDBC driver versions.
2. Distinguish source, binary, runtime behavior, and SQL semantics compatibility.
3. Verify an extension is properly discovered via discovery/classloader mechanisms.
4. Test parsing, serialization, validation, SQL generation, execution, and rollback.
5. Run integration tests across every DBMS/version within the supported scope.
6. Detect dependency conflicts and discrepancies between test classpaths and deployed artifacts.
7. Test Liquibase core upgrades against databases already containing `DATABASECHANGELOG`.
8. Automate the test matrix in CI and publish an evidence-backed support scope.

## 2. Which Parts of Liquibase Can Extensions Extend?

Liquibase exposes multiple extension points. Depending on requirements, an extension can provide:

| Extension Category | Responsibility | Risks Requiring Tests |
|---|---|---|
| Custom change | Models a new schema/data change in changelogs | Property parsing, validation, SQL generation, execution, and rollback |
| Custom precondition | Evaluates checks before a changeset | Accuracy, error handling, messages, and `HALT`/`MARK_RAN` behavior |
| Database implementation | Adds or adapts DBMS recognition/capabilities | URL/metadata detection, quoting, transactions, and datatypes |
| SQL generator | Translates change objects into DBMS-specific SQL | Syntax, statement ordering, quoting, and SQL equivalence |
| ChangeLog parser | Reads additional changelog formats | Parsing, encoding, includes, and syntax errors |
| Snapshot/diff extension | Reads metadata or compares database objects | Catalog accuracy, dependencies, and performance |
| Resource integration | Supplies changelogs/SQL from resource sources | Paths, encoding, access control, and immutability |
| Command/integration extension | Connects custom workflows or commands | Parameters, lifecycle, logging, and error handling |

Not every extension uses the same SPI. Some use interfaces/abstract classes, annotations, `ServiceLocator`, or service descriptors; exact discovery depends on the extension point and Liquibase version.

Before writing tests, identify which contract the extension implements, which entry points Liquibase calls, and which APIs are public extension APIs. Never rely on an internal class merely because it exists in one version's source code.

## 3. Building a Supported Version Matrix

You cannot claim an extension supports "Liquibase 4.x" without specifying the tested versions. Any major/minor/patch release can introduce API, dependency, parser, SQL generation, or behavioral changes.

A minimal matrix should specify:

| Axis | Values to Specify |
|---|---|
| Liquibase core | Minimum supported version, current production version, upcoming target upgrade version |
| Java runtime | JDK versions supported by the product |
| DBMS | PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, or the product's actual DBMS engines |
| DBMS version | Supported major/minor server versions |
| JDBC driver | Driver versions tested with each DBMS |
| Spring Boot | Boot version if the extension loads inside a Spring application |
| Extension dependencies | Supporting libraries and their versions |
| Packaging | CLI, Maven/Gradle plugin, Spring Boot JAR, container, or admin environment |

Record exact versions in CI—for instance, Liquibase core like `4.x.y`, JDK like `17`/`21`, and DBMS server like `15`/`16`. These numbers are illustrative placeholders; each project must pick exact versions matching its support policy.

### 3.1. You Do Not Always Need the Full Cartesian Product

With 4 Liquibase versions, 3 JDKs, 4 DBMS engines, and 3 drivers, testing every combination can be expensive. Stratify your testing:

- Run unit/contract tests across every declared supported core version.
- Run integration tests on core/DBMS pairs carrying high risk or SQL differences.
- Run artifact smoke tests for each real packaging mode.
- Add test coverage for combinations where driver, Java, or DBMS changed.
- Run a fuller matrix prior to major releases or extension-point changes.

Pairwise testing can reduce combinations, but mandatory product-contract combinations must never be skipped. Any DBMS with its own SQL generator needs at least one integration path exercising that generator.

### 3.2. Publish Support Status Transparently

Each combination should carry a status:

- **Supported:** tested and covered by support commitments.
- **Experimental:** tried, without production commitment.
- **Unsupported:** known unsupported or subject to explicit limitations.
- **Not tested:** no evidence yet; must not be assumed compatible.

Never lump `Not tested` into `Supported` merely because the extension compiles.

## 4. Compatibility Layers to Distinguish

### 4.1. Source Compatibility

Can the extension source code compile against a given Liquibase version's API? Changes to method signatures, constructors, generics, or packages can break compilation.

### 4.2. Binary Compatibility

Can a pre-compiled extension JAR load and link against Liquibase core at runtime? A changed or removed method can trigger `NoSuchMethodError`, `AbstractMethodError`, or linkage failures even when the extension builds cleanly.

### 4.3. Runtime Behavior Compatibility

Is the extension discovered properly and executing with the expected behavior? APIs may still exist while call order, lifecycle, validation, or default behaviors changed.

### 4.4. SQL/Database Compatibility

Does generated SQL match syntax and semantics on the target DBMS/version? SQL valid on PostgreSQL may be invalid on MySQL or behave differently under transactions.

### 4.5. Data/History Compatibility

Does the extension unexpectedly alter checksums, changeset identity, serialization, or deployment history? This layer is critical because deployed databases already contain history rows created by older extension versions.

A compile-only test proves none of the remaining layers.

## 5. Choosing Core Versions for Compiling and Running

An extension should explicitly declare its dependency relationship on `liquibase-core`. Compile/runtime policy depends on distribution:

- If loaded into a Liquibase CLI or app that already supplies core, avoid bundling a second copy of core inside the extension JAR.
- Use a dependency scope matching how the host supplies core, such as `provided` in Maven when the host provides the runtime.
- If the extension ships as a standalone runner, the dependency graph must ensure only one core version resolves.
- Avoid wide version ranges unless every version in the range is tested.

Illustrative Maven declaration with parent/BOM-managed version:

~~~xml
<properties>
    <liquibase.version>4.x.y</liquibase.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
        <version>4.x.y</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

This structure is illustrative; replace `4.x.y` with your selected version and verify scope according to how the host loads extensions. Never copy `liquibase-core` into a shaded extension JAR if the runtime environment already provides core.

### 5.1. Compiling Against the Lowest Supported API

If one artifact must run across multiple core versions, compiling against the lowest committed core API is a common strategy. Then execute that compiled binary against each target core runtime to catch linkage or behavioral regressions.

However, this works only if the needed APIs exist and share compatible semantics. If a newer API is needed, you may have to publish separate artifacts, use versioned adapters, or raise the minimum supported version. Do not mask differences with fragile reflection.

### 5.2. Dependency Resolution Needs Evidence

In CI, archive the dependency tree or resolved runtime classpath list. Verify:

- Are multiple versions of `liquibase-core` present?
- Did the extension pull in an unexpected core version?
- Are there conflicts with logging, Jackson, Guava, or helper libraries?
- Is the DBMS driver at the expected version?
- Did Spring Boot dependency management override a version?
- Which JAR loaded each class?

A failure appearing only in production often stems from a classpath differing from unit tests.

## 6. Testing Discovery and Classloaders

An extension with correct logic still fails operationally if Liquibase cannot discover it.

Verify:

1. The class implements the exact interface/abstract class of the extension point.
2. Required annotations/metadata are present if the extension point expects them.
3. Service descriptors reside in the right path if the mechanism uses Java `ServiceLoader`.
4. Resources are packaged inside the JAR.
5. Package scanning/`ServiceLocator` finds the class under the real classloader.
6. No duplicate class names or conflicting dependencies exist.
7. The extension is discovered exactly once.
8. Discovery does not rely on accidental JAR ordering.

For extensions using Java `ServiceLoader`, inspect `META-INF/services/<fully-qualified-service-interface>` inside the JAR and test discovery with a runtime-like classloader. Do not apply that rule to extension points that do not use `ServiceLoader`; follow the exact discovery mechanism of your target Liquibase version.

### 6.1. Test Classpath and Packaged Artifact Are Two Different Environments

Maven Surefire may place `target/classes` and dependencies directly on the classpath, whereas production loads the extension from a standalone JAR in a `lib` folder or container. Add a post-packaging smoke test:

- Build the extension JAR.
- List archive contents.
- Load the JAR alongside the target core version.
- Execute a real command or test harness.
- Confirm the extension is discovered and functions properly.

Do not rely solely on IDE tests, as IDEs can mask missing resources or dependencies.

## 7. Testing Changelog Parsing and Serialization

If an extension defines custom changes or changelog attributes, verify the full cycle:

1. Parse a changelog using the extension.
2. Parse attributes.
3. Validate required values, types, and bounds.
4. Construct the proper change object.
5. Serialize/deserialize if workflows use serialization.
6. Compute checksums using Liquibase's mechanism.
7. Ensure attribute order/values do not shift unexpectedly.

Illustrative changelog showing a custom change:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 610-create-audit-partition
      author: platform-team
      changes:
        - createAuditPartition:
            tableName: audit_event
            partitionKey: created_at
            retentionDays: 365
~~~

This change type name and attributes are hypothetical examples provided by an extension. Tests should cover:

- Missing `tableName`.
- Invalid `partitionKey`.
- Zero or negative `retentionDays` if disallowed.
- Unrecognized attributes.
- Unicode values and identifiers with special characters.
- YAML/XML/JSON formats if the extension claims multi-format support.
- Proper encoding across included files and root changelogs.

If an extension supports only YAML, document that clearly. Never claim support for all formats merely because Liquibase core supports them.

## 8. Testing Validation and Error Messages

Extensions should fail early with actionable errors. Verify:

- Required values are validated before SQL generation.
- Data types and value ranges are checked.
- Unsupported DBMS engines are reported clearly.
- Missing dependencies or resources are called out.
- Messages never leak secrets or sensitive data.
- Parse errors and execution errors are distinct.
- Preconditions never turn technical errors into false passes.

If implementing a custom precondition, test pass/fail/error outcomes and how Liquibase enforces `onFail`/`onError`. Never swallow exceptions and return pass.

## 9. Testing SQL Generation Per DBMS

If the extension generates SQL, test generated SQL for every supported DBMS/version. The same change object may require different SQL.

Example test expectations table:

| DBMS | Behavior to Verify |
|---|---|
| PostgreSQL | Identifier quoting, type mapping, sequence/identity, transactions, and index options |
| MySQL/MariaDB | Engine, charset/collation, implicit commit, index/constraint syntax |
| SQL Server | Schema qualification, identity, batch separator, and datatypes |
| Oracle | Quoting, sequences, tablespace/quota, PL/SQL delimiter, and DDL commit behavior |

SQL generation tests should verify:

- The right SQL statement is chosen for the `Database` implementation.
- Identifiers are quoted/escaped per DBMS.
- Literals are handled safely to prevent SQL injection.
- Statement ordering and dependencies are valid.
- No SQL is generated for unsupported DBMS engines.
- Delimiters and `splitStatements` are appropriate.
- SQL output is deterministic across runs with identical inputs.
- Rollback SQL is accurate and executable.

### 9.1. Controlled Golden-File SQL Comparison

You can store expected SQL outputs per DBMS/version. When output changes, reviewers inspect the diff and verify whether the change came from the extension or core.

Do not snapshot raw outputs containing timestamps, random identifiers, or local machine paths. Normalize non-deterministic tokens without stripping meaningful SQL differences.

### 9.2. Testing Generator Selection

If multiple SQL generators can handle the same change, test priority/selection per Liquibase rules. An overly broad generator can override a standard generator and emit broken SQL for another DBMS.

Also test unsupported DBMS behavior: the outcome should be a clear unsupported error or proper delegation to another generator, per your design contract.

## 10. Testing Execution on a Real Database

String-valid SQL does not guarantee successful execution. Integration tests must run against real databases or containers matching the target DBMS/version.

Tests should verify:

- The extension loads in a real runtime.
- Liquibase parses and validates the changelog.
- `update` creates the intended objects and data.
- `DATABASECHANGELOG` records the changeset.
- Running `update` a second time does not re-apply completed changesets.
- Rollback executes accurately if the extension supports rollback.
- Preconditions and transaction behavior work properly.
- Permission errors surface clearly.
- `DATABASECHANGELOGLOCK` is released after normal success or failure.

For DBMS engines that cannot run in local containers, use provider-managed or DBA-managed test environments. Document exactly which test environment and server version were used.

## 11. Testing Rollback and Failure Injection

An extension may emit valid SQL on the happy path yet produce broken rollbacks or leave partial objects on failure.

Test scenarios:

1. Execute change cleanly, then roll back.
2. Force the second statement in a multi-step change to fail.
3. Cancel the job while the DBMS is executing a statement.
4. Drop the connection between execution and history recording.
5. Run against a database containing a same-named object with a different definition.
6. Run with insufficient privileges.
7. Run on an unsupported DBMS/version.
8. Re-run after reconciling partial state.

After each scenario, inspect schema/data and `DATABASECHANGELOG`. Especially with implicit-commit DDL or `runInTransaction=false`, never assume Liquibase rollback can undo already-committed SQL.

If an extension cannot roll back a class of changes, state that clearly and provide forward-fix or cleanup guidance.

## 12. Testing Checksums and History Stability

Custom changes can affect checksums via attributes, serialization, or how Liquibase represents the change object. An extension change that inadvertently alters checksums of already-deployed changesets can cause checksum mismatches across environments.

Verify:

- Same changelog and same extension version yield identical checksums under identical conditions.
- Upgrading core within the supported range does not unexpectedly alter checksums.
- Upgrading the extension does not alter how historical properties serialize.
- `runOnChange`/`validCheckSum` are used intentionally.
- Already-deployed changesets do not need edits to remain compatible with the new extension.
- Upgrade tests use `DATABASECHANGELOG` created by the previous version.

Never stabilize checksums by hardcoding values or running `clear-checksums` to turn a pipeline green. If a checksum behavior change is intentional, document migration notes and a reviewed upgrade procedure.

## 13. Testing Snapshots, Diffs, and Metadata

If the extension adds a `Database` or `SnapshotGenerator`, tests must verify catalogs are inspected accurately:

- Objects are classified with the right type.
- Schema/catalog filtering is accurate.
- Owners, constraints, indexes, and dependencies are read completely.
- Mixed-case identifiers are handled properly.
- Unsupported objects are not misclassified.
- Snapshots are stable when the database has not changed.
- Diffs do not report false changes from missing metadata.
- Least-privilege catalog read permissions suffice for expected results.

Test against multi-schema databases containing identically named objects across schemas, quoted identifiers, and dependent objects. A simple single-schema test often misses scoping bugs.

## 14. Testing `ResourceAccessor` and Supporting Files

If the extension provides or customizes a `ResourceAccessor`, verify:

- Master changelogs resolve accurately.
- `include`/`includeAll` resolve consistently.
- SQL files are read from the intended bundle.
- UTF-8 and line endings are handled consistently.
- Path traversal outside permitted roots is blocked.
- Resources do not change between `validate` and `update`.
- Missing resource errors produce clear messages.
- The exact artifact works across IDE, CLI, JAR, and container per support scope.

For filesystems or object storage, use an immutable versioned/digested bundle. Never read from a mutable path that can be overwritten between `validate` and `update`.

## 15. Testing Java Runtimes and Supporting Dependencies

Extensions may depend on Java libraries beyond Liquibase core. A newer dependency release may require a newer JDK or trigger class conflicts.

Verify:

- Target bytecode level and minimum Java runtime.
- Java APIs used actually exist on the target runtime.
- Transitive dependencies do not override versions required by the host.
- No classes duplicate Liquibase core classes.
- Logging bindings do not introduce multiple unexpected providers.
- Reflection/module access is not blocked on the target JDK.
- No internal JDK or Liquibase core APIs are used without strong justification.

If supporting multiple JDKs, run tests on each runtime rather than compiling on one JDK and assuming compatibility.

## 16. Testing Liquibase Core Upgrades on Existing Databases

This is one of the most important tests. Extensions usually run on databases that already carry changeset history, not just fresh databases.

An upgrade scenario:

1. Use the old Liquibase core and old extension version to build a test schema.
2. Run a representative set of changesets.
3. Capture `DATABASECHANGELOG`, checksums, and a schema snapshot.
4. Upgrade Liquibase core to the target version.
5. Use the extension artifact compatible with the new core version.
6. Run `validate` and `status`.
7. Confirm historical changesets neither re-run nor change checksums unexpectedly.
8. Run new changesets.
9. Verify schema/data/history.
10. Run rollback if supported for the release.
11. Compare results against the baseline and document any differences.

Do not test only fresh databases on the new core. An extension can work from scratch yet fail when reading changesets or history created by an earlier version.

### 16.1. Separating Core Upgrades from Extension Upgrades

Where possible, isolate the two variables:

- Upgrade core while keeping the compatible extension version.
- Upgrade the extension while keeping core fixed.
- Then test upgrading both together.

This isolates root causes when checksums, parsers, or SQL behaviors change. If the extension requires a simultaneous core upgrade, state that coupling explicitly in release notes and the compatibility matrix.

## 17. Testing in Spring Boot and the CLI

An extension can behave differently between the Liquibase CLI and Spring Boot due to classloaders, dependency management, and configuration.

### 17.1. CLI

Verify the extension JAR is on the CLI's classpath, the CLI loads the intended core version, and no second core copy exists. Run `validate`/`status`/`update-sql` against a test database before executing a real update.

### 17.2. Spring Boot

Verify:

- The extension is on the application's runtime classpath.
- Spring Boot dependency management resolves the expected Liquibase core.
- No duplicate core versions exist in the executable JAR.
- Auto-configuration creates only the intended Liquibase instance.
- The extension is discovered when running the packaged executable JAR/container, not only in tests.
- Contexts, labels, parameters, and `DataSource` match release configuration.

If an extension supports only the CLI, document and test that boundary so users do not mistakenly assume adding a Spring Boot dependency is enough.

## 18. Security and Untrusted Input Testing

Extensions execute with Liquibase's database privileges. If an extension accepts changelog parameters or reads external files, treat inputs as untrusted.

Verify:

- Never concatenate arbitrary input into identifiers or SQL.
- Validate DBMS, schema, table, and option allowlists.
- Never log passwords, tokens, or sensitive data.
- `ResourceAccessor` prevents path traversal.
- Never dynamically download code/plugins over the network during migrations.
- Never execute scripts outside approved bundles.
- Never request broader database privileges than needed.
- Exceptions do not leak secrets or connection strings.
- Dependencies are vulnerability-scanned and version-pinned.

An extension with DDL privileges can impact the entire schema. Allow only artifacts reviewed and signed/verified per organizational software supply-chain policy.

## 19. Performance and Load Testing

An extension may work on tiny test databases while imposing severe load in production.

Measure:

- Parse time for large changelogs.
- Number of catalog queries issued.
- Memory allocation and resource cleanup.
- SQL generation time.
- Batch sizes and backfilled row counts.
- Lock duration and statement timeouts.
- Replication lag and WAL/binlog volume.
- Connection counts in multi-tenant runs.
- Snapshot/diff performance on large schemas.

Never benchmark against sensitive production data without strict controls. Use representative synthetic datasets and record sizes, DBMS/versions, hardware, and configuration.

## 20. Building a Reproducible Test Harness

A reliable test harness pins:

- Liquibase core version.
- Extension version.
- Java runtime.
- JDBC driver.
- DBMS image/server version.
- Changelog fixtures.
- Contexts/labels/parameters.
- Database users and grants.
- Locale/timezone if affecting output.
- Encoding and line endings.
- Artifact digest.

Each run should provision an isolated database/schema, execute tests, collect logs/history/schema assertions, and tear down cleanly per test lifecycle. Never let tests depend on leftover database state from prior runs.

### 20.1. Changelog Fixture Suite

Maintain targeted fixtures:

- Minimal changelog exercising just the extension point.
- Changelog with includes and SQL files.
- Changelog with boundary values, Unicode, and quoted identifiers.
- Changelogs targeting each supported DBMS.
- Changelog with a failing precondition.
- Changelog with rollbacks.
- Changelog simulating transitions from an older extension version.
- Changelog failing mid-run to verify recovery.

Avoid a single monolithic fixture for every test; small fixtures isolate root causes rapidly.

## 21. Example CI Test Matrix

A simple matrix can look like:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    liquibase-core:
      - "4.x.y"
      - "4.a.b"
    java:
      - "17"
      - "21"
    dbms:
      - "postgresql"
      - "mysql"
~~~

Versions in this example are placeholders; substitute your approved target versions. In a real pipeline, each job must resolve the exact core version, JDK, and corresponding DBMS image/driver. Never just change a display variable in a job while reusing dependencies cached from another version.

A pipeline can be structured into stages:

1. Compile the extension against the baseline API.
2. Unit/contract tests.
3. Discovery/packaging smoke test.
4. Runtime compatibility tests across the core matrix.
5. Integration tests across the DBMS matrix.
6. Upgrade tests from older history.
7. Security/dependency scans.
8. Publish artifacts and compatibility report.

### 21.1. Managing CI Runtime

Not every pull request needs the full matrix. You can tier execution:

- Pull request: compile, unit, contract, and one primary DBMS integration run.
- Main branch: full core matrix and DBMS matrix.
- Release candidate: full matrix, upgrade/rollback, and packaging tests.
- Scheduled job: verify upcoming patch versions within the planned range.
- Before expanding support: run all required combinations.

Document this policy in the repository/CI so every `Supported` status stays backed by fresh evidence.

## 22. Failure Analysis by Layer

| Symptom | Likely Layer | Investigation Approach |
|---|---|---|
| Compile fails after core bump | Source compatibility | Compare API signatures and release changelogs |
| `NoSuchMethodError` | Binary compatibility / classpath | Inspect actual core JAR and dependency tree |
| Extension missing | Discovery / classloader | Inspect service descriptors, annotations, and packaging |
| Custom change fails to parse | Parser / serialization | Check format, attributes, and versions |
| SQL differs between two cores | Runtime behavior / SQL generator | Compare generated SQL and generator selection |
| SQL works on PostgreSQL, fails on MySQL | DBMS semantics | Check generator, driver, and server version |
| Checksum mismatch after upgrade | History / serialization | Compare old artifact, extension/core versions, and changesets |
| Rollback leaves objects behind | Transaction / rollback behavior | Inspect DDL semantics and catalog state |
| Fails only inside Spring Boot JAR | Packaging / classloader | Inspect nested JARs and runtime dependencies |
| Tests pass, production fails | Environment / configuration | Compare Java, DBMS, driver, grants, and artifacts |
| Snapshot/diff reports false drift | Metadata model | Inspect catalog visibility and normalization |
| Resource missing in container | `ResourceAccessor` / packaging | Check paths, case sensitivity, and bundle |

Categorizing failures by layer prevents fixing a classpath error by editing SQL or masking a checksum mismatch with `clear-checksums`.

## 23. Managing API Changes and Extension Releases

When upgrading Liquibase core, read the release notes and API/Javadoc for the target version, focusing on the extension points your project uses. For every change:

- Identify added, deprecated, modified, or removed public APIs.
- Check compiler warnings.
- Identify behavioral shifts even when signatures stayed unchanged.
- Update adapters if necessary.
- Keep compatibility tests active for still-supported versions.
- Decide extension versioning and deprecation dates for older core versions.
- Write migration notes if configs or changelogs must change.

Never depend on internal packages or reflect into private fields/methods when a suitable public API exists. If an internal API is unavoidable, isolate it behind a small adapter, pin versions tightly, and publish explicit support limits.

### 23.1. Extension Versioning

SemVer can be a useful convention:

- Patch: bug fixes preserving published contracts.
- Minor: backward-compatible features.
- Major: contract, configuration, or minimum core requirement changes.

If an extension supports only a narrow Liquibase range, state it clearly in release metadata and documentation. Never infer compatible core versions from extension version numbers without a matrix.

### 23.2. Deprecation and End of Support

When dropping support for a core version:

1. Announce the final version still supported.
2. Provide a transition window.
3. Check how many environments still run the older version if telemetry/inventory exists.
4. Run the remaining matrix and remove unsupported CI jobs.
5. Document the change clearly in release notes.

Never remove a version from CI while leaving it in your support commitment; if you still claim support, keep testing it.

## 24. Pre-Release Checklist for Extensions

- [ ] Minimum and maximum supported Liquibase core versions defined.
- [ ] Target JDKs, DBMS engines, and JDBC drivers specified.
- [ ] Dependency graph contains no duplicate core copies or unexpected versions.
- [ ] Extension is discovered in the actual runtime classpath/package.
- [ ] Parsing, validation, serialization, and checksums tested.
- [ ] SQL generation verified for every supported DBMS.
- [ ] Integration updates and rollbacks run against real/containerized databases.
- [ ] Failure injection and non-transactional DDL states tested.
- [ ] Upgrade tests use `DATABASECHANGELOG` generated by a prior version.
- [ ] CLI and Spring Boot tested within declared support scope.
- [ ] `ResourceAccessor`/includes/SQL files work inside JARs/containers.
- [ ] Security, privilege, and dependency scans pass.
- [ ] Performance tests match expected production scale.
- [ ] CI matrix reports results for all mandatory combinations.
- [ ] Release notes specify version ranges, DBMS support, limitations, and breaking changes.
- [ ] Final artifact has traceable digests and build provenance.

## 25. Conclusion

Testing extensions across target Liquibase versions must cover source/binary compatibility, discovery, runtime behavior, SQL semantics, and database history. The support matrix must explicitly list core, Java, DBMS, and JDBC driver versions, with every `Supported` combination backed by evidence.

A solid test suite combines unit/contract tests, parse/serialize checks, SQL generation, real-DBMS integration, rollback/failure injection, checksum/history upgrades, and packaged-artifact smoke tests. In particular, always test core upgrades on databases already containing `DATABASECHANGELOG` to catch regressions that clean-database tests cannot reveal.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, an extension should be released only when artifacts, dependencies, and support scope are reproducible; migrations preserve changeset/checksum/history integrity; SQL runs reliably on target DBMS engines; and CI archives matrix results. This discipline keeps extensions reliable as Liquibase, Java, drivers, and databases evolve.
