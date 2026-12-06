# API Group, Resource, Subresource, and Verb in a Permission Rule

A Kubernetes operator account may be allowed to **view Pods** yet still be denied when reading **logs**; an operator may be allowed to **change the replica count via the scale subresource** yet not modify the Pod template; a ServiceAccount may **read ConfigMaps** yet not **read Secrets**. These scenarios show that Kubernetes does not authorize solely by namespace or Role name.

In **Role-Based Access Control (RBAC)**, an access request to a Kubernetes resource is typically expressed in terms of four components:

- **API group**: the API group containing the resource type.
- **Resource**: the resource type on which the API request operates, using the plural name from API discovery.
- **Subresource**: a specific capability or endpoint of a resource, written as **resource/subresource** in rules.
- **Verb**: the API action being checked, such as **get**, **list**, **watch**, **create**, **update**, **patch**, **delete**.

A **Role/ClusterRole** contains **PolicyRules** describing permissions. A **RoleBinding/ClusterRoleBinding** connects those permissions to user, group, or ServiceAccount identities. Permissions should be scoped precisely to operational needs, rather than granting **cluster-admin** every time a **Forbidden** error appears.

This lesson belongs to the **RBAC Authorization** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The goal is to deploy, update, monitor, and troubleshoot Pods, Deployments, Services, networking, storage, and autoscaling according to **desired state**, with least privilege and safe operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read, explain, and write a **PolicyRule** using **apiGroups**, **resources**, **verbs**, **resourceNames**, or **nonResourceURLs** when appropriate.
- Identify the **core API group** as the empty string **""**, distinguishing it from **apps**, **batch**, **networking.k8s.io**, **autoscaling**, and other groups.
- Distinguish **Kind**, **apiVersion**, **API group**, and **plural resource name**.
- Explain permissions on **subresources**: **pods/log**, **pods/exec**, **pods/portforward**, **deployments/scale**, **deployments/status**.
- Understand why **get pods** does not automatically grant **get pods/log**, and why updating a root resource differs from updating a subresource.
- Distinguish **get/list/watch/create/update/patch/delete/deletecollection** and the special verbs **impersonate**, **bind**, **escalate**.
- Understand the purpose and limitations of **resourceNames**, especially with **list/watch** and **create**.
- Distinguish **resource requests** from **non-resource URL requests**.
- Choose **Role/RoleBinding** or **ClusterRole/ClusterRoleBinding** with the right permission scope.
- Use **kubectl api-resources**, **kubectl auth can-i**, Events, and **Forbidden** errors to verify permissions instead of guessing.
- Recognize the differences between **authorization**, **admission**, **ResourceQuota**, schema, and workload state.
- Practice a narrow namespace-scoped lab allowing viewing of ConfigMaps and Pods/logs, while **not** allowing viewing Secrets, exec, or modifying Deployments.
- Analyze the risks of granting sensitive permissions such as **pods/exec**, **pods/portforward**, **serviceaccounts/token**, **secrets**, **bind/escalate/impersonate**.
- Write permission checklists for CI/CD, GitOps, monitoring, controllers, and support teams.

## 2. Where does RBAC sit in a Kubernetes API request?

~~~mermaid
flowchart TD
    C["kubectl / application / controller"] --> A["Authentication: who is calling the API?"]
    A --> Z{"Authorization: is the request allowed?"}
    Z -->|No| D["403 Forbidden"]
    Z -->|Yes| M["Admission / schema / quota policy"]
    M -->|Rejected| R["Request is not persisted"]
    M -->|Allowed| S["API Server accepts the object"]
    S --> K["Controllers reconcile desired state"]
~~~

**Authentication** answers "who?", based on an accepted user identity, groups, or ServiceAccount.

**Authorization** answers "is this identity allowed to perform a specific action on a specific resource/subresource?". RBAC is a common authorizer; a cluster may also configure other authorizer mechanisms in the API server.

**Admission** can mutate or reject an authorized request. Someone with **create pods** permission can still be rejected by Pod Security Admission, ResourceQuota, validation, or an admission webhook.

### 2.1. Able to read Pods but unable to view logs

~~~bash
kubectl -n demo get pod api-0
kubectl -n demo logs api-0
~~~

Permissions typically required:

~~~yaml
# View the Pod object
apiGroups: [""]
resources: ["pods"]
verbs: ["get"]

# Read Pod logs
apiGroups: [""]
resources: ["pods/log"]
verbs: ["get"]
~~~

With only the first permission, **get pod** can succeed while **logs** reports **Forbidden**. Do not grant **pods/exec** to read logs, because exec opens an interactive execution channel inside the container with much higher risk.

Some `kubectl` commands may generate additional API requests depending on version/flags. When optimizing least privilege, examine the **actual requests** and test the exact command path.

### 2.2. Why grant fine-grained permissions?

An on-call team needs:

- **get/list/watch pods** to monitor status.
- **get pods/log** to diagnose errors.
- **get services** to inspect selectors and ports.

They do not necessarily need:

- **get secrets** (credentials).
- **create pods/exec** (interacting inside containers).
- **patch deployments** (changing images/configuration).
- **create serviceaccounts/token** (requesting bearer tokens).
- **bind**, **escalate**, **impersonate** (permissions related to privilege escalation).

Separating permissions limits the blast radius of operator mistakes, leaked tokens, and out-of-process changes.

## 3. PolicyRule Structure

Example of a **Role** allowing reading Pods and logs:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

These are **two PolicyRules**. A rule describes the set of allowed API groups, resources, and verbs; a request must match the required attributes to be permitted by RBAC.

### 3.1. Fields of a rule

| Field | Example | Effect |
| --- | --- | --- |
| **apiGroups** | **[""]**, **["apps"]** | API resource group |
| **resources** | **["pods"]**, **["pods/log"]** | Resource/subresource name |
| **verbs** | **["get","list"]** | API operation |
| **resourceNames** | **["settings"]** | Specific object names for supported requests |
| **nonResourceURLs** | **["/healthz"]** | Certain non-resource endpoints, outside the resource API |

**apiGroups is not apiVersion**, **resources is not Kind**, and **verbs is not the kubectl command name**. These are authorization attributes used by the API server.

### 3.2. Field combinations are not paired by index

~~~yaml
- apiGroups: ["", "apps"]
  resources: ["pods", "deployments"]
  verbs: ["get", "list"]
~~~

Lists are not paired element-by-element by index (group[0] with resource[0]). This represents a set of group/resource/verb combinations that can match. Pairs that do not exist in the API do not automatically create new resources.

To make policies easy to audit, rules are usually split by group:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list"]
~~~

### 3.3. RBAC permissions are additive

Kubernetes RBAC follows an **additive allow** model, with no **deny** PolicyRule to subtract permissions granted by another binding:

~~~text
Binding A: get pods
Binding B: list pods
Binding C: get secrets

Effective RBAC permissions: get/list pods + get secrets.
There is no "deny get secrets" rule to subtract Binding C's permission.
~~~

When verifying least privilege, you must inventory **all Roles, ClusterRoles, and Bindings associated with the identity**, not just the newly created Role. A narrow Role **does not revoke** broad permissions already held through groups or other bindings.

## 4. API groups and how to look up resources

### 4.1. The core group is the empty string

A Pod has a manifest:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-0
  namespace: demo
~~~

but RBAC uses:

~~~yaml
apiGroups: [""]
resources: ["pods"]
verbs: ["get", "list", "watch"]
~~~

**Do not write apiGroups: ["v1"]** for Pods. The core API group uses the empty string, while **v1** is the version.

Common core resources:

- **pods**, **services**, **configmaps**, **secrets**, **serviceaccounts**.
- **persistentvolumeclaims** is a namespaced resource.
- **nodes**, **persistentvolumes**, **namespaces** belong to the core group but are cluster-scoped.
- **events** belongs to the core group; a cluster may also have the **events.k8s.io** API group depending on how clients use it.

### 4.2. Named API groups

| Manifest apiVersion | Kind | apiGroups | resources |
| --- | --- | --- | --- |
| **v1** | Pod | **[""]** | **["pods"]** |
| **v1** | Secret | **[""]** | **["secrets"]** |
| **apps/v1** | Deployment | **["apps"]** | **["deployments"]** |
| **apps/v1** | StatefulSet | **["apps"]** | **["statefulsets"]** |
| **batch/v1** | Job | **["batch"]** | **["jobs"]** |
| **batch/v1** | CronJob | **["batch"]** | **["cronjobs"]** |
| **autoscaling/v2** | HorizontalPodAutoscaler | **["autoscaling"]** | **["horizontalpodautoscalers"]** |
| **networking.k8s.io/v1** | NetworkPolicy | **["networking.k8s.io"]** | **["networkpolicies"]** |
| **networking.k8s.io/v1** | Ingress | **["networking.k8s.io"]** | **["ingresses"]** |
| **policy/v1** | PodDisruptionBudget | **["policy"]** | **["poddisruptionbudgets"]** |
| **rbac.authorization.k8s.io/v1** | Role | **["rbac.authorization.k8s.io"]** | **["roles"]** |
| **rbac.authorization.k8s.io/v1** | RoleBinding | **["rbac.authorization.k8s.io"]** | **["rolebindings"]** |
| **storage.k8s.io/v1** | StorageClass | **["storage.k8s.io"]** | **["storageclasses"]** |
| **gateway.networking.k8s.io/v1** | HTTPRoute | **["gateway.networking.k8s.io"]** | **["httproutes"]** if the CRD is installed |

**Gateway API is an extension CRD**, not installed by default on every cluster. A Role allowing **httproutes** does not install the CRDs or controller.

### 4.3. Kind and plural resource name are not the same

~~~text
Kind Deployment -> resource "deployments"
Kind Pod -> resource "pods"
Kind PodDisruptionBudget -> resource "poddisruptionbudgets"
Kind HTTPRoute -> resource "httproutes" if the CRD is installed
~~~

Do not write **resources: ["Deployment"]** just because the manifest has **kind: Deployment**. For custom resources, **group**, **plural**, **scope**, and **subresources** are defined in the CRD; do not guess from the Kind name.

### 4.4. Look up real groups/resources

~~~bash
kubectl api-resources
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources --api-group=apps
kubectl api-resources --api-group=networking.k8s.io
kubectl api-resources --api-group=rbac.authorization.k8s.io
~~~

Example output:

~~~text
NAME          SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods          po           v1           true         Pod
deployments   deploy       apps/v1      true         Deployment
~~~

Discovery commands show the **plural resource**, group/version, and scope served by the API server. Subresources may require checking detailed discovery, CRD schemas, or API documentation; do not infer from the brief output alone that all subresources appear like root resources.

### 4.5. Version is not an authorization value

~~~yaml
apiVersion: apps/v1
kind: Deployment
~~~

must be separated into:

~~~text
API group: apps
API version: v1
RBAC resources: deployments
~~~

In a PolicyRule, use **apiGroups: ["apps"]**, not **["apps/v1"]**. RBAC does not provide a field to authorize only one version of the same resource; if you need to restrict schemas/fields, use appropriate validation/admission and compatibility policies.

## 5. What is a Resource and how is it represented?

A **Resource** in RBAC is the **API resource name**, not the object name, not the YAML filename, and not the container name.

For example:

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get"]
~~~

allows **getting Deployment resources** within the scope granted by the RoleBinding/ClusterRoleBinding. It is not a specific permission for a Deployment named **deployments**, and it does not grant **get Pod**.

### 5.1. Resource type differs from object name

Consider:

~~~text
Group: apps
Resource: deployments
Namespace: shop
Object name: checkout-api
Verb: get
~~~

A get request:

~~~text
GET /apis/apps/v1/namespaces/shop/deployments/checkout-api
~~~

can match the PolicyRule:

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get"]
~~~

if the identity is bound to the Role/ClusterRole at the right scope. If you want to restrict certain operations to the **name checkout-api**, use **resourceNames** under the conditions in a later section; do not put the object name in **resources**.

### 5.2. Namespaced and cluster-scoped resources

**Pod, Service, Deployment, ConfigMap, Secret, Role, RoleBinding, PVC** are typically namespaced.

**Node, Namespace, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding** are typically cluster-scoped.

A **Role** in the **shop** namespace only grants permissions for namespaced resources in that namespace. It does not grant permission to get **nodes** cluster-wide just because `apiGroups`/`resources` appear valid.

For example, viewing Node metadata typically requires an appropriate **ClusterRole** and **ClusterRoleBinding**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: node-metadata-reader-example
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
~~~

This is only a **permission definition**; it grants access to no one until properly bound. In real environments, reading Nodes can expose infrastructure topology; do not grant cluster-scoped rights just because namespace troubleshooting needs to view Pods.

### 5.3. One rule with multiple resources

~~~yaml
- apiGroups: [""]
  resources: ["pods", "services", "configmaps"]
  verbs: ["get", "list", "watch"]
~~~

Every resource in the list receives the listed verbs. It does not mean **watch** only applies to the last resource. If you want **get Secrets without list Secrets**, split the rules and reconsider how much Secret access is actually needed.

### 5.4. Do not grant root resource permissions to fix a subresource error

An operator might have:

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get", "list"]
~~~

but when scaling a Deployment, the API request goes to **deployments/scale**. Distinguish permissions on the **root resource** from the **subresource**; adding **update deployments** may be broader than necessary and violates least privilege.

## 6. Subresource: same object, separate API endpoint and permission

A **Subresource** is a child endpoint of a resource, usually separating a specialized function so the API server can enforce schema, state, and permissions independently.

Common RBAC syntax:

~~~yaml
resources: ["<resource>/<subresource>"]
~~~

For example, **pods/log**, **pods/exec**, **deployments/scale**, **deployments/status**. The **/** character is syntactically significant in the resource string.

### 6.1. Pod logs: pods/log

~~~yaml
apiGroups: [""]
resources: ["pods/log"]
verbs: ["get"]
~~~

typically allows calling the Pod's log endpoint, for example:

~~~bash
kubectl -n shop logs checkout-api-abc123 --container=app
~~~

**get pods** does not automatically grant **get pods/log**, and **get pods/log** does not automatically grant **list pods**. Some `kubectl` invocations need to read metadata or look up Pods by label; for the workflow to function, you may need to combine **get/list pods** while still omitting **pods/exec**.

**Logs can contain sensitive data** if the application prints tokens, credentials, or personal data. Even as a read-only `get`, this permission must be approved according to log data classification.

### 6.2. Interactive exec: pods/exec

~~~yaml
apiGroups: [""]
resources: ["pods/exec"]
verbs: ["create"]
~~~

This is a permission commonly used for **kubectl exec** via the connect/upgrade endpoint:

~~~bash
kubectl -n shop exec pod/checkout-api-abc123 -- id
~~~

**Note:** The Kubernetes **create** verb here does not mean creating a new Pod object in etcd; it is the **authorization verb** for initiating an exec connection into a Pod.

Client protocol/HTTP verb behavior can change across versions. Check access reviews/audit logs for the actual connection path, and **do not grant broad exec permissions** just to fix a helper tool that stopped connecting.

**Risk:** When exec'ing into a container, the authorized user can read files inside the container, application data, mounted Secrets/token volumes, and in some cases affect the workload. **pods/exec** can be nearly as dangerous as full control over the accessible container.

### 6.3. Port-forward: pods/portforward

~~~yaml
apiGroups: [""]
resources: ["pods/portforward"]
verbs: ["create"]
~~~

This permission is typically associated with:

~~~bash
kubectl -n shop port-forward pod/checkout-api-abc123 18080:8080
~~~

Some **port-forward Service** workflows query the Service/Pod to select a Pod and then use the Pod port-forward endpoint. Port-forward is not "read-only network config viewing": it can open access to internal application ports and bypass normal Ingress/Gateway paths.

**Do not grant namespace-wide pods/portforward** to someone who only needs to read Service endpoints without assessing the risk of exposing DB/admin/debug ports.

### 6.4. Attach to container: pods/attach

~~~yaml
apiGroups: [""]
resources: ["pods/attach"]
verbs: ["create"]
~~~

This permission allows interacting with an existing container's stdin/stdout where supported by the API/client. Do not confuse it with Pod resource **get/list**, or `VolumeAttachment` in storage; this is a **Pod subresource**, not CSI volume attachment.

### 6.5. Scale: deployments/scale

~~~yaml
apiGroups: ["apps"]
resources: ["deployments/scale"]
verbs: ["get", "update", "patch"]
~~~

Used for **scale subresource** operations. For example:

~~~bash
kubectl -n shop scale deployment checkout-api --replicas=5
~~~

Depending on the client and execution path, **get/update** on the scale subresource or other permissions to read the target may be needed. Rules must match actual needs and be tested with the exact CLI version.

**Permission to update deployments/scale does not allow changing the container image or Pod template.** This is why subresources are useful for separation of duties.

Conversely, granting **patch deployments** on the root resource can allow changing many critical fields of the Deployment unless blocked by an admission policy. Do not grant root patch when only scaling is needed.

### 6.6. Status: deployments/status

~~~yaml
apiGroups: ["apps"]
resources: ["deployments/status"]
verbs: ["get", "update", "patch"]
~~~

Kubernetes controllers typically update **status** to reflect observed state, such as **availableReplicas** and **conditions**. Update/patch permissions on the **status subresource** are normally meant for the responsible controller/operator, not CI/CD accounts changing images.

**Do not grant update deployments/status** to application users just because they need to read Deployment status; **get deployments** is usually sufficient to read status in the root resource response.

Key point: **root resource** and **status subresource** are authorized on separate API endpoints. To determine exact permissions for a command or controller, read requests/audit logs rather than guessing from YAML field names.

### 6.7. Other subresources to recognize

| Subresource | Typical API group | Common verb | Purpose/risk |
| --- | --- | --- | --- |
| **pods/log** | **""** | **get** | Read logs; may contain sensitive information |
| **pods/exec** | **""** | **create** | Run commands inside a container |
| **pods/attach** | **""** | **create** | Interact with container streams |
| **pods/portforward** | **""** | **create** | Connect to Pod ports |
| **pods/ephemeralcontainers** | **""** | **update**, **patch** | Add ephemeral debug container; very sensitive |
| **pods/status** | **""** | **get**, **update**, **patch** | Observe/update Pod status |
| **deployments/status** | **apps** | **get**, **update**, **patch** | Deployment controller status |
| **deployments/scale** | **apps** | **get**, **update**, **patch** | Replica count via scale API |
| **statefulsets/scale** | **apps** | **get**, **update**, **patch** | Scale StatefulSet |
| **replicasets/scale** | **apps** | **get**, **update**, **patch** | Scale ReplicaSet |
| **serviceaccounts/token** | **""** | **create** | Request bearer token via TokenRequest; very sensitive |
| **nodes/proxy** | **""** | **get** and request-dependent verbs | Proxy to node/kubelet; broad privilege, avoid granting unnecessarily |

This table lists important examples; it is **not an exhaustive catalog or a guarantee that every API/kubectl version uses the exact same verb**. For CRDs, subresources depend on how the CRD and controller are defined.

### 6.8. Distinguish resourceNames from subresource

These two are different:

~~~yaml
# Subresource of Pod, not the name of a Pod:
resources: ["pods/log"]

# Only the Pod object named api-0 (when supported by the operation):
resourceNames: ["api-0"]
~~~

To restrict reading logs specifically to Pod **api-0** by name, you may need both **resources: ["pods/log"]** and **resourceNames: ["api-0"]**. Pod names created by a Deployment usually change during rollouts, so fixed name restrictions can break observability after Pod replacement.

## 7. Verb: the action actually checked

An RBAC **verb** is a **Kubernetes authorization verb**. It maps to actions on API resources, but does not match `kubectl` subcommand names or HTTP verbs one-to-one in every protocol.

### 7.1. Common verbs

| Verb | Common meaning | Example need |
| --- | --- | --- |
| **get** | Read **one** object by name | View a specific ConfigMap, read a Pod |
| **list** | List objects in collection scope | View Pods in a namespace |
| **watch** | Receive a stream of changes via the watch API | Controller/monitor updates when objects change |
| **create** | Create a resource or invoke certain connect/token subresource operations | Create Pod, pods/exec, serviceaccounts/token |
| **update** | Send a replace-style object update | PUT update Deployment/scale |
| **patch** | Partially modify an object/subresource | PATCH Deployment template or scale |
| **delete** | Delete one object by name | Delete a test Pod |
| **deletecollection** | Delete a collection of objects via API | High impact, usually unnecessary |
| **impersonate** | Send requests under an allowed user/group/SA identity | Controlled debugging/auditing |
| **bind** | Allow binding a Role/ClusterRole under anti-escalation checks | Sensitive when modifying RBAC |
| **escalate** | Allow creating/modifying a Role/ClusterRole with higher permissions than currently held per API conditions | Very sensitive |
| **approve**, **sign** | Specialized verbs for certain workflows like CSR | Grant only per API-specific protocol |

Do not assume **get** automatically includes **list** or **watch**. Each verb is an independently grantable permission.

### 7.2. get vs. list and watch

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get"]
~~~

Someone with this permission can fetch a ConfigMap **when knowing its name** within the bound scope, but does not automatically have permission for:

~~~bash
kubectl -n shop get configmaps
kubectl -n shop get configmaps --watch
~~~

Listing requires **list**, and watching requires **watch** (which may also perform an initial list request depending on the client). For controllers, `get` alone is usually insufficient to maintain a cache/informer, because informers need `list`/`watch`.

### 7.3. update vs. patch

~~~yaml
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["update"]
~~~

differs from:

~~~yaml
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["patch"]
~~~

**update** typically corresponds to replacing an object via PUT, while **patch** corresponds to PATCHing fields by patch type (JSON Patch, Merge Patch, Strategic Merge Patch, or Server-Side Apply depending on the endpoint).

Some **kubectl apply** invocations perform `create` when the object does not exist and `patch`/`update` when it already exists, depending on client mode and API interactions. **Do not write a Role with only patch and claim every kubectl apply will definitely succeed.** Check the exact `create`/`update`/`patch` operations of the pipeline in use.

### 7.4. delete vs. deletecollection

~~~yaml
verbs: ["delete"]
~~~

is not synonymous with:

~~~yaml
verbs: ["deletecollection"]
~~~

**deletecollection** can delete large numbers of resources in a single collection request. Do not grant it if CI/CD only needs to delete a single named Deployment/Pod during rollback.

`kubectl` commands may delete individual objects by name or perform collection-level API operations depending on flags/client; check actual audit/API logs.

### 7.5. One CLI command may require multiple verbs

~~~bash
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop logs deployment/checkout-api
kubectl -n shop scale deployment/checkout-api --replicas=4
~~~

Depending on the `kubectl` version and API path:

- **rollout status** typically needs to read/watch the Deployment and the status updated by the controller.
- **logs deployment/...** needs to find a matching Pod and then read **pods/log**.
- **scale** may read the target/scale object and update the scale subresource.

**kubectl command docs are not the sole specification of RBAC.** Use **kubectl auth can-i**, audit logs, and test with the actual user/ServiceAccount to find the minimal set of rights.

## 8. Wildcard verbs/resources/API groups: easy to over-permission

You can write:

~~~yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["*"]
~~~

but this is an **all-encompassing permission today and risks covering newly added resources/subresources in the future**. In a namespaced Role bound by a RoleBinding, it remains confined to that namespace, yet it is still powerful enough to control many sensitive resources in the namespace.

### 8.1. Wildcards are not the way to fix Forbidden errors

If CI/CD fails to create a Deployment, **do not grant * on all resources**. Identify:

- Correct group: **apps**.
- Correct resource: **deployments**.
- Actual verb: **create**, **patch**, or **update**.
- Correct namespace and binding.
- Whether the pipeline also reads/watches Pods or Events.

### 8.2. Future CRD risk

A ClusterRole with:

~~~yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["get", "list", "watch"]
~~~

can grant read access to newly installed CRDs later, including resources containing sensitive internal data if they match the wildcard. Effective permissions **expand whenever the API surface changes**, even without the administrator editing the Role.

For a controller that needs a specific CRD, specify that exact group and plural resource:

~~~yaml
apiGroups: ["example.platform.io"]
resources: ["workloadpolicies"]
verbs: ["get", "list", "watch"]
~~~

This is an illustrative fictional group/resource and does not exist automatically in a cluster. **Look up the actual CRD** before putting it into production manifests.

## 9. resourceNames: restricting object names, not label selectors

**resourceNames** is a list of allowed object names for **API operations where a resource name can be identified**.

Example reading only the ConfigMap named **public-settings**:

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["public-settings"]
verbs: ["get"]
~~~

With an appropriate namespace binding, the granted identity can **get public-settings**, but does not automatically get permission to get **private-settings**.

### 9.1. Resource type differs from resourceNames

~~~yaml
# API object type
resources: ["configmaps"]

# Specific object name
resourceNames: ["public-settings"]
~~~

Example:

~~~bash
kubectl -n shop get configmap public-settings
kubectl -n shop get configmap private-settings
~~~

The rule above matches only the **get public-settings** request, not the second one.

**resourceNames does not support prefixes/wildcards or label selectors** like **app=checkout**. If you need to restrict create/update by labels, fields, or naming conventions, use namespace partitioning, admission policies, or another suitable authorization mechanism rather than writing expressions in `resourceNames`.

### 9.2. list/watch requires a metadata.name field selector

A rule:

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["public-settings"]
verbs: ["get", "list", "watch"]
~~~

does not mean the user can **list all** ConfigMaps. For **list/watch** restricted by name, the request must include a matching **metadata.name field selector** so authorization can evaluate the object name.

~~~bash
# Does not match resourceNames if listing the collection without filtering by name:
kubectl -n shop get configmaps

# Querying the collection selecting only public-settings:
kubectl -n shop get configmaps \
  --field-selector=metadata.name=public-settings

kubectl -n shop get configmaps --watch \
  --field-selector=metadata.name=public-settings
~~~

Results also depend on client API interactions; understand the authorization rules before concluding something is broken. A named GET **kubectl get configmap public-settings** may be allowed even when an unfiltered collection list is denied.

### 9.3. Do not use resourceNames to restrict create

For **create**, authorization typically evaluates the collection endpoint before a resource name exists in a named-request sense. Therefore, **RBAC does not support restricting create solely via resourceNames**. **deletecollection** is likewise not restricted like a named delete.

The following configuration **does not achieve the expectation** of "only allowed to create ConfigMap public-settings":

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["public-settings"]
verbs: ["create"]
~~~

If you want a policy ensuring objects are created only with valid names:

- Use an **admission policy** checking `metadata.name`/labels.
- Use a dedicated namespace and narrow Role.
- Delegate resource creation through a validating controller.
- Use GitOps review/approval instead of letting operators create arbitrarily.

### 9.4. Pod names change across rollouts

~~~yaml
apiGroups: [""]
resources: ["pods/log"]
resourceNames: ["checkout-api-abc123"]
verbs: ["get"]
~~~

A Deployment can create a new Pod **checkout-api-def456**. Log permissions hardcoded to the old name will not grant log access for the new Pod. If observability by Deployment is needed, use **namespace-scoped logs permissions** or a logging backend that manages identity/tenant authorization, rather than trying to grant RBAC by Pod label selectors.

## 10. Role, ClusterRole, and Binding: permission scope

A Role/ClusterRole defines **what can be done**, while a RoleBinding/ClusterRoleBinding attaches permissions to **who** and at the appropriate scope.

~~~mermaid
flowchart TD
    ID["User / Group / ServiceAccount"] --> RB["RoleBinding in shop"]
    RB --> R["Role in shop"]
    ID --> RCB["RoleBinding in shop -> ClusterRole"]
    RCB --> CR["Reusable ClusterRole"]
    ID --> CB["ClusterRoleBinding cluster-wide"]
    CB --> CR
~~~

### 10.1. Role + RoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
~~~

This is the model for granting permissions **within shop**. ServiceAccount **app-reader** must exist if workloads use it; `roleRef` points to Role **config-reader** in the `shop` namespace.

### 10.2. ClusterRole + RoleBinding

A ClusterRole can be used as a reusable permission template:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: read-pods-shared
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods-shop
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: read-pods-shared
~~~

**The ClusterRole exists at cluster level, yet the RoleBinding grants permissions for namespaced resources only within shop.** There is no permission to view Pods across all namespaces unless another corresponding binding exists.

### 10.3. ClusterRole + ClusterRoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: cluster-observer-binding-example
subjects:
  - kind: Group
    name: platform-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: cluster-observer
~~~

This is only a **sample Binding**; ClusterRole **cluster-observer** must exist and be approved separately. A ClusterRoleBinding can grant namespaced permissions across the entire cluster along with cluster-scoped permissions if the ClusterRole contains them.

**Do not grant a ClusterRoleBinding just to read Pods in one namespace.**

### 10.4. ServiceAccount subject has its own namespace

A RoleBinding in **shop** can reference ServiceAccount **deploy-bot** in the **automation** namespace:

~~~yaml
subjects:
  - kind: ServiceAccount
    name: deploy-bot
    namespace: automation
~~~

The ServiceAccount retains its identity **system:serviceaccount:automation:deploy-bot**, while permissions from the RoleBinding apply within **shop**. This is how one ServiceAccount can be granted permissions across multiple namespaces via multiple RoleBindings; cross-namespace bindings should be audited.

### 10.5. RoleBinding does not grant cluster-scoped resources

A ClusterRole with **get nodes** bound only by a **RoleBinding** in `shop` **does not grant cluster-wide get nodes permissions**. A RoleBinding is strictly namespace-scoped; reading cluster-scoped resources requires appropriate cluster-scoped permissions/bindings.

### 10.6. roleRef is immutable

The **roleRef** field of a RoleBinding/ClusterRoleBinding is **immutable**. To switch to a different Role/ClusterRole, you must normally delete and recreate the Binding (or create a new binding) under a review/audit workflow, rather than updating `roleRef` directly on the existing object.

### 10.7. A Role without a Binding grants no permissions

~~~yaml
kind: Role
metadata:
  name: namespace-viewer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
~~~

A Role is only a policy object. If the ServiceAccount still gets 403, inspect **subjects**, **roleRef**, namespace, and bindings; do not hastily broaden verbs/resources.

## 11. nonResourceURLs: endpoints outside the resource API

Certain API server endpoints are non-resource URLs:

~~~text
/healthz
/livez
/readyz
/version
/metrics
~~~

They **are not checked like get pods or get deployments**, but instead use **nonResourceURLs** with supported verbs.

Example ClusterRole granting only specific health endpoints:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: apiserver-health-checker-example
rules:
  - nonResourceURLs: ["/healthz", "/livez", "/readyz"]
    verbs: ["get"]
~~~

**These are Kubernetes API server health endpoints**, not application Pod probes or Service HTTP endpoints.

### 11.1. API server /metrics differs from metrics.k8s.io

The API server's **/metrics** is a non-resource endpoint that can expose operational telemetry; do not grant it broadly.

Meanwhile, the aggregated **metrics.k8s.io** exposes a resource API, for example:

~~~yaml
apiGroups: ["metrics.k8s.io"]
resources: ["pods"]
verbs: ["get", "list"]
~~~

This rule (if the Metrics API is installed) is for **PodMetrics resources**, not **get /metrics** permission.

### 11.2. URL wildcards also carry risk

Non-resource URL rules can use wildcard/prefix patterns per API semantics. If granted too broadly, users may access additional endpoints or new ones introduced after upgrades. Declare only endpoints actually needed.

### 11.3. Cluster scope

Non-resource URL requests **have no namespace**; do not expect a namespaced RoleBinding to grant them like a Pod API request. Usually **ClusterRole + ClusterRoleBinding** with a restricted identity is required.

Do not use `nonResourceURLs` permissions to access your own application's health endpoint over a Service; that is application/network traffic, not Kubernetes API Server non-resource authorization.

## 12. Custom resources and CRD subresources

When an operator/extension installs a **CustomResourceDefinition (CRD)**, a new API group and plural resource name can appear. Example of a hypothetical CRD:

~~~yaml
spec:
  group: example.platform.io
  names:
    kind: WorkloadPolicy
    plural: workloadpolicies
  scope: Namespaced
  versions:
    - name: v1
      served: true
      storage: true
      subresources:
        status: {}
~~~

If this CRD is actually installed, permission to view the root resource could be:

~~~yaml
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies"]
  verbs: ["get", "list", "watch"]
~~~

Operator permission to update status could be:

~~~yaml
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies/status"]
  verbs: ["get", "update", "patch"]
~~~

This is a **hypothetical CRD for illustration**, not a complete CRD file to apply. Only subresources supported by the API can be invoked; do not assume every CRD has **/status** or **/scale**.

### 12.1. Why do operators often need the status subresource?

A typical operator:

1. Reads the custom resource containing **desired state**.
2. Creates/updates managed Deployments, Services, or ConfigMaps using its dedicated controller account.
3. Updates **status.conditions** to record reconciliation results.

Separation of responsibilities:

~~~yaml
# User/operator deploys spec per granted permissions
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies"]
  verbs: ["get", "create", "patch", "update"]

# Controller updates observed status
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies/status"]
  verbs: ["get", "patch", "update"]
~~~

**Do not grant the controller update on the entire custom resource** if it only needs to patch status, unless the implementation truly requires it.

### 12.2. CRD scale subresource requires its own schema

If a CRD defines a **scale** subresource with proper JSON paths/schema, HPA or compatible clients can operate on **workloadpolicies/scale**. Otherwise, adding an RBAC rule **resources: ["workloadpolicies/scale"]** does not create that endpoint.

### 12.3. Gateway API, Karpenter, and metrics API

Groups such as:

~~~text
gateway.networking.k8s.io -> httproutes, gateways
karpenter.sh -> nodepools, nodeclaims (when supported)
metrics.k8s.io -> metrics resources (when the aggregated API is installed)
~~~

exist only when the cluster has the corresponding CRDs/aggregated APIs. An RBAC grant with the right group/resource **does not install the controller, create the CRD, or make the dataplane work**.

**Inspect API discovery and CRD schemas on the actual cluster** before copying policies from another cluster. Avoid using wildcards to work around missing resource types.

## 13. Sensitive permissions and privilege escalation

### 13.1. get/list Secrets

~~~yaml
apiGroups: [""]
resources: ["secrets"]
verbs: ["get", "list"]
~~~

An authorized caller can read Secret objects within the binding's scope, including the `data` field usually shown in base64. **Base64 is encoding, not encryption.**

Even **get** on a named Secret is a sensitive permission, while **list** across many Secrets significantly widens data exposure. Do not grant `get/list secrets` to a support role that only needs Pod events/logs.

### 13.2. create Pods and indirect Secrets access

An identity without **get secrets** that has **create pods** in a namespace may, in certain configurations, create a Pod mounting a Secret in the same namespace and read the file from inside the new container. Similarly, permission to modify a Deployment's Pod template can introduce a different container/image/volumeMounts into the workload.

Therefore:

- **create/update/patch Pods and Deployments** must be treated as sensitive permissions.
- Use **namespace isolation**, admission policies, Pod Security, image policies, and tenant RBAC.
- Do not treat denying `get secrets` as complete protection if creating/exec'ing into Pods holding credentials is still allowed.
- Review **pods/exec**, **pods/attach**, **pods/ephemeralcontainers**, **pods/portforward** across all support roles.
- Maintain audits and approvals for production debug sessions.

### 13.3. serviceaccounts/token

~~~yaml
apiGroups: [""]
resources: ["serviceaccounts/token"]
verbs: ["create"]
~~~

Permission to call **TokenRequest** can issue a bearer token representing a ServiceAccount within allowed bounds. If that ServiceAccount has broad permissions, the token can be used to call APIs matching that identity/audience, so this must be treated as a **critical entry point in the permission model**.

**create serviceaccounts/token** permission differs from **create serviceaccounts**. When an automation tool genuinely needs TokenRequest, restrict namespaces/target names and audience/TTL per platform security; avoid granting it namespace-wide just to debug a `kubectl` command.

### 13.4. impersonate: acting under another identity

~~~yaml
apiGroups: [""]
resources: ["serviceaccounts"]
verbs: ["impersonate"]
~~~

This is an example of a **very sensitive** permission. If granted too broadly, a user can send requests under another ServiceAccount's identity via API impersonation. Impersonating **users**, **groups**, or **serviceaccounts** has corresponding RBAC resource representations; target identities should be restricted with **resourceNames** or supported platform policies where appropriate.

**Do not grant cluster-wide impersonate permission to someone who only wants to run `kubectl auth can-i --as`.** Have authorized admins run access reviews or use an appropriately authorized checking mechanism.

### 13.5. bind and escalate: anti-self-escalation controls

Kubernetes includes privilege-escalation prevention when a user creates/modifies a **Role/ClusterRole** or creates a **RoleBinding/ClusterRoleBinding**. Normally, users cannot create a Role containing permissions they do not already hold, or bind to a higher-privilege Role, unless conditions are met or special verbs are granted.

Two verbs:

- **escalate:** allows bypassing checks in certain Role/ClusterRole creation/modification scenarios; very sensitive.
- **bind:** allows binding to a Role/ClusterRole under specified conditions; also very sensitive.

For example, an admin may grant permission to bind **one specific ClusterRole** per policy, rather than all ClusterRoles:

~~~yaml
apiGroups: ["rbac.authorization.k8s.io"]
resources: ["clusterroles"]
resourceNames: ["approved-deployer"]
verbs: ["bind"]
~~~

**Do not copy this rule to CI/CD without review.** Someone with `create` on RoleBindings/ClusterRoleBindings plus `bind` on a high-privilege Role can grant that Role to themselves or others within the applicable scope.

### 13.6. Permissions on /proxy, ephemeralcontainers, and debug

Certain subresources open sensitive connections:

- **pods/exec**: run commands inside a container.
- **pods/attach**: attach streams.
- **pods/portforward**: connect to internal ports.
- **pods/ephemeralcontainers**: add debug containers.
- **nodes/proxy**: can proxy to kubelet/node APIs; major risk.

Do not grant these permissions to fix **kubectl logs** or metrics errors. A permission that sounds "observational" at the CLI layer can enable deep runtime interaction.

### 13.7. RBAC is not the only security boundary

A real-world design has multiple layers:

~~~mermaid
flowchart TD
    ID["Authentication / identity"] --> RB["RBAC / authorization"]
    RB --> AD["Admission / quotas / Pod Security"]
    AD --> NET["NetworkPolicy, firewall, TLS"]
    NET --> FS["Filesystem permissions / Secret mounts"]
    FS --> AUD["Audit, monitoring, incident response"]
~~~

RBAC does not protect Secret files baked into an image, written to logs, or mounted world-readable. Nor does it replace NetworkPolicy, TLS, image signing, security contexts, and cloud provider IAM locks.

## 14. Lab: Intentionally scoped read-only Role

The lab uses the **rbac-rule-lab** namespace, a ServiceAccount **observer-sa**, two non-sensitive ConfigMaps to test **resourceNames**, one Role, and one RoleBinding. The goal is to observe the difference between:

- **get configmaps** restricted by **resourceNames**.
- **get/list pods** to view Pod metadata.
- **get pods/log** to read logs if a matching Pod exists in the namespace.
- **no** permission for **get secrets**, **create pods/exec**, **patch deployments**, or **create serviceaccounts/token**.

**The lab does not actually need a running Pod/container** because PolicyRules can be checked through the authorization API. Create no real credentials, do not use ServiceAccount tokens to log in, do not modify production resources, and require no Node or ClusterRoleBindings.

### 14.1. Lab prerequisites

- An **authorized lab/staging** Kubernetes cluster; confirm the right `kubectl` context before applying.
- Permission to create your own namespace or an assigned safe namespace.
- The operator has **create/update configmaps, serviceaccounts, roles, rolebindings** in the lab namespace, and permission to **bind** the appropriate permissions under the API server's privilege-escalation checks.
- To use **--as** to impersonate the ServiceAccount during tests, the operator needs **impersonate permission** authorized by the organization. This permission **must not be granted just to complete the lab**.
- `cluster-admin` is not needed for the lesson content itself; required RBAC depends on how the cluster allocates permissions to learners.
- You may stop at manifest analysis and **SelfSubjectAccessReview** for the current identity if you lack permissions to edit RBAC or impersonate.

**Safety rule:** If any preflight permission is missing, stop at that step and ask the platform team for an appropriate lab scope; do not modify system ClusterRoles/ClusterRoleBindings to bypass it.

### 14.2. Step 1 — Check context and namespace

~~~bash
kubectl config current-context

kubectl auth can-i create namespaces
kubectl create namespace rbac-rule-lab

kubectl auth can-i create configmaps -n rbac-rule-lab
kubectl auth can-i create serviceaccounts -n rbac-rule-lab
kubectl auth can-i create roles.rbac.authorization.k8s.io -n rbac-rule-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n rbac-rule-lab
~~~

If **rbac-rule-lab** already exists and holds someone else's resources, **do not overwrite it**; choose a new namespace you own or ask the platform team for a dedicated name.

**kubectl auth can-i create roles** only checks the basic verb/resource; creating a Role with permissions exceeding your current permissions is still subject to **RBAC escalation prevention**. Therefore, `can-i` returning **yes** for `create roles` does not guarantee every Role manifest can be created.

### 14.3. Step 2 — Save rbac-rule-lab.yaml

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer-sa
  namespace: rbac-rule-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: public-settings
  namespace: rbac-rule-lab
data:
  message: "demo-public"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: private-settings
  namespace: rbac-rule-lab
data:
  message: "demo-not-confidential"
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: limited-observer
  namespace: rbac-rule-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: limited-observer-binding
  namespace: rbac-rule-lab
subjects:
  - kind: ServiceAccount
    name: observer-sa
    namespace: rbac-rule-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: limited-observer
~~~

**Design explanation:**

- **public-settings** and **private-settings** contain only non-sensitive test data. The name `private-settings` is for testing denial by `resourceName`, not a real Secret.
- **observer-sa** is a ServiceAccount that does not auto-mount tokens into Pods, and the lab **does not create a Pod** using that ServiceAccount.
- The first rule targets **configmaps** and restricts **resourceNames: ["public-settings"]**.
- The second rule allows getting/listing Pod metadata, without granting create/update/delete on Pods.
- The third rule grants **get pods/log** to illustrate a separate subresource.
- No **secrets**, **pods/exec**, **pods/portforward**, **deployments**, or **serviceaccounts/token** appear in the rules.
- The **RoleBinding** in the `rbac-rule-lab` namespace binds only ServiceAccount `observer-sa` in that namespace.

**Note on the name private-settings:** RBAC has no field marking an object "secret" by name. It is blocked in this lesson because **resourceNames only contains public-settings**, not because its name includes the word `private`.

### 14.4. Step 3 — Dry-run and apply

~~~bash
kubectl apply --dry-run=server -f rbac-rule-lab.yaml
kubectl apply -f rbac-rule-lab.yaml

kubectl -n rbac-rule-lab get serviceaccount observer-sa
kubectl -n rbac-rule-lab get role limited-observer -o yaml
kubectl -n rbac-rule-lab get rolebinding limited-observer-binding -o yaml
~~~

If the server returns:

~~~text
Forbidden: attempt to grant extra privileges ...
~~~

that may be **RBAC privilege-escalation prevention**, not a manifest syntax error. Even with `create roles/rolebindings` permission, a user **cannot grant permissions they do not hold** when anti-escalation conditions are not met. **Do not request the `escalate` verb or `cluster-admin` just to bypass this error**; ask an authorized administrator to apply it in the lab namespace.

If `apply` fails, do not mark the lab as successfully executed. The policy explanation can still be learned by reading the YAML.

### 14.5. Step 4 — Identify the ServiceAccount identity

The ServiceAccount has a Kubernetes identity of the form:

~~~text
system:serviceaccount:rbac-rule-lab:observer-sa
~~~

Default ServiceAccount groups may exist depending on the authentication mechanism:

~~~text
system:serviceaccounts
system:serviceaccounts:rbac-rule-lab
system:authenticated
~~~

**Effective permissions can be broader than the newly created Role** if the cluster already grants other bindings to those groups/identities. In the lab, expected negative tests only hold if **no broad permissions come from elsewhere**.

### 14.6. Step 5 — Test under an authorized identity

**Execute only if the operator is permitted to impersonate this identity per cluster policy.** Do not create real tokens, and do not print JWTs or secrets.

~~~bash
kubectl auth can-i get configmaps \
  --resource-name=public-settings \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i get configmaps \
  --resource-name=private-settings \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i list configmaps \
  --resource-name=public-settings \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

**Expected when no other bindings exist:**

~~~text
get configmaps/public-settings -> yes
get configmaps/private-settings -> no
list configmaps with resourceName public-settings -> yes
~~~

**If running `--as` returns Forbidden related to impersonation**, the result does not mean "`observer-sa` lacks ConfigMap permission". It likely means **the operator is not allowed to impersonate**. Stop and ask the security/platform team to perform an authorized access review; do not mint impersonating tokens as a workaround.

### 14.7. Step 6 — Check root resource and separate subresource

~~~bash
kubectl auth can-i get pods \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i list pods \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i get pods/log \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i create pods/exec \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i create pods/portforward \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

Expected:

| Action | Expected result if only lab Role applies | Reason |
| --- | --- | --- |
| **get pods** | yes | Rule `pods/get` |
| **list pods** | yes | Rule `pods/list` |
| **get pods/log** | yes | Rule `pods/log/get` |
| **create pods/exec** | no | `pods/exec` not granted |
| **create pods/portforward** | no | `pods/portforward` not granted |

Even though **get pods/log** is permitted by RBAC, the lab has no Pod to view logs from. **Authorization `yes` does not prove a Pod exists or that an app has produced logs.**

### 14.8. Step 7 — Test ungranted sensitive permissions

~~~bash
kubectl auth can-i get secrets \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i list secrets \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i patch deployments.apps \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i patch deployments/scale \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i create serviceaccounts/token \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

All are expected to return **no** if no other grants exist. You do not need to create a Secret, Deployment, or token to ask these authorization questions.

**Do not attempt real requests to prove denial** if they involve reading Secrets, opening exec, or modifying production Deployments. An access review suffices for the learning step.

### 14.9. Step 8 — Understand the difference between a check and a real operation

With an identity authorized to impersonate and a lab namespace:

~~~bash
kubectl -n rbac-rule-lab get configmap public-settings \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

can succeed.

However:

~~~bash
kubectl -n rbac-rule-lab get configmaps \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

can be Forbidden because **list lacks a `metadata.name` field selector** matching `resourceNames`.

How to constrain the collection:

~~~bash
kubectl -n rbac-rule-lab get configmaps \
  --field-selector=metadata.name=public-settings \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

**Explanation:** The CLI sends requests, while the API server evaluates the request's resource/verb/name. The fact that a SelfSubjectAccessReview/SAR allows a named resource does not mean the client is permitted to fetch the entire collection.

### 14.10. Step 9 — Controlled Role changes

To illustrate separation of duties, analyze (applying is not required) the following rule:

~~~yaml
- apiGroups: ["apps"]
  resources: ["deployments/scale"]
  resourceNames: ["checkout-api"]
  verbs: ["get", "update"]
~~~

When bound in an appropriate namespace, it can grant permission to scale the **named Deployment** via the subresource without allowing the user to change the image on the root Deployment.

**Do not add this rule to the lab Role without a `checkout-api` Deployment and approval.** For the lesson's goal, understanding the structure suffices; there is no need to create a heavy Deployment just to test scaling.

### 14.11. Step 10 — Properly scoped cleanup

~~~bash
kubectl -n rbac-rule-lab delete rolebinding \
  limited-observer-binding --ignore-not-found

kubectl -n rbac-rule-lab delete role \
  limited-observer --ignore-not-found

kubectl -n rbac-rule-lab delete serviceaccount \
  observer-sa --ignore-not-found

kubectl -n rbac-rule-lab delete configmap \
  public-settings private-settings --ignore-not-found
~~~

Only delete the **rbac-rule-lab** namespace if you created it yourself, have permission, and are certain it contains no resources belonging to others. **Do not delete system ClusterRoles or ClusterRoleBindings.**

If GitOps manages these objects, update the desired-state source to prevent the controller from recreating the Role/Binding after cleanup.

## 15. Runbook: troubleshooting 403 Forbidden by exact component

When a tool reports **Forbidden**, instead of adding wildcards, systematically identify the **identity, group, resource, subresource, verb, namespace, and binding**.

~~~mermaid
flowchart TD
    E["API request gets Forbidden"] --> I["Which user/group/SA is the Identity?"]
    I --> A["Find API group and plural resource"]
    A --> S{"Is there a subresource?"}
    S -->|Yes| SR["Write exact resource/subresource"]
    S -->|No| RR["Use root plural resource"]
    SR --> V["Determine authorization verb"]
    RR --> V
    V --> N["Namespace and resourceName"]
    N --> B["List Roles/ClusterRoles and Bindings"]
    B --> T["can-i / access review with right identity"]
    T --> C{"Does RBAC allow it?"}
    C -->|No| F["Request least-privilege permission, review"]
    C -->|Yes| O["Check admission, quota, schema, network, or runtime"]
~~~

### 15.1. Read the Forbidden error instead of guessing

Example error:

~~~text
Error from server (Forbidden):
pods "checkout-api-abc123" is forbidden:
User "system:serviceaccount:shop:support-bot"
cannot get resource "pods/log"
in API group "" in the namespace "shop"
~~~

It provides the components:

| Extracted from error | Meaning |
| --- | --- |
| **system:serviceaccount:shop:support-bot** | Authenticated identity accepted |
| **cannot get** | Verb checked is `get` |
| **pods/log** | Resource is the logs subresource, not root `pods` |
| **API group ""** | Core group |
| **namespace shop** | Request namespace |
| **checkout-api-abc123** | Target object name of the request |

This is why you should not grant **get secrets** or **create pods/exec** to fix a `get pods/log` error: those two permissions do not match the request.

### 15.2. Identify the workload's identity

Which ServiceAccount does a Pod use?

~~~bash
kubectl -n shop get pod <pod-name> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl -n shop get serviceaccount <sa-name> -o yaml
~~~

If `spec.serviceAccountName` is not declared, the Pod normally uses the namespace's **default** ServiceAccount, depending on configuration/admission. Do not assume the Pod uses the Deployment's name or the `kubectl` operator's identity.

**The person running kubectl with kubeconfig** and **the Pod's ServiceAccount** can be two different identities. A command succeeding from a laptop does not prove a Java program inside the Pod has the same permissions.

### 15.3. Check permissions of the identity itself

~~~bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i create pods/exec -n shop
kubectl auth can-i patch deployments.apps -n shop
~~~

Do not pass **--as** if you only want to check the current identity. **kubectl auth can-i** normally sends a **SelfSubjectAccessReview** asking the API server about the requesting identity's permissions.

If you need to check another identity, only do so when authorized to impersonate:

~~~bash
kubectl auth can-i get pods/log \
  -n shop \
  --as=system:serviceaccount:shop:support-bot
~~~

**Forbidden due to lacking impersonate permission** is the tester's error, not evidence that `support-bot` lacks logs permission. When not permitted to impersonate, ask an administrator to run a controlled **SubjectAccessReview** or perform the check on your behalf.

### 15.4. Verify whether Role/RoleBinding are actually attached

~~~bash
kubectl -n shop get roles,rolebindings
kubectl -n shop describe rolebinding <binding-name>
kubectl -n shop get role <role-name> -o yaml
~~~

When suspecting a ClusterRole:

~~~bash
kubectl get clusterrole <clusterrole-name> -o yaml
kubectl get clusterrolebinding <binding-name> -o yaml
~~~

Commands reading cluster-scoped objects require separate RBAC. If not granted, do not try to obtain broad permissions; ask the platform/security team to inventory bindings.

Verify:

- Do **subjects.kind/name/namespace** match the SA identity?
- Does **roleRef.kind/name/apiGroup** point to an existing Role/ClusterRole?
- Which **namespace** is the RoleBinding in?
- Is there a broad group binding covering the identity?
- Is the API group **""** or **apps**?
- Is the resource **pods/log** or accidentally written as **pods**?
- Is the verb **get** or accidentally only **list**?
- Is **resourceNames** accidentally excluding the object or causing an unfiltered list to mismatch?

### 15.5. can-i --list does not replace testing specific actions

~~~bash
kubectl auth can-i --list -n shop
~~~

can be useful to see the permissions the API can summarize for the current identity. However, **resourceNames**, non-resource URLs, permissions from other authorizers, and context details may require an **action-specific access review**.

When policies matter, ask each question explicitly:

~~~bash
kubectl auth can-i get configmaps \
  --resource-name=public-settings -n shop

kubectl auth can-i list configmaps -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i patch deployments/scale -n shop
~~~

**"I have `get configmaps` permission" does not prove you have `list`/`watch` or `create` permissions on them.**

### 15.6. Distinguish RBAC denials from post-authorization errors

| Symptom | Layer to inspect | Example |
| --- | --- | --- |
| **403 Forbidden: cannot get resource pods/log** | Authorization/RBAC | Missing `get pods/log` |
| **403 Forbidden: cannot impersonate** | Caller's authorization for `--as` | Lacking impersonation permission |
| **403: attempt to grant extra privileges** | RBAC privilege escalation prevention | Role/Binding has permissions beyond caller's |
| **403 from Pod Security/Admission** | Admission or custom policy | Privileged Pod rejected |
| **Quota exceeded** | ResourceQuota/admission | Namespace exceeded CPU/Pod limits |
| **NotFound** | Wrong name/namespace or non-existent resource | Get Pod with wrong name |
| **Invalid/schema validation** | API schema, wrong field/format | Unknown field in object |
| **ImagePullBackOff** | Kubelet/registry | RBAC allowed creating Pod, image pull failed |
| **FailedMount** | Kubelet/CSI/source | Pod created but mount failed |
| **HTTP 401 Unauthorized** | Authentication, credential/audience/expiry | Invalid token |
| **Network timeout/TLS error** | Network/Service/CNI/certificate | Request did not reach API server |

Do not conclude **RBAC lacks permissions** just because kubelet failed to start a container or the resource does not exist. Read the error message, Events, and logs at the right layer.

## 16. PolicyRule matrix for common tasks

The tables below **are not Roles to apply directly**; they describe initial requirements to verify against real requests.

| Task | Group/resource | Verbs typically needed | Not automatically included |
| --- | --- | --- | --- |
| View one Pod | **"" / pods** | **get** | `pods/log`, `pods/exec` |
| List Pods | **"" / pods** | **list** | `watch`, get logs |
| Watch Pods | **"" / pods** | **watch** (may list at startup) | update Pod |
| Read logs | **"" / pods/log** | **get** | `exec`, `portforward` |
| Exec into Pod | **"" / pods/exec** | **create** per API path | Direct `get Secrets`, though can read mounted Secrets |
| Port-forward Pod | **"" / pods/portforward** | **create** per API path | Read logs |
| Attach stream | **"" / pods/attach** | **create** | Update Deployment |
| Add ephemeral container | **"" / pods/ephemeralcontainers** | **patch/update** | Create new Pod |
| Get Deployment | **apps / deployments** | **get** | Scale/write |
| Rollout restart Deployment | **apps / deployments** | **patch** on Pod template | separate scale patch |
| Scale Deployment | **apps / deployments/scale** | **get/update/patch** per client | Modify container image |
| Update Deployment status | **apps / deployments/status** | **update/patch** | Modify spec |
| Get Job | **batch / jobs** | **get** | View Job Pod logs |
| View HTTPRoute | **gateway.networking.k8s.io / httproutes** | **get/list** | Modify Gateway/Route |
| Modify NetworkPolicy | **networking.k8s.io / networkpolicies** | **create/patch/update** | Modify cloud firewall |
| Read PodMetrics | **metrics.k8s.io / pods** | **get/list** | Get API server `/metrics` |
| Read Secret | **"" / secrets** | **get** | Implicit use of other Secrets |
| Request SA token | **"" / serviceaccounts/token** | **create** | Create ServiceAccount object |
| Create RoleBinding | **rbac.authorization.k8s.io / rolebindings** | **create** plus binding/escalation checks | Arbitrarily bind any ClusterRole |
| Read Namespace | **"" / namespaces** | **get/list** via cluster scope | Read all Secrets in all namespaces |

### 16.1. Deployment automation: separate permissions

A pipeline deploying new versions typically needs:

- **get** to read current state.
- **create** if the resource does not yet exist.
- **patch** or **update** depending on apply/replace method.
- **get/list/watch** Deployment/Pods to wait for rollout and report status.
- **get services/configmaps** if the pipeline checks dependencies.

Do not automatically grant:

- **get/list secrets**, if the pipeline does not actually need to read credentials.
- **pods/exec**, if not debugging inside containers.
- **roles/rolebindings** or **bind/escalate**, if not authorized to administer RBAC.
- **update deployments/status**, if status is written by the Deployment controller.

**Security note:** **patch deployments** on the root resource is still very powerful: someone with this permission can change images, environment variables, or volume mounts, indirectly opening Secret read access without proper admission/tenant isolation.

### 16.2. Application controller: separate get/list/watch and write

A controller typically needs:

~~~yaml
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies/status"]
  verbs: ["get", "patch", "update"]
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["get", "list", "watch", "create", "patch", "update"]
~~~

This is a **sample assuming** the controller actually manages Deployments and the installed WorkloadPolicy CRD. If the controller only observes, do not grant `create`/`patch`. If it only manages certain resource names, consider `resourceNames` on suitable verbs, keeping in mind **create cannot be restricted by name via RBAC**.

Do not grant wildcard **apiGroups:["*"], resources:["*"], verbs:["*"]** just because an operator is called a "cluster controller".

### 16.3. Monitoring stack

An agent observing Pod metrics may need:

~~~yaml
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["metrics.k8s.io"]
  resources: ["pods"]
  verbs: ["get", "list"]
~~~

However, **scraping API server `/metrics`** is a separate non-resource endpoint, and **scraping app metrics via Service/Pod IP** is a matter of application network/TLS/auth rather than just RBAC `get Pod`.

Monitoring Pod metadata does not mean the agent should read Secrets or exec.

### 16.4. Log-reading support role

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

This is often a starting point for on-call support within a granted namespace. However, if logs contain PII/credentials, this permission must still go through data classification review.

### 16.5. GitOps controller and Server-Side Apply

A GitOps controller may use **Server-Side Apply**, which issues PATCH requests to the API resource. It may also need create/get/list/watch/delete depending on resource lifecycle and reconciliation strategy.

**Do not conclude "uses apply so only needs create" or "only needs patch on all objects"** without inspecting which API endpoints the controller actually calls. For ClusterRoles/RoleBindings managed by GitOps, **RBAC anti-escalation checks** also require a dedicated ownership architecture.

## 17. Least-privilege policy for a Java application using the Kubernetes API

A Java application may use a Kubernetes client to:

- Read a ConfigMap containing configuration.
- Watch Pod metadata in its own namespace.
- Read Service endpoints for advanced discovery.
- Update the status of a CRD managed by its own operator.

In many cases, however, **the application does not need to call the Kubernetes API directly**: Service DNS, ConfigMap/Secret volumes, the Downward API, readiness probes, and logging pipelines can provide the needed data without a broadly privileged token.

### 17.1. Determine API requests before granting a Role

Example Java service that only needs to read **ConfigMap public-settings**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
~~~

If the application uses a **watch informer** to auto-refresh, it may need **list/watch** depending on API client behavior. When using `resourceNames`, a matching **metadata.name fieldSelector** is required; if a framework always lists the entire namespace without allowing a custom field selector, the Role above may not suffice for that framework.

This is the difference between **the application's actual API requirements** and **assuming `get` on one name suffices for every Kubernetes Java library**.

### 17.2. ServiceAccount in a Pod

~~~yaml
spec:
  serviceAccountName: checkout-api-sa
  automountServiceAccountToken: false
~~~

If the application does not need the Kubernetes API, **automountServiceAccountToken: false** prevents mounting the default token. If it genuinely needs the API, the application must have a proper token/audience, trusted TLS endpoints, and minimal RBAC. Declaring `serviceAccountName` **does not automatically grant get/list/watch** without a Binding.

**Do not use a namespace admin ServiceAccount or a broadly privileged default SA** just for a Java app to read one ConfigMap.

### 17.3. Having a valid token does not mean valid permissions

When a Java Kubernetes client receives:

~~~text
HTTP 401 Unauthorized
~~~

check authentication: token expiry, audience, issuer, TLS/endpoint, and ServiceAccount identity.

When the client receives:

~~~text
HTTP 403 Forbidden
~~~

read the group/resource/verb/namespace message and verify the RoleBinding. Do not modify root kubeconfig or create long-lived tokens to fix a Role missing `get`.

### 17.4. ResourceNames is not a dynamic selector

If a Java client needs to watch all Pods with label **app=checkout**, RBAC does not allow granting watch permissions filtered by label selector using `resourceNames`. Solutions may require:

- A dedicated namespace for the application/tenant.
- An intermediary controller/service with broader read permissions exposing a controlled API.
- Extended API server authorization policies/admission logic per organizational requirements.
- A logging/metrics backend enforcing identity and tenant scoping.

**Do not put a label selector into `resourceNames`** expecting the Kubernetes API server to restrict RBAC by label.

## 18. Auditing and regression testing of permissions

### 18.1. Before adding a verb

Answer:

1. Which workflow is blocked?
2. Which identity is actually sending the request?
3. Which API group does the request target?
4. Which plural resource, and is there a subresource?
5. Which verb is being checked?
6. Which namespace/resourceName?
7. Is the current binding a RoleBinding or ClusterRoleBinding?
8. If added, does this permission create an indirect path to read Secrets, create Pods, or exec?
9. Will changes be verified via access reviews and audit logs afterward?
10. Is there a plan to roll back permissions or revoke credentials if granted in error?

### 18.2. Test not only "allowed", but also "denied"

A regression test suite should specify both positive and negative requirements:

| Identity | Action | Expected |
| --- | --- | --- |
| observer-sa | get public-settings | Allow |
| observer-sa | get private-settings | Deny |
| observer-sa | get pods | Allow |
| observer-sa | get pods/log | Allow |
| observer-sa | create pods/exec | Deny |
| observer-sa | create pods/portforward | Deny |
| observer-sa | get secrets | Deny |
| observer-sa | patch deployments | Deny |
| observer-sa | create serviceaccounts/token | Deny |
| deploy-bot (if defined) | patch an approved deployment resource | Per policy |
| deploy-bot | escalate clusterroles | Deny except for designated administrators |

**Expected Deny only holds when the identity receives no broad permissions from another binding.** Tests on a real cluster must account for full effective permissions, not just the Role under evaluation.

### 18.3. Proper logging/auditing

API server audit logs can provide:

- User/groups/ServiceAccount.
- Verb, API group/resource/subresource.
- Namespace/resourceName.
- Request URI, status code, and timestamp.
- Authorization decisions/reasons per configured audit pipeline.

Audit records can contain sensitive data or infrastructure metadata, so appropriate **redaction/retention/access policies** are needed. Never paste raw audit logs containing bearer tokens or Secret bodies into public documents.

### 18.4. Managing RBAC changes with GitOps

Roles and Bindings are also desired state:

~~~text
Git commit / PR review
  -> PolicyRule changed
  -> Admission/escalation checks
  -> RBAC objects reconciled
  -> Access review positive/negative
  -> Audit + rollback readiness
~~~

A manual **kubectl patch Role** can be overwritten by GitOps. Conversely, accidentally deleting a RoleBinding can break a running service that depends on the Kubernetes API.

When revoking permissions, check active tokens/credentials and application caching in practice; RBAC changes normally affect new authorization decisions, but do not undo data already read earlier.

## 19. Pre-grant PolicyRule review checklist

### Correct group and resource

- [ ] Was the API group looked up from **apiVersion/API discovery**?
- [ ] For the core group, did you use **apiGroups: [""]** instead of **["v1"]**?
- [ ] Does **resources** use the lowercase plural API name?
- [ ] Did you avoid confusing Kind **Deployment** with resource **deployments**?
- [ ] If it is a CRD, have you verified the CRD group/plural/scope and subresources actually exist?
- [ ] Did you accidentally use **apiGroups: ["*"]** just because you haven't looked up the right group?
- [ ] Is the resource namespaced or cluster-scoped, and does the binding have the right scope?

### Correct subresource and verb

- [ ] Does the workflow specifically need **pods/log** rather than just **pods**?
- [ ] Did you distinguish **pods/exec**, **pods/attach**, **pods/portforward** from logs?
- [ ] If only scaling a Deployment, did you use **deployments/scale** appropriately instead of patching the Pod template?
- [ ] If only reading status, did you avoid unnecessarily granting **update deployments/status**?
- [ ] Are verbs clearly separated between **get/list/watch**, especially for informers?
- [ ] Do **update** and **patch** match the exact API operations emitted by the client/CI/CD?
- [ ] Is **deletecollection** genuinely needed, or only **delete** on named objects?
- [ ] Did you accidentally grant **pods/ephemeralcontainers** to regular support users?
- [ ] Are **serviceaccounts/token**, **nodes/proxy**, **bind**, **escalate**, or **impersonate** included without justification?
- [ ] Are **verbs: ["*"]** or **resources: ["*"]** used outside review scope?

### Correct object, namespace, and binding

- [ ] Does **resourceNames** restrict to exact allowed names?
- [ ] Is it understood that list/watch with `resourceNames` needs a **metadata.name field selector**?
- [ ] Are you trying to use `resourceNames` to restrict **create/deletecollection**?
- [ ] Do dynamic Pod names across Deployment rollouts break fixed `resourceNames`?
- [ ] Is the **RoleBinding** in the exact namespace where permissions are granted?
- [ ] Does **roleRef** point to the right Role/ClusterRole without needing to change an immutable field?
- [ ] Does **subjects** specify the exact ServiceAccount namespace/name or group/user identity?
- [ ] Is a ClusterRoleBinding being used when namespace-scoped RoleBindings would suffice?
- [ ] Does a ServiceAccount have bindings in other namespaces or broad groups expanding its policy?
- [ ] Were permissions for cluster-scoped resources like `nodes` reviewed separately?

### Security and verification

- [ ] Have you analyzed whether **create pods/patch deployments** enables indirect Secret access?
- [ ] Have you checked whether logs/debug/port-forward could expose credentials or internal admin ports?
- [ ] Have you distinguished RBAC permissions from admission/ResourceQuota/Pod Security?
- [ ] Did you run **positive access reviews** for required tasks?
- [ ] Did you run **negative access reviews** for tasks that must be forbidden?
- [ ] If using **--as**, does the tester hold valid impersonation permission?
- [ ] Are Role/Binding changes audited and covered by a GitOps rollback plan?
- [ ] Did you check token audience/expiry, ServiceAccount identity, and workload namespace on 401/403?
- [ ] Is there periodic policy review when new CRDs, controllers, operators, and API versions are added?

## 20. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`apiGroups: [v1]` is the core group" | The core group must be written as the empty string **""** |
| "`apps/v1` must be copied verbatim into `apiGroups`" | Use only the group **apps**, without the version |
| "`resources: [Deployment]` is right because Kind is Deployment" | Use the plural **deployments** |
| "`resources` is the object name" | `resources` is the API resource type; **resourceNames** is the name |
| "Groups and resources pair by index" | Within a rule, values form a set of matching permission combinations |
| "`get` includes `list`/`watch`" | These are three separate verbs |
| "`get Pod` lets you view logs" | Logs are **pods/log** with separate permissions |
| "`get Pod` allows exec" | Exec is **pods/exec**, typically verb `create` |
| "`create pods/exec` creates a new Pod" | It is a connect action via a subresource |
| "`create Pods` is completely harmless without `get Secrets`" | Pods can indirectly mount/read Secrets |
| "`port-forward` is purely Service observation" | It can reach internal ports, including admin/debug endpoints |
| "`patch Deployment` only changes replicas" | Root patch can modify image/template; scale has its own subresource |
| "`get Deployment` allows updating Deployment status" | Status update is a separate subresource/verb |
| "`watch` only needs `get`" | `watch` is its own verb; clients may need `list+watch` |
| "`kubectl apply` only needs `create`" | Depending on resource existence, client mode, and API calls, it may need `patch`/`update` |
| "`update` and `patch` are the same in RBAC" | Two independent verbs |
| "`delete` includes `deletecollection`" | Two different verbs |
| "`resourceNames` selects by label selector" | Only object names, does not filter by labels |
| "`resourceNames` restricts creating objects to one name" | Do not use `resourceNames` to restrict `create` |
| "`resourceNames + list` allows listing the whole collection" | Requires a matching `metadata.name` field selector |
| "A broad Role without a Binding still takes effect" | A Role must be bound to grant permissions |
| "A ClusterRole always grants cluster-wide permissions even with a single-namespace RoleBinding" | RoleBinding restricts namespaced permissions to that namespace |
| "A RoleBinding can grant cluster-scoped `get nodes`" | Cluster-scoped resources require an appropriate cluster-scoped binding |
| "A Binding cannot use a ServiceAccount from another namespace" | A RoleBinding can reference a ServiceAccount from another namespace |
| "`roleRef` can be changed freely when editing a RoleBinding" | `roleRef` is immutable |
| "RBAC has a deny rule to remove permissions from another binding" | RBAC is additive allow |
| "A narrow Role can revoke a previously granted `cluster-admin` permission" | No; the broad binding must be revoked |
| "`nonResourceURLs` are application URLs behind a Service" | They are API server non-resource endpoints |
| "`GET /metrics` is the same as `metrics.k8s.io` pods" | Non-resource `/metrics` differs from the aggregated Metrics API |
| "Every CRD automatically has `/status`" | Depends on the CRD definition/implementation |
| "Adding a Role for HTTPRoute installs Gateway API" | RBAC does not install CRDs/controllers |
| "403 is always RBAC" | There are also admission, policies, quotas, and other layers |
| "401 and 403 both mean missing RoleBinding" | 401 is typically authentication; 403 is typically authorization/policy |
| "`kubectl auth can-i --as` is harmless and anyone can use it" | Requires `impersonate` permission, a sensitive privilege |
| "Having `create roles` lets you create a Role with any permission" | Kubernetes enforces RBAC anti-escalation checks |
| "`bind` and `escalate` are routine CI/CD permissions" | These are special, high-risk verbs |
| "A ServiceAccount with a token automatically has API permissions" | RBAC/bindings still determine permissions |
| "A one-line `kubectl` command only needs one permission" | The client may emit multiple API requests |
| "Granting wildcards is easy to maintain and won't expand later" | New API surfaces can widen wildcard permissions |
| "A Role with only `get pods/log` is guaranteed completely safe" | Logs may contain sensitive data |
| "A negative test doesn't need to check other bindings" | Permissions can add up from multiple RoleBindings/ClusterRoleBindings |

## 21. Self-check questions

1. What questions do the four components **API group, resource, subresource, verb** answer in an API request?
2. Why does a Pod's **apiVersion: v1** correspond to **apiGroups: [""]**?
3. How is **apps/v1** in a Deployment manifest translated into `apiGroups`/`resources`?
4. How do Kind, plural resource, and object name differ?
5. Why can **get pods** succeed while **get pods/log** returns Forbidden?
6. Which authorization verb do subresources **pods/exec**, **pods/attach**, and **pods/portforward** typically use?
7. Why is **create pods/exec** not equivalent to **create pods**?
8. How do **deployments/scale** and **deployments/status** differ from the root Deployment resource?
9. When only increasing replicas, why avoid granting root Deployment `patch` if the scale subresource can be used?
10. Name the verbs to distinguish among `get`, `list`, and `watch`. Why do informers usually need more than `get`?
11. How do `update` and `patch` differ in HTTP/API operations and RBAC?
12. Is **deletecollection** automatically allowed when a user has the `delete` verb?
13. Which API groups typically contain Jobs, NetworkPolicies, StorageClasses, and Roles?
14. How do you use `kubectl` to view plural resources, group/version, and `NAMESPACED`?
15. For a new CRD, why should you not guess the plural resource/subresource from its Kind?
16. Why does an unbound **Role** not grant permissions to a ServiceAccount?
17. A RoleBinding in namespace `shop` binds a ClusterRole with `get pods`: where can the user get Pods?
18. When is a ClusterRoleBinding needed instead of a RoleBinding?
19. Can a RoleBinding in namespace `shop` attach to a ServiceAccount in namespace `automation`?
20. Why can a RoleBinding's `roleRef` not be freely changed via update?
21. What does **resourceNames: ["public-settings"]** restrict?
22. Why can an unfiltered list of ConfigMaps be denied even if the Role grants `list` with `resourceNames`?
23. Which field selector makes `list`/`watch` with `resourceNames` work?
24. Can `resourceNames` be used to restrict `create ConfigMap` to only the name `public-settings`? If not, what tool should be used?
25. Why does restricting `pods/log` by Pod name easily break after a Deployment rollout?
26. What types of requests use **nonResourceURLs**, and how do they differ from `metrics.k8s.io`?
27. Why does a namespaced RoleBinding not grant permission for non-resource `/metrics`?
28. When a new CRD is added to an API group, how can wildcard `resources` expand permissions?
29. Why do **get secrets** and **list secrets** require different security reviews?
30. What risk can someone with `create pods` but no `get secrets` still introduce?
31. What security impact does **create serviceaccounts/token** have?
32. Which mechanisms do **impersonate**, **bind**, and **escalate** relate to?
33. Why does having `create roles` alone not guarantee creating a Role containing permissions you do not hold?
34. How do a ServiceAccount receiving 401 from a Java client and one receiving 403 differ?
35. When `kubectl auth can-i --as` reports Forbidden due to impersonation, does that prove the target SA lacks permissions?
36. For CI/CD using `kubectl apply`, which API verbs might be needed depending on resource state?
37. Why is root `patch Deployment` a permission that can indirectly read Secrets?
38. How do you audit all bindings increasing a ServiceAccount's effective permissions?
39. Why avoid using a wildcard RoleBinding/ClusterRoleBinding just to fix a `pods/log` error?
40. In the lab, why can `observer-sa` view `public-settings` but not `private-settings`?
41. If the lab only has one Role yet a negative test returns `yes`, what will you investigate?
42. If a controller needs to update CRD status, which resource/subresource should be granted permissions?
43. When the API server rejects a request due to Pod Security or ResourceQuota, will adding RBAC definitely fix it?
44. If a Java app only needs Service DNS and a ConfigMap projected volume, does it strictly need a ServiceAccount token mounted and RBAC API access?
45. What minimum information must be recorded in a runbook when handling a 403 Forbidden error?

**Key Takeaways:** **Kubernetes RBAC checks identity and permissions by API group, resource or subresource, verb, namespace, and resource name where applicable.** The core group is **""**, resources use **plural names**, subresources are written **resource/subresource**, and verbs like **get/list/watch/create/update/patch** are **distinct** permissions. **Role/ClusterRole** defines permissions, while **RoleBinding/ClusterRoleBinding** determines subjects and scope. Do not use **wildcards** or **cluster-admin** to fix Forbidden errors when you can pinpoint **pods/log**, **deployments/scale**, or a smaller API rule. Always test both **allowed permissions and permissions that must be denied**, pay attention to **resourceNames, privilege escalation, ServiceAccounts, Secrets, and debug subresources**, and manage RBAC changes according to desired state.
