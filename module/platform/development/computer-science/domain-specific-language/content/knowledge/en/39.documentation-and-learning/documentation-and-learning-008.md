# Migration Guide

Over the lifecycle of a DSL (Domain-Specific Language), its grammar, metamodel, semantics, runtime APIs, and supporting tools can evolve. A new version may rename keywords, change data types, add constructs, remove legacy syntax, or alter the meaning of a declaration. When that happens, DSL files, configurations, and applications built on earlier versions may no longer behave as before. A **migration guide** explains those changes and walks users through transitioning their projects to the new version in a controlled manner.

Migration is not merely bumping a dependency version. It can affect DSL source, generated code, stored data, API contracts, running workflows, build pipelines, and deployment procedures. A good guide states prerequisites, breaking changes, step-by-step conversion instructions, automated tools if available, verification steps, and recovery options if migration fails.

## 1. What Is Migration?

Migration is the process of moving a project, data, or system from a current version to a target version. In a DSL ecosystem, migration targets may include:

- Source files written in the DSL.
- Grammar and metamodel.
- Configuration or data schemas.
- API definitions and event contracts.
- Runtime libraries and compilers.
- Generated source, binaries, or deployment artifacts.
- Workflow definitions and in-flight state.
- IDE plugins, language servers, and build tooling.
- Documentation, test fixtures, and release pipelines.

For example, an older DSL version used the syntax:

~~~text
service endpoint = "https://api.example.test"
~~~

The new version switches to a configuration block:

~~~text
service {
    endpoint = "https://api.example.test"
}
~~~

The migration guide must explain the replaced syntax, which versions still support it, how to convert files, how to run the validator, and how to handle repositories containing multiple legacy declaration styles.

### 1.1. Migration vs. Upgrade

An upgrade updates a component or dependency to a newer version. Migration transforms data, source, or configuration to be compatible with the newer version. An upgrade may need no migration if the contract is backward-compatible; a migration may require multiple intermediate upgrade steps.

### 1.2. Migration vs. Refactoring

Refactoring usually alters internal structure while preserving observable behavior. Migration may change syntax or contracts and require updating consumers. A good migration still aims to preserve business semantics when the goal is an equivalent conversion.

### 1.3. Migrations Can Be One-Way

Some changes are reversible, while changes such as dropping fields, altering precision, or writing data into a new format can lose information. Classify migrations as reversible or irreversible before executing them.

## 2. Why Does a DSL Need a Migration Guide?

DSLs often become embedded in operational workflows. Users may store thousands of DSL files in repositories or databases. Even a small grammar change can impact multiple teams.

A migration guide helps:

- Detect breaking changes before upgrading.
- Identify the exact source and target versions.
- Convert DSL source systematically.
- Preserve semantics when changing syntax or metamodels.
- Update generated code and runtime dependencies.
- Minimize service downtime.
- Verify results with parsers, validators, and tests.
- Coordinate phased provider/consumer changes.
- Plan rollbacks or forward fixes.
- Record decisions and evidence of the transition.

### 2.1. Without a Migration Guide

If only brief release notes are published, users may miss semantic changes, partially update source, or deploy a new runtime before data is ready. These bugs often surface only when running workflows or processing real data.

### 2.2. Migration Is Part of the Compatibility Policy

A DSL framework should clearly publish supported versions, deprecation windows, compatibility guarantees, and recommended upgrade paths. A migration guide turns that policy into actionable steps.

## 3. Identifying Source and Target Versions

Before migrating, determine which version the project currently uses and which version it is moving to.

Information to identify:

| Information | Example |
|---|---|
| Source DSL version | 2.3 |
| Target DSL version | 3.0 |
| Compiler version | 3.0.1 |
| Runtime version | 3.0.1 |
| Metamodel/schema version | 5 |
| Generator version | 3.0 |
| IDE/language server | 3.0 |
| Build plugin | Version compatible with compiler |
| Target platform | Java 21, database, or cloud runtime |

### 3.1. Do Not Rely Solely on Declared Versions

A repository may contain modules using different versions, legacy files lacking version markers, or generated artifacts built by another compiler. Inventory dependency lockfiles, build configurations, manifests, and artifact metadata.

### 3.2. Check Supported Upgrade Paths

A framework may require upgrading through an intermediate version. For example, moving from 1.x to 3.x may require going through 2.x to migrate metamodels or data. Never assume direct migration is supported unless the release policy states so.

### 3.3. Inventory Source Files

Count files, modules, version markers, generated files, custom extensions, and dependencies. An inventory helps estimate effort, plan batches, and spot areas that cannot be converted automatically.

### 3.4. Identify Environments

Distinguish local, CI, staging, and production. Migrations should be tested on a representative copy before running against real data or systems.

## 4. Classifying Changes

A migration guide should group changes by severity and handling approach.

| Change Type | Example | Impact |
|---|---|---|
| Additive | Adding keyword or optional field | May not require updating old source |
| Deprecation | Marking legacy syntax for removal | Needs migration planning |
| Rename | Renaming type, field, or operation | Needs reference updates |
| Type change | Integer to Decimal | Needs data conversion and precision checks |
| Structural | Changing block syntax or metamodel | Needs AST transformation |
| Semantic | Changing default or evaluation order | Can alter runtime behavior |
| Removal | Removing function or keyword | Needs replacement |
| Runtime change | Changing API or lifecycle | Needs implementation updates |
| Serialization change | Changing storage schema | Needs data migration |
| Tooling change | Changing compiler/IDE protocol | Needs build and editor updates |

### 4.1. Syntax-Breaking Changes

Syntax-breaking changes prevent old source from parsing or cause it to parse differently. Provide before/after examples and automated conversion tools when many files are affected.

### 4.2. Semantic-Breaking Changes

Source may parse cleanly yet behave differently. For example, default timeout changes from 30 seconds to 5 seconds, or a new enum state alters transitions. These changes are easily missed if you only run the parser.

### 4.3. Data-Breaking Changes

A new schema may fail to read old data or change how nulls, timestamps, decimals, and identifiers are serialized. Dedicated data migration is required.

### 4.4. Tooling-Breaking Changes

The compiler, plugins, generators, or language server may change APIs. Projects must update build scripts, extensions, and integration tests.

## 5. Deprecation Before Removal

A safe change typically includes a deprecation period before removing legacy syntax or APIs.

A typical lifecycle:

~~~text
Supported
    |
    v
Deprecated with warning
    |
    v
Migration tooling available
    |
    v
Legacy mode optional
    |
    v
Removed in major release
~~~

### 5.1. Deprecation Warnings

The compiler should warn where legacy syntax is used, stating the replacement and planned removal version. Warnings need stable diagnostic codes so CI can track them.

### 5.2. Sunset Date/Version

Announce the planned end-of-support version or date. Avoid vague notices such as "will be removed soon".

### 5.3. Legacy Compatibility Mode

A parser mode for old syntax may be maintained temporarily. Clarify whether that mode covers only parsing or also generators, runtime, and tooling.

### 5.4. Deprecation Is Not an Indefinite Compatibility Guarantee

Users need to know deadlines and support conditions. Continuing to use a legacy mode past expiration may forfeit bug fixes or security updates.

## 6. Planning a Migration

Before making changes, plan according to scope and risk.

Preparation steps:

1. Identify source and target versions.
2. Read relevant release notes, breaking changes, and migration guides.
3. Inventory DSL files, modules, dependencies, and generated artifacts.
4. Run baseline tests on the current version.
5. Back up source, data, and configuration.
6. Select migration tools or write transformations.
7. Test on a branch or staging replica.
8. Measure how many files convert automatically versus manually.
9. Run validation, integration tests, and target compilation.
10. Prepare rollback or forward-fix plans.
11. Schedule rollout and notify consumers.
12. Record outcomes, versions, and responsible owners.

### 6.1. Migration Scope

Clearly define what is in scope: DSL source, generated code, databases, APIs, workflow state, or all of them. Avoid bundling unrelated changes in the same rollout, which makes root-cause analysis harder on failure.

### 6.2. Risk Assessment

Assess file counts, breaking severity, potential data loss, downtime, external dependencies, and rollback feasibility. Changes risking data loss must be tested on replicas with verified backups.

### 6.3. Migration Windows

If write freezes or data synchronization are needed, pick a maintenance window. For systems supporting rolling migrations, convert groups incrementally without full downtime.

### 6.4. Ownership

Each domain or module should have an owner reviewing changes. Migration tools can fix syntax automatically, while owners confirm business semantics.

## 7. Automating Migration with AST Transformation

For DSLs with a parser and AST, migration tools can transform structure rather than replacing raw text strings.

Example old syntax:

~~~text
service endpoint = "https://api.example.test"
~~~

Old AST:

~~~text
ServiceDeclaration
└── endpoint: StringLiteral
~~~

Desired new AST:

~~~text
ServiceDeclaration
└── properties
    └── EndpointProperty
        └── value: StringLiteral
~~~

The migration tool parses old source, constructs the new node model, and serializes it into the new syntax.

### 7.1. Why AST Transformation Is Safer Than Text Replacement

Text replacement can mistakenly modify names inside comments, strings, or unrelated identifiers. AST transformation knows each token's role and edits only the intended nodes.

### 7.2. Parse with the Source Version

The tool must parse using the old grammar or a compatible parser. Using the new parser directly may fail to parse legacy source or misinterpret it under new semantics.

### 7.3. Typed Transformations

Transformations should verify node types and preconditions. When encountering unrecognized structures, emit a diagnostic or leave them untouched for manual handling rather than guessing.

### 7.4. Preserve Source Mapping

New nodes should retain source origins so diffs, diagnostics, and reviews point back to old locations. If comments/trivia are preserved, the serializer should keep them per policy.

### 7.5. Multi-Step Transformations

For large changes, split migration into small, clearly versioned passes—for example pass A renames fields, pass B converts types, pass C updates block structure. This makes it easy to identify which pass caused an error.

## 8. Migration with Codemods and Text Transformations

Not every DSL has a full parser or AST tooling. A codemod may operate on token streams, syntax-aware editors, or bounded pattern matching.

### 8.1. When Is Text Replacement Appropriate?

Text replacement fits simple, unambiguous edits controlled by clear boundaries—for example renaming a file or updating header metadata in a fixed format.

### 8.2. When Should Regex Be Avoided?

Avoid simple regex for nested structures, escaped strings, comments, or colliding names. Regex can accidentally alter non-target sections of source.

### 8.3. Dry Run

Codemods should support a dry-run mode showing diffs without writing files. Users review changes before applying them.

### 8.4. Idempotence

Running the migration tool a second time on already migrated output should produce no further changes once migration is complete. Idempotence supports retrying after failures and prevents repeated mutations.

### 8.5. Backups and Patch Output

Tools can generate patches or write files to a separate branch. Never overwrite files in bulk before creating backups and generating reports.

## 9. Metamodel and Schema Migration

If a DSL relies on a metamodel such as Ecore or JSON Schema, structural changes require migrating models and data.

Example old schema:

~~~json
{
  "customerName": "An",
  "postalCode": "700000"
}
~~~

New schema grouping address fields:

~~~json
{
  "customerName": "An",
  "address": {
    "postalCode": "700000"
  }
}
~~~

Migration must move customerName and postalCode to their proper places while setting defaults for any new fields.

### 9.1. Renaming Fields

Renaming a field requires updating source references, serialized data, API consumers, and query expressions. Legacy read aliases may be retained during a transition period.

### 9.2. Splitting and Merging Fields

Splitting one field into several requires rules to derive values. Merging fields requires precedence rules and conflict resolution when data disagrees.

### 9.3. Type Conversions

Converting Integer to Decimal is safe in many cases; converting Decimal to Integer can truncate fractional digits. Migration must specify rounding, overflow, and validation rules.

### 9.4. Cardinality Changes

Changing a field from scalar to list or vice versa requires mapping rules. A scalar might become a single-element list, while null/empty cases must be defined explicitly.

### 9.5. Defaults and Null Semantics

Adding defaults can alter behavior. Distinguish missing fields, null, empty values, and default values. Do not collapse all cases into the same value if the domain forbids it.

### 9.6. Schema Version Markers

Data can store schemaVersion so loaders know which migration to run. Update the version marker alongside data once migration succeeds.

## 10. Runtime and Generated Code Migration

A DSL compiler or generator may alter APIs that generated code depends on.

### 10.1. Runtime API Changes

If runtime methods are renamed or change signatures, generated code must be regenerated or updated. Migration guides should state which runtime versions match each compiler release.

### 10.2. Regenerate vs. Edit Generated Source

If generated source is reproducible, prefer running the new generator. Never hand-edit generated output if subsequent builds will overwrite it while the source of truth remains outdated.

### 10.3. Custom Code Extensions

Users may extend generated classes or hooks. Separate generated regions from handwritten regions; migration tools must not overwrite custom code.

### 10.4. Binary Compatibility

A new runtime library may preserve source compatibility while breaking binary compatibility. Check public signatures, package names, and dependency graphs.

### 10.5. Target Platform Changes

If a generator upgrades its target language or version, such as Java 17 to Java 21, projects must update toolchains and test generated artifacts on the new target.

## 11. Migrating API Contracts and Consumers

If a DSL describes APIs, contract changes can affect independently deployed consumers.

### 11.1. Additive API Changes

Adding endpoints or optional response fields is generally lower risk, though strict consumers may reject unknown enums or fields. Check compatibility against consumer models.

### 11.2. Breaking API Changes

Removing fields, changing types, altering error codes, or changing semantics requires a migration plan. Publish a new API version and maintain the old version during transition.

### 11.3. Expand-Contract

A common strategy:

1. Expand: provider supports both old and new contracts.
2. Migrate consumers: update each consumer.
3. Observe: confirm legacy traffic has dropped or stopped.
4. Contract: remove the old contract after the support window ends.

### 11.4. Event Schema Migration

Published events may sit in brokers or long-term archives. Consumers must read legacy events during retention or use upcasters to translate old schemas into the new internal model.

### 11.5. Webhook Consumers

If webhook payloads change, providers should version events, maintain backward compatibility, or offer test endpoints so consumers verify before cutover.

## 12. Migrating Workflows and Running State

A workflow DSL may persist long-lived instance state. Changing workflow definitions does not automatically transform instances already running under older definitions.

### 12.1. Definition Versions

Each workflow instance should record which definition version started it. When a new definition is published, older instances can either continue on the old version or migrate according to policy.

### 12.2. State Mapping

If an old state is renamed or split into multiple new states, define explicit mappings. An old state may lack enough context to pick a new state, requiring manual intervention.

### 12.3. In-Flight Instances

Choose among these strategies:

- Let old instances finish: running instances complete on the old version.
- Freeze and restart: halt instances and recreate them on the new definition.
- Migrate in place: transform state and context using a mapping.
- Drain gradually: stop creating new instances on the old version and wait for old ones to finish.

### 12.4. Event Compatibility

Pending or emitted events using old schemas must still be handled. Migration must preserve correlation and event identity so workflows do not process events twice.

### 12.5. Timers and Retries

Timers, retry schedules, and compensation states may require migration. Do not merely swap definitions and assume the scheduler understands old states automatically.

## 13. Migrating Environment Configurations

Profiles and configuration DSLs often vary across development, staging, and production.

### 13.1. Separate Source from Secrets

Migration must not write real secrets into new files or commit credentials. If the new schema moves from inline values to secret references, move credentials into a secret manager first.

### 13.2. Preserve Effective Values

After migration, effective configuration should retain equivalent values unless the release intentionally alters defaults or policies. Compare effective configs before and after while redacting secrets.

### 13.3. Profile Inheritance

If the new version changes merging or precedence rules, check every profile and profile combination. Overriding a value in a different order can alter production behavior.

### 13.4. Pre-Deployment Validation

Do not deploy new profiles before parsing, resolving parameters, and validating cross-field constraints. Generate per-environment validation reports.

### 13.5. Configuration Rollback

Keep previous revisions and know how to revert. If the old runtime cannot read the new schema, prepare compatible artifact/config versions before cutover.

## 14. Data Migration and Database Changes

A DSL may describe entities, schemas, or queries. Metamodel changes can require migrating stored database data.

### 14.1. Backups and Restore Tests

Create backups before migrating and verify they can be restored. Having backup files without testing restoration does not prove recoverability.

### 14.2. Online Migration

For systems needing continuous uptime, add new structures, dual-write or backfill in batches, and then switch read paths.

### 14.3. Backfills

Backfills transform legacy data into new fields/schemas. Support checkpoints, retries, and progress tracking so jobs can resume after errors.

### 14.4. Data Validation

After migration, compare row counts, null counts, aggregates, checksums, or business invariants. For lossy conversions, report exact counts of records that could not be migrated automatically.

### 14.5. Dual-Write Risks

Writing simultaneously to old and new schemas can cause divergence if one write fails. Use transactions, outboxes, or reconciliation jobs, and keep dual-write windows bounded.

### 14.6. Large Datasets

Batch sizes, lock durations, index builds, and replication lag can impact production. Migration guides should explain how to measure and bound resource usage.

## 15. Migration Execution Workflow

A practical workflow can include the following stages:

~~~text
Inventory and backup
        |
        v
Preflight validation
        |
        v
Dry-run / preview diff
        |
        v
Apply source/model migration
        |
        v
Regenerate and rebuild
        |
        v
Run tests and semantic checks
        |
        v
Deploy to staging
        |
        v
Verify behavior and data
        |
        v
Approval and production rollout
        |
        v
Monitor / rollback or forward-fix
~~~

### 15.1. Preflight

Verify source versions, dependencies, disk space, tool versions, permissions, schema markers, and preconditions. Halt before modifying files if checks fail.

### 15.2. Dry Run

Dry runs report which files will change, which nodes will transform, and which cases cannot be automated. Export diffs and summaries for review.

### 15.3. Apply

Run migrations in batches. Each batch needs logs, checkpoints, and retryability without introducing unintended extra changes.

### 15.4. Validate

Parse migrated source, resolve references, run semantic validation, regenerate artifacts, compile targets, and test behavior. For data migrations, run integrity checks.

### 15.5. Deploy

Roll out using the chosen deployment strategy. For APIs or workflows, manage compatibility between old and new versions during coexistence.

### 15.6. Observe

Monitor error rates, parse failures, runtime diagnostics, queue lag, workflow failures, and unmigrated data. Maintain the ability to halt rollout if thresholds are breached.

## 16. Migration Tool Design

A good migration tool is predictable, previewable, retryable, and produces clear reports.

### 16.1. Tool Interface

A CLI may expose commands such as:

~~~text
dsl-migrate inspect --from 2.3 --to 3.0
dsl-migrate plan --workspace ./project
dsl-migrate apply --workspace ./project --dry-run
dsl-migrate apply --workspace ./project
dsl-migrate verify --workspace ./project
~~~

Command names are illustrative; actual tools must define flags, exit codes, and configuration explicitly.

### 16.2. Migration Registry

Register migrations by source and target version. Each migration has an ID, preconditions, transform, postconditions, and metadata.

### 16.3. Chaining Migrations

If only 2.3→2.4 and 2.4→3.0 migrations exist, the tool can run them sequentially. State whether a direct 2.3→3.0 shortcut is supported.

### 16.4. Idempotent Execution

Record completed migrations or design idempotent transformations. If a process stops midway, re-running must not corrupt already-migrated parts.

### 16.5. Atomic File Updates

For each file, write to a temporary file, validate, and atomically rename. Across many files, keep manifests/checkpoints tracking migrated files if batches are interrupted.

### 16.6. Exit Codes

Exit codes should distinguish migration completed, partial/manual action required, invalid source, unsupported version, and infrastructure failure. CI can rely on codes to halt appropriately.

### 16.7. Reports

Reports should record files scanned, migrated, unchanged, needing review, failed, and skipped. Diagnostics may be listed by file/line, but never put secrets into reports.

## 17. Verifying Pre- and Post-Migration Equivalence

Migration typically aims to preserve business behavior while changing representation or platform.

### 17.1. Golden Behavior Tests

Run the same inputs through old and new versions and compare outputs where semantics must remain unchanged.

### 17.2. Differential Tests

Run old and new compilers/runtimes against identical fixtures. Compare generated output, diagnostics, or observable behavior.

### 17.3. Tolerated Differences

Not every output must match byte-for-byte. Formatting or generated identifiers may change. Clearly define what is contractual versus what is an implementation detail.

### 17.4. Business Invariants

Verify invariants such as monetary totals, record counts, workflow states, access permissions, and computed results. This is a critical verification layer when semantics evolve.

### 17.5. Performance Regressions

Migrations can slow queries, lengthen builds, or raise memory usage. Benchmark baseline and target on representative workloads.

## 18. Rollback and Forward Recovery

Rollback returns to the previous version; forward recovery fixes forward on the new version when going back is unsafe or infeasible.

### 18.1. When Is Rollback Appropriate?

Rollback works when old artifacts remain compatible with current data and state. If migration deleted or irreversibly transformed data, rolling back code may prevent the old runtime from reading new data.

### 18.2. Backup Restore

Restoring a backup recovers pre-migration state, yet may lose changes created afterward. Evaluate write freezes, log replay, and business impact.

### 18.3. Forward Fix

If schemas were expanded or data was partially migrated, fixing forward may be safer. Migrations need checkpoints to complete remaining work.

### 18.4. Rollback Plans Must Be Tested

Never merely write "rollback is possible". Test deploying the old version against a copy of post-migration data or prove compatibility.

### 18.5. Stop Conditions

Define clear halt triggers: parse failures exceeding threshold, data validation mismatches, rising error rates, workflows failing to resume, or excessive migration lag.

## 19. Per-Change Migration Documentation

Every breaking change should have its own structured entry:

- Change name and applicable version.
- Rationale for the change.
- Deprecation start version.
- Legacy source or data pattern.
- New structure.
- Before/after example.
- Whether the migration tool supports it.
- Cases requiring manual edits.
- Semantic/runtime impacts.
- Post-migration verification steps.
- Rollback or exception handling.

### 19.1. Before/After Examples

Examples should be small enough to read easily while accurately demonstrating the change.

~~~text
Before:
field userName: String

After:
field username: String
~~~

If it is only a rename, the migration tool can update identifier references. If semantics or casing policy also changed, explain further.

### 19.2. Manual Migration Cases

Some changes cannot be automated due to missing context. Guides must give decision rules and examples for users to resolve them.

### 19.3. FAQ and Troubleshooting

Cover common errors such as version mismatch, unresolved references, duplicate symbols, missing required fields, invalid enums, or unexpected generated output.

## 20. Migration in CI/CD

Migrations should be integrated into pipelines for continuous testing rather than discovered only at deployment.

### 20.1. Compatibility Checks

CI can parse old fixtures with the new compiler, compare contracts, and inspect generated outputs. If old source is no longer supported, the pipeline should fail clearly.

### 20.2. Automated Codemod Stage

Run migration tools on a separate branch or produce a patch artifact. Avoid auto-merging sweeping source changes without review.

### 20.3. Data Migration Stage

For production data, pipelines can generate migration plans and require approval before execution. Run dry runs and estimates beforehand.

### 20.4. Environment Promotion

Test migrations across test, staging, and production with matching artifact/tool versions. If data volumes differ, supply representative staging data or supplemental benchmarks.

### 20.5. Audit Trails

Record migration ID, tool version, source revision, target version, operator, start/end times, record/file counts, and outcomes. Migrations modify critical data and require auditing.

## 21. Security in Migration

Migration tools typically have broad permissions to read and write files or data. Control permissions and input sources.

Safeguards:

- Run with least privilege.
- Validate workspace roots and prevent path traversal.
- Do not execute untrusted DSL code or plugins during migration.
- Mask secrets in diffs and reports.
- Fetch dependencies from trusted registries.
- Sign or verify migration packages if distributed separately.
- Enforce resource limits on large files or deep nesting.
- Protect backups and temporary data.
- Audit who ran migrations and in which environments.
- Restrict approval permissions for production migrations.

### 21.1. Untrusted Source Files

DSL source may include macros or plugins. Migration parsers should treat syntax as data and avoid executing side effects merely to analyze it.

### 21.2. Secret Handling

If legacy config contains inline secrets, migration should switch to secret references without writing secrets into patches, console logs, or audit reports.

### 21.3. Temporary Files

Temporary files may hold copies of sensitive data. Enforce proper filesystem permissions, cleanup, and encryption where needed.

## 22. Common Migration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Upgrading runtime before migrating source | Old source fails to parse or misbehaves | Follow proper upgrade/migration order |
| Running only the new parser | Syntax passes while semantics changed | Run semantic and behavior tests |
| Using regex on nested structures | Corrupts comments, strings, or identifiers | Use syntax-aware AST/codemods |
| No backups or untested restores | Cannot recover on migration failure | Perform backups and restore rehearsals |
| Uncontrolled repeated migrations | Data gets transformed multiple times | Ensure idempotence and migration ledger |
| Ignoring generated code | Output still calls legacy runtime APIs | Regenerate with the new toolchain |
| Ignoring in-flight workflows | Running instances lose state | Version-aware state migration |
| Ignoring legacy events/schemas | Consumers fail on existing messages | Use upcasting and compatibility windows |
| Losing source mappings | Hard to trace diagnostics back to source | Preserve origin metadata |
| Not benchmarking real data | Migration runs too slowly or locks too long | Use dry runs and batch sizing |
| Rollback swaps only binaries | Incompatible schemas/data | Prepare rollback/forward-recovery plans |
| No migration audit trail | Cannot tell who changed what or the outcome | Record migration audit logs |

## 23. Comprehensive Example: Migrating a DSL from v2 to v3

Suppose DSL v2 has the structure:

~~~text
workflow orderFlow {
    timeout = 30
    onSuccess = "ship"
}
~~~

DSL v3 requires explicit block declarations and unit-qualified durations:

~~~text
workflow orderFlow {
    timeout 30s
    transitions {
        success -> ship
    }
}
~~~

A migration plan may include:

1. Inventory all workflow files using v2.
2. Run the v2 parser and record baseline diagnostics.
3. Locate timeout and onSuccess assignments in the AST.
4. Convert integer timeouts into DurationLiterals in seconds.
5. Convert onSuccess into a transition declaration.
6. Preserve source origins and comments if supported by the serializer.
7. Write updated files to a branch or patch for review.
8. Parse with the v3 compiler.
9. Run semantic validation and verify target states exist.
10. Compare workflow behavior with the old version.
11. Deploy to staging and test new instances.
12. Handle in-flight instances according to policy.
13. Promote v3 compiler/runtime and migrated source.
14. Monitor diagnostics and workflow failures after cutover.

### 23.1. Automatically Migratable Cases

If timeout is always an integer in seconds and onSuccess is always a valid state name, the tool can migrate automatically.

### 23.2. Cases Requiring Review

If timeout could be minutes or computed from a variable, the tool must understand expressions. If onSuccess has multiple branches or conditional logic, designers may need to define the new transitions.

### 23.3. Verifying Semantics

Confirm whether the old timeout 30 genuinely meant 30 seconds, and whether the new success transition fires at the same moment. Equivalent syntax does not automatically prove equivalent behavior.

## 24. Checklist for Migration Executors

Before running:

- Identified source/target versions and supported upgrade paths.
- Read breaking changes and deprecation policies.
- Inventoried source, data, dependencies, and generated artifacts.
- Created backups and tested restores.
- Executed baseline tests.
- Defined migration scope, owners, and maintenance windows.
- Selected stable tool versions and configurations.

During execution:

- Ran preflight checks and dry runs.
- Reviewed diffs or migration plans.
- Saved checkpoints and migration IDs.
- Controlled batch sizes and resource usage.
- Redacted secrets in outputs.
- Logged failed files/records and manual action items.

After execution:

- New source parses and validates.
- References and type checks succeed.
- Generated code is regenerated and compiles.
- Data counts and business invariants match.
- Workflow/API consumers are compatible.
- Integration and end-to-end tests pass.
- Staging behavior is verified.
- Rollback/forward recovery is ready.
- Migration reports and audit trails are saved.

## 25. Design Principles for Migration Guides

A useful migration guide should:

1. **State scope and versions clearly.** Readers know where they are moving from and to.
2. **List breaking changes.** Distinguish syntax, semantics, data, and tooling.
3. **Provide before/after examples.** Show exact transformations.
4. **Give an execution order.** Prevent upgrading runtimes or data out of sequence.
5. **Describe automation.** Specify tools, preconditions, dry runs, outputs, and limits.
6. **Call out manual steps.** Never mask ambiguity behind unsafe auto-fixes.
7. **Preserve semantics.** Test behavior, not just parsing.
8. **Protect data.** Backups, redaction, permissions, and auditing.
9. **Address in-flight state.** Running workflows, events, and jobs need explicit policies.
10. **Include validation steps.** Parser, semantic, integration, and target tests.
11. **Include a recovery plan.** Separate code, data, and configuration rollbacks.
12. **Version migration tools.** Ensure reproducible outcomes.
13. **Record results.** Migration reports and audit trails aid investigation.
14. **Keep docs synchronized.** Update guides with releases and deprecation timelines.

## 26. Conclusion

A migration guide helps users move DSL source, metamodels, data, runtimes, and tooling from old versions to new versions in a controlled way. A migration must do more than make source parse—it must preserve or intentionally update semantics per contract, protect data, and sustain operability.

A reliable process starts with inventory, backups, and baseline tests; proceeds through dry runs, AST-aware transformations, data migrations, and regeneration; and verifies parsers, semantic rules, generated outputs, workflow state, and behavior before rollout. Migration tools must be idempotent, checkpointed, clearly reported, and never guess on ambiguous cases.

When breaking changes, deprecations, migration tooling, validation, and recovery are published alongside releases, users can plan upgrades, review changes, and address exceptions before they affect production.
