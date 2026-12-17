# Inspecting Pipeline Configurations and Misconfigured Privilege Patterns

In the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD configuration governs which code executes, which events trigger jobs, which runners execute jobs, which tokens are issued, and which artifacts can be released. A workflow may run strong security scanners yet still introduce severe risk if it grants repository write permissions to every job, lets untrusted pull request code run on runners holding secrets, or allows external workflows to invoke signing/deployment identities.

Pipeline configuration reviews must evaluate **triggers and code sources**, **token/secret permissions**, **workload identities**, **runners**, **actions/plugins**, **inter-job data**, and **release conditions** together. Each job should receive only the permissions required for its task. Sensitive capabilities—writing source, publishing packages, requesting OIDC tokens, signing artifacts, and deploying—must be constrained by repository, workflow, ref, environment, and approvals. This lesson uses GitHub Actions for concrete syntax examples; equivalent principles apply to GitLab CI, Jenkins, Azure Pipelines, and other CI platforms.

## 1. Why Review Pipeline Configurations?

Workflows are code that controls build infrastructure. They do not merely list commands—they define trust boundaries and job access rights. A minor YAML change can cause a job to trigger on a different event, check out code from a different ref, receive extra secrets, or gain write access to critical resources.

Misconfigurations commonly lead to:

- **Credential exposure:** tokens, secrets, or OIDC credentials exposed to jobs running untrusted code.
- **Privilege escalation:** test jobs holding permissions to write source, publish packages, or deploy unnecessarily.
- **Workflow injection:** data from pull requests, issues, comments, or dispatch inputs interpolated directly into shells.
- **Runner compromise:** PR code running on persistent self-hosted runners, able to read leftover workspaces or credentials.
- **Supply-chain substitution:** actions, reusable workflows, or containers referenced by mutable tags.
- **Artifact poisoning:** untrusted jobs producing outputs consumed by release jobs without verifying origin and digest.
- **Unauthorized release:** workflows able to sign or deploy from unprotected branches/refs.
- **Audit gaps:** missing links across commit, workflow revision, approval, identity, artifact digest, and deployment.

Reviews must inspect the effective workflow alongside repository/organization settings, branch protections, environment protections, runner groups, OIDC trust policies, and registry permissions. Reading YAML alone is insufficient when effective privileges are determined by external governance layers.

## 2. Building a Trust Model per Trigger

Triggers determine when workflows run and which inputs can influence them. Not all events carry equal trust.

| Trigger/Event | Data Source | Safe Handling |
|---|---|---|
| `pull_request` | PR code and metadata; may originate from a fork | Run tests/scans with minimal read permissions, no release secrets, isolated runners |
| `push` to protected branch | Commits that passed review/branch protection | Trusted build on specific ref; scope permissions strictly to task |
| `push` to release tag | Tag and commit used for release | Protect tags, verify commit, require approvals, constrain signer/deployer |
| `workflow_dispatch` | Inputs provided by the initiator | Validate inputs, restrict refs, require environment approvals for sensitive actions |
| `issue_comment` / `pull_request_review` | User-submitted text content | Treat all text as untrusted; never interpolate directly into shells or commands |
| `pull_request_target` | Workflow runs in target repository context with potentially elevated rights | Use only for controlled metadata actions; never check out/run untrusted PR code |
| `workflow_run` | Output from another workflow, potentially including artifacts from untrusted runs | Verify run origin, commit, and artifacts; never execute PR artifacts in jobs holding secrets |
| Schedule/external webhook | Data from external systems or scheduled runs | Authenticate sources, validate inputs, and restrict job permissions |

For pull requests from forks, contributors can control code, tests, build scripts, and dependencies. A PR author might not have direct access to read repository secrets, yet if the workflow passes secrets into the job or runs PR code inside a privileged job, that boundary breaks. Classify trust by code origin and trust level, not merely whether the platform authenticated the event.

## 3. Applying Least Privilege to GITHUB_TOKEN

GitHub Actions provisions `GITHUB_TOKEN` for workflows to call APIs. Token permissions are controlled via `permissions` at the workflow or job level, bounded by repository/organization settings. When `permissions` is declared, unlisted scopes default to `none` in GitHub Actions; this provides a solid foundation for starting from empty permissions and granting only what is required.

Baseline example:

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  test:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - run: ./ci/test.sh
```

`<APPROVED_FULL_COMMIT_SHA>` is a placeholder; replace it with a reviewed full commit SHA. The test job only reads source and needs no repository write, package publish, or OIDC token permissions. If tests do not call repository APIs post-checkout, `persist-credentials: false` prevents checkout credentials from remaining stored in workspace Git config.

Common permissions:

| Permission | Capability | Grant Only When |
|---|---|---|
| `contents: read` | Read repository/contents | Job needs to check out or read source |
| `contents: write` | Write contents, commits/tags, or releases depending on API | Release/bot job needs to write to that exact repository with proper approvals |
| `pull-requests: write` | Create/edit comments or PR actions | Review/report bot needs to update PRs |
| `issues: write` | Create/edit issues/comments | Job creates tickets or logs findings |
| `packages: write` | Publish packages to GitHub Packages | Only jobs publishing verified artifacts |
| `id-token: write` | Request OIDC tokens | Job needs workload identity for the exact target service |
| `actions: write` | Manage workflow runs/artifacts or privileged CI actions | Approved administrative automation only |
| `security-events: write` | Upload security analysis results | Job uploads SARIF or security results to the repository |

Never grant `write-all` or set write permissions workflow-wide simply because one job needs them. Grant permissions per job so sibling jobs do not inherit excess rights. Remember that within a single job, every action/script can access the token granted to that job; splitting steps does not create a security boundary.

## 4. Identifying Dangerous Permission Patterns

Treat the following configurations as findings unless clear justification and compensating controls exist.

| Pattern | Risk | Remediation |
|---|---|---|
| `permissions: write-all` | Every permission may be granted beyond need | Set `permissions: {}` at workflow level; declare per job |
| `contents: write` at workflow level | Test/PR jobs may receive repository write access | Move `contents: write` down to the exact release/bot job |
| `id-token: write` workflow-wide | Multiple jobs can request unnecessary OIDC tokens | Grant only on jobs requiring workload identity |
| `packages: write` in test jobs | Test code can publish/overwrite packages | Isolate publish job and verify artifacts prior to writing |
| `secrets: inherit` on reusable workflows | Broadly forwards caller secrets to called workflows | Pass explicit secrets individually and pin workflows by SHA |
| Secrets at workflow/shared environment scope | Steps not needing secrets gain access to that context | Scope secrets to the smallest possible job/environment |
| Write tokens persisted during checkout/tests | Scripts or actions can abuse token to alter the repository | Use read tokens or disable credential persistence |
| Persistent self-hosted runners for fork PRs | PR code can compromise the host and future jobs | Ephemeral runners, isolated pools, and no secrets |
| Actions/reusable workflows pinned by mutable tags | Executed code can change without workflow diffs | Pin full commit SHAs or immutable digests |
| Security gates using `continue-on-error: true` | Jobs turn green even when scanners detect failures | Keep fail state; route exceptions through separate approvals |

An unused granted permission remains attack surface. Reviews should require owners to justify why each permission is necessary, ensure resource scope is bounded, and confirm corresponding logging/auditing.

## 5. Distinguishing Workflow Permissions from Per-Job Permissions

Workflow-level permissions can become the default for jobs lacking explicit overrides. In multi-stage pipelines, test jobs must not hold the same permissions as publish or deploy jobs.

Reasonable separation:

| Job | Typical Minimum Permissions | Permissions to Exclude |
|---|---|---|
| PR lint/test | `contents: read` | `contents: write`, `packages: write`, `id-token: write` |
| SCA/SAST | Read source; `security-events: write` if uploading SARIF | Write source, publish, deploy |
| Build artifact | Read source/dependencies; write artifacts to staging | Signing keys, production roles |
| Verify provenance | Read artifacts and attestations | Modify artifacts or access signing keys |
| Sign | `id-token: write` or policy-gated signer access | Write source, arbitrary deploy rights |
| Publish | `packages: write` or target registry write access | Registry-wide admin, arbitrary signing |
| Deploy | Environment- and resource-scoped OIDC role | Cloud-wide admin or source write rights |

Example release job granting publish and OIDC permissions only where needed:

```yaml
permissions: {}

jobs:
  publish:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify release input
        run: ./ci/verify-release-input.sh
      - name: Publish verified digest
        run: ./ci/publish-by-digest.sh
```

This is an illustrative example. If the target registry is not GitHub Packages, `packages: write` may not be needed; actual permissions depend on target services and OIDC trust policies. Tags `v*` must be protected by rulesets, commits verified, and the `release` environment gated by protection rules. Publish scripts must retrieve artifacts by verified digest rather than rebuilding or resolving mutable tags.

## 6. Controlling OIDC and Workload Identity

`id-token: write` lets jobs request OIDC tokens from the platform. Tokens can be exchanged for short-lived credentials from cloud providers, registries, or signing services. This permission does not by itself grant cloud privileges; the target service's trust policy determines which tokens are accepted and which roles are issued.

Claims to constrain where supported by the target service:

- Issuer: accept only the expected CI platform issuer.
- Audience: token must target the exact intended service.
- Subject: restrict to specific repository, branch/tag, environment, or workflow identity.
- Repository/owner: reject unrelated repositories even in the same organization if unnecessary.
- Ref/event: prevent pull requests/forks from assuming release roles.
- Workflow identity: allow only protected workflows to request sensitive roles.
- Environment: grant deployment roles only after corresponding protection rules/approvals.

Never check solely that a job runs inside an internal organization. An internal repository workflow might still run PR code or invoke uncontrolled reusable workflows. Trust policies should constrain both workflow identity and ref/environment context.

Do not grant `id-token: write` workflow-wide "just in case." If a test job only reads source, it does not need OIDC. If a publish job needs identity, only that job gets the permission and receives a role scoped solely to its target namespace. Check cloud/STS logs to verify role sessions bind to repository, workflow, run ID, and environment.

## 7. Controlling Secrets and Secret Passing

Secrets may be scoped at repository, organization, or environment levels. Workflow configs govern which jobs reference them; protection rules govern when environment secrets unlock.

Principles:

- Never grant secrets to jobs running fork pull requests or untrusted code.
- Scope secrets to jobs requiring them rather than declaring them workflow-wide unnecessarily.
- Use dedicated environments for staging/production with required reviewers for sensitive operations.
- Use short-lived, narrowly scoped tokens; prefer OIDC over static cloud keys.
- Never place secrets in command-line arguments, artifacts, caches, or inter-job outputs.
- Disable shell tracing/debug when handling credentials; never dump the full environment.
- Never run unreviewed third-party actions in the same job holding secrets.
- Revoke/rotate credentials upon suspected exposure; do not rely solely on log masking.

Passing secrets to reusable workflows requires strict limits. `secrets: inherit` can expose far more secrets than the callee needs. Prefer declaring explicit named secrets and passing only those truly required. Called workflows must be pinned by commit SHA and reviewed as privileged executable code.

## 8. Preventing Workflow Injection from Event Data

Pull request details, issue titles/bodies, comments, branch names, and dispatch inputs are untrusted data. Interpolating expressions directly into shell commands lets attackers inject control characters and execute arbitrary commands.

Dangerous pattern:

```yaml
steps:
  - name: Process PR title
    run: echo "PR title: ${{ github.event.pull_request.title }}"
```

Safer pattern passing data via environment variables and treating it strictly as data while validating content:

```yaml
steps:
  - name: Process PR title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: |
      set -euo pipefail
      printf '%s\n' "$PR_TITLE" > pr-title.txt
      ./ci/validate-pr-title.sh pr-title.txt
```

Using environment variables and quoting avoids direct shell syntax interpolation, yet does not make the data trustworthy. Scripts must still enforce length, encoding, character, and business format limits. Never use these values as filenames, commands, URLs, or role names without validation. Never print sensitive content to logs.

Exercise extra caution with `github.event.issue.title`, `github.event.comment.body`, `github.event.pull_request.head.ref`, and `workflow_dispatch` inputs. When selecting environments or deployment targets, use fixed allowlists rather than caller-supplied strings.

## 9. Using `pull_request_target` and `workflow_run` Safely

These two triggers frequently cause mistakes because workflows can execute in the target repository context or with higher permissions than regular PR workflows.

### `pull_request_target`

`pull_request_target` runs the workflow from the target repository's default branch and may receive target repository permissions/secrets depending on configuration. It suits controlled metadata tasks like labeling or posting PR status updates. Risk arises when workflows check out PR head code and run scripts, tests, or actions from it.

Never use `pull_request_target` to run `npm install`, build scripts, tests, or any PR head code in a job with secrets or write tokens. To inspect PR code, use `pull_request` with least-privilege read access and isolated runners. If `pull_request_target` must inspect PR metadata, do not execute PR content and restrict permissions tightly.

### `workflow_run`

Workflows triggered by `workflow_run` can run with target repository privileges. Artifacts from upstream workflows may have been produced by PRs/forks. Never download and execute scripts/binaries from those artifacts in jobs holding secrets or write permissions. Verify run ID, repository, event, commit SHA, artifact digest, and provenance; treat data as untrusted input.

When transferring reports across workflows, use structured data formats, validate schemas, and never interpret report fields as commands. Separate report-parsing jobs from jobs holding write or deploy permissions.

## 10. Protecting Reusable Workflows and Third-Party Actions

Reusable workflows and actions are code executed by the pipeline. They access job tokens, secrets, workspaces, and networks under the job's granted privileges.

Requirements:

- Pin external actions/reusable workflows by full commit SHA; tags can move.
- Review source, release history, dependencies, and permissions requested by actions.
- Use approved versions; update via reviewed pull requests.
- Avoid `secrets: inherit` when only specific secrets are needed.
- Constrain caller and callee permissions; reusable workflows must not receive broader permissions than callers need to provide.
- Avoid third-party actions inside jobs holding signing/deploy credentials unless strictly necessary and audited.
- Monitor advisories and maintainer changes; pinning does not replace security patching.
- Prefer vetted internal actions for sensitive tasks.

Never treat tags like `@v4` as immutable proof. Full SHAs pin exact invoked content; organizations still need processes to audit and bump SHAs when patches drop. If mirroring actions internally, secure sync pipelines and record upstream commits.

## 11. Selecting Runners by Trust Level

Runners are where workflow code actually executes. `runs-on` configs or labels only route jobs; they do not guarantee a runner is secure or isolated.

| Job | Appropriate Runner | Requirements |
|---|---|---|
| PR/fork tests | Hosted runners or dedicated ephemeral runners | No release secrets; clean workspace; restricted egress where needed |
| Protected-branch builds | Trusted build runner pool | Controlled images/toolchains, read access, partitioned caches |
| Publish/sign | Dedicated runners or specialized services | Short-lived identities, narrow write permissions, verified artifacts |
| Deploy | Dedicated runners/deployment controllers | Environment approvals, per-environment roles, and auditing |
| Runner administration | Separate admin pool | Never run untrusted application code; restricted admin access |

Never run fork PRs on persistent self-hosted runners with internal network access, secrets, or shared workspaces. If self-hosted runners are required, isolate untrusted PR pools, use ephemeral instances, and restrict which repositories/workflows can access runner groups.

Do not treat labels like `trusted`, `release`, or `production` as authentication controls. Protect runner groups, provisioning, instance identities, and admin rights. PR authors must never be able to steer jobs onto release runners simply by editing YAML labels.

## 12. Protecting Artifacts and Data Between Jobs

Downstream jobs should not trust artifacts merely because an upstream job succeeded. Artifacts can originate from a different run, commit, or untrusted job, or be tampered with between upload and download.

When passing artifacts:

1. Record repository, event, workflow/run ID, and source commit producing the artifact.
2. Compute digests and store them in protected build/provenance records.
3. Have downstream jobs fetch the exact artifact from the exact run/reference.
4. Verify digest, provenance, and policy before consumption.
5. Never execute scripts/binaries from PR artifacts inside jobs holding secrets or write permissions.
6. Separate reports/test evidence from releasable packages.
7. Publish and deploy by immutable digest rather than name/tag alone.

Caches are also inter-job data channels. Partition caches by repository, lockfile, toolchain, and trust tier; never allow fork PRs to write caches read by trusted release jobs. Never cache secrets or credential files. If cache provenance cannot be verified, rebuild from controlled sources.

## 13. Controlling Release and Deployment Conditions

Release/deploy jobs need explicit trigger constraints and approvals. Running on `push` must not allow arbitrary branches/tags to release.

Layered protections required:

- Branch protection/rulesets enforcing reviews and required status checks.
- Tag rulesets restricting who can create, modify, or delete release tags.
- Environment protections restricting deployable branches/tags and requiring reviewers where needed.
- OIDC trust policies issuing roles solely to authorized repositories/workflows/refs/environments.
- Mandatory security gates passing against the exact artifact digest.
- Signers signing only artifacts with valid provenance and approvals.
- Registry policies protecting namespaces, immutable tags, and write/delete rights.
- Deployment records logging digest, environment, approver, workflow, and timestamp.

Never rely on YAML `if` conditions as the sole guard if contributors can modify workflows. Critical policies must be enforced at the platform layer via branch rules, environment rules, runner groups, trust policies, and administrative controls.

## 14. Security Gate Patterns That Undermine Controls

Certain configurations keep scanners running while silently stripping their power to block releases.

| Pattern | Problem | Fix |
|---|---|---|
| `continue-on-error: true` on mandatory scanners | Findings or scanner errors fail to break the pipeline | Use only for advisory jobs; mandatory gates must fail when non-compliant |
| `scanner ... || true` | Swallows scanner exit codes | Preserve exit codes and evaluate reports per policy |
| Uploading reports with `if: always()` without preserving gate state | Reports save while the workflow stays green | Upload evidence separately; never mask gate failure |
| Gates checking only report file existence | Empty reports, wrong commits, or wrong digests still pass | Validate schema, run ID, revision, digest, and policy |
| Skipping scans on database errors | Missing data treated as clean | Return `error/incomplete`; fail closed or require approved exception |
| Incomplete `needs` dependencies | Publish runs without depending on mandatory security jobs | Declare explicit job dependencies and required checks |
| Flawed skip conditions | Gates skipped on certain events/refs | Test event matrices and verify default status semantics |

If a gate is intended purely as advisory, state explicitly it is not a release gate. Never label a job `security-check` if it lacks blocking power or inspects the wrong artifact.

## 15. Example PR and Release Configuration with Separated Permissions

The example below illustrates a read-only PR job and a release job with isolated publish permissions. Action SHAs are placeholders requiring replacement with reviewed full commit SHAs.

```yaml
name: pipeline-security-boundaries

on:
  pull_request:
  push:
    tags:
      - "v*"

permissions: {}

jobs:
  pr-check:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Validate and test
        run: ./ci/test-and-scan.sh

  release:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify source, artifact and required gates
        run: ./ci/verify-release-evidence.sh
      - name: Publish by immutable digest
        run: ./ci/publish-by-digest.sh
```

This is a structural frame, not a complete release configuration. In real workflows, the release job must declare `needs` on trusted build, verification, and security gate jobs, which must validate artifacts from the exact run. Never let release jobs arbitrarily rebuild or accept PR artifacts. Protect tags, enforce rules on the `release` environment, bind OIDC trust policies to workflow/ref, and grant `packages: write` only when publishing to GitHub Packages. For external registries, configure corresponding least-privilege roles/tokens.

## 16. Reviewing Reusable Workflows and Scoped Secret Passing

A reusable workflow centralizes build, scan, or deploy logic across repositories, yet also becomes a target receiving caller tokens and secrets.

Example caller passing explicit secrets:

```yaml
jobs:
  deploy:
    uses: acme/platform-workflows/.github/workflows/deploy.yml@<APPROVED_FULL_COMMIT_SHA>
    with:
      environment: staging
      artifact-digest: ${{ needs.verify.outputs.digest }}
    secrets:
      deploy_token: ${{ secrets.STAGING_DEPLOY_TOKEN }}
```

The SHA is a placeholder. Called workflows must be reviewed, pinned by commit SHA, and declare/consume only required secrets. Callers must bound permissions and pass staging tokens solely to staging jobs. Never pass production tokens for staging deployments; never use `secrets: inherit` merely to save YAML lines.

If a reusable workflow can be called from other repositories, verify caller identity, allowed repositories, and OIDC subject. Never assume internal workflows are trustworthy in every context; invoked ref/commit and caller privileges determine execution trust.

## 17. Automated Configuration Checks and Policy as Code

Static analysis catches risky configurations before merge. Tools inspect syntax, permissions, triggers, action pinning, expression injection, and dangerous patterns. However, static checks cannot replace auditing trust policies, runner groups, environment protections, or live cloud/registry permissions.

Recommended check layers:

- **Lint YAML/workflows:** detect syntax, expression, and job structure errors.
- **Workflow security scanners:** flag `write-all`, broad permissions, unpinned actions, dangerous triggers, and script injection.
- **Policy-as-code:** enforce empty workflow-level permissions, job-level permission allowlists, action SHAs, and approved runner pools.
- **Repository ruleset audits:** verify branch/tag protections and required checks.
- **Environment audits:** check reviewers, allowed refs, and secret scopes.
- **OIDC trust policy audits:** verify issuer/audience/subject and role scope.
- **Runner inventory:** confirm runner types, image versions, ephemeral behavior, and group access.
- **Registry audits:** verify token scopes, artifact immutability, and publish/delete permissions.

Conceptual policy check example:

```text
for each workflow:
    require workflow.permissions is empty_or_read_only
    reject permissions.write_all
    reject unpinned_external_actions

for each job:
    require permissions are explicitly_declared
    reject write_permissions unless job_role is approved
    reject id_token_write unless job_role is federated_sign_or_deploy
    reject production_secrets on pull_request_or_untrusted_ref
    reject persistent_self_hosted_runner for untrusted_pull_request

for each release_job:
    require protected_release_ref
    require approved_environment
    require artifact_digest_and_provenance_verification
    require mandatory_security_gates
```

This pseudocode expresses policy intent rather than any specific scanner's configuration. Implementations must parse YAML structure and CI platform semantics accurately; simple regex checks miss YAML anchors, reusable workflows, expressions, default permissions, or inherited settings.

Tools such as `actionlint` can lint GitHub Actions alongside a workflow security scanner like `zizmor` for deeper security checks. Pin tool versions, maintain rule sets, and test for false positives/negatives. Never treat zero scanner findings as proof workflows are safe if external governance layers remain unaudited.

## 18. Pipeline Change Review Process

Every change to workflows or CI configurations must be reviewed like code with infrastructure access.

Suggested review checklist:

1. **Determine intent:** what does the new job do, which triggers are needed, and what outputs does it produce?
2. **Classify sources:** can code originate from forks, internal branches, release tags, or external workflows?
3. **Enumerate permissions:** token permissions, secrets, OIDC, registries, cloud, filesystem, and network.
4. **Assess runners:** hosted/self-hosted, ephemeral/persistent, groups/labels, and host access.
5. **Review execution dependencies:** actions, reusable workflows, container images, plugins, and dynamically downloaded scripts.
6. **Trace data flow:** which jobs handle event inputs, artifacts, caches, outputs, reports, and secrets?
7. **Verify gates:** which jobs are mandatory, how are scanner errors handled, and does publishing depend on gates?
8. **Validate release paths:** refs/tags, environments, approvals, signers, registries, and deployment identities.
9. **Run static checks:** linters, workflow security scanners, and policy-as-code.
10. **Approve and audit:** platform/security owners review sensitive changes; record commit, reviewers, and policy results.

Files to protect typically include `.github/workflows/**`, internal actions, reusable workflows, build/deploy scripts, Dockerfiles, runner provisioning, and OIDC policies. Use CODEOWNERS or equivalent rules to require appropriate owner reviews. Never let PR authors disable required checks or protective policies by editing workflows within the same PR.

## 19. Handling Configuration Findings and Exceptions

When overly broad permissions or risky triggers are found, evaluate both exploitability and real-world impact. Never dismiss findings merely because a workflow "has run for a long time" without incidents.

A finding should record:

- Repository, workflow path, job/step, and commit containing the configuration.
- Triggers/refs capable of invoking the job.
- Accessible permissions, secrets, identities, runners, and resources.
- Which source code or inputs are untrusted.
- Potential actions: reading secrets, writing source, publishing, signing, or deploying.
- Evidence from scanners, logs, repository settings, or cloud audits.
- Remediation plan, owner, and target completion date.

Exceptions require an owner, business rationale, explicit scope, compensating controls, independent approver, and expiry date. For example, a bot needing `pull-requests: write` to post comments may be approved if it runs on a trusted workflow, holds only needed permissions, and never executes PR code in that job. Never grant repository-wide exceptions when only one job requires a permission.

If a token or secret is found to have been exposed to an untrusted workflow, revoke/rotate credentials, inspect audit logs, and identify affected runs/runners/artifacts. If the workflow held source write or publish access, audit commits/tags/packages created during the exposure window.

## 20. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting `permissions` | Tokens may receive broad defaults via repository/org settings | Start with `permissions: {}` and grant per job |
| Using `write-all` | Over-privileges the entire workflow | Allowlist minimal permissions |
| Granting `id-token: write` to all jobs | Opens unnecessary paths to workload identity | Grant only to approved signers/deployers |
| Using `pull_request_target` to run PR code | Untrusted code runs in a privileged context | Use low-privilege `pull_request`; never execute PR head in target context |
| Executing upstream artifacts in `workflow_run` | PR artifacts execute inside privileged jobs | Verify run/digest; parse validated data only |
| Interpolating event inputs into shells | Command injection | Pass via env, quote, and validate against schemas |
| Using `secrets: inherit` | Reusable workflows receive excess secrets | Pass explicit individual secrets |
| Referencing actions by mutable tags | Executed code can swap outside reviews | Pin full commit SHAs and update deliberately |
| Running PRs on persistent self-hosted runners | Hosts, workspaces, and credentials can be compromised | Ephemeral runners/isolated pools, no release secrets |
| Using `continue-on-error` on mandatory gates | Releases continue despite scan failures | Fail closed; route exceptions through explicit approval |
| Relying solely on `trusted` labels | Labels do not authenticate machines or callers | Harden runner groups/provisioning/identities |
| Deploying by mutable tags | Contents can swap post-approval | Deploy signed, verified digests |

## 21. Pipeline Configuration Review Checklist

- [ ] Workflows specify `permissions: {}` or a read-only baseline at workflow level.
- [ ] Every job declares least-privilege permissions and avoids `write-all`.
- [ ] `contents: write`, `packages: write`, `id-token: write`, and admin rights appear only on essential jobs.
- [ ] PRs/forks never receive release secrets, signing keys, or deploy roles.
- [ ] `pull_request_target` never checks out or runs untrusted PR code.
- [ ] `workflow_run` never executes artifacts from untrusted workflows.
- [ ] Event inputs are treated strictly as data; never interpolated directly into shells.
- [ ] Reusable workflows/actions are pinned by full SHA with reviewed sources/dependencies.
- [ ] Secrets are passed explicitly; `secrets: inherit` is avoided unless strictly justified.
- [ ] `persist-credentials` is evaluated and disabled when Git credentials are unneeded post-checkout.
- [ ] Untrusted PRs run on appropriate hosted/ephemeral runners, never persistent release runners.
- [ ] Runner groups, provisioning, and identities are hardened; labels are not treated as trust controls.
- [ ] Caches/artifacts are partitioned and verified for origin/digest before downstream consumption.
- [ ] Mandatory security gates never swallow exit codes or set `continue-on-error`.
- [ ] Releases/deployments enforce protected refs, environment approvals, and narrow OIDC trust policies.
- [ ] Publish/sign/deploy jobs operate strictly on verified artifact digests.
- [ ] Static linting/security scans and policy-as-code run on workflow changes.
- [ ] CODEOWNERS/branch rules protect sensitive workflows, scripts, and policies.
- [ ] Audits link commit, workflow revision, run ID, permissions, approver, signer, and deployment digest.
- [ ] Exceptions have owners, scope, compensating controls, approvers, and expiries.

Pipeline configuration review examines privileges and trust boundaries along the entire path from trigger to deployment. Start from empty permissions, grant privileges per job, isolate untrusted jobs from secrets, bind OIDC to workflow/ref/environment, and release only verified artifacts. Combine static analysis with checks on repository rules, runner groups, environments, cloud trust policies, and registry permissions to catch both YAML bugs and external privilege misconfigurations.
