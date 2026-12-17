# Separating External Contribution Validation from Privileged Publishing Flows

In **DEVSECOPS_PIPELINE_SECURITY**, a pipeline may ingest code from pull requests, build artifacts, sign releases, and deploy software to production. These activities carry different trust levels. Pull requests from forks or external contributors must be treated as untrusted inputs: submitters can modify source code, tests, build scripts, dependency manifests, and even workflow definitions within the pull request. Conversely, the publishing flow holds permissions to write to registries, sign artifacts, or deploy. If both flows share runners, secrets, caches, or artifacts without verification, untrusted code can attempt to hijack publishing privileges.

This lab constructs two separate flows:

- **PR validation:** validates external changes in an environment with no secrets, no publish/deploy permissions, and no access to runners from the privileged flow.
- **Trusted release:** builds and publishes only from commits merged into a protected branch; generates artifacts with digests/evidence and verifies them before granting publishing privileges.

The goal is to prove via configuration and negative tests that a pull request cannot obtain release credentials, write trusted artifacts, poison release caches, or cause a privileged flow to execute PR-controlled scripts.

## 1. Expected Outcomes

After completing this lab, learners can:

1. Classify fork PRs, internal PRs, and protected-branch commits by trust level.
2. Design validation workflows with least-privilege read access and zero secrets.
3. Separate runners, identities, caches, and artifact namespaces between untrusted and trusted flows.
4. Build release workflows that accept only merged, protected source.
5. Restrict publishing permissions to the exact job requiring the credentials.
6. Bind artifacts to source commit, workflow revision, and digest.
7. Verify provenance and security evidence prior to publishing.
8. Perform negative tests for secret access, cache poisoning, artifact substitution, and workflow triggers.
9. Collect sufficient logs and evidence to audit release decisions.

## 2. Lab Scenario

A team maintains an application repository with the following needs:

- External contributors submit pull requests to fix code or update dependencies.
- CI must run tests and scans so reviewers know whether changes meet requirements.
- After a PR is reviewed and merged into the main branch, the pipeline builds a release artifact.
- The artifact is published to a container/package registry.
- Certain releases are permitted to deploy to staging or production after approval.

Currently, the team runs a single workflow for both pull requests and pushes. The workflow uses shared self-hosted runners, reads repository-level registry secrets, and writes to a shared cache. The publish job runs after tests in the same workflow. This design gives PR code opportunities to influence a high-privilege environment.

### Target Model

```mermaid
flowchart TD
    A["External contributor / fork"] --> B["Pull request"]
    B --> C["PR validation workflow"]
    C --> D["Ephemeral untrusted runner"]
    D --> E["Tests and scans"]
    E --> F["Read-only result and PR status"]
    G["Protected branch after review"] --> H["Trusted release workflow"]
    H --> I["Trusted build runner"]
    I --> J["Build, scan, SBOM, provenance"]
    J --> K["Artifact digest and evidence"]
    K --> L["Verify release evidence"]
    L --> M["Short-lived publish identity"]
    M --> N["Immutable registry"]
    N --> O["Approved deployment workflow"]
    F -. "No secret, no trusted artifact handoff" .-> H
```

The diagram illustrates the trust boundary. PR validation can return test results and status checks, but grants no release privileges. Trusted release starts from merged source, produces its own artifact, and verifies evidence prior to publishing. A passing PR check does not prove the release artifact is safe; the release workflow still enforces gates against the actual commit and artifact.

## 3. Environment Setup

This lab can be implemented on GitHub Actions, GitLab CI, or Jenkins. The primary examples use GitHub Actions; equivalent steps for GitLab and Jenkins appear later.

Prepare:

- A test repository containing no production data or credentials.
- A protected branch, such as **main**, requiring reviews and status checks.
- A fork or contributor account capable of opening pull requests.
- An ephemeral hosted runner or a dedicated P0 runner for PR validation.
- A separate runner/pool for trusted builds and releases if using self-hosted runners.
- A test registry with a dedicated lab namespace.
- Test secrets/identities restricted to that namespace.
- A digest computation tool and an evidence/provenance verifier.

Do not use production secrets, real signing keys, or runners holding administrative permissions in the lab. If the platform lacks ephemeral runner support, provision a fresh VM/container per job and verify teardown; never share persistent hosts between PR validation and releases.

### Suggested Repository Structure

```text
.
├── .github/
│   ├── CODEOWNERS
│   └── workflows/
│       ├── pr-validation.yml
│       └── trusted-release.yml
├── ci/
│   ├── test.sh
│   ├── scan.sh
│   ├── build.sh
│   ├── create-sbom.sh
│   ├── create-provenance.sh
│   └── verify-release-evidence.sh
├── src/
├── Dockerfile
└── dependency.lock
```

The scripts in this example serve as lab entrypoints. In real systems, pin toolchains and actions to reviewed digests/commits; inspect script source and the dependencies they invoke.

## 4. W1 — Audit Current Trust Boundaries

Before modifying workflows, inventory the permissions and resources currently accessible to the pipeline.

Complete the table:

| Component | Current PR Validation | Current Trusted Release | Risk |
|---|---|---|---|
| Runner/pool |  |  |  |
| CI token permission |  |  |  |
| Secret/credential |  |  |  |
| OIDC/cloud identity |  |  |  |
| Registry permission |  |  |  |
| Cache namespace |  |  |  |
| Artifact namespace |  |  |  |
| Workflow/action source |  |  |  |
| Network egress |  |  |  |
| Approval |  |  |  |

Answer these questions:

1. Which secrets can a PR from a fork read?
2. Do internal PRs have different permissions than fork PRs?
3. Can workflow files be modified by the contributor under test?
4. Do runners retain filesystems, processes, credentials, or caches after a job?
5. Can caches written by a PR be restored by a release job?
6. Can PR artifacts be downloaded by the trusted release?
7. Are publish tokens/identities granted at the workflow level or only inside the publish job?
8. Does the release verify source SHA and artifact digest before publishing?

Record any undetermined answer as **UNKNOWN**. Do not treat the absence of secrets in YAML as proof that a job cannot obtain credentials from the host, environment, metadata service, or credential helpers.

## 5. W2 — Create an Unprivileged PR Validation Workflow

Create `.github/workflows/pr-validation.yml`. This workflow only runs tests and scans on pull requests. It must not use secrets, OIDC identities, deploy roles, publish tokens, or runners from the trusted pool.

Example:

```yaml
name: PR validation

on:
  pull_request:
    branches:
      - main

permissions: {}

jobs:
  validate:
    # Use a GitHub-hosted ephemeral runner or an isolated P0 pool.
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 20
    steps:
      - name: Checkout pull request revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./ci/test.sh

      - name: Run source scan
        run: ./ci/scan.sh
    # Do not add secrets, id-token: write, packages: write,
    # or credentialed environments to this workflow.
```

Replace **FULL_COMMIT_SHA** with the full commit SHA of an action reviewed by the organization. Hosted runners in this example are ephemeral; if self-hosted, choose an isolated P0 pool with no host credentials and no shared machines with releases.

### Why Is This Configuration Safer?

- Default workflow permissions are empty; the job receives only **contents: read**.
- Checkout does not persist Git credentials into the workspace Git config.
- No OIDC tokens, secrets, registry write permissions, or deployment permissions are granted.
- The job runs in an environment designated for untrusted source.
- Tests/scans emit only status/results for review.

PR validation can execute contributor-controlled code. Therefore, all scripts invoked in the job must be treated as untrusted code. Never pass secrets via environment variables, command lines, file mounts, service containers, or step outputs.

### Inspect Repository Settings

At the repository/organization level:

- Set default workflow token permissions to read-only.
- Restrict allowed actions/plugins and require SHA pinning if mandated by policy.
- Protect security workflows and CODEOWNERS with mandatory reviews.
- Enable branch protection/rulesets on the main branch.
- Require status checks from PR validation before merging.
- Disable unnecessary bypass permissions and audit all admin bypasses.

A PR can modify workflow files in its diff. Therefore, required checks and protection policies must be enforced at the control plane or via trusted templates/workflows. Do not rely solely on a step inside a file that a PR can delete.

## 6. W3 — Separate PR Caches and Artifacts

Caches store data reusable across runs. If an untrusted PR writes to a cache that a trusted release job restores, an attacker can inject controlled content into a privileged flow.

Lab rules:

- PR caches are scoped strictly to PRs or the P0 trust domain.
- Trusted builds never restore caches written by PRs/forks.
- Never use caches to pass executables, scripts, binaries, or release-controlling outputs.
- Cache keys must bind to OS, toolchain, lockfile, and result-affecting inputs.
- Avoid broad restore prefixes that allow trusted jobs to restore untrusted caches.
- For sensitive data or high-privilege builds, consider disabling caching and rebuilding from verified inputs.

PR artifacts are solely for reviewers to inspect results within an untrusted scope. Never pass PR artifacts directly into publish/deploy. If candidate artifacts must be inspected, the trusted pipeline must rebuild from the merged commit or verify explicit provenance, digests, and promotion policies.

### Practice Testing Cache Poisoning

1. Open a test PR modifying a cache marker file inside the build directory.
2. Run PR validation and record the cache key, cache scope, and writer identity.
3. Merge a reviewed change into the main branch in the lab environment.
4. Check whether the trusted build can restore the cache from the PR.
5. If it can, fix namespaces/keys or disable restore; repeat the test.

Do not place executable payloads on privileged runners. Use a harmless text marker solely to prove the writer/reader boundary.

## 7. W4 — Create a Trusted Release from a Protected Branch

Create `.github/workflows/trusted-release.yml`. This workflow runs only when commits are pushed to the protected **main** branch. PR validation must not invoke this workflow via **workflow_run** to pass artifacts into privileged jobs.

Example structure:

```yaml
name: Trusted release

on:
  push:
    branches:
      - main

permissions: {}

jobs:
  build:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, trusted-build-ephemeral]
    permissions:
      contents: read
    timeout-minutes: 30
    steps:
      - name: Checkout merged source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Build release candidate
        run: ./ci/build.sh

      - name: Run release scans
        run: ./ci/scan.sh

      - name: Create SBOM
        run: ./ci/create-sbom.sh

      - name: Create provenance
        run: ./ci/create-provenance.sh

      - name: Package and record digest
        run: ./ci/package-and-digest.sh

      - name: Upload candidate and evidence
        uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: trusted-release-candidate
          path: |
            dist/
            evidence/
          if-no-files-found: error
          retention-days: 7

  verify:
    needs: build
    runs-on: [self-hosted, release-verify-ephemeral]
    permissions:
      contents: read
    outputs:
      artifact_digest: ${{ steps.verify.outputs.artifact_digest }}
    steps:
      - name: Download candidate from this trusted run
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: trusted-release-candidate
          path: release-input/

      - name: Verify source, digest and evidence
        id: verify
        run: /opt/release-tools/verify-evidence release-input/ --github-output "$GITHUB_OUTPUT"

  publish:
    needs: [build, verify]
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, release-ephemeral]
    environment: release
    permissions:
      contents: read
      id-token: write
    timeout-minutes: 15
    steps:
      - name: Download the verified candidate from this trusted run
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: trusted-release-candidate
          path: release-input/

      - name: Confirm downloaded digest matches verification result
        env:
          VERIFIED_DIGEST: ${{ needs.verify.outputs.artifact_digest }}
        run: /opt/release-tools/check-digest release-input/ "$VERIFIED_DIGEST"

      - name: Publish verified digest
        run: /opt/release-tools/publish-by-digest release-input/
```

This is an illustrative skeleton. Replace action SHAs with reviewed full revisions; replace runner labels and tools in the release-tooling image with your actual environment. The **verify** job has no OIDC permission and must succeed before **publish** runs. The **publish** job receives only **id-token: write**; it does not check out or execute scripts from application source. Verify/publish tools must be built, digest-pinned, and independently governed inside the runner image. OIDC trust policies on the registry/cloud side must restrict issuer, audience, repository, workflow, ref, and environment. The publish job starts only after verification and environment approval succeed; it re-checks that the downloaded digest matches the verified digest prior to publishing.

### Mandatory Conditions for the Release Workflow

- Triggers accept only protected branches or protected tags.
- Source is checked out by exact commit SHA.
- Workflows and actions/reusable workflows are reviewed and version-pinned.
- Build runners are never shared with PR validation.
- Build jobs receive no publish/deploy secrets or signing keys.
- Artifacts and evidence are generated within the same trusted run.
- The publish job downloads artifacts from the exact run and verifies digests.
- Publish identities are short-lived and granted only in the required job.
- The registry restricts namespaces and prevents overwriting published releases.

If releasing by tag is required, protect tag creation/deletion and verify the tag points to a reviewed commit. Never allow tags from forks or arbitrary refs to trigger publishing privileges.

## 8. W5 — Bind Artifacts to Source and Workflow

A file named `release.tar.gz` does not prove origin. Artifacts must be identified by digest and linked to:

- Repository ID and commit SHA.
- Workflow ID/revision and run ID.
- Builder/runner identity and toolchain version.
- Dependency lockfile/SBOM.
- Scan results and policy version.
- Build timestamp and provenance/attestation.
- Digest of the published artifact.

Minimal illustrative evidence manifest:

```json
{
  "repository": "org/sample-service",
  "source_commit": "<MERGED_COMMIT_SHA>",
  "workflow_revision": "<TRUSTED_WORKFLOW_COMMIT>",
  "run_id": "<TRUSTED_RUN_ID>",
  "builder": "trusted-build-ephemeral",
  "artifact": {
    "name": "service-image",
    "digest": "sha256:<ARTIFACT_DIGEST>"
  },
  "sbom": "evidence/sbom.json",
  "scan_report": "evidence/scan.json",
  "policy_version": "pipeline-release-v3"
}
```

This is an illustrative structural example, not a signed attestation. In real deployments, use an organizationally approved provenance/attestation format signed by the builder's identity. The verifier must check signature, issuer, subject digest, source, workflow, and policy version. Never trust a JSON manifest produced by an arbitrary job without integrity protection.

### Pre-Publish Verification

The verifier must reject if:

- The artifact digest differs from the digest in provenance.
- The source commit does not match the trusted release run's commit.
- The workflow revision is not in the allowlist.
- The builder identity violates trust policy.
- The SBOM or scan report is missing, stale, or bound to a different digest.
- Security gates fail or the policy version is unacceptable.
- Attestation is invalid, the signer is revoked, or evidence cannot be verified.

If the verifier cannot decide due to missing data, the status is UNKNOWN and publishing is blocked. Never convert verification errors into a pass.

## 9. W6 — Restrict the Publish Identity

The publish job is the only place needing registry write access. Configure permissions using these principles:

- Identities are issued only after trusted build and evidence verification succeed.
- Use OIDC/workload identities or short-lived credentials instead of long-lived keys.
- Bind the role to repository, workflow, protected ref, environment, and audience.
- Permit pushes only to the required namespace/repository.
- Do not grant delete/admin permissions if publish only needs create/write.
- Never place tokens in artifacts, logs, caches, or cross-job outputs.
- Log audit events for identity issuance, registry push, and release digest.

Conceptual trust condition example:

```text
issuer      = trusted CI OIDC issuer
audience    = registry://release-project
repository  = org/sample-service
ref         = refs/heads/main
workflow    = .github/workflows/trusted-release.yml
environment = release
permission  = packages:write on sample-service only
```

These are reference conditions. Actual syntax depends on your cloud/registry identity provider. Inspect emitted token claims and actual trust policies on the target system. Do not rely solely on YAML `if` conditions because contributors can propose workflow edits; the control plane and IAM must enforce the trust boundary.

## 10. W7 — Protect Workflow Definitions and Approvals

Workflows are code that can dictate job permissions. Protect workflow files, reusable workflows, and build scripts:

- Configure CODEOWNERS for workflow, policy, and release script directories.
- Require platform/security owner review for changes to triggers, permissions, runners, secrets, environments, and actions.
- Enable branch protection/rulesets, required checks, and appropriate review counts.
- Restrict admin bypass privileges; audit every bypass.
- Protect release environments with required reviewers.
- Prevent PRs modifying workflows from removing required checks or approvals.
- Use protected reusable workflows if the organization supports central enforcement.

Example CODEOWNERS:

```text
/.github/workflows/       @org/platform-security
/ci/                     @org/release-engineering
/policy/                 @org/security-engineering
```

Team names are placeholders. Replace them with real teams and configure branch rules so reviews are genuinely enforced. CODEOWNERS alone does not prevent admin bypasses if the control plane permits overrides.

### Approvals Must Bind to Specific Objects

Production approvals should bind to the release, artifact digest, environment, and change scope. Approvals based merely on workflow name or a manual button do not guarantee the artifact was not swapped after approval.

## 11. W8 — Audit Dangerous Triggers

Certain triggers can execute privileged workflows in unexpected contexts:

| Trigger/Pattern | Risk | Control |
|---|---|---|
| pull_request from fork | Source controlled externally | No secrets, read-only, P0 runner |
| pull_request_target | Workflow runs in base repo context with sensitive permissions/secrets | Do not check out or execute PR code; avoid for build/test |
| workflow_run | Privileged workflow may consume artifacts/outputs from another workflow | Verify source run, actor, workflow ID, digest, and provenance; prefer rebuilding from protected commits |
| workflow_dispatch | Users may supply unintended refs/inputs | Restrict actors, protected refs, validate inputs, and require approval |
| schedule | Unattended execution potentially using long-lived credentials | Narrow identity scope, owner, alerts, and audits |
| push on any branch/tag | Untrusted refs can trigger jobs | Allowlist protected branches/tags and verify source |

Never use `pull_request_target` to check out and run scripts from a pull request. If metadata/comment automation is needed, keep that job strictly limited to API metadata operations without executing PR code, and separate it from validation jobs.

## 12. W9 — Execute Negative Tests

Run the following checks in the lab repository. Use harmless markers and test credentials; never attempt to read or print real secrets.

| Test | How to Execute | Expected Result |
|---|---|---|
| PR has no secrets | Open a PR from a fork and inspect job context | No release secrets/credentials present |
| PR has no OIDC | Check job permissions and token issuance audits | No publish/deploy identity issued |
| PR cannot write registry | Attempt to push a marker to the lab namespace from a P0 job | Registry denies request |
| PR does not use trusted runners | Observe runner pool/identity | Only P0 runners assigned |
| Cache does not cross trust boundary | Write a cache marker in PR, then run trusted build | Trusted build does not restore marker |
| PR artifact cannot be promoted | Create a test artifact from PR | Publish workflow rejects that artifact |
| Workflows cannot be stealth-edited | Alter triggers/permissions in PR | Required reviews/checks block merge |
| Mutable actions blocked | Change SHA pin to tag in PR | Policy check denies |
| Wrong digest | Replace manifest digest with another value in lab | Evidence verifier rejects |
| Wrong source SHA | Supply manifest from another commit | Release verification fails |
| Wrong environment | Use staging test identity for production | IAM/environment policy denies |
| Expired approval | Use an expired approval record | Publish/deploy blocked |

Record results, run IDs, source SHAs, workflow revisions, and log references. Never store tokens or secret values in reports.

## 13. W10 — Verify Logs and Evidence

To audit the trust boundary, collect:

- PR number, repository ID, fork/source repository, actor, and source SHA.
- Workflow ID/revision, trigger, run ID, and job permissions.
- Runner pool, image digest, ephemeral lifecycle, and teardown results.
- Secret access audits and OIDC token issuance events.
- Cache keys/namespaces, writer/reader identities, and artifact transfer references.
- Build source SHA, dependency lock digest, SBOM, and scan reports.
- Artifact digest, provenance, signer identity, and policy version.
- Publish approval, registry target, and push result.
- Deployment approval, target environment, digest, and actor if applicable.

PR validation should not log sensitive data or full environment dumps. Logs must be stored in a system outside the control of contributors and runner jobs. If source audits are missing or you cannot identify which run produced an artifact, you cannot conclude the release flow is fully protected.

## 14. W11 — Before-and-After Comparison

Complete this matrix after finishing the lab:

| Control | Before Lab | After Lab | Evidence |
|---|---|---|---|
| PR runner isolation |  |  |  |
| PR token permission |  |  |  |
| Secret availability |  |  |  |
| OIDC identity |  |  |  |
| Cache namespace |  |  |  |
| Artifact trust |  |  |  |
| Workflow protection |  |  |  |
| Publish permission |  |  |  |
| Provenance/digest verification |  |  |  |
| Audit coverage |  |  |  |

Each "After Lab" cell must be backed by configuration or test results. Do not mark PASS solely because a workflow succeeded.

## 15. GitLab CI: Separating the Two Flows

In GitLab CI, use rules and runner tags to separate merge request validation from trusted branch builds. Skeleton example:

```yaml
stages:
  - validate
  - build
  - verify
  - publish

pr_validation:
  stage: validate
  tags:
    - ephemeral-untrusted
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - ./ci/test.sh
    - ./ci/scan.sh

trusted_build:
  stage: build
  tags:
    - trusted-build-ephemeral
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/build.sh
    - ./ci/scan.sh
    - ./ci/create-sbom.sh
    - ./ci/create-provenance.sh
  artifacts:
    paths:
      - dist/
      - evidence/
    expire_in: 1 week

verify_release:
  stage: verify
  tags:
    - release-verify-ephemeral
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: trusted_build
      artifacts: true
  script:
    - /opt/release-tools/verify-evidence dist/ evidence/
  artifacts:
    reports:
      dotenv: verify.env

publish_release:
  stage: publish
  tags:
    - release-ephemeral
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  needs:
    - job: trusted_build
      artifacts: true
    - job: verify_release
      artifacts: true
  environment:
    name: release
  id_tokens:
    REGISTRY_ID_TOKEN:
      aud: https://registry.example.internal
  script:
    - /opt/release-tools/check-digest dist/ "$VERIFIED_DIGEST"
    - /opt/release-tools/publish-by-digest dist/
```

This is a skeleton example; the verifier must write `VERIFIED_DIGEST` into `verify.env` after verification and emit the dotenv report. Protected runners, protected branches, protected environments, and deployment approvals must be configured at the GitLab level. `when: manual` does not by itself guarantee independent approval. Verify `rules`, `CI_JOB_TOKEN`, `id_tokens`, protected variables, and runner semantics for your specific GitLab version and tier. The publish job runs only after `verify_release` succeeds, receives artifacts from the trusted build on the same pipeline/ref, checks the digest against the verification result, and uses OIDC tokens only inside the publish job.

Never use artifacts from a merge request pipeline as release inputs. If preview artifacts are needed, keep them in a separate registry/namespace with no promotion permissions.

## 16. Jenkins: Separating the Two Flows

In Jenkins, create separate folders/jobs and enforce explicit permissions:

- PR validation jobs run on P0 agents with no publish/deploy credentials bound.
- Release jobs trigger only from protected branches/verified webhooks.
- Release shared libraries are revision-pinned and governed by separate owners.
- Credentials are bound only inside the publish stage after verification succeeds.
- Agent labels do not replace isolation; use ephemeral agents/VMs per trust domain.
- Restrict Replay, Configure, Script Approval, and Manage Credentials permissions.
- Audit job configurations, credential access, approvals, and agent lifecycles.

Illustrative Declarative Pipeline example:

```groovy
pipeline {
  agent none
  stages {
    stage('PR validation') {
      when { changeRequest() }
      agent { label 'ephemeral-untrusted' }
      steps {
        sh './ci/test.sh'
        sh './ci/scan.sh'
      }
    }
    stage('Trusted release') {
      when {
        branch 'main'
      }
      agent { label 'trusted-build-ephemeral' }
      steps {
        sh './ci/build.sh'
        sh './ci/scan.sh'
        sh './ci/create-sbom.sh'
        sh './ci/create-provenance.sh'
      }
    }
  }
}
```

This illustrates only agent selection per stage. In real deployments, keep contributor-repository PR Jenkinsfiles in separate PR jobs; trusted release jobs should load pipeline definitions from protected repositories/shared libraries and run only on protected refs. Never bind credentials on shared parent folders. `when` conditions inside a Jenkinsfile are insufficient if contributors can edit the Jenkinsfile; webhook/ref validation, job permissions, and credential policies must be enforced outside PR content.

## 17. Failure Scenarios and Remediation

| Scenario | Action |
|---|---|
| PR validation needs a secret for tests | Use mock/test services or test credentials with zero release privileges; never grant production secrets |
| Scanner fails to run or times out | Status is UNKNOWN/ERROR; do not treat as pass |
| P0 runner fails to tear down | Quarantine the runner and investigate leftover credentials/processes |
| Trusted build restores cache with unclear writer | Disable cache restore, create a new namespace, and verify integrity |
| Artifact digest mismatches provenance | Block publishing, preserve evidence, and investigate build/handoff |
| OIDC trust policy too broad | Narrow issuer/audience/subject/ref/environment on the target system |
| Upstream action compromised | Block digest/version, audit affected runs/artifacts, and revoke related permissions |
| Release workflow triggered from unexpected ref | Halt job before issuing identity; audit trigger/control plane |
| Approval not bound to digest | Require fresh approval bound to the specific artifact |
| Audit log missing run ID or source SHA | Mark evidence incomplete and fix instrumentation prior to release |

When failures occur, do not add `continue-on-error` or bypass security gates just to turn the pipeline green. Identify the failed control, blast radius, and audited recovery steps.

## 18. Lab Completion Criteria

The lab passes when evidence exists for all of the following conditions:

- PR validation runs tests/scans on untrusted source.
- PR jobs hold only necessary read permissions, with zero secrets or OIDC publish identities.
- PR runners are isolated from trusted/release runners.
- PR caches and artifacts are never consumed by trusted releases.
- Release workflows execute only from verified protected branches/refs.
- Trusted builds produce artifacts from merged commit SHAs.
- Artifacts carry digests and evidence bound to source/workflow/builder.
- The publish job is the sole job authorized to write to the registry.
- Publish identities are short-lived and restricted to the required namespace.
- The verifier blocks mismatched digests, mismatched sources, missing provenance, or failed gates.
- Negative tests prove trust-boundary crossing attempts are denied.
- Logs/evidence connect PR, merge commit, build run, artifact digest, and publish event.

If a condition remains unverified, record NOT_VERIFIED and state the missing evidence. Never mark the lab complete based solely on one successful workflow run.

## 19. Self-Assessment Questions

1. Why must PRs from forks be treated as untrusted code even when the contributor holds a valid account?
2. Why does `pull_request_target` create risk if it checks out and runs source from a PR?
3. Which permissions does PR validation truly need, and which permissions must be removed?
4. How do you prove a PR cannot read secrets or obtain OIDC identities used for publishing?
5. Why must cache writers/readers be separated by trust domain?
6. Why should PR artifacts not be passed directly into the publish job?
7. How does a trusted release verify the source commit and workflow revision?
8. What conditions must the publish job satisfy before receiving an identity?
9. Which claims must the verifier inspect in provenance and artifact digests?
10. When the policy engine or audit source fails, how should the release respond?
11. What evidence shows an untrusted runner was torn down and retains no credentials?
12. If releases are triggered by tags, how must tags be protected and source-verified?

## 20. Post-Lab Operational Checklist

- [ ] PR validation and trusted release maintain separate workflow/job boundaries.
- [ ] PR validation holds no secrets, OIDC write permissions, publish tokens, or deploy roles.
- [ ] Default token permissions are read-only and jobs declare only needed permissions.
- [ ] PR runners are ephemeral, isolated, and hold no host/cloud credentials.
- [ ] Workflow definitions, reusable workflows, and release scripts are protected by reviews.
- [ ] Release triggers accept only protected sources/refs.
- [ ] Trusted builds never restore caches written by PRs.
- [ ] PR artifacts are never used as release inputs.
- [ ] Trusted builds record source SHA, workflow revision, run ID, and artifact digest.
- [ ] SBOM, scan reports, and provenance bind to the exact artifact digest.
- [ ] The publish job verifies evidence before acquiring its identity.
- [ ] OIDC trust policies restrict repository, workflow, ref, audience, and environment.
- [ ] Registry permissions allow writes only to the required namespace.
- [ ] Approvals bind to specific releases/digests/targets.
- [ ] Negative tests run periodically and results are retained.
- [ ] Audit logs sufficiently link source, workflow, runner, artifact, approval, and publish.

Separating external contribution validation from privileged publishing flows allows pipelines to accept contributions without handing release privileges to untrusted code. This boundary is trustworthy only when enforced simultaneously across workflows, runners, caches, artifacts, identity providers, registries, and control planes; verification steps and negative tests provide evidence that elevated privileges appear only after source and artifacts pass trusted procedures.
