# Default to Least Privilege and Elevate Only in Jobs That Need It

A CI/CD pipeline performs many tasks: fetching source code, linting, testing, security scanning, packaging, artifact signing, and deploying. Each task requires a different set of permissions. If the entire workflow receives repository write permissions, package publishing permissions, and cloud access, a vulnerability in any single step can become a path to seizing release control.

In the **Identity and Access** section of the `DEVSECOPS_PIPELINE_SECURITY` module, the principle to apply is **default to least privilege and elevate permissions only in the job that actually needs them**. The module scope covers protecting the entire pipeline from source code and workflow definitions through runners, dependencies, secrets, and release artifacts. Therefore, permissions must be bound to the right identity, task, resource, and time of use. Test jobs typically only need to read code. Package publishing jobs need package write permissions. Deployment jobs may need an OIDC identity to receive short-lived credentials from the cloud. These needs should be separated into distinct permission boundaries.

## 1. What is least privilege?

Least privilege is the principle of granting an identity only the permissions required to complete its assigned task, within an appropriate resource and time scope. In CI/CD, an identity may be:

- A user or group authorized to edit workflows, approve pull requests, and release software.
- An automated token issued by the CI platform for a single run or job.
- A service account or workload identity used to access cloud, registry, or deployment systems.
- A runner or build machine with access to networks, filesystems, secrets, and internal services.
- An action, plugin, or script running inside a job and using the token granted to that job.

Applying least privilege is not merely selecting a small scope in a token. You must examine the entire permission path: who creates the identity, who can request credentials, which job receives the credentials, which resources accept them, how long the permissions remain valid, and which logs prove their usage.

A practical model should answer four questions:

1. **Who?** Which identity performs the action: user, job token, service account, or workload identity?
2. **What?** What is the specific action: reading code, writing packages, creating releases, signing artifacts, or deploying?
3. **Where?** Which repository, package, namespace, cloud project, or environment does the permission apply to?
4. **For how long?** Are credentials issued just in time when needed and automatically expired or revoked afterward?

If you cannot identify which specific step a permission serves, that permission must be reconsidered.

## 2. Why shouldn't one broad-permission token be used for the entire pipeline?

Suppose a workflow contains testing, image building, and production deployment steps. If the workflow uses a single token with repository write, package write, and production environment access, every step running inside the workflow becomes a potential point of token use. A flaw in a dependency, build script, or third-party action can leverage the token's permissions to perform unintended actions.

The risk increases when the workflow processes pull requests from forks or unreviewed code. Untrusted code can be executed in the job; if the job holds secrets or broad write tokens, a pull request author may attempt to exfiltrate or abuse those privileges.

Common consequences:

- Modifying or deleting code, tags, releases, or repository configurations.
- Pushing malicious packages or images into the organization's registry.
- Altering artifacts or release metadata.
- Obtaining credentials to access cloud accounts, clusters, or internal systems.
- Bypassing or falsifying verification and approval evidence.
- Using runner privileges to pivot to other resources on the internal network.

Separating permissions by job reduces the blast radius. If a test job has only repository read permissions, compromising that job does not automatically grant package write or deployment privileges. If a deploy job only has permission to request OIDC and assume a cloud role restricted to the production environment, that credential does not need to exist in pull request jobs.

## 3. Distinguishing permission layers in a pipeline

No single permission mechanism covers all of CI/CD. Distinguish platform tokens, external system credentials, runner permissions, and human permissions.

| Permission layer | Examples | How to restrict |
|---|---|---|
| Repository permissions | Read source, write contents, create releases, manage pull requests | Repository-scoped tokens, read-only or exact resource write scopes, branch protection |
| Package/registry permissions | Pull images, push packages, delete tags | Separate read and write, scope by package/namespace, grant only to publish jobs |
| Cloud permissions | Read object storage, update services, deploy workloads | Workload identity/OIDC, per-project and per-resource roles, subject/audience policies |
| Environment permissions | Deploy to staging or production | Environment protection, approvals, branch/ref restrictions, and authorized deployers |
| Runner permissions | Read filesystem, access network, use Docker socket or internal hosts | Isolated, ephemeral runners, network policies, no untrusted jobs on privileged runners |
| Human permissions | Review workflows, approve releases, manage secrets | Dedicated responsibility groups, MFA, required reviews, and auditing of admin actions |

A job can hold a read-only repository token yet still access a secret injected into its environment. Conversely, a token without repository write permissions does not prevent a runner from accessing an internal network. Therefore, treat tokens, secrets, identity federation, filesystems, and networks as independent yet interrelated control layers.

## 4. Setting low defaults and declaring explicit permissions per job

In GitHub Actions, the `permissions` field controls the scope of `GITHUB_TOKEN`. If a workflow declares one or more permissions, any unlisted permissions are set to `none`. If undeclared, default permissions may depend on repository- or organization-level settings. Accordingly, sensitive workflows should declare explicit defaults and require review for any permission changes.

Example setting read-only source as the default:

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Test and build
        run: ./ci/test-and-build.sh
```

In this example, the workflow and the `verify` job only need to read repository contents. `persist-credentials: false` prevents the checkout action from saving the Git credential in the workspace repository configuration after fetching code. SHA placeholders must be replaced with full commit SHAs of reviewed actions.

When a job needs additional permissions, declare the exact scope on that job. For example:

| Need | Potentially needed permission | Appropriate job |
|---|---|---|
| Checkout and test code | `contents: read` | `verify`, `test`, `scan` |
| Download or publish packages to GitHub Packages | `packages: read` or `packages: write` | `consume`, `publish` |
| Upload SARIF reports to Code Scanning | `security-events: write` plus required read permissions | `security-scan` |
| Request an OIDC token from GitHub | `id-token: write` | `deploy` or job needing workload identity |
| Create or update repository contents | `contents: write` | Controlled release/automation job |
| Create releases or update pull requests | Corresponding scope such as `contents: write` or `pull-requests: write` depending on API | Dedicated release/bot job |

Do not grant all of the above permissions to every job. Check action documentation and actual APIs to determine the required scope; an action requesting broader permissions than the job requires is a signal to review or replace it.

### Workflow permissions and job permissions

Workflow-level permissions establish the default for jobs. Permissions declared on a job override that default with the job's specific permission set. When a job declares `permissions`, any scopes omitted from that block are set to `none`, so list all permissions the job actually needs.

For example, if the workflow default is `contents: read`, a publish job can declare `contents: read` and `packages: write`. That job retains source read access while gaining package write access. The verify job does not receive `packages: write`.

Important notes:

- `permissions` applies to the job's `GITHUB_TOKEN`; it does not automatically restrict separate tokens, secrets, or externally supplied credentials.
- `GITHUB_TOKEN` cannot be narrowed per step using a step-level `permissions` block. If two steps require different privilege levels, split them into separate jobs.
- Composite actions run inside the job and inherit that job's permissions. They do not create an independent security boundary.
- A called reusable workflow can preserve or reduce passed permissions; it cannot elevate permissions beyond what the caller grants.
- When an API token is not needed, avoid passing `github.token` or the `GITHUB_TOKEN` variable into scripts/actions.

## 5. Elevating permissions only at the job that needs them

A typical pipeline can be divided into the following permission domains:

| Job | Responsibility | Recommended permissions |
|---|---|---|
| `verify` | Checkout, lint, test, build | `contents: read` |
| `security-scan` | Scan code and dependencies, export reports | `contents: read`; add `security-events: write` if actually uploading SARIF |
| `publish` | Push verified packages/images | `contents: read`, `packages: write` if required by registry |
| `deploy` | Deploy artifacts to cloud | `contents: read`, `id-token: write`; separately constrained cloud role |
| `release-notes` | Create releases or update repository contents | Only the required API scope, typically `contents: write` |

Jobs that do not need write permissions should not have write permissions. Jobs that do not need secrets must not receive secrets. Jobs that do not need production access should not run in an environment holding production secrets or roles.

Separating jobs also improves log readability and auditing: you can determine which job received package write access, which job requested OIDC, and which job executed the deployment. Name jobs and steps after their actual actions so reviewers can easily cross-check them against policy.

### Do not confuse execution conditions with permission boundaries

Conditions such as `if: github.ref == 'refs/heads/main'` can restrict when a job runs, but they do not replace permissions, branch protection, or environment protection. If someone with workflow edit access can remove the condition, the job can run in a different context. Protect workflows with required reviews/CODEOWNERS, branch rules, and controls over who can bypass policies.

In particular, avoid using `pull_request_target` to check out and execute code from untrusted pull requests in a workflow carrying the target repository's privileges. Workflows running in privileged contexts must treat event data and artifacts from untrusted workflows as inputs requiring verification.

## 6. Example: read-only test job, OIDC only on the deploy job

The following example illustrates splitting permissions between a verification job and a deploy job. Actions are pinned with full commit SHA placeholders; replace placeholders with vetted SHAs in a real repository. The deployment script assumes the cloud provider client is configured to fetch an OIDC token from the runner and accepts only the role matching the repository, ref, and environment.

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests and build
        run: ./ci/test-and-build.sh

      - name: Upload candidate artifact
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Download candidate artifact
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify artifact provenance
        run: ./ci/verify-provenance.sh dist/

      - name: Deploy with workload identity
        run: ./ci/deploy-using-oidc.sh dist/
```

Key points in the example:

1. The `verify` job has only `contents: read`. It can check out code and run tests/builds, but lacks permissions to request OIDC or write packages.
2. The `deploy` job runs only after `verify` succeeds and when the event is a push to `main`. This condition is an additional control layer; branch protection and workflow reviews still must be configured.
3. Only the `deploy` job receives `id-token: write`, allowing it to request an OIDC token. This permission does not grant cloud permissions by itself.
4. The cloud provider must enforce a trust policy checking the token's audience and subject, restricting accepted repositories, refs, or GitHub Environments. The cloud role should permit deploying only the necessary service and environment.
5. The `production` environment should enable required reviewers, restrict allowed deploy branches/tags, and manage environment-scoped secrets if any long-lived secrets remain necessary.
6. The verification step must check the digest/provenance of the artifact to be deployed. Do not rebuild a different artifact after verification and deploy the new artifact without rerunning gates.

If a job needs to publish a package, create a separate `publish` job with `packages: write` and pass credentials only to the exact publish command. Do not grant `id-token: write` to the publish job if it does not use workload identity. If a job needs to upload SARIF, only that job receives `security-events: write`; other jobs retain read access.

## 7. OIDC and short-lived credentials

OIDC (OpenID Connect) allows a pipeline workload to prove its identity to a cloud provider or external system without storing a long-lived access key in repository secrets. The job requests an OIDC token, and the provider verifies the issuer, audience, and claims before issuing temporary credentials.

A trustworthy configuration must restrict:

- **Issuer:** Accept only the exact OIDC issuer of the CI platform.
- **Audience:** The token must be intended for the exact expected service or provider.
- **Subject/claims:** Constrain repository, organization, ref, branch, tag, environment, or reusable workflow per policy.
- **Role:** The role grants permissions only on the resources and actions needed by the job.
- **Lifetime:** Temporary credentials have a short lifetime and must never be written to artifacts, caches, or logs.

`id-token: write` only enables a job to request a token from the CI platform. If the cloud trust policy is overly broad—such as accepting any branch in the repository or any workflow in the organization—unintended jobs can still assume the role. Thus, workflow permissions and cloud trust policies must be reviewed together.

If the platform or target system does not yet support OIDC, use temporary secrets or centrally managed credentials with narrow scope and limited lifetime, pass them only to the job that needs them, rotate periodically, and revoke immediately upon suspected exposure. Do not place credentials in caches or artifacts to share across jobs.

## 8. Secrets, runners, and third-party actions

Token permissions are only part of a job's identity. Secrets and the execution environment also determine a job's capabilities.

**Secrets on a need-to-know basis:** Pass secrets only to the step or job that requires them. Better yet, place sensitive secrets in environments with protection rules and required reviewers. Do not expose production secrets to workflows running pull requests from forks or workflows testing untrusted code.

**Runners by trust level:** Ephemeral runners reduce the risk of subsequent jobs inheriting files, processes, credentials, or configurations from prior jobs. For self-hosted runners, separate runner groups by repository and workload type; do not run code from forks on runners with access to internal networks or production hosts. Do not grant Docker/socket administration access unless the job requires it.

**Actions and dependencies:** Third-party actions can access tokens and secrets granted to the job. Pin actions to reviewed commit SHAs, restrict the list of allowed actions, review version updates, and avoid passing broad tokens to actions that do not need them. SHA-pinned actions still require source and code review; version pinning fixes content but does not by itself prove the content is safe.

**Event data:** Do not pass user- or pull-request-controlled data directly into shell commands. Pass it through environment variables or handle it via appropriate libraries, validate inputs, and avoid unsafe interpolation. Do not execute scripts or artifacts produced by untrusted workflows inside jobs holding release privileges without verifying their source and contents.

## 9. Reviewing and auditing permission changes

Workflow permissions are part of security configuration. A small change such as adding `contents: write`, `packages: write`, or `id-token: write` can significantly alter pipeline capabilities.

During pull request reviews, check:

- Was any `permissions` block changed at the workflow or job level?
- Is a new scope tied to a specific step with a clear justification?
- Can write permissions be replaced with read permissions or removed entirely?
- Does any job running fork code, untrusted dependencies, or unvetted actions receive broad secrets/tokens?
- Do OIDC-enabled jobs have cloud trust policies restricting the exact repository, ref, environment, and audience?
- Are any permissions unexpectedly inherited from repository/organization settings?
- Have new actions or reusable workflows been pinned and reviewed?
- Are environment protections, approvers, and deployment logs sufficient for traceability?

Record the identity, workflow run, job, granted permissions, environment, artifact digest, approver, and deployment action. Logs should answer who requested the credential, which job received the role, which resource was modified, and which artifact entered the environment.

Periodically compare declared permissions against permissions actually used. If a job has not used a scope for a long time, evaluate removing it. When a token or secret may have been exposed, revoke the credential, inspect usage activity, and evaluate affected artifacts or environments.

## 10. Least privilege application checklist

- **Defaults:** Does the workflow declare `permissions` explicitly with minimal read permissions?
- **Per job:** Does each job have its own permission block tailored to its task?
- **Separation:** Are test, scan, publish, and deploy jobs separated by permission requirements?
- **Tokens:** Does `GITHUB_TOKEN` have an appropriate scope and lifetime? Are any custom tokens passed unnecessarily?
- **OIDC:** Do only jobs requiring cloud identity have `id-token: write`? Does the trust policy constrain audience, subject, and role?
- **Secrets:** Are secrets available only in the jobs/environments that need them? Can untrusted pull requests access secrets?
- **Runners:** Do jobs at different trust levels share runners or workspaces?
- **Actions:** Are third-party actions pinned to reviewed SHAs and given least privilege?
- **Approvals:** Do production deployments enforce environment protection and required reviewers?
- **Auditing:** Can every deployment be traced back to the person, job, permissions, artifact, and environment?

A security gate should block workflows if a job requests write permissions, OIDC permissions, or sensitive secrets without a clear reason; if a trust policy permits overly broad identities; or if a deployment is not tied to a verified artifact. Exceptions require an accountable owner, scope, justification, and expiration date.

## Conclusion

Defaulting to least privilege reduces the likelihood that a flaw in a test job or third-party action becomes a release incident. Establish read-only permissions as the baseline, split jobs by responsibility, grant package or repository write permissions only at the corresponding job, and grant OIDC only to jobs that need external system access. Combining platform permissions with cloud trust policies, environment-scoped secrets, isolated runners, and artifact auditing establishes clear permission boundaries from code checkout through deployment.
