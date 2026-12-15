# Pipeline Permission: Designing Secure Permissions for CI/CD Pipelines

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a CI/CD pipeline is a **privileged principal** that can read source code, retrieve secrets, produce artifacts, and modify production environments.
2. Model pipeline permissions in terms of **subject, action, resource, and context**, separating the identities of the triggering actor, workflow, runner, and workload.
3. Design least-privilege permissions per stage, job, repository, branch, artifact, and environment; apply approval and separation of duties for sensitive operations.
4. Protect pipelines against untrusted pull requests, secret exfiltration, shared runners, long-lived tokens, and artifact substitution.
5. Test pipeline permissions, verify OIDC identity, artifact provenance, deployment gates, and audit trails.

## 1. Why Do Pipelines Need Authorization?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authentication verifies identity; authorization decides which `subject` can perform which `action` on which `resource` in which `context`. This principle applies to **machines and workloads**, not just users.

A CI/CD pipeline can perform many high-impact actions:

- Read source code, commit history, package registries, and build configurations.
- Retrieve secrets, sign artifacts, build container images, and publish packages.
- Modify infrastructure, run migrations, update deployments, or restart services.
- Grant permissions to service accounts, modify policies, and update environment configurations.
- Call cloud systems, Kubernetes, databases, artifact registries, and third-party systems.

If a pipeline has a single full-privilege credential, every workflow, branch, dependency, or person who can modify the pipeline definition can become a path to that privilege. Therefore, a pipeline must be treated as a **principal with its own identity and permission scope** that can be granted, restricted, revoked, and audited.

**Example:** A pull request that only modifies a README triggers tests. If the test job has access to production secrets and deployment permissions, a trivial content change can still cause the pipeline to leak secrets or call production APIs. The flaw lies in granting broad permissions to an untrusted context.

| Component | Authorization Question |
|---|---|
| Triggering actor | Who is allowed to run a workflow, approve, or rerun a job? |
| Workflow/job | Which workflow is permitted to read secrets, sign artifacts, or deploy? |
| Runner | Which network, filesystem, Docker socket, and credentials can the execution host access? |
| Source revision | Which branch/tag/commit is trusted for sensitive actions? |
| Artifact | Which artifact is allowed to be promoted, signed, and deployed? |
| Environment | Which job is permitted to modify staging, production, or a database? |
| Cloud/service identity | Which role or token is the workload allowed to assume or obtain for a given resource? |
| Approval | Who has the authority to approve, and are they independent from the author of the change? |

**Pipeline permission** is not a single on/off toggle. It is a set of policies binding identity, action, resource, code source, time, environment, and evidence.

## 2. Modeling Subject, Action, Resource, and Context in CI/CD

A pipeline decision can be represented as follows:

```text
Subject:
  workflow identity + job identity + triggering actor
  repository/project + runner/workload identity

Action:
  source.read, package.publish, artifact.sign
  secret.read, cloud.assume-role, environment.deploy
  database.migrate, policy.change

Resource:
  repository, branch, package, artifact digest
  secret name, cloud account/role, cluster, namespace
  environment, database, production service

Context:
  event type, source branch/tag, commit SHA
  workflow revision, approval state, environment
  runner trust level, artifact provenance, time/risk signals
```

You should not rely solely on `repository=trusted` to grant production permissions. The same repository can have pull requests from forks, unprotected branches, workflows modified by unauthorized users, or compromised dependencies. Context must distinguish **the event source and execution revision**.

### Pipeline Identity Is Not Identical to the Triggering Actor

A pipeline can have multiple identities:

- **Triggering actor:** the person or system that initiated the workflow.
- **Workflow identity:** the workflow definition and revision being executed.
- **Job identity:** the permissions granted to each individual job.
- **Runner identity:** the execution machine/agent, with its host and network access permissions.
- **Workload identity:** the identity used when calling a cloud provider, cluster, registry, or service.

The triggering actor being an admin does not mean every job they trigger should receive full privileges. Conversely, a deploy job using a workload identity may be permitted to deploy a signed artifact even if the initiator has no direct cloud credentials, provided the policy clearly defines the approval and artifact source.

```mermaid
flowchart TD
  A["Actor / trigger event"] --> B["Workflow revision"]
  B --> C["Job identity + scoped permissions"]
  C --> D["Isolated runner"]
  D --> E["Build / test / package"]
  E --> F["Immutable artifact + provenance"]
  F --> G["Deployment gate / approval"]
  G --> H["Short-lived workload identity"]
  H --> I["Target environment / cluster"]
  J["Policy + branch + event + approval context"] --> C
  J --> G
  J --> H
  C --> K["Audit and token issuance logs"]
  H --> K
```

The diagram shows that permissions must be evaluated at **multiple boundaries**: when launching the job, when retrieving secrets, when producing artifacts, and when deploying. Protecting only the final deploy step does not prevent secrets from being stolen during the build step.

## 3. Least Privilege by Stage and Job

Do not grant a single broad credential to the entire pipeline when jobs have different responsibilities. Separate build, test, publish, sign, and deploy so that each job only receives the permissions it needs for the duration it needs them.

| Stage/job | Permissions That May Be Needed | Permissions Typically Not Needed |
|---|---|---|
| Lint / unit test | Read source, read appropriate dependency cache | Production secrets, deploy permissions |
| Integration test | Read source, access test services and test data | Cloud admin, production database |
| Build image | Read source/dependencies, write artifact to build namespace | Write production packages or change policies |
| Publish package | Write to specific package/repository using short-lived credential | Read production environment secrets |
| Sign / attest | Sign specific artifact using controlled signing identity | Permission to modify source or write arbitrarily to production |
| Deploy staging | Read verified artifact, deploy to staging | Deploy production, change IAM |
| Deploy production | Promote approved artifact digest, permission to deploy to specific environment | Rebuild arbitrary source, read all secrets |
| Database migration | Run reviewed migration on target DB | Full DBA account shared across all jobs |

### Separating Permissions per Job

A workflow typically has multiple jobs running independently or in parallel. If permissions are declared at the workflow level, a test job might accidentally inherit package write permissions or obtain the OIDC token of a deploy job. Prioritize:

1. Setting default permissions to **read-only or no write permissions**.
2. Granting additional permissions only in the specific job that truly needs them.
3. Enabling OIDC token issuance permissions only in the job that needs to assume a workload identity.
4. Never passing secrets through outputs, artifacts, caches, or logs of lower-trust jobs.
5. Never sharing runners/credentials between jobs processing untrusted code and jobs with production privileges.

Illustrative configuration example using GitHub Actions workflow syntax:

```yaml
name: build-and-deploy

on:
  pull_request:
  push:
    branches: [main]

# Default permissions are deliberately narrow.
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npm test

  deploy-production:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [test]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/deploy-by-verified-digest.sh
```

This is an example to illustrate **per-job authorization**, not a complete production workflow. The deploy job must also verify artifact digest/provenance, configure environment protection/approval, and use an OIDC trust policy bound to the right repository, workflow, ref, and environment. Granting `id-token: write` only allows the job to request an OIDC token; it **does not automatically** decide which cloud resources the job can access. Cloud IAM must validate the issuer, audience, and appropriate claims.

### Source Write Permission and Deploy Permission Are Different Permissions

Someone who has permission to merge code is not necessarily permitted to deploy to production. Someone who has permission to approve deployments should also not modify an already built artifact. Separate:

- `source.merge`: modify source code on a protected branch.
- `pipeline.run`: trigger a pipeline within an allowed scope.
- `artifact.publish`: write an artifact to a registry.
- `artifact.sign`: sign a verified artifact.
- `deployment.approve`: approve a change for an environment.
- `environment.deploy`: execute deployment of an accepted artifact.

This separation limits the ability of a single compromised account to modify code, approve, deploy, and erase evidence.

## 4. Pull Requests and Untrusted Source

One of the biggest risks in CI/CD is **running code controlled by external parties or untrusted branches inside a job that has secrets or write permissions**. Test runners routinely execute scripts in the repository: package lifecycle scripts, Makefiles, test hooks, build plugins, and compiler extensions can all execute arbitrary code.

### Event Sources That Must Be Distinguished

| Event/source | Typical Trust Level | Controls Needed |
|---|---|---|
| Pull request from fork | Untrusted | Do not grant sensitive secrets or write tokens; isolated runner |
| Pull request from in-repo contributor | Still requires review | Contributor permissions do not equal deploy/secret permissions |
| Push to unprotected branch | Can be modified by many people | Do not grant production permissions |
| Push to protected branch | Conditionally trusted | Branch protection, review, status checks, workflow change review |
| Tag/release | Trusted only when protected | Verify tag creator, target commit, and artifact |
| Scheduled/manual dispatch | Depends on configuration and caller | Check actor, ref, inputs, environment, and permissions |
| Rerun job | May re-execute with different context | Do not assume rerun is safe by default; re-evaluate permissions and artifact |

A **fork pull request** can contain changes to tests, dependencies, build scripts, or workflows. If the runner receives production secrets or package write tokens, that code can attempt to exfiltrate the information. Therefore, jobs processing untrusted source should have **no privileged secrets**, read-only tokens only if strictly necessary, ephemeral runners, and appropriately restricted networking.

### Do Not Turn a High-Privilege Workflow into a Place to Run Pull Request Code

A dangerous anti-pattern is using a trigger that runs with base repository permissions to read pull request metadata, then checking out and running code from the fork inside the same workflow/job that has secrets. Some platforms have events like `pull_request_target` or similar triggers that allow a workflow to run in the context of the target repository; if it subsequently checks out the untrusted commit and executes scripts, the permission boundary is broken.

Review rules:

- Never check out and run PR/fork code in a job that has secrets or write tokens.
- Never use an artifact produced by an untrusted PR as a deployment script; artifacts must have verified source and provenance.
- If a privileged workflow is needed to add labels or comments, keep it strictly in a metadata processing step **that does not execute PR code**.
- Control expressions/inputs that can be manipulated by an attacker; avoid passing event data directly into shell commands.
- Review workflow permissions when a PR modifies pipeline files themselves, actions/plugins, build scripts, or dependency manifests.

Example flow separation model:

```mermaid
flowchart TD
  A["Pull request from fork"] --> B["Untrusted test job"]
  B --> C["Ephemeral runner, no production secrets"]
  C --> D["Read-only source / isolated test"]
  D --> E["Test result + metadata"]
  F["Protected branch merge"] --> G["Trusted build workflow"]
  G --> H["Build immutable artifact"]
  H --> I["Sign / provenance"]
  I --> J["Protected production environment"]
  J --> K["Approval + short-lived deploy identity"]
```

Separating jobs does not automatically create isolation if they share a filesystem, writable cache, Docker daemon, runner host, or credentials. You must inspect **the physical/logical boundaries of the runner** and the artifact transfer channel between the two flows.

## 5. Secrets Management and Workload Identity

### 5.1. Secrets Should Appear Only in Jobs That Need Them

Secrets can be cloud access keys, package tokens, signing keys, database passwords, webhook secrets, or deployment system credentials. You should:

- Partition secrets by repository, environment, job, or workload scope; avoid a single secret used across all environments.
- Grant access only after event/ref/approval conditions are satisfied.
- Log masking is a leak-reduction layer, **not** a control that prevents malicious code from reading the secret.
- Never write secrets into artifacts, caches, command lines, test snapshots, exception messages, or outputs.
- Limit the credential's permissions on the target system; if a token leaks, the blast radius remains small.
- Rotate and revoke when a runner, workflow, dependency, or authorized user is compromised.

A job that does not need a secret must not receive it "for convenience." If tests need to call an external service, use a dedicated credential with test data, narrow scope, and an appropriate lifetime.

### 5.2. Prefer Workload Identity and Short-Lived Tokens

Instead of storing long-lived cloud access keys in the CI secret store, use **federated workload identity** (for example, OIDC): the job requests a token with issuer/audience/claims, the cloud identity provider verifies it, and then issues short-lived credentials for the appropriate role.

The trust policy should bind the necessary claims, such as:

- Exact issuer of the CI platform.
- Exact audience for the target service.
- Registered repository/project and organization.
- Approved workflow identity or reusable workflow.
- Appropriate protected branch/tag/ref.
- Production environment and approval state if the platform provides trustworthy claims.
- Credential lifetime, role, and permissions on specific resources.

**Do not check only the repository name.** If any branch or any workflow in a repo is allowed to assume the production role, a pull request could modify the pipeline to request a token. Claims must be restricted to trusted workflows/refs/environments, while also protecting the ability to modify the workflow itself.

Illustrative trust condition example, not the configuration syntax of any specific cloud vendor:

```yaml
trusted_workload:
  issuer: "https://ci.example.invalid"
  audience: "cloud-deploy"
  repository: "acme/billing-service"
  workflow: ".ci/deploy-production.yml"
  ref: "refs/heads/main"
  environment: "production"
  required_approval: true
credential:
  lifetime: "short"
  role: "billing-production-deployer"
  allowed_actions:
    - "deployment.update"
  allowed_resources:
    - "cluster/billing-prod/namespace/billing"
```

Claims like `workflow`, `environment`, and `required_approval` can only be relied upon if the CI provider issues them in a trustworthy manner and the identity provider actually verifies them. A field self-declared by the workflow in JSON **is not a trusted claim**. Always check the documentation and configuration of the platform in use.

### 5.3. Signing Keys and High-Value Secrets

Signing keys allow issuing artifacts trusted downstream. Do not put long-lived private keys into every build job. A better option can be a signing service/HSM or a workload identity permitted to sign a **specific artifact digest** after valid provenance and approval.

Distinguish:

- **Build permission:** create a binary/image.
- **Publish permission:** write an artifact to a designated repository/namespace.
- **Sign permission:** sign a verified digest.
- **Promote permission:** mark an artifact as permitted for use in the next environment.

A compromised build job should not by itself have sufficient permissions to sign and deploy to production. If a signing key is exposed, it must be revoked/rotated, artifacts signed during the exposure window identified, and trust re-evaluated.

## 6. Runner Isolation and Execution Host Permissions

A runner is not just a CPU executing commands. It can access the host's filesystem, processes, network, cache, container daemon, metadata service, and credentials. A runner shared between untrusted jobs and privileged jobs creates a path for **lateral privilege escalation through the execution environment**.

### Isolation Requirements

1. Use ephemeral runners or clean workspaces for sensitive jobs; destroy the environment after execution.
2. Separate runner pools by trust level: untrusted PR, trusted build, signing, and production deploy.
3. Do not let untrusted jobs access the Docker socket/host mounts, credential manager, or high-privilege metadata endpoints.
4. Restrict outbound runner network traffic to necessary dependencies and services; do not allow arbitrary data exfiltration by default.
5. Isolate caches, workspaces, artifacts, and toolchains between tenants/repositories/jobs of different trust levels.
6. Update runner images, actions/plugins, and dependencies; pin versions/commits where appropriate.
7. Restrict OS, filesystem, and container privileges; do not run every job as root or administrator if unnecessary.
8. Monitor runner registration, labels, group access, image versions, and runner administration permissions.

### Shared Cache and Workspace Risks

Caches can contain dependencies, build files, or sensitive data. If an untrusted job can write a cache key later used by a privileged job, an attacker can **poison the cache** to execute code in the high-privilege job. Runner reuse can also leave behind tokens or credential files.

Controls:

- Namespace caches by repository/trust level and control read/write permissions.
- Do not let untrusted PRs write to caches used by trusted deployments without integrity verification.
- Never store secrets, tokens, or production configuration files in caches.
- Wipe workspaces and ephemeral credentials after each job; do not trust old runner state.
- Verify dependency and artifact digests/sources rather than blindly trusting cache hits.

### A Runner Is a Principal That Must Be Managed

A runner's permissions can differ from a workflow's permissions. For example, a self-hosted runner located in the production network might be able to reach databases even if the job token has no cloud IAM permissions. Reviews must examine both **network reachability and host privileges**, not just the permission list in the workflow file.

## 7. Artifact Publishing Permissions and Supply Chain

Pipeline permissions do not stop at a successful build. An artifact substituted between build and deploy can put unreviewed code into production even if the deployment identity is highly restricted.

### Build Once, Promote by Digest

Build an artifact once from an accepted revision, generate an immutable digest, record provenance/attestation, and promote **that exact artifact** through staging and production. Avoid rebuilding from the same branch for each environment because dependencies, timestamps, runner images, or source states can differ.

Artifacts should attach verifiable information:

- Source repository/project and commit SHA.
- Workflow identity, workflow revision, and builder/runner image.
- Key dependency/build inputs.
- Artifact digest and creation timestamp.
- Provenance/attestation or signature as required by the system.
- Associated check results and approvals.

### Permissions on the Artifact Registry

| Action | Permission to Control |
|---|---|
| `artifact.read` | Read artifacts belonging to granted project/namespace |
| `artifact.write` | Publish artifacts to a specific build namespace |
| `artifact.overwrite` | Typically should be prohibited or strictly controlled; prefer immutable versions/digests |
| `artifact.delete` | Approved operational roles only; audit and retention |
| `artifact.sign` | Controlled signer identity only |
| `artifact.promote` | Promote verified digest to the next environment |
| `artifact.deploy` | Deploy only artifacts accepted by policy/environment |

Do not let an untrusted job write an artifact with the same name/tag that a trusted deployment job pulls via a mutable tag. Use digests and verify provenance; tag names like `latest` do not prove the artifact was not substituted.

### Verify Provenance Before Deploying

A deployment gate should verify at a minimum:

1. The artifact digest matches the artifact that passed testing/approval.
2. Provenance points to a trusted builder/workflow and an allowed source commit.
3. The artifact did not originate from an untrusted PR/fork or a runner below the required trust level.
4. Signatures/attestations are valid and not revoked according to policy.
5. Environment, service, tenant/scope, and deployment request match the approval.

If provenance cannot be verified, **do not automatically treat an artifact as trusted just because it resides in an internal registry**.

## 8. Approval and Environment Protection

Production is a high-value resource. Deployment permissions must be evaluated by **who is requesting**, **which artifact**, **what is changing**, **which environment**, **who approved**, and **whether required checks have passed**.

### Environment Protection

A deployment gate may require:

- Only protected branches/tags and approved workflows can deploy.
- Required reviewers independent from the change author or trigger actor, following separation of duties rules.
- Preventing an actor from self-approving their own deployment when policy requires independence.
- Required status checks, security scans, artifact signatures/provenance, and tests have passed.
- Wait timers or change windows if mandated by system policy.
- Clear scope by environment, cluster, namespace, account, service, and action type.
- Time-bound approvals; if the artifact digest or deployment content changes, the old approval no longer applies.

Approval is not a permanent Boolean attached to a branch. It should bind to a **specific deployment intent**: artifact digest, target, change ID, policy revision, and approver. If the artifact changes after approval, policy must require re-verification/re-approval.

### Separation of Duties

For sensitive operations, consider separating roles:

| Role | Can Do | Should Not Decide Alone |
|---|---|---|
| Contributor | Create pull requests, modify code within scope | Self-approve and deploy to production |
| Reviewer | Review changes and policies | Grant themselves out-of-scope cloud credentials |
| Release manager | Select verified artifact and create deployment request | Modify the artifact after approval |
| Production approver | Approve deployment based on evidence | Modify source and self-approve the same change |
| Deploy workload | Execute deployment permitted by the gate | Modify policies or expand IAM on its own |
| Security/IAM administrator | Manage trust policies, runner groups, and permissions | Use administrative privileges for routine builds/tests |

Not every organization needs these exact six separate roles. What must be preserved is that **no single identity or single job can silently modify code, produce an artifact, self-approve, and deploy with high privileges** when policy requires independent control.

### Permissions on an Environment Are Resource Permissions

A workflow may be allowed to deploy to staging but not production. Within the same cloud account, roles/namespaces can still be separated; within the same cluster, namespaces and resource scopes can be separated. Avoid an account-wide `deployer` role if the job only updates a single service.

Scope example:

```text
Subject: billing-production-deploy job
Action: deployment.update
Resource: cluster/prod/namespace/billing
Context:
  branch = protected main
  artifact digest = verified
  environment = production
  approval = current and valid
  workflow revision = approved
```

An ALLOW decision is appropriate only when all required conditions hold. A staging job must not reuse a production token simply because it is in the same workflow.

## 9. Database Migrations and Privileged Infrastructure Operations

Migrations often have permissions to write/delete schemas and data. Full DBA credentials should not be granted to every test or deploy job.

Designs should separate:

- **Migration authoring:** proposing migration files, with no permission to run in production.
- **Migration validation:** running against test/staging databases with synthetic data.
- **Production migration approval:** reviewing changes, backup/rollback strategy, lock impact, and maintenance window if needed.
- **Migration execution identity:** short-lived credential, scoped only to the required schema/database and only for the execution duration.
- **Post-migration verification:** checking schema/version, data, and application state; recording audit logs.

### Migrations Cannot Always Be Rolled Back

A migration can drop a column or transform data in ways that are not simply reversible. Therefore, execution permissions and approval workflows must tie to **the change type and impact**. For destructive changes, require backup/restore plans, application compatibility checks, and independent reviewers per policy.

### Infrastructure as Code

Pipelines running Terraform/Ansible/Helm or similar tools can alter IAM, network policies, secrets, cluster roles, and storage access. Reviews should:

- Separate plan and apply permissions where appropriate.
- Restrict cloud roles by account/project/environment.
- Review diffs and policy changes before apply.
- Never allow workflows from untrusted PRs to receive apply permissions.
- Store state backends with access control and locking; never put state containing secrets into public artifacts.
- Control delete permissions, IAM changes, and credential issuance separately.

A job that has permission to deploy an application does not by default need permission to modify IAM or security groups. If a pipeline must alter IAM, that is a distinct privileged action with appropriate approval and auditing.

## 10. Permissions to Modify the Pipeline Itself

The pipeline definition is **part of the security mechanism**. Anyone who can modify workflows, reusable workflows, action pins, runner configurations, or deploy scripts can alter how secrets and tokens are used.

Review permissions for:

- Workflow files and reusable workflows.
- Build/deploy scripts, Dockerfiles, Makefiles, and package lifecycle scripts.
- Action/plugin dependencies and version pins.
- Branch protection, required checks, and environment reviewers.
- Runner groups, labels, images, and network policies.
- Secret/variable scopes, OIDC trust policies, and cloud IAM roles.
- Artifact signing configurations, provenance policies, and deployment gates.

### Pipeline Changes Are Security-Sensitive Changes

A change that adds `permissions: write-all`, adds `id-token: write`, switches a trigger to a higher-privilege event, or removes an approval gate must be reviewed as an authorization change. You should require:

1. Code owners or authorized reviewers to inspect workflow changes.
2. Policy lint tests to detect permissions broader than baseline.
3. Diffs displaying changes to permissions, secret references, runners, triggers, and environments.
4. Preventing a job from modifying policies/branch protection to bypass the gates protecting it.
5. Auditing changes to trust policies, runner groups, and environment protection.

### Reusable Workflows and Third-Party Actions

A reusable workflow may run with permissions passed by the caller or permissions permitted by the platform. Do not trust a workflow solely because its repository name looks familiar; pin versions/commits, review the source, and understand **the actual token permissions inside the callee**.

Third-party actions can read environment variables, the filesystem, and tokens provided to the job. Use only trusted actions, pin immutable references where appropriate, grant least privilege, and keep unnecessary actions out of jobs containing secrets/signing credentials.

## 11. Common Pipeline Permission Mistakes

| Mistake | Impact | Defense |
|---|---|---|
| One full-privilege token shared across all jobs | Token leak in tests can compromise production | Separate tokens, scoped by job/action/resource |
| Fork PR receives production secrets | Untrusted code can exfiltrate secrets | Isolate untrusted jobs, grant no secrets |
| Using a privileged workflow to run PR code | PR can execute under base repo permissions | Do not check out/execute PR code in privileged contexts |
| OIDC trust checks only repository | Any branch/workflow can assume production role | Bind issuer, audience, workflow, ref, environment |
| Long-lived cloud keys stored in secret store | Credentials can outlive the pipeline run | Workload identity, short-lived tokens, revoke/rotate |
| Shared self-hosted runner | Untrusted job can read workspace/credentials of other jobs | Ephemeral runners, pools by trust level, cleanup |
| Cache shared between untrusted and trusted jobs | Cache poisoning executes code in privileged jobs | Namespacing, integrity checks, separated read/write permissions |
| Rebuilding artifacts per environment | Production artifact may differ from tested artifact | Build once, promote by digest |
| Deploying by mutable tag | Tag can be swapped after approval | Verify digest, immutable registry |
| Change author self-approves and deploys | No independent control | Separation of duties and environment gates |
| Pipeline modified to remove permission gates | Protections can be disabled by the workflow itself | Code owners, protected configs, audit, and policy linting |
| Worker/migration uses cloud admin | Job bug can affect the entire account | Dedicated roles by resource, action, and duration |
| Secret masked but still passed to untrusted process | Log masking does not stop exfiltration | Do not grant secrets to that job; isolate runner |
| Rerun reuses old approvals or tokens | Context changed but permissions were not re-evaluated | Bind approvals to digest/context; issue new short-lived tokens |
| Audit logs only "pipeline success" | Cannot trace who/which identity changed a resource | Log actor, workflow, job, artifact, target, decision, and request ID |

## 12. Example: OIDC Authorization and Per-Environment Deployment

Suppose a billing service has three environments:

| Environment | Accepted Deploy Source | Identity | Permissions |
|---|---|---|---|
| Development | Permitted development branches | Dev deploy role | Deploy dev namespace, read test secrets |
| Staging | Protected branch or verified release candidate | Staging workload role | Deploy staging, read staging config |
| Production | Artifact digest with provenance, protected release, and approval | Production deploy role | Update only the production service/namespace |

A good trust policy does not just ask "which repository does the workflow belong to?"—it also checks **workflow/ref/environment** and approval conditions via trusted claims. If the platform does not emit an approval claim, an approval gate must be enforced at the CI/CD control plane or deployment controller, ensuring only approved artifacts/requests proceed.

### Sample Decision Flow

```mermaid
sequenceDiagram
  participant CI as CI job
  participant IDP as OIDC identity provider
  participant IAM as Cloud IAM
  participant Gate as Deployment gate
  participant Prod as Production environment
  CI->>Gate: Request deploy artifact digest
  Gate->>Gate: Verify provenance + checks + approval
  Gate-->>CI: Approved deployment intent
  CI->>IDP: Request short-lived workload token
  IDP-->>CI: Signed identity token with trusted claims
  CI->>IAM: Exchange token / assume scoped role
  IAM->>IAM: Verify issuer, audience, ref, workflow, environment
  IAM-->>CI: Short-lived scoped credential
  CI->>Prod: Deploy approved digest
  Prod-->>CI: Result + deployment ID
```

The diagram illustrates a conceptual flow. In a specific implementation, cloud IAM may verify the OIDC token directly, or a deployment controller may perform the token exchange. You must verify the actual trust chain and never let clients self-declare claims that the identity provider is supposed to attest.

### Pre-Issuance Verification Conditions

| Condition | Question |
|---|---|
| Issuer | Was the token issued by a trusted CI provider? |
| Audience | Was the token issued for the right cloud/service, without audience misuse? |
| Subject/workflow | Are the repository, workflow identity, and revision on the allowlist? |
| Ref | Is the branch/tag protected and an authorized release source? |
| Environment | Does the production target have a protected environment and valid current approval? |
| Artifact | Do the digest and provenance match the verified artifact? |
| Scope | Does the IAM role have only the permissions needed for the deployment target? |
| Lifetime | Is the credential short-lived and prevented from reuse outside the job? |

If any required condition fails or cannot be verified, do not issue the deploy credential. Denials need reason codes for investigation without leaking sensitive claims to unauthorized parties.

## 13. Auditing and Observing Pipeline Permissions

When a pipeline modifies resources, you must be able to trace **who initiated it, which workflow/job ran, which identity was issued, which artifact was deployed, which resource changed, and which approval authorized it**.

A useful audit record may contain:

| Group | Fields to Log |
|---|---|
| Trigger | Actor ID, event type, repository/project, source ref, commit SHA |
| Workflow | Workflow ID/path, workflow revision, run ID, job ID |
| Runner | Runner ID/group/image version, trust pool, ephemeral/persistent |
| Identity | Workload identity subject, role/permission set, audience, token issuance ID |
| Authorization | Action, resource/environment, decision, reason code, policy version |
| Artifact | Digest, provenance/attestation reference, registry location |
| Approval | Approver ID, approval time, deployment/change ID, approved digest |
| Enforcement | Deploy target, result, deployment ID, side effect, timestamp |

**Do not log raw secrets, private keys, access tokens, OIDC tokens, or session cookies.** Token issuance logs can store an appropriate token ID/fingerprint and sanitized claims, never reusable bearer credentials. Restrict audit log read access and retention per policy.

### Useful Metrics and Alerts

- Number of jobs requesting write permissions or OIDC tokens per repository/workflow.
- Production tokens/roles issued from branches, workflows, or runners not on the allowlist.
- Unexpected expansion of workflow permissions compared to baseline.
- Secret access from PRs/forks or test jobs.
- Persistent self-hosted runners executing jobs from different trust levels.
- Deployed artifact digest mismatching the approved digest.
- Production deployments missing required approvals or provenance.
- Credentials remaining active beyond expected job duration; roles not revoked.
- Changes to branch protection, runner groups, environment protection, or OIDC trust policies.

Do not use unbounded-cardinality metric labels like run ID or commit SHA on all time series. Use aggregated metrics alongside controlled traces/logs for detailed investigation.

### Audits Must Reflect Both Decisions and Actual Effects

A pipeline can receive ALLOW from a gate yet fail to deploy; or a gate can return DENY while another script still updates production. Distinguish:

- **Authorization decision:** did the system permit the action?
- **Credential issuance:** was a token/credential issued?
- **Execution:** did the job send commands to the target?
- **Enforcement outcome:** what state changed on the target?

A `pipeline_success=true` record does not prove the right artifact digest was deployed. Correlate run ID, request ID, artifact digest, and deployment ID.

## 14. Testing Pipeline Permissions

Testing does not merely verify that a workflow finishes. It must test **which job receives permissions**, **which credentials are issued**, **which resources actually change**, and **that unauthorized cases are blocked**.

| ID | Scenario | Expected Result |
|---|---|---|
| PP-01 | Pull request from fork runs unit tests | No production secrets, write tokens, or deploy credentials |
| PP-02 | Lint/test job requests artifact write permissions | Denied or restricted to read permissions per policy |
| PP-03 | Unprotected branch requests production OIDC role | Trust policy denies |
| PP-04 | Workflow not on allowlist requests role assumption | No credential issued |
| PP-05 | Token has valid issuer but wrong audience | Cloud identity provider rejects |
| PP-06 | Staging job requests production role | Denied by environment/resource scope |
| PP-07 | Deploy mutable-tag artifact whose digest changed | Gate rejects due to digest/provenance mismatch |
| PP-08 | Artifact built from untrusted PR requests production promotion | Not promoted/deployed |
| PP-09 | Untrusted job writes cache, then privileged job reads cache | Unverified content not executed; cache isolated |
| PP-10 | Old runner retains credential file after job | Credentials destroyed/revoked; workspace not reused |
| PP-11 | Deployment creator self-approves when policy requires independence | Approval rejected |
| PP-12 | Artifact changes after approval | Old approval no longer valid for new digest |
| PP-13 | Deploy job needs permission to update one namespace | Cannot modify out-of-scope namespaces/services |
| PP-14 | Migration job requests broad DBA permissions outside target DB | IAM/DB policy denies |
| PP-15 | Workflow modified to grant `write-all` or add secrets | Review/policy lint flags permission change |
| PP-16 | Re-run workflow after actor or context changes | Authorization/approval re-evaluated per policy |
| PP-17 | Rerun deploy job reuses expired credential | Issues new token if conditions still valid; does not reuse old credential |
| PP-18 | Pipeline calls deploy API directly bypassing environment gate | Target/deployment controller rejects |
| PP-19 | OIDC token requested from test job not needing cloud access | Do not grant `id-token` permission |
| PP-20 | Self-hosted runner from PR tries reaching production network | Network policy/runner isolation blocks |
| PP-21 | Signing job receives artifact digest without valid provenance | Does not sign or issue attestation |
| PP-22 | Pipeline service account revoked while job is running | Subsequent actions blocked per contract; audit records |
| PP-23 | Deploy job has approval but target environment mismatches | Deny |
| PP-24 | Privileged workflow receives spoofable event input | Validate/authorize input; no shell injection or scope escape |

### Policy Test Example for OIDC Trust

The pseudocode below illustrates a claims check suite. `evaluateTrust` is policy logic implemented by the system; it is not a standard vendor API:

```ts
import { expect, it } from "vitest";

const trusted = {
  issuer: "https://ci.example.invalid",
  audience: "cloud-deploy",
  repository: "acme/billing-service",
  workflow: ".ci/deploy-production.yml",
  ref: "refs/heads/main",
  environment: "production"
};

it("accepts only production workload with exact workflow and ref", () => {
  expect(evaluateTrust(trusted)).toBe("ALLOW");
  expect(evaluateTrust({
    ...trusted,
    ref: "refs/heads/feature/change"
  })).toBe("DENY");
  expect(evaluateTrust({
    ...trusted,
    workflow: ".ci/test.yml"
  })).toBe("DENY");
  expect(evaluateTrust({
    ...trusted,
    audience: "other-service"
  })).toBe("DENY");
});
```

In real tests, do not only test the policy function; call the identity provider or corresponding test environment, verify that tokens/credentials **are not issued** for DENY cases, and inspect cloud audit logs. Also test wrong issuer, wrong repository, missing environment, missing claims, unapproved workflow revisions, and expired tokens.

### End-to-End Deploy Gate Testing

An end-to-end test should:

1. Build an artifact from a protected commit and record the digest.
2. Create a deployment request to staging/production.
3. Test missing approval, wrong digest, wrong environment, and disallowed branch; each must be blocked **before the target changes**.
4. Approve the valid deployment intent and verify the approved digest.
5. Issue a short-lived scoped workload credential, perform the deploy, and record the deployment ID.
6. Read back target state to confirm only the authorized service/namespace changed.
7. Verify audit logs include actor, workflow, artifact, approval, role, and outcome.

## 15. Incident Response When Pipeline Permissions Are Abused

When a token, runner, workflow, or artifact is suspected of compromise, respond according to the scope of potentially affected credentials and resources.

### Response Sequence

1. **Containment:** pause related workflows/runs, lock deployment gates, or remove suspected runners from the pool; protect production resources.
2. **Revoke:** revoke related workload credentials, tokens, secrets, and sessions; disable abused roles/assumption trusts.
3. **Preserve evidence:** retain run IDs, workflow revisions, commits, runner images, token issuance/audit IDs, artifact digests, and deployment records; do not log additional raw secrets.
4. **Scope impact:** determine which secrets the job could read, which environments the runner could reach, which artifacts were signed/published, and which resources changed.
5. **Verify artifacts:** check provenance/signatures, rebuild from clean source when needed, revoke/deny untrusted artifacts, and prevent deploys using old tags.
6. **Recover:** provision clean runners, rotate secrets, fix trust policies and permissions, and re-run negative tests before reopening gates.
7. **Review:** identify the entry vector, root cause of overly broad permissions, exposure window, and preventive actions.

**Do not merely delete the secret from CI settings and consider the incident closed.** Credentials may have been exchanged for cloud tokens, copied into logs/caches, or used to create other artifacts/deployments. Revoke at the **resource provider**, check audits, and assess side effects.

### Signals That Require Reviewing Pipeline Permissions

- A test job suddenly requests `id-token: write` or repository write permissions.
- A self-hosted runner is given labels/groups allowing public workflows to use it.
- Environment protection or required reviewers are modified.
- A deployed artifact digest is missing from build/provenance records.
- A privileged job runs scripts or actions from unreviewed commits.
- A cloud role is assumed from an unfamiliar branch, repo, or workflow.

## 16. Case Study: Pull Requests and Production Deployment

A team developing a billing service uses one repository for code, workflows, and deployments. The pipeline currently has three jobs:

- `test`: runs on all pull requests, reads source, and installs dependencies.
- `build`: builds the container and pushes to the artifact registry.
- `deploy`: reads a long-lived cloud key from a repository secret and updates production Kubernetes.

The workflow is configured with a single repository write permission at the pipeline level. A self-hosted runner is shared between fork PRs and deploy jobs. When a fork pull request arrives, a contributor modifies the test script to read environment variables and send data to an external endpoint. Another reviewer merges the change; later, the deploy job uses the cloud key to update production.

**Questions:**

1. Identify the trust boundaries and principals that can be exploited.
2. List at least five permissions that are overly broad or mis-scoped.
3. Redesign the pipeline into jobs with least privilege, separate runners, and appropriate credentials.
4. Propose how to protect production deployments using OIDC, artifact digests, and approvals.
5. List at least six tests to prove the changes are effective.

### Suggested Solution

**Boundaries and principals:** fork contributor, triggering actor, workflow revision, test/build/deploy jobs, self-hosted runner, artifact registry, cloud workload identity, production Kubernetes. The shared runner is a broken boundary; the test job can reach data/credentials belonging to deploy.

**Permissions to narrow:**

- The workflow does not need a single repository write permission across all jobs.
- The test job only needs source read and no production secrets.
- Untrusted runners must not be shared with deploy runners.
- Build should write only to the build artifact namespace, not deploy.
- Deploy must not use a shared long-lived cloud key; use short-lived workload identity.
- The deploy job should only have permissions to update the billing service/namespace.
- Changes to workflows/runners/trust policies require independent review.

**Redesign:** PRs/forks run tests on ephemeral runners with no secrets; trusted branches build artifacts with digests; a signing/provenance job signs only verified artifacts; the deployment gate requires a protected ref, approval, and exact digest; the deploy job requests an OIDC token with claims matching workflow/ref/environment, exchanges it for a short-lived role, and updates only the designated target.

**Suggested tests:** (a) fork PR cannot read secrets; (b) test job cannot obtain production OIDC token; (c) feature branch is rejected by cloud trust policy; (d) artifact digest change after approval is blocked; (e) untrusted runner cannot reach production network; (f) valid deployment is approved and modifies only the billing namespace; (g) once token is revoked, subsequent actions are denied; (h) audits link run, artifact, approval, and deployment ID.

## 17. Pipeline Permission Review Checklist

1. **Identities:** distinguished triggering actor, workflow, job, runner, and workload identity.
2. **Scope:** each job has only the repository, secret, artifact, cloud role, and environment actions it needs.
3. **Untrusted code:** fork PRs, unprotected branches, dependencies, and event inputs receive no secrets/privileged permissions.
4. **Workflow integrity:** pipeline files, reusable workflows, actions/plugins, runner configs, and trust policies are protected/reviewed.
5. **Secret management:** minimal secrets, no leaks via logs/caches/artifacts; short-lived and revocable credentials.
6. **Runner isolation:** ephemeral runners or dedicated trusted pools; workspaces, caches, networks, and credentials are isolated.
7. **Artifact integrity:** build once, immutable digest, verified provenance/signatures and promotion.
8. **Approval:** production/environment gates bind to deployment intent and artifact digest; separation of duties enforced.
9. **Target enforcement:** cloud/Kubernetes/databases check roles and resource scopes, not just the CI workflow.
10. **Audit:** logs actor, workflow/job, workload identity, action/resource, approval, artifact, and deployment result; no raw credentials logged.
11. **Testing:** includes DENY tests for wrong branch/workflow/audience/environment/approval as well as valid ALLOW tests.
12. **Incident response:** ability to pause pipelines, isolate runners, revoke tokens/roles, handle artifacts, and inspect side effects.

**Key takeaway:** A CI/CD pipeline is a principal capable of altering production systems. Pipeline permissions are secure when **each job receives only the required permissions, from a sufficiently trusted code source and runner, within the right time and environment**, while artifacts and deployments remain traceable. Never let a single workflow, runner, or credential become a path from an untrusted pull request to production administrative control.
