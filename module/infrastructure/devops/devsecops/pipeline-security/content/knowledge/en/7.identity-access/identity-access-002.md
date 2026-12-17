# Token Scope by Organization, Repository, Job, and Environment

In the `DEVSECOPS_PIPELINE_SECURITY` module, tokens and credentials determine how far a workflow can read code, download dependencies, access secrets, write artifacts, or deploy. A token can be scoped at the organization, repository, job, or environment level. If the scope is set too broadly, a test job or automated account can reach release resources that its task does not require.

Token scope should be designed according to where permissions are managed and where the token is used. Organization policies set global limits; repositories define permissions for a codebase; jobs receive only the permissions needed for the running step; environments add protection conditions and credentials for targets such as staging or production. These layers work together, but not all platforms apply the same inheritance rules. When configuring, verify how the platform computes effective permissions rather than assuming a narrow declaration at a lower level always restricts all permissions granted at a higher level.

## 1. What is token scope?

Token scope describes the set of resources and actions a credential can represent. A token might allow reading a repository, writing a package, creating a release, accessing a secret manager, or calling a deployment API. Scope should answer three questions:

1. **Which resources?** A specific organization, repository, package, registry, namespace, or environment?
2. **Which actions?** Read, write, delete, tag, approve, sign, deploy, or administer?
3. **Under what conditions and for how long?** Only from a specific workflow/ref/environment, only after approval, with what audience, and for what duration?

Do not treat a token as merely a secret string. A token is a proxy for authority. When a token is exposed, others can perform the actions the token allows until it expires or is revoked. Therefore, reducing scope, lifetime, and accessibility of tokens directly limits impact.

| Attribute | Review question | Example |
|---|---|---|
| Subject | Who or which workload does the token represent? | User, GitHub App, CI job, cloud role |
| Resource | Which objects can the token access? | `repo/service-a`, `packages/service-a`, `environment/production` |
| Action | What can the token do? | `contents: read`, `packages: write`, deploy an application |
| Context | Under which conditions is the token valid? | Ref `main`, release tag, specific workflow, defined audience |
| Lifetime | How long does the credential remain valid? | Short-lived job token, time-bounded cloud session |
| Revocation | Who can invalidate the token and how? | Revoke installation token, remove role binding, rotate secret |

## 2. Four scope layers to consider

### Organization level

Organization scope is the shared governance layer across multiple repositories. Here, administrators typically control token policies, installed applications, team permissions, runner sources, shared secrets, and limits that repositories may request.

Decisions at this level can affect the entire software supply chain. For example, a GitHub App installed across all repositories with content-write permissions has a much broader scope than a bot that only needs to open pull requests in one repository. An organization secret shared across many repositories increases the number of places where a credential can be exposed.

Restrict the following:

- Which apps, GitHub Apps, OAuth apps, or token types are permitted.
- Which repositories are allowed to receive organization secrets or use runner groups.
- Which groups have permission to administer repositories, runners, Actions policies, and environments.
- Default permissions of `GITHUB_TOKEN` and the maximum permissions repositories can request.
- Expiration, approval, and revocation policies for personal tokens or automated credentials.
- Trust policies binding workload identities to cloud or external services.

Share secrets at the organization level only when multiple repositories genuinely need the same credential. If only a few repositories need it, restrict the list of allowed repositories. High-impact credentials should be placed in an appropriate management system and issued per workload or environment as needed.

### Repository level

Repository scope limits a token to a single codebase or set of related resources. This is typically where permissions are defined to read source, write content, manage issues, create releases, read/write packages, or use repository-specific secrets.

A workflow in `service-a` typically does not need permission to read and write `service-b`. A dependency-update bot also does not need organization-wide admin privileges if it only creates pull requests for one repository. Use tokens or GitHub App installations scoped to the necessary repositories, then select task-appropriate permissions.

Points to check:

- Do human and bot permissions on the repository match their tasks?
- Which repositories can the token access?
- What are the default permissions of `GITHUB_TOKEN`, and how narrowly can the repository restrict them?
- Which workflows are granted repository secrets and variables?
- Do branch protection, tag rules, and CODEOWNERS protect workflow files, build scripts, and release configurations?
- Are permissions to create releases, write packages, and delete artifacts separated?

### Job level

A job is the appropriate execution unit for restricting permissions within a workflow. Testing, building, publishing, signing, and deploying jobs have different goals and therefore typically require different permissions and identities.

For example, a test job only needs to read repository contents. A publish job needs to write packages but does not need to write source code. A deploy job needs to read an artifact by digest and update the target environment, but does not need permissions to publish or modify the repository. Scoping permissions per job reduces the chance that a script in a test step uses a release step's credential.

For GitHub Actions, `permissions` can be declared at the workflow level and the job level. A job-level declaration defines token permissions for that job and overrides the workflow-level default for that specific job. When `permissions` is declared, unlisted permissions are set to `none`. Effective permissions remain constrained by organization and repository policies. Other platforms may have different inheritance rules, so verify against the documentation of the platform in use.

### Environment level

An environment represents a deployment target and the protection conditions attached to that target, such as `development`, `test`, `staging`, `release`, or `production`. An environment can provide dedicated secrets, restrict which branches/tags are allowed to deploy, and require reviewers before a job proceeds.

Environments help bind credentials to usage context. For example, a `deploy-staging` job receives only staging credentials; a `deploy-production` job receives production credentials only after satisfying policies and approvals. Declaring `environment: production` in YAML does not automatically create all protections. Rules such as required reviewers, allowed branches/tags, and environment-scoped secrets must be configured in the CI/CD platform's environment administration settings.

Environments also do not automatically restrict all token permissions. `GITHUB_TOKEN` and other credentials still require appropriate permissions at the workflow/job level and in the target service's policy. Treat an environment as a condition and secret boundary layer, then separately verify the API permissions or cloud roles the job actually receives.

## 3. Choosing the right token type for the scope

Different token types have different subject models, lifetimes, and scopes. Do not use one credential type for every task.

| Credential type | Typical scope | When appropriate | Security notes |
|---|---|---|---|
| Personal access token (PAT) | Permissions tied to an account; may access multiple repositories depending on type and configuration | User tasks requiring API access when no better option exists | Avoid in long-lived automation; set expiry, limit permissions and repositories if supported by the platform |
| Fine-grained PAT | Can be scoped to specific repositories and permissions | Temporary personal integrations with narrow scope | Still a user-bound credential; requires owner, expiry, review, and revocation |
| GitHub App installation token | Installed repositories and permissions granted to the App | Bots or automated services operating per repository | Prefer short-lived tokens, select exact repositories and permissions when generating |
| `GITHUB_TOKEN` | Token issued by GitHub Actions for a workflow/job in the current repository, per configured permissions | Internal CI tasks like reading source, downloading artifacts, or publishing packages | Set least privilege per job; check organization/repository-level limits |
| OIDC workload token | Workload identity token verified by external services according to claims | Exchanging for short-lived cloud or service credentials | Restrict issuer, audience, subject, and claims; do not treat token as unlimited access |
| Cloud role/session credential | Resources and actions per IAM policy, session-bounded lifetime | Building, publishing, signing, or deploying to cloud | Separate roles by task, restrict resources and lifetime |
| Static secret / API key | Permissions per the issuing service's configuration | Only when no suitable short-lived mechanism exists | Store in a secret manager, narrow scope, rotate, and monitor usage |

For automation, prefer `GITHUB_TOKEN`, GitHub App installation tokens, or workload identities when they meet the task requirements. Personal PATs create a dependency on an individual's account and often outlive the original need. If a PAT must be used, restrict repositories/permissions, set an appropriately short expiration, record an owner, and maintain a revocation procedure when the owner changes roles or leaves the organization.

## 4. Organization policies setting limits for tokens

At the organization level, define the maximum boundaries that repositories and workflows are allowed to request. This is especially important for `GITHUB_TOKEN`, installed applications, and shared runners.

An effective policy should:

1. Set default `GITHUB_TOKEN` permissions to minimum, preferring read-only where appropriate.
2. Restrict which repositories can use external workflows/actions and require commit SHA pinning for sensitive actions.
3. Limit apps or GitHub Apps with broad permissions; review the list of repositories on which an App is installed.
4. Restrict PAT creation and require approval for tokens with organization access if supported by the platform.
5. Partition runner groups by repository or project group; do not allow untrusted workflows to send jobs to privileged runners.
6. Restrict organization secrets to the specific repositories that need them and review access periodically.
7. Protect policy changes with responsible reviewer sign-off and audit logs.

Organization-level permissions can create a wide blast radius. A change that increases default permissions or expands an App's repository list can affect many pipelines without modifying any workflow file. Therefore, organization policy changes must be treated as security changes and require review evidence.

## 5. Restricting tokens at the repository level

A repository is the unit for managing code and workflows, but not every workflow in a repository needs the same permissions. Repository configuration must define maximum permissions, secrets, branch/tag protections, and allowed applications.

Apply the following principles:

- Grant only read permissions to test and code analysis jobs.
- Grant package write permissions only to release jobs that need to publish.
- Restrict tag/release creation permissions to protected groups or release processes.
- Separate repository administration permissions from application deployment permissions.
- Do not share secrets repository-wide if only one environment needs them.
- Protect `.github/workflows/`, build scripts, release scripts, and deployment manifests with appropriate reviews.
- Review GitHub Apps and bots with permissions on the repository, including infrequently used permissions.

A single repository may contain multiple applications or environments. If they have different data and permission boundaries, consider separating repositories, secrets, and workflows or using distinct roles. Avoid granting organization-wide package or cloud permissions just because one repository needs to publish an image.

## 6. Declaring `GITHUB_TOKEN` per job

In GitHub Actions, `GITHUB_TOKEN` is generated per workflow run and can have its permissions restricted. Set default permissions low, then declare needed permissions for each job. Remember that token permissions do not restrict every capability on the runner: code can still access files, sockets, networks, or other credentials exposed on the machine.

Example:

```yaml
name: scoped-token-example

on:
  pull_request:
  push:
    branches: [main]
  release:
    types: [published]

# Default workflow permissions are none.
permissions: {}

jobs:
  verify:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./ci/test.sh

  publish:
    if: github.event_name == 'release'
    needs: verify
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - name: Checkout release scripts
        uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify release input
        run: ./ci/verify-release.sh
      - name: Publish using workload identity
        run: ./ci/publish.sh
```

`<PINNED_FULL_COMMIT_SHA>` is a placeholder; replace it with a vetted full SHA before use. The example shows the `verify` job only reading the repository, while the `publish` job adds package write and OIDC token request permissions. The `release` environment, release protection rules, OIDC trust policy, and registry permissions must be configured separately. If the actual workflow's release event or `needs` conditions differ, adjust them so that only revisions authorized for release execute the publish job.

`persist-credentials: false` prevents the checkout action from persisting authentication credentials in the workspace Git configuration after checkout. It does not replace minimal token permissions or runner isolation.

When a single job performs multiple distinct operations, consider splitting it into smaller jobs so each job holds narrower permissions. For example, an SBOM generation job does not need package write permissions; a publish job does not need production approval permissions; a deploy job does not need permissions to modify the repository.

## 7. Secrets by organization, repository, and environment

Secrets can be managed at multiple levels. The wider the sharing scope, the more workflows can access them.

| Secret location | Access scope | Appropriate usage |
|---|---|---|
| Organization secret | Repositories permitted by the organization | Credentials genuinely shared across a group of repositories |
| Repository secret | Workflows in a single repository per platform policy | Credentials dedicated to that service or repository |
| Environment secret | Jobs referencing the corresponding environment after passing protection rules | Staging/production credentials tied to the deployment target |
| External secret manager | Workloads or principals permitted by IAM policy | Credentials requiring centralized audit, rotation, and short-lived access |

Do not place production credentials at the organization level if only one deployment workflow needs them. Prefer environment secrets or a secret manager with workload-scoped policies. If secrets with the same name exist at multiple levels, precedence behavior depends on the platform; avoid duplicate names so reviewers do not have to guess which value is used.

Secrets should not be passed from a lower-trust job to a privileged job. If a publish job needs a credential, let the publish job itself retrieve the credential after conditions and approvals are satisfied. Do not place secrets in artifacts, caches, job outputs, or logs. For cloud access, prefer OIDC to obtain short-lived session credentials instead of storing long-lived access keys in repository secrets.

## 8. Binding credentials to deployment environments

Each environment should have its own identity and policy. `staging-deploy-role` must only update staging; `production-deploy-role` must only update designated production resources. Do not use one all-powerful role across all environments just to reduce configuration count.

Example matrix:

| Component | Staging | Production |
|---|---|---|
| Credential | Short-lived staging role | Separate short-lived production role |
| Allowed source | Protected branch or verified artifact | Allowed tag/release and approved artifact |
| Approval | May be automated per policy | Required reviewers or independent approval |
| Resource permissions | Staging namespace/project | Specific production namespace/project |
| Artifact | Digest that passed tests | Same digest that passed gates and was approved |
| Audit | Log run, digest, and result | Log run, digest, approver, role, and result |

In GitHub Actions, declaring `environment: production` associates the job with a protected environment. Administrators must configure allowed branches/tags, required reviewers, and environment secrets in repository settings. Place only jobs requiring production credentials into that environment. Do not bind the entire workflow to production if test/build jobs do not need deployment secrets or permissions.

An approval should be bound to the exact artifact digest, environment, and change being deployed. If the digest or deployment target changes after approval, require re-evaluation. Do not allow someone who can modify environment policies to automatically become the sole approver of a deployment.

## 9. OIDC: restricting permissions by workload and claims

OIDC allows a job to prove its workload identity to an external service. The target service verifies the token issued by a trusted issuer, then grants credentials according to a role or policy. This reduces the need to store long-lived cloud keys in CI, but it is only safe when the trust policy is tightly constrained.

A trust policy should validate at minimum:

- The exact issuer of the CI platform.
- The audience intended for the target service, avoiding acceptance of tokens issued for other services.
- The subject or claims identifying the permitted repository and workload.
- Permitted ref/branch/tag, especially for publish and deploy permissions.
- Permitted workflow or reusable workflow if the issuer provides corresponding claims.
- The environment claim when permissions are tied to staging or production.
- Session duration and permissions of the granted role.

Conceptual policy example:

```yaml
workload_access:
  issuer: https://token.actions.example
  audience: cloud-deploy
  repository: acme/payments-api
  ref: refs/tags/v*
  workflow: .github/workflows/deploy.yml
  environment: production
  role_permissions:
    - deploy:payments-api:production
  session_duration: short
```

This is an illustrative structure, not the OIDC or policy schema of a specific cloud provider. Claim names, `sub` formatting, and policy conditions differ by issuer and provider. Test actual tokens in a sandbox environment and write policies in the exact syntax of the target service.

Do not use broad wildcards such as any repository or any branch if only one workflow needs the role. Also do not treat `id-token: write` as a direct deploy permission: it only allows the job to request an OIDC token in GitHub Actions. Actual permissions come from the trust policy and role granted by the target service after verifying the token.

## 10. Tokens, runners, and shared data

A narrowly scoped token can still be abused if the job runs on a runner containing other credentials or reads residual data. Therefore, token scope must be evaluated alongside runners, workspaces, caches, and networking.

- Use ephemeral runners for pull requests or untrusted code.
- Separate runner pools for tests, trusted builds, publishing, and deployment.
- Do not store long-lived tokens in runner images or shared configuration files.
- Clean workspaces and temporary files; do not reuse machines containing data from jobs at different trust levels.
- Partition caches; PR jobs must not write caches read by trusted release jobs.
- Restrict egress and permit connections only to required registries/APIs.
- Do not pass tokens or secrets via artifacts, outputs, command lines, or logs.

A job may lack repository write permissions yet still be able to modify files on the runner. If a subsequent job uses the same machine or workspace, that data can influence the release step. Separating jobs establishes a strong boundary only when passed-along data is explicitly defined, verified, and stored with appropriate permissions.

## 11. Reviewing effective permissions and revoking tokens

Configured permissions can be altered by organization, repository, job, application, or cloud role policies. When reviewing, check effective permissions at the target service, not just by reading YAML.

A review process may include:

1. Enumerate active tokens, Apps, bots, service accounts, and workload identities.
2. Identify the owner, repository, job, environment, and target resources for each credential.
3. Read organization- and repository-level permissions; identify the maximum permitted permission level.
4. Read workflow/job permissions and secrets bound to environments.
5. Inspect OIDC trust policies, cloud roles, audiences, claims, and session durations.
6. Cross-reference audit logs to see which tokens/roles were used, by which jobs, and when.
7. Narrow or revoke permissions that are no longer needed; verify impact before removing shared permissions.
8. Record exceptions, approvers, expiration dates, and the next review date.

Revoke tokens when the owner leaves the organization, a bot changes tasks, a credential is suspected of exposure, or permissions are no longer needed. For short-lived tokens, reducing lifetime narrows the abuse window; however, you still need the ability to revoke roles/sessions or disable the token issuer during an incident.

## 12. Common mistakes when scoping tokens

| Mistake | Risk | Remediation |
|---|---|---|
| Using an organization-wide token for a single repository | An incident in one pipeline affects multiple repositories | Restrict repositories and permissions by task |
| Using a long-lived personal PAT in CI | Hard to manage owner, expiry, and revocation; permissions may be broad | Use `GITHUB_TOKEN`, a GitHub App, or workload identity where appropriate |
| Granting `GITHUB_TOKEN` write permissions at the workflow level | Test jobs may inherit unnecessary permissions | Set minimal defaults and declare permissions per job |
| Sharing an organization secret across all repositories | Many pipelines can access the same credential | Restrict repositories or move the secret to an environment/secret manager |
| Using the same cloud role for staging and production | Staging credentials can affect production | Separate roles and policies by environment |
| Overly broad OIDC trust policy | Unintended workflows can assume the role | Constrain issuer, audience, repository, ref, workflow, and environment |
| Assuming declaring an environment automatically restricts all tokens | The job may still hold API permissions or other credentials | Separately check environment protection, token permissions, and IAM roles |
| Inspecting only YAML without checking platform policies | Actual permissions differ from what the reviewer thinks was granted | Cross-check CI config, organization policy, and target service IAM |
| Missing owner or expiry on credentials | Old tokens continue to exist after the need ends | Assign owner, expiration, rotation, and revocation procedures |

## 13. Token scoping design checklist

- [ ] Every token has a clear principal, owner, purpose, and target resource.
- [ ] Organization policy sets appropriate default and maximum permissions.
- [ ] Bot or App tokens access only the necessary repositories.
- [ ] `GITHUB_TOKEN` is scoped per job; test jobs have read-only access where appropriate.
- [ ] Personal PATs are not used as long-lived automation credentials when better options exist.
- [ ] Secrets are placed at the narrowest level possible: organization, repository, environment, or secret manager as needed.
- [ ] Publish, sign, and deploy jobs use separate identities.
- [ ] Staging and production have isolated roles, secrets, and resource scopes.
- [ ] OIDC trust policies validate specific issuers, audiences, subjects, and claims.
- [ ] Protected environments have allowed refs, reviewers, and secrets configured in the platform.
- [ ] Runners and caches are partitioned by trust level; tokens are not persisted in workspaces.
- [ ] Credentials have expirations, rotation/revocation procedures, and usage auditing.
- [ ] Effective permissions are verified on both the CI platform and target services.

Good token scoping ensures each layer grants only the permissions the task requires: the organization sets global guardrails, the repository limits code resources, the job limits actions within the run, and the environment controls credentials and deployment conditions. When layers are consistently configured and verified, a compromised token or job has a smaller blast radius, and teams can trace exactly which credential was used to produce an artifact or modify an environment.
