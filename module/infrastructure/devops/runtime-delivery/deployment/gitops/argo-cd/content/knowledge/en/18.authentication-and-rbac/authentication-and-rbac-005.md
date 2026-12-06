# Writing RBAC Policies by Resource, Action, and Target Object

A request like "give the Catalog team permission to deploy staging" is not enough to write an accurate policy. You need to know which identity the team uses, what action it performs, and on which Application or Argo CD object.

Argo CD RBAC expresses those decisions through policies. The three most easily confused components are **resource**, **action**, and **object**: a resource is not always a Kubernetes kind, an action is not every familiar `kubectl` verb, and object format depends on the resource under evaluation.

This lesson belongs to the **Authentication and RBAC** chapter of module **DEVOPS_ARGO_CD**, focusing on reading/writing policies, scoping boundaries, and verifying both allowed permissions and permissions that must be denied.

## 1. Translating Requirements into Testable Requests

Suppose the requirement is:

```text
The Catalog release group can view and sync catalog-api in staging.
This group does not yet need to edit source/destination or delete the Application.
```

Break it down into requests:

| Principal | Resource | Action | Object |
|---|---|---|---|
| Release group | `applications` | `get` | `catalog-staging/catalog-api` |
| Release group | `applications` | `sync` | `catalog-staging/catalog-api` |
| Release group | `applications` | `update` | `catalog-staging/catalog-api` |
| Release group | `applications` | `delete` | `catalog-staging/catalog-api` |

The first two rows are required allowances. The last two rows are cases that must be tested to catch unintended over-granting.

### Do not start with wildcards

If you do not yet know which app needs operations, `applications, *, *` only hides missing information behind broad permissions. Finalize the job, object names, and identity lifecycle before generalizing into patterns.

A reviewable policy should read cleanly in plain language, for example: "the release role can sync only Application `catalog-api` in project `catalog-staging`."

## 2. `p` and `g` Syntax Serve Two Different Purposes

Allow/deny policy:

```text
p, subject, resource, action, object, effect
```

Binding to a role:

```text
g, user-or-group, role
```

Example for an SSO group:

```csv
p, role:catalog-release, applications, get, catalog-staging/catalog-api, allow
p, role:catalog-release, applications, sync, catalog-staging/catalog-api, allow
g, org:catalog-releasers, role:catalog-release
```

`p` defines role permissions. `g` connects the actual group value to that role. The group name in the example must match the claim actually provided by authentication/RBAC configuration.

Policy syntax and request structure are described in [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Reading a complete line

| Position | Example value | How to read |
|---|---|---|
| subject | `role:catalog-release` | Role receiving the policy |
| resource | `applications` | Argo CD authorization resource group |
| action | `sync` | Requested operation |
| object | `catalog-staging/catalog-api` | Target object/scope under evaluation |
| effect | `allow` | Permit when matching conditions hold |

Keep all fields intact and clearly separated. Inside a ConfigMap, use a block scalar so each CSV line stays intact instead of turning into a schema-invalid YAML list.

### Bindings do not configure login

`g, org:catalog-releasers, role:catalog-release` does not create a group in the IdP and does not create a local account with a password. It only takes effect when matching identities/claims enter the actual authentication path.

For local accounts, identify the subject and how policy applies per account config. Avoid naming accounts identically to external user-controllable groups and assuming they are unrelated.

## 3. Resource Refers to the Argo CD Authorization API

Common resources:

| Resource | What it controls in this lesson |
|---|---|
| `applications` | Applications and corresponding application operations |
| `projects` | AppProjects via the Argo CD API |
| `applicationsets` | ApplicationSet operations within evaluated scope |
| `logs` | Reading workload logs via Argo CD |
| `exec` | Running terminal/exec via Argo CD |
| `clusters` | Cluster entries registered in Argo CD |
| `repositories` | Repository entries managed by Argo CD |

Do not write `deployments, sync` just because an Application creates a Deployment. A request for an Application sync is evaluated against Argo CD resources/actions, while underlying Kubernetes execution permissions are a separate layer.

### Do not copy Kubernetes verbs straight into Argo CD

Kubernetes commonly uses get/list/watch/patch. An Argo CD list view does not necessarily require an action named `list` in policy. Use the resources/actions supported by the Argo CD API for the corresponding operation.

Valid action tables and tool aliases can vary by version. Official CLI code validates resources/actions and supports corresponding action path forms. [RBAC command implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/cmd/argocd/commands/admin/settings_rbac.go).

### Argo CD policies do not grant kubeconfig access

Granting someone `clusters, get` to view a cluster entry in Argo CD does not grant them Kubernetes credentials to run `kubectl`. Similarly, a user's sync permission does not raise the controller's cluster API permissions.

When an operation fails, distinguish requests denied by Argo CD RBAC from controller requests denied by the Kubernetes API.

## 4. Actions Must Match the Operation Type

Typical actions:

| Action | Meaning to review |
|---|---|
| `get` | Read the corresponding object or information |
| `create` | Create the corresponding object via API |
| `update` | Modify the corresponding object |
| `delete` | Request deletion of the corresponding object |
| `sync` | Request Application synchronization |
| `action/...` | Execute a named resource action |
| `override` | Override capability per mechanism/version |
| `rollback` | Dedicated rollback permission when corresponding mechanism is enabled |

Do not treat `get` as implicitly granting `sync`, or `sync` as another name for `update Application`. Grant both actions if a workflow needs to read results and request synchronization.

### Sync has operational impact

Sync can update workloads, run hooks, and execute lifecycles according to permitted configuration/operations. It must be granted according to release responsibility, not as a harmless observation check.

Special actions must be reviewed by actual behavior, not just UI button names. If a pipeline fails due to a missing specific capability, identify the denied request before changing the action to `*`.

### Rollback depends on separate permission config

Current documentation describes `server.rbac.rollback.enforce.enable`. When separate rollback checking is not enabled, rollback continues to use `sync` permissions for compatibility. Hence missing a `rollback` line does not prove someone with `sync` is blocked from rolling back.

When separation between releasers and rollback operators is required, verify your version/config and the actual request path. [Separate Rollback Permission](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#enabling-separate-rollback-permission).

## 5. Objects Are Formatted According to the Resource

For Applications in the control plane namespace, the object is usually:

```text
<project>/<application-name>
```

Example:

```csv
p, role:catalog-reader, applications, get, catalog-staging/catalog-api, allow
```

Here `catalog-staging` is the AppProject name. Do not replace it with the workload namespace simply because both values are often named similarly.

Other object examples:

| Resource | Sample object | Thing to remember |
|---|---|---|
| `applications` | `catalog-staging/catalog-api` | Project and Application |
| `projects` | `catalog-staging` | Project name |
| `logs` | `catalog-staging/catalog-api` | Scope of Application whose logs are read |
| `exec` | `catalog-staging/catalog-api` | Scope of Application whose workloads are exec'd |
| `clusters`, project-unscoped | `https://api.example.com:6443` | Server URL of the cluster entry |
| `clusters`, project-scoped | `catalog-staging/https://api.example.com:6443` | Project and server URL per corresponding mechanism |

Do not use the same `<project>/<app>` pattern for every resource. Before writing policies for repositories, extensions, or other resources, verify the object identity the API actually evaluates.

### Applications in other namespaces

When Application CRs reside outside the control plane namespace per the enabled feature, policy objects can take the form:

```text
<project>/<application-namespace>/<application-name>
```

Example:

```csv
p, role:catalog-reader, applications, get, catalog-staging/catalog-apps/catalog-api, allow
```

The middle namespace is where the Application CR lives. For Applications in the control plane, the two-segment compatibility rule still applies. [Applications in any namespace — RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/#application-rbac).

### ApplicationSets must be understood by app creation scope

An ApplicationSet is not simply an Application with more resources. When writing policies for it, read how the API determines which projects/scopes of Applications may be generated. Do not grant ApplicationSet management just to fix a single Application sync failure without establishing the need.

## 6. Separating Application Permissions from Child Resource Operations

In the current fine-grained mechanism, resource-operation actions take the form:

```text
<action>/<group>/<kind>/<namespace>/<name>
```

Example allowing Pod deletion for an app, for a reviewed operational need:

```csv
p, role:catalog-pod-operator, applications, delete//Pod/catalog-staging/*, catalog-staging/catalog-api, allow
```

Read the two independent scopes:

| Part | Scope |
|---|---|
| object `catalog-staging/catalog-api` | Application the request belongs to |
| action `delete//Pod/catalog-staging/*` | Operation type and matching Pod namespace/name |

The double slash `//` represents the empty core API group before kind `Pod`. Do not insert `v1` into the API group slot just because Pod's apiVersion is `v1`.

### Deleting an Application differs from deleting a Pod

The following policy speaks about the Application:

```csv
p, role:catalog-app-owner, applications, delete, catalog-staging/catalog-api, allow
```

Do not treat it as a policy that only deletes one resource inside the app. Deleting an Application can also trigger cascading deletion per corresponding configuration/lifecycle.

Therefore, a deny on Pod operations is not a backup or asset-protection mechanism if the user still holds permission to delete the Application via another path.

### Checking version compatibility behavior

Argo CD prior to v3 and configurations retaining inheritance may evaluate Application `update`/`delete` permissions toward child resources differently from the newer fine-grained default.

Read `server.rbac.disableApplicationFineGrainedRBACInheritance` and version guidance before concluding an `update`/`delete` policy is scoped as desired. Verify both Application and subresource actions.

Do not grant `update/*` or `delete/*` just for easy matching; they broaden operations below the Application and require explicit justification.

## 7. Resource Actions, Logs, and Exec Are Separate Permissions

Example allowing a Deployment restart action on one Application:

```csv
p, role:catalog-restarter, applications, action/apps/Deployment/restart, catalog-staging/catalog-api, allow
```

`restart` here is a resource action with the corresponding path name, not a standalone top-level RBAC action named `restart`.

The action must be provided/supported for the resource kind and version. Action content dictates actual mutations, so permission to invoke an action must be reviewed alongside that action's behavior. [Resource Actions](https://argo-cd.readthedocs.io/en/stable/operator-manual/resource_actions/).

### Reading logs

```csv
p, role:catalog-log-reader, applications, get, catalog-staging/catalog-api, allow
p, role:catalog-log-reader, logs, get, catalog-staging/catalog-api, allow
```

Example granting the ability to read app info and required logs. Do not assume every Application `get` role needs `exec`.

### Exec via Argo CD

```csv
p, role:catalog-terminal, applications, get, catalog-staging/catalog-api, allow
p, role:catalog-terminal, exec, create, catalog-staging/catalog-api, allow
```

This is a stronger operational capability than observing status. Only grant it when responsibilities call for it and required server/Kubernetes components are properly configured.

The object for this permission is Application-scoped; do not guess-append a Pod name to the end of the object and conclude you restricted it to a single Pod. Use the format and capabilities the API actually supports.

## 8. Wildcard Matching Does Not Behave Like Filesystem Paths

In glob mode, `/` does not act as a strict segment boundary as users often expect from filesystems.

Implication to review:

```csv
p, role:catalog-reader, applications, get, catalog-staging/*, allow
```

This rule intentionally opens the project scope and matching apps, including future apps matching the pattern. When using Applications in other namespaces, do not assume the wildcard matches only one segment after `/`.

For resource actions, abbreviated patterns can match more broadly than intended. Include full group/kind/namespace/name and test lookalike strings that must be denied.

### Glob and regex are configuration choices

`policy.matchMode` selects the matcher used. Do not put a regex-like line into a glob configuration and expect regex syntax to work.

Changing the match mode can affect the entire policy set, not only the rule under test. Only do it with proper inventory and verification; this lesson consistently uses glob in the lab.

### Broader object matching may exceed actual need

A pipeline needing one app should start with a specific object. If an entire project is needed later, review impact on existing and future apps rather than changing the string out of convenience.

A role named after an environment is also not automatically restricted to that environment if its object pattern or other policies remain broad.

## 9. Allow, Deny, and `policy.default` Must Be Read Together

Within matching policies, a `deny` is not overridden merely because an `allow` line appears after it. The formal model requires a matching allow and no matching deny under the corresponding evaluation rules. [Argo CD RBAC model](https://raw.githubusercontent.com/argoproj/argo-cd/stable/assets/model.conf).

Example in the same role:

```csv
p, role:staging-release, applications, sync, catalog-staging/*, allow
p, role:staging-release, applications, sync, catalog-staging/protected-app, deny
```

The goal is allowing sync for regular staging apps while blocking `protected-app`. Verify with specific requests rather than reading rules in a "last line wins" order.

### Default policy is evaluated as an earlier layer

If `policy.default` already grants broad access, a deny in an individual policy is not a reliable way to revoke that default permission. Keep the default small and verify the minimum permission level of identities without special groups.

Sample for a lab instance:

```yaml
data:
  policy.default: role:authenticated
  policy.matchMode: glob
```

The default role name here has no broad policies attached in this lesson. Do not alter the default config of a shared system without inventorying impacts.

### Built-in readonly is not a single-project reader

The built-in `role:readonly` has broad read scope across Argo CD. If the requirement is reading only Catalog staging, create a specific role for the needed objects and inspect other effective permissions.

Built-in policies can be checked by version at [builtin-policy.csv](https://raw.githubusercontent.com/argoproj/argo-cd/stable/assets/builtin-policy.csv).

### Multiple policy sources can contribute permissions

Read global configs, project roles, group/role bindings, default policies, and actual claims. If using `policy.<name>.csv` keys to merge configs, check the entire rendered set; a broad rule might reside in an extra key rather than the main `policy.csv`.

## 10. Place Policies in the Right Management Layer

ConfigMap excerpt for a specific release role:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-rbac-cm
    app.kubernetes.io/part-of: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:catalog-release, applications, get, catalog-staging/catalog-api, allow
    p, role:catalog-release, applications, sync, catalog-staging/catalog-api, allow
    g, org:catalog-releasers, role:catalog-release
```

This is a scoped example, not a full replacement for a running system's policies. Preserve other necessary settings and edit the Helm/Kustomize/GitOps source owning the ConfigMap.

ConfigMap structure is described in [argocd-rbac-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-rbac-cm-yaml/).

### Policies in project roles

When placing permissions in an AppProject, the subject must be the project's role:

```yaml
spec:
  roles:
    - name: api-sync
      policies:
        - p, proj:catalog-staging:api-sync, applications, get, catalog-staging/catalog-api, allow
        - p, proj:catalog-staging:api-sync, applications, sync, catalog-staging/catalog-api, allow
      groups:
        - org:catalog-releasers
```

Do not move a global role into a project simply by copying subject `role:catalog-release` verbatim. Project roles have their own structure, scope, and binding mechanism.

### Do not change both auth and permissions without separate evidence

If someone is denied, verify identity/claims first and then identify the resource/action/object request. Changing group mappings, wildcards, and default policy simultaneously makes it hard to tell what actually granted access.

## 11. Lab: Writing and Testing Local Policy

The first part of the lab requires neither creating nor deleting workloads. The validation tool reads a policy file and evaluates chosen request strings; corresponding Applications do not need to exist to demonstrate matching.

### 11.1. Prepare a test config file

Create a dedicated lab file `rbac-lab-cm.yaml` in your practice environment:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  policy.csv: |
    p, role:lab-reader, applications, get, rbac-lab/*, allow
    p, role:lab-release, applications, sync, rbac-lab/*, allow
    p, role:lab-release, applications, sync, rbac-lab/protected, deny
    g, role:lab-release, role:lab-reader
    g, org:lab-readers, role:lab-reader
    g, org:lab-releasers, role:lab-release
```

Line `g, role:lab-release, role:lab-reader` expresses that release receives corresponding reader permissions. The two org groups are mock values; the local lab tests roles/policies without configuring a real IdP yet.

### 11.2. Check syntax

```bash
argocd admin settings rbac validate --policy-file rbac-lab-cm.yaml
```

Validate checks syntactic validity of the input according to the tool/version. It does not inherently know the business requirement that `protected` must be blocked. [argocd admin settings rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

### 11.3. Write expectations before running requests

| Subject | Resource/action | Object | Lab expectation |
|---|---|---|---|
| `role:lab-reader` | `applications/get` | `rbac-lab/alpha` | Allow |
| `role:lab-reader` | `applications/sync` | `rbac-lab/alpha` | Deny |
| `role:lab-release` | `applications/get` | `rbac-lab/alpha` | Allow via reader |
| `role:lab-release` | `applications/sync` | `rbac-lab/alpha` | Allow |
| `role:lab-release` | `applications/sync` | `rbac-lab/protected` | Deny |
| `role:lab-release` | `applications/update` | `rbac-lab/alpha` | Deny |
| `role:lab-release` | `applications/delete` | `rbac-lab/alpha` | Deny |
| `role:lab-release` | `applications/get` | `another-project/alpha` | Deny |
| `role:lab-reader` | `logs/get` | `rbac-lab/alpha` | Deny since logs not granted |

### 11.4. Run a set of checks

```bash
argocd admin settings rbac can role:lab-reader get applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-reader sync applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release get applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release sync applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release sync applications rbac-lab/protected --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release delete applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
```

Add the remaining rows from the matrix. Record each request result and explain it via the corresponding rule/binding.

The `can` tool supports file inputs or live configuration depending on invocation. [argocd admin settings rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

### 11.5. Test a change with clear impact

On the local lab copy, change the reader `get` scope from `rbac-lab/*` to `rbac-lab/alpha`. Re-run read requests for Alpha and a Beta app in the same project.

Then restore the original version, swap the order of the allow/deny sync lines, and verify `protected` remains blocked per mechanism. Do not change the default policy in the same experiment so other variables stay constant.

This is a matching/policy exercise, not a cluster deployment. Do not use these results as proof that production SSO groups and runtime project roles are covered.

## 12. Live Verification with Real Identities in the Lab

If a dedicated lab instance exists with Applications `alpha` and `protected` in project `rbac-lab`, deliver the reviewed config via the proper management source. Do not overwrite a shared system's policy with a stripped-down lab file.

Prepare reader/releaser identities using an appropriate authentication mechanism. Verify actual groups/subjects; do not use an admin session to stand in for a role.

Under the identity being tested:

```bash
argocd account get-user-info
argocd account can-i get applications rbac-lab/alpha
argocd account can-i sync applications rbac-lab/alpha
argocd account can-i sync applications rbac-lab/protected
argocd account can-i delete applications rbac-lab/alpha
```

`account can-i` checks requests for the current identity without executing an actual delete. [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### Keep three conclusions distinct

```text
Local policy matches expectations
Real identity receives expected policy/claims
Actual operation succeeds through project/Kubernetes/API
```

The first result does not prove the second and third. After permission checks, only run a permitted lab operation with reviewed impact if runtime path verification is needed.

If `can-i` returns allow but sync is blocked by destination or resource policies, investigate the right layer. Do not widen actions/objects to fix an AppProject or Kubernetes issue.

### Do not verify denial using destructive operations

A `can-i` request or policy tool is sufficient to check intended denials within its scope. Do not delete a real Application just to see if policy blocks it.

With fine-grained resource permissions, prepare a full action-string matrix and verify in the lab according to inheritance config. When runtime testing is required, use dedicated practice resources with clear lifecycles.

## 13. Reviewing and Troubleshooting Effective Policies

| Symptom | What to inspect |
|---|---|
| Policy looks right but does not apply | Subject, binding, claims, and right server/context |
| Granted `get` but screen does not behave as expected | Actual resource/action requests and related read permissions |
| One rule accidentally matches multiple apps | Object pattern, glob/regex mode, and Application namespace |
| Deny exists but permission is still granted | Default policy and related evaluation/effective permission paths |
| Can delete Application unexpectedly | App `delete` action, wildcards, and other roles |
| Can operate on Pod even though only app permission intended | Fine-grained inheritance and actual version/config |
| Can read app but not logs | Is `logs` resource and `get` action granted? |
| Cannot use terminal | `exec`/`create` resource and corresponding execution config |
| Has `sync` and can still roll back | Is the separate rollback permission mechanism enabled? |
| Local test passes but live fails | Where do policy sets, runtime project roles, claims/tokens, and defaults differ? |
| Edited ConfigMap and old rules returned | Which Helm/Kustomize/GitOps source writes the policy? |

A short review record should note subject, resource, action, specific object; relevant allow/deny rules; default/global/project sources; and requests that must succeed/fail.

### Track scope changes

Changing a specific object to `project/*`, adding action `*`, or binding a new group are all real permission changes. Check future apps that may be added later as well.

When revoking, inspect remaining total permissions rather than removing a single line. Someone may still receive permissions from another role/group, and still-valid tokens require separate lifecycle management.

## 14. Target Outcomes

You should be able to translate operational needs into resource/action/object requests, write complete policies/bindings, and explain why a given request is allowed or denied.

Good policies have clear scope and verification matrices. When cross-checked against real identities, runtime policies, AppProjects, and Kubernetes permissions, RBAC becomes a reviewable component of GitOps application delivery.