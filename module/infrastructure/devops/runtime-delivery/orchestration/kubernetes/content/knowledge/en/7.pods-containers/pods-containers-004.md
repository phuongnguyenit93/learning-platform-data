# Configuring command, args, Environment Variables, and Working Directory

A container image contains the program and default startup settings. Yet the same image may need different arguments, configuration, and working directories across development, staging, and production environments. Kubernetes allows defining **`command`**, **`args`**, **`env`/`envFrom`**, and **`workingDir`** in the Pod spec, enabling workloads to run according to **desired state** without rebuilding the image just to change parameters.

This lesson belongs to the **Pods and Containers** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, along the Kubernetes orchestration path from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Understanding these fields accurately is essential for deploying, updating, monitoring, and troubleshooting workloads safely.

**Learning objectives:**

- Distinguish Kubernetes `command`/`args` from a Docker image's `ENTRYPOINT`/`CMD`.
- Choose between running an executable directly or via a shell; pass arguments and expand variables properly.
- Configure environment variables from literal values, ConfigMaps, Secrets, and the Downward API.
- Adjust `workingDir` and explain its impact on relative paths.
- Practice a complete manifest, observe results, and troubleshoot common failures.
- Understand how modifying a Deployment's Pod template updates configuration in a controlled manner.

## 1. Where Do These Fields Live in a Pod Spec?

A Pod can contain multiple containers. Each container has its own `command`, `args`, `env`, and `workingDir`; they are not automatically shared with other containers in the Pod.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-example
spec:
  containers:
    - name: worker
      image: registry.example.com/training/worker:1.0.0
      command: ["/app/worker"]
      args: ["--queue", "reports"]
      workingDir: /app
      env:
        - name: WORKER_CONCURRENCY
          value: "4"
```

The image and paths in the example above are **illustrative**, solely for explaining the schema.

| Field | Function | Path in Pod |
| --- | --- | --- |
| `image` | Specifies the image containing the filesystem and program | `spec.containers[].image` |
| `command` | Specifies the startup command/entrypoint | `spec.containers[].command` |
| `args` | Passes arguments to the command | `spec.containers[].args` |
| `env` | Provides individual variables | `spec.containers[].env` |
| `envFrom` | Loads multiple variables from a ConfigMap/Secret | `spec.containers[].envFrom` |
| `workingDir` | Initial working directory | `spec.containers[].workingDir` |

For a Deployment, the corresponding fields reside under **`Deployment.spec.template.spec.containers[]`**, because the controller creates Pods from the **Pod template**. Placing them directly under `Deployment.spec` or `Pod.metadata` violates the schema.

```mermaid
flowchart TD
    D["Deployment.spec.template"] --> P["Pod.spec"]
    P --> C["containers[0]: image, command, args, workingDir, env, envFrom"]
    P --> I["initContainers[]: separate config if present"]
    C --> K["Kubelet + container runtime"]
    K --> R["Process runs inside container"]
```

## 2. `command`/`args` and Docker `ENTRYPOINT`/`CMD`

Suppose an image is built from this Dockerfile:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY worker /app/worker
ENTRYPOINT ["/app/worker"]
CMD ["--mode", "default"]
```

When you **do not** declare `command`/`args` in Kubernetes, the container runtime uses the image's default startup configuration. When you want to customize it from the Pod spec:

| Kubernetes | Equivalent in Image | Purpose |
| --- | --- | --- |
| `command` | `ENTRYPOINT` | Overrides the startup executable |
| `args` | `CMD` | Overrides the arguments |
| Neither declared | Image defaults | Keeps startup behavior defined by the image author |

Example:

```yaml
containers:
  - name: worker
    image: registry.example.com/training/worker:1.0.0
    command: ["/app/worker"]
    args: ["--mode", "batch", "--log-level", "info"]
```

Effective equivalent:

```text
/app/worker --mode batch --log-level info
```

If you set only `args`, the image's default entrypoint is normally retained; if you set only `command`, watch out for any remaining default arguments from the image/runtime. In critical workloads, **declare both when you want predictable control** to avoid depending on defaults that might change when the image is updated.

### 2.1. Kubernetes Does Not Automatically Run a Shell

`command` and `args` are **string arrays**, where each element has its own meaning. Correct usage:

```yaml
command: ["/bin/echo"]
args: ["Hello", "Kubernetes"]
```

Error-prone usage:

```yaml
command: ["/bin/echo Hello Kubernetes"]
```

In the faulty example, the runtime may look for an executable literally named `/bin/echo Hello Kubernetes`; Kubernetes **does not automatically split command strings on whitespace**. Operators like `&&`, `|`, redirection `>`, and `$VAR` syntax are also not interpreted without a shell.

### 2.2. When a Shell Is Needed, Invoke It Explicitly

```yaml
containers:
  - name: worker
    image: busybox:1.36
    command: ["/bin/sh", "-c"]
    args:
      - |
        echo "Preparing..."
        pwd
        exec sleep 3600
```

`/bin/sh -c` takes **one script string** for the shell to process. `exec sleep 3600` replaces the shell with the `sleep` process so the main process receives stop signals directly. This example is only for observation; after about an hour `sleep` exits, and the container may restart per the Pod policy.

Not every image includes `/bin/sh`. Distroless or minimal images usually have no shell; in those cases run the executable directly. A shell also increases risks of misquoting, unhandled exit codes, and signals not reaching child processes if the script spawns multiple sub-processes.

## 3. `env`: Providing Environment Variables

`name`/`value` pairs deliver configuration to the application:

```yaml
env:
  - name: APP_MODE
    value: "staging"
  - name: LOG_LEVEL
    value: "info"
  - name: MAX_WORKERS
    value: "4"
  - name: FEATURE_ENABLED
    value: "false"
```

`env.value` is a **string** in the Kubernetes schema. Values that look like numbers or booleans should be quoted: `"4"`, `"false"`. Writing `value: 4` can cause YAML to parse it as a number and the API server to reject it due to a type mismatch.

Kubernetes only **supplies** variables to the process; the application must contain code to read them for the settings to take effect.

### 3.1. Variable Substitution Using Kubernetes Syntax

Inside `env.value`, `command`, and `args`, Kubernetes supports referencing variables with **`$(VAR_NAME)`** syntax:

```yaml
env:
  - name: APP_NAME
    value: "report-worker"
  - name: APP_MODE
    value: "staging"
  - name: APP_LABEL
    value: "$(APP_NAME)-$(APP_MODE)"
command: ["/app/worker"]
args: ["--label=$(APP_LABEL)"]
```

When variables resolve successfully, the application can receive `--label=report-worker-staging`. **Declaration order of source variables matters** if one variable depends on a previously declared variable. Unresolved references may remain literally as `$(MISSING)` instead of silently becoming an empty string.

Distinguish clearly:

- `$(APP_NAME)` is Kubernetes-supported expansion syntax in the relevant fields, requiring no shell.
- `$APP_NAME` is shell syntax, handled only by a shell or a program that interprets it itself when a shell is used.
- `$$(APP_NAME)` escapes expansion syntax to preserve the literal string `$(APP_NAME)` when needed.

Do not confuse Kubernetes expansion syntax with manifest-rendering steps in Helm, CI/CD, or shell scripts. Always inspect the **final manifest** actually sent to the API server.

## 4. `valueFrom` and `envFrom` With ConfigMap/Secret

Do not embed all configuration inside Pod templates. **ConfigMap** is for non-sensitive configuration data; **Secret** is for access-controlled data such as tokens, passwords, and keys.

| Need | Field Used | Example |
| --- | --- | --- |
| Declare a static value | `env[].value` | `LOG_LEVEL=info` |
| Read one key from a ConfigMap | `env[].valueFrom.configMapKeyRef` | `LOG_LEVEL` |
| Read one key from a Secret | `env[].valueFrom.secretKeyRef` | `API_TOKEN` |
| Load multiple keys from a ConfigMap | `envFrom[].configMapRef` | `APP_MODE`, `LOG_LEVEL` |
| Load multiple keys from a Secret | `envFrom[].secretRef` | Multiple credentials from one source |

### 4.1. Reading Individual Keys via `valueFrom`

Example ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
data:
  LOG_LEVEL: "info"
  APP_MODE: "training"
```

Inside the container:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: LOG_LEVEL
  - name: API_TOKEN
    valueFrom:
      secretKeyRef:
        name: app-credentials
        key: API_TOKEN
```

`app-credentials` must be a Secret that actually exists and contains the key `API_TOKEN`; the snippet above only shows how to reference it and **does not create the Secret**. ConfigMaps/Secrets used to populate environment variables must belong to the **same namespace as the Pod**. If a required source/key is missing, the container may stop at `CreateContainerConfigError`; check Pod Events to find the cause.

### 4.2. Loading Multiple Keys With `envFrom`

```yaml
envFrom:
  - configMapRef:
      name: app-settings
  - secretRef:
      name: app-credentials
```

To avoid naming collisions, you can add a prefix:

```yaml
envFrom:
  - prefix: CFG_
    configMapRef:
      name: app-settings
```

`LOG_LEVEL` then becomes `CFG_LOG_LEVEL`. Keys that do not meet environment variable naming rules supported by the cluster may be skipped and generate warning Events.

**Precedence rules:** If multiple `envFrom` entries supply the same name, later sources generally take precedence; variables explicitly declared in `env` override variables with the same name coming from `envFrom`. Avoid unintended name collisions, especially for credentials.

### 4.3. Secrets Are Not Automatically Secure Just Because They Live in the API

`Secret` uses base64 representation under the `data` field, but **base64 is not security encryption**. Protecting Secrets requires RBAC policies, encryption at rest in etcd (when configured), key management, and controls over logging/backup systems. Never print credential variables to logs, commit real tokens to Git, or share unfiltered `printenv` output from a container.

### 4.4. Does Changing a ConfigMap/Secret Immediately Update `env`?

**No.** Variables from `env`/`envFrom` are set when the container starts. Modifying a ConfigMap or Secret afterward **does not automatically change** the environment of running processes. You must create a new Pod or roll out the workload so new containers pick up the updated values.

A ConfigMap/Secret mounted as a volume has its own content-update mechanism in some cases; do not equate volume mount behavior with **environment variables**. If an application requires live reloading, design an appropriate configuration-reading and reload mechanism.

## 5. Downward API and Container Resource Information

Sometimes an application needs to know its Pod name, namespace, node, or IP to tag logs and metrics. The **Downward API** lets you inject several fields into environment variables without requiring the program to call the Kubernetes API:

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
  - name: POD_IP
    valueFrom:
      fieldRef:
        fieldPath: status.podIP
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
```

Not every Pod field supports `fieldRef`; consult the schema/Downward API docs if you need other fields. For service discovery, use Services/DNS rather than hard-coding Pod IPs.

`resourceFieldRef` reads **declared requests/limits** of the container:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
  limits:
    cpu: "1"
    memory: "256Mi"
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

With this configuration, expect `CPU_REQUEST_MILLICORES=250` and `MEMORY_LIMIT_MIB=256`. These are numbers from the spec, **not actual CPU/RAM usage**. To measure consumption, use historical metrics or `kubectl top` when the cluster has an active metrics source.

## 6. `workingDir` and Relative Paths

`workingDir` is the **initial working directory** of the process. It can override `WORKDIR` in a Docker image:

```yaml
containers:
  - name: worker
    image: busybox:1.36
    workingDir: /tmp
    command: ["/bin/sh", "-c"]
    args: ["pwd; exec sleep 3600"]
```

In this example environment, `pwd` prints `/tmp`. If the application runs `open("./config.json")`, the file is resolved relative to the current directory—for example `/app/config.json` when `workingDir: /app`. **Absolute** paths such as `/etc/app/config.yaml` are unaffected by the working directory.

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| `workingDir` differs from `WORKDIR` in the image | Files with relative paths are not found | Align image/manifest or use absolute paths |
| Directory does not exist / lacks access for the runtime user | Container creation or startup fails | Ensure path and permissions exist in image/volume |
| Program writes data into working directory | Data goes into the container's temporary writable layer | Use a volume/PVC if durable storage is needed |
| Volume is mounted at a different path | Program reads the wrong configuration | Check `volumeMounts`, `pwd`, and app paths |

**`workingDir` is not a PersistentVolume.** This setting only sets the initial working directory; it does not guarantee data survives when a container/Pod is replaced.

## 7. Hands-On: A Pod With command, args, env, and workingDir

The example below uses `busybox:1.36` for easy observation, a ConfigMap with non-sensitive configuration, and a Secret with a **completely dummy value** for learning purposes. You need a practice cluster with `kubectl`, permissions to create namespaces/Pods/ConfigMaps/Secrets, and worker nodes able to pull the image.

### 7.1. Prepare a Dedicated Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace pod-config-lab
kubectl auth can-i create pods -n pod-config-lab
kubectl auth can-i create configmaps -n pod-config-lab
kubectl auth can-i create secrets -n pod-config-lab
```

If the namespace already exists, verify its owner and use a separate practice name if needed. Do not deploy samples into production or shared namespaces without authorization.

### 7.2. Manifest `pod-config-lab.yaml`

Create the file below. `demo-not-a-real-token` **is not a real credential**; do not replace it with a real token and push YAML to a repository.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  APP_MODE: "training"
  LOG_LEVEL: "info"
---
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials
type: Opaque
stringData:
  API_TOKEN: "demo-not-a-real-token"
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-options-demo
  labels:
    app: pod-options-demo
spec:
  containers:
    - name: worker
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      workingDir: /tmp
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'Application: %s\n' "$APP_NAME"
          printf 'Label: %s\n' "$APP_LABEL"
          printf 'Mode: %s\n' "$APP_MODE"
          printf 'Log level: %s\n' "$LOG_LEVEL"
          printf 'Pod: %s\n' "$POD_NAME"
          printf 'Working directory: '
          pwd
          exec sleep 3600
      envFrom:
        - configMapRef:
            name: demo-settings
      env:
        - name: APP_NAME
          value: "demo-worker"
        - name: APP_LABEL
          value: "$(APP_NAME)-$(APP_MODE)"
        - name: LOG_LEVEL
          valueFrom:
            configMapKeyRef:
              name: demo-settings
              key: LOG_LEVEL
        - name: API_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-credentials
              key: API_TOKEN
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      resources:
        requests:
          cpu: "100m"
          memory: "32Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
```

This manifest combines several concepts:

1. `command: ["/bin/sh", "-c"]` selects the shell; `args` contains the script printing non-sensitive variables.
2. `workingDir: /tmp` makes `pwd` print the configured working directory.
3. `envFrom` loads `APP_MODE`/`LOG_LEVEL` from the ConfigMap; `env` adds `APP_NAME` and additional variables via `valueFrom`.
4. `APP_LABEL` references previously defined variables via `$(APP_NAME)-$(APP_MODE)`.
5. `API_TOKEN` is read from the Secret but **not printed to logs**; `POD_NAME` uses the Downward API.
6. `exec sleep 3600` keeps the container running for inspection. Afterward, the container may restart per the default `Always` restart policy.

In real environments, provision Secrets via an approved credential-management solution; `stringData` only makes writing string values convenient and **does not make a manifest containing sensitive data safe**.

### 7.3. Apply, Observe, and Verify

```bash
# Check schema/admission on the API server without persisting resources
kubectl -n pod-config-lab apply --dry-run=server -f pod-config-lab.yaml

# Create ConfigMap, Secret, and Pod from the manifest
kubectl -n pod-config-lab apply -f pod-config-lab.yaml

# Inspect Pod and Events if still initializing
kubectl -n pod-config-lab get pod pod-options-demo -o wide
kubectl -n pod-config-lab describe pod pod-options-demo
kubectl -n pod-config-lab get events \
  --sort-by=.metadata.creationTimestamp

# Read logs containing non-sensitive output
kubectl -n pod-config-lab logs pod/pod-options-demo -c worker
```

Expected output when the Pod starts successfully:

```text
Application: demo-worker
Label: demo-worker-training
Mode: training
Log level: info
Pod: pod-options-demo
Working directory: /tmp
```

This is **expected output**, not a captured run from a live cluster. A Pod in `Pending` due to lack of nodes or `ImagePullBackOff` due to registry issues will not have application logs yet; check Events first.

### 7.4. Inspect Spec and Verify Inside the Container

```bash
kubectl -n pod-config-lab get pod pod-options-demo \
  -o jsonpath='{.spec.containers[0].command}{"\n"}{.spec.containers[0].args}{"\n"}'

kubectl -n pod-config-lab get pod pod-options-demo \
  -o jsonpath='{.spec.containers[0].workingDir}{"\n"}'

# Print ONLY non-sensitive variables
kubectl -n pod-config-lab exec pod-options-demo -c worker -- \
  sh -c 'pwd; printf "APP_MODE=%s\n" "$APP_MODE"; printf "POD_NAME=%s\n" "$POD_NAME"'
```

`kubectl exec` requires a running container and `pods/exec` permissions. Never run unfiltered `printenv`, unfiltered `env`, or `echo "$API_TOKEN"` in shared environments because they can expose credentials.

### 7.5. Testing Behavior When a ConfigMap Changes

Only within the exercise namespace, update a non-sensitive value:

```bash
kubectl -n pod-config-lab patch configmap demo-settings \
  --type=merge -p '{"data":{"LOG_LEVEL":"debug"}}'

# The existing container still reads the value received at startup
kubectl -n pod-config-lab exec pod-options-demo -c worker -- \
  sh -c 'printf "LOG_LEVEL=%s\n" "$LOG_LEVEL"'
```

`LOG_LEVEL` inside the container **remains `info`** until a new container is created. This is expected behavior for environment variables, not a ConfigMap update bug. Recreate the Pod in the lab or roll out the Pod template if the workload is managed by a Deployment.

### 7.6. Cleanup

```bash
kubectl -n pod-config-lab delete -f pod-config-lab.yaml
```

Delete the namespace only if **you created that namespace specifically** and confirmed no one else's resources/data live inside it:

```bash
kubectl delete namespace pod-config-lab
```

## 8. Changing command/env on a Deployment

Most fields such as `command`, `args`, `env`, and `workingDir` **cannot be updated directly on an existing Pod**. For a Deployment, edit **`spec.template`** so the Deployment controller creates new Pods through a rolling update.

Illustrative example of a separate Deployment (placeholder image and executable):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: registry.example.com/team/report-worker:1.0.0
          workingDir: /app
          command: ["/app/report-worker"]
          args: ["--queue", "daily"]
          env:
            - name: LOG_LEVEL
              value: "info"
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
```

After updating the Pod template and applying, the controller performs a rollout. For an actual existing Deployment, you can track progress:

```bash
# Replace REAL_NAMESPACE with the namespace owning the workload
kubectl -n REAL_NAMESPACE rollout status deployment/report-worker
kubectl -n REAL_NAMESPACE rollout history deployment/report-worker
kubectl -n REAL_NAMESPACE get pods -l app=report-worker
```

Editing a ConfigMap/Secret **alone does not automatically trigger a Deployment rollout** when it is used solely for environment variables. If new containers must pick up updated values, apply a controlled Pod template change or run `kubectl rollout restart deployment/report-worker` per procedure after checking readiness, replica counts, and active request/job processing.

Rolling back a Deployment revision does not automatically revert external data outside containers. In production, account for graceful shutdown, retry/idempotency, and rolling update strategy.

## 9. Diagnosing Common Failures

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| `exec: ... executable file not found` | Wrong `command` name/path or entire command packed into one string | `kubectl describe pod`; check command/args and actual image |
| `/bin/sh: not found` | Minimal image lacks a shell | Run executable directly or choose a suitable image |
| `CrashLoopBackOff` | Process keeps exiting due to args, config, program error, or probe | `kubectl logs --previous`, exit code, Events |
| `CreateContainerConfigError` | Missing required Secret/ConfigMap/key | Check `kubectl describe pod`, key names, and namespace |
| Kubernetes rejects `env.value` | YAML number/boolean instead of string | Quote `value: "4"`, `value: "true"` |
| `$(MISSING)` left literal | Variable does not exist or failed to resolve | Check variable name, order, and `env` declarations |
| ConfigMap updated, Pod env unchanged | Variables are fixed at container creation | Recreate Pod / roll out Deployment |
| Config file not found | Mismatch between `workingDir` and relative paths, or wrong mount | Check `pwd`, `volumeMounts`, permissions, and actual path |
| `Pending` with `FailedScheduling` | Insufficient resources, taint/affinity, quota | Check Events, requests, and nodes |
| `ImagePullBackOff` | Image/registry/auth/TLS/network error | Check Events, image reference, `imagePullSecrets` |
| Pod `Running`, Service has no Ready backends | App wrong port, failing readiness probe, or mismatched selector | Check Pod conditions, probes, labels, EndpointSlice |

### 9.1. Step-by-Step Debugging Commands

```bash
kubectl -n pod-config-lab get pod pod-options-demo -o wide
kubectl -n pod-config-lab describe pod pod-options-demo
kubectl -n pod-config-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl -n pod-config-lab logs pod/pod-options-demo -c worker

# Useful if the container has already run and restarted
kubectl -n pod-config-lab logs pod/pod-options-demo -c worker --previous

# Inspect declared command, args, and workingDir
kubectl -n pod-config-lab get pod pod-options-demo \
  -o jsonpath='{.spec.containers[0].command}{"\n"}{.spec.containers[0].args}{"\n"}{.spec.containers[0].workingDir}{"\n"}'
```

`--previous` only returns logs if data from a prior run remains. `kubectl exec` cannot enter a container that has not started or has completely stopped; Events and logs are better starting points.

### 9.2. Three Analytical Cases

**Case A — Entire command string inside `command`.** `command: ["python app.py --port 8080"]` can cause the runtime to search for an executable whose name contains spaces. Fix to `command: ["python"]`, `args: ["app.py", "--port", "8080"]` and ensure the image has Python and `app.py` at the expected path.

**Case B — ConfigMap variable not updating.** `LOG_LEVEL` stays `info` even though the ConfigMap already has `debug`. For env vars, changes apply only to new containers; roll out/recreate the Pod, then verify the app actually reads `LOG_LEVEL`.

**Case C — Command runs, but file disappears.** The image was built to run in `/app` and open `./config.json`, but the Pod sets `workingDir: /tmp`. Relative paths now look up `/tmp/config.json`. Either use an absolute path, adjust `workingDir`, or configure mounts/permissions accordingly.

## 10. Safe Operational Principles

1. **Separate image and configuration:** build a verifiable image and use reviewed manifests to vary parameters per environment.
2. **Clear startup commands:** prefer running executables directly; when using a shell, understand quoting, exit codes, PID 1, and signal forwarding.
3. **Protect Secrets:** never store real tokens in Git, `command`/`args`, or logs. Restrict RBAC Secret reads and `pods/exec`, and enable encryption at rest per cluster policy.
4. **Ensure matching namespaces:** ConfigMaps/Secrets referenced from env must exist in the Pod's namespace; verify permissions and credential provisioning.
5. **Pin images appropriately:** watch for changes to `ENTRYPOINT`/`CMD`, shell, and `WORKDIR` across versions; consider pinning digests.
6. **Dry-run before applying:** `kubectl apply --dry-run=server` validates schema/admission, though it does not prove the program will actually start.
7. **Read status and logs:** distinguish admission, scheduling, image pull, container config, runtime, and readiness errors; do not stop at seeing `apply` succeed.
8. **Roll out through controllers:** use Deployments or Jobs/CronJobs appropriately; assess impact on in-flight requests, queues, and data when replacing running processes.

## 11. Self-Check Questions

1. Which two Dockerfile instructions correspond to `command` and `args`? If neither is declared in the Pod spec, what determines startup behavior?
2. Why is `command: ["/bin/sh -c echo hello"]` usually wrong? Rewrite it properly as arrays.
3. Compare `$(APP_MODE)` in a manifest with `$APP_MODE` in a shell script. What must you do to keep the literal string `$(APP_MODE)` when Kubernetes expansion applies?
4. Why can `env.value: 10` be rejected by the API? Write a safe string value.
5. Compare `envFrom.configMapRef` with `env.valueFrom.configMapKeyRef`; when is referencing a single key preferable?
6. Can a Pod in `team-a` load `API_TOKEN` using `secretKeyRef` from a Secret existing only in `team-b`?
7. Why does editing a ConfigMap not immediately change `LOG_LEVEL` inside a running container?
8. Does `workingDir` guarantee that data written there is persistent?
9. A Pod displays `CreateContainerConfigError`: which inspection commands should you run first? If a container restarted, how do you view logs from the previous run?
10. When you modify `Deployment.spec.template.spec.containers[0].args`, what happens? Does modifying only a ConfigMap automatically trigger a rollout?

**Hints:** (1) `ENTRYPOINT`/`CMD`; runtime uses image defaults when not overridden. (2) Kubernetes does not split command strings; use `command: ["/bin/sh", "-c"]` and `args: ["echo hello"]`. (3) `$(...)` is expanded by Kubernetes; `$VAR` is handled by the shell; `$$(...)` escapes expansion. (4) `env.value` is a string, use `value: "10"`. (5) `configMapKeyRef` when taking a single key; `envFrom` for multiple keys. (6) Not via standard Secret env references; the Secret must be in the same namespace as the Pod. (7) Environment variables are frozen when the container starts, requiring recreation/rollout. (8) No; appropriate volumes/PVCs and storage strategies are needed. (9) `kubectl describe pod` and Events; use `kubectl logs --previous` if a prior run exists. (10) A new Pod template triggers a rollout, whereas modifying a ConfigMap alone does not auto-rollout.

**Takeaway:** **`command` picks the process, `args` supplies parameters, `env`/`envFrom` provides configuration, and `workingDir` sets the initial working directory**. These fields are declared per container. When issues occur, check **manifest → API/admission → scheduling/image pull → container runtime → process/env → readiness and logs** in order to find the exact cause.
