# Separating Trusted Branch Secrets from Untrusted Code Submissions

CI/CD pipelines often require tokens, passwords, signing keys, or credentials to download private dependencies, publish packages, update PR statuses, or deploy applications. At the same time, pipelines must validate code submitted by contributors, including from forks or untrusted branches. If untrusted code executes in a job with permission to read secrets, that code can extract the secrets and exfiltrate them via network, logs, artifacts, or another process.

The core protection principle is **do not allow code from untrusted sources to run in the same privilege context as trusted branch secrets**. Separate workflows, jobs, runners, tokens, environments, and artifacts along trust boundaries; grant least privilege; inject secrets only into steps that truly require them; and deploy only from revisions that have been inspected, reviewed, and accepted per policy.

In the **Continuous Inspection Fundamentals** module, a pipeline must validate commits, pull requests (PRs), rules, tests, coverage, and quality gates while protecting credentials used for internal steps. A secure pipeline can still build and test contributed code, but it must restrict the permissions and resources of that job. Analysis results should only be used as evidence after verifying the revision, artifact source, and execution status.

## 1. Understanding Trust Boundaries in CI/CD

A trust boundary separates where credentials and write permissions may be used from where code submitted by others may be executed. Not every branch in the same repository is equally trustworthy.

Common sources:

| Code/event source | Initial trust level | Safe handling |
|---|---|---|
| Commit on a protected branch that passed review | Can be trusted per repository policy | Grant only permissions needed for build, release, or deploy |
| Protected and verified release tag | Can be trusted if tag creation is controlled | Verify tag/revision, approval, and provenance before release |
| PR from a branch in the same repository | Not automatically trusted; contributors can modify build scripts | Run validation with least privilege and no sensitive secrets |
| PR from an external fork | Untrusted | Isolate runners, withhold secrets, read-only tokens if needed |
| Artifact produced by an untrusted pipeline | Untrusted data | Do not execute in privileged jobs; verify provenance and contents |
| Cache written by an untrusted job | Can be poisoned or contain forged outputs | Separate namespaces and write permissions along trust boundaries |
| Dependencies or build scripts modified by a PR | Can execute arbitrary code during build | Do not run with high-privilege credentials |

Key takeaway: **same repository does not mean same trust level**. A contributor can modify `build.gradle`, wrapper scripts, workflow YAML, test helpers, or dependency hooks. When the pipeline runs those files, it is executing logic controlled by the contributor.

### 1.1. What Counts as a Secret?

A secret is authentication data or sensitive information that, if exposed, could grant access. Examples:

- Personal access tokens, deploy tokens, and API tokens.
- Cloud access keys, service account credentials, and tokens from OIDC exchange.
- Passwords for databases, private package registries, or internal services.
- SSH private keys, signing keys, certificates, and keystores.
- Tokens used to publish packages, create releases, or update repositories.
- Connection details for staging/production environments.

A CI variable is not only a secret because its name contains `TOKEN`. Classify variables by actual permissions, accessibility, and impact if exposed. Internal URLs, account names, deployment configurations, or personal data may also require protection even if they are not credentials.

### 1.2. What Can Untrusted Code Do Inside a Job?

When build scripts, tests, package hooks, or programs provided by a PR are executed, they can generally access whatever the job process is permitted to access:

- Environment variables, configuration files, and credentials mounted into the job.
- The runner's filesystem and workspace.
- Networks that the runner can reach.
- Docker sockets, other processes, or shared directories if granted.
- CI tokens or credentials passed to actions/plugins.

Therefore, merely hiding secrets from logs is not enough. If an untrusted process can read a secret, it can send the data externally without printing it to the console.

## 2. Pipeline Design Principles Along Trust Boundaries

A secure pipeline should apply the following principles:

1. **Least privilege:** each job receives only the exact permissions needed, preferring read-only.
2. **Secret isolation:** jobs running untrusted code do not receive valuable secrets.
3. **Runner isolation:** untrusted jobs run on single-use or appropriately isolated runners.
4. **Trusted release path:** publish/deploy runs only from protected branches/tags or controlled environments.
5. **No implicit trust in artifacts:** artifacts from untrusted PRs are treated as untrusted data.
6. **Cache separation:** untrusted jobs must not write to caches used by privileged jobs.
7. **Explicit approval:** deployment permissions and access to sensitive environments require policy-based approval.
8. **Traceability:** every build, test, scanner task, and artifact must tie to an exact commit/run.
9. **Short-lived credentials:** prefer short-lived credentials with restricted audience/scope.
10. **Review workflow changes:** changes to workflows, build scripts, and CI permissions must also be reviewed.

### 2.1. Separating Validation from Release/Deploy

A common pattern splits execution into two flows:

```mermaid
flowchart TD
    A[PR from fork or untrusted branch] --> B[Validation job: least privilege]
    B --> C[Build and test without secrets]
    C --> D[Scanner/report without sensitive credentials]
    D --> E[Review and merge per policy]
    E --> F[Protected branch receives accepted commit]
    F --> G[Trusted build/release job]
    G --> H[Narrowly scoped secret or OIDC credential]
    H --> I[Publish/deploy via protected environment]
```

This flow allows PRs to be validated early without granting release permissions to unaccepted code. If a validation step genuinely needs access to private resources, find ways to provide filtered data or narrowly scoped read-only credentials; do not use production credentials just to make a PR build pass.

### 2.2. Separating Jobs Does Not Automatically Separate Permissions

Two jobs in the same workflow may have different permissions, yet still require inspection:

- Do the jobs share a self-hosted runner or filesystem?
- Are artifacts/caches passed from an untrusted job to a trusted job?
- Does the workflow token have broad repository-level permissions?
- Does the privileged job check out or execute scripts from the PR?
- Can the job invoke reusable workflows with inherited permissions?

Merely splitting job names or adding an approval step does not create a trust boundary. Inspect permissions, runners, and data crossing the boundary.

## 3. Secret Masking Is Not an Isolation Mechanism

CI systems often support masked variables or secret redaction to prevent values from appearing in logs. This reduces accidental disclosure, not active reading and exfiltration by running code.

For example, if a malicious build script can read `DEPLOY_TOKEN`, it can send the token via an HTTP request, encode it into other data, or write it to an artifact. Log masking does not block these actions.

Therefore:

- Do not grant secrets to untrusted jobs.
- Do not assume a masked secret is safe when passed into an untrusted process.
- Do not echo secrets, enable shell tracing, or pass credentials in command-line arguments.
- Do not write secrets to workspace files that might be uploaded as artifacts.
- Restrict runner network egress where appropriate.
- Revoke and rotate credentials if access is suspected.

## 4. GitHub Actions: Distinguishing `pull_request` and `pull_request_target`

GitHub Actions has PR events with different permission contexts. Understand the event thoroughly before using secrets or write-scoped tokens.

### 4.1. `pull_request` for Untrusted Validation

Workflows triggered by `pull_request` are generally appropriate for building/testing PRs, including fork PRs. For forks, GitHub restricts `GITHUB_TOKEN` permissions and does not provide repository secrets to the workflow by default under fork PR protection mechanisms; repository/organization settings and event types must still be verified.

Example validation workflow with minimal read permissions:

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
      - name: Checkout PR revision
        uses: actions/checkout@v4
        with:
          persist-credentials: false
          fetch-depth: 0

      - name: Build and test without secrets
        run: ./gradlew clean test

      - name: Generate coverage
        run: ./gradlew jacocoTestReport
```

This example grants no repository secrets and requires no write permissions. Actions should be pinned by commit SHA in environments with strict supply-chain requirements rather than relying solely on movable tags. If the workflow uses additional actions or dependencies, inspect their permissions and executed code.

`persist-credentials: false` helps avoid leaving checkout credentials in the workspace Git configuration. It does not replace restricting tokens and runners.

### 4.2. Risks of `pull_request_target`

`pull_request_target` runs the workflow in the context of the target/base repository. The workflow may be granted tokens and secrets of the target repository depending on relevant permissions/configurations. This is useful for metadata operations like labeling or commenting, but dangerous if the workflow checks out and executes code from an untrusted PR.

**Do not check out and run build scripts, tests, package installs, or any arbitrary code from a PR inside a `pull_request_target` job that has secrets or write permissions.** A contributor can modify build scripts or dependency hooks to steal tokens.

A safer pattern for `pull_request_target` is reading only metadata from the event, validating input data, and performing narrow privileged actions. For example, a workflow can apply labels based on checked metadata without running PR source code.

### 4.3. Avoiding Privileged `workflow_run` Consuming Untrusted Artifacts

`workflow_run` can trigger a workflow in a higher-privilege context than the preceding workflow. If a privileged workflow downloads artifacts from an untrusted PR workflow and then executes scripts, opens build files, or loads packages from those artifacts, the security boundary is broken.

If artifacts from an untrusted workflow must be used:

- Process them strictly as data; do not run scripts or binaries inside them.
- Identify the exact workflow run, commit SHA, and artifact ID.
- Validate filenames, formats, sizes, and paths to prevent path traversal.
- Do not use artifacts to overwrite workflow files, scripts, or executables in a trusted workspace.
- Pass only validated contents into narrowly scoped privileged operations.

### 4.4. Token Permissions and Environment Protection

Set default permissions to the minimum and declare permissions per job. Grant `contents: write`, `pull-requests: write`, `packages: write`, or `id-token: write` only when that step genuinely needs them. Validation jobs usually need only `contents: read` or no write token at all.

For deployment, use protected environments, required reviewers, and branch/tag restrictions per policy. Environment secrets should only be provided to deployment jobs that pass protection rules. Approval does not make untrusted PR code safe; approved jobs should still run on trusted revisions and not execute untrusted code out of scope.

## 5. GitLab CI: Protected Variables, Protected Runners, and Merge Request Pipelines

GitLab provides mechanisms such as protected branches/tags, protected variables, protected runners, and protected environments. How variables are exposed to merge request pipelines depends on the GitLab version, project/group settings, and protection status of the source/target branches. Do not rely on a blanket assumption that all fork MRs always can or cannot receive protected variables.

### 5.1. Protected Variables

Protected variables should only be available in pipelines meeting protection conditions configured by the project/group. Verify actual behavior for:

- Merge requests from forks.
- Merge requests from unprotected branches in the same project.
- Pipelines on protected branches.
- Pipelines on protected release tags.
- Whether merge request pipelines run in the source or target project.

Do not enable options allowing MR pipelines to access protected variables just to make a PR job succeed without evaluating whether untrusted code can read credentials. If validation needs private dependencies, consider read-only mirrors/caches or narrowly scoped credentials unable to write/publish.

### 5.2. Protected Runners

Runners may hold credentials, caches, Docker images, workspaces, or internal network access. Protected runners should only run jobs from protected branches/tags per policy. Do not register runners with production access for untrusted MR pipelines.

For self-hosted runners, you should:

- Use ephemeral runners or wipe environments clean after jobs.
- Separate untrusted and trusted runners using dedicated pools, tags, and permissions.
- Avoid mounting the Docker socket or host filesystem unless necessary.
- Avoid running under an OS account with administrative privileges.
- Restrict network routes to production, control planes, and secret stores.
- Delete workspaces, temporary credentials, and containers after execution.

### 5.3. Example of Separating Validation and Deploy in GitLab CI

```yaml
stages:
  - validate
  - release

validate-pr:
  stage: validate
  image: gradle:8-jdk17
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - test "$(git rev-parse HEAD)" = "$CI_COMMIT_SHA"
    - ./gradlew clean test jacocoTestReport sonar
  tags:
    - untrusted-ephemeral

release:
  stage: release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  environment:
    name: production
  script:
    - ./gradlew publish
  tags:
    - trusted-release
```

This is a structural example, not a complete configuration for every GitLab instance. Runner tags, protected variables, protected environments, and approvals must be configured in the GitLab UI/admin settings. The `validate-pr` job must run on a runner without secrets or internal privileges. The `release` job runs only on the protected default branch under verified conditions; publish secrets must be restricted to this job.

The `sonar` command in the example requires a task dependency graph ensuring tests and coverage reports are generated before the scanner runs. If the scanner requires a server token, do not pass a high-privilege token into an untrusted MR job; use secretless analysis mechanisms or narrowly scoped read-only tokens if supported by the system.

## 6. Isolating Runners and Execution Environments

Runners are part of the security boundary. Even if secrets are not declared in a workflow, a runner might already have credentials in the filesystem, environment, Docker config, cloud CLI, or network metadata service.

### 6.1. Hosted Ephemeral Runners

Single-use runners or fresh hosted environments per job reduce the chance of one PR leaving behind processes, files, or credentials for subsequent jobs. However, tokens, secrets, and network access still need to be restricted during job execution.

### 6.2. Self-Hosted Runners

Self-hosted runners may reside inside an internal network and reach resources inaccessible to public runners. Running untrusted PR code on these runners can allow code to access internal systems over the network even without workflow secrets.

Do not run fork PRs on runners with production connectivity or long-lived credentials. If self-managed infrastructure must be used, create a separate pool for untrusted jobs, use sandboxed ephemeral VMs/containers, restrict egress, and do not reuse host state across jobs.

### 6.3. Containers Are Not Automatically Safe Sandboxes

Containers can share kernels, mounted volumes, sockets, or credentials with the host. If a container runs in privileged mode, mounts `/var/run/docker.sock`, broad host paths, or runs as root on a shared runner, code inside the container can break out of intended boundaries.

Use unprivileged users, minimal filesystems, drop unnecessary capabilities, enforce resource limits, and avoid mounting host credentials. For high threat models, use VM isolation or dedicated ephemeral runners.

### 6.4. Post-Job Cleanup

After an untrusted job finishes, delete the workspace, containers, temporary credentials, processes, and associated volumes. Do not assume the runner will clean itself if the platform retains the machine for the next job.

## 7. Protecting Caches and Artifacts Across Two Trust Domains

Caches and artifacts speed up CI but can also serve as channels to introduce untrusted data into privileged jobs.

### 7.1. Cache Poisoning

If an untrusted PR job can write to a cache that a trusted release job later reads, a contributor can inject forged outputs, executables, or configuration files into the cache. When the release job restores the cache, that content can execute in an environment holding secrets.

Countermeasures:

- Separate cache keys/namespaces by repository, branch, and trust level.
- Prevent untrusted jobs from writing to caches shared by trusted releases.
- Do not restore caches from untrusted branches into privileged jobs.
- Cache only verifiable dependencies/outputs, never credentials.
- Use checksums, lockfiles, and provenance to verify contents.
- Purge or rotate caches when poisoning is suspected.

### 7.2. Artifacts Are Not Trusted Just Because CI Created Them

Artifacts from a PR can contain scripts, binaries, packages, or configuration files controlled by a contributor. A privileged job downloading and executing them can run untrusted code in a secret-bearing context.

Trusted jobs should rebuild from commits merged into a protected branch, or handle artifacts strictly as non-executable data after verifying provenance. Do not use artifacts from fork PRs directly for publishing/deploying.

### 7.3. Checking Artifact Provenance

Before using an artifact for release, verify:

- Source repository and commit SHA.
- Workflow/run ID and job that produced the artifact.
- Branch/tag and protection status at creation time.
- Toolchain, dependency lock state, and build configuration.
- Digest/signature if available.
- Whether the artifact was produced by an approved trusted workflow.

Filenames or branch names are insufficient to prove provenance. Use platform-supported metadata and attestation/signing mechanisms when needed.

## 8. Dependencies and Build Scripts Are Also Executable Code

A common design flaw is withholding secrets from tests while still passing them to the build process. Build tools can execute scripts and plugins declared in the repository.

For example, with Java/Gradle:

- `build.gradle` and `settings.gradle` are executable configuration code.
- Gradle plugins can run logic during configuration/build.
- Custom tasks can read environment variables and runner files.
- Dependency resolution can download plugins or packages from external repositories.
- Wrapper scripts and wrapper JARs are part of the build chain.

With Node.js, lifecycle scripts such as `preinstall`, `install`, or `postinstall` can also execute code. Similarly, other package managers and build systems have customizable hooks.

Therefore, it is unsafe to assume that "just running tests" prevents a PR from reading secrets. Test tasks can trigger build scripts, plugins, or code controlled by the PR.

### 8.1. Locking Dependencies and Verifying Sources

- Commit lockfiles and use install modes that respect lockfiles.
- Pin critical plugin/action versions; consider pinning actions by commit SHA.
- Verify checksums/signatures of wrappers and critical artifacts.
- Use managed package registries/mirrors and restrict publish permissions.
- Do not use write-scoped credentials solely to download dependencies.
- Review new dependencies in PRs as code changes requiring scrutiny.

### 8.2. Avoiding Granting Private Registry Tokens to Untrusted Code

If a PR needs private dependencies, even a narrowly scoped read-only token can be stolen and misused. Consider a proxy/mirror allowing downloads of specific packages without exposing credentials to the PR process, or provide a test environment with pre-staged data. If credentials must be granted, carefully evaluate package scope, lifetime, egress, and revocation capabilities; never use publish tokens.

## 9. Using OIDC and Short-Lived Credentials

OIDC allows workflows to obtain an identity token and exchange it for short-lived credentials from clouds or external services rather than storing long-lived access keys in CI. This reduces credential lifetime but does not solve the trust boundary problem by itself.

If a job running untrusted code is granted permission to request an OIDC token and the trust policy accepts that job's identity, the code can obtain the token and request credentials. Therefore:

- Grant `id-token: write` only to jobs that genuinely need it.
- Trust policies must check the appropriate issuer, audience, and subject/claims.
- Restrict allowed repositories, workflows, environments, and protected refs.
- Do not allow fork PRs or untrusted branches to satisfy trust conditions.
- Prefer credentials with short lifetimes and narrow permissions.
- Log/audit credential issuance and usage.

Conceptual policy example:

```text
Allow credential exchange only when:
  repository = trusted organization/repository
  ref = refs/heads/main
  environment = production
  workflow = approved-release-workflow
  audience = deployment-service
```

Actual claims and subject representations depend on the OIDC/cloud provider. Do not copy example policies without checking the actual token claims issued in your environment.

## 10. Separating Permissions Across CI Steps

Not every step in a pipeline needs the same permissions. A structure can be divided as follows:

| Job | Execution source | Appropriate permissions |
|---|---|---|
| PR build/test | PR code, possibly from fork | No secrets; read-only or no token; untrusted runner |
| PR scanner | PR code and PR reports | Least privilege; use scoped scan credential only if mandatory |
| PR metadata comment/label | Verified PR metadata | Token with write access only to specific comment/label types; does not execute PR code |
| Trusted main build | Commit on protected branch | Permissions to read dependencies and artifacts as needed |
| Package publish | Accepted tag/revision | Narrowly scoped publish token, only in publish job |
| Production deploy | Protected ref and approved environment | OIDC/short-lived credentials, minimal deployment permissions |

If scanner results need to be commented on a PR using a write-scoped token, separate the metadata publish step from the step running PR code. The publish job receives only inspected results and does not check out or execute scripts from the PR. Artifacts passed across boundaries should have manifests, schema validation, and content restrictions.

## 11. Handling Approvals and Privileged Workflows

Approvals are a control layer, not a replacement for sandboxing and least privilege.

### 11.1. Reviewing Workflow Changes

Workflow YAML, reusable workflows, action references, build scripts, and dependencies can alter permissions or how secrets are handled. Use CODEOWNERS or required reviews for sensitive paths such as `.github/workflows/`, `.gitlab-ci.yml`, release scripts, Dockerfiles, and build configurations.

### 11.2. Pre-Deploy Approvals

Protected environments can require reviewers to approve before a deployment job receives secrets. Verify that the job only deploys artifacts from permitted commits/tags and that the artifacts have valid provenance. Approvers must know the revision, artifact source, and target environment.

### 11.3. Do Not Use Approvals to Validate Running PR Code with Secrets

If a privileged workflow checks out a PR and runs `./gradlew test`, `npm install`, scripts, or binaries from the PR, having someone click approve does not make that code safe. Move validation to a secretless job; run privileged jobs only on merged/accepted source or use a specifically designed and evaluated sandboxed workflow.

## 12. Example Design of Trusted and Untrusted Flows

A reference model for a repository with PR validation and deployment:

```mermaid
flowchart TD
    A[PR/fork event] --> B[Untrusted validation workflow]
    B --> C[Ephemeral runner]
    C --> D[Read-only checkout]
    D --> E[Build, tests, coverage, scanner]
    E --> F[Checks bound to commit SHA]
    F --> G[Human review and required checks]
    G --> H[Merge into protected branch]
    H --> I[Trusted workflow on protected ref]
    I --> J[Rebuild from trusted source]
    J --> K[Artifact provenance/signing]
    K --> L[Environment approval]
    L --> M[OIDC/short-lived credential]
    M --> N[Publish/deploy]
```

This model separates contributed code from release credentials. In some systems, PR scanners require a token to submit reports; in that case, use a least-privilege token that can only write to the corresponding analysis project and lacks deploy, repository admin, or other secret-reading permissions. If credentials cannot be scoped safely enough, run the scanner in a secretless environment or move publishing to a trusted step processing verified data.

## 13. GitHub Actions Configuration Checklist

- [ ] PR workflows use an appropriate validation event, typically `pull_request`.
- [ ] Jobs running PRs do not receive sensitive repository, organization, or environment secrets.
- [ ] `GITHUB_TOKEN` has minimal permissions; write permissions are granted only to jobs that need them.
- [ ] `pull_request_target` does not check out or execute code from PRs.
- [ ] `workflow_run` does not execute artifacts/scripts from untrusted workflows.
- [ ] Critical actions are pinned and their sources reviewed.
- [ ] Checkout does not persist credentials if the job does not need Git push/API access.
- [ ] PR runners are isolated and lack access to production.
- [ ] Untrusted caches/artifacts are not passed into privileged jobs without verification.
- [ ] Deployments run only from protected refs/environments per policy.
- [ ] Required reviewers and branch restrictions are configured for sensitive environments.
- [ ] OIDC trust policies appropriately restrict repository, ref, workflow, audience, and environment.

## 14. GitLab CI Configuration Checklist

- [ ] Fork/MR pipelines are classified as untrusted sources until accepted.
- [ ] Protected variables are not exposed to pipelines failing to meet trust conditions.
- [ ] Protected variable behavior for MRs has been verified for the GitLab version in use.
- [ ] Protected runners do not accept jobs from untrusted branches/MRs.
- [ ] Untrusted and trusted runners have separate pools/tags, credentials, and networks.
- [ ] Production runners are not used for PR builds/tests.
- [ ] Deployments run only on protected branches/tags and protected environments.
- [ ] Artifacts from MRs are not executed in release jobs.
- [ ] Cache keys/namespaces are separated along trust boundaries.
- [ ] Registry, cloud, and deployment tokens have narrow scopes and appropriate lifetimes.
- [ ] Changes to `.gitlab-ci.yml` and release scripts are reviewed by code owners.

## 15. Incident Response When Secret Exposure Is Suspected

If an untrusted job is found to have accessed or potentially accessed a secret:

1. Stop or cancel related jobs if still running.
2. Revoke/rotate potentially exposed credentials; prioritize write-scoped tokens, cloud keys, and deploy credentials.
3. Inspect audit logs across SCM, cloud, registries, and target services for unusual activity.
4. Identify the runners, workspaces, artifacts, caches, and networks accessed by the job.
5. Purge caches or artifacts suspected of poisoning; do not feed them into trusted pipelines.
6. Inspect the relevant workflows, build scripts, dependencies, and commits.
7. Restore runners from clean images or recreate ephemeral runners.
8. Assess the blast radius and notify stakeholders per the organization's incident response process.
9. Fix trust policies, job permissions, and workflows before re-enabling privileged pipelines.

Do not merely delete logs or mask secret values and consider the incident closed. Credentials must be revoked and checked for unauthorized use.

## 16. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Granting secrets to all PRs to make builds easier | PR code can read and exfiltrate secrets | Secretless validation; use mirrors or narrow read-only credentials if needed |
| Trusting same-repo PRs more than fork PRs | Contributors can still modify scripts to gain privileges | Classify by permissions and execution source, not just repository ID |
| Using `pull_request_target` to check out/test PRs | Untrusted code runs with base repo tokens/secrets | Use `pull_request` for build/test; target handles only safe metadata |
| Masking secrets in logs and assuming safety | Processes can still read secrets | Do not pass secrets into untrusted processes |
| Running PRs on self-hosted runners with internal access | Can access host, network, and long-lived credentials | Dedicated ephemeral runners, sandboxing, and egress restrictions |
| Allowing PR jobs to write release caches | Cache poisoning injects untrusted content into privileged jobs | Separate cache namespaces and write permissions |
| Using PR artifacts for deployment | Artifacts may contain malicious code or wrong revisions | Rebuild from protected refs or strictly verify provenance |
| Granting OIDC to all jobs | Untrusted jobs can exchange tokens for credentials | Restrict `id-token` and trust claims |
| Relying on approvals instead of sandboxing | PR code can still execute in a privileged context | Separate workflows and do not run PR code in secret-bearing jobs |
| Checking only artifact names | Does not prove origin and integrity | Verify SHA, run ID, digest, and provenance |
| Letting runners persist workspaces across jobs | Code or credentials can survive into subsequent jobs | Use single-use runners and wipe state |

## 17. Key Terminology

| Term | Meaning |
|---|---|
| Trust boundary | Boundary separating execution/permission sources with different trust levels |
| Untrusted code | Unaccepted code, potentially supplied by contributors/forks |
| Protected branch/tag | Branch or tag with protection rules and restricted write permissions |
| Secret | Credential or sensitive data used for authentication/authorization |
| Least privilege | Granting only the minimum permissions necessary for a job |
| Secret masking | Hiding secret values in logs; does not stop processes from reading secrets |
| `pull_request` | GitHub Actions event commonly used to validate PRs in a restricted context |
| `pull_request_target` | Event running workflows in the target repository context; avoid executing PR code |
| Protected variable | CI variable provided only under GitLab protection conditions |
| Protected runner | Runner restricted to pipelines from protected refs per configuration |
| Ephemeral runner | Single-use runner/environment recreated after each job |
| Cache poisoning | Corrupting a cache to inject untrusted outputs or data into another job |
| Artifact provenance | Evidence of the source, workflow, and run that produced an artifact |
| OIDC | Mechanism issuing identity tokens to exchange for credentials under a trust policy |
| Protected environment | Environment requiring permissions/approvals before deployment |

Separating trusted branch secrets from untrusted code submissions is a design requirement, not just a log-masking option. Treat any PR code capable of modifying build scripts as capable of arbitrary execution; run it with least privilege on isolated runners without sensitive secrets. Reserve write tokens, OIDC credentials, and deployment rights for workflows running on accepted revisions with proper provenance and approvals. Simultaneously protect caches, artifacts, and runners so untrusted data cannot bypass boundaries. When permissions and data flows are cleanly separated, CI still provides early feedback to developers without turning PRs into an access path to organizational secrets.
