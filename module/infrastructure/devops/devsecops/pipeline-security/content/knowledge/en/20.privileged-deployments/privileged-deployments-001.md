# Separating Testing Flows from Flows Permitted to Affect Real Environments

In the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD pipelines must clearly distinguish source code testing jobs from jobs with permission to modify real environments. Pull requests, experimental branches, and code supplied by external contributors are untrusted inputs. They can run tests, builds, and scans in an isolated environment, but they must not use production credentials, access deployment runners, or modify infrastructure serving users.

Privileged deployment flows can create major impact: updating workloads, changing network configurations, running database migrations, publishing packages, modifying DNS, granting cloud permissions, or rotating secrets. If testing jobs and deployment jobs share tokens, runners, workspaces, or trigger mechanisms, a change in a pull request can turn into an execution path with production privileges.

Secure design requires separating boundaries by **code source, workflow definition, identity, runner, credential, artifact, and approval**. Testing flows only have the permissions needed to verify changes. Flows permitted to affect real environments only accept artifacts built and verified through a trusted process, check policy, require independent approval, and use short-lived credentials with narrow scope.

## 1. Defining What Constitutes Real-Environment Impact

Not only a `deploy` command is a privileged operation. Any action that can alter state outside the build workspace needs to be classified.

| Impact | Example | Permissions to control |
|---|---|---|
| Application release | Updating a deployment, service, function, or container image | Deploy permission scoped to the exact namespace/cluster/account |
| Infrastructure changes | Terraform apply, CloudFormation, changing network/IAM/resources | Resource management permission within approved scope |
| Database | Schema migration, data modification, creating users, or changing permissions | Dedicated credentials, approval, and backup/rollback plan |
| Software distribution | Publishing packages, images, charts, or release assets | Restricted registry/repository write permissions |
| Routing configuration | DNS, CDN, load balancer, traffic shifting | Permission to modify endpoints/traffic and audit logging |
| Secrets and identity | Issuing/rotating secrets, updating trust policies, service accounts | Identity and secret store administration permissions |
| Security controls | Changing firewalls, policies, admission rules, or audit configs | Security administration permissions with separate review |
| Operations | Restarting production, purging cache, running maintenance jobs | Operational permissions scoped by service and environment |

A job might not be named `deploy` and still have permission to publish packages, overwrite image tags, update secrets, or modify policies. Classify by the effects and credentials a job can use, not just by stage name.

## 2. Trust Model for CI/CD Flows

At least three trust zones should be defined:

1. **Untrusted validation:** checks pull requests/forks, experimental branches, and unreviewed code. Jobs only have the source read access needed, with no release credentials or write access to trusted caches/artifacts.
2. **Trusted build and verification:** runs from commits merged into a protected branch or verified release ref. Jobs produce artifacts, tests, scans, SBOMs, and provenance; write permissions are restricted to candidate stores.
3. **Privileged promotion/deployment:** receives verified artifacts by digest, enforces policy and approval, and then uses the environment-specific deployment identity. Jobs do not execute build scripts or deployment control code taken from pull requests.

```mermaid
flowchart TD
    A[Pull request / fork] --> B[Untrusted validation]
    B --> C{Tests and scans pass?}
    C -->|No| D[Return results to contributor]
    C -->|Yes| E[Review and merge into protected branch]
    E --> F[Trusted build]
    F --> G[Artifact + digest + provenance + SBOM]
    G --> H[Verify policy and release checks]
    H --> I{Eligible for release?}
    I -->|No| J[Hold / reject release]
    I -->|Yes| K[Independent approval]
    K --> L[Privileged deploy identity]
    L --> M[Production environment]
```

The critical boundary is that data can flow from a less trusted zone to a trusted zone after verification, but privileges must not flow backward. A pull request must not be able to grant itself production privileges by modifying workflows, creating an approval file, or writing a cache for a privileged job to restore.

## 3. Separating Testing Workflows and Deployment Workflows

Testing flows usually run frequently, on many branch types, and with code from many contributors. Deployment flows should have separate triggers, workflow definitions, permissions, and conditions.

| Attribute | Testing flow | Privileged deployment flow |
|---|---|---|
| Trigger source | Pull request, branch push, merge request | Protected branch/tag, release record, or controlled dispatch |
| Source | May be untrusted code | Reviewed and verified commit |
| Workflow | Validation workflow with minimal permissions | Protected deployment workflow with separate review |
| Runner | Ephemeral, isolated, no production access | Dedicated runner per environment/trust domain |
| Secret | No production secrets; if needed, short-lived test credentials only | Short-lived, narrowly scoped deploy credentials issued after approval |
| Permission | Read-only where possible | Only permissions required for the deployment operation |
| Artifact | Reports/test outputs and candidate artifacts | Accepts verified artifacts by digest |
| Approval | Code/merge review | Independent environment/release approval |
| Result | Quality and security evidence | Audited changes on real environments |

Splitting workflow files makes review and governance easier, but having two different files alone does not create a security boundary. Triggers, token permissions, runners, environments, secret access, reusable workflows, and artifact handoffs must all be checked.

### Do Not Let Pull Requests Control High-Privilege Jobs

Do not run workflows from pull request content in a context with write tokens, production secrets, or deployment runners. Exercise particular caution with triggers that allow trusted workflows to run upon events from pull requests, such as workflows receiving completion events from another workflow. If a privileged job checks out a branch/commit controlled by a contributor or executes a script from an untrusted job's artifact, the boundary has been broken.

## 4. Testing Flow Permissions Must Be Minimal

Testing flows should operate safely even if a contributor can modify every file in a pull request. That means the workflow must assume scripts, build hooks, test helpers, and dependency lifecycle scripts can execute arbitrary commands inside the runner.

Required controls:

- Grant only necessary repository or package read permissions.
- Do not grant write tokens, release creation, package publishing, or environment modification permissions.
- Do not inject production secrets, cloud admin keys, signing keys, or deploy tokens.
- Do not mount the Docker socket, Kubernetes config, cloud metadata credentials, or sensitive host directories into untrusted jobs.
- Use ephemeral runners; each job has its own filesystem and process boundary.
- Restrict outbound network and access to internal services.
- Separate cache namespaces and artifact storage by trust domain.
- Limit time, CPU, memory, and process creation to reduce the impact of malicious jobs.
- Do not allow test jobs to update trusted baselines, exceptions, release statuses, or policies.

If tests need to access services, use a dedicated test environment with synthetic data and credentials scoped only to test resources. Do not use a production database or production identity to make tests "realistic."

## 5. Protecting Triggers and Startup Events

Triggers determine which code runs in which context. Maintain an allowlist of permitted triggers per workflow and validate event data before granting privileges.

Principles:

- Pull requests from forks run in a context with no production secrets and low-privilege tokens.
- Pushes to a protected branch can trigger a trusted build after branch protection/review requirements are satisfied.
- Release tags must be protected and verified for commit ancestry; a tag name alone does not prove origin.
- Workflow dispatch may only run from a reviewed workflow definition, with actor/role and inputs validated.
- Scheduled workflows use dedicated identities and do not accept arbitrary input from untrusted branches.
- Called/reusable workflows must pin revisions and restrict allowed callers.
- Event payloads must not be treated as authoritative; verify repository ID, source SHA, ref, actor, workflow revision, and run ID.

### Be Careful with Workflows Receiving Results from Other Workflows

A deployment workflow may be triggered after a testing workflow finishes. Verify that the source workflow is the exact trusted workflow, that the run belongs to an allowed repository/branch/ref, that the conclusion is success, and that artifacts are fetched by specific run ID. Do not check only the workflow name or success status. Never download a pull request artifact and execute scripts contained in it with production privileges.

### Do Not Use Branch Names as the Sole Boundary

Branch names can be changed or pointed to different commits over time. Release decisions must record the commit SHA, workflow SHA, and artifact digest. For tags, enable tag protection, verify the tag points to a reviewed commit, and record the immutable artifact digest.

## 6. Separating Token Permissions and Secrets by Stage

CI platform tokens are often issued automatically. Broad default permissions can allow testing jobs to read or write more resources than needed.

Design guidelines:

- Set default workflow permissions to read-only or lowest privilege.
- Elevate permissions only in jobs that need specific operations, not across the entire workflow.
- Use workload identity federation/OIDC and short-lived credentials instead of long-lived access keys.
- Bind trust policies to repository, branch/tag, workflow identity, environment, and audience.
- Separate pull credentials, publish credentials, signing identities, and deployment identities.
- Do not share the same service account between staging and production.
- Do not grant secret manager access to a job before approval.
- Avoid passing tokens through outputs, caches, artifacts, or command lines whenever possible.

A token that only reads a package registry should not simultaneously have publish permissions. Staging credentials should not access production. A builder's signing identity should not have permission to modify clusters. Separating permissions limits blast radius if one stage is compromised.

## 7. Artifacts as the Handoff Boundary Between Build and Deploy

Deployment flows should consume artifacts created in trusted builds and identified by digest. Do not rebuild source in a production job just to produce the "latest" artifact, because a new build could resolve different dependencies, use a different workflow, or run on a different runner.

Before promoting an artifact, verify:

- The artifact was built from a reviewed repository and commit.
- Build workflows and reusable workflow revisions are on the allowlist.
- The builder identity is trusted and provenance/attestation is valid.
- The subject digest in the attestation matches the artifact being consumed.
- Dependencies/materials and base images comply with policy.
- Tests, SAST, SCA, secret scans, image scans, and SBOMs are bound to the exact source/artifact.
- The artifact comes from a specific verified run; do not fetch by filename or mutable tag.
- The artifact was not modified after signing/scanning.

Deploy jobs should only receive the artifact, digest, release metadata, and controlled deployment parameters. Do not accept the entire workspace from a testing job and run a `deploy.sh` supplied by a pull request.

### Promote the Same Digest

If an artifact must move through staging and then production, promote the same digest. If rebuilding or repackaging changes the digest, treat it as a new artifact, generate provenance, and re-run appropriate gates. Copying images between registries must verify the digest after copy. Do not deploy using the `latest` tag or any tag that can be overwritten.

## 8. Deployment Workflows Must Not Execute Control Code from Pull Requests

A job with production privileges can still be dangerous even without checking out a pull request if it executes scripts, actions, plugins, or configurations generated by a pull request.

Avoid:

- Checking out the head SHA of a pull request in a job with deploy credentials.
- Running `./scripts/deploy.sh` from an artifact/workspace created by an untrusted job.
- Running package lifecycle hooks or plugins from the repository in a context with production privileges.
- Restoring caches written by a PR into directories containing executables or deploy configurations.
- Using actions/reusable workflows from mutable branches/tags.
- Accepting manifests, Terraform plans, or Helm charts that have not been policy-checked.
- Using event inputs to assemble shell commands or arbitrarily select clusters/accounts/namespaces.

Instead, keep the deployment toolchain inside a pinned, reviewed runner image or action. The job receives verified declarative data, validates schemas and policies, and invokes trusted tools to deploy the exact artifact digest to the exact environment.

### Manifests Are Also Impactful Inputs

Kubernetes YAML, Helm charts, Terraform plans, and deployment manifests can request privileged containers, hostPath mounts, IAM roles, or network changes. They are not "just data" if the deployment engine will execute them. Validate them against policy, review privileged changes, and restrict namespaces/accounts. If a chart contains hooks or plugins, evaluate them as executable code.

## 9. Independent Approval for Production

Approval must come from a person or system with authority independent of the change author and must not be automatically satisfiable by an untrusted workflow itself.

A strong approval should specify:

- Specific release ID, source commit SHA, and artifact digest.
- Target environment and scope of change.
- Security gate results, provenance, SBOM, and scans.
- An approver with an appropriate role, distinct from the initiator when required by policy.
- Approval timestamp, reason, and expiration conditions.
- Whether additional approvals are needed for migrations, infrastructure, or data changes.

Do not treat an `approved` comment, a contributor-applied label, or a boolean in an artifact file as an approval. Use environment protection, change management, or a release approval system with audit logging and access control.

### Binding Approval to Digest

If an approver accepts artifact digest A but the pipeline later changes an image tag to point to digest B, approval A no longer applies. Approvals must reference immutable artifacts and deployment parameters; changing the digest, environment, or scope requires re-evaluation/re-approval.

## 10. Isolating Testing Runners and Deployment Runners

Runners are part of the trust boundary. If PR jobs and production jobs run on the same host, same account, or same persistent workspace, data and processes from a prior job can affect subsequent jobs.

### Testing Runners

- Prefer ephemeral VM/container runners for pull requests.
- Do not attach production network routes, cloud identities, or privileged sockets.
- Do not share persistent workspaces across different repositories or contributors.
- Restrict outbound network access to internal services and metadata endpoints.
- Destroy the runner after the job when processing untrusted code.

### Deployment Runners

- Run on a dedicated, managed, and hardened pool.
- Accept jobs only from permitted workflows/refs/environments.
- Use per-environment dedicated identities with least privilege.
- Do not run repository build/test code in the same job that holds production credentials.
- Disable interactive login, restrict inbound/outbound traffic, and record audit logs.
- Update runner images/toolchains through a tested process.
- Wipe workspaces, processes, and temporary credentials after deploy; use ephemeral runners where appropriate.

Merely setting a `production` label or runner tag does not create security if workflows are unprotected. Any workflow allowed to select that runner can request execution on it. Control workflow modification permissions, runner invocation permissions, and job trust conditions.

## 11. Boundaries Between Test, Staging, and Production Environments

Each environment should have its own account/project, namespace, secret store, service identity, and network boundary. Never share credentials that can access multiple environments.

| Component | Test | Staging | Production |
|---|---|---|---|
| Cloud account/project | Dedicated or sandbox | Dedicated | Dedicated, strictly controlled |
| Cluster/namespace | Ephemeral or test namespace | Staging namespace | Production namespace/account |
| Credential | Test-only, short-lived | Staging deploy | Production deploy, issued after approval |
| Data | Synthetic/masked | Synthetic or approved data | Real data under access policy |
| Network | Isolated | Restricted to required services | Private paths and strict policies |
| Runner | Ephemeral untrusted | Trusted staging runner | Dedicated privileged runner |
| Approval | Review/merge | Can be automated per policy | Independent approval/change record |

Staging is not automatically a high-trust zone. If staging holds sensitive data, connects to production, or has write access to release registries, protect it accordingly. Do not allow test jobs to use staging as a bridge to production.

## 12. GitHub Actions Example: Validation Without Deploy Privileges

Testing workflows for pull requests should only grant source read permissions. Example:

```yaml
name: pull-request-validation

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
      - uses: actions/checkout@<FULL_CHECKOUT_COMMIT_SHA>
      - name: Run tests
        run: ./ci/test.sh
      - name: Run source scans
        run: ./ci/scan-source.sh
```

The action SHA is a placeholder to be replaced with a full reviewed commit SHA. Scripts in a pull request are treated as untrusted code; the runner must be ephemeral and have no production secrets, deploy identities, Docker sockets, or cloud permissions. If tests require credentials, use separately provisioned test-only credentials with no write access to real environments.

## 13. GitHub Actions Example: Deploying from a Verified Artifact

Production flows should be triggered from a protected release workflow or controlled dispatch on a reviewed workflow definition. The following example illustrates job structure; attestation verification actions and deploy tools must be selected, pinned, and configured for the actual system.

```yaml
name: production-promotion

on:
  workflow_dispatch:
    inputs:
      image_digest:
        description: Immutable image digest approved for production
        required: true
        type: string

permissions:
  contents: read

jobs:
  deploy-production:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, production-deploy-ephemeral]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Validate immutable digest input
        env:
          IMAGE_DIGEST: ${{ inputs.image_digest }}
        run: |
          set -euo pipefail
          [[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]

      - name: Verify provenance and release policy
        uses: acme/verify-release@<FULL_VERIFIER_COMMIT_SHA>
        with:
          image: registry.example.internal/payments/api@${{ inputs.image_digest }}
          policy: production

      - name: Deploy approved digest
        uses: acme/deploy-digest@<FULL_DEPLOY_COMMIT_SHA>
        with:
          environment: production
          image: registry.example.internal/payments/api@${{ inputs.image_digest }}
```

The example requires replacing action placeholders with reviewed and verified revisions. The `production` environment must enable required reviewers, branch/tag restrictions, and appropriate protection rules. `id-token: write` resides only in the deploy job to obtain a short-lived identity; cloud trust policies must bind issuer, repository, workflow, ref, and environment. Runner labels must point to a protected ephemeral pool, not shared runners.

The job does not check out source or run deploy scripts from the repository. The verifier must validate the attestation signer, builder, source commit, workflow revision, subject digest, and security gate evidence. The deploy tool must use credentials scoped to the exact target and deploy only the verified digest. If policy or artifact changes after approval, require a new approval.

### Notes on Dispatch Inputs

`workflow_dispatch` does not inherently guarantee the caller has release authority. Restrict who can run the workflow, allow only protected refs, and validate release records. Validating digest format only prevents malformed syntax; the verifier must still verify the image exists, matches the digest, has valid provenance, and is approved. Do not concatenate inputs into shell commands or use them to arbitrarily select accounts/clusters.

## 14. Triggers Prone to Privilege Leakage

Certain workflow patterns can accidentally run untrusted code in a privileged context:

| Pattern | Risk | Control |
|---|---|---|
| `pull_request_target` checking out PR head | Workflow runs with base repository's privilege context while executing PR code | Do not check out/execute PR code; use only for safe metadata with minimal permissions |
| `workflow_run` downloading PR artifacts | Artifacts may contain malicious scripts, binaries, or manifests | Verify run/ref/repository; treat artifacts as untrusted; do not execute contents |
| Reusable workflow from mutable branch | Callers may receive altered logic | Pin SHA and restrict callers/refs |
| `issue_comment` or `repository_dispatch` | User input can trigger unintended commands/targets | Verify actor, permissions, allowlist, and input data |
| Unprotected release tags | Users able to create/move tags can trigger deployments | Protected tags, commit ancestry, and approval |
| Shared self-hosted runners | PR jobs may leave processes/files affecting privileged jobs | Dedicated pools, ephemeral runners, and strict runner admin permissions |

If a workflow needs to read pull request metadata in a trusted context, do not bring PR code or artifacts into high-privilege steps. Separate jobs with read-only metadata access from jobs running untrusted code, and do not pass tokens from the first job to subsequent ones.

## 15. GitLab CI Example: Protected Environments and Dedicated Runners

GitLab supports protected branches, protected environments, deployment approvals, and protected runners depending on version/tier. Specific configurations must be verified against the instance in use.

Structural example:

```yaml
stages:
  - test
  - build
  - deploy

test_untrusted:
  stage: test
  tags: [ephemeral-untrusted]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - ./ci/test.sh
    - ./ci/scan-source.sh

build_release:
  stage: build
  tags: [trusted-build]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
  script:
    - ./ci/build-release.sh
    - ./ci/create-provenance.sh
  artifacts:
    paths:
      - release-metadata.json
    expire_in: 7 days

deploy_production:
  stage: deploy
  tags: [production-deploy-ephemeral]
  needs:
    - job: build_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
      when: manual
    - when: never
  environment:
    name: production
  script:
    - /opt/trusted-deploy/bin/verify-and-deploy release-metadata.json
```

This is an illustrative skeleton. Protected environments and deployment approvals must be configured at the GitLab level; `when: manual` alone is not an independent approval. Here `needs` only pulls metadata from the `build_release` job running on the protected default branch; it does not pull artifacts from merge request pipelines. `release-metadata.json` must have its signature/digest verified and must not contain scripts to be executed. In real deployments, the deploy job must verify the artifact's run/ref/source, validate provenance, and obtain OIDC/short-lived credentials under trust policy. Never use artifact downloads to accidentally bring a merge request workspace onto a production runner.

### Runner Permissions and CI Job Tokens

Protected runners should only accept jobs from protected refs and authorized projects/groups. Restrict `CI_JOB_TOKEN` permissions, inbound job token allowlists, and package/registry access. Never allow merge request pipelines to write caches or artifacts that protected deployment pipelines will trust. Runner tags are a runner selection mechanism; combine them with runner protection and `.gitlab-ci.yml` modification permissions.

## 16. Jenkins: Separating Folders, Agents, and Credential Domains

In Jenkins, a credential bound to a broad folder or domain can be used by multiple pipelines. Shared libraries or Jenkinsfiles are also modifiable code.

Recommendations:

- Separate jobs/folders for PR validation and release/deployment.
- Do not bind production credentials in folders/jobs running contributor-controlled branches.
- Use separate ephemeral agents for untrusted builds and production deploys.
- Restrict job configure/build permissions and credential administration permissions.
- Pin shared libraries to reviewed revisions; do not pull libraries from mutable branches.
- Separate deploy pipelines from Jenkinsfiles in pull requests; use independently managed pipeline definitions.
- Use input/approval steps with ACLs and audit logging, binding approval to the release digest.
- Transfer artifacts/metadata only through an access-controlled artifact repository; do not share workspaces.

Declarative pipeline example illustrating the boundary:

```groovy
pipeline {
  agent none
  stages {
    stage('Validate') {
      agent { label 'ephemeral-untrusted' }
      steps {
        checkout scm
        sh './ci/test.sh'
        sh './ci/scan-source.sh'
      }
    }
    stage('Production approval') {
      agent none
      steps {
        input message: 'Approve the verified release digest?',
              submitter: 'release-approvers'
      }
    }
    stage('Deploy') {
      agent { label 'production-deploy-ephemeral' }
      steps {
        sh '/opt/trusted-deploy/bin/verify-and-deploy --release-id "$RELEASE_ID"'
      }
    }
  }
}
```

The example requires placing the pipeline definition in a protected job/folder, rather than taking the Jenkinsfile directly from a PR as a privileged workflow. `RELEASE_ID` must come from a verified release record; do not accept arbitrary values from the workspace. Jenkins `input` must configure submitter permissions, timeouts, and audit logging; approval must be bound to digest and environment. Production credentials may only be bound in the deploy stage and must be revoked immediately after use.

## 17. Controlling OIDC and Workload Identity

OIDC issues short-lived credentials to jobs without storing long-lived cloud keys in CI secrets. However, if trust policies are overly broad, any workflow in the repository can obtain those credentials.

Constrain trust policies using appropriate claims:

- Issuer matching the CI platform.
- Audience matching the cloud/service provider.
- Exact repository/project ID, not just mutable repository name.
- Controlled protected branch or release tag.
- Workflow identity/path and revision if supported by the platform.
- Environment claim matching `production` and having passed protection rules.
- Actor/subject or deployment context per organizational policy.
- Short token lifetime and narrow resource scope.

Do not check only `repository` or `branch` claims if other workflows in the same repository can modify or invoke the identity. Binding workflow/environment claims and protecting workflow files are critical. Use separate cloud roles for staging and production; do not reuse a single role with account-wide permissions.

### Do Not Let Test Jobs Obtain Production OIDC Tokens

Testing jobs should not have `id-token: write` if unnecessary. If tests need workload identity, issue a test-only identity, separate audience, and separate role. Never let test jobs use production OIDC just because tokens are short-lived; short-lived tokens can still be abused during their validity window.

## 18. Database Migrations and Data Changes

Database migrations can be harder to roll back than application deployments. Treat them as a distinct privileged operation, not bundled into test jobs or run automatically when pull requests open.

Controls:

- Review migrations as code capable of altering schema and data.
- Test migrations on test/staging databases with representative yet sanitized data.
- Evaluate locks, execution time, backward compatibility, and rollback feasibility.
- Use dedicated migration credentials with only required permissions on the target database/schema.
- Require separate production approval if a migration has major impact or cannot be rolled back.
- Have a backup/restore point and recovery plan before running.
- Record migration ID, source commit, artifact digest, target database, and result.
- Do not download production dumps onto testing runners.

Prefer expand-and-contract: add compatible structures, deploy an application able to read/write the transitional schema, migrate data, and then remove old structures in a separate release. Do not run migration scripts from PRs in jobs with production privileges; use reviewed migration packages and trusted runners/tooling.

## 19. Privileged Infrastructure and Configuration Changes

Terraform plans, Kubernetes manifests, Helm charts, IAM policies, and network rules can all alter permissions or expand the attack surface.

- Run `plan` on reviewed source using a read identity or appropriate plan permissions.
- Store the plan with source SHA, provider lockfile, module versions, and target environment.
- Scan IaC and policies before approval.
- Do not apply plans uploaded by pull requests without verifying source, backend state, and plan provenance.
- Bind approval to plan digest, account/workspace, and target environment.
- Run apply using a dedicated, scope-limited identity; do not use the plan job's credentials.
- Revalidate drift/state before apply if the plan has aged.
- Audit resource changes, actor, run ID, and result.

A plan file may contain sensitive values. Protect access/retention and do not print it into public logs. If a plan is regenerated after approval, the digest changes and requires re-review.

## 20. Rollback, Canary, and Progressive Delivery

Safe deployment does not stop at pre-deploy approval. Limit blast radius and define stop conditions.

- Use canary or staged rollouts for high-risk changes.
- Check health and security/runtime signals before expanding traffic.
- Automatically halt when error rate, latency, or security alerts exceed thresholds.
- Roll back to a known, stored artifact digest; do not use mutable tags.
- Ensure database migrations have a backward-compatibility plan; application rollback does not necessarily revert schema changes.
- Separate rollback permissions from policy modification or credential issuance permissions where possible.
- Record who triggered the rollback, reason, before/after digests, and outcome.

Rollback is also a privileged operation. Do not let pull requests or untrusted jobs invoke production rollback endpoints. If emergency automation is needed, constrain actor, service, release, and audit logging.

## 21. Break-Glass Procedures

Sometimes production needs an emergency fix when normal workflows cannot meet time constraints. Break-glass should never become a permanent shortcut.

An appropriate procedure requires:

- Clear activation criteria, such as an incident of a defined severity level.
- Distinct requester and approver roles, potentially dual-party if required by policy.
- Temporary, narrowly scoped, short-lived, logged credentials.
- Recorded artifact/source/digest and executed commands.
- Not bypassing digest/provenance verification or minimum required controls unless the incident commander explicitly approves the risk.
- Credential revocation, session closure, and permission checks upon completion.
- Post-incident review recording reasons for gate bypass, impact, and remediation actions.

Do not store break-glass passwords in long-lived CI variables. Do not let any maintainer self-grant production privileges via an input or label.

## 22. Audit Trail and Traceability

To investigate a production change, you must be able to link source, workflow, builder, artifact, approval, identity, and deployment.

Audit records should include:

- Repository/project ID, source commit SHA, ref, and workflow definition revision.
- Trigger event, actor, run ID, caller workflow, and reusable workflow revision.
- Runner identity/image, trust domain, and job permissions.
- Artifact digest, provenance/attestation reference, SBOM, and scan results.
- Policy version, gate decisions, and exception/approval IDs.
- Target environment/account/cluster/namespace/resource.
- Deployment identity, OIDC issuer/subject/audience, and role assumed.
- Credential issuance/revocation timestamps, without storing token values.
- Deployment operations, resource changes, result, health checks, and rollback.
- Approver, initiator, and override justification if any.

Logs must be protected from unauthorized modification/deletion and retained per policy. Do not log secrets, tokens, private keys, or production data contents. Audit logs must enable answering which artifact is running, who authorized it, which workflow executed it, and based on what evidence.

## 23. Testing Privileged Boundaries

Do not test only the happy-path deploy flow. Prove that untrusted jobs cannot gain privileges or influence privileged flows.

| Test scenario | Expected result |
|---|---|
| Pull request from fork attempts to read production secrets | Secrets are not issued to the job |
| Pull request modifies workflow to request write token | Minimal permissions and policy/review prevent privilege escalation |
| PR writes cache with a fake executable | Deploy job does not restore/execute untrusted cache |
| PR produces an artifact containing a deploy script | Deploy job does not execute that script |
| Workflow from unprotected branch calls production runner | Rejected |
| Reusable workflow has branch/tag changed | SHA pinning and review detect the change |
| Artifact digest differs from provenance subject | Verifier rejects |
| Signer/issuer not in trust policy | Verifier rejects |
| Approval is for digest A but input is digest B | Deploy is blocked |
| OIDC token from test job requests production role | Trust policy denies |
| Workflow dispatch from unauthorized actor | Does not spawn a privileged deployment job |
| Staging credential used for production | Resource policy denies |
| Migration plan changes after approval | Requires a new plan and re-approval |
| Runner retains files/processes after job | Cleanup or destroy runner before reuse |
| Deploy tool receives target outside allowlist | Validation/policy rejects |

### Negative Permission Testing

Verify effective permissions with controlled read/write operations in a sandbox: confirm the test identity cannot write to the release registry, modify production resources, read production secrets, or call the deploy API. Check both token claims and cloud-side resource permissions; a job not declaring a secret does not prove it cannot retrieve credentials via metadata or the runner host.

### Workflow Supply Chain Testing

- Change an action/reusable workflow revision and confirm mandatory review/pinning.
- Submit a workflow file changing permissions in a PR and confirm protected review applies.
- Attempt to use an artifact from another run or repository; the verifier must reject it.
- Attempt to swap an image tag after approval; deployment still uses the approved digest.
- Verify caches, workspaces, and artifacts cannot bridge untrusted to privileged flows.

## 24. Responding When Boundaries Are Breached

If an untrusted job has accessed credentials or deployment runners, treat it as a potential compromise incident.

1. Stop the workflow and disable the associated trigger path.
2. Revoke tokens, OIDC sessions, cloud role sessions, registry credentials, and potentially exposed secrets.
3. Isolate/destroy involved runners, VMs, workspaces, volumes, and caches.
4. Identify affected source SHA, workflow revision, run ID, artifact digest, and target resources.
5. Inspect cloud audit logs, registry logs, deployment events, secret accesses, and network telemetry.
6. Assess published/deployed artifacts; quarantine or roll back if needed.
7. Rebuild runners from trusted images and rebuild artifacts on a trusted workflow.
8. Harden trigger/permission/runner/identity policies and add tests to prevent recurrence.
9. Record incident timeline, decisions, credential rotations, and remediation owners.

Do not simply delete secret files or caches and carry on. If credentials could have been read, rotate/revoke them; if a runner could have been controlled, provision a clean runner rather than trusting cleanup.

## 25. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Sharing PR and production deploy workflows | Unreviewed code can run with high privileges | Separate workflows, triggers, and permissions |
| Providing production secrets to test jobs | Test/dependency scripts can exfiltrate credentials | Do not provide secrets; use test-only identities |
| Separating runners by label only | Untrusted workflows can still select the runner | Runner protection, dedicated pools, and workflow allowlists |
| Deploy scripts from PR checkout | Contributors control commands with production privileges | Use pinned, independently managed deploy toolchains |
| Deploying by mutable tags | Tags can point to unapproved artifacts | Verify and deploy by digest |
| Rebuilding inside production jobs | Artifact may differ from scanned/approved artifact | Promote the same verified artifact |
| Binding approval only to release name | Artifact can change after approval | Bind approval to digest and target |
| Sharing cloud roles between staging/prod | Staging credentials can impact production | Separate identities/accounts/roles |
| Trusting OIDC by repository only | Unrelated workflows can assume the role | Bind workflow/ref/environment/audience |
| Downloading and running PR workflow artifacts | Artifacts may contain malware | Treat artifacts as untrusted; verify and do not execute scripts |
| Shared caches/workspaces | Stale data or processes cross boundaries | Ephemeral runners and separate cache namespaces |
| Treating manual jobs as approvals | Insufficiently privileged actors can trigger them | Protected environments/release approvals with ACLs |
| Running migrations alongside tests | Test jobs could modify real data | Separate migration workflows and credentials |
| Unaudited break-glass | Shortcuts become permanent privileges | Short-lived credentials and post-incident review |

## 26. Checklist for Designing Testing and Deployment Flows

- [ ] Classify all operations capable of altering environments, data, registries, or identities.
- [ ] PR/fork flows have no production secrets, write tokens, or deploy permissions.
- [ ] Testing workflows and deployment workflows have separate triggers, definitions, and permissions.
- [ ] Workflow definitions, actions, and reusable workflows are reviewed/revision-pinned.
- [ ] Branches/tags/release refs are protected and tied to commit SHAs.
- [ ] Untrusted and privileged runners belong to separate pools/trust domains; prefer ephemeral.
- [ ] Do not share workspaces, Docker sockets, cloud metadata credentials, or caches across trust domains.
- [ ] Trusted builds generate artifacts, digests, provenance, SBOMs, and scan evidence.
- [ ] Deploy jobs verify signer, builder, source, workflow, digest, and policy.
- [ ] Deploy jobs do not check out or execute scripts from pull requests.
- [ ] Production approvals are independent and bound to artifact digest and target environment.
- [ ] OIDC trust policies bind repository/project, workflow, ref, environment, and audience.
- [ ] Staging/production credentials are separate, short-lived, and narrowly scoped.
- [ ] Manifests, Helm charts, Terraform plans, and migrations are inspected as impactful inputs.
- [ ] Deploys and rollbacks use immutable digests, with health checks and audit logs.
- [ ] Break-glass has defined criteria, approvers, expiry, rotation, and post-incident review.
- [ ] Tests prove PRs cannot obtain privileged credentials, artifacts, or runners.
- [ ] Audit trails link source SHA, workflow, artifact digest, approval, identity, and deployment.

## 27. Self-Assessment Questions

1. Can a pull request from a fork read secrets, obtain OIDC tokens, or select production runners?
2. Which workflows have permission to publish artifacts and which have permission to deploy? Who can modify those workflows?
3. Do deploy jobs execute scripts, actions, plugins, or manifests controlled by pull requests?
4. By which digest are artifacts transferred from build to deploy, and where is provenance verified?
5. Is production approval bound to a specific artifact digest, source SHA, and environment?
6. Do staging and production use separate accounts, runners, service identities, and secret stores?
7. Do OIDC trust policies restrict workflow/ref/environment, or only the repository?
8. Can caches, workspaces, or artifacts from untrusted jobs be restored and executed by privileged jobs?
9. Do database migrations and Terraform applies have separate approval, identity, and rollback procedures?
10. If a production runner is compromised, can the organization revoke credentials, identify impacted artifacts/resources, and provision clean runners?

Separating testing flows from flows permitted to affect real environments limits the privileges of untrusted code and establishes a verifiable release path. When source, workflow, runner, identity, artifact, and approval are bound together, the pipeline can verify a specific release before granting permission to change production and retain complete evidence for every deployment.
