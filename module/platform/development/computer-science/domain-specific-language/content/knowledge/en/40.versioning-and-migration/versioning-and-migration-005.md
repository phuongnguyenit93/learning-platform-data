# Migration Warnings

## What Is a Migration Warning in a DSL?

A Domain-Specific Language (DSL) is often used long-term and upgraded across multiple versions. When the grammar, type system, host API, module format, or runtime semantics change, previously authored DSL source may require adjustments to stay supported. Systems need to notify users early about affected areas so they have time to prepare.

A **migration warning** is a diagnostic announcing that a construct, API, syntax, data type, configuration, or behavior currently in use may need to change when upgrading the DSL or related components. Warnings typically appear before a feature is removed or before legacy behavior changes. They help authors recognize risks, understand the rationale, and make appropriate updates.

For example, DSL version 1 supports:

~~~text
RULE oldDiscount {
  WHEN customer.level == "GOLD"
  THEN order.total * 0.10
}
~~~

Starting in version 2, rule syntax is standardized to:

~~~text
POLICY goldDiscount {
  WHEN customer.level == "GOLD"
  APPLY order.total * 0.10
}
~~~

The new compiler can keep accepting `RULE` and `THEN` under the old language version while emitting a warning:

~~~text
MIGR001: RULE declaration is deprecated in language version 2.
Use POLICY and APPLY instead.
This syntax is scheduled for removal in language version 3.
~~~

This warning informs users that the source is still accepted today, but they should plan a transition before upgrading to the version where legacy syntax may be removed.

Migration warnings are helpful when:

- A keyword, operator, or grammar construct has been deprecated.
- A host function or plugin API is about to be replaced.
- A type or field in a schema is renamed.
- A default value or configuration option changes.
- Legacy behavior is retained temporarily via a compatibility mode.
- An artifact format must be rebuilt or migrated.
- A workflow definition must be moved to a new version.
- An older permission or security policy is no longer recommended.
- A backend or runtime dependency is nearing end of support.

Migration warnings should state what is affected, its severity, when the change takes effect, and how to address it. A vague message like "legacy API is no longer recommended" is insufficient for users to locate what needs fixing or assess impact.

## Distinguishing Migration Warnings, Deprecation Warnings, and Errors

These diagnostic categories are related but not identical.

| Type | Meaning | Example |
|---|---|---|
| Info | Helpful notice requiring no immediate action | An option is using a new default value |
| Warning | Risky or discouraged usage | An API still runs but has error-prone behavior |
| Deprecation warning | Construct remains supported with a removal roadmap | Old keyword will be deleted in language version 3 |
| Migration warning | Users must prepare changes when upgrading version or schema | Old field must switch to new field |
| Error | Source or configuration is invalid for the running version | New runtime does not support this syntax |
| Migration error | Conversion cannot complete safely | Cannot map old type to new type |

Deprecation is a common subset of migration warnings, though migration warnings span broader scope. For instance, a warning might require migrating persisted workflow state even when no syntax has been deprecated.

### A Warning Is Not an Error

A deprecated construct can still run under compatibility mode. The compiler should allow execution if version and policy permit, while emitting diagnostics so users have time to update.

If a warning is promoted to an error in a new version, that change must be announced and tested. Never silently escalate severity in a patch release if it turns previously passing pipelines into failures without a policy setting.

### A Warning Does Not Mean Migration Occurred

Diagnostics only inform. They do not rewrite source, update databases, or migrate workflow instances. Performing the migration is a separate step controlled by the user, migration tooling, or release processes.

### Warnings and Compatibility Mode

The runtime may preserve legacy behavior through a compatibility mode. Warnings should clearly specify which mode preserves the behavior and up to which version that mode remains supported.

Example:

~~~text
MIGR014: Legacy null comparison semantics are active.
Set languageVersion = "2" and migrate the expression before upgrading to runtime 4.
~~~

## Lifecycle of a Migration Warning

A feature typically passes through several stages before removal.

~~~text
Supported
    |
    v
Deprecated
    |
    v
Migration guidance available
    |
    v
Compatibility mode / warning period
    |
    v
Removal announced
    |
    v
Unsupported in a later version
~~~

Not every change needs every stage. A severe security flaw may require faster removal. Rarely used syntax may enjoy a longer deprecation window.

### Supported

The construct is supported with no announced removal plan. It remains covered in the conformance suite.

### Deprecated

The construct still works, though users are encouraged to adopt the replacement. The compiler or language server emits warnings and offers replacements.

### Migration Window

During this window, both old and new approaches may work side by side. Users can upgrade source on their own schedule.

### Removal Announced

Release notes or migration guides specify the planned removal version. Warnings should include the concrete target version once decided.

### Removed

The construct is no longer valid in the new language version. The compiler can emit an error with a migration hint. Avoid continuing to emit deprecation warnings as though the source still worked.

### Exceptions and Security Removals

If an old construct introduces security or data integrity risk, the project may shorten the deprecation period. Diagnostics should explain the rationale and provide a safe alternative action.

## Classifying Causes of Migration Warnings

A DSL system may generate warnings from multiple kinds of changes.

### Syntax and Grammar

- Legacy keywords replaced.
- Legacy operators with confusing precedence.
- Shorthand syntax retired.
- Identifiers becoming reserved keywords.
- Module or import declaration changes.
- Grammar extensions losing support.

### Type System and Expression Semantics

- Implicit conversions narrowed.
- Type aliases deprecated.
- Nullability changed.
- Decimal rounding policies altered.
- Overload resolution standardized.
- Old functions returning `Optional` instead of nullable values.
- Collection equality or ordering changed.

### Host APIs and Plugins

- Functions or actions changing signatures.
- Old host bindings replaced.
- Plugin lifecycle hooks deprecated.
- Capability manifests changed.
- Extension APIs moving from synchronous to asynchronous.
- Broad legacy permissions replaced with narrower scopes.

### Schemas and Data

- Fields renamed or moved across namespaces.
- Enum values removed.
- Optional fields becoming required.
- Default values changed.
- Serialized state requiring migration.
- Database columns or message fields changing format.

### Runtime and Execution Behavior

- Transaction propagation changed.
- Default retries changed.
- Default timeouts shortened.
- Error mappings standardized.
- Event ordering or duplicate handling changed.
- Backend capabilities retired.

### Security and Policy

- Overly broad permissions deprecated.
- Direct secret interpolation no longer supported.
- Legacy sandbox modes deemed unsafe.
- New TLS or signature policies made mandatory.
- Actions requiring explicit approvals or capabilities.

## Diagnostic Model for Migration Warnings

Migration warnings should be represented with a stable structure rather than bare text strings.

Example:

~~~text
MigrationDiagnostic
  code
  severity
  category
  message
  sourceLocation
  affectedSymbol
  currentVersion
  targetVersion
  removalVersion
  replacement
  migrationGuide
  fix
  relatedLocations
  metadata
~~~

### Diagnostic Codes

Each warning needs a stable code, such as `MIGR001` or `DSL-MIG-014`. Codes are used in:
- IDE filtering.
- CI allowlists or suppressions.
- Documentation lookups.
- Telemetry.
- Test assertions.
- Migration reports.

Do not change a code merely because message wording is edited. If rule semantics change significantly, consider a new code or rule metadata versioning.

### Severity

Severities may include:
- Info: notice of upcoming change.
- Warning: requires review and planning.
- Error: cannot proceed under the current version.
- Fatal: cannot analyze or migrate safely.

Some tools let users configure severity, though CI or organizational policies may set minimum floors that cannot be lowered.

### Category

Categories group warnings:
- Syntax.
- Type.
- API.
- Schema.
- Runtime.
- Artifact.
- Security.
- Configuration.
- Workflow state.
- Dependency.

Categories help filter reports or route issues to responsible teams.

### Version Metadata

Diagnostics should specify current version, target version, and planned removal version. Avoid vague phrases like "will be removed soon".

If no removal version is set yet, state "not yet announced" rather than guessing.

### Source Locations

Preserve accurate files, lines, columns, and source spans. For generated DSL or macro expansions, diagnostics can attach both the original source location and the expanded construct location.

### Replacement and Migration Guidance

Warnings should name concrete replacements or link to migration docs. When auto-fixing is impossible, outline manual steps and checks.

## Version-Aware Diagnostics

Migration warnings often depend on language version, runtime version, host API version, or schema version. The compiler must know the version context before evaluating rules.

### Language Version

Source may declare a version:

~~~text
LANGUAGE_VERSION "2.0"
~~~

The compiler must apply the matching grammar and deprecation policy. A construct deprecated in version 2 may remain completely valid in version 1 under the compatibility contract.

### Runtime Version

A newer runtime may execute legacy language source. Warnings can fire because the runtime is sustaining legacy behavior even though the source version did not change.

### Target Version

The migration checker must know which version the user plans to target. A warning may be minor when targeting 2.1 yet become a blocker when targeting 3.0.

### Multi-Version Projects

One repository may house modules on different language versions. Diagnostics must bind versions per module or file rather than using one global version if the DSL supports version pinning.

### Compatibility Matrix

A migration analyzer can consult a matrix:

| Current language | Target runtime | Construct | Result |
|---|---|---|---|
| 1.x | Runtime 2.x | Legacy `RULE` | Warning |
| 2.x | Runtime 2.x | Legacy `RULE` | Warning |
| 2.x | Runtime 3.x | Legacy `RULE` | Error |
| 2.x | Runtime 3.x | New `POLICY` | Supported |

The matrix is project policy and must be versioned alongside the compiler or migration catalog.

### Avoiding Version-Based False Warnings

If source declares language version 1 and a construct is fully supported in that version, avoid warning solely because the active runtime is newer—unless the warning explicitly addresses an upgrade plan. Diagnostics should distinguish "deprecated in the source version" from "recommended before moving to the target version".

## Analyzing Source and Detecting Constructs Needing Migration

Migration analyzers can operate on ASTs, semantic models, or module metadata.

### Syntax-Level Analysis

Can detect:
- Legacy keywords.
- Deprecated operators.
- Legacy import syntax.
- Legacy directives.
- Renamed configuration properties.

Syntax analysis works for rules independent of types or symbol resolution.

### Semantic Analysis

A function name may be overloaded or shadowed by another symbol. Plain text matching is insufficient to identify the actual API called.

The semantic analyzer should resolve:
- Symbol ID.
- Declaring module.
- Signature.
- Type arguments.
- Host API version.
- Extension provider.
- Call site.

Warnings then fire only when source genuinely calls the legacy API, never on homonymous identifiers in unrelated namespaces.

### Data/Schema Analysis

Migration warnings can detect deprecated fields in schemas or persisted data. The analyzer must know schema versions and mappings between old and new fields.

### Runtime Behavior Analysis

Some changes cannot be inferred from source alone—for example, behavior driven by runtime default configs or backend capabilities. In those cases, the analyzer needs configuration snapshots, deployment manifests, or runtime metadata.

### Limits of Static Analysis

Not all constructs can be analyzed statically:
- Dynamic function resolution.
- Scripts invoking APIs via reflection.
- Runtime-generated DSLs.
- Plugins loaded post-startup.
- Data shapes known only at runtime.
- External schemas modified outside the repository.

Diagnostics should state clearly when findings are probabilistic or require runtime verification.

## Migration Catalogs and Warning Rules

A central migration catalog defines changes across versions. It can ship inside the compiler, plugins, or policy files.

Example:

~~~text
MIGRATION_RULE legacy-rule-syntax {
  CODE "MIGR001"
  CATEGORY SYNTAX
  INTRODUCED_IN "2.0"
  REMOVED_IN "3.0"
  MATCH AST_RULE_DECLARATION
  REPLACEMENT "POLICY declaration"
  GUIDE "migration/rule-syntax.md"
}
~~~

### Components of a Rule

A rule typically contains:
- Stable ID.
- Diagnostic code.
- Starting version.
- End-of-support version.
- Pattern or symbol to match.
- Severity.
- Message template.
- Replacement.
- Auto-fix or manual steps.
- Test fixtures.
- Owner or responsible team.

### Rule Ordering and Deduplication

One construct might match multiple migration rules. The analyzer must avoid firing duplicate warnings or offering conflicting replacements.

Use priorities, category specificity, or rule composition. When a broad warning subsumes a detailed one, reports should surface the most helpful guidance.

### Rule Versioning

Migration rules themselves need versioning. When patterns or severities change, tests and release notes must reflect the change. Keeping diagnostic codes stable aids user suppressions, while rule metadata can carry its own revision.

### External Migration Catalogs

Organizations may add custom rules for internal DSLs or host APIs. External catalogs must be validated, version-pinned, and prohibited from executing arbitrary code merely to analyze source.

## Anatomy of a Good Warning

A helpful migration warning answers five questions for the user:

1. Which construct is affected?
2. Why does it need to change?
3. When does the change take effect?
4. What should replace it?
5. How can the migration be verified?

Example:

~~~text
MIGR014 WARNING
File: workflows/order.dsl:42:7

The "RETRY FOREVER" policy is deprecated.
Use an explicit retry budget with MAX_ATTEMPTS and MAX_DELAY.
The legacy policy remains available in language version 2
and is removed from language version 3.

Suggested replacement:
  RETRY
    MAX_ATTEMPTS 5
    BACKOFF EXPONENTIAL
    MAX_DELAY 2 MINUTES

Guide: migration/retry-policy
~~~

### Concise Primary Message and Expandable Details

The primary diagnostic should be concise and state the required action. IDEs or reports can expand:
- Why the rule fired.
- Relevant versions.
- Replacement.
- Before/after examples.
- Migration guide link.
- Related diagnostics.

Never cram an entire migration guide onto a single diagnostic line.

### Avoid Vague Language

Phrases like "may change soon" or "consider using the new API" lack specificity. If no removal schedule exists, state that explicitly. If no replacement exists yet, note that users must track release notes or follow a published workaround.

### Avoid Blaming the User

Messages should describe the construct and action objectively without judging the author. The goal is facilitating migration, not turning warnings into frustrating alerts.

## Auto-Fixes and Migration Suggestions

Some warnings can be fixed automatically via code actions or migration tools. Auto-fixes eliminate repetitive work but are safe only when the transformation preserves semantics.

### Text Replacement

If a keyword is renamed with no structural impact, tokens can be replaced within the source span.

Example:

~~~text
BEFORE:
RULE discount { ... }

AFTER:
POLICY discount { ... }
~~~

Text replacement must use resolved source spans to avoid altering matching words inside comments or string literals.

### AST Transformation

For structural changes, transform the AST and serialize back to source—for example, converting positional arguments to named arguments or replacing a node with a new structure.

AST transformations prevent accidental text edits, though they must preserve comments, formatting, and source mappings where promised.

### Semantics-Preserving Fixes

A fix should auto-apply only when:
- The target API exists.
- Type mappings are clear.
- Evaluation order does not change.
- Null behavior is preserved.
- No new side effects are introduced.
- Transaction or permission semantics do not change.
- No business decision unknown to the tool is required.

If safety cannot be proven, offer a suggestion and require user confirmation.

### Quick Fixes

IDEs can surface actions:
- Replace deprecated keyword.
- Add explicit type.
- Update function name.
- Add required argument.
- Migrate import.
- Open migration guide.
- Convert to new schema field.

Quick fixes should preview diffs before applying multi-line or multi-file changes.

### Batch Migration

Migration tools can apply multiple fixes across a repository. Support:
- Diff previews.
- Dry runs.
- Filtering by category or version range.
- Reporting warnings that could not be auto-fixed.
- Preserving file encodings and line endings.
- Writing reports of modified files.
- Running formatters or parser validation afterward.

### Idempotency of Migration Tools

Running the migration a second time must not keep altering already migrated source. Tools can write version markers or match only legacy constructs. Tests must verify transform idempotency.

### Never Mutate Source During Normal Compilation

Regular compiler runs should only emit warnings. Writing files is a separate operation requiring explicit user intent and permissions. CI must never mutate repositories during check builds.

## Warnings for Schema and Persisted Data Migration

Not every migration involves source code. DSLs may reference schemas or persist long-lived state.

### Field Renames

Example old schema:

~~~text
customer.fullName
~~~

New schema:

~~~text
customer.displayName
~~~

The analyzer can warn at old property accesses and suggest replacements. If the new field has different semantics, never auto-replace based on name alone.

### Type Changes

If an old field is `Integer` and the new field is `Decimal`, migration must specify conversions, precision, and overflow rules. Warnings should highlight cases that cannot convert automatically.

### Default Changes

A field previously defaulting to `true` that switches to `false` in the new version can alter behavior even when omitted in source. Emit warnings wherever implicit defaults apply or in configuration migration reports.

### Enum Evolution

Deprecated or renamed enum values require warnings and mappings. If legacy values exist in databases or event histories, source migration alone is insufficient; data migration is needed.

### Persisted Workflow State

Running workflow instances may reference renamed states or variables. Migration warnings can flag definitions needing migration, while transitioning active instances requires a dedicated plan, invariant checks, and backups.

### Migration Ordering

Schema migration, source migration, and runtime upgrades may require sequencing:
1. Expand schemas compatibly.
2. Deploy runtimes capable of reading both old and new formats.
3. Migrate source or persisted state.
4. Validate new data.
5. Drop compatibility paths after the support window.

Warnings must highlight prerequisites whenever one step depends on another migration.

## Warnings About Host APIs and Plugins

DSLs frequently rely on function registries or plugin extensions. Migration warnings must attach to resolved symbols.

### API Renames

When an old function is replaced by a new one, warnings can detail:
- Old name.
- New name.
- New signature.
- Parameter changes.
- Target version.

### Signature Changes

Example old API:

~~~text
sendNotification(userId, message)
~~~

New API requiring a channel:

~~~text
sendNotification(userId, channel, message)
~~~

`channel` cannot be inferred without business context. Quick fixes can insert a placeholder or open documentation rather than picking a default value arbitrarily.

### Behavior Changes

An API may keep its signature while changing:
- Return type semantics.
- Retry behavior.
- Transaction participation.
- Timeouts.
- Null handling.
- Permission requirements.
- Idempotency contracts.

Warnings should identify which compatibility layer preserves legacy behavior and what changes the replacement demands.

### Plugin Versions

If a current plugin does not support the target runtime, warnings can appear during dependency analysis. If no compatible version exists, this can be a blocking migration error.

### Runtime-Loaded Extensions

If plugins resolve only at runtime startup, static migration analyzers may lack signatures. Emit an indeterminate warning or require checking plugin manifests prior to execution.

## Warnings About Behavior and Configuration Migration

Some changes do not manifest directly in source syntax.

### Implicit Behavior

For example, the old runtime automatically retried three times; the new runtime does not retry unless declared. Source is unchanged, yet reliability changes.

The migration analyzer can warn whenever configs rely on implicit defaults, recommending explicit policy declarations for stable behavior.

### Configuration Renames

If an old option:

~~~text
runtime.retryCount = 3
~~~

is replaced by:

~~~text
runtime.retry.maxAttempts = 3
~~~

attach the warning to the old key with a clear mapping. When several old options consolidate into one new object, migration may span multiple steps.

### Security Tightening

If a new runtime disables inline secrets or shell execution by default, warnings can prompt moving to secret references or command allowlists.

For security changes, severity may be higher and removal windows shorter. Separate compatibility warnings from security findings so CI enforces appropriate policies.

### Backend Behavior

If a DSL compiles to multiple backends, a construct may work on backend A yet no longer behave equivalently on backend B. Warnings should bind to target backends and feature capabilities.

## Warnings in IDEs and Language Servers

IDEs provide an ideal surface for migration warnings because users can jump straight to source and apply fixes.

### Diagnostics

Language servers can emit diagnostics containing:
- Code.
- Severity.
- Source range.
- Message.
- Related information.
- Tags such as `deprecated`.
- Code actions.
- Documentation links.

Diagnostics must track document versions. When files change, stale warnings must be recomputed or invalidated cleanly.

### Hover

Hover popups can explain:
- Current construct.
- Version deprecated since.
- Planned removal version.
- Replacement.
- Migration guide link.

### Completion

When typing new code, completions should prioritize recommended symbols. Deprecated APIs may be ranked lower or marked deprecated, though they should remain present if still supported in the file's source version.

### Code Actions

Code actions can offer:
- Apply quick fix.
- Migrate current file.
- Migrate module.
- Open migration report.
- Suppress warning with scope.
- Bump language version upon confirmation.

### Workspace Diagnostics

On large projects, language servers can run migration analysis in the background. Implement cancellation, incremental updates, and progress reporting so editors stay responsive.

### Suppression UI

Users can suppress a warning within policy-permitted bounds. The IDE should display suppression scope and reason, preventing unintended file-wide or workspace-wide suppressions.

## Warnings in CLI and CI/CD

Migration warnings need clean integration into build systems and release pipelines.

Example:

~~~text
dsl migrate-check --from 2.0 --to 3.0 ./src
~~~

CLIs can support:
- Target version.
- Text, JSON, or SARIF output formats.
- Severity thresholds.
- Baseline files.
- Suppression configurations.
- Fail-on-new-warning.
- Migration suggestions.
- Per-module reports.

### Exit Codes

Conventions may define:
- `0`: no warnings exceeding threshold.
- `1`: new migration warnings under policy.
- `2`: errors or migration blockers present.
- `3`: analyzer or dependency failure.

Document exit codes explicitly so CI never misinterprets warnings as successes or vice versa.

### Fail on New Warnings

Large projects often carry historical warnings. Failing builds on every legacy warning blocks incremental adoption. A practical policy:
- Block any newly introduced warnings.
- Prevent warning counts from rising per category.
- Permit reviewed baselines.
- Set deadlines for high-severity warnings.
- Tighten thresholds release by release.

### Baselines

Baselines record existing warnings so CI focuses on new warnings. Baselines require:
- A version.
- An owner.
- An expiration or review date.
- Stable diagnostic identities.
- Detection when warnings disappear or change.
- Prohibition against masking security warnings or migration blockers.

Never identify warnings solely by line number, as inserting lines breaks baseline matching. Combine diagnostic code, resource ID, symbol ID, source fingerprint, and normalized locations.

### Output Formats

JSON or SARIF integrates smoothly with code scanning and dashboards. Reports should include code, severity, file, span, message, target version, and fix metadata—omitting sensitive source text unless needed.

## Suppression and Exception Management

Not every warning can be fixed immediately. Some constructs must temporarily stay for legacy integration or missing upstream replacements.

Suppressions must be governed so they do not become permanent cover for migration debt.

### Inline Suppressions

Example:

~~~text
// suppress MIGR001: external consumer still requires legacy syntax
RULE legacyIntegration {
  ...
}
~~~

Inline suppressions should target a specific diagnostic code and state a reason. Avoid unbounded `suppress-all` directives when policy mandates migration tracking.

### File or Module Suppressions

Module manifests can configure suppressions when many warnings of the same type occur. Broader scopes demand stricter review.

### Expiration

Suppressions can include expiration dates or target releases. Upon expiry, the warning resurfaces or CI flags an expired suppression.

### Owner and Reason

A suppression record can capture:
- Diagnostic code.
- Resource or source scope.
- Reason.
- Owner.
- Created by.
- Created at.
- Expires at.
- Ticket or migration plan.

### Suppressions Do Not Override Policy

Security warnings or unsupported artifacts may be non-suppressible. Compilers and CI policies must separate suppressible from non-suppressible diagnostics.

### Tracking Suppression Drift

As source migrates, old suppressions become obsolete. Tools should flag unmatched suppressions for cleanup.

## Managing False Positives and Warning Quality

Excessive inaccurate warnings train users to ignore real warnings. Migration analyzers need high precision and clear explanations for why warnings fire.

### Semantic Resolution

Avoid raw string searches whenever symbol resolution is available. An identifier matching a deprecated API name in a different namespace must not be flagged.

### Accurate Version Context

Know the language version, runtime target, schema version, and plugin versions. When context is missing, report indeterminate status or prompt for configuration rather than guessing.

### Suppress by Design

A construct may be retained intentionally inside an adapter or compatibility module. Policy can grant narrow exceptions for those scopes.

### Confidence Levels

Analyzers can classify confidence:
- Certain: exact symbol or syntax match.
- Probable: pattern matches, though dynamic dependencies exist.
- Informational: advisory hint based on usage or config.
- Unknown: insufficient data.

Confidence does not replace severity. A low-confidence security warning still merits investigation, though the message must reflect its certainty level.

### Feedback Loops

Collect false-positive reports from IDEs or CI. Rule owners use them to refine patterns and fixtures. Never exfiltrate source code or customer data to telemetry without explicit policy and consent.

## Migration Warnings and Security

Migration warnings can reveal source structure, internal API names, file paths, or schemas. Diagnostic services must enforce the same access controls as source.

### Never Leak Secrets

If a warning triggers around a secret literal, omit the literal value from messages and related info—show only location and construct type.

### Report Authorization

Users permitted to read a module may view its diagnostics. Never allow cross-tenant report queries via guessable module IDs.

### Migration Tool Write Permissions

Auto-fixes need write permissions scoped to the workspace. Tools must not follow symlinks or traverse paths outside authorized roots.

### Migration Catalog Supply Chain

External catalogs or analyzer plugins may embed executable logic. Prefer declarative rules, verify publishers, and pin versions. Never run arbitrary migration scripts simply because source imports a catalog.

### Auditing

Automated source edits may require audit records:
- Who initiated migration.
- Tool and catalog versions.
- Modified files.
- Diagnostics addressed.
- Fixes applied.
- Validation outcomes.

## Migration Warnings for Active Workflows and Processes

Workflow DSLs often have instances outliving individual deployments. New definitions can alter states, variables, or transitions.

### Definition Migration

Warnings can highlight:
- Deprecated states.
- Renamed event names.
- Changed variable schemas.
- Replaced transition guards.
- Changed timer or retry policies.
- Added or removed compensation actions.

### Active Instances

Not every active instance can jump immediately to the new definition. Options include:
- Keeping instances running on the old definition version.
- Migrating only instances at safe checkpoints.
- Transforming state and data via migration scripts.
- Routing instances to manual review.

Migration warnings should note impact on active instances and required version support.

### State Mapping

Renaming state `Approved` to `Accepted` requires mapping old state to new state. Renaming alone is insufficient if invariants or action semantics also changed.

### Timers and Pending Tasks

Migrations must account for scheduled timers, message subscriptions, and pending tasks. Warnings can instruct operators to inspect instances in affected states prior to deployment.

### Replay and Audit History

Historical event logs must stay intact for auditing. Newer runtimes can read old events through adapters or migration layers without rewriting history as if new events had occurred.

## Migration Warnings for Serialized Artifacts and Caches

ASTs, bytecode, compiled plans, or caches may have been produced by older toolchains.

### Artifact Formats

If an older format is nearing retirement, warnings should report:
- Current artifact version.
- Minimum version accepted by the target runtime.
- Whether source is available to rebuild.
- Commands or pipelines to run.
- Which caches will be invalidated.

### Rebuild Warnings

An artifact may still load yet be suboptimal or unsupported on newer runtimes. Warnings should distinguish:
- Loadable but deprecated.
- Requires rebuild before deploy.
- Unloadable; must migrate.
- Source unavailable for rebuild.

### Caches Are Not Sources of Truth

ASTs or compiled caches should be regenerable from source and toolchain. Migration warnings should not suggest patching binary caches directly as a primary migration path.

### Integrity

When migration tools read serialized artifacts, verify checksums, signatures, and format versions before parsing. Never deserialize untrusted artifacts blindly.

## Deprecation Telemetry and Migration Readiness

Organizations often need visibility into how much source still uses constructs nearing removal. Telemetry informs release planning and migration tool prioritization.

### Usage Metrics

Metrics can track:
- Modules with warnings by code.
- Unique source locations.
- Language versions.
- Target runtimes.
- Plugin/API versions.
- Warning trends across releases.
- Auto-fix availability.
- Migration completion rates.

Never place raw source text, customer IDs, or secrets into metric labels.

### Readiness Reports

Reports can group by:
- Project/module.
- Warning code.
- Severity.
- Target removal version.
- Owner.
- Auto-fix availability.
- Suppression status.
- Estimated migration effort where known.

### Reliability of Usage Data

Telemetry collected only from selected runtimes omits stored source that has not recently executed. Static repository or module registry scans round out the picture.

### Privacy and Retention

Migration telemetry needs clear purpose, retention limits, and access policies. Store aggregate counts and version metadata rather than transmitting source. In self-hosted deployments, respect customer telemetry settings.

## Testing Migration Warning Systems

Migration warnings are public compiler/tooling behavior and must be tested as a contract.

### Rule-Level Tests

Each migration rule should have:
- Matching source.
- Non-matching source.
- Old source versions.
- New source versions.
- Varying target versions.
- Distinct namespaces or overloads.
- Positive and negative fixtures.
- Expected code, severity, message fields, and source span.

### Diagnostic Stability Tests

Verify codes stay stable across releases. Message prose may improve, while codes and key metadata preserve contracts relied upon by external tooling.

### Version Matrix Tests

Run identical source across:
- Older language versions.
- Current language versions.
- Upcoming target versions.
- Runtimes with and without compatibility modes.
- Matching plugin/schema versions.

### Auto-Fix Tests

For each fix:
1. Run the analyzer to collect diagnostics.
2. Apply the fix.
3. Reparse the source.
4. Compare semantics or test outputs.
5. Re-run the fix to verify idempotency.
6. Check comments, formatting, and encoding against contracts.

### Suppression Tests

Verify:
- Suppressions match only the specified code.
- Scopes apply accurately.
- Expirations trigger properly.
- Reasons are enforced where required by policy.
- Non-suppressible warnings still fire.
- Unused suppressions are reported.

### CLI/CI Tests

Test exit codes, JSON/SARIF schemas, severity thresholds, baselines, fail-on-new-warning, and output determinism.

### Integration Tests

Run the migration analyzer through host applications or language servers to verify configuration, source resolution, plugin registries, and document version propagation.

### Migration Readiness Tests

On large project fixtures, test warning aggregation by module, owner, and target version. Verify warnings are not double-counted when shared source is imported multiple times.

## Common Design Mistakes

### Warnings Without Version Specifics

Messages saying "will be removed" prevent users from planning. State the deprecation start version and announced removal version.

### Using Message Text as Diagnostic Identity

Tooling keyed on prose breaks when wording is refined or localized. Use stable diagnostic codes and structured metadata.

### Triggering Warnings via String Search

Searching function names in raw text falsely hits comments, strings, or unrelated namespaces. Resolve ASTs and semantic symbols wherever possible.

### Conflating Source Version with Runtime Version

A construct valid in an older language version gets falsely flagged if the analyzer only checks the current runtime. Implement version-aware analysis.

### Warnings Without Next Steps

Users learn something is wrong without knowing how to fix it. Provide replacements, migration guides, or state that manual intervention is required.

### Auto-Fixes That Break Semantics

Renaming an API might drop arguments or alter evaluation order. Auto-fix only when safety is proven.

### Unbounded Suppressions

Warnings get buried permanently and migrations never finish. Enforce reasons, owners, expirations, and suppression reporting.

### Failing CI on Historical Warnings

Failing immediately on all legacy warnings creates overwhelming noise. Use reviewed baselines and fail-on-new-warning alongside deadlines for critical warnings.

### Ignoring Active Workflows

Source migration may succeed while running process instances still depend on legacy states or event formats. Report and plan persisted state migrations.

### Unversioned Migration Catalogs

Unversioned rule changes cause diverging reports between developer machines and CI. Pin catalog versions and record them in diagnostics.

### Not Measuring False Positives

Inaccurate warnings erode trust in all diagnostics. Track user feedback and maintain positive/negative fixtures.

### Mutating Files During Check Commands

A check command inadvertently edits the repository. Separate analyze, preview, and apply into distinct operations.

## Process for Designing and Implementing Migration Warnings

A practical workflow follows these steps:

1. **Identify the change:** describe the construct, API, schema, or behavior being replaced.
2. **Define version policy:** starting warning version, migration target, and removal version.
3. **Classify impact:** syntax, type, API, data, artifact, runtime, security, or workflow state.
4. **Author migration rules:** stable code, pattern, severity, message, replacement, and owner.
5. **Build the analyzer:** use AST/semantic models and version context rather than ad-hoc string searches.
6. **Assign confidence:** certain, probable, or informational when dynamic dependencies exist.
7. **Write migration guides:** before/after examples, prerequisites, manual steps, and rollback.
8. **Implement quick fixes:** strictly for semantics-preserving transformations; support preview and dry run.
9. **Design suppressions:** scope, reason, owner, expiry, and non-suppressible rules.
10. **Integrate IDE/CLI:** diagnostics, code actions, JSON/SARIF, and target versions.
11. **Establish CI policies:** baselines, fail-on-new-warning, severity thresholds, and release gates.
12. **Verify long-lived data:** artifacts, persisted schemas, and active workflow instances.
13. **Measure readiness:** usage metrics, warning trends, suppressions, and migration completion.
14. **Test thoroughly:** positive/negative fixtures, version matrices, auto-fixes, suppressions, CLI, and host integrations.
15. **Track removal:** retire constructs strictly per published support policies and confirmed migration paths.

Every warning needs an explicit contract covering code, category, severity, source span, version context, replacement, removal policy, and suppression policy. That alignment ensures compilers, IDEs, CLIs, CI, and migration tools communicate a unified message.

## Conclusion

Migration warnings alert users to source, APIs, schemas, artifacts, or behaviors that must adapt when a DSL and its ecosystem advance to newer versions. Effective warnings pinpoint the affected construct, rationale, version boundaries, replacements, and verification steps.

Systems should rely on stable diagnostic codes, version-aware analysis, AST/semantic resolution, and versioned migration catalogs. Auto-fixes must preserve semantics and provide previews; suppressions require reasons, owners, and expiration dates; and CI should pair reviewed baselines with fail-on-new-warning enforcement. Changes touching persisted data, compiled artifacts, or active workflow instances require dedicated handling beyond source edits alone.

When migration warnings are integrated across compilers, language servers, CLIs, and release pipelines, users can address changes incrementally well ahead of feature removal. Controlled telemetry, compatibility testing, and migration reports give maintainers clear readiness signals, suppress false positives, and ship new releases without blindsiding users.
