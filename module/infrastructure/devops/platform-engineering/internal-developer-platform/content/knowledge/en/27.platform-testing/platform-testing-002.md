# Testing Templates Using Actually Generated Projects and Build Results

## Learning Objectives

After this lesson, you can:

1. Explain why Internal Developer Platform (IDP) templates must be tested using **actually generated projects**, rather than only checking sample files or the template repository.
2. Design a template contract: metadata, input parameters, defaults, constraints, generated files, ownership, dependencies, lifecycle, and supported toolchains.
3. Build a generation test suite covering multiple parameter combinations, including positive, negative, boundary, conditional files, and naming collisions.
4. Automatically generate a project from a template, install dependencies, run lint/typecheck/test/build, start dependencies, and verify output artifacts.
5. Test generated projects across local environments, Dev Containers, remote workspaces, and CI to catch environment differences.
6. Verify pipelines, service catalog metadata, ownership, security defaults, secret handling, deployment manifests, and observability of new projects.
7. Test template upgrades, migrations of previously generated projects, backward compatibility, and rollback procedures.
8. Design test matrices, fixtures, ephemeral environments, artifact retention, quality gates, and KPIs measuring both template quality and developer experience.

## 1. Context: The Template Repository Is Green, Yet Generated Projects Fail to Run

A platform team creates a Node.js service template. The template repository has a README, source code, a Dockerfile, CI workflows, and catalog configuration. Template unit tests all pass. However, when a developer selects the template in the portal, enters a service name, team, and database option, and generates a new project, the new project fails because:

- Placeholders in the package name were not completely replaced.
- The CI workflow file references paths that do not exist after rendering.
- A hyphenated service name requires different conversion rules for package names or Kubernetes resources.
- A file meant only for the database option is still generated when the developer chooses no-database.
- Required environment variables are listed in the README but missing from sample env files or CI.
- The generated project has a package lockfile that does not match `package.json`.
- The Dockerfile builds inside the template repository but fails to build from the generated project directory.
- The owner/team in catalog metadata is a dummy value rather than the team the developer selected.
- A secret placeholder is written into a config file as if it were a usable credential.
- A new template version adds a required field, preventing projects generated from older versions from updating.
- The README instructs running tests with a different command than CI uses.
- CI passes only because it runs against the template repository, not against a project rendered from the template.

This demonstrates that **template source is not the final product**. The actual product is the generated project, with usable names, configuration, dependencies, metadata, pipelines, and build/test behavior.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP provides a service catalog, templates, self-service APIs, and golden paths so developers can self-create services, provision resources, and deploy via standardized workflows. Templates must therefore be tested like a project factory: valid inputs produce valid projects; invalid inputs are clearly explained; and new projects can be built, tested, run, and maintained going forward.

> **Principle:** test templates by rendering them into a new project in an isolated environment, then verifying that the generated project itself executes its promised workflow.

## 2. Distinguishing Template Tests from Generated-Project Tests

Templates have multiple layers to verify. No single test type proves the entire golden path works.

| Test Layer | Target | Question to Answer |
|---|---|---|
| **Metadata validation** | Template manifest/catalog metadata | Does the template have valid ID, owner, version, tags, and supported lifecycle? |
| **Parameter validation** | Input schema and constraints | Are valid inputs accepted and invalid inputs clearly rejected? |
| **Rendering test** | Template engine and file tree | Are placeholders, conditionals, loops, and file transforms correct? |
| **Generated-project test** | Newly rendered project | Does the project have the right files, names, config, and dependencies? |
| **Build/test verification** | Generated project | Do lint, typecheck, tests, packaging, and build pass? |
| **Runtime smoke test** | Running application | Do health endpoints, configuration, and dependencies work? |
| **Pipeline test** | CI workflow of the new project | Is the pipeline detected, executed, and producing reports/artifacts? |
| **Platform integration test** | Portal, catalog, provisioning API | Can a developer create a project via the golden path? |
| **Upgrade test** | Older project and new template version | Is migration safe, reviewable, and rollback-capable? |
| **Experience test** | Developer journey | How long does it take from picking a template to the first successful build? |

### 2.1. Checking the Template Repository Is Not Enough

A template repository may build on its own because it contains hardcoded package names, manually rendered files, pre-installed dependencies, Git history and configuration absent in new projects, environment variables present on the runner but undeclared, CI workflows that only run inside the template repository, or generated files that are ignored/uncommitted.

A generated project can differ significantly from the template repository. Therefore, tests must create a new project in a temporary directory or sandbox repository and run workflows on that project.

### 2.2. The Generated Project Is the Test Subject

A valid test subject requires:
- Its own project directory.
- Post-render file tree.
- Resolved metadata.
- Dependency lockfile.
- Source code and configuration.
- CI workflow.
- Build/test reports.
- Artifact digest or runtime smoke evidence.
- Generation inputs and template version for traceability.

Never manually edit a template test subject to make tests pass. If edits are needed, fix the template or generator and re-render.

## 3. Templates as Versioned Contracts

Templates should have clear contracts similar to API contracts. The contract defines inputs, outputs, behavior, compatibility, and support responsibilities.

### 3.1. Parts of a Template Contract

| Component | Example | Check |
|---|---|---|
| Template identity | `service-node-api` | Unique, stable ID |
| Version | `2.4.0` | Unambiguous version |
| Owner | `group:platform-developer-experience` | Owner exists and is accountable |
| Project type | `backend-service` | Accurate catalog classification |
| Parameters | `name`, `owner`, `runtime`, `database` | Schema, defaults, and validation |
| Generated paths | `src/`, `tests/`, `.github/workflows/` | Required files exist |
| Conditional features | `database`, `queue`, `observability` | Files and dependencies match selections |
| Toolchain | Node, package manager, container engine | Supported versions |
| Commands | `bootstrap`, `lint`, `test`, `build` | Executable commands |
| Dependencies | Runtime packages, platform APIs | Version/registry policy |
| CI workflow | build/test/scan | Workflow runs on generated project |
| Security defaults | Non-root, permissions, secret references | Guardrails applied |
| Lifecycle | Upgrade, deprecation, support window | Clear path for older projects |
| Documentation | README, runbook, ownership | Instructions match actual behavior |

### 3.2. Template Version vs. Generator Version

Distinguish:
- **Template version:** content and structure of the generated project.
- **Generator version:** engine processing placeholders, conditionals, and transformations.
- **Platform API version:** API the portal calls to initialize projects or resources.
- **Toolchain version:** compiler, runtime, package manager, base image.
- **Generated project version:** version recorded in the new project's metadata.

If only the template version is recorded, generator behavior changes can make reproducing older projects difficult. Generation records should capture both template and generator versions.

### 3.3. Output Contract

A template contract must commit to which files always appear; which files appear only when options are enabled; which placeholders must be replaced; which build/test commands are supported; which dependencies or external resources are required; which policy/security defaults apply; which steps developers must complete after generation; and which behaviors are unsupported.

Do not promise a template creates a production-ready service if the new project still requires an owner, secret bindings, domain, database approval, or deployment target.

## 4. Designing Input Schemas and Validation

### 4.1. Input Parameters Must Have Types and Constraints

A template form might accept project/service name, display name and description, owner team, repository visibility, runtime/language, database/cache/message broker options, deployment target, observability profile, data classification, region, and dependency preferences.

Each input needs type and allowed values; required/optional status; default; min/max length or numeric range; pattern/format; cross-field constraints; authorization rules; sanitization/escaping policy; and mapping to output files.

### 4.2. Example Input Manifest

The following example uses an organization's illustrative schema, not a mandatory format for Backstage or any specific template engine.

~~~yaml
apiVersion: platform.example/v1
kind: ProjectTemplate
metadata:
  name: service-node-api
  version: "2.4.0"
  owner: group:platform-developer-experience
spec:
  parameters:
    - name: serviceName
      type: string
      required: true
      pattern: "^[a-z][a-z0-9-]{2,39}$"
    - name: owner
      type: catalog-entity-ref
      required: true
    - name: runtime
      type: enum
      required: true
      values:
        - node-22
        - node-24
      default: node-22
    - name: database
      type: enum
      required: true
      values:
        - none
        - postgres
      default: none
    - name: enableObservability
      type: boolean
      default: true
  output:
    projectRoot: "{{ values.serviceName }}"
    commands:
      bootstrap: "make bootstrap"
      test: "make test"
      build: "make build"
~~~

### 4.3. Validation Must Run on the Server

The portal may validate for instant feedback, but the self-service API must re-verify:
- Caller has permission to create projects under the selected owner/team.
- Entity reference exists and is active.
- Service name does not collide within the namespace/scope.
- Runtime option is currently supported.
- Database/region options comply with policy.
- Parameters do not contain path traversal or template injection.
- Feature combinations are compatible.
- Quota and budget are sufficient if generation provisions resources automatically.

Never trust browser data just because the UI checked it.

### 4.4. Positive, Negative, and Boundary Inputs

| Group | Example | Result |
|---|---|---|
| Positive | `checkout-api` | Accept |
| Positive | `orders-worker-2` | Accept |
| Boundary min | Name at exact minimum length | Accept if rule allows |
| Boundary max | Name at exact maximum length | Accept |
| Negative | Empty string | Reject |
| Negative | Starts with a digit | Reject per pattern |
| Negative | Contains spaces or path characters | Reject |
| Negative | Duplicate name | Conflict with remediation |
| Negative | Non-existent owner | Reject |
| Negative | Caller not in owner team | Deny |
| Negative | Deprecated runtime | Reject or warn per policy |
| Negative | Unsupported database/region combination | Reject clearly identifying related fields |

Do not test only a single default input. Cover character types, lengths, optional fields, and conditional combinations.

## 5. Template Rendering and File Tree Testing

### 5.1. Checking That Placeholders Are Resolved

After rendering, scan for leftover placeholders:
- `{{ values.serviceName }}`
- `{{ values.owner }}`
- Tokens matching the specific generator's syntax.

Avoid false positives on legitimate placeholders in sample documentation or runtime templates. Scan output files using an allowlist and known placeholder syntaxes.

### 5.2. File Tree Snapshot Testing

Snapshots help detect added/removed files, changed paths, altered config contents, modified CI workflows, and missing generated metadata.

However, snapshots are only one layer. Seeing a `Dockerfile` in a snapshot does not prove Docker builds succeed. A matching `package.json` snapshot does not prove dependencies install or tests run.

### 5.3. Conditional Files

For example, the `database` option:
- `database=none`: do not generate migrations, DB client, or DB workflows.
- `database=postgres`: generate migrations, DB config, Compose service, integration tests, and documentation.
- `observability=false`: do not generate collector config or instrumentation dependencies if specified by the contract.
- `observability=true`: generate tracing/metrics configuration and local instructions.

Test each branch and check both file presence and absence. Unselected files left behind can pull in unnecessary dependencies, secrets, or policy violations.

### 5.4. Path Safety and Naming Transforms

A single `serviceName` input may be transformed into a package name, directory name, Docker image name, Kubernetes resource name, catalog entity name, DNS label, and database/schema name.

Each target has distinct rules. A display name might contain spaces and Unicode, whereas package names and DNS labels are restricted. Test collisions, normalization, lowercasing, truncation, and reserved words.

Do not apply arbitrary string replacement uniformly across all outputs. An input may require different escaping for YAML, JSON, shell, SQL, URLs, and source code.

## 6. Generating Real Projects in a Test Harness

### 6.1. Generation Testing Flow

~~~mermaid
flowchart TD
    Input["Test input + template version"] --> Validate["Validate parameters and policy"]
    Validate --> Render["Render into isolated temp directory"]
    Render --> Inspect["Inspect generated file tree and placeholders"]
    Inspect --> Install["Install locked dependencies"]
    Install --> Static["Lint / typecheck / static checks"]
    Static --> Unit["Run unit and component tests"]
    Unit --> Build["Build/package generated project"]
    Build --> Runtime["Start app and ephemeral dependencies"]
    Runtime --> Smoke["Health, API and dependency smoke tests"]
    Smoke --> CI["Validate generated CI workflow"]
    CI --> Evidence["Collect reports, artifact and provenance"]
    Evidence --> Cleanup["Destroy temporary resources"]
~~~

### 6.2. What Should the Test Harness Do?

The harness can:
1. Pin a fixed template version.
2. Generate a unique test run ID.
3. Supply an input fixture.
4. Render the project into a temporary workspace.
5. Record the generation manifest and template/generator versions.
6. Run contract commands.
7. Collect logs, exit codes, and reports.
8. Save artifact metadata.
9. Clean up directories, containers, namespaces, and cloud resources.
10. Return aggregated results to CI.

Each run must be isolated so parallel tests do not overwrite each other's projects or resources.

### 6.3. Do Not Use Stale Output Caches as Generation Evidence

Each test must render a fresh project or ensure cache keys include template version, generator version, input values, and relevant environment details. Building a project generated last week does not prove the current template renders valid output.

### 6.4. Test Run Manifest

Example record:

~~~json
{
  "testRunId": "template-test-2026-001",
  "template": "service-node-api",
  "templateVersion": "2.4.0",
  "generatorVersion": "1.8.2",
  "inputFixture": "postgres-observability",
  "sourceRevision": "abc1234",
  "toolchainProfile": "node-22-linux-amd64",
  "generatedProjectDigest": "sha256:example",
  "result": "PENDING"
}
~~~

The digest value here is a placeholder, not a real checksum. The manifest should record the final status and link reports/artifacts upon completion.

## 7. Testing Generated Projects with Real Builds

### 7.1. Minimum Steps

A generated project should run the steps promised by the template contract:
1. Bootstrap toolchain.
2. Install dependencies in lockfile/frozen mode.
3. Lint and format check.
4. Typecheck or compile.
5. Unit/component tests.
6. Build/package.
7. Validate generated configuration.
8. Runtime smoke test if the template produces a runnable service.

Not every template must run every step. Templates for libraries, CLIs, services, Terraform modules, and data pipelines have different acceptance criteria. The test suite should match the project type.

### 7.2. Builds Must Run from the Generated Project Root

Avoid running commands in the template repository and merely checking output files. The harness must change the working directory to the generated project root, use its own lockfile, and avoid relying on files in parent directories outside the project.

### 7.3. Do Not Let the Test Environment Mask Missing Dependencies

A generated project might build on a runner simply because the runner has undeclared global tools pre-installed. To detect this:
- Use clean runner/container images.
- Avoid installing tools manually outside the contract.
- Use package manager lockfiles.
- Record tool versions.
- Run a doctor check to verify prerequisites.
- Try new projects in a Dev Container or remote workspace profile.

### 7.4. Traceable Build Results

Record template/generator version, input fixture ID (no secrets), generated project digest, commit/source revision, toolchain/base image digest, commands and exit codes, build/test reports, artifact digest, runtime smoke result, and cleanup status.

When a template test fails, the team must be able to reproduce the exact project with the same inputs and versions.

## 8. Testing Multiple Parameter Combinations

### 8.1. Test Matrix

Suppose a template has runtime `node-22` or `node-24`; database `none` or `postgres`; observability `true` or `false`; deployment `Kubernetes` or `serverless`. A full Cartesian product yields 2×2×2×2 = 16 combinations. With more parameters, combinations grow rapidly. Not every combination needs to run on every commit, but you must choose a reasoned strategy.

### 8.2. Matrix Strategies

| Strategy | Usage | When Appropriate |
|---|---|---|
| **Full matrix** | Test every combination | Small choice space, high risk |
| **Pairwise** | Every pair of values appears at least once | Many parameters, pairwise interactions |
| **Risk-based** | Prioritize complex/critical combinations | History of bugs or feature risk |
| **Boundary matrix** | Test min/max/empty/invalid | Validation and naming |
| **Smoke matrix** | A few standard configurations | Fast feedback on every PR |
| **Nightly matrix** | Broad periodic matrix | Reducing PR cycle time |

Pairwise testing does not guarantee catching defects that occur only through three- or four-way parameter interactions. Critical combinations need explicit tests.

### 8.3. Representative Fixtures

Maintain clearly named fixtures:
- `minimal-no-database`
- `postgres-with-observability`
- `restricted-region`
- `serverless-deployment`
- `maximum-name-boundary`
- `legacy-compatible-input`

Fixtures must contain only non-sensitive data. Never hardcode real users, teams, or tokens.

### 8.4. Testing Default Values

Defaults are part of the contract. Test omitting optional inputs; passing explicit defaults; passing empty strings/nulls if permitted by the schema; changing defaults in new versions; and whether defaults comply with policies and supported toolchains.

Changing a default can alter newly generated projects significantly even when developers do not change their selections. Document changes in release notes and test them.

## 9. Testing Dependencies, Lockfiles, and Package Integrity

A generated project needs a dependency graph consistent with its manifest:
- Correct package manager and version.
- Lockfile exists and is in sync.
- Frozen install succeeds.
- Permitted registries are reachable.
- Dependency versions do not use mutable/`latest` tags outside policy.
- Install scripts do not require unnecessary privileges.
- Native modules build on supported architectures.
- Dependency vulnerabilities are scanned per policy.

Example test:

~~~bash
corepack enable
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
~~~

These are illustrative commands for a Node/pnpm template. The test harness should execute each command with timeouts and capture output; do not assume one package manager fits every template.

### 9.1. Lockfile Consistency

If a template updates `package.json` without updating the lockfile, frozen install must fail. This is a template bug, not a reason for CI to re-resolve new dependencies and continue.

### 9.2. Dependency Update Policy

Templates can pin dependencies for reproducibility, but need an update process:
- Security update cadence.
- Runtime support window.
- Automated dependency PRs.
- Build/test matrix.
- Template version releases.
- Migration notes for generated projects.

### 9.3. Offline and Registry Mirrors

If the organization uses private registries/mirrors, tests must verify new projects point to the right registry and contain no embedded tokens. Caches can improve speed but must not replace integrity verification.

## 10. Testing Dockerfiles and Container Images

If the template generates a `Dockerfile`:
- Build the image from the generated project root.
- Verify the build context does not depend on parent template files.
- Verify non-root execution where required by policy.
- Check healthcheck/entrypoint/port.
- Verify the image contains no secrets or development-only files.
- Scan the image and base image per policy.
- Test multi-architecture builds if supported.
- Run the container under corresponding resource/security constraints.

### 10.1. Build Context Is a Common Failure Point

A `Dockerfile` may reference `COPY ../../shared`, which only exists in the template repository or test monorepo. Standalone generated projects will fail. Build strictly from the generated project root and verify all `COPY`/`ADD` sources exist.

### 10.2. Runtime Smoke Test

After building:
1. Run the container on an ephemeral network.
2. Wait for readiness.
3. Call the health endpoint.
4. Check startup configuration.
5. Check dependency-failure behavior.
6. Stop the container and clean up.
7. Collect redacted logs.

A health endpoint returning `200` does not prove all business flows work; it is only a smoke signal.

## 11. Testing Generated CI Workflows

### 11.1. Static Validation

Verify YAML parses cleanly; triggers target the right branches/events; file paths and working directories exist; workflows invoke contract commands; permissions are minimal; secrets are referenced via a secret store; cache keys include toolchain/lockfile inputs; artifact/report paths exist; action/plugin versions comply with policy; and job dependencies and conditions make sense.

### 11.2. Executing the Real Pipeline

Static YAML linting does not prove a workflow executes. Create a sandbox repository or test branch; push the generated project; trigger the workflow via CI API/test harness; wait for jobs to finish; collect run IDs, logs, test reports, and artifacts; verify status; and clean up.

If running the CI provider on every PR is infeasible, use a local workflow runner or static validation on PRs, and schedule nightly/periodic end-to-end runs in a sandbox. Clearly distinguish static validation from provider execution.

### 11.3. Do Not Inject Production Permissions into Template Tests

Generated CI workflows should run with test identities and sandbox resources. Forks and untrusted PRs must never receive release secrets. Never use production deployment keys just to prove a pipeline can deploy.

### 11.4. Post-Generation Workflow Checks

Placeholders such as repository URL, owner, branch, project name, and secret names must be replaced or kept as guided references. Ensure the workflow does not point back to the template repository or deploy into a shared default namespace by mistake.

## 12. Testing Runtime and Integration of Generated Services

If a template generates a runnable service:
- Start the application with generated configuration.
- Verify startup and shutdown.
- Call health/readiness endpoints.
- Exercise an API or smoke command.
- Check logging/tracing/metrics if enabled.
- Verify graceful handling when DB/cache is unavailable.
- Test migrations and database connectivity.
- Verify default ports, routes, and configs do not collide.
- Clean up resources.

### 12.1. Ephemeral Dependencies

Provision temporary databases, queues, or caches per test run. Each dependency needs a unique ID/namespace; TTL; short-lived credentials; restricted network scope; readiness checks; cleanup/retention rules; and an owner plus correlation ID.

Do not use a shared database and wipe it between tests. Parallel runs can corrupt each other's data.

### 12.2. Testing Migrations

If the template generates migrations:
1. Provision a fresh database.
2. Apply migrations from scratch.
3. Verify schema revision.
4. Run seeds/fixtures.
5. Run application smoke and integration tests.
6. If an upgrade path exists, migrate from the previous supported schema.
7. Clean up the database.

Testing migrations only on an empty database is insufficient if projects must upgrade from existing versions.

### 12.3. Testing Failure Behavior

## 13. Testing Service Catalog Metadata and Ownership

Templates commonly generate metadata so new projects register in the catalog.

Verify:
- Entity kind/name/namespace are valid.
- Owner reference points to an existing entity.
- Component type/lifecycle/system metadata are accurate.
- Repository location points to the new repo.
- Links to docs/CI/dashboards do not point back to the template repository.
- Tags/annotations contain no leftover placeholders.
- Metadata cannot spoof owner or classification.
- The catalog parser/importer accepts the entity.
- The permission model grants read/edit rights to the right groups.

Illustrative metadata example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Checkout API service
  annotations:
    github.com/project-slug: commerce/checkout-api
spec:
  type: service
  lifecycle: experimental
  owner: team-commerce
  system: commerce-platform
~~~

This follows the Backstage catalog descriptor style. Actual entity references and annotations must match your organization's catalog deployment. Valid YAML alone does not prove the entity can be imported or that the owner has appropriate permissions.

## 14. Testing Security Defaults and Policy Guardrails

Templates can replicate misconfigurations across hundreds of projects. Security defaults must therefore be tested in generated outputs.

### 14.1. Security Checklist

- Containers run as non-root where appropriate.
- No hardcoded secrets, passwords, or private keys.
- Minimal CI permissions.
- Dependency registries and base images comply with policy.
- Image builds include provenance/scanning.
- Kubernetes manifests define `securityContext` and resource requests/limits if in scope.
- Network exposure is not public by default.
- IAM/workload identities follow least privilege.
- Secret references use a broker/secret manager.
- Data classification and region are explicitly represented.
- Debug endpoints and sample credentials are disabled outside dev.
- Logs do not contain tokens or unnecessary PII.

### 14.2. Negative Security Tests

Render with malicious inputs:
- Names containing path traversal or path separators.
- Strings with YAML/JSON special characters.
- Disallowed repository URLs.
- Spoofed owners/teams.
- Forbidden regions.
- Unsupported feature options.
- Template variables containing shell metacharacters.

Verify the generator rejects or safely escapes them, writes no files outside the project root, executes no input, and produces no malformed manifests.

### 14.3. Policy-as-Code

If the organization uses a policy engine:
- Run policies against generated manifests.
- Verify violations include rule IDs and remediation.
- Verify policies do not block valid templates.
- Test scoped exceptions with owners and expirations.
- Re-run policies after all conditionals are rendered.

Do not test only template source; policies must evaluate the final rendered output files.

## 15. Testing READMEs and the Developer Journey

The README is part of the template product. It must match the generated project:
- Resolved service name and owner.
- Prerequisites and supported toolchain.
- Bootstrap command.
- Local dependencies and ports.
- Lint/test/build/run commands.
- Environment variable names, not secret values.
- Instructions for creating resource bindings/secrets.
- How to run CI and view reports.
- How to deploy via the golden path.
- Accurate support owner, runbooks, and links.

### 15.1. Documentation Testing

You can automate:
- Extracting command blocks and checking syntax.
- Checking that file paths referenced in the README exist.
- Checking links are not broken.
- Running selected commands inside the generated project.
- Comparing supported runtimes against the manifest.
- Checking for leftover placeholders or original template names.

Do not run every README command blindly if any perform destructive operations. Tag commands by type: read-only, local, external resource, or destructive.

### 15.2. First Successful Task

A journey test can measure:
1. Developer selects template.
2. Fills parameters.
3. Generation completes.
4. Repository is created.
5. Developer clones/opens project.
6. Bootstrap completes.
7. Unit tests pass.
8. Build passes.
9. CI run passes.

Record timestamps and failure reasons for each step to pinpoint friction. Do not measure only generator render time if developers still have to fix multiple steps manually.

## 16. Testing Template Upgrades and Migrations

New templates do not automatically update previously generated projects. Distinguish:
- **New project generation:** new projects use the new template version.
- **Existing project upgrade:** template changes are applied to existing projects.
- **Runtime dependency update:** upgrading runtimes/libraries inside a project.
- **Platform workflow update:** updating CI/profiles/policies.
- **Breaking migration:** requires manual changes or owner approval.

### 16.1. Upgrade Contract

Each template version should document supported prior versions for upgrade; files added/modified/deleted; conflict resolution strategies; required manual actions; migration scripts; rollback support; deprecation windows; and known incompatibilities.

### 16.2. Upgrade Testing on Real Projects

1. Generate a project from version N.
2. Commit the baseline generated project.
3. Apply migration N→N+1.
4. Review the diff.
5. Verify user-owned files are not overwritten.
6. Install dependencies and run tests/build.
7. Validate CI, catalog, and security.
8. Verify rollback or forward recovery.
9. Save the migration report.

Do not test migration scripts only on an empty directory. Projects modified by developers may have diffs, added files, and local conventions.

### 16.3. User-Owned vs. Template-Owned Files

Classify files into:
- Files managed by the template and updatable.
- Files generated once and subsequently owned by developers.
- Shared/mergeable files such as CI workflows.
- Files managed by platform controllers.
- Sensitive files that must never be modified automatically.

The upgrade engine must know when to overwrite, merge, flag conflicts, or require manual steps. Never silently overwrite developer changes.

### 16.4. Deprecation and Support Windows

When removing a runtime or option:
- Notify affected project owners.
- Provide a migration guide.
- Establish a support window.
- Keep tests for old versions during the compatibility window.
- Track adoption and failures.
- Have a plan for projects unable to upgrade immediately.

## 17. Template Testing in CI/CD

### 17.1. Reference Pipeline

~~~mermaid
flowchart TD
    PR["Template change"] --> Meta["Validate metadata and input schema"]
    Meta --> Render["Render representative fixtures"]
    Render --> Tree["Check file tree and unresolved placeholders"]
    Tree --> Static["Lint generated manifests and configs"]
    Static --> Install["Install dependencies from clean environment"]
    Install --> Test["Run generated tests and build"]
    Test --> Runtime["Runtime and dependency smoke"]
    Runtime --> Workflow["Execute generated CI workflow"]
    Workflow --> Security["Security and policy checks"]
    Security --> Upgrade["Upgrade compatibility tests"]
    Upgrade --> Publish["Publish template version and evidence"]
~~~

### 17.2. Fast Checks vs. Full Checks

| Pipeline | Scope | When Run |
|---|---|---|
| PR fast | Metadata, schema, minimal fixture render, file tree, lint | Every pull request |
| PR build | Install, unit tests, build generated project | Every pull request |
| Integration | DB/queue/runtime smoke, generated workflow | Critical PR changes or nightly |
| Matrix | Multiple parameter combinations and OS/architectures | Nightly/release candidate |
| Upgrade | Older projects migrating to new template | Release candidate |
| Security | Policies, image/dependency scans, malicious inputs | PR/release |
| Experience | Full create-repo-to-first-build journey | Periodic/release |

### 17.3. Quality Gates

Do not publish a template version if:
- Input schema is invalid.
- Required fixture rendering fails.
- Unresolved placeholders exist outside the allowlist.
- Generated project fails to install/build.
- Security baseline is violated.
- Catalog metadata is incorrect.
- Generated pipeline is invalid.
- Critical migration tests fail.
- Artifacts/reports lack traceability.

Exceptions may exist with an owner, scope, justification, and expiration; never disable gates indefinitely.

### 17.4. Flaky Tests and Retries

Generator/build tests can flake due to registries, networks, or shared CI capacity. Record the first run, separate infrastructure failures from template defects, and retry only transient errors per policy. Never retry and accept a pass as sufficient if the first run frequently fails.

## 18. Artifacts and Test Evidence

Each template release should store:
- Template source revision and version.
- Generator version.
- Input fixtures/matrix.
- Generated project file manifest/digest.
- Toolchain/base image.
- Build/test reports.
- CI workflow run IDs.
- Image/package artifact digests.
- Security/policy results.
- Upgrade migration reports.
- Cleanup results.
- Release approval/owner.

Never store secrets or real user data in evidence. If reports contain source snippets or environment details, apply access controls and retention.

### 18.1. Artifacts of Generated Projects

For service templates, build a container image and record its digest. Verify:
- Image tags are not unique identifiers; digests are content identities.
- The image was built from the recorded generated project revision.
- SBOM/provenance is present if required by policy.
- Base image digest and build inputs are recorded.
- The image contains no test credentials or local-only files.

### 18.2. Comparable Evidence Across Versions

Use identical fixtures and toolchain profiles to compare template N against N+1. When results change, you can identify file tree diffs, dependency graph diffs, build time deltas, test result deltas, image size deltas, security finding deltas, and first-successful-task deltas.

## 19. Test Ownership, Catalog Lifecycle, and Release Process

| Activity | Platform Template Owner | Service Owner | Security | Build/CI Platform |
|---|---|---|---|---|
| Template contract | R/A | C | C | C |
| Project-specific requirements | C | R/A | C | I |
| Generated project build | R/A | C | I | R |
| Security baseline | R | C | A | C |
| CI runner/action policy | C | I | C | R/A |
| Upgrade migration | R | C/R | C | C |
| Release/deprecation | R/A | C | C | C |

Role assignments should be adapted to the organization. Each template needs a direct owner accountable for quality, support, and version lifecycle.

### 19.1. Release Checklist

Before release:
- Contract and input schema reviewed.
- Critical matrix passes.
- Generated build/test evidence present.
- CI workflow ran on a generated project.
- Security/policy checks pass.
- README/links/owner accurate.
- Upgrade impact and deprecation documented.
- Template version immutable.
- Changelog and support route published.

## 20. Template Failure Runbook

### 20.1. Generated Project Fails to Build

**Symptom:** template tests pass, but new projects fail to build.

1. Retrieve template version, generator version, input fixture, and generation run ID.
2. Regenerate the project in a clean directory.
3. Verify placeholders/file tree.
4. Run `doctor` and check toolchain/lockfile.
5. Run build commands from the generated project root.
6. Compare against a known-good fixture.
7. Classify the bug as rendering, dependency, environment, or source code.
8. Fix the template/generator and re-run the full critical matrix.

**Do not:** patch the output project inside the test harness and mark the template as passing.

### 20.2. New Project CI Workflow Fails

1. Check repository/branch/triggers and permissions.
2. Verify workflow paths and generated variables.
3. Compare commands against the contract.
4. Check secret references and workload identities.
5. Inspect runner/toolchain/cache.
6. Re-run in a sandbox with the same template version.
7. Collect reports and correlation IDs.
8. Fix the generated workflow and test from a fresh project.

### 20.3. A Parameter Combination Fails

1. Identify the exact fixture and parameter combination.
2. Check conditionals and file presence/absence.
3. Check dependency and config mappings.
4. Verify whether the combination is supported by the contract.
5. If unsupported, the API must reject clearly before rendering.
6. If supported, add a regression fixture and build test.
7. Check related combinations.

### 20.4. Upgrade Overwrites Developer Files

1. Halt migration rollout.
2. Capture backups/diffs and template migration reports.
3. Determine file ownership/conflict strategy.
4. Restore affected files from version control/backups.
5. Fix the migration to merge or require manual resolution.
6. Test against projects with local modifications.
7. Resume only after owners confirm the diff.

### 20.5. Temporary Resources Not Cleaned Up

1. Look up the test run ID and provider resource IDs.
2. Check whether resources still have consumers or valid retention.
3. Verify cleanup permissions and owner.
4. Deprovision by exact resource ID, not ambiguous prefixes.
5. Verify provider state and billing/resource inventory.
6. Record cleanup failures, retry within bounds, and alert the owner.

## 21. KPIs for Template Quality and Developer Experience

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Template generation success rate** | Successful renders / valid generation requests | Is generator stable? |
| **Generated build pass rate** | Generated projects passing build / projects built | Is output usable? |
| **Generated test pass rate** | Generated projects passing required tests / projects tested | Is test contract valid? |
| **First successful build time** | Time from generation request to first successful build | Onboarding friction |
| **First successful test time** | Time from generation request to first successful test | Developer readiness |
| **Manual fix rate** | Projects needing manual fixes before first build / created projects | Template completeness |
| **Placeholder leakage rate** | Generated files with leftover non-allowlisted placeholders / scanned files | Rendering correctness |
| **CI workflow success rate** | Generated repositories with passing workflows / valid workflow runs | Pipeline quality |
| **Upgrade success rate** | Passing upgrade migrations / attempted migrations | Maintainability |
| **Security baseline pass rate** | Generated projects passing baseline / assessed projects | Secure defaults |
| **Cleanup success rate** | Temporary resources cleaned up / resources needing cleanup | Test hygiene |
| **Template adoption** | New projects using templates / new in-scope projects | Golden path usage |
| **Developer satisfaction** | Survey feedback/task studies per template | UX |
| **Support tickets per generated project** | Template-related tickets / new projects | Hidden friction |

### 21.1. Example Manual Fix Rate

In one month:
- 80 projects are generated.
- 20 projects require manual edits before their first build succeeds.

~~~text
Manual fix rate = 20 / 80 × 100% = 25%
First-build-ready rate = 60 / 80 × 100% = 75%
~~~

These are hypothetical numbers. Define "manual fix" clearly: fixing generated files due to template defects vs. normal business edits by developers. Do not count every initial commit as a template defect.

### 21.2. Do Not Optimize a Single KPI in Isolation

Generation can be fast while builds fail; builds can pass while CI lacks security checks; tests can pass while the README is wrong; adoption can be high because it is mandatory while satisfaction is low. Read KPIs by cohort, template version, project type, option combination, and platform profile.

### 21.3. Percentiles and Cohorts

Measure P50/P95 first-build time by runtime/project type. Compare template versions on identical fixtures. Analyze failures by generator version, OS/architecture, registry, dependency options, and CI runner. A strong P50 can hide a very slow P95 caused by a specific conditional branch.

## 22. Implementation Roadmap for Template Testing

1. **Inventory templates:** list templates, owners, versions, project types, inputs, and consumer teams.
2. **Standardize contracts:** input schemas, defaults, constraints, output files, commands, lifecycle, and supported matrix.
3. **Build the harness:** render fresh projects into isolated workspaces with generation manifests.
4. **Add fixtures:** minimal, full-featured, boundary, negative, and legacy inputs.
5. **Build generated projects:** clean install, lint, typecheck, tests, and package/build.
6. **Runtime/integration:** ephemeral dependencies, migrations, smoke tests, and cleanup.
7. **CI workflows:** validate generated pipelines and execute in sandbox repositories.
8. **Security/catalog:** policy scans, owner/metadata, secret references, and catalog import.
9. **Upgrade tests:** migrate older projects, protect user-owned files, and verify rollback.
10. **Evidence/metrics:** reports, digests, test run IDs, build pass rate, and first-build time.
11. **Release governance:** quality gates, owner approvals, versioning, and deprecation.
12. **Expand:** pairwise/nightly matrices, more toolchains, and additional project types.

### 22.1. A Useful MVP

An MVP can start with one popular backend template:
- Input schema and 3 fixtures: minimal, database-enabled, and invalid.
- Generation harness creating fresh projects.
- Placeholder/file tree checks.
- Frozen dependency install.
- Lint, unit tests, and build.
- Docker image build or runtime smoke.
- Static CI workflow validation.
- Owner metadata and security baseline.
- Reports tagged with template version.
- Dashboard tracking generation/build pass rates.

Once the MVP stabilizes, add full integration, generated CI execution, upgrade migrations, and broader matrices. You do not need to test every template option on every OS on every PR if costs are too high; critical paths must run frequently, while the remaining matrix runs nightly/on release.

## 23. Case Study: Testing a Service Template for Commerce

**Context:** The IDP has a `node-service` template for creating API services. Developers select owner team, service name, runtime, database, observability, and deployment target. The template generates source code, package manifest, Dockerfile, CI workflow, catalog metadata, Kubernetes manifests, and README.

Current state:
- Template repository CI is green.
- 15% of generated projects need manual edits before building.
- The database option occasionally omits migration scripts.
- The CI workflow points back to the template repository in some branches.
- Service names with special characters produce invalid Docker image names.
- Generated Docker images run as root.
- Owner metadata sometimes falls back to a default team.
- No tests cover upgrading projects from previous template versions.
- P95 build time is 18 minutes.
- The current test harness renders only one default fixture.

### Requirements

1. **Template contract:** list inputs, defaults, validation, outputs, and supported lifecycle.
2. **Test matrix:** design fixtures for minimal, database, observability, invalid inputs, and naming boundaries.
3. **Rendering:** verify placeholders, conditional files, path safety, and naming transforms.
4. **Build:** create real projects in clean workspaces, frozen install, lint, typecheck, test, and build.
5. **Database:** provision ephemeral PostgreSQL, run migrations, fixtures, and integration smoke tests.
6. **Container:** build image from the generated root, verify non-root, and scan.
7. **CI:** create a sandbox repository and run the generated workflow with a test identity.
8. **Catalog:** verify entity owner, repo link, component type, and metadata import.
9. **Security:** test malicious inputs, secret leakage, permissions, and policy violations.
10. **Upgrade:** generate a project from an older version, migrate to the new version, and verify developer-owned files.
11. **Metrics:** define manual fix rate, generated build pass rate, first-build P95, and cleanup success.
12. **Rollout:** design PR gates, nightly matrix, and release candidate checks.

### Solution Guidance

Start with three mandatory fixtures: minimal without database, Postgres with observability, and invalid/malicious inputs. Render each fixture into a new project directory. After rendering, inspect the file tree and placeholders, install dependencies using a frozen lockfile, run contract commands, and build the Docker image. The database fixture provisions an ephemeral PostgreSQL instance, runs migrations, and executes integration tests.

Generated workflows must be tested in a sandbox repository, not just via YAML lint. Catalog metadata must pull the owner from server-authorized input; never silently fall back to a default team. Dockerfiles must run as non-root per baseline. Upgrade tests use an older-version project with modified files to verify conflict handling. Measure first-build time and manual fix rate before and after the pilot.

### Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| **Contract** | Inputs, outputs, defaults, and constraints are clear |
| **Rendering** | No leftover placeholders, path safe, accurate conditionals |
| **Build/test** | New projects install, test, and build in clean environments |
| **Integration** | Ephemeral dependencies, migrations, and cleanup are verified |
| **CI** | Generated workflows execute in sandbox repos |
| **Catalog** | Owner/repository metadata is accurate and importable |
| **Security** | No leaked secrets, escaped inputs, baseline passes |
| **Upgrade** | Older projects upgrade without silent overwrites |
| **DX** | Clear first-build path, minimal manual edits, actionable errors |
| **Evidence** | Reports tied to exact template/generator versions |

## 24. Self-Check Questions

1. Why does a passing template repository build not prove generated projects will build?
2. What components should a template contract include?
3. How does a template version differ from a generator version?
4. Why must the server validate inputs even if the portal already validates them?
5. How do you test for leftover placeholders while avoiding false positives?
6. Why must conditional files be checked for both presence and absence?
7. Why do snapshot tests not replace generated build tests?
8. How must a service name be transformed separately for packages, DNS, and Kubernetes resources?
9. How do you prevent path traversal and template injection?
10. Why does each test run need its own project directory and resource IDs?
11. What types of errors do clean environments help uncover?
12. What does a pairwise matrix fail to guarantee?
13. Why do lockfiles require frozen installs?
14. How can Docker build contexts cause templates to fail?
15. Does YAML linting prove a generated CI workflow can run?
16. Why should template tests avoid using production secrets?
17. How should catalog owner metadata be verified?
18. Which security defaults must be checked on generated outputs?
19. How can a README be tested automatically?
20. How does template upgrade differ from new project generation?
21. How do you protect developer-owned files during migration?
22. Why must migrations be tested from an older project version rather than only rendering the new version?
23. How should manual fix rate be defined to avoid miscounting?
24. Why track first-build P95 instead of just the average?
25. Is a passing generated-project build sufficient to publish a template? What other evidence is needed?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Project template** | Skeleton and rules for generating new projects |
| **Template contract** | Commitment regarding template inputs, outputs, behavior, and lifecycle |
| **Generator** | Tool rendering templates into projects |
| **Generated project** | Actual project produced after template rendering |
| **Fixture** | Sample input used for generation testing |
| **Rendering** | Replacing placeholders, evaluating conditionals, and creating output files |
| **Conditional file** | File generated only when corresponding options/conditions are enabled |
| **Golden path** | Standardized workflow supported by the IDP |
| **Generated-project test** | Build/test verification run on a newly generated project |
| **Template upgrade** | Applying template changes to an existing project |
| **User-owned file** | File owned and maintained by developers |
| **Ephemeral dependency** | Temporary database/queue/cache provisioned for a test run |
| **Generation manifest** | Metadata recording template/generator versions and input fixtures |
| **Manual fix rate** | Percentage of projects needing manual fixes before first build |
| **First successful build time** | Time from generation to the first successful build |

## Conclusion

**Testing templates using actually generated projects and build results** transforms a template from a directory of sample files into a verifiable platform product. Verify contracts and input schemas, render diverse parameter combinations, inspect file trees and placeholders, and build/test new projects in clean environments. Runtime smoke tests, generated CI execution, catalog ownership, security defaults, dependency isolation, and upgrade migrations validate the entire golden path.

In an **Internal Developer Platform**, a strong template takes developers from a selection in the service catalog to a repository they can bootstrap, test, build, and maintain continuously. Platform teams should tie evidence to template/generator versions, enforce quality gates before release, and track **generated build pass rate, manual fix rate, first-build time, upgrade success, and developer satisfaction**. The goal is for new projects to work per contract immediately after generation, minimizing manual fixes and providing a consistent foundation for service teams.
