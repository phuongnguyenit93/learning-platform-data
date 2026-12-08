# Tool API Documentation

A DSL (Domain-Specific Language) usually comes with a suite of tools enabling users to write, check, compile, format, run, or deploy programs. That toolchain may provide a command-line interface (CLI), programming libraries, HTTP APIs, plugin interfaces, a language server, compiler APIs, and configuration formats. Users need to know what each API does, how to invoke it, what inputs it takes, what outputs it produces, what errors may occur, and what constraints must be respected.

**Tool API documentation** is the system of documentation describing the interfaces exposed by DSL tools to users or other tools. Good documentation helps readers locate the right API, understand semantics, use it safely, handle errors, and upgrade when interfaces evolve.

For example, a DSL tool might provide a CLI:

~~~text
dsl check project.dsl
dsl format --write project.dsl
dsl compile --target wasm project.dsl
dsl run --profile development project.dsl
~~~

API documentation must explain:

- Which commands exist and the purpose of each command.
- Which arguments and options are required or optional.
- Default values, types, and valid value sets.
- Which files or resources are read or written.
- Outputs, exit codes, and diagnostic formats.
- Required permissions and side effects.
- How to use it in scripts or CI.
- Compatibility across versions.

Within the **Documentation and Learning** chapter, tool API documentation bridges the implementation and users. It does not merely list function names or command syntax; it specifies a reliable contract for integrating, automating, and operating the tooling.

## 1. What Is Tool API Documentation?

An API is the interface surface a component publishes to consumers. For a DSL toolchain, APIs may include:

- CLI commands and flags.
- Public library functions, classes, and types.
- HTTP endpoints.
- Compiler, parser, and AST interfaces.
- Plugin or extension points.
- Language Server Protocol capabilities.
- Build task APIs.
- Configuration schemas.
- File formats and artifact interfaces.

Tool API documentation describes these interfaces so users can look them up and apply them effectively.

### 1.1. API Documentation vs. User Guides

Different documentation types serve distinct goals:

| Documentation Type | Primary Question | Content |
|---|---|---|
| API reference | What does this interface accept and do? | Signatures, options, types, responses, errors |
| User guide | How should I use the tool to complete a task? | Workflows, examples, best practices |
| Tutorial | How do I get started step by step? | Hands-on lessons with concrete outcomes |
| Concept guide | Why does the system work this way? | Models, semantics, architecture |
| Troubleshooting | How do I resolve errors? | Diagnostics, causes, fixes |
| Release notes | What changed in this version? | Features, fixes, deprecations, breaking changes |

An API reference should be accurate and complete about the interface. Tutorials can focus on a common path so beginners learn quickly. The two complement rather than replace each other.

### 1.2. Documentation Is Part of the API Contract

If the CLI promises exit code 2 for syntax errors, scripts can depend on that rule. If a library promises a function returns a specific type, consumers can integrate against that type. Documentation is therefore part of the public contract.

### 1.3. Audiences

A DSL tool can serve multiple groups:

- DSL authors.
- Developers integrating the CLI into CI.
- Plugin builders.
- Compiler backend developers.
- Administrators operating services.
- Security or platform teams.

Each group needs different information. Documentation should organize APIs into clear groups rather than dumping everything into one hard-to-search list.

## 2. Goals of API Documentation

Tool API documentation should help readers:

1. Find the right interface for the task at hand.
2. Understand inputs, outputs, and behavior.
3. Use APIs validly.
4. Predict side effects and required permissions.
5. Handle errors without reading the implementation.
6. Automate tasks using scripts or CI.
7. Check versions and compatibility.
8. Know when to migrate to another API.

### 2.1. Discoverability

API names, command groups, and navigation should reflect the domain. Users should not need to know internal class names to find common operations.

### 2.2. Accuracy

Every signature, option, default, and output must match the released tool version. Incorrect documentation can cause integration failures even when the implementation works properly.

### 2.3. Completeness

Do not document only the happy path. Cover invalid inputs, errors, permissions, timeouts, output formats, and critical limits.

### 2.4. Actionability

Examples should be runnable or easily adapted into runnable examples. Readers need to know which directory commands run in, which files are created, and what results to expect.

### 2.5. Maintainability

Documentation should be managed alongside source or API schemas, versioned, and automatically verified to reduce drift.

## 3. Classifying APIs in a DSL Toolchain

A DSL toolchain may expose multiple API layers.

~~~mermaid
flowchart TD
    U[Tool users] --> C[CLI API]
    U --> L[Library API]
    A[Automation] --> H[HTTP API]
    P[Plugin developers] --> X[Extension API]
    E[Editors] --> S[Language Server API]
    C --> T[Compiler and runtime]
    L --> T
    H --> T
    X --> T
    S --> T
~~~

### 3.1. CLI API

Includes commands, subcommands, positional arguments, flags, environment variables, configuration files, and exit codes.

### 3.2. Library API

Includes packages, public types, functions, constructors, exceptions, callbacks, and lifecycles.

### 3.3. HTTP API

Includes endpoints, methods, request/response schemas, authentication, status codes, pagination, and rate limits.

### 3.4. Compiler API

May provide parsing, analysis, compilation, emission, diagnostics, AST visitors, or intermediate representations.

### 3.5. Plugin API

Describes registering extensions, lifecycle callbacks, capabilities, compatibility versions, and sandbox boundaries.

### 3.6. Editor and Language Server API

A language server may support completion, hover, go-to-definition, references, diagnostics, formatting, rename, and semantic tokens. Documentation must state capabilities, request/response formats, and behavior on incomplete source.

### 3.7. Configuration API

Describes configuration files, schemas, environment variables, defaults, precedence, and migrations.

## 4. Information Architecture of Documentation

A usable documentation set typically contains:

~~~text
docs/
    getting-started/
    concepts/
    tutorials/
    guides/
    reference/
        cli/
        library/
        http/
        compiler/
        plugins/
        configuration/
    examples/
    troubleshooting/
    migration/
    release-notes/
~~~

### 4.1. Getting Started

Explains installation, environment prerequisites, and first actions. Do not force beginners to read the entire API reference before running a single example.

### 4.2. Concepts

Explains foundational concepts such as project, module, workspace, profile, target, artifact, compiler phase, and execution context.

### 4.3. Guides

Task-oriented guides: validating a project, CI integration, building a plugin, writing a custom backend, or configuring a language server.

### 4.4. Reference

Organized by API family with dedicated pages per command, type, or operation.

### 4.5. Examples

Small snippets and sample projects helping readers apply interfaces to concrete situations.

### 4.6. Troubleshooting

Explains error codes, common causes, and resolutions.

### 4.7. Migration and Release Notes

Describes changes across versions, deprecation timelines, and upgrade steps.

## 5. Standard Structure of an API Reference Page

An API reference page should follow a consistent layout so readers know where to look.

Typical sections:

1. API name and purpose.
2. Availability and version.
3. Signature or command syntax.
4. Parameters, options, and types.
5. Defaults and constraints.
6. Return value or output.
7. Side effects and permissions.
8. Errors and diagnostics.
9. Examples.
10. Compatibility notes.
11. Related APIs.

Example command page:

~~~text
Command: dsl check

Purpose:
    Parse and validate DSL source without applying changes.

Syntax:
    dsl check [OPTIONS] <FILE...>

Arguments:
    FILE    One or more source files.

Options:
    --format <text|json>
    --strict
    --config <PATH>

Exit codes:
    0  Validation succeeded.
    1  Validation errors were found.
    2  Invocation or configuration error.
~~~

This is an illustrative example. Actual documentation must reflect the command implementation.

### 5.1. Purpose

State what task the command or function solves. Avoid simply repeating the API name in a generic sentence.

### 5.2. Availability

Note required packages, editions, platforms, feature flags, or versions if the API is not present in all distributions.

### 5.3. Signature

Show full syntax, including optional arguments, generic types, or callbacks when present.

### 5.4. Parameter Table

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| FILE | Path | Yes | — | Source file |
| --format | Enum | No | text | Output format |
| --strict | Boolean | No | false | Enable strict validation |

### 5.5. Return Value

For library APIs, describe return types, nullability, ownership, mutability, and exceptions. For CLIs, describe stdout, stderr, output files, and exit codes.

### 5.6. Side Effects

Explicitly state whether the API creates files, writes caches, makes network calls, modifies resources, or changes state.

### 5.7. Related APIs

Link to related APIs such as check, format, compile, run, and diagnostics.

## 6. CLI Documentation

The CLI is often the first interface users interact with in a DSL toolchain. CLI documentation must serve both interactive users and automation scripts.

### 6.1. Command Hierarchy

Example:

~~~text
dsl
  init
  check
  format
  compile
  run
  test
  plugin
  config
~~~

Each command should have its own reference page in addition to an overview page listing command groups.

### 6.2. Positional Arguments

Describe ordering, multiplicity, glob behavior, and relative path handling.

### 6.3. Options and Flags

For each option, state:

- Short and long names.
- Data type.
- Required or optional.
- Default.
- Whether repeatable.
- Any conflicting options.
- Fallback environment variable if any.

### 6.4. Option Precedence

If the CLI reads configuration files, environment variables, and command-line flags, describe precedence order. For example, an explicit flag may override an environment variable, but document the actual implementation.

### 6.5. Working Directory

Explain whether paths resolve relative to the current working directory, project root, or configuration file.

### 6.6. Exit Codes

Exit codes are a critical contract for shell scripts and CI. Document codes for success, validation failure, invocation errors, cancellation, and internal failures.

### 6.7. stdout and stderr

State where machine-readable data goes. For example, JSON output should go to stdout, while diagnostics or progress can go to stderr. Do not let progress text corrupt JSON streams if JSON output is promised.

### 6.8. Shell Completion

If the CLI supports completion, documentation can show installation steps for PowerShell, Bash, or Zsh and note limitations.

## 7. Library API Documentation

Library APIs are invoked from code and therefore need exact type and behavior descriptions.

Example signature:

~~~typescript
parseSource(
  source: string,
  options?: ParseOptions
): ParseResult
~~~

### 7.1. Packages and Imports

State package names, versions, module paths, and installation commands. If multiple packages exist such as core, compiler, and plugin SDK, explain each package's responsibility.

### 7.2. Public Types

Describe fields, constructors, enum variants, generic parameters, and mutability. Distinguish public types from internal implementation types.

### 7.3. Lifecycle

A compiler object might need initialization, repeated compilations, closing, or disposal. Documentation must state whether objects are thread-safe and reusable across requests.

### 7.4. Exceptions and Result Types

Specify whether the API reports errors via exceptions, result objects, callbacks, or diagnostic collections. Clarify which errors are thrown and which are returned in results.

### 7.5. Ownership and Resource Cleanup

If the API returns streams, file handles, or native resources, explain who is responsible for closing them and when.

### 7.6. Thread Safety

Explicitly state whether objects can be invoked concurrently. Do not leave users guessing from implementation details.

## 8. HTTP API Documentation

HTTP API references are typically based on OpenAPI or an equivalent schema.

An operation must describe:

- HTTP method and path.
- Path, query, and header parameters.
- Request body.
- Authentication and authorization.
- Success responses.
- Error responses.
- Pagination.
- Rate limits.
- Idempotency.
- Timeout and retry expectations.

Example:

~~~yaml
paths:
  /projects/{projectId}/validate:
    post:
      summary: Validate a DSL project
      parameters:
        - name: projectId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Validation completed
        "400":
          description: Invalid request
        "401":
          description: Authentication required
        "429":
          description: Rate limit exceeded
~~~

### 8.1. Authentication

Explain how tokens are issued, required scopes, expiration, and refresh flows if applicable. Do not include real secrets in examples.

### 8.2. Authorization

Describe required roles or permissions for operations. Successful authentication does not mean the caller can access every project.

### 8.3. Pagination

State max page size, cursor format, ordering guarantees, and behavior when cursors expire.

### 8.4. Rate Limits

Describe quota scopes, responses when exceeded, and Retry-After headers if present.

### 8.5. Idempotency

For operations creating resources or triggering actions, describe idempotency keys, scope, and retention windows.

### 8.6. API Versioning

Explain how versions are selected, support windows, and deprecation rules.

## 9. Compiler and Parser API Documentation

A compiler API can expose DSL processing stages to other applications.

Example:

~~~java
ParseResult parse(SourceText source, ParseOptions options);
AnalysisResult analyze(AstNode ast, AnalysisOptions options);
CompilationResult compile(SourceText source, CompileOptions options);
~~~

### 9.1. Input Model

Describe SourceText, file identity, language version, encoding, and include resolvers.

### 9.2. Parse Results

Explain AST, diagnostics, partial trees, success state, and source maps.

### 9.3. Analysis Results

Describe symbol tables, type information, dependency graphs, and semantic diagnostics if exposed publicly.

### 9.4. Compile Results

State generated artifacts, metadata, warnings, and failure modes.

### 9.5. Incremental Compilation

If the API supports incremental parsing or compilation, describe cache lifetimes, invalidation, edit ranges, and concurrency.

### 9.6. Cancellation and Resource Limits

State deadlines, cancellation tokens, source size limits, AST limits, and behavior when budgets are exceeded. Users need to know whether the API returns ResourceLimitExceeded or a timeout result.

### 9.7. Version Compatibility

If ASTs or IR are exposed, state language versions and compiler API versions. Do not assume serialized ASTs are readable across all versions.

## 10. Plugin and Extension API Documentation

Plugin APIs enable extending the compiler, editor, generator, or runtime. Documentation must describe both capabilities and security boundaries.

Example interface:

~~~typescript
interface DslPlugin {
  name: string;
  apiVersion: string;
  initialize(context: PluginContext): void;
  analyze(module: ModuleNode): Diagnostic[];
}
~~~

### 10.1. Plugin Lifecycle

Describe loading, initialization, callbacks, shutdown, and error handling.

### 10.2. Registration

Explain how to register commands, functions, rules, parser extensions, or backends.

### 10.3. Context

State data and services provided to plugins, such as loggers, source managers, or artifact writers.

### 10.4. Capabilities

Specify what files, networks, environment variables, or outputs a plugin is allowed to read or write.

### 10.5. Compatibility

State plugin API versions, supported compiler ranges, and behavior when versions are incompatible.

### 10.6. Resource Limits

Document timeouts, memory, CPU, output, and concurrency limits. If plugins run in a sandbox, describe exposed capabilities.

### 10.7. Error Isolation

Explain whether plugin exceptions fail the whole compilation or only that plugin, and which diagnostics are emitted.

## 11. Language Server and Editor Integration Documentation

The Language Server Protocol (LSP) lets editors communicate with DSL tooling. Documentation should describe server installation, capabilities, and behavior.

Common features:

- Diagnostics.
- Completion.
- Hover.
- Go to definition.
- Find references.
- Rename.
- Document symbols.
- Formatting.
- Semantic tokens.
- Code actions.

### 11.1. Capabilities

State supported features and protocol versions. Distinguish static capabilities from dynamic registration.

### 11.2. File and Workspace Support

Explain file extensions, URI schemes, multi-root workspaces, and how the server resolves modules.

### 11.3. Partial Source

Editors frequently send incomplete source. Documentation must clarify whether the parser supports partial ASTs, continuous diagnostics, and cancellation.

### 11.4. Configuration

Describe editor settings, project configuration, and precedence.

### 11.5. Troubleshooting

Guide users on inspecting logs, checking executable paths, protocol versions, and workspace roots when the language server fails to start.

## 12. Configuration API Documentation

Tool configuration is also an API. Users need to know keys, types, defaults, scopes, and precedence.

Example:

~~~yaml
compiler:
  languageVersion: "2"
  strict: true
  diagnostics:
    format: "json"
  cache:
    enabled: true
    directory: ".dsl-cache"
~~~

### 12.1. Schema

Every key needs:

- Name.
- Type.
- Required/optional.
- Default.
- Valid values or ranges.
- Description.
- Scope.
- Introduced version.
- Deprecated version if applicable.

### 12.2. Precedence

If configuration comes from files, environment variables, CLI flags, and API options, clearly state which source takes precedence.

### 12.3. Unknown Keys

The tool may reject unknown keys or emit warnings. Document this behavior so typos are not silently ignored.

### 12.4. Secret Configuration

Explain how to reference secret providers and redaction behavior. Discourage placing raw credentials directly in config files.

### 12.5. Migration

When keys are renamed or semantics change, provide migration guidance and deprecation windows.

## 13. Describing Data Types and Schemas

API documentation must explain data types according to DSL semantics, not just type names.

Example:

| Type | Meaning | Example |
|---|---|---|
| String | Unicode text | "staging" |
| Boolean | True/false value | true |
| Integer | Whole number | 3 |
| Decimal | Decimal number | 12.50 |
| Duration | Time span | 30s |
| ByteSize | Storage capacity | 512Mi |
| Path | File/directory path | ./src |
| Enum | Value from fixed set | "strict" |
| Reference | Declaration reference | network.backend |
| Optional<T> | Value may be missing | null or absent per contract |

### 13.1. Units

Duration and byte sizes must specify units, conversions, and precision. For example, MB and MiB are not identical.

### 13.2. Nullability

Distinguish absent, null, and empty fields. This is critical information for serializers and consumers.

### 13.3. Enums

List valid values and behavior on encountering unknown values. Note case sensitivity.

### 13.4. References

Explain resolution, scope, namespaces, and errors when targets do not exist.

### 13.5. Collections

Describe list ordering, uniqueness, map key types, and maximum sizes if applicable.

## 14. Diagnostic and Error Code Documentation

DSL tools typically emit diagnostics when source is invalid, configuration is missing, or operations fail.

Example:

~~~text
error DSL101: Unknown attribute 'repilcas'.
  --> services/api.dsl:4:5
  |
4 |     repilcas = 3
  |     ^^^^^^^^
  |
  = help: Did you mean 'replicas'?
~~~

### 14.1. Diagnostic Structure

Describe:

- Code.
- Severity.
- Message.
- Primary source range.
- Related locations.
- Help or suggestions.
- Documentation links.

### 14.2. Error Categories

Distinguish:

- Invocation errors.
- Lexical/syntax errors.
- Semantic/type errors.
- Configuration errors.
- Permission errors.
- Resource limits.
- Network/dependency errors.
- Internal failures.

### 14.3. Machine-Readable Output

If the CLI supports JSON or SARIF, documentation must describe schemas and versions. Scripts should rely on codes or stable fields rather than parsing human-readable text.

### 14.4. Exit Code Mapping

State how diagnostics affect exit codes. For instance, whether warnings fail commands under strict mode.

### 14.5. Privacy

Diagnostics must not reveal secrets, sensitive file contents, or internal paths beyond what is necessary.

## 15. Examples and Code Samples

Examples are vital to API documentation. Users usually grasp interfaces faster when seeing a complete call alongside its output.

### 15.1. Minimal Examples

The smallest example should demonstrate one capability:

~~~text
dsl check service.dsl
~~~

### 15.2. Complete Examples

Complete examples should include:

- Source or input.
- Command/API call.
- Expected output.
- Generated files if any.
- How to verify success.

### 15.3. Copyable Examples

Code samples should be copyable and runnable with minimal edits. Use clear placeholders for tokens or endpoints and never embed real secrets.

### 15.4. Expected Output

Show stable output parts. If outputs contain timestamps or random IDs, mark variable fields.

### 15.5. Error Examples

Error examples help users understand how the tool responds and how to handle issues. Include invalid inputs and permission failures where relevant.

### 15.6. Multi-Language Samples

If a library API supports Java, Kotlin, TypeScript, or Python, provide examples in each supported language. Never copy code and change syntax without testing it.

### 15.7. Example Versioning

Tag examples with tool or language versions. Outdated examples must be updated or clearly marked.

## 16. Coordinating Tutorials, Guides, and References

Beginners usually need a tutorial before reading a detailed reference.

### 16.1. Tutorials

Tutorials walk learners through a complete goal, such as creating a project, writing DSL, running checks, and compiling.

### 16.2. Task-Oriented Guides

Guides solve specific tasks such as integrating the CLI into CI or building a plugin. They should link to references for individual APIs.

### 16.3. References

References answer exact questions about signatures, options, types, and behavior. They should be concise, structured, and complete.

### 16.4. Concept Guides

Concept guides explain the model behind an API. For example, resource lifecycles or compiler phases help users understand why options exist.

### 16.5. Linking Between Documentation Types

An API page should link to:

- The first tutorial using the API.
- Guides for common use cases.
- Concepts explaining semantics.
- Troubleshooting for common errors.
- Migration guides for versions.

## 17. Auto-Generated API Documentation

Parts of API documentation can be generated from source or schemas.

Generation sources:

- Doc comments in source code.
- Type metadata.
- OpenAPI/AsyncAPI.
- JSON Schema.
- CLI command definitions.
- Plugin manifests.
- Grammar or compiler metadata.

### 17.1. Advantages

- Reduces signature drift.
- Updates as APIs change.
- Creates consistent navigation.
- Supports multiple output formats.
- Integrates into CI.

### 17.2. Limitations

Generated references usually capture types and short descriptions, yet cannot fully explain behavior, trade-offs, side effects, or use cases on their own. Editorial content is needed.

### 17.3. Single Source of Truth

If an API is defined via a schema, prefer generating references from that schema. Avoid maintaining two manual sources that can diverge.

### 17.4. Reviewing Generated Docs

When API source changes, CI can regenerate docs and inspect diffs. Reviewers must check whether public API changes are clearly explained.

### 17.5. Versioned Output

Generated documentation must match the exact package/tool version. Do not let a latest page describe an API different from the binary users are running.

## 18. Doc Comments and Naming

Doc comments next to declarations can feed reference generation.

Example:

~~~java
/**
 * Parses a complete DSL source document.
 *
 * @param source source text encoded as Unicode
 * @param options parser options and language version
 * @return parse tree and diagnostics
 */
ParseResult parse(SourceText source, ParseOptions options);
~~~

### 18.1. Write by Behavior

Describe what the function actually does rather than merely repeating its name. For example, "Parses a complete source document and returns syntax diagnostics" is more helpful than "Parse source".

### 18.2. Naming Consistency

Names in documentation must match the API. If the API uses projectRoot, do not call it workspacePath on another page if the two concepts differ.

### 18.3. Terminology

Build a glossary for terms such as module, workspace, target, artifact, profile, and environment. Use them consistently across tutorials, references, and diagnostics.

### 18.4. Parameter Descriptions

State semantics, valid ranges, defaults, and effects. For boolean options, clarify behavior when true and when false.

### 18.5. Deprecation Annotations

If an API is deprecated, record its replacement, deprecation start version, and planned removal timeline if decided.

## 19. API Versioning and Compatibility

Tool APIs evolve over time. Documentation must show which interfaces belong to which versions and how to handle changes.

### 19.1. API Versions

Versions may apply to package semver, CLI major versions, HTTP path versions, plugin API versions, or DSL language versions. These versions need not match one another.

### 19.2. Compatibility Matrix

A table can show:

| Tool version | Language version | Plugin API | Status |
|---|---|---|---|
| 3.x | 1, 2 | 2 | Supported |
| 4.x | 2, 3 | 3 | Current |
| 2.x | 1 | 1 | End of support |

This is an example; use actual product versions.

### 19.3. Breaking Changes

Breaking changes may include:

- Removing commands or options.
- Changing defaults.
- Changing exit codes.
- Changing field types or nullability.
- Changing diagnostic codes.
- Changing plugin lifecycles.
- Changing AST nodes or serialized formats.

### 19.4. Deprecation

Deprecation notices need:

- Legacy API.
- Replacement.
- Reason.
- Deprecation start version.
- Support window.
- Migration instructions.

### 19.5. Migration Guides

Migration guides should provide before/after examples and note behavioral differences rather than only listing renamed options.

### 19.6. Changelogs

Release notes should categorize Added, Changed, Fixed, Deprecated, and Removed. List only changes affecting users or API consumers.

## 20. Security and Resource Behavior Documentation

Tool APIs may read files, make network calls, execute plugins, create artifacts, or deploy resources. Documentation must state critical permissions and limits.

Information needed:

- Filesystem permissions.
- Network access.
- Authentication and authorization.
- Secret handling.
- Sandbox behavior.
- CPU, memory, and timeout limits.
- Request size and rate limits.
- Output size.
- Audit behavior.
- Side effects and destructive operations.

### 20.1. Security-Sensitive Options

Options such as allow-network, execute-plugin, or apply-to-production must clearly describe impact and defaults. Avoid vague names that obscure granted permissions.

### 20.2. Least Privilege

Guide users to run tools with least-privilege identities. Do not use admin credentials in examples merely to make commands run.

### 20.3. Secrets

Explain how to pass secrets via secret managers or proper environment injection. Warn against logging tokens or committing secrets to repositories.

### 20.4. Resource Limits

Documentation must publish user-facing limits, how limit breaches are signaled, and retry or cancellation behavior.

### 20.5. Destructive APIs

Commands that delete or replace resources must state targets, scope, side effects, and confirmation mechanisms.

## 21. Error Handling and Troubleshooting Documentation

A good API reference documents potential errors; troubleshooting helps users resolve them.

Example:

~~~text
Error: DSL_CONFIG_NOT_FOUND

Cause:
The tool could not locate a project configuration file.

Check:
1. Confirm the current working directory.
2. Pass --config with an explicit path.
3. Verify the file is readable.
~~~

### 21.1. Stable Error Codes

Error codes should be more stable than message text. Scripts and monitoring should rely on codes or structured fields.

### 21.2. Causes and Remedies

List common causes and verification steps. Do not assert a single cause when multiple possibilities exist.

### 21.3. Diagnostic Links

Diagnostics can include URLs to detailed documentation pages. Links must be version-aware if semantics change.

### 21.4. Debug Mode

Explain what extra information debug or verbose mode outputs and whether it may expose paths or sensitive data.

### 21.5. Support Bundles

If the tool can generate a support bundle, documentation must state which files are collected, how to redact them, and how to inspect them before sharing.

## 22. Accessibility, Search, and Navigation

API documentation is often long and consulted quickly. Navigation and accessibility directly impact discoverability.

### 22.1. Search

Search should support command names, classes, error codes, options, synonyms, and domain terms.

### 22.2. Navigation

Menus should reflect the API hierarchy. Breadcrumbs show readers whether they are in the CLI, compiler, or plugin reference.

### 22.3. Anchors

Every important command, type, and parameter should have a stable anchor for linking from issues, code reviews, or diagnostics.

### 22.4. Tables

Parameter tables need clear headers and must not rely on color alone to convey meaning. On small screens, tables need scrolling or responsive layouts.

### 22.5. Code Blocks

Attach language tags for syntax highlighting. Ensure code samples are screen-reader friendly and do not use color as the sole carrier of information.

### 22.6. Language

Use short sentences, consistent terminology, and expand acronyms on first use. For multilingual documentation, manage versions so translations do not describe outdated APIs.

## 23. Organizing Examples and Sample Projects

A sample project can demonstrate using multiple APIs together.

Example structure:

~~~text
examples/
    hello-dsl/
    custom-validator/
    cli-ci-integration/
    compiler-library/
    language-server/
    plugin-extension/
~~~

### 23.1. Example READMEs

Each example should include:

- Goal.
- Setup requirements.
- How to run.
- Expected output.
- How to reset or clean up.
- Supported versions.

### 23.2. No Secrets

Use placeholders and instructions for creating test credentials. Never commit real tokens.

### 23.3. Small vs. Full Examples

Small examples teach individual APIs. Full samples show how multiple APIs combine in realistic projects.

### 23.4. Example Maintenance

Samples must be built/tested periodically. Broken older examples should be fixed or version-marked rather than leaving learners to copy outdated code.

## 24. Docs as Code

Docs as code manages documentation with workflows close to source code:

- Stored in version control.
- Reviewed via pull requests.
- Assigned owners.
- Checked with lint and link checkers.
- Tested with code samples.
- Built into previews.
- Published with releases.

### 24.1. Benefits

Documentation evolves alongside APIs, preserves history, and undergoes review. Developers can update docs directly inside pull requests rather than opening separate tickets.

### 24.2. Docs Versioning

Each major tool release can have a matching doc set. Users need to locate documentation matching their installed version.

### 24.3. Documentation Previews

Pull requests can generate previews so reviewers check navigation, code blocks, links, and rendered pages.

### 24.4. Ownership

API owners are responsible for reference accuracy; documentation teams or technical writers can assist with structure, wording, and usability.

## 25. Automated Documentation Checks

API documentation needs automated checks to reduce drift.

Check types:

- Markdown linting.
- Link checking.
- Code block syntax checks.
- Example build/test runs.
- API schema validation.
- Generated docs diffs.
- CLI help snapshots.
- Signature consistency.
- Spelling and terminology.
- Version metadata.

### 25.1. CLI Help Consistency

Compare CLI help output with reference docs or generate reference docs from the same command definitions. If help changes, CI can require doc updates.

### 25.2. OpenAPI Validation

Validate OpenAPI documents against the specification and test generated clients/servers.

### 25.3. Example Tests

Run commands or compile samples in CI using fixtures. Use temporary directories so user workspaces are never modified.

### 25.4. Link Checking

Check internal links and anchors. External links may be temporarily unavailable and need retries or dedicated policies.

### 25.5. Generated References

Generate API docs from source/schemas and catch unreviewed diffs.

### 25.6. Do Not Let Linters Judge Content Quality

Linters catch formatting, broken links, or mechanical issues. Reviewers still must evaluate correctness, clarity, and completeness of explanations.

## 26. Process for Writing an API Page

A helpful workflow:

1. Identify audience and use cases.
2. Identify public contract and version.
3. Read authoritative source or schema.
4. List signature, parameters, types, and defaults.
5. Verify outputs, side effects, and error behavior.
6. Write purpose and syntax.
7. Add parameter/return tables.
8. Add a minimal example and output.
9. Add security/resource/permission notes.
10. Link guides, concepts, and troubleshooting.
11. Run examples and validation tools.
12. Review with the API owner.
13. Publish under the matching version.

### 26.1. Start from User Questions

Users commonly search documentation with questions such as "how do I validate a project?", "which option switches output to JSON?", or "why won't my plugin load?". Page structure should answer those questions directly.

### 26.2. Distinguish Facts from Recommendations

Clearly state which behaviors are guaranteed and which are recommendations or best practices. Do not turn a common usage pattern into an API guarantee.

### 26.3. Verify Against Implementation

Verify defaults, exit codes, and side effects against the implementation or executable contract. Never infer them solely from option names.

### 26.4. Technical and Editorial Review

API owners verify semantics; technical writers review clarity, structure, and discoverability.

## 27. Managing Documentation Updates When APIs Change

When an API changes, related documentation must be updated in the same change.

A pull request may include:

- Source/API schema changes.
- Tests.
- Generated references.
- Updated examples.
- Migration notes.
- Release notes.

### 27.1. Additive Changes

Adding a command or optional parameter requires updating the reference and examples.

### 27.2. Default Changes

Changing defaults can affect existing scripts. Clearly document old/new behavior and migration recommendations.

### 27.3. Removals

When removing an API, keep deprecation notices or redirect to replacements for an appropriate transition period. Avoid leaving old links pointing to empty pages.

### 27.4. Documentation Version Skew

Latest docs may describe APIs absent from the tool version a user has installed. Display a version selector or compatibility banner.

### 27.5. Changelogs and Migration Guides

Changelogs summarize changes; migration guides explain how to transition. Both serve distinct purposes.

## 28. Metrics for Documentation Quality

Quantitative signals can highlight confusing areas in docs:

- Zero-result search queries.
- Unclicked search results.
- Page exits following an error search.
- Helpful/not-helpful feedback.
- Click-throughs to troubleshooting pages.
- Sample execution success rates.
- Recurring issues or support tickets.
- API adoption and deprecated usage.

### 28.1. Do Not Optimize Solely for Page Views

A heavily viewed page may reflect a frequent error or confusing navigation. Page views alone do not prove documentation quality.

### 28.2. Feedback Loop

Combine search analytics, support issues, developer interviews, and API usage to prioritize updates.

### 28.3. Privacy

Analytics should minimize collecting personal data, tokens, or DSL source content. Avoid logging search queries containing secrets or private code unnecessarily.

## 29. Common Mistakes in Tool API Documentation

| Mistake | Consequence | Fix |
|---|---|---|
| Only listing function names | Readers do not understand behavior | Describe purpose, inputs, outputs, and errors |
| Omitting defaults | Users rely on wrong assumptions | Document defaults and precedence |
| Omitting side effects | Scripts modify files or resources unexpectedly | Clarify read/write/network/deploy behavior |
| Missing exit codes | CI struggles to interpret outcomes | Publish stable exit codes |
| Mixing references and tutorials | Hard to look up quickly | Separate references, guides, and tutorials |
| Non-runnable examples | Learners waste time fixing samples | Test samples in CI |
| Secrets in examples | Credentials may leak | Use placeholders and secret managers |
| Unversioned docs | Users read the wrong API version | Publish docs per release |
| Missing error examples | Hard to handle real failures | Document error codes and remediation |
| Missing permission notes | Integrations fail or get over-privileged | Document auth, roles, and capabilities |
| Unreviewed generated docs | Machine output may be confusing | Combine generation and editorial review |
| Manually copying signatures | Easily drifts from source | Generate from schemas/source |
| Broken links | Users cannot find related info | Run link checks in CI |
| Missing migration guides | Upgrades become hard and risky | Provide before/after and compatibility notes |
| Inconsistent naming | Readers misunderstand the domain | Maintain glossary and terminology reviews |
| Missing resource limits | Scripts exceed quotas | Publish limits and exceedance behavior |

## 30. Comprehensive Example: CLI Documentation for a DSL Tool

Suppose the tool provides the command:

~~~text
dsl compile <PROJECT>
    --target <TARGET>
    --output <DIR>
    --profile <PROFILE>
    --format <text|json>
~~~

A reference page could be written as:

### Purpose

Compiles a DSL project into an artifact for the selected target. The command only generates outputs in the specified directory and does not deploy artifacts to target environments.

### Syntax

~~~text
dsl compile <PROJECT> [OPTIONS]
~~~

### Arguments

| Argument | Type | Required | Description |
|---|---|---|---|
| PROJECT | Path | Yes | Project directory or manifest |

### Options

| Option | Type | Default | Description |
|---|---|---|---|
| --target | Enum | Tool default | Target backend |
| --output | Path | build/output | Output directory |
| --profile | String | default | Configuration profile |
| --format | Enum | text | Diagnostic output format |

### Exit Codes

| Code | Meaning |
|---|---|
| 0 | Compilation succeeded |
| 1 | Source or semantic errors |
| 2 | Invalid invocation or configuration |
| 3 | Resource limit or timeout |
| 4 | Internal tool failure |

### Example

~~~text
dsl compile ./orders \
    --target wasm \
    --profile production \
    --output ./dist
~~~

Expected result:

~~~text
Compilation succeeded.
Artifact: ./dist/orders.wasm
Diagnostics: 0 errors, 1 warning
~~~

### Side Effects and Permissions

The command reads project source, configuration, and permitted dependencies. It writes artifacts to the output directory. If the backend needs to download dependencies, network access must be configured per policy. The command does not modify deployment environments.

### Errors

- Project manifest does not exist.
- Unsupported target.
- Unresolvable dependency.
- Source contains syntax or semantic errors.
- Output directory is not writable.
- Resource budget exceeded.

This example shows how a strong API page combines syntax, parameters, defaults, output, exit codes, side effects, and errors.

## 31. API Documentation Review Checklist

When reviewing an API page, check:

- Are the audience and purpose clear?
- Are the API name and version accurate?
- Is the signature or syntax complete?
- Are parameter types, required status, defaults, and constraints documented?
- Are return values or output schemas clear?
- Are side effects, permissions, and resource limits stated?
- Are error codes, exit codes, and retry behavior explained?
- Are examples runnable and free of secrets?
- Are links to guides, concepts, and troubleshooting appropriate?
- Are compatibility and deprecations updated?
- Does generated content match the implementation?
- Are navigation and anchors easy to find?

A checklist aids reviews, yet does not replace verifying behavior against the implementation or tests.

## 32. Process for Building Tool API Documentation

A project can follow these steps:

1. **Inventory APIs:** CLI, library, HTTP, compiler, plugin, language server, and configuration.
2. **Identify audiences:** DSL authors, integrators, plugin authors, operators, and administrators.
3. **Establish sources of truth:** source annotations, API schemas, OpenAPI, grammars, or command definitions.
4. **Design information architecture:** getting started, concepts, guides, reference, examples, and troubleshooting.
5. **Standardize reference templates:** purpose, syntax, parameters, outputs, errors, permissions, and examples.
6. **Specify types and semantics:** nullability, defaults, units, versions, and constraints.
7. **Document operational behavior:** side effects, timeouts, resource limits, retries, and cancellation.
8. **Create examples:** minimal, complete, error, and integration samples.
9. **Automate generation:** generate references from source/schemas where appropriate.
10. **Automate checks:** lint, links, schemas, generated diffs, and example tests.
11. **Review with API owners:** verify contracts and compatibility.
12. **Version and publish:** tie docs to tool releases.
13. **Monitor feedback:** search, support issues, and usage.
14. **Maintain migrations:** deprecations, breaking changes, and version transitions.

## 33. Criteria for Good Tool API Documentation

Good tool API documentation tells readers exactly which interfaces are supported, how to call them, valid inputs, outputs, errors, and operational impacts. It is organized for quick lookup, linked to usage guides, and versioned alongside the product.

Key questions:

- Are CLI, library, HTTP, compiler, and plugin APIs clearly categorized?
- Does each API have a purpose, signature, and parameter table?
- Are defaults, precedence, and validation rules documented?
- Are return values, output schemas, and exit codes clear?
- Are side effects, permissions, and resource limits described?
- Are error codes and remediations searchable?
- Are examples runnable and accurately versioned?
- Do generated docs rely on trustworthy data sources?
- Are compatibility, deprecations, and migrations published?
- Can users locate APIs via search, anchors, and navigation?
- Is documentation verified alongside CI and releases?
- Is user feedback used to improve documentation?

Tool API documentation is part of the user experience and usage contract of a DSL toolchain. When interfaces are accurately described, backed by runnable examples, explicit about errors and side effects, and managed by version, users can integrate and automate tools with fewer false assumptions. A strong documentation system makes APIs easy to discover, learn, operate, and evolve while preserving compatibility for consumers.
