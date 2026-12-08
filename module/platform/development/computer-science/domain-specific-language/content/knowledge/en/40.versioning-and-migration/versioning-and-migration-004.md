# Deprecation Markers

In Domain-Specific Language (DSL) versioning and migration management, a **deprecation marker** is metadata or syntax attached to an element to announce that it remains recognized during a transition period but is no longer recommended for use. The marked element can be a keyword, directive, field, option, type, function, annotation, API, event, schema field, or configuration form. The goal is to inform users that the current option will be replaced, why the change is needed, how to move to the new alternative, and the planned removal timeline.

For example, a deployment DSL might previously have used an old option:

~~~text
service billing {
    replicas = 2
    legacyHealthCheck = true
}
~~~

In a new DSL version, `legacyHealthCheck` may be replaced by `healthProbe`. Instead of immediately deleting the old option and breaking every existing project, the compiler can continue accepting it while emitting a deprecation diagnostic showing the location, explaining the replacement, and linking to a migration guide.

~~~text
service billing {
    replicas = 2
    healthProbe = {
        path = "/health"
        interval = 10 seconds
    }
}
~~~

Deprecation markers are part of the DSL's evolution contract. They create a transition window for users, development teams, and integrated systems to update incrementally. A sound deprecation policy states the scope, reason, replacement, version where warnings begin, target removal version, severity, and how warnings may be suppressed or handled where permitted. A marker that merely says "obsolete" without showing how to migrate fails to reduce migration cost.

## 1. What Is Deprecation?

Deprecation is a state in which a feature remains present for compatibility over a period of time but is announced as discouraged for new development. It signals the direction of DSL evolution without forcing every consumer to upgrade instantaneously.

### 1.1. Deprecated vs. Removed

Deprecated means the feature is still supported under current policy while users are advised to switch to an alternative. Removed means the feature is no longer accepted by the parser, compiler, or runtime. Documentation and diagnostics must keep these two states distinct.

### 1.2. Deprecated vs. Obsolete

Obsolete is often used synonymously in general prose, though a DSL may define distinct semantics for it. If both states exist, clearly document differences in warning level, support, and removal timing.

### 1.3. Deprecated vs. Experimental

Experimental denotes an early-stage feature subject to change. Deprecated denotes a feature with existing users that is being replaced or phased out. An experimental feature may never become stable; a deprecated feature generally requires a transition plan for current consumers.

### 1.4. Deprecation Is a Process

A lifecycle typically spans stable, deprecated, sunset or removal-planned, removed, and optionally archived in documentation. Milestones should be tied to verifiable versions or dates.

### 1.5. Compatibility Goal

Deprecation prevents abrupt breaking changes, enables per-project migration, and lets maintainers measure usage before removing legacy features.

## 2. Why Do DSLs Need Deprecation Markers?

DSLs are often contracts stored in repositories, generated automatically, or shared across multiple teams. A single syntax change can affect hundreds of projects and pipelines.

### 2.1. Controlled Language Evolution

DSLs must refine confusing syntax, fix flawed semantics, or eliminate redundant features. Deprecation provides a transition period before changes take effect.

### 2.2. Replacing Legacy APIs or Configurations

A directive may be superseded by a clearer structure. Markers show users how to transition and prevent new configurations from adopting legacy patterns.

### 2.3. Fixing Unsafe Semantics

An old option may have unsafe defaults or ambiguous behavior. Deprecation promotes safer alternatives before forcing every consumer to upgrade.

### 2.4. Standardizing Declarations

A DSL may consolidate several equivalent notations into one canonical syntax. Markers unify source gradually without requiring simultaneous edits across all projects.

### 2.5. Reducing Support Overhead

Diagnostics that include replacements and migration guides help users self-remediate, reducing repeated questions and misunderstanding errors.

### 2.6. Managing External Dependencies

A DSL may wrap a package, provider, or protocol nearing end-of-life. Deprecation markers identify which configurations must move before the dependency is dropped.

### 2.7. Measuring Removal Readiness

Compilers or telemetry can count how often a marker triggers. These metrics inform whether to proceed with removal in the next major version or extend the window.

## 3. Elements That Can Be Marked

Deprecation applies beyond keywords. Any element forming a user-facing contract may need a lifecycle.

| Element | Example | Impact scope |
|---|---|---|
| Keyword | `old-service` | Source syntax |
| Directive | `legacyHealthCheck` | Configuration |
| Field | `retryCount` | Schema/model |
| Option | `enableCompatMode` | Runtime behavior |
| Type | `OldIdentifier` | Type system |
| Function | `resolveLegacyName` | Expression API |
| Annotation | `@OldMapping` | Metadata |
| Module/API | `v1 adapter` | Integration |
| Event/schema field | `customerName` | Message contract |
| Plugin/provider | `oldCloudProvider` | Build/deploy |
| CLI flag | `--legacy-mode` | Developer tooling |
| Environment variable | `OLD_ENDPOINT` | Runtime configuration |
| Generated API | `OldClient` | Code generation |

### 3.1. Source Syntax

Legacy keywords, directives, or shorthands can keep parsing while emitting warnings on the corresponding source span.

### 3.2. Schema Fields

Old fields can be retained to read existing config files. The parser can map old fields to new fields in a compatibility layer.

### 3.3. Semantic APIs

Functions or types referenced in expressions can be marked so IDEs and compilers surface replacements.

### 3.4. Generated APIs

Generators can keep emitting legacy methods temporarily with the target language's deprecation annotation while generating the new methods alongside them.

### 3.5. CLI and Build Options

Legacy flags may remain accepted for a version to avoid breaking automation scripts. Tools should report the replacement flag and planned removal version.

### 3.6. Integration Contracts

Event fields, endpoints, plugin capabilities, or provider configs can be marked so consumers know the migration deadline.

## 4. Element Lifecycle

A DSL should define an explicit lifecycle so users understand the current state and next step.

~~~mermaid
stateDiagram-v2
    [*] --> Experimental
    Experimental --> Stable: API committed
    Stable --> Deprecated: Replacement or removal reason defined
    Deprecated --> RemovalPlanned: Removal milestone announced
    RemovalPlanned --> Removed: Removal version reached
    Removed --> [*]
~~~

### 4.1. Experimental

The feature is under evaluation, subject to change, and carries no long-term compatibility guarantee. Never use `experimental` as a deprecation state.

### 4.2. Stable

The feature is supported under the compatibility policy. Breaking changes must follow the versioning process.

### 4.3. Deprecated

The feature still works within the published scope but is no longer recommended. Diagnostics should indicate the replacement or explain why none exists.

### 4.4. Removal Planned

Maintainers have announced the removal version or date. This stage helps users schedule upgrades.

### 4.5. Removed

The parser or runtime no longer accepts the feature. If a user still declares it, the tool should emit a helpful error when old syntax can be recognized.

### 4.6. Archived

Some systems retain documentation or migration notes for removed features. Archived does not mean the runtime still supports them.

### 4.7. Status Can Vary by Version

A feature may be stable in DSL 2.x, deprecated as of 3.0, and removed in 4.0. Lifecycle metadata should bind to version ranges rather than a single boolean `deprecated` flag.

## 5. Deprecation Marker Metadata

Useful markers carry enough detail for compilers, IDEs, documentation, and migration tools.

A metadata model may include:

- Element identity: name, namespace, and element kind.
- Deprecated since: version when marking started.
- Removal target: planned version or sunset milestone.
- Message: concise reason.
- Replacement: substitute element.
- Migration guide: documentation or conversion instructions.
- Severity: warning level.
- Scope: source, schema, runtime, CLI, or generated API.
- Owner: responsible team.
- Compatibility behavior: transition handling.
- Exception policy: conditions permitting continued use.

### 5.1. Deprecated Since

The version where diagnostics begin must be documented. Users can determine when the warning appeared and why older builds did not report it.

### 5.2. Removal Target

The removal milestone can be a specific version, such as `5.0`, or a sunset date. Avoid publishing ungrounded or unmaintained targets.

### 5.3. Replacement

The replacement should name the new identifier or construct. If multiple steps are required, link to the migration guide.

### 5.4. Reason

The reason should explain the issue: ambiguous syntax, unsafe API, duplicate functionality, end-of-life dependency, or outdated semantics.

### 5.5. Severity

Warning can serve as the default; high-risk features may emit errors in strict mode or in versions close to removal. Severity must have stable semantics.

### 5.6. Owner

An owner helps users contact the right team when the replacement does not cover a specialized use case.

## 6. Marker Declaration Syntax in DSLs

Deprecation metadata can be expressed in multiple ways depending on whether the DSL uses annotations, schema metadata, or a central registry.

### 6.1. Annotations on Declarations

~~~text
@deprecated(
    since = "3.2",
    replacement = "healthProbe",
    message = "Use healthProbe to declare health checks."
)
option legacyHealthCheck: Boolean
~~~

Annotations attach markers directly to declarations so the compiler can read them into the semantic model.

### 6.2. Metadata in Schemas

~~~yaml
fields:
  legacyHealthCheck:
    type: boolean
    deprecated:
      since: "3.2"
      replacement: "healthProbe"
      message: "Use healthProbe instead."
~~~

This suits DSLs with external schema definitions.

### 6.3. Central Registry

A registry can store deprecation metadata by element ID. This helps manage multiple versions and targets but requires keeping the registry synchronized with the compiler.

### 6.4. Version Compatibility Directives

~~~text
compatibility {
    acceptDeprecated = true
    warningsAsErrors = false
}
~~~

This directive illustrates project-level policy. It should not erase metadata or hide deprecations from reports.

### 6.5. Markers on Generated APIs

~~~java
@Deprecated(since = "3.2", forRemoval = true)
public boolean legacyHealthCheck() {
    return healthProbeEnabled();
}
~~~

Generators can propagate DSL deprecation metadata into the target language if semantics are compatible.

### 6.6. Separating Syntax from Metadata

Source marker syntax is one representation. Lifecycle metadata can be stored in an intermediate model shared across backends and tools.

## 7. Diagnostics for Deprecated Elements

Diagnostics are how users discover they are using a marked element.

### 7.1. Source Location

Diagnostics should point to the identifier or relevant declaration rather than line 1 of the file.

### 7.2. Actionable Messages

Good messages include element name, status, reason, replacement, and planned removal milestone if announced.

Example:

~~~text
warning DSL-DP001:
  'legacyHealthCheck' is deprecated since DSL 3.2.
  Use 'healthProbe' instead.
  It is scheduled for removal in DSL 5.0.
  See migration guide: /migration/health-probe
~~~

### 7.3. Stable Diagnostic Codes

Codes like `DSL-DP001` allow IDEs, CI, and suppression configs to match diagnostics without depending on message wording.

### 7.4. Severity

Warnings suit the transition period. Strict mode can promote warnings to errors to stop new source from adopting legacy APIs.

### 7.5. Replacement Hints

IDEs can offer quick fixes or code actions. Hints should derive from verified migration rules rather than guessing from names alone.

### 7.6. Avoiding Duplicate Diagnostics

A declaration referenced in many places can emit many diagnostics. Tools should choose an appropriate reporting strategy: at the declaration, at each use site, or grouped across both.

### 7.7. Do Not Obscure Other Errors

Deprecation warnings must not hide real syntax or type errors. The diagnostic engine should categorize and prioritize blocking errors clearly.

## 8. Deprecation Policy and Severity

Policies define severity, transition duration, and usage conditions.

### 8.1. Default Warnings

When an element is first deprecated, compilers typically emit warnings while allowing builds to succeed. This allows migration without immediately breaking pipelines.

### 8.2. Warnings as Errors

Projects can enable treating warnings as errors. This prevents introducing new legacy usages in repositories ready to transition.

### 8.3. Strict Mode

Strict mode can reject deprecated features or permit them only within configured compatibility scopes. Distinguish strict validation from global removal.

### 8.4. Security Deprecations

If an option has unsafe behavior, policy may shorten the transition window or error immediately in production environments. Reasons and impact must be publicized.

### 8.5. No Replacement

Not every feature has a direct replacement. Diagnostics must explain whether the feature was dropped because it was unnecessary, unsafe, or unmaintainable.

### 8.6. Exceptions

Some consumers may need legacy features longer. Exceptions must specify scope, owner, reason, and expiration; never create indefinite suppressions.

### 8.7. Consistent Policies

Modules within the same DSL should use consistent classifications and diagnostic codes so users do not need to learn different rules per plugin.

## 9. Transition Timeline Rules

The window from deprecation to removal must give users enough time to upgrade and test.

### 9.1. By Semantic Version

A policy may deprecate in a minor release and remove in the next major release. However, the DSL must publish its concrete compatibility policy.

### 9.2. By Sunset Date

APIs or integration services may use sunset dates because consumers do not always upgrade in lockstep with compiler versions.

### 9.3. By Usage Level

Telemetry can indicate adoption levels, provided data is collected lawfully, transparently, and without sensitive contents.

### 9.4. Avoid Arbitrary Milestone Shifts

If a removal target changes, update release notes and migration guides. Repeatedly pushing dates back erodes user trust.

### 9.5. Old and New Consumers

During transitions, producers and consumers may run different versions. Compatibility layers must support published version combinations.

### 9.6. LTS Support

Some DSLs maintain Long-Term Support releases. Deprecated features may remain longer in LTS branches while mainline branches proceed toward removal.

### 9.7. End of Support

Removal from the DSL and end of support for the underlying runtime/provider are two milestones that may differ. Documentation must clarify if the compiler still accepts syntax whose backing service is no longer supported.

## 10. Replacement and Migration Guidance

Markers are most effective when users know what action to take next.

### 10.1. Direct Replacements

If `oldOption` maps one-to-one to `newOption`, metadata can supply the replacement identifier and a quick fix.

### 10.2. Structured Replacements

A boolean field may be replaced by a multi-field object. Migration must translate semantics, not merely rename identifiers.

### 10.3. Context-Dependent Replacements

One legacy API may map to two different new APIs depending on usage context. A single universal quick fix cannot cover every case.

### 10.4. Migration Guides

Guides should describe rationale, before/after examples, semantic shifts, prerequisites, non-automatable cases, and verification steps.

### 10.5. Migration Example

~~~text
# Legacy syntax
service api {
    legacyHealthCheck = true
}

# New syntax
service api {
    healthProbe {
        path = "/health"
        interval = 10 seconds
    }
}
~~~

### 10.6. Behavior Mapping

If the old option has different defaults or behavior from the new option, migration must show how to preserve behavior. Changing syntax alone can alter operations.

### 10.7. Manual Steps

Some migrations require provisioning resources, rotating credentials, updating endpoints, or adjusting deployments. Guides must call out steps that cannot be automated.

### 10.8. Verification

After migration, run parsers, validators, tests, and plan previews. Users need clear ways to verify behavioral equivalence or accept intentional changes.

## 11. Automatic Migration and Code Actions

Tools can automate straightforward cases.

### 11.1. Quick Fixes

IDEs can offer actions converting old identifiers to new ones when the mapping is unambiguous.

### 11.2. Rewrite Rules

Migration tools can define old patterns and new replacements along with applicability conditions.

~~~text
rewrite {
    match: legacyHealthCheck == true
    replace: healthProbe.enabled = true
}
~~~

### 11.3. AST-Based Migration

Modify ASTs or syntax trees carrying source spans rather than running full-text search/replace. This lowers the risk of altering comments, string literals, or unrelated identifiers.

### 11.4. Semantic Migration

When changes depend on types, scopes, or context, migration tools should use the semantic model to pinpoint targets accurately.

### 11.5. Idempotent Migration

Running a migration repeatedly should not keep modifying already migrated source. Tools must recognize source that has already been converted.

### 11.6. Diff Previews

Show diffs before writing files. Users can review changes and reject inappropriate edits.

### 11.7. Backup and Rollback

Migration tools should rely on version control diffs or policy-compliant backups. If migration introduces errors, users need easy recovery.

### 11.8. Partial Migration

Tools can convert clear-cut cases and flag complex cases for manual action. Never claim migration is complete while unresolved legacy usages remain.

## 12. Deprecation in Parsers and Compilers

Compilers must detect deprecated elements at the appropriate stage and emit diagnostics without breaking semantics during the transition window.

### 12.1. Parser Compatibility

Parsers can continue accepting legacy syntax. AST nodes can preserve source spans and element identities so semantic analyzers emit warnings.

### 12.2. Semantic Resolution

Deprecation may only be determinable after symbol resolution. An identifier sharing a name in another namespace is not necessarily the deprecated API.

### 12.3. Type Checkers

Deprecated types or functions can be flagged in symbol metadata. When expressions reference them, the type checker or diagnostic pass emits warnings.

### 12.4. Lowering

The compiler can lower legacy syntax into the same IR as the new syntax, keeping behavior consistent during transitions.

### 12.5. Error Recovery

Once an element is removed, the parser can emit specialized diagnostics if it recognizes the old syntax rather than silently skipping the declaration.

### 12.6. Version Gates

Parsers or semantic analyzers must know the DSL language version. The same token may be valid in an older version, deprecated in an intermediate version, and an error in a newer version.

### 12.7. Compiler Plugins

Plugins can attach deprecation metadata to their declarations. The compiler must track which plugin owns an element and how to render source locations.

### 12.8. Generated Code

If a deprecated DSL feature lowers to newer code, the compiler can emit warnings on the DSL source without necessarily emitting warnings on generated code, avoiding confusing duplicate diagnostics.

## 13. Deprecation and DSL Versioning

Deprecation must align with language and tooling versioning policies.

### 13.1. Language Version

DSL files can declare a version or inherit a project-configured version. The compiler uses this to decide which features are stable, deprecated, or removed.

### 13.2. Compiler Version

A newer compiler may support multiple language versions. Separate the compiler implementation version from the DSL language version.

### 13.3. Semantic Versioning

If a DSL follows SemVer, deprecations typically appear in minor releases and removals as breaking changes in major releases. This is an explicit policy to publish rather than an automatic rule for all DSLs.

### 13.4. Compatibility Mode

Compilers can offer modes to read legacy source. Compatibility modes need explicit version bounds and should not persist indefinitely.

### 13.5. Version Matrix

Documentation can display when elements were introduced, deprecated, and removed per version, helping users plan upgrade steps.

### 13.6. Version Pinning

Projects should pin language versions or compiler toolchains so builds do not shift behavior unexpectedly upon tool upgrades.

### 13.7. Default Language Version

If the compiler defaults to the latest language version automatically, existing projects may encounter new warnings or errors. Raising the default requires planning and communication.

## 14. Deprecation in Schemas and Configurations

Configuration DSLs often accumulate long-lived files. Schema evolution must support reading old configs while encouraging writing new ones.

### 14.1. Deprecated Fields

An old field can be accepted on read while omitted from newly generated output. The parser emits a warning and maps it into the new model.

### 14.2. Deprecated Defaults

An old default can be replaced by a safer one. Changing defaults alters behavior even when users omit the field, requiring explicit migration notes.

### 14.3. Aliases

Schemas can support aliases from old names to new names. Aliases must emit diagnostics so source does not stay on legacy names forever.

### 14.4. Unknown Fields

Once a field is removed, emit an error pointing to the replacement if the compiler still recognizes the old name. Never silently ignore fields that affect semantics.

### 14.5. Configuration Normalization

After reading legacy source, the internal model can normalize to the current schema. Preserve source provenance so diagnostics and formatters point to the right locations.

### 14.6. Read Compatibility vs. Write Compatibility

A tool may read old schemas while writing only new schemas. Separating these capabilities allows migration tools to operate without generating new legacy configs.

### 14.7. Round-Trip Behavior

If a formatter reads an old file and writes it back, decide whether it preserves legacy syntax or upgrades to new syntax. Document and test this behavior explicitly.

## 15. Deprecation of APIs, Plugins, and Generated Code

DSLs often generate or invoke external APIs. Deprecation can propagate across multiple layers.

### 15.1. API Wrappers

If a DSL wraps a deprecated runtime API, markers should state both the DSL replacement and the required runtime dependency version.

### 15.2. Plugin APIs

Plugin authors can deprecate old extension points and provide new ones. The host compiler must warn when plugins or projects use old extensions.

### 15.3. Generated API Annotations

Generators can emit the target language's native annotations, such as Java `@Deprecated`. Verify annotation semantics in the target version.

### 15.4. Compatibility Adapters

Adapters or forwarding methods can keep legacy code running. Adapters need tests confirming equivalent behavior and a removal plan.

### 15.5. Dependency Deprecation

If a package is deprecated upstream, dependency analyzers can surface warnings in build reports. Distinguish upstream deprecations from deprecations authored by the DSL project.

### 15.6. Binary Compatibility

Deleting public methods or classes from generated code can break binary consumers. Run API/ABI compatibility tests before removal.

### 15.7. Plugin Ecosystems

Before removing extension points, notify plugin authors and consider offering compatibility shims or dedicated migration windows.

## 16. Deprecation in Events and Integration Contracts

Event schemas and API contracts often serve independently deployed consumers.

### 16.1. Deprecated Event Fields

Producers can keep emitting old fields alongside new fields during transitions. New consumers switch to new fields before producers drop old ones.

### 16.2. Deprecated Event Types

An old event type may be replaced by a new event with clearer semantics. Provide mappings and an overlap period for consumers to migrate.

### 16.3. Schema Registries

Registries can store deprecation metadata and enforce compatibility policies. Build pipelines can block new consumer dependencies on deprecated fields.

### 16.4. Consumer Inventory

Identify which consumers still read old fields or events. Never delete contracts solely because the producer no longer uses them internally.

### 16.5. Dual Publishing

In some migrations, producers publish old and new events concurrently. Prevent consumers from processing both and causing duplicate side effects.

### 16.6. Sunset Dates

Webhook endpoints or API versions can publish sunset dates. Announce in advance and provide migration instructions to the new endpoint.

### 16.7. Contract Testing

Consumer-driven contract tests help identify consumers still depending on old fields before removal.

## 17. Deprecation in CLI and Automation

CLI flags and environment variables often live inside CI/CD scripts or automation that simple DSL source searches miss.

### 17.1. Deprecated Flags

The CLI can keep accepting legacy flags while printing warnings to `stderr`. Warnings should appear once per invocation or be grouped to avoid noise.

### 17.2. Replacement Flags

Messages should name the new flag and explain how to preserve behavior. If the old flag combined multiple semantics, migration may require several parameters.

### 17.3. Environment Variables

Legacy environment variable names may be supported temporarily. If both old and new variables are set, define precedence and emit a diagnostic.

### 17.4. Script Compatibility

Automation may run non-interactively. Warnings need stable codes and a CI mode to elevate them to errors once teams are ready.

### 17.5. Machine-Readable Output

CLIs can export deprecation findings as JSON or SARIF for CI aggregation and repository tracking.

### 17.6. Shell Completion and Help

Help text and completions should prioritize new options, marking legacy options as deprecated or hiding them from standard suggestions while still accepting them during the compatibility window.

## 18. Suppression and Exception Management

Users cannot always migrate immediately. Suppression enables controlled management of warnings.

### 18.1. Element-Level Suppression

Suppress a specific diagnostic at a declaration or use site. Keep scopes narrow so other warnings are not masked.

### 18.2. File- or Project-Level Suppression

Projects can maintain baselines for legacy usage. Baselines need owners, reasons, and review dates.

### 18.3. Expiring Suppressions

Suppressions with expiration dates or target versions prevent temporary exemptions from becoming permanent.

### 18.4. Never Suppress Security-Critical Removals

For dangerous or prohibited features, suppression must not restore runtime execution in production if policy forbids it.

### 18.5. Suppression Metadata

Record diagnostic code, scope, reason, owner, and expiry. Never silence warnings without an audit trail.

### 18.6. CI Policies

CI can permit an existing baseline while blocking any increase in deprecated usage, steadily shrinking migration debt pull request by pull request.

### 18.7. Reviewing Exceptions

Review exceptions when upgrading major versions or approaching removal targets.

## 19. Tracking Usage and Migration Progress

Maintainers need data to decide whether a deprecation is ready for removal.

### 19.1. Static Usage Scans

Scan repositories for deprecated identifiers, directives, or fields. Static scans catch source usage though they may miss dynamic configs.

### 19.2. Compiler Diagnostics

Compilers report diagnostic counts per project or build. Local CI metrics can be collected without sending source externally.

### 19.3. Runtime Telemetry

Runtimes can record legacy API calls when policy permits. Telemetry must respect privacy, tenant isolation, and data retention rules.

### 19.4. Consumer Inventories

For event/API contracts, catalogs track consumers and active versions. This data is essential before retiring endpoints or fields.

### 19.5. Migration Progress

Dashboards can show migrated project counts, remaining warnings, open exceptions, and responsible owners.

### 19.6. Do Not Rely on Missing Telemetry

Zero observed usage in telemetry does not prove zero consumers exist. Combine repository scans, contract registries, support channels, and formal notices.

### 19.7. Removal Readiness

Criteria may include zero internal usage, key consumers migrated, stable replacement, ready migration tools, and elapsed support window.

## 20. Process for Deprecating a Feature

A structured process standardizes marking, communication, and removal.

### 20.1. Identify Rationale

Document problems with the legacy feature and benefits of the replacement. Distinguish convenience improvements from urgent security or correctness issues.

### 20.2. Design the Replacement

Ensure the replacement has clear semantics, documentation, and tests. Avoid deprecating an old API before an actionable alternative exists unless urgent.

### 20.3. Assess Impact

Locate internal usages, public consumers, plugins, generated code, examples, tutorials, and automation. Scope the breaking change.

### 20.4. Add Metadata and Diagnostics

Annotate declarations, define diagnostic codes, messages, replacements, and version targets. Test that warnings highlight exact source spans.

### 20.5. Provide Migration Tooling

Where feasible, provide quick fixes or migration commands. For complex migrations, supply step-by-step guides and examples.

### 20.6. Announce Changes

Update release notes, migration guides, API references, and the deprecation catalog alongside the release.

### 20.7. Monitor Usage

Collect appropriate metrics and address consumer feedback. If the replacement proves insufficient, adjust the schedule publicly.

### 20.8. Verify Removal Readiness

Confirm compatibility, tests, consumer inventories, and support commitments before deletion.

### 20.9. Remove and Clean Up Adapters

Remove parser branches, compatibility shims, legacy test fixtures, and outdated docs as planned. Retain historical migration notes.

## 21. Migration Tools and Codemods

A codemod transforms source according to structured rules.

### 21.1. Pattern Matching

Codemods match legacy AST patterns and substitute new patterns. Patterns must be specific enough to avoid false rewrites.

### 21.2. Semantic Rewrites

When replacements depend on types or symbol resolution, codemods require the semantic model rather than syntax parsing alone.

### 21.3. Batch Migration

Can run across entire workspaces or repositories. Tools should report modified file counts, skipped cases, and reasons.

### 21.4. Dry Run

Dry runs display diffs without writing files—an essential step prior to bulk migrations.

### 21.5. Partial Success

Codemods can transform safe cases while leaving `TODO` markers for complex cases. Reports must clearly list unconverted usages.

### 21.6. Idempotency

Running a codemod a second time must not alter already migrated source.

### 21.7. Versioned Rules

Migration rules should bind to source and target versions so multi-major-release upgrade chains apply sequentially.

### 21.8. Validation After Rewrite

After running a codemod, parse, type-check, and run tests on the new source. Textually successful migrations do not guarantee semantic correctness.

## 22. Backward Compatibility and Compatibility Layers

Compatibility layers keep legacy consumers operating during transition periods.

### 22.1. Parser Aliases

The parser accepts old names and maps them to the new model. Warnings remind users that aliases are temporary.

### 22.2. Forwarding APIs

Legacy methods can delegate to new methods. Verify that parameters, defaults, and exception semantics remain equivalent.

### 22.3. Adapters

Adapters translate legacy objects or configs to new contracts. Isolate adapters so usage is easy to track and remove.

### 22.4. Dual Read

A service can read both old and new schemas during migration. Define precedence when both fields are present.

### 22.5. Dual Write

Writing both old and new fields supports un-upgraded consumers, though the values risk diverging. Establish a single source of truth and synchronization rules.

### 22.6. Compatibility Costs

Every adapter increases code, tests, and maintenance surface. Set removal dates so compatibility layers do not live forever.

### 22.7. Compatibility Test Matrix

Test supported combinations of producer, consumer, and compiler versions. Never claim broader compatibility than verified.

## 23. Documentation and Deprecation Communication

Deprecation works only if users know about it and understand how to act.

### 23.1. API Reference

API reference pages must clearly mark status, deprecated version, replacement, and removal target.

### 23.2. Migration Guides

Guides should provide before/after examples, semantic changes, manual steps, and post-migration verification instructions.

### 23.3. Release Notes

Release notes must list newly deprecated elements, rationale, affected parties, and planned removal milestones.

### 23.4. Deprecation Catalog

A centralized catalog helps search all deprecated elements by version, module, owner, and replacement.

### 23.5. IDE Support

Hover info, completions, quick fixes, and diagnostic panels surface warnings directly in the developer's workflow.

### 23.6. CI Reports

CI can aggregate warnings by repository and open issues or reports for owners. Avoid flooding every build with excessive noise.

### 23.7. Communication Timelines

For major changes, announce early in roadmaps or release candidates so consumers have time to test.

## 24. Testing Deprecation Markers

Markers are compiler and tooling behavior and must be tested accordingly.

### 24.1. Diagnostic Presence

Using a deprecated element must emit a diagnostic with the expected code, severity, and source span.

### 24.2. Non-Deprecated Usage

The replacement element must not emit the legacy warning. This prevents markers from leaking onto other declarations.

### 24.3. Version Boundaries

Test behavior in the pre-deprecation version, the deprecation version, and the removal version.

### 24.4. Replacement Hints

Verify that replacement identifiers, guide links, and migration hints are accurate.

### 24.5. Suppression Scopes

Verify that suppressions apply strictly to the specified diagnostic and expire according to policy.

### 24.6. Strict Mode

Verify that warnings elevate to errors under strict policy and that compatibility modes apply within their intended scope.

### 24.7. Migration Tests

Run codemods on old fixtures, compare output, and verify idempotency alongside post-migration parsing and type checking.

### 24.8. Compatibility Tests

Verify that legacy source still works in supported versions and fails properly in versions where it is removed.

### 24.9. Generated API Tests

Verify that deprecation annotations or metadata propagate into generated code in the target language.

### 24.10. Documentation Consistency

Verify that catalogs, release notes, and API metadata agree on `since`, `replacement`, and removal targets.

## 25. End-to-End Example: Replacing a Legacy Deployment Directive

Suppose a DSL has an old timeout directive:

~~~text
service reportApi {
    requestTimeout = 30 seconds
}
~~~

The new design groups timeouts by operation:

~~~text
service reportApi {
    timeouts {
        request = 30 seconds
        connect = 5 seconds
        read = 20 seconds
    }
}
~~~

### 25.1. Marking the Old Directive

~~~text
@deprecated(
    since = "2.6",
    replacement = "timeouts.request",
    removal = "4.0",
    message = "Use timeouts.request to distinguish timeout types."
)
option requestTimeout: Duration
~~~

### 25.2. Preserving Behavior in the Compatibility Layer

In DSL 2.6 and 3.x, the compiler can map `requestTimeout` to `timeouts.request` if the user has not declared the new value.

### 25.3. Handling When Both Are Declared

If both `requestTimeout` and `timeouts.request` appear, the compiler must emit a conflict diagnostic or follow a published precedence rule. Never silently pick one value.

### 25.4. Migration Command

A migration tool can convert the old directive into the new block while preserving the duration. If source contains dynamic expressions or per-environment overrides, the tool may require manual review.

### 25.5. Verifying Equivalence

Run plan previews before and after migration to verify identical effective timeouts. If new semantics add connect/read timeouts, only the request timeout carries over and the new fields are configured as needed.

### 25.6. Removal

In DSL 4.0, the parser rejects `requestTimeout` with a diagnostic pointing to `timeouts.request`. Compatibility aliases are deleted once the support window closes.

## 26. End-to-End Example: Deprecating an Event Schema Field

Suppose `CustomerRegistered` previously had a `name` field that must be split into `givenName` and `familyName`.

~~~text
event CustomerRegistered version 1 {
    data {
        customerId: UUID
        name: String
    }
}
~~~

New schema:

~~~text
event CustomerRegistered version 2 {
    data {
        customerId: UUID
        givenName: String
        familyName: String
    }
}
~~~

### 26.1. Marking the Old Field

The schema registry marks `name` deprecated and lists the replacement fields. Consumers see warnings during contract validation.

### 26.2. Dual Representation

During the transition, producers can emit both `name` and the two new fields if mapping is unambiguous. If `name` cannot be split reliably, apply a data policy instead of guessing.

### 26.3. Consumer Migration

Consumers move to `givenName` and `familyName`, then update contract tests so they no longer depend on `name`.

### 26.4. Usage Inventory

The registry or consumer inventory identifies consumers still reading the old field. Never remove a field solely because the producer stopped using it internally.

### 26.5. Removal

Once consumers have migrated and the support window closes, a new schema version can drop `name`. Consumers on legacy schema versions remain governed by retention and compatibility policies.

## 27. Common Mistakes

### 27.1. Marking Without a Replacement

Users learn the old feature is discouraged without knowing what to adopt instead. If no replacement exists, explain why and list architectural alternatives if any.

### 27.2. Omitting the Removal Target

Warnings without timelines leave users unsure how to prioritize migration. If no version is set yet, state explicitly that the removal milestone is unannounced.

### 27.3. Removing Too Early

Consumers may lack time to upgrade, especially when contracts cross organizational boundaries. Account for dependencies and support windows.

### 27.4. Keeping Deprecated Features Indefinitely

Compatibility layers increase cost and API surface complexity. Assign owners and removal criteria.

### 27.5. String-Only Quick Fixes

Text replacement can corrupt comments, literals, or unrelated identifiers. Use ASTs and semantic information.

### 27.6. Failing to Preserve Behavior

Replacements may carry different defaults or semantics. Migration must verify behavior rather than merely making source compile.

### 27.7. Excessive Warning Noise

Emitting warnings on every reference can overwhelm users. Proper grouping and severity keep focus on actionable steps.

### 27.8. Unbounded Suppressions

Permanent suppressions hide technical debt and stall removal. Require expiry dates, owners, and reviews.

### 27.9. Ignoring External Consumers

Event fields or APIs may still have external consumers even when internal repositories show zero references. Maintain catalogs and consumer inventories.

### 27.10. Skipping Version Boundary Tests

A feature might accidentally be removed in a minor release or remain accepted past its removal milestone. Test matrices catch lifecycle bugs.

### 27.11. Letting Documentation Drift

The compiler emits warnings while API reference pages still recommend the old feature. Docs and metadata must ship in sync.

### 27.12. Changing Meaning Without Changing Version

Keeping names and types while altering semantics can slip past consumers undetected. Contract changes require new versions or new elements.

## 28. Deprecation Design Principles for DSLs

A sound deprecation policy is clear, actionable, and verifiable.

### 28.1. Complete Marker Metadata

Record `deprecated since`, reason, replacement, removal target, owner, and migration guide.

### 28.2. Separate Deprecated from Removed

Maintain distinct semantics for the transition phase and the unsupported phase. Version gates must be tested.

### 28.3. Actionable Diagnostics

Provide source spans, stable diagnostic codes, severities, and next steps. Avoid warnings that merely say "deprecated".

### 28.4. Ready Replacements

Ensure replacements have documented contracts and tests before asking consumers to migrate, except in urgent security situations.

### 28.5. Controlled Migrations

Use AST rewrites, semantic migrations, diff previews, idempotency, and post-migration validation.

### 28.6. Time-Bounded Compatibility

Adapters, aliases, and dual-read/write mechanisms require owners, version scopes, and removal plans.

### 28.7. Consumer Management

Track usage across source, plugins, APIs, events, and automation. Never treat missing telemetry as proof of zero consumers.

### 28.8. Suppression Policies

Allow exceptions with rationale, owner, and expiration. Never let suppressions bypass security-critical removals.

### 28.9. Synchronize Tools and Docs

Compilers, IDEs, CLIs, schema registries, migration tools, and API docs must share metadata to avoid contradictions.

### 28.10. Test the Lifecycle

Test stable/deprecated/removed states across version boundaries, compatibility modes, warning-as-error settings, and migration outputs.

### 28.11. Communicate Changes

Announce in release notes, migration guides, and the deprecation catalog early enough for consumers to plan.

### 28.12. Responsible Removal

Remove only after replacements stabilize, support windows close, key consumers migrate, and compatibility policies are satisfied.

## 29. Key Terms to Remember

| Term | Meaning |
|---|---|
| Deprecation | State in which a feature is no longer recommended but remains supported during a transition window |
| Deprecation Marker | Metadata or annotation flagging an element as deprecated |
| Deprecated Since | Version where deprecation marking begins |
| Removal Target | Planned version or milestone for removal |
| Replacement | Recommended substitute element or syntax |
| Sunset Date | End-of-support date for an API or integration |
| Compatibility Layer | Translation layer keeping legacy consumers operational |
| Migration Guide | Documentation guiding users to the new usage |
| Codemod | Tool automating structured source transformations |
| Quick Fix | Automated repair action surfaced in an IDE |
| AST Rewrite | Source transformation performed via syntax trees |
| Warning as Error | Policy elevating warnings to build errors |
| Strict Mode | Mode enforcing strict policies on deprecated usage |
| Suppression | Mechanism hiding or exempting a diagnostic within a defined scope |
| Deprecation Catalog | Central registry of deprecated elements |
| Consumer Inventory | List of systems or projects relying on a contract |
| Schema Evolution | Process of changing schemas over time |
| Backward Compatibility | Newer consumers can still read or use older contracts |
| Forward Compatibility | Older consumers can still handle newer contracts within supported bounds |
| Dual Read | Reading both old and new schemas or fields concurrently |
| Dual Write | Writing both old and new representations during transitions |
| Semantic Versioning | Versioning convention signaling compatibility impact |
| Version Gate | Rule toggling features based on language or tool version |
| Removal | Stage where a feature is no longer accepted |
| Experimental | Trial feature without stability guarantees |
| API/ABI Compatibility | Compatibility at the source or binary interface level |
| Migration Verification | Validating source and behavior after conversion |

Deprecation markers let a DSL evolve while giving users time to transition. Valuable markers precisely identify the element, starting version, reason, replacement, and removal milestone; compilers and IDEs emit located diagnostics with actionable guidance. When combined with time-bounded compatibility layers, AST-based migration tools, consumer inventories, version-boundary tests, and synchronized documentation, maintainers can retire legacy syntax or APIs predictably while reducing the risk of breaking running projects.
