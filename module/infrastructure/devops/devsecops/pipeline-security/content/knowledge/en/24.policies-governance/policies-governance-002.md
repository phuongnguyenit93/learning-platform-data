# Establishing Minimum Protection Baselines for Pipeline Groups

In the `DEVSECOPS_PIPELINE_SECURITY` module, pipelines serve different purposes and carry different risk levels. Pull request validation jobs run untrusted code; build pipelines produce artifacts; release pipelines sign and publish packages; deployment pipelines can alter production; and infrastructure pipelines can grant cloud permissions or modify networks. Applying a single configuration to every pipeline usually leads to two problems: low-risk flows receive overly broad permissions, while privileged flows lack necessary controls.

Pipeline governance must classify pipeline groups, establish a minimum protection baseline for each group, and continuously verify compliance. The minimum baseline is the mandatory threshold required before a pipeline is permitted to execute within its corresponding trust domain. Owners may add stricter controls based on risk, but cannot unilaterally drop foundational requirements. Every exception must specify scope, approver, rationale, mitigations, and an expiration date.

The core principle is to **classify pipelines by code origin, usable permissions, and output impact; then apply the appropriate control baseline and verify through auditable policies**. Stage names or runner labels alone do not determine trust levels. A job named `test` still requires privileged controls if it can read production secrets or write to a release registry.

## 1. Objectives of a Protection Baseline

A baseline is the minimum set of organization-approved security requirements for a pipeline group. It establishes a shared threshold so development, platform, security, and operations teams understand the conditions required to run, release, and deploy.

A baseline should answer:

- Which group does the pipeline belong to, and why?
- What trust level apply to its source, workflow definition, and trigger actor?
- Which runners, identities, and permissions does the job run with?
- Which secrets can be accessed and through what mechanism?
- Are artifacts identified by digest and verified for provenance?
- Which security gates are mandatory, and which object are results bound to?
- Which actions require independent approval?
- Which logs/evidence must be retained, and who can modify them?
- Who is responsible for maintaining the baseline and handling drift?

A baseline is not an optional list of recommendations. Mandatory controls must be enforced before a pipeline receives corresponding privileges. For example, a pipeline without production deployment rights does not need production credentials, yet it must still prove it cannot obtain those credentials from runners, metadata services, or other jobs.

## 2. Classifying Pipelines by Trust and Impact

Classification must evaluate both input origin and effective permissions. A single pipeline may span multiple groups; in that case, apply the strictest baseline to each action or split the pipeline into components with clear boundaries.

| Pipeline group | Purpose | Typical inputs | Impact/permissions to examine |
|---|---|---|---|
| Untrusted validation | Validate PRs, forks, and experimental branches | Unmerged/unreviewed source | Runs arbitrary code in a sandbox; no production privileges |
| Trusted CI/build | Build from protected branches or reviewed commits | Protected source and workflows | Reads dependencies, builds candidate artifacts and evidence |
| Release/publish | Sign, package, and publish artifacts | Built artifacts and release metadata | Writes to registries/package repos, creates release records |
| Deployment | Roll out artifacts to staging/production | Verified digests and release records | Modifies workloads, traffic, configs, or data |
| Infrastructure/IaC | Provision and modify infrastructure | Reviewed Terraform/manifests/modules | IAM, networks, clusters, secret stores, and cloud resources |
| Scheduled/maintenance | Periodic scans, cleanup, rotation, inventory | Schedules and administrative configs | May read many resources or perform background operations |
| Shared/reusable workflow | Provide shared pipeline logic | Callers from multiple repos/projects | May inherit inputs, secrets, and permissions from callers |
| Emergency/break-glass | Handle urgent incidents | Approved incident/change requests | Temporary high-impact privileges requiring post-audit |

### Classifying by Actual Capability

A validation pipeline belongs in a privileged group if its runner holds a cloud instance role or registry write permissions. A build pipeline may require higher protection if it signs artifacts or issues provenance used for deployment. Classify by the actual capabilities of identities and resources, not by workflow names, folders, or stages.

### Do Not Merge Distinct Trust Domains

If a single workflow contains untrusted jobs, publish jobs, and deploy jobs, separate them into distinct workflows or execution boundaries. If they cannot be separated yet, prove that permissions, runners, secrets, and artifact handoffs between jobs are isolated. Never let a privileged job execute scripts generated by an untrusted job.

## 3. Protection Tier Model

The following tiers can support centralized governance. Tier names are organizational conventions and must map to real platform controls.

| Tier | Description | Group examples |
|---|---|---|
| P0 — Sandbox | Untrusted code, no secrets or ability to affect real environments | PR/fork validation |
| P1 — Trusted build | Protected workflows/sources producing traceable artifacts and evidence | Main-branch CI/build |
| P2 — Release authority | Authorized to sign or publish artifacts and create release metadata | Package/image release |
| P3 — Environment change | Can alter staging/production, data, or infrastructure | Deployment, IaC apply |
| P4 — Platform control | Administers runners, CI platform, IAM, secret policies, or shared control plane | Runner fleet/admin automation |

Higher tiers add requirements for identity, approval, separation of duties, auditing, and recovery. Tier P0 does not mean security is unnecessary; it demands strong isolation because the source may be attacker-controlled. Tier P4 is not inherently more trustworthy; because its permissions are broad, it demands the strictest controls.

### Apply the Highest Tier per Capability

If a pipeline both builds and publishes, it must satisfy the P2 baseline for the publish step. If the publish job only consumes artifacts from a separate build job, split them into P1 and P2 pipelines to reduce privileges in each execution context. If a pipeline can alter IAM or the runner fleet, apply P4 to those steps.

## 4. Common Control Layers Across All Groups

Certain requirements apply to every pipeline, from P0 to P4:

- Every pipeline has an owner, purpose, classification group, and environment scope.
- Workflow definitions and critical dependencies have known origins, reviews, and versioning.
- Default permissions are minimal; do not grant secrets or tokens if a job does not need them.
- Runners have managed inventory, patching, isolation, and lifecycle controls.
- Artifacts, reports, and caches have defined scopes, retention, and access policies.
- Security gates produce unambiguous outcomes; scanner errors or missing evidence never convert to pass.
- Logs/audits trace actor, source revision, workflow, runner, artifact, and deployment.
- Changes to baselines, policies, or exceptions undergo review and auditing.
- Incident response, credential revocation, and runner isolation procedures exist.

These requirements form the foundation. Pipelines with publish, deploy, or administrative privileges must layer on the group-specific controls below.

## 5. P0 Baseline for Untrusted Validation

P0 pipelines run pull requests, forks, or unreviewed source code. Assume contributors can alter any file in the repository, including build scripts, tests, dependency manifests, and workflow files within trigger bounds.

**P0 — Untrusted code**

Minimum requirements:

- Run on ephemeral or sandboxed runners with clear filesystem/process/network boundaries.
- Do not grant production secrets, signing keys, publish tokens, cloud admin identities, or deploy roles.
- CI tokens hold only necessary read access to source; no default write access.
- Do not mount the Docker socket, host credentials, cloud metadata identities, or privileged kubeconfigs.
- Restrict network egress; open only endpoints required for dependencies/tests.
- Separate cache and artifact namespaces from trusted/release pipelines.
- Prevent P0 from writing security baselines, release metadata, policies, or trusted artifacts.
- Never use P0 outputs, dotenv files, or artifacts as commands/approvals for privileged pipelines.
- Destroy runners after jobs or verify cleanup before reuse.
- Log run ID, source repository/ref/SHA, actor, and runner identity.

If tests require external services, use test accounts and synthetic data. If package registry credentials are needed to download dependencies, grant short-lived read-only credentials scoped to specific registries/packages and ensure credentials never enter caches or artifacts.

### Conditions That Must Be Blocked

- A job requesting production secrets or identities capable of reaching production.
- A job running on a protected runner when its workflow/ref is not allowlisted.
- A job able to write caches that a release job will later restore.
- A job able to modify security gates, baselines, or approval records.
- Runner cleanup failing while the host remains in a trusted pool.

## 6. P1 Baseline for Trusted CI/Build

P1 builds from protected branches or reviewed source revisions. The goal is producing candidate artifacts and trustworthy evidence that release steps can verify.

**P1 — Trusted build**

Minimum requirements:

- Triggers accept only protected refs or verified release candidates.
- Workflows, reusable workflows, actions/plugins, and runner images are pinned or managed via reviewed versions.
- Build environments maintain inventories of toolchains, OS images, and dependency resolution.
- Dependencies are locked with lockfiles/checksums; base images are identified by digest.
- Mandatory tests and security scans run against the current source/artifact.
- Scan results bind to source SHA, artifact digest, scanner version, and policy version.
- Produce SBOMs and provenance conforming to organization-accepted schemas.
- Artifacts are stored in access-controlled repositories; digests are recorded.
- Grant only dependency-read credentials; omit publish/deploy credentials in build jobs when unnecessary.
- Log run/job/runner identity, source revision, artifact digest, and gate decision.

P1 must never treat tags or branch names as immutable identifiers. Record the actual commit SHA and workflow revision. If a build is regenerated or dependencies resolve differently, the new artifact must receive a new digest and fresh evidence.

### Caching in P1

Cache only reproducible and content-verified dependencies or build intermediates. Cache keys must include all inputs affecting output; cache hits must never skip security gates. Cache writers and readers must share a trust domain or enforce separate integrity and policy verification.

## 7. P2 Baseline for Release and Publish

P2 holds authority to sign or publish packages, container images, charts, or release assets. These privileges deliver software to users or supply deployment inputs.

**P2 — Release authority**

Minimum requirements:

- Accept only artifacts from P1 trusted builds or allowlisted build sources.
- Verify provenance, builder identity, source commit, and subject digest prior to signing/publishing.
- Validate security gates, SBOMs, license policies, and active release policies.
- Separate pull credentials from publish credentials; issue publish credentials only in the release job.
- Use a signing service/KMS or workload identity; avoid long-lived private keys on runners.
- Record signer identity, key ID, artifact digest, release ID, and signing timestamp.
- Refuse to publish if the digest changed after evidence generation.
- Protect tags/release versions from overwrite; enable immutability where supported by registries.
- Require approvals or release authorization matching the risk tier.
- Retain audit events for pushes, tag mutations, deletes, signing, and release creation.

P2 pipelines must not arbitrarily rebuild source during publishing when release policy mandates promoting built artifacts. If repackaging is unavoidable, treat the result as a new artifact and rerun appropriate checks and provenance.

## 8. P3 Baseline for Deployment and Environment Changes

P3 can alter workloads, configurations, traffic, data, or application infrastructure. Deployment rights must bind to a specific artifact and target.

**P3 — Environment change**

Minimum requirements:

- Deploy only artifact digests verified by P2 or release authority.
- Verify provenance, scan evidence, SBOMs, policies, and release records prior to granting access.
- Independent approval for production; approvals must bind to digest, environment, and change scope.
- Use dedicated, preferably ephemeral, runner pools; never run untrusted build/test source inside deploy jobs.
- Use OIDC/workload identity or short-lived credentials; roles hold rights only for needed services/namespaces/accounts.
- Separate staging and production identities.
- Never check out or execute deployment scripts controlled by pull requests.
- Validate manifests, charts, parameters, and targets against allowlists/policies.
- Maintain health checks, rollout strategies, rollback plans, and deployment audits.
- Record source SHA, artifact digest, approval ID, actor, deployment identity, and target resources.

Database migrations, DNS, traffic routing, and secret changes should be classified separately by blast radius, potentially requiring additional approvals or independent change management.

## 9. P4 Baseline for Platform Control and Runner Administration

P4 manages platform components affecting multiple repositories or pipelines: runner fleets, CI organizations, IAM, secret managers, shared workflows, policy engines, and log backends.

Minimum requirements:

- Separate administrative accounts from workload identities; never share admin identities with build/deploy jobs.
- Manage configuration as reviewed code with approvals and audit trails.
- Enforce MFA and access reviews for administrators; time-bound admin rights where appropriate.
- Require change records for runner images, registration tokens, networks, service accounts, and labels.
- Require independent review for changes to secret policies, OIDC trust, and signing policies.
- Ship logs outside runner/CI admin control; protect integrity and retention.
- Maintain backups/restores, rollbacks, and audited break-glass procedures.
- Enforce separation of duties among policy authors, approvers, and system operators.
- Detect drift regularly and alert when controls weaken or audit sources drop.
- Test runner/control-plane recovery in an isolated environment.

Do not run automated pipelines with broad admin privileges solely because the pipeline belongs to the platform team. When an administrative task needs elevated access, isolate that step, specify targets, and bound duration.

## 10. Baseline for Scheduled and Maintenance Pipelines

Scheduled pipelines typically run without direct human observation. They may read multiple repositories, scan accounts, or rotate credentials, requiring explicit identities and scopes.

- Schedules are owner-managed; schedule/trigger changes are audited.
- Identities hold permissions only over declared resources.
- Jobs enforce concurrency/idempotency controls to prevent duplicate or conflicting runs.
- Secrets are short-lived and scoped solely to necessary steps.
- Scans/reports record timestamps, data snapshots, and policy versions.
- Jobs enforce timeouts, retry limits, and explicit error handling.
- Never auto-modify baselines or policies when merely detecting drift.
- Write/delete/rotate actions require approvals or approved automation policies.
- Alert when schedules are disabled, jobs fail to run, logs drop, or results appear anomalous.

A scheduled scan is meaningful only if coverage and inputs are recorded. A cleanup job can delete artifacts or caches; enforce retention policies and resource allowlists before enabling delete permissions.

## 11. Baseline for Reusable/Shared Pipelines

Reusable workflows or shared libraries can be invoked by many projects. A minor change can impact the entire organization.

- Protected source repository and designated owner.
- Allowlisted callers; versioned/schema-validated input contracts.
- Actions/libraries pinned to reviewed revisions or digests.
- Do not inherit all caller secrets/permissions unnecessarily.
- Prevent lower-trust callers from requesting identities or targets beyond policy limits.
- Run compatibility and security regression tests before releasing new versions.
- Require security review for changes to permissions, triggers, artifact handoffs, and defaults.
- Version releases include changelogs, migration plans, and rollback paths.
- Track which versions consumers use and warn on unsupported versions.

A reusable workflow must never act as a confused deputy: it must verify caller, source, artifact, and target permissions rather than using its own elevated rights to fulfill every caller request.

## 12. Minimum Control Matrix by Group

The following matrix serves as a starting point for policy construction. `Required` means the gate must deny when the control is missing; `Contextual` requires a documented risk assessment and rationale.

| Control | P0 Validation | P1 Build | P2 Release | P3 Deploy | P4 Platform |
|---|---|---|---|---|---|
| Owner and inventory | Required | Required | Required | Required | Required |
| Source/ref protection | Contextual | Required | Required | Required | Required |
| Workflow/action pinning | Required for external actions | Required | Required | Required | Required |
| Least privilege | Required | Required | Required | Required | Required |
| No production secrets | Required | Required unless approved need | Required narrow scope | Granted post-policy/approval | Unused in normal workloads |
| Runner isolation | Required | Required | Required | Required | Required |
| Dependency integrity | Required | Required | Verify | Verify artifact | Required for toolchain |
| Tests and security scans | Per scope | Required | Verify evidence | Verify evidence | Scan controls/config |
| SBOM/provenance | Per policy | Generate | Verify | Verify | Protect trust root |
| Artifact digest | Per artifact | Required | Required | Required | Required for changes |
| Independent approval | No | Contextual | Per release risk | Required for production | Required for control changes |
| Audit trail | Required | Required | Required | Required | Required, higher retention |
| Rollback/recovery | Destroy runner | Rebuild | Revoke/purge release | Rollback/mitigate | Restore control plane |

Translate this matrix into concrete platform policies. Do not let "Contextual" cells become default bypasses; owners must record the decision, risk rationale, and review date.

## 13. Defining Policies as Data

Policies should declare pipeline groups, requirements, enforcement levels, evidence sources, owners, and violation behavior. Keep policies separate from workflows so baseline changes undergo review and apply consistently.

Example YAML policy:

```yaml
apiVersion: security.example.internal/v1
kind: PipelineBaseline
metadata:
  name: pipeline-protection-baseline
  version: 3
spec:
  groups:
    validation-untrusted:
      level: P0
      required:
        isolated_runner: true
        ephemeral_runner: true
        token_permissions: read_only
        production_secrets: forbidden
        trusted_cache_write: forbidden
        trusted_baseline_write: forbidden

    trusted-build:
      level: P1
      required:
        protected_source: true
        pinned_workflows: true
        dependency_integrity: true
        tests_and_scans: true
        artifact_digest: true
        provenance: true
        sbom: true

    release:
      level: P2
      required:
        verify_provenance: true
        verify_security_evidence: true
        short_lived_publish_identity: true
        immutable_artifact_reference: true
        signing_audit: true

    production-deploy:
      level: P3
      required:
        approved_release: true
        digest_bound_approval: true
        dedicated_runner: true
        workload_identity: true
        protected_environment: true
        rollback_plan: true

    platform-control:
      level: P4
      required:
        separation_of_duties: true
        privileged_change_review: true
        immutable_audit: true
        configuration_drift_detection: true
        recovery_test: true
```

This schema is illustrative rather than a standard format for any specific policy engine. Define a JSON Schema or equivalent, versioning, default behavior, and evidence mapping. When a policy cannot recognize a group or misses required fields, return `UNKNOWN/REVIEW` or `DENY` based on risk; never default to P0 to lower requirements.

### Policies Must Have Owners and Versions

Every policy document requires an owner, approver, version, effective date, scope, review schedule, and test references. Never edit production policies manually without a change record. Record the applied policy digest/version in every run so decisions remain reproducible.

## 14. Where Is Enforcement Applied?

Effective policies require enforcement across multiple layers. Checking YAML solely inside a repository can be bypassed if the person editing the workflow can also edit the check step.

Enforcement layers:

1. **Source control:** branch/tag protection, CODEOWNERS, required reviews, and status checks.
2. **CI admission:** classifying the pipeline group and validating workflows/permissions/runners/triggers before execution.
3. **Runner control plane:** permitting only sufficiently trusted jobs on corresponding pools; controlling registration and images.
4. **Identity provider/IAM:** restricting OIDC subjects/audiences and resource permissions at the target system.
5. **Artifact registry:** access controls, immutable digest/tag policies, and signature/provenance verification.
6. **Security gate:** scan/test/policy evaluation and freshness checks before release.
7. **Environment/release controller:** independent approvals, target allowlists, and digest-bound deployments.
8. **Audit/SIEM:** detecting drift, privilege escalation, and telemetry loss.

### Do Not Let a Pipeline Self-Check and Self-Exempt

If a workflow can alter its policy checker, remove required statuses, or record its own exception, enforcement is not independent. Store policies in protected repositories/services, rely on required checks managed by trusted systems, and audit configuration change rights at the control plane.

## 15. Determining Compliance Status

Each pipeline requires an explicit status:

- `COMPLIANT`: all mandatory controls verified.
- `NON_COMPLIANT`: one or more mandatory controls failed.
- `EXCEPTION`: valid, active, properly scoped exception exists.
- `UNKNOWN`: missing data, unclassified pipeline, or unverifiable evidence.
- `NOT_APPLICABLE`: control is irrelevant with an approved rationale.

Never treat `UNKNOWN` as `COMPLIANT`. Never use `NOT_APPLICABLE` simply because a pipeline has not yet implemented a control. Display `EXCEPTION` separately with expiration dates. Summary reports should expose non-compliant counts, unknowns, expiring exceptions, and uninventoried pipelines.

### Action-Gated Enforcement

A pipeline may be permitted to run tests while barred from publishing or deploying. Compliance status should therefore bind to capabilities/actions. For instance, P1 may build a candidate artifact while the P2 release gate denies if provenance is missing, and the P3 deploy gate re-verifies the digest and approval at deployment time.

## 16. Exception Governance

Exceptions apply only when backed by concrete justification and residual risk accepted by authorized roles. Never create repository-wide exceptions when an issue affects only one job or environment.

An exception requires:

- Specific exempted control and pipeline/job/resource.
- Technical or business rationale with supporting evidence.
- Risk assessment: likelihood, impact, exposure, and compensating controls.
- Owner accountable for remediation.
- Independent approver appropriate to the risk level.
- Start date, expiry, and review cadence.
- Early-revocation conditions, such as new threats or expanded privileges.
- Audit reference and policy-engine enforcement details.

Never allow a pull request author to self-approve exceptions for their own changes. An exception for secret access must not automatically waive runner isolation; each control carries distinct risk.

### Expiration and Renewal

Upon expiration, status reverts to non-compliant until the control is restored or a new exception is approved. Never auto-renew merely because an owner has not finished remediation. Renewals require reassessing threats, compensating controls, and remediation progress.

## 17. Baseline Change Management

Baselines evolve alongside platforms, threat landscapes, and compliance needs. Changes must follow a versioned process:

1. Propose the change with rationale, scope, and threat/control mapping.
2. Analyze impact across pipeline groups and consumers.
3. Define migration paths, deadlines, and handling for non-compliant pipelines.
4. Write tests for the new policy and negative cases.
5. Review by platform and security owners; require separation of duties for privileged changes.
6. Publish the new policy version and notify consumers.
7. Roll out per plan; record policy versions on every run.
8. Monitor drift, false positives, and resulting exceptions.
9. Retire old versions after the approved transition period.

Never lower security gate thresholds or default permissions directly just to reduce pipeline failures. Changes that weaken protection require explicit risk acceptance and proper approvals.

## 18. Compliance Assessment and Drift Detection

One-time evaluation at pipeline onboarding is insufficient. Configurations can drift via UIs, APIs, template updates, runner registrations, or secret managers.

Continuous activities:

- Scan pipeline inventory and reconcile against registries/owners.
- Inspect workflow definitions, includes/reusable workflows, and effective permissions.
- Verify runner pools, image digests, labels, and trust scopes.
- Reconcile secret access policies and OIDC trust conditions.
- Check action/plugin pinning and dependency integrity.
- Verify security gates, scan evidence, provenance, and artifact policies.
- Compare branch protection, environment approvals, and release settings against baselines.
- Confirm audit sources remain active with sufficient correlation.
- Detect expired exceptions and ownerless pipelines.

Classify drift: approved change, unapproved change, platform-update side effect, or inventory/policy mapping mismatch. Never auto-accept drift simply because pipelines still pass.

### Drift Can Occur Outside Source Control

Examples include an admin adding a runner label in the UI, expanding a cloud role directly, modifying a secret scope in a console, or removing an environment reviewer. Git diffs miss these changes. Query actual state from control planes and compare against approved baselines.

## 19. Rolling Out Baselines Without Creating Control Gaps

Deploying baselines across many repositories requires clear sequencing and status tracking.

- Inventory all pipelines and owners; classify by capability.
- Identify current baselines and gaps per group.
- Prioritize pipelines holding production, publish, signing, IAM, or runner admin rights.
- Run time-bounded assessment/report-only modes to uncover mapping errors.
- Remediate high-risk violations before enabling required enforcement.
- Enable enforcement by group and capability without loosening defaults.
- Track false positives, exceptions, and operational impact.
- Set deadlines for pipelines lacking controls; escalate when overdue.
- Re-verify after changing runners, workflow templates, or policy engines.

Report-only modes must never grant new privileges or let privileged pipelines run without existing controls. For production deployments, keep active gates enabled throughout transitions. New policies may run in parallel for evaluation, but never disable existing controls before verifying replacements.

## 20. Ownership and Responsibilities

Baselines hold value only when design, implementation, approval, and operational accountability are clear.

| Role | Responsibilities |
|---|---|
| Platform engineering | Builds control plane, runner isolation, workflow templates, and policy enforcement |
| Product/service owner | Declares pipeline, data, targets, and risk context; remediates violations |
| Security engineering | Defines baselines, threat models, security gates, and reviews exceptions |
| IAM/cloud owner | Manages OIDC trust, roles, secret policies, and resource permissions |
| Release manager | Verifies release records, approvals, and artifact identities |
| Audit/compliance | Audits evidence, retention, separation of duties, and exception histories |
| Incident response | Investigates drift, credential exposures, and pipeline compromises |

Every pipeline requires an individual/team owner and escalation contact. Shared workflows, runner pools, and policy engines require platform-level owners. Never let one team edit policies, self-approve exceptions, and audit its own compliance.

## 21. GitHub Actions Example: Applying a Permission Baseline

The example below illustrates a P0 validation workflow with read-only permissions. The action SHA is a placeholder that must be replaced with a reviewed full commit SHA.

```yaml
name: pr-validation

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Test untrusted change
        run: ./ci/test.sh
      - name: Scan source
        run: ./ci/scan-source.sh
```

Runners must be ephemeral and lack production secrets, deploy roles, Docker sockets, or cloud instance credentials. `ubuntu-latest` is merely a runner label; when using self-hosted runners, maintain a protected P0 pool that never shares hosts with privileged jobs. Because workflow files in PRs are modifiable inputs, default permissions and repository/environment policies must be enforced outside the PR.

## 22. GitHub Actions Example: Separating Release and Deploy

Release jobs should receive built artifacts, verify provenance, and only then obtain a publish identity. Deploy jobs require environment protection and dedicated identities.

```yaml
name: protected-release

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-release:
    runs-on: [self-hosted, trusted-build-ephemeral]
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify source and artifact evidence
        run: /opt/pipeline/bin/verify-build-evidence

  publish:
    needs: verify-release
    runs-on: [self-hosted, release-ephemeral]
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify digest and publish
        run: /opt/pipeline/bin/verify-and-publish

  deploy-production:
    needs: publish
    environment: production
    runs-on: [self-hosted, production-deploy-ephemeral]
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify release and deploy same digest
        run: /opt/pipeline/bin/verify-and-deploy
```

This structure is illustrative and not ready for direct production deployment. Executables must reside in managed runner images/tooling rather than untrusted source. Each pool must restrict allowed repositories/refs and maintain image digest inventories. The `production` environment requires required reviewers and branch/tag restrictions. OIDC trust policies must bind workflow/ref/environment/audience; grant `id-token: write` only to jobs that require it. In practice, transfer artifacts/digests/provenance via verified release stores rather than shared job workspaces.

## 23. GitLab CI Example: Runner Segmentation and Protected Environments

GitLab supports runner tags, protected branches/environments, and deployment approvals depending on version/tier. Example structure:

```yaml
stages:
  - validate
  - build
  - deploy

validate_pr:
  stage: validate
  tags: [ephemeral-untrusted]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - ./ci/test.sh
    - ./ci/scan-source.sh

trusted_build:
  stage: build
  tags: [trusted-build]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
  script:
    - ./ci/build-and-attest.sh

production_deploy:
  stage: deploy
  tags: [production-deploy-ephemeral]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
      when: manual
    - when: never
  environment:
    name: production
  script:
    - /opt/trusted-deploy/bin/verify-and-deploy
```

This example requires configuring protected runners and environments at the GitLab level; `when: manual` alone does not enforce independent approval. Verify `rules` semantics, protected variables, job tokens, and runner capabilities for your specific GitLab version. The deploy job must verify artifact digests/provenance and acquire short-lived identities post-approval; never consume workspaces or artifacts from merge request pipelines.

## 24. Example Pre-Deployment Policy Check

The pseudocode below illustrates P3 admission logic:

```python
def allow_production_deploy(pipeline, release, policy):
    return all([
        pipeline.group == "production-deploy",
        pipeline.source_ref_is_protected,
        pipeline.workflow_revision in policy.allowed_workflows,
        pipeline.runner_pool in policy.production_runner_pools,
        release.provenance_verified,
        release.subject_digest == release.requested_digest,
        release.security_evidence_current,
        release.approval.matches(
            digest=release.requested_digest,
            environment="production",
        ),
        release.deployment_identity_scope == policy.allowed_resource_scope,
    ])
```

This is pseudocode. Production systems must verify signatures/claims from trusted sources rather than trusting caller-supplied booleans. `source_ref_is_protected`, `provenance_verified`, and `approval.matches` must be computed by an independent control plane/verifier. Deny deployment whenever data is missing or unverifiable.

## 25. Testing Baselines and Policy Enforcement

Test policies against both valid paths and boundary-bypass attempts.

| Scenario | Expected Outcome |
|---|---|
| PR/fork requests production secret | P0 rejected or secret withheld |
| P0 attempts to write trusted cache/baseline | Blocked by access control |
| P1 runs from unprotected branch | Not classified as trusted build |
| Action/reusable workflow uses mutable ref | Policy warns or rejects per baseline |
| Dependency checksum mismatch | Build/gate fails |
| Scan report missing source SHA or digest | Insufficient evidence for release |
| P2 publishes using long-lived token | Policy denies or requires short-lived identity |
| Artifact digest changes post-signing | Must regenerate evidence/re-sign and re-evaluate |
| P3 lacks approval for exact digest | Deployment blocked |
| P3 uses staging role for production | IAM/resource policy denies |
| P4 alters runner image outside change process | Drift alert and runner quarantined per policy |
| Exception expires | Status transitions to NON_COMPLIANT |
| Policy engine unreachable | Privileged actions fail closed |
| Audit source loses heartbeat | Telemetry alert; does not count as compliance pass |
| Unlisted reusable workflow caller | Request rejected |

### Testing Effective Permissions

Reading YAML configs is insufficient. Test in a sandbox to confirm actual tokens, OIDC claims, runner identities, and registry/cloud permissions. Check permissions inherited from projects/groups, instance roles, mounted credentials, and network paths. A job declaring no secrets can still harvest host credentials if a runner is misconfigured.

### Policy Regression Testing

On every policy change, run test fixtures covering P0–P4: unknown groups, missing evidence, stale reports, expired exceptions, untrusted artifacts, mutable action references, and drift. Compare before/after test outputs to catch unintended policy changes.

## 26. Governance Metrics and Reporting

Measure both coverage and enforcement quality:

- Percentage of pipelines inventoried with owners.
- Percentage of pipelines classified by capability/trust group.
- Percentage of P0 pipelines free of production secrets/privileged identities.
- Percentage of P1 pipelines with source SHA, artifact digest, SBOM, and provenance.
- Percentage of P2 pipelines using short-lived publish identities and immutable artifacts.
- Percentage of P3 pipelines with digest-bound approvals, dedicated runners, and full audits.
- Percentage of P4 controls with separation of duties, drift detection, and recovery tests.
- Counts of `NON_COMPLIANT`, `UNKNOWN`, and `EXCEPTION` pipelines by group.
- Counts of expiring/overdue exceptions and mean time to remediate.
- Counts of policy engine fail-open/fail-closed events or telemetry drops.
- Number of deployments blocked for provenance, digest, approval, or identity mismatches.
- Time from drift detection to containment/remediation.

Never inflate compliant counts by downgrading classifications or granting broad exceptions. Also track uninventoried pipelines; an unowned pipeline is a governance risk.

## 27. Common Governance Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Single baseline for all pipelines | Weak controls on deploys or excess rights for PRs | Classify by trust and capability |
| Classifying by stage name | Privileged jobs misclassified | Evaluate effective identities and impact |
| P0 on shared persistent runners | PR code affects subsequent jobs | Ephemeral isolation and teardown |
| P1 builds without recording provenance | Releases cannot prove origin | Generate attestations bound to digest/source/workflow |
| P2 using long-lived publish keys | Credentials easily stolen and reused | OIDC/signing services and narrow scopes |
| P3 approvals bound only to release name | Artifacts can swap post-approval | Digest- and target-bound approvals |
| P4 self-edits and self-approves policies | Lacks separation of duties | Independent review and off-control-plane audits |
| Exceptions without expiry | Temporary bypasses become permanent | Mandatory owner, approver, scope, and expiry |
| Assessing only at onboarding | Off-source-control drift goes undetected | Continuous assessment and control-plane audits |
| Policy engine fails yet pipeline passes | Fail-open enforcement | Fail closed for privileged actions |
| Indefinite report-only mode | Baseline is never enforced | Deadlines, owners, and escalation |
| Dashboards counting only compliant items | Unknowns/exceptions hidden | Report full status breakdown and coverage |

## 28. Baseline Implementation Checklist

- [ ] Inventory all pipelines, workflows, runner pools, shared workflows, and owners.
- [ ] Classify by source trust, effective permissions, artifact authority, and environment impact.
- [ ] Define P0–P4 tiers or equivalent taxonomy with clear mapping.
- [ ] Maintain mandatory control baselines for each group.
- [ ] P0 lacks production secrets/identities, trusted cache writes, and baseline write access.
- [ ] P1 enforces protected sources, dependency integrity, tests/scans, artifact digests, SBOMs, and provenance.
- [ ] P2 verifies evidence, uses short-lived publish identities, and enforces artifact immutability.
- [ ] P3 uses dedicated runners, digest-bound approvals, narrow-scope identities, and rollback plans.
- [ ] P4 enforces separation of duties, audit integrity, drift detection, and recovery tests.
- [ ] Scheduled/shared pipelines have explicit owners, scopes, contracts, and permissions.
- [ ] Policies have schemas/versions, owners, approvers, effective dates, and test suites.
- [ ] Enforcement lives in appropriate control planes/registries/IAM/environments, not solely in self-checking workflows.
- [ ] States `COMPLIANT`/`NON_COMPLIANT`/`EXCEPTION`/`UNKNOWN`/`NOT_APPLICABLE` are defined.
- [ ] Exceptions have risk rationale, compensating controls, owners, approvers, and expiry.
- [ ] Continuous drift assessment, telemetry-gap detection, and incident processes exist.
- [ ] Rollouts have deadlines, migration plans, escalation, and never disable existing controls prematurely.

## 29. Self-Assessment Questions

1. Which pipeline groups exist in your organization, and are they classified by effective permissions or by workflow names?
2. Can P0 pipelines access secrets, runners, or caches belonging to trusted pipelines?
3. Can P1 prove which source/workflow produced an artifact and which gates it passed?
4. Can P2 publish or sign unverified artifacts?
5. Are P3 approvals bound to specific digests, environments, and deployment parameters?
6. Does P4 separate policy authors, approvers, and auditors?
7. Does policy enforcement reside outside the modification rights of the evaluated workflow?
8. When the policy engine or audit source fails, how do privileged pipelines behave?
9. Which exceptions currently exist, who owns them, and when do they expire?
10. Can current compliance status be proven using evidence from control planes and target systems?

Establishing minimum protection baselines for pipeline groups lets organizations apply privileges and controls proportionate to each flow's risk. When taxonomies rest on trust and capability, baselines are enforced independently, exceptions expire, and drift is continuously monitored, every pipeline faces a clear security threshold before producing artifacts, releasing, or altering environments.
