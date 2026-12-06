# Restricting Release Publishing to Trusted Sources and Branches

> **Chapter:** CI/CD  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Designing pipelines so that only trusted source repositories, branches, tags, workflows, and CI identities can publish or promote releases to Sonatype Nexus Repository. Hostnames, repositories, branches, accounts, and commands in examples are illustrative.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between artifact publish permissions and the source/branch conditions allowed to release.
2. Define allowlists for source repositories, branches, tags, triggers, and CI identities.
3. Prevent pull requests, forks, experimental branches, and untrusted workflows from accessing release credentials.
4. Separate candidate/snapshot repositories from hosted repositories containing releases.
5. Configure Nexus roles so publishers write only to required repositories.
6. Use protected branches, protected tags, approval gates, and environment protections in CI.
7. Build once, test, and promote the exact verified artifact.
8. Link releases to commits, pipeline runs, publisher identities, digests, signatures, and provenance.
9. Run positive/negative path tests to prove untrusted branches cannot release.
10. Revoke credentials and investigate when a release is published from an invalid source.

**Core principle:** Nexus controls which principals are allowed to write to a repository; CI must prove the pipeline is running from an authorized source repository, ref, and trigger. Simply checking a branch name inside a script is not enough to protect releases if an untrusted workflow can still obtain publisher credentials.

## 2. Why Restrict Sources and Branches?

A pipeline can run on many event types:
- Pushes to development branches.
- Pull requests from internal branches.
- Pull requests from external forks.
- Pushes to release branches.
- Creating or updating tags.
- Manual runs.
- Scheduled builds.
- Re-running a workflow from an old commit.
- Workflows invoked by another repository or workflow.

These events carry different trust levels. A pull request can modify build scripts, dependencies, workflow files, or executed commands. If a pipeline grants the same release token to every event, unreviewed code can extract the secret and publish artifacts.

| Risk | Possible Outcome |
|---|---|
| Fork PR receives release secret | External actors can publish or read credentials |
| Feature branch can push releases | Unreviewed artifacts appear in hosted releases |
| Unprotected tags | Unauthorized users create tags publishing fake versions |
| Workflow runs from another repository | Credentials used outside the intended source project |
| Release job checks out wrong commit | Artifact does not match the approved commit |
| Rebuilding after QA | Release bytes differ from tested bytes |
| Shared publisher token | Difficult to identify which pipeline wrote an artifact |
| CI has delete/admin permissions | Compromised pipeline can destroy repositories or security config |

A trusted source must encompass repository identity, ref, trigger, workflow/builder identity, and approval. Branch name is only one attribute in the policy.

## 3. Trust Model for Releases

```mermaid
flowchart TD
  A["Source repository"] --> B{"Trigger and ref trusted?"}
  B -->|No| C["Build/test without release secret"]
  B -->|Yes| D["Build from pinned commit"]
  D --> E["Candidate or staging hosted"]
  E --> F["Test, scan, digest, provenance"]
  F --> G{"Quality gate and approval passed?"}
  G -->|No| H["Reject / quarantine"]
  G -->|Yes| I["Promote exact verified artifact"]
  I --> J["Nexus release hosted"]
  J --> K["Consumer group: read-only"]
  K --> L["Deploy approved version/digest"]
```

| Stage | Source/Identity | Storage | Key Permissions |
|---|---|---|---|
| PR validation | PR commit/fork; untrusted | No publish or isolated candidate | No release secret; no release write |
| Branch integration | Allowed branch, not a release | Snapshot/candidate hosted | Add to experimental repository |
| Release candidate | Protected source/ref, trusted CI | Candidate hosted | Add candidate, readback |
| Approval/promotion | Release workflow with approval | Release hosted | Promote/publish per process |
| Consumption | Runtime/developer CI | Group endpoint | Read/browse |

Nexus cannot infer Git branches or SCM approvals from an HTTP PUT. CI must enforce source policy before supplying credentials; Nexus acts as an independent repository authorization layer.

## 4. Defining a Trusted Source Policy

Write policies as testable, reviewable, and auditable conditions.

### 4.1. Source Repository Identity

Allowlist source repositories by stable identifiers:
- SCM host/organization/project ID.
- Repository ID or canonical URL.
- Approved repository owner/team.
- Workflow files residing in a reviewed repository.
- Do not rely solely on repository name strings, which can collide across forks.

Illustrative policy example:

```yaml
releasePolicy:
  source:
    scmHost: git.example.internal
    organization: platform
    repositoryId: billing-api
    canonicalRepository: platform/billing-api
  builder:
    workflow: .ci/release.yml
    trustedRunner: release-runner
```

This is an illustrative policy schema, not a Nexus configuration. Obtain the repository identity from trusted CI provider context rather than accepting arbitrary values from workflow runner inputs.

### 4.2. Branch Allowlist

Examples:
- `main`: protected integration branch; can produce candidates or releases per gate.
- `release/*`: release maintenance branches; only maintainers may push/merge.
- `feature/*`: build/test, no release credentials.
- `bugfix/*`: build/test, no production release publishing.
- `experimental/*`: publish only to a sandbox if needed.

Do not treat a branch prefix as proof that the branch is protected. Check branch protection/rulesets in SCM: required reviews, required status checks, push restrictions, bypass policies, and up-to-date branch requirements.

A branch named `release/1.4` created by an outsider in a fork is not equivalent to a protected release branch in the main repository.

### 4.3. Tag Allowlist

Release tags need a dedicated policy:
- Naming conventions such as `vMAJOR.MINOR.PATCH`.
- Protected tags/rulesets so only maintainers/release automation can create or update them.
- Disallow force-moving published tags.
- Tags must point to commits in approved branch/release history.
- The pipeline verifies tag name, commit SHA, repository ID, and protected status.
- Record tag, commit SHA, and digest in the release record.

A tag regex only validates name format. Tag `v1.4.2` does not by itself prove the commit or creator is trusted. For critical releases, combine protected tags, annotated/signed tags per policy, and approvals.

### 4.4. Trigger Allowlist

Allow release jobs to run only from defined triggers:
- Push to a protected release branch.
- Creation of a protected tag matching naming policy.
- Manual dispatch only from a trusted ref, with designated approvers.
- Reusable workflows invoked only by allowlisted repositories/workflows.

Deny or strip publish permissions for pull requests from forks; pull requests that have not passed trust gates; branches outside the allowlist; workflows from other repositories; scheduled jobs pulling code from untrusted refs; and manual runs choosing arbitrary commits/refs outside policy.

Check both event type and ref. Checking only `branch == main` may miss workflows running in a pull request or fork context.

## 5. Protected Branches and Protected Tags

### 5.1. Branch Protection

Configure in SCM per organization policy:
- Require pull request reviews.
- Required status checks must come from trusted workflows.
- Restrict direct pushes to critical branches.
- Restrict force pushes and branch deletions.
- Define who is allowed to bypass rules.
- Require code owner reviews for build/release workflows and dependency policies.
- Maintain auditable workflow change history.

Build files, Dockerfiles, package manifests, release scripts, and workflow YAML all affect artifacts. Reviewing workflow changes is as critical as reviewing application code.

### 5.2. Protected Tags

Protect the release tag namespace:
- Only release managers or release automation may create tags.
- Disallow modifying published tags.
- Audit tag creators and target commits.
- Verify tags point to reviewed commits.
- Do not reuse tags/versions after publishing.

If the SCM lacks protected tags, use a dedicated release controller or approval gate that controls tagging and records evidence.

### 5.3. Verifying the Actual Commit

Release jobs must record and use a pinned commit SHA:
- Confirm checkout is not on a different branch/commit than expected.
- Verify the SHA from event context matches the checked-out SHA.
- Do not build from a mutable branch name that might pull a newer commit later.
- Check the tag's target commit.
- Attach the commit SHA to build metadata/provenance.

Branch/ref values shown in UI do not substitute for an immutable commit SHA.

## 6. Designing Stage-Based Nexus Permissions

### 6.1. Recommended Repository Layout

```text
maven-snapshots       hosted
maven-candidates      hosted
maven-releases        hosted
maven-public          group

npm-candidates        hosted
npm-releases          hosted
npm-group             group

docker-candidates     hosted
docker-releases       hosted
docker-group          group

raw-candidates        hosted
raw-releases          hosted
raw-public            group
```

Repository names are examples; actual Nexus recipes and formats may differ. Separating candidates from releases prevents clients from accidentally resolving unapproved artifacts.

### 6.2. Roles by Responsibility

| Identity/Role | Candidate | Release | Group | Admin |
|---|---|---|---|---|
| PR validation | No publish or isolated sandbox | No | Not needed | No |
| Branch CI publisher | Add within approved scope | No | Read if needed | No |
| Release candidate publisher | Add | No | Readback if needed | No |
| Release promoter | Read candidate, add/promote release per workflow | Required permissions | Read verify | No |
| Consumer | No | No | Read/browse | No |
| Repository admin | As assigned | As assigned | Manage members/config | Repository admin |

A publisher token should write only to the exact hosted repository and namespace. Do not grant `nx-admin`, user-management, repository delete, or realm modification permissions to release pipelines.

### 6.3. Repository Privileges

Privilege IDs typically follow a `repository-view` pattern by format, repository, and action:
- `nx-repository-view-maven2-maven-candidates-add`
- `nx-repository-view-maven2-maven-releases-add`
- `nx-repository-view-docker-docker-candidates-add`
- `nx-repository-view-raw-raw-releases-read`

Exact IDs depend on the Nexus instance and format. Verify under **Security → Privileges** or the API Reference. Some UI/API uploads require additional privileges; do not infer permissions solely from action names.

Release publisher roles must not be assigned to principals running PRs. If promotion is a copy/redeploy operation via API, check privileges on both source and destination endpoints.

## 7. Managing Credentials in the Pipeline

### 7.1. Credentials by Trust Level

Create separate credentials:
- PR validation: no release credentials.
- Branch CI: narrowly scoped candidate or snapshot token.
- Release publisher: dedicated token writing only to approved release repositories.
- Consumer: read-only token on groups.
- Repository administration: separate identity, never placed in build jobs.

If Nexus supports Service Account Tokens in your current version/edition, assign separate roles and expirations per automation. With other credential mechanisms, still apply one principal per responsibility.

### 7.2. Secrets Appear Only in Release Jobs

Set conditions so secrets are injected only after:
1. Source repository ID matches allowlist.
2. Event type matches release policy.
3. Ref is a protected branch/tag.
4. Commit is verified.
5. Required tests/scans pass.
6. Environment approval completes if required by policy.

Do not merely hide secrets from logs; prevent untrusted workflows from accessing secrets in the first place.

### 7.3. Forks and Pull Requests

For fork PRs:
- Run lint/unit tests without credentials.
- Use isolated runners and do not mount release secrets.
- Do not check out and execute untrusted code in a context holding release credentials.
- Do not use triggers holding base repository permissions to run fork code without proper isolation/approval.
- Carefully review workflows that check out PR code, reusable workflows, and token write permissions.

If publish testing is needed in PRs, use a Nexus sandbox and a separate short-lived credential with no release permissions.

## 8. Release Conditions in CI

### 8.1. Multi-Attribute Gates

A release job can use logical conditions:

```text
ALLOW_RELEASE =
  SOURCE_REPOSITORY_ID in TRUSTED_REPOSITORIES
  AND EVENT_TYPE in ALLOWED_RELEASE_EVENTS
  AND REF is protected
  AND REF matches release branch or version tag policy
  AND CHECKED_OUT_COMMIT == EVENT_COMMIT
  AND REQUIRED_CHECKS == PASS
  AND APPROVAL == GRANTED
  AND RELEASE_CREDENTIAL is available
```

This is illustrative logic. CI provider contexts and expression syntax differ; use provider-supplied fields and test behavior per event.

### 8.2. Pipeline Pseudocode

```yaml
jobs:
  validate:
    runs-on: standard-runner
    steps:
      - checkout-source
      - lint
      - unit-tests
      # No Nexus release secret.

  candidate:
    needs: validate
    if: trusted_source_and_allowed_branch
    environment: candidate
    steps:
      - checkout-exact-commit
      - build
      - create-digest
      - publish-to-candidate-with-limited-token

  release:
    needs: candidate
    if: protected_release_ref_and_approved
    environment: production-release
    steps:
      - verify-source-commit
      - verify-candidate-digest
      - scan-and-verify-provenance
      - require-release-approval
      - promote-the-same-artifact
      - read-back-and-compare-digest
```

Pseudocode is not directly runnable YAML on a CI vendor. Replace expressions, environment approvals, and checkout actions with the platform's official syntax. Do not treat `if` expressions as the sole safeguard; permissions, protected environments, and secret access must also be configured.

### 8.3. Illustrative GitHub Actions Condition Example

A release workflow can restrict events and refs while requiring a protected ref:

```yaml
on:
  push:
    branches:
      - main
      - "release/**"
    tags:
      - "v*"

jobs:
  publish:
    if: >-
      github.event_name == 'push' &&
      github.ref_protected == true &&
      (
        github.ref == 'refs/heads/main' ||
        startsWith(github.ref, 'refs/heads/release/') ||
        startsWith(github.ref, 'refs/tags/v')
      )
    environment: nexus-production
    permissions:
      contents: read
    steps:
      - name: Checkout the event commit
        uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
      - name: Publish
        run: ./ci/publish-release.sh
        env:
          NEXUS_URL: ${{ secrets.NEXUS_URL }}
          NEXUS_USER: ${{ secrets.NEXUS_RELEASE_USER }}
          NEXUS_TOKEN: ${{ secrets.NEXUS_RELEASE_TOKEN }}
```

This is an example for discussion, not a complete production workflow. You must:
- Protect `main`, `release/**`, and tag `v*` via repository rulesets/protections.
- Limit who can bypass protections.
- Configure the `nexus-production` environment to require reviewers if policy demands.
- Place secrets at the appropriate environment/job level; avoid organization-wide scope unless needed.
- Pin actions to full commit SHAs per organizational supply-chain policy rather than version tags alone.
- Verify the checkout SHA matches the event SHA and validate repository identity.
- Never use the same release token in PR/test workflows.
- Keep workflow files and publisher scripts under code-owner review.

The `github.ref_protected` field only reflects ref protection/rulesets per CI provider context; it does not replace repository ID allowlists, approvals, tag-to-commit validation, or actual permission checks.

## 9. Publishing Candidates and Promoting Releases

### 9.1. Publishing Candidates

Allowed branch CI builds can publish candidates:
- Candidate tags include commit/build IDs for traceability.
- Candidate repositories are excluded from production consumer groups.
- Candidate publishers have no release write permissions.
- Candidates have digests, checksums, and pipeline metadata.
- Never reuse production release paths/versions.

Example Raw path:

```text
/raw-candidates/billing-api/commit-SHORT_SHA/billing-api.tar.gz
```

Example Docker candidate reference:

```text
registry.example.com/docker-candidates/billing-api:build-1842
```

Candidate tags may be mutable depending on registry policy; record the digest immediately after publishing.

### 9.2. Promoting the Exact Tested Artifact

1. Build the artifact from an authorized commit.
2. Publish to candidate hosted.
3. Capture the digest/checksum after Nexus stores it.
4. Run tests, scans, and verify signatures/provenance on that exact digest.
5. Create an approval record linking commit, pipeline run, and digest.
6. Promote/copy that exact candidate artifact to release hosted via the appropriate API/format.
7. Read back from the release endpoint and compare digests.
8. Save the release record and notify consumers.

Do not rebuild after QA and publish a new file carrying the same version. Rebuilds can produce different bytes due to timestamps, dependency drift, toolchains, or environment changes.

### 9.3. Do Not Use Mutable Aliases as Release Proof

Aliases like `latest`, `stable`, or Docker tags can change. Use immutable versions and digests:
- Maven: version coordinates, repository origin, and checksums.
- npm: package/version and integrity in lockfiles.
- Docker/OCI: image manifest/index digest.
- Helm: chart version, archive hash, or OCI digest.
- Raw: versioned paths, manifests, and SHA-256.

If aliases are needed for consumers, update them only after the release is verified and record the target digest.

## 10. Safe Publish Command Examples

### 10.1. Raw Hosted

Upload template run only in a release job that has passed policy gates:

```bash
set -euo pipefail

test -n "$NEXUS_URL"
test -n "$NEXUS_RELEASE_USER"
test -n "$NEXUS_RELEASE_TOKEN"
test -f "dist/billing-api.tar.gz"

sha256sum "dist/billing-api.tar.gz" > "dist/billing-api.tar.gz.sha256"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_RELEASE_USER:$NEXUS_RELEASE_TOKEN" \
  --upload-file "dist/billing-api.tar.gz" \
  "$NEXUS_URL/repository/raw-releases/billing-api/1.4.2/billing-api.tar.gz"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_RELEASE_USER:$NEXUS_RELEASE_TOKEN" \
  --upload-file "dist/billing-api.tar.gz.sha256" \
  "$NEXUS_URL/repository/raw-releases/billing-api/1.4.2/billing-api.tar.gz.sha256"
```

The script must verify release gates before being invoked. Nexus credentials do not inherently know Git branches; if a script can be invoked manually from any branch, external CI conditions must still block it.

### 10.2. Maven

Maven deploy requires separate distribution repository and credential configuration:
- `settings.xml` contains server IDs matching `distributionManagement`.
- Release jobs run only on trusted refs.
- Snapshots and releases use separate hosted repositories/policies.
- Never supply settings containing release server credentials to PR jobs.
- Do not redeploy published versions if policy requires immutability.

Abbreviated configuration example:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Credentials are injected into the job's `settings.xml` via a secret store, never committed to the repository. Feature branches publish snapshots only if policy permits.

### 10.3. Docker/OCI

- Branch CI publishes candidate tags with build IDs.
- Release jobs push/promote version tags only after approval.
- Production consumers pin manifest/index digests.
- Never let PR pipelines use release Docker push credentials.
- Separate Docker hosted candidate/release repositories and consumer groups if a trust boundary is needed.

Example digest check after push:

```bash
docker build -t "$IMAGE_NAME:$BUILD_ID" .
docker push "$IMAGE_NAME:$BUILD_ID"
docker buildx imagetools inspect "$IMAGE_NAME:$BUILD_ID"
```

Record the digest in outputs/release records. Exact commands depend on Docker/Buildx versions and registry layout.

## 11. Checking Source, Commit, and Provenance Before Promotion

Release gates should retain evidence:

| Evidence | Check |
|---|---|
| Source repository | ID/owner/canonical URL in allowlist |
| Event | Allowed trigger, not a fork PR |
| Ref | Protected branch/tag and naming policy |
| Commit | Checked-out SHA matches event/approved commit |
| Workflow | Workflow files and publisher scripts are reviewed |
| CI identity | Runner/workload identity is trusted |
| Tests | Required checks passed on that exact commit |
| Approval | Authorized person/group approved |
| Artifact digest | Post-upload digest matches scanned/tested digest |
| Provenance | Valid subject digest, source, and builder identity |
| Release target | Hosted repository complies with policy |

Provenance is worthless if the subject does not match the released artifact. An approval tied to a version name without a digest can mistakenly approve bytes after an artifact was altered.

### 11.1. Sample Release Manifest

```yaml
release:
  project: billing-api
  sourceRepository: platform/billing-api
  sourceCommit: FULL_GIT_SHA
  ref: refs/tags/v1.4.2
  refProtected: true
  event: push
  workflow: .ci/release.yml
  pipelineRun: release-1842
  publisher: ci-billing-release

artifact:
  format: raw
  repository: raw-releases
  path: billing-api/1.4.2/billing-api.tar.gz
  sha256: FULL_SHA256

quality:
  requiredChecks: passed
  signature: verified
  provenance: verified
  approval: release-approval-771

promoted:
  targetRepository: raw-releases
  at: "2026-11-30T12:00:00Z"
```

This is an illustrative record, not a mandatory Nexus schema. Never put passwords/tokens/private keys in manifests. Record exact digests and store records in a location with appropriate retention/auditing.

## 12. Negative Path Testing

A release policy is only trustworthy when invalid paths are rejected.

| Scenario | Expected Result |
|---|---|
| Push to feature branch | No release credentials; nothing written to release hosted |
| Fork pull request | Isolated test; no release secrets |
| PR workflow modifies publisher script | Does not run in release trust context |
| Unprotected tag | Release job rejects |
| Valid tag name on commit outside release history | Release gate rejects |
| Source repository ID not in allowlist | Release credentials not granted |
| Manual run from untrusted branch | Job rejects |
| Trusted branch but required test fails | No publish/promote |
| Approval denied/missing | Release not promoted |
| Candidate digest changes after approval | Digest mismatch; stop release |
| Publisher token tries adding to another hosted repo | Nexus denies |
| Publisher token tries deleting artifact | Nexus denies if role lacks delete |
| Consumer token tries publishing | Nexus denies |
| Published tag moved | SCM ruleset denies; investigate if it still occurs |

### 12.1. Pre-Production Test Matrix

Create lab repositories and lab accounts:
1. Run the trusted release path; confirm candidate and release flows succeed.
2. Run a feature branch; confirm no release credentials exist.
3. Run a PR from a fork; confirm no secrets exist.
4. Try an unprotected tag; confirm the release gate fails.
5. Try another source repo with the same project name; confirm the allowlist rejects it.
6. Try using the publisher token to write to an out-of-scope repository; confirm 403.
7. Try using the consumer token to upload; confirm denial.
8. Try changing the digest between QA and promotion; confirm the pipeline stops.
9. Save redacted job logs and release evidence.

Do not attempt to overwrite/delete production artifacts to test negative paths.

## 13. Investigating a Release Originating from an Untrusted Source

1. **Stop:** pause release jobs and promotion workflows.
2. **Revoke:** disable tokens/service accounts suspected of misuse.
3. **Identify:** record repository, path, version, digest, publisher, event, ref, commit, and pipeline run.
4. **Preserve:** save CI logs, Nexus audit/request logs, workflow revision, approval, and provenance.
5. **Scope:** determine which consumers/deployments pulled the artifact and the impact window.
6. **Quarantine:** block further distribution per incident process; do not delete evidence before saving it.
7. **Compare:** compare digests against signed copies/backups and release records.
8. **Rebuild:** build from a clean commit/workflow/runner after resolving root cause.
9. **Rotate:** rotate credentials and signing material if possibly exposed.
10. **Review:** update source allowlists, branch protections, tag rules, Nexus roles, and pipeline tests.

Deleting an artifact from Nexus does not recall copies already pulled by developers, registry mirrors, or production runtimes. You must identify consumers and remediate everywhere it was distributed.

## 14. Operations and Policy Review

Periodically check:
- List of source repositories allowed to release.
- Branch/tag protections and bypass permissions.
- Allowed workflows/reusable workflows.
- Runner identities and network egress.
- Publisher service accounts/tokens, owners, expirations, and roles.
- Candidate/release repository members and consumer groups.
- Release redeploy/write policies.
- Approval reviewers and separation of duties.
- Logs, provenance, manifests, and retention.
- Negative tests after changing CI providers or Nexus versions.

When onboarding a new project, require an owner, release branch/tag convention, publisher identity, artifact format, target hosted repository, consumer endpoint, and approval owner before enabling release credentials.

## 15. Lab: Locking Releases to Trusted Branches and Tags

**Scenario:** Project `billing-api` has `main`, `feature/*`, and `release/*` branches; release tags follow `vX.Y.Z`. Nexus has candidate and release hosted repositories.

### Part A — Source Policy

1. Record the canonical SCM repository ID.
2. Define the branch/tag allowlist.
3. Enable required reviews/status checks for `main` and `release` branches.
4. Create protection for version tags.
5. Restrict bypass of protection rules.
6. Record the workflow files and runners permitted to release.

### Part B — Nexus Identity

1. Create a candidate publisher with only add on candidate hosted.
2. Create a separate release promoter account.
3. Create a consumer with read-only access via group.
4. Verify publishers have no delete/admin permissions.
5. Keep release tokens in a secret store accessible only to release jobs.

### Part C — Pipeline

1. PR workflow runs lint/tests without secrets.
2. Branch CI publishes candidates using candidate tokens if the branch is allowlisted.
3. Release job verifies repository ID, event, protected ref, and commit SHA.
4. Run tests, scans, provenance, and approval.
5. Promote the same digest to release hosted.
6. Read back, compare digests, and save the release manifest.

### Part D — Negative Tests

1. Run a fork PR and confirm no release token exists.
2. Run a feature branch and test the release gate.
3. Create an unprotected tag and confirm rejection.
4. Try publisher add on a different repository.
5. Modify the digest before the promotion step.
6. Save redacted logs alongside expected/observed results.

### Lab Results Sheet

```text
Nexus version / edition: _________________________________
CI provider / project ID: ________________________________
Trusted repository ID: ___________________________________
Allowed branches: ________________________________________
Allowed tag pattern: _____________________________________
Protected ref test: ______________________________________
Allowed trigger(s): ______________________________________
Publisher identity / role: ________________________________
Candidate repository: ____________________________________
Release repository: ______________________________________
Consumer group: __________________________________________
PR/fork negative test: ___________________________________
Feature branch negative test: ____________________________
Unprotected tag negative test: ____________________________
Wrong repository negative test: __________________________
Digest verification result: ______________________________
Approval evidence: ________________________________________
Release manifest reference: ______________________________
Owner / review date: ______________________________________
```

## 16. Self-Check Questions

1. Why cannot Nexus independently know whether a Git branch has been reviewed?
2. How does a source repository identity differ from a repository name?
3. Why must both event type and ref be checked?
4. What risks can a fork pull request pose if release secrets are injected?
5. Which rules does a protected branch need to support release trust?
6. Is a valid tag pattern enough to prove a tag is trustworthy?
7. Why must the tag's target commit and checkout SHA be verified?
8. How do candidate hosted and release hosted repositories create a trust boundary?
9. Why does PR validation not need release credentials?
10. Which Nexus privileges should a release publisher have and which should it lack?
11. Why should consumer groups be separated from candidate repositories?
12. How does promoting the same digest differ from rebuilding after QA?
13. Which artifact identity must approvals be bound to?
14. What risks do mutable tags/aliases create for production deployments?
15. Which negative tests prove untrusted branches cannot publish?
16. When a publisher token is abused, what evidence must be preserved?
17. Why does deleting an artifact from Nexus not recall copies already downloaded by consumers?
18. When onboarding a new project, which attributes must be reviewed before granting release credentials?

## 17. References

1. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group and consumer endpoints.
2. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — repository view and administrative permissions.
3. [Sonatype — Roles](https://help.sonatype.com/en/roles.html) — roles, privileges, and service account permissions.
4. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) — automation tokens by supported version/edition.
5. [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html) — component uploads and related permissions.
6. [GitHub — About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) — required reviews, status checks, and protections.
7. [GitHub — Managing rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) — branch/tag rulesets and bypasses.
8. [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows) — pull requests, pushes, forks, and event context.
9. [GitHub Actions — Security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — protecting secrets, permissions, and untrusted code.
10. [SLSA — Provenance](https://slsa.dev/spec/) — verifying source, builder, and artifact provenance.

> **Completion criteria:** release credentials are granted only to CI identities running from allowlisted source repositories, protected branches/tags, triggers, and workflows; Nexus publishers write only to the exact hosted repository; candidates that pass tests/scans/approvals are promoted with the same digest; negative tests prove untrusted PRs/forks/branches/tags cannot publish releases; every release has source, commit, publisher, digest, and approval evidence.
