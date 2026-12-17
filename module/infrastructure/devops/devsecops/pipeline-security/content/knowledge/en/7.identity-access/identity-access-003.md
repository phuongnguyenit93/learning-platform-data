# Source Read, Source Write, Package Publish, and Deploy Are Distinct Permissions

In the **DEVSECOPS_PIPELINE_SECURITY** module, identities and access permissions must be designed around each individual action in the pipeline. Reading source code, modifying a repository, publishing packages, and deploying software are four distinct capabilities. A job that needs to fetch source code to run tests does not need repository write permissions; a package publish job does not need permission to merge code; a deploy job does not necessarily need permission to write packages or modify source code.

If a single token or account holding all of these permissions is shared, any compromised step can become an avenue to alter code, replace packages, or deploy software. Separating permissions helps limit the impact of misconfigurations, malicious dependencies, hijacked actions, or untrusted code in pull requests.

## Learning Objectives

After this lesson, learners can:

- Distinguish source read, source write, package publish, and deploy permissions by resource, action, and scope.
- Identify appropriate identities for human users, service accounts, and workload identities across each CI/CD stage.
- Apply least privilege, short-lived credentials, narrow scopes, and environment-based authorization conditions.
- Separate build, review, publish, and deploy jobs so that no single token owns the entire release chain.
- Design approval, audit, and revocation processes to trace which person or workload performed an action.

## 1. Four permission groups with distinct purposes

Access permissions are always bound to an identity, a resource, and an action. Role or token names are merely how a platform represents that decision. When designing a pipeline, describe permissions with specific questions: which identity is allowed to do what, on which resource, under what conditions, and for how long?

| Permission group | Typical actions | Resources | Usage example |
|---|---|---|---|
| Source read | Clone/fetch, read metadata, download source and commit references | Repository, branch, tag, pull request | A build/test job needs to fetch code to compile and verify. |
| Source write | Push commits, create/update branches or tags, modify repository content | Specific repository and ref | A bot updates version numbers or automation creates controlled changes. |
| Package publish | Upload packages, container images, or release assets; update package metadata | Specific package/namespace/registry | A publish job pushes a gated artifact to a registry. |
| Deploy | Modify running workloads, runtime configuration, or target infrastructure | Environment, cluster, project, subscription, or service | A deploy job delivers a verified digest to staging or production. |

These permissions may be related, but they are not interchangeable. For example, reading a repository does not automatically grant package publish permissions. Writing a package does not automatically allow deploying that package to production. Holding deploy permissions also does not mean an identity is allowed to modify source code or replace artifacts in a registry.

### Distinguishing permissions by practical capability

- **Source read** allows retrieving data from a repository. However, if the repository contains proprietary source code or sensitive configurations, read access must still be restricted by repository and user group.
- **Source write** can alter the content that subsequent jobs will build. This permission can affect all users of the software, so it requires reviews, branch protections, and auditing.
- **Package publish** changes what consumers download. Registry write permissions may allow publishing new versions, overwriting tags, or modifying metadata depending on the system.
- **Deploy** affects running systems. Permission scope must be tied to specific environments and resources; production typically requires approval conditions and additional controls.

Do not bundle these permissions into a single catch-all role such as "CI admin" if the actual task needs only a small subset. If the platform does not provide granular enough roles, add boundaries through separate service accounts, separate projects/namespaces, registry or cloud IAM policies, and separate workflows.

## 2. Human identities, service accounts, and workload identities

Pipelines can perform actions on behalf of humans or autonomously. Clearly identify which identity actually calls the API and where the credential is issued.

| Identity type | Characteristics | Appropriate usage |
|---|---|---|
| Human identity | Tied to an employee/contributor, with MFA/SSO and account lifecycle | Reviews, approvals, role-based administration, and controlled emergency operations. |
| Service account | Account not tied directly to a single person, often using long-lived tokens/keys | Use only when the platform lacks identity federation mechanisms; restrict scope, store in a secret manager, and rotate. |
| Workload identity | Identity issued to a job or workload based on federated tokens, typically short-lived | Accessing cloud, registry, or external services via OIDC/federation with specific trust policies. |
| Integration app | GitHub App, GitLab integration, or SCM app with dedicated permissions | Repository automation via explicitly granted permissions and restricted installation scope. |

Do not use a maintainer's personal account as a pipeline credential. When that person leaves the organization or changes roles, the pipeline may break; additionally, it becomes hard to tell which actions were performed by a human versus automation. Automated identities require their own owner, purpose, scope, lifetime, and revocation process.

### Prefer short-lived credentials

Static tokens and long-lived keys can be copied, exposed in logs, or persist long after a job finishes. When supported by the platform, use OIDC or federation mechanisms so jobs receive short-lived credentials from the target provider.

The provider's trust policy should constrain meaningful claims, such as:

- Correct issuer and audience.
- Specific organization and repository.
- Approved workflow or reusable workflow.
- Appropriate ref or branch state.
- Environment, such as `staging` or `production`.
- Lifetime and permissions on target resources.

Checking only the organization name is too broad if repositories within the organization have varying trust levels. A workflow from an experimental repository should not receive the same cloud permissions as a production release workflow solely because they belong to the same organization.

## 3. Source read permissions

Most build, test, lint, and scan jobs require repository read permissions. This permission is typically sufficient to check out source code and read necessary metadata. Granting additional write permissions just to make a checkout action work is a signal to review the configuration.

Principles to apply:

- Grant read access only to the exact repository and ref scope needed.
- Set default CI token permissions to the lowest level, then declare permissions per job.
- With GitHub Actions, `contents: read` can be used for source checkout jobs; other platforms have equivalent repository-read mechanisms.
- Disable persisting credentials in the Git configuration if subsequent steps do not need to push using that credential.
- Do not grant secrets or read access to other repositories for jobs processing pull requests from forks.
- Use isolated runners so checked-out code cannot read residual credentials from previous jobs.
- Record the repository, commit SHA, and workload identity in build logs to link results back to the source.

Example of a code verification job requiring only repository content read access:

```yaml
permissions: {}

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run checks
        run: ./scripts/verify.sh
```

`<FULL_COMMIT_SHA>` is a placeholder that must be replaced with a vetted full SHA. The example grants no repository write, package publish, or deploy permissions. If the verification script executes code from a pull request, that code must still be treated as untrusted and run on an appropriate runner.

## 4. Source write permissions

Source write is the permission to modify source code or repository state. A bot might need this permission to open dependency update pull requests, update version files, or commit automated results. However, a bot should not have permission to push directly to protected branches if its purpose is merely to propose changes.

Designing safe write permissions:

1. Grant write permissions only on the required repository, not organization-wide unless necessary.
2. Restrict which branches and ref types automation can modify.
3. Prefer opening pull requests for human or automated policy review rather than pushing directly to release branches.
4. Protect branches with required reviews, CODEOWNERS, status checks, and restricted bypasses.
5. Separate source-updating bots from package-publishing and deployment bots.
6. Audit commits, refs, actors, workflow runs, and reasons for changes.
7. Use short-lived tokens and revoke them as soon as the workflow no longer needs write permissions.

For example, a dependency-updating bot may need to read the repository and create branches/pull requests. That bot does not need signing keys or production deployment permissions. If the platform requires `contents: write` to create commits, restrict the token to the corresponding repository and keep branch protection enforced on the target branch.

### Write permission does not mean bypass permission

Some platforms allow accounts with write permission while still enforcing branch protection; certain administrative roles or bypass configurations can override policies. Evaluate both the actor's permissions and the list of actors allowed to bypass. Do not use admin privileges as a convenient shortcut for automation.

If a bot must update branches automatically, create a dedicated workflow with clear policies: allowed file types, target branches, required status checks, review procedures, and rate limits. Do not allow arbitrary content produced by untrusted jobs to be committed into release branches.

## 5. Package and artifact publish permissions

Publishing is the action of pushing a package or image to a registry for other systems to download. This is a write permission into the software supply chain. A malicious package can be widely distributed even when the source repository has not been modified.

A publish job should:

- Run from a revision accepted under release policy.
- Use previously built and verified artifacts, referenced by immutable digest.
- Verify provenance, signatures, SBOM, and security gates before uploading.
- Hold a write token scoped only to the package or namespace being published.
- Lack source repository write permissions if that operation is unnecessary.
- Lack production deployment permissions if publishing only pushes a package to a registry.
- Record package name, version, digest, registry, workflow identity, and publish timestamp.
- Protect against overwriting/deleting versions; prefer registries with immutable version policies or appropriate retention rules.

### Distinguishing publish from registry administration

A publish token should have permission to push packages into a specific namespace. Registry administration permissions may include deleting packages, changing permissions, modifying retention, or managing namespaces; these privileges are far broader than what is needed to upload a release.

For container images, deployments should reference digests rather than mutable tags such as `latest`. For package versions, enforce rules preventing overwrites of published versions or an equivalent verification mechanism. If the registry does not support immutability, record the digest in a release manifest and re-verify it before deployment.

### Example of a dedicated publish job

The following example illustrates a package publish job running after a security gate succeeds:

```yaml
jobs:
  publish:
    needs: [build, security_gate]
    if: ${{ github.ref == 'refs/heads/main' }}
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - name: Download verified artifact
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: release-package
      - name: Verify digest and provenance
        run: ./trusted-tools/verify-artifact --manifest release-manifest.json
      - name: Publish package
        run: ./trusted-tools/publish-package --manifest release-manifest.json
```

The example uses `packages: write` for publishing and `contents: read` to read repository contents if needed. Actions and tools in the example must be pinned or sourced from trusted origins. Checking the `github.ref` string is only one layer; verify that the branch is protected and actual release policies are enforced. The token should not be used to write source or deploy to production.

## 6. Deployment permissions by environment

Deploying alters the state of running systems. Deployment permissions must be restricted to a specific environment, project, cluster, namespace, or service. Staging and production are two separate permission domains; staging credentials must not be able to modify production.

A sound deployment permission model typically includes:

- Separate identities per environment, such as `deploy-staging` and `deploy-production`.
- Permissions restricted to the target cluster/namespace/service being deployed.
- Short-lived credentials, preferring OIDC/federation.
- Trust policies binding repository, workflow, ref, and environment.
- Required reviewers or independent approval for production.
- Deploying only artifacts by verified digest, without rebuilding from source inside the deploy job.
- Auditing approver, executing actor, digest, environment, timestamp, and outcome.
- Scoped and conditional rollback permissions; do not turn rollback into full system administration privileges.

A deploy job does not need `contents: write` or `packages: write` if it only pulls an existing digest from a registry and applies it to an environment. If the target system requires credentials to read the registry, grant read access to the exact package/namespace; do not grant package write permissions just because the same token is used in another pipeline.

### Example deploy with environment protection and OIDC

```yaml
jobs:
  deploy_production:
    needs: [verify_release]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Deploy verified digest
        run: ./trusted-tools/deploy-by-digest
```

This job only requests permission to generate an OIDC token. Cloud IAM or the deployment platform must still verify the token's claims and restrict permissions on production resources. `environment: production` must be configured with required reviewers, branch/tag restrictions, and appropriate protection rules. Declaring an environment in YAML alone does not enforce approvals if the target environment has not been configured.

## 7. Permission matrix by pipeline stage

The following matrix is a reference model. Depending on the platform, an action may require additional metadata read or check-status write permissions; grant only the necessary permissions after verifying technical requirements.

| Stage/job | Source read | Source write | Package publish | Deploy | Secret/credential |
|---|---:|---:|---:|---:|---|
| Pull request validation | Yes, repository-scoped | No | No | No | No sensitive secrets; read-only token. |
| Build and test | Yes | No | No | No | Usually none; if needed, isolated test secrets only. |
| Scan and report aggregation | Yes or artifact read-only | No | No | No | No secrets; narrow-scoped token to upload scan results if genuinely required. |
| Pull request creation bot | Yes | Yes, restricted repository/branch | No | No | Short-lived token or GitHub App token with required permissions. |
| Verify release | Read metadata/source if needed | No | No | No | Read access for artifacts/provenance; no write credentials. |
| Package publish | Read metadata/source if needed | No | Yes, specific package/namespace | No | Short-lived registry write token; no deploy permissions. |
| Deploy staging | No source write needed | No | No; artifact read only if needed | Yes, staging | Dedicated staging OIDC/credential. |
| Deploy production | No source write needed | No | No; artifact read only if needed | Yes, production | Production OIDC/credential after approval. |

A single token having all permissions—source read/write, package publish, and deploy—usually indicates that stage boundaries are not properly designed. If a tool forces the use of an over-privileged credential, consider an intermediary proxy/service executing narrow operations, or change the integration approach to separate identities.

## 8. Separating permissions in GitHub Actions

GitHub Actions provides `GITHUB_TOKEN` whose permissions can be declared via `permissions`. When a permission is specified, unlisted permissions are set to `none` by the platform's mechanism. You can set default permissions at the workflow level and then restrict or minimally expand them in individual jobs.

Example structure separating three task groups:

```yaml
permissions: {}

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Build source
        run: ./scripts/build.sh

  publish:
    needs: [build, security_gate]
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - name: Publish verified package
        run: ./trusted-tools/publish-package

  deploy:
    needs: [publish]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Deploy approved digest
        run: ./trusted-tools/deploy-by-digest
```

This is a structural outline; artifact/digest passing and provenance verification mechanisms between jobs must be added. `security_gate` must be an actual job whose outcome is verified. The `publish` job must verify the exact artifact before writing to the registry. The `deploy` job must retrieve the published digest and re-verify it; do not assume `needs: publish` automatically proves the package is safe. Executing tools must come from controlled images or sources.

The `contents`, `packages`, and `id-token` permissions represent different capabilities. `id-token: write` only allows the workflow to request an OIDC token; actual cloud permissions are determined by the provider's trust policy and IAM. Do not grant `id-token: write` to every job if only the publish or deploy job needs federation.

## 9. RBAC, ABAC, and resource scope

RBAC (Role-Based Access Control) assigns permissions by role, such as reader, contributor, maintainer, package publisher, or deployer. This is easy to manage when roles are stable and responsibilities can be clearly defined.

ABAC (Attribute-Based Access Control) adds conditions based on attributes of the identity, resource, and context. For example, a workload may only deploy if the repository matches, the workflow is approved, the ref belongs to a protected branch, the environment is staging or approved production, and the token is within its valid lifetime.

| Mechanism | Strengths | Limitations to note |
|---|---|---|
| RBAC | Easy to understand, assign, and audit by role | Overly broad roles can bundle unnecessary permissions. |
| ABAC / conditional policy | Restricts by repository, ref, environment, actor, and runtime conditions | Requires consistent attribute and policy management; misconfiguration can unexpectedly expand access. |
| Resource-scoped token | Limits token to a specific repository, package, or project | Requires tracking token lifecycle and ensuring scope is not altered. |
| Environment protection | Adds approvals and conditions before issuing deployment credentials | Effective only when both environment and trust policies are configured properly. |

Combine RBAC with contextual conditions. For example, a person with the deployer role can still only deploy to production when the request is approved and the artifact digest passes policy. A workload identity is only allowed to deploy from a specific release workflow, not from any workflow in the organization.

## 10. Separation of duties and preventing self-approval

Separation of duties (SoD) reduces the risk of a single identity both creating a change and approving/releasing that same change. In CI/CD, responsibilities can be separated as follows:

- Code authors propose changes; reviewers or CODEOWNERS evaluate sensitive modifications.
- Build/test jobs produce outputs; security gates evaluate results against policy.
- Publish jobs use a dedicated registry token after gates pass.
- Authorized humans or policies approve production; deploy jobs use a separate workload identity.
- Permission administrators and audit log administrators should not be the same role without independent oversight.

Not every organization needs manual human approvers for every release. Policy-based automated approvals can be used, provided the conditions are independent, auditable, and cannot be controlled by the code being evaluated. For example, a workflow from a pull request must not be allowed to modify conditions to bypass its own security gate.

For emergencies, break-glass procedures must have a dedicated identity, time limit, justification, independent audit, and post-incident review. Do not use a shared administrative account across multiple people, as doing so destroys accountability.

## 11. Lifecycle of granting, reviewing, and revoking permissions

Permissions must be managed from creation to revocation. A token once needed for an old release may no longer be appropriate after pipeline changes. Employee, service account, and application identities can also outlive their actual operational need.

A lifecycle management process should include:

1. **Request:** specify owner, purpose, resources, actions, and required duration.
2. **Approval:** an authorized person confirms the permissions fit the task; sensitive permissions require independent review.
3. **Provisioning:** use the narrowest role and scope, preferring short-lived tokens or workload identities.
4. **Monitoring:** record usage, accessed resources, authentication failures, and privileged actions.
5. **Periodic review:** compare effective permissions against job duties; remove unused or excessive permissions.
6. **Revocation:** disable tokens, keys, app grants, or memberships upon expiration, role change, suspected credential exposure, or workflow retirement.
7. **Verification:** confirm old credentials no longer work and no unauthorized copies remain.

Do not inspect only the secret list in the repository. Review IAM permissions, deploy keys, OAuth grants, app installations, runner groups, environment reviewers, and roles in registries/clouds as well. Removing a token from a secret manager while permissions still remain via another app or service account leaves the risk unresolved.

## 12. Audit and permission evidence

Every critical action must link identity, permissions, resource, and outcome. A log stating only "workflow succeeded" is insufficient to prove who published a package or which artifact was deployed.

Audit information should include:

- Human identity or workload identity performing the action.
- Credential issuer, scope/role, and claims used for authentication.
- Repository, commit SHA, workflow identity, run ID, and environment.
- Package name, version, registry, and digest upon publishing.
- Artifact digest, provenance, signature, and security gate results.
- Target resource, deploy action, approver, and deployment outcome.
- Timestamps of credential issuance, usage, expiration, or revocation.
- Bypass events, exceptions, denials, and policy changes.

Send audit logs to a system independent of the repository and deployment environment. Restrict log modification/deletion permissions; synchronize clocks and preserve identifiers to correlate across SCM, CI, registry, cloud IAM, and deployment systems.

## 13. Common authorization mistakes

| Mistake | Impact | Remediation |
|---|---|---|
| Using one personal PAT for the entire pipeline | Permissions depend on a user account and may be overly broad | Use a GitHub App, service identity, or workload identity with dedicated scope. |
| Build token having `contents: write` | Code running in the build can modify the repository | Grant only `contents: read` for builds; separate PR/commit-creating jobs. |
| Publish token having registry admin privileges | Publish job can delete packages or alter permissions | Grant write access only to specific packages/namespaces; separate registry administration. |
| Sharing deploy tokens across staging and production | Compromising staging can affect production | Dedicated identities and trust policies for each environment. |
| Reporting jobs holding production secrets | Report parsers or actions can expose credentials | Do not pass secrets; if report upload is needed, use a dedicated token scoped only to writing results. |
| Granting OIDC to every job | Unintended workloads can request credentials | Grant `id-token: write` only to jobs requiring federation and constrain claims on the target side. |
| Using mutable package tags for deployment | Artifacts can be replaced after verification | Use digests, signatures, and provenance; verify before deploy. |
| Allowing bots to bypass branch protection | Bots can push unreviewed changes to main branches | Have bots create PRs and follow status checks/reviews like other changes. |
| Failing to review app installations and deploy keys | Permissions outside CI tokens can still write code or deploy | Inventory and audit all identities, apps, keys, and grants. |

## 14. Pipeline permission design checklist

- [ ] Inventoried human identities, service accounts, apps, and workload identities.
- [ ] Source read permissions are separated from source write permissions; build/test jobs have read-only access where appropriate.
- [ ] Source-writing bots operate only on necessary repositories/refs and obey branch protection.
- [ ] Publish permissions are restricted by package/namespace; exclude registry administration or production deployment privileges.
- [ ] Deploy permissions are restricted by environment and target resource; staging and production use separate identities.
- [ ] Every job declares minimal token permissions; unused permissions are set to none or equivalent.
- [ ] Secrets are passed only to jobs that need them, with appropriate scope and lifetime.
- [ ] OIDC trust policies bind required issuer, audience, repository, workflow, ref, and environment.
- [ ] Artifacts are verified by digest, signature, provenance, and security gates before publish/deploy.
- [ ] Independent approvals or policies exist for sensitive actions, and break-glass processes are controlled.
- [ ] Audit logs link actor/workload, scope, artifact digest, package, environment, and action outcome.
- [ ] Permissions, tokens, app grants, deploy keys, and service accounts are periodically reviewed and revoked.

If a permission lacks a clear owner, purpose, or expiration, review it before granting. For existing permissions, document the resource, potential attack paths, impact level, and steps to narrow access.

## Conclusion

Source read, source write, package publish, and deploy are distinct capabilities tied to different resources and risks. Secure pipelines grant read permissions to build jobs, write permissions to automation that needs to modify source, publish permissions to release jobs, and deploy permissions to workloads authorized to act on each environment. When these permissions use dedicated identities, narrow scopes, short-lived credentials, appropriate approvals, and complete auditing, compromising a single step is far less likely to cascade across the entire release chain.
