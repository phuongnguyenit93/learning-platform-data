# Manage Versions of Shared Templates and Pipelines

## Objectives and scope

Pipeline templates, reusable workflows, internal actions, and build libraries allow multiple repositories to share a common CI/CD process. This approach reduces duplicated configuration, standardizes security checks, and enables platform teams to update many teams at once. However, a change in a shared component can simultaneously affect dozens or hundreds of pipelines. If versions are unclear, release sources are unprotected, or consumers automatically pull uncontrolled changes, an update can break builds, expand job permissions, or alter how artifacts are released.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on **managing versions of shared templates and pipelines**. It covers template types, input and output contracts, versioning rules, immutable version pinning, compatibility testing, provenance-backed releases, staged rollouts, consumer tracking, deprecation, and rollback.

The objective is to ensure every consumer knows exactly which pipeline logic is executing, where that logic originates, what permissions it uses, and how to update or roll back when needed. Reuse is only safe when shared components have clear owners, stable contracts, trustworthy release pipelines, and consumer-side verification mechanisms.

After completing this lesson, learners will be able to:

- Distinguish between file-generating templates, reusable workflows, actions, and build libraries.
- Define contracts for shared pipelines, including inputs, outputs, secrets, permissions, and execution conditions.
- Design versioning strategies and compatibility rules for consumers.
- Pin pipeline dependencies to immutable versions or digests.
- Build testing, release, and provenance verification workflows for templates.
- Roll out updates in stages and manage consumers running older versions.
- Design deprecation, rollback, and incident response procedures when a shared release causes impact.
- Verify that consumers execute the exact reviewed version and do not ingest unintended changes.

## 1. Types of shared pipeline components

### 1.1. Configuration-generating templates

Templates generate one or more configuration files in consumer repositories. For example, a generator creates CI workflows, Dockerfiles, build manifests, or scanner configurations based on project choices.

Characteristics:

- Consumers receive a copy of the configuration after generation.
- Changes to the source template do not automatically update generated files.
- Consumers may edit their copy, leading to divergence from the standard template.
- It is necessary to know which template and generator version produced the file.

The primary risk is drift: repositories continue using outdated configurations or manually edited copies that no longer reflect current policies. Store source metadata, generator versions, and synchronization mechanisms so origins remain traceable.

### 1.2. Reusable workflows

A reusable workflow is a workflow invoked directly by another workflow using the CI platform's native mechanism. Execution logic remains in the source repository; consumers reference the workflow and pass inputs, permissions, or secrets per contract.

Characteristics:

- A change in the source repository can affect many consumers if they reference a mutable ref.
- Callers can pass parameters, permissions, and credentials depending on platform capabilities.
- Both the called workflow version and effective runtime permissions must be controlled.

### 1.3. Shared actions or plugins

Actions or plugins package a step or group of operations for use across multiple workflows. They can execute inside the job environment and see data or credentials granted to the job.

Must manage:

- Source code and dependencies of the action.
- Runtime version and execution environment.
- Required inputs, outputs, environment variables, and permissions.
- Error handling, logging, and sensitive data handling.
- Immutable versions referenced by consumers.

Actions can be a link in the pipeline supply chain. Human-readable tags alone do not prove content has not changed; consumers should pin to an immutable identifier or use an equivalent verification mechanism.

### 1.4. Build libraries and platform plugins

Build libraries, Gradle/Maven plugins, internal packages, or shared modules provide compilation, testing, packaging, and publishing logic. Changes to them can affect build results, dependency resolution, and registry access.

Manage library versions, APIs, transitive dependencies, compatible runtimes, and release processes. Consumers must know which library versions participated in creating an artifact.

### 1.5. Distinguishing management location from execution location

A shared pipeline typically has two layers:

1. **Authoritative source:** the repository containing templates, workflows, actions, policies, or libraries.
2. **Consumer:** the repository or project referencing, generating from, or invoking that component.

Reviewing at the authoritative source does not prove consumers are using the reviewed version. Verify the actual ref, resolved commit, generated configuration, and runtime evidence on both sides.

| Component type | How consumers use it | Identifiers to track |
|---|---|---|
| Template generator | Generates configuration files into repository | Template version and generator version |
| Reusable workflow | Invokes workflow from source repository | Repository, path, and immutable ref |
| Action / plugin | Executes a step within a job | Release version and commit digest |
| Build library | Resolves dependency during build | Package version, checksum, or artifact digest |
| Policy bundle | Loads policy to decide allow/deny | Policy version and bundle digest |

## 2. Defining the contract of a shared pipeline

### 2.1. The contract is the boundary between provider and consumer

The contract describes what a shared component accepts, performs, and returns. If the contract is unclear, consumers may pass incorrect data, grant overly broad permissions, or rely on uncommitted internal behavior.

A contract should include:

- Purpose and supported use cases.
- Required inputs, optional inputs, data types, and default values.
- Outputs, artifacts, metadata, and status codes.
- Required secrets or credentials.
- Token permissions and resource access permissions.
- Supported triggers, runners, and environments.
- Failure conditions, retries, timeouts, and cancellation behavior.
- Compatibility behavior and change policy.
- Security gates, provenance, and generated evidence.

Contracts should be published in a README or release documentation. Never force consumers to read the entire source code to know which secrets an action accesses or which permissions a workflow requires.

### 2.2. Inputs must be validated

Do not treat consumer inputs as trusted solely because they come from an internal workflow. A value may originate from a pull request, branch name, tag, commit message, config file, or external API.

Validate:

- Type and format.
- Value membership in an allowlist where possible.
- Length and size.
- Paths not escaping the intended directory.
- Resource or environment names not arbitrarily expanding scope.
- Values not interpolated directly into shell commands or execution expressions.
- Permission-affecting inputs authenticated from trusted sources.

For example, a `publish: true` parameter should not grant publish permissions on its own. It only expresses caller intent; the target service must still verify identity, build source, environment, and policy before allowing artifact writes.

### 2.3. Permissions and secrets are part of the contract

Every reusable workflow or action must declare minimum permissions. Specify:

- Required permission scopes.
- Which secrets are required and in which steps they are used.
- Credential lifetimes.
- Which resources can be accessed.
- Whether permissions are forwarded to other workflows or services.
- Whether consumers can narrow permissions.
- Which permissions are granted only during release flows.

Prefer passing secrets explicitly by required name and scope. Avoid inheriting all secrets when a consumer only needs a single credential. For cloud access, prefer workload identity or OIDC and bind trust policies to repository, workflow, ref, and environment.

A change that adds permissions, secrets, or network access can be a security breaking change even if input/output syntax stays unchanged. Classify changes by effective permissions, not solely by API surface.

### 2.4. Outputs must be verifiable

Outputs from a shared pipeline may include:

- Check statuses.
- Artifacts and digests.
- SBOMs.
- Provenance or attestations.
- Scan reports.
- Metadata linking commit and workflow.
- Correlation IDs for auditing.

Do not return only mutable paths or tags. For release artifacts, outputs should provide immutable digests so consumers and deploy steps verify the exact same content.

## 3. Versioning strategy

### 3.1. Use meaningful versions

Semantic Versioning (SemVer) is a common convention for components with stable APIs:

`MAJOR.MINOR.PATCH`

- **MAJOR:** incompatible changes, contract changes, or behavioral changes requiring consumer modifications.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes or updates that do not alter the public contract.

Examples:

- `v2.4.1`: bug fix in the 2.x line.
- `v2.5.0`: adding an optional input with a safe default value.
- `v3.0.0`: renaming a required input or requiring consumers to change how they invoke it.

SemVer is only useful if publishers adhere to it consistently. Never label a change that expands production permissions as a PATCH simply because syntax did not change. Changes to security, default permissions, secrets, trust policies, or artifact semantics must be evaluated by actual impact and may warrant a major version or dedicated migration notice.

### 3.2. Separate development versions from release versions

A common workflow:

- Development branches hold unreleased changes.
- Stable branches maintain supported version lines.
- Release tags are created only after verification and approval.
- Release artifacts are stored by digest with origin metadata.
- Experimental or prerelease builds are clearly marked and never used as production defaults.

Never let production consumers reference development branches. Branches are moving targets; contents change whenever new commits arrive.

### 3.3. Human-readable tags and immutable identifiers

Tags like `v2.4.1` help humans recognize versions, but tags can be moved if platform or repository permissions permit. Commit SHAs or artifact digests pinpoint exact content.

Recommended rules:

- Use SemVer to communicate the meaning of changes.
- Protect release tags from unauthorized updates or deletion.
- High-security consumers pin to verified commit SHAs or digests.
- Maintain mappings between release tags, commits, and artifact digests.
- Do not use branches like `main`, `stable`, or floating tags like `v2` as the sole identifier for production flows if contents can change.
- If the organization uses major tags for controlled updates, enforce automated tag verification/update policies with approvals and auditing.

Tags are version labels; SHAs or digests are content identifiers. Both pieces of information should be recorded together.

### 3.4. Pinning versions in consumers

GitHub Actions reusable workflow example:

```yaml
name: application-ci

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    uses: acme/ci-templates/.github/workflows/verify.yml@<VERIFIED_FULL_COMMIT_SHA>
    permissions:
      contents: read
    with:
      runtime: "node"
      run_security_scan: true
```

The placeholder `<VERIFIED_FULL_COMMIT_SHA>` must be replaced with a verified full commit SHA. This example illustrates pinning workflows in consumers; check syntax and permissions against your current platform version.

For actions, also pin to reviewed commit SHAs where supported by the platform. For packages or build plugins, use exact versions and checksums or corresponding package verification mechanisms.

If a consumer references a tag, verification pipelines should resolve the tag to a commit SHA and record the resolved value in run metadata. When a tag changes, alerts or policies must detect the discrepancy.

### 3.5. Lock direct and transitive versions

Pipelines can depend on multiple layers:

- Workflows invoke actions.
- Actions install packages.
- Build plugins fetch dependencies.
- Templates invoke scripts from other repositories.
- Policy bundles load rule modules.

Locking versions only at the top layer is insufficient if internal dependencies still use branches or floating tags. Maintain a dependency inventory or manifest for critical executable components; track both direct and transitive dependencies.

For dependencies that can change over time, lock versions, verify digests, download sources, and update permissions. Identify which components can execute code or reach credentials to prioritize controls.

## 4. Managing compatibility and contract changes

### 4.1. Classifying changes

| Change type | Example | Handling approach |
|---|---|---|
| Backward-compatible | Adding an optional output | Minor release and consumer testing |
| Non-breaking bug fix | Fixing timeout handling | Patch release and regression tests |
| Breaking change | Renaming a required input | Major release and migration guide |
| Permission change | Adding registry write permission | Security assessment, notice, and separate approval |
| Default change | Enabling a new scan or changing gate thresholds | Impact assessment and behavior announcement |
| Runtime change | Upgrading runner or compiler version | Compatibility matrix and representative testing |
| Dependency source change | Switching registry or base image | Source, digest, and provenance verification |

A single change can span multiple categories. For instance, adding an optional input that allows selecting the production environment alters risk and requires security review.

### 4.2. Maintaining a stable API

To avoid breaking consumers:

- Use meaningful input names and clear data types.
- Choose safe defaults that do not expand permissions.
- Do not change the semantics of existing inputs within the same major version.
- Do not repurpose old input names with new meanings.
- Keep outputs stable or introduce new outputs alongside existing ones.
- Provide clear error messages identifying invalid inputs or conditions.
- Document behavioral changes and migration paths.
- Test compatibility against representative consumers.

Never use defaults to silently grant extra permissions. If consumers need new high-risk behavior, require explicit opt-in and enforce target-side policy verification.

### 4.3. Compatibility matrix

Identify axes of impact:

- CI platform version.
- Operating system and runner image.
- Runtime or compiler.
- Repository layout and project structure.
- Artifact type.
- Staging and production environments.
- Policy or scanner version.
- Which major version consumers are using.

Not every combination requires exhaustive testing. Select representative combinations based on usage and risk. Changes involving permissions, secrets, signing, or deployment require additional trust-boundary tests, even when standard build matrices remain green.

### 4.4. Contract tests and regression tests

Contract tests verify consumers can invoke components according to published contracts. Regression tests verify changes do not break supported behavior.

Tests should cover:

- Valid and invalid inputs.
- Missing inputs, default values, and boundary values.
- Outputs and artifact digests.
- Minimum permissions and secret scopes.
- Timeouts, retries, and cancellations.
- Dependency resolution and reproducibility.
- Security gates and rejection conditions.
- Build provenance and metadata.
- Representative consumer flows.
- Behavior when dependent services fail.

For reusable workflows, run tests from a simulated consumer repository to verify actual permissions and secrets. Unit tests in the source repository alone cannot prove all callers invoke the workflow correctly.

## 5. Protecting release sources and template supply chains

### 5.1. Source repositories are high-impact assets

Repositories hosting shared workflows, actions, or templates can control many pipelines. Protect:

- Release branches and tags.
- Test and publish workflows.
- Release scripts.
- Dependencies and actions used within the release pipeline itself.
- Package or registry write permissions.
- Secrets and signing keys.
- Approval policies and bypass permissions.

Changes to release workflows require owner reviews and required checks. Separate code modification permissions from release permissions where appropriate; publish jobs receive credentials only during the required stage.

### 5.2. Building and releasing from verified sources

The release process should link:

1. Reviewed repository and commit.
2. Workflow and runner version used.
3. Dependencies and build tools.
4. Test and security gate results.
5. Generated artifact and digest.
6. Builder identity and build timestamp.
7. Provenance or attestation.
8. Human or workload approving the release.

Release artifacts require immutable digests. When signing artifacts or provenance, protect signing keys and verify signer identity. A signature proves content was signed by a specific key; it does not by itself prove the source code or workflow is safe. Verification policies must check repository, commit, workflow, builder, and gate results.

### 5.3. Separating build from publish

Where possible, separate test, build, and publish jobs:

- Test jobs run on proposed code with read permissions and no release secrets.
- Build jobs produce artifacts and metadata in defined environments.
- Publish jobs accept only verified artifacts and hold scoped write permissions.
- Signing jobs sign only digests that satisfy policy.
- Consumers verify digests and provenance before use.

Separating permissions reduces blast radius if an action or script in a test job is compromised. Never let a single monolithic job both execute untrusted code and hold signing and publishing permissions.

### 5.4. Protecting tags and releases

For release tags:

- Only authorized principals may create tags.
- Disallow moving or deleting release tags if policy requires immutability.
- Record the commit a tag points to at release time.
- Verify signatures or provenance if used by the process.
- Store artifacts by digest rather than relying on tags as sole identifiers.
- Audit all release creations, deletions, or modifications.

If the platform cannot fully protect tags, production consumers should pin SHAs/digests and policies must detect when a tag no longer points to the approved commit.

### 5.5. Controlling dependencies of the template itself

Pipeline templates may use third-party actions, plugins, packages, or container images. These can access the job's runtime permissions.

- Pin dependencies to immutable versions.
- Verify origins, signatures, or digests where supported by the ecosystem.
- Scan for vulnerabilities and secrets.
- Maintain lockfiles or manifests.
- Monitor upstream changes and security advisories.
- Restrict network egress and runtime permissions.
- Never auto-update dependencies directly into release branches without testing and review.

A shared template must not lower consumer security by introducing uncontrolled dependencies into every pipeline.

## 6. Controlled version releases

### 6.1. Release process

A release process may include:

1. Creating changes in a development branch.
2. Reviewing by code owners and the security team when permissions or trust boundaries change.
3. Running unit tests, contract tests, and integration tests.
4. Checking dependencies, secrets, workflows, and configurations.
5. Verifying that test jobs have no publish permissions.
6. Creating a release candidate or prerelease.
7. Testing with representative consumers in staging.
8. Creating an immutable version tag per policy.
9. Building and publishing artifacts, digests, SBOMs, and provenance.
10. Verifying released artifacts and metadata.
11. Publishing release notes, migration guides, and changelogs.
12. Enabling consumers to update through the rollout process.

Separate change reviewers from release permissions when risk warrants it. Publishing and signing credentials should reside solely in dedicated jobs.

### 6.2. Release notes must describe impact

Release notes should state:

- Old and new versions.
- Change type: patch, minor, major, or security update.
- Added, removed, or modified inputs/outputs.
- Changes to permissions, secrets, runners, or network access.
- Updated dependencies and runtimes.
- Test results and verified consumers.
- Required consumer actions.
- Support window for older versions.
- How to roll back or re-pin to the prior version.

A message like "template updated" is insufficient for consumers to assess risk or plan migrations.

### 6.3. Example version manifest for consumers

A repository can keep an internal manifest recording the pipeline components it uses:

```yaml
pipeline_components:
  verify_workflow:
    repository: acme/ci-templates
    path: .github/workflows/verify.yml
    release: v3.2.1
    resolved_commit: <VERIFIED_FULL_COMMIT_SHA>

  security_action:
    repository: acme/security-actions
    name: scan
    release: v2.6.0
    resolved_commit: <VERIFIED_FULL_COMMIT_SHA>

  build_plugin:
    package: com.acme.build:secure-build
    version: 4.1.3
    checksum: sha256:<VERIFIED_CHECKSUM>
```

Values in angle brackets are placeholders and must be replaced with verified real values. Manifests aid inventory and auditing; they do not replace pinning in execution configurations. Ensure refs in workflows, dependency declarations, and manifests do not conflict.

## 7. Rolling out updates to consumers

### 7.1. Never roll out en masse without observability

A new version may work in the source repository yet fail for consumers with different runtimes, dependencies, or layouts. Staged rollouts catch issues before impact becomes widespread.

A rollout model:

| Stage | Consumers | Objective |
|---|---|---|
| Internal trial | Template development team's repositories | Catch basic defects |
| Canary | A few representative consumers | Verify real-world compatibility |
| Early adopters | Consumers ready to update | Validate across varied project structures |
| Broad expansion | Remaining consumers in waves | Monitor errors and build durations |
| Standardization | Recommended version | Incorporate into baselines or new templates |

Select representative canaries covering languages, runtimes, build sizes, and artifact types. Do not pick only the simplest repositories.

### 7.2. Tracking consumer inventory

Maintain a registry of:

- Repository and owning team.
- Referenced shared components.
- Declared version and resolved commit.
- Last update timestamp.
- Platform and runtime versions.
- Support status.
- Temporary exceptions or pins.
- Check results and target migration date.

Inventory can be gathered via repository scanning, manifests, or build telemetry. Data must include source and update timestamps to avoid mistaking stale inventory for current state.

### 7.3. Controlled updates

Dependency update bots can open pull requests for consumers. Each PR should contain:

- Old and new versions.
- Resolved commit or digest.
- Relevant release notes.
- Compatibility test results.
- Permission or secret changes, if any.
- Tests and security gates executed.

Never auto-merge all updates solely because a version number incremented. Urgent security patches may follow an expedited path, but still require verifying the release source and running appropriate checks.

### 7.4. Handling consumers unable to upgrade

Some consumers need time to change runtimes or fix contracts. Record:

- Reason for not upgrading.
- Version currently in use.
- Risk of that version.
- Compensating controls.
- Risk-accepting owner.
- Expiration date or migration milestone.
- Mandatory upgrade conditions.

Never leave old pins indefinitely without an owner. If an old version contains critical vulnerabilities or reaches end of support, enforce clear exception workflows and deadlines.

## 8. Deprecation and lifecycle management

### 8.1. When to deprecate

A version may be deprecated when:

- A replacement major version exists.
- Legacy runtimes or platforms are no longer supported.
- Dependencies carry risks unfixable within the current line.
- Legacy contracts obstruct security controls.
- Templates no longer align with architecture or policies.
- Components have been consolidated into a new workflow.

Deprecation requires a justification, replacement version, affected consumers, and timeline.

### 8.2. Notices and support timelines

A deprecation notice should include:

- Affected versions.
- Deprecation start date.
- End-of-support or end-of-release date.
- Replacement version.
- Migration guide.
- Breaking changes.
- Risks of continued use.
- Support channels and owner.

For urgent security changes, transition windows may be shorter. Clearly communicate reasons and interim mitigations. Never silently delete tags or alter ref contents actively used by consumers.

### 8.3. Tracking migration status

Use consistent statuses, for example:

- **Current:** actively supported and recommended version.
- **Supported:** still supported but not the preferred version.
- **Deprecated:** replacement version exists and transition window is active.
- **End of support:** no longer receives routine fixes.
- **Blocked:** prohibited by policy due to security or operational risk.

Each status must have a definition and effective date. Policies can block new consumers from adopting deprecated or unsupported versions while granting time-bound exceptions to existing consumers.

## 9. Rollback and incident response when shared releases cause outages

### 9.1. Prepare for rollback before rollout

Rollback is only feasible if the previous version remains retrievable and required dependencies still exist.

Before release:

- Retain artifacts and metadata of the previous version.
- Record commit SHAs or digests.
- Document consumer configurations prior to updating.
- Determine whether migrations are reversible.
- Verify the prior version remains compatible with the current platform.
- Prepare instructions to re-pin old refs.
- Identify the owner authorized to decide rollback.

Do not delete old artifacts immediately after a new release succeeds. Retention must align with rollback windows and audit requirements.

### 9.2. Distinguish code rollback from data rollback

Rolling back a template or workflow may be as simple as pinning consumers to the previous commit. However, a release might have:

- Altered artifact schemas.
- Written new data or metadata to registries.
- Modified secrets or trust policies.
- Deployed infrastructure configurations.
- Executed irreversible migrations.

In these cases, reverting code alone is insufficient. Separate data compatibility plans and recovery actions are needed. Document which changes can roll back automatically and which require approved manual intervention.

### 9.3. Incident response process

When a shared version is found to cause failures or risks:

1. Identify affected releases, commits, and digests.
2. Pause rollout and block new consumers from adopting the faulty version.
3. Identify repositories, workflows, and environments using that version.
4. Classify impact: build failure, privilege escalation, secret exposure, corrupted artifacts, or erroneous deployments.
5. Revoke credentials if exposure or misuse is possible.
6. Re-pin consumers to a verified version or apply an emergency fix.
7. Verify builds and deployments after rollback.
8. Preserve logs, provenance, audit records, and consumer lists.
9. Publish an advisory and remediation instructions.
10. Conduct root-cause analysis and add pre-release checks.

If a version may have been tampered with or tags moved, stop trusting tags and re-verify commits/digests from trusted sources before proceeding.

### 9.4. Evidence-based rollback decisions

Signals to evaluate:

- Build failure rates rising after consumers update.
- Unusual spikes in build or queue times.
- Security gates changing outcomes unintentionally.
- Expanded permissions or secret scopes.
- Provenance mismatches.
- Unexpected changes in artifact digests.
- Impacted consumers extending beyond the canary group.
- Increased deployment failures or rollbacks.

Do not roll back based solely on a single unverified alert if doing so risks removing a critical security patch. Release owners must weigh severity, blast radius, and safe alternatives.

## 10. Verifying version management

### 10.1. Risk – Control – Evidence matrix

| Risk | Control | Verification method | Passing evidence |
|---|---|---|---|
| Consumers receive changes from moving refs | Pin SHA or digest | Move tag in test environment | Consumer still resolves exact pinned commit |
| Release tag gets moved | Tag protection and auditing | Attempt tag modification in sandbox | Change blocked or alert triggered |
| New release breaks consumers | Contract and integration tests | Run against representative consumers | Compatibility passes or release blocked |
| Unintended workflow permission increase | Permission review and policy tests | Diff permissions before/after | No new permissions without approval |
| Artifacts lack origin | Provenance and signatures | Verify release artifact | Digest, builder, and source match |
| Consumers run vulnerable old versions | Inventory and deprecation policy | Scan repositories | Owner, status, and deadline recorded |
| Rollout spreads too widely | Canary and staged rollout | Halt at trial stage | No expansion when metrics exceed thresholds |
| Rollback is not reproducible | Retain old artifacts and digests | Perform test rollback | Consumer resolves previous version cleanly |
| Transitive dependencies change | Lockfiles and inventory | Compare dependency graphs | Changes recorded and reviewed |

### 10.2. Verifying execution identity

In each run, collect:

- Source repository and path of shared components.
- Release version and resolved commit SHA.
- Action, plugin, and dependency versions.
- Image or artifact digests.
- Consumer workflow run ID and commit.
- Builder identity and provenance.
- Security gate results.
- Caller identity and granted permissions.

Use this data to answer: which exact pipeline logic produced a given artifact? Knowing only that a consumer declared `v2` without knowing which commit `v2` resolved to at build time is insufficient evidence for exact reproducibility.

### 10.3. Testing updates and rollbacks in a sandbox

A lifecycle test may include:

1. Test consumer pins to version A.
2. Record commit SHA and build results.
3. Update to version B.
4. Verify contracts, permissions, and artifacts.
5. Simulate a controlled compatibility failure.
6. Halt rollout and re-pin to version A.
7. Verify build and metadata after rollback.
8. Confirm inventory reflects the final state accurately.

Execute in test repositories with mock data and limited credentials. Never intentionally break production pipelines to test rollback mechanisms.

## 11. Common mistakes

**Using branches or floating tags as production versions.** Content can change without consumers modifying their configurations. Pin SHAs or digests and verify release origins.

**Assuming SemVer guarantees safety.** Version numbers help only when rules are followed. Changes to permissions, secrets, or trust policies require review by security impact.

**Testing only in the source repository.** Consumers vary in runtime, layout, and permissions. Use contract tests and representative consumers.

**Ignoring transitive dependencies.** Workflows may pin reusable workflows while internal actions still reference floating tags. Inventory the entire chain of executable components.

**Auto-updating all consumers at once.** A defect in a new version can impact the entire organization. Use canaries, staged rollouts, and metric monitoring.

**Omitting release notes or migration guides.** Consumers will not know what changes require handling. Publish changes to inputs, permissions, runtimes, dependencies, and deadlines.

**Failing to retain prior versions.** When a new release fails, consumers cannot revert to exact prior behavior. Retain commits, digests, and artifacts per appropriate retention policies.

**Rolling back code while ignoring data or permission changes.** State can remain broken after pinning an older version. Assess migrations, secrets, trust policies, and deployment states.

**Lacking a consumer inventory.** Impossible to identify who is running faulty or unsupported versions. Maintain an inventory with sources and update timestamps.

**Leaving deprecated versions around indefinitely.** Risk and maintenance costs keep rising. Establish deadlines, owners, and exception workflows.

## 12. Self-check list

Before releasing or updating shared templates and pipelines, confirm:

- [ ] Component type is identified: template, reusable workflow, action, plugin, or build library.
- [ ] Contract for inputs, outputs, secrets, permissions, and execution conditions is published.
- [ ] Untrusted inputs are validated and do not grant permissions on their own.
- [ ] Versioning rules and breaking-change classifications exist.
- [ ] Production consumers pin to immutable identifiers or have equivalent controls.
- [ ] Release tags are protected and mapped to specific commits.
- [ ] Direct and transitive dependencies are locked, source-verified, and digest-checked.
- [ ] Source repositories have owners, required reviews, and separate release permissions.
- [ ] Release pipelines run tests, scans, and contract tests.
- [ ] Artifacts carry verifiable digests and provenance.
- [ ] Release notes clearly document permission, secret, runtime, and behavioral changes.
- [ ] Consumer inventory and representative compatibility matrix exist.
- [ ] Rollouts proceed through canaries while monitoring errors, build times, and security gates.
- [ ] Legacy consumers have owners, justifications, and migration deadlines.
- [ ] Prior version artifacts and metadata remain available for rollback.
- [ ] Updates and rollbacks have been tested in a sandbox.
- [ ] Audits link consumers, template versions, commits, builders, and artifact digests.

## Conclusion

Managing versions of shared templates and pipelines is part of securing the CI/CD supply chain. Meaningful versions communicate changes; SHAs and digests pinpoint exact executed content; contracts and compatibility testing protect consumers; provenance and controlled release permissions verify origins; staged rollouts, inventories, and deprecation manage organization-wide impact. A shared pipeline is trustworthy only when consumers can identify the exact version executed, know the permissions it uses, and update or roll back backed by clear evidence.
