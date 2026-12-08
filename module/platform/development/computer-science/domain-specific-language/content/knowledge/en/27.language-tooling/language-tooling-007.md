# Project Generator

In a Domain-Specific Language (DSL) ecosystem, a **project generator** is a tool that initializes a new project from user selections and configurations. It scaffolds the directory layout, configuration files, boilerplate source code, dependencies, documentation, examples, and everything needed for users to start developing or deploying a DSL-based application.

For example, a user wanting to build an order-processing service with a DSL can run a project creation command, choose Java as the target, `service` as the application type, PostgreSQL as the database, and a test setup. The project generator creates a consistently structured workspace complete with sample DSL files, build config, adapter source code, and run instructions.

~~~text
dsl create project don-hang-service
    --template java-service
    --database postgres
    --package com.example.order
~~~

The output might look like:

~~~text
don-hang-service/
  dsl/
    order-model.dsl
    shipping-policy.dsl
  src/
    main/
      java/
    test/
      java/
  config/
    application.yml
  build.gradle
  README.md
  .gitignore
~~~

A project generator helps users get started quickly, reduces initial configuration mistakes, and enforces uniform structure across projects. In a DSL toolchain, it also connects the language with the runtime, compiler, code generator, IDE, libraries, and deployment platform. To be useful, the tool must generate a project that can be understood, built, and run; record applied selections; and allow customization without breaking future template upgrades.

## 1. What is a Project Generator?

A project generator is a tool that automates creating the initial skeleton for a project. It takes inputs such as project name, application type, template, target platform, and selected features, then combines template files with configuration data to build a workspace.

A project generator can create:

- Directory structure and source files.
- Sample DSL files with starter models or policies.
- Compiler, runtime, and generator configurations.
- Build scripts and dependencies.
- Development, testing, and deployment configs.
- Documentation, examples, and run commands.
- IDE, formatter, linter, and language server settings.
- Test skeletons, fixtures, and sample data.
- Project management metadata, versions, and template provenance.

### 1.1. Project Generator vs. Code Generator

A code generator translates a DSL model or program into specific artifacts such as Java classes, SQL schemas, or JSON. A project generator creates the entire project scaffold, typically spanning many related artifacts and configurations.

The two tools work together: the project generator sets up the initial workspace and configuration; the code generator then reads DSL models in that workspace to emit code or schemas.

### 1.2. Project Generator vs. Single-File Template

A file template generates one file from a context. A project generator coordinates multiple templates, computes paths, selects components, resolves dependencies, and writes out a complete project.

### 1.3. Project Generator vs. Package Manager

A package manager installs and manages dependencies. A project generator may declare dependencies in build files or invoke the package manager to initialize an environment, but their responsibilities differ. The generator determines initial structure and config; the package manager resolves versions, downloads, and updates packages.

### 1.4. Project Generator vs. Cloning a Project

Cloning a repository copies an existing project verbatim. A generator builds a new project from parameterized templates, letting users choose features and customize names, packages, targets, or configs. Templates may live in a repository, but outputs are tailored to inputs.

## 2. Role in the DSL Ecosystem

A DSL comes with many tools: parser, semantic analyzer, compiler, interpreter, code generator, runtime, plugins, and IDE support. The project generator creates the starting point where all these pieces work together.

### 2.1. Bootstrapping the DSL Environment

Users may not know which libraries to install, how to configure the compiler, or where to place DSL files. The generator lays down structure and settings suited to the chosen use case.

### 2.2. Standardizing Project Architecture

Projects created from the same template share directory layouts, module naming, build rules, testing setups, and deployment patterns. This makes support, code review, and automation much easier for teams.

### 2.3. Connecting the DSL to Target Platforms

A DSL may target Java, TypeScript, SQL, or infrastructure configurations. The project generator picks files and dependencies matching the target and configures compile and run steps to invoke the right toolchain.

### 2.4. Providing Runnable Examples

Starter projects teach users how to declare models, policies, workflows, and runtime calls. A working buildable/runnable example teaches far more effectively than isolated syntax snippets.

### 2.5. Supporting Onboarding

Generators minimize the upfront decisions newcomers have to figure out. Users start from a simple working template and expand it rather than assembling everything from scratch.

### 2.6. Laying Groundwork for Automation

CLIs, IDEs, internal developer portals, and CI pipelines can call the same generator API, creating projects consistently across environments.

## 3. Components of a Project Generator

A generator typically comprises several distinct components.

| Component | Role |
|---|---|
| CLI or UI | Collects user choices and presents output |
| Project descriptor | Describes the project, template, and chosen features |
| Template catalog | Lists available templates |
| Template engine | Renders files from templates and context |
| Feature resolver | Determines components and dependencies to include |
| Configuration model | Normalizes user inputs |
| File planner | Computes output paths, contents, and file operations |
| Output writer | Creates directories and writes files |
| Validator | Verifies configuration and generated project |
| Report generator | Summarizes files, choices, and next steps |

### 3.1. Project Descriptor

The descriptor is a structured specification of the project to generate. It can contain the name, DSL version, template ID, target, package, features, dependencies, and environment settings.

### 3.2. Template Catalog

The catalog provides the list of templates along with their purpose, version, compatibility requirements, and configuration options. It may be bundled with the tool or fetched from a managed registry.

### 3.3. Feature Resolver

The feature resolver determines which files, dependencies, and settings are required when a feature is selected. For example, picking REST API may pull in a web framework, controller skeletons, and tests.

### 3.4. File Planner

The file planner computes the full list of output files before writing. It detects duplicate paths, naming collisions, overwrite targets, and conditional files.

### 3.5. Output Writer

The writer creates directories and writes contents. It must enforce encoding, newlines, write permissions, existing-file handling, and cleanup/rollback on partial failure.

## 4. General Workflow

A project generation pipeline typically flows from user selection to output validation:

~~~mermaid
flowchart TD
    A[User requests project] --> B[Select template and target]
    B --> C[Collect configuration]
    C --> D[Validate input]
    D --> E[Resolve features and dependencies]
    E --> F[Build generation context]
    F --> G[Plan output files]
    G --> H[Render templates]
    H --> I[Write to destination]
    I --> J[Validate generated project]
    J --> K[Report next steps]
~~~

### 4.1. Selecting a Template

Users choose a matching project type—such as DSL library, backend service, data pipeline, or infrastructure module. Templates should clearly describe their purpose and included components.

### 4.2. Collecting Configuration

The generator gathers project name, package, target language, database, authentication, test framework, or deployment platform. Values can arrive via CLI flags, interactive prompts, config files, or API calls.

### 4.3. Validating Input

Before creating files, the generator checks names, packages, versions, incompatible selections, and destination write permissions. Errors must be reported before modifying the filesystem.

### 4.4. Resolving Features

The feature resolver computes required components and transitive dependencies. Choosing REST API may require a web runtime; choosing persistence requires a database adapter and connection config.

### 4.5. Rendering and Writing

The generator builds a normalized context, renders templates, plans files, and writes to the destination. Prefer staging in a temporary directory and publishing only once essential steps succeed.

### 4.6. Validating the Project

Check that essential files exist, the descriptor is valid, settings are consistent, and paths are sound. Follow-up build or validation commands can be surfaced; not every generator runs a full build itself.

### 4.7. Reporting Next Steps

Output should list the created directory, commands to install dependencies, run tests, launch the app, and which DSL file to edit first.

## 5. Template Catalog and Project Selection

The template catalog is where users discover supported project types.

### 5.1. Template Metadata

A template should include metadata such as:

- Stable ID and display name.
- Purpose and use-case description.
- Template version.
- Required DSL or runtime version.
- Target platform and toolchain.
- Toggleable features.
- Required and optional parameters.
- License or origin if applicable.
- Support level and maintenance status.

### 5.2. Example Template Descriptor

~~~yaml
id: java-service
name: Java Service
version: 2.1.0
description: Starter project for a DSL-backed service
requires:
  dsl: ">=2.0 <3.0"
  java: ">=21"
features:
  - rest-api
  - persistence
  - tests
parameters:
  packageName:
    type: package
    required: true
~~~

This is an illustrative structure. Real schemas must define field types, version expressions, and feature dependencies.

### 5.3. Categorizing Templates

The catalog can group templates by goal:

| Category | Examples |
|---|---|
| Learning | Tutorial, hello-world, sample DSL |
| Application | Backend service, desktop app, web app |
| DSL tooling | Language server, compiler plugin, formatter |
| Data | ETL pipeline, schema project, analytics job |
| Integration | REST client, message consumer, database adapter |
| Infrastructure | Deployment manifest, infrastructure module |
| Library | DSL extension, domain model package |

### 5.4. Official vs. Community Templates

Official templates are vetted for compatibility and maintenance. Community templates broaden choices, yet require clear provenance, versions, licenses, and trust ratings.

### 5.5. Searching and Filtering

Catalogs can filter by target, language, app type, runtime, database, or experience level. Descriptions should help users pick the right template without reading internal files.

### 5.6. Decoupling from Display Names

Template IDs should remain stable across configs, automation, and logs. Display names can be updated or localized without breaking project descriptors.

## 6. Collecting and Validating Configuration

The project generator turns user answers into a strongly typed configuration model with explicit values.

### 6.1. Required and Optional Parameters

Project name and target are usually required. Description, license, database, or telemetry may be optional. Every optional parameter needs a documented default.

### 6.2. Parameter Types

Parameters can be strings, booleans, enums, versions, package names, paths, URLs, secret references, or multi-select lists. Avoid storing everything as unvalidated strings.

### 6.3. Validation

Validation checks:

- Whether project names are valid for the filesystem and build tools.
- Whether packages or namespaces match target syntax.
- Whether runtime versions are supported.
- Whether selected features are mutually compatible.
- Whether the destination is writable without unintended overwrites.
- Whether config values satisfy domain constraints.

### 6.4. Conditional Questions

Ask for a database only when persistence is selected. Ask for a cloud region only when the template includes cloud deployment. Conditional questions prevent irrelevant clutter and unnecessary prompts.

### 6.5. Interactive and Non-Interactive Modes

Interactive mode asks step by step and can explain choices. Non-interactive mode receives all values via flags or descriptors for CI and scripting.

### 6.6. Defaults and Reproducibility

Defaults should be recorded in the project descriptor or generation report. If defaults change across template versions, the same command could produce a different project; therefore, version templates and allow pinning key options.

### 6.7. Secret Handling

Do not prompt for passwords or tokens and write them directly into source files. Generators can emit placeholders referencing environment variables or secret managers along with instructions for supplying real values.

## 7. Feature Selection and Dependency Resolution

A template often supports optional features. The feature resolver determines the resulting set of files and dependencies.

### 7.1. Independent Features

Some features can be toggled independently, such as a formatter, test framework, or sample data. Selecting them adds corresponding configuration files or dependencies.

### 7.2. Transitive Features

Selecting REST API may pull in an HTTP runtime, JSON serialization, and controller skeletons. Selecting persistence may pull in a database abstraction and migration support.

### 7.3. Dependency Constraints

Two features might require incompatible library versions. The resolver must check constraints prior to rendering build files and report understandable conflicts.

### 7.4. Conflicts

A project may offer mutually exclusive frameworks or authentication mechanisms. Metadata should declare conflicts so the generator rejects invalid combinations.

### 7.5. Implied Features

If feature A requires feature B, the generator can automatically enable B or ask the user to confirm. Report this clearly so users understand why extra dependencies appeared.

### 7.6. Feature Graph

Features and dependencies can be modeled as a graph:

~~~mermaid
flowchart TD
    A[REST API] --> B[HTTP Runtime]
    A --> C[JSON Support]
    D[Persistence] --> E[Database Adapter]
    D --> F[Migration Support]
    G[Tests] --> H[Test Framework]
~~~

The feature resolver traverses the graph, detects cycles, resolves versions, and computes the final feature set.

### 7.7. Dependency Locking

For reproducible projects, the generator can pin exact versions or create a lockfile so future builds do not silently pull in differently behaving versions.

## 8. Directory Structure and Module Organization

Project generators establish a default layout separating sources, tests, configs, and docs.

### 8.1. Simple Structure

~~~text
my-dsl-project/
  dsl/
  src/
  test/
  config/
  docs/
  build.gradle
  README.md
~~~

### 8.2. Multi-Module Structure

Larger projects can split modules:

~~~text
order-platform/
  dsl-model/
  dsl-runtime/
  application/
  integration-tests/
  deployment/
  build.gradle
  settings.gradle
~~~

Each module has clear responsibilities and dependencies. The generator must ensure the module graph has no unintended cyclic dependencies.

### 8.3. Separating Source Files and Generated Files

Maintain distinct directories for hand-edited files and generator-produced artifacts:

~~~text
src/
  main/
    dsl/
    java/
generated/
  java/
  schema/
~~~

Separation prevents overwriting manual edits on subsequent code-generation runs.

### 8.4. Naming Rules

Project, module, package, and file names must be normalized for the target. Detect names that differ in casing yet collide on case-insensitive filesystems.

### 8.5. Configurable Structure

Templates may allow changing root source directories or module names, while preserving sensible defaults so plugins, IDEs, and build tools locate files easily.

## 9. Generating Starter DSL Files

DSL projects usually need one or more sample files showing initial declarations.

### 9.1. Hello-World

Learning templates can create a minimal DSL file:

~~~text
module hello

message greeting {
    text = "Xin chào DSL"
}
~~~

Examples should be small enough for newcomers to grasp with a clear run path.

### 9.2. Domain Model

Application templates can include sample entities or types:

~~~text
entity DonHang {
    id: OrderId primary
    tong_tien: Money<VND>
    trang_thai: OrderStatus
}
~~~

### 9.3. Policies and Workflows

Projects can place policies and workflows in separate files to decouple data models from processing rules. Generators should produce consistent naming and imports.

### 9.4. Intentional Placeholders

Sample files should distinguish valid demo values from placeholders requiring user replacement. Placeholders should not fail the default build unless the template intentionally creates an incomplete exercise.

### 9.5. Feature-Specific Samples

When database support is enabled, generate persistence models; when REST API is enabled, generate sample endpoints; when scheduling is enabled, generate sample schedules. Files must reflect resolved features so configs never reference nonexistent components.

## 10. Generating Build Configuration and Dependencies

New projects need instructions to fetch libraries, compile the DSL, generate code, and run the app.

### 10.1. Build Systems

Generators can support Gradle, Maven, npm, pnpm, Cargo, or custom tools depending on the target. Build files must configure plugins, repositories, dependencies, and basic validation tasks.

### 10.2. Feature-Driven Dependencies

Add only dependencies required by selected features. Projects without database usage should not carry database drivers by default unless requested by the template.

### 10.3. DSL Plugins

Build configurations can declare parser, compiler, or code generator plugins. Plugin versions must align with the language and runtime versions in the descriptor.

### 10.4. Toolchains

If the target requires Java 21 or a specific Node version, configure toolchains explicitly or document prerequisites clearly in README.

### 10.5. Repositories and Dependency Sources

Configure repositories transparently. Never insert untrusted package registries or temporary repositories without the user's knowledge.

### 10.6. Lockfiles

Where the ecosystem supports lockfiles, create them or document how to generate them to stabilize dependency graphs. Update lockfiles under project dependency policies.

### 10.7. Never Embed Secrets in Build Files

Credentials for private package registries or services must not be hardcoded in build scripts. Use environment variables, credential stores, or secret managers.

## 11. Configuring Compiler, Runtime, and Code Generator

A DSL project generator must wire source files to the matching toolchain.

### 11.1. Language Version

The descriptor should record the DSL language version. Parsers and semantic analyzers read the same version to enforce accurate grammar and semantics.

### 11.2. Runtime Targets

Projects can pick runtime profiles such as embedded, server, or distributed. Generate matching dependencies and configs.

### 11.3. Code Generation Targets

If the DSL emits Java or TypeScript, specify target version, package, output directory, and template bundles.

### 11.4. Source Roots

Build tools need to know where DSL files live, where generated files go, and when generators run. Avoid having multiple tasks regenerate the same file without clear dependencies.

### 11.5. Compiler Options

Settings like strict type checking, warning policies, optimization, and source mapping belong in config, with defaults tailored to the template's goal.

### 11.6. Configuration Profiles

Projects can define development, test, and production profiles. Avoid committing secrets or live production values inside sample configs.

## 12. IDE Integration and Developer Tooling

Projects can ship pre-configured settings so editors recognize the DSL right away upon opening the workspace.

### 12.1. Language Server Configuration

Generate configs allowing IDEs to launch the language server or detect file extensions. Use relative paths or managed toolchains rather than machine-specific paths.

### 12.2. File Associations

Declare DSL extensions and grammar metadata so editors provide syntax highlighting, formatting, and completion.

### 12.3. Formatters and Linters

Templates can generate formatter configs, lint rules, and severities matched to the DSL version.

### 12.4. Debug Configuration

If the runtime supports debugging, generate sample launch configs with explicit entry points and environments.

### 12.5. Editor Settings

Workspace settings can define indentation, encoding, newlines, and file exclusions. Avoid overriding unrelated global user preferences.

### 12.6. IDE-Neutral Files

Prefer tool-agnostic configs such as language server metadata or task scripts. If generating IDE-specific files, place them in optional directories and document them clearly.

## 13. Generating Tests, Fixtures, and Examples

Project generators should establish a testing foundation from day one so users can verify changes.

### 13.1. Unit Test Skeletons

Templates can scaffold tests for domain models, helpers, or generated adapters, demonstrating how to initialize the runtime and call components.

### 13.2. DSL Validation Tests

Include valid and invalid fixtures for parser, semantic analyzer, and diagnostic tests, pinned to the project's language version.

### 13.3. Integration Tests

If the project uses a database or message broker, generate test environment configs or test-container setups matching the selected framework.

### 13.4. Golden Tests

For code generators, golden tests save expected outputs to detect template or generator changes and verify artifact stability.

### 13.5. Sample Data

Keep sample data small, free of real personal information, and runnable locally. Use placeholders or environment variables if credentials are needed.

### 13.6. Test Commands

Document test commands in README. Ensure build configs wire test tasks to the right source roots and fixtures.

## 14. Documentation and Guides Generated with the Project

Project generators do more than emit code—initial documentation helps users understand how the project is wired.

### 14.1. README

The README should cover:

- Brief purpose and overview.
- Environment and toolchain prerequisites.
- Dependency installation steps.
- Validation, testing, and run commands.
- Locations of key DSL files.
- How to regenerate artifacts.
- Required environment configuration.
- How to extend or add modules.

### 14.2. Architecture Notes

Complex templates can generate docs outlining modules, dependencies, and execution flows. Docs must reflect actually enabled features rather than inaccurate boilerplate.

### 14.3. Example Gallery

An `examples/` directory can illustrate policies, workflows, queries, or integrations, each annotated with its goal and run command.

### 14.4. Generated Documentation

Generators can synthesize docs from template metadata and project descriptors. Keep docs updated when configurations change so disabled features are not described.

### 14.5. Upgrade Guides

The README can record the template ID and version used, plus instructions for upgrading when new templates release.

## 15. CLI and Interactive Interfaces

Project generators usually expose a CLI for scripting and CI, optionally paired with a UI wizard for beginners.

### 15.1. CLI Command Design

A CLI might provide:

~~~text
dsl templates list
dsl templates show java-service
dsl create project order-service
dsl project validate
dsl project info
~~~

Command names are illustrative. Commands require consistent help, version output, and exit codes.

### 15.2. Interactive Wizard

A wizard can prompt step-by-step for name, template, target, and features, offering short descriptions, clear defaults, and backtracking.

### 15.3. Non-Interactive Mode

CI and automation must run without prompts. All required inputs must pass via flags, descriptors, or environment variables per a documented contract.

### 15.4. Preview

Preview displays the planned template, features, dependencies, and output files prior to creation, letting users catch mistakes before touching the filesystem.

### 15.5. Dry Run

Dry run computes and reports the generation plan without writing files, ideal for testing feature combinations and path layouts.

### 15.6. Exit Codes

The CLI should distinguish invalid inputs, missing templates, file collisions, rendering errors, and write errors. Stable exit codes allow scripts to react reliably.

## 16. Post-Generation Configuration

A project generator creates a starting point, which users then configure for real environments.

### 16.1. Environment Variables

Configuration files can reference environment variables:

~~~yaml
database:
  url: $DB_URL
  username: $DB_USERNAME
  password: $DB_PASSWORD
~~~

This example illustrates referencing. Generators should emit sample configs free of real credentials and instruct users how to supply values.

### 16.2. Local vs. Production Profiles

Local profiles may use database containers or mock data. Production profiles should fetch endpoints and secrets from managed configuration systems.

### 16.3. Protecting User Configuration

Subsequent generator runs or template updates must never overwrite user-modified configs without diffs or merge policies.

### 16.4. Configuration Schemas

Project descriptors and application configs should have schemas enabling editor completion, validation, and hover documentation.

### 16.5. Startup Config Validation

The runtime must validate required fields before execution. A generator can create sample config, but cannot guarantee environment values were provided at runtime.

## 17. Customizing Templates and Extension Points

Teams often need to tailor generated projects to organizational conventions.

### 17.1. Template Overrides

Generators can allow overriding specific files or fragments. Publish extension points so users know which parts can be customized safely.

### 17.2. Hooks

Hooks can run before or after rendering—e.g., formatting files, generating manifests, or updating package names. Bound hook permissions and execution time.

### 17.3. Plugins

Plugins can register templates, feature resolvers, validators, or post-generation actions. Plugins must declare version compatibility and provenance.

### 17.4. Custom Template Repositories

Organizations can host internal catalogs of approved templates. Verify sources, versions, and checksums when fetching remote templates.

### 17.5. Avoid Forking Entire Templates When Unnecessary

Forking an entire template makes receiving upstream fixes and improvements harder. Overriding fragments or parameterizing differences is easier to maintain.

### 17.6. Stable Extension APIs

If plugins rely on internal classes or undocumented directory structures, generator upgrades will break them. Keep extension APIs small, versioned, and documented.

## 18. Upgrading Generated Projects

A project generator can support updates or migrations after initial creation.

### 18.1. Template Versions

Project descriptors should record template ID and version so tools know which scaffold the project started from.

### 18.2. Update vs. Recreate

Recreate builds a new project from scratch. Update applies template changes onto an existing project, accounting for files users have modified.

### 18.3. Three-Way Merge

An update strategy can compare:

- The original template file at the old version.
- The current file potentially edited by the user.
- The new template file.

From these three versions, tools identify auto-mergeable edits and conflicts requiring manual resolution.

### 18.4. Generated File Ownership

A manifest can track generator-managed files and original checksums. During updates, the generator knows which files can be updated safely, which were modified, and which are obsolete.

### 18.5. Breaking Template Changes

Renaming modules, swapping build plugins, or moving source roots can affect scripts and IDEs. Update reports must highlight these changes.

### 18.6. Backups and Previews

Updates should support dry runs, diffs, and backups. Never delete files or overwrite user edits without letting users preview changes.

## 19. Determinism and Reproducibility

A reliable project generator must produce identical layouts given identical inputs, templates, and dependency versions.

### 19.1. Deterministic Generation

Outputs must not depend on unordered map iteration, local timezones, absolute host paths, or current timestamps unless explicitly configured.

### 19.2. Pinning Template Versions

Running with `latest` can produce different results tomorrow. Descriptors should record exact versions or controlled release channels for reproducibility.

### 19.3. Pinning Dependencies

Wide dependency ranges can pull newer versions with altered behavior. Lockfiles or version catalogs keep dependency graphs under control.

### 19.4. Stable File Ordering

Manifests, imports, and module lists should sort deterministically to prevent noisy Git diffs.

### 19.5. Idempotent Initialization

Re-running creation against an existing destination needs clear semantics: reject, update, merge, or verify. Never silently duplicate files or clobber an existing project.

### 19.6. Provenance

Projects can record template ID, template version, generator version, creation date, and selected features. Provenance aids troubleshooting and upgrade planning.

## 20. Safety in File Creation and Hook Execution

Generators manipulate the filesystem and may execute plugins or hooks, requiring strict input and permission controls.

### 20.1. Path Traversal

Project names or parameters must not construct paths escaping the destination. Normalize paths, reject dangerous segments, and verify every output path resides inside the target root.

### 20.2. File Overwrites

If files already exist at the destination, prompt or fail according to policy. Never wipe an entire target directory unless verified as generator-owned.

### 20.3. Symlinks

Symlinks inside a destination can point outside the workspace. Decide whether to follow or reject symlinks and verify resolved targets before writing.

### 20.4. Template Trust

Template engines may support helpers or expressions. For untrusted templates, enforce sandboxing, privilege restrictions, and resource limits.

### 20.5. Hook Execution

Post-generation hooks may run system commands. Execute hooks only from trusted sources, display commands, and enforce proper permissions. Never pass raw user parameters directly to shell commands.

### 20.6. Dependency Sources

Never silently inject unfamiliar repositories or package sources. Templates must declare dependency sources and versions for user inspection.

### 20.7. Secrets and Personal Data

Never put real secrets in starter projects, logs, or reports. Demo data should be synthetic and free of personal information.

## 21. Error Handling and Generation Reports

A generator must separate input errors, template errors, dependency errors, and filesystem errors.

### 21.1. Input Validation Errors

Invalid project or package names must be reported immediately with valid rules and parameter locations.

### 21.2. Template Errors

Templates may miss files, reference undefined variables, or contain syntax errors. Reports should cite template ID, file, and error position when available.

### 21.3. Dependency Conflicts

When features demand incompatible library versions, error messages must show which dependencies introduced which constraints and offer resolution options.

### 21.4. File Conflicts

If destination files exist or two templates target the same path, halt or apply the documented merge policy.

### 21.5. Partial Failures

If a failure occurs partway through writing multiple files, the project may end up half-created. Staging in a temporary directory and committing after validation reduces partial states.

### 21.6. Generation Report

The report should summarize:

- Destination.
- Template ID and version.
- Generator version.
- Enabled and implied features.
- Created or skipped files.
- Declared dependencies.
- Warnings and errors.
- Next commands to build, test, or run.

### 21.7. Exit Status

The CLI must return a non-zero exit code if creation did not complete cleanly. If warnings occurred alongside successful creation, distinguish warnings from failures in the report.

## 22. CI/CD and Automation Integration

Project generators can be invoked from pipelines to scaffold new projects, modules, or test fixtures.

### 22.1. Non-Interactive Generation

CI must pass full descriptors or flags without waiting for prompts. Defaults must remain stable and independent of runner environments.

### 22.2. Template Pinning

Pipelines should pin template and generator versions. Unpinned `latest` references can break newly generated projects without any config commit.

### 22.3. Validating Generated Output

Pipelines can validate descriptors, parse sample DSLs, compile generated source, and run smoke tests. Generators should expose automatable validation commands or APIs.

### 22.4. Artifact Retention

Generation reports and manifests can be archived alongside build artifacts to preserve project provenance.

### 22.5. Scaffolding from Standard Templates

Organizations can use generators to create services or modules aligned with architectural baselines, security policies, and shared build conventions. Keep internal catalogs versioned and change-controlled.

### 22.6. Never Generate Credentials in Pipelines

Pipelines should fetch secrets from secret stores via environment or credential bindings. Never write secrets into generated source or logs.

## 23. Observability, Telemetry, and Catalog Governance

When generators see wide adoption, maintainers need visibility into which templates are used and where errors happen.

### 23.1. Metrics

Collect aggregate metrics such as generation counts, chosen templates, render times, error rates, and validation failure types.

### 23.2. Template Adoption

Usage stats show which templates deliver value, which are neglected, and which options need clearer documentation.

### 23.3. Catalog Health

Track deprecated templates, outdated dependencies, unsupported DSL versions, and broken doc links.

### 23.4. Compatibility Metadata

Catalogs should state which DSL, runtime, generator, and target versions a template supports, allowing tools to filter or warn upfront.

### 23.5. Telemetry Privacy

Avoid collecting source contents, secrets, or sensitive project names unless needed. If detailed diagnostics are collected, enforce clear consent, retention, and access policies.

## 24. Testing a Project Generator

Generators need tests covering templates, feature resolution, filesystem behavior, and resulting projects.

### 24.1. Unit Tests for the Configuration Model

Verify defaults, parameter types, validation, conditional questions, and feature conflicts.

### 24.2. Template Rendering Tests

Render individual templates with sample contexts and verify contents, paths, encodings, and newlines.

### 24.3. Golden Project Tests

Generate projects from fixtures and compare directory trees and file contents against golden baselines. Golden tests catch unintended changes when upgrading templates or engines.

### 24.4. Feature Combination Tests

Test independent features, implied features, and conflicting combinations. If exhaustive combinations are too numerous, cover critical paths and constraints.

### 24.5. Build Smoke Tests

Generated projects should pass at least basic validation or a minimal build in a test environment, catching bad dependencies, missing source roots, or incompatible plugins.

### 24.6. Per-Target Tests

Validate outputs for each target language or platform using its respective parser/compiler. A valid Java project does not prove the TypeScript template works.

### 24.7. Filesystem Tests

Test existing destinations, file collisions, path traversal, symlinks, write permissions, Unicode paths, and mid-run failures.

### 24.8. Idempotence and Determinism

Re-run the same generation inputs into a fresh destination and compare outputs. Verify deterministic output and defined behavior on existing destinations.

### 24.9. Update Migration Tests

If template updates are supported, test fixtures containing unmodified files, user-edited files, deleted files, and conflicts. Verify diffs and merge reports.

### 24.10. Compatibility Tests

Test new templates against supported DSL/runtime versions, as well as plugins or custom templates built on the extension API.

## 25. End-to-End Example: Generating an Order-Processing DSL Project

Suppose a user wants a backend service using a DSL to define domain models, policies, and workflows.

### 25.1. Inputs

~~~text
dsl create project order-service
    --template java-service
    --package com.example.order
    --database postgres
    --features rest-api,tests,scheduler
~~~

### 25.2. Normalized Configuration

~~~yaml
project:
  name: order-service
  template:
    id: java-service
    version: 2.1.0
  language:
    id: order-dsl
    version: 2.0
  target:
    language: java
    version: 21
  package: com.example.order
  features:
    - rest-api
    - tests
    - scheduler
    - persistence
  database:
    type: postgres
~~~

Persistence can be automatically enabled by the resolver as an implied feature of selecting a database, and recorded in the final descriptor.

### 25.3. Directory Tree

~~~text
order-service/
  dsl/
    model/
      order.dsl
    policy/
      shipping.dsl
    workflow/
      order-workflow.dsl
  src/
    main/
      java/
    test/
      java/
  config/
    application.yml
  generated/
    java/
  build.gradle
  settings.gradle
  project.yml
  README.md
  .gitignore
~~~

### 25.4. Sample DSL

~~~text
entity DonHang {
    id: OrderId primary
    tong_tien: Money<VND>
    trang_thai: OrderStatus
}

workflow xu_ly_don_hang {
    task xac_nhan
    task tru_ton_kho after success(xac_nhan)
    task tao_hoa_don after success(tru_ton_kho)
}
~~~

### 25.5. Dependencies and Build

The build file declares the DSL compiler plugin, runtime, web framework, PostgreSQL driver, and test framework matching selected features, with versions pinned per the catalog or version policy.

### 25.6. Run Instructions

The README walks through:

1. Installing the required toolchain.
2. Configuring `DB_URL` and credentials via environment variables.
3. Validating DSL files.
4. Generating code from models.
5. Running tests.
6. Starting the service.

### 25.7. Generator Output

The report records templates/versions, features, dependencies, created files, and next commands. If any target file already exists, the generator reports a conflict instead of overwriting silently.

## 26. Common Pitfalls

### 26.1. Scaffolding Only Empty Directories and Files

Empty skeletons do not teach users how to use the DSL. Include a minimal valid example, necessary configs, and run instructions.

### 26.2. Generating Unbuildable Projects

Dependencies, plugins, source roots, or versions may drift out of sync. Verify templates with build smoke tests in supported environments.

### 26.3. Prompting for Too Many Parameters

Long wizards filled with irrelevant choices create friction. Use sensible defaults and conditional questions.

### 26.4. Omitting Template Versions

If a project does not know which template created it, upgrades and troubleshooting become difficult. Save provenance in the descriptor.

### 26.5. Including Every Dependency by Default

Unused dependencies bloat build times, maintenance burden, and security exposure. Add only what chosen templates and features genuinely need.

### 26.6. Overwriting User Files

Generator updates can destroy manual configs or edits. Maintain ownership manifests, diffs, and merge policies.

### 26.7. Machine-Dependent Paths

Writing absolute paths into configs makes projects non-portable. Prefer relative paths and configurable toolchains.

### 26.8. Putting Secrets in Sample Files

Demo credentials get committed or shared. Use environment variables and secret references.

### 26.9. Ignoring Feature Conflicts

Users may combine incompatible frameworks. Resolve and explain conflicts before rendering.

### 26.10. Running Unchecked Hooks

Hooks can execute unintended commands. Validate sources, permissions, commands, and execution timeouts.

### 26.11. Lacking Non-Interactive Mode

Generators limited to interactive prompts fail in CI and automation. Support complete flags or descriptors.

### 26.12. Lacking Dry Runs or Reports

Users cannot inspect what will be created and why. Previews, dry runs, and generation reports make decisions auditable.

## 27. Design Principles for Project Generators

A good project generator produces workspaces that are useful, reproducible, and cleanly upgradable.

### 27.1. Templates Must Have Clear Purposes

Each template should target a well-defined use case, documenting its features and prerequisites. Avoid bloated templates tangled with unrelated branches.

### 27.2. Typed and Validated Configuration

Normalize inputs into a configuration model. Catch invalid names, versions, features, and paths before writing files.

### 27.3. Explicit Feature Resolution

Declare dependencies, conflicts, and implied features. Explain in the report what was added and why.

### 27.4. Useful Out-of-the-Box Defaults

Emit valid DSL examples, consistent build setups, test skeletons, and a clear README.

### 27.5. Separate Generated Files from User Files

Define ownership and output directories so regeneration never clobbers manual edits.

### 27.6. Controlled Staging and Publishing

Plan files first, render into staging, validate, and only then write to the destination. Define clear policies for pre-existing files.

### 27.7. Support Both CLI and Automation

Make interactive mode welcoming for beginners; give non-interactive mode full configuration, stable exit codes, and machine-readable output.

### 27.8. Versioning and Provenance

Record template, generator, DSL, and target versions. Pin dependencies when reproducibility matters.

### 27.9. Customization via Extension Points

Allow overrides and plugins through versioned APIs instead of forcing full template forks.

### 27.10. Safe by Default

Block path traversal, prevent silent overwrites, omit secrets, sandbox hooks, and verify template sources.

### 27.11. Test Generated Output

Test structure, file contents, feature combinations, build smoke tests, target compatibility, and update migrations.

### 27.12. Guide Next Steps

After creation, tell users which files to edit, how to validate the DSL, how to generate code, and how to run the application.

## 28. Key Terms to Remember

| Term | Meaning |
|---|---|
| Project Generator | Tool that scaffolds a project from templates and configuration |
| Scaffolding | Creating initial directories, files, and boilerplate |
| Template Catalog | Directory of selectable templates |
| Project Descriptor | Structured description of a project and applied options |
| Feature Resolver | Component resolving features, dependencies, and conflicts |
| Configuration Model | Data model normalizing input parameters |
| Output Planner | Component planning files to create or update |
| Template Engine | Engine rendering templates into file content |
| Generated File | File created automatically by a tool |
| Template Provenance | Origin and version metadata of a template |
| Non-interactive Mode | Execution mode requiring no interactive prompts |
| Dry Run | Computing and reporting planned changes without writing files |
| Feature Dependency | Relationship where one feature requires another |
| Dependency Conflict | Incompatibility between version or component requirements |
| Extension Point | Published hook or customization slot in the generator |
| Template Override | Replacing part of a default template |
| Three-way Merge | Merging using original, current, and new file versions |
| Ownership Manifest | Metadata recording which files are generator-managed |
| Deterministic Generation | Identical inputs and versions yielding identical outputs |
| Build Smoke Test | Quick check that a project builds or validates |

A project generator is the gateway taking users from a DSL idea to a structured, well-tooled workspace. It coordinates the template catalog, configuration model, feature resolver, dependencies, and file writer to match the chosen target. A well-designed generator emits usable DSL examples, consistent build setups, tests, and starter docs while tracking versions, safeguarding user edits, supporting automation, and enabling upgrades. When inputs are validated and outputs are planned and verified, project generators help DSL projects launch faster without sacrificing consistency or long-term maintainability.
