# Distinguishing User Identity, Job Identity, and Service Accounts

CI/CD pipelines perform work under multiple types of identities. An engineer may approve a pull request or trigger a deployment; a job may fetch source code, build an artifact, or request a token; a service account may push packages to a registry or access cloud resources. If these identities are conflated, a test job might receive a user's privileges, a shared token might outlive its need, or a service account might be granted permissions beyond the scope of a single pipeline.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, it is necessary to clearly distinguish human identities, workload/job identities, and service accounts; authenticate identities before granting permissions; restrict permissions by task; manage credential lifecycles; and record which person or component performed an action. The goal is for every operation in the pipeline to have an identifiable identity, least privilege, and audit evidence.

## 1. Three types of identities in a pipeline

| Identity type | Who or what uses it? | Examples | Primary purpose |
|---|---|---|---|
| Human identity | Engineers, reviewers, release managers, administrators | Corporate account, Git provider account with MFA | Sign-in, review, approval, administration, and triggering tasks |
| Job/workload identity | A specific workflow, job, runner, or workload | CI job OIDC token, cloud workload identity | Prove which job is requesting permissions to execute an automated task |
| Service account / service principal | An application or automated component needing access to other systems | Kubernetes service account, cloud service principal, publish bot | Represent an application or automated function when accessing an API, registry, or resource |

These three identity types can be linked together, but they should not be substituted arbitrarily. A user may approve a release; the release job then uses a workload identity to request publish permissions; the target service may map that workload identity to a service principal or resource permissions. Logs must retain both the approver and the workload identity performing the operation.

### 1.1. Human identity

A human identity represents an individual. A corporate identity management system or Git provider authenticates the user, typically via password, security key, passkey, or MFA. User permissions should reflect job responsibilities and be granted through groups or roles with designated owners.

Key controls:

- Enable MFA, prioritizing phishing-resistant methods for accounts with administrative or release privileges.
- Use SSO and centralized account lifecycle management processes whenever possible.
- Do not share accounts among multiple people; every action must be tied to a specific individual.
- Separate administrative, review, release approval, and production operations permissions.
- Review group memberships, bypass permissions, and accounts that no longer need access.
- Use independent approval for high-risk operations; the change author should not self-approve their own exceptions if policy requires separation of duties.

MFA verifies the user at sign-in, but it does not automatically restrict the permissions of tokens or jobs triggered by that user. Workflows still need separate policies to define allowed branches, environments, artifacts, and permissions.

### 1.2. Job/workload identity

A job identity represents a specific execution or an automated workload. It can be generated dynamically when a job starts and constrained by attributes such as organization, repository, workflow, branch, environment, runner, or token audience.

A good workload identity has the following characteristics:

- Bound to a specific workload, rather than a shared secret used across all pipelines.
- Short-lived and used only for the required duration.
- Granted permissions only for the necessary resources and actions.
- Verifiable via issuer, audience, subject, and relevant claims.
- Revocable or blockable by modifying the trust policy when abuse is detected.

A job identity must be treated as a distinct principal in the authorization system. Do not assume a job is trustworthy solely because it runs on an organization-managed runner; verify the source code the job executes and the conditions under which that identity was issued.

### 1.3. Service accounts

A service account is an identity that does not represent a specific person, typically provisioned for an application or automated function. Examples include a service account that pushes packages to a registry, a bot that creates releases, or a service principal that accesses storage.

Service accounts often outlive a single job. If static keys or passwords are used, credentials can be copied and continue to be used after the job ends. Therefore:

- Create separate accounts per application, environment, or function; avoid a single shared over-privileged account.
- Prefer binding service accounts to workload identities or federation mechanisms instead of long-lived keys.
- If static secrets are mandatory, store them in a secret manager, restrict which users/jobs can retrieve them, set expiration dates, rotate them, and maintain a revocation procedure.
- Assign an owner, purpose, permission scope, and review date for each account.
- Do not use a service account as an interactive user account or for manual sign-ins outside authorized workflows.

A service account can serve as the mapping target of a workload identity. In that case, the workload identity proves which job is running; the trust policy decides which jobs are allowed to receive the permissions associated with the service account.

## 2. Distinguishing authentication and authorization

**Authentication** answers "who or what is requesting access?". It verifies the user, job, or service account through credentials and identity proof.

**Authorization** answers "what is that entity allowed to do?". After authentication, the system checks roles, policies, resources, actions, and contextual conditions before permitting the operation.

For example, a job may authenticate successfully with an OIDC token, yet still be denied write access to a production registry if the policy only grants read access. Conversely, if a service principal has a storage-write role but its token is invalid or expired, the request must still be rejected.

Both layers should be evaluated:

1. Is the identity verified by a trusted issuer or system?
2. Is the token issued for the correct audience and workload?
3. Are the repository, branch, workflow, and environment within the allowed scope?
4. Does the role contain only the necessary actions and resources?
5. Is the token still valid, unrevoked, and used within the proper context?

## 3. Separating permissions by pipeline function

A pipeline typically performs multiple operations with different risk levels. The same token or service account should not be used for all of them.

| Function | Typically required permissions | Permissions to avoid |
|---|---|---|
| Pull request testing | Read source code and required dependencies | Repository write, package publish, artifact signing, deploy |
| Candidate build | Read source and dependencies; write temporary artifacts to a dedicated area | Writing official releases or accessing production |
| Package publish | Write to the specific package/namespace and read required metadata | Full registry administration or modifying the repository |
| Artifact signing | Call signing service or generate attestations per policy | Raw signing key access or using the signing identity in test jobs |
| Staging deploy | Modify designated staging resources | Full cloud administration or production access |
| Production deploy | Execute approved deploy operations on target resources | Modifying trust policies, managing identities, or altering audit logs |

Separating roles by task limits the blast radius. If a test job is compromised, a read-only source token should not allow publishing packages. If a publish job is compromised, that identity should not have permissions to modify cloud configurations or deploy directly to every environment.

## 4. Granting least privilege in GitHub Actions

In GitHub Actions, `GITHUB_TOKEN` is generated for a single workflow run, and permissions can be configured at the workflow or job level. Default permissions should be set to the minimum level and supplemented only at the specific job that needs them.

Example of a test job that only needs to read the repository:

~~~yaml
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./ci/test.sh
~~~

A test job does not need repository write or deployment permissions. If the job checks out code from a pull request, scripts and dependencies must still be treated as unvetted code; read-only permissions do not make the runner completely safe.

For a job that needs to request a workload identity via OIDC, grant `id-token: write` only on that job. This permission allows the job to request an OIDC token; it does not grant cloud permissions by itself. The cloud provider or target service must verify the token and enforce a trust policy before granting resource access.

~~~yaml
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived workload identity
        run: ./ci/request-cloud-identity.sh
      - name: Deploy approved artifact
        run: ./ci/deploy-by-digest.sh
~~~

This is an illustrative structure. Federation scripts and configurations must be implemented according to the cloud provider's documentation. Production jobs must enforce trigger conditions, environment protection, and artifact digest/provenance verification. Do not set `id-token: write` at the workflow level if only a single deploy job requires this permission.

## 5. Using OIDC federation instead of long-lived credentials

OIDC federation allows CI/CD to issue short-lived identity tokens for workloads. The cloud provider or target service verifies the token from a trusted issuer, checks claims, and maps valid workloads to a role or service account.

Overview flow:

~~~mermaid
sequenceDiagram
    participant J as CI job
    participant I as OIDC issuer
    participant C as Cloud identity provider
    participant R as Cloud resource
    J->>I: Request token for audience
    I-->>J: OIDC token with workload claims
    J->>C: Send token for federation
    C->>C: Verify signature, issuer, audience, subject, and policy
    C-->>J: Short-lived credentials per allowed role
    J->>R: Execute action within scope
~~~

Trust policies must enforce specific constraints:

- **Issuer:** only accept the issuer of the configured CI platform.
- **Audience:** only accept tokens issued for the intended target service.
- **Subject:** restrict repository/project, branch, tag, or environment using claims supported by the provider.
- **Workflow identity:** if a claim identifying the workflow or reusable workflow is available, use it to restrict the workflow source.
- **Role/resource scope:** grant only the actions and resources required by the job.
- **Lifetime:** use short-lived credentials and do not store tokens in artifacts, caches, or logs.

Do not create a trust policy that checks only the organization or issuer while ignoring repository, branch, and workflow. If every repository in the organization can assume the same production role, a pull request in a low-criticality repository could become a path to broad privileges.

OIDC reduces the need to store static keys, but it does not eliminate the risk of malicious code running in a job. If a job has permission to request a token and untrusted code executes in that job, the code may attempt to obtain or use the token. Therefore, grant OIDC permissions only after controlling the code source and job execution conditions.

## 6. Managing service account secrets and credentials

Not all systems support OIDC or federation. When static credentials must be used:

- Store secrets in a secret manager or the CI platform's secret store; never commit them to repositories, Docker images, or configuration files.
- Scope secrets by repository, environment, and job; do not share a single secret across multiple projects.
- Do not expose secrets to workflows processing pull requests from forks or unvetted sources.
- Pass secrets via mechanisms supported by the platform, avoiding command-line arguments or outputs that could be logged.
- Rotate periodically and immediately upon suspected exposure; revoke the old version after verifying the cutover.
- Record the owner, purpose, permissions, expiration date, and emergency revocation procedure.

Masking secret values in logs is only a mitigation against accidental leakage. Malicious code in a job can still read secrets and exfiltrate them via network, files, caches, or artifacts. Therefore, the most important control is restricting which jobs can receive secrets and not running untrusted code in the same context.

## 7. Human approvals and automated identities

A release may require human approval while being executed by a job. These two roles must be recorded separately:

- The approver confirms the change, artifact, environment, and deployment timing.
- The workflow/job identity proves the automated component performing the operation.
- The service account or role in the target system provides permissions to execute the specific action.

Do not share a reviewer's personal token with a deploy job. Do not use an MFA-enabled user account as an automated credential stored in the pipeline. Instead, the workflow uses a separate workload identity after approval conditions are met.

For production operations, consider:

- Environment protection requiring appropriate reviewers.
- Separating the release creator from the approver if the risk level requires it.
- Restricting branches/tags allowed to deploy.
- Tying approval to a specific artifact digest, avoiding approval of mutable version names.
- Recording the approver, timestamp, reason, and executing workload identity.

## 8. Separating identities by environment

Staging and production typically have different assets and risk levels. A single service account with permissions across both environments should not be shared if separation is possible.

| Environment | Recommended identity | Example permissions |
|---|---|---|
| Development | Separate workload identity or service account | Create/delete test resources in a development project |
| Test/Staging | Staging deploy identity | Update workloads, read staging configurations and secrets |
| Production | Separate production deploy identity, granted via environment policy | Deploy verified artifacts into specific namespaces or resources |
| Signing | Separate signing identity, isolated from deploy | Call signing service or create attestations per policy |

Separating identities reduces the blast radius when a credential is compromised. Do not merely separate account names; separate roles, secret scopes, trust policies, network access, and administrative privileges.

## 9. Identity and credential lifecycle

Every identity must be managed from creation to revocation:

1. **Request:** state the purpose, owner, workload or user, required resources, and actions.
2. **Approval:** the resource owner or identity team confirms the permission scope.
3. **Provisioning:** create the principal/role, configure appropriate trust policies and credentials; prioritize short-lived credentials.
4. **Usage:** allow only the intended workload or user in the proper context; log audit events.
5. **Review:** verify effective permissions, usage activity, owner, and ongoing need.
6. **Revocation:** disable role bindings, tokens, keys, or accounts when no longer needed or when abuse is suspected.

An identity without an owner, a credential without an expiration, or a service account with no clear activity is a signal for review. Deleting an account before identifying dependencies can disrupt pipelines; migrate workloads to a new identity and verify before revoking the old account.

## 10. Auditing actions by identity

Audit logs should show both the initiator/approver and the executing workload. At a minimum, record:

- User ID or actor triggering and approving.
- Repository/project, event, branch/tag, and commit SHA.
- Workflow revision, job ID, runner identity, and environment.
- Workload identity issuer, subject, audience, and mapped role when provided by the platform.
- Service account/service principal and accessed resources.
- Action performed, timestamp, result, and correlation ID.
- Artifact digest, provenance, and related deployment run.

Do not log raw tokens or secrets. Protect logs from modification by the pipeline and forward them to a centralized system with separate access controls. Monitor signals such as a service account performing interactive sign-ins, tokens used from unexpected repositories or branches, sudden privilege expansion, credentials continuing to be used after a job completes, or a staging identity accessing production.

## 11. Responding when an identity or credential is abused

When anomalous identity activity is detected:

1. Identify the principal, token, issuer, subject, role, and accessed resources.
2. Stop the affected job or workflow; restrict the trust policy if the workload identity could continue receiving credentials.
3. Revoke compromised tokens, sessions, keys, or service accounts; rotate static secrets.
4. Inspect audit logs across CI/CD, the identity provider, cloud, registry, and target environments.
5. Determine the permission scope available to the identity and search for unauthorized changes.
6. Recreate the identity with a reviewed owner, scope, and trust policy; do not reuse potentially compromised credentials.
7. Verify artifacts and deployment state before reopening the release flow.

If a compromised credential had broad permissions, inspect every resource within that scope, even if logs do not immediately show access. Revoking credentials does not replace investigating actions taken prior to revocation.

## 12. Identity and permission review checklist

- [ ] Human identities are individual, protected with appropriate MFA/SSO, and periodically reviewed.
- [ ] Job/workload identities are scoped by repository, workflow, branch, or environment.
- [ ] Service accounts have clear owners, purposes, and permission scopes.
- [ ] Personal tokens are not used as automated credentials in pipelines.
- [ ] Jobs testing unvetted code have no secrets or publish/deploy permissions.
- [ ] Token permissions are declared minimally per job.
- [ ] OIDC trust policies validate issuer, audience, subject, and necessary workload claims.
- [ ] Short-lived credentials are prioritized; static secrets have scopes, expiration, rotation, and revocation procedures.
- [ ] Publish, signing, staging, and production identities are separated by function.
- [ ] Human approvals and executing workload identities are recorded separately.
- [ ] Audit logs link actor, job, principal, resource, artifact digest, and action.
- [ ] Revocation and investigation procedures exist when tokens or accounts are abused.

## Conclusion

Human identities, job identities, and service accounts represent distinct subjects in a pipeline and must be authenticated, authorized, and audited separately. Users review or approve; job identities prove the running workload; service accounts or roles provide permissions on target systems. By separating these roles, granting least privilege, prioritizing short-lived credentials, and linking audit logs to commits, workflows, artifacts, and environments, teams can limit blast radius and clearly trace who approved and which component performed each operation.
