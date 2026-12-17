# Pinning Third-Party Components and Inspecting Changes on Upgrades

This hands-on lab establishes a governance workflow for managing third-party components in CI/CD pipelines. The goal is to fix the exact revision executed, verify component origin and contents, inspect changes prior to upgrading, run corresponding tests, and retain evidence supporting acceptance decisions. Third-party components include GitHub Actions, reusable workflows, container images, packages, plugins, build tools, and IaC modules. Each type uses different identifiers, yet all require authorized sources, immutable revisions, change inspection, and the ability to roll back to a known-good version.

In module `DEVSECOPS_PIPELINE_SECURITY`, this lesson belongs to the **Comprehensive Practice** section and focuses on **pinning third-party components and inspecting changes on upgrades**. Learners will build an inventory, migrate mutable references to commit SHAs/digests/checksummed versions, configure automated upgrade pull requests, inspect diffs and provenance, run security/compatibility gates, and practice rollback. The lab uses GitHub Actions, OCI images, package lockfiles, and Terraform modules as examples; substitute approved sandbox values for placeholders.

## 1. Objectives and Deliverables

Upon completion, learners can:

- Classify direct dependencies, transitive dependencies, and pipeline execution tools.
- Recognize mutable tags, branches, version ranges, and package names.
- Pin GitHub Actions/reusable workflows by full commit SHA.
- Pin container images by OCI digest rather than tag alone.
- Lock packages with lockfiles and verify checksums/integrity.
- Fix Terraform/IaC module and provider versions per policy.
- Inspect publishers, repositories, release notes, diffs, signatures, provenance, and SBOMs.
- Establish an upgrade workflow via pull requests with independent reviewers and security gates.
- Detect hijacked packages, suspicious maintainers, or mismatched artifacts.
- Roll back to prior versions while retaining audit trails and evidence regarding rejected versions.

Lab deliverables include a dependency inventory, pinning changes, a sample upgrade pull request, verification results, and accept/reject/hold decisions. Never mark an upgrade safe solely because routine tests pass.

## 2. Lab Scenario and Scope

Suppose an application repository contains build and deploy workflows currently using mutable references:

- GitHub Actions referenced by major tag.
- Reusable workflows referencing the default branch.
- Container builder images referencing the `latest` tag.
- Package manifests permitting version ranges.
- Terraform modules using broad version constraints.
- Bots automatically opening PRs when new releases appear.

While convenient, these references can resolve to different contents without visible repository commits. If a publisher is compromised or a tag moves, the pipeline can execute unintended new code.

Lab scope:

| Component | Initial Reference to Evaluate | Post-Lab Target |
|---|---|---|
| GitHub Action | Tags such as `v4` | Reviewed full commit SHA |
| Reusable workflow | Branches such as `main` | Full commit SHA |
| Container image | Tags such as `latest` or `stable` | OCI digest |
| Package | Version ranges such as `^` or `~` | Lockfile with exact version and integrity |
| Terraform module | Broad version ranges | Exact version and verified source |
| Terraform provider | Broad constraints | Reviewed lockfile/provider checksums |

Use test repositories and registries. Never upgrade dependencies directly on production branches during practice. Never download or execute suspect packages on personal workstations; use isolated runners/sandboxes.

## 3. Threat Model of Third-Party Dependencies

Third-party components can affect pipelines at multiple points:

- **Resolve:** mutable tags/versions map to new contents.
- **Download:** registries, mirrors, or package proxies return substituted artifacts.
- **Execute:** actions, plugins, install scripts, or build tools run with job permissions.
- **Build:** dependencies get bundled into final binaries/containers.
- **Publish:** components can read tokens, tamper with artifacts, or forge provenance.
- **Deploy:** IaC modules or deployment plugins can alter targets, IAM, or networks.
- **Update:** bots open PRs without thoroughly evaluating behavioral changes or maintainer trust.

Key risks include maintainer account takeover, package typosquatting, dependency confusion, tag movement, malicious releases, altered build scripts, compromised registries, leaked signing keys, and upgrades pulling in new transitive dependencies.

Revision pinning prevents unreviewed content drift; it does not prove the pinned revision is safe. An immutable commit SHA can still point to malicious code. Therefore, combine pinning with verification of publisher, source, provenance, signatures, diffs, and tests.

## 4. Building an Inventory and Criticality Classification

First discover every external component invoked or executed inside the pipeline. Inventory not only application dependencies, but also workflows/actions, runner images, container base images, scanners, signer clients, deployment tools, and IaC modules.

An inventory may capture:

| Field | Meaning |
|---|---|
| Component ID | Stable identifier for the component |
| Type | Action, workflow, image, package, tool, IaC module |
| Source/publisher | Repository, registry, or namespace |
| Current reference | Current tag, branch, version, digest, or SHA |
| Resolved identity | Commit SHA, digest, package checksum |
| Direct/transitive | Directly declared or pulled transitively |
| Privilege context | Whether the job holds secrets, write permissions, OIDC, or deploy access |
| Owner | Responsible team |
| Criticality | Impact if component is compromised |
| Evidence | Signatures, provenance, SBOM, release records |
| Review date | Date of most recent verification |

Prioritize reviewing components running inside jobs with credentials or write privileges. A tiny action running in a job with production OIDC may pose greater risk than an application library used solely in unit tests.

Minimum classification:

- **Critical:** can read secrets, acquire OIDC tokens, sign, publish, or deploy.
- **High:** runs in build/release path; can modify artifacts or provenance.
- **Medium:** affects artifacts but holds no privileged credentials.
- **Low:** tools or libraries used strictly in isolated test environments.

Owners must verify type, source, and effective permissions; never infer privilege from component names alone.

## 5. Pinning GitHub Actions and Reusable Workflows by Commit SHA

GitHub Actions can be referenced by tag, branch, or commit SHA. Tags like `v4` are readable but movable. Full commit SHAs fix the exact content the workflow downloads.

Mutable reference example:

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: vendor/security-scan@v3
```

Pinned example:

```yaml
steps:
  - uses: actions/checkout@<40_HEX_COMMIT_SHA>
  - uses: vendor/security-scan@<40_HEX_COMMIT_SHA>
```

For reusable workflows:

```yaml
jobs:
  security:
    uses: acme/platform-workflows/.github/workflows/security.yml@<40_HEX_COMMIT_SHA>
    with:
      scan-mode: release
```

Procedure:

1. Verify the publisher repository and official Action/workflow URL.
2. Identify the intended release/tag and the commit SHA it points to.
3. Confirm the commit lives in the official repository, not an unauthorized fork or mirror.
4. Read the diff from current to proposed revision; inspect scripts, permissions, network calls, secret handling, and artifact uploads.
5. Check release notes, maintainer activity, and security advisories.
6. Verify signatures/provenance if supplied by the publisher and required by policy.
7. Pin the full SHA in the workflow; never use short SHAs.
8. Add the human-readable version as a comment or metadata so engineers recognize the release.
9. Run workflow tests under least privilege prior to merging.

Full SHA pinning fixes content, but does not independently authenticate publisher identity. If a repository was compromised before commit review, a SHA still pins unsafe code. For critical actions, require verified origins, diff reviews, and verification of the action's permissions within the job.

## 6. Pinning Container Images by Digest

Container tags like `latest`, `stable`, or `1.8` can resolve to different digests on subsequent pulls. For images run in CI or deployed, use immutable digests:

```yaml
jobs:
  build:
    container:
      image: ghcr.io/acme/build-tools@sha256:<64_HEX_DIGEST>
    steps:
      - run: ./ci/build.sh
```

Or in deployment configs:

```yaml
image: registry.example.com/acme/payments-api@sha256:<64_HEX_DIGEST>
```

Procedure:

1. Identify the official registry/repository and publisher.
2. Resolve the intended tag to its manifest digest; record platform/architecture for multi-arch images.
3. Verify signatures, provenance, and scan results bound to that digest.
4. Inspect image layers/base image and SBOM.
5. Pin the digest in workflow/deployment manifests.
6. On upgrades, compare old/new digests and inspect changes to base OS, packages, entrypoints, users, capabilities, and startup scripts.
7. Re-scan the new digest; never reuse scan results from tags or older digests.
8. Post-deploy, confirm the runtime image ID/digest matches the approved digest.

For multi-architecture OCI indexes, record both the index digest and relevant platform manifest digests. If the deployment platform resolves tags at runtime, it can deploy content different from what was reviewed.

## 7. Locking Packages and Checksums

Package manager lockfiles fix resolved versions including transitive dependencies. Never rely solely on version ranges in manifests.

Node.js example:

```json
{
  "dependencies": {
    "example-library": "^4.2.0"
  }
}
```

Manifests may keep ranges for compatibility metadata, while lockfiles must store exact versions and integrity/checksums. Procedure:

1. Commit lockfiles alongside manifests.
2. Use frozen/immutable lockfile install modes in CI.
3. Prevent CI from silently updating lockfiles.
4. Verify package registries, namespaces, and publishers.
5. Validate checksums/integrity stored by the package manager.
6. Evaluate lifecycle scripts, install hooks, binary downloads, and native extensions.
7. Review dependency graphs before/after upgrades.
8. Check whether updated packages changed owners, repositories, or namespaces.

Example:

```bash
npm ci --ignore-scripts
npm audit --audit-level=high
```

Disable scripts only if the application and dependencies function properly that way; some legitimate packages require build scripts. When scripts must run, run them in sandboxes with least privilege, restricted network egress, and zero production secrets.

For Python, Rust, Go, or Java, use respective lockfiles/checksums such as hashed requirements locks, `Cargo.lock`, `go.sum`, or Gradle/Maven dependency locking. Never assume package version strings uniquely identify content.

## 8. Pinning Terraform Modules and Providers

IaC modules can provision IAM roles, networks, secrets, runners, or deployment resources. Module upgrades can alter infrastructure and privileges.

Example pinned module version:

```hcl
module "payments_service" {
  source  = "terraform-aws-modules/ecs/aws"
  version = "5.12.0"
}
```

For Git-sourced modules, pin specific revisions rather than branches:

```hcl
module "network" {
  source = "git::https://example.com/platform/network.git?ref=<FULL_COMMIT_SHA>"
}
```

Procedure:

1. Verify the publisher/source and released version.
2. Read changelogs, source diffs, and breaking changes.
3. Run formatting and validation checks.
4. Run `plan` in a sandbox with read-only credentials or suitable simulated permissions.
5. Inspect whether the plan creates, modifies, or destroys IAM, networking, secrets, or production resources.
6. Review the provider lockfile and checksums.
7. Never apply plans solely because CI passed; require environment- and change-policy-compliant approvals.
8. Retain plans, module revisions, provider versions, and reviewer evidence.

Example commands:

```bash
terraform init -lockfile=readonly
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show -no-color tfplan
```

To update provider lockfiles, submit a separate reviewed pull request. Never run auto-upgrading `init` inside production pipelines without a PR showing exact new versions.

## 9. Establishing an Upgrade Workflow via Pull Requests

Dependency update bots open PRs frequently, yet those PRs still require reviews and gates like any code change.

An upgrade PR must expose:

- Component and source/publisher.
- Current vs. proposed revision/version/digest.
- Release notes and changelog.
- Direct diff and before/after dependency graphs.
- Added, removed, or updated transitive dependencies.
- Updated SBOM or component inventory.
- Signature/provenance verification results.
- Security advisories/CVEs and impact severity.
- Unit/integration/security/compatibility test outcomes.
- New permissions requested by the component.
- Rollback plan and owner.

Never auto-merge critical upgrades merely because a bot applies an auto-merge label. Low-risk patch updates may be auto-merged if allowed by policy, provided components, publishers, tests, review windows, and rollback plans are tightly bounded. Components executing inside privileged jobs always require independent reviewers and explicit approval.

Illustrative Renovate configuration:

```json
{
  "extends": ["config:recommended"],
  "packageRules": [
    {
      "matchManagers": ["github-actions"],
      "groupName": "github-actions-reviewed-updates",
      "automerge": false
    },
    {
      "matchPackageNames": ["example-library"],
      "matchUpdateTypes": ["patch"],
      "automerge": false
    }
  ],
  "vulnerabilityAlerts": {
    "enabled": true
  }
}
```

Verify actual configurations against your Renovate version. This example intentionally keeps `automerge` disabled; automation decisions must align with organizational risk policies.

## 10. Reviewing Diffs on Upgrades

Diffs must be reviewed by impact, not line counts or version labels.

Inspect:

- Changes to source code, build scripts, install scripts, and entrypoints.
- Changes to permissions/token scopes, OIDC requests, or secret handling.
- Newly added endpoints, domains, telemetry, or network egress.
- Changes to transitive dependencies, package maintainers, or registries.
- Newly added runtime binary downloads or post-install scripts.
- Changes to base images, OS packages, users, filesystem permissions, and capabilities.
- Changes to workflow triggers, runner labels, environments, or deployment targets.
- Changes to IaC resources, IAM policies, trust relationships, security groups, or secrets.
- Changes to SBOMs, licenses, provenance, signer identities, and release processes.

If diffs are excessively large or lack source matching binary releases, put the PR on hold. Require publishers to supply changelogs/provenance or break upgrades down. Never accept a release merely because the package name matches and the version incremented slightly.

## 11. Verifying Signatures, Provenance, and SBOMs

Evidence must bind directly to the revision/digest under review:

- **Signature:** verify keys/certificates, signer identity, trust root, and signed content.
- **Provenance:** verify builder, source repository/commit, build definition, materials, and timestamps.
- **SBOM:** diff components/versions/licenses and dependency graphs before vs. after.
- **Scan:** run SCA/container/malware/license scans against the exact digest.
- **Transparency/audit:** query signing logs or registry publish audits to confirm timestamp and actor.

A valid signature does not prove the publisher is authorized to supply the component. Syntactically valid provenance does not prove the builder satisfies trust policy. An SBOM is an inventory, not a security certification. Combine all evidence and evaluate against explicit trust policies.

If a publisher provides no provenance, flag the missing evidence and evaluate per policy. For components running in privileged jobs, block upgrades until trustworthy origin evidence exists.

## 12. Running Tests Proportional to the Change

Select tests based on component type and blast radius:

| Change | Required Tests |
|---|---|
| GitHub Action | Workflow integration, permission audit, secret redaction, output validation |
| Reusable workflow | Caller compatibility, event/ref matrix, OIDC/permission boundaries |
| Container image | Vulnerability scan, smoke tests, runtime user/capabilities, reproducibility if applicable |
| Package library | Unit/integration, API compatibility, SCA, license, install script review |
| Build toolchain | Reproducible build check, artifact digest comparison, provenance validation |
| Terraform module/provider | Plan diff, policy checks, IaC security scan, sandbox apply/destroy |
| Signer/deploy plugin | Signature verification, role scoping, target allowlist, audit linkage |

Execute tests on runners matching the appropriate trust level. Fork PRs must never receive production secrets or access privileged runners. When upgrading Actions in OIDC-enabled jobs, also test denial when subject/ref/environment mismatches.

Document skipped/unrun tests and reasons. Never transition a PR to approved while mandatory tests remain pending or skipped.

## 13. Handling Advisories and Emergency Upgrades

When a CVE, malware report, or maintainer compromise occurs, act based on impact and exploitability:

1. Identify affected components/versions/digests.
2. Query dependency graphs to locate impacted repositories, workflows, images, and releases.
3. Verify advisories from vendors/maintainers and independent security feeds.
4. Assess whether the component executes in privileged jobs or isolated tests.
5. Pin or block affected versions/digests per policy.
6. Open PRs to upgrade, remove, or replace the component.
7. Run security/compatibility tests on the updated version.
8. Collect provenance/signatures/SBOMs and reviewer approvals.
9. Promote after gates pass; monitor runtime/deployments to confirm rollout.
10. Preserve evidence and link incidents/advisories to PRs.

If package takeover is suspected, do not blindly upgrade to the latest version. Identify the last known-trusted version, inspect all releases during the compromise window, quarantine affected digests, and evaluate rebuilding downstream artifacts.

## 14. Rollback and Recovery

Rollback requires retaining prior versions along with evidence proving they were previously accepted. Retain:

- Full commit SHAs of Actions/reusable workflows.
- OCI digests of images.
- Package lockfiles and checksums.
- Terraform module/provider versions and lockfiles.
- SBOMs, provenance, signatures, and scan results.
- Pull requests/approvals, test results, and release records.
- Policy configurations active at approval time.

When rolling back:

1. Identify the prior revision/digest from release records.
2. Confirm it has not been revoked/quarantined and still satisfies current policy.
3. Revert the pin in a new PR; never edit directly on protected branches.
4. Run relevant tests and compatibility checks.
5. Obtain change approvals per policy.
6. Re-deploy/re-publish the exact verified digest or revision.
7. Link the rollback to the reverted upgrade.

Never roll back to a version carrying critical vulnerabilities or known compromise solely because it previously worked. If no safe prior version exists, select a verified alternative or pause releases.

## 15. Example Review Checklist for an Upgrade PR

Suppose a PR updates a scanner Action from SHA A to SHA B and a builder image from digest X to digest Y. Reviewers verify:

- Do publishers/repositories match allowlisted origins?
- Is SHA B a full SHA in the official repository?
- Does digest Y resolve from a trusted registry?
- Do changelogs/source diffs alter permissions, networking, or scripts?
- Are there new transitive dependencies or runtime binary downloads?
- Do signatures/provenance verify and bind to the exact SHA/digest?
- Do SBOMs/scan results match the new revision?
- Does the workflow job receive extra secrets or OIDC permissions?
- Do integration tests and security gates pass?
- Is the prior rollback revision/digest still trusted?
- Are owners and reviewers independent of publishers/authors?
- Does the PR record clear evidence, policy version, and decision?

Decisions:

- **Accept:** source, revision, evidence, diff, and tests satisfy policy.
- **Reject:** unauthorized publisher, suspicious contents, or policy violation.
- **Hold:** missing provenance, unexplained diffs, insufficient tests, or advisories under review.
- **Emergency accept:** permitted only with formal exception, independent approver, compensating controls, and expiry.

## 16. Pinning and Upgrade Record Template

Use traceable records:

```yaml
component:
  id: "github-action:vendor/security-scan"
  type: github-action
  publisher: "vendor"
  repository: "vendor/security-scan"
  current:
    release: "v3.4.1"
    commit: "<CURRENT_FULL_COMMIT_SHA>"
  proposed:
    release: "v3.5.0"
    commit: "<PROPOSED_FULL_COMMIT_SHA>"
  privilege_context:
    job: "security"
    has_oidc: false
    has_production_secret: false
  evidence:
    source_review: pending
    signature: pending
    provenance: pending
    sbom: pending
    scan: pending
  tests:
    integration: pending
    permission_audit: pending
  decision:
    status: hold
    reviewer: null
    policy_version: "third-party-components-v2"
    rollback_ref: "<CURRENT_FULL_COMMIT_SHA>"
```

Never insert credentials into records. Update `pending` statuses strictly with real evidence from systems. Never manually mark signature/provenance as passed solely because a publisher maintains a release page.

## 17. Lab Completion Checklist

- **Inventory:** Are direct/transitive Actions, reusable workflows, images, packages, tools, and IaC modules discovered?
- **Identity:** Are publishers/repositories/registries verified?
- **Pinning:** Do Actions/workflows use full SHAs, images use digests, packages use lockfiles/integrity, and IaC modules/providers use locked versions?
- **Review:** Are diffs/changelogs inspected for maintainers, scripts, permissions, networking, and dependencies?
- **Evidence:** Do signatures, provenance, SBOMs, and scans bind to exact revisions/digests?
- **PR:** Do upgrades flow through pull requests with owners and independent reviewers?
- **Testing:** Did relevant compatibility, security, and privilege tests run?
- **Policy:** Does the new component request broader permissions or alter trust boundaries?
- **Rollback:** Are prior revisions/digests and acceptance evidence preserved?
- **Audit:** Are component IDs, current/proposed references, decisions, reviewers, policy versions, and timestamps recorded?
- **Emergency:** Are block/quarantine and escalation procedures defined for advisories/compromises?
- **Runtime:** Do post-deploy runtime digests/revisions match approved values?

## Conclusion

Pinning third-party components ensures pipelines execute exact reviewed content, yet pinning does not replace verifying publishers and inspecting code. Use full commit SHAs for Actions/workflows, digests for container images, lockfiles/checksums for packages, and fixed versions/revisions for IaC; then inspect diffs, dependency graphs, permissions, signatures, provenance, SBOMs, and scans on the exact revision. Every upgrade requires a pull request, appropriate testing, approval, and verifiable rollback references. When dependencies are governed as part of the software supply chain, external changes become evidence-backed decisions rather than silent resolution events in pipelines.
