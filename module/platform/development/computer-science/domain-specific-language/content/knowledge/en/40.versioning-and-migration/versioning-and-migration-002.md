# Syntax Compatibility

## 1. Syntax Compatibility in DSL Versioning and Migration

A Domain-Specific Language (DSL) is often used long-term across configurations, workflows, policies, rules, pipelines, or source code maintained by many teams. As the language evolves, the grammar may need new keywords, operators, block structures, or syntactic forms. Those changes can prevent old source from parsing or cause previously valid source to be interpreted differently. Therefore, **syntax compatibility** is a critical part of any versioning and migration strategy.

Syntax compatibility describes the ability of a parser or compiler version to continue accepting and interpreting source written for another version within a defined scope. It involves grammar, tokenization, precedence, reserved words, syntactic forms, defaults, and how the parser handles legacy constructs.

For example, the initial version of a DSL might allow:

~~~text
service payment {
    timeout = 3
}
~~~

A later version requires explicit time units:

~~~text
service payment {
    timeout = 3s
}
~~~

If the new parser rejects the old source, this is a syntax-incompatible change. If the new parser still accepts bare integers and interprets them as seconds under the legacy rule, it can preserve compatibility. However, implicitly supplying a default unit must be clearly defined because it affects semantics.

Syntax compatibility is not merely whether the parser succeeds. A parser may accept old source yet produce a different AST or different semantics. Thus, syntax acceptance, AST shape, type checking, and runtime behavior must all be considered together.

## 2. Layers of Compatibility

When discussing compatibility, you must specify which layer is guaranteed.

### 2.1. Lexical Compatibility

Old tokens continue to be recognized as before. For instance, previously valid identifiers do not unexpectedly become new keywords.

### 2.2. Grammar Compatibility

Old syntactic structures remain accepted by the parser and yield corresponding AST structures.

### 2.3. AST Compatibility

A new parser may produce a different internal AST, yet downstream tools still receive a compatible representation or work through an adapter.

### 2.4. Semantic Compatibility

Old source retains the same business meaning, data types, and runtime behavior.

### 2.5. Diagnostic Compatibility

Diagnostic codes, severities, locations, and message contents may change. If editors or CI consume diagnostics by stable codes, changing formats can break integrations even when the grammar has not changed.

### 2.6. Tooling Compatibility

Formatters, language servers, linters, generators, and migration tools still process old source.

### 2.7. Runtime Compatibility

Artifacts or workflows compiled from old source continue to execute correctly on a new runtime if the system promises support.

### 2.8. Distinguishing Syntax from Behavior

Source may still parse cleanly while behavior changes due to new defaults or updated operator precedence. That is a semantic compatibility issue even though syntax acceptance holds.

## 3. Backward and Forward Compatibility

These two terms describe the direction of compatibility between producers and consumers or between source and parser.

### 3.1. Backward Compatibility

A new parser/compiler version accepts source written for an older version and preserves the promised semantics.

For example, DSL v1 source is still read by parser v2:

~~~text
language_version = "1"
rule "eligible" when customer.age >= 18
then outcome = APPROVE
~~~

### 3.2. Forward Compatibility

An older parser or tool can process source produced for a newer version within a defined scope. This is harder if the new source uses syntax the old parser does not understand.

For example, an old formatter might preserve an unknown extension block verbatim instead of deleting it, though it cannot necessarily execute the new construct.

### 3.3. Full Compatibility

Some schema systems use the term full compatibility for both directions. For DSL source, you must define specifics: which parser reads which source, which compiler builds which artifact, and which semantics are guaranteed.

### 3.4. Compatibility Matrix

| Source version | Parser v1 | Parser v2 | Parser v3 |
|---|---|---|---|
| v1 | Native | Backward-compatible | Backward-compatible if still supported |
| v2 | New syntax unsupported | Native | Backward-compatible |
| v3 | Unsupported | May reject | Native |

This is an illustrative example. A real project should publish an actual matrix along with support timelines.

### 3.5. Compatibility Does Not Follow Automatically from Version Numbers

Incrementing a major version usually signals potential breaking changes, though not every major version must break syntax. Incrementing a minor version does not guarantee an old parser understands new syntax either.

## 4. Version Declarations in DSL Source

A clear way to manage syntax is letting source declare its language version.

### 4.1. File-Level Version

~~~text
language_version = "2"

workflow "order-approval" {
    ...
}
~~~

The parser or compiler uses this version to select the appropriate grammar and semantic rules.

### 4.2. Module-Level Version

A project may contain multiple modules using different versions. A module manifest can define the default version, while individual files can override it if policy permits.

### 4.3. Project-Level Version

The project manifest can pin the DSL version so all files share the same semantics, making builds reproducible.

### 4.4. Version Ranges

Dependencies or plugins can declare compatible version ranges:

~~~text
requires dsl >= "2.1" and < "3.0"
~~~

### 4.5. Default Version

If source omits a version declaration, the compiler needs a rule: use the current default version, use the project metadata version, or reject the file to avoid ambiguous interpretation.

### 4.6. Pinning and Reproducibility

Builds should record the DSL version, compiler version, plugin versions, and dependency versions. Relying only on `latest` can cause the same source to parse differently over time.

### 4.7. Separating Syntax Version from Application Version

The DSL language version differs from the application, package, or workflow version. Avoid sharing one version number across all layers when they have distinct lifecycles.

## 5. Grammar Evolution

Grammars evolve to meet language needs, but every change must be evaluated for its impact on existing source.

### 5.1. Additive Syntax

Adding a new construct carries lower risk if it does not claim tokens or character sequences previously valid in another role.

### 5.2. New Keywords

Adding a keyword can invalidate old identifiers:

~~~text
let policy = "standard"
~~~

If the new version reserves `policy`, old source may fail. Contextual keywords, escaped identifiers, or a deprecation period can mitigate this.

### 5.3. New Operators

Adding an operator can alter tokenization or precedence. For instance, a two-character sequence previously parsed as two separate tokens might become a single new operator.

### 5.4. Precedence Changes

Changing precedence can cause the same expression to build a different AST. This is a semantic breaking change even though the grammar still accepts the source.

### 5.5. Associativity Changes

Changing operator associativity can alter the results of arithmetic or logical expressions.

### 5.6. Optional Becoming Required

Making a previously optional field or clause mandatory invalidates existing source.

### 5.7. Syntax Removal

Removing an old construct is a breaking change. It requires deprecation, a migration guide, and a support window.

### 5.8. Ambiguity

Adding productions can introduce ambiguity or cause the parser to take a different branch. Check for grammar conflicts and test inputs near boundaries.

## 6. Lexical Compatibility and Identifiers

Lexer changes sometimes have broader impact than grammar changes.

### 6.1. Reserved Words

Reserved words cannot be used as identifiers. Before introducing a new keyword, scan for existing identifiers with the same spelling.

### 6.2. Contextual Keywords

A contextual keyword is treated as a keyword only in specific grammar positions. This reduces the risk of breaking old identifiers, though it requires clear coordination between lexer and parser.

### 6.3. Escaped Identifiers

A DSL can allow escaping keywords using a dedicated delimiter:

~~~text
let |policy| = "legacy-value"
~~~

Escape syntax must be stably defined, and the formatter should preserve or normalize it consistently.

### 6.4. Case Sensitivity

Switching from case-insensitive to case-sensitive can cause previously identical identifiers to diverge or vice versa. This is typically a breaking change.

### 6.5. Unicode Normalization

Two identifiers may look identical while having different code points. Changing normalization policy can alter symbol resolution.

### 6.6. Whitespace and Comments

Changing whitespace or comment rules can cause old source to tokenize differently. Test newlines, tabs, Unicode whitespace, and nested comments if supported.

### 6.7. String and Numeric Literals

Changing escape sequences, separators, exponents, or literal units can alter how legacy data parses. Literal semantics must be versioned if changes are incompatible.

## 7. AST Evolution and Parser Adapters

A parser may preserve old grammar while the internal AST model evolves over time.

### 7.1. AST as an Internal Contract

IDEs, formatters, linters, code generators, and plugins may depend on the AST. Changing node types or fields can break tooling APIs.

### 7.2. Canonical AST

Multiple syntax versions can be parsed into a shared canonical AST. This prevents downstream phases from having to handle every syntax variant.

### 7.3. Version-Specific AST

In some systems, ASTs differ by version and are normalized via adapters. This is useful when semantics genuinely differ.

### 7.4. Preserving Source Syntax

Formatters or migration tools may need the original construct to retain comments, whitespace, and style. A purely semantic AST may discard necessary trivia.

### 7.5. Unknown Nodes

An older tool might preserve an unknown syntax node as an opaque source slice to avoid deleting data when editing part of a file. This does not mean the tool understands or can execute that node.

### 7.6. Source Maps

After AST normalization, preserve mappings from canonical nodes back to source spans so diagnostics and refactorings point to the exact locations.

## 8. Semantic Compatibility

A syntactic change can keep source valid while changing how it is interpreted.

### 8.1. Default Changes

For example, an omitted timeout used to mean infinite, whereas the new version defaults to 30 seconds. Source is unchanged, yet runtime behavior changes.

### 8.2. Operator Precedence

If the precedence of `AND` and `OR` changes, unparenthesized expressions can evaluate differently.

### 8.3. Numeric Semantics

Changing integer division, overflow behavior, or decimal rounding can alter rule calculations.

### 8.4. Null Semantics

Changing how `null` behaves in comparisons or coalescing operators can affect numerous rules.

### 8.5. Evaluation Order

Switching from left-to-right to unspecified or lazy evaluation can change side effects and exception behavior.

### 8.6. Enum Expansion

Adding enum variants can make old pattern matches non-exhaustive. The parser still accepts the source, though semantic analysis may warn or error.

### 8.7. Compatibility Mode

The compiler can select a semantic profile based on the language version rather than applying one uniform semantics to all source.

## 9. Deprecation and Removal Policy

Deprecation gives users time to migrate before syntax is removed.

### 9.1. Deprecation Stages

A typical lifecycle includes:

1. Introduced: new syntax is added.
2. Supported: both old and new syntax are accepted.
3. Deprecated: old syntax still runs but emits a warning.
4. Restricted: old syntax requires a compatibility flag.
5. Removed: the new parser rejects old syntax.

### 9.2. Warning Quality

Warnings should name the old construct, the reason, the replacement construct, and the planned removal version.

### 9.3. Deprecation Identifiers

Diagnostic codes should remain stable so CI or editors can filter and track them.

### 9.4. Sunset Dates

Announcing when support ends helps source owners plan migrations. The timeline should match the syntax's prevalence and risk.

### 9.5. Compatibility Flags

Temporary flags can allow old source to run during transition periods. They require an owner, an expiration date, and usage metrics.

### 9.6. Do Not Deprecate Forever

Keeping too much legacy syntax bloats parsers, documentation, and test matrices. Clear policies are needed to decide when to keep, migrate, or remove constructs.

## 10. Versioned Grammar and Parser Selection

The compiler can select a grammar based on the language version.

### 10.1. Separate Grammars

Each version maintains its own grammar. This makes preserving old semantics straightforward at the cost of higher maintenance and testing overhead.

### 10.2. Shared Grammar with Feature Gates

A single shared grammar enables or disables constructs conditionally by version. This reduces duplication but can complicate parser logic.

### 10.3. Parse Then Validate

The parser may accept a superset grammar, leaving semantic validation to check whether a construct is permitted in the current version.

### 10.4. Version-Specific Parser Facade

A facade picks the matching parser and returns a canonical AST. The rest of the compiler works against a unified API.

### 10.5. Version Negotiation

>If DSL is exchanged over an API or remote compiler, client and server must agree on language version, feature set, and compiler capabilities.

### 10.6. Unknown Features

If source requests a new feature unsupported by the compiler, report an error citing the version and feature name explicitly instead of silently misparsing.

## 11. Feature Flags and Capability Declarations

Not every change needs a language version bump if the system has an explicit feature mechanism.

### 11.1. Feature Flags in Source

~~~text
features {
    typed_duration
    strict_null_checks
}
~~~

### 11.2. Capability Requirements

Source can declare that the compiler must support a given capability. The compiler checks capabilities prior to analysis or execution.

### 11.3. Feature Detection

The compiler can expose a capability query so tooling knows which constructs are supported without guessing from version strings.

### 11.4. Flag Scope

Flags may apply to an entire file, module, or block. Precedence rules must be defined, and overrides disallowed wherever they would make semantics ambiguous.

### 11.5. Feature Flags Do Not Replace Versioning

Feature flags suit experimentation or controlled rollouts. Versions are still required to reproduce builds and define the overall contract.

### 11.6. Flag Lifecycle

Each flag needs a status: experimental, stable, deprecated, or removed. Avoid letting experimental flags linger indefinitely.

## 12. Migration Strategy

Migration transforms source or projects from one DSL version to another.

### 12.1. Manual Migration

Developers read the migration guide and update source by hand. This fits changes requiring business logic adjustments or human judgment.

### 12.2. Automated Migration

Tools analyze old source and transform syntax into the new form. Automation works well for renames, syntax rewrites, or rule-based annotations.

### 12.3. In-Place Migration

The tool writes modified files directly. This requires backups, diff review, and rollback capability.

### 12.4. Non-Destructive Migration

The tool writes new files or a separate branch for review before replacing existing source.

### 12.5. Staged Migration

Projects can upgrade individual modules, packages, or workflows rather than switching everything at once. Cross-module dependencies require compatibility bridges.

### 12.6. Migration Manifest

Record source version, target version, migration tool version, timestamp, modified files, and remaining warnings. The manifest enables reproducibility and auditing.

## 13. AST-Based Codemods

A codemod is a program that performs rule-based source transformations. For DSLs, codemods should operate on ASTs or syntax trees that preserve trivia rather than plain string replacement.

### 13.1. Why Regex Alone Is Insufficient

Regex can handle simple text edits but struggles to distinguish keywords inside comments, strings, identifiers, or nested expressions. AST-aware transformations understand syntactic structure.

### 13.2. Parsing Old Source

The codemod uses the parser matching the source version to build a syntax tree. If the new parser no longer accepts old syntax, a legacy or migration parser must be retained.

### 13.3. Rewriting Nodes

Transformations locate old nodes and replace them with new nodes—for example, renaming fields, adding units, or changing block syntax.

### 13.4. Preserving Comments

Comments, whitespace, and formatting carry value for authors. Concrete syntax trees or trivia attachments help retain them.

### 13.5. Reparsing Output

After rewriting, reparse the new source with the target parser to verify structural validity.

### 13.6. Semantic Validation

The codemod should run semantic analysis or migration checks to verify that the rewrite preserves intended meaning.

### 13.7. Idempotent Codemods

Running a migration twice should not keep modifying already migrated source. Idempotency makes re-running migrations safe.

## 14. Syntax Migration Examples

Suppose the old version used:

~~~text
retry = 3
~~~

The new version uses an explicit block:

~~~text
retry {
    max_attempts = 3
    backoff = exponential(200ms)
}
~~~

The migration must determine whether `retry = 3` previously meant total attempts or extra retries. If old semantics are unclear, the tool must not guess automatically; it can emit a warning and ask for a choice.

### 14.1. Field Renames

Renaming `endpoint` to `base_url` can be rewritten automatically if the mapping is one-to-one and no name collision exists.

### 14.2. Adding Units

`timeout = 5` can be rewritten to `timeout = 5s` if the old contract specified seconds. If the old unit depended on environment settings, manual review is needed.

### 14.3. Replacing Keywords

Old keywords can be replaced with new syntax provided they do not collide with identifiers or strings.

### 14.4. Restructuring Blocks

>A flat structure can be converted into a nested block. The codemod must preserve declaration order if order carries semantics.

### 14.5. Preserving Behavior

>Each migration rule should document its applicability conditions and why the transformation preserves semantics. For changes that cannot be preserved automatically, the report must flag manual action.

## 15. Migration Diagnostics

Compilers and migration tools need to report legacy syntax clearly.

### 15.1. Deprecation Warnings

Warnings point out the old construct, the version where deprecation started, and the replacement.

### 15.2. Migration Hints

Hints can show the expected rewrite or link to migration documentation.

### 15.3. Unsupported Syntax Errors

Errors should state the current language version, minimum required version, and how to upgrade.

### 15.4. Ambiguous Migrations

If old syntax has multiple interpretations in the new version, the tool must report ambiguity rather than picking arbitrarily.

### 15.5. Diagnostic Stability

Diagnostic codes should remain stable across minor releases if external tooling relies on them. Messages can be refined without changing codes.

### 15.6. Machine-Readable Reports

Migration reports can output JSON or another structured format with file, range, rule ID, status, and required action.

## 16. Formatter and Language Server Compatibility

Tooling often outlives a single compilation and must handle multi-version source.

### 16.1. Formatters

Formatters should parse the corresponding source version and preserve semantics. Do not rewrite deprecated syntax automatically unless the user enables rewrite mode.

### 16.2. Language Servers

Language servers must know the language version of the workspace or file so completion, diagnostics, and code actions are accurate.

### 16.3. Completion

Completion should suggest only keywords and syntax supported in the current version or enabled capabilities.

### 16.4. Code Actions

Code actions can offer quick fixes for deprecated syntax. Quick fixes should scope changes narrowly and show a preview.

### 16.5. Refactoring

Symbol renaming must understand identifier escaping and keyword status per version so it does not generate invalid source.

### 16.6. Mixed-Version Workspaces

Workspaces may contain modules on different versions. The language server must maintain per-module context rather than applying a global parser version.

## 17. Package, Module, and Dependency Compatibility

DSL source may import packages or modules published by other teams.

### 17.1. Module Language Version

Each module can declare the DSL version it uses. The compiler must check whether module dependencies are compatible with the compiler and consumers.

### 17.2. Import Contracts

Imports should reference stable APIs or exported symbols rather than relying on a module's internal syntax.

### 17.3. Version Ranges

Dependencies can declare supported ranges. The resolver selects a version satisfying both constraints and compatibility policies.

### 17.4. Lockfiles

Lockfiles pin dependency versions and digests so builds do not shift over time.

### 17.5. Compatibility Bridges

Adapters or facades can translate old APIs to new APIs during migration windows.

### 17.6. Breaking Dependencies

When a dependency drops old syntax or APIs, consumers must migrate before upgrading. The package manager can warn about conflicts.

## 18. Build, Artifact, and Runtime Compatibility

Source syntax is only one part of the versioning system.

### 18.1. Compile-Time Pinning

Build records must save the language version and compiler version. The same source compiled with a different compiler can yield a different artifact if semantics or optimizations changed.

### 18.2. Artifact Formats

Compiled artifacts need their own format version. The runtime checks this version before loading.

### 18.3. Runtime Compatibility

A new runtime can support old artifacts if a compatibility layer exists. Older runtimes usually cannot run newer artifacts if they do not understand new instructions or metadata.

### 18.4. Recompilation

One strategy is keeping source and recompiling with the new compiler. Migrations and tests are needed to confirm behavior.

### 18.5. Long-Running Workflows

Running workflows may need to continue with their original definition version. Never automatically reinterpret old state with new semantics without a migration plan.

### 18.6. Rollback

Rolling back an application may require the older compiler/runtime and matching artifacts. Keeping artifact provenance identifies the combination to restore.

## 19. Compatibility Testing

Compatibility must be tested systematically rather than relying on a handful of examples.

### 19.1. Golden Corpora

Maintain a corpus of representative DSL source across supported versions. Every new parser runs against the corpus and compares acceptance, ASTs, or diagnostics against contracts.

### 19.2. Version Matrices

Run old source versions on new parsers and new source versions on old parsers where promised.

### 19.3. Semantic Regression

Execute old source on new runtimes and compare outputs, state transitions, or decision results against baselines.

### 19.4. Round-Trip Formatting

Parse, format, and reparse; verify that semantics remain unchanged and syntax stays valid.

### 19.5. Migration Tests

Run codemods on old fixtures, compare expected outputs, and run target parsers/semantic checkers.

### 19.6. Property-Based Compatibility

>Generate valid source according to the old grammar, then verify that the new parser accepts it and the canonical AST preserves corresponding semantics.

### 19.7. Negative Compatibility Tests

Verify that the parser rejects new syntax when an older version does not support it, producing proper diagnostics rather than misparsing or failing silently.

### 19.8. Fuzzing Version Boundaries

Fuzz inputs near grammar transition points such as keywords, operator prefixes, nested blocks, and delimiters to uncover ambiguities.

## 20. Governing Compatibility Policies

A public policy tells users how long source remains supported.

### 20.1. Support Windows

Specify which major/minor language versions are supported and how long parsers are maintained.

### 20.2. Breaking Change Policies

List which change types require major versions, deprecations, and migration guides.

### 20.3. Compatibility Reviews

Every grammar change should document its impact on existing source, identifiers, parser ambiguity, tooling, and runtime semantics.

### 20.4. Feature Owners

Assign owners to new syntax and deprecations so someone handles feedback and migrations.

### 20.5. Telemetry

>Where permitted and privacy-preserving, aggregate usage of deprecated constructs can be collected to estimate migration scope. Do not collect unnecessary source or sensitive data.

### 20.6. Documentation

Release notes should list new syntax, deprecated syntax, removed syntax, compatibility modes, and upgrade instructions.

## 21. Common Mistakes

### 21.1. Only Checking Whether the Parser Accepts Source

Source may parse yet change semantics. Check ASTs, types, runtime behavior, and diagnostics against commitments.

### 21.2. Adding Keywords Without Checking Old Identifiers

New keywords can break previously valid source. Use contextual keywords or escape strategies.

### 21.3. Changing Precedence Without Versioning

Old expressions can produce different results. Version precedence or require explicit parentheses through migration.

### 21.4. Using Regex for Every Migration

Regex does not understand nested syntax, comments, or strings. Use parsers and AST-aware codemods for structural transformations.

### 21.5. Auto-Migrating When Semantics Are Ambiguous

Tools can alter business meaning. Report manual action instead of guessing.

### 21.6. Keeping Compatibility Flags Indefinitely

Too many flags inflate test matrices and complexity. Every flag needs an owner and sunset plan.

### 21.7. Not Pinning Compiler Versions

Builds can shift under a new compiler even if source is unchanged. Record language/compiler versions and lock dependencies.

### 21.8. Not Updating Tooling Concurrently

The parser may support new syntax while formatters or language servers still corrupt source. Compatibility must cover the entire toolchain.

### 21.9. Failing to Test Mixed-Version Workspaces

Modules on different versions may be parsed using a single global grammar. Maintain per-file or per-module version context.

### 21.10. Removing Old Syntax Too Early

Consumers lack time to migrate. Publish deprecations and support windows.

## 22. Process for Designing a Syntax Change

1. **Identify the rationale.** State the problem the new syntax solves and which users are affected.
2. **Classify the change.** Additive, deprecation, rename, semantic change, precedence change, or removal.
3. **Assess lexical impact.** Check keywords, identifiers, operators, literals, whitespace, and comments.
4. **Assess grammar impact.** Check ambiguity, precedence, associativity, and error recovery.
5. **Assess semantic impact.** Define defaults, type rules, evaluation order, and runtime behavior.
6. **Choose a version policy.** Decide language version, feature flags, or compatibility mode.
7. **Design deprecation.** Add warnings, replacements, sunset dates, and owners.
8. **Update parser/tooling.** Parser, AST adapters, formatter, language server, and code actions.
9. **Write migrations.** Use codemods where semantics preservation can be proven; flag manual cases.
10. **Test compatibility.** Use corpora, version matrices, semantic regression, and migration fixtures.
11. **Update documentation.** Release notes, syntax reference, migration guide, and support matrix.
12. **Roll out carefully.** Monitor deprecated usage and parse errors before removing old syntax.
13. **Remove per policy.** Remove only once the support window closes and a migration path is established.

## 23. Self-Check Questions

1. What is syntax compatibility, and how does it differ from semantic compatibility?
2. Distinguish lexical, grammar, AST, semantic, diagnostic, tooling, and runtime compatibility.
3. How are backward compatibility and forward compatibility understood for DSL source?
4. Why is a compatibility matrix between source versions and parser versions needed?
5. Should version declarations live at the file, module, or project level, and what are the trade-offs?
6. How can adding keywords, adding operators, or changing precedence break old source?
7. How do contextual keywords and escaped identifiers reduce breaking changes?
8. What are the pros and cons of canonical ASTs versus version-specific ASTs?
9. What stages should a deprecation lifecycle include?
10. How do feature flags differ from language versions?
11. When can migrations be automated, and when is manual review required?
12. Why are AST-based codemods safer than regex for nested syntax?
13. How should migration tools preserve comments, source ranges, and semantics?
14. How should formatters and language servers handle mixed-version workspaces?
15. How do DSL source, compiler, artifact, and runtime versions relate to one another?
16. How do golden corpora, version matrices, and semantic regression suites verify compatibility?
17. Why should you test both that the new parser accepts old source and that older versions reject new syntax?
18. What information should be included in migration reports and release notes?
19. Design a deprecation plan for a keyword being replaced in the next major version.
20. Propose a workflow to migrate a project from DSL v1 to v2, covering parser, codemod, tests, and rollback.
