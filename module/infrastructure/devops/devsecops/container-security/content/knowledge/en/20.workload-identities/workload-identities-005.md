# RBAC for Read, Modify, and Create Permissions

## 1. Why Is RBAC a Workload Identity Protection Layer?

A container using a signed image, scanned for vulnerabilities, and running under a non-root UID can still become an attack path into Kubernetes if its ServiceAccount holds overly broad permissions. A vulnerability in a frontend API can be exploited to steal the Kubernetes token mounted inside the Pod and call the API server under the ServiceAccount's permissions. If that identity can read all Secrets, modify Deployments, or create privileged Pods, an attacker can compromise other workloads without ever gaining root on the node.

**Role-Based Access Control (RBAC)** defines which **subjects** can perform which **verbs** on which **resources** within which **scope**. In Kubernetes, workload identity is typically a **ServiceAccount**. RBAC distinguishes **reading**, **modifying**, and **creating** resources rather than assigning an all-powerful role simply because an app calls the API.

The lesson **RBAC for Read, Modify, and Create Permissions**, part of the **Workload Identities** chapter in the **DEVSECOPS_CONTAINER_SECURITY** module, builds upon build/image/SBOM/registry, secrets, Pod Security, runtime hardening, and network segmentation defenses. **RBAC does not replace those layers:** it governs an identity's permissions at the Kubernetes API, not syscalls inside a container, database access paths, or file permissions on nodes.

**Learning objectives:**

1. Explain the API flow `authentication → authorization (RBAC) → admission` and the role of ServiceAccount tokens.
2. Distinguish **Role**, **ClusterRole**, **RoleBinding**, **ClusterRoleBinding**, and how permissions are additive.
3. Design **get/list/watch**, **create**, **update/patch**, **delete**, subresource permissions, and constraints using **resourceNames**.
4. Identify sensitive permissions leading to privilege escalation: **secrets**, **pods/exec**, **pods/portforward**, **serviceaccounts/token**, **nodes/proxy**, **roles/clusterroles**, and workload mutation.
5. Practice creating separate ServiceAccounts to read, modify, and create ConfigMaps; prove allowed actions and denied actions.
6. Practice attaching minimal ServiceAccounts to Pods, inspecting whether tokens are mounted, and limiting effective permissions.
7. Build permission matrices, audits, policy gates, negative tests, and runbooks when tokens/RoleBindings are leaked or misprovisioned.

**Practice scope:** Commands target only test/staging clusters, learner-created namespaces, and principals authorized for lab administration. Never apply sample RoleBindings, impersonation, or cleanup against production without approval. Never create long-lived tokens or print bearer tokens/Secrets to logs.

## 2. Security Flow When a Pod Calls the Kubernetes API

A request from a workload passes through multiple steps, each checking a distinct concern:

~~~mermaid
sequenceDiagram
    participant P as Pod / workload
    participant S as ServiceAccount token
    participant A as Kubernetes API server
    participant R as RBAC authorizer
    participant D as Admission policy
    participant E as Kubernetes state
    P->>S: Read provisioned credential when needed
    P->>A: HTTPS request with token
    A->>A: Authentication: determine identity
    A->>R: Authorization: verb/resource/namespace?
    R-->>A: Allow or No opinion/deny
    A->>D: Mutating/Validating admission (for applicable requests)
    D-->>A: Allow or reject
    A->>E: Execute accepted API operation
    A-->>P: Result or 401/403/validation error
~~~

**Note:** This diagram is a simplified model. Read requests generally do not traverse admission plugins the same way create/update operations do. Kubernetes may configure multiple authorizers; RBAC is not always the sole authorizer. A request permitted by RBAC **is not guaranteed** to pass admission, quotas, validation, storage, or networking.

### 2.1. A ServiceAccount Is Not a Linux User

A ServiceAccount is a **Kubernetes API identity**, typically formatted as:

~~~text
system:serviceaccount:<namespace>:<serviceaccount-name>
~~~

For example, ServiceAccount **report-reader** in namespace **orders** has username **system:serviceaccount:orders:report-reader**. The process UID/GID inside the container (e.g., 10001) is a **separate** Linux filesystem identity. Running non-root does not revoke the ServiceAccount's **get secrets** permission; conversely, a Pod with a low-privilege ServiceAccount token does not protect the kernel from a privileged container.

ServiceAccounts typically belong to groups **system:serviceaccounts** and **system:serviceaccounts:<namespace>**, plus the authenticated group upon authentication. Granting permissions to broad groups like **system:serviceaccounts** can unintentionally expose rights to many Pods.

### 2.2. Tokens Carry Identity, Audience, and Lifecycle

Modern Kubernetes clusters typically use **projected, bound ServiceAccount tokens** issued via the TokenRequest API with time bounds, audiences, and object bindings per supported mechanics. Kubelet can refresh mounted tokens over their lifecycle. **Never hardcode or copy tokens into images, ConfigMaps, Git, CI logs, or manual Kubernetes Secrets** for API clients.

Non-expiring legacy tokens may persist in older clusters or custom setups; inventory and retire them via process. By default, a namespace's **default** ServiceAccount has minimal API permissions, yet additional RoleBindings/ClusterRoleBindings can alter that. Never assume permissions are safe based on the name **default**.

### 2.3. Resource Names Are Not Strong Identity Controls

A Pod in a namespace can choose **serviceAccountName** in its PodSpec if the Pod creator is authorized and no additional constraints apply. Thus someone permitted to **create Pods** can indirectly leverage powerful ServiceAccounts in the same namespace by launching Pods referencing them. Standard Kubernetes RBAC **does not** include a built-in "use service account X" permission restricting **serviceAccountName** selection on Pods.

Consequence: granting **create pods**, **create jobs**, or **update deployments** to workloads/CI must be treated as a permission capable of altering **PodSpecs** and runtime identities, not merely editing harmless YAML. Combine admission policies, trust-tiered namespaces, and protection of strong ServiceAccounts.

## 3. Four RBAC Objects to Distinguish

| Object | Existence scope | Purpose |
| --- | --- | --- |
| **Role** | Namespace | Defines permission rules on namespaced resources and applicable rules |
| **ClusterRole** | Cluster | Defines cluster-scoped permissions, reusable namespaced permissions, and non-resource URLs |
| **RoleBinding** | Namespace | Binds a Role **or ClusterRole** to subjects, taking effect within the Binding's namespace |
| **ClusterRoleBinding** | Cluster | Binds a ClusterRole to subjects cluster-wide or for matching cluster-scoped resources |

**Key takeaway:** A **RoleBinding referencing a ClusterRole** does not grant permissions across all namespaces. Effective scope remains the RoleBinding's namespace. Conversely, a **ClusterRoleBinding** can apply namespaced-resource permissions across every namespace—a frequent source of over-privilege.

### 3.1. Rule Structure

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
verbs: ["get", "list"]
~~~

- **apiGroups:** API group of the resource; the core API group is the empty string **""**. Deployments use **apps**; NetworkPolicies use **networking.k8s.io**.
- **resources:** Plural resource types in the Kubernetes API, e.g., **pods**, **secrets**, **configmaps**, **deployments**, **jobs**.
- **verbs:** Allowed API actions. Kubernetes distinguishes **get** from **list** and **patch** from **update**.
- **resourceNames:** Optional restriction by object name for operations supported by the API/authorizer; see important limitations in Section 5.

### 3.2. Namespace Scope vs. Cluster Scope

- **pods**, **configmaps**, **secrets**, **deployments**, **jobs**, **roles**, and **rolebindings** are examples of namespace-scoped resources.
- **nodes**, **namespaces**, **persistentvolumes**, **clusterroles**, and **clusterrolebindings** are examples of cluster-scoped resources.
- Consult API discovery for exact groups/resources/subresources on your running version rather than guessing from URL paths.
- A **Role** cannot grant read/write access to cluster-scoped objects like Nodes cluster-wide; use an appropriately bound ClusterRole after reviewing privilege impact.

### 3.3. Minimal RoleBinding Example

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-reader
  namespace: orders
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-reader-configmaps
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-reader
    namespace: orders
roleRef:
  kind: Role
  name: config-reader
  apiGroup: rbac.authorization.k8s.io
~~~

This is a theoretical template; namespace **orders** and matching policies must exist before applying. It does **not** grant reading Secrets, editing ConfigMaps, or creating Pods. The subject specifies its namespace; wrong subject namespace is a common copy-paste bug.

**roleRef is immutable** after Binding creation. Switching to a different Role typically requires replacing the Binding through proper change control rather than arbitrarily patching this field.

## 4. Verbs: How Do Read, Modify, Create, and Delete Differ?

| Verb | Meaning | Risk / control point |
| --- | --- | --- |
| **get** | Read one named object | May expose payloads, metadata, sensitive data |
| **list** | List a collection of objects with payloads in the response | Enables bulk harvesting; typically broader than getting one name |
| **watch** | Continuously stream resource changes | Exposes object/event contents over time |
| **create** | Create a new resource | Depending on type, can create workloads, token requests, policies, or sensitive data |
| **update** | Replace/update a resource via API update | Can modify many fields; subject to `resourceVersion`/concurrency |
| **patch** | Partially modify a resource via patch mechanics | Smaller request payload does not mean smaller impact |
| **delete** | Delete an object | Risk of downtime, data loss, or policy removal |
| **deletecollection** | Delete a collection of resources | Broad scope; avoid unless required |
| **bind** | Allows binding roles whose permissions the creator does not yet hold | RBAC escalation risk; strictly restrict |
| **escalate** | Allows creating/modifying Roles/ClusterRoles exceeding current permissions within RBAC safeguards | Privilege escalation risk |
| **impersonate** | Send requests under another identity when granted | Used for checks/admin, yet highly sensitive |
| **approve/sign** | Specialized operations such as approving/signing CertificateSigningRequests per API | Can issue certificates for sensitive identities/rights |

**Verbs are evaluated together with resources/subresources, never independently.** Having **patch configmaps** does not imply **patch deployments**; **get pods** does not imply **get pods/log** or **create pods/exec**.

### 4.1. Reading Is Not a Harmless Permission

**get/list/watch secrets** can expose credentials; Kubernetes Secret **data** fields are Base64-encoded, **not secure encryption hiding values from API readers**. Reading a ConfigMap can also expose internal endpoints, feature flags, or tokens if developers mistakenly stored secrets there.

- Need to read one specific Secret? Consider **get** with **resourceNames** if mandatory alongside proper mount/projection; avoid **list/watch**.
- App only needs a config file? Mount the ConfigMap via PodSpec and drop direct API call permissions.
- Controller needs to track resources? **list/watch** may be required, yet constrain resources/namespaces and audit which fields are read.
- Never grant **view** out of habit before analysis. Built-in **view** normally excludes Secrets yet still grants broad read permissions unnecessarily.

### 4.2. Modifying via Update/Patch Does Not Scope to One Field

Kubernetes RBAC grants permissions at the resource + verb (and supported name) level, **not per-field** inside a PodSpec/Deployment. If a CI role can **patch deployment web-api**, it can alter image, command, environment, volumeMounts, ServiceAccount, and many other API-permitted fields—subject to admission and validation.

**Use admission policies** to force CI to modify only approved fields, forbid `privileged`/`hostPath`, allow only approved registries/digests, and forbid attaching strong ServiceAccounts. Never call **patch** safer than **update** merely because patch payloads are shorter.

### 4.3. Creating Resources Can Have Indirect Impact

**create pods** or **create deployments** can enable executing code inside the cluster. If a namespace holds a strong ServiceAccount, nodes have broad permissions, or runtime policies are lax, anyone able to create Pods can leverage those capabilities to access data or impact other resources. Therefore:

1. Restrict who can create Pods/Jobs/Deployments.
2. Enable Pod Security Admission and admission policies for images/`privileged`/`hostPath`/ServiceAccounts.
3. Constrain namespace ServiceAccount permissions and segment namespaces by trust boundary.
4. Separate CI deployment permissions from Secret/RBAC administration permissions.
5. Audit PodSpec changes across sensitive fields.

## 5. `resourceNames`: Restricting by Name, Not All Operations

**resourceNames** can restrict permissions to a specific name:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-config-editor
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
~~~

This Role permits the listed actions on **ConfigMap named app-settings**, yet **does not grant create**. Understand three limitations:

1. **You cannot restrict create by name with `resourceNames`.** During authorization of a `create` request, the resource name is not evaluated the same way as for existing resources under `resourceNames`; Kubernetes RBAC does not use `resourceNames` to permit creating one named object. To enforce "may only create ConfigMap named X," use admission/webhooks or a dedicated control. Avoid putting **create** in a rule with **resourceNames** expecting it to work.
2. **You cannot restrict `deletecollection` with `resourceNames`** under standard RBAC mechanics.
3. For **list/watch** constrained by `resourceNames`, clients must supply **field selector `metadata.name=...`** matching the permitted name, or authorization typically denies it. Never infer from `get` on one object that `list` across all objects is allowed.

Separate example for listing one named object:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-config-list
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["list", "watch"]
~~~

Clients granted this Role must query using the exact **metadata.name** selector, e.g.:

~~~bash
kubectl -n demo get configmaps \
  --field-selector metadata.name=app-settings
~~~

Requests omitting that selector fail the **resourceNames** rule. Use these examples to study policy; **do not apply to a production `demo` namespace**. If another Role grants unrestricted **list**, the broader permission takes effect because RBAC is additive.

## 6. Subresource and Non-Resource URL Permissions

### 6.1. Subresources Serve Distinct Purposes

| Resource/subresource | Typical required verb | Situation requiring caution |
| --- | --- | --- |
| **pods/log** | **get** | Logs can contain tokens, personal data |
| **pods/exec** | **create** for common exec calls | Runs commands inside container; can read secrets/mounts |
| **pods/attach** | **create** for common attach calls | Attaches to container process streams |
| **pods/portforward** | **create** for common port-forward calls | Tunnels through API server to Pod, potentially bypassing service exposure intent |
| **pods/ephemeralcontainers** | Typically **update/patch** per API | Adds debug container; sensitive to privileges and Pod policies |
| **deployments/scale** | **get/update/patch** per operation | Changes replica counts, affecting availability/cost |
| **serviceaccounts/token** | **create** for TokenRequest | Can request tokens for ServiceAccounts if granted |
| **nodes/proxy** | Verb matching node proxy request | Privileged path to kubelet; never grant broadly |
| **certificatesigningrequests/approval** | `approve`/`update` per API | Approving certificates can grant powerful identities |

Protocol/verb details can vary by API version and client (e.g., exec/port-forward across transport types). Check actual API requests and audits; never assume **get pods** grants exec.

Example Role to read logs of one named Pod (verify real need and name-mapping feasibility):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-pod-log-reader
  namespace: app-space
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    resourceNames: ["api-0"]
    verbs: ["get"]
~~~

Never use **resources: ["pods/*"]**, **verbs: ["*"]**, or **apiGroups: ["*"]** out of habit. Wildcards automatically encompass newly added resources/subresources in future versions, expanding effective permissions after cluster upgrades.

### 6.2. Non-Resource URLs

Some API endpoints are not Kubernetes resource objects, such as certain API server health/metadata paths. A **ClusterRole** can specify **nonResourceURLs** with matching verbs. This is separate from **resources** rules; never copy wildcard **nonResourceURLs: ["*"]** into application roles.

### 6.3. RBAC Does Not Govern Every Administrative Interface

A Pod may access a mounted **Docker socket**, a database using app credentials, or node metadata over the network; Kubernetes RBAC does not directly govern those paths. Direct paths to kubelet or host endpoints also require firewalls, separate authentication/authorization, and Pod runtime hardening. Least-privilege thinking must span **API, kernel, network, secrets, and storage**.

## 7. Additive Permissions and RBAC Escalation Paths

### 7.1. Kubernetes RBAC Has No Explicit Deny Rules

Roles/ClusterRoleBindings **allow** permissions; they have no **deny** field overriding a broad allow. If the same ServiceAccount holds:

- RoleBinding A: `get` one ConfigMap;
- RoleBinding B: `list` all ConfigMaps in the namespace;
- ClusterRoleBinding C: `view` many resources across all namespaces;

then effective permissions equal the **union** of matching rules. A narrowed Role does not negate a ClusterRoleBinding still granting broad rights.

### 7.2. Preventing Privilege Escalation When Creating Roles/Bindings

Kubernetes enforces built-in safeguards when creating/updating RBAC objects: a user cannot normally create a Role with more permissions than they already hold, or bind a Role exceeding their own permissions, unless granted special escalation verbs like **escalate** or **bind**. Granting these verbs or wildcards bypasses part of that safeguard.

Controls:

- Only trusted platform/security admins or controllers may modify powerful Roles/ClusterRoles/Bindings.
- Monitor **escalate**, **bind**, **impersonate**, and **serviceaccounts/token** as sensitive permissions.
- Audit bindings granting rights to large groups like **system:authenticated**, **system:serviceaccounts**, or the `default` ServiceAccount.
- Never treat Role names like **readonly**, **operator**, or **dev** as proof of permissions; read actual rules and all bindings.
- If using wildcards or role aggregation, re-review after Kubernetes upgrades or installing new CRDs.

### 7.3. ClusterRole Aggregation and Built-In Roles

Kubernetes includes default ClusterRoles such as **view**, **edit**, **admin**, and **cluster-admin**. Some roles aggregate rules via label selectors; editing ClusterRoles or installing controllers/CRDs can change an aggregate role's effective permissions over time.

- **view** normally permits reading many resources excluding Secrets; still broader than reading one ConfigMap.
- **edit** can read Secrets and modify many workloads in a namespace, enough to create escalation paths via Pods/ServiceAccounts.
- **admin** grants broad namespace administration; unsuitable for applications.
- **cluster-admin** grants very broad cluster-wide power; never use it as a quick fix when a Pod hits Forbidden.

Exact scope/rules depend on version and cluster customizations. **Read effective Role definitions and verify actual permissions rather than relying on built-in names.**

### 7.4. Indirect Attacks via Workload Creation

Even without **get secrets**, **create Pod** permission can run a container declaring a Secret volume or selecting an already-privileged ServiceAccount in that namespace if admission and environment boundaries fail to block it. `patch Deployment` can also swap images/commands to execute code inside existing Pods.

Complementary controls: Pod Security Restricted, ValidatingAdmissionPolicy/OPA/Kyverno per deployment, service account isolation, namespace limits, policies restricting sensitive Secret references, runtime identities, and PodSpec audits.

## 8. Designing a Permission Matrix Matching Application Needs

Consider an e-commerce system with four workload types:

| Workload / identity | Required actions | Appropriate scope | Must be denied |
| --- | --- | --- | --- |
| **web-api** | No Kubernetes API calls needed | No token mounted, no RoleBinding | Secret, Pod, Role, ClusterRole |
| **config-watcher** | `get/list/watch` configuration ConfigMaps | App's namespace; targeted resources | Write/create/delete ConfigMap, read Secrets |
| **config-operator** | `get/patch` one ConfigMap | Specific `resourceNames` and namespace | Create new ConfigMaps, modify Deployments |
| **release-ci** | `get/patch` team-managed Deployments | Approved staging/prod namespaces, exact Deployment names | Create RoleBindings/privileged Pods, modify Secrets |
| **namespace-provisioner** | `create` specific required resources | Controlled Jobs/namespaces with admission | Cluster-wide create or arbitrary RBAC grants |
| **platform-controller** | Reconcile specific CRD resources | ClusterRole scoped strictly to required API kinds | Unbounded cluster-wide wildcards |

**Ask before every grant:**

1. Does the app truly need to call the Kubernetes API, or can ConfigMaps/Secrets simply be mounted as files?
2. Does it need **`get` on one name** or **`list/watch` on the entire resource type**?
3. Does it need to **patch** an existing object or **create** new objects?
4. Does it really need raw Secret values? Can projection/mounting replace `get`?
5. What happens if the token is stolen from a compromised container?
6. Does this permission indirectly allow altering PodSpecs, ServiceAccounts, or RoleBindings?
7. When the workload moves namespaces or API versions, how will permissions update or be revoked?

### 8.1. Permission Contract Template

~~~text
Workload: payments/config-operator
Identity: system:serviceaccount:payments:config-operator
Need: patch ConfigMap app-settings to change approved feature flags
Namespace: payments
Rules: apiGroups=[""], resources=["configmaps"],
       resourceNames=["app-settings"], verbs=["get","patch"]
Denied: create, delete, secrets, pods/exec, roles, nodes
Controls: admission protects sensitive fields; audit patches;
          image digest verified; short-lived token
Owner: payments platform team
Review: quarterly and after every controller change
~~~

A written permission contract grounds tests, code reviews, and drift alerts. If you cannot explain why a verb is needed, leave it out of the Role.

## 9. Lab A — Three Separate ServiceAccounts to Read, Edit, and Create ConfigMaps

### 9.1. Objective and Safety

This lab proves:

1. **reader** can read ConfigMaps but cannot create/edit them or read Secrets;
2. **editor** can only `get/patch/update` ConfigMap **app-settings**, never modify another name or create new ones;
3. **creator** can create new ConfigMaps in the namespace yet cannot `get/patch` without extra permissions;
4. a RoleBinding in one namespace grants no rights in another namespace.

**Prerequisites:** Test/staging Kubernetes cluster, **kubectl**, and permission to create namespaces, ServiceAccounts, Roles, RoleBindings, and ConfigMaps in the test namespace. To use **kubectl --as** or **kubectl auth can-i --as**, the operator needs admin-approved **impersonate** permission. Never request `cluster-admin` or print ServiceAccount bearer tokens if lacking impersonation permission.

**Scope:** Use namespace **rbac-lab-005**. If that namespace already exists or belongs to someone else, stop, choose another name, and update all manifests/commands consistently; **never** delete another user's namespace.

### 9.2. Create Namespace, Three Accounts, and Sample ConfigMaps

~~~bash
kubectl create namespace rbac-lab-005

kubectl -n rbac-lab-005 create serviceaccount cm-reader
kubectl -n rbac-lab-005 create serviceaccount cm-editor
kubectl -n rbac-lab-005 create serviceaccount cm-creator

kubectl -n rbac-lab-005 create configmap app-settings \
  --from-literal=MODE=baseline

kubectl -n rbac-lab-005 create configmap unrelated-config \
  --from-literal=MODE=untouched
~~~

These hold dummy data with no tokens or production details. Keep **app-settings** and **unrelated-config** separate to test name-scoped permissions.

### 9.3. Create Three Roles with Distinct Permissions

Save the manifest below as **rbac-roles-005.yaml** in a dedicated practice directory (do not write into the module documentation repository):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: cm-read-only
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: cm-edit-one
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: cm-create-only
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-reader
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: cm-reader
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: cm-read-only
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-editor
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: cm-editor
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: cm-edit-one
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-creator
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: cm-creator
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: cm-create-only
  apiGroup: rbac.authorization.k8s.io
~~~

Apply and inspect rules:

~~~bash
kubectl apply -f rbac-roles-005.yaml

kubectl -n rbac-lab-005 get role,rolebinding,serviceaccount
kubectl -n rbac-lab-005 describe role cm-read-only
kubectl -n rbac-lab-005 describe role cm-edit-one
kubectl -n rbac-lab-005 describe role cm-create-only
~~~

**Zero Secret/Pod/Deployment permissions are granted in these Roles.**

### 9.4. Test `reader` Permissions

~~~bash
# Positive: reader can read ConfigMaps.
kubectl auth can-i get configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

kubectl auth can-i list configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

# Negative: reader cannot create/modify ConfigMaps.
kubectl auth can-i create configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

kubectl auth can-i patch configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

# Negative: cannot read Secrets or cross into namespace default.
kubectl auth can-i get secrets \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

kubectl auth can-i get configmaps \
  -n default \
  --as=system:serviceaccount:rbac-lab-005:cm-reader
~~~

**Expected:** First two **yes**, next four **no**. If you encounter **cannot impersonate**, that is a permission error of the lab runner and **not** proof the ServiceAccount is denied; have an authorized admin run the check.

### 9.5. Test `editor` Permissions

~~~bash
# Only get/patch/update app-settings.
kubectl auth can-i get configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

kubectl auth can-i patch configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

# Permissions it must NOT have:
kubectl auth can-i patch configmaps \
  --resource-name=unrelated-config \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

kubectl auth can-i create configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

kubectl auth can-i list configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor
~~~

**Expected:** First two **yes**, next three **no**. Editor has **get** on one `resourceName` without **list**, so listing all ConfigMaps remains blocked. **`resourceNames` does not itself create an enumerable list of permitted objects.**

With impersonation permission and confirmation this is the lab namespace, you may test an actual patch:

~~~bash
kubectl --as=system:serviceaccount:rbac-lab-005:cm-editor \
  -n rbac-lab-005 \
  patch configmap app-settings \
  --type=merge \
  -p '{"data":{"MODE":"limited"}}'

# Read using the lab admin principal to verify the result.
kubectl -n rbac-lab-005 get configmap app-settings -o yaml
kubectl -n rbac-lab-005 get configmap unrelated-config -o yaml
~~~

**Expected:** Only **app-settings** shows **MODE: limited**; **unrelated-config** is untouched. If a real patch fails with something other than 403 (admission, field validation, network), distinguish that error from RBAC and check audits.

### 9.6. Test `creator` Permissions

~~~bash
# Positive: create any ConfigMap within the namespace.
kubectl auth can-i create configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator

# Negative: cannot get, patch, or delete ConfigMaps.
kubectl auth can-i get configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator

kubectl auth can-i patch configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator

kubectl auth can-i delete configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator
~~~

**Expected:** First command **yes**, subsequent commands **no**. `create` permission **cannot be constrained to creating only `app-settings` via `resourceNames`**; restricting names/prefixes requires an admission policy. Even `ConfigMap` creation can exhaust quotas or inject invalid config if another controller trusts new resources without source checks.

You may execute one create under the permitted identity (inside the lab namespace):

~~~bash
kubectl --as=system:serviceaccount:rbac-lab-005:cm-creator \
  -n rbac-lab-005 \
  create configmap created-by-creator \
  --from-literal=LAB=ok

kubectl -n rbac-lab-005 get configmap created-by-creator -o yaml
~~~

### 9.7. Acceptance Matrix

| Identity | get/list ConfigMap | patch app-settings | patch unrelated | create ConfigMap | get Secret | get Pod outside namespace |
| --- | --- | --- | --- | --- | --- | --- |
| **cm-reader** | Yes (get/list) | No | No | No | No | No |
| **cm-editor** | Yes, **only get app-settings** | Yes | No | No | No | No |
| **cm-creator** | No | No | No | Yes, in lab namespace | No | No |

**Test distinction:** A **no** from **kubectl auth can-i** is an authorization decision for the simulated request under that identity; it does not verify network, admission, or node filesystem blocks. A **yes** also does not guarantee the live operation will succeed if admission, quotas, or concurrency reject it.

### 9.8. Clean Up the Lab Namespace Safely

~~~bash
# ONLY if you created this namespace and it holds no one else's resources:
kubectl delete namespace rbac-lab-005
~~~

Never run cleanup if unexpected resources exist or the namespace predated the lab. This command deletes every resource in that namespace; verify ownership and save test evidence before cleaning up. Never run **kubectl delete --all -A**.

## 10. Lab B — Pod ServiceAccount and Token Mounting

**Objective:** Prove that a ServiceAccount identity is assigned to a Pod while **not necessarily mounting a token** into the container. Thus separate two questions:

- What API permissions does this identity hold under RBAC?
- Does the container process actually receive a credential to send API requests?

**Prerequisites:** Dedicated lab namespace as in Section 9 (recreate if cleaned up), with permission to create Pods/ServiceAccounts/Roles/RoleBindings. Uses a BusyBox test image; never use production tokens.

### 10.1. A Pod Not Needing the Kubernetes API

Save the following manifest as **workload-token-005.yaml** in your practice directory:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-runtime-005
  namespace: rbac-lab-005
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: app-one-config-read
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-one-config-read-binding
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: app-runtime-005
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: app-one-config-read
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Pod
metadata:
  name: app-runtime-005
  namespace: rbac-lab-005
spec:
  serviceAccountName: app-runtime-005
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Explanation:**

- The Pod sets **serviceAccountName** yet **automountServiceAccountToken: false**, so no token is automatically mounted at the default ServiceAccount mount path.
- The Role grants `get` on **app-settings**; without a token or other auth credential, the process cannot itself exercise that permission against the Kubernetes API.
- The token flag does not prevent someone authorized to edit PodSpecs from explicitly declaring a **projected serviceAccountToken volume** or altering containers. Admission policy and Pod create/patch permissions must still be guarded.

### 10.2. Verify in the Lab Environment

~~~bash
# If you cleaned up Lab A, recreate your dedicated namespace if absent:
# kubectl create namespace rbac-lab-005
# Confirm the existing namespace belongs to lab scope before applying manifests.
kubectl get namespace rbac-lab-005

kubectl apply -f workload-token-005.yaml

kubectl -n rbac-lab-005 wait \
  --for=condition=Ready pod/app-runtime-005 --timeout=90s

# Never print tokens or credential files to stdout.
kubectl -n rbac-lab-005 exec app-runtime-005 -- \
  sh -ec '
    if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
      echo "FAIL: unexpected default token mount"
      exit 1
    fi
    echo "PASS: default token not mounted"
  '
~~~

**Expected:** Prints **PASS: default token not mounted**. If an organizational admission webhook injects credentials via another mechanism, this test verifies only the default token path; inspect actual PodSpec and policies rather than assuming the container holds zero credentials.

Verify the identity **has** permission to `get` one ConfigMap yet **not** read Secrets:

~~~bash
kubectl auth can-i get configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:app-runtime-005

kubectl auth can-i get secrets \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:app-runtime-005
~~~

**Expected:** **yes** for getting `app-settings`, **no** for getting Secrets. Never mint a bearer token manually just to run RBAC tests. Without impersonation permission, ask an admin to verify; never interpret an impersonation error as **no**.

### 10.3. When an App Genuinely Needs a Token

If an application actively calls the Kubernetes API, it may need a projected ServiceAccount token with a short lifetime and proper audience. The fragment below **only illustrates** Pod configuration and is not a standalone manifest:

~~~yaml
spec:
  automountServiceAccountToken: false
  volumes:
    - name: api-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
  containers:
    - name: controller
      volumeMounts:
        - name: api-identity
          mountPath: /var/run/identity
          readOnly: true
~~~

**Points to note:**

- The token is issued under the Pod's ServiceAccount identity with matching audience/expiration; omitting `audience` uses the default audience configured for the API server. For external services outside the API server, select an audience matching the receiver and configure TokenReview/validation.
- The token inside a projected volume is a credential: restrict file/process permissions and keep it out of logs/tracing.
- **expirationSeconds** requests a short-lived token; kubelet refreshes it, and the app must re-read the token when needed instead of caching forever.
- To call the API over TLS, the app also needs the trusted CA and proper endpoint configuration. Tokens do not replace server certificates.
- **automountServiceAccountToken: false** blocks default mounting without negating an **explicitly declared volume projection**.
- Apps not needing the Kubernetes API are safest keeping tokens out of the process entirely.

### 10.4. Why Do Mounted ConfigMaps Differ from API RBAC?

Kubelet can fetch ConfigMaps/Secrets for a Pod using node/PodSpec rights and supply them via volumes or env vars. That does **not** mean the Pod's ServiceAccount has RBAC **get secrets** permission via the Kubernetes API. However, if a container can read a mounted Secret volume, the secret can still be stolen at runtime even without `get secrets` in the Role. Therefore, reviewing **PodSpecs, volume mounts, container isolation, file permissions, and API rights** are separate tasks.

## 11. RBAC Permissions and Admission: Two Independent Questions

RBAC answers **"Who may send a request to create/modify this resource type?"**. Admission/policy answers **"Is this new object or edit valid, sufficiently safe, and compliant with rules?"**.

For example, a CI controller has **create deployments** in the staging namespace. RBAC does not automatically enforce:

- Images must come from an approved registry and use a digest;
- Containers cannot be privileged or mount `hostPath` or the Docker socket;
- Pods must use a low-privilege ServiceAccount;
- Only approved namespaces/Deployment names are allowed;
- Resource requests/limits, seccomp, non-root, and `no-new-privileges` are set.

Combine **Pod Security Admission**, official admission policies/engines like Kyverno or Gatekeeper per platform, GitOps reviews, and CI controls. Multi-tenant namespaces with untrusted tenants should avoid shared privileged ServiceAccounts because creating Pods can open a path to leverage that identity.

### 11.1. Policy Design for Creating ConfigMaps by Name

RBAC **cannot** bind **create configmaps** to **resourceNames**. If business logic requires a controller to create only names starting with **generated-**, use an admission rule matching **request.operation=CREATE**, resource `configmaps`, the specific namespace, and **object.metadata.name** matching an approved prefix/regex.

~~~yaml
# Logical conditions ONLY, NOT a runnable admission engine manifest.
admissionPolicy:
  match:
    apiGroup: ""
    resource: configmaps
    namespace: rbac-lab-005
    operation: CREATE
    serviceAccount: cm-creator
  validate:
    nameStartsWith: generated-
    denyUnexpectedOwnerReferences: true
    rejectSecretsInConfigMaps: true
~~~

Making **rejectSecretsInConfigMaps** work requires concrete rules/schemas; no detector catches every value named "SECRET." Preventing secret leakage requires proper configuration hygiene and a secret manager.

### 11.2. Policy Limiting Deployment Patches to Approved Fields

A CI role allowed to patch a Deployment must be guarded by admission, GitOps, and release workflows because RBAC lacks field-level allowlists. Example checklist:

- Image name/registry/digest must match a scanned and signed artifact.
- **serviceAccountName**, **securityContext**, **hostNetwork**, **volumes**, **hostPath**, and **initContainers** cannot change outside change requests.
- Never place tokens/plaintext secrets directly in env vars.
- Sign/attest releases from reviewed commits.
- Audit who patched, from which pipeline, when, and the PodSpec diff.

**Never treat the logical YAML in this lesson as an enforced admission rule.** Implement it using your actual engine/version syntax and test both allowed and blocked requests in a test cluster.

## 12. Permissions in CI/CD and GitOps Systems

### 12.1. Pipelines Should Never Use `cluster-admin`

A CI runner rolling out Deployments in namespace **payments-prod** needs neither node admin rights, cluster-wide Secrets, nor ClusterRoleBindings. Provision a dedicated identity and narrow scope:

- `get/patch` specifically named Deployments for rollout steps where genuinely needed;
- `get` ReplicaSet/Pod/Deployment status or `watch` only required resources to wait on rollouts;
- never `get/list Secrets` when secrets are provisioned by a dedicated system;
- never `create Pod/RoleBinding/ClusterRole` without a reviewed requirement;
- short-lived tokens/credentials, separating untrusted code build jobs from deploy jobs.

### 12.2. Example Role to Only Get/Patch One Deployment

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deploy-one-app
  namespace: payments-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["payments-api"]
    verbs: ["get", "patch"]
~~~

This Role has **no** Binding yet and grants no Pod/ReplicaSet read rights for detailed rollout tracking. For a pipeline running **kubectl rollout status**, **watch** on that exact `resourceName` or related read permissions may be needed depending on client behavior; inspect audit requests before granting. **Never** add wildcards just to stop command errors.

Moreover, **patch deployment** can still alter many PodSpec fields, making admission and change reviews mandatory in prod.

### 12.3. GitOps Controller Permissions

A GitOps controller may need read/modify permissions across multiple resource types. Never assign `cluster-admin` to every instance by default; isolate controllers per namespace, application project, source repo access, scope, and resource type. If a controller must manage CRDs/ClusterRoles, those cluster-scoped permissions require independent review and auditing.

**Strategy:** Let only trusted repos govern critical resources, require protected branches/reviews, pin commits, sign artifacts where needed, and restrict the controller's API permissions. An over-privileged account paired with a compromised repo forms a dangerous attack chain.

## 13. RBAC for Secrets, Kubernetes API Proxy, and Out-of-Cluster Identities

### 13.1. Sensitive Resources Requiring Separate Review

- **secrets:** `get/list/watch` exposes Secret contents; strictly restrict and audit.
- **serviceaccounts/token:** `create` on token requests allows minting credentials for target ServiceAccounts if granted; verify subjects and audiences.
- **pods/exec**, **pods/attach**, **pods/portforward**: can become paths to read Secrets, run commands, or reach non-public services.
- **nodes/proxy**, **nodes/log**, **nodes/stats**, or node subresources per version: can reach kubelet/host management or node data.
- **roles**, **rolebindings**, **clusterroles**, **clusterrolebindings**: misconfigured permissions can let subjects elevate their own privileges.
- **certificatesigningrequests**, **certificatesigningrequests/approval**: can affect issuing certificates for sensitive identities.
- **validatingwebhookconfigurations**, **mutatingwebhookconfigurations**, **validatingadmissionpolicies**, and policy bindings: can alter admission controls if granted.
- **persistentvolumeclaims**, **volumesnapshots**: can clone sensitive data depending on CSI and subsequent mount permissions.

Organizational control matrices should assign distinct severity ratings to these resources/subresources instead of labeling all **get** rules "low-risk."

### 13.2. RBAC Does Not Grant Cloud IAM Permissions

Kubernetes ServiceAccounts and cloud workload identities/IAM can be linked via provider-specific integrations (e.g., EKS IRSA/Pod Identity, GKE Workload Identity Federation, Azure Workload Identity), yet these remain **two distinct authorization layers**.

A ServiceAccount with zero Kubernetes API permissions can still hold object storage or KMS permissions via cloud identity; conversely, a RoleBinding granting `get ConfigMap` does not grant cloud bucket access. Audit **both RBAC and IAM trusts/policies plus audience/subject claims**. Never use node IAM admin rights as a shortcut for Pods.

### 13.3. Impersonation Is a Testing Tool, Not a Default

**kubectl auth can-i --as=...** lets an authorized admin verify another identity's effective RBAC without needing that identity's token. However, **impersonate** is itself a potentially dangerous privilege; never grant it broadly to developers just for lab exercises.

Similarly, **kubectl auth can-i --list --as=...** aids reviews yet depends on authorizers, context, and impersonation rights; conclusive security assessments still require inspecting RoleBindings, ClusterRoleBindings, admission, and actual API behavior.

## 14. Implementing Secure RBAC Across the Workload Lifecycle

### 14.1. Before Deploying an Application to the Cluster

1. Inventory mandatory Kubernetes API calls, specifying every resource/subresource and verb.
2. Assign a dedicated ServiceAccount to the workload rather than `default` when elevated API access is needed.
3. Create a namespaced Role where sufficient; pair a ClusterRole with a RoleBinding when reusing namespaced rules.
4. Restrict **get** to a single name via **resourceNames** whenever feasible; use **list/watch** only when a controller must sync resources and its data exposure is acceptable.
5. Never grant **create**, **update**, **patch**, or **delete** if the app only reads.
6. Assess indirect risks from creating Pods/Deployments/Jobs/RoleBindings and available tokens/Secrets.
7. Add admission/Pod Security, network policies, TLS, runtime hardening, and image verification.
8. Run positive/negative tests before granting permissions in production namespaces.

### 14.2. Post-Deployment

- Collect API audit events recording **user.username**, **verb**, **resource**, **subresource**, **namespace**, response status, userAgent, and source IP.
- Never automatically grant extra permissions whenever a **Forbidden** error occurs; compare the request against the permission contract.
- Monitor permissions unused over long periods and propose pruning them.
- Re-review ClusterRoleBindings, wildcard permissions, and aggregate roles after every upgrade or new CRD installation.
- Verify controller image digests/SBOMs/provenance because API-privileged controllers are sensitive supply-chain assets.
- Replace/revoke credentials when a workload is compromised, ensuring TokenReview/token audience and rotation are properly designed.
- Remove RoleBindings when workloads retire; never leave orphaned identities holding permissions.

## 15. Monitoring, Alerting, and Detecting Over-Privileged Grants

| Event / signal | Risk | Action |
| --- | --- | --- |
| App ServiceAccount bound to **cluster-admin** | Potential cluster takeover | Block change, investigate binding and creator |
| Role appears with **verbs: ["*"]**, **resources: ["*"]** | Overly broad and auto-expands with new APIs | Mandatory review and narrowing |
| Adding **bind/escalate/impersonate** | Self-privilege-escalation risk | High-severity alert, verify change request |
| Business Pod calls **get/list secrets** in bulk | Data/token leak | Inspect process, audit, network, and tokens |
| Unusual workload use of **pods/exec/portforward** | Lateral movement and data access | Verify principal, timestamp, justification |
| CI patches Deployment outside release branches/windows | Unauthorized workload change | Freeze pipeline, audit GitOps and RBAC |
| Unusual SA token requests via **serviceaccounts/token** | Out-of-band credential issuance | Inspect subject, audience, and TokenRequest audit |
| Pod token used from unexpected source IP | Possible leaked token | Quarantine, review audits, rotate/restart workload |
| New **RoleBinding** points to a sensitive ClusterRole | Namespace privilege expansion | Compare against permission contract and change request |
| Role changes right after installing new CRD | Wildcard/aggregation privilege creep | Review effective rules and new capabilities |

**Log caution:** API audits can contain sensitive metadata, request bodies, or identity details. Control logging verbosity, read access, and retention; avoid exposing bearer tokens or Secret data in tickets or analytics.

### 15.1. Checking RBAC State by Scope

~~~bash
# Only within namespaces you are authorized to audit.
kubectl -n YOUR_NAMESPACE get role,rolebinding

# Cluster-scope only when the auditing principal is permitted:
kubectl get clusterrolebinding

# View effective permissions of the current principal.
kubectl auth can-i --list --namespace=YOUR_NAMESPACE
~~~

**YOUR_NAMESPACE** is a placeholder. For large permission sets or many Bindings, prefer platform-approved read-only RBAC analysis tools. Never run an automated script deleting production roles simply because `grep` matched **"*"**: confirm source, owner, and impact first.

## 16. Troubleshooting: 401, 403, `resourceNames`, and Admission

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| API returns **401 Unauthorized** | Expired token, wrong audience, invalid credential | Check authN, projected token lifecycle, clocks, and audience |
| API returns **403 Forbidden** | Authenticated yet authorizer denied | Verify verb/resource/subresource/namespace via `can-i` and audits |
| **get** one ConfigMap PASSES yet **list** FAILS | Role grants `get` without `list`, or `resourceNames` restricts it | Read Role, inspect request field selector |
| **patch app-settings** PASSES yet another name FAILS | `resourceNames` is working as intended | Verify actual target name and namespace |
| **create** with Role using `resourceNames` denied | RBAC does not restrict `create` via `resourceNames` | Separate the `create` rule and enforce names via admission |
| **patch Deployment** allowed by RBAC yet API rejects | Admission/validation/field immutability or conflict | Inspect status, audit, admission policy, and `resourceVersion` |
| Lab **--as** reports `cannot impersonate` | Lab runner lacks impersonation permission | Ask an authorized admin; do not treat as a `no` result |
| Pod has no token at default mount path | `automount` false or custom token projection | Inspect PodSpec/projected volumes; never print raw tokens |
| App has `get` permission yet cannot reach API | DNS/network/TLS/CA/token mounting differs from RBAC | Troubleshoot layers independently |
| SA holds broad rights despite narrow new Role | Another binding, ClusterRoleBinding, or aggregation | Audit all effective permissions, not just the newly created Role |
| Controller needs `watch` yet only has `list` | Missing `watch` or client requires field selector | Match exact API request/Role and `resourceNames` |
| App lacks `get Secret` yet still reads Secret content | Secret mounted via PodSpec or other credentials | Check volumes/env, API audits, Pod rights |

**Disciplined diagnostic workflow:**

1. Record identity, namespace, API group, resource, subresource, verb, and `resourceName`.
2. Distinguish **unauthenticated** requests from **insufficient permissions**; 401 is not 403.
3. Inspect API discovery, effective Roles/Bindings, and user/ServiceAccount groups.
4. Use **kubectl auth can-i** with an authorized principal rather than casually using real tokens.
5. If authorized yet operations fail, check admission, quotas, validation, TLS, and networking.
6. Grant **only the exact verb/resource/name** backed by evidence; never add `cluster-admin` to silence errors.

## 17. Runbook When a ServiceAccount Token Leaks or RBAC Is Unauthorizedly Altered

**Scenario:** An API Pod is exploited; logs show identity **system:serviceaccount:payments:api** ran **list secrets** without business need, while a new RoleBinding points to a sensitive ClusterRole.

1. **Scope the event:** Collect Pod UID, namespace, image digest, node, ServiceAccount, API request sources, timestamps, audit events, and RoleBinding objects. Never paste bearer tokens or Secret values into logs.
2. **Prevent further escalation:** Pause suspect rollouts/workloads, block new RoleBindings per change control, and audit all effective bindings plus Pod/Role/TokenRequest creation permissions.
3. **Assess exposed data:** Identify which Secrets were read, which credentials were used, outbound connections, and Pod/Deployment creation/modification activity.
4. **Revoke identity/credentials:** Remove excess permissions, delete/rotate exposed credentials, and replace Pods/tokens per procedure. For bound tokens, deleting the Pod/bound object may invalidate the token under validation rules; verify against cluster configuration and check legacy tokens.
5. **Investigate root cause:** Inspect image/app vulnerabilities, runtime events, `hostPath`, ServiceAccount mounts, cloud workload identities, and API server logs.
6. **Restore least privilege:** Build a Role matching the permission contract, run positive/negative tests before re-enabling the workload, and review admission/namespace design.
7. **Preserve evidence:** Protect API audits, manifest diffs, Git commits, image digests, and IR logs.
8. **Prevent recurrence:** Admission blocking privileged RoleBindings, TokenRequest policies, workload identity isolation, branch protection, and drift alerts.

**Never rotate only the token and declare safety while the Pod remains compromised.** Attackers can read the new token, exploit mounted Secrets, or use another cloud credential. Remediate the attack vector and review identities/access paths outside Kubernetes RBAC.

## 18. RBAC Checklist for Container DevSecOps

### Identity

- [ ] Each workload needing the API has a dedicated ServiceAccount; workloads not needing the API set **automountServiceAccountToken: false** where appropriate.
- [ ] Short-lived/projected tokens carry exact audiences; never put tokens in images, Git, CI artifacts, or logs.
- [ ] Never share privileged ServiceAccounts with untrusted Pods in the same namespace.
- [ ] Cloud IAM identities are separate from Kubernetes RBAC with independent permission reviews.
- [ ] Every ServiceAccount has a documented owner, purpose, lifecycle, and review date.

### Read, Modify, and Create Permissions

- [ ] **get/list/watch** are clearly separated; avoid `list/watch` when `get` on one name suffices.
- [ ] **create** is granted only to controllers/CI genuinely needing it; names/schemas constrained by admission if needed.
- [ ] **update/patch** target only needed resources/names, with sensitive fields guarded by admission.
- [ ] **delete/deletecollection** are granted only for specific cleanup needs with backups and audits.
- [ ] **resourceNames** is used accurately without misunderstanding `create`/`list`/`watch` limits.
- [ ] No wildcard roles or broad ClusterRoleBindings exist without approved exceptions.

### Sensitive Resources and Escalation

- [ ] Secret `get/list/watch`, TokenRequest, and Pod `create/patch` are risk-reviewed.
- [ ] **pods/exec**, **pods/portforward**, **pods/attach**, **nodes/proxy** are blocked when unneeded.
- [ ] **bind**, **escalate**, **impersonate** permissions have dedicated owners and audits.
- [ ] RoleBindings/ClusterRoleBindings are reviewed for effective granted permissions, not just role names.
- [ ] Admission/Pod Security protects `serviceAccountName`, images, `hostPath`, and `privileged`.
- [ ] Namespace/Pod labels and subject groups cannot be abused by untrusted principals.

### Verification and Operations

- [ ] Positive tests pass for every required API operation.
- [ ] Negative tests return **no** for unneeded Secret/exec/token/RBAC/node permissions.
- [ ] Impersonation errors are distinguished from target authorization results.
- [ ] CNI/network/TLS/CA are tested independently; RBAC is never treated as a firewall.
- [ ] Auditing covers RBAC binding drift, abnormal token requests, and workload patches.
- [ ] Runbooks cover revoking permissions/tokens, auditing Secrets/cloud IAM, and recovering workloads.
- [ ] CI, GitOps, backup, scanning, and monitoring controller permissions are re-reviewed after cluster upgrades.

## 19. Scenario Exercise with Rubric

**Context:** An order platform operates:

- **catalog-api:** only needs to read one ConfigMap, needing no runtime API calls if the ConfigMap is mounted.
- **price-controller:** needs to watch ConfigMaps in namespace **catalog** and patch specifically ConfigMap **price-rules**.
- **release-runner:** needs to update Deployment **catalog-api** from the pipeline after scanning/signing the image.
- **ops-dashboard:** only views Pod status and logs of authorized workloads.
- **backup-controller:** needs to manage specific namespace-scoped VolumeSnapshots per approved CSI.

Currently all use the **default** ServiceAccount bound to a broad **edit** ClusterRoleBinding; a developer proposes upgrading to **cluster-admin** due to a Forbidden error calling **pods/log**.

**Tasks:**

1. Build a matrix of `subject → resource/subresource → verb → namespace/name` for each component.
2. Explain why a **get pods/log** error does not require `cluster-admin`, and how to grant the exact subresource/verb.
3. Design RoleBindings replacing the `edit` ClusterRoleBinding; split ServiceAccounts per workload.
4. For **price-controller**, separate **list/watch** across the collection from **patch** on one `resourceName`; propose two rules if needed.
5. For **release-runner**, define admission boundaries when allowed to patch Deployments and controls preventing changes to `serviceAccountName`/`hostPath`.
6. For **catalog-api**, evaluate removing the API token mount and using a ConfigMap volume if suitable.
7. For **backup-controller**, state risks of reading sensitive snapshots and creating/mounting PVCs upon restore.
8. Write positive/negative tests using **kubectl auth can-i** and one safe execution test in a lab namespace.
9. Design alerts when someone grants **bind/escalate/impersonate** or **nodes/proxy**.
10. Write a runbook if a ServiceAccount token leaks and bindings were altered.

### Acceptance Rubric

| Criterion | Evidence |
| --- | --- |
| Proper scope | Namespace/ClusterRole/Binding used appropriately; no arbitrary `cluster-admin` |
| Read permissions | `get/list/watch` separated per need; Secrets unexposed |
| Modify permissions | `update/patch` use `resourceNames` where possible; admission constrains fields |
| Create permissions | `create` recognized as sensitive; `resourceNames` not assumed sufficient |
| Subresources | `pods/log`, `pods/exec`, `serviceaccounts/token`, and `nodes/proxy` addressed in review |
| Identity | Dedicated ServiceAccounts, accurate projected token/automount config |
| Testing | Valid tests PASS, unauthorized tests FAIL, and impersonation errors distinguished |
| Supply chain/runtime | Image/Pod Security/network policy/CI boundaries integrated |
| Operations | Audit/alerts, permission contracts, rollback, and realistic IR |

### Self-Check Questions

1. What is the difference between a ServiceAccount identity and the UID/GID running a container process?
2. Why does a RoleBinding pointing to a ClusterRole still grant permissions only inside the RoleBinding's namespace?
3. How can **get**, **list**, and **watch** expose different scopes of data?
4. Why is **patch** not inherently safer than **update** when applied to Deployments?
5. Can **resourceNames** grant **create ConfigMap** strictly for **app-settings**? What layer replaces it?
6. Why is a Role with **get secrets** high-risk even though Secret data appears in Base64?
7. Why can **create pods**, even without `get Secret`, still be dangerous?
8. How do **pods/log**, **pods/exec**, **pods/portforward**, and **nodes/proxy** differ as subresources?
9. If **kubectl auth can-i --as** returns **cannot impersonate**, can you conclude the ServiceAccount has no permissions?
10. Why is **automountServiceAccountToken: false** insufficient if a Pod still receives a manual projected token or cloud credentials?
11. In RBAC, do two RoleBindings for one SA combine permissions or does the narrower Role override the broader one?
12. When a token leaks, why must the root cause of compromise be fixed rather than merely restarting the Pod?

## 20. Reference Sources and Takeaways

**Official sources to verify syntax and behavior by Kubernetes version:**

- Kubernetes — RBAC Authorization: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Configure Service Accounts for Pods: https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/
- Kubernetes — Using RBAC Authorization: https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubectl — auth can-i: https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/

**Takeaways:**

- **Kubernetes RBAC is an allowlist of identity + verb + resource + scope.** There is no explicit deny rule overriding a broad Binding.
- **Read, modify, and create are three distinct permission tiers.** Distinguish `get/list/watch`; `patch/update`; `create/delete`; and subresource permissions.
- **`resourceNames` does not constrain `create`**, and name-constrained `list/watch` requires matching field selectors. When names or fields must be enforced during creation or updates, use admission.
- **Creating Pods or patching Deployments can open paths to run code or leverage strong ServiceAccounts.** Combine Pod Security, admission, namespace isolation, and auditing.
- **ServiceAccount tokens are credentials**, never placed in images or logs; never auto-mount tokens when applications do not need the Kubernetes API.
- **Test both permitted and denied operations** using an authorized principal, then review effective permissions, Secrets/tokens, Nodes, CI, and cloud IAM.
