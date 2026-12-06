# Role of ConfigMap and Boundaries with Secret Data

## 1. Why Does Kubernetes Need ConfigMap?

An application often needs different configurations across development, testing, and production environments: internal service addresses, log levels, timeout durations, feature flags, or the contents of a configuration file. If everything is hardcoded into the image, every minor change could force you to rebuild the image, complicating version management and putting environment-specific configurations into source code.

**ConfigMap** is a Kubernetes API object that stores **non-secret configuration data** as key-value pairs. A Pod can reference a ConfigMap to receive environment variables or read files mounted into a container; an application can also read a ConfigMap via the Kubernetes API if its identity is granted appropriate permissions.

For example:

- `LOG_LEVEL=info` and `FEATURE_NEW_UI=false` can live in a ConfigMap.
- `API_BASE_URL=http://catalog.default.svc.cluster.local` can be configuration without credentials.
- **Database passwords, API tokens, private keys, OAuth client secrets, and kubeconfigs containing authentication credentials** must not be placed in a ConfigMap; they need to be classified and managed as secret data.

This lesson belongs to the **ConfigMap** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. On the journey of operating Pods, Deployments, Services, networking, storage, RBAC, and autoscaling, ConfigMap is an important tool for separating **desired configuration state** from the image, while requiring an understanding of update and security limits for safe deployment, monitoring, and troubleshooting.

After this lesson, you should be able to:

1. Explain what ConfigMap is used for and how it differs from Secret.
2. Correctly read `data`, `binaryData`, name, namespace, and how a Pod references it.
3. Distinguish update behavior when using **environment variables** versus **ConfigMap volumes**.
4. Identify information exposure risks, RBAC permissions, GitOps mechanisms, `immutable`, and size limits.
5. Practice a lab without secret information, observing file configuration update while environment variables remain unchanged until the Pod is recreated.

## 2. Structure of a ConfigMap

A ConfigMap is a **namespace-scoped** Kubernetes object. A Pod using it must normally reside in the **same namespace** as the referenced ConfigMap; the name in `configMapKeyRef` or `volumes[].configMap.name` is resolved within the Pod's namespace and cannot arbitrarily point to a ConfigMap in another namespace.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: application-settings
  namespace: demo
  labels:
    app.kubernetes.io/name: catalog-api
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_UI: "false"
  SERVICE_URL: "http://catalog.demo.svc.cluster.local"
  application.yaml: |
    server:
      requestTimeoutMs: 3000
    cache:
      enabled: true
```

The `data` field holds **UTF-8 string** key-value pairs. How Kubernetes stores the values does **not** automatically make them environment variables or files: the Pod spec itself must decide how to consume them.

| Field | Role | Notes |
| --- | --- | --- |
| `metadata.name` | Name for a Pod to reference the ConfigMap | Distinguish from Secret names or other resources |
| `metadata.namespace` | Scope of existence of the object | Cannot be used directly across namespaces via standard Pod references |
| `metadata.labels/annotations` | Metadata for management, querying, and GitOps | Do not put credentials in annotations |
| `data` | UTF-8 string values | Can become environment variables or file contents |
| `binaryData` | Byte values represented in **base64** in YAML/JSON | Base64 is a representation encoding, **not security encryption** |
| `immutable: true` | Prohibits modifying `data`/`binaryData` after being marked immutable | To change contents, create another object or delete/recreate and handle referencing Pods |

**Limit:** a ConfigMap has a size limit of about **1 MiB for object data**; do not use ConfigMap to store large binary files, backups, artifacts, or continuously changing application data. Choose object storage, a PVC, or an appropriate storage system for that type of data.

### 2.1. `binaryData` Does Not Mean More Secure

For example, the bytes `hello` can be represented as follows:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: binary-example
  namespace: demo
binaryData:
  banner.bin: "aGVsbG8="
```

The value `aGVsbG8=` is merely the base64 string of the bytes `hello`. Anyone with permission to read the ConfigMap can easily decode it. The purpose of `binaryData` is to support byte data that cannot be suitably represented as UTF-8 strings, **not to hide secrets**. Do not use the same key in both `data` and `binaryData`.

### 2.2. ConfigMap Stores Configuration, Not Business State

A ConfigMap is stored by Kubernetes as a **lifecycle-managed API object**, not an application database. Do not write sessions, purchase counts, temporary files, or per-request logs into a ConfigMap: rapidly changing data can increase API server/etcd load, cause update conflicts, and make consistency hard to guarantee. For applications requiring long-term state, use an appropriate database or storage.

## 3. Crucial Boundary: ConfigMap vs. Secret

Kubernetes provides the **Secret** API object to store and distribute **secret data** to workloads, such as tokens, passwords, or keys. However, **Secret is not an absolute vault**: storing data in a Secret is itself only one part of security design.

| Criterion | ConfigMap | Secret |
| --- | --- | --- |
| Purpose | **Non-secret** configuration | Sensitive data requiring strict access permissions and controls |
| Data types | `data` is UTF-8 strings; `binaryData` is base64-encoded bytes | `data` is typically base64-encoded bytes; `stringData` is convenient for declaring strings |
| Automatic confidentiality | **No** | Not guaranteed by object type alone; requires RBAC, encryption at rest, and node/runtime protection |
| Usage in Pod | Environment variables, volume files, API | Environment variables, volume files, API, or secrets management integrations |
| Required access restriction level | Proportional to configuration sensitivity | Usually must be much stricter |
| Can values be committed to Git? | Yes, **if classified as non-secret** | Do not commit plaintext/base64 credentials; use encryption systems/appropriate secrets integrations |
| Automatically updated via env? | No, requires recreating container/Pod to get new env | Same: env does not auto-update |

**Base64 is not encryption.** A Secret's `data.password` field represented in base64 in YAML can be decoded immediately if someone can read the object. Kubernetes supports **encryption of Secret data at rest** when the cluster is properly configured; do not assume this mechanism is always enabled by default. Data also needs protection in API access, node/kubelet, memory, logs, and backup processes.

### 3.1. Classify by Sensitivity, Not Format

| Example | Where to store? | Why |
| --- | --- | --- |
| `LOG_LEVEL=debug` | ConfigMap | Behavioral configuration, not a credential |
| `FEATURE_CHECKOUT_V2=true` | ConfigMap | Feature flag containing no secret |
| Internal DNS URL without password/token | Usually ConfigMap | Still review topology sensitivity per organization |
| Database **hostname/port** | Can be ConfigMap | Only when no sensitive username/password is embedded |
| Database password | Secret or approved secret manager | It is a credential |
| Bearer token, API key, OAuth client secret | Secret/secret manager | Grants access to other resources |
| TLS private key | Secret or appropriate key management system | Can be used to impersonate identity |
| Kubeconfig containing token/client key | Manage as a secret | Must not be classified as public configuration |
| **Public** CA certificate, without private key | Can be ConfigMap | Data is not necessarily secret; integrity control remains important |

A file like `application.properties` can contain both a URL and a password. **Do not put the entire file into a ConfigMap** just because most keys are non-sensitive: separate non-secret configuration files and credential provisioning sources into distinct mechanisms, or design the application to read multiple configuration sources.

### 3.2. Threat Model: "Switching to Secret" Is Not Enough

- Anyone with `get` or `list` permissions on Secrets in a namespace can access their contents; `list` returns object data, not just names.
- Anyone with permission to create/modify Pods in a namespace can sometimes make their Pod mount a Secret in that namespace even without direct `get secrets` permission; both workload management and admission permissions must be evaluated.
- A Pod that has mounted credentials may accidentally write them to logs, crash reports, or dump files.
- Cluster administrators or users with access to sensitive nodes/runtimes may be able to view Secret data in use.
- GitOps/CI/CD, backups, tickets, terminal history, and diagnostic tools are also data leak vectors.

Therefore, apply **least-privilege RBAC, Pod creation policies, token management, encryption at rest, node access restrictions, and auditing**. For credentials with advanced lifecycle requirements, a dedicated secret manager or organization-controlled CSI/External Secrets integration may be used; the choice must fit the architecture and must not assume these plugins already exist in the cluster.

## 4. Passing ConfigMap into a Container via Environment Variables

When an application reads configuration at startup, environment variables are a simple approach. There are two main options.

### 4.1. Single Key via `configMapKeyRef`

```yaml
containers:
  - name: app
    image: your-registry/app:version
    env:
      - name: LOG_LEVEL
        valueFrom:
          configMapKeyRef:
            name: application-settings
            key: LOG_LEVEL
```

This is a **container spec snippet**, not a complete Pod manifest; the image name is illustrative only. When kubelet creates the container, `LOG_LEVEL` is taken from `data.LOG_LEVEL` of the ConfigMap in the same namespace.

If the ConfigMap or required key does not exist, the container may fail to start and the Pod reports an error such as `CreateContainerConfigError`. You can declare `optional: true` when the application is genuinely designed to handle missing values; do not use `optional` to mask misconfiguration.

### 4.2. Multiple Keys via `envFrom`

```yaml
containers:
  - name: app
    image: your-registry/app:version
    envFrom:
      - configMapRef:
          name: application-settings
```

`envFrom` attempts to turn valid keys into environment variables, which is convenient when multiple values have suitable names. However, a key like `application.yaml` is usually **not a valid environment variable name for every runtime/configuration version**; Kubernetes may skip invalid keys and emit an `InvalidVariableNames` warning Event instead of converting all of them. Do not assume every file-like key becomes an env var.

You can use `prefix` to avoid variable name collisions:

```yaml
envFrom:
  - prefix: APP_
    configMapRef:
      name: app-env
```

If multiple sources provide the same variable, you must understand ordering and precedence rules; values explicitly declared in `env` generally take precedence over `envFrom` sources. For ease of operations, it is best to design non-conflicting names.

### 4.3. Does Changing a ConfigMap Change Env Vars in a Running Container?

**No.** Environment variables are determined when the container is created. If `ConfigMap.data.LOG_LEVEL` changes from `info` to `debug`, the running process inside the container **does not automatically receive the new env value**. The container/Pod must be recreated through a rollout, for example on a Deployment:

```bash
kubectl --context LAB_CONTEXT -n configmap-lab rollout restart deployment/config-reader
kubectl --context LAB_CONTEXT -n configmap-lab rollout status deployment/config-reader
```

These commands only make sense after the lab creates the `config-reader` Deployment. In production, rollouts must go through the desired-state source and change process; `rollout restart` replaces Pods and can impact traffic.

## 5. Passing ConfigMap into a Container via File Volume

Applications that need to read a configuration file (such as `application.yaml` or `nginx.conf`) can mount a ConfigMap as a **volume**. Kubernetes creates files in the mount path, with filenames typically taken from key names.

```yaml
spec:
  containers:
    - name: app
      image: your-registry/app:version
      volumeMounts:
        - name: app-config
          mountPath: /etc/app-config
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: application-settings
        items:
          - key: application.yaml
            path: application.yaml
```

**This is only a Pod spec excerpt.** In the example, the data of `data.application.yaml` is mounted at `/etc/app-config/application.yaml`. The `items` field selects only the keys to present as files; if a non-existent key is requested without an appropriate optional mechanism, Pod creation/mounting can fail.

### 5.1. Volumes Can Receive Updates After a ConfigMap Changes

With a **standard ConfigMap volume without `subPath`**, kubelet updates the content projected into the Pod **after a delay**. The delay depends on the kubelet sync period and cache/watch mechanisms; **there is no guarantee of an instantaneous propagation time across all clusters**.

For the application to actually use the new configuration, consider **how the process reads the file**:

- If the process **opens/re-reads the file every time**, it can observe the new content after the volume is refreshed.
- If the process reads the file **once at startup**, it will continue holding the old configuration even after the file on disk changes, unless an appropriate reload mechanism exists.
- If the process holds a long-lived file descriptor, the way projected files are replaced may prevent it from reading the new version until it closes and reopens the file.
- Some applications support reload signals/APIs; only use the designed mechanism and do not assume Kubernetes automatically sends reload signals.

### 5.2. `subPath` and an Important Difference

If you mount **a single file** from a ConfigMap using `volumeMounts[].subPath`, the container **does not receive automatic updates** to that file when the ConfigMap changes. This is a common pitfall for applications that need to mount a single file at a specific path inside a directory that already has data.

| Consumption Method | When ConfigMap Is Updated | Need Rollout/Reload? |
| --- | --- | --- |
| `env` / `envFrom` | Env in existing container **does not change** | Recreate Pod to receive new env |
| Standard ConfigMap volume | File is updated **eventually**, not immediately | Application needs to re-read/reload if not watching files |
| Mounted via `subPath` | Mounted file **does not receive automatic updates** | Usually requires recreating the Pod |
| Application reads Kubernetes API | Can fetch new data when performing `get/watch` | Requires RBAC, update-handling logic, and API load control |

A ConfigMap volume is mounted for reading configuration; do not use it as a place for the application to write persistent data. If the application needs to create files itself, use appropriate storage such as `emptyDir` or a PVC, and clearly separate source data from configuration.

## 6. Updating Configuration According to Desired State

In Kubernetes, **updating a ConfigMap does not automatically change a Deployment's Pod template**. This is especially important when using rollouts and GitOps:

```mermaid
flowchart LR
    A["Change data in ConfigMap"] --> B["Kubernetes API stores new ConfigMap"]
    B --> C["Pod env: keeps value set at startup"]
    B --> D["ConfigMap volume: kubelet updates after delay"]
    C --> E["Recreate Pod / rollout to get new env"]
    D --> F["App re-reads / reloads to use new file"]
```

Common management practices:

1. **Versioned manifests in Git:** change non-secret values in YAML, review/merge, and let the CD tool apply according to organizational policy.
2. **Intentional rollout:** if configured via env or startup-only file reads, update the Pod template or run a rollout restart properly; verify readiness and request outcomes.
3. **Immutable or content-hashed ConfigMap names:** use versions/hash-suffixed names generated by Kustomize/Helm or pipelines, then update Pod references to trigger a rollout. This makes it clear which configuration each revision uses.
4. **Compatibility control:** old and new app versions can run simultaneously during a RollingUpdate; compatibility-breaking config changes can cause errors if ordering is not coordinated.
5. **Verify actual configuration:** check revisions, Pod spec, ConfigMap object, and logs/traces; a Pod showing `Running` does not prove the app has loaded the new configuration.

**Important:** if a ConfigMap is managed by Helm/GitOps, manual edits via `kubectl edit` may be reverted by the management tool back to the value in Git. For emergency fixes, follow change governance to avoid drift between running configuration and declared source.

### 6.1. `immutable: true`

For ConfigMaps that should not change during their lifecycle, you can use:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: static-feature-flags-v1
  namespace: demo
immutable: true
data:
  FEATURE_X: "false"
```

When `immutable: true` is set, `data` or `binaryData` cannot be modified, and it cannot be switched back to mutable on the same object. To update, create an object with a new name and update the Pod reference, or follow an intentional delete/recreate workflow. For a ConfigMap deleted and recreated with the same name, Pods already mounting the old immutable volume are **not guaranteed to automatically pick up the new version**; recreate Pods according to procedure.

Immutable is beneficial for static configurations and reduces change-watching overhead, but should not be used for values the application expects to reload frequently.

## 7. RBAC, Read Permissions, and Data Exposure Risks

ConfigMap is not designed as a boundary for keeping secrets. The Kubernetes API allows identities granted `get`, `list`, or `watch` permissions to read ConfigMap data according to the corresponding Role/ClusterRole and binding scope. Because ConfigMap contents can appear directly in API responses, do not store authentication data in them.

Example of checking permissions **of the current identity in kubeconfig** on the lab namespace:

```bash
kubectl --context LAB_CONTEXT auth can-i get configmaps -n configmap-lab
kubectl --context LAB_CONTEXT auth can-i list configmaps -n configmap-lab
kubectl --context LAB_CONTEXT auth can-i update configmaps -n configmap-lab
kubectl --context LAB_CONTEXT auth can-i get secrets -n configmap-lab
```

These commands do not grant permissions or read Secret contents themselves. They check **who can do what**, and do not replace evaluating permissions for creating/modifying Pods, ServiceAccounts, admission, Nodes, and auditing mechanisms.

A Role that only allows viewing ConfigMaps in a namespace (illustrative example, **not required to apply to run the lab**):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: configmap-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

A Role is only a **permission definition**; a RoleBinding attached to a user/group/ServiceAccount is needed to actually grant permissions. `get/list/watch` can expose full contents, so sensitivity must be evaluated even for configuration without credentials.

### 7.1. Safe Operations with Logs and Environment

- **Do not print all environment variables** to logs/tickets: in a real Pod, Secrets may be injected alongside ConfigMaps.
- Do not copy `kubectl get secret -o yaml` to public places, because base64 can be decoded.
- Do not pass tokens or passwords to `kubectl create configmap --from-literal`: besides using the wrong object type, command-line values can appear in shell history or process monitoring tools.
- For configurations involving network paths, internal IPs, and feature flags, sensitivity must still be reviewed under organizational policy.
- For TLS certificates, distinguish between **CA/public certificates** (which can be public) and **private keys** (which must be strictly protected).

## 8. Lab: Observing Unchanged Env While ConfigMap File Updates

**Objective:** create a non-secret ConfigMap with two keys representing the same value; a Deployment reads the first key via an environment variable and the second key via a volume. When the ConfigMap is updated, logs will show the **file changing from `demo-v1` to `demo-v2` while env remains `demo-v1`**. After a rollout restart, both become `demo-v2`.

Practice only on **kind/minikube or an authorized lab cluster**. Do not use real credentials, real Secrets, or production namespaces. Commands use `LAB_CONTEXT` as a placeholder: replace it with your confirmed actual context.

### Step 1 — Verify Context and Namespace Name

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace configmap-lab
```

If the namespace does not exist yet, a `NotFound` result is normal. If the namespace already exists and contains someone else's resources, **do not delete or overwrite it**; choose your own lab namespace name and replace it consistently in manifests/commands.

### Step 2 — Create Configuration Manifest and Deployment

Save the following contents as `configmap-demo.yaml` on your lab machine:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: configmap-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: configmap-lab
data:
  APP_MODE: "demo-v1"
  app-mode: "demo-v1"
  LOG_LEVEL: "info"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-reader
  namespace: configmap-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-reader
  template:
    metadata:
      labels:
        app: config-reader
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        seccompProfile:
          type: RuntimeDefault
      automountServiceAccountToken: false
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                printf 'env_APP_MODE=%s file_app_mode=%s\n' "$APP_MODE" "$(cat /etc/app-config/app-mode)"
                sleep 5
              done
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: APP_MODE
          volumeMounts:
            - name: app-config
              mountPath: /etc/app-config
              readOnly: true
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -r /etc/app-config/app-mode"]
            periodSeconds: 5
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-config
          configMap:
            name: app-settings
            items:
              - key: app-mode
                path: app-mode
```

The two keys `APP_MODE` and `app-mode` are intentionally created separately because **`env`** and **`items` in the volume** reference them differently. Both values are non-secret. The container has a read-only root filesystem, but the ConfigMap volume is projected by kubelet for file reading; there is no need to mount an API token or write data to the host.

Apply:

```bash
kubectl --context LAB_CONTEXT apply -f configmap-demo.yaml
kubectl --context LAB_CONTEXT -n configmap-lab rollout status deployment/config-reader --timeout=120s
kubectl --context LAB_CONTEXT -n configmap-lab get configmap app-settings -o yaml
kubectl --context LAB_CONTEXT -n configmap-lab get pods -l app=config-reader -o wide
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --tail=10
```

Expected: one Ready Pod, logs looking like:

```text
env_APP_MODE=demo-v1 file_app_mode=demo-v1
env_APP_MODE=demo-v1 file_app_mode=demo-v1
```

### Step 3 — Update the ConfigMap in the YAML Source

In the local `configmap-demo.yaml` file, **change only the two values** in `ConfigMap.data`:

```yaml
data:
  APP_MODE: "demo-v2"
  app-mode: "demo-v2"
  LOG_LEVEL: "info"
```

Do not modify the Pod template. Re-apply commands:

```bash
kubectl --context LAB_CONTEXT apply -f configmap-demo.yaml
kubectl --context LAB_CONTEXT -n configmap-lab get configmap app-settings -o yaml
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --follow --tail=12
```

While watching, you may see:

```text
env_APP_MODE=demo-v1 file_app_mode=demo-v1
env_APP_MODE=demo-v1 file_app_mode=demo-v2
env_APP_MODE=demo-v1 file_app_mode=demo-v2
```

**This is illustrative output**, with no guarantee of updating in exactly 5 seconds. Kubelet may take time to refresh the file data; if the file has not changed immediately, keep observing instead of assuming data was lost. `env_APP_MODE` does not change because a running process/container **does not automatically pick up new environment variables**.

Press `Ctrl+C` to stop following logs, **without stopping the Pod**. Verify that the Deployment did not trigger a rollout just because the ConfigMap changed:

```bash
kubectl --context LAB_CONTEXT -n configmap-lab get deployment config-reader -o wide
kubectl --context LAB_CONTEXT -n configmap-lab get pods -l app=config-reader -o wide
```

### Step 4 — Recreate the Pod via an Intentional Rollout

```bash
kubectl --context LAB_CONTEXT -n configmap-lab rollout restart deployment/config-reader
kubectl --context LAB_CONTEXT -n configmap-lab rollout status deployment/config-reader --timeout=120s
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --tail=10
```

Expected new Pod has both values:

```text
env_APP_MODE=demo-v2 file_app_mode=demo-v2
```

**Explanation:** rollout restart modifies the Pod template, and the Deployment creates a new Pod. When creating the container, kubelet reads `APP_MODE` again from the current ConfigMap; the new Pod's volume also projects the new data. In a real environment, review the GitOps/Helm source and serving capacity before triggering a rollout.

### Step 5 — Clean Up the Test Namespace

Only delete if `configmap-lab` was **created by you and contains no resources outside this lab**:

```bash
kubectl --context LAB_CONTEXT get namespace configmap-lab
kubectl --context LAB_CONTEXT -n configmap-lab get deployments,configmaps,pods
kubectl --context LAB_CONTEXT delete namespace configmap-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/configmap-lab --timeout=120s
```

If the namespace is shared, delete only the Deployment and ConfigMap created by the lab by name after verifying ownership; **do not delete a shared namespace**. The `configmap-demo.yaml` file resides on your local machine and is not deleted by Kubernetes commands. This lab creates no Secrets, PVCs, external Services, or cloud infrastructure.

## 9. Common ConfigMap Errors and How to Handle Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `CreateContainerConfigError` after adding env | ConfigMap/key in `configMapKeyRef` is missing | `describe pod`, name/key/namespace, `optional` if appropriate |
| Pod `ContainerCreating` and Events report mount fail | ConfigMap or key used in volume does not exist, unsuitable mount path | `describe pod`, `volumes[].configMap`, `items`, and filesystem permissions |
| ConfigMap changed but env remains old | Env is only populated at container startup | Redeploy Pod/Deployment per procedure |
| Mounted ConfigMap file not updated immediately | Kubelet sync/caching delay or app has not re-read | Wait for refresh, observe file and reload mechanism |
| File via `subPath` always stays old | `subPath` does not receive automatic projection updates | Consider mounting a directory or recreating the Pod |
| App reports file does not exist | `items.path`, key name, mountPath, or casing mismatch | Inspect Pod spec and volume contents |
| `envFrom` missing several keys | Key invalid as environment variable name or conflict | `describe pod`, `InvalidVariableNames` Events, check prefix |
| Cannot modify ConfigMap | Object has `immutable: true` or lacks RBAC `update/patch` | `get configmap -o yaml`, `auth can-i`, versioning policy |
| Large ConfigMap rejected | Exceeds object limit or admission restriction | Split configuration appropriately, move large files to other storage |
| App reads new file but behavior unchanged | App caches content, reads only at startup, or holds file descriptor | Verify reload logic, restart if needed |
| Pod cannot read ConfigMap from another namespace | Standard ConfigMap references are same-namespace | Provision config source in the required namespace via controlled management |
| Cluster configuration reverts by itself | Helm/GitOps overwrites manual edit or multiple field managers | Update desired-state source, check revision and ownership |
| Secret appears in `kubectl get cm -o yaml` | Credential mistakenly placed in ConfigMap | Stop propagation, move to proper secret mechanism, and **rotate the exposed credential** |

Read-only commands for scoping, using names from the lab:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n configmap-lab get configmaps
kubectl --context LAB_CONTEXT -n configmap-lab get configmap app-settings -o yaml
kubectl --context LAB_CONTEXT -n configmap-lab get pods -l app=config-reader -o wide
kubectl --context LAB_CONTEXT -n configmap-lab describe deployment config-reader
kubectl --context LAB_CONTEXT -n configmap-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n configmap-lab logs deployment/config-reader -c reader --tail=100
```

In a real environment, **do not dump an entire ConfigMap without confirming its sensitivity level**; data may be misclassified or contain credentials due to process errors. If there are signs of information exposure, check permissions, stop sharing output, and plan credential revocation/rotation rather than merely moving it to a Secret and assuming it is safe.

## 10. Choosing ConfigMap, Secret, or Another Source in System Design

Ask yourself in order:

1. **Is the value used to authenticate, sign, decrypt, or grant access?** If yes, it is a secret; use a Secret or appropriate secret manager, not a ConfigMap.
2. **Is the data too large or continuously changing?** If yes, reconsider: you may need a database, PVC, object storage, or dedicated configuration system.
3. **Does the application read configuration once or continuously?** Choose env + rollout or volume + reload mechanism according to design.
4. **Does the configuration need rollback, auditing, and multi-environment synchronization?** Put the non-secret value source in GitOps/manifests, using naming/versioning/rollout policies.
5. **Who can read/modify the object or create Pods using it?** Review RBAC, ServiceAccount, Pod Security/admission, and CI/CD access permissions.

```mermaid
flowchart TD
    A["Application needs a configuration value"] --> B{"Is it a credential / private key / token?"}
    B -->|Yes| C["Secret or secret manager + appropriate RBAC/encryption"]
    B -->|No| D{"Is the data large or continuously changing?"}
    D -->|Yes| E["Database/PVC/object storage or configuration service"]
    D -->|No| F["ConfigMap"]
    F --> G{"Does the app need updates while running?"}
    G -->|No| H["Env + rollout when configuration changes"]
    G -->|Yes| I["Standard volume + app re-read/reload"]
```

### Example of Combining ConfigMap and Secret in an Application

An API accessing a database can receive:

- `DB_HOST`, `DB_PORT`, `LOG_LEVEL` from a **ConfigMap**;
- `DB_USERNAME` and `DB_PASSWORD` from a **Secret/secret manager** per organizational policy;
- Public TLS parameters (CA certificate) and private key from separate sources according to security level;
- Pod template and ServiceAccount controlled via Deployment and RBAC.

Never print credential values in manifests, logs, or diagnostic commands. Even when a password is injected into env from a Secret, it can still leak via process dumps/logs; applications and operations teams must mask sensitive data.

## 11. Self-Check Questions and Summary

1. **Is a ConfigMap more secure if switched from `data` to `binaryData`?** No. `binaryData` merely represents bytes in base64, which can be decoded.
2. **Should a database password be stored in a ConfigMap or a Secret?** Secret or an approved secret manager mechanism. RBAC, encryption at rest/in transit, and credential lifecycle handling are also required.
3. **Why does updating `ConfigMap.data.LOG_LEVEL` not change the env var in an existing Pod?** Env vars are resolved when the container is created; the Pod/container must be recreated.
4. **If you mount a ConfigMap as a regular directory and then edit the object, does the file change immediately?** It can be refreshed after kubelet's delay; the application must re-read/reload to use the new value.
5. **Does mounting a single ConfigMap file with `subPath` receive automatic updates?** No. An appropriate mount/restart approach is needed.
6. **Will a Pod in namespace A referencing `configMapKeyRef` to a ConfigMap that only exists in namespace B run?** Not through standard Pod reference mechanisms; the ConfigMap must exist in the same namespace.
7. **Does `kubectl get all` always display ConfigMaps?** No. Use `kubectl get configmaps` to explicitly list this resource type.
8. **Can `immutable: true` be turned back off on the same object?** No. You need a naming/versioning strategy or delete/recreate along with updating Pods per procedure.
9. **Can someone with `list secrets` permission view Secret contents?** Yes. `list` returns the objects including Secret data; it must be protected like read access to sensitive data.
10. **An application only has 3 config values, yet every change requires rebuilding the image. How does ConfigMap help?** Separates non-secret values from the image; update from manifests and rollout/reload depending on the consumption mechanism.

### Key Takeaways

- **ConfigMap holds non-secret configuration**, decoupling operational values from images with namespace scope.
- **Secret is for secret data, but base64 is not encryption**; full security design is needed, avoiding committing plaintext credentials to Git.
- **Env does not auto-change, while volumes can change after a delay**; `subPath` does not receive automatic updates and applications must have reload logic if needed.
- **Updating a ConfigMap does not mean rolling out a Deployment**: coordinate via desired state and verify actual serving readiness.
- **RBAC, Pod creation permissions, admission policies, and node permissions all affect exposure risk**; classify data before choosing an object.
- **Do not use ConfigMap as a database or large file store**, and do not turn configuration objects into storage for logs/business data.

Using ConfigMap properly makes Kubernetes deployment and operations more flexible. However, the lasting value of the design lies in **accurate data classification, access control, understanding when configuration takes effect, and keeping configuration sources consistent with desired state**.
