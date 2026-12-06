# Access Reviews, Break-Glass Emergency Access, and Change Evidence Preservation

> **Chapter: RBAC Authorization.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, focused on mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practicing deploying, updating, monitoring, and troubleshooting cluster workloads according to **desired state** and **safe operations**. The topic here is **evidence-backed Kubernetes access reviews**, organizing **emergency access (break-glass)** so it never becomes permanent privilege, and **preserving pre-, during-, and post-change evidence** for auditing, recovery, and privilege-escalation prevention.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identity**, **grant source**, **effective permissions**, and **evidence of permission usage** in Kubernetes.
2. Read Roles, ClusterRoles, RoleBindings, ClusterRoleBindings, User/Group/ServiceAccount subjects, and how namespaces determine scope.
3. Inventory direct and indirect permission sources; identify risky permissions such as `cluster-admin`, `secrets`, `pods/exec`, `escalate`, `bind`, `impersonate`, and Pod creation running privileged ServiceAccounts.
4. Use `kubectl auth can-i`, `kubectl auth whoami`, RBAC descriptions, and Kubernetes API audits to verify **exact action, exact identity, exact namespace**.
5. Design an access review table tracking owner, business justification, risk level, expiration, grant source, and revocation plan.
6. Design break-glass access with **incident-based activation, approval, time/scope bounds, monitoring, and post-incident review**, never leaving admin access enabled indefinitely.
7. Distinguish **expiration annotations** from **actual revocation enforcement mechanisms**; understand standard RBAC does not auto-expire by annotation.
8. Record change evidence: approval ticket, approved manifest/diff, verification results, audit trail, revocation timestamp, and final state, **excluding tokens, private keys, or sensitive data**.
9. Practice a lab creating a Pod-read-only Role/RoleBinding, granting a narrow temporary permission, revoking it, and verifying the difference.
10. Build runbooks for when permissions remain active after deleting a binding, when GitOps recreates permissions, or when privileged credentials are exposed.

## 1. Why can RBAC never be "grant once and forget"?

RBAC controls **who can perform which action on which resource**, yet Kubernetes systems change continuously:

- Staff switch teams, leave the company, or take on new roles.
- Controllers are updated and require fewer permissions than before.
- CI/CD, GitOps, and operators have ClusterRoleBindings added as a quick fix for a temporary error.
- New namespaces are created, and ServiceAccounts are reused across multiple Pods.
- A group in the IdP gains new members while Kubernetes RoleBindings do not change at all.
- An incident creates emergency administrative permissions that are never revoked after the system recovers.
- A manually deleted binding is restored by GitOps/Helm because Git still holds the old version.

Therefore, **RBAC security is a continuous process**, not just a syntactically valid Role/RoleBinding file.

**Three operational requirements go together:**

| Requirement | Practical question | Artifact to produce |
|---|---|---|
| **Access review** | Why does this principal still need this permission? | Grant list with owner, risk, keep/reduce/delete decision. |
| **Emergency access** | When production breaks, who gets elevated access, and for how long? | Temporary activation workflow, auditing, approval, and clear termination. |
| **Change evidence** | Who approved, executed, and verified? Was the permission actually revoked? | Change record/ticket, Git diff, API audits, and before/after test results. |

### 1.1 Lifecycle diagram of a permission

```mermaid
flowchart LR
    NEED["Business need<br/>verb/resource/namespace"] --> REVIEW["Review & approval"]
    REVIEW --> GRANT["Grant RoleBinding/ClusterRoleBinding<br/>via GitOps/control"]
    GRANT --> VERIFY["Verify effective access<br/>exact subject/action/scope"]
    VERIFY --> MONITOR["Monitor audits & periodic reviews"]
    MONITOR --> DECIDE{"Still needed?"}
    DECIDE -->|"Yes, right scope"| MONITOR
    DECIDE -->|"No / too broad"| REVOKE["Reduce or revoke grant"]
    REVOKE --> AFTER["Post-revocation verification<br/>and preserve evidence"]
```

**Emergency situations** can shorten normal approval lead times under an authorized workflow, yet **never drop** the requirement for an owner, scope, logging, expiration, and post-incident review.

## 2. Permission model: identity → authorization → action

When a client sends a request to the Kubernetes API server, it typically goes through:

1. **Authentication**: determines username, groups, ServiceAccount, and identity attributes.
2. **Authorization**: uses configured authorizers, including RBAC, to allow/deny the action.
3. **Admission**: validates or mutates resource creation/modification requests, where applicable.
4. **Controller/runtime**: after the API accepts the change, controllers reconcile desired state.

```mermaid
flowchart TD
    U["Human via SSO/kubeconfig<br/>or Pod via ServiceAccount"] --> APIS["Kubernetes API server"]
    APIS --> AUTHN["Authentication\nusername/groups"]
    AUTHN --> AUTHZ["Authorization\nRBAC + other authorizers if any"]
    RB["Roles / ClusterRoles\nRoleBindings / ClusterRoleBindings"] -.-> AUTHZ
    AUTHZ -->|"Forbidden"| NO["403, action denied"]
    AUTHZ -->|"Allowed"| AD["Admission when applicable"]
    AD --> OK["API object updated\nand controller reconciles"]
    AUD["API audit policy/backend"] -. "Records requests matching policy" .-> APIS
```

**Do not equate:**

- `403 Forbidden` usually means lacking authorization permission, not automatically a token error.
- `401 Unauthorized` usually relates to authentication, though proxies/anonymous settings can alter how it manifests.
- `create pods` permission being allowed does not prove a PodSpec passes Pod Security Admission, ResourceQuota, or other policies.
- RBAC does not replace NetworkPolicy, TLS, cloud IAM, or database login permissions.
- API auditing can record metadata/requests per policy, yet **does not automatically produce an access review or revoke permissions**.

### 2.1 Identify the real subject, not just kubeconfig aliases

A user may log in via OIDC/client certificate/credential helper; kubeconfig only tells the client how to obtain credentials, without creating an API user itself. A Pod typically uses a requester formatted as:

```text
system:serviceaccount:<namespace>:<serviceaccount-name>
```

System groups can include:

```text
system:authenticated
system:serviceaccounts
system:serviceaccounts:<namespace>
```

On IdP-integrated systems, username/groups must be confirmed from what the API server actually receives, not guessed from email addresses, kubeconfig context names, or Cloud IAM roles.

**Reviewing a RoleBinding for a group** means also inspecting **group membership in the IdP**, not just YAML files on the cluster. If a new employee joins a group that already holds admin rights, Kubernetes permissions increase without any commit changing a RoleBinding.

## 3. Four RBAC objects to review together

| Object | Existence scope | Impact |
|---|---|---|
| **Role** | Namespaced | Rules on namespaced resources in the namespace; grants no permissions for cluster-scoped resources or non-resource URLs. |
| **RoleBinding** | Namespaced | Attaches a Role or ClusterRole to subjects; grants permissions **in the RoleBinding's namespace** for applicable namespaced resources. |
| **ClusterRole** | Cluster-scoped | Rule set applicable to cluster-scoped resources, non-resource URLs, or namespaced resources via bindings. |
| **ClusterRoleBinding** | Cluster-scoped | Attaches a ClusterRole to subjects at matching cluster scope; can impact all namespaces. |

Minimal Pod-reading example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: list-pods
  namespace: review-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-list-pods
  namespace: review-lab
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: list-pods
```

**Read every field accurately:**

- `apiGroups: [""]` is the **core API group**, not all groups.
- `resources: ["pods"]` does not automatically include `pods/log`, `pods/exec`, or `secrets`.
- `verbs: ["get", "list"]` does not allow `create/update/patch/delete/watch`.
- A ServiceAccount's `subjects[].namespace` is where the SA **exists**, distinct from the RoleBinding's namespace if referenced cross-namespace.
- `roleRef` points to the Role/ClusterRole holding rules; **`roleRef` is immutable after the RoleBinding is created** per RBAC semantics, so changing it requires a proper binding-replacement process.
- A RoleBinding referencing a ClusterRole does not thereby become a ClusterRoleBinding; namespaced grant scope remains within the binding's namespace.

### 3.1 A principal can receive permissions from multiple bindings

Suppose ServiceAccount `review-lab/review-reader` simultaneously has:

- RoleBinding A → Role `get/list pods` in `review-lab`.
- RoleBinding B → ClusterRole `view` in `review-lab`.
- ClusterRoleBinding C → ClusterRole `some-cross-namespace-reader`.

Deleting A **does not guarantee** `list pods` turns into `no`, because B or C may still grant equivalent permissions. RBAC is an model of **adding permissions across matching bindings**, with no high-priority "deny" RoleBinding to override another allow.

**Therefore, reviews must distinguish:**

- **Specific grant**: permissions granted by one particular binding.
- **Effective authorization**: whether the API server ultimately allows this verb/resource/namespace.

When revoking, you must prove **effective permissions are gone**, not merely that binding object A is gone.

### 3.2 User, Group, and ServiceAccount subjects

```yaml
# Excerpt of subjects in a RoleBinding; illustrative only.
subjects:
  - kind: User
    name: engineer@example.test
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: example-platform-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: observability-reader
    namespace: monitoring
```

Subjects act as an OR: a principal matching **one** subject receives the binding's role. For IdP users/groups, username and group claim mapping depend on API server configuration. For ServiceAccounts, namespace/name must actually match. Do not use sample email addresses to grant permissions before verifying the real post-authentication identity.

### 3.3 ClusterRole aggregation can cause permissions to change indirectly

Some ClusterRoles are assembled by **ClusterRole aggregation** based on labels on other ClusterRoles. Changing a label/member ClusterRole can affect the aggregated rule contents of `admin`, `edit`, `view`, or custom roles.

Therefore, when reviewing:

1. Read the ClusterRole's `aggregationRule`, if present.
2. Check policies governing who can create/modify ClusterRoles with aggregation labels.
3. Evaluate the post-aggregation rule set, not just the role name.
4. Cross-check Git history and audits for creation/edits of member roles.
5. Never manually edit `rules` on a role managed by the aggregation controller expecting changes to stick.

This is an **indirect permission-change path** easily overlooked by checklists that only look for `ClusterRoleBindings`.

## 4. Permission inventory: who, what, where, why, until when?

A minimal review table needs more than resource names:

| Evidence field | Illustrative example | Why it is needed |
|---|---|---|
| Cluster/environment | `k8s-staging-east` | Avoid mixing environments; production requires separate controls. |
| Identity source | OIDC group / ServiceAccount / client cert | Know where to manage permissions and credentials. |
| Real principal | `system:serviceaccount:review-lab:review-reader` | Not just a kubeconfig alias. |
| Grant source | `RoleBinding review-lab/bind-list-pods` | Trace exact permission origin. |
| RoleRef/rules | `get/list pods`, core API | Quantify privileges; avoid relying on promotional role names. |
| Scope | Namespace `review-lab` | Know which resources/namespaces are affected. |
| Purpose | Pod status reporting | Verify least privilege against actual need. |
| Data sensitivity | Pod metadata lower than secrets, yet can still be sensitive | Assess risk and restrict output sharing. |
| Owner | Identified operations team | Ensures someone approves and holds accountability. |
| Approval/change | Approved ticket or Git PR | Know who requested/granted the permission. |
| Expected expiry/review date | Approved UTC/RFC3339 timestamp | Prevent "temporary access" from becoming permanent. |
| Verification | Timestamped `can-i`/audit check results | Prove effective permissions before/after change. |
| Decision | Keep, reduce, replace, delete, investigate | Concrete action and accountable person. |

**Keep metadata for auditing; never record tokens, private keys, raw kubeconfigs, or Secret contents** in an access review table. If high-sensitivity evidence is needed, store it in an access-controlled/retention-managed vault and put only a reference in the ticket.

### 4.1 Risk classification by permission type

| Relative risk level | Example permissions | Questions to ask |
|---|---|---|
| Low–medium depending on data | `get/list/watch pods` in one namespace | Does it expose names, images, annotations, topology, or internal system details? |
| Medium–high | `get pods/log`, `get configmaps`, `get events` | Do logs/configs/events hold user data or app-logged secrets? |
| High | `get/list/watch secrets` | At what scope can credentials, tokens, or sensitive configs be read? |
| High | `create/update/patch deployments` or `create pods` | Can code run inside Pods using sensitive SAs or volumes? |
| High | `pods/exec`, `pods/attach`, `pods/portforward` | Can processes, filesystems, networks, and runtime data be accessed? |
| Very high | `escalate`, `bind`, `impersonate` | Can higher privileges be granted or other subjects impersonated? |
| Very high | `update rolebindings/clusterrolebindings`, `update clusterroles` | Can permissions for an entire team/cluster be altered? |
| Very high | `cluster-admin`, client certs in `system:masters` | Cluster/control-plane wide impact, even bypassing normal RBAC. |

This is an **assessment framework**, not every enterprise's default policy. A Role with only `get pods` can still be risky in a sensitive namespace if Pod metadata holds internal data.

### 4.2 Important indirect escalation permissions

Beyond roles named `admin`, look for:

- `create pods`: in some designs, Pod creators can use existing ServiceAccounts in the namespace, mount Secrets, run arbitrary images, and indirectly act under the Pod's credentials. Admission and RBAC must be designed together.
- `create/update/patch deployments` and workload templates: can deploy new code/Pods, affecting execution privileges.
- `get/list secrets`: can retrieve credentials to access other systems.
- `pods/exec` or similar subresources: can access running containers and volume contents.
- `escalate` and `bind`: special RBAC controls preventing creating/delegating roles above current permissions; if granted loosely, can bypass those barriers.
- `impersonate`: can send requests under another identity when authorized.
- `serviceaccounts/token`: can mint ServiceAccount tokens within permission scope; check which target subjects are permitted.
- wildcards `verbs: ["*"]`, `resources: ["*"]`, `apiGroups: ["*"]`: easily encompass future APIs unintentionally.
- permissions on CSRs, admission webhooks, RBAC/cert configs, and certain cluster-scoped resources: can shift API/cluster trust boundaries.

**Review based on practical impact**, not just resource names. Someone allowed to run Pods with a privileged ServiceAccount can achieve nearly the same effect as someone with a direct RoleBinding to that SA.

## 5. Evaluating effective permissions: which tools, which limitations?

### 5.1 Basic read-only commands

```bash
kubectl config current-context
kubectl config get-contexts
kubectl auth whoami
kubectl auth can-i get pods -n review-lab
kubectl auth can-i list secrets -n review-lab
kubectl get rolebindings -n review-lab
kubectl get roles -n review-lab
kubectl get clusterrolebindings
kubectl get clusterroles
```

**Permission note:** `get clusterrolebindings/clusterroles` are cluster-scoped and may be denied by RBAC. Do not elevate your own permissions just to "see everything"; ask the platform team to run an appropriate access review.

`kubectl auth whoami` requires a compatible version/connection; if unsupported, check identity via IdP/audit within your permissions. Never infer identity from `users:` entry names in kubeconfig.

### 5.2 Check a specific action, not just "role name"

```bash
kubectl auth can-i get pods -n review-lab
kubectl auth can-i list pods -n review-lab
kubectl auth can-i get pods --subresource=log -n review-lab
kubectl auth can-i create deployments.apps -n review-lab
kubectl auth can-i get secrets -n review-lab
kubectl auth can-i update rolebindings.rbac.authorization.k8s.io \
  -n review-lab
```

`get pods` and `get pods --subresource=log` do not query the same permission. And `get pods` does not grant `list pods`.

**A `yes` result** means the API server/authorizer allows the queried action at check time; it **does not** guarantee the workload has network connectivity, the Secret exists, resource quotas permit it, or admission will not reject the write.

### 5.3 Impersonation permission must be granted separately

When an operator holds appropriate permission, they can query the authorizer about another subject:

```bash
# ONLY when caller is granted impersonate permission per policy.
kubectl auth can-i list pods \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab
```

If the command returns `Forbidden` because **the caller cannot impersonate**, you cannot conclude whether the target ServiceAccount does or does not have permission. Never request `cluster-admin` or mint tokens just to do a lab.

For human identities, `--as=<username>` **does not automatically reconstruct all group/extra claims** supplied by an IdP. Testing a human user's permissions via impersonation requires understanding `--as-group` and cluster authorization mechanics; document assumptions explicitly. Avoid treating a single `can-i --as` as a full simulation of someone else's SSO session.

### 5.4 `kubectl auth can-i --list` is not absolute truth

```bash
kubectl auth can-i --list -n review-lab
```

helps provide an overview of described/resolved permissions, yet:

- with multiple authorizers (e.g., RBAC plus webhook), not every effect is listed completely;
- groups/identities can change after login;
- **indirect** permissions exist via workload creation, secrets, `pods/exec`, bindings, or admission configs;
- information can be incomplete due to permission limits and review engine evaluation;
- a permission can be granted by multiple bindings.

Therefore, combine **reading RBAC manifests, targeted `can-i`/SubjectAccessReview checks, checking IdP groups, and auditing**, instead of merely screenshotting `--list` output.

### 5.5 SubjectAccessReview and result evidence

Kubernetes provides authorization review APIs, such as:

- `SelfSubjectAccessReview`: checks the caller's own request.
- `SubjectAccessReview`: checks a specified user/group; use only when authorized and when group/extra representation is understood.
- `SelfSubjectRulesReview`: lists applicable rules, though it may be incomplete when an authorizer cannot fully resolve everything.

These APIs serve for evaluating authorization, **not granting permissions**. Do not issue a SubjectAccessReview for an unverified username and use it as proof someone currently lacks access: actual access also depends on credentials, groups, authenticators, and systems outside RBAC.

## 6. Periodic reviews: from binding lists to decisions

### 6.1 Recommended review steps

1. **Define scope:** cluster, namespace, subject groups, environment, time window.
2. **Inspect source of truth:** GitOps/Helm/Terraform, live RBAC objects in API, IdP/cloud IAM mappings.
3. **Inventory grantees:** Users/Groups/ServiceAccounts and real group members.
4. **Expand RoleRefs:** read Role/ClusterRole rules, including aggregation and wildcards.
5. **Assess risk:** any secrets, `create pods`, exec, RBAC, impersonation, token minting, admission/control-plane?
6. **Compare against need:** which resources/verbs does the app/user actually need? Can they be narrowed?
7. **Check owner, expiry, and activity:** which roles lack owners, have expired emergency grants, or belong to departed members?
8. **Decide:** keep with justification, narrow permissions, switch identity, revoke, or investigate further.
9. **Implement via change review:** Git PR/approval, dry-run, diff, and safe rollout.
10. **Verify and preserve evidence:** before/after state, effective authorization, audits, rollback.
11. **Schedule next review:** based on risk tier and organizational policy.

**Conditional cadence guidance:** special/emergency grants should be reviewed **immediately when the session ends**; admin and secret-reading privileges may require shorter cycles than metadata-read permissions. Do not impose a single fixed day count universally if organizational policy specifies otherwise.

### 6.2 Illustrative decision table

| Principal | Grant | Current need | Decision | Verification |
|---|---|---|---|---|
| Web app SA | Namespace `get/list secrets` | App only needs one Secret already mounted in Pod | Evaluate removing API Secret read, keep valid mount | Inspect Role/Binding, test app, `can-i secrets` after revoke |
| CI service identity | `create/patch deployments` in one namespace | Deploy that exact namespace | Keep with time-bound/review, never grant `cluster-admin` | Scope and pipeline audit |
| Employee left platform team | Admin ClusterRoleBinding | No longer needed | Revoke + update IdP/cloud identity | Check other grants, active tokens/certs, audit |
| Monitoring SA | `get/list/watch pods` multiple namespaces | Specific workload discovery | Re-evaluate cluster-scope vs. per-namespace | Review labels/namespace scope and test discovery |
| Break-glass principal | Cluster-wide admin permissions | Only during extraordinary incidents | Keep dormant, vault-protected, logged & post-reviewed sessions | Audit vault/API access, approved drills |

### 6.3 Design Roles by need instead of editing a shared role

If Team A needs `get pods/log`, avoid adding that verb/resource into an enterprise-wide shared ClusterRole. Usually it is better to:

- create a Role scoped to the namespace/workload;
- bind the Role only to the subject needing access;
- review namespaces containing sensitive data;
- set a time limit if the need is temporary;
- record evidence and owner;
- consider that read-only log access can still leak personal data or tokens from buggy apps.

Do not use a single "troubleshooter" role with `resources: ["*"]` for all teams just for administrative convenience.

## 7. Designing emergency access (break-glass)

**Break-glass** is a mechanism allowing designated personnel to perform high-risk changes **when normal workflows cannot respond in time**, such as SSO outages, permission errors blocking cluster recovery, API/control-plane restoration, or a confirmed severe incident.

A break-glass session **does not** mean "all engineers hold `cluster-admin` indefinitely".

### 7.1 Design principles

| Principle | Control |
|---|---|
| **Need-to-use** | Activate only for an incident/change with defined urgency. |
| **Least privilege feasible** | Prefer exact needed namespace/verb/resource; cluster-wide only when truly required. |
| **Two-person control where feasible** | Executor and approver differ; during extreme urgency, use defined emergency approval/post-review. |
| **Time-bounded** | Sessions have start and expiry times; an **enforcing** revocation mechanism, not just labels on objects. |
| **Credential isolation** | Break-glass identity/credentials separate from daily users and CI/CD, stored in an audited vault. |
| **Strong authentication** | MFA/hardware-backed factors per environment capabilities, plus offline credential protection if IdP recovery is needed. |
| **Observable** | Log vault access, API audits, change tickets, capturing critical actions. |
| **Review and rotate** | Revoke/close session, reconcile outcomes, rotate credentials per model, post-incident review. |
| **Tested recovery** | Rehearse in approved environments to ensure you never lock out all admin access. |

### 7.2 Common emergency access paths

1. **Temporary elevation via IdP/SSO group:** user is added to an appropriately privileged group, then removed later, with approvals/audits. Issued tokens may retain old group claims until expiry depending on configuration; consider TTL and revocation methods.
2. **Temporary RoleBinding for a dedicated subject:** grant an approved Role/ClusterRole in a specific namespace, then delete after expiry. Use GitOps/automation to ensure desired state restoration.
3. **Privileged access management (PAM):** system issuing time-bounded sessions/credentials, recording access, and revoking upon expiration.
4. **Break-glass credential for identity provider outages:** e.g., a sealed admin cert; high risk, requiring vaulting, checkout workflows, and post-use rotation.
5. **Control-plane recovery via infrastructure channels:** cloud/host/bootstrap operations have separate runbooks; do not assume RBAC handles all scenarios.

**Prefer narrow permissions first, escalating only as incident severity dictates.** When you only need to inspect Pod events in one namespace, there is no reason to grant `cluster-admin`.

### 7.3 An expiration annotation **does not auto-revoke RBAC**

Example RoleBinding with metadata:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: temporary-pod-diagnostics
  namespace: review-lab
  annotations:
    access.example.test/change-id: REPLACE_WITH_APPROVED_CHANGE_ID
    access.example.test/expires-at: REPLACE_WITH_APPROVED_RFC3339_TIME
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-diagnostics
```

**Annotations are just metadata strings.** Standard Kubernetes RBAC **does not** inspect `access.example.test/expires-at` to delete the binding or deny requests after that time. Only a separately deployed policy/controller/automation, or **an operator executing revocation steps**, enforces it.

For break-glass to be genuinely time-bounded, the procedure must specify:

- **Who/what** is responsible for revoking?
- Which trigger guarantees revocation, even if the executor is busy with the incident?
- If GitOps re-applies the binding after manual deletion, how is that handled?
- Who checks **effective authorization** after revocation?
- If the credential uses a privileged `system:masters` cert, can RBAC revoke it?
- Is there alerting/escalation if a session overruns its expiration?

**Never claim "TTL is enforced" just because a label/annotation holds an expiration timestamp.**

### 7.4 Pre-, during-, and post-break-glass workflow

```mermaid
flowchart TD
    INC["Incident/emergency condition"] --> QUAL{"Meets activation criteria?"}
    QUAL -->|"No"| NORMAL["Use normal change/approval"]
    QUAL -->|"Yes"| REQUEST["Record ID, owner, scope, duration, reason"]
    REQUEST --> APPROVE["Approve per incident severity"]
    APPROVE --> GRANT["Grant temporary identity/RoleBinding/PAM session"]
    GRANT --> BASE["Verify needed access; enable auditing"]
    BASE --> OPERATE["Minimal recovery actions<br/>log action milestones"]
    OPERATE --> REVOKE["Need ends or expiry reached:<br/>revoke permission/credential"]
    REVOKE --> VERIFY["Verify effective access<br/>and GitOps desired state"]
    VERIFY --> CLOSE["Postmortem, evidence, rotation if needed"]
```

**Do not wait for the timer to expire if the incident is already resolved.** Revoke immediately once the permission is no longer needed, then confirm workloads still function and remaining access is appropriate.

## 8. Extraordinary emergencies: privileges outside standard RBAC

Certain administrative identities/processes behave differently from ordinary RoleBindings.

### 8.1 Client certificates with the `system:masters` group

In common Kubernetes authentication/authorization setups, a client certificate mapped into the special `system:masters` group holds superuser privileges **bypassing normal RBAC checks applied to regular users**.

Consequences when such a credential leaks or needs revocation:

- Deleting a RoleBinding/ClusterRoleBinding **does not** necessarily block the cert.
- Deleting a local kubeconfig or CSR object does not invalidate an already-issued client certificate.
- You may need **client CA/trust rotation**, replacing certificates, updating control-plane components, and planning without losing cluster administration.
- Network containment can reduce emergency exposure, yet **does not** replace credential remediation.
- Rotating CAs improperly can prevent kubelets/controllers/admins from connecting to the API server, causing severe outages.

**This lesson does not provide commands to create or rotate client CA/`system:masters` credentials**, as those require dedicated runbooks from the cluster-owning team and fall outside a namespaced RBAC lab.

### 8.2 External authorizers, cloud IAM, and API authentication

Kubernetes may use authorizers beyond RBAC, and managed clusters have their own cloud access mappings. Effective access is sometimes governed by **multiple systems**.

Therefore, a revocation incident must check:

- IdP/SSO accounts, groups, refresh/session tokens;
- cloud IAM principals and cluster access mappings;
- RoleBindings/ClusterRoleBindings;
- client certs/keys trusted by the API server;
- ServiceAccount/projected/legacy tokens if relevant;
- indirect GitOps/CI/CD permissions;
- vault/break-glass access to other credentials.

**An RBAC review does not cover every access-revocation layer.** If an issued IdP token remains valid until expiry, you may have to wait out expiry or use issuer/provider revocation while removing authorization at the API authorizer.

## 9. Change evidence: what to record before, during, and after?

Technically granting and revoking a permission without logs/evidence makes later audits unable to answer who did what, whether it was approved, and whether access actually ended.

### 9.1 Minimum items to record

**Before the change:**

- Change/incident ID, objective, owner, approver, executor.
- Cluster/context/namespace (non-secret metadata per policy).
- Real principal and identity source, relevant group memberships.
- Current RBAC manifests, existing grants, pre-change action check results.
- Scope/verb/resource/subresource, risk level, and justification.
- Rollback/revocation plan, expiry, and accountable owner.

**During the change:**

- Approved Git PR/commit or change record, scrubbed manifest diff.
- Start/end timestamps, privileged/PAM/vault session references.
- Apply results, relevant events/audit records.
- Key actions taken and reasons, including any extensions/scope changes.
- System health signals before/after (Pod Ready, API availability) when incident-related.

**After the change:**

- Revocation action, who performed it, UTC timestamp.
- Verification results showing effective RBAC/identity access decreased.
- Confirmation GitOps/Helm did not recreate the old binding.
- Credential/session rotation or issuer offboarding (if required).
- Verification that services are unaffected, rollback/risk closure.
- Links to audit evidence and retention period per organizational policy.

### 9.2 Which evidence is strong, and what does it leave unproven?

| Evidence | Proves | Does not prove |
|---|---|---|
| Git PR with reviewer and commit hash | A manifest/change intent was reviewed. | Cluster applied it accurately with no drift. |
| `kubectl diff` before apply | Expected difference between manifest and API object within scope. | Effective authorization changed or controllers reconciled. |
| `kubectl get rolebinding -o yaml` | Current binding exists with specific subjects and `roleRef`. | That it is the sole grant source or tokens were revoked. |
| `kubectl auth can-i ...` | Authorizer decision for that action/scope/caller at a point in time. | All permissions across all scopes, or absence of indirect escalation. |
| Audit request/change event | Requester, verb/resource, timestamp, and response per audit policy. | Absence of requests outside the log window or audit pipeline. |
| IdP session revoke record | Identity source executed an appropriate revoke operation. | That all already-issued tokens instantly became invalid. |
| RoleBinding absent from API | Specific grant object was deleted. | That no other binding/authorizer grants the same permission. |
| Post-revoke `can-i` = `no` | Queried action was denied at test time. | All access of the principal across all clusters is revoked. |

**Rule:** never claim evidence stronger than what was actually verified. If you only checked namespace `review-lab`, do not write "principal revoked cluster-wide".

### 9.3 Sanitized change record template

```yaml
changeId: CHG-EXAMPLE-ONLY
environment: lab
clusterRef: training-cluster
namespace: review-lab
requesterRef: incident-or-change-owner
subject:
  kind: ServiceAccount
  namespace: review-lab
  name: review-reader
authorization:
  resource: pods/log
  verb: get
  scope: namespace
grant:
  binding: temporary-pod-diagnostics
  role: pod-diagnostics
  mechanism: RoleBinding
approval:
  reference: APPROVAL-REDACTED
  scopeReviewed: true
  requestedExpiryUtc: REPLACE_WITH_APPROVED_RFC3339_TIME
verification:
  before: "not allowed, if impersonation test was authorized"
  during: "allowed, if impersonation test was authorized"
  after: "not allowed, if no other grants exist"
  evidenceRefs:
    - AUDIT_EVENT_ID_PLACEHOLDER
    - GIT_COMMIT_ID_PLACEHOLDER
closure:
  revoked: true
  gitSourceAligned: true
  reviewerRef: REVIEWER_ID_PLACEHOLDER
```

This is a **learning template**, not an automated evidence storage system. The `verification` fields are **conditional example outcomes**; replace them with real verified results, and if you lacked permission to verify, record `not-verified` rather than writing `no` to look tidy.

### 9.4 Audit sources and sensitivity levels

Kubernetes audit policies include levels such as:

- `None`: do not record audits for requests matching the rule.
- `Metadata`: record request metadata (requester, verb, resource, timestamp...) per config.
- `Request`: may include **request bodies**.
- `RequestResponse`: may include request and response bodies.

**Do not enable `RequestResponse` auditing cluster-wide just to investigate one RoleBinding**: returned payloads can include Secrets, tokens, sensitive configs, logs, or PII, increasing exposure risk and storage costs. Audit policies must be designed by security/platform teams with redaction, RBAC, retention, and sink protection.

Never assume every API request is guaranteed to be logged: it depends on audit policy, backend, pipeline health, retention, and clock synchronization.

### 9.5 Integrity, timestamps, and chain of custody

A solid evidence record requires:

1. Consistent UTC timestamps, clearly identifying cluster and actor.
2. Request/incident IDs linking tickets, PRs, vault sessions, and audit events.
3. Restricted read/write permissions on evidence, with audits of who accesses evidence.
4. Retention/archival and deletion per legal/organizational policies.
5. Tamper resistance or tamper detection (immutable storage, hashes/signatures where suitable).
6. Redacted Secrets/JWTs/private keys; store references rather than secret values.
7. Clear distinction between **direct evidence** (API audits/RBAC status) and **executor commentary**.
8. Post-review marking of missing checks rather than writing "fully successful" without full observation.

**Never fabricate fake audit evidence from example YAML.** The manifest in Section 9 is a learning template, not proof an actual change occurred.

## 10. Distinguishing GitOps source of truth from live cluster state

A team using Argo CD, Flux, Helm, or Terraform can have two differing "truths":

- **Desired state in Git/IaC:** the RoleBinding/ClusterRoleBinding manifest the controller intends to apply.
- **Live state in Kubernetes API:** the current object evaluated by the authorizer.

And there is a third layer:

- **Actual authorization decision:** encompassing all active bindings, group identities, authorizers, and caches/configs.

### 10.1 When manually deleting a binding causes permissions to return

Example:

1. Git still holds `RoleBinding emergency-access`.
2. SRE runs `kubectl delete rolebinding emergency-access`.
3. GitOps controller detects drift and **recreates the binding**.
4. The principal regains the old permissions.

Therefore, revocation procedures must:

- update the **source of truth** or use a break-glass override mechanism permitted by the GitOps policy itself;
- inspect sync status, audits, and the new manifest;
- re-verify permissions after an appropriate reconciliation interval;
- save evidence confirming permissions did not reappear;
- avoid disabling the entire GitOps controller unless allowed by the incident runbook with full impact awareness.

### 10.2 Standard change workflow

```mermaid
flowchart LR
    P["PR/ticket proposal<br/>subject + permissions + reason"] --> D["Diff + review + policy check"]
    D --> A["Approval by risk level"]
    A --> APPLY["Apply via GitOps/approved path"]
    APPLY --> V["Live RBAC + can-i/audit"]
    V --> CLOSE["Record evidence / owner / next review"]
    CLOSE --> EXP["At expiry or end of need:<br/>revoke PR + verify"]
```

In GitOps-enforced environments, an emergency `kubectl` action may be temporarily permitted under break-glass; however, the desired source must be updated/recorded immediately afterward to avoid prolonged drift.

### 10.3 Immutable `roleRef` and risks of editing shared roles

Do not treat changing `RoleBinding.roleRef` as an arbitrary `patch` on a live object: this field is **immutable** in the RBAC API. Switching a RoleBinding to another Role may require deleting and recreating a new binding under change procedures.

Furthermore, when editing a **Role/ClusterRole referenced by multiple bindings**, permissions for **every bound subject** can change simultaneously. Assess blast radius by finding all bindings using that role, not just the requesting team's ticket.

## 11. Lab: reviewing, temporarily granting, and revoking in a dedicated namespace

> **Safety boundaries:** run only on an authorized lab cluster in a dedicated `review-lab` namespace. The lab creates exactly **1 ServiceAccount, 2 Roles, and 2 RoleBindings**; it mints no tokens, deploys no Pods, requires no `cluster-admin`, and reads no Secrets. The emergency resource only adds `get pods/log` in the lab namespace to illustrate grant–revoke steps. **You do not need to read real application logs**, as logs may contain sensitive info.

### 11.1 Step 1 — Check context and write permissions

```bash
kubectl config current-context
kubectl config get-contexts
kubectl auth whoami

kubectl get namespace review-lab
kubectl auth can-i create serviceaccounts -n review-lab
kubectl auth can-i create roles -n review-lab
kubectl auth can-i create rolebindings -n review-lab
kubectl auth can-i delete rolebindings -n review-lab
```

If the namespace does not exist yet and you have creation rights **on a lab cluster**:

```bash
# WRITE COMMAND; only when cluster is confirmed to be lab.
kubectl create namespace review-lab
```

If lacking namespace creation rights, use a platform-assigned lab namespace, never borrowing `kube-system` or production namespaces. Before applying, inspect existing RoleBindings to avoid name/subject collisions.

### 11.2 Step 2 — Baseline permissions: ServiceAccount can only read Pod metadata

Save file `review-baseline.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: review-reader
  namespace: review-lab
  labels:
    app.kubernetes.io/part-of: rbac-review-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-metadata-reader
  namespace: review-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: review-reader-baseline
  namespace: review-lab
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-metadata-reader
```

Observe:

- `get/list pods` covers metadata, **not** `get pods/log`.
- `RoleBinding` is strictly inside `review-lab`.
- No other Pods/ServiceAccounts are actively attached by this manifest.
- No `get/list secrets` or ClusterRoleBindings granted.
- No token is minted in this lesson; permission policy is independent of holding a token.

Check before creating:

```bash
kubectl apply --dry-run=server -f review-baseline.yaml
kubectl diff -f review-baseline.yaml

# WRITE COMMAND, in an approved lab namespace.
kubectl apply -f review-baseline.yaml

kubectl get serviceaccount review-reader -n review-lab
kubectl get role pod-metadata-reader -n review-lab
kubectl get rolebinding review-reader-baseline -n review-lab
```

`kubectl diff` may exit with code 1 when changes are expected. Server dry-run **does not check all effective grants** or whether GitOps will overwrite later.

### 11.3 Step 3 — Record permission state before the temporary grant

When authorized to **impersonate** the ServiceAccount in the lab:

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab
```

**Expected in a lab with no other grants:** `yes` for `list pods`, `no` for `get pods/log`, `no` for `get secrets`.

However, if the caller lacks impersonation permission, the result may be `Forbidden` because the **caller** was blocked. In that case:

- record `VALIDATION_NOT_PERMITTED: impersonation denied` in the lab record;
- read the Role/RoleBinding and explain scope **per manifest**, without claiming you verified effective permissions;
- do not request `impersonate`/`cluster-admin` or use real tokens just for the lab;
- an owner/platform team can run authorization tests using authorized tools.

Also, other bindings in the cluster may grant the same permissions; never assume `no` is guaranteed on every cluster.

### 11.4 Step 4 — Prepare a Role for temporary diagnostics

Save `review-emergency-role.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-diagnostics
  namespace: review-lab
  labels:
    app.kubernetes.io/part-of: rbac-review-lab
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

**Meaning:** allows querying the Pod log subresource in **namespace `review-lab`**; does not automatically grant `exec`, `get secrets`, `create pods`, or cluster-wide rights.

**Risk reminder:** logs can contain tokens/PII in real environments; grant this only to the right owner/scope, and avoid broader Roles when the goal is simply simulating an emergency grant.

Validate and create the Role:

```bash
kubectl apply --dry-run=server -f review-emergency-role.yaml

# WRITE COMMAND in lab.
kubectl apply -f review-emergency-role.yaml
kubectl get role pod-diagnostics -n review-lab -o yaml
```

At this step no RoleBinding attaches the Role yet, so the Role **grants no permissions** to the SA on its own.

### 11.5 Step 5 — Temporarily grant via a RoleBinding with ID/expiry metadata

Before creating the binding, assume a ticket and approval exist for the lab. Save `review-emergency-binding.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: temporary-pod-diagnostics
  namespace: review-lab
  labels:
    app.kubernetes.io/part-of: rbac-review-lab
    access.example.test/purpose: emergency-diagnostics
  annotations:
    access.example.test/change-id: REPLACE_WITH_APPROVED_CHANGE_ID
    access.example.test/expires-at: REPLACE_WITH_APPROVED_RFC3339_EXPIRY
    access.example.test/owner: REPLACE_WITH_APPROVED_OWNER_REFERENCE
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-diagnostics
```

**You must replace** the `REPLACE_WITH_...` values with approved lab session/ticket metadata before applying.

**Above all:** the `expires-at` annotation **does not auto-delete the binding**. This lab includes a **manual verified revocation** step. In production, organization-approved controllers/PAM/automation must guarantee timely revocation even if the on-call engineer forgets. Lacking such enforcement, explicitly record that the expiry is a **procedural commitment**, not a technical guarantee.

```bash
kubectl apply --dry-run=server -f review-emergency-binding.yaml
kubectl diff -f review-emergency-binding.yaml

# WRITE COMMAND in an approved lab namespace.
kubectl apply -f review-emergency-binding.yaml

kubectl get rolebinding temporary-pod-diagnostics -n review-lab
kubectl describe rolebinding temporary-pod-diagnostics -n review-lab
```

### 11.6 Step 6 — Verify permissions during the session without reading real logs

If permitted to impersonate:

```bash
kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n default
```

**Expected when no other grants exist:** `yes` for logs in `review-lab`, `no` for secrets, and `no` for logs in `default`. This is an **authorization check**; there is no need to create Pods or actually read log contents.

Save timestamped evidence:

- RoleBinding resource and namespace;
- tested subject identity;
- verb/resource/subresource;
- `yes/no` results or explicit `not verified (impersonation denied)`;
- change ID and reviewer;
- no tokens, raw kubeconfigs, or application log contents.

### 11.7 Step 7 — Revoke the temporary grant immediately once no longer needed

**This is a mandatory step in the lab.** After confirming the binding you created, delete that exact one:

```bash
# WRITE COMMAND: revoke only the temporary RoleBinding, leaving baseline Role intact.
kubectl delete rolebinding temporary-pod-diagnostics \
  -n review-lab

# Confirm the binding is gone from live state:
kubectl get rolebinding temporary-pod-diagnostics -n review-lab

# ServiceAccount and baseline permissions remain:
kubectl get serviceaccount review-reader -n review-lab
kubectl get rolebinding review-reader-baseline -n review-lab
```

If holding impersonate permission, check again:

```bash
kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i list pods \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab
```

**Expected when no other grants exist:** `no` for logs, `yes` for `list pods`. Do not treat the continued existence of Role `pod-diagnostics` as granted access: **a Role only describes rules; it needs a binding to a subject to create a grant**.

**GitOps warning:** if the binding file still sits in a GitOps-reconciled path, it can reappear. In GitOps environments, **remove the binding from the source of truth** per approved procedure and verify sync state; never treat a single `kubectl delete` as proof of session termination.

### 11.8 Step 8 — Controlled lab cleanup

Delete only the resources you created in the lab namespace:

```bash
kubectl delete rolebinding temporary-pod-diagnostics \
  -n review-lab --ignore-not-found
kubectl delete rolebinding review-reader-baseline \
  -n review-lab --ignore-not-found

kubectl delete role pod-diagnostics \
  -n review-lab --ignore-not-found
kubectl delete role pod-metadata-reader \
  -n review-lab --ignore-not-found

kubectl delete serviceaccount review-reader \
  -n review-lab --ignore-not-found
```

Do not delete shared namespaces, do not delete the `default` ServiceAccount, and never create/delete ClusterRoleBindings or touch production bindings. If the lab is GitOps-managed, clean up the source manifests first.

### 11.9 Expected test results matrix

| Phase | Baseline RoleBinding present? | Temporary RoleBinding present? | `list pods` | `get pods/log` |
|---|---|---|---|---|
| After creating baseline | Yes | No | Yes | No |
| After temporary grant | Yes | Yes | Yes | Yes |
| After temporary revocation | Yes | No | Yes | No |
| After full cleanup | No | No | No lab grant left | No lab grant left |

This table assumes **no other bindings/authorizers** exist for the subject. If live results differ, **investigate** the permission source rather than altering the evidence table to fit theory.

## 12. Revoking emergency permissions and verifying truly

### 12.1 Revoking a grant differs from revoking a credential

When deleting a RoleBinding granting `pods/log`:

- The human/ServiceAccount subject can still **authenticate** successfully.
- The `pods/log` permission granted by that binding is gone.
- Another RoleBinding/ClusterRoleBinding may still grant the same action.
- Previously executed requests cannot be "undone" merely by deleting the binding.
- API authorization may have cache/propagation delays; transition at the exact same millisecond is not guaranteed.
- If an IdP access token or client certificate was exposed, handle **the credential at the issuer/CA** separately.

**The goal of post-revoke verification** is: "For this identity/group, in this cluster/namespace, action X is now denied and baseline permissions Y still work." Do not make claims broader than your evidence.

### 12.2 Break-glass closure checklist

1. Incident is stabilized; emergency access is no longer needed.
2. Accountable owner/approver is notified that the session is closing.
3. Revoke the RoleBinding/temporary group/PAM session using the actual enforcement mechanism.
4. Rotate/revoke credentials if static credentials were issued/exposed during the session or per policy.
5. Reconcile Git/IaC with the API so the binding cannot reappear.
6. Review audit logs to identify privileged actions performed during the session.
7. Verify the newly granted permission is gone for the committed actions/scope.
8. Verify baseline permissions serving applications/ops teams were not accidentally lost.
9. Record closing timestamp, independent verifier, and evidence links.
10. Assess whether over-permissioning or out-of-scope actions occurred.
11. If timely revocation fails, trigger escalation and log a risk exception with a new owner/expiry.
12. Complete the post-incident review and update runbooks.

### 12.3 When permissions still work after deleting a binding

Do not rush to create a "deny all" role because standard Kubernetes RBAC **has no deny rule precedence**. Investigate:

- Is there another RoleBinding directly targeting the User/SA?
- Is there a binding for a Group the requester belongs to, especially an IdP group?
- Is there a ClusterRoleBinding granting the same verb/resource?
- Is the Role aggregated from another ClusterRole?
- Is there a cloud access mapping/additional authorizer?
- Was a different kubeconfig/credential used during testing?
- Did impersonation omit groups or differ from the real identity?
- Did GitOps/a controller recreate the binding?
- Is caching/propagation delay causing an immediate single check not to reflect steady state?
- For `system:masters` certs, is RBAC even the layer that can revoke them?

**Never edit high-risk cluster-scoped resources directly before identifying the grant source.**

## 13. RBAC incidents and diagnostic evidence

### 13.1 Symptom matrix

| Symptom | Possible cause | Safe verification |
|---|---|---|
| RoleBinding exists yet user gets 403 | Mismatched subject username/group/namespace, wrong `roleRef`, or missing verb/resource. | `auth whoami`, RoleBinding YAML, `can-i` for exact action. |
| User gets 403 before impersonating | Caller lacks impersonate permission. | Caller's RBAC; do not draw conclusions about target subject's rights. |
| Permission returns after delete | GitOps/Helm/controller reconciled from old source. | Live binding post-reconcile, Git PR/sync status/audit. |
| Revoked one binding yet user still gets `yes` | Another binding, group, ClusterRoleBinding, or other authorizer. | Inventory all grants/effective access. |
| Token disabled in IdP yet user still accesses | Already-issued JWT still within TTL, cache/mapping, or alternate credential. | Token lifetime/issuer, audits, authn config. |
| Pod needs `watch` yet Role only has `get/list` | Missing `watch` verb or different resource/subresource. | `can-i watch` resource, code/client behavior. |
| Controller needs to patch status yet Role patches root resource | Missing `*/status` subresource permission. | Review exact API verb/resource/subresource. |
| Deleting RoleBinding breaks app functionality | Binding was genuinely used or role/SA was shared. | App telemetry, owner, rollback, scope. |
| Emergency log access exposes data | Too broad or logs hold PII/tokens. | Audit reads, DLP/scrubbing, incident process. |
| Break-glass annotation expired yet binding remains | No TTL enforcement controller/automation. | Live RoleBinding, owner/revoke workflow. |
| Client cert `system:masters` keeps accessing | Privilege bypasses normal RBAC; cert remains trusted. | Platform incident runbook, CA/cert lifecycle. |
| Git PR merged yet API unchanged | Sync hasn't run, reconcile/admission/permission error. | GitOps health/drift and API audits/events. |
| `kubectl diff` differs from expected | Object modified by controller, defaults/admission, or live drift. | Diff with owner, source of truth, admission. |
| Missing audit events | Audit policy/sink/retention, broken log pipeline, or request never happened. | Audit config/health; do not assume zero access. |
| Access review checked only local RoleBindings | Missed ClusterRoleBindings and IdP groups. | Full cluster scope + identity source. |

### 13.2 Read-only runbook for reviewing permissions

```bash
kubectl config current-context
kubectl auth whoami

# Current caller's permissions:
kubectl auth can-i list pods -n review-lab
kubectl auth can-i get secrets -n review-lab
kubectl auth can-i get pods --subresource=log -n review-lab

# Namespace grants under review:
kubectl get roles,rolebindings -n review-lab
kubectl get rolebindings -n review-lab -o yaml

# Cluster-scope, run only if permitted:
kubectl get clusterroles
kubectl get clusterrolebindings

# Inspect specific RoleBinding details:
kubectl describe rolebinding review-reader-baseline -n review-lab
```

If YAML output contains sensitive annotations/subjects, **never post raw files into public tickets**. If `get clusterrolebindings` returns 403, use the platform review request process rather than requesting elevated access yourself.

### 13.3 Command limitations in proving revocation

- `kubectl get rolebinding NAME` returning `NotFound`: **that** binding is gone; says nothing about other permissions.
- `kubectl auth can-i ...` returning `no`: specific action is denied **for the tested identity and exact request** at that timestamp.
- `kubectl auth can-i --list`: helpful info yet cannot serve as a complete model of every authorizer across every cluster.
- API audits cannot prove "no usable credentials remain" without checking the corresponding issuer/CA/sessions.
- GitOps `Synced` status does not prove every admission/authorization effect is instantaneous when external providers/caches exist.
- No single command replaces a holistic access review across owners, groups, clusters, credentials, and threat models.

## 14. Practical scenarios and how to handle them

### Scenario A — "Grant admin for 15 minutes" and forgot to revoke

The incident ended after 12 minutes, yet the `cluster-admin` RoleBinding stayed active for two days because it only had an `expires-at` annotation.

**Analysis:** annotations do not enforce TTL; the process lacked an assigned revoking actor/automation and overdue alerts. Action: revoke immediately with approval, verify effective access, audit actions taken during the overdue window, and adopt PAM/controllers or update runbooks.

### Scenario B — Deleted RoleBinding yet permission stays

SA `team-a/reconciler` had a RoleBinding `read-pods` and a ClusterRoleBinding `cluster-reader`. Ops deleted `read-pods`, yet it could still `list pods`.

**Analysis:** permissions from the ClusterRoleBinding still exist. Review all grant sources; never blame an API cache before checking.

### Scenario C — Highest-privilege admin certificate leaked

A private key for a `system:masters` client certificate was pasted into a ticket. The on-call deleted one ClusterRoleBinding and reported it revoked.

**Analysis:** deleting bindings does not reliably restrict certificates of this type. Trigger incident response with platform/security, review CA trust, and execute controlled rotation/containment; never rotate CAs recklessly or you may lock out cluster administration.

### Scenario D — GitOps recreates revoked permissions

An SRE deleted an emergency RoleBinding; the GitOps controller saw drift and reapplied it minutes later.

**Analysis:** live state and desired state diverged. Revocation must update Git/approved overrides, verify sync, and re-test access after reconciliation.

### Scenario E — IdP group expanded

A RoleBinding grants production namespace permissions to group `release-engineers`. A new hire is added to that group in the IdP while RBAC YAML does not change.

**Analysis:** the employee's effective permissions changed. Access reviews must inspect IdP group memberships, approvals, and audits, not just cluster Git diffs.

### Scenario F — Reading Pod logs during an incident leaks a token

Someone was granted `get pods/log` in a namespace running an app that improperly logged `Authorization` headers.

**Analysis:** RBAC permitted reading logs, yet the log contents were sensitive. Grant only minimum needed access, scrub tokens in app logging, restrict evidence storage, and assess credential exposure per incident policy.

### Scenario G — Pod creator has no admin RoleBinding

A user only holds `create pods` in a namespace containing a privileged ServiceAccount and can launch workloads using that SA.

**Analysis:** indirect permissions can allow using the Pod's token and acting more broadly. Review admission, workload creation rights, SA bindings, and Secret mounts, not just the user's direct Roles.

### Scenario H — Revoking permissions breaks a controller

Security deleted a controller's `watch leases` RoleBinding; the app lost leader election and suffered an outage.

**Analysis:** the grant had a real dependency. Before revoking, verify owners, controller behavior, staging/canary tests, rollback, and plan to switch to a narrow Role rather than deleting blindly.

### Scenario I — Git commit exists without audit proof

A team points to an approved PR, yet no event proves the cluster received the change. The live API object still differs from source.

**Analysis:** a PR is evidence of approval/intent, not deployment. Check GitOps sync, API status, and the audit pipeline, noting gaps if verification is impossible.

### Scenario J — Break-glass SSO fails

An IdP outage prevents SREs from logging in; the company has an offline vault credential, yet nobody knows the workflow or CA owner.

**Analysis:** break-glass must be rehearsed in advance with owners/approvers/escrow/rotation and rollback. Never mint a new static admin token during normal access loss without policy and controls.

### Scenario K — All RoleBindings deleted yet user retains access

A user has a group-based ClusterRoleBinding or special client-cert rights. Inventorying only namespaced RoleBindings misses it.

**Analysis:** effective permissions are the aggregate across all authorizers/subjects. Broaden reviews to cluster scope, identity mappings, and independent credentials.

### Scenario L — Impersonating user check returns `Forbidden`

An SRE runs `kubectl auth can-i list pods --as=staff@example.test` without impersonation permission.

**Analysis:** the result may simply reflect the caller lacking impersonate permission; never record evidence claiming "staff no longer has access". Have the right principal or authorized team verify.

### Scenario M — Aggregated role changed by a CRD operator

An operator adds a ClusterRole carrying an aggregation label into a role shared across teams; new permissions appear without RoleBinding changes.

**Analysis:** review post-aggregation rules and policies governing who can edit ClusterRoles/labels; monitor change audits on source roles.

### Scenario N — Credentials revoked yet GitOps rights remain

A departed employee can no longer log directly into the Kubernetes API, yet still has merge permissions allowing the GitOps controller to grant new RoleBindings.

**Analysis:** direct revocation failed to close indirect paths. Access reviews must also cover repo/CI/approval rights, secret stores, and deployment service identities.

## 15. Sample production workflows

### 15.1 Before granting a new permission

1. Confirm cluster/context and namespace.
2. Identify principal from IdP/ServiceAccount and real groups.
3. Identify exact action/verb/resource/subresource/API group.
4. Pick the narrowest scope: namespaced RoleBinding if sufficient.
5. Analyze indirect permissions and data sensitivity.
6. Assess whether `admin`/`bind`/`escalate`/`impersonate` are involved; if so, escalate approval level.
7. Review manifest/diff/owner/expiry/revocation.
8. Check existing RBAC/bindings to avoid duplicate or overly broad grants.
9. Test on staging or an isolated lab when feasible.
10. Deploy via GitOps/approved change path.
11. Verify required actions succeed and out-of-scope actions are denied.
12. Preserve evidence and schedule review/revocation.

### 15.2 When break-glass is mandatory

1. Open an incident ID and severity classification.
2. Record why normal permissions are insufficient and exact needed scope.
3. Identify actor/approver, dedicated account, and actual time limit.
4. Choose the least-privileged option capable of fixing the issue.
5. Enable telemetry/audits; restrict credential source per policy.
6. Apply the approved grant/session and verify valid actions.
7. Perform only the required recovery actions, avoiding out-of-scope exploration.
8. Revoke immediately upon completion or expiration via the established mechanism.
9. Verify zero leftover privileges and no GitOps recreation.
10. Rotate/revoke credentials if needed; conduct post-review and store evidence.

### 15.3 After a change or incident closure

1. Reconcile actual outcomes against the change ticket.
2. Revoke all temporary permissions, recording actor/timestamps.
3. Verify sensitive actions explicitly post-revocation.
4. Check other grant sources and IdP/cloud groups.
5. Confirm workloads suffered no errors from revocation.
6. Reconcile desired Git state with live state.
7. Ensure audit evidence contains no tokens/Secrets.
8. Document unresolved exceptions with owners/risks/next actions.
9. Close the incident/change with an independent reviewer.
10. Update role templates/runbooks to reduce future need for break-glass.

## 16. Review questions and applied exercises

### 16.1 Questions

1. How does the role of authentication differ from authorization?
2. How do Role, ClusterRole, RoleBinding, and ClusterRoleBinding differ?
3. Why does a RoleBinding referencing a ClusterRole not mean cluster-wide permissions?
4. Can a ServiceAccount in namespace A be referenced by a RoleBinding in namespace B?
5. What does `apiGroups: [""]` mean?
6. Does `get pods` permission automatically include `get pods/log`?
7. Why does `RoleBinding` not have a priority deny rule?
8. Does deleting one RoleBinding guarantee `kubectl auth can-i` flips from `yes` to `no`?
9. A user gets permissions from an IdP group; how can you detect permissions just increased even though cluster YAML did not change?
10. What information does `kubectl auth whoami` provide?
11. Why can `kubectl auth can-i --as` report Forbidden?
12. Why is a single `kubectl auth can-i --list` not a complete permission audit?
13. How does `SelfSubjectAccessReview` differ from `SubjectAccessReview`?
14. Can `RoleBinding.roleRef` be freely updated after creation?
15. What are the risks of wildcard `resources/verbs/apiGroups: ["*"]`?
16. What indirect privilege-escalation risk can `create pods` introduce?
17. Why must `get/list secrets` permissions be classified as high risk?
18. Why are the verbs `escalate`, `bind`, and `impersonate` sensitive?
19. Who should review permissions to mint `serviceaccounts/token`?
20. Can ClusterRole aggregation change permissions without RoleBindings changing?
21. Which types of incidents suit break-glass access?
22. Why avoid sharing one admin kubeconfig between humans and CI?
23. Does an `expires-at` annotation automatically revoke permissions?
24. If a team lacks TTL automation, what must be done to ensure sessions end?
25. What evidence must be recorded before granting emergency permissions?
26. After granting, which actions should be verified beyond the desired action?
27. After revocation, why check GitOps sync?
28. If a break-glass credential is a `system:masters` client cert, can deleting a RoleBinding alone revoke it?
29. What is the risk of arbitrarily rotating a production client CA?
30. Does deleting a RoleBinding invalidate an already-issued OIDC token?
31. Can an IdP token for a disabled account stay valid until expiration?
32. Which data types can `RequestResponse`-level auditing expose?
33. Why not use ticket statements instead of live API state as evidence?
34. What does `kubectl diff` prove, and what does it leave unproven?
35. Does `can-i no` for one namespace prove loss of access across all clusters?
36. In the lab, on which resource/subresource do baseline and temporary permissions differ?
37. Why does Role `pod-diagnostics` by itself grant no permissions to the ServiceAccount?
38. If `can-i` for `pods/log` still returns `yes` after deleting the temporary binding, what should you investigate?
39. When deleting the temporary binding, should baseline `list pods` permission remain?
40. Why is minting a ServiceAccount token unnecessary in the review lab?
41. Which identifiers should an evidence record include?
42. How should secret-free evidence be protected and retained?
43. Why does a missing audit event not guarantee zero requests occurred?
44. How should an on-call engineer proceed if lacking `get clusterrolebindings` permission?
45. At what point should reviewers also inspect Git repo/CI permissions?
46. Can a RoleBinding reappear after `kubectl delete`?
47. What should be done if emergency access cannot be revoked on schedule?
48. Why does protecting credentials differ from revoking RBAC permissions?
49. Why does choosing log-only read access not mean the data is completely non-sensitive?
50. What are the final verification steps before closing a break-glass session?

**Summary answers:**

1. Authentication establishes identity; authorization decides allowed actions. 2. Role/RoleBinding are namespaced, ClusterRole/ClusterRoleBinding are cluster-scoped; grant scope depends on the binding. 3. RoleBinding maintains namespace scope. 4. Yes, the subject specifies the SA's namespace. 5. Core API group. 6. No, `pods/log` is a subresource. 7. Standard RBAC adds matching grants together with no deny precedence. 8. No, other grants may remain. 9. Check IdP/group memberships and subject mappings. 10. Current `UserInfo` where supported. 11. Caller lacks impersonate. 12. Does not cover all authorizers/indirect paths. 13. Caller's own vs. hypothetical subject given appropriate review rights. 14. No, requires a binding-replacement process. 15. Broad permissions, potentially covering future APIs. 16. Running Pods with privileged SAs/Secrets. 17. Reading sensitive credentials. 18. Can bypass/grant/impersonate high privileges. 19. Security/platform teams, scoped by target subject. 20. Yes. 21. Severe incidents when normal privileges are insufficient. 22. Hard to audit/revoke, huge blast radius. 23. No. 24. Assigned human/automation performs actual revocation and verification. 25. Incident ID, owner, approver, scope, baseline, rollback/expiry. 26. Out-of-scope actions must be denied. 27. GitOps can recreate the binding. 28. Unreliable; handle cert/CA. 29. Loss of control-plane access affecting clients. 30. No, only the authz grant. 31. Yes, depending on token/issuer. 32. Request/response bodies including Secrets/PII/tokens. 33. Tickets reflect only intent/approval. 34. Expected diff, does not prove effective authz. 35. No. 36. Baseline `pods get/list`, temporary `pods/log get`. 37. Missing RoleBinding. 38. Other bindings/authorizers, GitOps, impersonation assumptions. 39. Yes, if revoking only the temporary part. 40. Because checking RBAC requires only authorized impersonation or reading manifests. 41. Change ID, principal, grant, verb, namespace, timestamps, reviewer. 42. Protected store, retention, and integrity per policy. 43. Audit policy/backend gaps or no request occurred. 44. Ask platform review; do not self-elevate. 45. When inventorying indirect paths into production. 46. Yes. 47. Escalate and log an exception with real owner/deadline. 48. Credentials can still authenticate after RBAC grants are removed. 49. Logs can hold secrets/PII. 50. Revoke, verify effective access, Git source, credentials if needed, audit, and owner closure.

## Official References

- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, ClusterRoles, Bindings, special privileges, ClusterRole aggregation, and grant constraints.
- [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege, service accounts, escalation, and restricting privilege grants.
- [Kubernetes: Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — user identities, OIDC, client certs, ServiceAccounts, and special groups.
- [Kubernetes: Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — authorization flow, authorizers, and SubjectAccessReview.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policies, metadata/request/response levels, and audit backends.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identities and projected tokens.
- [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — how workloads use identities and tokens.
- [Kubectl: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — verifying authorization by verb/resource/namespace.
- [Kubectl: kubectl auth whoami](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_whoami/) — identity recognized for the current request.
- [Kubernetes: kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) — how clients configure credentials and contexts.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — post-authorization admission checks in workload creation/editing scenarios.
- [Kubernetes: API Access Control Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — risk-based RBAC governance principles.

## Conclusion

**Effective RBAC reviews do not stop at listing RoleBindings: you must determine the effective permissions of the exact identity, exact action/resource/subresource/namespace, including IdP groups, ClusterRoleBindings, aggregation, and indirect privileges.** Break-glass access is only safe when it has a **specific emergency mission, approver/owner, minimal scope, enforced time-limit mechanism, auditing, and verified revocation**; an `expires-at` annotation alone never expires permissions. **Evidence** must prove **approval/intent**, **live state**, **authorization outcomes**, and **session closure/revocation**, stored under access control without Secrets, tokens, or private keys. In GitOps-managed clusters, you must update the **desired-state source** or bindings will return. For `system:masters` administrative credentials or special authentication methods, **RBAC revocation may not suffice**; appropriate identity/CA/control-plane runbooks and incident response are required. Combining least privilege, bounded lab practice, before/after checks, and post-incident reviews keeps Kubernetes deployment, monitoring, and troubleshooting safe, accountable, and aligned with desired state.
