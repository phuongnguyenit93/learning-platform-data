# Packaging and Documenting a DSL Project

## Learning objectives

After this lesson, learners can:

- Explain the role of packaging and documentation in a DSL project's lifecycle.
- Organize source, schemas, tests, examples, resources, configuration, and documentation.
- Design a manifest describing name, version, DSL version, runtime, dependencies, and entry points.
- Distinguish source, generated code, build artifacts, and distribution packages.
- Manage dependencies, lockfiles, and environment-specific configuration.
- Produce reproducible builds and specify exact package contents.
- Write READMEs, quick starts, tutorials, references, architecture guides, and runbooks.
- Create runnable examples, diagrams, and API documentation.
- Manage changelogs, semantic versioning, and migration guides.
- Control licenses, checksums, signatures, provenance, and SBOMs.
- Distribute, install, verify, and upgrade packages.
- Hand off a project so others can use and maintain it independently.

## 1. What are packaging and documentation?

A DSL project consists of more than source files. For others to use, deploy, or continue developing it, the project needs appropriate structure, metadata, dependencies, artifacts, and documentation.

**Packaging** is the process of assembling required components into a unit that can be stored, installed, deployed, or distributed. A package may be an archive, module, plugin, library, container image, or a format specific to the DSL runtime.

**Documentation** is the process of explaining the project's purpose, installation, usage, structure, contracts, limitations, and maintenance.

A project ready for handoff must help recipients answer:
- What problem does the project solve?
- Which compiler or runtime version is needed?
- Which dependencies are required?
- How is it built and run?
- What shapes do inputs and outputs take?
- What configuration is needed?
- How are common errors handled?
- Where do artifacts live and how are they deployed?
- What impact do new versions bring?
- Who maintains the project?

Source that runs on the author's machine is still not a handoff-ready product if it lacks a manifest, dependencies, or instructions.

## 2. Distinguishing source, build output, and packages

| Component | Meaning | Example |
|---|---|---|
| Source | Original files maintained by the development team | DSL, schemas, config templates |
| Build output | Compilation or generation results | Bytecode, generated clients, query plans |
| Package | Distribution unit containing necessary files | ZIP, JAR, module, plugin, image |

Source is normally stored in version control. Build output can be regenerated from source. A package is a curated collection matching a distribution contract.

### 2.1. Do not put every workspace file into the package

A workspace can contain temporary files, logs, caches, IDE metadata, internal test fixtures, local secrets, backups, and stale build outputs. Packages should contain only components needed for distribution.

### 2.2. Source packages and runtime packages

A source package can include DSL source, schemas, examples, and metadata so recipients can keep modifying it. A runtime package may contain only compiled artifacts, runtime descriptors, and resources needed for execution.

A project can publish both types.

### 2.3. A package is a contract

A package must define name, version, supported platforms or runtimes, entry points, dependencies, resources, installation steps, configuration, compatibility, and license. An unclear contract forces consumers to guess.

## 3. Project directory structure

An illustrative layout for a DSL project:

~~~text
order-automation/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── manifest.yml
├── dsl/
│   ├── schemas/
│   │   ├── order.schema.dsl
│   │   └── customer.schema.dsl
│   ├── rules/
│   │   └── eligibility.rules.dsl
│   ├── workflows/
│   │   └── fulfillment.workflow.dsl
│   └── integrations/
│       └── shipping.integration.dsl
├── config/
│   ├── defaults.yml
│   └── profiles/
│       ├── development.yml
│       └── test.yml
├── resources/
│   └── templates/
├── examples/
│   ├── sample-order.json
│   └── run-example.dsl
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── docs/
│   ├── getting-started.md
│   ├── architecture.md
│   ├── language-reference.md
│   ├── operations.md
│   └── diagrams/
├── scripts/
│   └── package-project.sh
└── build/
~~~

This is a sample structure; folder names should follow toolchain conventions and project scale.

### 3.1. DSL source

Organize source by capability or bounded context. Schemas, rules, workflows, and integrations can sit in separate folders so readers grasp the project quickly.

### 3.2. Configuration

Separate default configuration from environment profiles. Never commit secrets into source or configuration files.

### 3.3. Resources

Templates, external schemas, static files, and runtime resources must be explicitly managed. If the DSL references a resource, the package must include it or document how to supply it.

### 3.4. Examples and tests

Examples should run using simulated data. Tests should separate unit, integration, and fixtures so maintainers know which environment each test requires.

### 3.5. Documentation

Keep documentation close to the project and version it with source so docs evolve alongside behavior.

### 3.6. Build output

The build folder is typically generated automatically. It can be excluded from version control if output is reproducible, yet released packages must pull exact artifacts from matching builds.

## 4. Project manifest and metadata

The manifest describes the project to the compiler, package manager, or runtime.

~~~yaml
name: order-automation
version: 1.2.0
description: Order fulfillment rules and workflows
dsl:
  languageVersion: 3.0
  runtime: 6.2
entry:
  workflow: dsl/workflows/fulfillment.workflow.dsl
dependencies:
  - name: customer-schema
    version: 2.1.0
  - name: shipping-connector
    version: 4.0.2
package:
  type: dsl-module
  include:
    - dsl/**
    - config/defaults.yml
    - resources/**
    - docs/**
    - README.md
~~~

### 4.1. Name and version

The project name should be stable, recognizable, and follow registry conventions. Version identifies a release. The changelog must explain what changed between versions.

### 4.2. DSL version and runtime version

Project version and language version need not match. Project 1.2.0 can use DSL language 3.0 and runtime 6.2. State both clearly to avoid compatibility confusion.

### 4.3. Entry points

Entry points identify which workflow, module, or runtime file loads first. Projects with multiple entry points need instructions on choosing among them.

### 4.4. Dependencies

Dependencies need names, version constraints, and distribution sources. For reproducible builds, use a lockfile to lock resolution outcomes.

### 4.5. Package inclusion

Include and exclude rules determine which files enter the package. Do not archive the entire workspace by default.

### 4.6. Additional metadata

Maintainer, license, repository, documentation URL, supported platforms, checksums, and build provenance can be declared. Declare only verified information.

## 5. Dependency management

A DSL project can depend on schemas, connectors, libraries, runtime extensions, or other packages.

### 5.1. Direct and transitive dependencies

Direct dependencies are declared explicitly by the project. Transitive dependencies are pulled in by other dependencies.

~~~text
order-automation
  ├── customer-schema
  └── shipping-connector
        └── http-client
~~~

A project must know which dependencies are requested directly and which are resolved indirectly.

### 5.2. Version constraints and lockfiles

Constraints allow accepting versions within compatible ranges. Without locking resolution results, builds can drift over time. A lockfile records exact versions so build machines install identical dependencies.

### 5.3. Dependency sources

Dependencies can come from public registries, private registries, internal repositories, or local paths. Packages must declare sources and proper authentication mechanisms.

### 5.4. Compatibility

Verify that DSL version, runtime version, and extension APIs are mutually compatible. Do not bundle dependencies already supplied by the runtime if doing so creates duplicates or version conflicts.

## 6. Configuration and environments

Projects typically run across development, test, staging, and production. Configuration must be separated so one package deploys across multiple environments.

### 6.1. Defaults and environment profiles

Defaults should hold non-sensitive, sensible values, such as default timeouts or logical queue names. Profiles can override endpoints, logging levels, resource limits, or feature flags.

### 6.2. Secrets

Passwords, tokens, API keys, and private keys must be supplied via a secret manager or runtime credential mechanism. Never commit secrets into repositories, READMEs, packages, or build logs.

### 6.3. Configuration schemas

Each config key should specify name, type, required/optional, default, description, valid values, examples, and sensitivity classification.

### 6.4. Validation

The CLI or runtime should validate configuration before startup. Errors must identify the key, expected type, and how to fix it.

### 6.5. Separate config from logic

Environment-varying configuration should be separated from business logic. Do not hardcode production URLs into source if the project runs in multiple places.

## 7. Building and creating artifacts

Building transforms DSL source and dependencies into executable or distributable artifacts.

~~~text
Source + Manifest + Dependencies
              |
              v
          Validation
              |
              v
          Compilation
              |
              v
       Generated Artifacts
              |
              v
         Package Assembly
              |
              v
         Package Archive
~~~

### 7.1. Validation

Check manifest, source syntax, types, schemas, and dependencies before packaging.

### 7.2. Compilation or generation

The compiler can emit bytecode, generated clients, query plans, workflow graphs, or other runtime artifacts.

### 7.3. Resource collection

The build must gather resources referenced in source. Missing resources can allow compilation to succeed while causing runtime startup failures.

### 7.4. Package assembly

Copy source or artifacts, manifests, resources, and required documentation into a staging directory following the specified layout.

### 7.5. Archives and naming

Archives can be ZIP, TAR, JAR, or custom formats. Filenames should include project and version, for example:

~~~text
order-automation-1.2.0.dslpkg
~~~

If artifacts have platform-specific variants, filenames or metadata must reflect the target.

## 8. Reproducible builds

A reproducible build is the ability to produce equivalent artifacts from identical declared source, dependencies, toolchain, and build configuration.

### 8.1. Benefits

- Verify which source produced an artifact.
- Investigate differences between two builds.
- Reduce risk of unexpected dependency changes.
- Yield consistent results between CI and developer machines.
- Support auditing and supply-chain security.

### 8.2. Pin the toolchain

Specify compiler, runtime, plugin, and package manager versions. If builds depend on JDK or OS versions, specify the target environment.

### 8.3. Lock dependencies

Use lockfiles or dependency checksums so the same manifest never resolves to different package sets over time.

### 8.4. Normalize metadata

Timestamps, absolute paths, machine-specific identifiers, or file ordering can make archives differ despite identical source. Normalize metadata where tooling supports it.

### 8.5. Build provenance

Provenance describes the source revision, toolchain, pipeline, and workflow that created an artifact. This provides strong release evidence.

## 9. Selecting package contents

A package must include everything consumers need without unrelated clutter.

~~~text
order-automation-1.2.0/
├── manifest.yml
├── runtime/
│   └── workflow.bundle
├── schemas/
│   ├── order.schema
│   └── customer.schema
├── config/
│   └── defaults.yml
├── resources/
│   └── templates/
├── docs/
│   └── README.md
└── metadata/
    ├── checksums.txt
    └── provenance.json
~~~

### 9.1. Include and exclude

Include only files needed by the runtime or users. Exclude secrets, local environment files, temporary outputs, IDE metadata, caches, test credentials, logs, backups, and unrelated projects.

### 9.2. Generated artifacts

Builds must produce fresh artifacts from the right source version. Avoid picking up stale leftovers in the build folder.

### 9.3. Source maps and debug metadata

Source maps or debug metadata can be included in development/staging packages. Production packages must weigh size and information policies.

### 9.4. Test fixtures

Test fixtures are normally unnecessary in runtime packages, though they can ship in source packages or separate test bundles.

## 10. README: the user's starting point

The README is usually the first page users open. It must help them understand the project and take their first step.

A practical README may include:
1. Name and short description.
2. Problem the project solves.
3. Key features.
4. Environment requirements.
5. Installation.
6. Quick start.
7. Configuration.
8. How to run tests.
9. Directory structure.
10. Links to detailed documentation.
11. License and support information.

### 10.1. Describe purpose clearly

State which rules, queries, or workflows the project defines and who will use it.

### 10.2. Prerequisites

Specify compiler/runtime versions, registry access, credential references, and required dependencies.

### 10.3. Runnable quick start

Quick starts need exact commands and sample files. Users should be able to copy commands and check expected outputs.

### 10.4. Configuration

List required config keys, defaults, and how to supply secrets. Never include real credentials in examples.

### 10.5. Troubleshooting

The README can highlight common errors and link to detailed guides instead of stuffing all technical explanations inside it.

## 11. Quick starts and tutorials

A README introduces the project; a tutorial teaches users to complete a task.

A quick start should verify prerequisites, install the package, provide sample config, run an example, observe output, and point to next steps.

A tutorial should walk through a complete use case, such as creating an order-processing workflow. Explain each step, why structures were chosen, and post-execution results.

Do not skip steps: if environment variables or pre-built schemas are required, explain how to prepare them. Record expected outputs; if IDs or timestamps vary dynamically, clarify which parts change.

## 12. Language, project, and API references

References are exact lookup documentation, distinct from tutorials.

### 12.1. Language reference

Document grammar, keywords, types, operator precedence, built-in functions, null behavior, error semantics, and version availability.

### 12.2. Project reference

Document modules, entry points, workflows, rules, schemas, connectors, configuration, resources, and permissions.

### 12.3. API reference

If the project exposes APIs or extensions, document operations, methods/paths, parameters, request/response schemas, error codes, authentication, rate limits, compatibility, and examples.

### 12.4. Config reference

| Key | Type | Required | Default | Description |
|---|---|---|---|---|
| billing.endpoint | URL | Yes | None | Billing endpoint |
| billing.timeout | Duration | No | 5 seconds | Timeout duration |
| workflow.maxAttempts | Integer | No | 3 | Maximum retry attempts |
| logging.level | Enum | No | INFO | Log level |

### 12.5. Error reference

Each error code should include a description, cause, retryability, recommended action, and diagnostic details to attach when reporting incidents.

## 13. Architecture documentation

Architecture docs explain components and how they interact.

### 13.1. System context

A context diagram shows which systems surround the project, who calls it, and where data flows.

~~~text
Order Application
       |
       v
Order DSL Runtime
   |          |
   v          v
Inventory   Payment
 Service     Service
~~~

### 13.2. Components and data flow

Describe the parser, compiler, runtime, connectors, persistence, scheduler, and key modules. Data flows must specify inputs, transformations, storage locations, and outputs.

### 13.3. Sequence diagrams

Use sequence diagrams for multi-participant use cases, such as a workflow calling inventory and then payment.

### 13.4. Architecture decision records

For major decisions, record context, alternatives, decision, rationale, consequences, and revisit conditions. Decision records help maintainers understand why the project is designed as it is.

### 13.5. Keep diagrams in sync

Diagrams need sources or update procedures. Outdated diagrams create misunderstandings.

## 14. Examples and sample projects

Examples are both documentation and packageable assets.

- Small examples focusing on single concepts.
- End-to-end examples combining schemas, rules, workflows, configs, and tests.
- Fixtures using simulated data.
- Examples that run automatically in CI.
- Sample projects with READMEs explaining purpose, prerequisites, commands, and outputs.
- Example names reflecting goals like `basic-query`, `retrying-integration`, or `order-fulfillment`.

Examples should be tested against matching DSL versions so documentation does not go stale.

## 15. Operations and troubleshooting documentation

### 15.1. Deployment guide

Specify runtime requirements, environment variables, resources, network access, permissions, and deployment order.

### 15.2. Runbooks

Runbooks describe symptoms, initial checks, logs/metrics to inspect, recovery actions, escalation thresholds, and how to confirm service stability.

### 15.3. Troubleshooting guide

Each entry should cover symptom, possible causes, verification steps, remediation, and prevention.

### 15.4. Observability

List metric names, log fields, trace attributes, and required dashboards. Never include tokens or sensitive data in log examples.

### 15.5. Backup and recovery

Describe data requiring backups, retention, restore procedures, and post-recovery verification.

### 15.6. Operational limits

Document concurrency, timeouts, payload sizes, throughput, or quotas when they affect operations.

## 16. Changelogs and release notes

Changelogs record changes between versions. Release notes explain the impact of a release on users.

Changes can be grouped into Added, Changed, Fixed, Deprecated, Removed, and Security.

Write from the perspective of user impact rather than listing class or file names alone. Flag breaking changes, affected versions, and migration steps. Note known issues, workarounds, and links to migration guides when needed.

## 17. Semantic versioning and compatibility

Semantic Versioning typically expresses versions as `MAJOR.MINOR.PATCH`:

- MAJOR: incompatible changes.
- MINOR: backward-compatible functionality additions.
- PATCH: backward-compatible bug fixes.

### 17.1. Public contract

If the project publishes APIs, define which public surface is versioned. Internal implementations do not necessarily require bumping major if outside the contract.

### 17.2. Language and runtime versions

Language version can be declared separately in the manifest. Newer compilers may support multiple language versions. Clearly specify the supported runtime range.

### 17.3. Dependency compatibility

Releases must record minimum/maximum dependency versions or verified constraints.

### 17.4. Deprecation policy

Specify support windows, warnings, and planned removal versions. Consumers need sufficient time to migrate.

## 18. Migration guides and package upgrades

When a release changes source or configuration, provide upgrade instructions:

1. Check current version.
2. Back up source and necessary data.
3. Update dependencies.
4. Run migration tools or edit source.
5. Validate and compile.
6. Run tests.
7. Deploy to staging.
8. Monitor before full rollout.

Include before/after examples, migration order, codemod limitations, rollback conditions, and roll-forward scenarios. Never promise automated conversion of semantics that cannot be inferred.

## 19. Licenses and third-party notices

Distributed packages must carry accurate license information.

- LICENSE states terms for using, copying, modifying, and distributing the project.
- Third-party dependencies may require notices or attribution.
- Do not guess licenses when distribution rights have not been verified.
- Manifests can declare license identifiers and content links.
- External images, fonts, datasets, and snippets may also carry usage terms.

## 20. Checksums, signatures, and package integrity

Consumers need to verify that downloaded packages are intact and originate from a trusted source.

### 20.1. Checksums

Checksums like SHA-256 detect files altered during storage or download.

~~~bash
sha256sum order-automation-1.2.0.dslpkg
~~~

Checksum values must be distributed over a trusted channel.

### 20.2. Digital signatures

Digital signatures verify that a package was signed by a trusted identity. Private keys must be protected in a signing service or key management system.

### 20.3. Provenance

Provenance records source, commit, build pipeline, toolchain, and artifacts. Never embed secrets inside packages.

## 21. Software Bill of Materials

A Software Bill of Materials (SBOM) is an inventory of software components inside an artifact.

An SBOM can record package names, versions, suppliers, dependency relationships, licenses, hashes, and identifiers like PURL or CPE where appropriate.

An SBOM reveals which dependencies a project contains, aiding license reviews, vulnerability tracking, and impact assessment when a dependency has an incident. It must attach to a specific artifact and be regenerated on every release.

## 22. CI/CD for packaging and documentation

CI/CD ensures builds, docs, and packaging run consistently.

~~~text
Commit
  |
  v
Resolve Dependencies
  |
  v
Validate DSL
  |
  v
Compile / Generate
  |
  v
Run Tests
  |
  v
Build Documentation
  |
  v
Assemble Package
  |
  v
Generate Checksums / SBOM
  |
  v
Publish Artifact
~~~

### 22.1. Build in a clean environment

CI should build from a clean checkout and dependency lockfile to catch missing local files.

### 22.2. Validate docs and examples

Check links, code fences, generated references, and run examples inside a test environment.

### 22.3. Package inspection

List archive contents and verify no secrets, temporary files, or stale artifacts are included.

### 22.4. Artifact retention and approval

Retain artifacts per retention policy and tie them to commit or release IDs. Require reviews before publishing official packages.

### 22.5. Do not publish unverified artifacts

The pipeline must verify builds, metadata, and release conditions before pushing packages to registries.

## 23. Distribution and installation

Packages can be distributed via registries, internal repositories, artifact stores, or release pages.

### 23.1. Registries and private packages

Registries manage package names, versions, metadata, and access control. Private registries require authentication via credential managers or scoped tokens.

### 23.2. Installation

The README must supply installation commands matching the toolchain.

~~~bash
dsl package install order-automation@1.2.0
~~~

This is illustrative syntax; the actual CLI depends on the ecosystem.

### 23.3. Post-install verification

Check package version, dependency resolution, entry point, and runtime compatibility.

### 23.4. Offline installation

If environments lack internet access, document how to transfer artifacts, dependency caches, and checksums over internal channels.

### 23.5. Uninstall and upgrade

Describe how to remove packages, upgrade versions, and handle leftover config or data after uninstallation.

## 24. Access control and security during distribution

Packages may contain DSL source, schemas, and business logic.

- Registries can restrict permissions by team, project, or environment.
- CI should scan for accidentally committed or packaged credentials.
- Consumers can verify signatures, checksums, and provenance.
- Publish tokens should grant only necessary package write permissions.
- Install tokens need only read permissions.
- Never place production data or personal information in examples and fixtures.

## 25. Comprehensive example: Order Automation

Suppose a project contains order schemas, customer schemas, order classification rules, fulfillment workflow, inventory/payment connectors, test fixtures, and documentation.

### 25.1. Manifest

~~~yaml
name: order-automation
version: 1.2.0
dsl:
  languageVersion: 3.0
  runtime: 6.2
entry:
  workflow: dsl/workflows/fulfillment.workflow.dsl
dependencies:
  customer-schema: 2.1.0
  inventory-connector: 3.2.1
  payment-connector: 4.0.0
~~~

### 25.2. Build

1. Read manifest.
2. Resolve dependencies.
3. Validate schemas and DSL source.
4. Compile workflows and rules.
5. Collect resources.
6. Create runtime bundle.
7. Package manifest and docs.
8. Generate checksums, SBOM, and provenance.

### 25.3. Package layout

~~~text
order-automation-1.2.0.dslpkg
├── manifest.yml
├── runtime/
│   └── order-automation.bundle
├── schemas/
│   ├── order.schema
│   └── customer.schema
├── config/
│   └── defaults.yml
├── resources/
├── docs/
│   ├── README.md
│   ├── getting-started.md
│   └── operations.md
└── metadata/
    ├── checksums.txt
    ├── sbom.json
    └── provenance.json
~~~

### 25.4. README quick start

The README guides installing a compatible runtime, installing the package, supplying inventory and payment credentials via a secret manager, selecting an environment profile, running a sample order, and inspecting workflow results and traces.

### 25.5. Documentation set

The project provides getting started, architecture, references for schemas/rules/config/error codes, operations, and a migration guide.

### 25.6. Release

When releasing version 1.2.0, update the changelog, verify compatibility, build from the tagged commit, inspect package contents, generate SBOM/checksums, sign the artifact, publish to the registry, and record provenance.

### 25.7. Consumer verification

Recipients verify checksums or signatures, check the runtime version, install the package in a sandbox, supply their own config, and run smoke tests.

## 26. Project handoff checklist

### Source and structure

- [ ] DSL source sits in meaningful folders.
- [ ] Entry points are declared.
- [ ] Referenced resources are present in the package.
- [ ] Temporary files and secrets are excluded from packaging.
- [ ] Generated artifacts are built from the right source.

### Metadata and dependencies

- [ ] Project name and version are clear.
- [ ] DSL language and runtime versions are declared.
- [ ] Dependencies have constraints or lockfiles.
- [ ] Package inclusion is defined.
- [ ] License metadata is verified.

### Documentation

- [ ] README states purpose and prerequisites.
- [ ] Quick start can be followed step by step.
- [ ] Examples include expected inputs and outputs.
- [ ] Config reference describes required fields and defaults.
- [ ] Architecture and data flow are explained.
- [ ] Troubleshooting and operations guides exist.
- [ ] Changelog and migration guide are updated.

### Build and release

- [ ] Builds run in a clean environment.
- [ ] Package layout is stable.
- [ ] Artifacts carry clear names and versions.
- [ ] Checksums or signatures are generated when needed.
- [ ] SBOM and provenance are attached to artifacts.
- [ ] CI stores build and release metadata.
- [ ] Consumers have ways to install and verify.

## 27. Common mistakes

1. Packages depend on local files present only on the author's machine.
2. Manifest lacks runtime version or dependency constraints.
3. Lockfile is not updated, causing builds to diverge.
4. Secrets get packaged inside distributions.
5. README lacks runnable commands or clear prerequisites.
6. Documentation drifts out of sync with source version.
7. Package contains stale build outputs.
8. Missing changelog leaves consumers unaware of breaking changes.
9. Missing checksums or provenance when artifact verification is needed.
10. Skipping test installation from the archive, missing omitted resources.

## 28. Packaging and documentation workflow

1. Identify consumers and distribution purpose.
2. Standardize directory structure.
3. Identify source, resources, config, and generated artifacts.
4. Create a manifest with version, entry point, and dependencies.
5. Lock dependencies and pin the toolchain.
6. Write README and quick start.
7. Write language/project/API references.
8. Create architecture, operations, and troubleshooting guides.
9. Provide safe examples and test fixtures.
10. Update changelog, license, and migration guide.
11. Build from a clean workspace.
12. Assemble package per include/exclude rules.
13. Inspect package contents and metadata.
14. Generate checksums, signatures, SBOM, and provenance when needed.
15. Test-install the package in a clean environment.
16. Release artifacts and docs under the same version.
17. Save release records and upgrade guides.

## 29. Self-check exercises

### Exercise 1: Project structure

Design a folder layout for a DSL project with schemas, rules, workflows, integrations, tests, examples, and docs. Explain the rationale for the layout.

### Exercise 2: Manifest

Write a manifest containing name, version, languageVersion, runtime, entry point, dependencies, and package include list.

### Exercise 3: Package contents

Given a workspace containing source, caches, logs, secrets, tests, and generated code, determine which files belong in a source package and a runtime package.

### Exercise 4: Reproducible builds

List the elements that must be pinned or normalized so two builds from the same source produce equivalent artifacts.

### Exercise 5: README

Draft a README table of contents and define the minimum quick start content.

### Exercise 6: Architecture docs

Draw a context diagram and a sequence diagram for a workflow calling inventory and then payment.

### Exercise 7: Versioning

A release renames a public field and removes an old config key. Determine the appropriate version bump, changelog entry, and migration guide.

### Exercise 8: Supply chain

Explain the roles of checksums, digital signatures, provenance, and SBOMs. Indicate what question each one answers.

### Exercise 9: CI/CD

Design a pipeline to build the package, validate examples, build docs, inspect the archive, and store artifacts.

### Exercise 10: Handoff

Create a plan enabling a new developer to download the package, install the runtime, configure a sandbox, and run the sample project without asking the author.

## Conclusion

Packaging and documentation turn DSL source into a project that can be used, distributed, and maintained. A reliable package requires a clear manifest, managed dependencies, configuration separated from secrets, complete resources, and artifacts produced by reproducible builds. Documentation should serve varied needs: the README gets users started, tutorials guide tasks, references look up contracts, architecture explains structure, and runbooks support operations. Changelogs, semantic versioning, and migration guides help consumers understand release impact. Checksums, signatures, provenance, licenses, and SBOMs support verifying package integrity and origin. Finally, building in a clean environment, inspecting archive contents, and test-installing packages catch dependencies that exist only on development machines. When these elements are maintained alongside project versions, handing off and releasing a DSL becomes clear, repeatable, and trustworthy.
