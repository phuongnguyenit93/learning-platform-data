# Changelog for DSL Projects

A DSL (*Domain-Specific Language*) project typically evolves over time. The development team may add new syntax, adjust operator semantics, introduce built-in functions, change the compiler, update the runtime, or revise integration APIs. Every change can impact DSL authors, applications embedding the runtime, and surrounding tools.

A **changelog** is an organized record of notable changes across versions of a product. For a DSL, a changelog tells users what was added, fixed, removed, or changed in behavior; helps developers assess upgrade impact; and provides a searchable history when investigating bugs or reproducing historical results.

A changelog is not just a commit list. Commits describe engineering activity at a technical level, whereas a changelog explains changes in terms of impact on users of the language and ecosystem. A line like "refactor evaluator" is far less helpful than "Decimal division now applies half-even rounding mode; results of some expressions may differ in the final digit".

For example, a DSL changelog entry might read:

```markdown
## [2.4.0] - 2026-11-15

### Added
- Added the null-coalescing operator to supply a fallback value when an expression lacks data.

### Changed
- The compiler now type-checks named arguments prior to bytecode generation.

### Fixed
- Fixed a short-circuit bug where the right-hand side of OR was occasionally still evaluated.

### Deprecated
- Marked the `legacyDate()` built-in as deprecated; use `dateFromParts()` in new programs.
```

This changelog entry states the version, release date, change categories, and impact clearly enough for users to decide whether they need to update or adjust their programs.

## 1. Why Does a DSL Project Need a Changelog?

A DSL is a contract between program authors and the runtime. Changes in grammar, the type system, or evaluation semantics can prevent old programs from parsing, alter compilation, or change return values.

A changelog helps:

- Users learn which syntax or built-ins are newly available.
- Developers spot changes that may break compatibility.
- Operations teams know which runtime fixes bugs or changes behavior.
- Maintainers understand why a behavior was added, fixed, or removed.
- Support teams answer "what changed since the previous version?".
- Administrators decide when to upgrade.
- Testing teams link releases to regression and compatibility tests.
- Security teams communicate patches and impact severity.

Without a changelog, users have to sift through commit histories, issues, and pull requests to piece together effects. That wastes time and easily misses critical changes.

### Changelogs Are User-Facing Documentation

A good changelog explains what users will observe. It can link to issues or technical docs for deeper details, yet the changelog entry itself should provide enough context to understand the change.

Examples:

- Unclear: "Update parser".
- Clearer: "The parser now accepts trailing commas in argument lists; programs targeting language version 2.4 can format multiline calls without removing the final comma".

## 2. Distinguishing Changelogs, Release Notes, and Commit History

These artifacts are related but serve different purposes.

| Type | Purpose | Primary Audience | Content |
|---|---|---|---|
| Commit history | Record repository changes | Developers | Commits, authors, files, messages |
| Changelog | Look up changes across versions | Users and developers | Added, Changed, Fixed, Removed, Security |
| Release notes | Explain a single release | Users, ops, managers | Highlights, impact, migration, rollout |
| Migration guide | Guide moving from old to new | Developers and operators | Steps for updating source, config, deployment |
| API/Language reference | Describe current state | Language users | Supported syntax and semantics |

Commit history may contain many small internal edits. A changelog selects changes meaningful to users. Release notes typically expand on a changelog with upgrade, compatibility, and action-item details.

### Example of the Same Change

Commit message:

```text
fix: preserve decimal scale in serializer
```

Changelog:

```markdown
### Fixed
- The serializer now preserves Decimal scale when converting requests and responses. APIs relying on decimal formatting now receive consistent representations.
```

Release notes can add before/after examples, affected version ranges, and post-upgrade output checks.

## 3. Scope of Changes to Record for a DSL

A DSL changelog should cover every layer users may depend on.

### Language and Grammar

- New syntax.
- Deprecated or removed syntax.
- Precedence and associativity changes.
- Comment, literal, or identifier rules.
- Grammar version changes.
- Diagnostic improvements or changes.

### Semantics and Type System

- Data type changes.
- Conversion rules.
- Nullability and optional values.
- Scope and name resolution.
- Evaluation order.
- Error behavior.
- Numeric precision and rounding.
- Collection ordering.
- Function overloads or inference.

### Compiler and Runtime

- New backends.
- Performance optimizations.
- Bytecode or IR changes.
- Interpreter bug fixes.
- Resource limits.
- Threading or concurrency behavior.
- Cache formats.
- Runtime APIs.

### Built-ins and Extension APIs

- New functions.
- Signature changes.
- New permissions or capabilities.
- Plugin APIs.
- Extension compatibility.
- Deprecations or removals.

### Tooling and Integrations

- Language server.
- Formatter and linter.
- Debugger.
- Code generators.
- SDKs.
- Build plugins.
- Configuration schemas.
- CLI and deployment packaging.

### Security and Operations

- Security fixes.
- Default policy changes.
- Significant dependency updates.
- Authentication or authorization changes.
- Artifact signing and verification.
- Logging, auditing, and monitoring.

Not every dependency update belongs in a public changelog. Record changes affecting users, security, compatibility, or operability; internal details can stay in engineering notes.

## 4. Structure of a Readable Changelog

A common structure includes:

1. Changelog title and product scope.
2. Latest version or Unreleased section.
3. Versions in reverse chronological order.
4. Change groups within each version.
5. Links to migration guides, issues, or release tags where helpful.

Example:

```markdown
# Changelog

Notable changes to the DSL Platform are documented in this file.

## [Unreleased]

### Added

### Changed

### Deprecated

### Removed

### Fixed

### Security

## [2.4.0] - 2026-11-15

### Added
- ...

### Fixed
- ...

## [2.3.1] - 2026-10-28

### Fixed
- ...
```

The Unreleased section collects changes that have been merged but not yet released. When preparing a release, the team categorizes, edits, and moves those entries into a specific version.

### Version Ordering

Usually place the newest version at the top so readers immediately see recent changes. Release dates should follow a consistent format, preferably ISO 8601 date format when times are unnecessary.

## 5. Common Change Categories

A standard convention categorizes changes into clear groups.

| Category | Meaning | DSL Example |
|---|---|---|
| Added | New features | Added pattern matching |
| Changed | Changes to existing behavior | Decimal comparisons use new semantics |
| Deprecated | Discouraged from future use | Marked legacy built-in as deprecated |
| Removed | Components removed | Removed syntax from legacy version only |
| Fixed | Bug fixes | Fixed import resolution bug |
| Security | Security fixes or improvements | Blocked extensions from accessing filesystem outside sandbox |
| Performance | Performance improvements | Reduced compile times for large modules |
| Documentation | Documentation changes | Added migration guide |

Performance can be folded into Changed or Fixed if the project prefers a shorter structure. What matters is consistent definitions so contributors know where to place entries.

### Added

Record new features and versions or prerequisites needed to use them.

Example:

```markdown
### Added
- Added destructuring assignment for records and tuples in language version 2.5.
- Added the `matches()` built-in to check strings against precompiled patterns.
```

### Changed

Record changes to existing behavior. Explicitly note whether the change affects existing programs.

```markdown
### Changed
- Comparison between two DateTime values now normalizes to instants before comparing. Programs relying on local timestamp comparisons should verify timezones.
```

### Deprecated

Record components that still work but should not be used in new programs.

This section should state the replacement, planned removal timing or version if decided, and how warnings are emitted.

### Removed

Record removed components, rationale, and transition paths. Removals are usually breaking changes if users could have depended on the component.

### Fixed

State the old bug, prior behavior, and post-fix behavior if it affects outputs.

### Security

State impact scope and fixed versions without disclosing exploit details before users have patched. Link to a dedicated security advisory if needed.

## 6. Classifying by Compatibility Impact

Changelogs should help users identify which changes require action.

One classification scheme:

- **Compatible:** existing valid programs continue running with the same semantics.
- **Potentially breaking:** most programs are unaffected, though certain cases may behave differently.
- **Breaking:** existing programs or integrations must be updated to work with the new version.
- **Security-sensitive:** policy changes may reject a program that previously ran.

Examples:

| Change | Typical Impact |
|---|---|
| Adding a new built-in function | Compatible |
| Adding an optional field to diagnostics | Usually compatible |
| Changing operator precedence | Breaking or potentially breaking |
| Removing a deprecated built-in | Breaking |
| Tightening host function permissions | Security-sensitive, potentially breaking |
| Fixing a compiler bug producing wrong results | Can change outputs, requires impact assessment |

Not every bug fix is invisible to users. If programs previously relied on buggy behavior, fixing it can alter results. Changelogs must state that clearly.

## 7. Changelogs and Semantic Versioning

Semantic Versioning (SemVer) is a MAJOR.MINOR.PATCH versioning scheme for products with public APIs.

- **MAJOR:** incompatible changes.
- **MINOR:** backward-compatible functionality additions.
- **PATCH:** backward-compatible bug fixes.

For instance, version 2.4.1 shares major/minor with 2.4.0 and contains backward-compatible fixes under the project's policy.

For a DSL, clarify which components SemVer applies to:

- Language specification.
- Compiler package.
- Runtime package.
- Plugin API.
- SDK.
- CLI.
- Host integration API.

Components can carry independent versions. Compiler version 5.x does not necessarily imply language version 5.x.

### Language Versions and Compiler Releases

A new compiler may support multiple language versions. Changelogs should distinguish:

- Released compiler version.
- Newly supported language version.
- Runtime compatibility.
- Plugin API version.

For example, compiler 5.2 may add a new backend while still compiling language version 2.4. Saying only "version 5.2" without noting the language version can mislead users.

### SemVer Does Not Replace Compatibility Analysis

A seemingly PATCH change can still alter program outputs if it fixes an evaluator bug. Versioning must reflect public contracts and real impact, not just commit labels.

## 8. Documenting Breaking Changes Clearly

A breaking change forces consumers to modify source, configuration, or integrations.

Examples:

- Removing an old keyword.
- Changing built-in parameter types.
- Changing function overload resolution.
- Changing default values.
- Changing null semantics.
- Changing serialization formats.
- Removing a runtime API.
- Requiring a new capability.
- Raising compiler target or runtime requirements.

A breaking change entry should answer:

1. What was the old behavior?
2. What is the new behavior?
3. Who or which programs are affected?
4. How must source or configuration be updated?
5. Is there a migration tool or compatibility mode?
6. Is there a transition period?

Example:

```markdown
### Breaking Changes
- The `parseDate(String)` built-in no longer infers formats from locale. Pass an explicit format via `parseDate(value, format)` for consistent behavior across environments.
  - Before: `parseDate("03/04/2025")`
  - After upgrade: `parseDate("03/04/2025", "dd/MM/yyyy")`
```

Providing before/after examples helps users update programs faster.

## 9. Deprecation Lifecycle

Deprecation is the process of announcing that a feature will be replaced or removed in the future.

A typical lifecycle:

1. Feature is marked deprecated.
2. Compiler or language server emits warnings.
3. Documentation recommends a replacement.
4. Changelog records when deprecation began.
5. Users get a transition window.
6. Removal occurs in a major release or announced milestone.

Example:

```text
@Deprecated(replacement = "dateFromParts")
function legacyDate(year, month, day)
```

The compiler may emit a diagnostic:

```text
warning DSL-DEPRECATED-004:
legacyDate() is deprecated; use dateFromParts()
```

Changelogs should state the replacement and planned removal timing if scheduled. Avoid leaving an API deprecated indefinitely without an owner or clear decision.

### Deprecation Is Not Removal

Deprecated features still execute. Users must distinguish warnings from errors. If the runtime already blocks a feature, that is a removal or policy change and should be documented separately.

## 10. Recording Semantic Changes

Semantic changes are harder to spot than syntax changes because source still parses and compiles cleanly.

Examples:

- Integer division changing from truncate-toward-zero to floor.
- Boolean evaluation changing order or short-circuiting.
- Equality changing from identity to value.
- Null propagation changes.
- Decimal rounding mode changes.
- Map iteration gaining deterministic ordering.
- Function arguments evaluated under new rules.
- Errors thrown earlier or converted into Results.

A semantic changelog entry should state:

- Affected construct.
- Old behavior.
- New behavior.
- Potentially affected inputs or patterns.
- Applicable language version.
- How to verify or migrate.

Example:

```markdown
### Changed
- Division of two Integers now truncates toward zero and returns an Integer. Previously the legacy runtime used floor division for negative numbers. If programs use negative numbers, re-verify results and use `floorDiv()` where floor division is needed.
```

For changes impacting business decisions, link to a migration guide or test case demonstrating the new behavior.

## 11. Changelogs for Compiler, Runtime, and Tooling

A DSL product may release multiple artifacts. Changelogs must identify which component a change belongs to.

Examples:

- Compiler: parser, type checker, optimizer, backend.
- Runtime: built-in functions, scheduler, memory model.
- CLI: commands, flags, exit codes.
- Language server: completion, diagnostics, formatting.
- SDK: client APIs, model mappings, error types.
- Plugin API: extension points, lifecycle, permissions.
- Build plugin: task inputs, caching behavior, toolchain requirements.

Tags or headings can separate components:

```markdown
### Compiler
- Improved type inference for generic functions.

### Runtime
- Added default execution step limit to protect services.

### Language Server
- Completion now suggests import aliases from the active module.

### CLI
- Added the `dsl inspect` command to view compiled artifact metadata.
```

If each artifact has an independent version, release pages or package metadata must clearly map versions across components.

## 12. Security Changelogs

Security entries need enough detail for users to evaluate and patch, without publishing exploit details before patches or coordinated advisories are ready.

A security entry typically includes:

- Affected component.
- Affected versions if known.
- Fixed version.
- Severity or advisory reference.
- Required actions.
- Confirmed workarounds if available.

Example:

```markdown
### Security
- Fixed a capability check flaw in the host function registry that could allow programs to call a function outside granted permissions in certain configurations. Upgrade the runtime to 3.8.2 and review extension permissions.
  - Advisory: SEC-2026-014
```

If exploit details must stay private, public changelogs can link to a coordinated advisory. Still, users must receive enough information to tell whether they are impacted and what action to take.

## 13. Writing Quality Changelog Entries

A strong entry typically contains:

- An action verb describing the change.
- Affected component or behavior.
- Outcome observed by users.
- Important scope or conditions.
- Required user actions if any.
- Links to deeper documentation.

Example:

```markdown
- **Fixed:** The compiler no longer misinfers Optional types when a match branch returns null. Programs using generic match expressions that previously failed with type mismatch errors now compile cleanly.
```

Avoid:

- Generic phrases like "Improve performance".
- Listing only ticket numbers without explanation.
- Dumping every commit.
- Using internal jargon unknown to users.
- Claiming compatibility without verification.
- Describing a new behavior without applicability conditions.
- Mixing unrelated changes in one bullet.

### Write from the User's Perspective

Ask: what do users need to know to decide on upgrading, updating programs, or investigating issues?

If the answer is merely "a developer edited file X", that is commit info, not a changelog entry.

## 14. Unreleased Changelogs

The Unreleased section gathers merged changes not yet belonging to a specific release.

Example:

```markdown
## [Unreleased]

### Added
- Support union types in function return positions.

### Fixed
- Fixed diagnostic source ranges in files containing non-BMP Unicode characters.
```

When releasing:

1. Confirm commit and artifact scope.
2. Verify each entry clearly explains impact.
3. Categorize breaking, added, fixed, and security items.
4. Determine version per release policy.
5. Record the release date.
6. Promote Unreleased into the specific version.
7. Create a fresh Unreleased section.
8. Link the version to its tag or release page.

Do not put unmerged or unverified changes into Unreleased. Entries may be drafted early, yet must reflect the final state of the release.

## 15. Workflow from Pull Request to Changelog

Changelogs can be updated manually or partially generated from pull request metadata.

A common workflow:

```mermaid
flowchart TD
    A["Developer modifies DSL"] --> B["Open pull request"]
    B --> C["Describe user impact"]
    C --> D["Review code and tests"]
    D --> E{"Notable change?"}
    E -->|No| F["Document why no changelog needed"]
    E -->|Yes| G["Add changelog fragment"]
    G --> H["Merge"]
    F --> H
    H --> I["Release preparation"]
    I --> J["Aggregate and edit changelog"]
    J --> K["Publish release notes"]
```

Pull request templates may require:

- Change type.
- Affected components.
- Compatibility impact.
- Whether a migration guide is needed.
- Whether a security advisory is needed.
- Changelog fragment or justification for skipping.

This avoids having to reconstruct the entire change history on release day.

## 16. Changelog Fragments and Automated Aggregation

Projects with many contributors can use one fragment file per pull request. At release time, tooling aggregates fragments by category.

Example fragment:

```yaml
type: changed
component: compiler
compatibility: potentially-breaking
description: >
  Decimal division now uses the configured rounding mode.
migration: docs/migrations/2.5-decimal-division.md
```

Advantages:

- Each pull request owns documenting its own change.
- Merge conflicts on a single large changelog file drop.
- Tooling can enforce required fields.
- Release managers aggregate cleanly.

A risk is inconsistent phrasing or missing context across fragments. Edit before publishing so the final output remains readable to users.

## 17. Linking Changelogs to Issues, Pull Requests, and Commits

Links help readers find deeper context. Entries can point to:

- Issues describing bugs or requests.
- Pull requests containing implementations.
- Migration guides.
- API references.
- Security advisories.
- Release tags or artifacts.

Public changelogs do not need to expose internal trackers. For security issues or private work, link to public advisories or appropriate docs rather than inaccessible tickets.

Links should be durable. If a ticket is deleted or renumbered, historical changelogs should not lose their core meaning.

## 18. Changelogs and Migration Guides

Changelogs state what changed. Migration guides explain how to transition.

A simple change may only need a before/after snippet inside the changelog. Larger changes deserve dedicated guides.

A migration guide may include:

1. Source and target versions.
2. Affected components or syntax.
3. How to find programs needing edits.
4. Conversion rules.
5. Before/after examples.
6. Automated tools if available.
7. How to run compatibility tests.
8. Rollback or dual-version strategies.
9. Remaining limitations.

Example changelog entry:

```markdown
### Breaking Changes
- The `timezone` field in DateTime constructors is now required when building local timestamps. See [Migration Guide 2.5](migrations/2.5-datetime.md) to update existing source.
```

Keep changelogs concise and delegate detailed conversion steps to migration guides.

## 19. Managing Changelogs Across Multiple Supported Releases

A DSL product may maintain multiple release lines, such as an LTS branch and a current branch.

Distinguish:

- Changes landed on mainline.
- Released versions.
- Backports to older branches.
- Line-specific patches.
- Versions still under support.

A bug fix might land in versions 3.2.4 and 3.3.1. Each release's changelog must reflect its exact scope. Never assume a fix on a newer branch automatically exists in an older branch.

### Support Policy

Release notes or lifecycle pages should state support windows, end-of-life dates, and security fix policies. Changelogs record per-version changes, while support policies state lifecycle commitments.

## 20. Changelogs for Language Versions and Runtime Versions

A DSL may decouple language versions from runtime releases. A new runtime may support multiple language versions or drop an older one.

Changelogs must clarify:

- Which language version introduces new syntax/semantics.
- Which compiler release supports that version.
- Minimum required runtime.
- Compatible plugin API versions.
- Whether source migration is required.

Example:

```markdown
### Added
- Compiler 5.1 supports language version 2.5, including union types and exhaustive match checking. Runtime 4.0 or newer is required to run artifacts targeting the new bytecode.
```

Without explicit mapping, users may upgrade the compiler and forget to update the runtime or plugins.

## 21. Changelogs and Generated Documentation

Some parts can be generated automatically from metadata:

- Added/removed API operations.
- Built-in function signature changes.
- CLI command changes.
- Deprecated symbols.
- Plugin API versions.
- Schema changes.

However, automated diffs cannot always infer user impact. For example, changing an evaluator implementation can alter results without changing any signature.

A good workflow pairs machine-generated diffs with developer-written and reviewed explanations.

### Generated API Diffs

Comparing API schemas between two releases can detect:

- New or removed operations.
- New parameters or requiredness changes.
- Type changes.
- Changed error codes.
- New security requirements.
- Removed enum values.

Diff outputs should be checked against semantics and compatibility policies before entering the changelog.

## 22. Changelogs vs. Audit Trails

A public changelog is not an audit log.

Audit trails record details of who performed which action, when, on which object, and in what state. Changelogs curate user-facing changes in a release.

| Aspect | Changelog | Audit Trail |
|---|---|---|
| Goal | Explain product changes | Trace actions |
| Audience | Users, developers, operators | Security, compliance, admins |
| Granularity | By release or feature | By event |
| Content | Added, Changed, Fixed | Actor, timestamp, action, object |
| Privacy | Can be public | Usually access-restricted |
| Editable | Yes | Typically append-only or controlled |

Never substitute a changelog for an audit trail when investigating who published a DSL program or modified a policy.

## 23. Changelogs and Reproducibility Guarantees

When investigating historical DSL outputs, knowing only the compiler version may be insufficient. You may also need language version, runtime version, schema revision, plugin versions, and execution configuration.

Changelogs explain differences across versions, yet do not capture full execution environments.

An execution record may reference:

- Program revision.
- Compiler/runtime version.
- Language version.
- Schema version.
- Built-in registry version.
- Plugin versions.
- Configuration revision.
- Artifact digest.

Combining this metadata with the changelog helps trace why identical source produced different results after an upgrade.

## 24. Quality and Consistency of Changelogs

A changelog needs consistent editorial standards.

Principles:

- Each bullet describes one primary change.
- Use concrete verbs.
- Name the affected component or construct.
- Note compatibility impact when applicable.
- Include or link migration actions in the same entry.
- Match terminology with documentation.
- Avoid repeating the same change across multiple categories.
- Keep version ordering clear.
- Verify links and version references.
- Exclude secrets, exploit details, or private info.
- Keep published history stable.

### Machine-Readable Changelogs

For automation, structured metadata can sit alongside Markdown:

```yaml
version: 2.5.0
date: 2026-11-15
changes:
  - category: changed
    component: type-checker
    compatibility: potentially-breaking
    summary: Generic inference now rejects ambiguous nullable bounds.
    migration: docs/migrations/2.5.md
```

Markdown remains the human-readable presentation. Structured metadata powers release tooling, dashboards, or APIs. Avoid maintaining two conflicting manual sources; designate one as canonical and generate the other.

## 25. Changelogs in Monorepos and Multi-Package Projects

A monorepo may contain the compiler, runtime, CLI, language server, and plugins. A release may ship some packages but not all.

Options for organization:

- Consolidated product changelog.
- Per-package changelogs for independently versioned packages.
- Release manifest listing shipped packages.
- Links between product-level entries and individual packages.

Example:

```markdown
## [Platform 5.1.0] - 2026-11-15

### Compiler
- Added support for language version 2.5.

### Runtime
- Added cancellation API for long-running executions.

### CLI
- Added the inspect command to view compiler metadata.
```

If packages are versioned independently, package changelogs must state their exact versions. Avoid bundling every monorepo change into one entry when users install only a single package.

## 26. Changelogs for Breaking Security Defaults

Sometimes security hardening changes default behavior. For instance, the runtime denies host functions lacking explicit capabilities instead of permitting them by default.

This may be a necessary security improvement that breaks legacy programs.

Entries should explain:

- Old and new defaults.
- Affected components or configurations.
- Why the change was made at a safe disclosure level.
- How to grant valid least-privilege permissions.
- How to test before deployment.
- Whether a compatibility flag exists and for how long.

Do not tell users to disable all security controls as a long-term workaround. If a temporary compatibility mode exists, state its scope and expiration clearly.

## 27. Checking the Changelog Before Release

Release preparation should confirm the changelog reflects the actual artifacts being shipped.

Common checks:

- Reconcile release commits and merged pull requests.
- Confirm every user-facing change has an entry or documented skip reason.
- Verify version numbers and dates.
- Confirm breaking changes are highlighted.
- Verify migration guides exist.
- Confirm security entries align with advisories.
- Check links.
- Verify language/runtime compatibility notes.
- Ensure no internal data or secrets appear.
- Confirm release tags match artifact versions.

This is a release-editing activity. It differs from running compiler semantic tests; the changelog must accurately mirror finalized release contents.

## 28. Common Mistakes When Writing Changelogs

**Listing only commit messages.** Users cannot grasp impact. Rewrite around behavior, benefits, and effects.

**Omitting breaking changes.** Users hit unexpected failures upon upgrading. State old/new behavior and migration steps.

**Conflating compiler and language versions.** Users do not know which syntax is supported. State each version explicitly.

**Overly vague bug fixes.** "Fix evaluator" says nothing about what broke. Name the construct and affected cases.

**Omitting prior behavior.** Users cannot tell which programs might change output. Provide before/after examples when helpful.

**Marking deprecated without replacements.** Users do not know what to switch to. Recommend replacement APIs and removal timelines if known.

**Listing removals without scope.** Users struggle to find affected source. Name removed symbols, syntax, or config keys.

**Not linking migration guides.** Large changes become hard to adopt. Provide concrete guidance.

**Including too many internal details.** The changelog turns into a commit log. Keep only details helping users understand changes.

**Auto-generating entries without editing.** Results may duplicate, read poorly, or misstate user impact. Review aggregated entries before releasing.

**Neglecting multiple release lines.** Users mistakenly assume patches exist on older branches. Record exact patched versions.

**Silently rewriting published history.** Breaks auditing against prior announcements. Keep history stable and append corrections when needed.

## 29. Process for Building a DSL Changelog

A practical process:

1. Define artifacts and versioning policies for compiler, runtime, language, and tooling.
2. Define changelog categories and compatibility labels.
3. Add changelog requirements to pull request templates.
4. Require contributors to describe user impact, old/new behavior, and migrations if needed.
5. Record fragments or update Unreleased when changes merge.
6. Link entries to issues, pull requests, and related docs.
7. Before release, aggregate entries by component and category.
8. Verify breaking changes, deprecations, security, and compatibility.
9. Write migration guides for actionable changes.
10. Confirm versions, dates, and shipped artifacts.
11. Publish changelog with release notes.
12. Keep released entries stable and add traced corrections if necessary.
13. Maintain separate changelogs for independently versioned packages.
14. Store release metadata linking to provenance and artifact digests.

## 30. Self-Check Questions

1. What is a changelog and why does a DSL project need one?
2. How does a changelog differ from commit history, release notes, and migration guides?
3. Which layers of DSL changes should be documented?
4. How do Added, Changed, Deprecated, Removed, Fixed, and Security differ?
5. Why can an evaluator bug fix affect compatibility?
6. How does SemVer distinguish MAJOR, MINOR, and PATCH?
7. How do language versions differ from compiler/runtime releases?
8. How should a breaking change document old behavior, new behavior, and migration?
9. What stages typically make up a deprecation lifecycle?
10. Why do semantic changes require concrete examples?
11. How can changelogs be structured across compiler, runtime, CLI, and plugins?
12. What information should a security changelog provide without exposing exploit details?
13. How is the Unreleased section handled at release time?
14. How do changelog fragments support pull request workflows?
15. When is a separate migration guide required?
16. How should changelogs across multiple release lines record backports?
17. To what extent can changelogs be auto-generated from API diffs?
18. How does a changelog differ from an audit trail?
19. Why is a changelog alone insufficient to reproduce a historical DSL execution?
20. Write a changelog entry for an operator precedence change, stating compatibility impact and migration steps.

A changelog turns development history into actionable guidance for upgrading and operating a DSL. When each entry specifies the component, old and new behavior, compatibility impact, and required actions, users can understand changes across versions and manage transitions safely.
