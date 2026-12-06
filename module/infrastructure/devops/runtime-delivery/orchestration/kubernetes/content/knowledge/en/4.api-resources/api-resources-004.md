# Identity with name, namespace, UID, and an Object's Lifecycle

In Kubernetes, a Deployment named **web**, a Service named **web**, and a Pod named **web** can be three completely different resources. Two ConfigMaps both named **settings** can coexist in two namespaces, yet deleting and recreating a ConfigMap named **settings** in the same namespace causes Kubernetes to assign a **new UID**. The three fields **metadata.name**, **metadata.namespace**, and **metadata.uid** answer three distinct questions: *what is the resource called*, *which scope does it belong to*, and *which exact existence instance of the object is this*.

This is foundational knowledge in the **API and Objects** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. When deploying Pods, Deployments, and Services, or monitoring networking, storage, scheduling, RBAC, and autoscaling, you must pinpoint the exact object that the API server, controllers, and kubelet are acting upon. This lesson emphasizes the **desired state** principle and safe operational practices: a successful write command does not guarantee the workload is Ready; a familiar-looking resource name does not guarantee it still represents the same earlier object.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **name**, **namespace**, and **UID** and how they work together to identify a Kubernetes API object.
- Recognize **namespaced** and **cluster-scoped** resources; access the right resource using its namespace and object type.
- Explain the roles of **generateName**, **creationTimestamp**, **resourceVersion**, **generation**, and **deletionTimestamp**.
- Describe the lifecycle of creating, reading, updating, reconciling, requesting deletion, and permanently removing an object.
- Understand why **finalizers** can keep an object in the Terminating state and how **ownerReferences** relate to garbage collection.
- Use **kubectl** to verify that a UID stays unchanged across updates yet changes when an object is deleted and recreated.
- Analyze common issues such as wrong namespace, update conflicts, recreated Pods, and objects stuck deleting.

## 2. What Is a Kubernetes Object?

Kubernetes represents cluster state using **API objects**. An object submitted to the Kubernetes API typically contains these sections:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: staging
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27.5
~~~

| Component | Role |
| --- | --- |
| **apiVersion** | API version and group of the object, e.g., **apps/v1** |
| **kind** | Object type, e.g., **Deployment**, **Pod**, **Service** |
| **metadata.name** | Name used to reference the object within its resource type and corresponding namespace |
| **metadata.namespace** | Namespace owning the resource if the resource type is namespaced |
| **metadata.uid** | System-assigned identifier for a **specific existence instance** of the object |
| **metadata.labels** | Labels for selecting, grouping, and organizing resources |
| **spec** | Desired state, if the object type has `spec` |
| **status** | Observed state, if the object type has `status` |

**Not every object has both `spec` and `status`.** For example, ConfigMap uses **data** to store configuration and does not have `spec` like a Deployment. Likewise, server-managed metadata such as `uid` and `creationTimestamp` appear after the object is successfully created.

A Kubernetes object is not synonymous with a process or container. A Deployment is an API object describing workload configuration, while the controller creates a ReplicaSet, the ReplicaSet controller creates Pods, and kubelet manages the actual containers.

## 3. metadata.name: Human-Readable Name, Unique Within the Right Scope

**metadata.name** is the name of an object in the Kubernetes API. Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: application-config
  namespace: staging
data:
  logLevel: info
~~~

Inside the **staging** namespace, Kubernetes will not allow creating a second ConfigMap also named **application-config** while the first exists. However, you can still have:

- ConfigMap **application-config** in the **production** namespace.
- Secret **application-config** in the **staging** namespace.
- Service **application-config** in the **staging** namespace.

This works because name uniqueness is evaluated **within the scope of the resource type/API resource and corresponding namespace**. A standalone name cannot pinpoint an object without knowing its resource type and scope.

### 3.1. Name Is Not a Permanent Identity

Kubernetes allows reusing a name **after the previous object has been completely deleted**. Example:

~~~text
10:00  ConfigMap staging/application-config exists, UID = A
10:05  Delete ConfigMap with UID = A
10:06  Create ConfigMap with same name staging/application-config, UID = B
~~~

Name and namespace are unchanged, yet **A and B are two different objects**. Therefore, a long-running tracking system, controller, or audit tool must compare UIDs if it needs to confirm it is referencing the exact same existence instance.

If a create operation collides with an existing object's name, the API typically returns **AlreadyExists**. If the old resource is still undergoing deletion and has not vanished from the API, that name is not yet freed for creating a new object.

### 3.2. Naming Rules

Kubernetes applies DNS-based naming rules to many resources, though specific requirements can vary by kind. Names typically use lowercase letters, numbers, hyphens, and in some types periods are allowed; Services and Pods can have different constraints. Do not assume every resource shares identical length limits and allowed character sets.

Examples of readable names:

~~~text
web
web-api
orders-worker
application-config
~~~

Choose stable names reflecting the application's role; use **labels** to represent version, environment, or attributes that change over time. Do not pack temporary state into names unless there is a clear operational need.

### 3.3. generateName: Letting the API Server Generate Names

The **metadata.generateName** field lets you declare a prefix instead of a fixed name:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  generateName: temporary-config-
  namespace: staging
data:
  mode: test
~~~

When sending a **CREATE** request, the API server generates a unique name with this prefix, such as **temporary-config-xxxxx**. This pattern fits objects needing independent instances, such as one-off Jobs or controller-created Pods.

Do not use **kubectl apply** as a long-term management workflow for manifests that only specify `generateName`; apply needs to identify a concrete object to reconcile subsequent updates. With this pattern, use **kubectl create -f** and record the name returned by the server. Never rely on a predicted suffix.

## 4. metadata.namespace: Naming and Governance Boundary

A **Namespace** is a logical scope organizing multiple Kubernetes resources within one cluster. For namespaced resources, the same name can exist across multiple namespaces:

~~~text
ConfigMap staging/application-config
ConfigMap production/application-config
Service   staging/web
Service   production/web
~~~

Namespaces are useful for separating environments, application groups, RBAC permissions, ResourceQuotas, and scoped policies. However, **a namespace by itself does not guarantee network isolation or absolute security**. Restricting traffic requires proper networking/NetworkPolicy configuration; restricting API actions requires exact RBAC rules.

### 4.1. Namespaced and Cluster-Scoped

| Scope | Examples | How Identified |
| --- | --- | --- |
| **Namespaced** | Pod, Deployment, Service, ConfigMap, Secret, Job, Role, RoleBinding | Resource type + namespace + name |
| **Cluster-scoped** | Node, Namespace, PersistentVolume, ClusterRole, ClusterRoleBinding | Resource type + name, no namespace |

A **Namespace** itself is a cluster-scoped object. There is no nested namespace mechanism in standard Kubernetes APIs: a path like **department/team/application** is not interpreted by Kubernetes as three namespace levels.

You can query the API server directly to see which resource types belong to namespaces:

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

The scope of a **CustomResourceDefinition (CRD)** is chosen when defining the resource: custom resources can be Namespaced or Cluster-scoped. Do not guess from the kind name.

### 4.2. Default Namespace and Context Selection

These commands have different meanings:

~~~bash
kubectl get configmaps
kubectl -n staging get configmaps
kubectl -n production get configmaps
kubectl get configmaps --all-namespaces
~~~

The first command uses the current context's namespace, or **default** if the context specifies none. Never assume your shell points to production or staging merely based on your working directory.

Verify before making changes:

~~~bash
kubectl config current-context
kubectl config view --minify
kubectl auth can-i update configmaps -n staging
~~~

If a manifest specifies **metadata.namespace: staging** while the command targets another namespace, depending on the operation `kubectl` may report a namespace mismatch. Specify the namespace clearly in the manifest or consistently pass **-n**; avoid mixing two conflicting sources.

### 4.3. Namespace in the API URL

For a Deployment named **web** in namespace **staging**, the corresponding API path is:

~~~text
GET /apis/apps/v1/namespaces/staging/deployments/web
~~~

Meanwhile, a Node named **worker-1** is a cluster-scoped resource:

~~~text
GET /api/v1/nodes/worker-1
~~~

These paths show that **namespace is part of the resource path** when an API resource is namespaced. Moving an existing object to a different namespace is not a standard metadata edit; the practical approach is creating the object in the target namespace and managing workload, data, and access migration.

## 5. metadata.uid: Identity of an Existence Instance

A **UID (Unique Identifier)** is assigned by the API server when creating an object. Throughout the lifecycle of **that same object**, the UID stays unchanged across updates. If completely deleted and another object is created with the same kind, namespace, and name, the new object receives a **different UID**.

Abbreviated example output of a GET call:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: application-config
  namespace: staging
  uid: 5a47a244-1fc7-4d5f-9a8b-19a3f398bce6
  creationTimestamp: "2026-11-29T01:00:00Z"
  resourceVersion: "10452"
data:
  logLevel: info
~~~

The UID in the YAML snippet is illustrative only. **Do not declare arbitrary UIDs when creating new objects**; let Kubernetes assign them.

| Property | When Updating the Same Object | After Complete Deletion and Recreation with Same Name |
| --- | --- | --- |
| **metadata.name** | Preserved | Old name can be reused |
| **metadata.namespace** | Preserved for namespaced objects | Same namespace can be used |
| **metadata.uid** | **Preserved** | **New UID** |
| **metadata.creationTimestamp** | Preserved | New creation timestamp |
| **metadata.resourceVersion** | Changes when stored state changes | Assigned to new object; not an identifier |
| **metadata.generation** | May increment when desired state changes, depending on kind | Starts anew per resource semantics |

### 5.1. UID Solves Name Reuse Over Time

Suppose a controller receives an event that Pod **web-abc** was deleted. Later, another Pod is created with the same name. If the controller only stored the **namespace/name** string, it could confuse the old event with the current Pod. **UID** distinguishes the two existence instances.

Several mechanisms also use UID to bind identity:

- **ownerReferences** identify owners by kind, name, and UID; the garbage collector uses owner/dependent relationships to clean up resources.
- Audit systems or monitoring tools can store UIDs to track exact objects across events.
- When a Pod is replaced by a controller, the new Pod has a different UID even though it serves the same application or selector.

### 5.2. Service Name and Service UID Serve Different Purposes

Applications usually access a Service via its DNS name, such as **web.staging.svc.cluster.local** in a cluster with the default DNS domain. That is a lookup mechanism by Service name and namespace. UID helps the system distinguish Service objects across create/delete cycles, but is not part of this DNS name.

Similarly, a Service selector typically uses **labels** to find backend Pods. **Labels are not identity**: many Pods share the same labels, and labels can change.

## 6. Distinguishing UID, resourceVersion, generation, and Other Metadata

Metadata fields coexist on an object while serving different purposes:

| Field | Who Primarily Creates/Manages | Operational Meaning |
| --- | --- | --- |
| **name** | User/client, or server via generateName | How the object is addressed within its resource scope |
| **namespace** | User/client when creating namespaced resource | Scoping boundary owning the object |
| **uid** | API server | Unique identity of the existence instance |
| **creationTimestamp** | API server | Time the object was created |
| **resourceVersion** | API server/storage system | Version used for watches and optimistic concurrency |
| **generation** | API server per resource type semantics | Generation of desired state; typically increments when **spec** changes |
| **labels** | Clients and controllers | Selecting and grouping objects; not unique |
| **annotations** | Clients and controllers | Supplemental metadata, not used as identity keys |
| **managedFields** | API server | Field managers and field ownership records |
| **deletionTimestamp** | API server while deletion is pending | Indicates deletion has been requested and not yet completed |
| **finalizers** | Authorized clients/controllers | Locks requiring cleanup steps to finish before permanent deletion |
| **ownerReferences** | Authorized clients/controllers | Owner/dependent relationships for lifecycle management |

### 6.1. resourceVersion Is Not a UID

**metadata.resourceVersion** supports LIST/WATCH streams and **optimistic concurrency**. When two clients attempt to update an object based on different states, the API may return **409 Conflict** and require retrying against the latest copy.

`resourceVersion` must be treated as **opaque**: do not add 1, do not deduce absolute ordering across objects, and do not use it as a business ID. The same object can go through many `resourceVersion`s while its UID stays unchanged.

Example of safe update logic:

~~~text
Client A reads ConfigMap with resourceVersion = R1
Client B reads same ConfigMap with resourceVersion = R1
Client A updates -> new state, resourceVersion = R2
Client B attempts update with precondition R1 -> may hit 409 Conflict
Client B re-reads, reconciles contents, then retries appropriately
~~~

**kubectl apply**, server-side apply, patch, and replace have different update semantics; when multiple systems share management of an object, clearly assign field ownership and handle conflicts rather than blindly overwriting.

### 6.2. generation vs. status.observedGeneration

For resources with **spec**, **metadata.generation** typically increments when desired state changes; controllers may publish **status.observedGeneration** to indicate which generation they processed.

Deployment example:

~~~text
metadata.generation: 7
status.observedGeneration: 6
~~~

This suggests the controller has not yet observed/processed the latest generation. Even when both values match, you still must inspect **status.conditions**, **availableReplicas**, **readyReplicas**, and events to verify whether the workload meets requirements.

Do not expect **generation** and **observedGeneration** on every resource type. ConfigMaps lack `spec`/`status` under the Deployment model; `resourceVersion` still changes when ConfigMap data changes, whereas `generation` is not an equivalent indicator for tracking ConfigMap edits.

## 7. Lifecycle of a Kubernetes Object

An object's lifecycle describes how the **API object is created, stored, updated, and eventually deleted**, which is distinct from container internal states. A Pod can transition through Pending, Running, Succeeded, or Failed while the Pod object continues existing with the same UID.

~~~mermaid
flowchart TD
    A["Client sends CREATE request"] --> B["API server: authentication, authorization, admission, validation"]
    B --> C["Store object; assign UID, creationTimestamp, resourceVersion"]
    C --> D["Object exists; clients/controllers can GET/LIST/WATCH"]
    D --> E["PATCH / UPDATE per permissions and validation"]
    E --> F["Store new state; UID preserved"]
    F --> D
    D --> G["Client/controller requests DELETE"]
    G --> H{"Grace period, finalizers, or dependents to handle?"}
    H -->|Yes| I["Object may remain present with deletionTimestamp"]
    I --> J["Perform cleanup; remove finalizers / grace period expires"]
    J --> K["Object removed from API and storage"]
    H -->|No| K
    K --> L["Name can be reused; new creation receives different UID"]
~~~

This is a conceptual diagram: when no waiting is required, an object can disappear rapidly before an observer sees **deletionTimestamp**.

### 7.1. Creation Phase (CREATE)

When a client creates an object, the API server authenticates, authorizes, applies validation/admission checks, verifies the name is not duplicated, and stores state in etcd via the storage layer. The server assigns the UID and internal metadata.

Example creating a ConfigMap:

~~~bash
kubectl -n staging create configmap application-config --from-literal=logLevel=info
~~~

If a ConfigMap with the same name already exists in **staging**, a CREATE request will not automatically turn into an UPDATE. Decide whether you want to **create new**, **perform a controlled update**, or **declare desired state** with apply.

### 7.2. Existence, Reading, and Reconciliation Phase

Objects can be accessed with **GET**, **LIST**, and observed via **WATCH**. Controllers read desired state, compare it against reality, and adjust related objects.

For example, Deployment **web** has **spec.replicas = 3** while only two Pods are Ready: the Deployment object continues existing with the same UID while controllers keep reconciling. Pod churn does not necessarily alter the Deployment's UID.

~~~mermaid
sequenceDiagram
    participant U as kubectl / client
    participant API as kube-apiserver
    participant C as controller
    participant K as kubelet
    U->>API: CREATE Deployment "web"
    API-->>U: Deployment gets UID D
    API-->>C: Watch sees Deployment UID D
    C->>API: Create/adjust ReplicaSet and Pods
    API-->>K: Pod scheduled to node
    K->>API: Update Pod status
    C->>API: Update Deployment status
    U->>API: PATCH spec.replicas
    API-->>U: Same Deployment UID D, new resourceVersion
    API-->>C: Watch sees change
    C->>API: Reconcile Pod count
~~~

### 7.3. Update Phase (UPDATE/PATCH/APPLY)

Updating an existing object typically preserves **name**, **namespace**, **UID**, and **creationTimestamp**. Which fields can be modified depends on the resource type: **labels**, **annotations**, **spec**, **data**, **status**, or other API-permitted fields.

Some fields or structures are **immutable**. For instance, you cannot arbitrarily rename or move an existing object to another namespace; many fields in Pods and Deployments also carry specific rules. When an immutable attribute must change, you may need to create a new object or use the rollout mechanism designed for that resource type.

Distinguish carefully:

- **Updating the Deployment object:** The Deployment UID remains unchanged if you apply valid `spec` updates.
- **Pod template rollout:** The controller may create a new ReplicaSet and new Pods, each new object receiving its own UID.
- **Container restart:** The container ID can change while the Pod object itself keeps the same UID.
- **Pod deleted and recreated by controller:** The replacement Pod has a new UID, even if its labels and function match the old Pod.

### 7.4. Deletion Phase (DELETE)

When a client requests DELETE, the system does not necessarily remove the object immediately. With **grace periods**, **finalizers**, or garbage collection rules, the object may remain visible for some time with **metadata.deletionTimestamp**.

Once required conditions finish and the object is removed from the API, the name becomes reusable. A delete command returning success may indicate the deletion request was accepted, not that every related resource is already gone.

Example:

~~~bash
kubectl -n staging delete deployment web
kubectl -n staging get deployment web
~~~

The **--wait** option, propagation rules, and controller health determine whether delete waits until disappearance or returns right after accepting the request. Check actual GET/status results to confirm rather than inferring from the initial message.

## 8. Finalizers: Why Can an Object Get Stuck in Terminating?

A **Finalizer** is a key string in **metadata.finalizers** used by controllers to ensure cleanup steps finish before Kubernetes permanently deletes an object.

Conceptual example:

~~~yaml
metadata:
  name: external-resource
  namespace: staging
  finalizers:
    - example.com/external-cleanup
~~~

The key **example.com/external-cleanup** is an example only; **do not apply this verbatim to a cluster** without a controller programmed to process and remove that key.

Common workflow:

1. A controller adds a finalizer when managing an object with dependent resources.
2. A user or system requests DELETE on the object.
3. The API server sets **deletionTimestamp**, yet the object is not removed from storage while finalizers remain.
4. The controller sees the delete request, cleans up necessary resources, and removes its finalizer.
5. Once no blocking conditions remain, Kubernetes finishes deleting the object.

A finalizer by itself **does not execute cleanup code**. If the responsible controller is broken, lacks permissions, or fails to complete external cleanup, the object can get stuck deleting.

Inspect using:

~~~bash
kubectl -n staging get <resource> <name> -o yaml
kubectl -n staging describe <resource> <name>
~~~

Look at **metadata.deletionTimestamp**, **metadata.finalizers**, and Events. When troubleshooting, identify which controller owns the finalizer and why cleanup failed; **do not manually delete finalizers just to clear a Terminating status** if doing so could orphan a cloud load balancer, volume, or external resource.

## 9. ownerReferences and Garbage Collection

Some objects are created and managed by controllers in an **owner/dependent** relationship:

~~~text
Deployment
  └── ReplicaSet
        └── Pod
~~~

Abbreviated example of a Pod created by a ReplicaSet:

~~~yaml
metadata:
  name: web-7c9d8-example
  namespace: staging
  ownerReferences:
    - apiVersion: apps/v1
      kind: ReplicaSet
      name: web-7c9d8
      uid: 048de30f-02e9-46ca-8c90-4ab02d4ed19f
      controller: true
      blockOwnerDeletion: true
~~~

The UID value is illustrative only. **ownerReferences.uid** binds the dependent to the **exact existence instance of the owner**. If the old ReplicaSet is deleted and a new ReplicaSet is created with the same name, the new owner UID does not automatically match the old UID.

### Three Dependent Deletion Strategies

Kubernetes supports different propagation modes:

| Policy | General Meaning |
| --- | --- |
| **Background** | Requests owner deletion and cleans up dependents asynchronously in the background |
| **Foreground** | Keeps the owner in a deleting state until relevant dependents are handled per garbage collection rules |
| **Orphan** | Deletes the owner while preserving dependents; ownership references are adjusted accordingly |

Exact details depend on resource type, `ownerReferences`, finalizers, and related permissions. For namespaced resources, never create an `ownerReference` pointing to a namespaced owner in another namespace; owner/dependent relationships must respect Kubernetes scope rules.

**Contrast with label selectors:** Deployment/Service selectors match objects by label to manage them or route traffic. Label selectors do not replace **ownerReferences.uid** in defining ownership and garbage collection. A Pod with label **app=web** does not automatically become a child of Deployment **web** merely because labels match.

## 10. Lab: Proving Updates Keep UID While Delete/Recreate Changes UID

This lab uses a **ConfigMap** because it is simple and requires neither running containers nor pulling images. All examples operate inside a dedicated **object-identity-lab** namespace; a test cluster and permissions to create namespaces/ConfigMaps are required. Verify your context before writing or deleting; if that namespace is already used by someone else, choose your own lab namespace and update manifests accordingly.

### Step 1 — Confirm Cluster and Create Namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace object-identity-lab
kubectl auth can-i create configmaps -n object-identity-lab
~~~

If you lack permission to create namespaces, use a pre-assigned namespace and update **metadata.namespace** in the YAML files. If the namespace already exists, do not delete or overwrite anyone else's resources.

### Step 2 — Declare a ConfigMap with Explicit name/namespace

Save the following as **identity-config.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-config
  namespace: object-identity-lab
  labels:
    app.kubernetes.io/name: identity-demo
data:
  mode: initial
~~~

Create via the API:

~~~bash
kubectl apply -f identity-config.yaml
kubectl -n object-identity-lab get configmap demo-config -o yaml
~~~

In the output, observe **metadata.name**, **metadata.namespace**, **metadata.uid**, **metadata.creationTimestamp**, and **metadata.resourceVersion**. The original manifest had no UID; the API server assigned it.

You can print a compact column set:

~~~bash
kubectl -n object-identity-lab get configmap demo-config -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion
~~~

Record the UID at this point as **UID_A**. The UID column contains your cluster's real generated value, not the literal string `UID_A`.

### Step 3 — Update Data and Compare UID

Change **data.mode** in the file to **updated**:

~~~yaml
data:
  mode: updated
~~~

This snippet replaces only the **data** section in the same **identity-config.yaml** file. Apply and re-read:

~~~bash
kubectl apply -f identity-config.yaml
kubectl -n object-identity-lab get configmap demo-config -o yaml
~~~

Expected result:

- **name = demo-config** and **namespace = object-identity-lab** stay unchanged.
- **uid = UID_A** stays unchanged because this is the same object.
- **resourceVersion** changes as the new state is stored.
- **data.mode = updated**.

Do not use **metadata.generation** to count ConfigMap edits: ConfigMaps lack `spec`/`status` and API generation handling differs from Deployments.

### Step 4 — Delete Completely and Recreate with the Same Name

Run this only if ConfigMap **demo-config** was created by you in this lab:

~~~bash
kubectl -n object-identity-lab delete configmap demo-config
kubectl apply -f identity-config.yaml
kubectl -n object-identity-lab get configmap demo-config -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion
~~~

Expected result: name and namespace stay identical, yet **UID_B differs from UID_A**. If the prior deletion has not finished yet, CREATE may hit a name collision error; inspect the old object before retrying.

This explains why operational tools must rely on UID when tracking lifecycle and garbage collection, especially when object names can be reused.

### Step 5 — Try generateName with CREATE

Create a file **generated-config.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  generateName: snapshot-
  namespace: object-identity-lab
  labels:
    app.kubernetes.io/name: identity-demo
data:
  purpose: generated-name-lab
~~~

Submit a CREATE request:

~~~bash
kubectl create -f generated-config.yaml
kubectl -n object-identity-lab get configmaps -l app.kubernetes.io/name=identity-demo
~~~

The API server assigns a name starting with **snapshot-** to the new object. Running **kubectl create -f generated-config.yaml** again creates another independent ConfigMap with its own name and UID; that is the intended behavior of `generateName`.

### Step 6 — Clean Up Lab Resources

Only when this namespace is dedicated to the lab and the selector does not match others' resources:

~~~bash
kubectl -n object-identity-lab delete configmaps -l app.kubernetes.io/name=identity-demo
~~~

Delete the **object-identity-lab** namespace only if you created it yourself and are sure it contains no one else's data. Never run delete commands in a production namespace to reproduce tests.

## 11. Tracking Identity in Real Workloads

ConfigMap illustrates metadata fields clearly, while real workloads involve lifecycles across multiple objects at once.

### 11.1. Updating a Deployment Does Not Mean In-Place Pod Updates

When editing **spec.template** of Deployment **web**, Kubernetes can create a new ReplicaSet and new Pods. Deployment **web** typically retains its UID since it remains the same Deployment object; the new Pods receive their own UIDs.

~~~text
Deployment staging/web             UID = D1  (unchanged during rollout)
  ReplicaSet web-v1                UID = R1
    Pod web-v1-abc                 UID = P1
  ReplicaSet web-v2                UID = R2
    Pod web-v2-def                 UID = P2
~~~

This example simplifies naming mechanics. Actual ReplicaSet/Pod names generated by controllers usually include template-hash suffixes and generated naming patterns.

Inspect:

~~~bash
kubectl -n staging get deployments,replicasets,pods -l app=web
kubectl -n staging get deployment web -o yaml
kubectl -n staging get pods -l app=web -o wide
~~~

To trace owners, read **metadata.ownerReferences** on ReplicaSets and Pods. Do not assume ownership purely from shared name prefixes.

### 11.2. A Replaced Pod Is Not the Old Pod Resurrected

If a Pod managed by a ReplicaSet is deleted, the controller can create another Pod to maintain the desired replica count. The new Pod has a **different UID**; it may also run on a different node and receive a different IP. A Service continues offering a stable logical access address by selecting matching backend Pods.

That explains why you should not:

- Use a Pod UID as a network address.
- Hardcode Pod names/IPs in long-lived client configurations.
- Assume logs/container ID history of the new Pod belongs to the old Pod.
- Assume old and new Pods share the same UID just because they share a Deployment or labels.

### 11.3. Deleting a Namespace Can Affect Many Objects

A Namespace is a cluster-scoped object with its own lifecycle. Deleting a namespace can trigger bulk cleanup of namespaced resources inside it. Namespaces also have special finalization mechanics, so a **Terminating** state requires checking resources, API discovery, and relevant controllers before intervening.

A Deployment and Service in that namespace disappearing together does not mean those objects shared a UID. Every object has its own identity, while the namespace provides their management scope.

## 12. RBAC and Preventing Wrong-Namespace Actions

**Namespace** forms part of the authorization scope for many API requests. A ServiceAccount might be allowed to read ConfigMaps in **staging** yet denied access to a ConfigMap of the same name in **production**.

Example permission checks for the current identity:

~~~bash
kubectl auth can-i get configmaps -n staging
kubectl auth can-i get configmaps -n production
kubectl auth can-i delete configmaps -n staging
~~~

When investigating a **Forbidden** error, identify the **resource**, **verb**, **namespace**, **identity**, and whether a subresource is involved. When encountering **NotFound**, additionally verify context, namespace, object name, and resource type. Having the same name is never enough to prove an object exists where the client is querying.

**Safe practice:** always verify kubeconfig context, permissions, and namespace before mutating commands like **apply**, **patch**, **scale**, and **delete**. For sensitive operations, state namespaces explicitly in commands and keep manifests consistent.

## 13. Troubleshooting Table for Identity and Lifecycle Issues

| Symptom | Possible Explanation | How to Verify |
| --- | --- | --- |
| **AlreadyExists** on CREATE | An object with the same resource/namespace/name still exists | GET object, inspect UID and `deletionTimestamp` |
| **NotFound** despite "just seeing the name" | Wrong namespace/context/kind, or object was deleted | Verify context, **-n**, **--all-namespaces**, resource type |
| Update returns **409 Conflict** | Object version changed or update-mechanism conflict | Re-read object, check `resourceVersion`/`managedFields`; reconcile before retrying |
| New Pod has different UID while Deployment looks unchanged | Old Pod was replaced by controller | Inspect `ownerReferences` and rollout events |
| Object shows **Terminating** for a long time | Finalizers, graceful termination, or dependents not yet cleaned up | Check `deletionTimestamp`, `finalizers`, `ownerReferences`, Events/controller logs |
| Deleted Deployment yet Pods remain briefly | Garbage collection or Pod termination still in progress | Observe owner/dependents and propagation policy |
| Service keeps stable name while backends change | Service routes to endpoints via selector; Pods were recreated | Check Service selector, EndpointSlices, and Pod status |
| Same name yet different data after some time | Object was deleted and recreated with a new UID | Compare UID, `creationTimestamp`, and audit logs if available |
| **get** finds ConfigMap yet app cannot read it | Permissions, namespace, or Pod mount/config mismatch | Compare Pod/ConfigMap namespaces, RBAC, events, and workload config |

### A Concise Investigation Workflow

1. **Identify context:** what are the cluster context, namespace, and resource kind?
2. **Identify current object:** read name, namespace, UID, and `creationTimestamp`.
3. **Identify changes:** check `resourceVersion`, `generation`, and `managedFields` as needed.
4. **Identify lifecycle stage:** is the object active, updating, or deleting with `deletionTimestamp`/`finalizers`?
5. **Check relationships:** are there `ownerReferences`, dependents, and reconciling controllers?
6. **Verify actual outcome:** are status, conditions, Events, and Ready workloads accurate?

This workflow also applies to Deployments, Services, PVCs, Jobs, and many custom resources. For each type, read its specific schema and semantics; do not mechanically transfer status fields or finalizer behaviors from one kind to another.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Resource names are unique cluster-wide" | Unique only within the API resource type and corresponding namespace |
| "Every object has a namespace" | Node, Namespace, PersistentVolume, and many others are cluster-scoped |
| "Same name means permanently the same object" | After complete deletion, names can be reused; UID identifies the specific existence instance |
| "`resourceVersion` is a UID" | UID identifies the object; `resourceVersion` supports mutations, watches, and concurrency |
| "Changing labels creates a new object" | Labels can change while UID stays unchanged |
| "`kubectl apply` succeeded means Pods are Ready" | Writing desired state and controller/kubelet realization are two separate steps |
| "Deleting an object makes it vanish instantly" | Grace periods, finalizers, and garbage collection can delay removal |
| "Finalizers run cleanup code by themselves" | The corresponding controller must run cleanup and remove the finalizer key |
| "Manually deleting finalizers is always the fix for Terminating" | It can orphan external cluster resources; resolve the root cause first |
| "Service name and Pod UID are the same identifier" | Service DNS/selectors handle access; each Pod object has its own UID |

## 15. Self-Check Questions

1. Two ConfigMaps both named **settings** exist in namespaces **staging** and **production**. What distinguishes them? Is it valid to also have a Secret named **settings** in the same namespace?
2. Why should a controller use **UID** when tracking an owner instead of storing only **namespace/name**?
3. After updating a ConfigMap's **data**, which metadata fields are expected to stay unchanged and which can change?
4. When deleting a ConfigMap and recreating it with the same name, why does the new UID matter for events, audits, and resource-tracking apps?
5. Why does a Deployment keep the same UID across a rollout while new Pods receive different UIDs?
6. Distinguish **resourceVersion**, **generation**, and **status.observedGeneration**. Which field should never be treated as a client-managed arithmetic counter?
7. When an object is stuck in **Terminating**, which metadata fields should you inspect before intervening?
8. Is a Namespace alone sufficient to guarantee two applications cannot communicate over the network? What additional mechanism is needed?
9. What types of operations suit **generateName**, and why should a manifest containing only `generateName` not be used for repeated updates via `apply`?
10. A `kubectl` command returns **NotFound**, yet you are sure a resource with that name exists. Which factors will you check first?

**Key Takeaways:** **name** is a reusable identifier, **namespace** is the scope of a namespaced resource, and **UID** is the identity of a specific existence instance. Across an object's lifecycle, the API server handles creation/updates/deletion; controllers and kubelet reconcile actual state; finalizers and `ownerReferences` structure cleanup. Reading these details accurately is foundational for controlled Kubernetes deployment, monitoring, and troubleshooting.
