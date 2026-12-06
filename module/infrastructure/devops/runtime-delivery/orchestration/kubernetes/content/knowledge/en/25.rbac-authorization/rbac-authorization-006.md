# Checking Effective Permissions with kubectl auth can-i and Access Evaluation Mechanisms

When a Kubernetes application reports `Forbidden` while reading a ConfigMap, or a CI pipeline cannot update a Deployment, the immediate question is: **"What is this account actually allowed to do?"** Reading a single `Role` is not enough to answer. Permissions may come from multiple `RoleBindings`, `ClusterRoleBindings`, aggregated `ClusterRoles`, or other authorization mechanisms enabled on the API server. Conversely, having a permission allowed also **does not guarantee an operation will succeed**: admission, schema, quotas, missing objects, NetworkPolicy, or controllers can all cause the request to fail at subsequent steps.

The **`kubectl auth can-i`** command sends an authorization query to the Kubernetes API server: *given this identity and these request attributes, is the action permitted at check time?* It is an essential tool for verifying **effective** permissions, diagnosing `403 Forbidden` errors, reviewing ServiceAccount scope, and testing **least-privilege** rules before handing a pipeline to application teams.

This lesson belongs to the **RBAC Authorization** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Within the module scope, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, monitoring, and troubleshooting workloads based on **desired state** and **safe operations**. This lesson focuses on **API permission evaluation mechanisms and methodical permission checking**, not on elevating your own privileges when encountering errors.

**Objectives after this lesson:**

1. Distinguish authentication, authorization, admission, and API request processing outcomes.
2. Understand `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`, and how RBAC adds allow permissions together.
3. Use `kubectl auth can-i` to verify exact **verb, API group, resource, subresource, resource name, namespace**, and non-resource URLs.
4. Check permissions of the **current identity** and of a **ServiceAccount** via impersonation **only when authorized**.
5. Know the limitations of `kubectl auth can-i --list`, `resourceNames`, non-RBAC authorizers, and point-in-time checks.
6. Distinguish similar operations: `get` vs. `list`, `pods` vs. `pods/log`, `create pods/exec` vs. `get pods`, and `patch deployments` vs. `update deployments/scale`.
7. Practice in a sandbox namespace with a ServiceAccount and a read-only Role; verify both allowed and denied permissions **without minting tokens or running privileged commands**.
8. Build a runbook for verifying effective permissions, troubleshooting `401`/`403` errors, and managing RBAC with GitOps, auditing, and reviews.

## 1. How does Kubernetes process an API request?

When you run `kubectl get pods`, the Kubernetes API server does not simply "look for a Role containing the word get". The request passes through logical stages:

```mermaid
flowchart TD
    REQ["Client sends HTTPS request to API server"] --> AUTHN{"Authentication valid?"}
    AUTHN -- "No" --> E401["401 or authentication rejection"]
    AUTHN -- "Yes" --> ID["User, groups, UID, extras"]
    ID --> AUTHZ{"Authorization: action permitted?"}
    AUTHZ -- "No" --> E403["403 Forbidden"]
    AUTHZ -- "Yes" --> ADMISSION{"Does admission apply?"}
    ADMISSION -- "Rejected" --> REJECT["Request rejected after authorization"]
    ADMISSION -- "Allowed / not applicable" --> VALID["Validation, storage, and API processing"]
    VALID --> RESULT["Success or resource/backend error"]
```

This diagram is conceptual. Exact ordering of API server components can depend on request type, yet the key takeaway is that **permission being granted is only a necessary condition**, not a guarantee the request will complete.

### 1.1. Authentication: "Who are you?"

Identity can come from:

- Credentials in the operator's `kubeconfig`, such as client certificates or organizational login mechanisms.
- A ServiceAccount token used by a workload to call the Kubernetes API.
- Another authentication mechanism configured on the cluster.

Authentication output typically supplies **username** and **groups** to authorization. For example, a ServiceAccount identity looks like:

```text
system:serviceaccount:shop:deployment-reader
```

Here `shop` is the namespace and `deployment-reader` is the ServiceAccount name. This identity has no permissions merely because its name contains `reader`.

### 1.2. Authorization: "Are you allowed to do that?"

Authorization evaluates a request with attributes such as:

```text
identity:      system:serviceaccount:shop:deployment-reader
verb:          get
API group:     apps
resource:      deployments
subresource:   (none)
namespace:     shop
resource name: order-api
```

Another request with `verb=patch` or `resource=deployments/scale` can yield a completely different result. **Authorization evaluates a specific request**, not a broad label like "this person has Kubernetes read access".

### 1.3. Admission and errors appearing after authorization

Suppose `kubectl auth can-i create pods -n shop` returns `yes`. That does not guarantee you can create just any Pod:

- **Pod Security Admission** can reject Pods using `privileged` or disallowed `hostPath`.
- ValidatingAdmissionPolicy/webhooks can block images, labels, or ServiceAccounts violating policy.
- `ResourceQuota` can prevent adding CPU/memory/PVCs.
- The manifest may have schema errors or violate immutable fields.
- The scheduler may leave the Pod `Pending` due to missing nodes or taints.
- Image pull, PVC mount, CNI, or readiness can fail after the Pod is created.

`can-i` **does not execute the target operation**, so it does not verify all those subsequent layers.

### 1.4. Distinguish three common error categories

| Symptom | First investigation direction |
| --- | --- |
| `401 Unauthorized` | Missing/invalid credentials, expired token, issuer/audience, kubeconfig |
| `403 Forbidden` | RBAC/authorizer, namespace, verb, API group, resource/subresource/name |
| `yes` from `can-i` yet resource creation fails | Admission, schema, quota, object state, backend, controller, or race |

In practice, errors formatted differently from exact HTTP codes can appear due to proxies or client libraries. Always read the **original message** and request context.

## 2. The four core RBAC objects

Kubernetes RBAC uses four primary resource types:

| Object | Object scope | Purpose |
| --- | --- | --- |
| `Role` | **Namespaced** | Rule set for resources in one namespace |
| `ClusterRole` | **Cluster-scoped** | Rule set usable cluster-wide or reused within namespaces |
| `RoleBinding` | **Namespaced** | Assigns a Role **or ClusterRole** to subjects within the **RoleBinding's namespace** |
| `ClusterRoleBinding` | **Cluster-scoped** | Assigns a ClusterRole at cluster scope for corresponding permissions |

### 2.1. Role only describes permissions; it does not grant them by itself

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

The rule defines a set of actions, yet **nobody receives them** merely because the `Role` exists. A matching `RoleBinding` must assign the rules to users/groups/ServiceAccounts.

### 2.2. RoleBinding assigns rules to a subject

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-observer
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: app-observer
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

Result: ServiceAccount `shop/app-observer` can list and view Pods **in the `shop` namespace**, subject to other authorization mechanisms and request state.

**A RoleBinding's `roleRef` can point to a ClusterRole**, yet namespaced permissions are still granted only in the RoleBinding's namespace. That is how a standard rule set is reused across namespaces without granting cluster-wide privileges.

### 2.3. ClusterRoleBinding has a broader scope

A `ClusterRoleBinding` to a ClusterRole can grant permissions on resources across **multiple namespaces** and/or **cluster-level resources**, depending on the rules.

For example, a ClusterRole allowing `list pods`, when assigned via a ClusterRoleBinding, can permit `list pods --all-namespaces`. If the same ClusterRole is assigned via a **RoleBinding in `shop`**, it does not grant `list pods` in `billing`.

**Do not create a ClusterRoleBinding to fix missing permissions in one namespace** when a RoleBinding suffices. This is a common source of over-privilege in multi-tenant environments.

### 2.4. Subjects include User, Group, ServiceAccount

`RoleBinding.subjects` can reference:

- `User`: identity name passed by the authentication system.
- `Group`: group provided by authentication.
- `ServiceAccount`: namespaced workload identity.

Several system groups require careful identification:

```text
system:authenticated
system:serviceaccounts
system:serviceaccounts:shop
```

Assigning a broad ClusterRole to `system:authenticated` or `system:serviceaccounts` can open permissions to **a huge number of identities**. Never treat them as a "test users" group without assessing blast radius.

## 3. Permission attributes to match when using `can-i`

For a check result to be meaningful, you must query the **exact request** the real client sends.

### 3.1. API group

| Resource | API group | Common form in checks |
| --- | --- | --- |
| `pods`, `services`, `configmaps`, `secrets` | Core group `""` | `pods`, `secrets` |
| `deployments`, `statefulsets`, `daemonsets` | `apps` | `deployments.apps` |
| `jobs`, `cronjobs` | `batch` | `jobs.batch` |
| `networkpolicies` | `networking.k8s.io` | `networkpolicies.networking.k8s.io` |
| `roles`, `rolebindings` | `rbac.authorization.k8s.io` | `roles.rbac.authorization.k8s.io` |
| `horizontalpodautoscalers` | `autoscaling` | `horizontalpodautoscalers.autoscaling` |
| Custom resource | Installed CRD's API group | `plural.group.example` |

**Do not assume every object belongs to core group `""`.** When unsure which resources the server supports, use read-only discovery commands:

```bash
kubectl api-resources
kubectl api-resources --api-group=apps
kubectl api-versions
```

Discovery may be limited by permissions or API aggregation state. Do not read sensitive resources just to check schemas; `kubectl explain` is also helpful when permitted.

### 3.2. Verb

RBAC `verbs` typically include:

```text
get, list, watch, create, update, patch, delete, deletecollection
```

Special verbs such as `impersonate`, `bind`, and `escalate` play specific roles in permission security.

**Verbs are not synonymous:**

- `get pods` with a Pod name queries one object; `list pods` queries a collection of Pods.
- `watch pods` typically watches continuous updates; `get` does not automatically grant `watch`.
- `patch deployments` differs from `update deployments` as an API operation.
- `delete pods` differs from `deletecollection pods`.
- `create pods` does not automatically grant `create pods/exec`.

### 3.3. Resource and subresource

Kubernetes has subresources that RBAC evaluates separately, for example:

```text
pods/log
pods/exec
pods/portforward
pods/status
deployments/scale
deployments/status
serviceaccounts/token
```

A rule `resources: ["pods"]` **does not automatically grant** `pods/log`, `pods/exec`, or `pods/portforward`. This is especially important when designing debugging support permissions.

### 3.4. Namespace and resource name

`namespace` is a decisive attribute for namespaced resources. Additionally, an RBAC rule can restrict specific `resourceNames`:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
```

This rule does not mean you can `get` every ConfigMap in the namespace. **Object name** must be accounted for when checking. Details of name-restricted `list`/`watch` are analyzed in Section 9.

### 3.5. Resource requests and non-resource URLs

The Kubernetes API also has paths **not tied to Kubernetes resources**, such as discovery/health endpoints. RBAC grants them via `nonResourceURLs`, for example:

```yaml
rules:
  - nonResourceURLs:
      - /healthz
    verbs:
      - get
```

This is a **ClusterRole rule fragment**, not a complete manifest. Non-resource URL permissions normally apply at cluster level and are not granted via namespaced RoleBindings like ordinary resources.

## 4. RBAC evaluation mechanism: additive allow, no standard deny rule

Suppose a ServiceAccount is simultaneously bound to:

- Role A: `get/list pods` in namespace `shop`.
- Role B: `get pods/log` in namespace `shop`.
- ClusterRole C via ClusterRoleBinding: `get namespaces` at cluster scope.

**Effective RBAC permissions are the union of matching allows** for the subject, request, and binding scope. Receiving permissions from multiple RoleBindings does not create a priority order where "later Role overrides earlier Role".

```mermaid
flowchart TD
    ID["Identity + groups"] --> B1["RoleBinding A: get/list pods in shop"]
    ID --> B2["RoleBinding B: get pods/log in shop"]
    ID --> B3["ClusterRoleBinding C: get namespaces"]
    B1 --> UNION["RBAC: union of allow rules matching request"]
    B2 --> UNION
    B3 --> UNION
    UNION --> CHECK{"Matching allow exists?"}
    CHECK -- "Yes" --> ALLOW["RBAC reports Allow"]
    CHECK -- "No" --> NO["RBAC has no matching allow"]
```

### 4.1. There is no RBAC deny rule to override an allow

In standard RBAC, you **cannot create a Role with `verbs: ["deny"]`** to revoke permissions granted by another binding.

Example:

```text
RoleBinding A → allows get secrets
RoleBinding B → only allows get pods
```

RoleBinding B **does not remove A's `get secrets` permission**. To reduce permissions, you must modify/remove **the overly broad allow source**, check other bindings, or use a policy/authorization mechanism suited to your design.

### 4.2. Denied by default if no matching authorization exists

When RBAC finds no matching rule, it does not invent an allow. In clusters using RBAC as the primary authorizer, requests are normally **denied by default** if no authorizer allows them.

However, a cluster may configure **multiple authorizers**:

- `Node` authorizer evaluates requests associated with kubelet identities.
- `RBAC` authorizer evaluates rules/bindings.
- `Webhook` authorizer queries an external policy service.
- Other modes depending on API server configuration and version.

**Do not infer the overall authorization result solely by reading RoleBindings**, because other authorizers may participate.

### 4.3. With multiple authorizers, configuration order matters

In the API server's authorization chain model, authorizers are invoked in **configured order**; an **Allow** or **Deny** decision can settle the request, while **NoOpinion** passes evaluation to the next authorizer. If no authorizer allows it, the request is denied.

Therefore:

- **Internal to RBAC:** union of matching allows; **no deny**.
- **Across the whole API server:** not a simple sum of every authorizer in all configurations; explicit denies/decisions can occur by order.

When `can-i` returns `yes` even though you find no matching RoleBinding, check underlying authorizers/platform policies rather than assuming the command is wrong.

### 4.4. ClusterRole aggregation makes manual YAML reading harder

A ClusterRole can have **rules aggregated** via `aggregationRule` and label selectors; the Kubernetes RBAC controller updates that ClusterRole's `rules` based on other ClusterRoles.

This means:

- A `ClusterRole` you inspect may hold many rules not present in its original manifest.
- An aggregated ClusterRole such as `view`/`edit` can be extended by extensions/CRDs under matching aggregation mechanics.
- Effective permissions can change when the cluster installs new resources/labels or updates ClusterRoles.

**`kubectl auth can-i` checks the authorization decision at call time**, whereas GitOps/RBAC inventory reviews help explain **permission provenance** and change history.

## 5. `kubectl auth can-i`: syntax and usage

Mental syntax:

```text
kubectl auth can-i <VERB> <RESOURCE> [--namespace=<NAMESPACE>] [OPTIONS]
```

Examples (querying permission only, **without acting on Pods**):

```bash
kubectl config current-context
kubectl auth can-i get pods -n shop
kubectl auth can-i list pods -n shop
kubectl auth can-i create deployments.apps -n shop
kubectl auth can-i delete namespaces
```

Output is typically:

```text
yes
```

or:

```text
no
```

This is **possible sample output**, not live output from a learner's cluster. Results depend on `kubectl`'s identity, kubeconfig context, RBAC, and active authorizers.

### 5.1. Always verify kubeconfig context

```bash
kubectl config current-context
kubectl config view --minify
```

`kubectl config view --minify` shows the selected cluster/user/namespace; avoid `--raw` or dumping credential configs into logs/chat. If the context accidentally points to production, `can-i` reflects production user permissions rather than sandbox.

### 5.2. Default namespace can skew conclusions

These two commands are **not equivalent**:

```bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods -n billing
```

If an account only has a RoleBinding in `shop`, the first command may return `yes` while the second returns `no`.

Without `-n`, `kubectl` uses the current namespace in kubeconfig or default client behavior. Therefore, when capturing RBAC evidence, **specify the namespace explicitly** for every namespaced resource.

### 5.3. Cluster-level requests have no target namespace

```bash
kubectl auth can-i get nodes
kubectl auth can-i list namespaces
kubectl auth can-i create clusterroles.rbac.authorization.k8s.io
```

`nodes`, `namespaces`, and `clusterroles` are **cluster-scoped resources**. A RoleBinding in `shop` does not grant cluster-level operations.

### 5.4. Checking permissions across all namespaces

```bash
kubectl auth can-i list pods --all-namespaces
```

An account with `list pods` in **each individual namespace** via multiple RoleBindings is not necessarily allowed to make **one cluster-wide list Pods API request**. That is a different scope request and may require cluster-scoped authorization.

**`--all-namespaces` does not loop over each namespace and merge results**; interpret it as a multi-namespace list access query per API semantics.

### 5.5. Using `--quiet` in automated checks

```bash
if kubectl auth can-i get pods -n shop --quiet; then
  echo "current identity can get pods in shop"
else
  echo "not authorized, or permission check failed"
fi
```

`--quiet` suppresses output and relies on exit status, which helps in scripts. However, a check failing due to **API server unreachability** or denied review API **should not be automatically interpreted identically to a `no` result**. CI/runbooks should capture stderr and distinguish infrastructure errors from denied permissions.

## 6. Common permission check matrix

Each row below checks a **specific API action** without executing that task.

| Operational need | Check command |
| --- | --- |
| View one Pod in namespace | `kubectl auth can-i get pods -n shop` |
| List Pods in namespace | `kubectl auth can-i list pods -n shop` |
| Watch Pod changes | `kubectl auth can-i watch pods -n shop` |
| Read Pod logs | `kubectl auth can-i get pods/log -n shop` |
| Exec into container | `kubectl auth can-i create pods/exec -n shop` |
| Open port-forward | `kubectl auth can-i create pods/portforward -n shop` |
| Delete one Pod | `kubectl auth can-i delete pods -n shop` |
| Create Deployment | `kubectl auth can-i create deployments.apps -n shop` |
| Patch Deployment | `kubectl auth can-i patch deployments.apps -n shop` |
| Change scale subresource | `kubectl auth can-i update deployments.apps/scale -n shop` |
| Read Deployment status | `kubectl auth can-i get deployments.apps/status -n shop` |
| Create Job | `kubectl auth can-i create jobs.batch -n shop` |
| Read Secret | `kubectl auth can-i get secrets -n shop` |
| List namespaces | `kubectl auth can-i list namespaces` |
| View nodes | `kubectl auth can-i get nodes` |
| Read NetworkPolicies | `kubectl auth can-i list networkpolicies.networking.k8s.io -n shop` |
| Create RoleBinding | `kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n shop` |

### 6.1. `get pods` does not automatically allow `kubectl logs`

RBAC:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

suffices for certain Pod information reads, yet **does not grant** `get pods/log`:

```bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
```

Someone can **view Pod status without viewing logs**; this is a sensible policy when logs hold personal data, tokens, business details, or sensitive events.

### 6.2. `create pods/exec` is a sensitive permission

```bash
kubectl auth can-i create pods/exec -n shop
```

With exec permission on a Pod, a principal can **run commands inside the container** under the process/container's privileges and access data visible to the container. Hence exec is generally **more sensitive** than `get pods` or `get pods/log`.

Do not grant `pods/exec` wholesale to accounts that "just need to debug" when logs, metrics, traces, or a lower-privilege observability tool can be used.

### 6.3. `scale` subresource is not the same as patching Deployment spec

```bash
kubectl auth can-i update deployments.apps/scale -n shop
kubectl auth can-i patch deployments.apps -n shop
```

These two commands query **two different API resources/subresources**. A Role can allow a controller/CI to adjust replica count **without granting permission to change image/env/volumes** across the whole Deployment.

However, running `kubectl scale` or using a specific client may also require `get` on the target/subresource or reading the object before updating; identify the exact API calls the tool performs rather than checking only one verb.

### 6.4. `kubectl apply` does not map to a single verb

Someone with `patch deployments` but not `create deployments` can update existing objects under certain methods, yet **cannot necessarily create new ones**. Client-side or server-side `kubectl apply` may emit different request types depending on object state and mode.

When designing pipeline permissions:

1. Check whether the pipeline needs **create**, **patch**, **update**, **get**, or **delete**.
2. Verify each relevant verb on the exact API group/resource.
3. Use staging and **server dry-run** where supported to verify admission/schema.
4. Never grant `"*"` blindly just because `apply` returns `Forbidden`.

**`"*"` is valid RBAC wildcard syntax; avoid wildcards in production Roles when exact verbs are known.**

## 7. Checking current identity and ServiceAccount permissions

### 7.1. `can-i` checks the caller itself by default

```bash
kubectl auth can-i get pods -n shop
```

This command checks the identity `kubectl` uses from kubeconfig, **not automatically the running Pod's ServiceAccount**.

If you are a cluster administrator while the workload uses `shop/order-runtime`, seeing the admin receive `yes` does not prove the application holds that permission.

### 7.2. Use impersonation when authorized

When you hold authorized permission to impersonate a ServiceAccount, you can run:

```bash
kubectl auth can-i get pods -n shop \
  --as=system:serviceaccount:shop:order-runtime

kubectl auth can-i get secrets -n shop \
  --as=system:serviceaccount:shop:order-runtime
```

This is an **authorization review**, requiring no extraction of the ServiceAccount token from the Pod and performing no Secret read.

**Important prerequisite:** impersonation is itself a sensitive API server permission. If the caller lacks permission to impersonate that identity, the command can fail with `Forbidden` **at the impersonation step**. Never interpret that error as "the ServiceAccount lacks `get pods` permission". Ask an authorized operator to check or use an approved audit channel.

### 7.3. Permissions also depend on groups

Authorization can rely on **username and groups**. For example, ServiceAccounts are normally associated with ServiceAccount system groups and authenticated users:

```text
system:serviceaccounts
system:serviceaccounts:shop
system:authenticated
```

When impersonating an identity with `--as`, do not assume all extra groups/attributes are simulated identically across every authentication mechanism. If a RoleBinding/authorizer depends on group membership, an authorized reviewer must verify the **impersonation context and supplied/inferred groups**.

Technical example when authorized to impersonate **both user and groups**:

```bash
kubectl auth can-i list pods -n shop \
  --as=system:serviceaccount:shop:order-runtime \
  --as-group=system:serviceaccounts \
  --as-group=system:serviceaccounts:shop \
  --as-group=system:authenticated
```

**Do not add groups to "force a permission to pass" in real environments.** The purpose of the example is accurately simulating the tested object's identity within granted impersonation permissions. `--as-group` requires permission to impersonate the corresponding groups; if disallowed, do not attempt to bypass safeguards.

### 7.4. When lacking impersonate permissions

Safe alternatives:

- Ask platform/SRE with permission to run `can-i --as` for the exact subject and record the result in a ticket.
- Inspect Roles/RoleBindings/ClusterRoleBindings you are **permitted to view** to form a hypothesis; note clearly that this is not yet a full effective-permission check.
- Use API server audit/logging or an approved CI verification check.
- For running workloads, inspect the application's own `403` error, identifying username/verb/resource/namespace in the message without exposing credentials.

**Do not create long-lived token Secrets, do not use `kubectl create token` to send tokens over chat, and do not request `cluster-admin` just to run an RBAC test.**

## 8. `kubectl auth can-i --list` and limitations of rule listings

```bash
kubectl auth can-i --list -n shop
```

This command attempts to present a **table of allowed rules** for the current identity in the selected namespace. Output normally includes columns:

```text
Resources    Non-Resource URLs    Resource Names    Verbs
...          ...                  ...               ...
```

### 8.1. It is not the same as running individual `can-i get/patch/delete` checks

- `can-i get pods` asks about **one specific action**.
- `can-i --list` asks the server to aggregate **the rules it can resolve** for that identity/scope.

Kubernetes provides the **`SelfSubjectRulesReview`** API to collect rules. Rule resolution **is not always complete** when non-RBAC authorizers, external policies, or complex environments exist; the response may be marked incomplete or emit warnings.

### 8.2. When to use `--list`?

- Initial survey of a ServiceAccount/CI identity in a sandbox namespace.
- Spotting wildcards like `resources: ["*"]` or `verbs: ["*"]` needing review.
- Recording permission scope before/after a RoleBinding change.
- Finding resources/subresources granted more broadly than expected.

### 8.3. When **not** to draw conclusions from `--list`?

- When you need certainty that **a specific request** is permitted by the server: use `can-i <verb> <resource>` with exact attributes.
- When a webhook authorizer evaluates request-content logic that rule listing cannot fully express.
- When `--list` reports incomplete or evaluation errors.
- When permissions depend on resource names, subresources, or a request in another namespace.
- When permissions were just updated and controllers/caches have not converged; retry after a reasonable interval.

**`--list` is an inventory tool, not final proof of every possible operation.**

## 9. `resourceNames` restrictions and how to check them properly

A least-privilege policy might allow reading only **one ConfigMap**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get", "watch", "list"]
```

### 9.1. Checking `get` by name

```bash
kubectl auth can-i get configmaps \
  --resource-name=public-settings -n shop

kubectl auth can-i get configmaps \
  --resource-name=database-credentials -n shop
```

With only the rule above and a matching RoleBinding, the subject can receive `yes` for `public-settings` and `no` for other resource names. **This check evaluates permission only; it does not check whether the object exists.**

### 9.2. `list`/`watch` with `resourceNames` has special requirements

Kubernetes RBAC can restrict `list`/`watch` to specific resource names, yet the actual request must include a **matching `metadata.name` field selector** for the permitted name.

Example real request:

```bash
# Run only when granted permission and matching object exists
kubectl -n shop get configmaps \
  --field-selector=metadata.name=public-settings
```

With only `resourceNames: ["public-settings"]`, a `list configmaps` request **without a field selector** can still be denied. This is not a RoleBinding bug; the server needs to know the listing is scoped to that exact name.

**Distinguish `can-i --resource-name` from actual client commands:** the named check may return `yes`, while `kubectl get configmaps` sends an unfiltered full-collection list and fails.

### 9.3. Cannot arbitrarily restrict `create` via `resourceNames`

For `create` requests, the object name may not yet be determined before request processing (e.g., `generateName`), and RBAC does not use `resourceNames` to constrain `create` in the way you might expect. `deletecollection` also has corresponding limitations.

If the requirement is "CI may only create Deployments named `order-api`", other mechanisms are needed:

- Admission policies inspecting `metadata.name` and related fields.
- Pipeline/GitOps guarding resource names and source repositories.
- Separate namespaces and appropriate workload creation permissions.

**RBAC controls standard authorization attributes; it is not a conditional language over arbitrary manifest fields.**

### 9.4. Wildcards are not prefix matching on resource names

`resources: ["deployments"]` paired with `resourceNames: ["order-*"]` **does not define a Deployment name glob** in the usual sense. Do not use wildcards/prefixes in `resourceNames` as a pattern-matching mechanism unless a specific API documents explicit rules for it; standard RBAC expects exact names.

## 10. High-risk subresources and behaviors

### 10.1. Log, exec, attach, port-forward

| Operation | Permission to examine | Risk |
| --- | --- | --- |
| View Pod metadata | `get pods` | Exposes certain metadata/configs |
| Read logs | `get pods/log` | Logs may contain tokens, personal data |
| Exec into container | `create pods/exec` in common flows | Run commands with process privileges, access filesystem/Secrets |
| Attach to process | `create pods/attach` in common flows | Can interact with running processes |
| Port-forward | `create pods/portforward` in common flows | Access internal ports via API tunnel |
| Read Pod status | `get pods/status` or client Pod query behavior | Observe Pod state |

Streaming/upgrade operations have technical differences across client/server versions and transports, so **check actual requests** if `kubectl` or an SDK uses a different handshake/verb. The table reflects common permissions, not a guarantee that every version uses one HTTP method.

### 10.2. `serviceaccounts/token` and token minting

`TokenRequest` uses the subresource:

```text
serviceaccounts/token
```

Permission to create tokens for a ServiceAccount is **sensitive** because the token can represent that identity within the matching audience/expiration bounds.

```bash
# ONLY checks permission; does not issue a token
kubectl auth can-i create serviceaccounts/token -n shop
```

**Do not grant broad `create serviceaccounts/token` to developers or pipelines that do not need it**, and never mint tokens just to verify RBAC in a lesson. When revoking/reducing risk, consider both Pod creation using that ServiceAccount and TokenRequest permissions.

### 10.3. `bind`, `escalate`, and `impersonate`

These verbs relate to **delegating or switching permission principals**:

- `bind`: can relate to creating bindings to a Role/ClusterRole normally disallowed by anti-escalation controls.
- `escalate`: can relate to creating/modifying Roles/ClusterRoles carrying rules exceeding current permissions per RBAC escalation prevention.
- `impersonate`: allows sending requests impersonating authorized identities/groups at the API server.

**Do not grant these three permissions as "debugging conveniences".** They carry distinct security implications and can create escalation paths if misdesigned.

### 10.4. Having Pod creation permission does not mean direct permission to read all Secrets

`kubectl auth can-i get secrets -n shop` may return `no`, yet a user permitted to **create arbitrary Pods** in the namespace and choose ServiceAccounts/volumes can have kubelet **mount a Secret into the Pod** per cluster capabilities and policies.

Therefore, an RBAC check showing "not allowed to get Secrets" **does not guarantee** that person cannot indirectly access Secret data via a Pod. Permission design must consider:

- `create/patch pods` and controller Pod templates.
- `pods/exec`/`pods/attach`.
- `serviceAccountName`, token automount/projection, and admission.
- Permissions to mount data-bearing PVCs, `hostPath`, or sensitive volumes.

RBAC must work alongside Pod Security, admission, namespace isolation, and data source management.

## 11. `SelfSubjectAccessReview` and `SubjectAccessReview` behind `can-i`

### 11.1. Authorization queries as API objects

Kubernetes provides APIs in the `authorization.k8s.io` group, including:

- **`SelfSubjectAccessReview`:** the current identity asks about **its own** permissions.
- **`SubjectAccessReview`:** a caller with appropriate permissions can ask to check **another identity** by supplied user/groups/extras.
- **`SelfSubjectRulesReview`:** lists rules the system can resolve for the current identity in a namespace.

`kubectl auth can-i` uses the API server's authorization review mechanism, so it **does not merely search text strings in local RBAC files**.

### 11.2. Example `SelfSubjectAccessReview` without modifying Pods

An illustrative review object:

```yaml
apiVersion: authorization.k8s.io/v1
kind: SelfSubjectAccessReview
spec:
  resourceAttributes:
    namespace: shop
    verb: get
    group: ""
    resource: pods
    name: order-api-abc123
```

This object **asks about permission to read the named Pod** without reading the Pod itself. The API server returns results in `status`, with fields like:

```yaml
# Response structure example only, not output from a specific cluster.
status:
  allowed: true
  denied: false
  reason: "..."
  evaluationError: ""
```

`reason` and `evaluationError` may be empty, and their meaning must be read from the live response. **Do not assume `allowed: true` is your server's actual result.**

### 11.3. Evaluated by request, not by a single Role

When receiving SelfSubjectAccessReview/SubjectAccessReview, the API server evaluates the request's permissions against configured authorizers; the result may reflect Role/ClusterRole bindings or additional authorization mechanisms.

This explains why:

- `can-i` checks the **authorization outcome** better than looking at a single Role.
- `can-i` still **does not reveal the entire origin of the permission**, unless the reason/message carries suitable info and the system permits it.
- A result true at time T can change when RoleBindings, group memberships, webhook policies, or cluster config change.

### 11.4. Permission to query about others is sensitive

Do not create a `SubjectAccessReview` for an arbitrary identity expecting the server to reveal someone else's permissions by default. That API is normally **protected by authorization**, and `impersonate` permissions are separately controlled.

Documentation/labs prefer **`SelfSubjectAccessReview`** or `can-i --as` via an authorized operator, rather than issuing ServiceAccount tokens for checking.

## 12. Safe lab: Pod-reading permissions of a ServiceAccount

**Goal:** verify Role/RoleBinding effect in a dedicated namespace without reading tokens, `exec`ing into others' Pods, or creating ClusterRoleBindings.

The exercise creates:

1. Namespace `rbac-can-i-lab`.
2. ServiceAccount `readonly-observer` with `automountServiceAccountToken: false`.
3. Role `pod-readonly` with only `get/list/watch pods`.
4. RoleBinding `bind-pod-readonly` assigning only that ServiceAccount in the lab namespace.
5. Positive/negative `can-i` commands, using impersonation **if the operator has permission**.
6. Optional addition of a `get pods/log` rule to see the difference between resource and subresource.

**Safety boundaries:** do not create Pods with elevated privileges, do not mint tokens, and do not assign `cluster-admin`. If lacking impersonate permission, perform the manifest/read-only steps and ask an authorized operator to verify; **never bypass RBAC**.

### 12.1. Check context and initial permissions

```bash
kubectl config current-context
kubectl cluster-info

# Check current identity's permissions without creating resources yet
kubectl auth can-i create namespaces
kubectl auth can-i create serviceaccounts -n default
kubectl auth can-i create roles.rbac.authorization.k8s.io -n default
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n default
```

The commands targeting `default` are **permission checks only** and do not modify `default`. If you lack permission to create a sandbox namespace, use a pre-assigned learning namespace and change the name across all examples. Do not request `cluster-admin` just to run the lab.

### 12.2. Create an owned namespace

```bash
kubectl create namespace rbac-can-i-lab

kubectl auth can-i create serviceaccounts -n rbac-can-i-lab
kubectl auth can-i create roles.rbac.authorization.k8s.io -n rbac-can-i-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n rbac-can-i-lab
kubectl auth can-i get rolebindings.rbac.authorization.k8s.io -n rbac-can-i-lab
```

**If the namespace name already exists and is not owned by you, do not overwrite Roles/RoleBindings there.** Pick a dedicated approved lab name or stop write steps.

### 12.3. Manifest `rbac-can-i-lab.yaml`

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: readonly-observer
  namespace: rbac-can-i-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-readonly
  namespace: rbac-can-i-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-readonly
  namespace: rbac-can-i-lab
subjects:
  - kind: ServiceAccount
    name: readonly-observer
    namespace: rbac-can-i-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-readonly
```

**Security explanation:**

- The Role has no permission to create/modify/delete Pods.
- The Role has no `pods/log`, `pods/exec`, `secrets`, or cluster-level resources.
- The RoleBinding does not use Group `system:authenticated` or a ClusterRoleBinding.
- The ServiceAccount does not auto-mount tokens; the lab **does not need to launch a Pod** to verify the RBAC rule.
- This is a **namespaced** object set adhering to least privilege.

### 12.4. Dry-run and apply

```bash
kubectl -n rbac-can-i-lab apply --dry-run=server \
  -f rbac-can-i-lab.yaml

kubectl -n rbac-can-i-lab apply -f rbac-can-i-lab.yaml

kubectl -n rbac-can-i-lab get serviceaccounts
kubectl -n rbac-can-i-lab get roles.rbac.authorization.k8s.io
kubectl -n rbac-can-i-lab get rolebindings.rbac.authorization.k8s.io
```

`--dry-run=server` checks admission/schema/authorization for the apply operation itself **without persisting the target objects** where supported by Kubernetes. However, if permissions disallow create/patch, dry-run can also be rejected. Do not exceed permissions to complete the lesson.

### 12.5. Verify ServiceAccount permissions via approved impersonation

**Only if you have permission to `impersonate` the test identity:**

```bash
kubectl auth can-i get pods -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

kubectl auth can-i list pods -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

kubectl auth can-i watch pods -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer
```

**Expected:** all three checks return `yes` once the RoleBinding has converged, the user is permitted to impersonate, and no other authorizer/policy blocks it.

**No Pod needs to exist in the namespace:** `can-i get pods` checks **permission**, not whether a specific Pod exists.

### 12.6. Verify permissions that must be denied

```bash
# No rule to read logs
kubectl auth can-i get pods/log -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# No rule to exec into containers
kubectl auth can-i create pods/exec -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# No rule to read Secrets
kubectl auth can-i get secrets -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# No rule to create Deployments
kubectl auth can-i create deployments.apps -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# No permission in another namespace
kubectl auth can-i list pods -n default \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

# No permission to read cluster-scoped resources
kubectl auth can-i get nodes \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer
```

**Expected:** `no` for the permissions above **if the ServiceAccount is not granted extra permissions by other bindings/policies in the cluster**.

If a command unexpectedly returns `yes`, **do not blindly delete ClusterRoleBindings**. Inspect bindings you are permitted to view and ask the platform team to check the ServiceAccount's ambient permissions. If it returns `Forbidden` because **impersonation is not permitted**, that means **the test cannot run under your current privileges**, not a `no` result for the ServiceAccount.

### 12.7. Optional part: add log-reading permission without opening exec

To illustrate independent subresource permissions, the owner of the Role in the lab namespace can **edit the lesson's `rbac-can-i-lab.yaml` file** per the source of truth, adding a **second rule**:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

This is a **Role.rules fragment** after modification, not a complete manifest.

```bash
kubectl -n rbac-can-i-lab apply --dry-run=server \
  -f rbac-can-i-lab.yaml
kubectl -n rbac-can-i-lab apply -f rbac-can-i-lab.yaml

kubectl auth can-i get pods/log -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer

kubectl auth can-i create pods/exec -n rbac-can-i-lab \
  --as=system:serviceaccount:rbac-can-i-lab:readonly-observer
```

**Expected:** `get pods/log` switches from `no` to `yes`, while `create pods/exec` stays `no`. That illustrates granting **minimal permissions on the exact subresource**.

When multiple authorizers/policies apply, results can differ; investigate the cause rather than assuming RBAC is the only mechanism.

### 12.8. Inspect RoleBinding instead of looking only at `yes`

```bash
kubectl -n rbac-can-i-lab get role pod-readonly -o yaml
kubectl -n rbac-can-i-lab get rolebinding bind-pod-readonly -o yaml
kubectl -n rbac-can-i-lab get serviceaccount readonly-observer -o yaml
```

Read three elements:

1. `Role.rules`: the permissions actually declared.
2. `RoleBinding.roleRef`: which Role is referenced, and where.
3. `RoleBinding.subjects`: whether the ServiceAccount identity name/namespace matches.

**Do not draw conclusions from `metadata.name` alone.** A Role named `admin` can have narrow rules, or a Role named `reader` might accidentally grant `get secrets`; always inspect the contents.

### 12.9. Clean up the exact namespace

```bash
kubectl -n rbac-can-i-lab delete -f rbac-can-i-lab.yaml \
  --ignore-not-found
```

Only delete the namespace if **created by you and confirmed to hold no one else's resources**:

```bash
kubectl delete namespace rbac-can-i-lab
```

If the Role manifest was edited, `kubectl delete -f` still deletes the same-named objects specified in the file. Never run `kubectl delete clusterrolebinding --all` or delete resources in other namespaces to clean up a lab.

## 13. `can-i yes` yet real operation still fails: analysis

### 13.1. Admission rejects after authorization

Example:

```text
kubectl auth can-i create pods -n shop → yes
kubectl apply -f privileged-pod.yaml → Forbidden by Pod Security Admission
```

No contradiction: authorization allows **create Pod**, while admission rejects the **specific Pod configuration**. The safe fix is updating the manifest to comply with policy, not granting another RoleBinding.

### 13.2. ResourceQuota or LimitRange

```text
can-i create persistentvolumeclaims -n shop → yes
PVC request 1Ti → Exceeded quota or storage class capacity
```

This is a quota/storage constraint rather than RBAC. Check quotas and provisioning errors instead of increasing API permissions.

### 13.3. Permitted yet the object does not exist

```text
can-i get pods --resource-name=missing-pod -n shop → yes
kubectl get pod missing-pod -n shop → NotFound
```

A `yes` result only means the server **will allow that type of request with those attributes** when authorization is evaluated. It **does not confirm the object exists**.

### 13.4. One `kubectl` command can emit multiple requests

For example, `kubectl describe pod` may need `get pod` plus extra requests to fetch Events or related data. Having `get pods` without `list events` can leave output incomplete or cause a secondary step to report an error.

Similarly, `kubectl rollout status` may need `get/list/watch` on the workload depending on client/version. **Read the error message stating exactly which verb/resource/subresource was denied**; do not attribute everything to a single `get`.

### 13.5. Permissions change between check and real request

A RoleBinding/ClusterRole can be updated after `can-i` returns `yes`. Identity/groups, webhook policies, or tokens can also change. This is a **time-of-check/time-of-use** gap.

`can-i` does not issue a "10-minute pass" to perform the operation. **Every real request is evaluated at the API server when it arrives.**

### 13.6. NetworkPolicy and API connectivity

A Pod with RBAC `get configmaps` whose egress NetworkPolicy blocks connections to the API server will fail to call the API. This differs from an authorization `403`. Check:

- DNS/API server endpoint and TLS.
- CNI/NetworkPolicy egress, Service NAT, and node/network firewalls.
- Whether the Pod has a valid token/credentials.
- RBAC on the real identity once the request reaches the server.

Do not use RoleBindings to fix TCP timeouts or use an allow-all NetworkPolicy to fix `403`.

## 14. Troubleshooting common `can-i` results

| Symptom | Possibility | Correct action |
| --- | --- | --- |
| `can-i get pods` returns `no` | Missing RoleBinding/ClusterRoleBinding or authorizer policy | Verify identity, namespace, RBAC rules/bindings |
| `can-i --as` reports `Forbidden` | Missing permission to impersonate target user/group | Have an authorized operator check; do not conclude target is denied |
| `can-i --list` shows incomplete warning | Authorizer could not fully resolve rules | Check individual specific requests; use audit/platform logs |
| `get pods=yes`, `get pods/log=no` | `pods/log` subresource not granted | Grant `get pods/log` when genuinely needed and approved |
| `list pods=no` yet `get pod=name=yes` | Rule only grants `get` or uses `resourceNames` | Check verb and field selector |
| `get configmap=name=yes`, namespace-wide list denied | `resourceNames` requires exact-name query | Use named `get` or `list` with matching field-selector |
| `get pods -n shop=yes`, `-n billing=no` | Binding exists only in `shop` | Create RoleBinding in the right namespace if request is approved |
| `get nodes=no` despite RoleBindings in many namespaces | Nodes are cluster-scoped | Grant ClusterRoleBinding only when legitimately needed |
| `create deployment=yes` yet `patch deployment=no` | `create`/`patch` are distinct verbs | Inspect actual API requests made by the pipeline |
| `update deployments/scale=no` yet `patch Deployment=yes` | `scale` subresource is granted separately | Choose permissions matching scale operations |
| `get secrets=no` yet Pod still reads credentials | Secret mounted via Pod created by the principal | Review Pod/SA creation permissions and admission, not just `get secret` |
| `can-i=yes` yet API returns `Forbidden` | Likely admission denial or different request attributes | Compare exact verb/resource/name/namespace and admission message |
| `can-i=yes` yet `NotFound` | Object does not exist | Verify name/namespace/GVK and object existence |
| `can-i=yes` yet Pod Pending | Scheduling/quota/PVC/taints | Read Events, Pod conditions, and node capacity |
| `can-i=no` despite just creating RoleBinding | Wrong subject namespace/name, wrong `roleRef`, propagation delay | Inspect binding and retry after convergence |
| `can-i=yes` despite seeing no RoleBinding | Another binding, group membership, ClusterRole, non-RBAC authorizer | Platform audit; inspect all permission sources |
| `kubectl get ...` returns 401 | Kubeconfig/token/issuer/audience/expiry | Check authentication; do not create `cluster-admin` binding |
| `kubectl get ...` times out | API server/network/proxy/DNS | Fix connectivity before examining RBAC |
| Automation fails after group change | Identity/group membership changed | Check authn source, impersonation groups, bindings |
| Pipeline has `create pods` yet blocked by PSA | Pod spec fails baseline/restricted | Fix workload manifest per policy |
| CI only needs one ConfigMap yet has `get secrets` | Overly broad Role or using `edit/admin` ClusterRole | Create minimal Role with `resourceNames` where suitable |

### 14.1. Runbook by priority order

**Step 1 — Identify the exact failed request**

Record: timestamp, identity/kubeconfig context or ServiceAccount, namespace, API group, resource/subresource, verb, resource name, error code, and message with sensitive data stripped.

```text
Diagnostic example:
identity: system:serviceaccount:shop:deploy-bot
verb: patch
resource: deployments
group: apps
namespace: shop
name: order-api
error: Forbidden
```

**Step 2 — Check the specific permission**

```bash
kubectl auth can-i patch deployments.apps \
  --resource-name=order-api -n shop
```

**Important:** this command checks the **current kubeconfig user** by default. To check `deploy-bot`, an operator must use impersonation with exact identity/groups and appropriate permissions, never substituting an admin account's result.

**Step 3 — Read the RBAC source of truth**

```bash
kubectl -n shop get rolebindings.rbac.authorization.k8s.io
kubectl -n shop get roles.rbac.authorization.k8s.io

# Only when permitted to observe at cluster level:
kubectl get clusterrolebindings.rbac.authorization.k8s.io
kubectl get clusterroles.rbac.authorization.k8s.io
```

Do not rely on **Role name** or a single binding. Check subjects, `roleRef`, rules, aggregation, group memberships, and other policies if present.

**Step 4 — Distinguish RBAC errors from non-authorization errors**

- `can-i=no`: locate the missing/denying permission source.
- `can-i=yes` yet API `Forbidden`: compare request attributes, admission/policies, and timing.
- `401`: authentication/token.
- Timeout/TLS: connectivity/trust.
- NotFound/Conflict/Invalid/quota: object, state, or schema.

**Step 5 — Fix narrowly and re-verify**

Fix the exact Role/RoleBinding, namespace, or Pod spec via GitOps; run positive and negative `can-i` checks after the change; verify the real task in staging. **Never use a `cluster-admin` ClusterRoleBinding as a default workaround.**

## 15. Designing RBAC and testing permissions with least privilege

### 15.1. Write a permission matrix before YAML

Suppose pipeline `shop/deploy-bot` only:

- Reads Deployment `order-api`.
- Patches Deployment `order-api` when releasing a version.
- Views Pods and rollout status for diagnostics.
- Must not read Secrets, exec into Pods, edit RoleBindings, create arbitrary Pods, or view other namespaces.

Proposed matrix:

| Action | Allowed? | Notes |
| --- | --- | --- |
| `get deployments.apps order-api` | Yes | Can restrict via `resourceNames` |
| `patch deployments.apps order-api` | Yes | Admission controls image/fields if needed |
| `get/list/watch pods` | Per pipeline need | Reads metadata; does not automatically grant logs |
| `get pods/log` | No by default | Needs approval if logs are sensitive |
| `create pods/exec` | No | Not part of normal CI deployment |
| `get secrets` | No | Not a permission needed by `deploy-bot` |
| `create rolebindings` | No | Prevents altering own permission policy |
| `patch deployments.apps -n billing` | No | Different namespace |
| `create namespaces` | No | Does not need cluster-scoped permissions |

To restrict patching a Deployment to a single name:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-api-deployer
  namespace: shop
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["order-api"]
    verbs: ["get", "patch"]
```

**Note:** `patch` on a Deployment can modify many fields of the object, not only the container image. If policy requires modifying only `spec.template.spec.containers[].image`, an **admission/GitOps policy** or dedicated API workflow is required. Standard RBAC does not restrict down to the image field.

### 15.2. Always write negative tests

A permission review checking only:

```bash
kubectl auth can-i patch deployments.apps -n shop
```

and getting `yes` is **not enough**. Also check:

```bash
kubectl auth can-i get secrets -n shop
kubectl auth can-i create pods/exec -n shop
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n shop
kubectl auth can-i patch deployments.apps -n billing
kubectl auth can-i get nodes
```

When testing a pipeline ServiceAccount's permissions, do so under an **approved** identity/impersonation, not the checklist author's admin account.

### 15.3. Check actual API behavior, not just command names

A GitOps tool might need `get`, `list`, `watch`, `patch`, and `create` for a resource set; `kubectl rollout status` may require `watch`; `kubectl logs` needs `pods/log`.

Permission design should be based on:

1. API operations used by the client.
2. Exact resource/subresource and scope.
3. Which resource names can be restricted via `resourceNames`.
4. Active admission checks and security policies.
5. Real tests in staging to catch missing or excessive permissions.

### 15.4. GitOps, auditing, and controlled permission changes

Roles/RoleBindings should be manifests with owners, reviews, version history, and rollback plans. A change to a ClusterRole/ClusterRoleBinding can affect **multiple namespaces**, especially when assigned to Groups or shared ServiceAccounts.

Best practices:

- Review diffs of **verbs, apiGroups, resources, resourceNames, nonResourceURLs**.
- Alert when wildcards `*`, `secrets`, `pods/exec`, `serviceaccounts/token`, `bind`, `escalate`, or `impersonate` appear.
- Preview the subject scope of bindings.
- Run positive/negative `can-i` tests when appropriate impersonation permission exists.
- Never store bearer tokens/secret kubeconfigs in CI artifacts.
- Monitor RBAC changes via audit logs and conduct periodic permission reviews.

## 16. Operational scenarios and reasoning

### 16.1. Scenario A — ServiceAccount can read Pods but cannot view logs

**Context:** Operator using `shop/health-observer` runs `kubectl get pods` successfully, yet `kubectl logs` reports Forbidden.

**Analysis:** The Role has `get/list pods` but lacks `get pods/log`. Do not grant `pods/exec` or `secrets` just to fix log reading.

**Verification steps:**

```bash
kubectl auth can-i get pods -n shop \
  --as=system:serviceaccount:shop:health-observer
kubectl auth can-i get pods/log -n shop \
  --as=system:serviceaccount:shop:health-observer
```

Run `--as` only with impersonate permission. After approval, add `get pods/log` in the right namespace if log policy permits.

### 16.2. Scenario B — CI has a Deployment-reading Role yet cannot modify replicas

**Context:** Pipeline `shop/release-bot` calls the `deployments/scale` API and receives 403 even though the Role has `patch deployments`.

**Analysis:** The `scale` subresource has a separate authorization rule. Check whether the client uses `get`, `update`, or `patch` on `deployments/scale`, then grant the exact verb/subresource needed.

**Do not** open cluster-wide `patch deployments` when the goal is only scaling one workload.

### 16.3. Scenario C — `can-i yes` yet Pod is rejected

**Context:** A developer has `create pods`, yet admission reports Pod Security `restricted` disallows mounting `hostPath`.

**Analysis:** RBAC allows creating the resource in terms of authorization, yet **the manifest violates admission**. Switch scratch storage to `emptyDir` or an appropriate PVC rather than changing RBAC permissions.

### 16.4. Scenario D — App cannot get Secrets yet still leaks Secrets

**Context:** A team lacks `get secrets` yet has permission to create arbitrary Pods in a namespace containing sensitive Secrets.

**Analysis:** The principal can use a Pod spec to mount resources permitted by Kubernetes policy, thereby indirectly accessing data. This is a flaw in **namespace/Pod-creation access control**, not a `can-i` bug.

**Remediation:** separate namespaces/tenants, restrict Pod creation/modification permissions, use admission to control ServiceAccount/Secret/volume usage, audit, and enforce least privilege.

### 16.5. Scenario E — `--as` returns Forbidden when checking an SA

**Context:** A developer tries to check `shop/deploy-bot`'s permissions using `kubectl auth can-i --as=...` and gets an impersonation error.

**Analysis:** The API server rejected **the impersonate action itself**, providing no valid authorization result for `deploy-bot`.

**Remediation:** ask an authorized operator to verify; do not mint tokens or grant broad impersonation to the whole team just to run a test.

### 16.6. Scenario F — RoleBindings in two namespaces yet listing all namespaces fails

**Context:** A user has `list pods` in `shop` and `billing`, yet `kubectl get pods -A` returns Forbidden.

**Analysis:** Two permitted namespaced API requests do not mean **one cluster-wide API request** is permitted. Only grant a ClusterRoleBinding if operationally required and approved, or have the client list each authorized namespace individually.

### 16.7. Scenario G — Permissions disappear after switching cluster context

**Context:** Someone runs `can-i get deployments` in cluster A and gets `yes`, then switches to cluster B and gets `no`.

**Analysis:** Identical username/ServiceAccount names do not guarantee identical RoleBindings, authorizers, group mappings, or kubeconfig credentials across clusters.

**Remediation:** always record context, namespace, identity, timestamp, and result when reporting permissions; never copy ClusterRoleBindings from cluster A to B without a security review.

## 17. Checklist and self-check questions

### 17.1. Checklist before concluding a principal "has permission"

1. **Confirm context and server:** is kubeconfig pointing to the right cluster?
2. **Confirm identity:** are current user, ServiceAccount, groups, and impersonation attributes accurate?
3. **Specify exact namespace:** namespaced resources differ from cluster-scoped ones; do not infer from another namespace.
4. **Confirm verb:** `get/list/watch/create/patch/update/delete/deletecollection` are not interchangeable.
5. **Confirm API group:** core group, `apps`, `batch`, `networking.k8s.io`, custom CRD.
6. **Confirm resource/subresource:** `pods` differs from `pods/log`, `pods/exec`, `deployments/scale`.
7. **Confirm resource name:** when using `resourceNames`, verify name and field selector.
8. **Do not read one Role and conclude:** check RoleBindings/ClusterRoleBindings and ClusterRole aggregation.
9. **Remember RBAC is additive:** no standard deny Role overrides another binding's allow.
10. **Remember non-RBAC authorizers:** `can-i` reflects the server decision; a permission source may lie outside a single binding.
11. **Check `--as` permissions properly:** an impersonate error is not a `no` result for the subject.
12. **Use `--list` for inventory:** watch for incomplete warnings; test critical individual actions.
13. **Do not confuse authorization and admission:** `can-i=yes` does not guarantee the manifest is accepted.
14. **Do not confuse authorization with object existence:** `yes` does not guarantee the object exists.
15. **Watch for indirect privilege:** Pod creation, exec, ServiceAccount tokens, and Secret/PVC mounts.
16. **Test positive and negative:** check required permissions and permissions that **must not exist**.
17. **Run tests in sandbox:** do not test destructive operations to check production RBAC.
18. **Manage permissions via GitOps:** owner, approval, diff, audit, and rollback.
19. **Inspect errors at the right layer:** 401 authn, 403 authorization/admission, timeout networking, Pending scheduler.
20. **Re-evaluate over time:** RoleBindings, groups, CSI/CRD aggregation, and webhooks can change.

### 17.2. Self-check questions

1. What question does `kubectl auth can-i` answer, and why does it not execute the target action?
2. How does authentication differ from authorization and admission?
3. Does a `Role` with rules but no `RoleBinding` grant permissions to a user?
4. Can a `RoleBinding` point to a `ClusterRole`? If so, do permissions open across every namespace?
5. How does `ClusterRoleBinding` differ from `RoleBinding` in scope?
6. Does RBAC have a priority deny rule to cancel permissions granted by another RoleBinding?
7. If a cluster uses multiple authorizers, why might reading RBAC YAML alone fail to explain every authorization outcome?
8. Are `get pods` and `list pods` the same?
9. Does `get pods` grant `get pods/log`?
10. Does `get pods/log` grant `create pods/exec`?
11. Which command checks permission to patch a Deployment in the `apps` API group?
12. Why does checking `get nodes` require no namespace?
13. Does a user with a RoleBinding in the `shop` namespace automatically get `list pods --all-namespaces`?
14. If a ServiceAccount has a RoleBinding for `get/list/watch pods`, what is expected for `can-i create deployments`?
15. Why can `can-i --as` report Forbidden without telling you anything about the target subject's permissions?
16. When impersonating a ServiceAccount, why must you be careful with groups?
17. Which review mechanism underpins `can-i --list`, and when might results be incomplete?
18. How does `resourceNames: ["public-settings"]` restrict `get`?
19. Why can `list configmaps` without a field selector be denied even if the Role allows `list` with `resourceNames`?
20. Can `resourceNames` be used as a pattern `order-*` to restrict Deployments by prefix?
21. Is there a contradiction if `can-i create pods=yes` yet the Pod is rejected by Pod Security Admission?
22. Does `can-i get pod --resource-name=ghost=yes` guarantee Pod `ghost` exists?
23. When `kubectl auth can-i get secrets=no`, why must Pod creation permissions still be controlled?
24. What risk does `create serviceaccounts/token` carry?
25. Why are `bind`, `escalate`, and `impersonate` sensitive permissions?
26. HPA needs to update `deployments/scale`; why might `patch deployments` not be enough?
27. Which API requests beyond `get pod` might a `kubectl describe pod` command need?
28. If `can-i=yes` at 10:00 yet a real request gets 403 at 10:05, what could have changed?
29. If `can-i=yes` yet the API request times out, should you inspect RBAC or networking first?
30. Why must permission test suites include both positive and negative assertions?

**Suggested answers:** (1) Queries the authorization decision for a specific request; it does not execute the action. (2) Authn proves identity, authz evaluates permissions, admission validates/mutates objects per policy. (3) No. (4) Yes, yet the RoleBinding grants only in its own namespace. (5) ClusterRoleBinding grants at cluster scope per rules. (6) No, RBAC adds allows together. (7) Node/Webhook/other authorizers can participate and order decides. (8) No, different verbs. (9) No, `pods/log` is a separate subresource. (10) No. (11) `kubectl auth can-i patch deployments.apps -n shop`, adding `--resource-name` when needed. (12) Node is a cluster-scoped resource. (13) No. (14) Normally `no` unless other permissions exist. (15) Caller lacks impersonate permission. (16) Group bindings can change outcomes; full identity simulation requires authorization. (17) SelfSubjectRulesReview; results may be incomplete with other authorizers. (18) Only the name `public-settings`. (19) Server requires a `metadata.name` field selector matching `resourceNames`. (20) No, RBAC uses exact resource names. (21) No; admission runs after authorization. (22) No, permission checking differs from existence checking. (23) Principals creating Pods can indirectly mount Secrets per policy. (24) Can mint bearer tokens representing the ServiceAccount. (25) They can grant/assign/act as privileged identities and lead to escalation if abused. (26) The `scale` subresource has a separate rule. (27) May need Event list/get or watch depending on command/client. (28) RBAC/group/policy changed, different token/identity, or mismatched request attributes. (29) Networking/API connectivity/TLS first. (30) To verify both that features have sufficient access and that unnecessary privileges are absent.

**Key takeaway:** **Effective permissions are the evaluation result of a specific request at the API server, not just lines inside one Role.** Use `kubectl auth can-i` with **exact identity, verb, API group, resource/subresource, namespace, and resource name**; use impersonation **only when authorized**. In RBAC, Roles/ClusterRoles assigned via bindings form a **union of allow permissions**, with no standard deny rule; other authorizers and admission can affect the final outcome. **`can-i=yes` does not mean the real operation is guaranteed to succeed**, and **`can-i --list` can be incomplete**. Verify both permitted and forbidden actions in a sandbox, control sensitive permissions such as `secrets`, `pods/exec`, `serviceaccounts/token`, `bind`, and `impersonate`, and govern RBAC through reviews, GitOps, and auditing.
