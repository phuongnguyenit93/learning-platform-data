# Automated Upgrades in DSLs

## Learning Objectives

After completing this lesson, learners can:

- Explain automated upgrades in the context of DSL versioning and migration.
- Distinguish compiler/runtime version upgrades from source, schema, configuration, and data migrations.
- Identify current versions, target versions, and required conversion steps.
- Interpret compatibility policies and classify breaking, non-breaking, or deprecated changes.
- Design conditional, versioned, idempotent, and verifiable migration rules.
- Apply AST transformations, codemods, and schema migrations to update DSL source.
- Construct dependency graphs and sequence upgrade steps properly.
- Execute dry runs, backups, checkpoints, transactions, staged rollouts, and recovery.
- Handle conflicts, mid-flight migration failures, and non-rollbackable scenarios.
- Produce reports, audit trails, and tests proving upgrade correctness.

## 1. What Is an Automated Upgrade?

An automated upgrade uses tooling to move a project, configuration, schema, dataset, or runtime from an older version to a newer version according to a defined set of rules.

In a DSL ecosystem, a project may depend on:
- Language and grammar versions.
- Compiler or interpreter.
- Runtime engine.
- Libraries and plugins.
- Data schemas.
- API contracts.
- Workflow definitions.
- Environment configurations.
- Generated code and compiled artifacts.

When any component changes, projects may need conversion to keep working properly. For instance, a new DSL version might rename keywords, change default types, remove legacy operators, or restructure workflow declarations. An upgrade tool detects legacy patterns and translates them into the new syntax.

Illustrative example:

Old version:

~~~text
service "billing" {
    timeout = 5000
}
~~~

New version requiring explicit time units:

~~~text
service "billing" {
    timeout = 5 seconds
}
~~~

A migration rule can recognize numeric `timeout` values and rewrite them into unit-qualified durations. However, the tool should only auto-convert when the legacy unit is guaranteed to be milliseconds. If the old unit is unknown, it must warn or prompt the user to select the intended interpretation.

Automated upgrading is more than string search-and-replace. A reliable workflow understands DSL structure and semantics, knows both source and target versions, enforces preconditions, and verifies post-conversion results.

## 2. Types of Upgrades in a DSL Ecosystem

A single upgrade may impact several layers simultaneously.

### 2.1. Language Version Upgrades

A new compiler or parser supports new syntax and retires legacy syntax. DSL source must be converted or explicitly pinned to an appropriate version.

### 2.2. Compiler and Runtime Upgrades

Projects may adopt a new compiler for updated language features, IR, or code generation. Runtimes may revise APIs, scheduling, serialization, or execution behavior.

### 2.3. Library and Plugin Upgrades

Dependencies may rename packages, signatures, configs, or behaviors. Migrations update declarations and call sites.

### 2.4. Schema Migrations

Data schemas may rename fields, alter types, add constraints, or split fields. Both schemas and persisted records must transition if ongoing compatibility is required.

### 2.5. API Contract Migrations

Endpoints, request/response schemas, error codes, or authentication policies may change. DSL clients and server contracts upgrade under compatibility rules.

### 2.6. Workflow and Rule Migrations

Workflows may revise steps, transitions, retry policies, or state models. Rules may adjust operators, priorities, or actions.

### 2.7. Environment Configuration Upgrades

Config keys, default values, secret references, connection settings, and resource limits can change across releases.

### 2.8. Regenerating Generated Artifacts

Once source or compiler versions change, generated code, query plans, binary artifacts, or caches may need regeneration.

Tooling must distinguish these upgrade types because each carries distinct risks and recovery procedures.

## 3. Why Automate Upgrades?

When systems span numerous projects or DSL files, manual edits across every location are error-prone and time-consuming.

Automated upgrades:
- Eliminate repetitive work.
- Apply rules consistently.
- Reduce missed edit sites.
- Generate reports of affected files and declarations.
- Produce repeatable migrations.
- Standardize projects ahead of compiler/runtime adoption.
- Lower the cost of maintaining multiple versions.
- Help organizations migrate cohorts incrementally.

Automation does not mean tools should decide everything autonomously. Whenever migration requires inferring business intent or lacks sufficient data, tools must pause in a review-required state.

## 4. Source Version and Target Version

Every upgrade needs a clearly defined origin and destination.

- **Source version:** current version of the project or artifact.
- **Target version:** desired destination version.
- **Migration path:** sequence of steps bridging source to target.
- **Compatibility range:** set of supported versions.
- **Migration metadata:** record of previously applied steps.

Example:

~~~text
project {
    languageVersion = "2.1"
    runtimeVersion = "5.4"
}
~~~

A project might upgrade `languageVersion` to `3.0` and `runtimeVersion` to `6.0`. Each component may follow independent compatibility rules.

### 4.1. Prefer Metadata Over Syntax Guessing

Identical syntax can appear across multiple versions. When manifests or version declarations exist, treat metadata as the primary source of truth.

### 4.2. Missing or Unknown Versions

If a project lacks a version declaration, tooling can inspect used features to estimate a candidate version range. Inferred results must be flagged as `inferred` and confirmed when risky.

### 4.3. Unsupported Versions

If the source version is too old or too new for the migration tool, do not execute a partial conversion chain. Report supported versions and recommend an appropriate upgrade path.

### 4.4. Per-Component Versions

Projects may contain modules on differing language versions or dependencies with independent versions. Never assume all components upgrade in lockstep.

## 5. Compatibility and Breaking Changes

Compatibility policies define which changes can apply without breaking consumers.

### 5.1. Backward-Compatible Changes

A change is generally backward-compatible when legacy consumers continue working under the promised contract. Examples:
- Adding a new operation.
- Adding an optional response field.
- Adding a safe default value.
- Adding a capability without altering legacy behavior.

Compatibility still depends on how clients handle unknown fields and enums.

### 5.2. Breaking Changes

Changes capable of breaking consumers:
- Removing or renaming a required field.
- Changing data types.
- Altering `null` semantics.
- Changing rule ordering or semantics.
- Removing keywords in active use.
- Changing default behavior.
- Altering error handling or transaction boundaries.
- Changing side-effect ordering.

### 5.3. Deprecated Features

A deprecated feature remains operational across several versions while flagged for eventual removal. Tooling should warn ahead of deletion so users have migration runway.

### 5.4. Compatibility Matrix

Compatibility can be summarized in a table:

| Source | Target | Supported | Handling |
|---|---|---|---|
| 1.x | 2.0 | Yes | Direct migration |
| 2.0 | 3.0 | Yes | Apply 2-to-3 migration |
| 1.x | 3.0 | Conditional | Via intermediate version |
| 0.x | 3.0 | No | Upgrade per manual guide |

### 5.5. Semantic Compatibility

Source may parse cleanly in the new version yet behave differently. Syntax checks alone are insufficient; evaluate semantics and behavioral contracts as well.

## 6. Migration Paths and Dependency Graphs

A migration path is the ordered sequence of migrations bridging source to target version.

Example:

~~~text
DSL 1.0
   |
   v
DSL 1.5
   |
   v
DSL 2.0
   |
   v
DSL 3.0
~~~

Each step may depend on prior migrations.

### 6.1. Direct Migration

If a direct 1.0-to-3.0 migration exists, tooling may select it once rules are thoroughly defined and tested.

### 6.2. Sequential Migration

If only 1-to-2 and 2-to-3 migrations exist, run them in order. Never skip intermediate steps that normalize structures or data expected by subsequent migrations.

### 6.3. Dependency Graphs

Migrations can depend on one another. For example, renaming schema fields must precede updating expressions referencing those fields.

~~~text
Update Type Definitions
        |
        v
Rename Field References
        |
        v
Update API Mapping
        |
        v
Regenerate Artifacts
        |
        v
Verify Project
~~~

### 6.4. Topological Ordering

When the dependency graph is acyclic, topological sorting produces a valid execution order.

### 6.5. Dependency Cycles

If two migrations depend mutually on each other, revisit the design or merge them into one unified migration with clear semantics. Never break cycles with arbitrary ordering.

### 6.6. Migration Bundles

A release can bundle:
- Migration ID.
- Source and target versions.
- Dependencies.
- Transformation rules.
- Preconditions.
- Postconditions.
- Rollback or recovery guidance.
- Documentation links or release notes.

## 7. Architecture of an Automated Upgrade Tool

A migration tool typically comprises these components:

~~~text
Project Scanner
      |
      v
Version Detector
      |
      v
Compatibility Analyzer
      |
      v
Migration Planner
      |
      v
Dry-run / Preview
      |
      v
Migration Executor
      |
      v
Validator / Verifier
      |
      v
Upgrade Report
~~~

### 7.1. Project Scanner

Scans the project for manifests, DSL source, schemas, configs, and related artifacts. Scanners obey include/exclude rules and never modify files.

### 7.2. Version Detector

Reads versions from manifests or metadata. When absent, inspects features and reports a confidence level.

### 7.3. Compatibility Analyzer

Compares source and target versions, identifies deprecated or removed features, and lists required migrations.

### 7.4. Migration Planner

Builds an ordered plan detailing affected files, planned transformations, conflicts, and user decisions needed.

### 7.5. Dry-Run Engine

Runs analysis and transformations against an in-memory copy or temporary workspace without committing changes to the main project.

### 7.6. Executor

Applies approved migrations according to plan. Manages transactions, checkpoints, file permissions, and step-level status.

### 7.7. Verifier

Validates new source, schemas, dependencies, generated artifacts, and postconditions after migration.

### 7.8. Report Generator

Produces reports summarizing outcomes, warnings, modified files, items needing review, and recovery data.

## 8. Analyzing Source Before Upgrading

Reliable migrations understand DSL structure rather than performing blind text substitution.

### 8.1. Text-Based Replacement

Plain string search-and-replace suits trivial textual edits but risks misfiring on:
- Keywords inside comments.
- Field names inside string literals.
- Identifiers forming substrings of other names.
- Syntax inside embedded code.
- Formatting variations across files.

### 8.2. AST-Based Migration

AST transformations parse source into syntax trees, match nodes of exact types, and transform them precisely.

For example, updating a legacy function call:

~~~text
legacyDate.parse(value)
~~~

to:

~~~text
Date.parse(value, format = "ISO")
~~~

AST migration transforms only calls whose resolved symbol targets `legacyDate.parse`, leaving matching text in comments or strings untouched.

### 8.3. Type-Aware Migration

When transformations depend on types, the compiler or migration engine requires type information. For example, changing `+` across strings and numbers can only be automated when operand types are known.

### 8.4. Symbol Resolution

Symbol renaming must locate the declaration and every reference resolving to that declaration. Text renaming risks mutating unrelated variables sharing the same name in different scopes.

### 8.5. Source Locations and Formatting

Transformations should preserve source locations or emit updated mappings for diff review and diagnostics. Formatters can normalize code after migration.

### 8.6. Comments and Annotations

Comments often carry important guidance or metadata. Migrations should preserve comments unless explicit rules transform legacy annotations.

## 9. Codemods and Transformation Rules

A codemod applies structured source transformations according to explicit rules.

### 9.1. Anatomy of a Migration Rule

A rule should specify:
- Stable ID.
- Source version.
- Target version.
- Matching pattern.
- Preconditions.
- Transformation.
- Postconditions.
- Severity or risk level.
- Guidance when automation is impossible.

Example:

~~~text
migration "duration-unit-001" {
    from = "2.x"
    to = "3.0"

    match NumericTimeout(value)

    precondition:
        legacyTimeoutUnit == "MILLISECONDS"

    transform:
        replace with Duration.milliseconds(value)

    postcondition:
        expression.type == Duration
}
~~~

### 9.2. Preconditions

Preconditions state invariants that must hold before transformation runs. If unmet, the migration must skip or report a conflict.

### 9.3. Postconditions

Postconditions verify that outputs match expected shape and semantics. If unmet, transactions must not commit.

### 9.4. Idempotent Migrations

Idempotent migrations can re-run without modifying already converted source. Target patterns can detect code that is already upgraded.

### 9.5. Rule Ordering

One transformation can alter patterns matched by another rule. Migration bundles must declare ordering or explicit dependencies.

### 9.6. Never Automate When Semantics Are Missing

If a bare numeric value might represent milliseconds or seconds depending on project settings, tooling must not guess. Surface options or require metadata.

## 10. Automating DSL Syntax Upgrades

Syntax is one of the most common migration targets.

### 10.1. Keyword Renames

When keywords are renamed, the legacy or migration parser reads source syntax and rewrites to the new keyword.

### 10.2. Block Syntax Changes

A DSL might transition from:

~~~text
task "send" {
    retryCount = 3
}
~~~

to:

~~~text
task "send" {
    retry {
        maxAttempts = 3
    }
}
~~~

Migrations understand the old block and relocate properties into the new structure.

### 10.3. Explicit Units

When new versions mandate duration units, tooling inspects legacy unit rules and converts values accordingly.

### 10.4. Operator Replacements

When legacy operators are retired, migration identifies exact operator nodes and preserves semantics rather than replacing bare symbols that also appear in strings or unrelated expressions.

### 10.5. Incompatible Grammars

If old syntax cannot be parsed by the new parser, migration tools require the source-version parser or a compatibility parser. Never rely solely on the target parser to read legacy source.

### 10.6. Formatting After Transformation

After AST rewriting, formatters standardize indentation, quotes, and line breaks. Keep formatting separate from semantic migrations so diffs stay readable.

## 11. Automating Type and Schema Upgrades

Types and schemas exert broad impact across referencing modules.

### 11.1. Field Renames

For example, renaming `customer.fullName` to `customer.displayName` requires updating declarations, property accesses, mappings, queries, tests, and in-scope doc references.

### 11.2. Splitting Fields

An `address` field may split into `street`, `city`, and `postalCode`. If legacy data holds free-form strings, exact automated splitting is not always possible.

### 11.3. Merging Fields

`firstName` and `lastName` may merge into `fullName`. Define rules for nulls, whitespace, locales, and already normalized records.

### 11.4. Type Changes

Converting integer to decimal may need scale and rounding rules. Converting string to date requires explicit format and timezone rules.

### 11.5. Required Fields

When a new field becomes mandatory, migration must supply defaults or derive values from existing sources—failing explicitly if data is missing.

### 11.6. Enum Evolution

When enum values are renamed or retired, supply old-to-new mappings. Never pick arbitrary defaults for unmapped values.

### 11.7. Schema Versions

Schemas can carry independent versions. Project migrations must keep schema versions synchronized with consuming code and workflows.

## 12. Automating API Contract and Integration Upgrades

API DSLs describe endpoints, requests, responses, errors, and authentication. Migrations preserve client-server compatibility per policy.

### 12.1. Endpoint Renames

When paths change, update declarations and call sites. If servers support both paths during transition, migrations update clients on the rollout schedule.

### 12.2. Request Field Renames

Update schemas, serializers, client calls, and mappings. Verify whether servers still accept legacy fields during compatibility windows.

### 12.3. Response Field Type Changes

When response fields switch from numeric to decimal strings, update client parsers and models. Migrations must specify scale, precision, and format.

### 12.4. Authentication Upgrades

Switching from API keys to OAuth may require updating connector configs, credential references, token refresh flows, and permission scopes. Secrets cannot be auto-generated when administrator setup is needed.

### 12.5. Error Contract Changes

When error codes or bodies change, update mappings and error handlers. Never delete legacy handlers while servers still emit legacy errors within the compatibility window.

### 12.6. Contract Verification

Post-migration, compare generated clients and contracts against target schemas. Compatibility checkers detect breaking request/response shifts.

## 13. Automating Data Upgrades

Data migration transitions existing records to updated schemas or semantics.

### 13.1. Schema Migration vs. Data Migration

Schema migration alters storage structures. Data migration transforms record contents. Both often follow strict sequencing.

### 13.2. Expand-and-Contract

A common pattern:
1. Expand: add new fields or structures while continuing to support legacy data.
2. Migrate: gradually transform data into the new structure.
3. Switch: update applications to read/write the new structure.
4. Contract: drop legacy structures once no consumers remain.

This reduces downtime and enables phased rollouts.

### 13.3. Backfill

Backfills populate new fields on historical records using bounded batches, checkpoints, and rate limits to protect database health.

### 13.4. Data Validation

After backfill, verify:
- Processed record counts.
- Records missing fields.
- Out-of-range values.
- Duplicate keys.
- Referential integrity.
- Totals or checksums.
- Business invariants.

### 13.5. Lossless Data Migration

When converting decimals or timestamps, define precision, rounding, and timezones. Retain raw sources or backups whenever transformations risk losing fidelity.

### 13.6. Large Datasets

For large tables, batch writes, bound lock durations, track progress, and support resume. Monolithic transactions cause prolonged locks and bloated transaction logs.

## 14. Automating Configuration and Dependency Upgrades

Projects often require configuration updates for newer runtimes.

### 14.1. Renaming Config Keys

Rewrite old keys to new keys while handling files where both keys appear simultaneously.

### 14.2. Default Value Changes

When defaults shift, behavior changes even without edited config lines. Migrations should insert explicit values whenever legacy behavior must be preserved.

### 14.3. Dependency Versions

New dependencies may require different runtimes or plugins. Resolvers must detect conflicts and update lockfiles.

### 14.4. Configuration Secrets

Never copy secrets into source files. Preserve credential references or guide users to update secrets in secret managers.

### 14.5. Environment-Specific Configurations

Dev, test, staging, and production may use different endpoints, quotas, or credentials. Migrations must preserve environment profiles rather than overwriting them with generic defaults.

### 14.6. Lockfiles

After dependency updates, regenerate lockfiles cleanly. Never text-edit lockfiles containing checksums or resolution metadata.

## 15. Dry Run and Preview

Dry runs show plans and expected diffs before touching the main project.

### 15.1. Purpose

Dry runs help:
- Identify files that will change.
- Inspect diffs.
- Count applied migrations.
- Surface conflicts and unsupported patterns.
- Estimate execution time or storage impact.
- Validate preconditions.

### 15.2. Example Command

~~~bash
dsl-upgrade plan --from 2.1 --to 3.0 --dry-run
~~~

This CLI is illustrative; actual command syntax varies by tool.

### 15.3. Preview Reports

A preview might summarize:
- 12 files will be modified.
- 3 files require formatting.
- 2 safe automated migrations.
- 1 migration requires manual choice.
- 0 files deleted.
- 1 dependency conflict.

### 15.4. Do Not Mutate Files During Dry Run

True dry runs commit zero changes to the primary workspace. Temporary artifacts or diff previews may be written provided their location and cleanup are explicit.

### 15.5. Dry Run Does Not Replace Backups

Previews catch planning issues early, yet cannot protect data against execution-time failures. Backups and checkpoints remain mandatory.

## 16. Backups, Transactions, and Checkpoints

Upgrades modify multiple files or datasets. Recovery mechanisms are required if execution interrupts mid-way.

### 16.1. Source Backups

Before modifying source, save originals or rely on version control to revert diffs cleanly.

### 16.2. Data Backups

For data migrations, take consistent, restorable backups with clear retention, encryption, and access controls.

### 16.3. File Transactions

Write modified files to temporary paths, verify integrity, then atomically replace target files to avoid half-written files on crash.

### 16.4. Project Transactions

When multiple files must update atomically, build changes in a staging workspace and promote only once all transformations pass validation.

### 16.5. Checkpoints

Checkpoints store migration ID, current step, processed count, last key, checksum, and status. On resume, executors continue safely from the last checkpoint.

### 16.6. Idempotent Execution

Completed steps must not re-run in ways that duplicate side effects. Store completion markers or design idempotent operations.

### 16.7. Locking

Use project locks or migration locks to block two upgrade processes from mutating the same workspace or database simultaneously.

## 17. Rollback and Roll-Forward

Not every migration can be reversed.

### 17.1. Rollback

Rollback returns projects or data to pre-migration state. Suitable when transformations are reversible and no irreversible side effects occurred.

### 17.2. Roll-Forward

Roll-forward fixes the current state using a newer migration. Preferred when data underwent irreversible conversion or live traffic already arrived.

### 17.3. Reversible Migrations

Renaming a field is reversible provided no new conflicting writes or collisions occurred afterward.

### 17.4. Irreversible Migrations

Merging two fields into one string and discarding original structure may be irreversible. Retain backups or original source columns during transitions.

### 17.5. Compensation

For migrations triggering external side effects, compensating actions replace simple rollbacks—such as sending restorative commands to downstream services.

### 17.6. Rollback Plans

Major migrations should document:
- Rollback trigger criteria.
- Artifacts to restore.
- Data recovery steps.
- Impact on deployed versions.
- Handling of emitted events or requests.
- Conditions forcing roll-forward.

## 18. Staged Upgrade Execution

Big-bang upgrades risk downtime and broad blast radii. Many systems roll out incrementally.

### 18.1. Canary Upgrades

Upgrade a small cohort of projects or instances first, monitor errors and performance, then expand.

### 18.2. Blue-Green

Maintain parallel old and new environments. Shift traffic once the new environment passes verification.

### 18.3. Rolling Upgrades

Upgrade instances or nodes one group at a time. Ensure adjacent versions coexist safely during transitions.

### 18.4. Feature Flags

Toggle new behavior behind feature flags. Retain legacy paths throughout migration and retire them only after zero consumers remain.

### 18.5. Compatibility Windows

During transitions, servers or runtimes support both old and new contracts. Set explicit end-of-support deadlines for legacy versions.

### 18.6. Traffic and Data Consistency

If two versions write concurrently, define field ownership, dual-write rules, read preferences, and reconciliation. Uncoordinated dual-writes risk silent divergence.

## 19. Conflicts and Migrations Requiring Human Decisions

Not every transformation yields a single unambiguous outcome.

### 19.1. Rename Conflicts

The target name already belongs to another symbol. Tooling must report the conflict instead of overwriting declarations.

### 19.2. Default Ambiguity

A new field requires a value absent from historical records. Users must choose a default or supply a mapping.

### 19.3. Duplicate Transformations

A file may already be partially migrated by hand. Tooling must recognize mixed states and avoid blindly reapplying rules.

### 19.4. Multiple Candidate Mappings

One legacy enum value may correspond to several new values. Present choices and trade-offs rather than guessing.

### 19.5. Manual Intervention States

Migrations can classify items as:
- `AUTO_SAFE`: safe to apply automatically.
- `REVIEW_REQUIRED`: requires diff inspection and confirmation.
- `BLOCKED`: cannot proceed due to missing data.
- `MANUAL_ONLY`: requires manual editing per instructions.

### 19.6. Conflict Resolution Records

Persist user choices, timestamps, migration IDs, and selected options so future runs reproduce identically.

## 20. Reporting and Audit Trails

Upgrade tools must document what ran, where it ran, and what resulted.

### 20.1. Upgrade Reports

Reports can record:
- Project identifier.
- Source and target versions.
- Start/end timestamps.
- Migration IDs.
- Created, modified, or skipped files.
- Successful transformation counts.
- Warnings and conflicts.
- Postcondition outcomes.
- Backup/checkpoint references.
- Final status.

### 20.2. Audit Trails

Audits track who initiated, who approved, which migrations executed, tool version, environment, and manual overrides. Exclude secrets and sensitive payloads.

### 20.3. Diffs

Diffs enable line-by-line review. For DSL source, preserve surrounding context and source mappings so reviewers follow transformations clearly.

### 20.4. Machine-Readable Reports

Versioned JSON or schema-backed reports enable CI pipelines and dashboards to consume outcomes automatically.

### 20.5. Statuses

A migration may carry statuses:
- `PLANNED`.
- `PREVIEWED`.
- `APPROVED`.
- `RUNNING`.
- `SUCCEEDED`.
- `PARTIALLY_SUCCEEDED`.
- `FAILED`.
- `ROLLED_BACK`.
- `NEEDS_ATTENTION`.

Never collapse `PARTIALLY_SUCCEEDED` into `SUCCEEDED` if unprocessed files or records remain.

## 21. Post-Upgrade Verification

After migration completes, prove the project actually works under the target version.

### 21.1. Parse and Compile

Parse source with the target parser and compile with the target compiler. Report syntax or type errors by file and span.

### 21.2. Schema Validation

Validate new schemas, references, and records against constraints.

### 21.3. Dependency Resolution

Confirm the dependency graph is conflict-free and lockfiles match.

### 21.4. Generated Artifacts

Regenerate code, clients, queries, or binaries as needed. Confirm artifacts derive from the updated source and compiler version.

### 21.5. Behavioral Verification

Run tests verifying preserved outputs and side effects. For business migrations, include before/after cases.

### 21.6. Data Reconciliation

Compare counts, checksums, aggregates, or invariants before and after migration. Account for every discrepancy.

### 21.7. Runtime Smoke Tests

Execute a core flow in a test environment to confirm integrations and runtime behavior.

### 21.8. Never Equate Clean Parsing with Complete Migration

Source can compile cleanly while runtime behavior breaks. Run postconditions and behavioral tests tailored to the migration kind.

## 22. Integrating Automated Upgrades into CI/CD

CI/CD pipelines can continuously validate upgrade readiness whenever projects or dependencies change.

### 22.1. Upgrade Checks

Pipelines check source for deprecated features or incompatible versions.

### 22.2. Migration Previews

Generate diff previews and reports showing reviewers upcoming changes.

### 22.3. Approval Gates

High-risk migrations require explicit approval before executing on shared or production environments.

### 22.4. Automated Tests

Run parsing, compilation, unit tests, contract tests, and migration tests in the pipeline.

### 22.5. Artifact Promotion

Promote only artifacts built and verified under the target version.

### 22.6. Environment Sequencing

Progress upgrades through dev, test, staging, and production, recording migration versions and statuses per environment.

### 22.7. Drift Detection

If deployed projects drift from declared versions or schemas, pipelines should alert on drift rather than silently mutating production configs without approved plans.

## 23. Designing a Migration DSL

A migration DSL can declare source version, target version, match patterns, transformations, and verifications.

Illustrative example:

~~~text
migration "rename-customer-name" {
    from = "2.x"
    to = "3.0"

    description = "Rename fullName to displayName"

    match FieldAccess(
        receiver = Customer,
        field = "fullName"
    )

    precondition:
        targetFieldDoesNotConflict("displayName")

    transform:
        renameField("fullName", "displayName")

    verify:
        noReferenceRemains("fullName")
        allReferencesResolve("displayName")
}
~~~

### 23.1. Scope Declarations

Scope migrations to specific modules, file patterns, schemas, or operations. Narrow scopes reduce unintended edits.

### 23.2. Pattern Matching

Match AST nodes, symbols, types, or metadata rather than raw text.

### 23.3. Transform Actions

Actions include renaming symbols, wrapping expressions, changing types, moving declarations, inserting defaults, splitting fields, or updating configs.

### 23.4. Verification Rules

Verifications check:
- No legacy patterns remain.
- No duplicate symbols introduced.
- Types validate.
- Schema references resolve.
- Version declarations updated.
- Data invariants hold.

### 23.5. Migration Metadata

Projects can maintain migration history recording executed rules, enabling safe resumes and preventing reruns.

### 23.6. Scoping Migration Privileges

Migrations touch many files and datasets. Restrict filesystem scope, database permissions, and external capabilities under least privilege.

## 24. Safety and Security During Upgrades

Upgrades wield broad read/write authority and require strict controls.

### 24.1. Least Privilege

Tools should hold only permissions needed for the target project and environment. Migration source must not automatically gain access to production secrets.

### 24.2. Supply Chain

Migration bundles and plugins need trusted sources, versions, checksums, or signatures. Never execute untrusted scripts simply because a manifest references them.

### 24.3. Secret Handling

Exclude secrets from reports, diffs, and logs. Coordinate credential changes via secret managers or separate config steps.

### 24.4. Data Privacy

Encrypt backups and staging snapshots with proper retention. Never copy production data into lower-security environments.

### 24.5. Approval and Audit

Destructive operations and production updates require explicit authorization and audit logs. Separate preview, approval, and execution phases.

### 24.6. Resource Limits

Cap CPU, memory, file counts, batch sizes, and execution duration so faulty migrations cannot exhaust system capacity.

## 25. Migration Performance

Large projects and massive databases make migration performance directly govern downtime and deployment duration.

### 25.1. Incremental Scanning

Scan only modified files or candidates matching target patterns when reliable caches exist.

### 25.2. Parallel Transformations

Independent files transform concurrently, while project-wide symbol resolution or shared metadata updates may require sequential phases.

### 25.3. Batched Data Migration

Partition data into bounded batches, checkpoint progress, and throttle throughput against database load.

### 25.4. Streaming

Stream large tables and files instead of loading entire datasets into memory.

### 25.5. Indexes and Locks

Schema migrations and backfills can trigger index rebuilds and table locks. Choose execution strategies compatible with the database engine and SLA.

### 25.6. Progress Reporting

Report progress by file counts, record counts, or phases. Avoid naive percentage bars based on step counts when steps have vastly unequal costs.

## 26. Common Design Mistakes

### 26.1. Running Migrations Without Knowing Source Version

Transformations may misapply to source already on newer versions. Verify versions and preconditions.

### 26.2. Relying Solely on Text Replacement

Text replacement corrupts comments, strings, and unrelated identifiers. Use ASTs and symbol resolution.

### 26.3. Omitting Dry Runs

Users cannot inspect diffs or conflicts before files mutate. Provide previews.

### 26.4. Lacking Backups or Checkpoints

Crashes leave projects half-upgraded. Use staging workspaces, transactions, or checkpoints.

### 26.5. Non-Idempotent Migrations

Reruns duplicate edits or corrupt data. Track migration history and design retry-safe operations.

### 26.6. Arbitrary Defaults

Inventing ungrounded defaults silently alters business outcomes. Prompt users whenever defaults cannot be derived.

### 26.7. Ignoring Generated Artifacts

Source updates while generated code or caches stay stale. Regenerate or invalidate artifacts along dependency edges.

### 26.8. Skipping Behavioral Verification

Clean compilation does not prove preserved semantics. Run tests and data reconciliation.

### 26.9. Unrealistic Rollbacks

Migrations that emitted external events or side effects cannot simply undo. Prepare roll-forward and compensation plans.

### 26.10. Reporting Success with Pending Items

Partial success requires its own status and report. Never mark a project finished while conflicts or pending migrations remain.

## 27. Recommended Automated Upgrade Workflow

A general end-to-end process:

1. Identify target project and environment.
2. Read manifests and determine source versions.
3. Validate target versions and compatibility matrices.
4. Scan source, schemas, configs, dependencies, and artifacts.
5. Build the migration dependency graph.
6. Check preconditions and surface conflicts.
7. Generate dry-run reports and diffs.
8. Obtain reviews or approvals for risky migrations.
9. Create backups or staging workspaces.
10. Execute migrations in dependency order.
11. Record checkpoints and migration history.
12. Run parsing, type checking, compilation, and schema validation.
13. Run behavioral tests and data reconciliation.
14. Regenerate artifacts and update version metadata.
15. Promote via staged rollouts.
16. Monitor runtime and execute rollback or roll-forward if needed.
17. Persist audit trails and upgrade reports.

## 28. End-to-End Example: Upgrading a DSL from Version 2 to Version 3

Suppose version 3 introduces three changes:

- `timeout` requires explicit time units.
- `customer.fullName` is renamed to `customer.displayName`.
- `retryCount` moves into a nested `retry` block.

### 28.1. Version 2 Source

~~~text
project {
    languageVersion = "2.4"
}

service "customer" {
    timeout = 5000
    retryCount = 3
}

rule "display_customer" {
    when customer.active
    then print(customer.fullName)
}
~~~

### 28.2. Version 3 Target

~~~text
project {
    languageVersion = "3.0"
}

service "customer" {
    timeout = 5 seconds

    retry {
        maxAttempts = 3
    }
}

rule "display_customer" {
    when customer.active
    then print(customer.displayName)
}
~~~

### 28.3. Migration Analysis

Tooling reads version `2.4`, identifies target `3.0`, and selects the `2-to-3` migration bundle. It checks:
- Legacy `timeout` was defined in milliseconds.
- `retryCount` does not coexist with an existing `retry` block.
- `customer.displayName` exists in the target schema or has a matching rename rule.
- No colliding `displayName` symbol exists.

### 28.4. Dry Run

Preview reports:
- 1 DSL file will be modified.
- 3 transformations proposed.
- 1 schema mapping update required.
- Zero dependency conflicts.
- Manual confirmation requested for retry semantics if version 2 counted attempts differently.

### 28.5. Execution

Upon approval, the executor:
1. Snapshots or backs up source.
2. Rewrites `timeout` to duration.
3. Rewrites `retryCount` into a `retry` block.
4. Renames field references via symbol-aware transformation.
5. Updates `languageVersion`.
6. Persists files and migration history.

### 28.6. Verification

The verifier:
- Parses source under DSL 3.0.
- Type-checks field references.
- Confirms no `retryCount` remains.
- Confirms `timeout` has type `Duration`.
- Runs rule tests.
- Compares before/after outputs on test fixtures.

### 28.7. Report

The report records migration ID, source/target versions, modified files, applied transformations, warnings, test results, and backup reference. If retry semantics could not be confirmed, the migration is not marked fully complete automatically.

## 29. Self-Check Exercises

### Exercise 1: Classifying Upgrades

A project upgrades its compiler, schema, API contract, and runtime. Classify each change and list the assets requiring migration.

### Exercise 2: Compatibility

A new version deletes an old response field and adds a new required request field. Explain why both are breaking changes and propose a transition plan.

### Exercise 3: Migration Paths

Migrations `1-to-2`, `2-to-3`, and `1-to-3` exist. Choose a path for a version 1 project and state the conditions required to pick the direct path.

### Exercise 4: AST Codemods

A function is renamed while the same identifier appears inside comments and strings. Explain why text replacement is unsafe and how AST migration handles it.

### Exercise 5: Schema Migration

An `address` field splits into `street`, `city`, and `postalCode`, while legacy records store free-form strings. Determine what can be automated and what needs review.

### Exercise 6: Dry Run and Backups

Design a preview report for a migration touching 20 files and 2 schemas. Explain how backups are stored and how recovery works if step 3 fails.

### Exercise 7: Data Backfill

A table with tens of millions of rows needs a new field populated. Design batch sizing, checkpointing, validation, and lock mitigation.

### Exercise 8: Rollback

A migration has already updated the database and emitted events to external systems. Explain why simple rollback falls short and when roll-forward or compensation is needed.

### Exercise 9: CI/CD

Design a pipeline checking version drift, dry runs, approvals, migration tests, and staged rollouts.

### Exercise 10: Migration DSL

Draft a hypothetical migration specifying source version, target version, preconditions, transformations, postconditions, and conflict handling.

## Conclusion

Automated upgrades transition DSL projects from older versions to newer versions consistently, yet remain safe only when tooling knows exact source versions, target versions, and change semantics. A migration system needs structural source analysis, dependency graphs, precondition checks, dry runs with diffs, and execution backed by staging, backups, checkpoints, and migration history. Ambiguous transformations must route to human review rather than guessing values or mutating data blindly. Afterward, verify syntax, types, schemas, dependencies, generated artifacts, behavior, and data. Across multi-environment rollouts, staged deployments, audits, and rollback/roll-forward plans bound operational risk. When migrations are versioned, reproducible, guarded by postconditions, and tested, automated upgrades become a reliable, manageable pillar of the DSL lifecycle.
