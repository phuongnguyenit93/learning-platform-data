# Code Repositories and Project Structure

A DSL (Domain-Specific Language) project does not consist solely of source files written in that specialized language. To develop, test, compile, and release a DSL, a team must manage the grammar, compiler, libraries, plugins, examples, configuration, documentation, dependencies, and artifacts. These components must be organized in a clearly structured repository so newcomers can understand it, automated tools can process it, and teams can collaborate over the long term.

A **code repository** is the version-controlled storage location for source code and the resources required to develop a software product. **Project structure** describes how source files, modules, tests, configuration, documentation, and build outputs are divided into parts with clear boundaries.

In the **Lifecycle Governance** chapter, the code repository and project structure form the foundation for managing the entire DSL lifecycle: initialization, development, review, testing, release, maintenance, upgrading, and archiving. A good structure helps identify which components belong to the product, who owns them, how they are built, and how to modify them without breaking other parts.

For example, a repository for a DSL might be organized as follows:

~~~text
domain-dsl/
    README.md
    LICENSE
    CONTRIBUTING.md
    CHANGELOG.md
    settings.gradle
    build.gradle
    gradle/
    docs/
    examples/
    language/
        grammar/
        standard-library/
    compiler/
        lexer/
        parser/
        semantic/
        codegen/
    runtime/
    plugins/
    tools/
    tests/
    scripts/
~~~

This is only an illustrative layout. Smaller projects may use fewer directories; larger projects may split repositories or divide into many modules. What matters is that the structure reflects domain boundaries, dependencies, and ownership while keeping builds and releases reproducible.

## 1. The code repository in the DSL development lifecycle

A repository serves as the central place for source code and change history. It supports multiple activities:

- Storing source code and grammar definitions.
- Tracking history via version control.
- Reviewing changes via pull requests or merge requests.
- Running tests and builds in CI.
- Managing issues, releases, and tags.
- Storing documentation, examples, and migration guides.
- Tracking dependencies and licenses.
- Producing release artifacts.

### 1.1. A repository is more than a source folder

A complete repository typically contains code, tests, build definitions, documentation, project metadata, and automation. Certain resources such as secrets, user data, caches, and build outputs should not be committed.

### 1.2. Source of truth

The repository is usually the source of truth for source code and build configuration. If a file is automatically generated, it must be clear whether the source of truth lies in the generator input, schema, or generated output.

For example, a grammar may serve as the source of truth to generate a parser. If a team manually edits the generated parser without updating the grammar, the next build may overwrite those changes.

### 1.3. History and traceability

Every change should be traceable back to the commit, issue, reviewer, and release that included it. Traceability is especially critical when fixing compiler bugs, changing grammar, or altering semantics.

### 1.4. The repository is part of the product

The README, contribution guide, test fixtures, and build scripts directly impact the ability to develop and use the DSL. They must be maintained like code, with reviews and verification.

## 2. Project, repository, workspace, and module

These concepts are frequently used near each other, though they are not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| Repository | Version-controlled storage unit | domain-dsl |
| Project | Product or development scope | DSL compiler |
| Workspace | Working space containing one or more projects/modules | IDE workspace |
| Module | Component with its own interfaces and dependencies | parser module |
| Package | Distribution unit or code namespace | dsl-parser |
| Artifact | Distributable build output | compiler JAR |

One repository can contain multiple projects; one project can consist of multiple modules; one workspace can open multiple repositories.

### 2.1. Repository boundary

Repository boundaries should reflect ownership, release cadence, access control, and dependencies. If two components always change together, share the same owning team, and release together, they may fit well in a single repository.

### 2.2. Project boundary

A project describes a product goal or build unit. For example, the compiler, runtime, and plugin SDK can be separate projects inside a monorepo.

### 2.3. Workspace

A workspace can contain project sources, imported modules, and editor configurations. It is necessary to define the workspace root, project root, and how relative paths resolve so tools behave consistently.

### 2.4. Module

A module should have clear responsibilities, a public interface, and declared dependencies. A parser module should not depend backward on the CLI without a strong architectural reason.

### 2.5. Package

A package can be built and released independently. Package name, version, metadata, and dependency constraints form part of the contract with consumers.

## 3. Choosing monorepo vs. multi-repository

There are two common organizational approaches: placing multiple components in one repository (monorepo) or giving each component its own repository (multi-repo).

### 3.1. Monorepo

A monorepo stores multiple modules or projects in the same repository.

Example:

~~~text
domain-dsl/
    compiler/
    runtime/
    cli/
    plugin-sdk/
    language-server/
    docs/
~~~

Advantages:

- Coordinated changes across modules are easier.
- A single pull request can update both APIs and consumers simultaneously.
- Build logic and tooling can be shared.
- Easy to run integration tests on the same commit.
- Overall change history resides in one place.

Challenges:

- The repository grows over time and builds can slow down.
- Ownership must be clear to avoid review bottlenecks.
- CI must accurately select affected parts.
- Access permissions are harder to separate by module.
- Independent releases require clear versioning conventions.

### 3.2. Multi-repo

Each product or module has its own repository:

~~~text
dsl-language/
dsl-compiler/
dsl-runtime/
dsl-cli/
dsl-plugin-sdk/
dsl-language-server/
~~~

Advantages:

- Independent ownership and access permissions.
- Separate release cadences.
- Smaller, more focused repositories.
- Teams can choose their own workflows.

Challenges:

- Cross-repository changes require coordination.
- Dependency versions can drift.
- End-to-end integration is more complex.
- Requires a clear registry or artifact publishing mechanism.

### 3.3. Choosing based on change boundaries

Do not choose merely because monorepo or multi-repo is trending. Consider:

- Do the modules frequently change together?
- Which teams own them?
- Do they need independent releases?
- Does access control need to differ?
- Can builds and tests scale?
- Are dependencies stable and versioned?

### 3.4. Hybrid

An organization might use a monorepo for the compiler core and separate repositories for external plugins or the documentation site. Crucially, interfaces across repositories must be versioned and have an update process.

## 4. Defining directory structure

Directory structure should help readers quickly answer:

- Where is the language source?
- Where are the parser and compiler?
- How are tests organized?
- Which examples are runnable?
- Where is the documentation?
- Where do build outputs go?
- Which files are automatically generated?

A reference layout:

~~~text
domain-dsl/
    README.md
    CONTRIBUTING.md
    CODE_OF_CONDUCT.md
    LICENSE
    CHANGELOG.md
    docs/
    examples/
    language/
        grammar/
        schemas/
        stdlib/
    compiler/
        lexer/
        parser/
        ast/
        semantic/
        optimizer/
        codegen/
    runtime/
    cli/
    plugin-api/
    language-server/
    tests/
        fixtures/
        integration/
        compatibility/
    build-logic/
    scripts/
~~~

### 4.1. Organizing by domain

A module can contain source, tests, and documentation related to the same domain. This keeps feature changes within a clear boundary.

### 4.2. Organizing by technical layer

A small project may separate lexer, parser, AST, semantic analysis, and code generation into distinct folders. As the system grows, each layer can become an independent module.

### 4.3. Avoid overly deep structures

Excessively nested directories produce long paths that are hard to navigate. Only add directory levels when there is a clear group of files or an ownership boundary.

### 4.4. Avoid vague directory names

Names like `misc`, `common`, or `utils` easily turn into dumping grounds. If used, define their scope and avoid turning them into central dependencies without boundaries.

### 4.5. Naming conventions

Directory and file names should be consistent in casing, separators, and singular/plural usage. Avoid two similarly named directories with unclear contents.

## 5. Source structure of a DSL

A DSL typically consists of several distinct source parts:

- Grammar definition.
- Lexer/parser implementation or generated source.
- AST and semantic model.
- Type checker.
- Standard library.
- Runtime.
- Backend and code generator.
- CLI and APIs.
- Plugin interface.
- Editor integration.

### 5.1. Grammar

The grammar should have a dedicated location and be treated as the source of truth if the parser is auto-generated. Documentation should describe how to build the parser from the grammar and how to update generated sources.

### 5.2. AST and semantic model

The AST represents syntactic structure; the semantic model represents meaning after name resolution and type checking. Separating these two concepts makes the compiler easier to maintain.

### 5.3. Standard library

The standard library contains default DSL types, functions, modules, or constructs. It requires clear versioning and compatibility policies.

### 5.4. Runtime

The runtime provides execution operations, host functions, and environment integration. The runtime needs clean interfaces with both the compiler and host application.

### 5.5. Backend

Backends transform the semantic model or IR into target code/artifacts. Backend-specific code should reside in bounded modules to avoid leaking target details into the compiler core.

### 5.6. Generated source

Generated parsers, API clients, or schema code must be clearly marked as generated. Do not edit manually unless the project workflow explicitly permits it and provides a corresponding regeneration process.

## 6. Module boundaries and dependencies

Module boundaries limit change propagation and define APIs between components.

Example dependency graph:

~~~mermaid
flowchart TD
    L[Language grammar] --> P[Parser]
    P --> A[AST and semantic model]
    A --> C[Compiler core]
    C --> B[Backends]
    C --> R[Runtime interface]
    CLI[CLI] --> C
    CLI --> P
    LS[Language server] --> P
    LS --> A
    SDK[Plugin SDK] --> A
~~~

The diagram is illustrative; actual dependencies must be determined by the project architecture.

### 6.1. Dependency direction

Dependencies should follow the chosen architectural direction. For example, the compiler core should not depend on the CLI just to print messages. Logging or diagnostics can be placed in a shared abstraction.

### 6.2. Public vs. internal API

Not every class or package is a public API. Clearly mark supported interfaces to prevent consumers from depending on implementation details.

### 6.3. Dependency cycles

Module cycles make building, testing, and releasing harder. Build tools or architecture tests can detect dependency cycles.

### 6.4. Shared modules

A shared module should contain genuinely shared abstractions. If it depends back on every other module, it has become a coupling hub.

### 6.5. Interface-first

When two teams develop modules independently, defining interfaces upfront avoids blocking on the other side's implementation. Interfaces need contract tests.

## 7. Project manifest and build configuration

The project manifest describes metadata and configuration so tools understand the project.

Example:

~~~yaml
name: orders-dsl-project
version: 1.4.0
languageVersion: "2"
modules:
  - src/main.dsl
  - modules/network.dsl
targets:
  - wasm
  - native
dependencies:
  - name: dsl-standard
    version: "2.3.1"
~~~

This is an illustrative structure; an actual manifest must follow the tool's schema.

### 7.1. Project identity

The manifest may include project name, version, namespace, owner, and description.

### 7.2. Language version

Explicitly specifying the language version helps the parser/compiler select the right grammar and semantics. Do not rely on implicit defaults if the project requires reproducible builds.

### 7.3. Source roots

Source roots define where tools look for DSL files. Specify whether paths are relative to the manifest or the workspace.

### 7.4. Target definitions

Targets can be JVM, WebAssembly, native, a cloud platform, or a custom runtime. The manifest should reference supported target profiles.

### 7.5. Build configuration

Build files describe tasks, dependencies, compiler options, and artifacts. Distinguish build configuration from application runtime configuration.

### 7.6. Schema validation

Manifests need a schema version and validation. Unknown keys, missing fields, or wrong types must have clear behavior.

## 8. Dependency management and lockfiles

A DSL project may depend on the standard library, plugins, external modules, compiler plugins, or other packages.

### 8.1. Dependency declaration

The manifest declares dependencies by name and version constraint. Avoid uncontrolled dynamic versions in release builds.

### 8.2. Lockfile

A lockfile records resolved dependency versions, checksums, and source registries. It ensures different build machines use the exact same dependency graph.

Example:

~~~text
dependencies:
    dsl-standard 2.3.1
    cloud-provider-plugin 1.8.0
    schema-tools 4.2.2
~~~

An actual lockfile may contain more detailed metadata and is generated by a package manager.

### 8.3. Reproducible dependency resolution

Reproducible builds require:

- Pinned versions or controlled constraints.
- Managed lockfiles.
- Clear registry identities.
- Checksums or signatures where appropriate.
- A dependency update policy.

### 8.4. Dependency updates

Dependency updates should be reviewed, compatibility-tested, and checked against security advisories. Automated bots can open pull requests, but they do not replace evaluating the changes.

### 8.5. Vendoring

Some projects store copies of dependencies inside the repository. This enables offline builds but increases repository size and license/security maintenance responsibilities.

### 8.6. Dependency confusion

When using both private and public registries, define namespaces and source priorities to avoid colliding spoofed packages. Registry configurations should be centrally managed and verified.

## 9. Source, tests, fixtures, and examples

Source code, tests, and examples serve different purposes even though they all describe DSL code.

A common layout:

~~~text
module/
    src/
        main/
        test/
        integrationTest/
    examples/
    fixtures/
~~~

### 9.1. Production source

Contains implementations built into the product. Do not mix test-only helpers or experimental data into production source.

### 9.2. Unit tests

Test local logic of the lexer, parser, AST, semantic analysis, or runtime.

### 9.3. Integration tests

Test multiple modules or real dependencies working together. Isolate environments and clean up resources.

### 9.4. Fixtures

Fixtures are fixed inputs/outputs used in tests. Give them descriptive names, versions if relevant, and a README when structures are complex.

### 9.5. Examples

Examples are DSL programs used for learning or as samples. They should run successfully with the published tool version.

### 9.6. Test data

Do not use sensitive production data as fixtures. Generate synthetic data or mask data according to policy.

## 10. Documentation and project metadata

A repository needs documentation so developers and users understand the product.

Common files:

- `README.md`: introduction, quick start, and links to documentation.
- `CONTRIBUTING.md`: contribution process.
- `CODE_OF_CONDUCT.md`: community rules if needed by the project.
- `LICENSE`: usage and distribution rights.
- `CHANGELOG.md`: change history.
- `SECURITY.md`: how to report vulnerabilities.
- `SUPPORT.md`: support channels.

### 10.1. README

The README should answer:

- What problem does the project solve?
- Who should use it?
- What needs to be installed?
- How to run the first example?
- Where is the full documentation?
- How to contribute or report bugs?

### 10.2. Contribution guide

Detail environment setup, coding conventions, test commands, pull request processes, and documentation update requirements.

### 10.3. License

Licensing must be clear for source code and accompanying assets. Dependencies must also be checked for license compatibility.

### 10.4. Security policy

State how to report vulnerabilities privately, which versions are supported, and the response process.

### 10.5. Changelog

Changelogs should categorize features, fixes, breaking changes, and deprecations. Each entry should help users understand its impact.

## 11. Generated files, build output, and artifacts

Not every file appearing in a project is source code.

### 11.1. Generated source

Generated source may include parser code, serializers, client SDKs, or resource metadata. Define:

- Generator and version.
- Input source.
- Output path.
- Whether generated files are committed.
- How to regenerate.
- How to detect stale files.

### 11.2. Build output

Directories like `build`, `target`, or `dist` usually hold temporary files and artifacts. Do not commit them unless there is an explicit distribution reason.

### 11.3. Artifact repository

Release artifacts should be stored in a package registry or artifact store rather than relying on build output files from a developer's machine.

### 11.4. Reproducibility

Generated files should yield deterministic output given the same inputs and toolchain. Timestamps or random identifiers in outputs can create noisy diffs; if needed, separate non-deterministic metadata from reproducible content.

### 11.5. Artifact provenance

Artifacts can attach source commit, build ID, compiler version, dependency lock hash, SBOM, and signature. This helps trace released binaries.

## 12. Ignore files and local data management

Repositories typically include an ignore file to exclude build outputs, caches, and personal files.

Example:

~~~gitignore
# Build output
build/
dist/
out/

# Local cache
.dsl-cache/
.gradle/

# IDE and operating system
.idea/
.vscode/
.DS_Store

# Local secrets
.env
.env.local
*.key
*.p12
~~~

This is only an example; tailor it to the project's toolchain and policies.

### 12.1. Ignore is not security

Ignore files only prevent Git from automatically staging untracked files. They do not delete previously committed secrets or stop a user from explicitly adding a file.

### 12.2. Secret scanning

Use secret scanning or pre-commit hooks to catch credentials accidentally added to commits.

### 12.3. Removing leaked secrets

If a secret is committed, revoke/rotate the secret and handle repository history per policy. Deleting the file in a newer commit does not make the leaked credential safe again.

### 12.4. Local overrides

Local config files can be ignored, provided a committed example template exists, such as `.env.example` containing no real values.

## 13. Version control and change history

A Version Control System (VCS) records source history and supports collaboration. Git is a common choice.

Key concepts:

- Working tree: files currently being edited.
- Staging area: changes prepared for commit.
- Commit: an identified snapshot.
- Branch: an independent line of development.
- Merge: combining histories.
- Tag: marking a specific commit, typically for releases.

### 13.1. Small, purposeful commits

Commits should represent one meaningful change, making review and revert easier. Avoid bundling unrelated changes into a single commit.

### 13.2. Commit messages

Messages should explain what the change does and why. For grammar or API changes, link the related issue or proposal.

### 13.3. Branch strategy

Trunk-based development, short-lived feature branches, or release branches can be used. Choose based on release cadence and team size.

### 13.4. Release tags

Tags should point to released commits. Do not move a published tag without a special process and clear communication.

### 13.5. Signed commits and tags

Signatures increase confidence in commit/release provenance. Signing policies must cover key management and handling compromised keys.

## 14. Branching, review, and collaboration

A repository needs more than file structure; it needs a safe change workflow.

### 14.1. Pull requests

Pull requests enable reviewing source code, tests, docs, and API impact before merging.

### 14.2. Code ownership

A `CODEOWNERS` file or equivalent mechanism can designate reviewers for grammar, compiler, runtime, security, and release tooling.

### 14.3. Required checks

Branch protection can require passing tests, lint, builds, security scans, and approvals prior to merge.

### 14.4. Small changes

Small changes are easier to review. For large refactors, separate mechanical steps from behavior changes to keep diffs clear.

### 14.5. Merge strategy

Squash, merge commits, or rebases each carry trade-offs. What matters is team alignment and preserving traceable history.

### 14.6. Conflict resolution

Conflicts in grammar, lockfiles, or generated sources must be resolved against the source of truth. Never simply pick one side just to make the build pass.

## 15. Code ownership and project governance

Large projects need clarity on who is responsible for each component.

Ownership can be divided as:

| Area | Typical Owner |
|---|---|
| Grammar and language spec | Language team |
| Parser and compiler core | Compiler team |
| Runtime | Runtime team |
| Backends | Platform/backend team |
| Plugin SDK | Extension platform team |
| Docs and examples | Documentation/product team |
| Build/release | Developer productivity team |
| Security policy | Security/platform team |

### 15.1. Ownership is more than reviewing

Owners are accountable for compatibility, bugs, roadmaps, and component lifecycles.

### 15.2. Decision records

Important architectural decisions can be recorded in an Architecture Decision Record (ADR): context, options, consequences, and status.

### 15.3. RFCs for language changes

Major grammar or semantic changes should have a proposal, examples, compatibility analysis, and migration plan before implementation.

### 15.4. Shared responsibility

A module can have multiple contributors, but it needs a clear owner to resolve conflicts and make release decisions.

## 16. Project structure across lifecycle stages

Structure and workflows must support these stages:

~~~mermaid
flowchart LR
    A[Initialize] --> B[Develop]
    B --> C[Review]
    C --> D[Test]
    D --> E[Release]
    E --> F[Maintain]
    F --> G[Upgrade or migrate]
    G --> H[Archive]
~~~

### 16.1. Initialize

Create the repository, license, README, build skeleton, CI, branch protection, and module layout.

### 16.2. Develop

Developers work in branches, modifying source, tests, docs, and manifests together.

### 16.3. Review

Reviews evaluate behavior, architecture, security, compatibility, and documentation.

### 16.4. Test

CI runs unit, integration, compatibility, and build verification checks. Test fixtures are managed like source code.

### 16.5. Release

Build artifacts, assign version, update changelog, tag, sign, and publish per process.

### 16.6. Maintain

Fix bugs, update dependencies, support release branches, and handle security advisories.

### 16.7. Upgrade or migrate

Changes to modules, language versions, or repository layouts require migration guides and supporting tooling.

### 16.8. Archive

When active development stops, preserve source, tags, artifacts, and necessary documentation. Mark the status as archived so users know it is no longer supported.

## 17. Build system and multi-module projects

The build system describes how modules are compiled, tested, packaged, and published.

Multi-module example:

~~~text
domain-dsl/
    settings.gradle
    build.gradle
    compiler-core/
    parser/
    runtime/
    cli/
    plugin-api/
~~~

### 17.1. Module descriptors

Each module must declare its name, source sets, dependencies, and required build plugins.

### 17.2. Dependency graph

The build tool uses the dependency graph to determine task execution order. Cycles must be detected.

### 17.3. Shared build logic

Common compilation, lint, and test rules should be centralized to prevent configuration drift across modules.

### 17.4. Build cache

Caches speed up builds, provided keys reflect inputs, toolchains, and dependencies. Unreliable caches must not serve as the sole source for release artifacts.

### 17.5. Incremental builds

Incremental builds only execute affected tasks. Define task inputs/outputs accurately to avoid stale outputs.

### 17.6. Build isolation

Tasks should declare inputs/outputs and avoid depending on files outside the build graph. This enables reproducible builds and safe parallel execution.

## 18. Development environment configuration

The repository must describe the environment so contributors can build and test locally.

Information typically includes:

- JDK or runtime version.
- Compiler/toolchain version.
- Build tool version.
- Dependency registry.
- Environment variables.
- Test databases or services.
- How to run tests.
- How to build documentation.

### 18.1. Version pinning

Use toolchain files, wrappers, or container images to pin required versions.

### 18.2. Bootstrap scripts

Setup scripts can install dependencies or generate local configs. Scripts should be idempotent, provide diagnostics, and avoid requiring overly broad privileges.

### 18.3. Environment templates

Provide sample configs with placeholders. Never include credentials or sensitive internal endpoints.

### 18.4. Development containers

Dev containers provide consistent environments. Pin images and restrict mount/network permissions appropriately.

### 18.5. Local services

If tests require a database or broker, documentation should explain how to start local services and clean up afterward.

## 19. Test organization in the repository

Tests should be placed near the modules they protect or organized by clear test scopes.

One structure:

~~~text
tests/
    unit/
    integration/
    end-to-end/
    compatibility/
    performance/
    security/
    fixtures/
~~~

### 19.1. Unit tests

Fast, isolated, and independent of external networks or services.

### 19.2. Integration tests

Verify parser, compiler, runtime, and backends together. Use real dependencies or test containers where appropriate.

### 19.3. End-to-end tests

Run the CLI or API against sample projects to validate complete workflows.

### 19.4. Compatibility tests

Retain fixtures from prior releases to verify language, API, and artifact compatibility.

### 19.5. Performance tests

Track compile time, memory, and throughput on representative workloads.

### 19.6. Security tests

Verify untrusted input handling, plugin isolation, secret handling, and resource limits.

### 19.7. Test ownership

Tests require ownership just like production code. Flaky or stale tests should be fixed rather than ignored indefinitely.

## 20. CI/CD and repository automation

Continuous Integration (CI) automatically builds and tests changes. Continuous Delivery/Deployment (CD) automates preparing or publishing artifacts.

A pipeline may:

1. Check out the commit.
2. Resolve dependencies using the lockfile.
3. Check formatting and lint rules.
4. Compile grammar/parser.
5. Run unit tests.
6. Run integration tests.
7. Run API compatibility checks.
8. Run security and dependency scans.
9. Build artifacts.
10. Generate SBOM and provenance.
11. Publish snapshot or release artifacts per policy.

### 20.1. Fast feedback

Run fast tests first to catch errors early. Long-running suites or benchmarks can run in separate stages.

### 20.2. Path-based CI

Large monorepos can identify affected modules to run relevant tests. Ensure the dependency graph is computed accurately; changes to a shared module must trigger consumer tests.

### 20.3. Protected secrets

CI secrets should only be exposed to jobs that require them. Pull requests from forks or untrusted sources must not receive deployment credentials.

### 20.4. Reproducible CI

Pin actions, build images, and dependency versions. Avoid pipelines relying on `latest` tags or unversioned implicit tool installations.

### 20.5. Artifact retention

Define retention periods for build artifacts, test reports, and logs. Release artifacts require longer retention than temporary caches.

## 21. Release management

A release is a published state of the product. The repository must support identifying precisely which sources and artifacts belong to a release.

### 21.1. Semantic versioning

When using SemVer, `MAJOR.MINOR.PATCH` versions signify breaking changes, compatible features, and bug fixes per the project contract.

### 21.2. Language version vs. tool version

Tool version does not have to match language version. Compiler 4.x may support DSL language 1.x and 2.x. Publish a compatibility matrix.

### 21.3. Release branches

Release branches can receive bug fixes while `main` continues evolving. Cherry-pick or backport procedures must be documented.

### 21.4. Tags and artifacts

Tag the source commit, build artifacts from the tag, record digests, and publish release notes. Do not perform uncontrolled rebuilds after an artifact has been published.

### 21.5. Release manifest

Release metadata may record:

- Version.
- Source commit.
- Artifact digest.
- Toolchain version.
- Dependency lock hash.
- Build timestamp.
- SBOM.
- Signature.

### 21.6. Support policy

State currently supported versions, maintenance windows, and how security fixes are delivered.

## 22. Managing schemas, grammars, and migrations

DSL projects often have schemas and grammars used long-term by consumers. Changes require a migration process.

### 22.1. Language evolution

Changing grammar or semantics requires:

- A language proposal.
- Old/new source examples.
- Compatibility analysis.
- Parser/compiler updates.
- Diagnostics and deprecation notices.
- Migration guide.

### 22.2. Manifest schema

Project manifests can have a schema version. Tools must handle older versions and report clear errors for unsupported versions.

### 22.3. Automated migration

A `migrate` command can be provided to update source code. Migration tools should produce clear diffs, support dry runs, and preserve backups or version control history.

### 22.4. Lockfile migration

When a package manager changes its lockfile format, provide a migration path and ensure the resolved dependency graph does not change unintentionally.

### 22.5. AST/IR migration

If ASTs or IRs are persisted as artifacts, include schema versioning and converters or a cache invalidation policy.

## 23. Repository security

The repository is a critical asset. If attackers alter source code or pipelines, they can inject malicious code into the compiler or released artifacts.

### 23.1. Access control

Grant write/admin permissions only to those who need them. Use teams and branch protection for enforcement.

### 23.2. Secret scanning

Scan commits and pull requests to detect tokens, keys, or credentials.

### 23.3. Dependency security

Monitor advisories, pin dependencies, and verify package sources.

### 23.4. Signed releases

Artifacts or release tags can be signed so consumers can verify their origin.

### 23.5. CI hardening

Do not execute scripts from untrusted pull requests with production secrets. Restrict CI token and runner permissions.

### 23.6. Branch protection

Require code reviews, status checks, and signed commits where policy dictates.

### 23.7. Backup and recovery

Repositories need backups or replication commensurate with criticality. Test restores to confirm backups are usable.

### 23.8. Vulnerability disclosure

Maintain a process to receive and handle security reports without forcing reporters to publish exploit details publicly.

## 24. Managing large files and binary assets

DSL repositories may hold grammars, test fixtures, binary fixtures, models, or sample artifacts. Large files bloat clones and history.

### 24.1. Avoid committing build outputs arbitrarily

Build artifacts belong in a registry or release storage, unless the repository is specifically designed to store binary source assets.

### 24.2. Git LFS

Git Large File Storage manages large files via pointers in Git and contents in separate storage. Ensure CI and contributors have the LFS client configured.

### 24.3. Fixture size

Keep fixtures small and focused. If large datasets are needed, download them from a versioned, checksummed source or use synthetic generators.

### 24.4. Binary reproducibility

If binaries are committed, document how to regenerate them and verify checksums. Avoid committing binaries lacking source or provenance.

### 24.5. Repository history

Deleting a large file from the working tree does not remove it from Git history. Rewriting history impacts contributor clones and requires coordination.

## 25. Submodules, subtrees, and shared components

A repository may need to share components from another repository.

### 25.1. Git submodules

A submodule references a specific commit in another repository. It pins the dependency to an exact revision, though it requires proper cloning/updating steps.

### 25.2. Git subtrees

A subtree places another repository's contents into a directory and can synchronize changes. Define the upstream source and merge process clearly.

### 25.3. Package dependencies

Instead of embedding repositories, components can be published as packages. This fits well once interfaces stabilize and independent versioning is needed.

### 25.4. Choosing an approach

Evaluate ownership, release cadence, offline builds, security, and updatability. Do not use submodules simply to avoid designing package versioning.

## 26. Project templates and repository bootstrap

Templates help initialize new DSL projects according to shared standards.

A template may include:

- Project manifest.
- Source skeleton.
- Test skeleton.
- Build configuration.
- CI workflow.
- README and contribution guide.
- License and security policy.
- Example DSL file.

### 26.1. Template version

Record the template version to track which blueprint initialized a project.

### 26.2. Bootstrap command

The CLI may provide:

~~~text
dsl init my-project --template service
~~~

The command should generate a consistent file layout without accidentally overwriting existing files.

### 26.3. Template updates

Existing projects may need template updates. Avoid overwriting user customizations automatically. Provide diffs or migration tools instead.

### 26.4. Template validation

Template CI should build and test generated sample projects to guarantee templates remain functional.

## 27. Repository structure for documentation and learning

Documentation can live in the same repository or in a separate repository.

### 27.1. Docs alongside source

The advantage is that docs evolve with APIs and are reviewed in the same pull request.

### 27.2. Separate docs

Appropriate when documentation has an independent workflow, team, or access permissions. Requires version and release coordination.

### 27.3. Generated API reference

References can be generated from code annotations, schemas, or CLI definitions. Guides, concepts, and tutorials still require editorial maintenance.

### 27.4. Example synchronization

Examples must be tested against the corresponding tool version. If examples live in a separate repository, pipelines should check compatibility.

### 27.5. Documentation versioning

Documentation sites should allow selecting versions so users do not read new API docs for older binaries.

## 28. Monorepo scale and build performance

As a repository grows, clone, build, and test times can increase.

### 28.1. Module isolation

Keeping APIs and dependencies explicit ensures only affected modules are rebuilt.

### 28.2. Incremental builds

Declare inputs/outputs accurately so the build tool safely reuses valid results.

### 28.3. Remote cache

Remote caches can share build outputs between CI and developers. Cache keys must capture toolchains and necessary inputs; cache access controls must prevent leaking private artifacts.

### 28.4. Sparse checkout

Contributors can check out only part of a repository if the workflow supports it. Builds must know which dependencies or generated files also need to be fetched.

### 28.5. Test selection

Running tests along the dependency graph saves time, though periodic full validations are still needed to catch missing test mappings.

### 28.6. Repository ownership

As modules grow, use `CODEOWNERS`, directory conventions, and architecture tests to preserve boundaries.

## 29. Managing multiple projects sharing a DSL

A DSL platform may serve multiple projects or teams.

### 29.1. Workspace manifest

A workspace manifest can list member projects, paths, dependencies, and build order.

~~~yaml
workspace:
  name: commerce-platform
  projects:
    - path: services/orders
    - path: services/payments
    - path: shared/network
~~~

### 29.2. Shared modules

Shared modules require versioning or compatibility policies. If multiple projects import shared source directly, changes can impact all consumers simultaneously.

### 29.3. Project ownership

Each project should have an owner and contact. Workspaces should not blur team responsibilities.

### 29.4. Cross-project dependencies

Declare dependencies via versioned packages or module references. Avoid fragile relative paths reaching outside the workspace.

### 29.5. Independent releases

Projects can release independently if interfaces and dependencies are versioned. Workspace builds can verify integration across releases.

## 30. Archiving and decommissioning repositories

A project may reach the end of its lifecycle or be superseded.

### 30.1. Archival

Mark the repository as archived, record the final version, and publish its support status.

### 30.2. Preserving artifacts

Retain source tags, release artifacts, checksums, SBOMs, and essential documentation per retention policy.

### 30.3. Dependency consumers

Before retiring a repository, identify remaining dependent consumers. Provide replacements or migration paths.

### 30.4. Secrets and credentials

Revoke unused credentials, deploy keys, and tokens. Deleting a repository does not automatically revoke credentials.

### 30.5. Infrastructure cleanup

If the project used CI runners, registries, buckets, or cloud resources, clean them up per inventory and ownership. Avoid deleting shared resources.

### 30.6. Read-only preservation

Archived repositories can be switched to read-only to preserve history without accepting new changes.

## 31. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Not distinguishing project and repository | Blurry ownership and release boundaries | Define project, repo, workspace, and module |
| Dumping all source into one folder | Hard to navigate and divide ownership | Organize by domain or module |
| Putting everything in a `common` folder | Increased coupling | Establish clear boundaries and APIs |
| Circular module dependencies | Complex builds and releases | Check the dependency graph |
| No manifest | Tools must guess project layout | Declare project metadata and source roots |
| No lockfile | Builds resolve different dependencies | Pin and lock dependencies |
| Committing secrets | Credentials may leak | Secret scanning, rotation, and secret managers |
| Committing random build outputs | Bloated repo and noisy diffs | Ignore outputs, store artifacts in a registry |
| Manually editing generated files | Changes get overwritten | Fix source generators or regeneration steps |
| README lacks setup instructions | Contributors cannot build | Write bootstrap and contribution guides |
| No ownership | Reviews and maintenance are neglected | `CODEOWNERS` and module owners |
| CI uses unpinned `latest` tools | Hard to reproduce builds | Pin toolchains and actions |
| Unversioned grammar | Old sources may change semantics | Language versioning and compatibility tests |
| Multi-repo without versioned interfaces | Consumers break on updates | Package versions and contracts |
| Monorepo not selecting tests by dependency | Slow CI or missed tests | Build graph and impact analysis |
| No archive management | Consumers don't know support status | Archive policy and migration notices |

## 32. Process for designing a repository and project structure

A practical workflow may include:

1. **Define products and domains:** compiler, runtime, CLI, plugins, language server, and documentation.
2. **Choose repository boundaries:** monorepo, multi-repo, or hybrid based on ownership and release cadence.
3. **Define module boundaries:** responsibilities, public APIs, and dependency direction.
4. **Design directory layout:** source, tests, docs, examples, grammar, and generated files.
5. **Create manifest:** project identity, language version, source roots, targets, and dependencies.
6. **Establish dependency management:** version constraints, lockfiles, registries, and update policies.
7. **Configure build:** wrapper/toolchain pinning, multi-module graph, caching, and reproducibility.
8. **Configure VCS workflow:** branch protection, reviews, tags, and code ownership.
9. **Set up quality checks:** unit, integration, compatibility, security, and docs tests.
10. **Manage artifacts:** output directories, registries, digests, provenance, and retention.
11. **Establish releases:** versioning, changelogs, release branches, and support policies.
12. **Manage language evolution:** RFCs, grammar versions, and migrations.
13. **Secure the repository:** access control, secret scanning, dependency scanning, and backups.
14. **Manage the lifecycle:** bootstrap, maintain, upgrade, archive, and decommission.

## 33. Comprehensive example: repository for a DSL platform

Suppose a team builds a DSL describing services and infrastructure. The repository might use this layout:

~~~text
service-dsl/
    README.md
    CONTRIBUTING.md
    SECURITY.md
    LICENSE
    CHANGELOG.md
    settings.gradle
    build.gradle
    gradle/
    language/
        grammar/
        stdlib/
        schemas/
    compiler/
        lexer/
        parser/
        ast/
        semantic/
        ir/
        codegen/
    runtime/
    cli/
    plugin-api/
    backends/
        kubernetes/
        terraform/
    language-server/
    docs/
        concepts/
        guides/
        reference/
        migration/
    examples/
        hello-service/
        multi-environment/
    tests/
        fixtures/
        compatibility/
        integration/
    scripts/
~~~

### 33.1. Source of truth

The grammar resides in `language/grammar`. The parser is generated or built from the grammar. The standard library and schemas are versioned alongside the language version.

### 33.2. Module dependencies

The parser depends on the grammar artifact and AST model. The compiler core uses the AST and semantic model. Backends depend on compiler IR. The CLI invokes the compiler public API. The language server reuses parser and semantic services.

### 33.3. Project manifest

A project using the DSL declares its language version, source roots, plugins, and targets. A lockfile records exact dependencies.

### 33.4. Test strategy

Parser unit tests sit near the parser module; compatibility fixtures test sources from prior releases; integration tests compile sample projects through the CLI.

### 33.5. Release

CI builds the modules, runs tests, and produces artifacts and an SBOM. Release tags point to commits. The compiler, CLI, and plugin API can carry separate versions if independent releases are supported.

### 33.6. Maintenance

Grammar changes require RFCs and migration notes. Dependency updates run compatibility tests. Security fixes are backported according to support policy.

### 33.7. Archival

When a backend is no longer supported, preserve tags and migration guides, and mark the module deprecated before removing it in a major release.

## 34. Criteria for a good repository and project structure

A good repository helps contributors find the right source, understand dependencies, build and test the product, review changes, and trace releases. A sound project structure reflects domains and ownership, features clear manifests, locks dependencies, manages generated files, and attaches provenance to published artifacts.

Key questions:

- Do repository boundaries align with ownership and release cadence?
- Are project, workspace, module, and package clearly distinguished?
- Where do grammar sources, parser, AST, runtime, and backends reside?
- Are there clear boundaries between public APIs and internal implementations?
- Is the dependency graph clearly directed and acyclic?
- Does the manifest declare language version, source roots, and targets?
- Are dependencies versioned and locked via a lockfile?
- Are tests, fixtures, examples, and docs organized and easy to locate?
- Are generated sources and build outputs clearly separated?
- Are secrets and local data protected from being committed?
- Is CI build/test reproducible and using pinned toolchains?
- Are code ownership, reviews, and branch protection clear?
- Do releases include tags, artifact digests, changelogs, and support policies?
- Do grammars, manifests, and IR have versioning/migration strategies?
- Does the repository have backup, archive, and decommission procedures?

Code repositories and project structure form the lifecycle governance foundation of a DSL. When a repository accurately reflects module boundaries, sources of truth, dependencies, and ownership, teams can develop in parallel while keeping changes controlled. Combined with version control, reproducible builds, CI, release metadata, and migration workflows, a solid project structure helps a DSL sustain quality from initialization through maintenance or end-of-life.
