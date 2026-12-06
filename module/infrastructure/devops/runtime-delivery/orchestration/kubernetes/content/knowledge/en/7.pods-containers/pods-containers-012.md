# Updatable Pod Resources and When a Replacement Pod Must Be Created

Kubernetes manages workloads by **desired state**, yet that does not mean every field on an existing Pod can be edited in place. Certain metadata and a specific subset of Pod spec fields permit updates; most structural fields governing how a Pod is created, scheduled, and wired into the runtime carry **immutable** constraints. When those properties need to change, the standard approach is **creating a new Pod**, typically via a Deployment, StatefulSet, DaemonSet, or Job.

This lesson belongs to the **Pods and Containers** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It forms the foundation for deploying, updating, monitoring, and troubleshooting Kubernetes workloads, linking Pod/Deployment/Service management with networking, storage, scheduling, RBAC, autoscaling, and safe operations.

**Opening scenario:** A Pod named **web-abc** is running. You want to change its image, add an environment variable, move it to another node, or increase its memory. These four goals do not use the same mechanism. To avoid validation errors and unnecessary disruption, you must know which fields can be updated in place, which require a new Pod, and which controller level should be edited.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **Pod object**, **container instance**, **Pod template**, and **workload controller**.
- Identify field groups updatable directly on a Pod, fields that must remain unchanged, and version/feature-dependent exceptions.
- Distinguish **container restart**, **Pod update**, **Pod deletion/recreation**, and **Deployment rollout** using UID, Pod IP, node, container ID, and status.
- Understand why editing Pods directly rarely persists when Pods are managed by a Deployment/ReplicaSet.
- Change images, commands, env, volumes, scheduling, resource requests/limits, and labels using the right mechanism.
- Practice with `kubectl` to verify UIDs before/after updates and observe immutable field errors via dry-run.
- Diagnose issues such as **422 Unprocessable Entity**, **Forbidden**, stalled rollouts, `Terminating` Pods, insufficient capacity, and non-Ready containers.

## 2. The Pod Is the Scheduling Unit; Containers Are Processes Inside the Pod

A Pod is a Kubernetes API object holding one or more containers sharing specific resources such as the Pod's network environment and volumes. The scheduler assigns **a Pod to one node**; kubelet on that node coordinates with the container runtime to create and supervise the containers.

~~~mermaid
flowchart TD
    D["Deployment: spec.template"] --> RS["ReplicaSet"]
    RS --> P1["Pod A: UID=P1, node=worker-1"]
    RS --> P2["Pod B: UID=P2, node=worker-2"]
    P1 --> C1["Container instance / process"]
    P2 --> C2["Container instance / process"]
    C1 -. "Restart" .-> C1N["New container instance, Pod UID=P1"]
    D -. "Template change" .-> RS2["New ReplicaSet"]
    RS2 --> P3["New Pod: UID=P3"]
~~~

There are three lifecycle layers:

| Layer | Typical Change | What to Observe |
| --- | --- | --- |
| **Pod object** | Metadata or permitted spec fields updated | **metadata.uid**, **resourceVersion**, Pod status |
| **Container inside Pod** | Kubelet restarts container on process crash or image change | **containerID**, **restartCount**, logs |
| **Workload controller** | Deployment updates Pod template, creates new ReplicaSet/Pods | New Pod UID, rollout revision, **readyReplicas** |

**A container restart does not mean the Pod was recreated.** Kubelet can start a new container instance inside the same Pod; here **Pod `metadata.uid` stays the same**. Conversely, if a Pod is deleted and a controller creates a replacement Pod, the new Pod gets a **different UID** and may receive a different name, IP, and node.

**Pods do not "migrate" from node A to node B.** Once bound to a node, moving a workload to another node normally requires creating a replacement Pod on the target node through a controller and scheduling.

## 3. Why Is Pod Spec Restricted From Arbitrary Updates?

A Pod spec holds many properties consumed by the runtime or scheduler at Pod creation time: target node, volumes, network namespace, container command, environment, security context, service account, Linux/Windows options, and more. Arbitrarily changing those fields on a running Pod would make API state diverge from what the runtime actually initialized.

Therefore, **Pod spec is largely immutable after creation**, aside from a well-defined set of exceptions in the Kubernetes API. When receiving a PATCH/UPDATE/APPLY request, the API server validates not only RBAC permissions but also whether the field mutation is allowed; attempting to alter an immutable field results in rejection.

Example after a Pod has already been created:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-demo
  namespace: pod-update-lab
spec:
  containers:
    - name: web
      image: nginx:1.27.5
      env:
        - name: APP_MODE
          value: stable
~~~

Updating the container **image** may be permitted under API constraints. Adding a new variable **APP_MODE_NEW** by patching the existing Pod is normally rejected. To apply a new environment variable, create a replacement Pod with the updated spec—ideally by editing a Deployment's Pod template.

## 4. Fields Commonly Updatable Directly

Exact accepted fields depend on **Kubernetes version, API validation, subresources, feature gates, and Pod state**. The table below summarizes key groups and operational limits.

| Group / Field | Mutability | Notes |
| --- | --- | --- |
| **metadata.labels** | Generally updatable | May cause Services, NetworkPolicies, selectors, and observability tools to match a different set of Pods |
| **metadata.annotations** | Generally updatable | Admission policies or controllers may protect specific annotations |
| **spec.containers[*].image** | Updatable under appropriate API rules | Kubelet reconciles the container with the new image; Pod UID stays the same if not recreated |
| **spec.initContainers[*].image** | API has exceptions for image updates | Do not assume an already-completed init container will re-run; actual behavior depends on state and init type |
| **spec.activeDeadlineSeconds** | Certain valid updates allowed | Validation-constrained; can affect Pod deadline |
| **spec.tolerations** | Typically **append-only** | Cannot freely remove or edit existing tolerations on the Pod |
| **spec.schedulingGates** | Gates can be **removed** with Pod Scheduling Readiness | Not an arbitrary add/remove list after Pod creation |
| **Container resources requests/limits** | Can be resized in place on clusters supporting the feature | Uses the **Pod resize** mechanism and obeys bounds/conditions; do not assume every version/runtime supports it |
| **metadata.finalizers** | Editable within lifecycle constraints | Never strip finalizers manually to force deletion before understanding cleanup controllers |
| **ephemeral containers** | Can be **added** via dedicated subresource if supported | Not edited via normal Pod spec; cannot freely delete/edit added ephemeral containers |
| **Pod status** | Updated by authorized components via **/status** | Users must not edit directly to "make a Pod Ready" |

**Accuracy note:** This is not a blanket license to mutate every value inside those fields. For example, **tolerations** are restricted to additions; **activeDeadlineSeconds** has update constraints; CPU/memory resizing has specific conditions. Kubernetes also defines narrow validation exemptions for special fields or Pods in specific states. Always inspect the API server's validation response and verify supported features on your target cluster.

### 4.1. Changing Labels Is Valid Yet Has Immediate Side Effects

~~~bash
kubectl -n pod-update-lab label pod web-demo purpose=diagnostics --overwrite
~~~

This updates the Pod's labels. If the label participates in a Service, Deployment/ReplicaSet, or NetworkPolicy selector, editing it can alter routing, ownership, and network policies as controllers observe the change.

**Recommendation:** edit routing and policy labels in the workload controller's manifest source so Deployment/ReplicaSet selectors and Pod templates stay consistent. Mutate labels directly on a Pod only when you understand the effect across that Pod's lifetime.

### 4.2. Updating a Container Image on an Existing Pod

Suppose a standalone Pod runs **nginx:1.27.5**:

~~~bash
kubectl -n pod-update-lab set image pod/web-demo web=nginx:1.27.5-alpine
~~~

This asks the API to update container **web**'s image in place on that Pod. The Pod object retains its UID while kubelet reconciles the container to the new image. Re-check container status and readiness, because the new image might fail to pull or fail at startup.

Do not use this as a deployment strategy for Pods managed by a Deployment. The controller retains its own **Pod template**, and future Pods will use the template rather than preserving manual edits made to old Pods.

### 4.3. Adding a Toleration Does Not Auto-Move a Pod

Once a Pod is scheduled onto a node, adding a valid toleration does not make the scheduler pick a new node. A **toleration** permits scheduling onto nodes with matching taints during placement; it is not a command to migrate running Pods between nodes. To change placement, edit the Pod template or controller and create replacement Pods.

### 4.4. Pod Scheduling Gates

A Pod with **spec.schedulingGates** is held back from scheduling until the gates are removed. An orchestration system can clear scheduling gates via supported API updates. This differs from arbitrarily editing `nodeSelector`/`affinity` on an already-scheduled Pod; inspect Pod state and current version mechanics.

## 5. Which Fields Usually Require Creating a New Pod?

The following changes to an **existing Pod spec** are normally rejected via direct PATCH/UPDATE:

| Config Group | Example Change | Standard Workflow |
| --- | --- | --- |
| **Main container count and identity** | Add/remove container or rename container | Edit **Pod template**, create new Pods |
| **Command and arguments** | Change **command**, **args**, `workingDir` | Create new Pod from updated template |
| **Environment variables** | Add/change **env**, **envFrom** | Create new Pod; do not expect container restart to read new env |
| **Volumes** | Add/remove volumes, change `volumeMounts`, volume source type | Create new Pod; ensure PVC/data safety |
| **Scheduling/placement** | Change **nodeName**, `nodeSelector`, `affinity`, topology spread | Create new Pod with new constraints; narrow state/feature exceptions do not override this rule |
| **ServiceAccount** | Change **serviceAccountName** | Create new Pod to pick up new identity/config |
| **Container ports** | Change **ports** list in Pod spec | Create new Pod; align Service `port`/`targetPort` |
| **Security and runtime** | Change `securityContext`, `runtimeClassName`, `hostNetwork`, or sandbox policy | Create new Pod per runtime capability and validation |
| **Restart policy and init options** | Change **restartPolicy**, `shareProcessNamespace`, etc. | Create new Pod |
| **Pod-scoped storage or network identity** | Move Pod to another node or get a fresh/intended IP | Do not move Pod in place; create replacement Pod |

Narrow **feature/version exceptions** exist for Pods still gated before scheduling or via specialized subresources. Do not extrapolate those exceptions into a rule that running Pods can mutate arbitrary fields freely.

**Common pitfall:** *spec.containers[*].image* may be updatable, yet *spec.containers[*].env* and *spec.containers[*].command* do not share that mutability. `image` is an exception, not evidence that the whole container spec is mutable.

### 5.1. Resource Requests/Limits and In-Place Pod Resize

Changing CPU/memory depends on **cluster version**. The **in-place Pod resize** feature allows adjusting certain container resources on an existing Pod when supported by the cluster and conditions permit. It can use the **/resize** subresource and dedicated resize status; actual execution depends on kubelet, runtime, QoS, available node capacity, and resource rules.

Do not assume every field in **resources** can be resized or that every resize succeeds immediately. Increasing a memory request may remain pending if the node lacks capacity; reducing memory must also respect actual runtime usage and system constraints.

For workloads managed by a Deployment, there is an additional **controller-level** distinction: editing **spec.template.spec.containers[*].resources** on a Deployment normally triggers a **rollout creating new Pods**, even on Kubernetes versions that support in-place Pod resizing. Choose the right management layer and change policy before acting.

## 6. Ephemeral Containers and Status Are Specialized Update Paths

### 6.1. Ephemeral Containers for Debugging

Kubernetes provides **ephemeral containers** to attach a temporary container for investigating a running Pod, typically via **kubectl debug** and the **pods/ephemeralcontainers** subresource:

~~~bash
kubectl -n pod-update-lab debug -it pod/web-demo \
  --image=busybox:1.36 \
  --target=web \
  -- sh
~~~

The command illustrates a Bash-style shell. Joining the target container's process namespace depends on the runtime and Pod configuration; **--target** does not guarantee visibility into every process in all setups.

Ephemeral containers differ significantly from regular containers: they are not for serving application traffic, lack regular restart behavior, cannot be removed or freely edited once added, and use a dedicated subresource. RBAC permissions for **pods/ephemeralcontainers** can differ from Pod update permissions.

**Adding an ephemeral container is not a way to modify a Pod template** or update an application's image/command.

### 6.2. Pod Status Is Not User-Assigned Desired State

Kubelet and authorized controllers update **Pod status** to report observed reality:

~~~text
Pending -> Running -> Succeeded / Failed
               |
               +-- Container Waiting / Running / Terminated
               +-- Pod conditions (Ready, ContainersReady, ...)
~~~

Pod phase is not a complete map of container lifecycle. A Pod in phase **Running** can still have failing, unready, or restarting containers. **CrashLoopBackOff** is a container waiting reason, not a separate Pod phase value.

Never PATCH **status.phase: Running** to "fix" an application error. Diagnose the underlying container image, command, volumes, scheduling, readiness, liveness, resources, or node.

## 7. How Does Container Restart Differ From Pod Replacement?

Both can look similar at a quick glance, yet their operational effects differ greatly.

| Scenario | Pod UID | Container ID | Pod IP / Node | Needs Controller to Create New Object? |
| --- | --- | --- | --- | --- |
| Container crashes and kubelet restarts it | **Usually unchanged** | **May change** | Usually unchanged | No |
| Liveness probe fails, container restarts | **Unchanged** | Usually changes | Usually unchanged | No |
| Permitted direct image update on Pod | **Unchanged** if Pod not recreated | May change as kubelet replaces container | Usually unchanged | Not required |
| Pod managed by ReplicaSet is deleted | Old Pod gone; **new Pod has new UID** | New container | May get new IP/node | Yes |
| Deployment updates Pod template | New Pods get **new UIDs** | New container | May change | Yes |
| Pod evicted, node lost or drained | Usually needs replacement Pod if controlled | New container | May change | Yes, depending on controller |

**Pod IP must not be treated as a durable identity.** When a Pod is replaced, its IP can change; Services and EndpointSlices shield clients from dynamic backends. With StatefulSets, Pod names are ordinal-stable, yet **UIDs still change whenever a Pod is recreated**.

### 7.1. Bare Pods Without a Controller

A Pod created directly as **kind: Pod** is not recreated automatically if deleted. During crashes, kubelet can restart containers per **restartPolicy** while the Pod exists; once the Pod object itself is deleted, there is no Deployment/Job/ReplicaSet to restore desired replicas.

### 7.2. Pods Managed by a Deployment

A Deployment uses ReplicaSets to maintain replica count. Deleting a Pod prompts the ReplicaSet controller to notice the missing replica and create a replacement Pod. Updating the Deployment's **spec.template** creates a **new ReplicaSet** and executes a rolling update—the standard way to release updated app configurations.

### 7.3. `restartPolicy` Is Not a "Create New Pod" Mechanism

Values **Always**, **OnFailure**, and **Never** control whether kubelet restarts containers inside a Pod, depending on container type and context. They never create a new Pod object with a new UID. Recreating Pods is the job of controllers or clients.

## 8. Updating at the Right Level: Pod or Deployment?

The key question is not just "can this field be updated?" but "**who owns the desired state of this field?**"

~~~mermaid
flowchart TD
    A["Want to change workload"] --> B{"Managed by Deployment / controller?"}
    B -->|Yes| C["Edit Pod template / GitOps or Helm source"]
    C --> D{"Did spec.template change?"}
    D -->|Yes| E["Controller rolls out, new Pods created"]
    D -->|No| F["May only change replicas or controller metadata"]
    B -->|No| G{"Does API allow mutating the Pod field?"}
    G -->|Yes| H["Controlled update; check UID and readiness"]
    G -->|No| I["Create new Pod and coordinate cutover"]
    E --> J["Monitor rollout, Pod Ready, endpoints, and events"]
    H --> J
    I --> J
    F --> J
~~~

### 8.1. Changing Deployment Image: New Pods Appear

~~~bash
kubectl -n production set image deployment/web web=registry.example.com/web:1.5.0
kubectl -n production rollout status deployment/web --timeout=180s
~~~

This updates **spec.template.spec.containers[*].image** on the Deployment. The controller creates/adjusts a ReplicaSet and rolls out Pods running the new image. Old Pods are replaced according to rollout strategy and readiness instead of manually patching individual old Pods.

Before running in production, verify image availability, registry permissions, rollout strategy, cluster capacity, and GitOps/Helm sources. If GitOps still declares the old image, reconciliation can revert the Deployment back to the older version.

### 8.2. Changing Replicas Does Not Replace All Pods

~~~bash
kubectl -n production scale deployment/web --replicas=4
~~~

This adjusts the desired replica count; the controller **adds or removes Pods** to reach the new target. It does not create a new ReplicaSet revision or replace all existing healthy Pods. If an HPA manages replicas, the count may be adjusted again by autoscaling policies.

### 8.3. Rollout Restart Differs From Container Restart

~~~bash
kubectl -n production rollout restart deployment/web
kubectl -n production rollout status deployment/web --timeout=180s
~~~

**rollout restart** updates an annotation in the Deployment's **Pod template** to trigger a rollout. Replacement Pods are **created fresh** per controller strategy with new UIDs. It is not a command asking kubelet to restart processes in-place inside existing Pods while keeping the same UIDs.

When an app needs to reload config, choose clearly between **in-app live reload** and a **rollout restart**; do not confuse container restarts with rollouts.

### 8.4. Deployment Metadata Differs From Pod Template Metadata

Changing:

~~~yaml
metadata:
  annotations:
    change-ticket: "OPS-123"
~~~

on the **Deployment object** does not trigger a new Pod rollout. Yet changing:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        change-ticket: "OPS-123"
~~~

modifies the Pod template, so the Deployment normally rolls out a new revision. Similarly, editing labels on the Deployment object itself does not update labels on already-created Pods.

## 9. ConfigMap and Secret: Data Changes Do Not Mean Pod Spec Changed

This scenario happens constantly: you update a ConfigMap or Secret and expect the application to use the new value.

### 9.1. Values Injected via Environment Variables

~~~yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: web-config
        key: mode
~~~

Containers receive env values when the process starts. **Editing the ConfigMap afterward does not change environment variables of running processes.** Picking up new values normally requires new containers; with a Deployment, use a rollout restart or Pod template change per system policy.

Editing **env/envFrom** directly on an existing Pod spec is normally rejected by the API because those fields are not directly mutable on a Pod.

### 9.2. ConfigMap/Secret Mounted as Volumes

Supported ConfigMap/Secret volume mounts can have their files updated by kubelet over time, yet **not instantaneously**, and the app must still re-read files or support reload. Mounting via **subPath** has an important caveat: ConfigMap/Secret files mounted with `subPath` generally do not receive automatic updates.

**Changing ConfigMap/Secret contents** differs from **changing the volumes or volumeMounts list in a Pod spec**. Renaming a volume, adding a mount, or switching volume types on an existing Pod normally requires creating a new Pod.

### 9.3. PVCs and Persistent Data

When a Pod is replaced, data on temporary container filesystems can be lost. With PersistentVolumeClaims, data reuse depends on PVC/PV, access modes, CSI driver, node/zone constraints, and how the controller manages claims. Never blindly delete and recreate Pods while applications are writing critical data.

## 10. Scheduling, Networking, and Autoscaling When Pods Are Replaced

### 10.1. Changing `nodeSelector` or Affinity

To move a workload onto an ARM64 node pool or GPU nodes, update scheduling constraints in the **controller's Pod template** and let new Pods schedule. Already-running Pods on old nodes are not migrated in place; new Pods need compatible images/runtimes for the target nodes.

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
~~~

This is a **Deployment spec excerpt**, not a full manifest. Verify that images include **linux/arm64** variants, plus node capacity, taints/tolerations, volumes, and network plugins.

### 10.2. Services and EndpointSlices During Rollouts

Services typically match backends using Pod labels. As a Deployment creates new Pods and deletes old ones, the EndpointSlice controller reflects updated endpoints and readiness/termination states. If a Pod template changes labels and **no longer matches the Service selector**, the Deployment rollout may succeed while the Service loses its backends.

Verify before/after rollout:

~~~bash
kubectl -n production get deployment web -o yaml
kubectl -n production get pods -l app=web -o wide
kubectl -n production get service web -o yaml
kubectl -n production get endpointslices -l 'kubernetes.io/service-name=web'
~~~

Whether endpoints reflect Ready Pods also depends on readiness probes, CNI, and dataplane. **An API update succeeding does not guarantee users can reach the app.**

### 10.3. HPA, PDB, Requests, and Capacity

HPA can alter replicas without touching the Pod template, whereas template edits can trigger rollouts while autoscaling is also active. If new Pods request more CPU/memory, the scheduler may not find nodes with sufficient capacity, leaving Pods `Pending`.

**PodDisruptionBudget (PDB)** governs certain voluntary disruptions such as evictions; do not treat it as a guarantee that every Deployment rolling update waits on PDB budgets. For rolling updates, review **maxSurge**, **maxUnavailable**, readiness, and real availability.

## 11. Example of a Safe Deployment Update

Sample manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: web-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
~~~

When updating **spec.template.spec.containers[0].image** to a new image, the Deployment rolls out new Pods via **RollingUpdate**. With **maxUnavailable: 0**, the controller aims to preserve the desired count of available replicas during updates, though real outcomes still depend on capacity, readiness, quotas, and potential failures. **maxSurge: 1** permits total Pods to exceed desired replicas by at most one during rollout per Deployment semantics.

### 11.1. Pre-Apply Sequence

~~~bash
kubectl config current-context
kubectl -n web-lab get deployment web -o yaml
kubectl diff -f deployment.yaml
kubectl apply --dry-run=server -f deployment.yaml
~~~

**kubectl diff** can exit 1 to indicate differences; distinguish that from execution errors. Server dry-run validates the request through the API without saving changes, yet does not create new Pods or verify runtime behavior.

### 11.2. Monitoring the Rollout

~~~bash
kubectl apply -f deployment.yaml
kubectl -n web-lab rollout status deployment/web --timeout=180s
kubectl -n web-lab get deployments,replicasets,pods -l app=web -o wide
kubectl -n web-lab get events --sort-by=.metadata.creationTimestamp
~~~

If the rollout stalls, inspect Pending Pods, `ErrImagePull`, `CrashLoopBackOff`, readiness failures, or capacity shortages. **Do not blindly re-run `apply`** without understanding the root cause.

### 11.3. Rollback

~~~bash
kubectl -n web-lab rollout history deployment/web
kubectl -n web-lab rollout undo deployment/web
~~~

**rollout undo** works only when the corresponding revision and rollout history are retained; always verify rollout status and actual runtime results afterward. With GitOps, update or revert the canonical config source so synchronization does not reapply the unwanted version.

## 12. Lab: Proving Pod Updates Keep UID While Recreation Changes UID

This lab uses a standalone Pod to observe how the Kubernetes API enforces update limits. **Run only on a test cluster**, never on production workloads.

**Prerequisites:** `kubectl`, permissions to create namespaces/Pods in a test cluster or an assigned lab namespace, active nodes, and access to pull demo images.

### Step 1 — Confirm Context and Prepare Namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace pod-update-lab
kubectl auth can-i create pods -n pod-update-lab
kubectl auth can-i patch pods -n pod-update-lab
~~~

If the namespace already exists, verify it belongs to your lab scope. If lacking permission to create namespaces, use an assigned namespace and update all **metadata.namespace** fields and **-n** flags to match.

### Step 2 — Create Sample Pod

Save **pod-demo.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-demo
  namespace: pod-update-lab
  labels:
    app: pod-update-demo
spec:
  restartPolicy: Always
  containers:
    - name: web
      image: nginx:1.27.5
      ports:
        - containerPort: 80
      env:
        - name: APP_MODE
          value: stable
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
~~~

Validate and create:

~~~bash
kubectl apply --dry-run=server -f pod-demo.yaml
kubectl apply -f pod-demo.yaml
kubectl -n pod-update-lab wait --for=condition=Ready pod/web-demo --timeout=120s
kubectl -n pod-update-lab get pod web-demo -o yaml
~~~

Inspect **metadata.uid**, **spec.containers[0].image**, **status.containerStatuses**, **spec.nodeName**, and **status.podIP**. Never manually edit the UID.

### Step 3 — Update a Valid Label and Check UID

~~~bash
kubectl -n pod-update-lab label pod web-demo purpose=observability --overwrite
kubectl -n pod-update-lab get pod web-demo \
  -o jsonpath='{.metadata.name}{" UID="}{.metadata.uid}{" LABEL="}{.metadata.labels.purpose}{"\n"}'
~~~

The Pod object updates while **UID remains unchanged**. When a label is not referenced in critical selectors, updating it does not require creating a new Pod; actual impact still depends on any resources selecting that Pod.

### Step 4 — Update the Image Directly on the Same Pod

~~~bash
kubectl -n pod-update-lab set image pod/web-demo web=nginx:1.27.5-alpine
kubectl -n pod-update-lab get pod web-demo -o wide
kubectl -n pod-update-lab get pod web-demo \
  -o jsonpath='{.metadata.uid}{" IMAGE="}{.spec.containers[0].image}{"\n"}'
~~~

When the API accepts the image update, **Pod UID stays the same as in Step 2**. Inspect container status, readiness, and events to confirm kubelet actually started using the new image; having an updated image field in spec does not guarantee the new container started cleanly.

### Step 5 — Attempt Changing env via Dry-Run (Expected Rejection)

The command below uses **Bash** quoting and attempts to modify env on the existing container:

~~~bash
kubectl -n pod-update-lab patch pod web-demo \
  --type=strategic \
  --dry-run=server \
  -p '{"spec":{"containers":[{"name":"web","env":[{"name":"APP_MODE","value":"changed"}]}]}}'
~~~

On a Pod created as in the example, changing **spec.containers[*].env** is outside allowed Pod in-place updates. The API is expected to reject it with an immutable-field validation error, typically **422**. **--dry-run=server** lets you test without saving even if accepted; exact error wording depends on version and admission policies.

**Right approach with a Deployment:** edit env inside **Deployment.spec.template.spec.containers[*].env** and monitor the rollout creating replacement Pods.

### Step 6 — Delete the Bare Pod Completely and Recreate From Manifest

Note that **pod-demo.yaml** still specifies **nginx:1.27.5**; this intentionally shows that recreation uses the original manifest.

~~~bash
kubectl -n pod-update-lab delete pod web-demo --wait=true
kubectl apply -f pod-demo.yaml
kubectl -n pod-update-lab get pod web-demo \
  -o jsonpath='{.metadata.name}{" UID="}{.metadata.uid}{" IMAGE="}{.spec.containers[0].image}{"\n"}'
~~~

Expected results:

- **name** remains **web-demo** because you reused the same name.
- **UID** is new and differs from the UID prior to deletion.
- Image comes from the recreated manifest, not preserving earlier manual image updates.
- Pod may receive a different IP, node, and container ID depending on scheduler/runtime.

If deletion stalls or unusual finalizers appear, do not force-recreate or ignore warnings; inspect **deletionTimestamp**, finalizers, and events first.

### Step 7 — Clean Up the Lab

~~~bash
kubectl -n pod-update-lab delete pod web-demo --ignore-not-found
~~~

Delete the namespace only if you created it solely for the lab and verified no one else's resources live inside it.

## 13. Operation Selection Table by Goal

| Goal | Should You Edit the Running Pod Directly? | Standard Workflow for Deployment-Managed Workloads |
| --- | --- | --- |
| Attach observability labels/annotations | Possibly, if unaffected by selectors/policies | Update Pod template if needed on future Pods |
| Update application image | API exception exists on existing Pod | **kubectl set image deployment/...** or edit GitOps/manifest for rollout |
| Change env/command/args | Normally no | Edit **spec.template**, roll out new Pods |
| Add main sidecar | Normally no | Edit Pod template, roll out new Pods |
| Add temporary debug container | Via **ephemeralcontainers** if allowed | Use `kubectl debug` appropriately; do not alter app template |
| Change node/pool, affinity | Scheduled Pods do not move in place | Edit Pod template so scheduler places new Pods |
| Change volumeMounts/volume source | Normally no | Roll out carefully with PVC and consistency checks |
| Scale replicas | Do not edit individual Pods | Change **Deployment.spec.replicas** or HPA |
| Change CPU/memory | In-place resize may exist depending on cluster | Verify resize support; edit Pod template to roll out new resource specs |
| Reload ConfigMap into env | Env of running processes does not auto-update | Controlled restart/rollout or app-level reload |
| Restart a failing container | Kubelet restarts per policy/liveness | Fix root cause first; do not delete Pods to hide errors |
| Replace Pod entirely | Not an in-place update | Controller creates new Pods; monitor availability and rollout |

## 14. Troubleshooting Errors When Modifying Pods

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| **422 Unprocessable Entity**: `Pod updates may not change fields...` | Attempted to edit immutable Pod spec fields | Read rejected field details; edit controller template or create new Pod |
| **403 Forbidden** | RBAC or admission policy denies the action | Check identity, context, namespace, resource/subresource, verb |
| **409 Conflict** | Stale `resourceVersion` or field ownership conflict | Re-read latest object, check `managedFields`/desired state, retry safely |
| Pod spec shows new image yet old container remains or Pod not Ready | Kubelet still reconciling, image error, or app not Ready | Check `describe pod`, container statuses, events, and logs |
| `ImagePullBackOff`/`ErrImagePull` after update | Wrong tag, missing platform manifest, registry auth, or network | Check registry, `imagePullSecrets`, OS/arch, and node connectivity |
| New Pod `Pending` after scheduling/resource edit | No matching node, insufficient capacity, taints/affinity | Check requests, node labels, taints, PV topology, scheduler events |
| New Pod `Running` yet Service has no backends | Service selector mismatch with Pod labels or Pod not Ready | Check Service, Pod labels, EndpointSlice, and readiness |
| Changed ConfigMap env yet app uses old value | Env snapshot taken at container startup | Controlled rollout/restart, or app reload if using volume |
| Prolonged Pod `Terminating` | Graceful shutdown, finalizers, unreachable node, volume unmount | Check `deletionTimestamp`, finalizers, events, kubelet/storage |
| Pod edit worked, then reverted later | Controller recreated Pod from old template | Check `ownerReferences`, Deployment template, and GitOps source |
| New rollout stalls | Bad image, readiness, quota, capacity, or broken config | `rollout status`, `describe` Deployment/Pod, events, logs |

A straightforward investigation sequence:

~~~bash
kubectl config current-context
kubectl -n pod-update-lab get pod web-demo -o yaml
kubectl -n pod-update-lab describe pod web-demo
kubectl -n pod-update-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n pod-update-lab logs pod/web-demo -c web --previous
~~~

**--previous** returns logs only when a prior container instance existed; if the container never started or failed pulling the image, having no previous logs is expected.

### Case A: Want to Change `APP_MODE`, yet PATCH Pod Reports Immutable Field

Do not add broad RBAC permissions or immediately force-delete. Check whether the Pod has an owner; if managed by a Deployment, edit **env** in the Pod template at the config source, review diff, apply, and monitor the rollout. If it is a bare Pod, plan creating a replacement Pod and account for disruption.

### Case B: Changed Pod Image Successfully, Yet It Reverted Next Time

If the Pod is managed by a ReplicaSet, new Pods come from **Deployment.spec.template**. Update the image in the Deployment/GitOps source so future Pods keep the intended image.

### Case C: Changed `nodeSelector`, Yet Pod Still Runs on Old Node

Already-bound Pods do not automatically reschedule. For a Deployment, update the constraint in the Pod template and roll out. Verify capacity, `nodeSelector`/affinity, and taints beforehand, especially when switching between `amd64`/`arm64` or Linux/Windows.

### Case D: Scaled Up, Yet New Pods Are Not Ready

Scaling changes desired Pod counts without replacing healthy old Pods. New Pods may stay `Pending` due to missing capacity, `CrashLoopBackOff` due to app bugs, or unmatched by a Service due to wrong labels. HPA neither creates capacity nor fixes broken images. Separate scheduling, runtime, and networking errors.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "A Pod is a YAML object, so any field can be PATCHed." | Pod specs restrict updates; only select API exceptions are permitted |
| "Updating a Pod's image equals a Deployment rollout." | Pod image update retains Pod UID unless recreated; Deployment rollout creates new Pods |
| "Restarting a container changes the Pod UID." | Container ID may change, yet Pod UID usually stays the same |
| "New Pod with the same name means it's the same old Pod." | A new UID distinguishes a new incarnation |
| "Changing `nodeSelector` moves the Pod to another node." | Already-scheduled Pods do not auto-move; replacement Pods are normally needed |
| "Updating a ConfigMap adds new env vars to running processes." | Env is passed at container start; reload/restart appropriately |
| "Changing `resources` in a Deployment resizes all Pods in place." | Editing a Deployment Pod template normally triggers a rollout, distinct from in-place Pod resize |
| "Rollout restart just restarts processes inside existing Pods." | It modifies the Pod template and deploys replacement Pods |
| "Changing Deployment `metadata.annotations` always triggers a rollout." | Only changes to **spec.template** trigger rollouts in Deployment mechanics |
| "`kubectl delete pod` always creates a replacement Pod." | Only when a controller maintains desired replicas or another recreation mechanism exists |
| "API `apply` succeeding means the app is Ready." | Must check controller status, Pod conditions, EndpointSlices, and live traffic |
| "Force delete solves every `Terminating` Pod." | Can risk data/resource corruption; investigate root cause first |

## 16. Self-Check Questions

1. Why can a Pod object keep its UID across a container restart yet receive a new UID during a Deployment rollout?
2. Can you update **image** and **env** of a container on an existing Pod the same way? Why or why not?
3. For Deployment-managed Pods, why might directly editing a Pod's image fail to persist across future Pod creations?
4. When moving a workload from `amd64` to `arm64` nodes, what must you check besides `nodeSelector`?
5. How do editing Deployment **metadata.annotations** and editing **spec.template.metadata.annotations** differ?
6. How do ConfigMap edits affect processes differently when consumed via **env** versus **volume mounts**?
7. How does in-place Pod resizing differ from editing CPU/memory in a Deployment Pod template?
8. When the API rejects a Pod update due to immutable fields, how should you identify the owner/controller and design the change?
9. Why can **kubectl rollout restart** change Pod UIDs whereas **kubectl label pod** usually does not?
10. A new Pod is running, yet the Service has no Ready endpoints. Besides label selectors, ports, and readiness, what else should you inspect?

**Takeaway:** **A Pod is an API unit with many immutability constraints after creation**. Use direct updates only for permitted fields, understand specialized subresources/features like ephemeral containers and resizing, and edit the **workload controller's Pod template** for durable application changes. Always verify **UID, rollout progress, Pod readiness, events, and Service endpoints** to distinguish an accepted API update from a workload actually ready to serve.
