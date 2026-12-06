# Providing Configuration via Environment Variables, envFrom, or Volumes

> **Chapter:** ConfigMap  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Injecting non-sensitive configuration into Pods using `env.valueFrom.configMapKeyRef`, `envFrom.configMapRef`, or volumes; understanding the impact on application updates, Pod lifecycle, rollouts, and troubleshooting.

In Kubernetes, a single container image is often reused across multiple environments: development, staging, and production. Instead of building a separate image just to change a timeout, log level, or feature flag, you can store **non-secret configuration** in a **ConfigMap**, then specify how containers read that configuration. Kubernetes provides three very common ways: selecting **individual keys as environment variables**, injecting **multiple keys as environment variables**, or **mounting as files on the container's filesystem**.

These three approaches look similar in manifests, yet **the most important difference is when the values are loaded and what happens when the ConfigMap changes**. Understanding this properly helps you deploy, update, observe, and troubleshoot workloads according to **desired state**, avoiding the situation where "the ConfigMap was edited, yet the application still uses the old configuration."

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a ConfigMap is, how it differs from a Secret, and why it is **namespaced**.
2. Create ConfigMaps from YAML, `--from-literal` pairs, `--from-file`, or `--from-env-file` within an authorized lab scope.
3. Write `env.valueFrom.configMapKeyRef` to map **a single key** to an **optional custom environment variable name** in a container.
4. Write `envFrom.configMapRef` to load **multiple keys**, know how to use `prefix`, and resolve name collisions.
5. Mount a ConfigMap as a volume, restrict files using `items`, rename/re-path files, set `defaultMode` permissions, and identify the impact of `subPath`.
6. Distinguish **environment variables as snapshots at container initialization** from **ConfigMap files that kubelet can update later**; understand that applications still need to re-read/reload.
7. Handle cases where a ConfigMap or key does not exist, wrong namespace, wrong selector, file permissions, API/RBAC, and changes that do not trigger rollouts.
8. Perform a safe lab consisting of two ConfigMaps and one Deployment, observe configuration via all three methods, test updates, then restore and clean up resources properly.

## 1. ConfigMap in the Kubernetes Model

**ConfigMap** is an API object in the core `v1` group used to store **non-secret** configuration key-value pairs. Data can appear as strings in the `data` field or base64-encoded bytes in `binaryData`. How a Pod consumes the data is described in the `spec` of the Pod itself or the Pod template of a Deployment/StatefulSet/DaemonSet/Job.

~~~mermaid
flowchart LR
    G["GitOps/IaC/ConfigMap manifest"] --> A["Kubernetes API: ConfigMap"]
    A --> K["Kubelet prepares Pod environment"]
    K --> E1["env.valueFrom: single key"]
    K --> E2["envFrom: multiple keys"]
    K --> V["configMap volume: files"]
    E1 --> C["Container process"]
    E2 --> C
    V --> F["Filesystem /etc/app"]
    F --> C
~~~

**Point to remember:** ConfigMap **does not automatically configure a process**. Kubernetes only provides values in the declared form; the application must have code/entrypoint logic to read environment variables or files at the right path.

### 1.1. Distinguishing data, binaryData, metadata

Complete ConfigMap example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: demo
  labels:
    app: catalog
data:
  APP_MODE: "staging"
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
  app.properties: |
    http.connectTimeoutMs=1500
    feature.recommendations.enabled=true
~~~

Explanation:

| Component | Meaning |
| --- | --- |
| `metadata.name` | ConfigMap name referenced by the container |
| `metadata.namespace` | ConfigMap belongs to **a specific namespace** |
| `metadata.labels` | Labels for organizing/querying ConfigMaps, not environment variables |
| `data.APP_MODE` | **String** value mappable to env or file |
| `data.LOG_LEVEL` | String `info`, has no runtime meaning until read by the application |
| `data.RETRY_COUNT` | YAML should store this as string `"3"`, because `ConfigMap.data` requires strings |
| `data.app.properties` | Multi-line string capable of producing file `app.properties` in a volume |

**Do not put passwords, API tokens, private keys, credentials, or sensitive data into a ConfigMap.** It does not provide secret-hiding protection just by living in the Kubernetes API. For secrets, you need Secrets and additional protections such as RBAC, encryption at rest, external secret management, and rotation processes.

### 1.2. Limits and Scope

- ConfigMaps are **namespaced**. A Pod in namespace `demo` references ConfigMaps in the same namespace; you cannot arbitrarily declare a `namespace` inside `configMapKeyRef` to pull a ConfigMap from another namespace.
- ConfigMap is intended for **small configurations**, with a typical data limit of about **1 MiB** per ConfigMap. Do not use it to hold large files, application artifacts, datasets, or as a storage system.
- A ConfigMap can be used by **multiple Pods**, but each Pod using it must declare its own reference in its Pod spec.
- Changing a ConfigMap does not mean a Deployment's Pod template has changed or that the application automatically restarts.
- `data` stores UTF-8 strings; for bytes unsuitable as text, consider `binaryData` and an appropriate consumption mechanism. Base64 is **not security encryption**.

### 1.3. Decision Flow Before Choosing an Injection Method

| Application Need | Preferred Approach | Why? |
| --- | --- | --- |
| Only need `DATABASE_HOST` or `APP_MODE` | `env` + `configMapKeyRef` | Selects exact key, controls env name |
| Many parameters like `LOG_LEVEL`, `HTTP_TIMEOUT`, `FEATURE_X` | `envFrom` | Avoids declaring each key individually |
| Application expects `application.properties`/`config.yaml` file | ConfigMap **volume** | Preserves file format and expected application path |
| Want to change files without creating a new Pod | Volume + application **reload** | Kubelet can update mounted content; env does not auto-change |
| Want clear rollout revisions and verification | ConfigMap versioning + Deployment template update | Easy to rollback/sync with GitOps |
| Passwords, tokens, private keys | **Secret**, not ConfigMap | Requires protection for sensitive information |

## 2. How to Create and Inspect a ConfigMap

### 2.1. Declarative Definition with YAML

Using the `catalog-settings` ConfigMap above, save the YAML to `catalog-settings.yaml` and only on an authorized lab cluster:

~~~bash
kubectl config current-context
kubectl get namespace demo

# Write configuration data to the API server: only do this in a lab namespace.
kubectl apply -f catalog-settings.yaml

# Read the object back, do not rely on shell memory.
kubectl -n demo get configmap catalog-settings
kubectl -n demo describe configmap catalog-settings
kubectl -n demo get configmap catalog-settings -o yaml
~~~

`kubectl describe configmap` is convenient for viewing keys and sizes, but **do not paste entire configuration contents into public tickets** if they contain internal URLs, identities, or restricted information.

### 2.2. Quick Creation from Literals

~~~bash
# Only in a lab namespace, when this name is not already managed by another source.
kubectl -n demo create configmap catalog-flags \
  --from-literal=APP_MODE=lab \
  --from-literal=LOG_LEVEL=debug
~~~

`--from-literal` is suitable for a few small values during experimentation. However, important configuration should live in **manifests/GitOps** for change history, reviews, and reproducible environments.

### 2.3. Creating from a File

If a local file `app.properties` exists:

~~~bash
kubectl -n demo create configmap catalog-file \
  --from-file=app.properties
~~~

Kubernetes uses the filename as the key with this invocation, e.g., `data["app.properties"]`. You can also set the key name explicitly:

~~~bash
kubectl -n demo create configmap catalog-file \
  --from-file=custom.properties=app.properties
~~~

The `create` commands above are **alternative examples**, not a sequence to run back-to-back with the same object name. If a ConfigMap already exists, a standard `create` command returns `AlreadyExists`; do not delete actively used configuration just to re-run an example.

### 2.4. Creating from an Env File

If you have `settings.env` like:

~~~dotenv
APP_MODE=lab
LOG_LEVEL=info
RETRY_COUNT=3
~~~

then you can use:

~~~bash
kubectl -n demo create configmap catalog-env \
  --from-env-file=settings.env
~~~

This command reads key-value pairs from the local file and creates string entries in `data`. This is **not** a mechanism that automatically updates the ConfigMap whenever the local file changes; to sync, you must re-apply configuration via the proper process.

### 2.5. Inspecting API Schema and RBAC

~~~bash
kubectl explain configmap
kubectl explain pod.spec.containers.env
kubectl explain pod.spec.containers.envFrom
kubectl explain pod.spec.volumes.configMap

# Check current permissions before creating/modifying objects.
kubectl auth can-i get configmaps --namespace demo
kubectl auth can-i create configmaps --namespace demo
kubectl auth can-i update configmaps --namespace demo
~~~

**Having permission to view ConfigMaps does not imply having permission to read Secrets.** Conversely, non-secret configuration can still be architecturally sensitive and restricted via RBAC. Kubelet and system components have mechanisms to read the data needed for Pods, distinct from the permissions of a user running `kubectl`.

## 3. Method One — `env.valueFrom.configMapKeyRef` for a Single Key

**Objective:** retrieve **a single value** from a ConfigMap and bind it to an **environment variable name** in a container.

Suppose ConfigMap `catalog-settings` contains:

~~~yaml
data:
  APP_MODE: "staging"
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
~~~

Inside `spec.containers[]` of a Pod or Pod template:

~~~yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: APP_MODE
  - name: RETRY_LIMIT
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: RETRY_COUNT
~~~

When the container is initialized, it receives:

~~~text
APP_MODE=staging
RETRY_LIMIT=3
~~~

**Reading the structure accurately:**

- `env[].name` is the environment variable name **inside the container**.
- `configMapKeyRef.name` is the **ConfigMap** name.
- `configMapKeyRef.key` is the key **inside the ConfigMap**.
- The variable name can differ from the key name, e.g., `RETRY_LIMIT` pulls from `RETRY_COUNT`.
- This configuration is **per-container** and does not automatically appear in another sidecar container in the same Pod.

### 3.1. When to Use?

Suitable when:

1. The application reads only a few specific variables.
2. You want to explicitly expose the container's configuration dependencies during code review.
3. You want to **rename a key** to an env var matching the application contract.
4. You want to allow an optional key with pre-designed default logic.

A YAML file having many keys does not mean you must load all of them; `configMapKeyRef` narrows the configuration surface passed into the process.

### 3.2. Missing Keys: `optional`

Required reference example:

~~~yaml
env:
  - name: FEATURE_COLOR
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: FEATURE_COLOR
        optional: false
~~~

If `catalog-settings` lacks key `FEATURE_COLOR`, the container may fail to start and report a configuration error, typically via `CreateContainerConfigError` or Events.

You can use:

~~~yaml
env:
  - name: FEATURE_COLOR
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: FEATURE_COLOR
        optional: true
~~~

When an optional reference is missing the ConfigMap or key per this field's semantics, the corresponding variable **may be omitted from the environment**. Do not confuse **a non-existent variable** with **an existing variable holding an empty string**. Applications must have clear defaults if optional configuration is supported.

### 3.3. Do Not Mix `value` and `valueFrom` in the Same Entry

Two separate declaration styles:

~~~yaml
# Direct constant in Pod spec:
- name: APP_MODE
  value: "lab"

# Or ConfigMap reference:
- name: APP_MODE
  valueFrom:
    configMapKeyRef:
      name: catalog-settings
      key: APP_MODE
~~~

In a single `env[]` entry, do not specify both `value` and `valueFrom` as competing sources. If you want fallback behavior when a ConfigMap is missing, use application logic or explicit manifest templating; `optional: true` does not mean automatically falling back to `value` on the same entry.

## 4. Method Two — `envFrom.configMapRef` to Load Multiple Keys

**Objective:** map multiple key-value pairs in a ConfigMap's `data` into **environment variables** more concisely.

~~~yaml
envFrom:
  - configMapRef:
      name: catalog-settings
~~~

Suppose the ConfigMap has `APP_MODE`, `LOG_LEVEL`, and `RETRY_COUNT`; the application receives those corresponding variables when the container is created.

### 4.1. How `envFrom` Differs from `env`

| Aspect | `env.valueFrom.configMapKeyRef` | `envFrom.configMapRef` |
| --- | --- | --- |
| Scope | **One key** per entry | **Multiple keys** from a ConfigMap |
| Variable name | Set by `env[].name`, can differ from key name | Typically taken from key name, optional `prefix` |
| Key control | Selects exact keys needed | Injects valid keys from `data` into environment by default |
| Optional config | `configMapKeyRef.optional` | `configMapRef.optional` |
| Risk when others add keys | Does not affect selected env list | New containers may receive additional new variables |
| Best fit | Narrow env contract, custom names | Parameter groups with clear naming conventions |

### 4.2. Using `prefix` to Avoid Name Collisions

~~~yaml
envFrom:
  - prefix: CATALOG_
    configMapRef:
      name: catalog-settings
~~~

When valid keys are `APP_MODE`, `LOG_LEVEL`, and `RETRY_COUNT`, the container receives:

~~~text
CATALOG_APP_MODE=staging
CATALOG_LOG_LEVEL=info
CATALOG_RETRY_COUNT=3
~~~

**`prefix` only changes the injected environment variable names**, without modifying the actual keys in the ConfigMap. When debugging, do not run `printenv LOG_LEVEL` and conclude `envFrom` failed if the template actually uses `CATALOG_LOG_LEVEL`.

### 4.3. Name Collisions and Precedence Order

Suppose:

~~~yaml
data:
  LOG_LEVEL: "info"
  HTTP_TIMEOUT: "5000"
~~~

Pod template:

~~~yaml
envFrom:
  - configMapRef:
      name: catalog-settings
env:
  - name: LOG_LEVEL
    value: "warn"
~~~

Inside the container, `LOG_LEVEL` is taken from the **explicit `env` entry**, which is `warn`, even though `envFrom` has key `LOG_LEVEL=info`. `HTTP_TIMEOUT` is still populated via `envFrom`.

With **multiple `envFrom` sources** containing colliding variable names, the **later** source takes precedence for colliding variables per Kubernetes semantics. Directly declared `env` entries have higher precedence than `envFrom`. Avoid relying heavily on implicit overrides: use naming conventions/prefixes and verify actual output.

### 4.4. ConfigMap Keys Invalid as Env Names

ConfigMap allows file-like keys such as `app.properties`. However, environment variables created by kubelet are subject to **naming rules/constraints depending on Kubernetes version and container environment**. For keys not accepted as env names, the behavior may be skipping the key and recording a warning Event instead of creating the variable you expected.

**Prevention:** name keys meant for `envFrom` using portable conventions such as `APP_MODE`, `LOG_LEVEL`, `HTTP_TIMEOUT_MS`; use names like `application.yaml` or `app.properties` in ConfigMaps **intended for volumes**.

In a real environment, if an env var is missing:

~~~bash
kubectl -n demo describe pod POD_NAME
kubectl -n demo get configmap catalog-settings -o yaml
kubectl -n demo get pod POD_NAME -o yaml
~~~

Verify namespace, override order, prefixes, and Events rather than looking only at key names.

### 4.5. Does One ConfigMap Shared by Multiple Containers Auto-Sync Env?

No. If a Pod has an `app` container and a `sidecar` container, each container must declare `env` or `envFrom` if it wants to receive variables from the ConfigMap. Two containers can use the **same ConfigMap**, but their actual environments are **two separate process environments**.

## 5. Method Three — Mounting a ConfigMap as a Volume

When an application expects a file such as `application.yaml` or `app.properties`, you can declare a **Pod-level volume** and mount it into each container that needs it.

Suppose ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-files
  namespace: demo
data:
  application.properties: |
    service.name=catalog
    http.timeout.ms=2500
    feature.search.enabled=true
  logging.yaml: |
    level: info
    output: stdout
~~~

Excerpt in Pod spec:

~~~yaml
containers:
  - name: app
    image: busybox:1.36
    command: ["/bin/sh", "-c"]
    args: ["cat /etc/catalog/application.properties; sleep 3600"]
    volumeMounts:
      - name: app-settings
        mountPath: /etc/catalog
        readOnly: true
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
~~~

The container sees:

~~~text
/etc/catalog/
├── application.properties
└── logging.yaml
~~~

The file contents are the corresponding string values in `data`. Mounting **does not turn ConfigMap strings into environment variables**; the application must read the files at the configured paths.

### 5.1. Distinguishing `volumes` and `volumeMounts`

- `spec.volumes[]` declares the **volume source at the Pod level**.
- `spec.containers[].volumeMounts[]` specifies **which container mounts the volume**, where it mounts, and whether it is read-only.
- Two containers in the same Pod can mount the same ConfigMap volume at two different paths.
- If a container does not mount it, it **does not automatically see** ConfigMap files just because the Pod declares `volumes`.

This separation is similar to other Kubernetes volume types like `emptyDir` or PVC, except **a ConfigMap volume is an API-managed configuration source**, not a place where applications should write runtime data.

### 5.2. `items`: Selecting Keys and Renaming Files

You do not have to mount every key. For example:

~~~yaml
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
      items:
        - key: application.properties
          path: app.properties
        - key: logging.yaml
          path: nested/logging.yaml
~~~

When mounted at `/etc/catalog`:

~~~text
/etc/catalog/app.properties
/etc/catalog/nested/logging.yaml
~~~

From this:

- `key` is the data name **in the ConfigMap**.
- `path` is the **relative path inside the mount root**.
- `items` outputs only the listed keys.
- If a listed key **does not exist** and the source is not marked optional appropriately, volume setup can fail, preventing the Pod from running.

**Do not arbitrarily use paths with `..` or absolute paths** to escape the mount root; Kubernetes validates allowed paths. Check Events when a path declaration is rejected.

### 5.3. File Permissions `defaultMode` and `mode`

~~~yaml
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
      defaultMode: 0444
      items:
        - key: application.properties
          path: app.properties
          mode: 0400
~~~

`defaultMode` sets the default file permissions, while `items[].mode` overrides permissions for an individual file. `0444` is common octal notation in Kubernetes YAML (read mode for owner/group/others); when represented in JSON, permissions must use the corresponding decimal number—do not copy an octal string expecting JSON to interpret it like YAML.

Kubernetes does not use file permissions to turn a ConfigMap into a secret store: **only non-sensitive information belongs here**. If there are UID/GID/`fsGroup` constraints, verify how the volume is mounted and the container's actual read permissions.

### 5.4. Mounting an Entire Directory Can Mask Image Files

If the image already contains:

~~~text
/etc/catalog/default.properties
/etc/catalog/schema.json
~~~

and you mount a ConfigMap volume directly at `/etc/catalog`, existing image contents at the mount path are normally **obscured** when the volume is mounted. Do not assume Kubernetes merges image files with ConfigMap files.

If you want to keep image files and add a file, you can:

1. Choose a **separate mount directory** such as `/etc/catalog/runtime-config` and configure the app to read from there.
2. Use an init container and `emptyDir` to assemble a final file set (with controlled permissions if needed).
3. Use `subPath` to mount a single file to a specific location, **accepting the update limitation** explained next.

### 5.5. `subPath`: Avoids Masking Directories, but Loses Dynamic Updates

Excerpt:

~~~yaml
volumeMounts:
  - name: app-settings
    mountPath: /etc/catalog/application.properties
    subPath: application.properties
    readOnly: true
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
~~~

Here you mount **a single file** from the ConfigMap to a specific path, avoiding masking the entire `/etc/catalog` directory. **In return, a container consuming a ConfigMap volume via `subPath` does not receive automatic ConfigMap updates like a full directory mount does.**

If you need file updates without restarting the Pod, **avoid `subPath`** for ConfigMap files expected to hot-reload. Use a dedicated directory mount and an application re-read/reload mechanism.

### 5.6. `projected` Volumes

In complex Pods, a `projected` volume can combine multiple sources (ConfigMap, Secret, Downward API, issued service account tokens). Example combining only two ConfigMaps:

~~~yaml
volumes:
  - name: combined-config
    projected:
      sources:
        - configMap:
            name: catalog-files
        - configMap:
            name: additional-files
~~~

This is an **advanced mechanism**—use only when sources genuinely exist and paths/files do not collide under projection rules. It does not make Secrets non-sensitive or make ConfigMap data inherently more secure.

## 6. Update Timing: The Crucial Difference Between Env and Volumes

This is the most important part operationally.

| When ConfigMap `data` changes | `env/configMapKeyRef` | `envFrom/configMapRef` | Full-directory ConfigMap volume | ConfigMap volume via `subPath` |
| --- | --- | --- | --- | --- |
| Does a **running** container get new values right away? | **No** | **No** | **Not immediately**; kubelet updates after a delay | **Does not auto-update** |
| Need a new container to pick up new values? | Usually **yes** | Usually **yes** | Not necessarily, if file updates and app re-reads | Usually requires recreating Pod/container |
| Does the app need reload support? | No auto-reloading env channel; app must use another channel or restart | Same | **Yes**, if you want behavior changes without restart | Do not rely on hot reload |
| Easy for scripts/12-factor env? | Yes | Yes | Only if app reads files |
| Easy for large multi-line YAML/properties? | Not optimal | Not optimal | **Yes** | Yes, but has update limitations |

### 6.1. Environment Is Formed When the Container Starts

Suppose:

~~~text
10:00 ConfigMap LOG_LEVEL=info
10:01 Container A starts → environment LOG_LEVEL=info
10:10 ConfigMap changes LOG_LEVEL=debug
10:11 Container A still running → LOG_LEVEL=info
10:20 Deployment creates new Pod → Container B receives LOG_LEVEL=debug
~~~

Kubernetes **does not directly patch the environment of an already running process** when a ConfigMap is updated. If a container in the same Pod restarts, the new container instance may read current data; however, with controller-managed deployments, the deliberate and controlled approach is to **roll out the Pod template**, and verify each new Pod picks up the expected configuration.

### 6.2. ConfigMap Files Can Update After a Delay

With standard volume mounts, kubelet watches/fetches ConfigMap data via cluster cache/watch mechanisms and syncs volumes into Pods. When a ConfigMap is edited, new file contents appear **after cache propagation and kubelet sync period latency**, not in the same millisecond.

The application still needs to:

- **Re-read the file** per request or periodically, or
- **Watch for changes appropriately** in a way compatible with Kubernetes' file update mechanism, or
- **Receive a reload signal** and reopen the file.

Some applications read config **only once at startup**. For those, even after the file on disk updates, application behavior **retains old settings** until reloaded/restarted. Some applications keep old file descriptors open; because volume updates swap file symlinks, **reopening the file path** matters.

### 6.3. Kubelet Does Not Auto-Restart Pods When a ConfigMap Changes

Editing ConfigMap `orders-env`:

~~~bash
# Observation commands, not rollout operations:
kubectl -n demo get configmap orders-env -o yaml
kubectl -n demo get deployment orders-config-demo -o yaml
~~~

does not cause `Deployment.spec.template` to change automatically. The Deployment controller normally **does not create a new ReplicaSet** just because a referenced ConfigMap changed its `data`.

To make the application pick up new env vars under Deployment management, after editing the ConfigMap you can run:

~~~bash
# ONLY on lab Deployments or workloads authorized for rollout:
kubectl -n demo rollout restart deployment/orders-config-demo
kubectl -n demo rollout status deployment/orders-config-demo
~~~

`rollout restart` updates an annotation on the Pod template so the controller creates new Pods. It does not edit the ConfigMap and does not automatically know which config version was tested; keep configuration sources/versions explicit. For StatefulSets, DaemonSets, or Jobs, update mechanics have their own specifics; do not blindly copy Deployment commands across every workload type.

### 6.4. Why Do Some Teams Use ConfigMap Versioning?

A safe deployment pattern is creating ConfigMaps **by version or content hash**:

~~~text
catalog-config-v1 → Pod template v1 references v1
catalog-config-v2 → Pod template v2 references v2
~~~

When the reference changes from v1 to v2, the **Pod template changes** and the Deployment rolls out cleanly. Tools like **Kustomize `configMapGenerator`** can generate names containing a content hash, or Helm charts can place a **checksum annotation** on the Pod template to detect ConfigMap content changes.

**There is no default "auto-swap/rollout" feature** just because you give a ConfigMap a nice name. If using GitOps/Helm/Kustomize, understand how the tool generates names/annotations and avoid editing ConfigMaps manually only to have reconciliation revert them.

### 6.5. `immutable` ConfigMaps

Kubernetes supports:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v1
  namespace: demo
immutable: true
data:
  APP_MODE: "staging"
~~~

Once marked immutable, you cannot edit `data`/`binaryData` of the **same object** through normal updates. This is useful once configuration is versioned/pinned, reducing accidental edits to data currently used by Pods. To make changes, create a **new ConfigMap with a new name/version** and update the Pod template.

**Do not delete and recreate a ConfigMap currently mounted in production Pods just to bypass immutability**. Kubelet and volume references have their own caching/lifecycle; a safer approach is a new name and a controlled rollout.

## 7. Three Injection Methods in One Pod: Relationships and Precedence

Read the diagram:

~~~text
ConfigMap app-env
  data.APP_MODE="lab"
  data.LOG_LEVEL="info"
  data.WELCOME_MESSAGE="hello"
      |
      +── configMapKeyRef(APP_MODE) → env APP_MODE=lab
      |
      +── envFrom(prefix=CFG_)      → CFG_APP_MODE=lab
      |                               CFG_LOG_LEVEL=info
      |                               CFG_WELCOME_MESSAGE=hello
      |
ConfigMap app-files
  data.app.properties="..."        → volume /etc/app/app.properties
  data.logging.yaml="..."         → volume /etc/app/logging.yaml
~~~

All three can coexist in **one container**, yet each channel has its own contract:

- **Single key:** exact env name known, receives only the needed value.
- **envFrom:** receives multiple variables, requires control over naming and precedence.
- **Volume:** reads files, capable of dynamic updates if `subPath` is not used and the app reloads.

### 7.1. Consistency Across Channels

Suppose ConfigMaps `app-env` and `app-files` are updated close together. Pod A's environment might retain the old version while the volume file is updated to the new version by kubelet. **Kubernetes does not provide atomic transactions across multiple ConfigMaps, environments, and volume files.**

For applications requiring the **same configuration revision**, you should:

1. Package parameters that must stay synchronized under a controlled configuration version.
2. Use hashed/versioned names and Pod template rollouts, or a validated reload mechanism.
3. Report Ready only after the application has loaded a **consistent configuration set**.
4. Track the config version in metrics/logs **without containing secret data**.

### 7.2. Do Not Abuse envFrom for Config Files

Passing a multi-line YAML file as an env var via `envFrom` can:

- Produce invalid environment variable key names in some Kubernetes versions/runtimes.
- Make the application hard to debug because multi-line values are passed in env.
- Cause errors when shells/scripts attempt to parse JSON/YAML from unescaped strings.
- Expose unnecessary configuration details in the environment of every process in the container.

If the application already reads an `application.yaml` file, mounting a ConfigMap volume is usually far more natural.

## 8. Complete Lab: One Deployment Reading ConfigMaps All Three Ways

This lab intentionally uses a **BusyBox container observing configuration**, not a production application. It demonstrates simultaneously:

1. `APP_MODE` taken from **a single key** of a ConfigMap.
2. `CFG_APP_MODE`, `CFG_LOG_LEVEL`, and `CFG_WELCOME_MESSAGE` injected via **prefixed envFrom**.
3. `app.properties` and `logging.yaml` appearing under `/etc/orders` from a **ConfigMap volume**.
4. When editing the ConfigMap, env vars **do not change in the old container**, while the file re-read by the app **can reflect the new version** after a delay.
5. `kubectl rollout restart` creates a new Pod to pick up the new env vars.

### 8.1. Prerequisites and Scope

- A practice cluster and authorized `demo` namespace; do not run in production/shared namespaces without approval.
- Permissions to read/create/update ConfigMaps and Deployments in that namespace.
- Nodes able to pull image `busybox:1.36` or an equivalent organization-approved image.
- Ensure no existing resources owned by others share the names `orders-env`, `orders-files`, and `orders-config-demo`.
- Do not put real passwords/tokens into the lab; values are illustrative only.

Save the entire YAML below as `orders-config-demo.yaml` on your lab machine:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-env
  namespace: demo
  labels:
    app: orders-config-demo
data:
  APP_MODE: "training"
  LOG_LEVEL: "info"
  WELCOME_MESSAGE: "Hello from ConfigMap"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-files
  namespace: demo
  labels:
    app: orders-config-demo
data:
  app.properties: |
    http.timeout.ms=3000
    feature.search.enabled=true
    report.format=plain
  logging.yaml: |
    level: info
    output: stdout
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-config-demo
  namespace: demo
  labels:
    app: orders-config-demo
spec:
  replicas: 1
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: orders-config-demo
  template:
    metadata:
      labels:
        app: orders-config-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Container started with env:"
              printf 'APP_MODE=%s\n' "$APP_MODE"
              printf 'CFG_APP_MODE=%s\n' "$CFG_APP_MODE"
              printf 'CFG_LOG_LEVEL=%s\n' "$CFG_LOG_LEVEL"
              printf 'CFG_WELCOME_MESSAGE=%s\n' "$CFG_WELCOME_MESSAGE"
              while true; do
                echo "Config file at $(date -u):"
                cat /etc/orders/app.properties
                sleep 15
              done
          envFrom:
            - prefix: CFG_
              configMapRef:
                name: orders-env
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: orders-env
                  key: APP_MODE
            - name: CONFIG_DIR
              value: "/etc/orders"
          volumeMounts:
            - name: file-config
              mountPath: /etc/orders
              readOnly: true
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -r /etc/orders/app.properties
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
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
        - name: file-config
          configMap:
            name: orders-files
            defaultMode: 0444
            items:
              - key: app.properties
                path: app.properties
              - key: logging.yaml
                path: logging.yaml
~~~

**Explanation of manifest choices:**

| Component | Meaning in Lab |
| --- | --- |
| `orders-env` | Short config data consumed via env |
| `orders-files` | Multi-line file data consumed via volume |
| `replicas: 1` | Single Pod for easy comparison before/after rollout |
| `envFrom.prefix: CFG_` | Creates `CFG_*` variables from all valid keys |
| `env.APP_MODE.configMapKeyRef` | Selects exact key `APP_MODE`, env name defined by Pod |
| `CONFIG_DIR.value` | Demonstrates a direct constant, **not** a ConfigMap |
| `volumeMounts: /etc/orders` | Loads two files from the ConfigMap volume into the container |
| `items` | Outputs only the two required file keys |
| `readinessProbe` | Verifies file readability, not business app health |
| `automountServiceAccountToken: false` | Observer container needs no Kubernetes API token |
| `runAsNonRoot`, capabilities drop | Restricts privileges for the lab |

**Limitations:** BusyBox simply prints env at startup and reads the file every 15 seconds; it is not representative of all applications. Real applications may read config once, cache data, or require dedicated reload mechanisms. Public images/tags are examples only; production requires tested images pinned by digest per process.

### 8.2. Create and Inspect Resources

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace demo

# Only if authorized and namespace demo does not exist yet:
# kubectl create namespace demo

# Apply ONLY in the verified lab namespace.
kubectl apply -f orders-config-demo.yaml

kubectl -n demo rollout status deployment/orders-config-demo --timeout=180s
kubectl -n demo get configmaps -l app=orders-config-demo
kubectl -n demo get deployment orders-config-demo
kubectl -n demo get pods -l app=orders-config-demo -o wide
~~~

Once the Pod is Ready, verify:

~~~bash
# Read injected environment of the container in the lab Pod.
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_LOG_LEVEL
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_WELCOME_MESSAGE

# Read files mounted by the volume.
kubectl -n demo exec deployment/orders-config-demo -c observer -- cat /etc/orders/app.properties
kubectl -n demo exec deployment/orders-config-demo -c observer -- cat /etc/orders/logging.yaml
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=20
~~~

Expected result (assuming initial Pod read with no changes yet):

~~~text
APP_MODE                 → training
CFG_APP_MODE             → training
CFG_LOG_LEVEL            → info
CFG_WELCOME_MESSAGE      → Hello from ConfigMap

/etc/orders/app.properties:
  http.timeout.ms=3000
  feature.search.enabled=true
  report.format=plain
~~~

If env vars are missing or the Pod is not Ready, **do not restart repeatedly before reading Events**. Check ConfigMap namespace, key names, `describe pod`, `CreateContainerConfigError`, `FailedMount`, or `ImagePullBackOff`.

### 8.3. Test Updating the File-Backed ConfigMap

Open **the lab ConfigMap** for editing:

~~~bash
kubectl -n demo edit configmap orders-files
~~~

In `data.app.properties`, change:

~~~properties
http.timeout.ms=3000
feature.search.enabled=true
report.format=plain
~~~

to:

~~~properties
http.timeout.ms=5000
feature.search.enabled=false
report.format=plain
~~~

Keep valid YAML syntax and save. Verify the updated object:

~~~bash
kubectl -n demo get configmap orders-files -o yaml
kubectl -n demo get pod -l app=orders-config-demo -o wide

# Observe file in the container, retry after kubelet syncs.
kubectl -n demo exec deployment/orders-config-demo -c observer -- cat /etc/orders/app.properties
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=30
~~~

**Expected:** after a sync delay, the directly mounted file reflects `5000` and `false`, and the BusyBox loop command begins printing the new contents. There is no `subPath` in the manifest, and the sample app **actively re-reads the file every iteration**.

If the API ConfigMap changed yet the file has not updated immediately, do not conclude the controller is broken within the first few seconds. Check kubelet sync/caching, whether the Pod mounted the right volume, and whether the app reopens the file path. **There is no instantaneous update SLA** for volume projections.

### 8.4. Test Updating the Environment-Backed ConfigMap

Next, edit only the lab ConfigMap `orders-env`:

~~~bash
kubectl -n demo edit configmap orders-env
~~~

Change:

~~~yaml
data:
  APP_MODE: "training"
  LOG_LEVEL: "info"
  WELCOME_MESSAGE: "Hello from ConfigMap"
~~~

to:

~~~yaml
data:
  APP_MODE: "updated"
  LOG_LEVEL: "debug"
  WELCOME_MESSAGE: "Hello after update"
~~~

Verify the ConfigMap on the API server:

~~~bash
kubectl -n demo get configmap orders-env -o yaml
~~~

**Before restarting the Deployment**, read the environment inside the still-running container:

~~~bash
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_LOG_LEVEL
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=25
~~~

Normally you will still see:

~~~text
APP_MODE=training
CFG_LOG_LEVEL=info
~~~

because env is a snapshot of the container **started before the ConfigMap changed**. This is expected behavior, not Kubernetes "ignoring" the ConfigMap.

### 8.5. Rollout So a New Container Loads the New Environment

~~~bash
# Only on lab Deployments authorized for updates.
kubectl -n demo rollout restart deployment/orders-config-demo
kubectl -n demo rollout status deployment/orders-config-demo --timeout=180s

# New Pod will have a different name/UID.
kubectl -n demo get pods -l app=orders-config-demo -o wide

# New container is created with env from the current ConfigMap.
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_LOG_LEVEL
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=20
~~~

Expected result:

~~~text
APP_MODE=updated
CFG_LOG_LEVEL=debug
~~~

During a RollingUpdate, old and new Pods can coexist. `kubectl exec deployment/...` picks a matching Pod, so if output seems confusing while a rollout is in progress, fetch the **actual Pod name and UID** and run `exec pod/POD_NAME` specifically. When deploying multiple replicas, it is critical to verify that **all new Pods** use configuration from the same revision.

### 8.6. Restore and Clean Up the Lab

When finished, delete only the three resources in `orders-config-demo.yaml`:

~~~bash
kubectl -n demo delete -f orders-config-demo.yaml
kubectl -n demo get deployments,configmaps -l app=orders-config-demo
~~~

**Do not delete namespace `demo`** if it contains other users' resources; do not run commands that delete all ConfigMaps/Pods across all namespaces. If the lab is managed by GitOps, clean up the **manifest source** per team procedure so automation does not recreate it.

## 9. Common Errors and Root-Cause Identification

### 9.1. Pod Reports `CreateContainerConfigError`

**Symptom:** Pod was created, but the container does not start; `kubectl get pods` shows `CreateContainerConfigError`.

Common causes:

- Wrong `env.valueFrom.configMapKeyRef.name`.
- Required `key` does not exist in ConfigMap `data`.
- ConfigMap is in a different namespace than the Pod.
- Pod template references a ConfigMap that was deleted/renamed.

Investigation steps:

~~~bash
kubectl -n demo describe pod POD_NAME
kubectl -n demo get pod POD_NAME -o yaml
kubectl -n demo get configmap orders-env -o yaml
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

No need to search application logs if the container **has never started**. First inspect Events describing which ConfigMap/key is missing.

### 9.2. Volume Reports `FailedMount`

**Symptom:** Pod stays Pending or ContainerCreating for a long time; Events show ConfigMap volume mount errors.

Checks:

- Is `spec.volumes[].configMap.name` correct?
- Does the ConfigMap exist in the **right namespace**?
- If using `items`, do the listed `key` entries exist?
- Is `path` valid, and does `mountPath` collide with or mask critical data?
- Can kubelet access the data and complete volume setup?

~~~bash
kubectl -n demo describe pod POD_NAME
kubectl -n demo get configmap orders-files -o yaml
kubectl -n demo get pod POD_NAME -o yaml
~~~

Do not rush to blame CSI/PVC: ConfigMap volumes are provisioned by Kubernetes from API data, **not a PVC needing a StorageClass**, though kubelet/node can still encounter other system errors.

### 9.3. `envFrom` Does Not Create Certain Variables

Possible reasons:

- `prefix` is used, yet you checked variable names **without the prefix**.
- Key is not accepted by the runtime/kubelet as an env name.
- Variable was overridden by an explicit `env` entry.
- A subsequent `envFrom` source overrode it.
- Pod has not been recreated after the ConfigMap changed.
- Optional ConfigMap reference is missing.

Cross-check **actual env names**, Pod template, and Events. If the image lacks a shell/`printenv`, use safe startup logging or an appropriately authorized debug tool, but **do not dump entire environments containing Secrets**.

### 9.4. File Changed, Yet Application Still Uses Old Configuration

Possible reasons:

- The application only reads the file once at startup.
- The application caches values in memory.
- The application holds an old file descriptor instead of reopening the path.
- You mounted using `subPath`, so there are no dynamic projection updates.
- Kubelet has not synced the new version yet.
- The Pod references **a different ConfigMap version**.
- A sidecar/init container copied the config to `emptyDir` at startup without re-copying.

Check **two separate layers**:

1. **Does the file inside the container currently contain the new value?** Run `kubectl exec ... -- cat PATH` if image/permissions allow.
2. **Has the application read/reloaded that value?** Check app logs/metrics/config revision endpoint.

Do not rely solely on `kubectl get configmap -o yaml` and claim the app has applied the configuration.

### 9.5. Pod Running but Not Ready After Configuration Change

An application can start normally yet fail readiness because the configuration file has an invalid schema, missing endpoints, cannot connect to dependencies, or reads the wrong port/path.

~~~bash
kubectl -n demo get pods -o wide
kubectl -n demo describe pod POD_NAME
kubectl -n demo logs POD_NAME -c CONTAINER_NAME --tail=100
kubectl -n demo logs POD_NAME -c CONTAINER_NAME --previous --tail=100
~~~

`--previous` only has data when there was a previous container run and logs have not been garbage-collected. Readiness failure **does not directly restart** a container; if `restartCount` increases, also check liveness/startup/OOM or process self-exit.

### 9.6. ConfigMap Reverted to Old Value by GitOps/Helm

If a team manages ConfigMaps via GitOps/IaC/Helm, direct `kubectl edit` changes may be reconciled back to the declared manifest. You should:

1. Find the **source of truth** and configuration owner.
2. Edit in the appropriate repository/values/template.
3. Ensure changes are reviewed/tested.
4. Observe the ConfigMap and Pod template sharing the new revision after deploy.
5. Verify the application actually receives the right configuration.

Do not keep running `kubectl edit` repeatedly when automation owns the field.

### 9.7. Troubleshooting Summary Table

| Symptom | Layer to Check First | Command / Observation Point |
| --- | --- | --- |
| `ConfigMap NotFound` | Name, namespace, resource creation order | `get configmap`, `describe pod` |
| Missing key in `configMapKeyRef` | `data`, key name, `optional` | `get cm -o yaml`, Events |
| `envFrom` missing variables | `prefix`, key name, overrides, container startup time | `get pod -o yaml`, logs/`printenv` |
| `FailedMount` | `volumes.configMap`, `items`, mount path | `describe pod` |
| File has new version but app uses old | App reload/file descriptor/cache | `exec cat`, app logs/metrics |
| File unchanged after ConfigMap edit | Kubelet sync, `subPath`, version reference | `get pod -o yaml`, `get cm -o yaml` |
| Env unchanged | Env snapshot of running container | Controlled `rollout restart` |
| ConfigMap changed but Deployment does not roll out | Pod template unchanged | `rollout history`, `get deploy -o yaml` |
| Pod crashes after config change | Parsing/config validation, missing dependency | `logs --previous`, Events, exit code |
| ConfigMap reverts to old version | GitOps/IaC/Helm reconcile | Owner/source of truth, revision |
| File permission denied | User/group, `defaultMode`, mount, policy | `describe pod`, container user/volume mode |
| Cannot read ConfigMap with kubectl | RBAC | `kubectl auth can-i get configmaps -n demo` |

## 10. Security and Operability

### 10.1. ConfigMap Is Not a Secret

| Data | ConfigMap? | Why? |
| --- | --- | --- |
| Log levels, non-sensitive feature flags | **Suitable** | Non-secret configuration |
| Timeouts and service names | Usually suitable | Depends on internal policy regarding system topology info |
| Database password | **No** | Credentials require Secret/secret manager |
| OAuth refresh token / API token | **No** | Authentication info that can be abused |
| TLS private key | **No** | Private keys must be protected |
| Public certificate / CA bundle | May be suitable | Not a private key, check trust workflow |
| Internal URL with embedded credentials | **No** | Even if keyed `URL`, it still contains secrets |

**Secrets also require RBAC, encryption at rest, and lifecycle governance**—switching `kind: ConfigMap` to `kind: Secret` alone does not achieve security.

### 10.2. Principle of Least Privilege

- Containers should receive only **the keys they need**; limit overly broad `envFrom` when a ConfigMap holds configurations for multiple components.
- Avoid mounting unnecessary Secrets/ConfigMaps into sidecars; sharing a Pod does not mean sharing all privileges/data.
- Use `readOnly: true` when mounting configuration files; ConfigMap volumes are not runtime write targets.
- Do not grant broad `list/watch configmaps` permissions to an application ServiceAccount if the application does not directly call the Kubernetes API.
- Disable mounting the ServiceAccount token when the Pod needs no Kubernetes API access via `automountServiceAccountToken: false`, if suitable for the workload.
- Restrict permission to modify production ConfigMaps via RBAC and reviews; bad configuration can cause an outage even if not secret.

### 10.3. Versioning, Rollback, and Risky Changes

A configuration change can be as dangerous as an image change:

- `LOG_LEVEL=debug` increases log volume and storage costs.
- `HTTP_TIMEOUT_MS` set too low can trigger a retry storm.
- Schema-incompatible feature flags can cause business logic errors.
- Wrong backend address configuration makes Pods NotReady or breaks connectivity.

Manage configuration like code: review, schema validation, environment scoping, rollout/canary when needed, rollback criteria, and monitoring of error rates/latency/restarts. **Rolling back a Pod template does not automatically restore a mutable ConfigMap that was edited separately**; you must restore the right ConfigMap revision or versioned reference.

### 10.4. Watch Out for Autoscaling and Restarts

When HPA scales up Pods, **new Pods** receive env vars from the current ConfigMap, while **old Pods** keep the env vars from when they were created. If a mutable ConfigMap was edited without a rollout, a Deployment can end up with **two groups of Pods using different env values** despite sharing the same image/tag.

This causes hard-to-reproduce bugs because requests hitting new Pods behave differently from old Pods. For critical configuration, use versioned ConfigMaps and explicit rollouts; monitor config revision alongside Pod UID/image on dashboards.

## 11. Case Study: Updating Timeout for a Four-Replica API

Suppose Deployment `payments-api` has four Pods. Current configuration:

~~~text
ConfigMap payments-env:
  PAYMENT_TIMEOUT_MS=1000
  RETRY_LIMIT=2

Pod template:
  envFrom: payments-env

ConfigMap payments-files:
  routing.yaml:
    preferred-region: ap-southeast-1

Pod template:
  volume: payments-files → /etc/payments/routing.yaml
~~~

The operations team wants to increase the timeout from `1000` to `3000` because upstream is slow.

### 11.1. Error-Prone Change Approach

Someone edits ConfigMap `payments-env` directly, then runs:

~~~bash
kubectl -n demo get configmap payments-env -o yaml
~~~

and sees `PAYMENT_TIMEOUT_MS=3000`. They conclude all Pods are now using the new timeout.

**This conclusion is wrong** if old Pods were initialized before the ConfigMap edit: the running processes' environments still hold `1000`. If HPA or a controller spawns additional Pods, new Pods receive `3000`, causing inconsistent configuration inside the same Deployment.

### 11.2. Correct Procedure

1. Verify GitOps/IaC owner, target namespace, and timeout/retry impact.
2. Create a new ConfigMap version or update via the approved declarative workflow.
3. Ensure the **Pod template changes** (referencing the new version or checksum annotation) so the rollout has a clear revision.
4. Monitor `rollout status`, Ready/Available Pod count, image, config revision, and startup logs.
5. Verify all new Pods loaded `PAYMENT_TIMEOUT_MS=3000`, not just the API ConfigMap.
6. Monitor p95/p99 latency, error rate, retry count, backend pressure, and whether the new timeout behaves properly.
7. Have a rollback plan covering **both Pod template and ConfigMap version**, not just Deployment undo.

### 11.3. What If `routing.yaml` Is Edited?

If the full ConfigMap directory is mounted and the app supports reload, kubelet can update the file after a delay, and the app then reloads it. However, if the app reads the file at startup or mounts it via `subPath`, updating the ConfigMap **does not immediately change routing in the app**.

**Lesson:** trace the **path of configuration** from API → container env/file → application code → actual behavior. Never use API ConfigMap state as the sole proof.

## 12. Exercises and Self-Check

### Exercise 1 — Choosing an Injection Method

A Java app reads three variables `SPRING_PROFILES_ACTIVE`, `LOG_LEVEL`, and `REQUEST_TIMEOUT_MS` from environment. You want to consume only `LOG_LEVEL`, with an env name different from the key in the ConfigMap. Which approach do you use?

**Suggested answer:** `env[].name` combined with `valueFrom.configMapKeyRef`. This selects a specific key and allows renaming the variable.

### Exercise 2 — `envFrom` with Prefix

A ConfigMap has `APP_MODE=dev` and `LOG_LEVEL=info`. Container declares:

~~~yaml
envFrom:
  - prefix: CFG_
    configMapRef:
      name: app-env
~~~

What variable names are received?

**Suggested answer:** `CFG_APP_MODE` and `CFG_LOG_LEVEL` (assuming valid keys and the ConfigMap exists in the same namespace).

### Exercise 3 — Name Collision Between `env` and `envFrom`

A ConfigMap has `LOG_LEVEL=info`. A Pod uses `envFrom` to import the ConfigMap and also declares `env: [{name: LOG_LEVEL, value: "warn"}]`. What is the usual final value?

**Suggested answer:** `warn` from the explicitly declared `env`, which takes precedence over `envFrom`. Avoid hidden overrides in complex manifests.

### Exercise 4 — Renaming a Key While Keeping Env Name

A ConfigMap has key `timeout.ms` with value `"3000"`. You want the environment to have variable `HTTP_TIMEOUT_MS`. What should you use without relying on whether `timeout.ms` is valid as an env name?

**Suggested answer:** `env.name: HTTP_TIMEOUT_MS` and `configMapKeyRef.key: timeout.ms`. `envFrom` does not allow renaming individual keys like this.

### Exercise 5 — Missing Configuration

A Pod has `configMapKeyRef.optional: false`, and the requested key does not exist. What are the common symptoms and investigation steps?

**Suggested answer:** The container may fail to start with `CreateContainerConfigError` or Events reporting the missing key. Run `kubectl describe pod` and `get configmap -o yaml` in the right namespace.

### Exercise 6 — Same ConfigMap, Two Namespaces

A Pod in namespace `production` references `configMapKeyRef.name: app-config`, but the ConfigMap only exists in namespace `staging`. Can it read it automatically?

**Suggested answer:** No. ConfigMap is namespaced; Pods resolve references within their own namespace. Provision the ConfigMap in `production` through proper management rather than trying to add an unsupported namespace field to `configMapKeyRef`.

### Exercise 7 — ConfigMap Obscuring Files

An image comes with `/etc/app/default.yaml`. After mounting a ConfigMap volume at `/etc/app`, the application no longer sees the old file. Why?

**Suggested answer:** Mounting a volume onto the same path normally **masks existing contents** at the mount path in the image. Use a separate mount directory or design a config-combining approach. If choosing `subPath` for one file, remember it **does not receive dynamic updates**.

### Exercise 8 — ConfigMap Updated, Env Stays Old

A ConfigMap changes `LOG_LEVEL` from `info` to `debug`, yet a Pod running for two hours still prints `info`. Is this a kubelet bug?

**Suggested answer:** Not necessarily. Env is a snapshot at container initialization. Use a controlled rollout to create new Pods or another application mechanism, while confirming the right ConfigMap.

### Exercise 9 — Volume File Changed, App Stays Old

File `/etc/app/config.yaml` inside the Pod has updated, yet the app still uses the old `feature=false`. Which two layers must be checked?

**Suggested answer:** Whether the file on the volume has updated, and whether the application re-reads/reloads the value. The app might only read once at startup or hold an old file descriptor.

### Exercise 10 — `subPath` and Updates

A container mounts a ConfigMap file via `subPath`. After `kubectl edit configmap`, the Pod still sees the old value. Is this behavior expected?

**Suggested answer:** Yes. ConfigMap volumes via `subPath` **do not receive dynamic updates like full-directory mounts**. Design a different mount or roll out so a new Pod fetches the config, rather than waiting for an immediate refresh.

### Exercise 11 — Immutable ConfigMap

A ConfigMap with `immutable: true` is referenced by a Deployment. What must be done to safely change `APP_MODE`?

**Suggested answer:** Create a **new ConfigMap with a new name/version**, update the Pod template to point to the new name, roll out, and verify. Do not edit `data` directly on the same immutable object or hot delete/recreate in production.

### Exercise 12 — Two Env Versions in the Same Deployment

A Deployment has three old Pods using `TIMEOUT=1000`. After editing a mutable ConfigMap, HPA creates two more Pods with `TIMEOUT=3000`. Why the difference?

**Suggested answer:** Env is loaded when a container is created; old Pods keep the old value while new Pods receive the new ConfigMap data. Use rollout/versioning to keep configuration synchronized across replicas.

### Exercise 13 — Sensitive Configuration

You need to pass a login token to a container. A colleague suggests a ConfigMap with key `API_TOKEN` because YAML is convenient. Should you use it?

**Suggested answer:** No. Tokens are secrets and require **Secret/external secret manager** along with proper RBAC/encryption policies. Never put tokens in ConfigMaps, logs, or tickets.

### Exercise 14 — ConfigMap Volumes Do Not Create PVCs

A Pod reports `FailedMount` when mounting a ConfigMap; someone suggests installing a StorageClass to fix it. Is this the right first investigation direction?

**Suggested answer:** No. A ConfigMap volume is not a PVC. First check the ConfigMap's namespace, name, keys in `items`, permissions/paths, and kubelet Events.

### Exercise 15 — GitOps-Owned Configuration

Someone runs `kubectl edit` on a production ConfigMap successfully, yet minutes later the value reverts. What could be happening?

**Suggested answer:** GitOps/Helm/IaC or other automation is reconciling back to the source of truth. Edit in the repository/values with the right owner, review, and roll out per procedure instead of continuing manual edits.

## 13. Operational Checklist and Conclusion

Before using a ConfigMap:

- [ ] Verified **cluster/context, namespace**, and access permissions.
- [ ] Configuration **contains no secrets**; Secrets/tokens/private keys are handled separately.
- [ ] Selected `env`, `envFrom`, or volume based on **how the application reads configuration**.
- [ ] `configMapKeyRef.name/key`, `configMapRef.name`, and `volumes.configMap.name` point to the exact object/key.
- [ ] If using `envFrom`, keys follow proper naming conventions and `prefix`/overrides are controlled.
- [ ] If using volumes, `mountPath`/`items`/`defaultMode` are designed to avoid masking critical image files.
- [ ] Aware that **`subPath` does not receive dynamic config updates** like full-directory mounts.
- [ ] Defaults/validation exist if `optional: true` is used.
- [ ] Resource requests/limits, probes, and least-privilege permissions are in place for safe rollouts.

When changing configuration:

- [ ] Checked GitOps/Helm/IaC ownership and review workflow.
- [ ] Known whether running containers use **env snapshots** or **file reloads**.
- [ ] If env synchronization is needed, triggered a clear rollout/version and verified all replicas.
- [ ] If using file volumes, accounted for kubelet sync delay and application reload behavior.
- [ ] Monitored **Pod UID, image/config revision**, readiness, Events, error rates, latency, and logs without secrets.
- [ ] Prepared a rollback plan for **actual configuration** along with the Pod template, not just Deployment undo.
- [ ] Cleaned up only owned lab ConfigMaps/Deployments without deleting resources in other namespaces.

### Final Comparison

| Method | Main YAML Part | Strength | Limit to Remember |
| --- | --- | --- | --- |
| **Single env key** | `env.valueFrom.configMapKeyRef` | Precise, renames env, narrow contract | Env does not auto-update in running containers |
| **Multiple env keys** | `envFrom.configMapRef` | Concise, convenient for 12-factor config | Key naming/prefix/overrides and env snapshot |
| **ConfigMap volume** | `volumes.configMap` + `volumeMounts` | Preserves file format, can be updated | App needs reload; kubelet update is not instant; `subPath` does not hot-update |

**Conclusion:** ConfigMap separates **non-sensitive configuration** from images and delivers it to Pods via channels with distinct semantics. **`configMapKeyRef` selects one key, `envFrom` loads multiple keys, and volumes create files**; the right choice depends on how the application consumes data. When operating Kubernetes by desired state, merely editing a ConfigMap is not enough to conclude the application received the new version. Verify **API object → Pod spec → container env/file → application behavior**, while safely managing rollouts, access control, Secrets, logs, Service readiness, and autoscaling.
