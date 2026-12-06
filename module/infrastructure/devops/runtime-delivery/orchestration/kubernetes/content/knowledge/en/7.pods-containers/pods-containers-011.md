# Downward API to Expose Metadata and Resource Information to Containers

## Lesson Objectives

In Kubernetes, an application running inside a container sometimes needs to know about the **Pod hosting it**: the Pod name to attach to logs, the namespace to distinguish environments, a version label to tag releases, or CPU/memory requests and limits to tune runtime parameters. If all these values had to be hard-coded into the image, every new Pod or environment change would require changing static config.

The **Downward API** provides a mechanism to inject **a set of Pod metadata and container resource values** into a container via **environment variables** or **volume-mounted files**, without requiring the application to call the Kubernetes API server directly.

After this lesson, you will be able to:

- Explain what the Downward API is, what component supplies the data, and why it fits Kubernetes's desired-state model.
- Use `env.valueFrom.fieldRef` to pass Pod name, namespace, UID, IP address, Node name, and specific labels/annotations.
- Use `env.valueFrom.resourceFieldRef` to expose CPU/memory requests and limits to containers in chosen units.
- Declare a `downwardAPI` volume to expose metadata as files, and know when `containerName` is required in `resourceFieldRef`.
- Distinguish environment variables resolved at container startup from metadata files that kubelet can update over time.
- Identify limits regarding supported fields, permissions, secrets, update latency, and multi-container Pods.
- Practice deploying a Pod, inspecting values, editing labels/annotations, and diagnosing mismatches.
- Apply the Downward API safely when deploying, updating, monitoring, and troubleshooting workloads on a cluster.

**Scope:** This lesson sits in the *Pods and Containers* chapter of the Kubernetes module. The Downward API is foundational alongside Pods, Deployments, Services, networking, storage, scheduling, resources, RBAC, and autoscaling; it does not replace the full Kubernetes API, application configuration systems, or monitoring stacks.

## 1. The Problem: An Application Wants to Know Its Own Runtime Context

Suppose Deployment `orders-api` runs three Pods:

```text
orders-api-7f6c8dfc76-bq4m2
orders-api-7f6c8dfc76-j9r7x
orders-api-7f6c8dfc76-pn82v
```

All three Pods run the same application image yet have **different Pod names, UIDs, IPs, and potentially Nodes**. When collecting logs, operations wants to identify which Pod emitted each record. Meanwhile, the app may read `app.kubernetes.io/version` to include release info in diagnostics, or read its memory limit to size a cache.

An intuitive idea is baking those values into config files or the image, yet problems arise:

1. Pod name/UID/IP are only known when the Pod is created or allocated network resources.
2. The Node running a Pod is chosen by the scheduler, impossible to know at image build time.
3. Reusing the exact same image across dev, staging, and production makes releases far more reproducible than rebuilding per environment.
4. Each container in a Pod can have **different requests/limits**, so assuming one Pod-wide value is incorrect.

The Downward API solves **passing supported fields that Kubernetes already knows into the container**. It does not discover databases, supply secrets, or turn a container into a Kubernetes API client.

## 2. Where Does the Downward API Sit in Cluster Architecture?

The Downward API is Kubernetes's capability to **expose select Pod object fields or container resource specs to that container itself**. Before starting a container, kubelet on the Node receives the PodSpec accepted by the API server along with relevant runtime info. Kubelet coordinates with the runtime to set up the container environment, injecting Downward API values into environment variables or maintaining files in a volume.

```mermaid
flowchart LR
    U["Pod / Deployment Manifest<br/>fieldRef, resourceFieldRef,<br/>downwardAPI volume"] --> A["kube-apiserver<br/>Stores PodSpec and metadata"]
    A --> S["Scheduler picks Node<br/>if Pod unbound"]
    S --> K["kubelet on Node<br/>Syncs PodSpec"]
    K --> E["Environment variables<br/>set at container creation"]
    K --> V["Downward API volume<br/>metadata/resource files"]
    E --> C["Application in container"]
    V --> C
    K --> R["Container runtime via CRI"]
    R --> C
```

This diagram illustrates logical flow; in reality the API server, scheduler, kubelet, and runtime operate asynchronously. Key points:

- **API server** stores the Pod object and metadata; it does not inject environment variables directly into running processes.
- **Scheduler** assigns a Node to the Pod when needed; for example, `spec.nodeName` becomes meaningful after scheduling.
- **Kubelet** on the Node injects Downward API values into container environments/volumes and handles corresponding volume updates.
- **The application** reads standard environment variables or files without needing credentials to call the Kubernetes API for this subset of data.

### 2.1. Why Is It Called "Downward"?

From the Pod's perspective:

```text
Kubernetes API / Pod metadata and PodSpec
                 |
                 | Downward API
                 v
      Container inside that Pod
                 |
                 v
     Environment variables or files
```

Data flows **downward** from the orchestration layer to the application process. This contrasts with an application calling **upward** to the Kubernetes API via client libraries, HTTP, or `kubectl` to query cluster objects.

### 2.2. The Downward API Is Not a New Network Service

You do not create a Service named "downward-api", install an extra Deployment, or open an HTTP port to use supported fields. You declare them directly inside the **PodSpec**.

Users typically consume the Downward API in two forms:

| Form | Where Declared | How App Reads It | Key Characteristics |
|---|---|---|---|
| **Environment variables** | `containers[].env[].valueFrom.fieldRef` or `resourceFieldRef` | Process environment variables | Resolved when container starts; does not update dynamically in a running process |
| **Downward API volume** | `spec.volumes[].downwardAPI.items` and `containers[].volumeMounts` | Files in container filesystem | Certain files reflect metadata changes on kubelet sync cycles; not instantaneous |

Pick the form based on how the application consumes config and whether values change dynamically, not on which form looks "newer."

## 3. Two Reference Types: fieldRef and resourceFieldRef

### 3.1. fieldRef: Reading Pod Fields

`fieldRef` points to a supported field on the Pod object. Example:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
```

When the container is created, Kubernetes populates `POD_NAME`, `POD_NAMESPACE`, and `NODE_NAME`. These values appear as **strings** in the process environment.

Common fields accessible via `fieldRef` in **environment variables**:

| fieldPath | Meaning | Typical Use Case |
|---|---|---|
| `metadata.name` | Pod name | Logging, correlation, instance display |
| `metadata.namespace` | Pod namespace | Environment/workflow grouping |
| `metadata.uid` | Pod UID | Identifying a specific Pod incarnation |
| `metadata.labels['app.kubernetes.io/name']` | Value of a specific label | App identification |
| `metadata.annotations['example.com/revision']` | Value of a specific annotation | Revision reference, non-secret metadata |
| `spec.nodeName` | Node assigned to Pod | Workload placement diagnostics |
| `spec.serviceAccountName` | Pod's ServiceAccount name | Inspecting Pod identity config |
| `status.hostIP` | Node IP per Pod status | Observing host IP when needed |
| `status.podIP` | Assigned Pod IP address | Internal connectivity logs/diagnostics |
| `status.podIPs` | List of Pod IP addresses, where supported | Multi-IP / dual-stack environments |

This list covers common fields, not every `status` or `spec` field. IP fields depend on network assignment timing and cluster version/config. Never assume an IP field is always populated and ready at an arbitrary moment.

**Syntax note:** when selecting an individual label or annotation, use `metadata.labels['<key>']` or `metadata.annotations['<key>']` in `fieldPath`. The square brackets and single quotes are part of the field path syntax.

Example:

```yaml
env:
  - name: APP_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['app.kubernetes.io/version']
  - name: RELEASE_REVISION
    valueFrom:
      fieldRef:
        fieldPath: metadata.annotations['example.com/revision']
```

To read **all** labels and annotations as files, use a Downward API volume; do not assume `fieldPath: metadata.labels` is valid in every env context.

### 3.2. resourceFieldRef: Reading Container Resources

`resourceFieldRef` references **declared requests/limits** for a container, such as CPU and memory:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 256Mi
env:
  - name: CPU_REQUEST_MILLICORES
    valueFrom:
      resourceFieldRef:
        resource: requests.cpu
        divisor: 1m
  - name: MEMORY_LIMIT_MIB
    valueFrom:
      resourceFieldRef:
        resource: limits.memory
        divisor: 1Mi
```

With this setup, `CPU_REQUEST_MILLICORES` typically resolves to `"100"`, and `MEMORY_LIMIT_MIB` to `"256"`. Do not mistake these values for **real-time CPU/RAM usage metrics**.

Common resource fields in examples:

| Resource Field | Description | Example Manifest Value |
|---|---|---|
| `requests.cpu` | CPU requested by container for scheduling/resource management | `100m` |
| `limits.cpu` | Container CPU limit | `500m` |
| `requests.memory` | Memory request | `64Mi` |
| `limits.memory` | Memory limit | `256Mi` |
| `requests.ephemeral-storage` | Ephemeral storage request, where configured/supported | `128Mi` |
| `limits.ephemeral-storage` | Ephemeral storage limit, where configured/supported | `1Gi` |

Kubernetes may support additional resources like huge pages depending on context and version; verify schema/API support on the target cluster for less common fields. In the lab, we use clear CPU/memory fields for easy verification.

### 3.3. What Is `divisor`?

`divisor` sets the **unit of representation** for resource values passed into the variable/file:

| Setting | Original Value | divisor | Expected String Value |
|---|---:|---:|---:|
| `requests.cpu` | `100m` | `1m` | `"100"` |
| `limits.cpu` | `500m` | `1m` | `"500"` |
| `requests.memory` | `64Mi` | `1Mi` | `"64"` |
| `limits.memory` | `256Mi` | `1Mi` | `"256"` |

CPU can be expressed in cores or millicores; memory typically uses bytes, Ki, Mi, or Gi. Always **include the unit in variable names** (e.g., `CPU_LIMIT_MILLICORES`, `MEMORY_LIMIT_MIB`) so applications do not misinterpret numbers.

Actual values follow Kubernetes conversion and rounding rules; if using an indivisible divisor or tiny values, avoid logic assuming unrounded decimals. When tuning concurrency or caches, parse strings defensively with sensible fallbacks.

### 3.4. Why Should You Not Rely on Defaulted Requests/Limits?

A namespace may apply a `LimitRange` to default requests/limits, or admission controllers may mutate the PodSpec before launch. Sometimes omitting a limit yet reading it via the Downward API yields a default derived from Node allocatable capacity rather than "unlimited."

Therefore, if application logic depends on a resource number, **explicitly declare requests/limits**, inspect the real post-admission Pod, and never treat the Downward API as the sole way to gauge available CPU/RAM. Reading a number does not guarantee the Node is free of pressure or that the app has full claim to that capacity at every instant.

## 4. Method 1 — Passing Downward API Data via Environment Variables

Suppose a worker wants to include these fields in logs:

```text
pod=orders-api-... namespace=orders-staging
node=worker-a version=2.4.1 cpu_request_m=100
```

Declare under `spec.containers[].env`:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
  - name: POD_IP
    valueFrom:
      fieldRef:
        fieldPath: status.podIP
  - name: APP_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['app.kubernetes.io/version']
  - name: CPU_REQUEST_MILLICORES
    valueFrom:
      resourceFieldRef:
        resource: requests.cpu
        divisor: 1m
```

### 4.1. How Does the Application Consume Them?

Inside a Linux container, environment variables can be read in shell:

```sh
printf 'pod=%s namespace=%s uid=%s\n' \
  "$POD_NAME" "$POD_NAMESPACE" "$POD_UID"
printf 'node=%s ip=%s appVersion=%s\n' \
  "$NODE_NAME" "$POD_IP" "$APP_VERSION"
printf 'cpuRequestMillicores=%s\n' "$CPU_REQUEST_MILLICORES"
```

In Java:

```java
String podName = System.getenv("POD_NAME");
String namespace = System.getenv("POD_NAMESPACE");
String appVersion = System.getenv("APP_VERSION");
String cpuRequest = System.getenv("CPU_REQUEST_MILLICORES");

// Do not assume values are always present or valid.
int cpuRequestMillicores = 100; // Intentional fallback
if (cpuRequest != null && !cpuRequest.isBlank()) {
    try {
        cpuRequestMillicores = Integer.parseInt(cpuRequest);
    } catch (NumberFormatException ignored) {
        // Log an appropriate warning and proceed with fallback.
    }
}
```

The snippet illustrates reading configuration; in production apps, bind values into validated configuration objects and never log sensitive data.

### 4.2. Easy to Integrate, Yet Static While the Process Runs

When a Pod's `app.kubernetes.io/version` label changes from `1.0.0` to `1.0.1`, `APP_VERSION` **inside the running container is not updated immediately** by Kubernetes. The process keeps its startup environment snapshot.

If the container restarts, kubelet may rebuild the environment from current metadata; however, **never design a system expecting restarts just to pick up a changing label**. When a running application needs to observe updated metadata, use a Downward API volume and file-reload logic.

### 4.3. Not Every Pod Field Is Supported

This is not an arbitrary JSONPath query engine. For example, you cannot assume these work:

```yaml
# Do NOT use arbitrary fieldPaths like these:
fieldPath: status.phase
# Or:
fieldPath: spec.containers[0].image
```

Those paths are not in the standard guaranteed Downward API field set. If you need to observe Pod phases, running container images, or resources of **other Pods**, use the Kubernetes API, monitoring tools, or suitable configuration mechanisms with proper authorization.

## 5. Method 2 — Passing Downward API Data via Volume Files

Applications can read one or more files at a mount path, e.g., `/etc/podinfo/name`, `/etc/podinfo/labels`, or `/etc/podinfo/memory-limit-mib`.

A simple configuration:

```yaml
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: podinfo
          mountPath: /etc/podinfo
          readOnly: true
  volumes:
    - name: podinfo
      downwardAPI:
        items:
          - path: pod-name
            fieldRef:
              fieldPath: metadata.name
          - path: labels
            fieldRef:
              fieldPath: metadata.labels
          - path: annotations
            fieldRef:
              fieldPath: metadata.annotations
```

This snippet shows only an illustrative Pod `spec`, not a full manifest. `path` entries specify filenames **inside the volume**, not arbitrary paths on the Node filesystem.

### 5.1. How Are Labels and Annotations Formatted?

The `labels` file typically presents label pairs line by line, such as:

```text
app.kubernetes.io/name="metadata-reader"
app.kubernetes.io/version="1.0.0"
example.com/environment="lab"
```

This is an **example content format**, not YAML or JSON. Line/label ordering should not be treated as a stable API contract. Applications reading it should parse according to the actual format rather than hard-coding line numbers.

The `annotations` file similarly contains annotation entries. Never place secrets inside annotations assuming they are hidden: any container allowed to mount the volume sees them.

### 5.2. Metadata Files Can Be Updated

Unlike environment variables, file contents in a Downward API volume for fields like **labels/annotations** can be refreshed by kubelet after Pod metadata changes. Updates are **asynchronous and not instantaneous**; applications must re-read files or watch for changes appropriately.

Example:

```text
T0: label app.kubernetes.io/version = 1.0.0
    -> /etc/podinfo/labels reflects 1.0.0

T1: API server accepts label change to 1.0.1

T2: kubelet observes and resyncs volume
    -> /etc/podinfo/labels reflects 1.0.1

Inside the still-running container:
    Environment variable APP_VERSION may still be 1.0.0
```

There is no default "must update in exactly one second" SLA; latency depends on kubelet's sync/watch loop and Node conditions.

### 5.3. `subPath` Trap: Blocks Downward API Volume Updates

If you mount **a single file** from a Downward API volume using `subPath`, the container typically **will not receive subsequent file updates** published by kubelet. Therefore, for data you want to re-read when labels/annotations change, mount the **volume directory** such as `/etc/podinfo` instead of using `subPath` on a single file.

One more implementation detail: Kubernetes may refresh volume contents by swapping symlinks/managed files. If an application opens a file descriptor once and holds it open forever, it may keep reading stale data; the simple fix is **re-opening the file path on each read**.

### 5.4. `resourceFieldRef` in a Volume Must Specify Which Container

A Pod can have multiple containers with different requests/limits. When declaring `resourceFieldRef` inside a `downwardAPI` volume item, you must specify **`containerName`** so kubelet knows which container's resources to read:

```yaml
volumes:
  - name: podinfo
    downwardAPI:
      items:
        - path: cpu-limit-millicores
          resourceFieldRef:
            containerName: app
            resource: limits.cpu
            divisor: 1m
        - path: memory-request-mib
          resourceFieldRef:
            containerName: app
            resource: requests.memory
            divisor: 1Mi
```

Conversely, when placing `resourceFieldRef` inside `env` of **a specific container**, kubelet infers that container if `containerName` is omitted. Always double-check actual names in `spec.containers[].name`; a wrong name can cause Pod rejection or incorrect environment setup.

Fundamentally, the Downward API exposes the **resource specification** to the app. If a cluster supports in-place Pod resize, whether injected resource values update after a resize depends on the feature/version and env/volume mechanics; do not assume every value injected into a process automatically changes live.

## 6. Comparing Both Methods in Practical Scenarios

| Question | Environment Variables | Downward API Volume |
|---|---|---|
| Need code changes to call API server? | No | No |
| Where declared? | `containers[].env[]` | `volumes[].downwardAPI.items[]` and `volumeMounts[]` |
| How read in shell/Java? | `$POD_NAME`, `System.getenv` | Read files at mount path |
| Accessing one specific label | `fieldRef` with `metadata.labels['key']` | Usually exports all `metadata.labels` into a file |
| Accessing container resources | `resourceFieldRef` inside container | `resourceFieldRef` with `containerName` |
| Reflects label/annotation edits while running? | **No**, env is a startup snapshot | **Yes**, kubelet updates files on sync cycles |
| Risk of app holding stale values | Processes do not auto-refresh env | Yes if using `subPath` or not re-opening files |
| Is it a secret storage mechanism? | No | No |
| Does it grant Kubernetes API permissions? | No | No |

**Selection guideline:** Pod name, namespace, or Node name usually fit environment variables because they rarely change within a Pod's lifetime. Labels/annotations that must be observed dynamically while the container runs fit volumes better. For CPU/memory logic, distinguish specified requests/limits from real-time usage.

## 7. Complete Hands-On Lab: A Pod Reading Its Own Metadata and Resources

We will create a standalone Pod `metadata-reader` in Namespace `downward-demo`. A BusyBox container stays running for easy `kubectl exec`. Fields are exposed via **both methods** to compare after modifying metadata.

### 7.1. Prerequisites and Safety Before Running

Use only a **lab cluster** you own, such as kind; you need:

- `kubectl`, `kind`, and a suitable container engine if creating a local cluster.
- Permissions to create Namespaces and Pods in the lab cluster.
- Nodes with enough CPU/RAM for a small Pod and registry access to `busybox:1.36`.
- Verified Kubernetes context before creating/deleting objects.

Examples assume a kind cluster named `downward-lab`, whose context is typically `kind-downward-lab`. If using your own lab, update **every** context flag in commands accordingly; never run on a production cluster.

```bash
kubectl version --client
kind version
kind get clusters

# Create only if no cluster named downward-lab is already used by others
kind create cluster --name downward-lab

kubectl --context kind-downward-lab cluster-info
kubectl --context kind-downward-lab get nodes -o wide
```

Check the planned namespace:

```bash
kubectl --context kind-downward-lab get namespace downward-demo
```

If it returns NotFound and this is genuinely your lab cluster, create it:

```bash
kubectl --context kind-downward-lab create namespace downward-demo
```

If the namespace already exists and holds resources not owned by you, pick a distinct personal name and update the manifest/commands consistently; never overwrite just to "make the exercise run."

### 7.2. Manifest `pod-downward.yaml`

Save the entire contents below:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: metadata-reader
  namespace: downward-demo
  labels:
    app.kubernetes.io/name: metadata-reader
    app.kubernetes.io/version: "1.0.0"
    example.com/environment: lab
    example.com/owner-team: platform-learning
  annotations:
    example.com/revision: release-001
spec:
  # Pod does not need to call the Kubernetes API to use Downward API.
  automountServiceAccountToken: false
  restartPolicy: Always
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "metadata-reader started"
          printf 'pod=%s ns=%s uid=%s node=%s podIP=%s\n' \
            "$POD_NAME" "$POD_NAMESPACE" "$POD_UID" "$NODE_NAME" "$POD_IP"
          printf 'version=%s revision=%s\n' \
            "$APP_VERSION" "$RELEASE_REVISION"
          printf 'cpu_request_m=%s memory_limit_mib=%s\n' \
            "$CPU_REQUEST_MILLICORES" "$MEMORY_LIMIT_MIB"
          while true; do sleep 30; done
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        - name: POD_NAMESPACE
          valueFrom:
            fieldRef:
              fieldPath: metadata.namespace
        - name: POD_UID
          valueFrom:
            fieldRef:
              fieldPath: metadata.uid
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        - name: POD_IP
          valueFrom:
            fieldRef:
              fieldPath: status.podIP
        - name: SERVICE_ACCOUNT_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.serviceAccountName
        - name: APP_VERSION
          valueFrom:
            fieldRef:
              fieldPath: metadata.labels['app.kubernetes.io/version']
        - name: RELEASE_REVISION
          valueFrom:
            fieldRef:
              fieldPath: metadata.annotations['example.com/revision']
        - name: CPU_REQUEST_MILLICORES
          valueFrom:
            resourceFieldRef:
              resource: requests.cpu
              divisor: 1m
        - name: CPU_LIMIT_MILLICORES
          valueFrom:
            resourceFieldRef:
              resource: limits.cpu
              divisor: 1m
        - name: MEMORY_REQUEST_MIB
          valueFrom:
            resourceFieldRef:
              resource: requests.memory
              divisor: 1Mi
        - name: MEMORY_LIMIT_MIB
          valueFrom:
            resourceFieldRef:
              resource: limits.memory
              divisor: 1Mi
      resources:
        requests:
          cpu: 100m
          memory: 32Mi
        limits:
          cpu: 500m
          memory: 128Mi
      volumeMounts:
        - name: podinfo
          mountPath: /etc/podinfo
          readOnly: true
  volumes:
    - name: podinfo
      downwardAPI:
        items:
          - path: pod-name
            fieldRef:
              fieldPath: metadata.name
          - path: namespace
            fieldRef:
              fieldPath: metadata.namespace
          - path: labels
            fieldRef:
              fieldPath: metadata.labels
          - path: annotations
            fieldRef:
              fieldPath: metadata.annotations
          - path: cpu-limit-millicores
            resourceFieldRef:
              containerName: app
              resource: limits.cpu
              divisor: 1m
          - path: memory-request-mib
            resourceFieldRef:
              containerName: app
              resource: requests.memory
              divisor: 1Mi
```

### 7.3. Explaining Choices in the Manifest

| Declaration | Meaning |
|---|---|
| `metadata.labels` | Sets app name, version, environment, and owning team |
| `metadata.annotations` | Records non-secret revision |
| `automountServiceAccountToken: false` | Disables auto-mounting ServiceAccount token; proves reading Downward API needs no API token |
| `fieldRef.metadata.*` | Injects Pod metadata into environment variables |
| `fieldRef.spec.nodeName/status.podIP` | Injects Node placement / Pod IP via supported fields |
| `resourceFieldRef` in `env` | Reads requests/limits of **container `app`** |
| `downwardAPI.items[].fieldRef` | Writes supported Pod fields as files |
| `downwardAPI.items[].resourceFieldRef.containerName: app` | Identifies which container's resources to export to files |
| `volumeMounts.readOnly: true` | App only reads Downward API files managed by kubelet |

Two details to remember:

1. `SERVICE_ACCOUNT_NAME` exposes the ServiceAccount name **without granting tokens or API permissions**. Here we even turned off token automounting to illustrate the boundary.
2. `example.com` is purely an example prefix. In enterprise deployments, follow your team's metadata prefix/labeling standards. Never place sensitive data into labels/annotations.

### 7.4. Server-Side Validation Before Applying

The namespace already exists; preview first:

```bash
# Validate and inspect server-processed object without saving the Pod
kubectl --context kind-downward-lab -n downward-demo \
  apply --dry-run=server -f pod-downward.yaml -o yaml

# View diff against existing objects
kubectl --context kind-downward-lab -n downward-demo \
  diff -f pod-downward.yaml
```

`kubectl diff` normally exits 1 when changes exist and >1 on errors. If dry-run reports `Invalid`, `Forbidden`, invalid `fieldPath`, or unsupported resources, **stop** and fix before applying. Never pass `--validate=false` to bypass real schema errors.

Apply:

```bash
kubectl --context kind-downward-lab -n downward-demo \
  apply -f pod-downward.yaml

kubectl --context kind-downward-lab -n downward-demo \
  wait --for=condition=Ready pod/metadata-reader --timeout=120s

kubectl --context kind-downward-lab -n downward-demo \
  get pod metadata-reader -o wide

kubectl --context kind-downward-lab -n downward-demo \
  describe pod metadata-reader
```

If the Pod stays `Pending` or `ImagePullBackOff`, check Events, scheduling, and registry; those are workload startup errors, not grounds to claim the Downward API is broken.

### 7.5. Inspect Environment Variables

```bash
kubectl --context kind-downward-lab -n downward-demo \
  logs pod/metadata-reader --tail=30

kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'printf "pod=%s namespace=%s uid=%s\n" "$POD_NAME" "$POD_NAMESPACE" "$POD_UID"; \
   printf "node=%s podIP=%s serviceAccount=%s\n" "$NODE_NAME" "$POD_IP" "$SERVICE_ACCOUNT_NAME"; \
   printf "version=%s revision=%s\n" "$APP_VERSION" "$RELEASE_REVISION"; \
   printf "cpuReqM=%s cpuLimitM=%s memReqMiB=%s memLimitMiB=%s\n" \
   "$CPU_REQUEST_MILLICORES" "$CPU_LIMIT_MILLICORES" "$MEMORY_REQUEST_MIB" "$MEMORY_LIMIT_MIB"'
```

Expected output on a healthy cluster:

```text
pod=metadata-reader namespace=downward-demo uid=<assigned-UID>
node=<Node-name> podIP=<IP-address> serviceAccount=default
version=1.0.0 revision=release-001
cpuReqM=100 cpuLimitM=500 memReqMiB=32 memLimitMiB=128
```

Node name, UID, and IP depend on your cluster; they do not need to match literally. CPU/memory values reflect declared specs with divisors; they are **not measurements of current CPU/RAM consumption**.

### 7.6. Inspect Downward API Volume Files

```bash
kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'ls -l /etc/podinfo; \
   echo "----- pod-name -----"; cat /etc/podinfo/pod-name; \
   echo; echo "----- namespace -----"; cat /etc/podinfo/namespace; \
   echo; echo "----- labels -----"; cat /etc/podinfo/labels; \
   echo; echo "----- annotations -----"; cat /etc/podinfo/annotations; \
   echo; echo "----- resources -----"; \
   cat /etc/podinfo/cpu-limit-millicores; echo; \
   cat /etc/podinfo/memory-request-mib; echo'
```

You will see Pod/namespace names, label and annotation lists as files, and resource values. Do not expect `labels` to contain only the four labels you added: controllers or cluster components may attach additional permitted metadata per cluster config.

### 7.7. Modify Labels/Annotations and Compare Both Methods

**This step mutates metadata directly on the standalone lab Pod**, never on production Pods. Run only if you own `metadata-reader`:

```bash
kubectl --context kind-downward-lab -n downward-demo \
  label pod metadata-reader app.kubernetes.io/version=1.0.1 --overwrite

kubectl --context kind-downward-lab -n downward-demo \
  annotate pod metadata-reader example.com/revision=release-002 --overwrite

kubectl --context kind-downward-lab -n downward-demo \
  get pod metadata-reader --show-labels
```

Compare:

```bash
kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'echo "ENV version=$APP_VERSION revision=$RELEASE_REVISION"; \
   echo "--- labels file ---"; cat /etc/podinfo/labels; \
   echo "--- annotations file ---"; cat /etc/podinfo/annotations'
```

**Expectation:** environment variables inside the process keep their initial values (`1.0.0` and `release-001`). The `labels` and `annotations` files **will reflect** the new values after kubelet syncs; they are not guaranteed to change instantaneously right after `label`/`annotate`.

If files still show old values immediately after editing, wait briefly and re-read or check kubelet/Node health rather than concluding it failed after one read. In this lab, we mounted the entire `/etc/podinfo` directory, **not `subPath`**, to avoid blocking updates.

### 7.8. Safe Cleanup

Delete the Namespace and kind cluster only when certain they were created solely for this lesson:

```bash
kubectl --context kind-downward-lab cluster-info
kubectl --context kind-downward-lab -n downward-demo get pods

# Delete only the test Pod
kubectl --context kind-downward-lab -n downward-demo \
  delete pod metadata-reader

# Delete the namespace only if it holds only your test resources
kubectl --context kind-downward-lab delete namespace downward-demo

# Delete the cluster only if no workloads/data need to be kept
kind delete cluster --name downward-lab
```

`kind delete cluster` removes the **entire** corresponding local cluster, not just the lab Pod. Never run it on shared clusters or delete Namespaces containing other teams' resources.

## 8. Using the Downward API in Deployments and Multi-Container Pods

The lab used a standalone Pod for clarity. In real systems, workloads are normally managed by Deployments, StatefulSets, DaemonSets, or Jobs. In those cases, declare Downward API in the **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-worker
  namespace: orders-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-worker
  template:
    metadata:
      labels:
        app: order-worker
        app.kubernetes.io/version: "2.4.1"
    spec:
      containers:
        - name: worker
          image: example.invalid/order-worker:2.4.1
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/version']
            - name: MEM_LIMIT_MIB
              valueFrom:
                resourceFieldRef:
                  resource: limits.memory
                  divisor: 1Mi
          resources:
            requests:
              memory: 64Mi
              cpu: 100m
            limits:
              memory: 256Mi
```

Image `example.invalid` is purely a placeholder and cannot be pulled. In a Deployment, two Pods sharing a template have the **same version label** yet distinct names/UIDs; the Downward API lets each container receive the metadata of its own Pod.

### 8.1. When Scaling a Deployment

Increasing `replicas` from 2 to 4 causes the controller to create new Pods, the scheduler to assign Nodes, and kubelet on each Pod's Node to inject values. You never rebuild images per Pod. Conversely, **already-running Pods do not change their names or UIDs** when replica count rises.

### 8.2. When Rolling Out a New Version

Updating `template.metadata.labels.app.kubernetes.io/version` from `2.4.1` to `2.4.2` alongside a new image causes the Deployment to create a new ReplicaSet/Pods. New Pods receive the new VERSION at startup; old Pods retain old environments until replaced according to the rollout strategy.

Never edit the version label on an old Pod just to make dashboards look updated; a version label does not prove the underlying binary/image changed. Verify image digests, Pod templates, rollout status, and application metrics.

### 8.3. Multi-Container Pods

A Pod may contain both an app container and a sidecar:

```text
Pod orders-api-xxxx
  ├── container api
  │     requests.cpu = 250m
  │     limits.memory = 512Mi
  └── container sidecar
        requests.cpu = 50m
        limits.memory = 128Mi
```

If inside `api`'s `env` you write:

```yaml
valueFrom:
  resourceFieldRef:
    resource: requests.cpu
    divisor: 1m
```

by default it references container **`api`**, not the combined CPU requests of the whole Pod. To read `sidecar`'s resources inside a `downwardAPI` volume, specify `containerName: sidecar`. Do not infer Pod-wide quotas/resources from a single container's values.

## 9. How Does the Downward API Differ From ConfigMap, Secret, and Kubernetes API?

These mechanisms are often confused because all can produce environment variables or files inside containers.

| Mechanism | Where Data Comes From? | Examples | Important Notes |
|---|---|---|---|
| **Downward API** | Supported Pod metadata, select Pod status fields, and container requests/limits | Pod name, namespace, version label, CPU limit | Cannot query arbitrary cluster objects; not for secrets |
| **ConfigMap** | **Non-secret** configuration object created by operators | Service URLs, non-sensitive feature flags, app params | Env vars do not auto-update; volumes have sync/`subPath` behavior |
| **Secret** | Sensitive data or authentication material | App tokens, certificates, passwords | Needs RBAC, encryption-at-rest/secret manager, least privilege; base64 is not encryption |
| **Kubernetes API client** | Objects allowed by API/RBAC | Reading another Deployment's status, watching Pods in a namespace | Needs auth/RBAC and careful design to avoid credential exposure |
| **Metrics API / observability** | Operational metrics and telemetry measurements | Current CPU/RAM usage, request latency, error rates | Different from declared requests/limits |

Example sharing `env.valueFrom` yet using **different data sources**:

```yaml
env:
  # Downward API: current Pod metadata
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name

  # ConfigMap: key from a ConfigMap object
  - name: FEATURE_MODE
    valueFrom:
      configMapKeyRef:
        name: app-config
        key: feature-mode

  # Secret: key from a Secret object
  - name: API_TOKEN
    valueFrom:
      secretKeyRef:
        name: app-secret
        key: api-token
```

This is only an `env` snippet; `app-config` and `app-secret` must exist to work. **Never put tokens into labels/annotations and read them via the Downward API.**

### 9.1. Does the Downward API Need a ServiceAccount Token?

**No** for the `fieldRef`/`resourceFieldRef`/volume mechanisms in this lesson. Kubelet receives the PodSpec and provides the data through the container runtime environment. An application can set:

```yaml
spec:
  automountServiceAccountToken: false
```

and still read the Downward API. Disabling token automounting avoids unnecessarily granting a credential capable of calling the Kubernetes API. Still, permissions and credential injection depend on specific policies and workloads; do not treat one setting as the sole security measure.

### 9.2. Does Using the Downward API Break Immutable Images?

No. Container images remain built independently, while metadata/resources are injected at **Pod runtime**. This pattern supports deploying the same image across multiple Pods/environments, provided the application validates inputs properly and guards against untrusted data.

## 10. Practical Uses: Logging, Metrics, and Resource-Aware Configuration

### 10.1. Attaching Pod Metadata to Logs

For example, a structured logging system needs fields like:

```json
{
  "message": "Order processed",
  "pod_name": "orders-api-7f6c8dfc76-bq4m2",
  "namespace": "orders-staging",
  "app_version": "2.4.1",
  "duration_ms": 42
}
```

The application can read `POD_NAME`, `POD_NAMESPACE`, and `APP_VERSION` once at startup. When tracing errors, engineers correlate the Pod with `kubectl get pods -o wide` and rollout history.

**Note:** many log/metrics agents already attach Kubernetes metadata automatically via their own discovery. You do not necessarily need to add every Downward API variable to apps if your observability infrastructure already enriches records with those fields.

### 10.2. Tuning Worker Concurrency From Resources

A JVM service might use `CPU_LIMIT_MILLICORES` to pick a default worker pool size:

```text
CPU_LIMIT_MILLICORES="500"
=> Declared CPU quota equals 0.5 cores
=> Application selects appropriate thread/concurrency count
```

Avoid naive formulas like "0.5 cores means only 0.5 threads." Thread counts must account for I/O, blocking, JVM runtime behavior, CPU throttling, CPU requests/limits, and load profile. The Downward API is just **one configuration input**, not a substitute for profiling and load testing.

### 10.3. Distinguishing Requests, Limits, and Usage

```text
requests.memory = 32Mi     --> scheduler/resource allocation
limits.memory   = 128Mi    --> declared upper bound
memory usage    = 70Mi     --> runtime measurement at a point in time
```

The Downward API exposes **requests/limits**, not **`memory usage=70Mi`**. For real-time usage, use appropriate metrics/agents such as `kubectl top pods` when Metrics Server is installed and running. To understand internal process memory, apps/JVMs need dedicated profiling and observability tools.

### 10.4. Using Metadata for Correctness Checks

An app may print its version label on an `/info` endpoint so operators can identify the running release. However:

- Labels are metadata applied by manifests/automation, **not cryptographic signatures of binaries**.
- A label `environment=prod` does not prove a Pod is actually in a production cluster.
- Pod name/IP describe execution location, not user identity or authorization keys.
- Never trust unverified metadata values to make access-control decisions or filter sensitive data.

To verify software supply chain integrity, use image digests/signatures, build provenance, and matching admission policies.

## 11. Limitations, Edge Cases, and Common Mistakes

### 11.1. Supported Field List Is Bounded

Not every field seen in `kubectl get pod -o yaml` is valid in `fieldRef` or a `downwardAPI` volume. In particular, volumes and environment variables **do not support the exact same field set**. For instance, all of `metadata.labels` can normally be exported via a volume, whereas reading one label into `env` requires `metadata.labels['key']`.

If `kubectl apply --dry-run=server` rejects a `fieldPath`, consult Kubernetes documentation/schema for your **cluster version**. Do not guess arbitrary JSONPaths.

### 11.2. Environment Variables Do Not Sync After Pod Metadata Changes

Running `kubectl label pod ... --overwrite` updates metadata immediately in the API, yet running containers keep old env values. Use volumes when dynamic metadata updates are required, and design the app to re-read the files.

### 11.3. Downward API Volumes Do Not Guarantee Instant Updates

Kubelet must observe changes and update files. Temporary node disconnects, apps holding open file descriptors, or mounting via `subPath` can keep a process seeing stale data compared to the API server.

**Do not use this data as a strong consistency mechanism** across Pods or as a distributed lock for transactions.

### 11.4. Reads Metadata Only of the Current Pod

The Downward API does not list other Pods, select Service endpoints, tell you whether a Deployment has enough replicas, or detect new Nodes in the cluster. Those needs require properly authorized Kubernetes API/metrics clients.

### 11.5. `fieldRef` Does Not Mean Secret or ConfigMap

`fieldRef` reads supported Pod fields. ConfigMap keys use `configMapKeyRef`; Secret keys use `secretKeyRef`; container resources use `resourceFieldRef`. Mixing them up causes validation errors or misconfiguration.

### 11.6. Watch Out for Multi-Container Pods

Each container can have its own `env` and its own requests/limits. `resourceFieldRef` in a volume requires `containerName`; omitting or mistyping it can prevent values from populating. A shared volume can be mounted into multiple containers, so share only non-sensitive, genuinely needed info.

### 11.7. Do Not Confuse String Values With Units

Environment variables are always read by apps as strings. `"500"` millicores differs from `"500"` CPU cores; `"128"` MiB differs from `"128"` bytes. Name variables with explicit units, validate during parsing, and never assume every resource field is always set.

### 11.8. Do Not Rely on Pod IP as a Stable Service Address

`status.podIP` can help in logs/diagnostics, yet deleted/recreated Pods can receive different IPs. For inter-service calls, prefer **Service DNS** instead of passing Pod IPs through the Downward API as fixed endpoints.

## 12. Layered Troubleshooting for the Downward API

When an environment variable has an unexpected value, do not modify application code before inspecting what spec the Pod actually received.

### 12.1. Quick Inspection Workflow

```bash
# Replace context, namespace, and Pod name with verified targets
kubectl --context kind-downward-lab -n downward-demo \
  get pod metadata-reader -o yaml

kubectl --context kind-downward-lab -n downward-demo \
  describe pod metadata-reader

kubectl --context kind-downward-lab -n downward-demo \
  logs pod/metadata-reader --tail=100

kubectl --context kind-downward-lab -n downward-demo \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'echo "$POD_NAME"; echo "$APP_VERSION"; ls -l /etc/podinfo; cat /etc/podinfo/labels'
```

Verify in order:

1. **Right cluster/namespace/Pod?** `kubectl config current-context` is not enough if commands pass `--context`; verify the exact target.
2. **Does PodSpec declare the expected env/volumes?** Check `spec.containers[].env`, `volumeMounts`, and `volumes`.
3. **Does current metadata hold the target fields/labels/annotations?** Check `metadata.labels` and `metadata.annotations`.
4. **Right `containerName` and requests/limits?** For `resourceFieldRef`, verify `containerName` in volumes and `resources` on the container.
5. **Has the container started?** If image pull or runtime fails, `exec` cannot inspect env.
6. **Is the app reading a snapshot or an updated file?** Distinguish stale env from refreshed files, `subPath`, and file-reopening logic.

### 12.2. Symptom Table

| Symptom | Common Causes | Inspection / Resolution |
|---|---|---|
| `kubectl apply` rejects `fieldPath` | Unsupported path in env or volume | Check supported fields; use `metadata.labels['key']` syntax |
| Version env empty/unexpected | Label absent at container creation, wrong key, or wrong template | Check `metadata.labels`, Pod template, and whether a new container is needed |
| Version env stale after Pod label edit | Env is a snapshot at container startup | Use volume for dynamic updates; do not expect env to auto-change |
| `labels` file not updated immediately | Kubelet hasn't synced yet, Node glitch, or app holds open descriptor | Re-read later; inspect Node/kubelet and app file reading |
| Mounted via `subPath` always stays stale | Single-file `subPath` mounts do not receive updates | Mount the `downwardAPI` directory and re-read by path |
| Unexpected `cpu limit` value | Wrong `divisor`, `LimitRange`/defaulting, confusing request vs. limit | Check actual Pod `resources` and unit `m` |
| Resource file not created | Missing/wrong `containerName`, invalid `resourcePath` | Specify exact container and `resource`/`divisor` |
| `kubectl exec` fails | Container not running, wrong Pod name, or missing `pods/exec` RBAC | `describe pod`, Events, RBAC; do not blame Downward API |
| App uses old Pod IP after Pod replacement | Value was injected for old Pod; new Pod has a new IP | Use Service DNS / current Pod; avoid storing Pod IP as durable address |
| Java cannot read file | Wrong `mountPath`, file permissions, image lacks reader | Check `volumeMounts`, mode bits, and paths inside container |

### 12.3. Three Key Scenarios to Distinguish

**Scenario A — Pod metadata changed, yet env stayed unchanged.** This is normal behavior: Kubernetes does not hot-patch a running process's environment. If the app needs updated labels, re-read the `downwardAPI` volume; otherwise treat env as immutable startup config.

**Scenario B — CPU request injected, yet Node runs out of CPU.** The Downward API reports the declared request, not remaining Node CPU headroom. Scheduling, CPU throttling, and real CPU monitoring are separate mechanisms.

**Scenario C — Label file does not appear.** Check `volumes[].downwardAPI.items`, `volumeMounts.mountPath`, volume names, and container startup status. `FailedMount` or `CreateContainerConfigError` requires checking Events and PodSpec, not installing a "Downward API" Service.

## 13. Safe Operations, Security, and Change Control

The Downward API reduces the need to grant apps API permissions, yet does not protect secrets placed in the wrong metadata scope.

Key principles:

1. **Never put secrets into labels or annotations.** The Downward API can expose them inside containers, logs, or observability tools. Use Secrets / secret managers per policy.
2. **Inject only fields genuinely needed.** Pod IP, Node name, UID, and owner labels can aid diagnostics, yet apps do not always need to know or emit all of them externally.
3. **Never use metadata for authorization.** Labels like `example.com/environment=prod` or a ServiceAccount name are purely descriptive; real authorization relies on RBAC and identity infrastructure.
4. **Manage declarative sources.** Downward API fields belong in reviewed manifests/Helm/Kustomize/GitOps rather than hot-patched in production out of sync with the source of truth.
5. **Evaluate Pod template edits.** Adding/changing `env`, `volumes`, or `volumeMounts` in a Deployment triggers new Pod rollouts; check readiness, resources, PodDisruptionBudgets, and rollback plans.
6. **Verify field support per cluster.** Never assume every field works identically across all Kubernetes versions. Server-side dry-runs and lab tests catch differences early.
7. **Do not treat env/volumes as a metrics or watch API.** For rapidly changing state, use observability tools or properly authorized Kubernetes clients when truly needed.
8. **Verify after applying.** Consider the use case complete only once Pods are Ready, files hold expected content, resource units are handled accurately, and the application runs stably.

### Downward API and RBAC

Accessing Pod metadata via the Downward API **does not require granting the app `get pods` RBAC**. That is a major advantage when adding Pod names/namespaces to logs without mounting API tokens. However, human operators inspecting Pod manifests with `kubectl` still need proper RBAC; those two access paths are distinct.

### Downward API and Application Releases

In CI/CD, a sensible validation flow looks like:

```text
1. Review Pod template, fieldPath, resourcePath, divisor
2. Verify target namespace/cluster and deployment permissions
3. Run server-side dry-run against target cluster
4. Diff manifest and inspect Pod template impact
5. Apply via approved workflow
6. Verify rollout, Pod Ready, env/files in test environment
7. Verify business logs/metrics and restart/rollback handling
```

During a rollout, old and new Pods can carry different metadata/versions concurrently. That is expected; when tagging logs by version, understand why multiple versions appear simultaneously in the cluster.

## 14. Integrated Scenario: API Reporting Pod Info and Tuning Configuration

A team deploys `payments-api` with:

- Three replicas via a Deployment.
- Per-container CPU request `250m`, CPU limit `1000m`, memory limit `512Mi`.
- Version label `app.kubernetes.io/version: "3.2.0"`.
- Build revision annotation from verified CI.
- App logs Pod name, namespace, and version, and uses memory limit as an input for sizing caches.

**Recommended design:**

| Data | Injection Method | Reason |
|---|---|---|
| Pod name and Namespace | `fieldRef` env | Rarely changes during Pod lifetime |
| New Pod's version | `metadata.labels['app.kubernetes.io/version']` env | Startup snapshot matching the release |
| Build revision | `metadata.annotations['example.com/revision']` env or volume | Non-sensitive diagnostic info |
| Container memory limit | `resourceFieldRef limits.memory` with `divisor: 1Mi` | Exposes declared limit without unit confusion |
| Actual memory usage | Dedicated metrics/observability | Downward API does not return usage metrics |
| Current Service backends | Service DNS/API or service discovery | Downward API reflects only the current Pod |

During a rollout to `3.2.1`:

1. The Deployment controller creates Pods from the updated template.
2. Scheduler chooses Nodes; kubelet prepares env and volumes for the new Pods.
3. Each new Pod has its own `POD_NAME`/`POD_UID`, and `APP_VERSION` equals `3.2.1` from the template label.
4. Old Pods keep `3.2.0` metadata until replaced.
5. Readiness and Service endpoints decide which Pods receive traffic. The Downward API **never drives rollouts or changes endpoints itself**.
6. Operations reads logs by version/Pod to investigate issues; if a release fails, fix the app, image, or roll back properly instead of relabeling old Pods to mask failures.

This scenario integrates the Downward API with logging, Deployments, scheduling, resource management, and observability without giving the app unnecessary Kubernetes API permissions.

## 15. Practice Exercises and Self-Check

### Exercise 1 — Choosing the Right `fieldRef`

Write container environment variables for:

| Variable | Source to Read |
|---|---|
| `POD_NAME` | `metadata.name` |
| `POD_NAMESPACE` | `metadata.namespace` |
| `POD_UID` | `metadata.uid` |
| `NODE_NAME` | `spec.nodeName` |
| `APP_NAME` | `metadata.labels['app.kubernetes.io/name']` |
| `REVISION` | `metadata.annotations['example.com/revision']` |

Explain why a separate ConfigMap holding Pod UIDs is unnecessary, and why Pod IP should not be saved as a fixed Service endpoint.

### Exercise 2 — Resource Unit Conversion

A container has:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 128Mi
  limits:
    cpu: "2"
    memory: 1Gi
```

Predict the Downward API string values:

| resource | divisor | Expected String Value |
|---|---|---|
| `requests.cpu` | `1m` | `"250"` |
| `limits.cpu` | `1m` | `"2000"` |
| `requests.memory` | `1Mi` | `"128"` |
| `limits.memory` | `1Mi` | `"1024"` |

Explain why `"2000"` on CPU limits **does not mean 2000 cores**. If the app computes thread counts, what other factors must it consider?

### Exercise 3 — Env or Volume?

On a running Pod, label `example.com/owner-team` changes from `team-a` to `team-b`. The application must display the updated owner on an internal page **without restarting**.

Choose the right injection method; analyze update latency, `subPath`, and file-reopening behavior. What would happen if only environment variables were used?

### Exercise 4 — Two Containers

In the same Pod:

```text
api:     limits.memory = 512Mi
sidecar: limits.memory = 128Mi
```

Write `downwardAPI` volume items creating `api-memory-mib` and `sidecar-memory-mib`, each containing the limit in MiB. Inside `resourceFieldRef`, which field must be specified so the two containers aren't confused?

**Hint:** use `containerName: api` and `containerName: sidecar` with `resource: limits.memory` and `divisor: 1Mi`.

### Exercise 5 — Finding a Configuration Bug

You receive a PodSpec containing:

```yaml
env:
  - name: ALL_LABELS
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels
```

Explain why you should not assume this is a valid env `fieldRef`, and give two valid fixes:

1. If needing **one label**, use `metadata.labels['<key>']`.
2. If needing **all labels**, use a Downward API volume with `fieldPath: metadata.labels`.

### Exercise 6 — Assessing an Incident

During a rollout, the app logs `MEMORY_LIMIT_MIB=128`, graphs show memory usage reaching 110 MiB, and the Pod gets `OOMKilled` under a load spike. What should you inspect?

**Hint:** Downward API reports the declared limit, not that 128 MiB of free memory is available to app code alone. Inspect memory usage, OOM events, limits/requests, memory spikes, and how runtime/kernel enforcement works.

### Review Questions

1. What problem does the Downward API solve, and which Node component supplies values to containers?
2. What is the difference between `fieldRef` and `resourceFieldRef`?
3. Why does `metadata.labels['app.kubernetes.io/version']` fit env vars while the entire `metadata.labels` map is normally exposed via a volume?
4. Are `spec.nodeName` and `status.podIP` stable across multiple Pods of a Deployment?
5. When a Pod label changes, do environment variables inside running containers update automatically?
6. Why can mounting a Downward API volume via `subPath` miss updates?
7. Why does a volume `resourceFieldRef` require `containerName`?
8. How do CPU request, CPU usage, and CPU limit differ?
9. Does the Downward API replace Secrets or Kubernetes API authorization?
10. Does using the Downward API require auto-mounting a ServiceAccount token?
11. Why should you declare `divisor` and include units in variable names?
12. When `kubectl apply` succeeds yet the container has not started, which layers should you inspect before blaming the Downward API?

## 16. Summary

The **Downward API** is Kubernetes's mechanism for supplying select metadata of the **current Pod** and **container requests/limits** to application processes without requiring the app to call the API server directly. You can use:

- **Environment variables:** `env.valueFrom.fieldRef` for Pod name, namespace, UID, single labels/annotations, and select spec/status fields; `resourceFieldRef` for requests/limits. Env values are snapshots taken at container creation.
- **Downward API volumes:** `volumes[].downwardAPI.items` to expose supported fields as files. For metadata like labels/annotations, kubelet can update files after Pod changes; apps must re-read files and avoid `subPath` when updates are needed.

The Downward API **is not** a Secret system, a cluster-wide query API, or a CPU/RAM usage source. Use it for logging, workload identification, release metadata, and configuration tuned to **declared** resources, alongside proper RBAC, probes, observability, and rollout controls.

By understanding its data sources, update timing, and boundaries, you can deploy a single image cleanly across Pods and environments, observe workloads more accurately, and operate Kubernetes safely according to desired state.
