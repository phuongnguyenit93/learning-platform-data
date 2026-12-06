# Designing Project Roles for Teams or Integration Accounts

One team needs to view application status, a release team needs to sync, and a pipeline only needs to trigger a single Application. If all three share the same administrative account, actual permissions far exceed need and revoking one integration can affect unrelated parties.

Project roles bind **actions, application scope, and user/integration identities** to an AppProject. Roles for human teams are typically connected via SSO claims. Roles for automation can be used through project tokens with separate expirations and lifecycles.

This lesson belongs to the **AppProject** chapter of the **DEVOPS_ARGO_CD** module, focusing on designing reviewable permissions, declaring roles, verifying effective permissions, and managing tokens for GitOps integrations.

## 1. Start from the tasks to be performed

Do not start with "does this team need admin or readonly?". Write down concrete tasks:

| Subject | Task | Reasonable starting scope |
|---|---|---|
| Observer team | View status of the team's apps | `get` on apps in the project |
| Staging release team | View and request sync | `get`, `sync` in the staging project |
| Catalog pipeline | Read status and sync Catalog API | Exactly one Application |
| Reporting tool | Read info to generate reports | Only apps genuinely needed for reporting |
| Platform administrator | Edit project policies | Granted separately per admin responsibility |

From that table, choose authentication methods, roles, and object patterns.

A role named `reader` with a policy of `applications, *, project/*` is not a read-only role. Names only help humans; policies determine permitted behavior.

### Separate human and machine responsibilities when lifecycles differ

An engineering team has members changing via the IdP. A pipeline has its own secrets, token lifetimes, runners, and owners. Using two separate roles makes changing permissions or revoking credentials possible without explaining multiple purposes under one role.

If two pipelines share the exact same scope and lifecycle and can share a role, you still need to identify credentials and owners for each integration. If scopes differ, splitting roles usually makes reviews and revocation clearer.

## 2. Authentication and authorization are two separate steps

| Concept | Question |
|---|---|
| Authentication | Which identity does this request belong to? |
| Authorization | Which actions on which objects is that identity allowed to perform? |
| AppProject policy | Is the application permitted to pull from that source/deploy to that target/create those resource types? |
| Kubernetes authorization | Does the identity executing the operation have the required API permissions? |

Having a valid JWT does not mean being allowed to sync every app. Having permission to sync an app does not mean the Application can bypass destination policies or cluster API permissions.

Project roles serve permissions within Argo CD; they do not create Kubernetes RoleBindings for users and do not grant `kubectl` access to application namespaces.

### Three identity types to distinguish

```text
SSO login user       → user/group claims     → corresponding roles/policies
Project token        → project role subject  → that role's policies
Local account token  → separate Argo CD user → that account's RBAC
```

You do not create a local account simply by adding a `name` to `spec.roles`. A role is a permission definition within a project, not a password-bearing account.

User Management documentation distinguishes project role tokens, local user API tokens, and other integration options. [CI/CD Pipeline Authentication](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#cicd-pipeline-authentication).

## 3. Reading role policy syntax correctly

Example:

```yaml
spec:
  roles:
    - name: ci-catalog
      description: Read and sync Catalog API staging
      policies:
        - p, proj:catalog-staging:ci-catalog, applications, get, catalog-staging/catalog-api-staging, allow
        - p, proj:catalog-staging:ci-catalog, applications, sync, catalog-staging/catalog-api-staging, allow
```

A policy line has the form:

```text
p, subject, resource, action, object, effect
```

Read the sync line:

| Component | Value in example | Meaning |
|---|---|---|
| subject | proj:catalog-staging:ci-catalog | Role `ci-catalog` of project `catalog-staging` |
| resource | applications | Argo CD authorization resource |
| action | sync | Requested action |
| object | catalog-staging/catalog-api-staging | Application scope evaluated |
| effect | allow | Permit under this policy |

The subject of a project role must match `proj:<project-name>:<role-name>`. Do not rename a role in YAML while leaving the old subject in `policies`. [Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

### Applications is not a Kubernetes kind name

`applications` in the policy refers to the Argo CD authorization resource. It is not the list of `Deployment`, `Service`, or `ConfigMap` kinds allowed to be created.

Project resource kind policies are a separate configuration section. A pipeline with `applications, sync` must still comply with the source, destination, and resource type restrictions enforced by the AppProject.

### Roles can receive project read permissions to support access

When inspecting effective policies, you may see read permission on the project itself generated by the project role mechanism. Do not rely on the assumption "only two lines were written so no supporting permissions can exist" in place of verification.

The execution code constructs runtime policies and handles project subjects when evaluating requests. [Project RBAC policy enforcement](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/rbacpolicy/rbacpolicy.go).

## 4. Designing roles for SSO user groups

Example of an observer team and a release team:

```yaml
spec:
  roles:
    - name: observer
      description: View Catalog staging Applications
      groups:
        - org:catalog-observers
      policies:
        - p, proj:catalog-staging:observer, applications, get, catalog-staging/*, allow
    - name: releaser
      description: View and sync Catalog staging Applications
      groups:
        - org:catalog-releasers
      policies:
        - p, proj:catalog-staging:releaser, applications, get, catalog-staging/*, allow
        - p, proj:catalog-staging:releaser, applications, sync, catalog-staging/*, allow
```

The `groups` values are examples. They must match the claims provided by your actual SSO/RBAC configuration, not arbitrary group names existing only inside the AppProject.

### Check which groups a logged-in session actually carries

For a lab user logged in to the right server:

```bash
argocd account get-user-info
```

The command reads user/group info in the current context. [argocd account get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/).

Do not copy a session JWT into a web decoder tool to inspect groups. Just obtain the appropriate identity/claims information through managed mechanisms.

If a group is absent from the session, adding an allow line will not necessarily fix the error. Check the IdP config, scopes/claims, group value, and ensure the session has been refreshed per your environment's mechanism.

### Add extra observability permissions only when needed

Reading Application info, reading logs, and exec'ing into Pods are distinct capabilities. A status-observing team does not necessarily need a terminal inside workloads.

If logs are needed, express them explicitly and verify against the corresponding resource/action. Do not open all resources/actions with `*` just to fix an inaccessible logs view.

## 5. Designing roles for integration accounts or pipelines

A pipeline that only syncs one Application can use a role without human groups attached:

```yaml
spec:
  roles:
    - name: ci-catalog-api
      description: Catalog API staging release integration
      policies:
        - p, proj:catalog-staging:ci-catalog-api, applications, get, catalog-staging/catalog-api-staging, allow
        - p, proj:catalog-staging:ci-catalog-api, applications, sync, catalog-staging/catalog-api-staging, allow
```

This scope is easier to justify than `catalog-staging/*` when the pipeline does not need to touch the worker or UI.

### Do not grant update just so a pipeline can trigger sync

If sources/destinations are already managed in Git, pipelines usually only need to request sync and read results. Permissions to edit Applications, delete Applications, or edit AppProjects must be evaluated as separate needs.

If a workflow truly needs to create/edit Applications, identify the owning source and why it is not done via declarative Git changes. Do not quietly elevate a sync role to an admin role to avoid designing that workflow.

### Sync is still an environment-mutating permission

A sync can update workloads, run hooks, and participate in resource lifecycles per permitted configs/operations. Granting sync is not granting a harmless read.

Capabilities such as overrides, resource actions, or special operations must be reviewed separately by version. Do not use `applications, *` as a guarantee that every pipeline command will run.

### Do not assume omitting a rollback line blocks rollback

Current documentation provides a separate rollback permission check via opt-in configuration. When that mechanism is not enabled, rollback continues to use the `sync` permission for compatibility. Therefore, verify this if your organization requires separating sync operators from rollback operators. [RBAC — Separate Rollback Permission](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#enabling-separate-rollback-permission).

## 6. Object patterns must match Application CR placement

In the model where Applications reside in the control plane namespace, typical examples are:

```text
catalog-staging/catalog-api-staging
catalog-staging/*
```

If Applications in other namespaces are enabled, the RBAC object identity includes the Application's namespace:

```text
<project>/<application-namespace>/<application-name>
```

Example:

```text
catalog-staging/catalog-apps/catalog-api-staging
```

The middle namespace is where the Application CR lives, not necessarily the workload namespace. Applications in the control plane namespace still follow compatibility rules described in the documentation. [Applications in any namespace — Application RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/#application-rbac).

### Wildcards must be reviewed under the active matcher

Do not treat `/` like a filesystem directory boundary in every RBAC pattern. Under glob mode, matching rules can cause a short pattern to match more object/action forms than the author expected.

When targeting a single app, use the explicit object. When using a wildcard for the entire project, note that it also applies to new apps added to the project in the future.

If your configuration uses a different matcher, verify against that matcher. Do not take results from a local glob tool as proof for the Argo CD server.

## 7. Read total effective permissions, not just the newly added role

A person can receive permissions from multiple groups, global roles, and the default policy. Adding a small role does not automatically narrow broad permissions already held from elsewhere.

Parts to cross-check:

| Permission source | What to inspect |
|---|---|
| Project roles | Subject, group binding, action, and object |
| Global RBAC | Role/group assignments and related policies |
| `policy.default` | Default permission level applied to identities |
| Login session | Actual claims/groups at request time |
| Version features | Rollback rules, fine-grained resource permissions, or related options |

Documentation notes that default permissions of authenticated users cannot be revoked with a normal deny in the way writers often infer. The default policy must be designed appropriately from the start. [RBAC Configuration — Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

### Deny does not replace finding the permission source

If a user still sees applications outside the intended scope, do not scatter random denies into the project. Identify which identity the request is using and where the permission originates.

For project tokens, trace how project subjects are handled and the corresponding policy scope for your version. Do not assume a project token becomes a system-wide admin account merely because of a broad policy string.

### Permissions outside Argo CD must also be identified

Someone with permission to edit AppProjects or Applications directly via the Kubernetes API has a different entry path than the Argo CD API. Testing roles through the UI does not fully describe the permissions of those `kubectl` credentials.

When testing project roles, do not use `--core` in place of the standard API server path and conclude token/SSO policies were verified. That path's authentication and authorization model is different.

## 8. Project tokens are credentials of the role

A project token is tied to the role's subject. When policies change, permissions are evaluated against the current policy, not an immutable snapshot from when the token was issued.

This helps narrow or adjust scope, but it also means expanding a role from one app to the whole project expands the capabilities of valid tokens belonging to that role.

### Information to manage for each token

```text
Project and role:
Operational owner:
Consuming pipeline/job:
Purpose and permitted apps:
ID, issued-at, and expiration:
Managed secret storage location:
Rotation procedure:
Revocation conditions and owner:
```

Token identifiers/metadata are not the full bearer token string. Never put token values in Git, guide screenshots, pipeline logs, or ticket descriptions.

### Create expiring tokens

The CLI supports creating tokens with an expiration and token-only output:

```bash
argocd proj role create-token catalog-staging ci-catalog-api --expires-in 24h --token-only
```

The command creates and returns a new credential; in real operations, pipe the output directly into managed secret storage without letting pipelines print it to logs. Flags and expiration behavior are described in [argocd proj role create-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_create-token/).

Lifetime should match run frequency and rotation capability. A short-lived token without valid re-issuance will halt workflows upon expiry; a long-lived token without a revocation schedule creates operational debt.

### Who can issue and revoke?

Do not assume a single sync policy line determines all token management permissions. Project permissions and group memberships can participate in issuance/revocation depending on version; check actual configuration.

Current server code checks project update permissions or role membership under the corresponding mechanism. This must be factored in when attaching human groups to a role. [Project token API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/project/project.go).

## 9. Rotation and revocation must be verified

An easy-to-follow rotation sequence:

1. Create a new credential with clear metadata/owner for the right role.
2. Place it into the right integration's secret store.
3. Run verification with the new credential against the agreed actions/objects.
4. Revoke the old token using the running version's mechanism.
5. Verify the old token is no longer accepted and the new workflow still works.

Do not merely delete the value from a CI variable and assume the credential is revoked on the server. Old copies may linger on runners or other systems.

### Use the right identifier when revoking

The documented CLI syntax is:

```text
argocd proj role delete-token PROJECT ROLE-NAME ISSUED-AT
```

Inspect the metadata of the exact token and verify which argument your CLI version expects. Do not pass a UUID where the CLI expects a numeric `issued-at`. [argocd proj role delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_delete-token/).

### Do not confuse three operations

| Operation | Scope to understand |
|---|---|
| Revoke a token | That specific credential can no longer be used |
| Edit role policy | Affects subjects/tokens relying on the role |
| Delete role or remove group binding | Affects the corresponding permission path; does not automatically remove permissions from other sources |

Revoking a token is also not an undo for an operation already accepted by the server. If a sync is already running, handle the operation state and workloads via a separate operational procedure.

## 10. Verify roles with an action matrix

For the `ci-catalog-api` role, an initial matrix:

| Action/resource/object | Expected |
|---|---|
| `get applications catalog-staging/catalog-api-staging` | Allowed |
| `sync applications catalog-staging/catalog-api-staging` | Allowed |
| `update applications catalog-staging/catalog-api-staging` | Not granted by this role |
| `delete applications catalog-staging/catalog-api-staging` | Not granted by this role |
| `sync applications catalog-staging/catalog-worker-staging` | Not granted by this role |
| `update projects catalog-staging` | Not granted by this role |

The "not granted by this role" rows must be verified against the subject's total effective permissions, not just by reading YAML.

The CLI can query the current identity's permissions:

```bash
argocd account can-i get applications catalog-staging/catalog-api-staging
argocd account can-i sync applications catalog-staging/catalog-api-staging
argocd account can-i update applications catalog-staging/catalog-api-staging
argocd account can-i delete applications catalog-staging/catalog-api-staging
argocd account can-i sync applications catalog-staging/catalog-worker-staging
```

Syntax is described in [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### Avoid using admin to check someone else's role

If the command uses an admin session, the output shows what admin can do. It does not simulate a role just because the operator recently read that role's name.

Local policy-checking tools are useful for syntax/matching, but you must understand which policy set they loaded. A global policy file alone does not prove inclusion of AppProject runtime policies, claims, token validity, and all server settings.

Read tool limits and inputs in [argocd admin settings rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/). After policy checks, still verify the real request path with the appropriate subject.

## 11. Lab: token allowed to sync only one Application

The lab needs a practice Argo CD instance, a pre-existing target namespace `project-role-lab`, and suitable administrative permissions to prepare the project/token. Do not alter the global default policy of a shared system just to make test results match the table.

Other assumptions:

- Application CRs in namespace `argocd`.
- Target cluster is the same cluster hosting Argo CD; the in-cluster URL is used in examples.
- Lab repository is readable and all object names are dedicated to this exercise.
- CLI context `role-lab-admin` is available for preparation under an authorized identity.
- Permissions are tested through the Argo CD API server, not `--core`.

### 11.1. Declare project and automation role

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: project-role-lab
  namespace: argocd
spec:
  description: Verify a role restricted to a single Application
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: project-role-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: ci-alpha
      description: Read and sync only Application role-alpha
      policies:
        - p, proj:project-role-lab:ci-alpha, applications, get, project-role-lab/role-alpha, allow
        - p, proj:project-role-lab:ci-alpha, applications, sync, project-role-lab/role-alpha, allow
```

Replace the URL with the actual source, apply the project via the lab workflow, and read back the role/policy. This role has no human user groups attached in this lesson.

### 11.2. Prepare two Applications with different resources

In path `labs/project-roles/alpha`, use ConfigMap `role-alpha-settings`. In path `labs/project-roles/beta`, use ConfigMap `role-beta-settings`. Sample Alpha manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: role-alpha-settings
  namespace: project-role-lab
data:
  owner: alpha
```

The Beta manifest has name `role-beta-settings` and `data.owner: beta`. The two sources do not declare the same ConfigMap identity.

Applications:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: role-alpha
  namespace: argocd
spec:
  project: project-role-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/project-roles/alpha
  destination:
    server: https://kubernetes.default.svc
    namespace: project-role-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: role-beta
  namespace: argocd
spec:
  project: project-role-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/project-roles/beta
  destination:
    server: https://kubernetes.default.svc
    namespace: project-role-lab
```

Commit/push the sources, create both Applications, and review the baseline with the setup identity. Do not enable automated sync so operations by the lab token can be observed cleanly.

### 11.3. Issue the lab token without printing its value

In an authorized issuance session, ensure no CI token variable is overriding the admin credentials. PowerShell example holding output in a variable:

```powershell
$labRoleToken = argocd --argocd-context role-lab-admin proj role create-token `
    project-role-lab ci-alpha --expires-in 20m --token-only
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($labRoleToken)) {
    throw 'Failed to create lab token'
}
$labRoleToken = $labRoleToken.Trim()
```

Do not `Write-Output` the token variable, and do not enable transcript/debug modes that expose credentials. Use a controlled practice session or appropriate secret injection.

Using the setup identity, record token metadata via the role management mechanism: project, role, issued-at, expiry, and ID. Do not output the full bearer token into exercise records.

### 11.4. Actually use the role's credential to query permissions

The following temporarily uses the token in the process and restores the prior environment value:

```powershell
$previousRoleLabAuth = $env:ARGOCD_AUTH_TOKEN
try {
    $env:ARGOCD_AUTH_TOKEN = $labRoleToken
    argocd --argocd-context role-lab-admin account can-i get applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i sync applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i update applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i delete applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i sync applications project-role-lab/role-beta
    argocd --argocd-context role-lab-admin app get role-alpha
}
finally {
    if ($null -eq $previousRoleLabAuth) {
        Remove-Item Env:ARGOCD_AUTH_TOKEN -ErrorAction SilentlyContinue
    }
    else {
        $env:ARGOCD_AUTH_TOKEN = $previousRoleLabAuth
    }
}
```

The context name selects the endpoint/server in use; the environment variable inside the test block supplies the role token. Verify your actual CLI version uses the intended credential with no auth flags or other mechanisms overriding it.

Record each line's output. `can-i` checks do not perform real deletes/updates. If permissions outside the matrix appear, investigate the identity and effective policy before continuing.

### 11.5. Sync Alpha within lab scope

Once the permission matrix is confirmed, use the same temporary token method to review and run:

```bash
argocd app get role-alpha
argocd app sync role-alpha
argocd app get role-alpha --show-operation
```

These three commands must be executed using the role credential, not repeated under an admin session after restoring the environment variable. Also check the Alpha ConfigMap via the API using an authorized cluster-reading identity.

Do not attempt to delete Beta to prove the role lacks permission. The `can-i sync` result on Beta and suitable non-destructive checks already satisfy the exercise's permission objective.

### 11.6. Revoke and confirm the old token can no longer be used

Restore an identity permitted to manage tokens. Read the exact `issued-at` of the newly created token and use your running CLI's revoke syntax:

```text
argocd --argocd-context role-lab-admin proj role delete-token project-role-lab ci-alpha ISSUED_AT_OF_LAB_TOKEN
```

Replace the final argument with the actual numeric value, confirming the right lab credential when prompted by the CLI. Do not use a sample timestamp or pick another token merely because it belongs to the same role.

After revoking, temporarily reuse `$labRoleToken` for a harmless read request like `app get role-alpha` to confirm the old credential is no longer accepted. Restore the environment and clear the token variable when done:

```powershell
$labRoleToken = $null
```

Do not record the failed token in reports. Save the error/status type and enough metadata to correlate.

### 11.7. Required lab results

| Verification | Evidence |
|---|---|
| Subject matches role | Project/role and credential used |
| Alpha get/sync allowed | `can-i` and Alpha operation |
| Update/delete not granted by role | Permission check results, no real delete action |
| Beta not syncable by role | `can-i` result for Beta object |
| Sync stays within project policy | Alpha resource in right namespace/permitted type |
| Token revoked | Read request with old token rejected |

At the end, clean up lab Applications/ConfigMaps per agreed ownership and lifecycle. Cleaning up the exercise does not require expanding the CI role into a resource-deletion role.

## 12. Manage roles as owned policies

Roles should live in a reviewed AppProject declarative source. Document the purpose, owner, and affected integration groups before editing policies.

Changes that require scope evaluation:

- Changing a specific object to a wildcard.
- Adding `update`, `delete`, `override`, or `exec` actions.
- Attaching a group with broad membership.
- Moving a staging role into production scope.
- Opening permission to manage ApplicationSets or platform configuration resources.

These are behavioral changes, not mere YAML text edits. Test both cases that must be allowed and cases that must be denied using appropriate identities.

### Membership changes and login sessions

Removing someone from an IdP group must be evaluated against the system's token/session/claim refresh mechanism. Do not promise that an old session immediately loses all permissions just because the directory changed.

For integration credential incidents, identify tokens to revoke, related roles/policies, and operations already executed. Removing a human user's group binding does not replace revoking already-issued project tokens.

### Do not let old sources restore revoked permissions

If a role is generated by Helm, Kustomize, or a management Application, fix the right source. A live edit may be overwritten by an upstream source, causing broad roles or policies to reappear.

After changes, read back the live AppProject and verify with a request. Do not rely solely on a merged commit or a UI save-success banner.

## 13. Investigate role errors layer by layer

| Symptom | First check |
|---|---|
| User has group yet does not receive permissions | Do session groups/claims match `groups` in the role? |
| Role has right name yet policy has no effect | Does subject match `proj:project:role` and is object formatted right? |
| Token logs in yet cannot sync Alpha | Does role have `sync` action on the exact object? |
| `can-i` says yes yet operation fails | Project source/destination/resource policy, sync window, API, and environment state |
| Expected read-only user can still modify | Global/default/other group permissions or credential in use |
| App in another namespace denied | Does policy object match `project/namespace/application`? |
| Token expires mid-workflow | Lifetime, clock, and re-issuance/rotation workflow |
| Token revoked yet pipeline still runs | Is there a new token/another cached secret, right server and credential? |
| Role expanded unintentionally | Policy-owning source, wildcard/action edits, and owner review |
| Revoked yet sync is still running | Was the operation accepted before revocation time? |

When collecting evidence, capture Argo CD endpoint, identity/role, action/object, timestamp, and message. Avoid attaching bearer tokens; they are unnecessary for reviewers to understand permission discrepancies.

## 14. Expected outcomes

You should be able to design a role from a concrete task, write proper subject/action/object rules, choose an appropriate identity binding, and verify total effective permissions with real requests.

Roles for human teams should connect to governed memberships and login sessions. Roles for integrations need credentials with owners, expirations, rotation, and verified revocation. When both are managed declaratively and kept clearly scoped, AppProject becomes the place that expresses application team operational responsibilities in GitOps.