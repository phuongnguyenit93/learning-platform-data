# Restricting Deployment Identities by Environment and Resource

In the `DEVSECOPS_PIPELINE_SECURITY` module, the deployment step is one of the highest-privilege operations in the pipeline. A deploy job can modify running workloads, network configurations, secrets, access permissions, databases, or cloud resources. If all environments share a single service account or a role with broad administrative privileges, a flaw in a staging workflow, pull request, or third-party action can become a pathway into production.

Deployment identities must be restricted by **environment**, **resource**, **action**, **caller**, and **time**. A staging job may only affect staging; a production job only receives a production role after ref, workflow, artifact, approval, and policy have been verified. Even when an identity can deploy, it should only update the exact service/namespace/cluster or resource group required. Never use one shared credential for build, publish, signing, and deploy.

## 1. Why Separate Identities by Environment?

Development, test, staging, and production environments have different sensitivity levels. They typically contain different data, network routes, secrets, and resources of varying value. Sharing one identity across all environments eliminates security boundaries: any job holding that credential can affect every environment to which the identity is granted access.

Common risk scenarios:

- A test job uses the same cloud access key as a production job and inadvertently receives production deploy permissions.
- A staging workflow can assume a production role because the trust policy only checks organization or repository, not environment/ref.
- A Kubernetes service account with `cluster-admin` permissions is used across all namespaces.
- A deploy token has permission to modify all applications, secrets, and network policies in a cluster even though it only needs to update one deployment.
- A pull request alters a deploy script or third-party action and then runs in a job holding production credentials.
- An artifact publishing job is also granted deploy permissions, allowing a compromise at the publish step to alter production.
- A long-lived static credential sits on a runner, gets read from the workspace or logs, and is reused outside the pipeline.
- Approval granted for staging is reused by the pipeline to deploy to production.

Separating identities limits damage when a job, runner, or workflow is compromised. If a staging credential is leaked, it should have no permission to read production secrets or modify production resources. If a deploy role is only allowed to update a single service, a flaw in that job should not allow creating administrative users or modifying the entire cloud account.

## 2. Distinguishing Identity, Permission, and Resource Scope

Identity answers "who or which workload is performing the action?". Permission answers "what is that identity allowed to do?". Resource scope answers "which objects do those permissions apply to?". All three must be constrained simultaneously.

| Component | Question to answer | Example |
|---|---|---|
| Principal/identity | Who calls the API or assumes the role? | GitHub Actions workflow, service account, managed identity |
| Authentication | What evidence verifies the identity? | OIDC token, workload identity, certificate, or temporary credential |
| Authorization | Which actions are permitted? | Update deployment, read config, restart service |
| Resource scope | Where do the actions apply? | One project, resource group, cluster, namespace, or service |
| Conditions | When may the identity be used? | Protected repository/ref/environment/workflow |
| Session lifetime | How long do the privileges persist? | Credentials live only as long as the job requires |
| Audit context | How are actions traced? | Run ID, commit SHA, workflow identity, role session, and deployment ID |

Do not stop at creating a separate role for production. If that role has `*` across all resources or IAM administration privileges, separating role names does not achieve least privilege. Constrain specific actions and resources, and inspect indirect permissions through groups, inherited roles, policy attachments, or service account bindings.

## 3. Identity Matrix by Environment

Each environment should have its own identity and policy. Identity names should reflect purpose, environment, and owning system for easy review and auditing.

| Environment | Example identity | Typical permissions | Key restrictions |
|---|---|---|---|
| Development | `ci-deploy-dev` | Update dev workloads, read dev configs | No staging/production access; no IAM administration |
| Test/QA | `ci-deploy-test` | Update test namespace, run test migrations | Test resources only; synthetic or controlled data |
| Staging | `ci-deploy-staging` | Update staging services and corresponding configs | Accepts only gate-passed artifacts; no production secrets |
| Production | `ci-deploy-prod` | Update designated production services | Requires protected ref, approval, artifact digest, and short-lived session |
| Disaster recovery | `ci-deploy-dr` | Operate on DR resources per procedure | Enabled only in emergency workflow/approval, with separate audit |

You do not need to create a new identity for every minor operation if the system already has ways to constrain permissions by resource. However, identities across environments with different risk levels must be cleanly separated. Separate role names that share a static key or can assume one another do not provide real isolation.

The matrix must also include supporting resources. For instance, staging deploy may need to read staging secrets, write staging deployments, read the image registry, and access the staging database migration endpoint. It does not need to read production secrets, modify production DNS, or create IAM roles.

## 4. Restricting by Resource and Action

An identity should only be granted the exact APIs/actions needed to complete a specific task. Decompose the deployment process into actual operations rather than granting broad administrative privileges.

Example for a containerized service:

| Task | Permissions potentially needed | Permissions to avoid |
|---|---|---|
| Read artifact | Pull image by digest from registry | Delete images or administer entire registry |
| Update workload | Patch designated deployment/service | Create clusters, modify all namespaces, or `cluster-admin` |
| Read config | Read config/secrets of the exact service and environment | List/get all secrets in the cluster |
| Monitor rollout | Read deployment/pod status of the service | Modify nodes, network policies, or admission controllers |
| Run migration | Invoke designated migration job/schema | Full database DBA privileges if unnecessary |
| Rollback | Restore revision/service per policy | Delete namespaces or make cluster-wide changes |

Permissions must be constrained by resource ARN/ID, namespace, project, resource group, or label selector depending on the platform. Avoid wildcard resources when the platform supports resource-level scoping. If an API does not support narrow enough scoping, consider separating services, using an intermediate deployment controller, or placing a policy layer to validate requests.

Never grant permission to create or modify IAM roles to a deploy identity. Permission to change identities/policies can allow a principal to escalate its own privileges. Separate infrastructure administration and access management from application deployment privileges.

## 5. Using Workload Identity/OIDC Instead of Long-Lived Credentials

Static credentials such as access keys, service principal secrets, or long-lived kubeconfigs can be copied and used outside the pipeline. When supported by the platform, prefer workload identity federation/OIDC so jobs exchange a time-limited token for temporary credentials.

General flow:

1. The CI platform authenticates the workflow/job and issues an OIDC token.
2. The job sends the token to the cloud/provider identity endpoint.
3. The provider validates issuer, audience, subject, and configured claims.
4. If the trust policy passes, the provider issues short-lived session credentials for the designated role.
5. The job uses the session to deploy within the exact resource scope.
6. The session expires or is revoked per provider mechanism; audit logs record principal and session context.

OIDC does not automatically enforce least privilege. If the trust policy only checks issuer or organization, many workflows can obtain the same role. If the role has broad permissions, even short-lived credentials can cause major damage during their validity window. Both source identity and role permissions must be constrained.

Claims to evaluate by platform:

- `iss`: issuer must be an approved CI provider.
- `aud`: audience must target the exact cloud/provider/service.
- `sub`: subject must bind repository, branch/tag, or environment per policy.
- Repository/owner identity: allow only the designated repository.
- Ref/event: only protected branches or release tags; deny forks/PRs for production roles.
- Workflow identity: restrict which workflow files/reusable workflows can request the role.
- Environment: grant production roles only when the job runs in an environment with protection rules.

Specific claims and verification capabilities vary by provider. Do not copy a trust policy verbatim from another environment without verifying actual tokens and provider semantics.

## 6. Binding Deploy Identity to Environment Protection

An environment is part of the trust boundary. With GitHub Actions, you can declare an environment in a job and configure required reviewers, allowed branches/tags, wait timers, or corresponding protection rules in repository settings.

Production job example:

```yaml
permissions: {}

jobs:
  deploy-production:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: [self-hosted, production-deploy]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify release artifact
        run: ./ci/verify-release-artifact.sh
      - name: Obtain production workload identity
        run: ./ci/exchange-oidc-token.sh
      - name: Deploy approved digest
        run: ./ci/deploy-by-digest.sh
```

This is an illustrative skeleton; `production` must have protection rules configured in repository settings, not merely declared in YAML. Tags must be protected by rulesets, and the job must verify commit, provenance, test evidence, signature, and digest before deploying. `<self-hosted, production-deploy>` are only routing labels; runner groups, provisioning, and administrative permissions must be restricted so PRs cannot use production runners.

Environment approvals must be tied to release context and artifact digest. If the artifact changes after approval, require re-evaluation. Staging approval does not substitute for production approval. Do not store production credentials in shared repository secrets if only one environment needs them.

## 7. GitHub OIDC Trust Policy Example

A strong trust policy restricts a production role to a specific release workflow, specific repository, and protected environment/ref. Claim structures and mapping to provider conditions vary; the example below illustrates control logic only, not a policy JSON for direct use on a specific cloud.

```text
ALLOW assume production-deploy-role WHEN:
  issuer == approved_ci_issuer
  AND audience == production_identity_audience
  AND repository == "acme/payments-api"
  AND workflow == ".github/workflows/release.yml"
  AND ref is a protected release tag
  AND environment == "production"
  AND event is an approved release event
DENY otherwise
```

If a provider only supports certain claims in trust conditions, use a combination matching provider documentation and protect workflows/environments on the CI platform. Ensure the role cannot be assumed from another workflow solely because it resides in the same repository. With reusable workflows, verify claims representing caller/callee exactly as issued by the provider.

Never use overly broad subject patterns such as any branch in an organization for a production role. Do not allow `pull_request`, `pull_request_target`, or `workflow_dispatch` from arbitrary refs to assume production roles. If emergency deployment is needed, create a dedicated break-glass procedure with approval, expiration, auditing, and minimal privileges.

## 8. Separating Identities by Service and Task

Even within production, workloads may need different permissions. A frontend deploy identity should not read backend database credentials; a migration job should not have permission to change network policies or IAM.

Separation example:

| Identity | Scope | Task |
|---|---|---|
| `prod-deploy-api` | API deployment/service in namespace `payments` | Update image digest and roll out API |
| `prod-deploy-web` | Web deployment/service in namespace `frontend` | Update frontend and check rollout |
| `prod-migrate-payments` | Database migration endpoint/schema `payments` | Run approved migrations |
| `prod-read-observability` | Metrics/logs/health endpoints | Post-deployment verification, no workload changes |
| `prod-rollback-api` | Roll back API to a stored revision | Restore previous version per procedure |

Each identity does not necessarily need a static credential. You can use the same federation mechanism while mapping to separate roles/service accounts per job. The goal is to separate permissions and usage conditions, not merely names.

## 9. Restricting Kubernetes RBAC by Namespace and Resource

For workloads running on Kubernetes, a deploy identity typically interacts with the Kubernetes API using a service account or credentials issued via cloud identity mapping. Avoid granting `cluster-admin` to application pipelines when they only need to update a few resources in a namespace.

Example Role allowing only reading and updating a Deployment in the `payments` namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ci-deploy-payments
  namespace: payments
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["payments-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

A RoleBinding should bind this Role to the exact service account/identity issued to the production deploy job. `resourceNames` can constrain some operations by resource name; verify the behavior of specific verbs/APIs, as not all `create` or `list` operations can be restricted by `resourceNames` in the intended manner. If the pipeline needs to update a ConfigMap or run a migration Job, add the exact resource/verb and specific names after review.

Do not grant read permission for all Secrets just to deploy. Kubernetes Secrets often contain credentials; broad `list`/`get` access can expose multiple applications. If a deploy needs to update a Secret, consider using an external secret controller or a specialized service with narrow scope. Do not grant permission to create Roles/RoleBindings to deploy identities because that enables self-escalation.

## 10. Restricting Cloud Permissions by Resource Scope

Cloud IAM typically supports constraining roles by project/account, resource group, resource ARN/ID, or conditions. Use the narrowest scope supported by the API.

For example, a deploy role should only:

- Read images from the exact registry/repository.
- Update the exact workload/service or resource group.
- Read configs/secrets of the exact environment if truly needed.
- Write necessary deployment events or metadata.
- Read rollout status and health checks.

The role should not:

- Create users, access keys, service principals, or IAM roles.
- Modify trust policies or assign permissions to other principals.
- Read all secrets in the account/project.
- Delete registry repositories or shared artifacts.
- Modify network routes, firewalls, or cluster control planes if application deployment does not require it.
- Create or modify resources outside the assigned service list.

If an API requires broad permissions for an operation, check whether an intermediate controller/service can accept validated requests and act on behalf of the job. Avoid granting administrative permissions simply because a convenient deploy command invokes many APIs.

## 11. Separating Artifact Read, Publish, and Deploy Permissions

Release pipelines have multiple stages. If a single identity builds, signs, publishes, and deploys, a flaw in any stage can compromise the entire chain.

| Stage | Identity | Primary permissions |
|---|---|---|
| Build | `ci-build` | Read source/dependencies, write temporary artifacts |
| Scan/verify | `ci-verify` | Read artifacts, SBOMs, provenance, and reports |
| Sign | `ci-sign` or signing service | Sign digests permitted by policy |
| Publish | `ci-publish` | Write to the exact registry repository/namespace |
| Deploy staging | `ci-deploy-staging` | Update staging resources |
| Deploy production | `ci-deploy-production` | Update designated production resources |

Deploy jobs should only read artifacts signed and verified by digest. Never let a deploy job rebuild from source or pull artifacts by the latest tag. If the artifact needs to change, return to the build/verify/sign flow and create a new release record.

## 12. Managing Temporary Credentials and Session Lifetimes

Deploy credentials need to live long enough to complete the operation, but no longer than necessary. Long sessions extend the window an attacker has to use credentials after compromising a runner or log.

Requirements:

- Prefer OIDC/workload identity or temporary credentials issued by a secret manager.
- Limit session duration to the defined deployment and rollback window.
- Never store long-lived access keys/kubeconfigs in runner images or repositories.
- Do not pass tokens via command-line arguments if safer mechanisms exist.
- Never write tokens to logs, outputs, caches, or artifacts.
- Revoke sessions or temporary credentials when the job ends if supported by the provider.
- Rotate credentials upon suspected exposure and inspect audit logs.
- Separate staging and production credentials; never use one token for multiple environments.

If a deploy job needs credentials across multiple steps, grant them only in that job and avoid running unrelated actions within the same job. Every step in a job may have access to the job's environment and tokens depending on platform mechanics. If third-party actions are needed, carefully evaluate them or isolate them into jobs without sensitive credentials.

## 13. Controlling Network and Access Paths from Runners

A narrow identity can still be abused if the runner can reach every endpoint and the credential has permissions extending beyond the target. Network policies provide an additional layer to shrink available paths.

Examples:

- Staging runners only reach the staging control plane, staging registry, and staging observability.
- Production deploy runners only reach production deployment endpoints and approved registries.
- Build/test runners cannot reach the production control plane, metadata services, or secret admin endpoints.
- Runners have no arbitrary inbound access from the internet or other tenant networks.
- Egress proxies/firewalls log traffic and allowlist required endpoints.

Do not rely on network segmentation as a substitute for IAM. A role with production permissions remains dangerous if a runner is accidentally connected to the production network. Conversely, narrow IAM with overly broad networking can still leak data or open lateral movement paths. Combine both and verify DNS, routes, proxies, metadata services, and private endpoints.

## 14. Approval and Separation of Duties

Production deployments should have approval controls independent of the person making the change or building the artifact when risk dictates. Approvals must specify the exact artifact digest, environment, timing, and deployment scope.

Measures:

- Protected branches/tags and required reviews for source/workflow changes.
- Environment protection with required reviewers for production.
- Separate who modifies IAM/trust policies from who executes deployments.
- Separate signers from deployers; deployers only verify signatures and consume signed artifacts.
- Require change tickets or maintenance windows if organizational process mandates them.
- Invalidate approvals if digest, target, or critical configuration changes.
- Break-glass has a dedicated identity, short expiration, mandatory justification, and full auditing.

Do not use caller-supplied environment variables like `SKIP_APPROVAL=true` to bypass environment protection. Approval conditions must be enforced by the CI platform or change management system, not solely in repository scripts that can be edited.

## 15. GitHub Actions Example Using Environment-Scoped Identities

The example below illustrates staging and production jobs using separate environments and OIDC permissions. Jobs must retrieve verified artifacts from the same release record; action SHAs are placeholders.

```yaml
name: environment-scoped-deploy

on:
  workflow_dispatch:
    inputs:
      release_digest:
        description: Verified artifact digest
        required: true
        type: string

permissions: {}

jobs:
  deploy-staging:
    runs-on: [self-hosted, staging-deploy]
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Validate release digest
        env:
          RELEASE_DIGEST: ${{ inputs.release_digest }}
        run: ./ci/validate-release-digest.sh "$RELEASE_DIGEST"
      - name: Exchange staging identity
        run: ./ci/exchange-identity.sh --environment staging
      - name: Deploy staging
        run: ./ci/deploy-by-digest.sh --environment staging

  deploy-production:
    needs: deploy-staging
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: [self-hosted, production-deploy]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Re-verify release and staging evidence
        env:
          RELEASE_DIGEST: ${{ inputs.release_digest }}
        run: ./ci/verify-production-release.sh "$RELEASE_DIGEST"
      - name: Exchange production identity
        run: ./ci/exchange-identity.sh --environment production
      - name: Deploy production
        run: ./ci/deploy-by-digest.sh --environment production
```

This is an architectural example, not a ready-to-use workflow. `workflow_dispatch` inputs are untrusted data; `validate-release-digest.sh` must verify the digest belongs to a signed release record, an allowed repository/ref, and an artifact that passed gates. `deploy-production` requires environment protection rules and tag/ref restrictions configured outside YAML. OIDC trust policies must map staging and production to different roles while binding repository/workflow/ref/environment. If production requires deployment only after approval, required reviewers must be configured in environment settings.

Both jobs can run in the same workflow without sharing the same cloud role. The production job must re-verify evidence and digest rather than blindly trusting staging outputs. Runner labels only route jobs; runner groups and usage permissions must be administered separately. If the deployment does not need `contents: read`, drop that permission; declare the minimal permissions actually required.

## 16. Kubernetes Namespace-Scoped Permission Policy Example

The Role example above restricts Deployment operations within a namespace. To complete it, create a RoleBinding attaching the exact service account used by the workload identity or runner. Never use a single shared service account across all namespaces.

A design should include:

- Separate service accounts per environment and sensitive application.
- Namespace-scoped Roles/RoleBindings; avoid ClusterRoleBindings unless cluster-wide access is required.
- Grant only `get`, `patch`, `update`, or `watch` verbs when actually required by the deployment controller.
- Do not grant broad `secrets` list/get, `roles`/`rolebindings` create/update, or `nodes` access to app deployers.
- Restrict Pod/log read access if they could contain secrets or sensitive data.
- Use admission policies to restrict image registries, digests, security contexts, and namespaces.
- Audit API server logs to know which principal modified which resource.

If the pipeline deploys via Helm or a GitOps controller, inspect the controller's effective permissions. A deploy token might only create a custom resource while the controller holds broad privileges. In that case, constrain chart values, repository sources, namespaces, and controller policies—do not inspect only the API caller token's permissions.

## 17. Reviewing Indirect Permissions and Escalation Paths

A role may appear narrow yet still create privilege escalation paths through other administrative permissions or privileged services.

Cases to inspect:

- Permission to create/modify IAM roles, policies, service accounts, or role bindings.
- Permission to attach overly broad pre-existing policies to other principals.
- Permission to pass roles/service accounts to new workloads.
- Permission to edit trust relationships or federated credentials.
- Permission to update a deployment capable of changing images/commands to run under a privileged service account.
- Permission to modify admission controllers, webhooks, cluster roles, or namespace policies.
- Permission to read secrets holding credentials broader than the deploy identity.
- Permission to write to registries trusted by production workloads, allowing overwrite of used image tags.

In particular, Deployment update permission can allow modifying container images, commands, volume mounts, or service accounts if the schema is not constrained by policy. If a deployer can set `serviceAccountName` to a stronger account, Deployment update permission becomes an escalation path. Use admission policies/namespace separation to constrain allowed service accounts, volumes, hostPath, privileged containers, and registries/digests.

## 18. Auditing and Detecting Out-of-Process Deployments

Auditing must link CI identities to actual resource changes. A workflow log stating "deployment succeeded" is insufficient without knowing which principal called which API and which digest was applied.

Information to record:

- Repository, workflow path/revision, event, ref, and run/job ID.
- Verified OIDC issuer, audience, subject, and claims.
- Assumed principal/role/service account and session ID.
- Environment, cluster/project/account, namespace, and resource ID.
- Artifact digest, signature/provenance reference, and release record.
- Approver, approval timestamp, change ticket, and policy version.
- API action, result, timestamp, and modified resource.
- Deployment revision, rollout status, health checks, and rollback events.
- Credential issuance/expiration/revocation if provided by the platform.

Logs must be stored in a centralized system that runners/jobs cannot modify or delete. Never write access tokens, private keys, or secrets to audit logs. Use principal/session IDs to trace and correlate against CI runs.

Set up detections for anomalous behavior such as a production role assumed from an unprotected branch, a staging deploy service account calling production APIs, a role creating IAM principals, trust policy modifications, cross-namespace secret reads, or deploying digests without release records. Alerts should include resource, principal, and run ID for rapid investigation.

## 19. Responding When a Deployment Identity Is Exposed or Abused

When a deploy credential leak or out-of-policy identity action is detected:

1. Halt related workflows/runners and block the affected principal or trust relationship.
2. Revoke sessions/tokens or rotate credentials per provider mechanisms.
3. Pause deployments and lock release promotion if risk persists.
4. Identify affected principals, roles, sessions, resources, and timeframes.
5. Correlate cloud/Kubernetes audit logs with CI runs, commits, workflow revisions, and artifact digests.
6. Inspect changes to IAM, secrets, workloads, networks, registries, and deployment configurations.
7. Restore resources from verified states; redeploy signed artifacts if needed.
8. Determine which secrets or workload identities need rotation; check for lateral movement.
9. Fix trust policies, resource scopes, runner access, and approval rules.
10. Preserve incident records, evidence, responders, and recovery decisions.

Do not simply remove the secret from the repository and consider the incident resolved. The credential may already have been used to create sessions or modify resources. Inspect executed actions and invalidate lingering access paths. For OIDC, inspect trust policies and session durations; for static credentials, revoke/rotate and audit everywhere the credential was ever stored.

## 20. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using one deploy credential for all environments | Staging bugs can impact production | Separate identities and roles by environment |
| Deploy role has cloud admin privileges | Compromised jobs can create principals or alter policies | Constrain actions and resources; separate IAM administration |
| Trust policy only checks organization | Multiple workflows/branches can assume the role | Bind repository, workflow, ref, audience, and environment |
| Long-lived access keys on runners | Credentials can be copied and reused | OIDC/workload identity and short-lived sessions |
| Granting `cluster-admin` to pipelines | Jobs can modify any resource in the cluster | Namespace- and resource-scoped Roles/RoleBindings |
| Allowing deployers to read all Kubernetes Secrets | Leaks credentials of other workloads | Dedicated secret access or external secret controllers |
| Granting Role/RoleBinding creation to deployers | Enables self-escalation of privileges | Separate RBAC administration from app deployment |
| Staging approval reused for production | Lacks independent control for sensitive environments | Separate approvals per environment and digest |
| Deploying by mutable tags | Content can change after review | Deploy the exact signed and verified digest |
| Deploy runners shared with PRs | Untrusted code can reach production paths | Dedicated ephemeral runner pools with group restrictions |
| Not correlating cloud audits with CI runs | Hard to determine who deployed which artifact | Record claims, principal, run ID, digest, and resource ID |

## 21. Checklist for Restricting Deployment Identities

- [ ] Each environment has a distinct identity/role or genuinely isolated policy.
- [ ] Identities are bound to appropriate repository, workflow, ref, event, audience, and environment.
- [ ] Production issues credentials only after protected ref and environment approval.
- [ ] Credentials prefer OIDC/workload identity; short session durations and narrow scopes.
- [ ] Deploy roles hold only required actions on specific resources/services/namespaces.
- [ ] No IAM/RBAC administration or permission self-assignment privileges granted.
- [ ] Build, verify, sign, publish, staging deploy, and production deploy use separate identities.
- [ ] Deploy runners are separated from PR/fork runners; runner groups and provisioning are protected.
- [ ] Secrets/configs are readable only in the exact environment and service that need them.
- [ ] Network egress and routes permit only required deployment endpoints.
- [ ] Artifacts have signatures/provenance and digests verified before deployment.
- [ ] Approvals are bound to digest, environment, approver, and timestamp.
- [ ] Kubernetes Roles/RoleBindings do not use `cluster-admin` unless separately required for admin tasks.
- [ ] Admission policies prevent deployers from changing service accounts, hostPath, or privileged workloads outside policy.
- [ ] Audit logs correlate OIDC claims, principal/session, CI run, resource ID, and artifact digest.
- [ ] Procedures exist to revoke/rotate, block principals, roll back, and investigate identity abuse.

Deployment identities must be constrained simultaneously by environment, resource, and action. Separating staging from production, using short-lived workload identities, binding trust policies to workflow/ref/environment, and restricting permissions to the exact service/namespace reduce blast radius if a job is compromised. When approvals, artifact digests, and audits are linked to the principal performing the change, the organization can prove who deployed what content, where, and under what conditions.
