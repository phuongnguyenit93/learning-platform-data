# Distinguishing User Authentication from Action Authorization

In Argo CD, a successful login answers the question **"who is this?"**, while authorization answers the question **"what is this principal allowed to do, and on which resources?"**. The two steps are related, but they do not replace each other. A user with a valid login session may still be unable to view or sync an Application; a valid RBAC rule also does not make an expired token valid.

This lesson builds the authentication and authorization model of Argo CD, distinguishes user permissions from controller permissions on the target cluster, and verifies them with a local policy. The hands-on section does not require creating accounts, issuing tokens, or modifying the RBAC configuration of a shared installation.

## 1. Two Different Questions

| Aspect | Authentication | Authorization |
|---|---|---|
| Question | Who is the principal sending the request? | What actions is that principal allowed to perform? |
| Common inputs | Credentials, session, token, information from IdP | Subject, groups, role, action, resource, and object |
| Result | Identity accepted or request unauthenticated | A specific operation is allowed or denied |
| Success example | Argo CD identifies the user as `alice` | `alice` is allowed to `get` Application `team-lab/demo` |
| Failure example | Token expired or SSO flow did not complete | `alice` is not allowed to `sync` that Application |
| Corresponding fix | Fix login flow, token, or authentication config | Adjust mapping/policy within scope if there is a legitimate need |

An everyday analogy: an employee badge helps the system identify you; room access permissions determine which doors you can open. Knowing your identity does not mean you can open every door. In Argo CD, "being able to view the UI" also does not mean "being able to deploy every application."

A sync request can go through several steps:

```mermaid
flowchart LR
    C[UI or CLI sends request] --> N[Verify session or token]
    N --> I[Identity and claims accepted]
    I --> R[Evaluate action/resource/object permissions]
    R --> P[Check AppProject and deployment conditions]
    P --> K[Controller operates on Kubernetes using appropriate credentials]
```

Not every error at the end of the chain is a login failure. You need to find the exact step that denied the request.

## 2. How Does Argo CD Identify Users?

### Local accounts

Argo CD supports local accounts. An account can have the `login` capability to log in or `apiKey` to generate authentication tokens for API access. These are authentication/access capabilities of the account, not Application administration permissions.

Illustrative configuration example:

```yaml
# Relevant fields in argocd-cm, not a full replacement manifest
accounts.alice: login
accounts.training-bot: apiKey
```

Creating a local account still requires an appropriate RBAC policy; without a dedicated mapping, permissions may fall back to the installation's `policy.default`. Do not interpret `apiKey` as "an account allowed to call every API" or `login` as "allowed to sync." [Argo CD: Local users/accounts](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#local-usersaccounts).

### SSO and identity providers

Argo CD can integrate an identity provider via SSO, using direct OIDC configuration or Dex in appropriate setups. Users log in through the identity system; Argo CD receives identity information to establish/accept the session according to configuration.

Claims may include a subject identifying the user, groups, or configured attributes. Argo CD needs mappings from those values to the appropriate policies. Successfully logging in via an IdP while missing the required group claim is one reason a user is properly identified yet still lacks the expected permissions. [Argo CD: User Management and SSO](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/).

OpenID Connect is an identity layer on top of OAuth 2.0. Token validation in an OIDC flow involves issuer, audience, signature, and expiration according to standards/configuration; not every JWT string is accepted just because its payload can be read. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

### Automation principals

A pipeline or automation tool is also a principal that requires authentication and authorization. It can use an account/token prepared for that purpose, or a role/token mechanism aligned with the organization's design.

Do not use a personal account with broad permissions as the default model for every pipeline. Permissions should be tied to a specific job: for example, reading and syncing one Application rather than editing projects, registering clusters, or deleting all Applications. How tokens are created/issued is a separate task; in this lesson, you only need to understand who a token represents and which policy evaluates the request.

## 3. A Valid Token or Session Does Not Tell the Whole Permission Story

A token helps the server identify the principal and associated information within a supported flow. It is not a guarantee that the principal can perform every action for as long as the token remains valid.

You need to distinguish:

- **Token/session validity:** Is the token accepted by the current authentication mechanism?
- **Observed claims:** Which subject or groups are actually present in the request context?
- **Effective policy:** What permissions do those claims currently grant on specific resources?

Example:

```text
Session identifies: alice
Received groups: engineering-readers
Policy: this group can only get Applications in team-lab
Request: sync team-lab/demo
Result: alice identified successfully, sync operation denied
```

If the operations team updates RBAC so that the group can sync an Application, permissions can change without creating a new identity. Conversely, if the IdP just added the user to a group but the claims in the current session do not yet reflect the change, refreshing the login flow according to the system design may be necessary. Do not conflate policy changes with claim changes as the same operation.

### UI and CLI may use different sessions

A user who logs into the UI with SSO while the CLI uses a different context or account token will observe different results. Check:

```text
Argo CD server being called:
Argo CD CLI context:
Subject seen by the server:
Relevant groups/scopes:
Credential source of the current request:
```

Do not use a Kubernetes context as evidence of an Argo CD login identity. When the CLI calls the Argo CD API server, the Argo CD context and its session/token are what matter. The CLI `--core` mode uses a different Kubernetes access path; do not use it to prove the API server login flow is working.

Tokens are credentials. When investigating, do not include raw tokens, cookies, or passwords in reports, screenshots, or public decoder websites. Inspect claims using appropriate tools in a controlled environment; decoding a payload does not by itself verify the token's signature or validity.

## 4. RBAC Evaluates Principal, Action, and Scope

In Argo CD, policies can be configured via a system-wide RBAC ConfigMap and roles in AppProjects. RBAC uses subject-to-role mappings and allow/deny rules for operations. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

Basic structure:

```text
p, <subject or role>, <resource>, <action>, <object>, <allow or deny>
g, <user or group>, <role>
```

Example:

```csv
p, role:team-reader, applications, get, team-lab/*, allow
p, role:demo-deployer, applications, get, team-lab/demo, allow
p, role:demo-deployer, applications, sync, team-lab/demo, allow
g, alice, role:team-reader
g, bob, role:demo-deployer
```

Interpretation:

- `alice` has read access to Applications in the `team-lab` project according to the example pattern.
- `bob` has read and sync access specifically for `team-lab/demo`.
- There are no rules allowing them to delete an Application or modify an AppProject.

For Applications in the default control plane namespace, the permission object typically takes the form `<project>/<application>`. When Applications in any namespace is enabled, the policy object identifier includes the Application's namespace component; you must use the model matching your installation. Do not assume that Kubernetes namespace `team-lab` is automatically the Argo CD project name.

### Actions are not automatically equivalent

| Permission to grant | Meaning to review |
|---|---|
| `applications, get` | View Applications within scope |
| `applications, sync` | Request Application synchronization |
| `applications, update` | Modify Application objects/configuration per version policy |
| `applications, delete` | Delete Applications within granted scope |
| `logs, get` | Read logs via Argo CD when supported/permitted |
| `exec, create` | Open exec operations via Argo CD in appropriate configurations |

Being allowed to sync does not automatically grant permission to edit any project; being able to view an Application does not automatically grant exec into a Pod. Permissions for child resources, resource actions, or rollbacks have details that depend on version and configuration; do not infer from one short action that all related operations are granted.

Scoping by action must be paired with object scoping. A role with only the `sync` action but object `*` still has a broader scope than a role syncing only a single Application.

## 5. Group Mapping and Default Permissions

### Having a group in the IdP does not mean Argo CD uses it

With SSO, check the received claim values and the scope configuration used for RBAC. Argo CD documentation describes `scopes` as controlling which claims/scopes are evaluated in addition to `sub`; if unspecified, it defaults to `groups`. [Argo CD: Using SSO Users/Groups](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#using-sso-usersgroups).

Logic example:

```text
IdP has group: platform-deployers
Session receives claim: groups = [platform-deployers]
RBAC mapping: platform-deployers -> role:demo-deployer
Role policy: sync team-lab/demo
```

All of these links must be present. A group's display name on the IdP screen, a group ID, and the claim value may differ. The mapping must match the actual value Argo CD uses, not a guessed name.

When using both local accounts and SSO, avoid ambiguous principal names that might collide with a group claim. Follow your installation's recommendations and clearly distinguish principals/groups; do not treat a `g` line as a way to create a user or group in the IdP.

### `policy.default` establishes baseline permissions

An authenticated user can receive permissions from `policy.default` before individual mappings are evaluated. Therefore, "having no explicit role" does not guarantee "having no permissions." If the default role is a broad read role, newly logged-in users may see more than expected.

Argo CD documentation notes that permissions granted by the default policy cannot simply be narrowed by a user-specific deny rule. You must design the default role with an appropriate baseline and then grant additional permissions via groups/roles. [Argo CD: Default Policy for Authenticated Users](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Do not apply a "deny always wins everything" rule of thumb while ignoring the default policy step. In normal principal policy evaluation, a matching deny takes precedence over a matching allow, but the default policy is evaluated at a layer that must be understood separately.

### Anonymous access is a separate configuration

If anonymous access is enabled, unauthenticated users may receive default permissions per configuration. Thus, being able to read a page or an Application list does not prove a login succeeded. Check session state and anonymous configuration instead of inferring from the fact that the UI opens.

The built-in `admin` account has very broad permissions. Using it as proof that "everyone has been granted the right permissions" masks mapping errors for regular users. Testing least privilege requires a realistic representative principal or appropriately scoped policy checks.

## 6. Argo CD User Permissions Differ from Controller Permissions on the Target Cluster

There are at least three distinct credential paths:

```mermaid
flowchart TD
    U[User or pipeline] -->|Argo CD session/token| S[Argo CD API server]
    S -->|RBAC for operation| C[Application controller and sync process]
    C -->|Repository credentials| G[Git or manifest source]
    C -->|Configured credentials/impersonation| K[Target cluster Kubernetes API]
```

Comparison table:

| Access path | What to verify |
|---|---|
| User → Argo CD | Identity, session/token, Argo CD RBAC |
| Argo CD → Git/Helm/manifest source | Source credentials, read permissions, and revision |
| Argo CD → Kubernetes API | Sync credentials/impersonation, Kubernetes RBAC, and admission |

A successful SSO login does not grant the user cluster-admin kubeconfig access. Someone may be allowed to sync via Argo CD even without direct `kubectl` access to the cluster. Conversely, someone with their own kubeconfig does not automatically have equivalent Argo CD permissions.

After Argo CD authorizes a sync request, the controller may still encounter `Forbidden` from Kubernetes due to missing permissions to create a ConfigMap or patch a Deployment. Granting another sync role to the user will not fix that controller credential error. Kubernetes RBAC determines API permissions based on the actual principal sending the request. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

If the installation uses impersonation for deployments, you must inspect the effective principal for that flow. Do not assume every installation uses the exact same service account with identical permissions across all clusters.

## 7. Conditions Beyond User Permissions

Even when authenticated and granted RBAC `sync`, an Application is still subject to deployment conditions:

- Is the repository listed in the AppProject's `sourceRepos`?
- Is the destination allowed by the project?
- Is the resource type permitted by the resource policy?
- Is a sync window blocking the request?
- Can manifests be rendered/validated and is the target cluster reachable?

A `PermissionDenied` error does not always mean a missing RBAC line for the user. For example, the sync API may deny a request due to a sync window. Read the error message and status rather than granting `role:admin` to try to bypass it. [Argo CD: Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Practical model:

```text
Identity accepted
    + user has permission to request the operation
    + AppProject/sync conditions allow it
    + manifest source is accessible and renders
    + principal on target cluster has API permissions
    + Kubernetes accepts the payload
    -> only then can deployment complete
```

Do not use "login succeeded" to skip subsequent steps, nor use "deployment failed" to conclude that authentication is broken.

## 8. Local Practice: Having a Policy Does Not Mean Identities Exist

This section uses `argocd admin settings rbac validate` and `can` against a local file. The subjects `alice`, `bob`, and `carol` are merely simulated strings for the evaluator. You do not need to create three real accounts, need their tokens, or apply the file to a cluster.

You need an Argo CD CLI matching your version. Some versions still initialize a Kubernetes client/config when running `admin settings` commands even when the policy is read from a file; if the CLI requires a valid kubeconfig, use your existing lab configuration per version guidance. That does not turn a file check into an SSO login check or a command granting cluster permissions.

### 8.1. Policy file for the lab

Save in a local lab directory, for example `authz-lab-policy.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: authz-lab-policy
data:
  policy.default: role:lab-empty
  policy.matchMode: glob
  policy.csv: |
    p, role:lab-reader, applications, get, team-lab/*, allow
    p, role:lab-deployer, applications, get, team-lab/demo, allow
    p, role:lab-deployer, applications, sync, team-lab/demo, allow
    g, alice, role:lab-reader
    g, bob, role:lab-deployer
```

This is an evaluator input file, not a deployment configuration request. `role:lab-empty` has no rules granted in the file, so no baseline permissions obscure the example results. A broad read default role is intentionally avoided.

From the policy, predict in advance:

| Subject | Request | Expected |
|---|---|---|
| `alice` | get `team-lab/demo` | Allow |
| `alice` | sync `team-lab/demo` | Deny |
| `bob` | get `team-lab/demo` | Allow |
| `bob` | sync `team-lab/demo` | Allow |
| `bob` | delete `team-lab/demo` | Deny |
| `bob` | sync `other-team/demo` | Deny |
| `carol` | get `team-lab/demo` | Deny |

These are hypothetical authorization decisions when the subject is supplied to the evaluator. They do not prove `alice`, `bob`, or `carol` can log in.

### 8.2. Validate syntax

```bash
argocd admin settings rbac validate --policy-file authz-lab-policy.yaml
```

Expect the policy to be syntactically valid. Validation success does not prove the permissions match business requirements; an overly broad wildcard rule can still be syntactically valid. [Argo CD CLI: rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

Always pass `--policy-file` in this lab. Do not omit the flag and accidentally read another cluster's configuration, and do not apply the file "to make the tool see the policy."

### 8.3. Check decisions

```bash
argocd admin settings rbac can alice get applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can alice sync applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can bob sync applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can bob delete applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can bob sync applications other-team/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can carol get applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false
```

The argument order is subject, action, resource, and object. Disabling the inclusion of built-in policies in the example keeps the test policy set clear; it is only an evaluator option and does not disable built-in roles on a running Argo CD instance. [Argo CD CLI: rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

Compare the `Yes`/`No` output against the table. In current CLI versions, denied cases may return exit code 1; that is the expected result for a deny case, not a reason to broaden permissions. If running in a script that stops on non-zero exit codes, handle expected-deny cases explicitly.

### 8.4. Changing permissions without changing identity

In the lab file, add a rule allowing the reader to sync only demo:

```csv
p, role:lab-reader, applications, sync, team-lab/demo, allow
```

Validate and re-check `alice` syncing `demo`. The result changes to allow per policy, even without creating an account or renaming `alice`.

Next, check `alice` syncing another Application in the same project:

```bash
argocd admin settings rbac can alice sync applications team-lab/another-app \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false
```

Expect it to remain denied because the new rule only grants `team-lab/demo`. This exercise shows that permissions are bound to actions and objects, not just usernames.

Restore the file to the baseline after recording results to avoid confusion between runs.

### 8.5. Limitations of the lab

The lab demonstrates how a policy set evaluates subject/action/object strings. It does not verify that:

- Real users can log in or obtain valid tokens.
- SSO provides the right groups/scopes.
- The local policy matches the policy enforced by the server.
- AppProjects or sync windows allow deployment.
- The controller has Kubernetes permissions and workloads deploy successfully.

Those require other forms of evidence. Do not call a `Yes` policy test proof of successful deployment or proof of an authenticated identity.

## 9. Read-Only Cross-Check Against a Real Session If a Lab Environment Exists

This section only reads information and permission decisions for the currently logged-in account. There is no need to create users, grant new roles, or attempt to delete/sync a real application just to see whether it is allowed.

```bash
ARGO_CONTEXT=training-argocd

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i get applications team-lab/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications team-lab/demo \
  --argocd-context "$ARGO_CONTEXT"
```

`get-user-info` shows the principal/claims identified by the current flow. `account can-i` queries permission decisions for the current account. [Argo CD CLI: get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/), [account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Record the server/context, subject, relevant groups permitted to be shared, and the action and object tested. If using a token environment variable, note that the CLI's actual credentials may differ from the UI session; do not print the token value to the terminal just to identify the account.

If no lab session is available, stop at the local policy section. Do not use someone else's admin token or request elevated permissions merely to complete the lesson comparing the two concepts.

## 10. Diagnose by Evidence, Not by a Feeling of "Already Logged In"

| Symptom | Hypothesis to check | Useful evidence |
|---|---|---|
| Login/SSO does not complete | Authentication flow, redirect, issuer/client, or session | Error message, relevant config, credential-redacted logs |
| Token rejected/expired | Credentials no longer accepted | Current session, token expiry/type, and proper auth flow |
| Logged in but cannot see Application | `get` permission, object scope, default role, or group mapping | `get-user-info`, `can-i`, effective policy |
| Can view Application but cannot sync | Missing `sync` action or other deployment conditions | `can-i sync`, specific error, project/window |
| CLI and UI have different permissions | Different server, context, subject, or session claims | Compare session info in each flow |
| New users automatically see many projects | Broad default policy, inherited groups, or anonymous access | `policy.default`, mappings, authentication status |
| RBAC allows sync but sync reports Kubernetes Forbidden | Target cluster principal lacks API permissions | Verb/resource/namespace error, controller credentials/impersonation |
| Changed group in IdP but permissions not as expected | Session claims or scope/mapping config | Claims seen by server and proper session refresh flow |

HTTP 401 typically indicates credentials were not accepted; HTTP 403 or gRPC `PermissionDenied` typically indicates a denial decision. However, proxies, API flows, and policy layers can vary symptoms. Read the message and identify the rejecting layer rather than diagnosing from a single status code.

Do not fix authentication errors with a broad `allow` rule. Do not fix single-Application permission errors by turning everyone into an admin. The fix must match the actual principal, action, object, and control layer at fault.

## 11. Three Sample Scenarios

### Scenario A: SSO succeeds, only group mapping is missing

The user is properly identified, but claims lack the group used by the deployment policy. What is needed is to check the IdP claim, scopes, and exact mapping value. There is no need to modify the controller's Kubernetes permissions because the request has not even reached the deployment step.

If the business decision is that the person should only have read access, blocking sync is the correct result. A bug does not necessarily exist simply because a user wants an action to be allowed.

### Scenario B: Valid CI token cannot delete an Application

The pipeline has a read/sync role for a single Application. A delete request is denied even though the token is valid. This is authorization working as designed; re-issuing a token with the same identity/role will not magically create delete permissions.

If the job truly needs to delete, evaluate adding scoped permissions and lifecycle management rather than switching to a shared admin token.

### Scenario C: User can sync, but controller cannot create objects

`account can-i sync` returns allow, the Application is in the right project, yet the operation reports the deployment service account/credentials cannot create a resource type. Check permissions on the target cluster and the effective principal. This is a Kubernetes decision, not proof that the user account failed to log in.

## 12. Self-Check

**1. Does a valid token guarantee a user can sync every Application?**

No. A policy for the specific action/object and other deployment conditions are required.

**2. Does the line `g, alice, role:reader` create the `alice` account?**

No. It is a policy mapping. The identity must be provided through a separate authentication flow when using a real system.

**3. Does a policy test returning `Yes` for `bob` sync prove that `bob`'s SSO groups are configured correctly?**

No. The evaluator was supplied the subject directly; verifying real authentication and claims is a separate test.

**4. Does having a `cluster-admin` kubeconfig mean you can administer Argo CD?**

Not automatically. Those are different credentials/permission flows, though certain Kubernetes permissions may allow modifying Argo CD's own configuration if granted broadly; the actual scope must be evaluated.

**5. Why not use `admin` to verify a group's read role?**

Because an admin principal has broad permissions that can make every test case pass, hiding mapping errors or missing policies for the group under test.

**6. Is a logged-in user without a dedicated mapping guaranteed to have no permissions?**

No. Default policies, groups, inherited roles, or other configurations must still be evaluated.

When evaluating a request, clearly separate accepted identity, operation permissions, and actual deployment conditions. This analytical approach helps grant the exact permissions needed and pinpoint root causes when login or synchronization does not achieve the expected outcome.