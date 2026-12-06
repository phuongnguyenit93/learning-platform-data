# Declaring Images, Startup Commands, Configuration, and Required Resources

A Pod can only run properly when Kubernetes knows which image to pull, what command to start the process with, what configuration to provide, and how many resources the workload needs. This information is declared in the Pod template of workloads such as Deployment, StatefulSet, DaemonSet, or Job. Controllers use the template to create Pods; the scheduler uses resource requirements and constraints to select a node; kubelet and the container runtime execute the configuration on the chosen node.

A workload declaration is therefore a contract between the application and the cluster. The application describes the conditions needed to run; the platform relies on that description to schedule, prepare the environment, start containers, and track status. Clear declarations make development, testing, and production environments more consistent, while helping operators understand why a Pod cannot start or fails to meet expected performance.

In the **DevOps Orchestration Fundamentals** module, learners use these declarations to orchestrate containers across desired state, scheduling, discovery, storage, and workload lifecycles on a Kubernetes cluster. This lesson focuses on the image, startup commands, application configuration, and resources each workload needs to operate.

## Learning Objectives

After this lesson, learners can:

- Select and declare traceable container images, and understand how Kubernetes pulls images.
- Distinguish `command` from `args`, and determine when to override the default command in an image.
- Provide configuration to containers via `env`, ConfigMaps, Secrets, and volume mounts.
- Declare CPU, memory, and ephemeral storage using `requests` and `limits`.
- Read manifests and Pod statuses to diagnose image, command, configuration, or resource errors.

## 1. Declaring Container Images

The `image` field specifies the artifact that the container runtime must run. Images are typically built from source code and dependencies in a build pipeline, then pushed to a registry such as Docker Hub or an organization's private registry.

An image reference usually takes the form:

```text
registry.example.com/team/catalog:2.1.0
```

Where:

- `registry.example.com` is the registry address.
- `team/catalog` is the repository path and image name.
- `2.1.0` is the tag used to identify the version.

If the registry is omitted, tools/container runtimes apply their corresponding default rules; in production systems, specify the registry explicitly to avoid pulling from an unintended source. Tags help humans identify versions, but a tag can be repointed to different content if the registry allows overwriting. For workloads requiring exact reproducibility, you can reference an image by digest, for example `catalog@sha256:...`, because a digest is bound to specific image content.

Release images using immutable version tags or digests linked to commits and builds. Avoid relying on mutable tags like `latest` in production because the same manifest may pull different contents at different times.

### imagePullPolicy

`imagePullPolicy` governs how kubelet asks the runtime to retrieve the image:

| Value | Behavior |
|---|---|
| `IfNotPresent` | Uses an image already present on the node if appropriate; pulls only when the image is absent |
| `Always` | Requires checking the registry on startup; existing layers can still be reused by digest |
| `Never` | Does not pull the image; if the node lacks the matching image, the container cannot start |

If omitted, Kubernetes sets a default value based on the image reference when the object is created: the `latest` tag or no tag generally results in `Always`; a tag other than `latest` or an image using a digest generally results in `IfNotPresent`. This default is assigned at object creation and does not automatically change simply because an operator updates the image tag later.

For private registries, a Pod may need `imagePullSecrets` pointing to a Secret containing registry credentials. The Secret must exist in the same namespace as the Pod. Image read permissions, DNS/network connectivity to the registry, and TLS certificates can also affect the pull step.

Common errors include wrong repository name or tag, an unpushed image, insufficient registry permissions, invalid pull secrets, untrusted certificates, or the node being unable to reach the registry. These errors commonly appear as `ErrImagePull` or `ImagePullBackOff` in container status and Pod Events.

## 2. Declaring Startup Commands with command and args

A container image can define a default command via `ENTRYPOINT` and default arguments via `CMD` in its Dockerfile. Kubernetes provides two fields to change how the container starts:

- `command` overrides the image's `ENTRYPOINT`.
- `args` overrides the image's `CMD`.

If neither field is declared, the runtime uses the defaults baked into the image. If only `args` is declared, the image's `ENTRYPOINT` is still used, while the default `CMD` arguments are replaced. If `command` is declared, the image's default command is replaced; when arguments are needed, declare `args` as well.

Example image with equivalent configuration:

```dockerfile
ENTRYPOINT ["/app/catalog"]
CMD ["--port=8080"]
```

A Pod can override only the arguments:

```yaml
containers:
  - name: catalog
    image: registry.example.com/shop/catalog:2.1.0
    args: ["--port=9090", "--log-level=info"]
```

In this case, the process starts with executable `/app/catalog` and the two new arguments. To replace both the executable and arguments:

```yaml
containers:
  - name: catalog
    image: registry.example.com/shop/catalog:2.1.0
    command: ["/bin/catalog-worker"]
    args: ["--queue=orders", "--concurrency=4"]
```

`command` and `args` should be written as arrays of elements. Kubernetes does not automatically interpret these strings as a shell command. If pipes, redirects, or shell variables are truly needed, invoke a shell explicitly, for example:

```yaml
command: ["/bin/sh", "-c"]
args: ["exec /app/catalog --port=${PORT}"]
```

However, pass the executable and arguments directly whenever possible. This avoids shell differences, reduces escaping errors, and helps the main process receive termination signals properly. The command must also exist inside the image, have execute permissions, and be compatible with the node's OS architecture.

The `workingDir` field sets the working directory of the process inside the container. If omitted, the image may provide a default directory; the specified path must be valid and accessible to the process. If the application relies on relative paths, verify `workingDir` alongside volume mounts.

## 3. Providing Configuration to the Application

Environment-varying configuration should be separated from the image where appropriate. For instance, the same image can connect to different database endpoints in development, staging, and production. Kubernetes provides several ways to inject configuration data into containers.

### Environment Variables with env

The `env` field declares individual environment variables for a container:

```yaml
env:
  - name: APP_MODE
    value: "production"
  - name: HTTP_PORT
    value: "8080"
  - name: FEATURE_CHECKOUT_V2
    value: "true"
```

Environment variable values are strings. The application must convert them to numbers, booleans, or appropriate types. Avoid placing passwords, tokens, or private keys directly in manifests stored in Git because they can be exposed through the repository, logs, or API read permissions.

### ConfigMap for Non-Sensitive Configuration

**ConfigMap** stores non-sensitive configuration data, such as environment names, service endpoints, feature flags, or configuration files. A ConfigMap can be injected into a container as environment variables or mounted as files.

Creating a ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
data:
  APP_MODE: "production"
  LOG_LEVEL: "info"
  FEATURE_CHECKOUT_V2: "true"
```

Inject all keys of a ConfigMap as environment variables using `envFrom`:

```yaml
envFrom:
  - configMapRef:
      name: catalog-config
```

Or extract a single key using `configMapKeyRef`:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: catalog-config
        key: LOG_LEVEL
```

If configuration is needed as files, mount the ConfigMap as a volume:

Place `volumes` and `containers` inside the Pod template's `spec`:

```yaml
spec:
  volumes:
    - name: app-config
      configMap:
        name: catalog-config
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:2.1.0
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
```

Each key is represented as a file in the mount directory unless `items` is declared to select or rename keys. The application can read configuration from `/etc/catalog`.

### Secret for Sensitive Data

**Secret** is used to provide sensitive data such as passwords, tokens, or certificates. Secrets can be referenced per key via `secretKeyRef`, injected into the environment via `envFrom.secretRef`, or mounted as files. Example referencing an existing key:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: catalog-credentials
        key: database-password
```

In this example, the `catalog-credentials` Secret must already exist in the same namespace. Secrets help manage and authorize access to sensitive data via the Kubernetes API, though values in YAML manifests are typically represented in Base64; Base64 is merely a representation encoding, not security encryption. Restrict RBAC, enable encryption at rest for Secret data in etcd as required, avoid printing secrets to logs, and consider integrating a dedicated secret management system.

### Combining env and envFrom

`envFrom` is convenient when injecting multiple keys from a ConfigMap or Secret into the environment. `env` is useful when naming variables differently from keys, picking a few values, or combining `valueFrom`. If a variable name appears in both `envFrom` and `env`, the value declared directly in `env` takes precedence. Use clear naming and avoid having multiple configuration sources overwrite each other unpredictably.

Configuration values passed via environment variables are read when the container starts. If a ConfigMap or Secret changes, running processes do not automatically pick up new environment variables; Pods must be restarted to reload them. For standard volume mounts, file contents update after a delay via kubelet's sync mechanism; mounts using `subPath` do not receive automatic updates. The application must also support reloading files if changes are to take effect without a restart.

Beyond ConfigMaps and Secrets, Kubernetes supports the **Downward API** to expose Pod/container information such as Pod name, namespace, labels, annotations, or certain resource fields. This is useful when an application needs metadata about its own workload without hardcoding it into the image.

## 4. Declaring Required Resources

The scheduler needs to know how many resources a workload requires to choose a node. Kubernetes lets you declare `resources.requests` and `resources.limits` for each container.

- **Request** is the amount of resource Kubernetes uses in scheduling calculations. The scheduler compares the sum of Pod requests against allocatable resources on nodes. Request is not a maximum usage cap; a container can still use more than its request if it has not hit its limit and the node has available capacity.
- **Limit** is the usage cap enforced by the runtime/kernel depending on resource type. CPU and memory are enforced differently.

### CPU

CPU is expressed in cores or millicores. `1` equals one logical CPU as reported by Kubernetes; `100m` equals 0.1 CPU. CPU is a time-compressible resource:

- `requests.cpu` influences scheduling decisions and CPU share weights when the node experiences contention.
- `limits.cpu` caps the CPU time a container can use; when exceeding the threshold, the container is typically throttled rather than killed immediately.

If the limit is set too low, the application may run slowly even while the node still has idle CPU, because the container is capped by its own configuration.

### Memory

Memory is usually expressed in bytes or units such as `Mi`, `Gi`, `M`, `G`. `Mi` and `Gi` are binary units; for example, `128Mi` equals 128 mebibytes.

- `requests.memory` is used by the scheduler to calculate whether a Pod fits on a node.
- `limits.memory` is the container's memory cap. When a container exceeds the cap, the kernel's OOM mechanism may terminate the process inside the container; the commonly observed status is `OOMKilled`.

Unlike CPU, memory cannot be throttled by slicing usage time in the same way. Setting a memory limit too low can cause the application to be OOMKilled, restart, and become unstable.

### Ephemeral Storage and Extended Resources

Containers can consume temporary storage capacity on the node for the writable layer, logs, and other transient data. You can declare `requests.ephemeral-storage` and `limits.ephemeral-storage` to describe requirements and limits for this resource type. Data in a container's writable layer should not be treated as persistent data; if it must survive the Pod lifecycle, use an appropriate volume.

GPUs and certain extended hardware resources are declared using resource names registered by a device plugin, usually as integers, such as `nvidia.com/gpu: 1`. Allocation depends on the device plugin, nodes having the corresponding hardware, and cluster configuration.

### Example of requests and limits

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
    ephemeral-storage: "512Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
    ephemeral-storage: "2Gi"
```

In this example, the scheduler calculates that the workload needs 0.25 CPU, 256 MiB of memory, and 512 MiB of ephemeral storage when picking a node. The runtime enforces maximum caps of 1 CPU, 512 MiB of memory, and 2 GiB of ephemeral storage according to platform capabilities.

If only a limit is declared and request is omitted, Kubernetes may default request to equal limit when no admission policy or LimitRange sets another default. Therefore, explicitly declare both so scheduling intent and enforcement limits are clear. Requests/limits values should also be tuned based on metrics and load testing rather than chosen arbitrarily.

## 5. Complete Example: Deployment with Image, Command, Configuration, and Resources

The example below creates a ConfigMap and declares a Deployment for the `catalog` service. Secret `catalog-credentials` is assumed to already exist in the same namespace and contain the key `database-password`.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
data:
  APP_MODE: "production"
  LOG_LEVEL: "info"
  HTTP_PORT: "8080"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      imagePullSecrets:
        - name: private-registry
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.1.0
          imagePullPolicy: IfNotPresent
          command: ["/app/catalog"]
          args: ["--port=8080", "--log-format=json"]
          workingDir: /app
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          envFrom:
            - configMapRef:
                name: catalog-config
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-credentials
                  key: database-password
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
              ephemeral-storage: "512Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "2Gi"
```

Prerequisites to prepare before applying:

- Image `registry.example.com/shop/catalog:2.1.0` must exist and nodes must be able to reach the registry.
- If the registry requires authentication, Secret `private-registry` must hold the right credentials and reside in the same namespace.
- ConfigMap `catalog-config` is created in the same manifest before the Deployment.
- Secret `catalog-credentials` must exist and contain key `database-password`.
- The image must contain executable `/app/catalog` and the program must understand the declared arguments.
- The cluster must be able to allocate sufficient resources per the requests for both Pods; otherwise, one or both Pods may remain in Pending state.

`containerPort` describes the port on which the application listens inside the container. It does not automatically create an access address from outside the cluster. To allow other workloads stable access, declare a Service; to receive traffic from outside the cluster, add a mechanism such as Ingress, Gateway, or LoadBalancer depending on architecture.

## 6. Choosing Appropriate requests and limits

No single pair of requests/limits fits every application. Selection should rely on workload characteristics and measured data:

1. Measure CPU and memory usage under representative load, including both startup and peak load.
2. Determine the minimum resources needed for the application to start and serve stably; use this data to pick initial requests.
3. Set limits according to load tolerance and node protection goals. Avoid setting CPU limits so low that the application is throttled frequently.
4. Monitor OOMKilled events, CPU throttling, restarts, latency, and Pod Pending occurrences after deployment.
5. Adjust based on actual metrics and peak load while coordinating with namespace quotas and resource policies.

Requests affect Pod density on nodes and scheduling ability. If declared too high, the cluster may fail to schedule the workload even if actual usage is low. If declared too low, too many Pods may be packed onto the same node, causing resource contention and degraded performance.

Kubernetes also classifies a Pod's QoS class based on its containers' requests and limits. A `Guaranteed` Pod must declare CPU and memory requests equal to limits for every container, including init containers; a `BestEffort` Pod declares no requests or limits; remaining cases are generally `Burstable`. QoS class affects eviction consideration order when a node comes under resource pressure, but it is no substitute for proper sizing.

## 7. Inspecting and Diagnosing Workload Declarations

After applying a manifest, check both the stored configuration and actual state:

```bash
kubectl apply -f catalog.yaml
kubectl get deployment catalog
kubectl get pods -l app=catalog -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
```

To inspect the container configuration stored by the API server:

```bash
kubectl get pod <pod-name> -o yaml
```

To check application logs:

```bash
kubectl logs <pod-name> -c catalog
kubectl logs <pod-name> -c catalog --previous
```

If the cluster has Metrics Server, `kubectl top` shows current resource usage:

```bash
kubectl top pod -l app=catalog
kubectl top node
```

The table below links symptoms to the declaration sections to inspect:

| Symptom | Likely Related Area | How to Inspect |
|---|---|---|
| `ImagePullBackOff` or `ErrImagePull` | Image reference, registry, imagePullSecrets, pull policy | `kubectl describe pod`, Events, registry permissions, and network connectivity |
| Container exits immediately after starting | `command`, `args`, `workingDir`, executable, or arguments | Exit code, `kubectl logs --previous`, inspect the image |
| Application runs but uses wrong endpoint or mode | `env`, ConfigMap, Secret, key name, or namespace | `kubectl describe pod`, check config sources and logs without printing secrets |
| Container cannot read configuration file | Volume mount, path, file permissions, ConfigMap/Secret | Pod spec, mount path, Events, and permissions inside the container |
| Pod Pending with `Insufficient cpu` or `Insufficient memory` | Requests too high relative to allocatable resources | Events, `kubectl describe node`, quotas, and requests of existing Pods |
| Container `OOMKilled` | Low memory limit or abnormal memory growth in the application | Container status, metrics, logs, and memory limit |
| CPU throttling, rising latency | Low CPU limit or insufficient node capacity | CPU metrics, throttling metrics, and requests/limits configuration |
| DiskPressure or ephemeral storage threshold exceeded | Logs, writable layer, or temp data consuming node capacity | Events, node disk capacity, and ephemeral storage requests/limits |

When inspecting sensitive configuration, never copy Secret values into tickets or logs. Simply verify the Secret name, key, namespace, and reference permissions; if contents must be inspected, use a controlled access procedure.

## 8. Principles for Designing Operable Declarations

- **Use traceable images:** attach explicit versions or digests linked to builds and test results.
- **Keep images consistent across environments:** vary environment-specific configuration via ConfigMaps, Secrets, or appropriate configuration mechanisms.
- **Override commands only when needed:** prefer default commands tested in the image; when overriding, verify the executable, arguments, and working directory exist.
- **Separate sensitive data:** do not commit passwords and tokens to Git; enforce RBAC and encrypt Secret data at rest.
- **Declare resources based on measurements:** requests serve scheduling, limits protect nodes and workloads; monitor throttling, OOMs, and storage pressure to tune.
- **Do not confuse container ports with service access paths:** use Services and appropriate ingress/gateway mechanisms to provide access endpoints.
- **Verify state after release:** confirm the image pulled, container started, Pod is Ready, and workload reached the desired replica count.

A good manifest is not merely syntactically valid. It must accurately describe how the application starts, its configuration sources, required resource levels, and conditions so the cluster can operate the workload predictably.
