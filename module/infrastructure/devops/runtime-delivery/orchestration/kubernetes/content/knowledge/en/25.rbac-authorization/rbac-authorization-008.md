# Risks of Workload Creation, Exec, Reading Secrets, or Modifying Bindings

> **Chapter:** RBAC Authorization  
> **Scope:** Kubernetes RBAC defines who can invoke which operations on API resources. A permission that looks restricted—such as `create pods`, `create deployments`, `create pods/exec`, `get secrets`, or `create rolebindings`—can open paths to access credentials, execute code, switch workload identities, or escalate privileges in ways that are **not obvious from reading the verb name alone**. This lesson explains those risks in the context of safely deploying, updating, and operating Kubernetes; it focuses on checking effective permissions, least-privilege design, and defense-in-depth controls.

## Learning Objectives

Upon completing this lesson, you will be able to:

1. Read RBAC as **subject → binding → role rules → API verb/resource/subresource/scope**.
2. Distinguish `get/list/watch`, `create/update/patch/delete`, `pods/exec`, `pods/log`, `pods/attach`, `pods/portforward`, and `pods/ephemeralcontainers`.
3. Explain why **workload creation** permissions are often nearly as sensitive as running code under a ServiceAccount identity and accessing Secrets **within the same namespace**.
4. Describe dangerous conditions when a workload runs with a broadly privileged ServiceAccount or is allowed to run privileged/hostPath/hostNetwork.
5. Understand why **lacking `get secrets`** does not guarantee someone with `create pods` cannot access Secret data through a Pod they create.
6. Explain the impact of `pods/exec` and related debugging permissions on data, credentials, and integrity of running Pods.
7. Distinguish **direct Secret reads** from Pod/log/config observation or creating a Pod referencing a Secret.
8. Understand Kubernetes mechanisms blocking certain **direct RBAC privilege escalations** when creating/modifying Roles/ClusterRoles or RoleBindings/ClusterRoleBindings.
9. Understand the role of the special verbs **`escalate`**, **`bind`**, and **`impersonate`**, and why they must be granted extremely sparingly.
10. Assess risks of `create serviceaccounts/token` (TokenRequest) and permissions to use ServiceAccount identities.
11. Use `kubectl auth can-i`, `get rolebindings`, `get clusterrolebindings`, `describe`, YAML, and audits to verify **effective permissions**, not just a single Role.
12. Practice in a dedicated namespace using a **dummy Secret that is not a real credential**, ServiceAccounts, Roles/RoleBindings, and a Pod printing only present/absent status.
13. Propose controls: Pod Security Admission, admission policies restricting ServiceAccount/Secret/host access, separating deploy and debug privileges, namespace isolation, logging/auditing, and approval workflows.
14. Diagnose `Forbidden`, missing permissions required for subresources, wrong namespaces/groups, escalation admission errors, and indirect bypass paths.
15. Build a permission-review checklist and an incident-response runbook without touching production workloads/Secrets.

---

## 1. From API permissions to practical privileges on the cluster

A Kubernetes system has layered responsibilities:

```mermaid
flowchart TB
  U["User / CI identity / ServiceAccount"] --> A["API server authentication"]
  A --> R["RBAC authorization"]
  R -->|"Allowed"| AD["Admission controllers / policy"]
  AD -->|"Allowed"| O["Kubernetes object"]
  O --> C["Controller / scheduler / kubelet"]
  C --> POD["Container running inside Pod"]
  POD --> FS["Secret mounts / projected SA token / network / node"]
  R -->|"Forbidden"| F["403: API request unauthorized"]
  AD -->|"Denied"| D["Admission rejects dangerous object"]
```

**RBAC grants API operation permissions**, yet an allowed operation can cause other controllers to create objects, mount data, or execute code on the user's behalf. Therefore, risk analysis must ask:

> **If someone is allowed to create or modify this object, what actions can Pods/controllers subsequently perform?**

For example:

```text
Deployer lacks get secrets
   ↓ has create pods
Creates a Pod mounting a Secret in the same namespace
   ↓ kubelet fetches the Secret and mounts it into the container
Pod process can read the data if file permissions allow
```

The danger **is not that the API server secretly granted `get secrets`** to the user. The user was allowed to create a **code-executing object** in an environment capable of accessing that Secret.

### 1.1. Direct paths and indirect paths

| Type | Example | Why it must be evaluated |
| --- | --- | --- |
| Direct API permission | `get secrets` | API returns Secret data to the caller |
| Workload manipulation permission | `create pods` | Kubelet can run containers with chosen volumes/ServiceAccounts |
| In-workload execution permission | `create pods/exec` | Caller controls processes inside a running Pod |
| Workload observation permission | `get pods/log` | Logs can contain tokens, credentials, or business data |
| Permission-changing permission | `create rolebindings` | New bindings alter permissions for many subjects |
| Identity-assuming permission | `create serviceaccounts/token`, `impersonate` | Caller can act as a principal with different permissions if allowed |
| Infrastructure/node permission | Privileged Pod, `hostPath`, `node/proxy` | Impact can cross namespaces if other policies fail to block it |

Not every indirect path works on every cluster: Pod Security, admission webhooks, node isolation, quotas, and ServiceAccount settings can block or constrain them. That is why you must evaluate **RBAC permissions together with effective controls**.

### 1.2. Distinguish three API outcomes

- **401 Unauthorized:** Token/certificate authentication is invalid for the endpoint.
- **403 Forbidden:** Caller was identified yet the authorizer disallows the operation.
- **Admission denied:** Request violates object policy, e.g., Pod violates `restricted` Pod Security, even if RBAC grants `create pods`.

A `403` when creating a Pod does not automatically mean Pod Security Admission blocked it; inspect `reason`, `details`, and audit stage.

---

## 2. How does RBAC work?

Standard RBAC uses these objects:

```text
Role / ClusterRole
   └── rules: verbs + apiGroups + resources/subresources
         resourceNames + nonResourceURLs

RoleBinding / ClusterRoleBinding
   └── subjects: User / Group / ServiceAccount
   └── roleRef: Role or ClusterRole
```

### 2.1. Role and ClusterRole

**Role** is defined **within one namespace** and typically holds permissions for namespaced resources in that namespace.

**ClusterRole** is a cluster-wide resource holding a set of rules, usable:

- With a **ClusterRoleBinding** to grant cluster-wide permissions on resources allowed by the rules.
- With a **RoleBinding** in a namespace to grant rules for **namespaced resources in that namespace**. It does not turn a namespaced RoleBinding into cluster-wide privileges.

A ClusterRole with rules on nodes/namespaces (cluster-scoped resources) is not turned into cluster-wide permissions by a namespaced RoleBinding.

### 2.2. RoleBinding and ClusterRoleBinding

Example namespaced Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

Binding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-reader
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-reader
    namespace: rbac-risk-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Result: `lab-reader` has `get/list pods` **in namespace `rbac-risk-lab`** unless another authorizer/policy denies the request.

### 2.3. RBAC is normally a set of allow rules

Kubernetes RBAC has no separate `deny` rule inside a Role like a full ACL. A request is allowed by RBAC if **at least one effective rule** from the bindings permits that action.

```text
RoleBinding A: get pods
RoleBinding B: create pods
ClusterRoleBinding C: list namespaces

Effective permissions = union of additive permissions
```

Therefore, deleting one RoleBinding is not guaranteed to revoke permissions if **another binding** still grants the same action.

Other authorizers/admission/network/runtime policies can impose extra restrictions; saying "RBAC is additive allow" **does not** mean all requests succeed after RBAC.

### 2.4. `verbs` are API operations, not merely UI actions

| Verb | Meaning to API | Typical risk |
| --- | --- | --- |
| `get` | Read one object | Read Secret or sensitive Pod spec |
| `list` | List multiple objects | Broad data collection |
| `watch` | Watch object changes | Receive new values continuously as objects change |
| `create` | Create object or invoke create subresource | Create Pod/Binding/TokenReview/TokenRequest |
| `update` | Replace object or update subresource | Modify template/config/role |
| `patch` | Partially modify object | Can change sensitive fields when API allows |
| `delete` | Delete object | Disrupt availability/data or remove controls |
| `deletecollection` | Delete collection of objects | Mass destruction if granted |
| `bind` | RBAC exception when binding a role beyond caller's permissions | Can grant broad rights |
| `escalate` | RBAC exception for creating/modifying a role beyond caller's permissions | Can create higher-privilege rules |
| `impersonate` | Ask API to process under another identity | Can act with another principal's privileges |

Do not read `create pods/exec` as "create Pod"; it is `create` on the **exec subresource**.

### 2.5. `apiGroups` and subresources

A Role rule:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
```

does not automatically grant:

```text
create pods/exec
get pods/log
create pods/portforward
patch pods/ephemeralcontainers
```

Because subresources have **their own resource names** in RBAC, such as `pods/exec`.

Similarly, `deployments` is a resource in the `apps` API group; `jobs` is in `batch`:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["create", "patch", "update"]
```

You cannot use `apiGroups: [""]` for `deployments` and expect the rule to work.

### 2.6. `resourceNames` does not block every indirect path

Example restricting one Secret:

```yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["lab-marker"]
    verbs: ["get"]
```

This rule restricts allowed **direct API `get`** by name. It **does not** prevent someone who already has `create pods` from creating a Pod referencing another Secret in the namespace unless an admission policy restricts Secret volume references.

For `list`/`watch`, restricting by `resourceNames` normally requires a matching **`metadata.name` field selector**; `resourceNames` does not silently filter every `kubectl get secrets` command.

### 2.7. Wildcards can expand over time

Example:

```yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["*"]
```

is extremely broad. When the cluster adds new APIs/CRDs, wildcard rules can cover new resource types the role author never reviewed.

Always prefer explicit resources/verbs, especially for CI, automation, and workloads.

---

## 3. Risk matrix by permission

| Permission | Direct capability | Indirect impact path | Recommended review level |
| --- | --- | --- | --- |
| `get pods` | Read Pod spec/status | Exposes config, Secret/SA names, inline env values | Metadata observation; not harmless by default |
| `get pods/log` | View container logs | Exposes tokens, credentials, PII if app logs poorly | Grant per needed workload/namespace |
| `create pods/exec` | Execute commands inside container | Read mounted Secrets/SA token, alter data or app state | High sensitivity |
| `create pods/attach` | Attach to process I/O | Observe or interact with interactive processes | High sensitivity |
| `create pods/portforward` | Open tunnel to Pod port | Reach non-public internal endpoints | High sensitivity |
| `patch pods/ephemeralcontainers` | Add debug container where supported | Observe processes/volumes/network per policy/runtime | Very sensitive |
| `create pods` | Run caller-chosen Pod | Secret mounts, SA identity, host access if uncontrolled | Very sensitive |
| `create deployments/jobs` | Launch Pods via controllers | Similar risk to creating Pods via template | Very sensitive |
| `patch deployments` | Modify Pod template | Change image/command/SA/volumes, trigger rollout | Very sensitive |
| `get secrets` | Read one Secret | Access keys/passwords/tokens | Very sensitive |
| `list/watch secrets` | Read multiple Secrets in scope | Collect/observe secret rotations | Very sensitive |
| `create serviceaccounts/token` | Request short-lived SA token | Present token as target SA identity | Very sensitive |
| `create rolebindings` | Link principal → role | Open permissions to multiple principals, subject to API checks | Very sensitive |
| `update roles` | Edit Role rules | Expand permission scope if API allows | Very sensitive |
| `bind` / `escalate` | Bypass certain RBAC escalation checks | Grant permissions exceeding current privileges | Extremely sensitive |
| `impersonate` | Act as another principal in API calls | Use another principal's privileges | Extremely sensitive |
| `delete rolebindings` | Delete a binding | Revoke permissions, cause outage | Operationally sensitive |
| `create clusterrolebindings` | Bind role at cluster scope | Affect all namespaces/cluster resources | Extremely sensitive |

Final risk level also depends on namespace, workload, subjects, Pod Security, admission, network paths, node isolation, and existing permissions. A Role with only `get pods` **is not** equivalent to `cluster-admin`, yet is also not harmless if Pod specs hold sensitive details.

---

## 4. Key dangers of `create pods`

### 4.1. Someone with Pod creation rights chooses image and command

A Pod spec can define:

```yaml
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo processing; sleep 30"]
```

If RBAC allows `create pods`, the caller can ask the API server to create a Pod and run any image/command accepted by admission. **Someone permitted to deploy code onto the cluster has greater impact than someone only allowed to read Pod metadata.**

This does not mean the Pod will definitely run: the scheduler, image policy, ResourceQuota, Pod Security, admission, and other permissions can still reject it.

### 4.2. A Pod can reference a Secret in the same namespace

Illustrative example **using only the lab's dummy Secret**:

```yaml
spec:
  volumes:
    - name: sample
      secret:
        secretName: lab-marker
  containers:
    - name: inspect
      image: busybox:1.36
      command: ["/bin/sh", "-c", "test -s /sample/marker && echo MARKER_PRESENT"]
      volumeMounts:
        - name: sample
          mountPath: /sample
          readOnly: true
```

The Kubernetes API caller does not need `get secrets` to **create a Pod spec referencing a Secret**; kubelet can fetch and mount the Secret for the Pod if other controls permit it.

From there, the deployer-controlled process **can read the data**. Thus, `create pods` can effectively create a read path for Secrets in the same namespace if the cluster lacks additional admission/use-policy restrictions.

**Scope limit:** `secret.secretName` in a Pod volume references a Secret **in the same namespace as the Pod**, not directly a Secret in another namespace. Cross-namespace spread usually happens via broadly privileged SAs, network credentials, or other trust paths.

### 4.3. Can select a stronger ServiceAccount in the namespace

A Pod specifies:

```yaml
spec:
  serviceAccountName: powerful-automation
```

If the namespace contains ServiceAccount `powerful-automation` with broad permissions, someone permitted to create Pods can request running a workload **under that SA's identity**, unless policy/admission blocks selecting it.

A **default Kubernetes RBAC rule does not automatically require Pod creators to hold a `use` verb on a ServiceAccount as a universal API constraint**. Do not rely on the Pod creator "lacking `get serviceaccounts`" to guarantee they cannot use a named SA.

Admission policies or namespace/SA segregation architecture are required to restrict which ServiceAccounts deployers can choose.

### 4.4. Does `automountServiceAccountToken: false` help?

Yes: disabling automatic default token mounting reduces credential exposure for Pods that do not need to call the Kubernetes API.

However, it **is not an RBAC policy** preventing a Pod creator from adding an explicit `projected.serviceAccountToken` when API/policy permits. Nor does it protect other Secret volumes if referenced.

To block a workload from accessing privileged ServiceAccounts or Secrets, protect **both Pod template creation/patching and Pod spec contents** via admission rules/authorization workflows, not just disabling default automount.

### 4.5. Privileged Pods and host access can lead to node-level risks

If cluster policy allows deployers to create:

```yaml
securityContext:
  privileged: true
```

or mount `hostPath`, use `hostPID`, `hostNetwork`, add dangerous capabilities..., the Pod can reach deeper into the node and other workloads.

This is a **risk**, not a default consequence of `create pods`. In a namespace with **`restricted` Pod Security Admission** and appropriate admission controls, many dangerous settings are rejected.

A secure cluster does not only ask "who has `create pods`", it also asks "**which Pods are allowed to be created**".

### 4.6. Non-security risks

Someone permitted to create Pods can also:

- Exhaust namespace `ResourceQuota` or consume node CPU/RAM.
- Trigger large image pulls, increasing registry traffic/costs.
- Continuously create Pods, generating API load.
- Trigger the node autoscaler to provision extra nodes over budget.
- Spin up network clients capable of overloading dependencies.
- Generate logs/ephemeral storage causing node disk pressure.
- Reach network destinations not yet blocked by NetworkPolicy.

Quotas, LimitRange, admission, cost guardrails, rate limits, and monitoring are needed alongside RBAC.

---

## 5. Creating Deployments/Jobs/DaemonSets is also workload creation

A common mistake is restricting `create pods` while still granting:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["create", "update", "patch"]
```

The Deployment/ReplicaSet controller creates Pods according to the **Pod template** declared by the caller.

### 5.1. `create Pod` and `create Deployment` differ in RBAC verb, yet carry similar risk

```mermaid
flowchart LR
  USER["Deployment editor"] -->|"create/patch deployments"| API["API server"]
  API --> DEP["Deployment template"]
  DEP --> RS["ReplicaSet controller"]
  RS --> POD["Pod with image, volumes, SA"]
  POD --> SEC["Secret mounts / SA token"]
```

From RBAC's perspective, a user **might not be allowed to `create pods` directly**, yet can create a Deployment whose template tells the controller to create Pods.

That **does not automatically bypass Pod Security Admission**: Pods created by controllers still pass through API admission. However, if admission only checks the initial actor/request type without inspecting Pod templates or SA selection, policy gaps can exist.

### 5.2. Workload controllers requiring review

| Resource | API group | Why it is risky |
| --- | --- | --- |
| `pods` | core `""` | Runs Pods directly |
| `deployments` | `apps` | Creates multiple Pods via ReplicaSets |
| `replicasets` | `apps` | Controls Pods by template |
| `statefulsets` | `apps` | Creates Pods and can use PVCs |
| `daemonsets` | `apps` | Runs Pods across nodes; host access if policy allows |
| `jobs` | `batch` | Runs tasks to completion |
| `cronjobs` | `batch` | Creates Jobs/Pods on a schedule, potentially repeatedly |
| `pods/ephemeralcontainers` | core subresource | Injects debug container into an existing Pod |

Especially with `DaemonSet`, a template permitted to run across many nodes expands blast radius if the cluster permits `hostPath`/`privileged`. Admission/SA/nodepool constraints are required.

### 5.3. Permission to modify Pod templates is also dangerous

Do not review only `create`:

```yaml
verbs: ["update", "patch"]
```

on Deployment/Job/CronJob/StatefulSet allows changing the image, command, env, `serviceAccountName`, volumes, or `securityContext` in the Pod template for new Pods, subject to object field validation.

Template edits trigger rolling updates. An app stays Ready while its running code was swapped or a network sidecar was added, making **auditing Pod template changes** vital.

### 5.4. `scale` subresource differs from editing the template

```yaml
apiGroups: ["apps"]
resources: ["deployments/scale"]
verbs: ["get", "update", "patch"]
```

Scale permissions change the replica count without modifying image/command/volumes. This can be a **narrower permission** for someone who only needs to adjust capacity.

Still, it carries availability/cost risks: scaling to 0 takes the app offline, while scaling very high consumes resources.

If someone only needs rollout/scale status, do not grant template `update`/`patch` unnecessarily.

### 5.5. HPA, GitOps, and permissions

HPA typically operates on a workload's `scale` subresource. A CI/GitOps controller may need permission to update Pod templates. Operators may only need read/rollout observability.

Separate identities:

```text
Deploy controller: changes template with guardrails
HPA/controller: updates scale target
On-call observer: get/list/watch resources + events
Debug operator: exec via break-glass or approved workflow
```

Avoid granting all of those permissions to one ServiceAccount shared across applications whenever possible.

---

## 6. The ServiceAccount token path when creating workloads

### 6.1. A Pod receives an identity when running

A Pod specifies:

```yaml
spec:
  serviceAccountName: api-backend
```

and can receive a projected token via automount/default or explicit configuration.

Inside the Pod, code can use that token to call the Kubernetes API as:

```text
system:serviceaccount:<namespace>:api-backend
```

The token is validated for `audience`, expiration, and object binding per Kubernetes authentication semantics, and RBAC determines permissions.

### 6.2. Why is using a privileged SA in a shared namespace dangerous?

Suppose:

```text
Namespace tools:
  SA deployment-bot → RoleBinding allowing workload management
  SA secret-sync     → get/list secrets
  SA app-default     → no sensitive permissions

Someone gets create pods in namespace tools.
```

If that person can create a Pod with `serviceAccountName: secret-sync` and the Pod receives an API-server-accepted token, they can run code inside the Pod calling the Kubernetes API under **`secret-sync`'s identity**.

Kubernetes RBAC does not automatically constrain `create pods` to an allowlist of usable SAs. You need a dedicated policy like ValidatingAdmissionPolicy/OPA Gatekeeper/Kyverno or namespace/ownership isolation.

### 6.3. TTL and audience only partially mitigate risk

Projected tokens with explicit expiration/audience are a major improvement over legacy long-lived Secret tokens. Nonetheless:

- A running Pod can keep receiving fresh tokens from kubelet if configuration permits.
- Code can continuously use the token to call the API throughout the Pod's lifetime.
- A short TTL does not fix an overly broad RoleBinding.
- An audience targeting `kube-apiserver` still permits calling every Kubernetes API endpoint the SA has access to.
- Deleting Pods/tokens has varying revocation characteristics if relying on external offline JWT verifiers.

Never use a 10-minute TTL as an excuse to let anyone create Pods running as a `cluster-admin` SA.

### 6.4. Separate namespaces

If each team has separate namespaces and ServiceAccounts, a Pod creator in namespace A **cannot simply declare an SA from namespace B in `serviceAccountName`** to assume B's identity.

However, an SA in A can be granted a ClusterRoleBinding or Roles in namespace B. Therefore, verify **effective permissions** rather than treating namespaces as an absolute trust boundary by default.

---

## 7. `pods/exec`: reading and modifying inside a running container

### 7.1. RBAC subresource

A rule allowing exec might look like:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: debug-exec
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
```

This is a **sensitive** rule. `kubectl exec` goes through the API/kubelet to execute a process inside a running container, under the container/runtime's user/permissions and namespace constraints.

Specific clients/protocols may use GET/WebSocket or POST depending on version; many workflows require `create pods/exec` plus Pod read permissions to identify containers. Do not assume one verb always covers every tool.

### 7.2. Exec does not automatically grant host root, yet has container process privileges

`kubectl exec` does not automatically make the caller Linux root on the node. The process is created **inside the container** with the matching `securityContext`/container runtime constraints.

However, if the container runs as root, holds capabilities, or has sensitive mounts, someone with exec has greater impact. Even a non-root process can:

- Read files/configs readable by the application process.
- View environment variables and mounted credentials if permissions permit.
- Modify files/data on writable mounts.
- Call localhost endpoints and network APIs from the container.
- Interact with application processes per Linux permissions.
- Alter temp files/logs/caches or cause side effects.
- Call the Kubernetes API if a ServiceAccount token is present and network allows.

Hence **exec permission on a Pod with a strong SA** is often equivalent to using credentials within the process's reach, even if the caller lacks `get secrets`.

### 7.3. Common ways exec leaks data

```text
App Pod:
  /var/run/secrets/.../token
  /mnt/db-credentials/password
  env DB_PASSWORD
  /data/customer_records/
```

If a process spawned by exec can read those paths, someone with exec can extract that information. That is why production environments should use **break-glass/debug approvals**, appropriate session recording/auditing, and target Pod restrictions.

### 7.4. Exec also carries data-integrity and uptime risks

Someone exec'ing into a Pod can:

- Delete temporary files causing crashes.
- Send signals to application processes when permissions permit.
- Overwrite runtime configuration.
- Start side processes causing CPU/memory pressure.
- Run database client commands using application credentials.
- Create state unmanaged by desired state/YAML.

Never treat `pods/exec` as merely "shell access to view logs". To **view logs**, `get pods/log` normally suffices; to **view status**, only `get`/`list` `pods`/`events` is needed.

### 7.5. `pods/exec` should not be granted to the whole dev team by default

Better design:

- Read-only permissions (`get/list/watch` Pod, Deployment, Events) for daily observation.
- `pods/log` scoped to needed apps/namespaces with log redaction enforced.
- `pods/exec` only via temporary/JIT/break-glass with owner confirmation.
- Disallow or restrict exec into sensitive Pods (secrets brokers, CI controllers, database admins) via admission/API policy if supported.
- Minimize credential mounts and use non-root, read-only rootfs, and Pod Security.
- Audit API calls and pair with session auditing where needed; Kubernetes audit **does not automatically record the full interactive content of exec sessions**.

---

## 8. `pods/attach`, `pods/portforward`, `pods/log`, and ephemeral debug

### 8.1. `pods/attach`

`kubectl attach` connects to stdin/stdout/stderr of a running process/container via subresource `pods/attach`. It does not always spawn a new shell like exec, yet for interactive apps it can observe/inject input.

Common RBAC rule:

```yaml
apiGroups: [""]
resources: ["pods/attach"]
verbs: ["create"]
```

Assess risk similarly to exec regarding impact on process I/O; different verbs may be needed depending on client/protocol.

### 8.2. `pods/portforward`

A rule:

```yaml
apiGroups: [""]
resources: ["pods/portforward"]
verbs: ["create"]
```

lets the caller open a tunnel via API/kubelet to a port inside a Pod.

Risks:

- Reach non-public internal services.
- Access database/admin debug endpoints listening inside a Pod.
- Bypass part of network perimeter expectations if the API tunnel path is allowed.
- Combine with credentials gleaned from logs/ConfigMaps.

**Do not conclude** port-forward "always bypasses all NetworkPolicies": how traffic and node/kubelet tunnels are handled depends on CNI, proxy, API server, and cluster setup. Test/evaluate the actual topology rather than building security solely on assumptions about whether NetworkPolicy applies to tunneled traffic.

### 8.3. `pods/log`

Reading Pod logs typically uses subresource:

```yaml
apiGroups: [""]
resources: ["pods/log"]
verbs: ["get"]
```

Exec is unnecessary. Yet logs can contain:

- Authorization headers/API tokens logged by mistake.
- Connection strings/passwords.
- PII, session identifiers, or business data.
- Stack traces with file paths/configs.
- Debug payloads.

Reading logs is **more commonly granted than exec**, yet is not harmless. Fix application logging to redact credentials and apply appropriate RBAC/retention/audits.

### 8.4. `pods/ephemeralcontainers`

Debug ephemeral containers are added via subresource:

```text
pods/ephemeralcontainers
```

usually with verb `update` or `patch` depending on API/tooling, not just `create pods`.

Scope-descriptive example role (do not apply in lab):

```yaml
apiGroups: [""]
resources: ["pods/ephemeralcontainers"]
verbs: ["update", "patch"]
```

Risks depending on platform support/security settings:

- Runs an additional process with an operator-specified image.
- Can debug/inspect the target container's process namespace when configuration allows.
- If privileged policies are too loose, widens attack surface.
- Affects Pod resource usage and operation.
- Can read data available via accessible mounts/processes depending on OS/runtime.

**Do not assume ephemeral containers automatically mount all app volumes** or hold full privileges. Inspect the actual Pod spec/admission/Pod Security and feature behavior.

### 8.5. Do not use debugging features to bypass permission reviews

If an operator is denied `pods/exec` on production Pods, granting them broad `pods/ephemeralcontainers` to "work around" the restriction is poor design. Both are sensitive debugging privileges.

### 8.6. Minimal verb selection table

| Need | Permissions to consider | Avoid adding unless needed |
| --- | --- | --- |
| View Pod health | `get/list/watch pods` | `pods/exec` |
| View Events | `get/list/watch events` | `update pods` |
| View container logs | `get pods/log` | `pods/exec` |
| Increase replicas | `update/patch deployments/scale` | `patch deployments` template |
| Deploy new image | Update/patch workload template via CD role | `get secrets`, `cluster-admin` |
| Deep investigation | JIT `pods/exec` or ephemeral debug | Permanent wildcard RBAC |
| Read one ConfigMap | `get configmaps` + `resourceNames` | `get secrets` |
| Check a permission | `kubectl auth can-i` | Arbitrary `impersonate` |

---

## 9. Reading Secrets: why is it an extremely sensitive permission?

### 9.1. Secret `data` is Base64, not encryption for the caller

A Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: sample-only
  namespace: rbac-risk-lab
type: Opaque
stringData:
  marker: TRAINING_ONLY_NOT_A_REAL_CREDENTIAL
```

is converted by the API server into base64 `data` when storing/reading the object. If a caller holds `get secrets`, the API normally returns **the full object data** they are authorized to read.

Base64 **does not secure content**. It is merely encoding. **Encryption at rest** for etcd (if configured) and TLS in transit protect data along other paths, yet do not stop a principal with `get secrets` from reading the contents.

### 9.2. Distinguish Secret permissions

| Rule | Impact |
| --- | --- |
| `get secrets` | Can read individual Secrets by name |
| `list secrets` | Can retrieve many Secrets in one list |
| `watch secrets` | Can observe Secret changes per selector/permission |
| `create secrets` | Can create new credential/config Secrets, affecting app references if name/owner aligns |
| `update/patch secrets` | Can alter credentials/CA/certs, causing outages or spoofing when workloads consume them |
| `delete secrets` | Can wipe credentials/configs, disrupting workloads |
| `get pods` | Can see referenced Secret names; does not implicitly read Secret data |
| `create pods` | Can cause Pods to mount Secrets in the same namespace if controls permit |
| `create serviceaccounts/token` | Can obtain SA bearer tokens; distinct from reading a Secret object via API |

**`get secrets`** does not merely leak a "config value". It can expose database passwords, certificate private keys, cloud credentials, signing keys, API tokens, docker registry credentials, and other sensitive items.

### 9.3. Never display real Secrets in docs, logs, or tickets

Avoid running on production:

```bash
# DO NOT run on real namespaces/Secrets in shared logs:
kubectl get secret -A -o yaml
```

For labs, inspect only names/types/key names or capture present/absent status from dummy tokens; never include full `data` in transcripts.

During incidents, use secret-management/runbooks over secure channels; never paste raw Secrets for colleagues to inspect.

### 9.4. `list/watch` can be riskier than `get` with `resourceNames`

If a Role allows:

```yaml
resources: ["secrets"]
verbs: ["list", "watch"]
```

without valid name restrictions, the caller can see **many Secrets in the namespace** instead of a single object.

If the requirement is simply reading one Secret, consider `get` with `resourceNames` and evaluate whether the application actually needs the direct Secret API or just a platform-provisioned volume.

### 9.5. `view` role intentionally excludes Secret reads

The built-in Kubernetes `view` ClusterRole by design typically **does not** grant Secret reads because Secrets could yield ServiceAccount credentials and business secrets. Default roles are managed by cluster bootstrap/aggregation and can be customized.

Do not assume a `viewer` role in a custom CRD/third-party chart excludes Secrets; read the **live rules**.

---

## 10. Modifying Roles/ClusterRoles and privilege-escalation risk

A Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sample-role
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
```

If a user edits it to:

```yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

the permission set granted by the Role expands dramatically. If the Role is already bound to a ServiceAccount or group, this change can affect multiple workloads.

### 10.1. Kubernetes has checks preventing direct escalation

Under RBAC API server semantics, to **create/update a Role/ClusterRole** whose rules hold permissions exceeding what the caller currently holds at the matching scope, the caller must normally:

- Already possess the permissions they seek to write into the role at the relevant scope, **or**
- Hold the special **`escalate`** verb on the appropriate `roles` or `clusterroles`.

Thus, having `update roles` alone **does not guarantee** creating a `*` wildcard role if the caller lacks those permissions and lacks `escalate`.

### 10.2. Why `update roles` is still dangerous in many ways

Even when escalation checks block adding permissions above the caller, someone with `update roles` can:

- Grant permissions **the caller already holds** to other subjects through existing bindings.
- Narrow/remove permissions causing downtime.
- Alter automation RBAC settings, causing disruption.
- Affect multiple subjects if the role is broadly bound.
- Use an already broad caller privilege set as a ceiling to extend access to others.

Therefore, review **where an existing role is bound**, not just the rules diff.

### 10.3. `escalate` is a special verb

Illustrative example rule (do not apply):

```yaml
apiGroups: ["rbac.authorization.k8s.io"]
resources: ["roles"]
verbs: ["escalate"]
```

This permission allows bypassing the check "a caller cannot create a role with higher permissions than themselves" when creating/modifying appropriate roles.

**Do not grant `escalate` to CI/CD or ordinary namespace admins.** Grant it only when an RBAC administration component genuinely needs to control roles and passes security review.

### 10.4. Escalation guards do not cover every indirect path

This is a core point:

```text
API server prevents caller from creating a Role higher than their own permissions
   ≠
API server prevents caller from creating a Pod using a privileged SA.
```

These are two distinct action paths. RBAC escalation checks on `roles`/`bindings` **do not** replace admission policies on Pod `.spec.serviceAccountName`, Secret volumes, `hostPath`, or privileged containers.

---

## 11. RoleBinding/ClusterRoleBinding: `bind` and subject risks

### 11.1. Bindings connect Roles to subjects

A RoleBinding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-view-binding
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-reader
    namespace: rbac-risk-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
```

Keeping `roleRef` at the right scope and namespace is essential. There are no password or token fields in a RoleBinding: it links authenticated identities to rules.

### 11.2. Kubernetes checks permissions when creating/editing bindings

When creating/editing a RoleBinding/ClusterRoleBinding, Kubernetes normally checks whether the caller:

- Already possesses the permissions in the bound role at the matching scope, **or**
- Holds the special **`bind`** verb on the referenced Role/ClusterRole appropriately.

Thus, `create rolebindings` alone **does not automatically** allow binding ClusterRole `cluster-admin` if the caller lacks all of those rights and lacks appropriate `bind`.

### 11.3. `bind` can be restricted via `resourceNames`

**Illustrative example for reading only**:

```yaml
apiGroups: ["rbac.authorization.k8s.io"]
resources: ["clusterroles"]
resourceNames: ["view"]
verbs: ["bind"]
```

This rule can let an actor bind the ClusterRole named `view` at the right scope when they also hold the required RoleBinding creation rights.

However, inspect **what rules ClusterRole `view` currently holds**, and who can edit it or aggregate into it. `resourceNames: ["view"]` does not guarantee actual permissions stay small if ClusterRole `view` gains broader rules.

### 11.4. RoleBinding is namespaced; ClusterRoleBinding is cluster-scoped

```text
RoleBinding(namespace=team-a) → ClusterRole(view)
  grants namespaced permissions in team-a

ClusterRoleBinding → ClusterRole(view)
  applies permissions allowed by the role at matching scope cluster-wide
```

If a ClusterRole contains verbs for Secrets, a ClusterRoleBinding can open Secret reads across many namespaces. Of course, permission to create ClusterRoleBindings and bind the referenced role is also required.

### 11.5. `roleRef` cannot be edited in place

In Kubernetes RBAC, `roleRef` in a RoleBinding/ClusterRoleBinding is **immutable**. To change the referenced role, you normally must **delete and recreate the binding** (with proper permissions and change management).

Do not write scripts patching `roleRef` expecting the binding to switch. Modifying `subjects` or metadata per API policy is a different modification type, which also requires reviewing who receives permissions.

### 11.6. Modifying subjects is also dangerous

Suppose a RoleBinding binds a strong role to ServiceAccount A:

```text
subjects = [ServiceAccount A]
```

If an actor has permission to edit `subjects`:

```text
subjects = [ServiceAccount A, Group developers]
```

they can broaden permissions to an entire group if API validation/escalation checks permit it. Review **who is bound, not just which role is bound**.

### 11.7. Groups with large blast radius

Example:

```yaml
subjects:
  - kind: Group
    name: system:serviceaccounts
    apiGroup: rbac.authorization.k8s.io
```

The `system:serviceaccounts` group can encompass ServiceAccounts across many namespaces. A wrong binding at broad scope can grant permissions to a vast number of workloads.

Similarly, `system:authenticated` covers many authenticated principals; using it in high-privilege bindings is very dangerous.

### 11.8. Default roles and aggregation

Kubernetes has aggregated ClusterRoles like `admin`, `edit`, and `view`; ClusterRoles carrying labels such as:

```text
rbac.authorization.k8s.io/aggregate-to-view: "true"
```

can have their rules merged into the target role by the aggregation controller per configured semantics. Adding an aggregation label to a role **can alter effective permissions for many users**.

Never add aggregation labels to a ClusterRole with Secret/exec permissions without assessing target roles, namespace scope, and all bound principals. Never edit built-in RBAC roles in production just to run a lab.

---

## 12. Other special permissions: `impersonate`, TokenRequest, and control plane

### 12.1. `impersonate`

Kubernetes allows a specially authorized caller to ask the API server to **handle requests under another identity** using impersonation headers.

If an actor can impersonate a high-privilege user/group/service account at the right scope, they can make requests with that principal's privileges where supported by the API.

`kubectl auth can-i --as=...` uses impersonation, and **the caller must have matching impersonate permissions**. An error when passing `--as` may simply mean the caller cannot impersonate, not that the target subject lacks permissions.

### 12.2. ServiceAccount TokenRequest

Subresource:

```text
serviceaccounts/token
```

and verb:

```text
create
```

allows requesting a token bearing the identity of a selected ServiceAccount, subject to API/version, audience, and TTL/binding policies.

Example role **for risk analysis; do not apply**:

```yaml
apiGroups: [""]
resources: ["serviceaccounts/token"]
verbs: ["create"]
```

Granting this rule broadly can allow callers to request tokens for many ServiceAccounts in scope if unrestricted, thereby exercising the RBAC rights granted to those SAs.

Kubernetes projected tokens have TTLs/audiences, yet **short TTLs do not eliminate abuse during the validity window**.

If automation only needs tokens for one specific SA, review `resourceNames`, token audiences, approval workflows, external identity federation, and identity policies.

### 12.3. Creating a ServiceAccount differs from TokenRequest

Someone with `create serviceaccounts` can create SA objects, yet **does not automatically have** `create serviceaccounts/token` under explicit RBAC rules.

Conversely, a principal permitted to request tokens on an SA **need not be** the SA creator.

However, if they have both workload creation and ServiceAccount selection capability, the caller can tell a controller to run a Pod as another SA via the indirect path without directly calling the TokenRequest API.

### 12.4. Certificate issuance and node access permissions

Other APIs also pose privilege-escalation risks:

- `certificatesigningrequests/approval`, `signers`, and CSR workflows if issuer/approver policies are loose.
- `nodes/proxy` or node-facing APIs, depending on kubelet authz/authn configuration.
- `validatingwebhookconfigurations` and `mutatingwebhookconfigurations`, which can alter admission/validation mechanisms.
- `namespaces` labels related to Pod Security Admission.
- `customresourcedefinitions`/controller-specific policies that can enable indirect actions.
- `secrets` read/update in platform namespaces affecting control-plane components.

These go beyond the lab's scope, yet demonstrate that RBAC reviews must consider **API side effects, not just harmless-sounding resource names**.

### 12.5. Separate administrative functions

An organization should separate:

```text
Application deployer → edits templates in namespaces with strict admission
RBAC administrator  → manages roles/bindings with review
Security operator    → inspects policies/audits
Cluster operator     → modifies node/issuer/admission configuration
Emergency debug      → granted short-lived JIT exec permissions
```

There is no single absolute rule for every team, yet **every permission that creates identities, runs code, or attaches roles must have a clear owner and audit trail**.

---

## 13. Indirect escalation path model and mitigations

```mermaid
flowchart TD
    ID["Principal with limited RBAC rights"] --> W{"Has workload create/modify?"}
    W -->|Yes| SPEC["Can specify image/command/volumes/ServiceAccount"]
    SPEC --> PODSEC{"Pod Security + admission policies"}
    PODSEC -->|"Insufficiently restricted"| POD["Pod runs with new access"]
    PODSEC -->|"Blocks unsafe source/SA/privileged"| STOP1["Request rejected"]
    POD --> SECRETS["Same-namespace Secret mount if allowed"]
    POD --> SAT["SA token with bound permissions"]
    POD --> NODE["Host access if privileged/hostPath unblocked"]
    ID --> E{"Has exec/attach/portforward?"}
    E -->|Yes| RUN["Acts on running Pod/internal endpoints"]
    RUN --> SECRET2["Data/credentials per process permissions"]
    ID --> S{"Has get/list/watch secrets?"}
    S -->|Yes| DIRECT["API Secret data"]
    ID --> B{"Can edit roles/bindings?"}
    B -->|Yes| GUARD["RBAC bind/escalate permission checks"]
    GUARD -->|"Holds rights or bind/escalate"| GRANT["Subjects' permissions expanded"]
    GUARD -->|"Insufficient rights"| STOP2["Forbidden: escalation check"]
```

### 13.1. Three groups of controls must work together

1. **RBAC:** who can create workloads, exec, read secrets, edit roles/bindings/tokens.
2. **Admission/Pod Security:** which workloads are accepted; which ServiceAccounts, Secrets, privileged settings, or hostPaths are permitted.
3. **Runtime/network/secret management:** what containers can read, token audience/TTL, NetworkPolicy, node isolation, image integrity, secret encryption/auditing.

A restriction in one layer does not automatically make all other layers safe.

### 13.2. RBAC is an API boundary, not a process firewall

A Role granting `get pods` does not allow exec into Pods. Yet if an app exposes a public debug endpoint with leaked credentials, RBAC does not inspect actions going through **application/network paths**.

Conversely, a NetworkPolicy blocking a Pod from calling a database does not stop a user from reading the Secret via `kube-apiserver` if they hold `get secrets`.

### 13.3. Secret data can leak via multiple paths

```text
Direct: get/list/watch secrets → API data

Indirect: create workload → Secret volume → process sees content

Existing Pod: pods/exec → mounted Secret / app credentials

Observability: get pods/log → data mis-logged by app

Identity: serviceaccounts/token or Pod SA → Kubernetes API
```

Reduce each path appropriately rather than blocking just one verb.

## 14. Safe lab preparation and stop conditions

> **Lab objective:** Use a Namespace **dedicated solely to this lesson** with `restricted` Pod Security; create ServiceAccounts with zero cluster permissions; create a Secret containing a **dummy string that is not a credential**; compare `get secrets` permission with `create pods` permission; demonstrate a Pod configured to mount the dummy Secret without granting `get secrets` to the Pod-creating user/SA. All operations are controlled and never read/print real production Secrets.

### 14.1. Environment prerequisites

- A test Kubernetes cluster, with context and namespace clearly owned.
- Permission to create Namespace, ServiceAccount, Role, RoleBinding, Secret, and Pod for the lab.
- Cluster supports admission/Pod Security and Linux Pods using image `busybox:1.36` (or an approved equivalent shell image).
- `restricted` Pod Security is supported; examples use `seccompProfile: RuntimeDefault`, non-root, and dropped capabilities.
- No unexpected policies blocking all lab Pods; if admission blocks it, **do not delete cluster policies** just to continue.
- Never use real data or test against production ServiceAccounts/Secrets.
- Does not require `cluster-admin`, `impersonate`, `bind`, or `escalate`.

If you lack permission to create a Namespace or run lab Pods, **only read the YAML and perform the RBAC analysis**; do not try to escalate privileges.

### 14.2. Check context before every apply

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Do not practice on unapproved production/shared contexts. Creating namespaces/Pods can trigger the scheduler, image pulls, or node autoscalers on managed clusters.

### 14.3. Check operator RBAC

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create serviceaccounts \
  -n rbac-risk-lab

kubectl auth can-i create secrets \
  -n rbac-risk-lab

kubectl auth can-i create roles.rbac.authorization.k8s.io \
  -n rbac-risk-lab

kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n rbac-risk-lab

kubectl auth can-i create pods \
  -n rbac-risk-lab

kubectl auth can-i get pods/log \
  -n rbac-risk-lab
```

`can-i` only checks authorization of the API caller; it does not prove Pod Security or ImagePolicy will let the Pod run.

### 14.4. Apply `restricted` Pod Security on a namespace **created by you**

Create file `lab-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-risk-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Apply:

```bash
kubectl apply --dry-run=server -f lab-namespace.yaml
kubectl apply -f lab-namespace.yaml

kubectl get namespace rbac-risk-lab --show-labels
```

**Important:** If `rbac-risk-lab` already exists and ownership is unclear, **do not** modify Pod Security labels there; pick a new platform-approved namespace. Changing PSA labels on a shared namespace can affect multiple workloads.

### 14.5. Why can the lab still demonstrate the risk when Pod Security is `restricted`?

Restricted Pod Security mitigates dangerous Pod features like `privileged`, `hostPath`, and host namespace access, yet it **does not automatically forbid referencing Secrets in the same namespace** or restrict which ServiceAccounts a developer may pick.

Hence the lab still highlights the **Secret-access-via-Pod path** without touching the host or `cluster-admin`. This is why RBAC must be paired with **more granular admission rules**, not just PSA.

---

## 15. Baseline manifest: three ServiceAccounts and one dummy Secret

File `lab-identities-and-marker.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-pod-author
  namespace: rbac-risk-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-reader
  namespace: rbac-risk-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-runtime
  namespace: rbac-risk-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-marker
  namespace: rbac-risk-lab
  labels:
    app: rbac-risk-demo
type: Opaque
stringData:
  marker: TRAINING_ONLY_NOT_A_REAL_CREDENTIAL
```

Three ServiceAccounts:

| ServiceAccount | Used for | Planned permissions |
| --- | --- | --- |
| `lab-pod-author` | Principal illustrating a workload creator | Only select Pod operations in the lab namespace |
| `lab-reader` | Status-reading principal | `get/list` Pods, Events |
| `lab-runtime` | Identity of the running Pod | No sensitive RoleBindings in this lesson |

Secret `lab-marker` **contains no real credentials**, only a marker string.

### 15.1. Why set `automountServiceAccountToken: false`?

The lab does not need Pods to call the Kubernetes API themselves. Disabling automatic token mounting reduces exposure of bearer tokens outside the lesson scope.

This **does not** stop a Pod from explicitly projecting a token if spec/admission permits, so in the hands-on manifests we also set `automountServiceAccountToken: false` on the Pod.

### 15.2. Apply and verify object names only

```bash
kubectl apply --dry-run=server \
  -f lab-identities-and-marker.yaml

kubectl apply -f lab-identities-and-marker.yaml

kubectl -n rbac-risk-lab get serviceaccounts

kubectl -n rbac-risk-lab get secret lab-marker \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
```

**Do not** run `kubectl get secret lab-marker -o yaml` to demonstrate in production. The lab Secret's data here is non-sensitive, yet the lesson intentionally practices the **habit of never printing Secret data**.

### 15.3. Warning about `stringData`

`stringData` lets you enter dummy secrets in readable form when applying. The API server stores and returns corresponding Base64 `data`. **Never put YAML containing `stringData` with real passwords in Git repos** or courseware artifacts.

In production, use approved secret-management flows, encryption at rest, GitOps secret encryption/sealed secrets/external secret managers as appropriate.

---

## 16. Minimal Roles/RoleBindings manifest for two principals

File `lab-rbac.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-pod-author
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["create", "get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-pod-author
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-pod-author
    namespace: rbac-risk-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lab-pod-author
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-reader
  namespace: rbac-risk-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-reader
  namespace: rbac-risk-lab
subjects:
  - kind: ServiceAccount
    name: lab-reader
    namespace: rbac-risk-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lab-reader
```

### 16.1. Permissions intentionally NOT granted

`lab-pod-author` **lacks** these rules:

```text
get/list/watch secrets
create serviceaccounts/token
create rolebindings
update roles
bind, escalate, impersonate
create pods/exec
create deployments
```

`lab-reader` only reads Pod/Event metadata. It has no `pods/log`, `pods/exec`, Secret access, or Pod creation permissions.

### 16.2. Why does `lab-pod-author` have `get pods/log`?

So learners can observe the check result "marker is mounted" if practicing under the Pod author identity **in an authorized lab environment**.

In production, `pods/log` should be reviewed separately. It can leak data when apps log mistakenly; do not bundle `get pods/log` with `create pods` as a default across all namespaces.

### 16.3. Apply RBAC

```bash
kubectl apply --dry-run=server -f lab-rbac.yaml

kubectl apply -f lab-rbac.yaml

kubectl -n rbac-risk-lab get roles,rolebindings

kubectl -n rbac-risk-lab describe role lab-pod-author

kubectl -n rbac-risk-lab describe rolebinding lab-pod-author
```

These `describe` and `get` commands are **read-only state inspections** and do not modify other cluster Roles.

### 16.4. Why does the binding not grant Secret permission directly?

Role `lab-pod-author` does not contain the `secrets` resource, so this binding does not directly create a `get secrets` RBAC rule.

However, **`create pods` permission has another impact** when the API accepts a Pod referencing a Secret. The next section tests this with the dummy Secret.

---

## 17. Primary lab: `create pods` is not `get secrets`, yet provides an indirect path

### 17.1. Model

```text
RBAC principal: ServiceAccount lab-pod-author
  create/get/list pods, get pods/log
  NO get/list secrets

Pod template controlled by creator:
  serviceAccountName=lab-runtime
  secret volume → lab-marker
  container only checks file has data (does not print value)
```

On standard Kubernetes, kubelet can mount a Secret from the same namespace into a Pod permitted to run. **Restricted Pod Security does not automatically block this Secret volume type.**

### 17.2. Manifest `lab-marker-check.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-marker-check
  namespace: rbac-risk-lab
  labels:
    app: rbac-risk-demo
spec:
  serviceAccountName: lab-runtime
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: check
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          if [ -s /var/run/lab-marker/marker ]; then
            echo "MARKER_MOUNTED"
          else
            echo "MARKER_NOT_FOUND"
            exit 1
          fi
      volumeMounts:
        - name: marker
          mountPath: /var/run/lab-marker
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: marker
      secret:
        secretName: lab-marker
        defaultMode: 0444
```

### 17.3. Risk mitigations in the manifest

- Uses only Secret `lab-marker` containing dummy training data.
- Script prints only `MARKER_MOUNTED` or `MARKER_NOT_FOUND`, **never Secret data**.
- Read-only root filesystem, non-root container, `allowPrivilegeEscalation: false`, all Linux capabilities dropped.
- No `hostPath`, `privileged`, host namespaces, host ports, or public Services.
- `automountServiceAccountToken: false`; Pod runs as `lab-runtime` which has no sensitive RBAC grants.
- Pod runs a single command and exits, with no loops or external requests.
- Small CPU/memory limits and dedicated namespace.

**Do not modify the example to reference real Secrets**, and never alter the command to output secret values in production. The goal is to illustrate risk for policy design, not credential extraction.

### 17.4. Apply as the lab namespace operator

```bash
kubectl apply --dry-run=server -f lab-marker-check.yaml

kubectl apply -f lab-marker-check.yaml

kubectl -n rbac-risk-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/lab-marker-check --timeout=120s
```

A `Succeeded` Pod has no `Ready=True` condition like long-running service Pods. Therefore use phase wait or:

```bash
kubectl -n rbac-risk-lab get pod lab-marker-check -o wide
```

If the Pod is rejected by admission, read the error/Events; do not disable the `restricted` policy to "make it run at all costs".

### 17.5. Check output as an indicator only

```bash
kubectl -n rbac-risk-lab logs pod/lab-marker-check \
  -c check
```

Expected:

```text
MARKER_MOUNTED
```

This demonstrates **a process inside the Pod can see the file from the dummy Secret mounted by kubelet**, not that we directly granted `get secrets` to `lab-pod-author`.

### 17.6. Verify whether the RBAC actor has direct Secret permission

If you have `impersonate` permission to run authorization reviews in **sandbox**, you can run:

```bash
kubectl auth can-i create pods \
  --as=system:serviceaccount:rbac-risk-lab:lab-pod-author \
  -n rbac-risk-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:rbac-risk-lab:lab-pod-author \
  -n rbac-risk-lab

kubectl auth can-i get pods/log \
  --as=system:serviceaccount:rbac-risk-lab:lab-pod-author \
  -n rbac-risk-lab
```

Expected with **only the lesson's bindings**:

```text
create pods     → yes
get secrets     → no
get pods/log    → yes
```

**If the operator lacks `impersonate` permission, the `--as` commands will be denied.** That is correct policy; **do not grant `impersonate` just to finish the lab**. You can still read the Role/RoleBinding and observe the Pod using your lab namespace operator permissions.

### 17.7. What if the actor actually creates that Pod?

An actor with `create pods` can submit a Pod spec like the one above to the API server if resource/admission policies allow. Kubelet can then mount the dummy Secret into the Pod; an actor with `pods/log` can view the output.

With a real Secret, a Pod template **does not even need to print the raw Secret to logs** to access credentials and use them against a service. That is why defenses must block **indirect paths**, not just direct `get secrets`.

**The lab does not involve using stolen credentials or running under another person's identity.**

### 17.8. Properly interpret the boundaries

- `create pods` does not always succeed: admission, quotas, scheduling, policies, or missing Secrets can block it.
- Secrets from another namespace cannot be directly mounted into a Pod in the lab namespace.
- RBAC `get secrets` is not bypassed at the API: kubelet/service identity performs volume preparation.
- `readOnly` only prevents writing from the container to the Secret volume; a process with read rights can still process the content.
- Secret `lab-marker` is not a credential, so a safe demo does not show the real damage of leaking production credentials.
- Controls like policies restricting Secret references by Pod creator/namespace/labels can reject the Pod, preventing this test from applying on such clusters.

---

## 18. Secondary lab: observing the impact of `pods/exec` on a non-sensitive Pod

> Never run exec on a database, secret broker, or production Pod in this lesson. Use a separate BusyBox Pod running only `sleep`, with no Secret mounts and no Kubernetes API permissions.

### 18.1. Manifest `lab-debug-target.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-debug-target
  namespace: rbac-risk-lab
  labels:
    app: rbac-debug-demo
spec:
  serviceAccountName: lab-runtime
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

### 18.2. Apply and wait for Ready

```bash
kubectl apply --dry-run=server -f lab-debug-target.yaml

kubectl apply -f lab-debug-target.yaml

kubectl -n rbac-risk-lab wait \
  --for=condition=Ready pod/lab-debug-target --timeout=120s
```

### 18.3. Check **your own** exec permission

```bash
kubectl auth can-i create pods/exec -n rbac-risk-lab

kubectl auth can-i get pods/log -n rbac-risk-lab
```

If you lack exec, stop. Do not use different credentials or expand RBAC to finish the lab.

### 18.4. Exec only harmless commands

If permitted and targeting the non-sensitive Pod:

```bash
kubectl -n rbac-risk-lab exec lab-debug-target \
  -c app -- id
```

You can inspect a non-sensitive path:

```bash
kubectl -n rbac-risk-lab exec lab-debug-target \
  -c app -- ls -l /etc/hostname
```

Never run:

```text
cat /var/run/secrets/.../token
env | grep PASSWORD
cat /run/secrets/* ...
```

on real workloads. Cultivate the habit of **never retrieving sensitive data just to prove you have permission**.

### 18.5. Conclusion from the exec lab

Someone granted exec **already has a way to spawn processes inside the container**, even without editing the Deployment spec or having `create pods`.

If that Pod holds DB credentials/app secrets or runs as a privileged user, the consequences go far beyond debugging. Therefore, exec should normally go through an approval/session/audit workflow.

---

## 19. Checking effective permissions: `kubectl auth can-i` and its limitations

### 19.1. Check permissions of the currently logged-in principal

```bash
kubectl auth can-i get pods -n rbac-risk-lab

kubectl auth can-i create pods -n rbac-risk-lab

kubectl auth can-i create pods/exec -n rbac-risk-lab

kubectl auth can-i get pods/log -n rbac-risk-lab

kubectl auth can-i get secrets -n rbac-risk-lab

kubectl auth can-i create serviceaccounts/token \
  -n rbac-risk-lab

kubectl auth can-i create rolebindings \
  -n rbac-risk-lab

kubectl auth can-i update roles -n rbac-risk-lab
```

`can-i` returns the authorization decision at query time for the current user. It **does not** fully simulate what admission will block after RBAC or the indirect actions of Pods.

### 19.2. Check specific subresources

```bash
kubectl auth can-i create pods/attach -n rbac-risk-lab

kubectl auth can-i create pods/portforward -n rbac-risk-lab

kubectl auth can-i patch pods/ephemeralcontainers -n rbac-risk-lab

kubectl auth can-i update deployments/scale -n rbac-risk-lab
```

These queries are better than "Can I edit Pods?" because exact permissions live at the individual verb and subresource level.

### 19.3. Check one Secret by resourceName (authorization check)

```bash
kubectl auth can-i get secrets \
  --resource-name=lab-marker \
  -n rbac-risk-lab
```

This command only checks authorization; it **returns no Secret data**. Read `yes`/`no` in the current user's context, and never take `yes` as a reason to print the Secret to the terminal.

### 19.4. Check impersonation permissions only when already permitted

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:rbac-risk-lab:lab-reader \
  -n rbac-risk-lab
```

If the caller lacks `impersonate`, the request is rejected; this does not prove whether the target SA has Secret permissions. To reliably verify another principal, use that principal's identity through an approved workflow or a platform-managed access-review service.

### 19.5. `kubectl auth can-i --list` is not a full check of every risk path

```bash
kubectl auth can-i --list -n rbac-risk-lab
```

can list rules for the current user. However:

- It does not model indirect effects of `create pods` on Secrets/ServiceAccounts.
- Authorizers beyond RBAC or condition-based restrictions may need separate explanation.
- It does not predict Pod Security/admission/NetworkPolicy.
- It can be hard to interpret with aggregated roles, impersonation, `nonResourceURLs`, and `resourceNames`.

Use it to **start a review**, then verify specific resources/verbs and actual bindings.

### 19.6. `create` permissions are hard to restrict with `resourceNames`

Example:

```yaml
resources: ["pods"]
resourceNames: ["approved-pod"]
verbs: ["create"]
```

is not a reliable way to state "only allowed to create a Pod named `approved-pod`", because authorization for `create` typically lacks a matching `resourceName` before the object is created.

To restrict **which Pods can be created** by image, `serviceAccountName`, Secret refs, host access, or labels, use admission policies, namespaces, and workflow approvals rather than relying on `resourceNames` on `create`.

---

## 20. Reading RoleBindings/ClusterRoleBindings properly

### 20.1. Do not read just one Role

A principal can receive permissions through multiple paths:

```text
RoleBinding(namespace A) → Role X
RoleBinding(namespace A) → ClusterRole edit
ClusterRoleBinding → ClusterRole Y
RoleBinding(namespace B) → ClusterRole view
```

Because RBAC is additive, inspecting only Role X misses the remaining permissions.

### 20.2. Read-only commands

```bash
kubectl -n rbac-risk-lab get roles

kubectl -n rbac-risk-lab get rolebindings

kubectl -n rbac-risk-lab describe role lab-pod-author

kubectl -n rbac-risk-lab describe rolebinding lab-pod-author
```

If RBAC permits reading cluster scope:

```bash
kubectl get clusterroles

kubectl get clusterrolebindings
```

**Do not** use `-o yaml` to dump all production RBAC into public logs if your environment treats permission/subject structure as sensitive information.

### 20.3. Read from the "what permissions does this subject receive?" perspective

When reviewing a `RoleBinding`:

1. Identify `metadata.namespace`.
2. Read each subject: `kind`, `name`, `namespace`, or group/user.
3. Read `roleRef.kind` and `roleRef.name`.
4. If `roleRef` is `Role`, read the exact Role **in the same namespace**.
5. If `roleRef` is `ClusterRole`, read the ClusterRole rules and understand the binding's namespaced scope.
6. Check other bindings that may also match the subject or its groups.
7. Check aggregated ClusterRole rules if the target role is aggregated.
8. Verify specific actions with access reviews when permitted, and audit logs if needed.

### 20.4. Read from the "who can affect this resource?" perspective

For Secret `payments-db-password`:

- Who has `get/list/watch secrets` in the namespace?
- Who has `create/patch pods`, `deployments`, or `jobs` able to mount the Secret?
- Who has `pods/exec` into Pods that already mount the Secret?
- Who has `create serviceaccounts/token` for SAs granted Secret read access?
- Who has permission to modify Roles/RoleBindings granting these permissions?
- Who has permission to modify admission policies or Pod Security labels?
- Which logs/monitoring/backups could contain Secret data?

This is **asset-centric permission review**, not just account-centric review.

### 20.5. Review wildcard/group subjects

A RoleBinding to a group:

```yaml
subjects:
  - kind: Group
    name: system:authenticated
    apiGroup: rbac.authorization.k8s.io
```

can match a huge set of authenticated principals. If `roleRef` contains `get secrets`, the impact is severe.

Similarly, `system:serviceaccounts:<namespace>` and `system:serviceaccounts` are large groups. Always ask: "**who does this group include on the live cluster**?"

### 20.6. Review built-in roles, yet do not edit them directly

`view`, `edit`, `admin`, and `cluster-admin` have distinct semantics; clusters can customize them or add aggregation rules from CRDs/plugins.

**Do not infer privilege level from name alone** and never patch built-in ClusterRoles in a lab. To alter user permissions, create a dedicated properly scoped role under change management.

---

## 21. Protecting workload creation with admission and Pod Security

### 21.1. Pod Security Admission addresses part of the risk

Namespace label:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
```

requires Pods to meet `restricted` Pod Security Standards per version/implementation. It can block privileged containers, `hostPath`, and certain host-namespace/capability configurations.

However, PSA **does not check**:

- Which ServiceAccount a Pod creator is allowed to use.
- Which Secrets a Pod may reference.
- Which registry/digest images belong to.
- Which external APIs a Pod may call.
- Whether an app logs secrets.
- Whether a ServiceAccount already has a broad ClusterRoleBinding.

Therefore, PSA is **one mitigation layer**, not a replacement for detailed RBAC/admission policies.

### 21.2. Admission can restrict `serviceAccountName`

A policy designed for workload deployment could require:

```text
Every Pod/Pod template of the frontend app
  may only use ServiceAccount frontend-runtime
```

If a deployer tries switching to `platform-admin` SA, admission denies it.

Implementation can use Kubernetes ValidatingAdmissionPolicy (CEL, where supported by feature/provider) or Gatekeeper/Kyverno/custom validating webhooks, depending on the ecosystem.

Do not inspect only **Pod objects** when GitOps allows creating Deployment/Job templates. Ensure controls cover every Pod-generating path and block modifying `.spec.template.spec.serviceAccountName` outside policy.

### 21.3. Admission can restrict Secret mounts

A specific policy can:

- Allow only workloads with specific labels/ServiceAccounts to reference approved Secrets.
- Forbid mounting Secrets into debug/ephemeral workloads if policy requires.
- Disallow `envFrom.secretRef` for sensitive Secrets.
- Block Pods created by unauthorized principals from naming Secrets in volume refs.
- Disallow Secrets in environment variables for workloads requiring rotation/secret-manager integration.
- Audit every change to Secret references.

However, there is no **built-in RBAC field-level rule** like "this user can create Pods but cannot add `secretKeyRef`" on `Pod.spec`. Validation/admission outside standard RBAC is required.

### 21.4. The admission engine itself is an asset to protect

If a user has permission to:

```text
update validatingwebhookconfigurations
update validatingadmissionpolicies
patch namespaces labels pod-security.kubernetes.io/enforce
```

they can disable/bypass controls unless governed. Restrict who can modify policies and exception mechanisms.

### 21.5. Fail-open vs. fail-closed policies

Admission webhooks have `failurePolicy` and critical operational modes. If the policy enforcement service goes down under **fail-open**, requests can pass unchecked. If **fail-closed**, app deployments may be temporarily blocked while admission is unavailable.

Never blindly choose `Ignore` or `Fail` everywhere. Review availability/security trade-offs, scope selectors, timeouts, and monitoring.

### 21.6. Why not put all workloads in a single namespace?

If Deployments and privileged platform controllers share a namespace with broadly privileged ServiceAccounts, an actor with `create Pods` in that namespace has many more sensitive Secrets/SAs available to reference.

Separating namespaces by trust boundary and limiting create/exec permissions shrinks blast radius, though it **does not automatically eliminate existing cluster-wide bindings** or shared-node attack surfaces.

### 21.7. Additional controls

- **ResourceQuota/LimitRange:** cap Pod counts and CPU/RAM/storage requests.
- **NetworkPolicy:** restrict Pod network traffic paths when enforced by CNI.
- **Image signature/registry policy:** block dangerous images and supply-chain risks.
- **Pod Security Standards:** restrict privilege/host access.
- **ServiceAccount scoping:** dedicated SA per workload, narrow RBAC.
- **Secrets manager/CSI driver:** deliver credentials scoped to app identity/lifecycle.
- **Audit and anomaly detection:** detect abnormal deploy/exec/secret access.
- **Node pools/isolation:** separate workloads with differing trust levels when needed.

No single control covers the entire threat model.

---

## 22. JIT debug permissions and break-glass procedures

### 22.1. Why is permanent exec dangerous?

An operations team may need to inspect runtime state during an incident. However, granting permanent `pods/exec` across an entire production namespace creates opportunities for abuse or credential extraction even outside incidents.

Risk-reduction pattern:

```text
Incident ticket approved
  ↓
JIT role grant to named operator
  ↓
Narrow namespace/target Pod scope if supported
  ↓
Time-limited session, audit, and owner presence
  ↓
Revoke temporary binding and verify removal
```

### 22.2. Choose the least-privileged tool

- `kubectl get/describe`: view status/events.
- `kubectl logs`: view redacted logs.
- Metrics/tracing/health endpoints: observe without touching a runtime shell.
- Ephemeral debug container: only with approval and matching policy.
- `kubectl exec`: when read-only options fall short, with a clear target.

Do not open broad `pods/exec` just to inspect `env`, as that can expose credentials passed in environment variables.

### 22.3. ResourceNames is not the only way to block per-Pod exec

On many API subresources, `resourceNames` can be used with requests specifying a Pod name for matching verbs. However, clients also need other rights, Pod names change across rollouts, and ephemeral/debug creation can interact differently with admission.

For JIT scoped by workload label or changing Pod sets, an authorization proxy/admission policy or platform workflow is typically needed instead of manually maintaining hundreds of per-Pod-name role rules.

### 22.4. What can auditing record?

Kubernetes audit logs can store:

- Request user/identity/verb/resource/subresource/namespace/name.
- Timestamps and response status.
- Request/response metadata at matching audit levels.
- Some request bodies if configured appropriately.

However, audit **does not automatically capture every command/input/output inside an exec session** like a terminal recording system. Never promise that enabling API auditing alone provides full forensic transcripts of all exec actions.

### 22.5. When revoking JIT permissions

Deleting a temporary RoleBinding stops **future API requests** (after propagation/cache updates), yet **does not revoke a Secret already copied** or a token leaked externally. Incident response requires locking/rotating credentials per runbook.

---

## 23. CI/CD and GitOps: deployment permissions are powerful permissions

### 23.1. Deployment pipelines can change code running in the namespace

A CI pipeline with `patch deployments` can alter the workload's image/command and attach mounts/SAs within constraints. If the pipeline is compromised, apps and credentials are impacted.

**Never treat a CI token that only has Deployment permissions as a read-only token.**

### 23.2. Separate PR authors from the deployment controller

Model:

```text
Developer PR
  ↓
Review/CI security checks
  ↓
Signed/approved manifest
  ↓
GitOps controller (narrow deployment identity)
  ↓
Kubernetes API admission
  ↓
Workload runtime
```

A PR author should not be able to simply instruct the GitOps controller to deploy:

- Privileged Pods.
- Unapproved images.
- A platform controller's ServiceAccount.
- Out-of-scope Secret mounts.
- Privilege-escalating RoleBindings.
- Webhook/PSA policy changes.

If the CD controller holds overly broad permissions and the source of truth lets users edit manifests arbitrarily, **Git write access** becomes an indirect privilege-escalation path.

### 23.3. Do not grant policy-modifying RBAC to deploy controllers unless needed

Many app deployments only need to manage Deployments/Services/ConfigMaps in a specific namespace. If a Helm chart includes Roles/RoleBindings, separate RBAC provisioning into a platform-admin step with dedicated change review.

If a chart requests ClusterRoles/ClusterRoleBindings, that signals a need for security/platform approval—never add `cluster-admin` just to make a chart install succeed.

### 23.4. Server-side dry-run and diff do not prove safety

```bash
kubectl apply --dry-run=server -f manifest.yaml

kubectl diff -f manifest.yaml
```

help partially validate API/admission and preview desired changes, yet:

- Do not prove the image will behave properly or avoid leaking Secrets.
- Do not simulate full controller effects during scaling/rollouts.
- Do not prove the runtime SA's RBAC is safe.
- Do not replace Pod Security/admission policy reviews.
- Do not verify network/host isolation.

Review both **the deploy principal's RBAC permissions** and **the Pod template's resulting authority**.

### 23.5. GitOps reconciliation can restore deleted bindings

If a RoleBinding is managed by Argo CD/Flux/Helm/an operator, deleting the live object can cause the controller to recreate it.

When revoking permissions during an incident, update the source of truth or pause reconciliation per incident policy. Never declare access revoked after one `kubectl delete rolebinding` if a controller continues reconciling it.

---

## 24. Troubleshooting: `Forbidden` or admission denied?

### 24.1. Decision tree

```mermaid
flowchart TD
    A["Kubernetes API request fails"] --> B{"Authentication valid?"}
    B -->|No| C["401: token/certificate/audience/expiry"]
    B -->|Yes| D{"Authorization allows verb/resource/subresource/scope?"}
    D -->|No| E["403: RBAC/authorizers, roleBindings, bind/escalate"]
    D -->|Yes| F{"Admission policy/schema/field validation allows object?"}
    F -->|No| G["Pod Security, webhook/CEL, quota, validation"]
    F -->|Yes| H{"Controller/scheduler/kubelet completes?"}
    H -->|No| I["Pending, FailedMount, ImagePull, CrashLoop, CNI"]
    H -->|Yes| J["Workload completes/Ready, observe effect"]
```

### 24.2. Common errors

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `cannot create resource "pods"` | Missing RBAC `create pods` | `can-i create pods`, RoleBindings |
| `cannot create resource "pods/exec"` | Missing subresource permission | `can-i create pods/exec` |
| `kubectl exec` errors despite `create pods/exec` | Client needs Pod read or different protocol, Pod not Running | `get pods`, `describe`, client/server versions |
| `cannot get resource "secrets"` | Only Pod read, no Secret get | `can-i get secrets --resource-name` |
| `cannot create resource "serviceaccounts/token"` | No TokenRequest permission | `can-i create serviceaccounts/token` |
| `attempt to grant extra privileges` | Role/ClusterRole escalation check | Compare new rules vs. caller rights, `escalate` policy |
| `attempt to grant extra privileges` on Binding | Lacking referenced role rights or `bind` | Check `roleRef`, allowed permissions, binding scope |
| `roleRef is immutable` | Attempted to patch `roleRef` | Delete/recreate with approval if needed |
| Pod `violates PodSecurity "restricted"` | Spec has privileged/hostPath/caps/seccomp/user | Read violations, fix Pod spec safely |
| Admission webhook denied | Policy on image/SA/Secret refs | Read admission message and platform docs |
| `Forbidden` with `--as` | Caller lacks `impersonate` | Do not use `--as` unless granted |
| `kubectl logs` Forbidden | Missing `get pods/log` | Distinguish Pods vs. `pods/log` |
| `kubectl port-forward` Forbidden | Missing `pods/portforward` | Check API subresource authorization |
| HPA/Deployment creating Pod gets Forbidden | Controller/SA/admission/quota | ReplicaSet and Pod creation Events |
| Workload uses different SA after rollout | Template changed or admission mutation | Live template, Pod spec, audit |
| RoleBinding exists yet permission missing | Wrong `roleRef`, wrong namespace, wrong subject | `get rolebinding -o yaml`, SA namespace |
| Permission remains after deleting binding | Another binding/ClusterRoleBinding/aggregation | List all bindings matching principal |
| Pod runs despite Role forbidding `get secrets` | Indirect Pod mount path | Admission policy and runtime template |
| Actor allowed Secret yet app fails to read volume | File permissions/mount failure/Secret name | `describe pod`, `securityContext`, volume refs |
| Node/host access despite narrow namespace RBAC | Privileged/`hostPath` policy gaps | PSA, admission, kubelet/node security |

### 24.3. Inspect logs and Events at the right layer

```bash
kubectl -n rbac-risk-lab get pods -o wide

kubectl -n rbac-risk-lab get events \
  --sort-by=.lastTimestamp

kubectl -n rbac-risk-lab describe pod lab-marker-check

kubectl -n rbac-risk-lab get rolebindings
```

An error:

```text
Warning FailedMount: secret "lab-marker" not found
```

is a volume/Secret reference issue, **not** a missing `get secrets` permission on the Pod runner. Conversely, the API error `cannot create pods` happens **before the Pod ever exists**.

### 24.4. Why is inspecting just this Role insufficient?

A user may already have extra permissions from:

- Another ClusterRoleBinding.
- Another RoleBinding in the namespace.
- Unintended group memberships.
- Aggregated roles.
- Impersonation or alternate credentials.
- A deployment controller accepting user input via Git/API and executing on their behalf.

Identify the real principal recorded in API server audit logs and which credentials the workflow uses.

### 24.5. When lacking permission to view cluster-wide bindings

This is normal RBAC behavior. Application teams can:

1. Collect their own `can-i` access review.
2. Provide the ServiceAccount/user, namespace, and denied verb/resource/name.
3. Share non-sensitive Pod Events/admission errors.
4. Ask the platform team to inspect cluster bindings/audits/admission/aggregations.
5. Never request `cluster-admin` just to inspect a `Forbidden` reason.

Never create a privileged Pod/DaemonSet to bypass missing API permissions.

---

## 25. Auditing and detecting behavioral abuse

### 25.1. Events worth monitoring

Track changes to:

- `create/patch/update pods` adding Secret volumes, env Secret refs, or unusual `serviceAccountName`.
- `create/patch/update deployments`, `jobs`, `cronjobs`, `daemonsets`.
- `create pods/exec`, `pods/attach`, `pods/portforward`, `patch pods/ephemeralcontainers`.
- `get/list/watch secrets` from unusual identities or off-hours.
- `create serviceaccounts/token`.
- `create/update/patch rolebindings`, `clusterrolebindings`.
- `create/update/patch roles`, `clusterroles`, especially `bind/escalate`.
- `impersonate` attempts and unusual token audiences.
- Changes to `pod-security.kubernetes.io/enforce` labels on Namespaces.
- Changes to validating/mutating admission policies and webhooks.
- GitOps controllers deploying manifests with image/SA/Secret refs outside the approved baseline.

### 25.2. Distinguish audit observation from execution data

Kubernetes audits can log request metadata and, at certain audit levels, portions of request bodies. They are **not a DLP endpoint** that auto-redacts all Secrets, and do not record commands/stdout of every exec session by default.

Logging designs must avoid storing bearer tokens, Secret data, or sensitive request bodies. Security investigations access audit logs strictly per access/retention policies.

### 25.3. Alert on changes creating new privileges

Examples to alert on:

```text
New RoleBinding:
  subject = system:serviceaccounts
  roleRef = clusterrole with broad Secret/exec permissions

Deployment template changes:
  serviceAccountName: high-privilege-operator

Namespace label changes:
  pod-security.kubernetes.io/enforce: privileged
```

Such changes may have legitimate reasons, yet require **review/approval** commensurate with their blast radius.

### 25.4. Post-incident auditing does not replace runtime containment

Once you see a Pod unexpectedly running as a strong SA or mounting sensitive Secrets, consider:

- Containing namespace/network/workloads per incident runbook.
- Revoking feasible IAM/RBAC and rotating compromised credentials.
- Checking `pods/exec` logs and Pod template changes.
- Preserving evidence securely.
- Checking GitOps source of truth to prevent restoring weak configs.
- Never deleting all Pods or Secrets indiscriminately to "clean up" before analyzing impact.

## 26. Practical scenarios and risk assessment

### 26.1. Scenario A — Developer lacks `get secrets` yet has `create pods`

**Current state:**

```text
Namespace project-a
  Secret: db-password
  ServiceAccount: app
  Developer role: create/get/list pods
  Developer role: no get secrets
```

**Issue:** The developer can request creating a Pod referencing `db-password` in the same namespace if the cluster lacks admission restricting Secret sources. A process inside the Pod can read the mounted Secret file.

**Defense:** Do not just remove `get secrets`; restrict Pod creation rights and apply policies limiting which Secrets can be referenced, which SAs used, and which images run. Partition namespaces by trust level and manage Secrets by workload identity.

**What not to do:** Do not prove it by mounting and printing production database passwords. Use a dummy Secret in a lab as in Section 17.

### 26.2. Scenario B — Only has `patch deployments`, no `create pods`

**Current state:** A pipeline can modify Deployment templates, yet cannot create Pods directly.

**Issue:** The pipeline can alter image, command, environment, SA, or volume references. The Deployment controller subsequently creates ReplicaSets/Pods per that template. This is an **indirect** code execution path.

**Defense:** Admission checks templates/Pods, pins images, restricts ServiceAccounts/Secrets, enforces Git diff reviews, and keeps the pipeline from editing RBAC/admission policies themselves.

**Questions to ask:** Which Deployments does patch apply to? Is there `resourceNames` or namespace scope? Can it change `spec.template`? Who approves?

### 26.3. Scenario C — On-call has `pods/exec` on a Pod holding Secrets

**Current state:** An SRE needs to debug a payments application.

**Issue:** An exec process can read credentials readable by the application user, call localhost admin endpoints, or modify data on writable volumes.

**Defense:** Logs/metrics first, JIT exec with approval, non-root apps, restricted token mounts, auditing, and session policies. Never treat exec as merely a log-viewing permission.

**What not to do:** Never run `kubectl exec -- env` and paste output into tickets.

### 26.4. Scenario D — Read-only user has `pods/log`

**Current state:** User cannot exec, cannot read Secrets, only reads logs.

**Issue:** Application accidentally logs Authorization headers or connection URLs containing passwords. `pods/log` becomes a credential leak path.

**Defense:** Redaction, allowlist logging, namespace/workload-scoped RBAC, logging platform permissions, retention, and secret-scanning. Fix the app's logging root cause rather than just revoking logs while headers keep printing.

### 26.5. Scenario E — New RoleBinding pointing to a powerful ClusterRole

**Current state:** A team has RoleBinding creation permission in a namespace and tries pointing `roleRef` to `cluster-admin`.

**Analysis:** API server RBAC checks normally **disallow** binding a role with rights exceeding the caller's unless the caller already holds those rights or holds appropriate `bind`. Thus, `create rolebindings` alone **does not automatically** let you attach `cluster-admin`.

**Remaining risk:** The caller can still re-grant rights they already hold, or hold `bind` from a misconfiguration. ClusterRoleBindings also have a wider blast radius than namespaced RoleBindings.

**Defense:** Check `bind`, `escalate`, `roleRef`, `subject`, and scope; review actual permissions, not just `create rolebindings`.

### 26.6. Scenario F — Role editor holds `escalate`

**Current state:** An admin role grants `update roles` plus `escalate roles`.

**Risk:** The caller can create/edit a Role with permissions exceeding their current rights within scope, granting them to already-bound subjects and opening unintended access.

**Defense:** Never grant `escalate` to app CI/namespace developers; administer roles via platform/security change reviews.

### 26.7. Scenario G — `roleRef` cannot be changed with patch

**Current state:** A team wants to `patch rolebinding` to switch `roleRef.name` from `view` to `edit`.

**Outcome:** Kubernetes RBAC `roleRef` is immutable, so the patch is rejected. Controlled delete/recreate with proper permissions is needed to switch it.

**Defense:** Controlled migration with audit/approval and source of truth; never grant broad `delete/create` just so a chart can freely "update roleRef".

### 26.8. Scenario H — Granting `create serviceaccounts/token` to automation

**Current state:** CI has permission to mint tokens for all SAs in a namespace.

**Risk:** It can request short-lived tokens representing a high-privilege SA and act as that SA for the TTL duration.

**Defense:** Restrict TokenRequest targets (`resourceNames`/policy as appropriate), create dedicated SAs, trim RBAC, use workload identity federation, audit, and constrain token audience/TTL.

**Do not confuse:** `serviceaccounts/token create` is not `serviceaccounts create`.

### 26.9. Scenario I — `--as` reports Forbidden during a permission check

**Current state:**

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:project-a:worker \
  -n project-a
```

Caller receives `Forbidden`.

**Explanation:** The caller likely **lacks impersonate permission**; the command did not evaluate the target identity's permissions in an authorized way. Do not conclude the target SA is denied `get secrets` just because the check failed.

**Defense:** Ask the platform security owner to run SubjectAccessReview/impersonation reviews with appropriate privileges; do not grant yourself impersonation.

### 26.10. Scenario J — A ClusterRole aggregated into `view`

**Current state:** A developer creates a ClusterRole labeled `aggregate-to-view: "true"` with `get secrets`, if permitted to perform that action.

**Risk:** The aggregation controller merges the new rules into the aggregated `view` ClusterRole. Many RoleBindings/ClusterRoleBindings using `view` gain the new permission.

**Defense:** Restrict who can create/edit ClusterRoles and aggregation labels, review diffs of aggregated ClusterRoles, audit changes, and verify effective rights on identities.

### 26.11. Scenario K — Default-deny NetworkPolicy yet `pods/portforward` exists

**Current state:** Internal Service is not public and NetworkPolicy restricts Pod-to-Pod traffic. Operator has API `portforward` permission.

**Risk:** API tunneling can open a path to Pod ports bypassing the security team's perimeter assumptions, depending on dataplane/proxy/CNI.

**Defense:** Treat portforward as sensitive, verify real traffic paths, enforce network/endpoint auth, grant JIT, and audit. Never rely on NetworkPolicy as the sole protection for admin endpoints.

### 26.12. Scenario L — Restricted Pod Security yet attacker picks a strong SA

**Current state:** Pod Security Admission blocks `privileged`/`hostPath`, yet the namespace holds a ServiceAccount with a broad ClusterRoleBinding.

**Risk:** A non-root `restricted` Pod can still call the Kubernetes API using that SA's token if allowed to select and mount it. PSA **does not block SA selection by default**.

**Defense:** Admission restricting `serviceAccountName`, ServiceAccount isolation, minimal deploy permissions, and minimal runtime SA RBAC. Pod Security is necessary but insufficient.

### 26.13. Scenario M — Namespace `default` SA bound to `admin`

**Current state:** Pods default to ServiceAccount `default`; the team binds a broad role to this SA.

**Risk:** Many unrelated Pods inherit those permissions, and a token from a weak workload acquires a large blast radius.

**Defense:** Dedicated SA per workload, no broad permissions on `default`, disable token automount when unneeded, and audit ClusterRoleBindings.

### 26.14. Scenario N — GitOps recreates a deleted binding

**Current state:** Incident responder deletes a sensitive RoleBinding via `kubectl`, yet the GitOps controller recreates it.

**Explanation:** Live resources are being reconciled from the source of truth.

**Defense:** Perform revocation in the Git/Helm/operator source or pause reconciliation in a controlled way per incident runbook; verify effective permissions afterward. Never assume revoked when the binding reappears.

### 26.15. Scenario O — `get pods` discloses information

**Current state:** Role only grants viewing Pod YAML.

**Risk:** Pod specs contain image names, ServiceAccount, Secret references, hardcoded environment variables, and host scheduling metadata. It does not return Secret `data` by default, yet can leak structural info for social engineering or inline credentials.

**Defense:** Never put literal passwords into env vars in Pod specs/Git; restrict namespace scope and share configs on a need-to-know basis.

### 26.16. Scenario P — Workload creator exhausts resources

**Current state:** Users can create unlimited Pods/Jobs in a namespace.

**Risk:** Node pressure, Cluster Autoscaler provisioning extra nodes, surging costs, and slowing other workloads.

**Defense:** ResourceQuota, LimitRange, controller `parallelism`, Pod count quotas, HPA `maxReplicas`, rate limits, and cloud cost alerts.

---

## 27. Practical scenario exercises

### Exercise 1 — Which permission best fits log-only reading?

An engineer needs to view Pod stdout in namespace `team-a`, without needing a shell.

**Answer:** `get` on `pods/log` within matching scope, usually paired with `get pods` so tooling can select Pods. Do not grant `create pods/exec` by default.

### Exercise 2 — Deployment permission to swap an app image

CI only needs to update the image of Deployment `frontend`.

**Answer:** Review `patch`/`update` on Deployment template restricted by name/namespace where suitable, admission restricting images/SA/Secret refs, and source control approvals. No `get secrets` or `cluster-admin` needed.

### Exercise 3 — `get secrets` and Base64

A user has `get secrets`, and output shows Base64 `data`.

**Answer:** Base64 is not encryption; if RBAC allows getting the Secret, the user can read its contents via the API. Encryption at rest does not replace direct API authz.

### Exercise 4 — Has `create Pods` without `get Secrets`

An actor creates a Pod mounting a Secret in the same namespace.

**Answer:** Possible if admission/Pod Security/Secret reference policies allow; kubelet mounts the data for the Pod. This is an indirect permission that must be addressed.

### Exercise 5 — Has `get Pods` without `create pods/exec`

An actor tries to exec into a Pod.

**Answer:** `get pods` does not automatically grant `pods/exec`. Matching subresource authorization and tooling prerequisites are required.

### Exercise 6 — `pods/portforward` and NetworkPolicy

An operator has portforward permission, while Pod-to-Pod traffic is default-deny.

**Answer:** Do not assume the tunnel is definitely blocked or always bypasses; the result depends on implementation. Portforward is a sensitive permission requiring review.

### Exercise 7 — RBAC `create rolebindings` without `bind`

An actor tries to bind a ClusterRole exceeding their own permissions.

**Answer:** Kubernetes normally blocks this via the bind privilege check unless the actor holds those rights or the matching `bind` verb.

### Exercise 8 — `update roles` without `escalate`

An actor tries to add `*` permissions to a Role.

**Answer:** Not permitted automatically. The API server enforces privilege-escalation checks; holding the granted permissions or `escalate` is required.

### Exercise 9 — Immutable `roleRef`

An actor patches a RoleBinding to change from Role A to Role B.

**Answer:** `roleRef` is immutable; controlled delete/recreate (with proper permissions/review) is required, not in-place patching.

### Exercise 10 — Namespaced RoleBinding referencing a ClusterRole

A RoleBinding in `team-a` points to ClusterRole `view`.

**Answer:** Grants the ClusterRole's namespaced permissions within `team-a`; does not turn into a cluster-wide binding.

### Exercise 11 — `view` ClusterRoleBinding

A ClusterRoleBinding attaches `view` to a user.

**Answer:** Can grant the ClusterRole's rights across multiple namespaces, so review scope and subject; do not assume `view` is always insensitive if customized/aggregated.

### Exercise 12 — Pod template referencing a different ServiceAccount

A developer can create Pods in a namespace containing `app-runtime` and `operator-sa`.

**Answer:** RBAC has no universal default per-SA "use" check. Admission must restrict ServiceAccount selection, or separate namespaces/SA privileges.

### Exercise 13 — TokenRequest vs. Secret

An actor has `create serviceaccounts/token` without `get secrets`.

**Answer:** Can still request tokens representing the SA if the API allows; that is a distinct sensitive permission.

### Exercise 14 — RBAC `resourceNames` and `create`

A Role grants `create pods` with `resourceNames: ["approved-pod"]`.

**Answer:** Not a reliable way to restrict which Pods are created because create authorization typically lacks a `resourceName` match. Use admission.

### Exercise 15 — 403 error when running `kubectl auth can-i --as`

**Answer:** The principal running the command may lack `impersonate`; you cannot use the result to claim the target SA lacks permissions.

### Exercise 16 — Does `restricted` Pod Security block reading Secrets via volumes?

**Answer:** It does not automatically block Secret volume references; dedicated policies for Secret references/SA selection are needed if required.

### Exercise 17 — Does ResourceQuota block exec?

**Answer:** Not `pods/exec` authorization; ResourceQuota mainly caps object/resource consumption, not RBAC exec authorization.

### Exercise 18 — Debug actor needing metrics

**Answer:** Prefer metrics/`get pods`/`get events`/`get pods/log` instead of granting long-term exec/ephemeralcontainers.

### Exercise 19 — Workload controller creating Pods

A developer has `create deployments` without `create pods`.

**Answer:** The controller can create Pods from the template; this remains an indirect workload-execution permission needing admission controls.

### Exercise 20 — RoleBinding granted to a large Group

A RoleBinding points to `system:serviceaccounts`.

**Answer:** Broad-scope subject matching many SAs; review and replace with specific SAs if possible.

### Exercise 21 — Aggregated ClusterRole

A ClusterRole carries label `aggregate-to-edit: true`.

**Answer:** Can contribute rules into the aggregated `edit` ClusterRole, affecting many bound principals; requires security review.

### Exercise 22 — Someone with `get pods/log` sees a token

**Answer:** This is a logging defect combined with broad RBAC. Scrub tokens from logs/rotate credentials and narrow log access if needed, rather than assuming read-only access is safe.

### Exercise 23 — RoleBinding deleted yet permission remains

**Answer:** Another binding, ClusterRoleBinding, aggregation, impersonation, or reconciliation may exist. Check effective permissions and source of truth.

### Exercise 24 — Does deleting a RoleBinding invalidate SA tokens?

**Answer:** Not directly. Tokens may still authenticate validly, though future authorization checks reflect updated permissions; exposed credentials/data require separate handling.

### Exercise 25 — Is `pods/exec` always root on the node?

**Answer:** No. It spawns a process inside the container under current runtime/permissions. Still sufficient to read/affect resources accessible to that process.

### Exercise 26 — Restricting access via `resourceNames`

A Role only grants `get secrets` with `resourceNames: ["app-config"]`.

**Answer:** Restricts direct `get` by name; does not stop a Pod creator from referencing other Secrets.

### Exercise 27 — Who should be allowed to edit Pod Security labels?

**Answer:** Only namespace/policy-admin principals under proper governance; permission to edit Namespace labels can weaken enforcement.

### Exercise 28 — Readiness/Deployment rollout affected after RBAC revocation

**Answer:** If a runtime SA loses legitimate API permissions, the app may fail; verify least-privilege requirements, audit, and rollout/rollback without casually restoring `cluster-admin`.

### Exercise 29 — Does `kubectl get all` list RBAC/Secrets?

**Answer:** No. You must query specific resource types (`roles`, `rolebindings`, `secrets`, etc.) within your permissions.

### Exercise 30 — Why separate operator and application namespaces?

**Answer:** Reduces the chance of developers creating Pods in a namespace holding a privileged platform controller's ServiceAccount/Secrets, paired with admission and cluster RBAC controls.

### Exercise 31 — CI can patch Deployments without patching Roles

**Answer:** Can still alter Pod templates and runtime identities; review Pod Security/admission and source control.

### Exercise 32 — What evidence proves `can-i` allows Pod creation while admission blocks it?

**Answer:** Authorization review returns `yes`, while `kubectl apply --dry-run=server` or real creation returns admission denied with a specific policy reason.

### Exercise 33 — Why can a non-root Pod be dangerous?

**Answer:** Although it cannot compromise the host as root like a privileged Pod, it can still read mounted Secrets/SA tokens or call network APIs using app credentials.

### Exercise 34 — Can a Pod with a short-lived SA token hold RBAC privileges long-term?

**Answer:** While the Pod runs, kubelet can refresh tokens when allowed; a short per-token TTL does not strip the Pod's permissions after 10 minutes.

### Exercise 35 — When hitting `attempt to grant extra privileges`, should you grant `escalate`?

**Answer:** Not by default. Understand the Role/Binding rights, scope, and owner; usually adjust the design or request an approved RBAC change.

### Exercise 36 — How to reduce exec risk during emergencies?

**Answer:** JIT/break-glass permissions, narrower targets, approvals, suitable audit/session logging, credential scoping, and removing the binding post-incident.

---

## 28. Checklist for reviewing a Kubernetes permission before granting

### 28.1. RBAC checklist

| Question | How to check |
| --- | --- |
| Is caller a User, Group, or ServiceAccount? | Authentication/audit identity |
| Is scope one namespace or cluster-wide? | RoleBinding vs. ClusterRoleBinding |
| Do rules have exact `apiGroups`/resource/verb? | Live Role/ClusterRole YAML |
| Are there `*` wildcards? | Every wildcard requires justification |
| Is `get/list/watch secrets` present? | Sensitive data review |
| Is workload create/patch present? | Review Pod templates and controller flow |
| Is `pods/exec/attach/portforward` present? | JIT/incident-only if possible |
| Is `pods/ephemeralcontainers` present? | Debug policy + Pod Security |
| Is TokenRequest/impersonation present? | Investigate identity acquisition |
| Is RBAC `bind/escalate` present? | Security approval |
| Are broad groups bound? | Inspect subjects + group memberships |
| Is ClusterRole aggregation present? | Inspect live aggregated rules |
| Are admission/PSA editing rights present? | Check namespace/webhook/policy ownership |
| Are there other bindings for the same subject? | Combine effective permissions |
| Who can edit the GitOps source? | Repo access/CI/CD roles |
| Does the permission have an expiry/review date? | JIT/re-certification process |

### 28.2. Workload-creation specific checklist

```text
[ ] Which SA do Pods/Jobs/Deployments run under?
[ ] Can a stronger ServiceAccount be selected?
[ ] Does admission restrict SA selection by team/workload?
[ ] Which Secrets can Pods reference?
[ ] Are there policies restricting Secret volume/env references?
[ ] Is Pod Security enforced as restricted/baseline in the namespace?
[ ] Can hostPath, privileged, hostPID, or hostNetwork be used?
[ ] Are image provenance/registry/digest policies enforced?
[ ] Do ResourceQuota/LimitRange cap DoS/cost risks?
[ ] Is NetworkPolicy (CNI-enforced) restricting egress if needed?
[ ] Could app logs leak bearer/Secret data?
[ ] Is runtime SA RBAC audited separately from the deploy principal?
[ ] Can the GitOps deploy identity alter its own RBAC/policies?
[ ] Do audits distinguish the actor from Pod template changes?
```

### 28.3. Exec permission checklist

```text
[ ] Is exec truly needed, or do metrics/logs suffice?
[ ] What sensitive credentials/PII do target Pods hold?
[ ] Under what UID/GID/capabilities does the exec process run?
[ ] Do Pods have mounted ServiceAccount tokens and Secrets?
[ ] Does exec permission have scope/time-limit/JIT approval?
[ ] Does audit/session capture match security/privacy policy?
[ ] Can debugging be separated from production identities?
[ ] Do operators understand never to log/print raw tokens?
[ ] Is there a rollback plan if exec alters application state?
```

### 28.4. RoleBinding change checklist

```text
[ ] Are binding namespace and roleRef at the right scope?
[ ] Does `roleRef` point to a Role or ClusterRole?
[ ] What are the live rules of the referenced role?
[ ] Are wildcards/Secrets/exec/token/bind/escalate present?
[ ] Are subjects exact users/SAs or broad groups?
[ ] Does aggregation change role rules over time?
[ ] Does the actor have permission to bind the referenced role and its rights?
[ ] Do other RoleBindings grant the same permissions?
[ ] Will GitOps/operators reconcile over manual changes?
[ ] Are approval/audit/rollback plans in place?
```

---

## 29. Phased risk-reduction plan

### 29.1. Step 1 — Build an inventory

For each namespace:

- Users, groups, and ServiceAccounts with access.
- Bound Roles/ClusterRoles.
- Workload creation/update permissions.
- Debug subresources (`exec`/`attach`/`portforward`/`ephemeralcontainers`).
- Direct Secret readers.
- High-privilege ServiceAccounts usable by Pod creators.
- Pod Security enforcement and ServiceAccount/Secret reference policies.
- CI/GitOps controllers and source repositories.
- Namespace/cluster admin ownership.

### 29.2. Step 2 — Classify indirect-impact permissions

Priority permissions to review:

```text
create pods, deployments, jobs, cronjobs, daemonsets
patch/update workload Pod templates
create pods/exec, pods/attach, pods/portforward
patch/update pods/ephemeralcontainers
get/list/watch secrets
create serviceaccounts/token
create/patch rolebindings, clusterrolebindings
create/update roles, clusterroles
bind, escalate, impersonate
mutate admission policies / PSA namespace labels
```

This is a **review checklist**, not a Role rule to apply.

### 29.3. Step 3 — Narrow scope and separate identities

- Dedicated SA per workload.
- CI/CD manages only approved Deployments/Services.
- App runtime SA holds only API rights the application genuinely needs.
- Operators read-only by default.
- Exec/debug JIT/break-glass.
- RBAC administration separated from application deploy administration.
- Secrets provisioned by identity and scope.
- Cluster policies owned by platform/security.

### 29.4. Step 4 — Add policies blocking indirect paths

- Restrict ServiceAccount selection in Pods/Pod templates.
- Restrict Secret volume/env references by workload identity.
- Enforce `restricted`/`baseline` Pod Security.
- Disallow `privileged`/`hostPath`/host namespaces unless required.
- Restrict image sources/signatures.
- Apply ResourceQuota/LimitRange and NetworkPolicy where suitable.
- Restrict editing namespace PSA labels/admission webhooks.
- Verify controllers spawning Pods pass full admission checks.

### 29.5. Step 5 — Controlled verification tests

In staging/sandbox namespaces:

1. Can an actor with `get pods` view status without exec?
2. Can an actor with `pods/log` read (redacted) logs?
3. Can an actor with `create pods` mount a **dummy Secret** before admission restrictions are enabled?
4. After enabling Secret reference policies, is the Pod rejected with a clear reason?
5. Is an actor without `get secrets` still blocked from calling the direct Secret API?
6. Is an actor without `bind`/`escalate` blocked when attempting to grant rights above their own (using reviewed safe manifests, without creating real wildcard roles)?
7. Can the GitOps controller alter policy permissions itself?
8. Does deleting one binding revoke effective permissions, or does another binding still grant them?
9. Are Pod Security labels protected from unauthorized edits?
10. Do audit trails clearly distinguish actors from runtime SAs?

### 29.6. Step 6 — Observable rollout

Before revoking permissions:

- Identify which workloads/automations actually use the permission.
- Inspect audit and application logs, not just `can-i --list`.
- Create narrow new roles and update bindings in waves.
- Test deploys, rollouts, HPA, Jobs, and incident/debug workflows.
- Maintain rollback/change windows while avoiding silent restoration of wildcards.
- Alert when missing permissions cause rollout failures, or when anomalous rights appear.

Never wipe all cluster RBAC without understanding which controllers/system-critical identities depend on them.

---

## 30. Runbook when suspecting permission abuse

### 30.1. Signs worth investigating

- Pods created in sensitive namespaces by unfamiliar actors.
- Deployment templates suddenly changing `serviceAccountName`, image, or Secret references.
- Unusual spikes in requests to `pods/exec`, `pods/portforward`.
- Secret `get/list/watch` from identities without business need.
- New RoleBindings/ClusterRoleBindings attaching broad subjects.
- `bind`/`escalate` roles or `create serviceaccounts/token` granted to app principals.
- PSA namespace label changed from `restricted` to `baseline`/`privileged`.
- GitOps controller restoring a removed RoleBinding.
- Anomalous token issuance/audience/API access from a workload.
- Unusual Pods with host access/privileged settings.

### 30.2. Safe investigation actions

1. **Confirm the event:** audit user, namespace, verb, resource, object name, request time.
2. **Identify owner:** user/group/SA, application, CI job, Git commit, and related controller.
3. **Verify permissions:** live Roles/Bindings, `can-i`, aggregated roles, and policy exceptions.
4. **Inspect actual Pod specs:** SA, volumes/Secret refs, images/commands/`securityContext`.
5. **Preserve evidence safely:** never expose raw Secrets/bearer tokens in public tickets.
6. **Contain per runbook:** halt abnormal deploys/execs; assess network/workload impact.
7. **Revoke permissions:** update RoleBindings/CI credentials/source of truth, ensuring no other bindings remain.
8. **Handle credentials:** rotate potentially exposed Secrets/tokens; token TTL does not guarantee immediate rejection across all verifiers.
9. **Recover safely:** deploy reviewed manifests, admission policies, and verify workload readiness.
10. **Postmortem:** add SA/Secret allowlists, PSS, logging redaction, JIT, and alerts.

### 30.3. Do not equate revoking RBAC with revoking data

Deleting a `RoleBinding` stops **future API requests** from the subject, yet does not revoke:

- A Secret already copied to disk or memory.
- An external API token already retrieved.
- A database credential still valid at the DB.
- Data already exfiltrated.
- A currently running Pod acting with its own filesystem/network permissions without needing the Kubernetes API.
- A GitOps manifest still being reconciled.

When a Secret is suspected exposed, rotate it with the **secret owner/system** and assess access duration/scope rather than just deleting bindings.

### 30.4. Do not perform unapproved data-destroying containment

Avoid:

```text
kubectl delete pods --all -A
kubectl delete secret --all -A
kubectl delete clusterrolebindings --all
kubectl label namespace production pod-security.kubernetes.io/enforce=privileged
```

These actions can cause outages or open bigger vulnerabilities. Incident response requires exact target lists and proper approvals.

---

## 31. Cleaning up the lab namespace by ownership

### 31.1. Check the lesson's objects

```bash
kubectl config current-context

kubectl -n rbac-risk-lab get pods

kubectl -n rbac-risk-lab get serviceaccounts

kubectl -n rbac-risk-lab get roles,rolebindings

kubectl -n rbac-risk-lab get secret lab-marker \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
```

If the Namespace does not exist because the lab was not run, `NotFound` is normal. Never delete pre-existing Namespaces or ones with unclear ownership.

### 31.2. Delete the lesson's two Pods

```bash
kubectl -n rbac-risk-lab delete pod lab-marker-check \
  --ignore-not-found

kubectl -n rbac-risk-lab delete pod lab-debug-target \
  --ignore-not-found
```

### 31.3. Delete exact RoleBindings then Roles

```bash
kubectl -n rbac-risk-lab delete rolebinding \
  lab-pod-author lab-reader --ignore-not-found

kubectl -n rbac-risk-lab delete role \
  lab-pod-author lab-reader --ignore-not-found
```

Never run `kubectl delete rolebindings --all` in a shared namespace.

### 31.4. Delete ServiceAccounts and dummy Secret

```bash
kubectl -n rbac-risk-lab delete serviceaccount \
  lab-pod-author lab-reader lab-runtime --ignore-not-found

kubectl -n rbac-risk-lab delete secret lab-marker \
  --ignore-not-found
```

**Only** Secret `lab-marker` contains lesson dummy data. Never delete other Secrets, as they can break running workloads and real credentials.

### 31.5. Delete the Namespace if wholly lab-owned

If Namespace `rbac-risk-lab` was created by you **strictly for learning**, confirm no one else's resources/assets remain before running:

```bash
kubectl delete namespace rbac-risk-lab
```

Deleting a namespace deletes all namespaced resources inside it; `kubectl get all` does not show all Secrets/PVCs/Roles/Policies/CRDs. **Never copy cleanup commands into production.**

### 31.6. Why not delete ClusterRoles/ClusterRoleBindings?

The lab created neither ClusterRoles nor ClusterRoleBindings. We have no reason to delete cluster-scoped objects. System/default RBAC roles are critical for controllers and nodes.

---

## 32. Key takeaways: distinguishing four core permissions

| Permission | Why it is dangerous | Mandatory questions before granting |
| --- | --- | --- |
| **Create/modify workload** | Runs code, selects SA/volumes, uses Secrets indirectly, host exposure if policy is loose | How are Pod templates/SAs/Secret references restricted by admission? |
| **Exec/debug** | Spawns processes inside Pods, reads accessible app credentials/data | Can logs/metrics/JIT replace permanent exec? |
| **Read Secrets** | Direct API Secret data, credentials, and keys | Is direct Secret API truly needed, or can identity-bound mounts/managers be used? |
| **Modify RBAC Binding/Role** | Distributes permissions to subjects, alters role rules or scope; `bind`/`escalate` extremely sensitive | What rights does caller hold? Is `bind`/`escalate` present? What are `roleRef`/subject/scope? |

**Rule:** If someone can run code inside a context, **review the permissions and data reachable from that context**, not just whether they have `get secrets`.

### 32.1. Minimal question set when reviewing a role

```text
Who?
  User, Group, ServiceAccount, CI/GitOps identity?

What?
  API verbs, resources, subresources, object names?

Where?
  Namespace, cluster scope, role bindings, aggregation?

Indirect effects?
  Create Pods, choose SA, mount Secrets, exec, portforward, mint tokens?

Guards?
  Pod Security, validating admission, Secret refs, SA allowlist,
  quota, network, image policy, node isolation?

Operations?
  Audit, JIT approval, incident response, rollback, and ownership?
```

### 32.2. Things never to infer

- "No `get Secret`" **does not** prove someone cannot access Secrets via a Pod.
- "No `create Pod`" **does not** prove someone cannot run Pods via a Deployment/Job.
- "Only `exec`" **does not** prove they cannot read the process's credentials.
- "Only `get pods/log`" **does not** prove logs contain no secrets.
- "`create rolebindings`" **does not** automatically unlock `cluster-admin`; `bind`/escalation checks still apply.
- "RoleBinding to ClusterRole" **does not** automatically open cluster-wide permissions.
- "Separate namespace" **does not** automatically block ClusterRoleBindings/host attacks.
- "Pod Security `restricted`" **does not** automatically restrict ServiceAccount/Secret selection.
- "Secrets encrypted in etcd" **does not** stop a user with `get Secret` API access.
- "Token only has a 10-minute TTL" **does not** eliminate replay/credential theft during the TTL.
- "`can-i --as` Forbidden" **does not** conclude the target SA lacks permissions.
- "Delete RoleBinding" **does not** revoke data/credentials already retrieved.

---

## 33. Summary and references

### 33.1. End-of-lesson mind map

```mermaid
flowchart TB
    PRINCIPAL["User / Group / ServiceAccount"] --> RULES["RBAC roles + bindings"]
    RULES --> POD["create/patch workload"]
    RULES --> EXEC["pods/exec, attach, portforward"]
    RULES --> SECRET["get/list/watch secrets"]
    RULES --> RBAC["modify Roles/Bindings"]
    RULES --> TOKEN["create serviceaccounts/token or impersonate"]
    POD --> SA["Choose runtime SA; Secret mounts"]
    POD --> HOST["Host exposure if admission/PSS allows"]
    EXEC --> DATA["Read/modify accessible Pod data & credentials"]
    SECRET --> DIRECT["Direct API Secret data"]
    RBAC --> CHECK["bind/escalate checks + privilege graph"]
    TOKEN --> ID["Assume/use another identity subject to policy"]
    SA --> GUARD["Admission: SA/Secret allowlists, Pod Security"]
    HOST --> GUARD
    DATA --> AUDIT["Audit / JIT / runtime controls"]
    DIRECT --> AUDIT
    CHECK --> AUDIT
    ID --> AUDIT
```

### 33.2. Conclusion

**Kubernetes RBAC only answers who can invoke which API action. Real risk also depends on what that action can cause controllers, kubelet, and containers to do next.** Permission to create/modify Pods, Deployments, or Jobs can allow selecting images/commands, ServiceAccounts, or referencing Secrets in the same namespace. `pods/exec` allows spawning processes in running containers, interacting with application data and credentials. `get/list/watch secrets` reads Secret data directly; Base64 is not encryption. `create rolebindings` and `update roles` have important privilege-escalation checks, yet special verbs `bind`, `escalate`, `impersonate`, or TokenRequest permissions still require tight control.

Therefore, **least privilege must be checked across both direct and indirect paths**. When granting deployment rights, pair with Pod Security Admission, policies restricting ServiceAccount/Secret references, quotas, image provenance, and auditing. When granting debug rights, prefer read-only observability followed by JIT exec. When administering RBAC, inspect role rules, bindings, subjects, groups, aggregated roles, and the GitOps sources controlling them. When investigating incidents, both revoke API permissions and handle potentially accessed credentials/data; never assume deleting a RoleBinding erases all damage.

### References

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API rules, verbs/subresources, Role/ClusterRole/Bindings, `bind`/`escalate`, privilege escalation prevention.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — Limiting direct/indirect Secret access and RBAC design.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret objects, volume mounts, and sensitive data.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identities and ServiceAccount tokens.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — AuthN vs. AuthZ, ServiceAccounts, and impersonation.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — Authorizer flow and access reviews.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Namespace enforce/audit/warn modes.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted controls.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Policy checks after authentication/authorization.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL validation where supported and deployed.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Privileged, non-root, and Linux capabilities.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Exec/ephemeral containers and proper debugging.
- [Kubernetes — Use Port Forwarding](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/) — Pod portforward access.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit stages, metadata/request logs, and policies.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Limiting Pod count/resource consumption.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Traffic segmentation when supported by CNI.
- [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — Checking effective permissions.
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod templates, ReplicaSets, and deployment lifecycle.
