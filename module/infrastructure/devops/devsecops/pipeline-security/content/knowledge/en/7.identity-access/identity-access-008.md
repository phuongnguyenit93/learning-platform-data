# Avoiding Shared Privileged Accounts Across Multiple Teams or Environments

In CI/CD pipelines, a shared privileged account can appear in many places: a single repository administrator account used by an entire group, one service account shared across all workflows, a cloud key holding privileges across both staging and production, or a deployment password stored across multiple secret stores. This approach looks convenient because it is easy to configure and leaves fewer accounts to manage. Yet when multiple people, teams, or environments share one identity, the organization cannot easily tell who performed an action, cannot restrict permissions by task, and cannot revoke access without disrupting other systems.

If a runner or workflow is compromised, a shared credential can open paths into multiple repositories, registries, or environments. When a team member leaves, changing a password or key can break every workload sharing it. When logs record only one generic service account, investigators cannot determine which exact workload accessed a resource or which request triggered the action.

The principle to apply is that every person and every workload must have a traceable identity with permissions scoped to its task and environment. Privileged accounts must not be shared across multiple teams or across development, staging, and production. For pipelines, prefer short-lived workload identities bound to repository, workflow, ref, and environment; when long-lived service accounts are necessary, separate them by workload, restrict scopes, and assign clear owners.

This lesson explains how to design privileged identities for CI/CD pipelines, distinguish human accounts from machine identities, isolate permissions across teams and environments, manage credential lifecycles, and retain audit evidence.

## Learning Objectives

After this lesson, learners can:

- Explain why shared privileged accounts undermine accountability, blast-radius containment, and access revocation.
- Distinguish user accounts, service accounts, workload identities, runner identities, and emergency accounts.
- Design separate identities by team, workload, repository, job, and environment according to risk level.
- Apply least privilege, federation, short-lived tokens, PAM/JIT, and secure secret management.
- Establish ownership, provisioning, rotation, revocation, and review processes for privileged accounts.
- Plan migrations away from shared credentials without disrupting releases.
- Inspect logs to identify the actual principal accessing a registry, cloud API, or deployment environment.

## 1. Why shared privileged accounts are risky

### Loss of accountability

A shared identity cannot fully show which person or workload performed an action. If multiple engineers log in using the same administrator account or multiple workflows share one access key, logs at the target system record only that generic principal.

This complicates audit questions:

- Who changed branch protection settings?
- Which workflow read secrets or obtained a cloud token?
- Which team pushed an artifact to the registry?
- Which job deployed the version running in production?
- Whose access must be revoked after a team transfer or departure?

The name of the person who clicked the Run button does not replace the identity authenticated by the target API. A person may trigger a pipeline, while the job actually uses a service account's credentials. Both the initiator and the workload principal must be recorded and linked to the run ID, commit, artifact digest, and environment.

### Expanded blast radius when credentials are exposed

Shared credentials accumulate permissions over time as multiple teams add privileges for different tasks. A key initially meant only to read artifacts can gain permissions to write registries, read secrets, or deploy to production. Once that key is copied into multiple runners, repositories, or environment variables, revocation becomes complex.

When a credential is exposed, the impact depends on every resource the credential can reach, not merely the workload where exposure was found. A key shared across environments can let an incident on an experimental branch affect production. An administrator account shared across teams can turn one compromised workstation into an entry point across multiple systems.

### Difficult revocation and rotation

When someone leaves a team, changes duties, or a vendor is replaced, the organization must locate every place a credential is used. With shared accounts, you cannot revoke one individual's access without affecting everyone else. Changing a password can break release schedules or scheduled jobs if all credential storage locations have not been identified.

Individual identities enable revoking by exact principal, while short-lived credentials reduce the number of locations requiring updates during rotation.

### Inability to enforce least privilege

Different workloads have different needs. A build job needs to read code and write artifacts to a build area. A scan job may only need to read artifacts. A deploy job needs permissions to update one service in one environment. If all share a single account with broad administrative rights, every job receives far more privilege than necessary.

Shared accounts also blur boundaries between application-owning teams, platform operations teams, and security teams. Nobody holds clear responsibility for permission scope and periodic reviews.

### Risk summary table

| Risk | Consequence | Primary mitigation |
|---|---|---|
| Multiple people using the same principal | Actions cannot be attributed to individuals | Individual accounts, MFA, and separate actor logging |
| Multiple workflows sharing one key | One compromised job can affect other jobs | Separate workload identities per job/repository/environment |
| Credential holding access across environments | Incidents in lower environments can spill into production | Separate roles, trust policies, secrets, and resources by environment |
| Unknown locations where credentials are stored | Incomplete revocation; old credentials remain active | Inventory, owner, and verified rotation processes |
| Permissions accumulating across multiple teams' needs | Privilege scope exceeds actual job duties | Dedicated roles, narrow scopes, and periodic reviews |
| Logs recording only a generic account | Investigations cannot identify the responsible workload or person | Log initiator, workload principal, run ID, and target action |

## 2. Distinguishing identity types

Not all non-human accounts are the same. Clearly define who or what an identity represents and what it is permitted to do.

| Identity type | Represents | Appropriate management |
|---|---|---|
| User account | A specific individual | Dedicated identity, MFA, group-based permissions, and revocation on staff changes |
| Privileged administrative account | An individual performing admin work | Separated from daily work account; use PAM/JIT, strong MFA, and session logging |
| Service account | A specific service or integration | Owner, purpose, scope, dedicated credentials, and review schedule |
| Workload identity | A running job, workload, or environment | Federation or short-lived tokens; bound to workload claims |
| Runner identity | A runner machine or agent registering and picking up jobs | Only permissions needed to communicate with control plane; no inherited deploy rights |
| Break-glass identity | Emergency response workflow | Separately stored and monitored, controlled activation, short duration, and post-incident review |

### User accounts must be tied to individuals

Do not use a shared administrative account for an entire team. Each person needs a distinct identity to authenticate, approve, access systems, and perform administrative tasks. If someone needs elevated privileges, grant a dedicated privileged role or activate temporary privileges through an approved process; never share an admin account password among team members.

Daily work accounts should carry baseline permissions. Sensitive actions such as modifying IAM, branch protection, runner groups, or environment protection require strong authentication and separately activated administrative privileges.

### Service accounts must represent a specific workload

A service account should not bear a generic name like `ci-admin` and be used across all repositories and teams. Naming and metadata should indicate purpose, owner, workload, and environment. For example, an identity reading packages for a payment service in staging can be separated from the identity pushing release images for that service in production.

If a service account is shared by multiple workflows for technical reasons, evaluate whether those workflows share the same owner, trust level, resource scope, and lifecycle. If not, separate the identities. When immediate separation is blocked by platform constraints, record an exception, narrow scope, restrict usage locations, monitor every invocation, and set a migration deadline.

### Workload identities should be bound to execution context

Workload identities are issued based on proof from the CI system or identity provider. Trust policies can bind tokens to:

- A trusted token issuer.
- The exact target service audience.
- Specific organization and repository.
- Protected ref or branch.
- Approved workflow or reusable workflow.
- Environment such as staging or production.
- Other claims needed to distinguish jobs.

A token should be issued only when the workload proves the exact context. Do not use overly broad trust rules such as "any repository in the organization" when the task requires only one repository. Do not let user-selectable branches or inputs unilaterally select the production environment.

## 3. Separating identities by team and environment

### Team boundaries

Each team owning a service should hold permissions over the resources that team is responsible for. One team should not use credentials with admin rights over another team's repositories or cloud accounts simply because both run on the same CI platform.

A practical organizational model:

- The platform team manages the control plane, runner platform, and protected workflow templates.
- Application teams hold permissions on the repositories, artifacts, and services within their ownership scope.
- The security team manages policies, security gates, secret policies, and exception audits.
- Release or operations teams hold permissions to deploy to approved environments.

Teams can share platforms or tooling, but execution identities and resource access must remain scoped by owner. A job belonging to Team A must not be able to use Team B's credentials simply by changing workflow parameters.

### Boundaries between development, staging, and production

Environment isolation must be enforced at the identity and resource layer, not merely in variable names. For example:

| Environment | Recommended identity | Typical permissions | Restrictions |
|---|---|---|---|
| Development | Dev job workload identity | Build, test, write dev artifacts, or deploy to sandbox | Cannot read production secrets or write to release registries |
| Staging | Staging job workload identity | Read built artifacts, deploy staging services | Cannot modify production; permissions limited to staging resources |
| Production | Production deploy job workload identity | Deploy verified artifacts to specific production services | Issued only after security gates and approvals; never used for build/test |
| Security scanning | Identity reading only required artifacts and metadata | Read source/artifacts, submit scan results | No deploy permissions or release registry modification rights |
| Artifact publishing | Identity writing artifacts to assigned repositories | Write packages/images to a specific namespace | No registry administration or cloud deployment permissions |

Do not reuse the same access key between staging and production. Do not share a secret named `CLOUD_ADMIN_TOKEN` across all jobs. When platforms support separate roles per environment, configure separate trust policies and audiences, and require environment protection for production.

### Example separation diagram

```mermaid
flowchart TB
    subgraph DEV["Development"]
      D["Build/test workload identity"] --> DR["Dev artifact registry"]
      D --> DS["Dev resources"]
    end
    subgraph STG["Staging"]
      S["Staging deploy identity"] --> SR["Verified artifact read"]
      S --> SS["Staging services"]
    end
    subgraph PROD["Production"]
      P["Production deploy identity"] --> PR["Approved artifact read"]
      P --> PS["Production services"]
    end
    G["Security gate + approval"] --> P
    D -. "No production trust" .-> P
    S -. "No production role" .-> P
```

The diagram illustrates that each environment has its own identity and resources. Producing an artifact in development does not grant the build job authority to deploy to production. Artifacts must pass provenance verification and release gates before the production job receives privileges.

## 4. Designing least privilege for privileged identities

### Separating permissions by action

Instead of one catch-all admin role, create task-specific roles:

- Read source code or repository metadata.
- Run builds and tests.
- Read dependencies or images.
- Write artifacts to an assigned namespace.
- Sign artifacts or issue attestations.
- Read a specific secret within a job.
- Deploy one service to one environment.
- Administer runners or pipeline configurations.
- Modify IAM policies or repository permissions.

Each role should define resources, actions, conditions, and lifetime. For instance, a staging deploy role may update a staging cluster or namespace, yet must not create IAM roles, modify production policies, or read another service's secrets.

### Separating build, publish, and deploy

A sound pattern uses different identities across stages:

1. Build identity reads source and dependencies, producing artifacts.
2. Scan identity reads artifacts and submits check results.
3. Signing/publishing identity signs or pushes artifacts after build conditions are satisfied.
4. Deploy identity reads artifacts by digest and deploys to authorized environments.

Never let build jobs hold production deploy credentials. If a build script or dependency is compromised, an attacker cannot directly use those rights to alter target environments. Signing authority must also be protected separately; never give long-lived signing keys to runners processing untrusted code.

### Preferring short-lived tokens and federation

Long-lived credentials can be copied and reused after a workflow finishes. When supported by the platform, use OIDC/workload identity federation to exchange CI tokens for short-lived target service credentials.

A secure trust policy must verify specific issuer, audience, and claims. Checking only repository may be insufficient if workflows in the repository have varying trust levels. For production, bind environment, protected workflow/ref, and approval conditions per platform capabilities.

Never store OIDC tokens or issued access tokens in artifacts, caches, or logs. Tokens must have short lifetimes, service-specific audiences, and least privilege.

### Restricting runner permissions

Runners are execution environments, yet a runner machine identity must not be conflated with a workload identity. Runners need minimal permissions to register, pick up jobs, or pull images. Only the job running inside receives a workload identity matching its task and trust policy conditions.

- Use ephemeral runners for untrusted code.
- Separate runner groups by trust level and environment.
- Do not let PR job runners access host admin sockets or credentials unnecessarily.
- Do not share workspaces, caches, or credentials between untrusted jobs and production jobs.
- Purge sensitive data and revoke credentials when the job finishes.
- Restrict network egress to limit exfiltration paths.

## 5. Managing non-shared secrets and credentials

### Secrets require owners and usage scope

Every secret requires an owner, purpose, target resource, list of authorized reader principals, expiration or rotation cadence, and revocation procedure. Production secrets must be separated from staging secrets and supplied only to the corresponding deploy job.

Avoid storing the same secret across multiple repositories when a centralized secret manager with per-workload policies can be used. Centralizing storage does not mean every team can read every secret; policies must enforce identity and scope checks.

### Never share passwords or API keys across teams

Do not send admin passwords over chat, email, wikis, or shared config files. Do not copy private keys or cloud access keys onto multiple runners. If a legacy integration requires static credentials:

- Provision separate credentials per workload or integration.
- Grant minimal permissions and restrict target resources.
- Store in a secret manager, exposing only to jobs that need them.
- Identify owners and inventory all references.
- Schedule rotations and test revocation capability.
- Monitor anomalous usage and restrict networks where applicable.
- Plan migration to federation or short-lived tokens.

If a credential was shared, key rotation requires a plan to identify consumers, deploy the new credential, verify operation, and then revoke the old credential. Never create a new key while leaving the old key valid.

### Avoiding credentials in outputs and caches

Never write tokens to job outputs for other jobs to consume when the platform can issue separate identities per job. Never place secrets into caches or artifacts. Never print environment variables for debugging. Logs should mask sensitive values, yet the primary defense remains minimizing the number of jobs allowed to receive secrets.

## 6. Managing the lifecycle of privileged identities

### Creation and provisioning

When creating a new identity, record:

- Unique identifier and identity type.
- Accountable owner and contact group.
- Authorized workloads, repositories, jobs, and environments.
- Granted resources, actions, and scopes.
- Authentication source, issuer, audience, and trust conditions.
- Lifetime, rotation method, or revocation method.
- Logs and alerts to enable.
- Approval ticket or authorization decision.

Never create accounts upfront intending to fill in owners and purposes later. An identity lacking an owner or specific workload frequently turns into an over-retained credential.

### Periodic reviews

Review privileged identities on a cadence matching risk level and after major changes:

- Repository ownership transfers.
- Team or personnel changes.
- Workflows replaced or decommissioned.
- Target environments or resources modified.
- Service accounts inactive for extended periods.
- Roles expanded or trust policies modified.
- Suspected credential exposure or signs of anomalous usage.

Reviews must inspect effective permissions, not merely role names. Compare current policies against original intent and identify privileges no longer needed.

### Revocation and rotation

When a workload is retired or ownership changes:

1. Identify all consumers and resources accessed by the identity.
2. Stop issuing new tokens or disable old credentials.
3. Migrate active workloads to approved dedicated identities.
4. Inspect logs to confirm no remaining use of old credentials.
5. Revoke unneeded roles, secrets, and trust relationships.
6. Update inventory, owners, and operational documentation.

With short-lived tokens, short lifetimes shrink risk windows, yet you must still revoke token-issuance rights if trust policies are compromised or workloads cease to be trustworthy.

## 7. Emergency accounts and cases where shared identities cannot yet be removed

### Break-glass must be a separate exception

Emergency accounts may be needed when IAM systems or control planes fail. However, they must remain separate from daily operational accounts and never become shared team credentials.

A break-glass process should include:

- Clear owner and purpose.
- Credential storage in a vault or equivalent secure mechanism.
- Strong authentication and strict access controls.
- Independent approval if incident conditions permit.
- Immediate alerting upon usage.
- Short activation duration and minimal scope.
- Immutable logs and post-incident review.
- Credential rotation or replacement after use if exposure risk exists.

Never use break-glass accounts for routine builds, regular deployments, or bypassing normal access workflows.

### Compensating controls for legacy systems

Some legacy platforms or appliances support only a single shared service account. When immediate removal is impossible, document a time-bounded exception and apply compensating controls:

- Only a single gateway or broker holds the credential; human users and other runners must never see the raw value.
- Authenticate each person/workload individually at the gateway and log actor IDs to audit logs.
- Permit only predefined operations; never expose arbitrary shell or unrestricted permissions through the gateway.
- Restrict network sources, resources, and usage hours.
- Alert on every access, centralize logs, and correlate with tickets/requests.
- Rotate credentials on schedule and after incidents.
- Assign an accountable owner, exception expiration, and replacement plan.

A gateway adds value only if users cannot extract the shared credential from gateway configs or memory, and the gateway controls individual actions. If team members still know the shared password, gateway logs cannot restore accountability.

## 8. Example: separating staging and production deploy identities

Suppose an organization operates two environments. Previously, all workflows used one cloud access key authorized to deploy to both staging and production. When a pull request altered a build script, the runner could read that key and exercise production rights even during a test run.

Migration steps:

1. Create a workload identity for staging deploy and a separate workload identity for production deploy.
2. Staging trust policy accepts only defined staging repositories/workflows/refs; permissions apply solely to staging resources.
3. Production trust policy accepts only protected release workflows, the production environment, and required claims.
4. Build jobs only read source/dependencies and write artifacts to a build area. They lack permissions to assume deploy roles.
5. Security scan jobs only read artifacts and submit results. They lack rights to modify registries or environments.
6. Deploy jobs download artifacts by digest, verify provenance/signatures, require approvals, and only then obtain short-lived tokens for the target environment.
7. Audit logs record initiator, workflow identity, run ID, commit SHA, artifact digest, environment, and executing principal.
8. Once staging and production run on the new identities, revoke the old cloud key and inspect logs to confirm no consumers remain.

Illustrative workflow template:

```yaml
jobs:
  build:
    permissions:
      contents: read
    steps:
      - run: ./scripts/build.sh

  deploy-staging:
    needs: [build, security-gate]
    environment: staging
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Obtain staging workload identity
        run: ./scripts/deploy-staging-with-oidc.sh

  deploy-production:
    needs: [build, security-gate]
    environment: production
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Obtain production workload identity
        run: ./scripts/deploy-production-with-oidc.sh
```

This is solely an illustrative skeleton. The identity provider's trust policies must bind staging and production tokens to exact repositories, workflows, refs, audiences, and environments. Merely declaring `id-token: write` in a workflow does not limit cloud permissions; real restrictions live in the trust policy and role issued at the target system.

## 9. Auditing and detecting shared identities

### Identity inventory

Maintain an inventory of privileged identities with fields:

| Field | Content |
|---|---|
| Identity ID | Unique principal or account ID |
| Type | Human admin, service account, workload identity, runner, or break-glass |
| Owner | Accountable individual/team |
| Workload | Consuming repository, workflow, job, or service |
| Environment | Development, staging, production, or other scope |
| Scope | Permitted resources and actions |
| Credential | Federation, short-lived token, static secret, or key pair |
| Lifetime | Creation date, expiration, review and rotation schedule |
| Evidence | Approvals, policies, access logs, and review results |

Look for indicators of shared accounts in inventories and configurations:

- Generic account names like `admin`, `deploy`, `ci-user`, or `automation` lacking a specific owner/workload.
- The same secret reference used across multiple repositories or environments.
- The same cloud role granted to multiple unrelated workflows.
- Accounts holding admin privileges without approval history or owner.
- Long-lived credentials stored across multiple secret stores or runners.
- Service accounts holding permissions across both staging and production when tasks only need one environment.

### Logs must link identity and action

Every privileged action should trace back to:

- Initiating person or system.
- Authenticated workload principal.
- Token issuer and audience where applicable.
- Repository, workflow revision, run ID, and commit SHA.
- Target resource, API action, and environment.
- Artifact digest and provenance for release actions.
- Associated approval or ticket.

Correlate CI logs with identity provider, secret manager, registry, and cloud audit logs. If pipeline logs say Job A deployed while cloud logs show only a generic service account, correlation IDs or claims are needed to pinpoint the exact workload. Protect logs from tampering by the very identities being monitored.

## 10. Migration plan away from shared accounts

Migration requires sequencing to avoid revoking credentials serving legitimate workloads.

1. **Inventory:** find shared accounts, keys, secrets, and roles; document every consumer and environment.
2. **Rank by risk:** prioritize credentials with production access, admin rights, secret read access, or cross-team scope.
3. **Assign owners:** every identity needs a specific owner and workload. Disable or flag ownerless identities for investigation.
4. **Design replacement identities:** separate by team, repository, job, and environment; prefer federation and short-lived tokens.
5. **Apply least privilege:** grant only necessary actions and resources; test in lower environments first.
6. **Migrate workloads:** update workflows and secret references; verify target logs show the new principal.
7. **Revoke old credentials:** disable old keys after all valid consumers migrate; verify zero remaining usage.
8. **Monitor post-migration:** alert on auth errors, out-of-scope access, and workloads still calling with old identities.
9. **Update policy:** embed non-sharing rules into workflow templates, onboarding, and periodic reviews.

Never delete or rotate a shared key before identifying consumers, as doing so can cause unexpected outages. However, a credential showing signs of exposure must be handled as an incident: contain, revoke, and recover per incident response procedures.

## 11. Privileged identity review checklist

- [ ] Every privileged human account maps to a specific individual and is protected by MFA.
- [ ] Admin passwords or keys are never shared among members or teams.
- [ ] Every service account has a specific owner, workload, purpose, and scope.
- [ ] Workload identities are separated by job/repository/environment where trust boundaries require.
- [ ] Runner identities do not automatically hold workload deploy or cloud privileges.
- [ ] Development, staging, and production use separate trust policies, roles, and secrets.
- [ ] Build, scan, publish/sign, and deploy do not share a single admin credential.
- [ ] Trust policies validate issuer, audience, and appropriate claims; never grant access based solely on broad organization or repository rules.
- [ ] Short-lived tokens and federation are preferred; static credentials have owners, scopes, rotation, and replacement plans.
- [ ] Secrets are exposed only to jobs that need them; never placed in artifacts, caches, or logs.
- [ ] Break-glass identities are isolated, with alerting, time limits, and post-incident reviews.
- [ ] Legacy identities are revoked post-migration with logs confirming zero residual use.
- [ ] Inventory has a review schedule and revocation procedure when owners or workloads change.
- [ ] Audit logs record initiator, workload principal, resource, action, and environment.

Avoiding shared privileged accounts is a prerequisite for controlling access and investigating incidents in CI/CD pipelines. When every person and workload holds a distinct identity and permissions are constrained by team, job, and environment, organizations can revoke exact credentials, limit blast radius, and determine precisely which person or workload acted on artifacts and target systems.
