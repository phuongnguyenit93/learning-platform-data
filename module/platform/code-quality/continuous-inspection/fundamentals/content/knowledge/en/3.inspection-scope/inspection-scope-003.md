# Handling Generated Code, Third-Party Code, and Unmaintained Files

## 1. Why define inspection scope clearly?

In continuous code quality inspection, tools typically run on every commit, pull request (PR), and CI pipeline. A repository may contain team-written code, code generated from schemas or code generators, vendor libraries, forked code, and legacy files that no longer have an owner. These file groups differ in origin, ownership, and editability.

Applying the exact same rule set and quality gate to every file can generate many warnings that cannot be acted on directly. For instance, a file regenerated on every build might repeatedly trigger formatting or complexity errors; hand-editing that file could be wiped out on the next generation run. A vendored library might produce hundreds of style warnings that the product team has no authority to edit line by line. Conversely, excluding all these files from every check can hide security vulnerabilities, committed secrets, or outdated library versions.

Therefore, defining scope is not merely choosing which directories are analyzed. It is deciding **which check types apply to which asset types, who is responsible for acting on results, and what evidence is used to accept risk**.

A sound scope policy should meet four requirements:

1. **Justified:** every inclusion or exclusion for a check step must have a clear purpose.
2. **Check-specific:** excluding from maintainability analysis does not mean excluding from dependency, secret, or security checks.
3. **Owned:** it must be clear who monitors, updates, or resolves issues in that code.
4. **Reviewable:** exceptions and exclusion lists must be re-examined as code, tools, or risks evolve.

## 2. Distinguishing three common file groups

### 2.1. Generated code

Generated code is code produced by a tool or process from another input, for example:

- Client/server code generated from OpenAPI, Protocol Buffers, or service schemas.
- Data mappers, serializers, parsers, or bindings created from definitions.
- Source files generated from templates, DSLs, or UI tooling.
- Code generated during the build to target a specific platform or configuration.

The defining trait of this group is that **the authoritative source usually lives in the schema, template, configuration, or generator**, while the output file may be overwritten when re-running the tool. Editing output files directly may be lost or break reproducibility.

That does not mean generated code is always harmless or needs no inspection. Generated files are still compiled, executed, packaged, and exposed to untrusted data. An outdated generator can produce insecure APIs; input schemas can expose data; generator or plugin versions can harbor vulnerabilities. Distinguish checking the structural style of output files from verifying the safety of the generated result.

### 2.2. Third-party code

Third-party code is code developed by an external organization or individual and used by the project. It may appear as:

- Dependencies downloaded via a package manager during build or deployment.
- Libraries copied directly into the repository (vendored source).
- A fork modified by the team to meet internal needs.
- SDKs, client code, plugins, or binaries distributed by a vendor.
- Sample code or snippets copied from another project.

Not all forms have the same manageability. Dependencies declared in manifests can be upgraded via package managers; vendored code may require manual updates; forks may need upstream syncing and maintaining local patches; binaries may require signature or checksum verification rather than source analysis.

Product development teams usually do not control the internal design of external libraries. Still, the organization remains responsible for version selection, usage configuration, download sources, licenses, known vulnerabilities, and dependency update practices.

### 2.3. Unmaintained files or components

An unmaintained file may be old code with no remaining owner, a rarely used module, an integration with a retired system, or a component the team no longer has sufficient knowledge to change safely. Common signs include:

- No clear responsible person or team.
- Lack of suitable tests, outdated documentation, or pipelines that stopped running.
- Use of end-of-life frameworks, runtimes, or libraries.
- Few changes over a long period yet still sitting in production execution paths.
- Every edit is difficult due to hidden dependencies or missing reproduction environments.

"Unmaintained" is a status of ownership and maintainability, not proof of low risk. An old module handling login, payments, or critical data may warrant high priority even if rarely touched. Conversely, a retired and isolated internal tool may have lower impact.

## 3. Do not use a single exclusion list across all tools

Quality inspection tools observe different attributes. The same file may not need certain maintainability rules yet still require security scanning or provenance checks.

| Check type | Generated code | Third-party code | Unmaintained code |
|---|---|---|---|
| Style, naming, maintainability | May reduce or skip some rules on stable outputs; prioritize schemas, templates, and generators | May omit team style gates on unmodified upstream code | Apply based on risk and fixability; older warnings may need a baseline |
| Build and compatibility | Verify outputs compile, stay compatible, and are reproducible | Check versions, platforms, and integration usage | Verify runtimes, frameworks, and dependencies remain supported |
| SAST and code security | Evaluate executable outputs and sensitive data paths; also inspect the generator | Scan vendored or forked code when feasible; also review vendor advisories | Prioritize by exposure and impact; do not exclude just because code is old |
| SCA and dependencies | Check generators, plugins, and libraries used to generate code | Check directly; track versions, vulnerabilities, and licenses | Check dependencies still used inside legacy modules |
| Secret scanning | Scan committed outputs and relevant artifacts | Scan code copied into the repository | Scan like other files, especially history and related configs |
| License and provenance | Check licenses of generators, templates, and inputs | Verify origin, licenses, copyright notices, and integrity | Verify usage rights and origin when history is unclear |

This table provides policy design guidance. Specific scope should depend on tool capabilities, repository architecture, legal requirements, and product risk.

For example, a `vendor/` directory may be excluded from naming and complexity rules to avoid warnings that cannot be fixed line by line. Yet that directory may still require dependency, license, secret, and vulnerability checks. If the SAST tool poorly supports that language or framework, the team must record the gap and select appropriate compensating evaluations.

## 4. Policy for generated code

### 4.1. Locate and mark generation sources

First, determine which files are truly generated. Do not infer solely from directory names or file suffixes because repositories may hold handwritten code in the same location. Useful indicators include:

- Headers inserted by the generator, such as lines stating "generated" or naming the tool.
- Build configurations explicitly specifying output directories and generation commands.
- Schemas, templates, or definition files directly tied to outputs.
- CI steps that regenerate and check for diffs.

Keep information about the generator and its version where the team can look it up. If outputs are committed to the repository, document which command creates them and from which inputs.

### 4.2. Prioritize checks where sustainable fixes live

When a warning appears in generated code, trace it back to the generation source:

1. Check whether the schema, template, or input configuration is valid and reflects requirements.
2. Check whether the generator and plugins are supported, have known faulty versions, or have secure configurations.
3. Determine whether the warning originates from the generator, the input, or how the project uses the generated file.
4. If possible, fix the input or upgrade the generator, then regenerate the code.
5. Re-run builds, tests, and appropriate checks on the generated output.

Do not edit output files directly if the next generator run will overwrite them. If an output must be patched because the generator cannot yet be fixed, maintain a re-application process, an owner, and checks to detect when the patch is no longer needed.

### 4.3. Decide which checks may be exempted

Exempting certain maintainability rules on generated code can be considered when:

- Files are reliably identified and the exclusion scope is narrow.
- Outputs are reproducible from version-controlled sources.
- The generator and inputs are controlled and owned.
- Other appropriate checks still cover execution, security, and dependency risks.
- PRs or pipelines can detect unexpected diffs in outputs.

Avoid using a broad pattern like `**/generated/**` to exclude all checks if it also contains templates, handwritten code, or configs that might hold secrets. Distinguish directories holding generator inputs from directories holding generated outputs. Inputs and generation tools usually still require review like team-managed code.

## 5. Policy for third-party code

### 5.1. Manage dependencies via declared metadata

For automatically downloaded dependencies, manifests and lockfiles are key sources for identifying package names, direct versions, and transitive dependency trees. Teams should:

- Use pinned versions or controlled dependency reproducibility mechanisms.
- Track both direct and transitive dependencies.
- Record trusted registries or repositories.
- Monitor security advisories and version support lifetimes.
- Evaluate licenses and distribution obligations before introducing a package into the product.
- Maintain a process for upgrades, compatibility testing, and rollback when needed.

SCA (Software Composition Analysis) identifies components and matches them against vulnerability or license databases. SCA results depend on package recognition, database freshness, and whether the tool accurately parses manifests, lockfiles, binaries, or SBOMs. "No vulnerabilities reported" does not mean a dependency has no undisclosed vulnerabilities or vulnerabilities unrecognized by the tool.

### 5.2. Manage vendored code and forks

For third-party code copied into the repository, preserve origin metadata and upstream versions. If internal patches exist, document what each patch solves and how to sync with future upstream releases.

For forks, identify:

- Upstream repository and most recent upstream commit.
- Internal patches and the reasons they exist.
- The person or team responsible for maintaining the fork.
- Process for pulling security fixes from upstream.
- Tests required after syncing.

If a library cannot be upgraded due to compatibility, evaluate isolating it, reducing its usage surface, applying patches, replacing it, or time-boxed risk acceptance. Do not allow an unowned fork to become a critical dependency without a plan.

### 5.3. Check licenses, provenance, and integrity

Third-party code risks extend beyond technical bugs. Teams need to know under what terms they may use and distribute code, where code came from, and whether downloaded content was tampered with.

Measures may include:

- Maintaining a component inventory or SBOM (Software Bill of Materials) for builds/releases.
- Preserving licenses, copyright notices, and attributions required by each package.
- Verifying checksums or signatures when published by the vendor.
- Restricting package registries and write permissions in pipelines.
- Monitoring unusual dependency changes in PRs.
- Recording approval evidence for license or sourcing exceptions.

An SBOM helps answer which components a product contains, but SBOM quality depends on generation completeness and the ability to recognize bundled or copied components.

### 5.4. When should third-party source code be scanned?

Applying full internal style rules to upstream source is not always necessary. However, direct source scanning is warranted when:

- Code is vendored or forked and editable inside the repository.
- Code runs within the main application's process or privileges.
- The library lacks reliable advisories or package metadata.
- The team has applied security patches or altered upstream behavior.
- Contractual, standard, or regulatory requirements mandate source inspection.

When source code cannot be scanned or verified, document that limitation and compensate through version updates, origin verification, integration testing, privilege isolation, or vendor assessment.

## 6. Policy for unmaintained files and modules

### 6.1. Inventory instead of excluding by default

When discovering an unmaintained component, record at minimum:

| Field | Question to answer |
|---|---|
| Path/scope | Which files, directories, or modules are involved? |
| Function | Which business flow does the component serve? |
| Interim owner | Who will receive warnings and make decisions during an incident? |
| Criticality | If the component fails or is exploited, what is the impact? |
| Support status | Are the runtime, framework, and dependencies still supported? |
| Testability | Are there tests, runtime environments, and reliable reproduction steps? |
| Plan | Continue maintaining, isolate, replace, or decommission? |

If no permanent owner is available, engineering management or operations must assign an interim point of contact. Lack of a maintainer must not become a reason for warnings to be ignored.

### 6.2. Prioritize by risk and change frequency

A practical approach evaluates two dimensions together:

- **Impact:** which data, permissions, users, services, and processes are affected if the component fails?
- **Likelihood of change:** is the component invoked frequently, modified in PRs, or dependent on changing APIs?

Critical but rarely changed modules still need protection via security checks, monitoring, and platform upgrade plans. Frequently modified modules lacking tests should be prioritized for adding tests or stricter reviews. A retired legacy tool should be verified as no longer invoked before excluding it from scope or deleting it.

Do not assess risk solely by recent commit count. Rarely modified code can still be core infrastructure, and heavily modified code may merely be documentation or dev tooling.

### 6.3. Use a baseline to manage legacy debt while keeping control over new changes

In long-lived codebases, existing warnings may be too numerous to fix all at once. Teams can record a baseline for triaged legacy issues, then enforce stricter quality gates on new code or modified sections.

A baseline needs a clear scope, timestamp, or reference commit. It must not make warnings vanish from visibility. Track backlog counts, warning age, risk level, and remediation progress.

When a PR touches an old module, inspect warnings related to the modified code and affected flows. If the team fixes a bug in a legacy file, that change should not be exempt from checks merely because the file is on a legacy list. Apply a "do not add quality debt" principle: new changes must meet current standards and, where practical, reduce related existing issues.

## 7. Designing scope by inspection layer

An effective policy usually separates scope by tool category rather than relying on a single include/exclude list.

| Inspection layer | Scope to define | Handling exceptions |
|---|---|---|
| Maintainability analysis | Team-owned sources, new code, editable files | Narrowly exclude generated/upstream where rules do not fit; document source and rationale |
| Build and tests | Code packaged or affecting product behavior | If unbuildable/untestable, document unverified parts and compensating plan |
| SAST | Executable code, data flows, and critical components | Exceptions require security review, approver, and expiration date |
| SCA | Manifests, lockfiles, binaries, containers, and packaged components | Record unrecognized dependencies or missing metadata |
| Secret scanning | Sources, configs, scripts, and files that may hold credentials | Do not exclude broadly; confirmed false positives must be scoped per pattern |
| License/provenance | Distributed internal and external components | Store approvals and evidence of usage rights |

A single file can appear in multiple scopes. For instance, an auto-generated client file may skip naming checks, yet still be built, scanned for secrets, and reviewed for sensitive data paths. Vendored dependencies may sit outside team complexity gates while remaining within SCA and license governance.

## 8. Writing controlled include/exclude rules

### 8.1. Keep patterns narrow and understandable

When configuring tools, prefer patterns naming specific directories or file types. Avoid excluding the entire repository just because a few files produce noisy warnings. Conceptual scope illustration:

```text
# Illustrates how scope is organized, not the configuration syntax of a specific tool.

Maintainability analysis:
  include: src/application/**, src/domain/**
  exclude: src/generated/client/**

SCA:
  include: dependency manifests, lockfiles, packaged components
  exclude: do not exclude generated code merely because it is generated

Secret scanning:
  include: source, scripts, configuration, committed generated files
  exclude: suppress only confirmed false-positive patterns via the tool's mechanism
```

This example only illustrates separating scope per inspection layer. Actual field names and syntax must follow the documentation of the tool in use.

### 8.2. Distinguish excluding from inspection vs. dismissing warnings

These two actions have different effects:

- **Excluding from scope:** the tool does not analyze part of the files or directories in that run. Issues in that area may not appear in reports at all.
- **Suppressing or marking a warning:** the tool detected the issue, and the team decided not to act on that specific warning through a supported workflow.

If a rule causes a false positive on one line or case, a rule-and-location-scoped suppression is easier to control than excluding an entire directory. Still, suppressions must also be explained, bounded, and reviewed.

### 8.3. Every exception needs an owner and an expiration

Exception records should include:

- Exact scope: which rule, file, module, or dependency is affected.
- Rationale: generated code, technical limitation, false positive, or accepted risk.
- Impact analysis: which classes of problems might go undetected.
- Compensating controls: alternative security scans, manual reviews, isolation, or additional tests.
- Approver and tracking owner.
- Expiration date or re-evaluation trigger.

Permanent unowned exceptions easily become blind spots. Periodically review expired exceptions, moved directories, changed generators, or replaced dependencies.

## 9. Integrating into commits, PRs, and CI

A CI flow can structure checks into the following steps:

1. **Identify changes:** determine the commit, added/modified/deleted files, and affected components.
2. **Classify origin:** identify whether files are team-written, generated, vendored/forked, or belong to legacy modules.
3. **Run appropriate inspection layers:** apply maintainability, build/test, SAST, SCA, secret, and license policies by category.
4. **Evaluate exceptions:** verify exceptions are still valid, properly scoped, and owned.
5. **Surface results in the PR:** display new warnings, high-risk issues, and uncovered scope.
6. **Follow up post-merge:** track dependencies needing upgrades, expiring exceptions, and quality debt to remediate.

The following diagram illustrates this routing:

```mermaid
flowchart TD
    A[Commit or pull request] --> B[Identify files and components]
    B --> C{Classify origin}
    C -->|Team-owned code| D[Maintainability, build, tests, and security]
    C -->|Generated code| E[Check generator, inputs, and relevant outputs]
    C -->|Third-party code| F[SCA, license, provenance, and integration checks]
    C -->|Unowned legacy code| G[Assess risk and assign point of contact]
    D --> H[Aggregate evidence and exceptions]
    E --> H
    F --> H
    G --> H
    H --> I{Severe new issues?}
    I -->|Yes| J[Block or require remediation per quality gate]
    I -->|No| K[Review and document uncovered scope]
    J --> L[Fix, update, or approve time-bound exception]
    K --> M[Track quality debt and exceptions]
    L --> M
```

Not all checks need to run at the same time. Secret scanning and fast checks can run on commits; deep analysis, full dependency-tree SCA, or artifact inspection can run at other CI stages. What matters is that each risk has a clear control step and results trace back to the exact commit or artifact.

## 10. Practical example: repository with generated client code and a vendored library

Suppose a service has the following structure:

```text
src/
  application/          # Team-written business code
  generated/client/     # Client generated from OpenAPI
vendor/payment-sdk/     # SDK copied into the repository
legacy/reporting/       # Old module, unclear maintainer
api/openapi.yaml        # Source schema for the client
```

The team can establish the following policy:

- `src/application/`: apply full maintainability rules, tests, SAST, and new-change checks.
- `src/generated/client/`: inspect the OpenAPI source, generator version, reproducibility, build, and appropriate security checks. Some style rules on output files may be waived once verified as generated code.
- `vendor/payment-sdk/`: record upstream version and source; track licenses, advisories, and patches. Run security checks on vendored code when possible; prevent upstream style warnings from drowning out real risk alerts.
- `legacy/reporting/`: identify usage paths and an interim owner; check dependencies and security risks; use a baseline for old debt while strictly controlling new changes.
- `api/openapi.yaml`: review as a project-managed input since schema changes alter generated code and the API contract.

When a PR modifies `api/openapi.yaml`, CI should regenerate the client and detect if outputs are out of sync. When the payment SDK gets a new advisory, the team must evaluate the version and upgrade feasibility even though the SDK resides in `vendor/`. When a PR modifies the reporting module, checks for that legacy code must re-run and the responsible owner must review the results.

This example shows multiple inspection policies can coexist in one repository. Policies are chosen based on each component's origin and risk while preserving clear accountability.

## 11. Common mistakes

| Mistake | Consequence | Better approach |
|---|---|---|
| Excluding all of `generated/` from every tool | May miss secrets or security bugs in executable code | Waive only unsuitable rules; retain necessary safety checks |
| Assuming third-party dependencies are not the team's responsibility | Fails to track CVEs, licenses, or end-of-life versions | Maintain SCA, SBOM, and an upgrade process |
| Editing generated code directly | Changes lost on regeneration or outputs become non-reproducible | Fix schemas, templates, or generators; if patched, manage explicitly |
| Excluding legacy modules because nobody wants to fix them | Persistent blind spot in components that may still serve production | Assign interim owner, assess risk, and make a plan |
| Using one broad wildcard across multiple check types | Scope may inadvertently hide handwritten code and configurations | Split config by inspection layer and use narrow patterns |
| Baselining all legacy warnings without tracking | Quality debt stays hidden and may grow | Track age, risk level, and rules for new code |
| Never re-checking exceptions | Exceptions outlive their justification | Attach owners, expiration dates, and periodic reviews |

## 12. Checklist when setting up or reviewing scope

- [ ] Team-written code, generated code, dependencies, vendored/forked code, and unmaintained modules have been identified.
- [ ] Authoritative sources of generated code and generator versions are identified.
- [ ] Input files, templates, and generated output files are distinguished.
- [ ] Direct dependencies, transitive dependencies, and packaged components are identified.
- [ ] Upstream sources, versions, internal patches, and licenses of third-party code are recorded.
- [ ] Owners or interim points of contact are assigned for legacy components.
- [ ] Includes/excludes are separated per inspection layer.
- [ ] Exclusion patterns are narrow enough not to accidentally omit handwritten code or critical configs.
- [ ] Secret scanning and essential security checks still cover executable files or files holding sensitive data.
- [ ] Baselines have a reference point and a way to track existing issues.
- [ ] Each exception has a rationale, approver, compensating control, and review date.
- [ ] PRs clearly display checked scope, unchecked scope, and new issues.

## 13. Principles for maintaining scope over time

Inspection scope should not be treated as a one-time setup. Repositories evolve when adding generators, upgrading frameworks, swapping libraries, moving directories, or retiring modules. Tools also evolve in file detection, rules, and exception handling.

Teams should review scope during major architectural or pipeline changes, when an important dependency receives an advisory, when generated code moves to a new process, or when a component loses its maintainer. Signals to track include active exception counts, overdue dependency updates, age of high-risk warnings, unowned module counts, and the proportion of critical files actually inspected.

When adjusting policy, compare before-and-after results on the same commit when possible. This separates actual code quality changes from scope or tool configuration changes. If scope must be narrowed due to technical constraints, document the gap and compensating controls.

In continuous inspection, generated code, third-party code, and unmaintained code require different management because their origins and editability differ. Still, each component must have an appropriate risk control mechanism. Good scope enables tools to deliver actionable signals, helps teams understand what has been checked, and ensures exceptions never turn into long-term blind spots.
