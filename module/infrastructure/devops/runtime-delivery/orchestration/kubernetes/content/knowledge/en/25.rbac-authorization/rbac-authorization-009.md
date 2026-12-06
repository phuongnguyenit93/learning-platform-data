# Impersonate, Bind, Escalate Permissions, and Privilege-Escalation Paths

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration mechanisms from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting workloads following **desired state** and **safe operations** principles.

This lesson belongs to the **RBAC Authorization** chapter, focusing on three sensitive permissions frequently overlooked when assessing clusters:

- **`impersonate`**: send a Kubernetes API request under the identity of an allowed user/group/ServiceAccount or permitted identity attributes.
- **`bind`**: allowed to reference a Role/ClusterRole in a binding even when the operator does not possess all permissions of that role, **when also holding permission to create/update the corresponding binding**.
- **`escalate`**: allowed to create/update a Role/ClusterRole containing higher permissions than the operator's own current permissions, **when also holding permission to create/update the corresponding role**.

From these three permissions, we expand to **indirect privilege-escalation paths**: creating Pods with a privileged ServiceAccount, reading Secrets or issuing TokenRequests, modifying workloads/controllers with strong identities, altering admission, ClusterRole aggregation, and sensitive API subresources.

After this lesson, you will be able to:

1. Distinguish **authentication**, **impersonation**, **authorization**, and **RBAC privilege-escalation checks** in the API server.
2. Read `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`, `subjects`, `roleRef`, `verbs`, and `resourceNames` accurately.
3. Explain why having `create rolebindings` **does not necessarily** allow creating a binding to `cluster-admin`, and when `bind` changes the outcome.
4. Explain why having `update clusterroles` **does not necessarily** allow adding arbitrary permissions to a ClusterRole, and when `escalate` changes the outcome.
5. Identify the impact of `impersonate users/groups/serviceaccounts` and the issue of access **transferred across identities**.
6. Analyze escalation paths **without** directly holding the `bind`, `escalate`, or `impersonate` verbs.
7. Build least-privilege policies for a lab ServiceAccount, using `kubectl auth can-i` and reviewer impersonation **only when permitted** to verify allowed/denied permissions.
8. Perform RBAC permission reviews, audits, and incident response **without granting yourself privileges** or opening new attack paths.

> **Safety rules:** All **applicable** manifests in the lab grant only `get/list` on `pods` in a dedicated namespace. Other `impersonate`/`bind`/`escalate` snippets are labeled **analysis only, do not apply**. Do not create bindings to `cluster-admin`, do not grant yourself `system:masters`, do not issue ServiceAccount tokens for privileged accounts, and do not touch production roles/namespaces. `--as` checks must only be executed by reviewer accounts **already permitted to impersonate the specific target**.

## 1. Context: why are these three verbs dangerous?

Most people learning RBAC focus on familiar verbs: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`. However, certain verbs govern **the ability to assume an identity or grant permissions to others**, rather than just modifying an ordinary resource.

For example, someone with only Pod-viewing permission normally cannot view Secrets:

```text
User analyst
  get/list pods in namespace analytics  → may be allowed
  get secrets in namespace analytics    → not allowed
```

If that person can **impersonate** an identity permitted to read Secrets, or **bind** a Secret-reading role to themselves, or **escalate** an existing Role and assign it, the initial boundary can be bypassed.

The Kubernetes API server enforces **direct privilege-escalation** checks on Roles and RoleBindings; however, **indirect escalation paths** via controlling Pods/ServiceAccounts/Secrets can still occur if an organization grants overly broad permissions.

### 1.1. Do not confuse these concepts

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Which principal does the API request belong to? | User `developer@example.invalid` or KSA `build/runner` |
| Impersonation | Which identity is the caller **allowed to substitute** in this request? | Reviewer allowed to impersonate a KSA in a lab namespace |
| Authorization | What actions is the final principal allowed to perform? | Allowed `get pods`, disallowed `get secrets` |
| Privilege-escalation checks | Does creating/editing the role/binding grant permissions exceeding the actor's own permissions? | Creating a Role containing `delete namespaces` is rejected when lacking permissions |
| Admission/validation | Does the object or operation pass admission policies and other API checks? | Policy may reject a Pod using a privileged SA |

Authentication and authorization are two separate phases. `impersonate` changes the **identity context** against which the request is subsequently evaluated. `bind` and `escalate` alter **RBAC administrative capabilities**, not a principal's token.

### 1.2. Flow of a typical API request

```mermaid
flowchart TD
    Client["kubectl / Pod / controller"]
    AuthN["Authentication\nidentify caller"]
    Imp{"Impersonation requested?"}
    CheckImp["Check impersonate permission\non requested identity/attributes"]
    Effective["Effective user/group identity"]
    AuthZ["Authorization: RBAC and\nconfigured authorizers"]
    Admit["Admission / object validation\nand related RBAC escalation checks"]
    Store["API object updated or\nresponse returned"]
    Deny["Forbidden / deny"]
    Client --> AuthN --> Imp
    Imp -->|"Yes"| CheckImp
    CheckImp -->|"Allowed"| Effective
    CheckImp -->|"Denied"| Deny
    Imp -->|"No"| Effective
    Effective --> AuthZ
    AuthZ -->|"Allowed"| Admit
    AuthZ -->|"Denied"| Deny
    Admit -->|"Valid"| Store
    Admit -->|"Invalid"| Deny
```

This diagram helps distinguish layers; it is **not an exact specification of every internal ordering** of every admission plugin/authorizer. An operation allowed by RBAC can still be rejected by escalation checks, validation, admission webhooks, or other policies.

### 1.3. RBAC is an additive set of allow permissions

In standard RBAC:

- Rules allow a combination of `apiGroups/resources/verbs` and sometimes `resourceNames`.
- Multiple RoleBindings/ClusterRoleBindings can grant a subject permissions; **allow rules add up**.
- There is no priority `deny` rule in standard RBAC.
- An account may also be evaluated by other authorizers enabled on the cluster; **an RBAC review does not automatically capture policies outside RBAC**.

Therefore, when assessing effective permissions, check **every binding**, not just a binding whose name suggests "read-only". One harmless RoleBinding does not offset an overly broad ClusterRoleBinding.

## 2. Reviewing RBAC objects before discussing escalation

### 2.1. Role and ClusterRole

`Role` is defined **inside one namespace**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: app
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

`ClusterRole` is a **cluster-scoped** object:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: limited-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

A ClusterRole can hold permissions for namespaced resources, cluster-scoped resources, or non-resource URLs per API/schema. **The name ClusterRole does not automatically grant cluster-wide permissions** — effective scope also depends on binding type.

### 2.2. RoleBinding and ClusterRoleBinding

`RoleBinding` is a namespaced object:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-viewer
  namespace: app
subjects:
  - kind: ServiceAccount
    name: app-viewer
    namespace: app
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
```

A RoleBinding can reference a Role **in the same namespace** or a ClusterRole, yet its permissions apply only within the **RoleBinding's namespace** for namespaced resources. Referencing `cluster-admin` via a RoleBinding **does not** automatically grant cluster-scoped rights to delete nodes/namespaces/ClusterRoleBindings.

`ClusterRoleBinding` is a cluster-scoped object and references a **ClusterRole**:

```yaml
# STRUCTURAL ILLUSTRATION; do not apply without permissions and approval.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: global-limited-observer
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: monitoring
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: limited-observer
```

A ClusterRoleBinding grants the ClusterRole's permissions within their applicable scope **cluster-wide**, so it requires much stricter governance.

### 2.3. Immutable `roleRef`

For RoleBinding/ClusterRoleBinding, `roleRef` is an **immutable** field. Pointing a binding to a different role normally requires deleting and recreating the binding per procedure. However, `subjects` can be updated when the actor has appropriate permissions and passes relevant authorization/privilege-escalation checks.

That means reviewing only `roleRef` while ignoring **who is in `subjects`** is insufficient.

### 2.4. Verbs, subresources, and apiGroups

```text
get pods                  → read Pod object
get pods/log              → read Pod logs
create pods/exec          → establish exec session to container, per API verb
create pods/portforward   → port-forward, per API verb
create serviceaccounts/token → request token issuance for a ServiceAccount
```

Permissions on `pods` **do not automatically grant** permissions on all subresources like `pods/exec` or `pods/log`. When auditing roles with wildcard `resources: ["*"]`, account for sensitive subresources as well.

**Do not assume `get pods` allows `kubectl exec`.** Conversely, controlling Pods or Pod-creating controllers can be dangerous even without the `impersonate` verb.

### 2.5. `resourceNames` restricts the scope of certain verbs

Example:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
```

This restriction is useful for resources with fixed names. However:

- `create` normally cannot be restricted by `resourceNames` in the same way because the name may not yet be known at authorization time.
- With `list/watch` paired with `resourceNames`, clients need an appropriate field selector by name for authorization to succeed where supported.
- `get secrets` even for a single Secret can still read sensitive credentials — evaluate the **Secret's contents**, not just the count.

`resourceNames` is also commonly used to restrict **which specific roles** `bind`/`escalate` verbs target, though you must still check the Role/ClusterRole scope and permissions to create/edit related objects.

## 3. `impersonate` permission: changing the effective identity of an API request

### 3.1. Meaning

The Kubernetes API supports impersonation so an authorized caller can send requests **as another identity**. `kubectl --as` is the familiar interface for this.

Conceptual example:

```text
Initial caller: security-reviewer
Requested identity: system:serviceaccount:rbac-lab:pod-reader
API server: checks whether reviewer can impersonate that identity
If allowed:
  Subsequent RBAC request is evaluated with the impersonated identity
If denied:
  Request gets Forbidden before concluding the target identity's permissions
```

Impersonation helps reviewers verify least privilege without extracting ServiceAccount tokens/secrets. Yet allowing impersonation of **privileged identities** lets the caller send API requests under those identities; this is a very sensitive capability.

### 3.2. Impersonation targets

Depending on Kubernetes support and policy:

| Resource/attribute | Security significance | Examples to avoid granting broadly |
| --- | --- | --- |
| `users` | Allows impersonating a username | Impersonating administrative users |
| `groups` | Allows claiming membership in allowed groups | Privileged admin groups like `system:masters` |
| `serviceaccounts` | Allows impersonating a specific KSA | A KSA bound to a high-privilege ClusterRoleBinding |
| `userextras/...` | Allows declaring extra user attributes in impersonation requests | Adding trusted scopes/attributes relied on by authorizers |
| `uids` | Allows declaring user UID where endpoint/version supports | Uncontrolled UID/trust combinations |

For `userextras` and `uids`, subresource/authorization syntax and client support vary by API/version; **do not grant wildcard permissions just because use cases are unclear**.

### 3.3. Impersonation headers and verification steps

Clients can send impersonation details via HTTP headers such as `Impersonate-User`, `Impersonate-Group`, and extra attributes; `kubectl` provides flags such as `--as` and `--as-group`.

**Every identity component a caller wishes to impersonate must be permitted by matching policy.** Having permission to impersonate a username **does not automatically** allow adding arbitrary groups or extras. Group memberships and attributes must be explicitly authorized.

Example reviewer query **only when approved**:

```bash
# Reviewer must have permission to impersonate the corresponding lab KSA.
kubectl auth can-i get pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader
```

If the caller lacks permission to impersonate the ServiceAccount, the request can return **Forbidden**; there is no built-in right to "probe any identity" merely via `kubectl auth can-i`.

### 3.4. Warning about impersonating privileged groups

Suppose a Role/ClusterRole allows unrestricted `impersonate groups`. A caller can attach a very high-privilege group to the request identity, exceeding their original permissions. **There is no legitimate reason to grant wildcard group impersonation to regular developers or CI workloads.**

When a reviewer genuinely needs impersonation to verify RBAC:

- Use a dedicated audit account/group, with a ticket and expiration.
- Restrict **allowed ServiceAccounts or users** via exact `resourceNames`/matching scope.
- Do not add `impersonate` on groups/extras by default if unneeded.
- Enable auditing for impersonation and require access justification.
- Never use `--as-group` with administrative groups in labs.

### 3.5. `impersonate` differs from stealing a ServiceAccount token

A ServiceAccount can be impersonated/assumed via **different** paths:

1. The caller holds the matching API `impersonate` permission.
2. The caller can read a valid **token/credential** of the ServiceAccount (via leak, Secret, or runtime).
3. The caller can issue a **TokenRequest** for the ServiceAccount if granted the matching subresource permission.
4. The caller can **create/edit a Pod** running under a privileged ServiceAccount and execute code inside that Pod lacking appropriate admission/ownership controls.

Only the first path requires the direct `impersonate` verb. The other three can yield equivalent **action capability**, even though an RBAC audit sees no role containing `impersonate`.

## 4. `bind` permission: referencing a role exceeding current permissions

### 4.1. API server blocks a common self-escalation pattern

A user has:

```text
create rolebindings in namespace app
no get secrets
no cluster-admin permissions
```

That person **cannot automatically** create a RoleBinding referencing a role stronger than themselves. Kubernetes enforces privilege-escalation checks on RoleBinding/ClusterRoleBinding to prevent "granting yourself any role" solely via binding creation rights.

In general, when **creating/updating a binding**:

- The caller needs API **`create`/`update` permission on the binding** at scope.
- The caller must **already possess all permissions** contained in the referenced role at the relevant scope, **or** hold the `bind` permission on that Role/ClusterRole.

**Simply having `bind` does not automatically grant `create rolebindings`.** These are two distinct checks that must both pass for binding creation.

### 4.2. Decision diagram

```mermaid
flowchart TD
    A["Request to create / update RoleBinding"]
    B{"Has create/update RoleBinding\nin exact namespace?"}
    X["Forbidden"]
    C{"Holds all permissions in\nreferenced role at scope?"}
    D{"Has bind on referenced\nRole/ClusterRole?"}
    E["Passes RBAC binding escalation check\nsubject to admission/validation"]
    A --> B
    B -->|"No"| X
    B -->|"Yes"| C
    C -->|"Yes"| E
    C -->|"No"| D
    D -->|"Yes"| E
    D -->|"No"| X
```

In real execution, the API server evaluates the exact `roleRef`, namespace/binding scope, caller, and admission chain; the diagram simply clarifies the two sets of conditions.

### 4.3. Restricting `bind` to a single role can still be dangerous

A `bind` permission narrowed to reference only a role named `storage-admin` may look "less risky" than a wildcard. Yet if that role can modify PVCs/PVs, Secrets, or workload identities, any new binding pointing to it still poses major risk.

Reviews should ask:

1. Is it a Role or a ClusterRole?
2. Which verbs/resources are inside the role's rules?
3. How wide will a RoleBinding vs. ClusterRoleBinding grant scope?
4. Which **subjects** is the caller allowed to add to the binding?
5. Who can modify the target role in the future?
6. Does ClusterRole aggregation alter the target role's permissions?

**Restricting `bind` with `resourceNames` does not guarantee safety if the referenced role has overly broad permissions or changes unexpectedly.**

### 4.4. RoleBinding to ClusterRole is not equal to ClusterRoleBinding

Suppose a ClusterRole contains `get/list pods` and `get nodes`. When referenced by:

- **RoleBinding** in namespace `team-a`: grants permissions applicable to **namespaced resources in `team-a`**; does not grant cluster-wide `get nodes` via the RoleBinding alone.
- **ClusterRoleBinding**: grants the ClusterRole's permissions across the whole cluster, including corresponding cluster-scoped resources.

Therefore, when reviewing `bind`, examine the **exact kind and scope** of the binding. Do not judge by `roleRef.name` alone.

### 4.5. Immutable `roleRef` does not remove `subjects` update risk

A RoleBinding pointing to a high-privilege role with only one controlled subject can still be abused if a caller can **add subjects to the binding** and pass the relevant checks. Do not restrict only `create`; review `update`, `patch`, and `delete` on RoleBindings/ClusterRoleBindings.

## 5. `escalate` permission: creating or modifying roles with higher permissions

### 5.1. Privilege-escalation checks when editing rules

A user permitted to:

```text
create roles
update roles
```

cannot therefore add arbitrary permissions like `delete namespaces` or `get secrets` to a Role. Kubernetes enforces a check: when creating/updating a Role/ClusterRole, the actor must normally **already hold all permissions** included in the rules at the matching scope, **or** hold the `escalate` verb on that role type.

This means:

- `create roles`/`update roles`: allows managing Role resources under RBAC authorization.
- `escalate roles`: allows bypassing the **"do not create roles stronger than your own permissions"** check when managing Roles, within granted scope.
- `create clusterroles`/`update clusterroles` with `escalate clusterroles`: analogous for ClusterRoles, with broader cluster-wide impact.

**`escalate` does not automatically grant any permissions to the caller's own identity.** To exercise the new role's permissions, an appropriate binding or another granting mechanism is still needed.

### 5.2. Logic example

```text
Caller holds:
  get/list pods in namespace lab
  create/update roles in namespace lab
Caller wants to create Role:
  get/list secrets in namespace lab

If caller lacks get/list secrets and lacks matching escalate:
  API server may reject due to privilege escalation check.

If caller has escalate roles:
  Allowed to pass this check when creating/editing Role per permissions.
  Yet caller still lacks secrets permission merely because the Role exists.
  A matching RoleBinding/grant relationship is needed to use those permissions.
```

Kubernetes also applies validation/admission/authorization beyond this check. Do not assume holding `escalate` bypasses every API control.

### 5.3. Why is `escalate` plus `bind` an alarming combination?

A principal with permission to:

- Create/edit a Role with very broad rules via `escalate`.
- Create a RoleBinding referencing that role via `bind` or existing permissions.
- Add their own identity to `subjects`.

can construct a privilege-escalation path far beyond their initial scope unless blocked by other controls.

**Audits must inspect combinations of permissions**, not just flag the single keyword `escalate`. `bind` can be dangerous even without `escalate` if the target role is already privileged; `escalate` can be dangerous if bindings already exist pointing to a role the actor can edit.

### 5.4. Role and ClusterRole differ in escalation scope

With `escalate` on Roles in one namespace, risk lies mainly in **namespaced actions there** if matching bindings exist. With ClusterRoles—especially if ClusterRoleBindings already reference them—modifying rules can impact **many subjects cluster-wide**.

Therefore, `update/patch clusterroles`, `escalate clusterroles`, and `bind clusterroles` require stricter owners, approvers, and audits.

### 5.5. Aggregated ClusterRoles can shift permissions indirectly

Kubernetes features **ClusterRole aggregation**: a ClusterRole with `aggregationRule` automatically merges rules from ClusterRoles bearing matching labels. Default roles like `admin`, `edit`, and `view` use aggregation to extend across installed API resources.

**Structural explanation only; do not apply**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: example-aggregator
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        example.invalid/aggregate-to-team: "true"
rules: []
```

If someone permitted to manage a contributing ClusterRole/labels bypasses environment checks, the aggregated role's permissions can change **later**. That is why reviews check:

- Who can create/edit ClusterRoles and labels?
- Who can edit `aggregationRule`?
- Which subjects bind the aggregated role?
- Have CRD/extension changes introduced new rules?

**Do not claim you can bypass all privilege-escalation checks merely by adding labels.** Actual behavior remains subject to RBAC checks, role ownership, and the aggregation controller. Yet treating ClusterRoles as static YAML misses a major permission-change vector.

## 6. Comparing the three special verbs

| Verb | Affected target | Primary result | Extra permissions typically needed to act |
| --- | --- | --- | --- |
| `impersonate` | Users, groups, serviceaccounts, extras/UID where supported | Send requests under another identity | The impersonated principal must hold permission for the desired action |
| `bind` | Role/ClusterRole referenced by binding | Bypass check requiring ownership of all role rules when binding | Corresponding `create/update` RoleBinding/ClusterRoleBinding |
| `escalate` | Role/ClusterRole rules | Bypass check forbidding creating roles stronger than self | `create/update` Role/ClusterRole; separate binding to use the permissions |

### 6.1. They are not "the same shortcut"

`impersonate` does not edit roles or bindings. `bind` does not change a role's rules. `escalate` does not assign a role to the actor.

Yet all three affect **permission boundaries**. When an account combines these with CRUD permissions on RBAC resources, the risk profile changes dramatically.

### 6.2. Privilege risks do not require any of the three verbs

One of the most common review mistakes is:

> "The Role has no `impersonate`, `bind`, or `escalate`, so escalation is impossible."

That conclusion is **false**. You must check indirect permissions such as `create pods`, `update deployments`, `get secrets`, `create serviceaccounts/token`, and permissions to configure privileged controllers.

## 7. Indirect escalation paths: workload access means using the workload's identity

### 7.1. Creating Pods with an already-privileged ServiceAccount

Suppose namespace `payments` has ServiceAccount `payment-reconciler` bound to a sensitive role, or federated with a cloud workload identity able to access a cloud service.

A user with **Pod creation** permission in the namespace—yet zero direct `impersonate` permission—may be able to create a Pod running with `serviceAccountName: payment-reconciler`. Without admission guardrails and proper deployment controls, code inside that Pod can use the ServiceAccount's **runtime identity**.

Risk model:

```mermaid
flowchart TD
    A["Actor with create pods\nin namespace"]
    B["New Pod with\nprivileged serviceAccountName"]
    C["Token/identity issued\nto Pod per policy"]
    D["Code running in Pod\nmakes API requests"]
    E["Kubernetes RBAC / Cloud IAM\nallows per KSA identity"]
    G["Admission, namespace ownership,\nPod Security, IAM trust"]
    A --> B --> C --> D --> E
    G -. "restricts or blocks this path" .-> B
```

**No `impersonate` verb is needed** to become code running under a KSA if you can deploy workloads using that KSA. This **does not** mean every cluster is exploitable: admission policies, Kubernetes RBAC, Pod Security, external token injection, network settings, and workload controls can constrain it.

Mitigations:

- Restrict `create/patch/update pods` and PodTemplate controllers like Deployment, DaemonSet, Job, and CronJob.
- Separate namespaces by **trust boundary**, avoiding mixing workloads with differing cloud permissions in one namespace open to all developers.
- Use admission policies to control which workloads can use which KSAs when required by the threat model.
- Do not bind high-privilege cloud IAM or Kubernetes RBAC to the commonly used `default` KSA.
- Protect permissions to update `podTemplate`/images on workloads using privileged KSAs.

### 7.2. Modifying Deployments can be riskier than just reading Pods

An actor disallowed from creating Pods directly yet granted `patch deployments` can alter the image, command, env, `initContainers`, or Pod template of a Deployment already running with a strong ServiceAccount.

Therefore, review not only:

```text
create pods
```

but also:

```text
create/update/patch deployments
create/update/patch statefulsets
create/update/patch daemonsets
create/update/patch jobs
create/update/patch cronjobs
create/update/patch replicasets
```

and **custom controllers/CRDs** that can spawn Pods or act on behalf of users.

A high-privilege operator reading a user-editable CRD can become a **confused deputy** if the CRD lets callers instruct the operator to act beyond the caller's privileges. Risk depends on controller logic; do not automatically assume every CRD is an escalation path.

### 7.3. `pods/exec`, `pods/attach`, and ephemeral containers

If permitted to open exec/attach sessions or modify `pods/ephemeralcontainers` on a privileged Pod, an actor can affect runtime/containers and read data mounted into the Pod per process permissions.

Subresources to audit individually:

| API resource/subresource | Typical risk |
| --- | --- |
| `pods/exec` | Run commands in a container already holding ServiceAccount token/credentials |
| `pods/attach` | Interact with container process/terminal |
| `pods/portforward` | Access internal services via API tunnel within mechanism bounds |
| `pods/ephemeralcontainers` | Add debug container, potentially accessing runtime/namespaces per policy |
| `pods/log` | Logs may contain sensitive data if the app logs poorly |
| `pods` with `create/update/patch` | Create/modify workloads using another identity or running code |

**Never grant wildcard verbs/resources** to teams that only need to view logs or support operations. If `pods/log` is needed, grant `get` explicitly on that subresource and audit what appears in logs.

### 7.4. Reading Secrets can be equivalent to assuming workload privileges

`get/list/watch secrets` is very sensitive because Secrets can contain:

- Database passwords and API keys.
- Registry credentials.
- Legacy static cloud credentials.
- TLS private keys.
- Internal system tokens/credentials.
- Legacy ServiceAccount tokens in unmigrated systems.

Even without `impersonate`, reading a valid credential can let someone access external systems under the identity that credential represents.

**Never assume every Kubernetes Secret contains "harmless" data or is safe merely because values are base64.** Base64 encoding is not encryption. Restrict Secret access, use encryption at rest, audit, rotate, and adopt external secret management as appropriate.

### 7.5. Creating `serviceaccounts/token`

Kubernetes provides the **TokenRequest subresource**:

```text
apiGroup: ""
resource: serviceaccounts/token
verb: create
```

This permission allows requesting ServiceAccount tokens subject to API conditions, audiences, and bindings. If granted broadly, a caller can obtain credentials to authenticate as a ServiceAccount they should not represent.

When reviewing a Role:

```yaml
# ILLUSTRATION OF SENSITIVE RULE PLACEMENT ONLY; DO NOT APPLY.
rules:
  - apiGroups: [""]
    resources: ["serviceaccounts/token"]
    verbs: ["create"]
```

Do not assume this is a "harmless helper permission" just because `impersonate` is absent. Restrict subresource, target ServiceAccounts, and callers in design; `resourceNames` can help for named requests, yet **verify actual API/authorization behavior** rather than relying on it as the sole safeguard.

### 7.6. Privileged Pods, hostPath, and node-level escalation

A Pod created with access to the **host filesystem**, privileged containers, host namespaces, or node credentials can pose risks escaping the Kubernetes namespace if admission/security policies permit.

Key defense layers:

- Pod Security Admission (`restricted`/`baseline` per app requirements).
- Additional admission policies for `hostPath`, `hostNetwork`, `privileged`, and capabilities.
- Separate node pools, runtime hardening, and sandboxing where appropriate.
- Do not grant broad Pod create/update rights in namespaces running system DaemonSets.
- Protect node identity/metadata servers and kubelet credentials.

**RBAC `create pods` does not grant host-admin in every cluster.** Escalation depends on what Pod specs admission accepts, node/runtime setup, and enabled controls. Yet this is why Pod creation can never be treated as low-risk.

### 7.7. Other APIs to include in the threat model

Depending on environment, these also require serious review:

- `nodes/proxy` and certain node API subresources.
- `certificatesigningrequests` and related approval/signing permissions.
- Webhook configurations, admission policies, and APIService/CRD/controller configs.
- `validatingwebhookconfigurations`, `mutatingwebhookconfigurations`, and rights to modify their endpoints/trust.
- Creating/editing ServiceAccounts, RoleBindings, and resources watched by privileged operators/controllers.
- Editing storage/network resources that can access cross-namespace data/traffic.
- Reading or modifying backups/restores, Secrets, and external IAM trusts.

Not all of these automatically equal `cluster-admin`; assess each cluster's **API surface, controller behavior, admission, identities, network, owners, and failure modes**.

## 8. Risk map: from granted permissions to reachable permissions

### 8.1. Three layers of analysis

```text
Layer 1 — Direct permissions:
  What can the principal get/list/create/update/patch/delete?
  Do they have impersonate/bind/escalate?

Layer 2 — Permissions via controlled objects:
  Can the principal create/modify Pods using another KSA?
  Can they access tokens/Secrets or pods/exec?
  Can they edit controllers/CRDs causing a stronger principal to act?

Layer 3 — Permissions outside Kubernetes:
  Which cloud IAM roles are linked to Pods/KSAs?
  Are node metadata/instance profiles reachable?
  Which credentials or data can be read/exfiltrated?
```

This is a **defensive review** model: the goal is identifying where to tighten permissions and verify guardrails, **not performing privilege escalation on real clusters**.

### 8.2. Path and defense table

| Initial permission or capability | Potential escalation point | Priority defense |
| --- | --- | --- |
| `impersonate users/groups/serviceaccounts` | Requests evaluated as high-privilege subject | Exact scope, no wildcards, audit impersonation |
| `create rolebindings` + `bind` | Assign strong role to arbitrary subject | Restrict bindable roles, binding write rights, admission |
| `update clusterroles` + `escalate` | Expand rules on broadly bound role | Restrict ClusterRole edits, audit role diffs/aggregation |
| `create pods` | Pod runs under strong KSA, runtime token/identity | Namespace ownership, SA-use admission, Pod Security |
| `patch deployments/jobs` | Alter PodTemplate/command of privileged workload | Deployment ownership, GitOps policy, image review |
| `create serviceaccounts/token` | Obtain token for unauthorized KSA | Restrict TokenRequest rights, audit, TTL/audience |
| `get/list/watch secrets` | Read sensitive data or credentials | Least privilege, Secret hygiene, encryption, rotation |
| `create pods/exec` | Run commands in Pod carrying identity/credentials | Separate debug role, just-in-time, audit sessions |
| `update admission webhooks` | Alter accept/reject mechanism for API operations | Platform/security only, protected CI/IaC, audit |
| `update ClusterRole aggregation` | Alter permissions of aggregated role/bindings | Review labels/selectors and resulting policy |
| `update controller-specific CRDs` | Steer operator running with broad privileges | Controller authorization, API validation, tenancy design |
| Node-level APIs/host workloads | Access node identity or host filesystem | Pod Security, node isolation, kubelet API controls |

**No single "Has bind/escalate/impersonate?" column suffices to evaluate total risk.** Equivalent permissions can be reached indirectly through runtime paths.

### 8.3. Direct paths with RBAC objects

```mermaid
flowchart LR
    Caller["Caller permissions"]
    Imp["impersonate\na strong principal"]
    Bind["bind strong role\nvia allowed binding"]
    Esc["escalate edits role rules\ncombined with binding"]
    Effective["Higher effective privileges"]
    Caller --> Imp --> Effective
    Caller --> Bind --> Effective
    Caller --> Esc --> Effective
```

The three arrows represent **conditional models that can lead to risk**, not claims that one verb automatically completes every step. Additional permission requirements, admission, and target principals must still be assessed.

### 8.4. Indirect paths via workloads

```mermaid
flowchart LR
    Caller["Caller with\ncreate/patch workloads"]
    Pod["Pod under privileged\nKSA"]
    Token["Issued runtime\ntoken/identity"]
    API["Kubernetes API\nor Cloud API"]
    Guard["RBAC + Pod Security\nSA-use admission\ncloud IAM + NetworkPolicy"]
    Caller --> Pod --> Token --> API
    Guard -. "restricts path" .-> Pod
```

Kubernetes RBAC can prevent a caller from **directly** reading Secrets, yet cannot guarantee the caller cannot control **a Pod that itself is granted Secret read permissions**. Thus namespace identity boundaries and Pod management rights are critical.

## 9. Reviewing the three special verbs in Roles/ClusterRoles

### 9.1. Rules warranting priority review

The YAML below **illustrates risky patterns; do not apply it**:

```yaml
# ANTI-PATTERN: illustrates sensitive permission syntax; do not create this role.
rules:
  - apiGroups: [""]
    resources: ["users", "groups", "serviceaccounts"]
    verbs: ["impersonate"]
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["roles", "clusterroles"]
    verbs: ["escalate"]
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["roles", "clusterroles"]
    verbs: ["bind"]
```

A policy with these verbs **does not turn a user into an admin instantly**; they are enabling capabilities requiring target identities/roles and CRUD permissions. However, if granted broadly with unrestricted `resourceNames`, the risk is severe.

### 9.2. Inspect all elements of `rules`

Do not merely grep for a verb string:

- `verbs: ["*"]` includes the relevant verbs for that resource.
- `resources: ["*"]` can cover many resources/subresources per API semantics.
- A ClusterRole with an aggregation label may **not show the rule in its own base file** yet carry it in aggregated permissions.
- A binding can switch to another role via delete/recreate; immutable `roleRef` does not forbid delete/recreate.
- A subject can receive permissions from **multiple bindings**.
- Group membership/identity provider mappings can grant a user permissions invisible in bindings matching only their username.

### 9.3. `kubectl auth can-i` is useful yet does not replace policy review

On your current context:

```bash
kubectl config current-context
kubectl auth can-i --list -n YOUR_NAMESPACE
kubectl auth can-i get pods -n YOUR_NAMESPACE
kubectl auth can-i get secrets -n YOUR_NAMESPACE
```

Results reflect your current identity/authorizers. It may be unable to list all permissions when webhook authorizers/API limits exist; **do not treat `--list` as an absolute certification of a complex environment**.

Sensitive self-checks **do not execute those privileges**:

```bash
kubectl auth can-i impersonate serviceaccounts \
  --resource-name=pod-reader -n YOUR_NAMESPACE

kubectl auth can-i bind roles \
  --resource-name=pod-reader -n YOUR_NAMESPACE

kubectl auth can-i escalate roles \
  --resource-name=pod-reader -n YOUR_NAMESPACE

kubectl auth can-i create rolebindings -n YOUR_NAMESPACE
kubectl auth can-i update roles -n YOUR_NAMESPACE
```

`can-i` is an **authorization query** — it creates no bindings, modifies no roles, and does not actually impersonate the target identity. However, if you are running under an administrative context, commands may return `yes`; that **does not** mean the application's KSA is also allowed.

### 9.4. Scope when checking `bind`/`escalate`

Do not confuse:

```text
bind roles           within a namespace
bind clusterroles    on referenced ClusterRole names
escalate roles       within a namespace
escalate clusterroles at cluster level
```

Actual matching depends on resource kind, `resourceNames`, and scope. A RoleBinding can reference a ClusterRole, so checking `bind clusterroles` can matter even when the binding sits in a namespace. Do not draw conclusions solely from `can-i bind roles`.

### 9.5. Even `get/list` on RoleBindings matters

A read-only reviewer should inspect:

```bash
kubectl get roles,rolebindings -n YOUR_NAMESPACE
kubectl describe rolebinding ROLEBINDING_NAME -n YOUR_NAMESPACE
kubectl describe role ROLE_NAME -n YOUR_NAMESPACE
```

If permitted at cluster scope:

```bash
kubectl get clusterroles
kubectl get clusterrolebindings
kubectl describe clusterrole CLUSTERROLE_NAME
kubectl describe clusterrolebinding CLUSTERROLEBINDING_NAME
```

**Read only objects you are authorized to administer.** Do not demand `cluster-admin` just to gather info for a lesson; the platform team can export an approved inventory.

### 9.6. Inspect permissions granted indirectly via Groups

A user may belong to:

```text
team-developers
system:authenticated
groups from OIDC identity provider
```

RoleBindings/ClusterRoleBindings with `subjects.kind: Group` grant permissions to every member. A review searching only for usernames in `subjects` misses group-based bindings.

Be especially cautious with:

- `system:authenticated`: very broad scope covering authenticated principals.
- `system:serviceaccounts`: broad group of ServiceAccounts.
- `system:serviceaccounts:<namespace>`: all KSAs in that namespace.
- Administrative groups with cluster-wide permissions.

Never create RoleBindings for `system:authenticated` or all ServiceAccounts just to "fix Forbidden" for one application.

## 10. Least-privilege lab: Role and RoleBinding without escalation rights

This lab **performs no exploitation**, **grants no `impersonate/bind/escalate`**, creates no Secrets, deploys no privileged Pods, and edits no other namespace's RBAC.

The goal is creating a ServiceAccount that can only view Pods in its own namespace, then using **`SelfSubjectAccessReview`/`kubectl auth can-i`** and—**if the reviewer already holds permission to impersonate the lab KSA**—verifying permissions that ought to be denied.

### 10.1. Preflight

Required:

- An **authorized lab** cluster.
- Permission to create a namespace or an assigned dedicated namespace, plus permission to create ServiceAccount, Role, and RoleBinding inside it.
- No unexpected ClusterRoleBindings/group policies granting extra permissions to the lab KSA, or readiness to recognize that test outcomes depend on other bindings and investigate them.
- A reviewer account **permitted to impersonate the exact lab KSA**, if running the `--as` tests. If unavailable, stop before the `--as` section; **do not request wildcard impersonate or grant yourself permissions**.

Check:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace rbac-escalation-lab
```

**Only if the namespace does not exist yet and you have permission to create your own**:

```bash
kubectl create namespace rbac-escalation-lab
```

If the name belongs to someone else, choose another dedicated name and update **every** manifest/command consistently. Never place labs in namespaces running production KSAs or ClusterRoleBindings.

### 10.2. Create a ServiceAccount that does not auto-mount API tokens into Pods

Create file `rbac-lab-sa.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-reader
  namespace: rbac-escalation-lab
  labels:
    app.kubernetes.io/name: rbac-lab
automountServiceAccountToken: false
```

The ServiceAccount sets `automountServiceAccountToken: false` so a Pod using it **does not automatically carry an API token** by default. This does not alter the KSA's RBAC rules, and does not prevent an explicitly declared projected token if Pod/cluster permits.

Apply:

```bash
kubectl apply --dry-run=server -f rbac-lab-sa.yaml
kubectl apply -f rbac-lab-sa.yaml
kubectl get serviceaccount pod-reader -n rbac-escalation-lab -o yaml
```

This KSA has no Role bindings yet in the lab.

### 10.3. Create a minimal Role

Create file `rbac-lab-role.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: rbac-escalation-lab
rules:
  - apiGroups: [""]
    resources:
      - pods
    verbs:
      - get
      - list
```

This Role **has no**:

- Permission to view Secrets/ConfigMaps.
- Permission to create/edit Pods, Deployments, or RoleBindings.
- Permission to read Pod logs or exec.
- `impersonate`/`bind`/`escalate` permissions.
- Cluster-scoped permissions.

This is intentional for testing least privilege.

```bash
kubectl apply --dry-run=server -f rbac-lab-role.yaml
kubectl apply -f rbac-lab-role.yaml
kubectl describe role read-pods-only -n rbac-escalation-lab
```

### 10.4. Bind the Role to the exact KSA

Create file `rbac-lab-binding.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-read-pods
  namespace: rbac-escalation-lab
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-escalation-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
```

Because the Role only contains `get/list pods`, the operator needs:

1. Permission to create RoleBindings in the namespace.
2. Existing possession of the corresponding permissions of the referenced Role, **or** specific `bind` permission per API server checks.

If `kubectl apply` returns Forbidden due to missing role/binding rights, that may be a **proper guardrail**. Do not grant yourself `bind` or `cluster-admin` to "pass the lab"; ask an authorized admin to create the binding via approved process, or focus on the analysis portion.

Apply:

```bash
kubectl apply --dry-run=server -f rbac-lab-binding.yaml
kubectl apply -f rbac-lab-binding.yaml
kubectl describe rolebinding bind-read-pods -n rbac-escalation-lab
```

### 10.5. Trace exact subject and roleRef

```bash
kubectl get role read-pods-only -n rbac-escalation-lab -o yaml
kubectl get rolebinding bind-read-pods -n rbac-escalation-lab -o yaml
kubectl get serviceaccount pod-reader -n rbac-escalation-lab -o yaml
```

Read back:

```text
RoleBinding.metadata.namespace = rbac-escalation-lab
RoleBinding.subjects[0]        = ServiceAccount pod-reader
RoleBinding.roleRef.name       = read-pods-only
Role.rules                     = get/list pods
```

Do not inspect only `kubectl get rolebindings` because the `ROLE` column shows only the referenced role's **name**, not whether the role's rules are dangerous.

### 10.6. Check whether the reviewer can impersonate the lab KSA

Only if you are a **platform-authorized reviewer**:

```bash
kubectl auth can-i impersonate serviceaccounts \
  --resource-name=pod-reader \
  -n rbac-escalation-lab
```

**If the result is `no` or Forbidden, skip step 10.7.** That is a valid security boundary; do not grant impersonate just to "make the demo work". You can ask an already-authorized reviewer to run the test, or verify rules strictly by reading manifests.

A `yes` result for the reviewer principal is sensitive information: the reviewer can send API requests under the target KSA's identity. Ensure actions are audited, match the ticket/scope, and the KSA exists only in the lab.

### 10.7. Verify KSA permissions via `--as` — only for authorized reviewers

The commands below **do not read the KSA's token**; they ask the API server to perform an impersonation check and then evaluate authorization for the target identity.

**Positive tests**:

```bash
# Run only if step 10.6 permits the reviewer to impersonate this KSA.
kubectl auth can-i get pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i list pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader
```

Expected `yes` if the RoleBinding is properly applied and no other policy intervenes. **If `Forbidden` occurs due to lacking impersonate**, never read that as "the KSA cannot view Pods"; it is **the reviewer's permission** that was blocked first.

**Negative tests**:

```bash
# Authorization-query commands only; DO NOT perform the actions.
kubectl auth can-i get secrets \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i create pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i create rolebindings \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i escalate roles \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i bind roles \
  -n rbac-escalation-lab \
  --resource-name=read-pods-only \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i impersonate serviceaccounts \
  -n rbac-escalation-lab \
  --resource-name=pod-reader \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader
```

Expected `no` for permissions **not** granted by the lab manifests. If a check returns `yes`, **do not immediately conclude the lab is broken**; another rolebinding/clusterrolebinding or authorizer may grant it to that KSA. Analyze effective permissions and the cluster baseline. The lab only adds a new binding; it does not remove pre-existing platform grants.

**Two key points about `can-i`:**

1. `can-i bind roles` checks the **direct `bind` verb**, not the full question "if I create a RoleBinding to a role whose permissions I already hold, will the API allow it?". Those are two different conditions.
2. `can-i escalate roles` checks the direct verb, not executing `create/update Role`; a user can create a Role **not exceeding their permissions** without needing `escalate`.

### 10.8. Exercises without impersonation

If no reviewer is permitted to use `--as`, you can still learn safely:

1. Read `rbac-lab-role.yaml` and point out only `get/list pods`.
2. Read `rbac-lab-binding.yaml` and identify the subject granted the Role.
3. Run `kubectl auth can-i` **without `--as`** to understand the **current account's** permissions without confusing them with the KSA:

```bash
kubectl auth can-i get pods -n rbac-escalation-lab
kubectl auth can-i get secrets -n rbac-escalation-lab
kubectl auth can-i create rolebindings -n rbac-escalation-lab
```

4. Compare the three identities: the person running `kubectl`, KSA `pod-reader`, and the user/group inside RoleBinding.
5. Explicitly record **impersonated identity tests not run** due to lacking permission. Never add bindings to bypass this limit.

### 10.9. A RoleBinding does not need a minted token to take effect

KSA `pod-reader` receives permissions per binding as soon as rules take effect for requests authenticated as that KSA. The lab does not need to create:

```yaml
# DO NOT create legacy token Secrets to "test RBAC".
type: kubernetes.io/service-account-token
```

Long-lived tokens/Secrets holding tokens increase exposure surface. Reviewer impersonation can check permissions **without holding a KSA JWT**. When an app genuinely needs the Kubernetes API, prefer projected ServiceAccount tokens with suitable audience/TTL and minimal RBAC.

### 10.10. Clean up lab resources by exact ownership

```bash
# Delete only the three resources created by the lab in its dedicated namespace.
kubectl delete -f rbac-lab-binding.yaml
kubectl delete -f rbac-lab-role.yaml
kubectl delete -f rbac-lab-sa.yaml

# Delete the namespace only if you created it yourself and it holds no other resources.
kubectl delete namespace rbac-escalation-lab
```

Never delete ClusterRoles/ClusterRoleBindings or system roles to "clean RBAC". If you lack deletion rights, follow the owner's process; do not request `cluster-admin` for cleanup.

### 10.11. What the lab proved vs. did not prove

| Observation | Valid conclusion | Must not be inferred |
| --- | --- | --- |
| Role contains `get/list pods` | This Role has a small permission scope | KSA receives no other permissions from other bindings |
| RoleBinding targets one ServiceAccount | One KSA is granted the Role via binding | KSA cannot be used by an actor with Pod creation rights |
| `--as` positive test returns `yes` | API server recognizes KSA holds the queried permission | Request actually executed or Pod/Secret runtime is safe |
| Negative test returns `no` | KSA is denied that action under current conditions | Zero indirect escalation paths exist |
| Reviewer gets `Forbidden` on `--as` | Caller cannot impersonate requested identity | KSA lacks permission to perform the queried action |
| KSA `automountServiceAccountToken: false` | API token is not auto-mounted by default | No way exists to request a projected token when a principal has rights |

## 11. Practical scenarios: reading risks before editing YAML

### 11.1. Developer has RoleBinding creation permission yet cannot bind high-privilege role

**Context:** Team needs to assign a Pod-reading Role to a test ServiceAccount. The user has `create rolebindings` and `get/list pods`, without `get secrets`.

**Interpretation:** The API server can allow creating a binding to a role whose permissions the actor already holds; binding to a role containing `get secrets` hits privilege-escalation checks and can be denied without `bind`.

**Right action:** Keep Roles small and provide approval workflows for sensitive bindings; **do not add `bind: "*"`** to reduce tickets.

### 11.2. Engineer has `update roles` yet cannot edit a role to read Secrets

**Context:** A Role originally only had `get pods`; the engineer tries to add `get secrets` despite lacking that permission themselves.

**Interpretation:** `update roles` only authorizes requesting a Role update; when exceeding owned permissions, the API server rejects it per escalation checks.

**Right action:** Verify if Secret permission is truly needed; if so, security/owners evaluate scope, resource names, and secret managers. Never grant `escalate` to engineers just to add arbitrary rules.

### 11.3. CI/CD can create Deployments in a production namespace

**Context:** A CI account lacks `impersonate`, `bind`, and `escalate`, yet can patch a Deployment running with a KSA linked to strong cloud IAM.

**Risk:** Editing `PodTemplate`/image/command can run different code under that workload identity.

**Mitigation:** Control the pipeline, review image digests/signed artifacts, restrict who can edit `PodTemplate`, enforce admission controlling KSA/namespace usage, apply least-privilege cloud IAM, and audit deployment changes.

**Lesson:** Lacking the three special verbs **does not prove a CI account cannot impact cloud privileges**.

### 11.4. `default` ServiceAccount bound to a high-privilege role

**Context:** Many Pods default to the `default` KSA in a namespace; a team attaches a broad role to that KSA to make a job run quickly.

**Risk:** Other workloads inherit the same KSA, or an actor with Pod creation permission can run under that identity.

**Mitigation:** Create a dedicated KSA for the job needing permissions, remove broad bindings from `default`, verify actual workloads, admission/namespace ownership, and token auto-mount policies.

### 11.5. Debug role containing `pods/exec` across all namespaces

**Context:** Operations support needs to read logs, yet is granted wildcard `create pods/exec` cluster-wide.

**Risk:** Exec into privileged Pods can grant access to tokens, env credentials, mounted volumes, and external systems depending on runtime.

**Mitigation:** Separate read-only `pods/log` from `pods/exec`, grant debug privileges just-in-time scoped to approved namespaces/workloads, and audit access sessions.

### 11.6. ServiceAccount permitted `create serviceaccounts/token`

**Context:** A controller has permission to mint tokens for KSAs it does not own.

**Risk:** Can obtain credentials for another identity if API/token requests succeed; this does not require the `impersonate` verb.

**Mitigation:** Restrict callers, target KSAs, audience/TTL, and use platform-approved controller mechanisms; audit TokenRequests. Never grant this to ordinary cronjobs just because they "need the Kubernetes API".

### 11.7. User allowed to update ClusterRoles with aggregation labels

**Context:** ClusterRoles selected by the `aggregationRule` of an aggregated role bound by many teams.

**Risk:** A rule/label/selector change (if valid and permitted) can propagate permissions into the aggregated role, affecting many subjects.

**Mitigation:** Review **effective aggregated rules**, restrict permissions to edit ClusterRoles/aggregation, enforce RBAC privilege-escalation prevention, and audit diffs. Never treat `rules: []` in an aggregator manifest as proof of empty effective permissions.

### 11.8. Namespaced RoleBinding pointing to `cluster-admin`

**Context:** A reviewer sees a RoleBinding in namespace `sandbox` referencing ClusterRole `cluster-admin`.

**Interpretation:** This is **very broad within the namespaced resources of `sandbox`**, yet **not identical to a cluster-wide `cluster-admin` ClusterRoleBinding**. It can still grant Secret reads, workload edits, Pod creation, and sensitive actions inside the namespace.

**Mitigation:** Never treat it as harmless just because it omits cluster-scoped rights; replace with a least-privilege Role/ClusterRole and audit existing Pods/ServiceAccounts in that namespace.

### 11.9. ClusterRoleBinding pointing to an overly broad group

**Context:** A ClusterRoleBinding grants sensitive permissions to `system:authenticated` or a large group.

**Risk:** The number of principals receiving permissions can be larger than expected, including service account identities or new users.

**Mitigation:** Verify real group membership, narrow subjects to actual needs, monitor new identities, and roll back via IaC review.

### 11.10. Pod with a strong cloud workload identity

**Context:** KSA `orders/exporter` is trusted by cloud IAM to write to object storage. An actor has Pod creation permission in that namespace.

**Risk:** The actor can run code under that KSA and call cloud APIs with the workload's rights; Kubernetes RBAC `get secrets` may be irrelevant.

**Mitigation:** Exact cloud IAM issuer/subject/action/resource scoping, control namespace deploy rights, admission for KSA usage, metadata isolation, network egress, and cloud auditing.

### 11.11. App permitted to edit a privileged operator's custom resource

**Context:** An operator watches a CRD and creates namespaces, Secrets, or infrastructure when a CR is written.

**Risk:** If the CRD API permits arbitrary target specification and the operator lacks tenancy enforcement, a caller editing the CR can cause the **operator to act beyond the caller's scope**.

**Mitigation:** Controller authorization/ownership checks, spec validation, narrow operator service account, namespace/tenant CRD permissions, and admission/OPA/Kyverno/ValidatingAdmissionPolicy where appropriate.

### 11.12. Operator sees `Forbidden: attempt to grant extra privileges`

**Context:** Applying a Role/RoleBinding is rejected by the API server despite having `create/update`.

**Interpretation:** Likely **RBAC privilege escalation protection**—a defensive signal to understand, not a network error or default "API server bug".

**Right action:** Read error details, check role rules, effective permissions, binding references, and approvers. Fix the design to grant only required permissions rather than requesting broad `escalate`/`bind`.

## 12. Layered troubleshooting of `Forbidden`

### 12.1. Analysis workflow

```mermaid
flowchart TD
    A["kubectl apply / API request gets Forbidden"]
    B{"Right kubeconfig context,\nprincipal, and namespace?"}
    C["Check context, user, serviceaccount,\nand resource name"]
    D{"Has create/update permission\non target resource?"}
    E["kubectl auth can-i for exact verb/resource/scope"]
    F{"Creating/editing Role with rules\nexceeding current permissions?"}
    G["RBAC escalation check:\ncaller holds all rights or escalate?"]
    H{"Creating/editing binding to role\nexceeding caller's permissions?"}
    I["Binding check:\ncaller holds all rights or bind?"]
    J["Check admission/validation,\naggregated rules, and audit"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"Yes"| G --> J
    F -->|"No"| H
    H -->|"Yes"| I --> J
    H -->|"No"| J
```

**Not every `Forbidden` is caused by missing `escalate`.** Sometimes a resource is denied by normal RBAC, an admission webhook, wrong scope, group mapping, or another policy.

### 12.2. Missing `create rolebindings`

An error might read:

```text
User cannot create resource "rolebindings"
in API group "rbac.authorization.k8s.io"
in namespace "app"
```

Check:

```bash
kubectl auth can-i create rolebindings -n app
```

If `no`, adding `bind` also **does not automatically** grant `create rolebindings`. Assign a principal permitted to manage RoleBindings or use an approval workflow.

### 12.3. Binding creation blocked despite `create rolebindings`

Symptom may include the phrase:

```text
attempting to grant RBAC permissions not currently held
```

Check:

1. `roleRef.kind/name`: referencing a Role or ClusterRole?
2. Which rules does that Role contain?
3. Does the caller hold all those permissions **at the matching scope**?
4. Does the caller hold `bind` on that exact target role?
5. Is the binding in the right namespace/scope?

Never run `kubectl create clusterrolebinding ... cluster-admin` as a test, because that is a privilege change, not a diagnostic query.

### 12.4. Role edit blocked because rules exceed permissions

Example addition to a role:

```yaml
# ILLUSTRATIVE SNIPPET of new rule needing review; do not apply.
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list"]
```

If the caller lacks those permissions and lacks matching `escalate`, create/update can be denied. **Do not resolve it by granting `escalate` on all roles/clusterroles.** Narrow the scope, use an authorized owner per workflow, or request a policy review.

### 12.5. `kubectl auth can-i --as` returns Forbidden

Separate two cases:

**A. Reviewer lacks impersonate permission:** The API server rejected the **impersonation request itself**, returning no yes/no answer about the target KSA's permissions.

**B. Reviewer can impersonate:** The system returns `yes`/`no` for the queried action under the target identity, yet other authorizers or admission policies may still affect real requests.

Before testing, verify the reviewer is permitted to impersonate the exact KSA. Do not add `--as-group` or impersonate an admin group to "get enough permissions".

### 12.6. `get pods` succeeds yet `get pods/log` fails

These are distinct subresource permissions:

```bash
kubectl auth can-i get pods -n YOUR_NAMESPACE
kubectl auth can-i get pods/log -n YOUR_NAMESPACE
```

Do not open `resources: ["*"]` to fix a log-reading command. Consider granting `get pods/log` explicitly if the operator genuinely needs logs and data classification permits.

### 12.7. KSA has `get pods` yet the Pod cannot call the API

RBAC is only **authorization**; the Pod also needs:

- Exact ServiceAccount.
- Token or authentication mechanism supplied to the Pod.
- Token with the right audience for the Kubernetes API.
- Working network/DNS/TLS to the API server.
- Application SDK using the right credentials.

If `automountServiceAccountToken: false` or the Pod lacks an explicit token mount, the process may lack credentials even though a RoleBinding exists. Do not resolve this by granting `cluster-admin`.

### 12.8. Pod has a cloud role yet cannot read Kubernetes Secrets

Cloud IAM/WIF/IRSA/Pod Identity/Entra Workload ID and Kubernetes RBAC are **two separate permission systems**. A Pod can read S3 while lacking `get secrets` on the Kubernetes API — that can be intentional least-privilege design.

To consume Secret data, decide clearly whether you need a **Secret mount**, external secret manager, or direct cloud API; grant permission on the exact resource rather than using cloud admin to fix Kubernetes RBAC.

### 12.9. Useful audit events

In platform-provided audit logs, inspect fields such as:

- Actual calling principal (`user.username`, groups per audit schema).
- `impersonatedUser` if the request used impersonation and audit policy records it.
- `verb`, `objectRef.apiGroup/resource/subresource/namespace/name`.
- `requestURI`, `sourceIPs`, `userAgent`.
- `responseStatus.code`/`reason`.
- Timestamps of Role/ClusterRole/RoleBinding/ClusterRoleBinding creations/edits.

**Never enable full request/response body audit logging** in production if bodies could hold tokens, Secrets, or PII. Security/platform teams should configure appropriate audit levels, retention, masking, and log access controls.

## 13. Designing guardrails against privilege escalation

### 13.1. Permissions by responsibility

| Group | Permissions fit for needs | Permissions requiring strict limits |
| --- | --- | --- |
| Developer | Read Pods/logs, update app in approved namespace | Broad `bind`/`escalate`/`impersonate`, ClusterRole writes |
| App CI/CD | Apply approved resources for specific app/namespace | ClusterRoleBinding, Pod templates using out-of-scope KSAs |
| Namespace admin | Manage workloads/team policies in namespace | Binding unapproved roles, interfering with system Pods |
| Platform RBAC owner | Manage ClusterRoles/ClusterRoleBindings via IaC and review | Out-of-process IAM/host edits, unnecessary wildcards |
| Security reviewer | Read inventory, audits, `can-i`, and controlled test KSA impersonation when approved | Permanent `system:masters` |
| Workload ServiceAccount | Exact APIs/subresources needed for app execution | `get secrets: *`, `create pods/exec`, `bind/escalate/impersonate` |

Do not apply this table mechanically: an operator may need specific privileges for operations, yet those privileges need an **owner, threat model, bounded scope, observability, and testing**.

### 13.2. Separate namespaces by trust boundary

Do not place:

```text
namespace shared-apps:
  test jobs deployed arbitrarily by many developers
  controller with high-privilege cloud KSA
  database holding sensitive Secrets
```

into the same namespace merely for convenience. `create pods` and `update deployments` permissions can blur identity boundaries.

Combine namespace separation with:

- Owner-based RBAC.
- Admission restricting KSA usage where available.
- Pod Security Admission.
- Egress/ingress NetworkPolicy.
- Secret segregation.
- Cloud IAM trust scoped by issuer/namespace/subject.
- Node isolation when workloads differ in trust level.

**Namespaces are only logical boundaries**, not complete security boundaries unless other layers are configured.

### 13.3. Protect RoleBindings and ClusterRoleBindings as grant sources

Principles:

1. Do not allow regular applications to `create/patch/update rolebindings` unless needed.
2. If self-service is required, only allow binding **approved** roles and constrain subjects.
3. ClusterRoleBindings require cluster-level review; all changes must flow via GitOps/IaC or audited emergency procedures.
4. Monitor changes to `subjects`, `roleRef` in delete/recreate, and target role permissions.
5. Detect new `ClusterRoleBindings` pointing to admin roles or overly broad subjects.
6. Never let one shared CI token manage all teams' RBAC.

### 13.4. Protect `roles` and `clusterroles`

- Restrict `create/update/patch/delete` on ClusterRoles.
- Do not grant `escalate` casually.
- Review `verbs:["*"]`, `resources:["*"]`, `apiGroups:["*"]` in rules.
- Inspect aggregation labels/`aggregationRule` on aggregated roles.
- Track ClusterRole rules before/after changes, not just role counts.
- Watch new API groups when installing CRDs/operators; wildcards can widen impact when the API surface grows.

### 13.5. Minimize runtime and metadata privileges

- Dedicated ServiceAccount per workload; avoid high-privilege `default`.
- `automountServiceAccountToken: false` if the app does not need the Kubernetes API, checking compatibility with cloud workload identity.
- For apps needing tokens, use projected tokens with appropriate audience/TTL.
- Restrict Pod exec/attach/debug permissions.
- Enable Pod Security/`RuntimeDefault` seccomp, non-root, non-privileged whenever possible.
- Protect Secrets and external credentials; rotate when exposed.
- Grant NetworkPolicy egress strictly to required dependencies.

### 13.6. Admission and GitOps complement rather than replace RBAC

Admission controllers/policies can enforce:

- Which workloads can use which KSAs.
- Whether `privileged`/`hostPath`/`hostNetwork`/`hostPID`/`hostIPC` are forbidden.
- Image registry/digest, signed supply chain, and Pod Security.
- Which roles/bindings are allowed to exist.
- Disallowing the `default` KSA in sensitive namespaces.
- Disallowing ClusterRoleBindings to admin roles outside owners.

However:

- Admission policies must have **clear ownership and bypass/exception workflows**.
- Someone permitted to edit admission policies/webhooks themselves can introduce new risks.
- GitOps drift detection does not replace real-time authorization at the API server.
- A policy may not block an **older Pod/RoleBinding** created before the policy was enabled.

Design defense in depth; never expect one YAML file to block every escalation path.

## 14. Runbook when suspecting privilege escalation or unintended RBAC changes

### Step 1 — Isolate exact principal and event

Identify:

- Caller username/group/KSA and request source via audit logs.
- Namespace/cluster/context.
- Resource created/modified/deleted.
- Time of change and related controller/CI pipeline.
- Whether impersonation requests or new RoleBindings/ClusterRoleBindings occurred.

Do not delete logs or blindly revoke broad permissions before assessing impact on the control plane and critical workloads.

### Step 2 — Gather current RBAC state safely

Within permissions:

```bash
kubectl get rolebindings -n SUSPECT_NAMESPACE
kubectl get roles -n SUSPECT_NAMESPACE
kubectl get serviceaccounts -n SUSPECT_NAMESPACE

# Only if holding cluster-scope read permission:
kubectl get clusterrolebindings
kubectl get clusterroles
```

Compare against the IaC/GitOps source of truth or an approved RBAC snapshot. A new binding may just be a symptom; inspect the target Role/ClusterRole and subjects.

### Step 3 — Find direct and indirect permission paths

Check:

1. `impersonate` on users/groups/serviceaccounts/extras.
2. `bind` on roles/clusterroles, and permissions to create/edit bindings.
3. `escalate` on roles/clusterroles, and permissions to create/edit roles.
4. `create pods`, `patch deployments`, `pods/exec`, `pods/ephemeralcontainers`.
5. `get/list/watch secrets` and `create serviceaccounts/token`.
6. KSAs with ClusterRoleBindings or privileged cloud workload identities.
7. Whether operators/CRDs/admission/RBAC aggregation were modified.
8. Whether node/cloud IAM credentials and access logs show signs of abuse.

Never claim "no impersonate = no escalation".

### Step 4 — Narrow/revoke permissions per incident workflow

Depending on severity:

- Revoke abnormal bindings/trusts and invalidate/revoke credentials per platform capability.
- Isolate compromised Pods or accounts.
- Restrict deploy/exec permissions of the source actor.
- Review cloud IAM sessions and issued credentials.
- Roll back policies from verified GitOps/IaC.
- For critical systems, prepare a break-glass plan and downtime budget before disrupting controllers.

**Never delete system ClusterRoleBindings by default to "cut all access".** Doing so can halt DNS/CNI/CSI/control plane/controllers.

### Step 5 — Verify recovery and preserve evidence

- Confirm effective access returned to baseline.
- Positive tests for legitimate app flows; negative tests for forbidden privileges.
- Verify Pods/ServiceAccounts keep running properly.
- Check cloud IAM audits for no remaining abnormal activity.
- Update lessons learned, guardrails, alerts, and IaC permission grants.

## 15. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "Having `create rolebindings` lets you bind `cluster-admin` to yourself." | Privilege-escalation checks apply; you must hold all role rules or appropriate `bind`. |
| "`bind` grants permission to create RoleBindings." | `bind` does not replace `create/update rolebindings`. |
| "Having `update roles` lets you add any permission." | Role escalation checks block rules beyond your own rights unless `escalate` is held. |
| "`escalate` grants the new permissions directly to the user." | It bypasses role-editing checks; a binding/use path is still needed to use the role. |
| "`impersonate` just logs a different name in audits." | It causes the API to evaluate the request under another identity. |
| "Having `impersonate users` grants all groups automatically." | Groups/extras require separate permissions and handling. |
| "A ServiceAccount with the same name across namespaces is one identity." | Namespace is part of the subject identity. |
| "A RoleBinding to a ClusterRole makes the user cluster-admin cluster-wide." | RoleBinding applies permissions on namespaced resources only within the binding's namespace. |
| "`roleRef` is immutable so RoleBindings cannot be abused." | `subjects` can be modified if permitted; delete/recreate must also be reviewed. |
| "RBAC has deny rules stronger than allow." | Standard RBAC adds allow rules together, with no priority deny rule. |
| "No impersonate/bind/escalate means escalation is impossible." | Pod/SA token/Secret/controller paths still need review. |
| "`create pods` is low privilege because Pods only run your own code." | Pods can leverage KSA identities/host features depending on controls. |
| "`patch deployments` is harmless without `create pods`." | PodTemplate mutation can run code under the Deployment's KSA. |
| "`get pods` includes exec/log permissions." | Subresources have separate RBAC rules. |
| "`create serviceaccounts/token` is harmless because tokens are short-lived." | While valid, credentials can exercise the target KSA's identity. |
| "Secrets are only base64 so anyone reading them is fine." | Base64 does not protect contents; credentials can be highly sensitive. |
| "`automountServiceAccountToken: false` is an absolute fix." | Does not block Pod creation/TokenRequest or explicit projections. |
| "A reviewer can `--as` any KSA to test." | Reviewer needs permission to impersonate the exact identity. |
| "`--as` Forbidden means the KSA lacks permissions." | The reviewer themselves may lack impersonate permission. |
| "`can-i bind` = no means they definitely cannot bind any role." | The actor can still bind roles whose permissions they already hold if allowed to create bindings. |
| "`can-i --list` is cluster-wide security proof." | Can miss external authorizers and does not analyze indirect paths. |
| "Reading Role YAML with `rules: []` means the aggregated role is empty." | Aggregation controllers can populate effective rules. |
| "Role name `cluster-admin` in a RoleBinding always grants cluster scope." | Scope depends on RoleBinding vs. ClusterRoleBinding. |
| "Enabling Pod Security solves every RBAC gap." | Runtime restrictions do not replace RBAC, IAM, admission ownership, and audits. |
| "Deleting an abnormal binding closes the incident." | Issued credentials/sessions and compromised workloads may still require action. |

## 16. RBAC review and anti-escalation checklist

### 16.1. Direct permissions

- [ ] Identify real principal/group/KSA, namespaces, and clusters involved.
- [ ] Read full Role/ClusterRole rules, not just the role name.
- [ ] Check `impersonate` on users/groups/serviceaccounts, extras, and UIDs where supported.
- [ ] Check `bind` on roles/clusterroles **alongside** `create/update` RoleBinding/ClusterRoleBinding.
- [ ] Check `escalate` on roles/clusterroles **alongside** `create/update` Role/ClusterRole.
- [ ] Audit `verbs: ["*"]`, `resources: ["*"]`, `apiGroups: ["*"]`.
- [ ] Inspect `resourceNames` and Role vs. ClusterRole scope.
- [ ] Remember `roleRef` is immutable, yet `subjects` still requires review.
- [ ] Check Group-based bindings, not just usernames or KSAs.
- [ ] Cross-check all additive bindings and external authorizers.
- [ ] Inspect aggregated ClusterRole rules/labels/`aggregationRule`.

### 16.2. Indirect permissions

- [ ] Audit `create/update/patch pods` and PodTemplate controllers.
- [ ] Audit `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`, `pods/portforward`, `pods/log`.
- [ ] Audit `get/list/watch secrets` and credentials inside Secrets.
- [ ] Audit `create serviceaccounts/token`, audience/TTL/target ownership.
- [ ] Audit ServiceAccounts used by workloads and Cloud Workload Identity trusts.
- [ ] Verify namespace ownership and admission controlling ServiceAccount usage.
- [ ] Restrict Pod Security/`hostPath`/privileged/node identity access.
- [ ] Check controllers/CRDs/webhooks capable of acting with higher privileges than callers.
- [ ] Check Node APIs, CSR approval/signers, and sensitive network/storage resources if in threat model.

### 16.3. Process and monitoring

- [ ] RBAC changes go through IaC/GitOps with review, not arbitrary live edits.
- [ ] Never grant `cluster-admin` or `system:masters` as a workaround for Forbidden.
- [ ] Never run `--as` unless authorized to impersonate the target.
- [ ] Use `kubectl auth can-i` with exact verb/resource/namespace; distinguish RBAC queries from real requests.
- [ ] Include positive/negative tests in test namespaces; never access sensitive production data to test denial.
- [ ] Alert on abnormal RoleBinding/ClusterRoleBinding, Role/ClusterRole, KSA TokenRequest, and impersonation events.
- [ ] Control access to audit logs and never log credential values.
- [ ] Review cloud IAM sessions/trusts alongside Kubernetes RBAC.
- [ ] Maintain incident runbooks, rollbacks, owners, temporary-grant TTLs, and break-glass procedures.
- [ ] Verify workloads run normally after narrowing permissions.

## 17. Self-check questions

1. Does the `impersonate` verb affect identity or Role rules?
2. Does the `bind` verb automatically grant `create rolebindings`?
3. Does the `escalate` verb automatically assign the edited Role to the caller?
4. Why is `create rolebindings` insufficient to bind a role stronger than the caller's permissions?
5. When can someone without `bind` still create a valid RoleBinding?
6. When can someone without `escalate` still create a valid Role?
7. How does a RoleBinding referencing a ClusterRole differ from a ClusterRoleBinding?
8. Can `roleRef` be patched directly to another role?
9. Why do a RoleBinding's `subjects` remain a critical review point?
10. Does `impersonate users` equal `impersonate groups`?
11. Why must permission to impersonate a privileged KSA be restricted?
12. Can a reviewer without `impersonate` use `--as` to inspect another KSA's permissions?
13. If `--as` returns Forbidden, does that prove the target KSA lacks `get secrets`?
14. Are ServiceAccounts with the same name in two namespaces the same subject?
15. Why does RBAC have no "deny override"?
16. Why must you read all RoleBindings and ClusterRoleBindings instead of just one binding?
17. Does a Role with only `get pods` automatically allow `kubectl exec`?
18. Which API subresource is typically used to read logs?
19. How does `create serviceaccounts/token` relate to assuming a KSA identity?
20. Why can `get secrets` be dangerous even without the three special verbs?
21. What identity risk can a developer with `create pods` yet no `impersonate` introduce?
22. Why must `patch deployments` permissions be reviewed when a Deployment uses a strong ServiceAccount?
23. What does `automountServiceAccountToken: false` solve, and what does it leave unsolved?
24. Does cloud workload identity cause Kubernetes RBAC to automatically grant cloud permissions?
25. Does a RoleBinding referencing `cluster-admin` immediately allow the subject to delete nodes?
26. How does ClusterRole aggregation make YAML review harder?
27. Why does a role with `verbs:["*"]` need special review?
28. Is permission to create a privileged Pod guaranteed to compromise the host on every cluster?
29. Which indirect escalation types can admission policies block?
30. When can a privileged operator reading custom resources face a confused deputy risk?
31. Does `kubectl auth can-i --list` certify all effective rights across every authorizer model?
32. How should `Forbidden: attempt to grant extra privileges` be handled?
33. Can RBAC errors be fixed by granting wildcard `bind`/`escalate` to CI?
34. If a ClusterRoleBinding grants broad permissions to `system:authenticated`, what is the blast radius?
35. When a Pod has strong cloud IAM privileges, what must be controlled outside Kubernetes Roles/RoleBindings?
36. Why does the lab's `get/list pods` Role not guarantee the ServiceAccount lacks other permissions?
37. Does `can-i bind roles` returning `no` mean every binding action will be denied?
38. During a KSA token leak incident, is deleting the RoleBinding alone enough to close the incident?
39. Why must `pods/exec`, `pods/ephemeralcontainers`, and `nodes/proxy` permissions be audited?
40. If you had to choose three defense layers complementing RBAC, which would you pick and why?

**Suggested answers:** (1) Identity; (2) no; (3) no; (4) API server checks permissions of the referenced role or `bind`; (5) when holding `create/update` binding and already possessing all target role permissions; (6) when holding `create/update` role and rules do not exceed caller permissions; (7) RoleBinding is namespace-scoped, ClusterRoleBinding is cluster-wide; (8) `roleRef` is immutable; (9) subjects receiving permissions can be added; (10) no; (11) API can evaluate requests under a strong identity; (12) no if unpermitted; (13) no, the reviewer may have been denied impersonation; (14) no; (15) RBAC adds allow rules together; (16) multiple bindings add up; (17) no; (18) `pods/log`; (19) can request tokens to authenticate as the KSA; (20) Secrets can hold credentials; (21) creating Pods running as a privileged KSA if guardrails are missing; (22) altering PodTemplate can run code under that KSA; (23) reduces automatic token mounting, does not block Pod creation/TokenRequest or explicit projection; (24) no, Kubernetes RBAC and cloud IAM are separate systems; (25) no cluster-scoped node permissions via namespaced RoleBinding; (26) aggregated rules shift when source labels/roles change; (27) wildcards expand the API surface; (28) no, admission/runtime controls decide; (29) KSA usage, privileged/`hostPath`, RBAC objects, and tenant restrictions; (30) when CR specs steer the operator to act beyond the caller's permissions; (31) no; (32) inspect rules/scope/owner and propose minimal policy; (33) no; (34) wide across many authenticated identities; (35) IAM trust, namespace/Pod ownership, runtime, network, metadata; (36) KSA may receive other bindings; (37) no, there is also the path where the actor already holds all target role permissions; (38) no, token/session revocation, auditing, and abuse checks are required; (39) runtime/node surfaces can exceed API read permissions; (40) admission/Pod Security, IAM/namespace isolation, audit/monitoring depending on threat model.

## Summary

**`impersonate`, `bind`, and `escalate` govern three distinct privilege-expansion paths.** `impersonate` switches the effective identity of a Kubernetes API request when the caller is allowed. `bind` bypasses the check requiring "a binding creator to hold all permissions of the referenced role" when the caller also has binding creation/edit rights. `escalate` bypasses the check forbidding "creating/modifying a Role/ClusterRole with rules stronger than current permissions" when the caller also has role creation/edit rights. **No single verb bypasses all authorization/admission conditions by itself.**

More importantly, privilege assessment **cannot stop at these three verbs**. An actor allowed to create Pods under a strong KSA, modify Deployment/Job PodTemplates, access `pods/exec`, read Secrets, request `serviceaccounts/token`, or steer a privileged operator can gain higher effective capabilities without directly holding `impersonate`/`bind`/`escalate`. ClusterRole aggregation, Cloud Workload Identity, group bindings, and admission policies also determine real scope.

Safe operational practice is: **identify principal → read rules and all bindings → distinguish RoleBinding/ClusterRoleBinding scope → inspect the three special verbs → look for indirect paths via runtime/KSA/TokenRequest/controllers → verify with `can-i` within allowed scope → check audits and admission → update IaC to least privilege**. Never use `cluster-admin` or wildcard `bind`/`escalate`/`impersonate` to fix a single Forbidden error. A defense-in-depth approach keeps workloads functioning with needed rights without turning a small RBAC change into cluster-wide risk.
