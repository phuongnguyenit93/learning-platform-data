# Using get, describe, explain, and api-resources to Explore the Cluster

> **Chapter:** kubectl and kubeconfig  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> When operating Kubernetes, the first priority is knowing **what resources exist in the cluster, what their current state is, which fields the API allows you to declare, and why actual state differs from expectations**. This lesson focuses on four observation and discovery commands: `kubectl get`, `kubectl describe`, `kubectl explain`, and `kubectl api-resources`. They prepare you for Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, rollouts, and troubleshooting based on the **desired-state** principle.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **resource type discovery** (`api-resources`), **API schema lookup** (`explain`), **listing/reading objects** (`get`), and **inspecting objects alongside events** (`describe`).
2. Choose the right **context**, **namespace**, **resource type**, **object name**, and output format before running a command.
3. Use `get` to list, filter with label/field selectors, sort, watch changes, and extract structured data.
4. Use `describe` to read conditions, events, containers, scheduling history, volumes, and relationships between objects.
5. Use `explain` to inspect `spec`, `status`, and nested fields of Kubernetes manifests; recognize the difference between schema and runtime state.
6. Use `api-resources` to see **which resource types the cluster actually serves**, including CRDs, API group/version, and namespace scope.
7. Move from symptoms to evidence when a Pod is Pending, an application is not Ready, or a Service has no backends, while respecting RBAC boundaries and protecting sensitive data.

## 1. The big picture: four questions, four commands

A Kubernetes cluster operates through its API server. A workload's desired state is typically declared in `spec`; controllers and kubelet work to bring actual objects toward that state. Observed info, conditions, and runtime data usually appear in `status`, related objects, and Events.

You do not need to start by editing manifests or restarting Pods. First, answer:

| Question | Right command | What do you get? |
| --- | --- | --- |
| **Which resource types can this cluster manage?** | `kubectl api-resources` | Resource names, API group/version, namespace scope, Kind, short names, and supported verbs |
| **Which fields can a resource declare?** | `kubectl explain` | Schema documentation: data types, field descriptions, and child fields |
| **Which objects exist right now and what are their current values?** | `kubectl get` | Lists, summary status, or JSON/YAML of existing objects |
| **Why has an object not reached its desired state?** | `kubectl describe` | Context-rich presentation: conditions, containers, volumes, event history, and causes |

For example, when Pod `orders-api-abc` is not running yet:

~~~text
api-resources → Are "pods", "deployments", "events" available?
      ↓
explain       → What do Pod.spec.containers / resources.requests mean?
      ↓
get           → Is the Pod Pending? Is NODE assigned? Which ReplicaSet owns it?
      ↓
describe      → Do Events show "FailedScheduling", "FailedMount", or "FailedPull"?
      ↓
Investigate the right layer: scheduling / image / storage / networking / application
~~~

**Two axes of information to separate:**

- **API model:** `api-resources` and `explain` show *resource types and schema*, not why a specific app is failing.
- **Actual object state:** `get` and `describe` read *existing objects*. They do not replace metrics, application logs, or packet tracing when deep investigation is needed.

### 1.1. Why choosing the right command saves time

If you do not know whether a YAML field is valid, reading container logs will not teach you the schema. If a Service has no Ready endpoints, reading `Service.spec` alone will not tell you which Pod is NotReady. If a CRD is not installed yet, `kubectl get` by that Kind will fail immediately regardless of Pod health. Picking the tool by the question avoids fixing the wrong layer.

## 2. Before exploring: make sure you are accessing the right cluster

`kubectl` is a client that calls the Kubernetes API server. It usually uses **kubeconfig** to determine the cluster endpoint, credentials, context, and default namespace. A workstation may connect to multiple clusters: kind/minikube, development, staging, and production. **Even a read-only command run against the wrong context can expose sensitive data**, or lead you to the wrong diagnosis.

### 2.1. What is a context?

A context typically links:

- A **cluster**: API server and certificate/connection details.
- A **user/credential**: identity sending requests to the API server.
- Optionally a **default namespace**: scope for namespaced commands when `-n` is omitted.

**A context is not a cluster**: multiple contexts can point to the same cluster using different users or namespaces.

~~~mermaid
flowchart LR
    C["kubectl + kubeconfig"] --> CTX["Selected context"]
    CTX --> CL["Cluster: API server"]
    CTX --> U["User / credentials"]
    CTX --> NS["Default namespace (if configured)"]
    CL --> API["API discovery and resource requests"]
~~~

### 2.2. Read-only verification steps

~~~bash
# View configured contexts and the active context.
kubectl config get-contexts
kubectl config current-context

# View cluster info for the selected context.
kubectl cluster-info

# List namespaces and nodes to confirm the real environment.
kubectl get namespaces
kubectl get nodes -o wide
~~~

The output of `kubectl config current-context` is a **local value** in kubeconfig; it does not prove the API server is reachable. Only `kubectl cluster-info` and `get nodes` attempt a connection and also depend on permissions.

Throughout the examples in this lesson, assume you have context **`lab-k8s`**, namespace **`demo`**, and workload **`orders`**. These are **illustrative names**—replace them with actual values from a cluster you are authorized to inspect. To avoid relying on the default context:

~~~bash
kubectl --context lab-k8s get namespaces
kubectl --context lab-k8s -n demo get pods
kubectl --context lab-k8s -n demo get deployments
~~~

Later examples may omit `--context` for brevity once the context is verified. In real work, consistently specify the context explicitly in scripts or cluster-dedicated terminals.

### 2.3. Namespace, all-namespaces, and cluster-scoped

| Invocation | Scope |
| --- | --- |
| `kubectl get pods` | Pods in the context's default namespace |
| `kubectl -n demo get pods` | Pods in namespace `demo` |
| `kubectl get pods -A` | Pods across **all namespaces** the identity is permitted to list |
| `kubectl get nodes` | Nodes are **cluster-scoped**; they do not belong to a namespace |
| `kubectl get namespaces` | Namespaces are **cluster-scoped** |

`-A` or `--all-namespaces` applies to namespaced resource types. For cluster-scoped types, do not assume a specific namespace owns that resource. Your identity might be allowed to view one namespace while **lacking permission to list cluster-wide**; `-A` being denied is a valid RBAC outcome, not proof that the cluster is empty.

### 2.4. Permission boundaries and security

The four main commands are for **reading/exploring**, yet returned data can still include internal endpoints, environment variables, image registries, labels, or workload details. In particular, `kubectl get secret -o yaml` can show `data` fields in base64, **which is not encryption**.

Do not post credentials, full kubeconfigs, Secrets, or sensitive output into public tickets. To check permissions instead of repeatedly retrying a failing command:

~~~bash
kubectl auth can-i list pods --namespace demo
kubectl auth can-i get deployments.apps --namespace demo
kubectl auth can-i list pods --all-namespaces
~~~

`api-resources` indicates that the API server **has that resource type**, not that the user **has permission to read those objects**. `kubectl auth can-i` checks effective permissions in the current authentication context.

## 3. `kubectl get`: answering "what exists right now?"

### 3.1. Syntax and identifying objects

Basic patterns:

~~~bash
kubectl get pods
kubectl get pod orders-api-abc -n demo
kubectl get deployments -n demo
kubectl get services -n demo
kubectl get nodes
~~~

In `kubectl get pod orders-api-abc -n demo`:

- `pod` is the **resource type** (`pods` also works).
- `orders-api-abc` is the **existing object name**.
- `-n demo` is the namespace where the object lives.
- The command only succeeds if you have read access and the object exists in that cluster/namespace.

Many resources have **short names**:

~~~bash
kubectl get po -n demo
kubectl get deploy -n demo
kubectl get svc -n demo
kubectl get ns
kubectl get no
~~~

Short names come from API discovery. When unsure which names are valid, use `kubectl api-resources` instead of guessing; for custom resources, short names may be configured by the CRD author.

### 3.2. Reading the Pod summary table

Example **illustrative output**; values will differ on your cluster:

~~~text
NAME                         READY   STATUS             RESTARTS   AGE
orders-api-6c9dfcf8c-2cx7m  1/1     Running            0          14m
orders-api-6c9dfcf8c-nv8qk  0/1     CrashLoopBackOff   5          12m
orders-api-6c9dfcf8c-wzr8d  0/1     Pending            0          1m
~~~

| Column | How to read it |
| --- | --- |
| `NAME` | Pod name; when a Deployment replaces Pods, this name usually changes |
| `READY` | Number of containers marked Ready / total containers considered in standard display |
| `STATUS` | Status **presented by kubectl**; can show container waiting reasons like `CrashLoopBackOff` |
| `RESTARTS` | Recorded container restart count; does not mean the Pod itself was recreated |
| `AGE` | Time since the object was created, not how long the app has been serving requests |

**Warning:** The `STATUS` column is not strictly identical to `status.phase` of a Pod in the API. For example, `CrashLoopBackOff` is a container-related display reason, **not** an official Pod phase. A `Running` Pod is also **not necessarily Ready** or serving requests successfully.

To see the node and Pod IP:

~~~bash
kubectl get pods -n demo -o wide
~~~

`-o wide` adds useful columns depending on resource type, typically `IP`, `NODE`, and more. This is still a **summary table**, not every field in the API.

### 3.3. Fetching multiple resource types at once

~~~bash
# View common workload types and Services in a namespace.
kubectl -n demo get deployments,replicasets,pods,services

# Short names work too; all objects still belong to that namespace.
kubectl -n demo get deploy,rs,po,svc -o wide

# View StatefulSet, Job, CronJob workloads if present.
kubectl -n demo get statefulsets,jobs,cronjobs
~~~

**Do not treat `kubectl get all` as a complete inventory.** `all` only includes a curated group of common resources; it can omit Secrets, ConfigMaps, PVCs, NetworkPolicies, CRDs, and many other types. For a thorough inventory, request the specific resource types you need.

### 3.4. Filtering by label: `-l` / `--selector`

A **label** is key–value metadata used to group resources. For example, a Pod might have `app=orders` and `tier=backend`.

~~~bash
# Show only Pods with label app=orders.
kubectl -n demo get pods -l app=orders

# Two conditions together: app=orders AND tier=backend.
kubectl -n demo get pods -l app=orders,tier=backend

# Set-based selection.
kubectl -n demo get pods -l 'environment in (dev,test)'

# Inspect existing labels.
kubectl -n demo get pods --show-labels
~~~

With set-based selectors, quoting can depend on the shell; single quotes usually work in Bash and PowerShell when passed directly to `kubectl`. Quoting does not change selector logic.

**Distinction:** selectors in **Service** or **Deployment** are declared in `spec` for controllers to select resources; the selector in `kubectl get -l` is a **filter on the results of that read command**. Both use labels, but serve different roles.

### 3.5. Filtering by field selector

Unlike label selectors, a **field selector** filters on specific server-supported API fields; **not every field is filterable**.

~~~bash
# Pods with phase Pending.
kubectl -n demo get pods --field-selector=status.phase=Pending

# Pods on a specific node.
kubectl -n demo get pods --field-selector=spec.nodeName=node-a

# Match an object by exact name via field selector.
kubectl -n demo get pods --field-selector=metadata.name=orders-api-abc
~~~

If a field selector is unsupported for that resource type, the API server typically returns `field label not supported` or a similar error. For complex queries, you can fetch JSON and analyze it with an appropriate tool per allowed workflow, rather than assuming every YAML field works as a server-side field selector.

### 3.6. Reading YAML/JSON: full object details

~~~bash
# Get full YAML of a Deployment.
kubectl -n demo get deployment orders -o yaml

# Get JSON of the same object.
kubectl -n demo get deployment orders -o json

# Inspect Service and selector labels in YAML.
kubectl -n demo get service orders -o yaml

# Inspect Pod sections: spec, status, metadata.
kubectl -n demo get pod orders-api-abc -o yaml
~~~

Output typically includes:

- **`apiVersion` / `kind`:** API group, version, and object type.
- **`metadata`:** name, namespace, labels, annotations, UID, creation timestamp, `ownerReferences`.
- **`spec`:** desired declarative configuration, such as replica count, container images, resource requests, selectors.
- **`status`:** observed system state, updated by controllers/kubelet.

Meaningful example when viewing a Deployment:

~~~yaml
# ILLUSTRATIVE excerpt from a Deployment, not a complete manifest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: demo
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 2
  availableReplicas: 2
~~~

Here `spec.replicas: 3` is **desired**, and `status.readyReplicas: 2` is **observed**. A gap does not mean the controller is broken: a Pod might not be Ready yet, have an image error, lack resources, or be mid-rollout. Use `describe` and Pods/Events to find the cause.

**Be careful with output:** YAML/JSON from the API may contain internal data, sensitive `annotations`, or deployment state. Extract only the fields needed when sharing diagnostics; never share `kubectl get secret ... -o yaml` in inappropriate channels.

### 3.7. Customizing columns to compare multiple Pods

`-o custom-columns` is useful for displaying fixed fields in a table:

~~~bash
kubectl -n demo get pods -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase,PODIP:.status.podIP
~~~

Example:

~~~text
NAME                         NODE     PHASE     PODIP
orders-api-6c9dfcf8c-2cx7m  node-a   Running   10.244.1.15
orders-api-6c9dfcf8c-wzr8d  <none>   Pending   <none>
~~~

`<none>` in the NODE column indicates the Pod has not been assigned a node by the scheduler yet. In that case, prioritize `kubectl describe pod` to read scheduler Events rather than checking Service networking.

If formatting for scripts, `-o json` is usually better than parsing text columns, which can vary across versions and resource types. `-o jsonpath=...` is also handy, though quoting and escaping differ between Bash, PowerShell, and other shells. For automation, test directly in the target shell.

### 3.8. Sorting, viewing events, and watching changes

~~~bash
# Sort Pods by creation timestamp (API field).
kubectl -n demo get pods --sort-by=.metadata.creationTimestamp

# List Events to aid investigation near the time of failure.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# Watch Pods during rollout or readiness changes; Ctrl+C to stop.
kubectl -n demo get pods -w
~~~

`-w` or `--watch` streams updates from the API watch, suitable for observing new Pods being created, status changes, or deletions. It does **not** replace metrics/logging systems and can disconnect due to timeouts, network drops, or auth session expiration.

Events have finite retention and repeated occurrences may be aggregated into one record. Absence of old Events does **not** prove no error ever occurred; production environments still require centralized logging and monitoring.

## 4. `kubectl describe`: reading symptoms and causes in context

When `get` reveals an object has an issue, `describe` displays a **human-readable** summary: key fields, conditions, relationships to other resources, and Events attached to the object.

### 4.1. Syntax

~~~bash
kubectl -n demo describe pod orders-api-abc
kubectl -n demo describe deployment orders
kubectl -n demo describe service orders
kubectl describe node node-a
kubectl -n demo describe pvc orders-data
~~~

`describe` typically highlights **resource-specific key information**. It is not a raw YAML dump and does not guarantee identical output formatting across `kubectl` versions.

### 4.2. Reading `describe pod` by section

A Pending Pod or failing container typically shows sections like these (illustrative names and values):

~~~text
Name:             orders-api-abc
Namespace:        demo
Node:             <none>
Status:           Pending
Containers:
  orders-api:
    Image:        registry.example.org/orders:v2
    Port:         8080/TCP
    Requests:
      cpu:        500m
      memory:     512Mi
Conditions:
  PodScheduled:   False
Events:
  Type     Reason            Message
  Warning  FailedScheduling  0/2 nodes are available:
                              2 Insufficient memory.
~~~

**This is illustrative output, not actual execution on a cluster.** How to read it:

- `Node: <none>` and `PodScheduled: False` show no node has been assigned.
- `Requests` describes **the resources the scheduler considers when placing the Pod**.
- `FailedScheduling: Insufficient memory` points to the scheduling/capacity layer.
- There is no evidence yet to blame a broken image or Service routing, because the Pod has not reached that stage.

Once a Pod is assigned to a node but still fails to run, other Events may appear:

| Event/symptom | Layer to inspect |
| --- | --- |
| `FailedScheduling` | CPU/RAM requests, taints/tolerations, nodeSelector, affinity, topology, quota |
| `FailedMount` / `FailedAttachVolume` | PVC/PV, CSI, volume zone/topology, and access permissions |
| `FailedPull` / `ErrImagePull` / `ImagePullBackOff` | Registry, image name, tag/digest, imagePullSecrets, node network path |
| `BackOff` / `CrashLoopBackOff` | Entrypoint/command, exit code, config/env, liveness/startup probes, resource limits |
| `Unhealthy` from probe | App fails probe; check port/path, startup time, dependencies |

Exact Event reasons and messages are emitted by components and can vary by version and plugins. Use the message **as initial evidence**, then corroborate with logs, container status, or node status as needed.

### 4.3. `describe deployment` helps trace the reconcile loop

~~~bash
kubectl -n demo get deployment orders
kubectl -n demo describe deployment orders
kubectl -n demo get replicasets
kubectl -n demo get pods -l app=orders
~~~

In Deployment description, check:

- **Desired / updated / available replicas**: target state vs. qualifying Pods.
- **Strategy**: e.g., RollingUpdate, surge/unavailable settings.
- **Pod template**: image, env, probes, requests/limits.
- **Conditions**: `Available`, `Progressing`, and reasons if rollout stalled.
- **Old/New ReplicaSets** and Events: rollout status, Pod creation, and scaling.

If a Deployment reports `3 desired / 2 available`, find the **Pod that is not Ready** and run `describe pod`. A Deployment only manages replicas; the root cause may lie in a container, scheduler, volume, or the application itself.

### 4.4. `describe service` and `describe node`

For a Service:

~~~bash
kubectl -n demo get service orders -o wide
kubectl -n demo describe service orders
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders
~~~

`describe service` helps verify the selector, Service port/targetPort, ClusterIP, and listed endpoints. If a Service has no backends, compare labels/selectors and check Pod Readiness/EndpointSlices; **do not immediately blame kube-proxy**.

For a Node:

~~~bash
kubectl get nodes -o wide
kubectl describe node node-a
~~~

Key sections: **Conditions** (`Ready`, memory/disk/PID pressure), **Capacity/Allocatable**, Pod count and allocated resources, taints, labels, and Events. `Allocatable` is the resource capacity Kubernetes can schedule to Pods under the scheduler model, not real-time free OS application memory.

### 4.5. Limitations of `describe`

`describe` is convenient for humans but should not be the sole source for automated reporting:

1. Text formatting is not a stable structured API.
2. Events may expire after retention or be aggregated on repeats.
3. Some failure modes are only visible in **container logs**, metrics, controller logs, or cloud systems.
4. `describe` reflects **the moment of query**, with no guarantee it stays identical for the next command.

When exact fields are needed, use `kubectl get RESOURCE NAME -o json`. To explain failure causes, combine `describe`, `get events`, and deeper observability tools.

## 5. `kubectl explain`: looking up the schema before reading or writing YAML

`kubectl explain` documents **the fields supported by an API resource** using OpenAPI/schema information retrieved by `kubectl` from the API server and client discovery. It helps when encountering unfamiliar fields like `spec.selector`, `spec.template`, `resources.requests`, `readinessProbe`, or exploring an object's structure.

### 5.1. Drilling from Kind down to specific fields

~~~bash
# Overview of Deployment and top-level fields.
kubectl explain deployment

# Describe the spec section.
kubectl explain deployment.spec

# Look up the replicas field.
kubectl explain deployment.spec.replicas

# Look up containers inside the Pod template.
kubectl explain deployment.spec.template.spec.containers

# Look up container resources field.
kubectl explain deployment.spec.template.spec.containers.resources
~~~

Paths follow `KIND.field.nestedField`. For array structures like `containers[]`, `explain` describes the **element schema**, without requiring an index like `containers[0]`. To view an entire subtree:

~~~bash
kubectl explain deployment.spec.template.spec.containers --recursive
~~~

`--recursive` can produce very long output. When learning, start from a specific field and expand as needed.

### 5.2. Mapping a Deployment manifest to API structure

Consider this illustrative YAML:

~~~yaml
# Sample snippet for reading structure; no need to apply.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.org/orders:v2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
~~~

You can look up each layer:

| YAML field | Question | Discovery command |
| --- | --- | --- |
| `spec.replicas` | How many Pods are desired? | `kubectl explain deployment.spec.replicas` |
| `spec.selector` | How does the Deployment identify its Pods? | `kubectl explain deployment.spec.selector` |
| `spec.template` | Where is the Pod template defined? | `kubectl explain deployment.spec.template` |
| `spec.template.spec.containers` | How are images and containers declared? | `kubectl explain deployment.spec.template.spec.containers` |
| `spec.template.spec.containers.resources.requests` | How are requested CPU/RAM configured? | `kubectl explain deployment.spec.template.spec.containers.resources.requests` |

Here, the schema explains **which fields exist and what they mean**, while `kubectl get deployment orders -o yaml` shows **the current values of the `orders` object**. The two commands complement each other.

### 5.3. Checking schemas for Service, Pod, PVC, and RBAC

~~~bash
kubectl explain service.spec
kubectl explain service.spec.selector
kubectl explain service.spec.ports
kubectl explain pod.spec
kubectl explain pod.spec.containers
kubectl explain persistentvolumeclaim.spec
kubectl explain role.rules
~~~

For example, if a Service errors on `targetPort`, run `kubectl explain service.spec.ports` and compare with your manifest. If a Pod is unscheduled, inspect `pod.spec.nodeSelector` and scheduling fields. For stateful database storage, inspect `persistentvolumeclaim.spec` before creating a PVC.

### 5.4. API group/version and `--api-version`

A Kind can appear across different groups/versions. Deployments normally use `apps/v1`; Pods and Services belong to core API `v1`. To request schema documentation for a specific version:

~~~bash
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec.template --api-version=apps/v1
kubectl explain service.spec --api-version=v1
~~~

Schema and version support depend on the API server and `kubectl` version. If an option or field is missing, check actual API versions via `api-resources` and compatibility docs; **do not assume** every cluster exposes the exact same set of fields.

### 5.5. `explain` cannot replace runtime observation

| What `explain` answers | What `explain` does not answer |
| --- | --- |
| What is `spec.replicas`? | How many Ready Pods does the Deployment currently have? |
| Which fields does `readinessProbe` have? | Does the HTTP endpoint currently return 200? |
| What values does `resources.requests` accept? | Do Nodes currently have enough capacity to schedule? |
| What is `service.spec.selector` used for? | Does the Service currently have any Ready endpoints? |
| Does a CRD publish schema for explain? | Has the custom controller reconciled successfully? |

Schema docs may also omit **dynamic validation rules**, admission policies, webhook constraints, default controller behavior, or CNI/CSI configuration. Therefore, "valid field" does not mean the workload will run cleanly.

## 6. `kubectl api-resources`: mapping the cluster's own resource types

The Kubernetes API spans many resource groups beyond Pod/Deployment/Service. A cluster may also install Gateway API, cert-manager, metrics API, or CustomResourceDefinitions (CRDs). `kubectl api-resources` uses **discovery** to list resource types advertised by the API server.

### 6.1. Basic invocations

~~~bash
# List API resources advertised by the cluster.
kubectl api-resources

# Show additional columns, usually including verbs.
kubectl api-resources -o wide

# Show only the apps API group (e.g., Deployment, DaemonSet, StatefulSet).
kubectl api-resources --api-group=apps

# Namespaced resource types.
kubectl api-resources --namespaced=true

# Cluster-scoped resource types.
kubectl api-resources --namespaced=false

# Types supporting the specified verbs.
kubectl api-resources --verbs=get,list
~~~

**Note:** the list is advertised by **API discovery**; a user may not have permission to use every verb on every object. API support and RBAC authorization are two separate layers.

### 6.2. Reading the columns

**Illustrative** example:

~~~text
NAME          SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods          po           v1           true         Pod
services      svc          v1           true         Service
nodes         no           v1           false        Node
deployments   deploy       apps/v1      true         Deployment
statefulsets  sts          apps/v1      true         StatefulSet
namespaces    ns           v1           false        Namespace
~~~

| Column | Meaning and usage |
| --- | --- |
| `NAME` | Plural resource name used in the API and usually with `kubectl get` |
| `SHORTNAMES` | CLI aliases like `po`, `deploy`, `svc`; not separate resource types |
| `APIVERSION` | Core `v1` or group/version like `apps/v1`, `batch/v1` |
| `NAMESPACED` | `true` for namespaced resources; `false` for cluster-scoped resources |
| `KIND` | Kind name used in manifests such as `Pod`, `Deployment` |
| `VERBS` (with `-o wide`) | API operations supported by the resource, **not** the user's RBAC permissions list |

### 6.3. Different API groups and colliding names

Kubernetes can serve resources with familiar names across multiple API groups, such as `events` in core API and `events.events.k8s.io` in the Events group. To be explicit:

~~~bash
# Request Deployments from the apps group.
kubectl get deployments.apps -A

# Request Events from the events.k8s.io group.
kubectl -n demo get events.events.k8s.io
~~~

The `RESOURCE.GROUP` notation reduces ambiguity when resource names span multiple groups, especially with CRDs installed. `apiVersion` in a manifest is **group/version**, e.g., `apps/v1`; `deployments.apps` specifies **resource and API group** on the CLI.

To view all advertised API versions, use the companion command:

~~~bash
kubectl api-versions
~~~

`api-versions` returns group/version pairs, whereas `api-resources` shows the **resource types** belonging to those groups/versions.

### 6.4. Custom Resources and CRDs

A cluster may install CRDs defined by an operator or extension. For instance, an illustrative CRD `widgets.example.org` can register resource type `widgets` with Kind `Widget`.

Discovery workflow:

1. Run `kubectl api-resources` to see whether the resource type actually exists.
2. Check **APIVERSION**, **KIND**, **NAMESPACED**, and the exact resource name.
3. If permitted, run `kubectl get RESOURCE -n NAMESPACE` or `-A` matching its scope.
4. Use `kubectl explain RESOURCE` when the CRD publishes OpenAPI/explain schema.
5. Use `kubectl describe RESOURCE NAME` if `kubectl` or extensions provide contextual output; otherwise `get -o yaml/json` is a more reliable source.

**Do not assume `widgets.example.org` is a built-in resource type:** it is only a naming example. A CRD appears only after installation on the target cluster and publication via API discovery.

### 6.5. Why `api-resources` helps with "unknown resource" errors

If running a command like `kubectl get gateways` returns an unknown resource error, possible causes include:

- The API group/CRD is not installed or not served at that version.
- The actual resource has a different name or short name.
- The API server or aggregated API is unavailable, breaking discovery.
- Kubeconfig/context points to the wrong cluster.
- Stale discovery cache or client/server version mismatch in some situations.

`kubectl api-resources` verifies **whether the API advertises that type** before investigating specific objects. If the resource exists yet the user gets `Forbidden`, that is normally an **RBAC issue**, not "unsupported API".

## 7. Combining the four commands into a discovery workflow

Follow the sequence **resource type → structure → object → cause** to avoid running commands at random.

~~~mermaid
flowchart TD
    A["Goal: understand or diagnose workload"] --> B{"Know the resource type / API group?"}
    B -->|No| C["kubectl api-resources"]
    B -->|Yes| D{"Know YAML fields / meaning?"}
    C --> D
    D -->|No| E["kubectl explain KIND.field"]
    D -->|Yes| F["kubectl get type/name -n namespace"]
    E --> F
    F --> G{"Are status and cause clear?"}
    G -->|Yes| H["Record evidence and conclude"]
    G -->|No| I["kubectl describe + Events"]
    I --> J["If needed: logs, metrics, CNI/CSI, controller"]
    J --> H
~~~

### Scenario 1 — Deployment has three replicas, but only two Pods are Ready

**Context:** Application `orders` in namespace `demo` recently rolled out. Clients report intermittent errors, and dashboards show low Ready ratio.

**Step 1: confirm context/namespace and resources.**

~~~bash
kubectl config current-context
kubectl -n demo get deployments.apps orders
kubectl -n demo get pods -l app=orders -o wide
~~~

Here `kubectl get deployment` shows the replica overview and `kubectl get pods` identifies Pods that are NotReady, Pending, or restarting repeatedly.

**Step 2: inspect desired structure/values.**

~~~bash
kubectl explain deployment.spec.replicas
kubectl -n demo get deployment orders -o yaml
kubectl -n demo describe deployment orders
~~~

Compare `spec.replicas` with `status.readyReplicas`, image, readiness probe, and rollout strategy. If a new Pod is not up yet:

~~~bash
kubectl -n demo get pods -l app=orders -o wide
kubectl -n demo describe pod POD_NAME_TO_INSPECT
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

`POD_NAME_TO_INSPECT` must be replaced with an **actual Pod name from `get pods`**. Examples:

- `FailedScheduling`: check node capacity, taints, requests.
- `ImagePullBackOff`: check registry/image tag/credentials.
- Probe `Unhealthy`: check app startup, path, port, and dependencies.

As a result, you investigate the right layer before changing `spec`. These four commands primarily **read state** and do not fix errors themselves.

### Scenario 2 — Service exists but has no serving endpoints

**Context:** Service `orders` is defined and DNS resolves, yet client requests fail.

~~~bash
# Inspect Service and backend Pods.
kubectl -n demo get svc orders -o wide
kubectl -n demo describe svc orders
kubectl -n demo get pods --show-labels

# Inspect EndpointSlices belonging to Service orders.
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders -o yaml
~~~

Compare the Service's `spec.selector` against **actual labels** on Pods, and verify readiness and `targetPort`. Look up related fields:

~~~bash
kubectl explain service.spec.selector
kubectl explain service.spec.ports
kubectl explain pod.spec.containers
~~~

If unsure whether the cluster uses EndpointSlice or another resource, run `kubectl api-resources` first. Missing endpoints may stem from a selector mismatch or unready Pods, so **do not jump to blaming kube-proxy/CNI**.

### Scenario 3 — Pod Pending due to scheduling

**Context:** A newly created Pod has no node.

~~~bash
kubectl -n demo get pods --field-selector=status.phase=Pending -o wide
kubectl -n demo describe pod PENDING_POD_NAME
kubectl get nodes -o wide
kubectl describe node NODE_NAME
~~~

Replace placeholder names with names from actual output. If the Pod has not been assigned any node yet, you do not need `describe node NODE_NAME` for one specific node unless the scheduler/Events point to it; first inspect all nodes and `FailedScheduling` reasons. Then use:

~~~bash
kubectl explain pod.spec.nodeSelector
kubectl explain pod.spec.affinity
kubectl explain pod.spec.tolerations
kubectl explain pod.spec.containers.resources
~~~

Check requests/limits, node selector, affinity, taints/tolerations, and quotas. If the cause is insufficient CPU/RAM, deleting the Service will not help.

### Scenario 4 — Cluster has an operator CRD

**Context:** An operator tells you to inspect a resource created by an operator, but you do not know its Kind.

~~~bash
kubectl api-resources -o wide
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Locate the corresponding API group matching the name/group provided. Then use the exact resource type and namespace; general syntax pattern:

~~~text
kubectl get RESOURCE.GROUP -n NAMESPACE
kubectl get RESOURCE.GROUP OBJECT_NAME -n NAMESPACE -o yaml
kubectl explain KIND_OR_RESOURCE
kubectl describe RESOURCE.GROUP OBJECT_NAME -n NAMESPACE
~~~

This is a **syntax template**, not an assumed existing resource name. Some CRDs have incomplete schemas or incompatible explain versions; in that case inspect the object's YAML/JSON directly along with the operator's documentation.

## 8. Safe observation command set for a new cluster

Suppose you were just granted **read-only** access to a lab cluster. A sensible discovery sequence:

~~~bash
# 1. Confirm where kubectl is pointing.
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info

# 2. View cluster scope.
kubectl get namespaces
kubectl get nodes -o wide

# 3. See which resources the API server supports.
kubectl api-resources
kubectl api-resources --api-group=apps

# 4. Inspect workloads in the authorized namespace.
kubectl -n demo get deployments,replicasets,pods,services -o wide
kubectl -n demo get statefulsets,jobs,cronjobs
kubectl -n demo get pvc

# 5. Observe causes if state does not match expectations.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# 6. Look up schema if a configuration field is unfamiliar.
kubectl explain deployment.spec.template.spec
kubectl explain service.spec
~~~

If `Forbidden` occurs at any step, stay within your granted scope and use `kubectl auth can-i` to verify permissions. Never try to bypass RBAC to finish an exploration exercise. If namespace `demo` does not exist, substitute an authorized namespace; the `get` commands above do not create new namespaces or resources.

### 8.1. A useful observation record

To report an incident clearly, structure the record:

| Field | Illustrative example |
| --- | --- |
| Cluster/context | `lab-k8s`; confirm cluster endpoint |
| Namespace | `demo` |
| Workload | `deployment/orders` |
| Desired | `spec.replicas=3` |
| Observed | `readyReplicas=2`, one Pod `Pending` |
| Latest evidence | `FailedScheduling: Insufficient memory` in Events |
| Cross-checked | Node allocatable, container requests, and taints |
| Proposed action | Adjust capacity or resource requests after impact analysis |

Such a report separates **symptoms**, **evidence**, and **proposals**. Do not paste full YAML containing credentials or system details into shared channels.

## 9. Comparing the four commands and common beginner mistakes

### 9.1. Choosing commands by goal

| Goal | Quick command | Why? |
| --- | --- | --- |
| List Pods in a namespace | `kubectl -n demo get pods` | Basic list and status |
| See which node each Pod runs on | `kubectl -n demo get pods -o wide` | IP/NODE columns |
| View labels to match selectors | `kubectl -n demo get pods --show-labels` | Actual labels on Pods |
| View actual Deployment fields | `kubectl -n demo get deploy orders -o yaml` | Spec/status and metadata |
| Find out why a Pod is not running | `kubectl -n demo describe pod POD_NAME` | Events, conditions, resources |
| See why a rollout has issues | `kubectl -n demo describe deploy orders` | ReplicaSets, conditions, events |
| Understand `targetPort` | `kubectl explain service.spec.ports` | Field schema/meaning |
| Check if cluster supports `statefulsets` | `kubectl api-resources --api-group=apps` | API discovery |
| List cluster-scoped resource types | `kubectl api-resources --namespaced=false` | Cluster-scoped types |
| Verify Pod read permission | `kubectl auth can-i list pods -n demo` | RBAC check |

### 9.2. Ten misconceptions to avoid

**1. "`kubectl get all` returns every resource in the cluster."** False. `all` is a selective group and omits many API resources such as PVCs, Secrets, or CRDs. Use `api-resources` to discover and list the needed types.

**2. "Omitting `-n` means looking across all namespaces."** False. Normally you only see **the context's default namespace**. Use `-A` when appropriate and authorized.

**3. "`STATUS=Running` means the app is always serving traffic."** False. Readiness and actual serving health may still be failing; inspect `READY`, probes, Service endpoints, and logs.

**4. "`CrashLoopBackOff` is a Pod phase."** False. It is usually a container waiting/retry status presented by `kubectl`; inspect `containerStatuses` and Events.

**5. "`get -o wide` displays the full API object."** False. For complete contents, use `-o yaml` or `-o json`; for explanations, use `describe`.

**6. "`describe` can replace JSON API output for automation."** Not recommended. It is human-oriented text and is not as stable as structured JSON/YAML.

**7. "`explain` tells me why a Pod is failing."** False. It explains **schema**, not the runtime state of a specific object.

**8. "`api-resources` lists a resource, so I have permission to read it."** False. API availability and RBAC are independent. Use `auth can-i` if you get `Forbidden`.

**9. "No Events means no error ever happened."** False. Events can expire, be aggregated, or be rate-limited; use logs/metrics/history for historical investigations.

**10. "Context name matches cluster name, so it must be the right environment."** False. A context is client config and may point to a different or stale endpoint. Confirm the API server, namespace, identity, and cloud scope when needed.

### 9.3. Common CLI errors

| Message or symptom | Possible cause | Verification step |
| --- | --- | --- |
| `The connection to the server ... was refused` | Wrong API endpoint, cluster not running, network/VPN unreachable | `kubectl config current-context`, `cluster-info`, connectivity |
| `Unauthorized` / `You must be logged in` | Invalid or expired credential/token/certificate | Check auth flow/kubeconfig per cluster procedure |
| `Forbidden` | RBAC denies the requested operation | `kubectl auth can-i ...`, namespace, and role |
| `NotFound` | Object does not exist in selected scope, wrong name/namespace/group | `get` list, context, namespace, `api-resources` |
| `the server doesn't have a resource type ...` | Typo in resource, missing CRD, API discovery error | `api-resources`, group/version, API extension status |
| `No resources found` | No objects returned in queried scope/selector | Check `-n`, `-A`, label selector, object name |
| `field label not supported` | Field selector not supported by server for that resource | Drop that field selector; use client-side JSON querying if appropriate |
| `explain` misses expected field | Different API version, CRD/schema lacks field, `kubectl` version | `api-resources`, `--api-version`, corresponding schema |
| `describe` shows Events, or old ones are gone | Old errors aged out by TTL/aggregation | Logs/metrics/monitoring or safe reproduction |

**Do not disable TLS checks, edit kubeconfig from unknown sources, or escalate RBAC** just to make an observation command run. Verify identity and target environment before continuing diagnosis.

## 10. Practice exercises and self-check

### Exercise 1 — Pods not visible

You run `kubectl get pods` and get `No resources found`, yet a colleague says the cluster has a `payments` workload in namespace `staging`. Choose the right inspection commands.

**Suggested answer:**

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl -n staging get pods
kubectl -n staging get deployments
~~~

You cannot conclude the cluster has no Pods because the first command only queries the default namespace. If RBAC limits access, `-A` may be denied; query the authorized namespace directly.

### Exercise 2 — Reading the gap between `spec` and `status`

Deployment `orders` has `spec.replicas: 4` but `status.readyReplicas: 2`. What should you inspect before suggesting increasing replicas?

**Suggested answer:** `kubectl get deployment orders -o yaml`, `kubectl describe deployment orders`, `kubectl get pods -l app=orders -o wide`, and `kubectl describe pod` for unready Pods. Do not increase replicas when the real issue is image pull, readiness, scheduling, or quota.

### Exercise 3 — Two schema paths

You want to know which field sets the replica count and which declares container images in a Deployment. Look them up with `explain`.

**Suggested answer:**

~~~bash
kubectl explain deployment.spec.replicas
kubectl explain deployment.spec.template.spec.containers
~~~

`spec.template` is the **Pod template** in the Deployment; `image` is declared per container inside that Pod template.

### Exercise 4 — Distinguishing namespaced and cluster-scoped

You are unsure whether `StorageClass` and `PersistentVolumeClaim` belong to a namespace or the entire cluster. How do you find out?

**Suggested answer:**

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Compare the `NAMESPACED` column: PVC is namespaced, while StorageClass is cluster-scoped. You can run `kubectl get pvc -A` and `kubectl get storageclasses` to inspect if authorized.

### Exercise 5 — Filtering Pending Pods

You need to find all Pods in namespace `demo` in phase `Pending`. Which command do you use and what should you do next?

**Suggested answer:**

~~~bash
kubectl -n demo get pods --field-selector=status.phase=Pending -o wide
kubectl -n demo describe pod PENDING_POD_NAME
~~~

Check `PodScheduled` and Events. If awaiting node assignment, inspect scheduling/capacity first; if assigned to a node, inspect image/volume/container startup events.

### Exercise 6 — API exists but cannot be viewed

`kubectl api-resources` shows `deployments`, yet `kubectl get deployments -A` returns `Forbidden`. Is Kubernetes missing the Deployment API?

**Suggested answer:** No. API discovery proves the resource type is served, whereas `Forbidden` shows RBAC denied the `list` operation at the requested scope. Check permissions in your granted namespace:

~~~bash
kubectl auth can-i list deployments.apps --namespace demo
kubectl -n demo get deployments.apps
~~~

### Exercise 7 — Service has no endpoints

Service `catalog` has a ClusterIP, but `describe service` shows no matching endpoints. What should you inspect?

**Suggested answer:** Check `spec.selector` and `ports`, Pod labels, readiness, and EndpointSlices:

~~~bash
kubectl -n demo get service catalog -o yaml
kubectl -n demo get pods --show-labels
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml
kubectl explain service.spec.selector
~~~

Do not rush to restart kube-proxy: missing endpoints usually start with labels/selectors or unready Pods.

### Exercise 8 — Exploring a new CRD

You are told an operator was installed with Kind `DatabaseCluster`, but do not know whether it is namespaced or which group/version it uses. What should you do?

**Suggested answer:** Run `kubectl api-resources -o wide`, find the actual Kind and group/version, check `NAMESPACED`, then use the full resource name with `kubectl get`. If schema is available, use `kubectl explain`; otherwise inspect YAML/JSON of an accessible object.

## 11. Summary of effective usage rules

When entering a cluster, **verify context and namespace first**, then match the four commands to their goals:

| Command | Quick mnemonic | Best usage |
| --- | --- | --- |
| **`api-resources`** | *What types exist?* | View resource type, Kind, API group/version, scope, and short names |
| **`explain`** | *What does this field mean?* | Understand `spec`, nested fields, schema, and API versions |
| **`get`** | *How is the object right now?* | List, filter, inspect spec/status via table/YAML/JSON |
| **`describe`** | *Why is it like that?* | Read conditions, events, scheduling, containers, volumes, and links |

A consistent workflow is **`api-resources → explain → get → describe`**, though running all four every time is not mandatory. If you already know the resource type, start directly with `get`; if an error appears, move to `describe` and relevant logs/metrics. Technical conclusions must rest on **actual state, event evidence, and proper access rights**.

Mastering these four commands helps you explore a cluster systematically before deploying or changing workloads: knowing which APIs exist, how to declare them, which state controllers are reconciling toward, and what prevents actual state from converging to desired state. This is the foundational skill for learning Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and safe Kubernetes troubleshooting.
