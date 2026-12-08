# Tooling Quality

**Tooling** is the set of tools that help users author, validate, understand, debug, and maintain programs. For a DSL, tooling may include a command-line interface (CLI), IDE plugins, a language server, syntax highlighting, code completion, a formatter, diagnostics, a debugger, a documentation generator, a schema validator, and build integration.

**Tooling quality** describes how effectively these tools help users work accurately, quickly, clearly, and reliably. A DSL with a sound grammar that lacks clear diagnostics, emits wrong completions, or relies on a formatter that alters semantics still delivers a poor developer experience.

Tooling quality is part of DSL design quality. It affects learning time, development speed, defect detection, maintenance costs, and overall system trustworthiness.

For example, when a user writes:

~~~text
service "catalog" {
    timeout = "five seconds"
    endpoint = "https://catalog.example.com"
}
~~~

Good tooling detects that `timeout` requires type `Duration`, highlights the exact error location, suggests a fix, and links to the `timeout` field reference. Users do not have to wait until runtime to catch configuration errors.

## 1. Tooling in the DSL Ecosystem

Tooling is more than an editor plugin. It spans the entire set of tools used across authoring and operating DSL programs.

| Tool | Role |
|---|---|
| CLI | Parse, validate, compile, run, and inspect |
| Syntax highlighter | Colorize tokens and structural elements |
| Language server | Completion, hover, diagnostics, and navigation |
| Formatter | Standardize source presentation |
| Linter | Flag style, maintainability, or policy issues |
| Debugger | Inspect execution, breakpoints, and state |
| Documentation tool | Generate and search reference docs |
| Schema validator | Validate configurations against schemas |
| Build integration | Connect the DSL to build pipelines |
| Migration tool | Transform source files or configurations across versions |

### 1.1. CLI

The CLI is the common entry point for parsing, checking, compiling, executing, formatting, or inspecting programs.

### 1.2. IDEs and editors

IDEs provide syntax highlighting, completion, navigation, quick fixes, and live diagnostics while users edit source files.

### 1.3. Language server

A language server standardizes language services so multiple editors can share a single backend.

### 1.4. Debugging and observability

Debuggers and execution inspectors reveal how a program ran, why a branch was taken, and how data flowed across steps.

### 1.5. CI/CD tooling

Build integration runs formatting checks, validation, compilation, and policy checks inside pipelines.

## 2. Dimensions of Tooling Quality

Tooling quality spans multiple dimensions that sometimes conflict.

| Quality dimension | Evaluation question |
|---|---|
| Correctness | Does the tool understand syntax and semantics accurately? |
| Accuracy | Are diagnostics and completions precise? |
| Responsiveness | Does the tool respond fast enough on large projects? |
| Consistency | Do the CLI, IDE, and compiler agree on meaning? |
| Discoverability | Can users find the capabilities they need? |
| Usability | Are outputs easy to understand and act upon? |
| Reliability | Does the tool stay stable with broken files or missing dependencies? |
| Compatibility | Is the tool compatible across editors, OSes, and DSL versions? |
| Accessibility | Does the tool support keyboard navigation and assistive technology? |
| Maintainability | Is the tool easy to extend and keep up to date? |

### 2.1. Correctness

Tooling must reflect DSL semantics faithfully. Completion must not suggest fields invalid in the current context; formatting must not alter meaningful statement order.

### 2.2. Responsiveness

Users expect near-instant feedback in editors. Tools need incremental processing, cancellation, and per-request work bounds.

### 2.3. Consistency

A file accepted by the IDE yet rejected by the CLI erodes trust. Tools should share the same parser, semantic model, and version configuration.

### 2.4. Reliability

Tools must handle incomplete source files, large files, missing dependencies, and actively edited projects without crashing.

### 2.5. Maintainability

Tooling needs clean APIs, adequate test coverage, and compatibility mechanisms as grammars or compilers evolve.

## 3. CLI Quality

The CLI is heavily used in local development, scripting, and CI.

### 3.1. Command design

Commands and options need consistent, predictable names and thorough help text.

~~~text
dsl parse project.dsl
dsl check project.dsl
dsl format --check project.dsl
dsl compile project.dsl --output build/
dsl run project.dsl --environment staging
~~~

### 3.2. Exit codes

The CLI should return stable exit codes. CI pipelines should rely on exit codes instead of parsing free-form text messages. Parse, validation, compilation, and execution failures can map to distinct codes if specified by the CLI contract.

### 3.3. Standard output and standard error

Successful results or machine-readable output can go to `stdout`. Diagnostics and progress logs usually go to `stderr` so scripts can capture primary output cleanly.

### 3.4. Machine-readable output

JSON or structured output enables CI, editors, and automation to consume diagnostics without brittle text parsing.

### 3.5. Stable output

Do not change machine-readable output schemas without versioning. Human-readable messages can improve over time, while automation expects stable schemas.

### 3.6. Help and examples

The CLI should provide per-command help, complete examples, option defaults, and links to reference docs.

### 3.7. Offline behavior

Commands like `parse` and `format` should generally work offline unless remote dependency resolution is required. When a command requires network access, inform the user clearly.

### 3.8. Configuration precedence

The CLI should display or explain precedence across command-line flags, config files, environment variables, and defaults.

## 4. Syntax Highlighting

Syntax highlighting helps users recognize source structure faster.

### 4.1. Token categories

Highlighters can distinguish keywords, identifiers, strings, numbers, operators, comments, types, and annotations.

### 4.2. Lexical accuracy

Highlighters should rely on a lexer or grammar matching the parser's rules. Simple regular expressions often mis-highlight multiline strings or nested constructs.

### 4.3. Incomplete source

Editors routinely hold incomplete source files. Highlighters must tolerate unclosed brackets, unterminated strings, or partially typed blocks.

### 4.4. Theme compatibility

Token scopes must be clean so different editor themes render appropriately. Avoid hardcoding fixed colors.

### 4.5. Performance

Highlighting should update incrementally over changed regions rather than re-parsing the entire project on every keystroke unless necessary.

## 5. Language Server

A language server delivers language intelligence to editors over a shared protocol.

Common capabilities:

- Diagnostics.
- Completion.
- Hover information.
- Go to definition.
- Find references.
- Rename symbol.
- Document symbols.
- Formatting.
- Code actions.
- Semantic tokens.

### 5.1. Shared language core

The language server should share the same frontend and semantic analyzer as the CLI/compiler, adding indexes or caches for interactive responsiveness.

### 5.2. Document lifecycle

The server receives open, change, save, and close notifications. Track document versions so stale analysis results are never applied to newer text.

### 5.3. Incremental updates

Editors send incremental text edits. The server can update syntax trees or invalidate only affected scopes.

### 5.4. Request cancellation

Outdated completion or diagnostic requests should be cancelled when the user keeps typing. Cancellation prevents wasted CPU work.

### 5.5. Workspace awareness

The language server must understand project roots, modules, import paths, and dependencies to resolve symbols across files.

### 5.6. Capability negotiation

Editors differ in supported features. The server must negotiate capabilities instead of assuming every client supports identical features.

### 5.7. Server lifecycle

The server must handle startup, shutdown, restarts, and crash recovery cleanly. Keep logs separate from the protocol channel so framing is never corrupted.

## 6. Code Completion

Completion suggests valid constructs, fields, symbols, or values at the cursor position.

### 6.1. Context-aware completion

Suggestions must adapt to cursor location:

- Top-level: modules, services, or workflows.
- Inside an `endpoint` block: `scheme`, `hostname`, `port`, and `timeout`.
- Inside expressions: variables, functions, and operators.
- After `import`: accessible modules or packages.

### 6.2. Type-aware completion

When a field expects `Duration`, completion should prioritize duration literals or type-compatible expressions.

### 6.3. Scope-aware completion

Suggest only variables and functions visible within the current scope.

### 6.4. Ranking

The most relevant suggestions should appear first. Ranking can weigh context, prefix match, symbol kind, and usage frequency where appropriate.

### 6.5. Snippets

Snippets can insert a complete block with placeholders:

~~~text
service "name" {
    endpoint = "https://..."
    timeout = 5s
}
~~~

### 6.6. Invalid completions

Avoid suggesting deprecated or inaccessible fields without clear labels. When offered to assist migration, distinguish them visually from current APIs.

## 7. Hover, Navigation, and Symbol Indexing

Navigation features help users understand large programs.

### 7.1. Hover

Hover tooltips can display symbol types, documentation, default values, deprecation notices, and source locations.

### 7.2. Go to definition

From a reference, users can jump directly to its declaration in the same file or another module.

### 7.3. Find references

Lists every usage of a symbol, distinguishing reads, writes, imports, and calls where applicable.

### 7.4. Rename

Renaming must operate on symbol identity rather than plain string matching, avoiding corrupting string literals or unrelated identifiers.

### 7.5. Symbol index

A project index stores symbols, types, file locations, and dependencies, updating incrementally as files change.

### 7.6. Cross-file resolution

Import and module resolution must follow the exact same rules as the compiler so navigation never jumps to the wrong symbol.

## 8. Diagnostics and Error Presentation

Diagnostics help users spot and resolve errors in source code or configurations.

### 8.1. Diagnostic structure

A diagnostic should contain:

- Error or warning code.
- Severity.
- Message.
- Source range.
- Related locations, if applicable.
- Suggested actions or documentation links.

### 8.2. Precise source ranges

Underlines should point to the exact offending token or expression rather than highlighting an entire file when a specific span is known.

### 8.3. Actionable messages

Messages should explain what is wrong and suggest how to fix it—for instance, an unknown property error can suggest similarly named properties when confidence is high.

### 8.4. Related information

When an error stems from conflicting declarations, diagnostics can point to both the current declaration and the prior declaration.

### 8.5. Severity

Distinguish `error`, `warning`, `information`, and `hint`. Do not elevate every style issue to a compilation error.

### 8.6. Error recovery

Tooling must continue analyzing the remainder of the source after a syntax error so users still receive useful downstream diagnostics.

### 8.7. Avoiding diagnostic cascades

A single parse error can trigger numerous spurious semantic errors. Analyzers should recognize error nodes and suppress noisy secondary diagnostics.

### 8.8. Quick fixes

Quick fixes can add missing fields, fix typos, insert imports, or rewrite deprecated syntax. Only offer automated fixes when the outcome is deterministic and safe.

### 8.9. Diagnostic stability

Error codes and structured outputs must remain stable so IDEs, CI, and automation can rely on them.

## 9. Formatter Quality

A formatter standardizes source layout to reduce irrelevant noise during code reviews.

### 9.1. Deterministic formatting

Identical source input and formatter version should yield identical output, eliminating machine-to-machine diff noise.

### 9.2. Idempotence

Formatting an already formatted file must produce no further changes:

~~~text
format(format(source)) = format(source)
~~~

### 9.3. Semantics preservation

A formatter changes only presentation. It must never reorder statements when order matters, alter literals, or strip meaningful comments.

### 9.4. Configuration

Options such as indent width, line width, brace style, and trailing commas need consistent defaults. Too many options increase maintenance costs.

### 9.5. Comment preservation

The formatter must preserve comments and keep them attached to the right AST nodes, maintaining positions for declaration comments.

### 9.6. Partial formatting

Editors may request formatting over a selected range. Avoid modifying code outside that range beyond required structural alignment.

### 9.7. Format check

The CLI can provide a check-only mode so CI detects unformatted files without mutating them.

## 10. Linters and Static Analysis

Linters flag style, maintainability, reliability, or policy issues that grammars and type checkers do not necessarily catch.

### 10.1. Rule categories

Rules can be grouped into:

- Style.
- Correctness.
- Performance.
- Security.
- Maintainability.
- Compatibility.

### 10.2. Static analysis

Analyzers can detect unused variables, unreachable branches, deprecated functions, risky operations, or disallowed dependencies.

### 10.3. Rule severity

Every rule should have a severity and controlled override support. Mandatory security policies must not be disableable through ordinary project config.

### 10.4. Suppression

Suppressions should have narrow scopes, documented reasons, and optional expiration. Avoid disabling an entire rule globally to silence one warning.

### 10.5. False positives

False positives erode user trust. Rules should rely on accurate semantic data and offer a clear mechanism to report analyzer bugs.

### 10.6. Rule configuration

Linter configurations should support versioning, default profiles, and project- or directory-level overrides.

## 11. Refactoring and Code Actions

Refactorings restructure programs while preserving behavior.

Common operations:

- Rename symbol.
- Extract variable.
- Extract function.
- Inline variable.
- Organize imports.
- Convert deprecated syntax.
- Add missing fields.
- Update type annotations.

### 11.1. Semantic refactoring

Refactorings must rely on symbol and type information. Naive text search-and-replace corrupts identifiers or string literals.

### 11.2. Preview

For multi-file edits, tooling should display a diff preview before applying changes.

### 11.3. Atomic edits

A refactoring should apply edits as a single unit to avoid leaving half-migrated state if one file write fails.

### 11.4. Code actions

Code actions can attach to diagnostics or selected code ranges. Action titles should clearly state what change will happen.

### 11.5. Behavior preservation

Refactorings must preserve semantics, evaluation order, comments, and source mappings appropriately.

## 12. Debuggers and Execution Tooling

Debuggers expose runtime execution rather than showing only final output.

### 12.1. Breakpoints

Breakpoints can attach to source lines, statements, or DSL nodes. The runtime maps breakpoints to instructions or execution plan nodes.

### 12.2. Step execution

Debuggers can support step into, step over, step out, and continue.

### 12.3. Variable inspection

Users can inspect variable values, types, and current scopes. Secrets and sensitive data must be redacted.

### 12.4. Call stack

The call stack should present DSL functions and host calls clearly while linking back to source locations.

### 12.5. Source maps

When a DSL compiles to bytecode or another language, source maps link generated instructions back to original DSL lines.

### 12.6. Execution traces

Traces can record rules, tasks, branches, or host operations executed. Bound trace sizes and omit sensitive data.

### 12.7. Deterministic replay

For workflow or rule DSLs, replay helps reproduce bugs when the runtime captures inputs, dependency versions, and external responses.

### 12.8. Debug mode overhead

Debug instrumentation can slow execution. Distinguish debug builds from production execution behavior.

## 13. Documentation Tooling

Documentation tooling automates generating, checking, and searching DSL docs.

### 13.1. API reference generator

Generates signatures, types, defaults, and deprecation metadata directly from the symbol registry.

### 13.2. Example runner

Code examples can execute in CI pipelines to catch outdated syntax or APIs.

### 13.3. Link checker

Verifies internal anchors, reference links, and external URLs.

### 13.4. Versioned documentation

Users must be able to read reference docs matching their active language/compiler version.

### 13.5. Search

Search should index keywords, symbols, fields, error codes, and aliases.

### 13.6. IDE integration

Hover tooltips and completions can pull documentation metadata from the same source as the reference website.

## 14. Schema Validation and Configuration Tooling

For configuration DSLs, schemas power both editor assistance and CI checks.

### 14.1. Schema

Schemas describe properties, types, required constraints, defaults, enums, and nested objects.

### 14.2. Schema-driven completion

Editors can suggest valid properties and values directly from the schema.

### 14.3. Validation

Validators check types, ranges, unknown properties, and cross-field constraints.

### 14.4. Schema versions

Schemas must be tied to DSL/runtime versions so files are not validated against rules that differ from the deployment target.

### 14.5. Custom validation

Some constraints depend on domain or host context and cannot be expressed purely in static schemas. Tooling can invoke a semantic validation service.

### 14.6. Secret-aware tooling

Editors and CLIs must not require fetching live secrets merely to show completion or validate structure. Separate secret resolution from static analysis wherever possible.

## 15. Shared Language Services

A critical architectural decision is sharing a single language core across the compiler, CLI, and IDE.

### 15.1. Single source of truth

The lexer, parser, type checker, and symbol resolver should share one implementation. If the IDE uses a separate parser, accepted syntax can diverge from the compiler.

### 15.2. Shared diagnostics

Diagnostic codes, severities, and source spans should originate in the core. Each client only formats them for its presentation layer.

### 15.3. Shared semantic model

Completion, hover, navigation, and validation must query the same symbol/type model for consistent results.

### 15.4. Different execution modes

The IDE may run the analyzer in an incomplete or tolerant mode while the compiler runs in strict mode. Both modes should still share the foundational grammar and semantics.

### 15.5. API boundaries

Tooling APIs should avoid exposing mutable internal ASTs if consumers retain references over time. Immutable snapshots or query APIs make lifecycles cleaner.

## 16. Incremental Analysis and Project Indexing

Large projects cannot afford full re-parsing and re-analysis on every tiny edit.

### 16.1. Document-level caching

Retain parse and semantic results per document, keyed by document version.

### 16.2. Incremental parsing

When part of a file changes, the parser can reuse unaffected syntax nodes if supported by the implementation.

### 16.3. Dependency invalidation

If module A imports module B and B changes, A's semantic results may require recomputation. A dependency graph bounds invalidation scope.

### 16.4. Project index

An index stores symbols and import graphs so navigation and completion avoid scanning every file repeatedly.

### 16.5. Cancellation and stale results

When a newer document version arrives, cancel older requests. If an older computation finishes late, discard its stale result.

### 16.6. Background work

Workspace-wide indexing or remote dependency resolution can run in the background. The UI should indicate pending status without blocking typing.

### 16.7. Cache invalidation

Cache keys must include language version, compiler version, dependency revisions, and any configuration affecting semantics.

## 17. Performance and Responsiveness

Tooling runs concurrently with typing. Small repeated delays noticeably degrade UX.

### 17.1. Latency budgets

Set distinct response targets for highlighting, completion, hover, and full workspace indexing. Not every request needs the same latency target.

### 17.2. Fast paths

Prefix-based completion or syntax highlighting can rely on lexical data before full semantic analysis completes.

### 17.3. Lazy resolution

Avoid resolving every remote dependency while the user edits an unrelated file. Resolve lazily when a feature requires it.

### 17.4. Bounded work

Bound file sizes, recursion, diagnostic counts, and request durations to prevent editor freezes.

### 17.5. Background indexing

Large indexing jobs should run in the background with progress reporting and cancellation.

### 17.6. Memory management

Document snapshots, ASTs, and symbol indexes can consume substantial memory. Apply eviction policies and manage reference lifecycles.

### 17.7. Measure real workloads

Benchmark large workspaces with many modules, deep dependency graphs, and incomplete files. Parser microbenchmarks alone do not reflect real UX.

## 18. Compatibility and Portability

Tooling must operate across editors, operating systems, and DSL versions.

### 18.1. Editor protocols

A language server enables reusing one backend across editors, though capability checks and client implementation quirks must still be tested.

### 18.2. OS portability

Path separators, file watchers, case sensitivity, and process behavior differ across OSes. Tooling should use platform abstractions.

### 18.3. Runtime versions

An IDE may support multiple DSL versions. Workspaces should declare their target version so the language server applies the matching grammar.

### 18.4. Plugin compatibility

IDE plugins and language servers may ship independently. Maintain a version matrix or protocol negotiation.

### 18.5. Offline development

Tooling in restricted-network environments must cache packages, reference docs, and compiler artifacts according to policy.

### 18.6. Graceful degradation

If an editor lacks support for an advanced feature, the server should still deliver core capabilities such as diagnostics and completion whenever possible.

## 19. Accessibility and User Experience

Good tooling serves diverse workflows and user accessibility needs.

### 19.1. Keyboard navigation

Primary actions must be reachable by keyboard with customizable shortcuts.

### 19.2. Screen readers

Diagnostics, completions, and navigation entries need meaningful text labels rather than relying solely on color or icons.

### 19.3. Color contrast

Syntax themes need sufficient contrast and must not rely exclusively on color to distinguish token types.

### 19.4. Clear messages

Error messages should use plain, understandable language instead of raw stack traces or internal class names.

### 19.5. Progressive disclosure

Surface essential information first; detailed stack traces or raw metadata can expand on demand.

### 19.6. Predictable interaction

Quick fixes, formatters, and refactorings should behave predictably and provide previews for wide-ranging edits.

## 20. Tooling Security

Tooling reads source files, loads plugins, resolves dependencies, and contacts external services. It needs the same security rigor as the compiler/runtime.

### 20.1. Untrusted projects

Never automatically run build scripts or plugins from an untrusted project simply because a user opened the folder in an IDE.

### 20.2. Plugin permissions

Plugins must declare permissions and receive only least-privilege access.

### 20.3. Secret redaction

Diagnostics, logs, hover popups, and debug inspections must never leak tokens or credentials.

### 20.4. Dependency resolution

Package registries and dependency metadata must be authenticated. Never let tooling fetch and execute untrusted code without policy controls.

### 20.5. Resource exhaustion

Huge files, deep nesting, or complex expressions can make the language server spike CPU/memory. Enforce limits and cancellation.

### 20.6. Workspace trust

Prompt users to trust a workspace before enabling side-effecting features such as task execution or plugin activation.

## 21. Testing and Quality Assurance for Tooling

Tooling requires testing at the functional, protocol, and UX levels.

### 21.1. Unit tests

Test the lexer, parser, completion ranking, formatter, and diagnostic span mapping.

### 21.2. Golden tests

Store input and expected output fixtures for formatting, diagnostics, or generated docs. Review golden updates whenever semantics change.

### 21.3. Protocol tests

Test language server requests/responses, cancellation, document versioning, and lifecycle states.

### 21.4. Editor integration tests

Verify real behavior in supported editors, including completion, hover, rename, and code actions.

### 21.5. Large workspace tests

Test workspaces with numerous files, deep dependencies, and rapid edits to catch performance regressions.

### 21.6. Fault injection

Simulate compiler crashes, unavailable dependencies, file watcher failures, and network timeouts.

### 21.7. Accessibility tests

Verify keyboard workflows, screen reader labels, and contrast ratios.

### 21.8. Regression tests

Keep fixtures for reported tooling bugs to ensure they never recur.

## 22. Metrics for Measuring Tooling Quality

Tooling quality can be tracked through technical metrics and user feedback.

### 22.1. Responsiveness

Track p50, p95, and p99 latency for completion, hover, diagnostics, and formatting.

### 22.2. Reliability

Track crash rates, request failures, server restarts, and cancellation failures.

### 22.3. Accuracy

Measure false-positive and false-negative rates of diagnostics and completions against curated fixtures or verified reports.

### 22.4. Adoption

Track usage of the formatter, language server, quick fixes, and doc search where telemetry is permitted.

### 22.5. User feedback

Track bug reports, resolution times, and recurring friction points.

### 22.6. Privacy

Collect minimal telemetry and avoid transmitting source code or sensitive identifiers without explicit consent and clear policy.

## 23. Trade-Offs in Tooling Design

Good tooling balances accuracy, speed, feature breadth, and maintenance cost.

### 23.1. Strict vs. tolerant parsers

Strict parsers fit batch compilers. Tolerant parsers fit editors handling incomplete code. Both can share a grammar while differing in recovery strategies.

### 23.2. Full analysis vs. incremental analysis

Full analysis is simple and easily stays consistent. Incremental analysis scales better on large projects at the cost of complex invalidation and stale-state handling.

### 23.3. Local vs. remote language services

Local servers avoid network dependencies and keep source code on-device. Remote services can share indexes or compute, yet raise privacy, latency, and availability demands.

### 23.4. Rich diagnostics vs. noise

Many warnings can help catch issues, yet too many warnings cause users to ignore diagnostics. Choose clear severities and suppression policies.

### 23.5. Configurability vs. consistency

Too many formatter or linter options fragment project styles. Strong defaults with limited overrides are easier to govern.

### 23.6. Plugin extensibility vs. safety

Plugins expand capabilities while adding trust boundaries, compatibility matrices, and support burdens.

### 23.7. Feature breadth vs. maintainability

Adding a debugger, refactorings, or semantic indexing requires substantial engineering. Prioritize features by user impact on daily workflows.

## 24. End-to-End Example: Diagnostics in the IDE

A user writes a configuration:

~~~text
service "catalog" {
    port = "eighty"
    timeout = 5s
}
~~~

A tooling pipeline can process it as follows:

1. The syntax highlighter recognizes the `service` block, string literal, and duration literal.
2. The language server receives the updated text document version.
3. The frontend parses source text into an AST.
4. The semantic analyzer determines that `port` expects `Integer`.
5. The analyzer emits a diagnostic targeting the string literal.
6. The IDE displays the error message and underlines the source range.
7. Completion or a quick fix may suggest valid numeric values.
8. When the user edits it to `8080`, the server re-analyzes the document and clears the old diagnostic.

Sample diagnostic:

~~~text
DSL-TYPE-004:
Expected Integer for property 'port', found String.
~~~

Crucially, the IDE and CLI must share identical type rules. If the IDE accepts a file that the CLI rejects, users face two conflicting interpretations.

## 25. Example: Formatter and Format Check

Input:

~~~text
service "catalog"{port=8080
timeout=5s}
~~~

Formatted output:

~~~text
service "catalog" {
    port = 8080
    timeout = 5s
}
~~~

The formatter should produce deterministic output and preserve semantics. CI can run:

~~~bash
dsl format --check .
~~~

If files violate standard formatting, the command exits non-zero and lists which files need updating, without mutating files in check-only mode.

## 26. Example: Context-Aware Completion

Inside a block:

~~~text
endpoint "catalog" {
    |
}
~~~

The tool can suggest:

- `scheme`
- `hostname`
- `port`
- `basePath`
- `tls`
- `timeout`

Inside an expression:

~~~text
if customer.
~~~

The tool should suggest fields of type `Customer` from the semantic model rather than listing unrelated symbols across the workspace that are out of scope.

## 27. Example: Tooling Architecture

An architecture can separate layers as follows:

~~~text
Editor
  |
  v
Language Server
  |
  +----> Document Manager
  |
  +----> Workspace Index
  |
  +----> Language Core
             |
             +----> Lexer / Parser
             |
             +----> Semantic Analyzer
             |
             +----> Formatter
             |
             +----> Documentation Registry
~~~

The CLI can share the same Language Core:

~~~text
CLI
 |
 v
Language Core
~~~

Sharing one core keeps parsing, diagnostics, and semantic rules consistent across editors and CI.

## 28. Process for Building Tooling

A practical workflow may follow these steps:

1. Gather workflows and pain points from DSL users.
2. Select capabilities with the highest impact.
3. Define the shared language core API.
4. Specify the protocol and document lifecycle.
5. Build diagnostics and source mapping before advanced features.
6. Add completion, hover, and navigation.
7. Add a formatter, linter, and code actions.
8. Measure latency and memory on representative workspaces.
9. Verify compatibility across editors and DSL versions.
10. Collect user feedback and iterate based on data.

### 28.1. Start with diagnostics

Accurate diagnostics deliver immediate value by helping users catch mistakes early.

### 28.2. Reuse before duplicating

Before building a custom parser or type checker for tooling, check whether the compiler core can expose the needed services.

### 28.3. Optimize measured bottlenecks

Measure request latency and memory allocations before optimizing. Slow completion may stem from workspace indexing rather than parsing.

### 28.4. Ship incrementally

Release feature groups incrementally to lower risk and gather early feedback.

## 29. Tooling Anti-Patterns

**Separate IDE and compiler parsers.** Both tools can accept different syntax, causing errors that appear only at build time.

**Using regex for semantic tasks.** Regex suits simple lexical hints, not parsing or symbol resolution.

**Full workspace re-analysis on every keystroke.** Causes severe editor lag on large projects.

**Not cancelling stale requests.** Outdated diagnostic results can overwrite newer ones while wasting CPU.

**Diagnostic messages exposing only internal exceptions.** Leaves users clueless about how to fix the issue.

**Non-idempotent formatter.** Files change on every format pass, generating noisy diffs.

**Text-based rename.** Corrupts string literals or unrelated symbols sharing the same name in other scopes.

**Quick fixes without previews for large edits.** Users cannot verify which files will change.

**Language server logging onto the protocol stream.** Debug text corrupts protocol message framing.

**Unversioned structured output schemas.** CI and plugins break whenever structured diagnostics change.

**Ignoring accessibility.** Tools usable only via mouse or color cues exclude users.

**Excessive source telemetry.** Creates privacy risks and erodes user trust.

**Too many formatter options.** Every project invents its own style, raising support overhead.

## 30. Principles for Building Quality Tooling

1. Share the grammar and semantic core with the compiler.
2. Treat diagnostics as structured APIs, not plain text.
3. Preserve source spans and document versions across every stage.
4. Support incomplete source files and error recovery.
5. Use incremental analysis, cancellation, and stale-result guards.
6. Keep completion context-aware, scope-aware, and type-aware.
7. Keep formatting deterministic, idempotent, and semantics-preserving.
8. Base refactorings on symbol identity.
9. Provide source maps and execution metadata for debuggers.
10. Give the CLI stable exit codes and machine-readable outputs.
11. Strip secrets and sensitive data from diagnostics, logs, and telemetry.
12. Test protocols, large workspaces, compatibility, and accessibility.
13. Monitor latency, reliability, accuracy, and user feedback.
14. Balance feature breadth against maintenance cost.

## 31. Key Takeaways

- Tooling spans CLI, IDE, language server, formatter, linter, debugger, documentation, and build integration.
- Tooling quality is measured across correctness, responsiveness, consistency, reliability, compatibility, accessibility, and maintainability.
- CLIs need clear commands, stable exit codes, structured output, and predictable offline behavior.
- Syntax highlighting should use an accurate lexer/grammar and tolerate incomplete source.
- Language servers must manage document lifecycles, incremental updates, cancellation, and workspace indexes.
- Completions must be context-, type-, and scope-aware.
- Diagnostics require precise source ranges, actionable messages, and stable error codes.
- Formatters must be deterministic, idempotent, and semantics-preserving.
- Linters and static analysis require severities, scoped suppressions, and false-positive control.
- Refactorings must use symbol identity and preview large edits.
- Debuggers need breakpoints, source maps, variable inspection, and execution traces.
- Sharing one language core ensures the CLI, IDE, and compiler interpret the DSL consistently.
- Tooling must measure performance, test compatibility, protect workspace security, and support accessibility.
- Tooling design is a continuous trade-off among accuracy, speed, features, and maintenance cost.

## 32. Self-Check Questions

1. Which tools belong to DSL tooling, and which lifecycle stages do they support?
2. What are the key dimensions of tooling quality?
3. Why does a CLI need stable exit codes and structured output?
4. Should syntax highlighting use a lexer or regular expressions? Why?
5. How must a language server manage document versions and request cancellation?
6. How do context-aware, type-aware, and scope-aware completion differ?
7. Which fields should a helpful diagnostic contain?
8. How should a formatter guarantee determinism, idempotence, and semantics preservation?
9. How do linter goals differ from compiler type-checker goals?
10. Why can symbol renaming not rely on plain text replacement?
11. How do source maps help a debugger when a DSL compiles to IR or bytecode?
12. How can documentation tooling share metadata with the IDE?
13. How do incremental analysis and project indexing keep large workspaces responsive?
14. What security risks arise when opening untrusted projects or plugins?
15. Which metrics should be tracked to assess responsiveness and reliability?
16. Analyze the trade-off between strict and tolerant parsers.
17. Design the diagnostic pipeline from parser to IDE when a field has a type mismatch.
18. Propose a tooling architecture sharing a single language core across CLI, IDE, and CI.
