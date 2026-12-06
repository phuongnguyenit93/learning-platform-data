# The Role of kube-apiserver in Cluster Access and State Changes

In a Kubernetes cluster architecture, **kube-apiserver** is the entry point for requests to the Kubernetes API and the gateway to the **control plane**. When an operator deploys a Deployment, when the scheduler assigns a Pod to a node, or when the kubelet reports Pod status, all of these components work through the API server. Understanding this role properly helps distinguish **recording the desired state** from **the workload actually running**, while also helping diagnose access, authorization, and resource update errors.

This lesson belongs to the **Cluster Architecture** chapter of the Kubernetes orchestration path, connecting knowledge of Pods, Deployments, and Services with networking, storage, scheduling, RBAC, autoscaling, and cluster operations under the state reconciliation mechanism.

## 1. What will you be able to do after this lesson?

- Explain where kube-apiserver sits and which components it communicates with in the control plane and on worker nodes.
- Describe how an API read/write request passes through authentication, authorization, admission, validation, and storage.
- Distinguish the fields **spec**, **status**, **metadata.generation**, and **metadata.resourceVersion**, and understand their meaning when monitoring state.
- Trace a Deployment update command from when the API server accepts it until controllers, the scheduler, and the kubelet produce the actual state.
- Use kubectl to check permissions, inspect update results, identify common API errors, and operate safely.

## 2. Where is kube-apiserver in the cluster architecture?

A cluster typically consists of a **control plane** and **worker nodes**. In the control plane, kube-apiserver exposes the Kubernetes API over HTTPS; **etcd** is the key-value data store that persists Kubernetes state; **kube-controller-manager** runs control loops; **kube-scheduler** selects nodes for unassigned Pods. On worker nodes, **kubelet** manages Pod lifecycles through the container runtime.

~~~mermaid
flowchart LR
    U["kubectl / CI-CD / applications"] <-->|"HTTPS Kubernetes API"| API["kube-apiserver"]
    CM["kube-controller-manager"] <-->|"watch and update"| API
    S["kube-scheduler"] <-->|"watch and binding"| API
    K["kubelet on worker node"] <-->|"receive Pod and report status"| API
    API <-->|"read / write state"| E[("etcd")]
    K --> CR["Container runtime"]
    CR --> P["Containers / Pods"]
~~~

| Component | Primary responsibility | Relationship with kube-apiserver |
| --- | --- | --- |
| kubectl, CI/CD pipelines, operators | Send requests to view, create, modify, or delete resources | Act as API clients; use kubeconfig, tokens, or appropriate authentication credentials |
| kube-apiserver | Expose the API, validate and control requests, and coordinate state access | Receives requests, executes protection/validation steps, and interacts with the storage system |
| etcd | Store cluster state data | Typically Kubernetes components access this data through the API server and do not modify etcd directly |
| Controller manager / custom controllers | Observe resources and reconcile desired state | Watch changes; create or update objects through the API |
| Scheduler | Find suitable nodes for unassigned Pods | Reads Pods and Nodes via the API; writes Pod assignment decisions via the API |
| Kubelet | Ensure containers of assigned Pods run on the node | Watches assigned Pods; reports Pod/Node status back to the API |

**Important boundary of responsibility:** kube-apiserver does not directly run containers, select nodes, provision volumes, or execute ReplicaSets. It is also not the component that load-balances application traffic going through a Kubernetes Service. Certain administrative operations such as logs or exec go through the Kubernetes API, but the data flow between application users and Pods belongs to the cluster's networking/data plane.

In high-availability deployments, multiple replicas of kube-apiserver can run behind a load balancer. Users still access a single logical API endpoint; consistency of the control process relies on resources stored in etcd and reconciliation loops, rather than an individual API server process holding state in RAM.

## 3. Which objects does the Kubernetes API manage?

Kubernetes represents resources as **API objects**. An object typically has the following parts:

- **apiVersion** and **kind**: API version and resource type; for example, Deployment belongs to the apps/v1 API group.
- **metadata**: name, namespace, labels, annotations, and version management information.
- **spec**: the **desired** state declared by a user or a controller.
- **status**: the **observed** state updated by controllers or relevant components, depending on the resource type.

For namespaced resources, illustrative API paths are:

~~~text
GET   /api/v1/namespaces/demo/pods
GET   /apis/apps/v1/namespaces/demo/deployments/web
PATCH /apis/apps/v1/namespaces/demo/deployments/web
GET   /apis/apps/v1/namespaces/demo/deployments/web/status
~~~

**Core API** resources such as Pod, Service, and ConfigMap use the /api/v1 path. Other API groups such as apps/v1 use /apis/{group}/{version}. Not all resources are namespaced: Node and Namespace are examples of cluster-scoped resources.

Kubernetes also has **subresources**: for instance, the status subresource allows an appropriately authorized component to update status without modifying spec; the scale subresource provides an interface for updating replica counts on workloads that support it. Permissions to a resource and its subresources can differ.

### Fields that help understand changes

| Field | Practical meaning |
| --- | --- |
| spec | Declared intent, for example a Deployment needing 3 replicas |
| status | Observed information, for example the number of ready replicas |
| metadata.generation | Typically increments when the desired state portion of the object changes |
| status.observedGeneration | If published by a controller, indicates the spec generation the controller has processed |
| metadata.resourceVersion | Resource version token used for watches and optimistic concurrency; treat as an **opaque** value, do not increment or compare numerically |
| metadata.managedFields | Information about which field manager manages which fields, especially useful when using server-side apply |

Do not assume that seeing **spec.replicas = 3** means three Pods are already ready. The API server may have saved the new spec, while controllers, the scheduler, and the kubelet still need time to carry it out.

## 4. How does a request pass through kube-apiserver?

Consider an operator sending a command to create or modify a Deployment. Conceptually, a write request goes through the following layers:

1. **Connection and routing:** the client connects over HTTPS to the API server address, specifying the HTTP method, endpoint, and request body.
2. **Authentication:** the API server identifies the requester's identity, such as a user in kubeconfig, client certificate, ServiceAccount token, or configured authentication mechanism.
3. **Authorization:** the API server checks whether that identity has permission to perform the corresponding verb on the resource/subresource in the namespace. **RBAC** is a common mechanism.
4. **Admission and validation:** for applicable operations, admission mechanisms can mutate or validate/reject the object according to cluster policies. The API server also performs defaulting and validates the resource's schema, data types, and constraints. Detailed steps may vary depending on the request type.
5. **State persistence:** once accepted, the change is written to Kubernetes' storage system, typically etcd.
6. **Notification to watchers:** clients using LIST/WATCH can receive the change for further processing; the API server returns a response to the client according to the outcome of the request.

~~~mermaid
flowchart TD
    R["Request sent to Kubernetes API"] --> A{"Valid authentication?"}
    A -->|No| E401["401 Unauthorized"]
    A -->|Yes| Z{"Allowed by authorization?"}
    Z -->|No| E403["403 Forbidden"]
    Z -->|Yes| V["Applicable admission, defaulting, and validation"]
    V -->|Invalid / rejected| E4["4xx error response"]
    V -->|Valid| DB["Persist state to etcd"]
    DB --> OK["Return response; watch clients observe change"]
~~~

For read-only commands such as **GET**, the API server still checks authentication and authorization, but admission controllers typically do not run as an object-write validation chain. Special operations such as CONNECT follow their own rules. The sequence above is a mental model for understanding responsibilities, not a rigid checklist for every endpoint and every plugin.

### Authentication vs. Authorization

A valid ServiceAccount token can get a request past authentication, yet still receive **403 Forbidden** if the ServiceAccount lacks an appropriate Role or ClusterRole. Conversely, a **401 Unauthorized** error usually relates to missing, incorrect, or unaccepted authentication credentials. Both occur before the request is allowed to change cluster state.

### Admission protects the cluster by policy

For example, a cluster may use **ResourceQuota** to limit resources per namespace, **Pod Security Admission** to enforce Pod security standards, or **ValidatingAdmissionPolicy / admission webhooks** to enforce organizational rules. These policies can reject a Deployment/Pod even when the user already has RBAC permissions. Some webhooks can also add or transform object fields before persistence.

**A successful API response does not mean the application is already running successfully.** It first confirms that the API operation was processed according to the endpoint's semantics. Controllers continue working asynchronously to bring the cluster toward the desired state.

## 5. From apply to running Pods: who actually changes state?

Suppose in the **demo** namespace there is a Deployment named **web** with two replicas. The **web.yaml** file:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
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
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
~~~

Imagine an operator submits a request to create the Deployment with **kubectl apply**. The following workflow proceeds:

~~~mermaid
sequenceDiagram
    participant U as kubectl
    participant API as kube-apiserver
    participant E as etcd
    participant C as Deployment / ReplicaSet controllers
    participant S as Scheduler
    participant K as Kubelet
    U->>API: Create/update Deployment (replicas=2)
    Note over API: Authentication, authorization, admission, validation
    API->>E: Save Deployment
    E-->>API: Persisted
    API-->>U: API operation success response
    API-->>C: Watch notifies change
    C->>API: Create/update ReplicaSet and Pods
    API-->>S: Watch sees unassigned Pods
    S->>API: Send Pod-to-node binding decision
    API-->>K: Assigned Pod appears via API
    K->>K: Run container via runtime
    K->>API: Update Pod status
    C->>API: Update Deployment status
~~~

Interpreted layer by layer:

1. **kube-apiserver** accepts, validates, and stores the Deployment with **spec.replicas = 2**.
2. **Deployment controller** observes the Deployment and adjusts the corresponding ReplicaSet.
3. **ReplicaSet controller** reconciles the number of Pods according to the template and desired count.
4. **Scheduler** selects a node for unassigned Pods, if a node satisfies the constraints.
5. **Kubelet** on the selected node pulls the image, coordinates with runtime/volume/network plugins, and manages the container.
6. **Controllers and kubelet** report status back via the Kubernetes API; the operator reads status and events to track progress.

This is the core of the **desired state + reconciliation loop** principle. If a Pod dies or is deleted, the ReplicaSet controller can create a replacement Pod to maintain the declared count. If the cluster lacks CPU, nodes have incompatible taints, or the image cannot be pulled, the API request can still succeed while the Pod stays in Pending or ImagePullBackOff. At that point, inspect status and events rather than blindly repeating the apply command.

### What does the scale command write?

~~~bash
kubectl -n demo scale deployment/web --replicas=3
~~~

This command updates the Deployment's desired replica count via the Kubernetes API. It does **not** directly create containers on nodes. Controllers pick up the change and perform the appropriate actions. If HPA, GitOps, or another controller also manages replicas, the value may be adjusted again by that management mechanism; identify the configuration owner before scaling in a real environment.

## 6. Reads, writes, watches, and handling concurrent updates

Common API operations map to different needs:

| Operation | Meaning | Example |
| --- | --- | --- |
| GET / LIST | Read one or more resources | View Deployment, Pod, Service |
| POST | Create a new resource | Create Deployment |
| PUT | Replace content according to endpoint semantics | Update the full matching representation |
| PATCH | Modify part of an object | Scale, change image, apply |
| DELETE | Request deletion of an object | Delete Deployment |
| WATCH | Receive a stream of change events | Controllers watching Pods and Deployments |

Control loops typically combine **LIST** to obtain a snapshot of existing state and **WATCH** to follow subsequent changes. When a watch stream is interrupted or resourceVersion becomes too old, the client must handle reconnection and may need to re-LIST per the API protocol. Watch does not guarantee exactly-once event delivery; controllers must reconcile based on state.

Two clients may attempt to modify the same object. Kubernetes supports **optimistic concurrency** based on **resourceVersion**. If the version condition no longer matches, the API can return **409 Conflict**. The client should re-read the current object, resolve differences, and retry safely rather than blindly overwriting.

**Server-side apply (SSA)** lets the API server manage field ownership through **field managers**. For example:

~~~bash
kubectl apply --server-side --field-manager=lesson-demo -f web.yaml
~~~

If another manager owns a field and there is a conflicting change, SSA can report a conflict. Inspect the field owner and design a consistent GitOps/Helm/HPA/operator workflow instead of defaulting to force-overwrite flags. Default **kubectl apply** and **kubectl apply --server-side** do not share the same field-ownership tracking mechanism.

## 7. The API server as the access control and security checkpoint

All clients must use the **right cluster context** and appropriate credentials. A kubeconfig typically contains the endpoint, CA/TLS verification settings, and credentials for client authentication. For workloads running inside the cluster, ServiceAccounts are a common identity; ServiceAccount permissions must still be granted explicitly as needed.

Check the current context and permissions:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments -n demo
kubectl auth can-i create deployments -n demo
kubectl auth can-i update deployments -n demo
~~~

In RBAC, a namespace-scoped **Role** can grant read-only access to Deployments. The following example binds permissions to the **viewer** ServiceAccount in the demo namespace (the ServiceAccount and namespace must exist):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: demo
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-reader-binding
  namespace: demo
subjects:
  - kind: ServiceAccount
    name: viewer
    namespace: demo
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
~~~

This Role does not grant permission to create, update, or delete Deployments. Nor does it automatically allow reading Secrets or all resources in the namespace. If permissions involve **deployments/status**, **deployments/scale**, or other resources, specify the exact subresource/resource and verbs. **ClusterRole** and **ClusterRoleBinding** are for different permission scopes; do not grant cluster-admin just to bypass a single 403 error.

Operational principles tied to the API server:

- Enable TLS verification and treat kubeconfig, certificates, and tokens as sensitive credentials; avoid storing high-privilege tokens in repositories.
- Apply **least privilege** to users, pipelines, and ServiceAccounts; separate read/observability permissions from mutating permissions.
- Use appropriate admission policies to block configurations that violate security requirements.
- Configure and leverage **audit logs** when you need to know who did what to resources; API audit logs, Kubernetes Events, and application logs serve different purposes.
- Protect and back up etcd according to cluster operations procedures; do not directly edit etcd data as a "shortcut" around API server checks.

## 8. Hands-on: verify that a change was recorded and executed

**Prerequisites:** A test cluster, kubectl pointing to the right context, and an account with permission to create namespaces/Deployments or an already provisioned namespace. The examples use the **web.yaml** file from section 5. Do not perform this in a shared namespace without confirming the scope of operations.

### Step 1 — Select the cluster and prepare the namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace demo
~~~

If the demo namespace already exists, you can skip creating it. Check the context before running write or delete commands to avoid affecting the wrong cluster.

### Step 2 — Have the API server validate the manifest before writing

~~~bash
kubectl apply --server-side --dry-run=server -f web.yaml
kubectl diff --server-side -f web.yaml
~~~

**--dry-run=server** asks the API server to process the trial request without persisting changes; an admission webhook that does not support dry-run can cause the check to be rejected. **kubectl diff** displays the expected differences; an exit code of 1 may simply mean differences exist, not necessarily a deployment error. Both tools help prevent unintended changes.

### Step 3 — Write the desired state

~~~bash
kubectl apply --server-side --field-manager=lesson-demo -f web.yaml
kubectl -n demo get deployment web -o wide
kubectl -n demo get deployment web -o yaml
~~~

In the YAML output, compare **spec.replicas** with **status.replicas**, **status.availableReplicas**, **metadata.generation**, and **status.observedGeneration** (when present). A mismatch indicates that controllers have not finished reconciling or that the workload has an issue.

### Step 4 — Observe the reconciliation loop

~~~bash
kubectl -n demo get replicasets,pods -l app=web
kubectl -n demo rollout status deployment/web --timeout=120s
kubectl -n demo describe deployment web
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Use **rollout status** to track Deployment progress instead of treating an "applied" response as ready. If Pods stay Pending, check the **Events** section in **kubectl describe pod** to identify scheduling, quota, or volume issues. If a Pod reports image pull errors, check the image name, registry permissions, and node network connectivity.

### Step 5 — Change the replica count and observe the result

~~~bash
kubectl -n demo scale deployment/web --replicas=3
kubectl -n demo get deployment web
kubectl -n demo get pods -l app=web -o wide
~~~

You just sent an API request changing the desired state; the appearance of the third Pod comes from controllers, the scheduler, and the kubelet. If you want to return to the original manifest count, re-apply the manifest with a consistent field manager/management strategy, and inspect any field ownership conflicts if they occur.

### Step 6 — Clean up test resources after confirming scope

~~~bash
kubectl -n demo delete deployment web
~~~

Only delete the demo namespace if you created it specifically for this lab and it contains no resources belonging to others. Deleting a namespace deletes all namespaced resources within its scope.

## 9. Troubleshooting errors from the kube-apiserver perspective

| Symptom | Layer to check first | Verification approach |
| --- | --- | --- |
| Cannot reach API endpoint, TLS error, or timeout | Connectivity to API server, DNS/load balancer, certificates, control plane | Check kubeconfig/context, network path to endpoint, and API server health |
| 401 Unauthorized | Authentication | Check token expiration, certificate configuration, and login mechanism |
| 403 Forbidden | Authorization/RBAC or related policy | Use kubectl auth can-i; inspect resource, subresource, verb, namespace, and error message |
| 404 Not Found | API path, resource, name, or namespace | Check apiVersion/kind, namespace, and existing resources; read error message |
| 409 Conflict | Concurrent updates, resourceVersion, or field ownership | Re-read object and managedFields; resolve conflict before updating |
| 422 Unprocessable Entity | Invalid object content | Read validation errors, schema, selector, and API constraints |
| 429 Too Many Requests | API-side rate limiting / priority and fairness | Reduce burst queries, retry with backoff, check control plane load |
| API write succeeded but Pod is not Ready | Reconciliation, scheduler, kubelet, runtime, or workload dependencies | Inspect status, conditions, events, describe Pod, logs, and Node health |

HTTP status codes are a starting clue; the exact root cause must be determined from the error message and cluster context. For instance, a **Forbidden** message from an admission policy differs from an RBAC denial, and you should not automatically assume every 403 stems from a missing RoleBinding.

If you administer the control plane, you can check authorized health endpoints, for example:

~~~bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez'
~~~

**readyz** reflects readiness to serve requests, while **livez** focuses on process liveness. Endpoint accessibility depends on configuration and permissions. On managed clusters, how you view API server logs, audit logs, metrics, and etcd status depends on the provider; do not assume every user has permission to read control plane Pods.

### Quick diagnostic scenarios

**Scenario A — "deployments.apps is forbidden":** Confirm context, identity, and namespace, and run **kubectl auth can-i create deployments -n demo**. If permissions are missing, request the exact Role/RoleBinding for the required action. Do not solve it by granting overly broad permissions unconditionally.

**Scenario B — "deployment configured" but no Ready Pods:** The API server accepted the write operation. Continue by inspecting Deployment/ReplicaSet/Pod and events; look for scheduling, image, resource requests, readiness, or quota errors. Do not conclude kube-apiserver is broken simply because the application is not Ready.

**Scenario C — repeatedly editing replicas but the count changes back:** Check HPA, GitOps, operators, and **metadata.managedFields**. Multiple actors may be managing the same field; identify the authoritative configuration source and change-management rules.

## 10. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "kube-apiserver runs Pods" | Kubelet together with the container runtime executes containers; the API server manages access control and API state |
| "kubectl apply succeeding means the service is working" | API write success and workload Ready status are two separate milestones |
| "etcd is an API for any component to write to directly" | Kubernetes primarily exchanges state through the API server to enforce common control layers and semantics |
| "spec and status always match" | spec expresses intent; status expresses progress and actual observation |
| "Once authenticated, you can do everything" | Authentication verifies identity; authorization determines permissions for each request |
| "When two people edit at the same time, the last write is always safe" | resourceVersion, conflicts, and field ownership must be considered; uncontrolled writes can overwrite another actor's intent |
| "Service sends user traffic through the API server" | Service networking is handled by data-plane components; the API server manages the Service object and related resources |

## 11. Self-check questions

1. A Deployment is created through the API and returns success, yet Pods remain Pending. Which components continue processing after kube-apiserver, and where do you inspect their output?
2. Why can a ServiceAccount with a valid token still be denied permission to update a Deployment?
3. When **spec.replicas** is 4 but **status.availableReplicas** is 2, what can you conclude and what can you not yet conclude?
4. When both a pipeline and an operator update a Deployment, how do **resourceVersion** and **managedFields** help you analyze the issue?
5. Why should you distinguish API endpoint errors from scheduling, image pull, or readiness errors during troubleshooting?

**Key takeaway:** kube-apiserver is the interface that controls access and state changes in Kubernetes; etcd stores state, while controllers, the scheduler, and kubelet continuously reconcile to realize the desired state. Safe operations require accurately reading **access permissions**, **API write results**, and **actual workload status**.
