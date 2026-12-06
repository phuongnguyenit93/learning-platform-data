# Updating ConfigMaps and the Difference Between Environment Variables and Projected Volumes

> **Chapter:** ConfigMap  
> **Context:** In Kubernetes, ConfigMap separates **non-sensitive configuration** from container images and lets multiple Pods reference the same parameter set. However, **changing a ConfigMap on the API server does not mean all containers immediately use the new configuration**. Environment variables are set when a container initializes; ConfigMap contents mounted as a volume can be refreshed gradually by kubelet; and how the application reads configuration is an independent concern. This lesson breaks down those exact layers, along with hands-on practice and safe update strategies.

## Learning Objectives

After this lesson, you will be able to:

1. Describe `data`, `binaryData`, how a ConfigMap is referenced from a Pod, and the restriction to non-sensitive information.
2. Distinguish `env.valueFrom.configMapKeyRef`, `envFrom.configMapRef`, `configMap` volumes, and `projected` volumes with a `configMap` source.
3. Explain why **environment variables do not update directly inside a running container** when a ConfigMap changes.
4. Describe how **kubelet syncs files from a ConfigMap volume under eventual consistency**, why changes are not instantaneous, and why applications must re-read/reload to use new contents.
5. Explain the exception that **`subPath` does not receive automatic ConfigMap updates** in an existing Pod.
6. Build a Deployment that reads the same ConfigMap via environment variables, direct volume, projected volume, and `subPath`; modify configuration and verify each outcome.
7. Use `kubectl apply`, `get`, `describe`, `exec`, `logs`, `rollout restart`, and file checks to troubleshoot misconfigurations.
8. Evaluate **live reload**, **rolling restart**, **versioned/immutable ConfigMaps**, Kustomize/Helm, and GitOps strategies.
9. Design a configuration change workflow with rollback, minimal drift, Secret leak prevention, readiness checks, and application impact monitoring.

---

## 1. What Problem Does ConfigMap Solve?

Suppose a web application has environment-dependent parameters:

```text
LOG_LEVEL=info
THEME=blue
CACHE_TTL_SECONDS=30
PUBLIC_API_BASE_URL=https://api.example.invalid
```

If these values are hardcoded into the image, the same application version might have to be rebuilt for each environment. ConfigMap lets the application receive values at deployment or container initialization time while keeping the image and source code unchanged.

A simple ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: cm-live-lab
data:
  THEME: "blue"
  LOG_LEVEL: "info"
  CACHE_TTL_SECONDS: "30"
  app.properties: |
    theme=blue
    log.level=info
    cache.ttl.seconds=30
```

This is an **API object** in namespace `cm-live-lab`, with key/value pairs managed by administrators or CI/CD processes.

| Component | Role | Point to Remember |
| --- | --- | --- |
| `apiVersion: v1` | ConfigMap belongs to the core API group | Do not confuse with `apps/v1` of Deployment |
| `kind: ConfigMap` | Resource kind | Does not run code or create Pods on its own |
| `metadata.name` | Name referenced by workloads | References are normally in the same namespace |
| `metadata.namespace` | Namespace scope of the ConfigMap | Pods normally cannot directly reference ConfigMaps in another namespace via standard fields |
| `data` | **UTF-8 string** key-value pairs | `"30"` is a string, not a plain YAML integer |
| `binaryData` | Binary data represented as Base64 in the API | **Base64 is not security encryption** |
| `immutable` | Optional flag preventing edits to ConfigMap content once marked immutable | Requires creating a new version/name if content must change |

**ConfigMap is not a Secret.** Every value placed in a ConfigMap can be read by principals with appropriate `get configmaps` permission; never use it to store passwords, API keys, private keys, or tokens. Moving a value to `binaryData` or Base64 does **not** turn it into a protected secret.

### 1.1. Suitable Configuration Types

ConfigMaps typically hold:

- **Non-sensitive** feature flags, timeout thresholds, logging levels.
- Public URLs or internal Service names.
- NGINX configuration templates, application `.properties`, TOML, JSON, XML.
- Approved lists of environment names or business parameters.
- Initialization configuration shared by Pods.

Do not use ConfigMap as a store for large data, logs, artifacts, models, or continuously changing data like a database. A ConfigMap has a **size limit of roughly 1 MiB** in Kubernetes; large data should live in volumes, object storage, databases, or appropriate distribution mechanisms.

### 1.2. One ConfigMap, Multiple Consumption Methods

```mermaid
flowchart TD
    G["Git / ConfigMap manifest"] --> APPLY["kubectl apply / GitOps sync"]
    APPLY --> API["kube-apiserver stores ConfigMap"]
    API --> ENV["Pod spec: env / envFrom"]
    API --> VOL["Kubelet watches volume data"]
    ENV --> CE["Container environment at initialization"]
    VOL --> F1["Files from configMap volume"]
    VOL --> F2["Files from projected volume"]
    VOL -. "No live updates via subPath" .-> SP["Files mounted with subPath"]
    CE --> APP1["Application reads environment variables"]
    F1 --> APP2["Application reads / reloads files"]
    F2 --> APP2
```

There are **three distinct points in time** to distinguish:

1. The API server has accepted and stored the new ConfigMap.
2. Kubelet on the Pod's node has observed and updated managed volumes.
3. The application has actually re-read the file or reinitialized configuration in memory.

**Milestone 1 alone is not enough to claim the application is using the new configuration.**

---

## 2. The Three Most Important Ways to Reference a ConfigMap

### 2.1. Fetching One Key via `env.valueFrom.configMapKeyRef`

Container example:

```yaml
env:
  - name: APP_THEME
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: THEME
```

When the container is created, kubelet resolves the ConfigMap reference and sets the `APP_THEME` environment variable. In a Java app it can be read via `System.getenv("APP_THEME")`, and in shell via `$APP_THEME`.

Strengths:

- Easy to pass a single value into a process's config.
- Environment variable has its own name, independent of the source key name.
- Fits applications that only read configuration at startup.

Key limitations:

- Kubernetes **does not update the environment of a running container** when the ConfigMap changes.
- To guarantee the application receives the new value, recreate the Pod/container via deployment procedure, typically a **Deployment rolling restart**.
- Using `kubectl exec` to spawn a new process inside a **running container** does not mean kubelet recreated the container's environment from the ConfigMap.
- Environment variables are not ideal for long config files, many interrelated keys, or frequently changing settings.

### 2.2. Importing Multiple Keys via `envFrom.configMapRef`

If a ConfigMap contains:

```yaml
data:
  THEME: "blue"
  LOG_LEVEL: "info"
```

you can use:

```yaml
envFrom:
  - prefix: CFG_
    configMapRef:
      name: app-settings
```

The container will have variables such as:

```text
CFG_THEME=blue
CFG_LOG_LEVEL=info
```

`prefix` is optional and helps namespace environment variables per source. Keys must form **valid environment variable names** per Kubernetes requirements and version. For instance, `app.properties` is a valid ConfigMap key for files, yet **should not be assumed to be a valid shell environment variable name**. If a key cannot be converted into an environment variable, kubelet may skip it and emit a corresponding Event.

`envFrom` is handy for many keys, yet can expose excessive configuration to the process environment or cause name collisions across multiple sources. For critical variables, `env.valueFrom` gives clearer mapping.

**Both `envFrom` and `env.valueFrom` are environment snapshots taken at container initialization.** They do not "watch ConfigMaps" to mutate existing variables.

### 2.3. Mounting Data as Files via Volume

The same data can become files:

```yaml
volumes:
  - name: settings
    configMap:
      name: app-settings
      items:
        - key: THEME
          path: theme.txt
        - key: LOG_LEVEL
          path: log-level.txt

containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: settings
        mountPath: /etc/app-settings
        readOnly: true
```

The application reads:

```text
/etc/app-settings/theme.txt
/etc/app-settings/log-level.txt
```

When the ConfigMap is updated, contents **will normally be refreshed by kubelet after a delay** for Pods using a standard ConfigMap volume, provided the mount does not use exceptions like `subPath`.

However:

- An updated file **does not automatically refresh an application's cache**.
- If the process reads the file **once at startup**, new file contents remain unused.
- If the process holds an old file descriptor open without reopening it, it may keep reading the old version.
- Mounting a whole volume onto an existing directory can **mask** other files in the image's directory; pick a dedicated mount path.

---

## 3. How Do `configMap` Volumes and `projected` Volumes Differ?

The lesson title mentions **projected volumes**. Distinguish two closely related concepts:

1. **Volume source `configMap`:** a volume sourcing data from a single ConfigMap.
2. **Volume source `projected`:** a volume aggregating supported sources—such as ConfigMap, Secret, Downward API, and ServiceAccount tokens—placing data under paths inside a single directory.

### 3.1. Direct ConfigMap Volume

```yaml
volumes:
  - name: cm-direct
    configMap:
      name: app-settings
      items:
        - key: THEME
          path: theme.txt
```

When a container mounts this volume at `/tmp/direct`, `/tmp/direct/theme.txt` contains the string value of key `THEME`.

### 3.2. Projected Volume Pulling Data from a ConfigMap

```yaml
volumes:
  - name: cm-projected
    projected:
      sources:
        - configMap:
            name: app-settings
            items:
              - key: THEME
                path: theme.txt
              - key: LOG_LEVEL
                path: log-level.txt
```

When mounted at `/tmp/projected`, the result is:

```text
/tmp/projected/theme.txt
/tmp/projected/log-level.txt
```

Regarding update behavior for a ConfigMap source, both direct volumes and projected volumes rely on kubelet's mechanism to update mounted data. **There is no rule that "projected is always live while direct configMap is always static."** The two differ in **source composition and file layout**, not in one automatically enabling app reload while the other does not.

### 3.3. A Projected Volume Can Combine Multiple Sources

Structural example:

```yaml
volumes:
  - name: app-projection
    projected:
      sources:
        - configMap:
            name: app-settings
            items:
              - key: THEME
                path: app/theme.txt
        - downwardAPI:
            items:
              - path: pod/name
                fieldRef:
                  fieldPath: metadata.name
```

The Pod receives both configuration and Downward API metadata in a single shared file tree. Individual sources have their own update rules and limits; **do not assume every field can change** or that all sources sync at the exact same moment.

A projected volume can also include Secrets and service account tokens. **Do not use that as a reason to mix secret data into ConfigMaps.** Paths must avoid collisions; applications and admission policies may require specific permissions/formats.

### 3.4. Comparison Table

| Criterion | `env` / `envFrom` | `configMap` Volume | `projected` Volume with `configMap` |
| --- | --- | --- | --- |
| Form received by app | Environment variables | Files | Files |
| Source scope | ConfigMap key or all keys of one source | One ConfigMap per volume source | Can combine multiple source types |
| Value at container creation | Set | Files mounted | Files mounted |
| After ConfigMap changes | **Does not update variables in running containers** | Files can be updated by kubelet after a delay | Files from the ConfigMap source can also update after a delay |
| Needs app reload? | Usually needs a new Pod/container | Yes, if app caches config | Yes, if app caches config |
| `subPath` | Not applicable | `subPath` mount **does not receive automatic updates** | `subPath` mount **does not receive automatic updates** |
| Reading multiple keys | `envFrom` is easy but has naming and collision issues | `items` can select keys/paths | `sources/items` can combine multiple sources |
| Best fit | Startup-only settings, process config | Config files, reload-capable apps | Config files combining multiple sources |
| Security | Can leak via env/logs/process inspection | File/volume permissions and ServiceAccount need management | Extra care required when mixing Secrets/tokens |

---

## 4. What Exactly Happens When `kubectl apply` Updates a ConfigMap?

Suppose there is a ConfigMap:

```yaml
data:
  THEME: "blue"
```

At time `T1`, you edit the source file:

```yaml
data:
  THEME: "green"
```

and run:

```bash
kubectl apply -f configmap.yaml
```

If the API server accepts it, the live ConfigMap object holds the new value. Yet running Pods can be in different states:

```mermaid
sequenceDiagram
    participant OP as Operator / GitOps
    participant API as kube-apiserver
    participant NODE as kubelet on node
    participant FS as ConfigMap/projected volume
    participant APP as Application Process
    OP->>API: Apply THEME=green
    API-->>OP: ConfigMap configured
    Note over API,APP: Environment value in process remains blue
    API-->>NODE: Watch/cache reflects new data
    NODE->>FS: Updates files in a controlled manner
    Note over FS,APP: File on filesystem is now green
    APP->>FS: Re-read / reopen / reload
    FS-->>APP: Receives green
    Note over APP: If app reads only at startup, still uses blue in memory
```

**The line `configmap/app-settings configured` confirms an API update, not that the application is using the new configuration.**

### 4.1. Milestone 1: ConfigMap Changed on the API

Verify directly:

```bash
kubectl -n cm-live-lab get configmap app-settings -o yaml
kubectl -n cm-live-lab get configmap app-settings \
  -o jsonpath='{.data.THEME}{"\n"}'
```

If this returns `green`, the Kubernetes API holds the new value. **You cannot deduce from this** that container environment variables have changed or that files have been updated across all nodes.

### 4.2. Milestone 2: Kubelet Updates the Volume

Kubelet maintains ConfigMap/Secret/projected volumes according to sync cycles and the cluster's watch/cache mechanisms.

For running Pods with standard mounts, changes generally appear on the filesystem **after a delay**. Latency can include:

- Time for the API server to write and emit the new data event.
- Time for kubelet to receive the change via watch/cache.
- Pod/volume sync cycle.
- System load or node/network/control plane delays.
- Volume plugin characteristics and Kubernetes version.

Kubernetes documentation describes maximum latency as **kubelet sync period plus cache propagation delay**. This is neither an instantaneous update guarantee nor a fixed SLA. Specifically, never write applications that depend on every Pod seeing the new value in the exact same millisecond.

### 4.3. Milestone 3: Does the Application Actually Use the New File?

Applications come in several patterns:

| How the App Reads | When Volume File Changes |
| --- | --- |
| Reads and parses once at startup | **Does not** automatically use the new value |
| Reads file fresh per request/task | Can see new data on subsequent reads |
| Actively polls periodically and reloads | Uses new value after cycle and successful validation |
| Watches directory/file changes and reloads | Can use new value, but must handle symlinks/inodes and events properly |
| Receives signal/API to reload | Needs a component to send the signal or call reload at the right time |
| Keeps old file descriptor open long-term | Can keep reading the old inode even after the path points to the new version |

**Updating data on the filesystem and reloading configuration inside the process are two independent conditions.** Kubernetes does not invoke a Java `reloadConfig()` method or restart NGINX automatically just because a ConfigMap volume changed.

### 4.4. With Multiple Pods, Do All See the New Version Together?

Not necessarily right away. Kubelets on different nodes have independent cycles and caches; Pod A may already see `green` while Pod B still reads `blue`.

If a configuration change is **incompatible between two versions** or requires all Pods to switch together, design a release workflow with **version pinning, rolling rollout, backward compatibility checks**, or an application with explicit synchronized config switching. ConfigMap volumes do not provide cluster-wide simultaneous atomic updates.

---

## 5. Important Exception: Mounting with `subPath` Does Not Live-Update

Some applications require mounting **a single file** into a directory that already holds many image files. Kubernetes supports `volumeMounts[].subPath`.

Example:

```yaml
volumeMounts:
  - name: cm-direct
    mountPath: /etc/myapp/settings.yaml
    subPath: settings.yaml
    readOnly: true
```

This helps by replacing only a single target file. However, for ConfigMap volumes, mounting via `subPath` carries a well-known limitation:

> **A container consuming a ConfigMap as a volume via `subPath` will not receive automatic ConfigMap updates in the existing Pod.**

Why? In typical implementations, a `subPath` mount binds to the path/inode resolved at mount time, without following symlink swaps used when mounting an entire ConfigMap volume.

### 5.1. Real-World Scenario

At Pod creation:

```text
ConfigMap THEME = blue
/opt/settings/theme.txt (subPath) = blue
```

After apply:

```text
ConfigMap THEME = green
Standard ConfigMap volume = green (after delay)
SubPath file in old Pod   = blue
```

Even if the application **reopens `/opt/settings/theme.txt` every second** via `subPath`, it will continue receiving the old value. The guaranteed way for `subPath` to receive new content is **replacing the Pod** to remount data from the new configuration.

### 5.2. When to Avoid subPath?

Avoid it if the requirement is "edit ConfigMap and running app picks up the new file config." Alternatives:

1. Mount the **entire ConfigMap directory** at a dedicated path like `/etc/app-config` and point the application there.
2. If the app requires the file at a specific location, use a **controlled** copy-to-writable-volume and reload mechanism; note that the copy does not auto-update when the source changes.
3. Create a versioned ConfigMap and deploy a new Pod template with the target mount path.
4. Use `subPath` if the configuration is **startup-only** and the team chooses rolling restarts on changes.

**Do not try to work around the `subPath` limitation by waiting longer.** It is a property of the mount type, not a normal sync delay.

---

## 6. Hands-On Lab: One Deployment Reading a ConfigMap Four Ways

This lab intentionally puts **four ways to read the same data** into one container to make the differences visible:

1. `envFrom` creates variable `CFG_THEME`.
2. `env.valueFrom.configMapKeyRef` creates variable `ENV_REVISION`.
3. `configMap` volume creates file `/tmp/cm-direct/theme.txt`.
4. `projected` volume creates file `/tmp/cm-projected/theme.txt`.
5. `subPath` on the `configMap` volume creates file `/tmp/subpath-theme.txt`.

When `THEME` and `REVISION` are updated, environment variables and `subPath` in the old Pod **do not auto-change**; the two file paths from standard volumes update after a delay.

> **Safety:** Run only in a test cluster where you have permission to create Namespaces, ConfigMaps, and Deployments. Do not put real Secrets in examples. Ensure nobody else uses namespace `cm-live-lab` before creating or cleaning up.

### 6.1. Verify kubeconfig, Cluster, and Permissions

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create configmaps -n cm-live-lab
kubectl auth can-i create deployments.apps -n cm-live-lab
kubectl auth can-i get pods -n cm-live-lab
```

`kubectl auth can-i` checks RBAC authorization; it does **not** guarantee admission, quota, image pulls, and container runtime will succeed.

Create a dedicated Namespace:

```bash
kubectl create namespace cm-live-lab
kubectl get namespace cm-live-lab
```

If the namespace already exists and ownership is unclear, **do not overwrite and do not delete it**. Use another assigned lab namespace and update the name consistently across all manifests/commands.

### 6.2. Create the Manifest `cm-live-demo.yaml`

Save the following file containing both the ConfigMap and Deployment:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: cm-live-lab
  labels:
    purpose: configmap-update-training
data:
  THEME: "blue"
  LOG_LEVEL: "info"
  REVISION: "v1"
  app.properties: |
    theme=blue
    log.level=info
    revision=v1
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cm-observer
  namespace: cm-live-lab
  labels:
    app: cm-observer
spec:
  replicas: 1
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: cm-observer
  template:
    metadata:
      labels:
        app: cm-observer
    spec:
      terminationGracePeriodSeconds: 15
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-ec"]
          args:
            - |
              echo "ConfigMap observer started"
              while true; do
                printf '\ntime=%s\n' "$(date -u +%H:%M:%S)"
                printf 'env_from_CFG_THEME=%s\n' "${CFG_THEME:-missing}"
                printf 'env_keyref_ENV_REVISION=%s\n' "${ENV_REVISION:-missing}"

                printf 'direct_volume_theme='
                cat /tmp/cm-direct/theme.txt || true

                printf 'projected_volume_theme='
                cat /tmp/cm-projected/theme.txt || true

                printf 'subpath_mount_theme='
                cat /tmp/subpath-theme.txt || true

                sleep 10
              done
          envFrom:
            - prefix: CFG_
              configMapRef:
                name: app-settings
          env:
            - name: ENV_REVISION
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: REVISION
          volumeMounts:
            - name: cm-direct
              mountPath: /tmp/cm-direct
              readOnly: true
            - name: cm-projected
              mountPath: /tmp/cm-projected
              readOnly: true
            - name: cm-direct
              mountPath: /tmp/subpath-theme.txt
              subPath: theme.txt
              readOnly: true
          resources:
            requests:
              cpu: 20m
              memory: 24Mi
            limits:
              cpu: 100m
              memory: 64Mi
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -s /tmp/cm-projected/theme.txt"]
            periodSeconds: 5
            timeoutSeconds: 2
      volumes:
        - name: cm-direct
          configMap:
            name: app-settings
            items:
              - key: THEME
                path: theme.txt
              - key: LOG_LEVEL
                path: log-level.txt
        - name: cm-projected
          projected:
            sources:
              - configMap:
                  name: app-settings
                  items:
                    - key: THEME
                      path: theme.txt
                    - key: LOG_LEVEL
                      path: log-level.txt
```

### 6.3. Why Does This Manifest Fit the Experiment?

| Component | Data | Read Path |
| --- | --- | --- |
| `envFrom`, prefix `CFG_` | `THEME` | `${CFG_THEME}` |
| `env.valueFrom` | `REVISION` | `${ENV_REVISION}` |
| `volumes.cm-direct` | `THEME` | `/tmp/cm-direct/theme.txt` |
| `volumes.cm-projected` | `THEME` | `/tmp/cm-projected/theme.txt` |
| `cm-direct` with `subPath` | `THEME` | `/tmp/subpath-theme.txt` |

- Same Pod and same process eliminate replica-to-replica confusion.
- The shell loop **re-reads files every 10 seconds**, so once kubelet updates the volumes, logs reflect new data without needing complex framework logic.
- Environment variables are printed each iteration, clearly showing values **do not change** when the live ConfigMap changes.
- `subPath` is printed each iteration yet its content remains fixed in the existing Pod.
- Readiness only checks for the existence of the projected file, appropriate for the lab. It **does not prove the application always uses new configuration**; production requires business-meaningful readiness checks.

**Note on BusyBox and shell:** Image `busybox:1.36` typically includes `sh`, `cat`, `date`, `sleep`, suitable for illustration. If the cluster has policies prohibiting running as root, requires a different registry, or has special filesystem rules, substitute an organization-approved lab image. Never disable Pod Security/RBAC just to run an example.

### 6.4. Verify Before Applying

```bash
kubectl apply --dry-run=client -f cm-live-demo.yaml
kubectl apply --dry-run=server -f cm-live-demo.yaml
```

Because the Namespace was created earlier, server-side dry-run can validate namespaced resources on the API server. If webhooks/admission are used, server dry-run can reject policy-violating objects. Dry-run does **not** actually run Pods.

Apply:

```bash
kubectl apply -f cm-live-demo.yaml

kubectl -n cm-live-lab rollout status \
  deployment/cm-observer --timeout=180s

kubectl -n cm-live-lab get configmaps,deployments,pods -o wide
```

Output will look similar to:

```text
configmap/app-settings created
deployment.apps/cm-observer created
```

If `rollout status` fails, inspect Pod Events and logs; `created/configured` messages only reflect API updates.

### 6.5. Inspect Initial Values

View logs:

```bash
kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=40 --timestamps
```

Expected:

```text
time=10:20:00
env_from_CFG_THEME=blue
env_keyref_ENV_REVISION=v1
direct_volume_theme=blue
projected_volume_theme=blue
subpath_mount_theme=blue
```

Timestamps are illustrative only. All four channels representing `THEME` start as `blue` because the Pod was created before the live ConfigMap changed.

Read directly:

```bash
kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  sh -c 'printf "env=%s\n" "$CFG_THEME"; cat /tmp/cm-direct/theme.txt; cat /tmp/cm-projected/theme.txt; cat /tmp/subpath-theme.txt'
```

This command inspects data inside the container. If a file does not exist, inspect `items`, key names, `volumeMounts`, and Pod Events before making bulk configuration changes.

---

## 7. Update ConfigMap and Verify Each Update Mechanism

### 7.1. Edit Only the Source File

In the **ConfigMap section** of `cm-live-demo.yaml`, change:

```diff
 data:
-  THEME: "blue"
-  LOG_LEVEL: "info"
-  REVISION: "v1"
+  THEME: "green"
+  LOG_LEVEL: "debug"
+  REVISION: "v2"
   app.properties: |
-    theme=blue
-    log.level=info
-    revision=v1
+    theme=green
+    log.level=debug
+    revision=v2
```

The snippet above only illustrates the diff; to apply, edit the full YAML content. **Do not modify the Pod template or Deployment spec** at this step, ensuring we only test the effect of updating the ConfigMap.

### 7.2. Apply and Inspect API Response

```bash
kubectl diff -f cm-live-demo.yaml
kubectl apply -f cm-live-demo.yaml
```

Typical output:

```text
configmap/app-settings configured
deployment.apps/cm-observer unchanged
```

That `deployment.apps/cm-observer unchanged` line clearly shows **the Deployment Pod template did not change** simply because the ConfigMap object it references received new data.

Verify the API:

```bash
kubectl -n cm-live-lab get configmap app-settings \
  -o jsonpath='{.data.THEME}{" "}{.data.REVISION}{"\n"}'
```

Expected:

```text
green v2
```

### 7.3. Follow Logs in the Unreplaced Pod

```bash
kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=40 --follow
```

After kubelet refreshes the volumes, expected:

```text
env_from_CFG_THEME=blue
env_keyref_ENV_REVISION=v1
direct_volume_theme=green
projected_volume_theme=green
subpath_mount_theme=blue
```

**It is not guaranteed to appear after a single `sleep 10` cycle.** You may need to wait across multiple sync intervals. If values have not changed, re-check the API, ConfigMap name, mount, file, kubelet status, and observation duration before concluding there is an error.

### 7.4. The Most Important Summary Table of This Lesson

| Read Location | Before Apply | After ConfigMap Update, Old Pod Still Running | After Recreating Pod |
| --- | --- | --- | --- |
| ConfigMap API `THEME` | `blue` | `green` | `green` |
| `CFG_THEME` from `envFrom` | `blue` | **`blue`** | `green` |
| `ENV_REVISION` from `configMapKeyRef` | `v1` | **`v1`** | `v2` |
| `/tmp/cm-direct/theme.txt` | `blue` | `green` **after delay** | `green` |
| `/tmp/cm-projected/theme.txt` | `blue` | `green` **after delay** | `green` |
| `/tmp/subpath-theme.txt` | `blue` | **`blue`** | `green` |
| Process configuration in memory | App-dependent | Depends on app reload; **does not auto-change** | Re-read on app startup |

This table assumes the ConfigMap still exists, kubelet is healthy, mounts match the manifest, and the new Pod is created from a template referencing the same ConfigMap name.

**Point to remember:** "Projected volume changed files" does not mean "application is using new settings." For an application that loads `.properties` only once at startup, business behavior will still be `blue`.

### 7.5. Inspecting Volume Symlinks to Understand the Mechanism

On many Linux clusters, kubelet writes data into versioned directories and swaps symlinks to deliver a new set of files to ConfigMap/projected mounts.

You can observe this:

```bash
kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  ls -la /tmp/cm-direct

kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  ls -la /tmp/cm-projected
```

Output may look like:

```text
..data -> ..2026_...
theme.txt -> ..data/theme.txt
log-level.txt -> ..data/log-level.txt
```

This **illustrates a common implementation mechanism**, not an API contract where applications should rely on internal symlink names. Reading file contents via the configured path is the proper usage.

---

## 8. Restarting the Deployment So All Mechanisms Receive the New Configuration

To force creation of a **new Pod** with resolved environments, run:

```bash
kubectl -n cm-live-lab rollout restart deployment/cm-observer
kubectl -n cm-live-lab rollout status \
  deployment/cm-observer --timeout=180s
```

Then:

```bash
kubectl -n cm-live-lab get pods -l app=cm-observer -o wide

kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=30 --timestamps
```

Expected:

```text
env_from_CFG_THEME=green
env_keyref_ENV_REVISION=v2
direct_volume_theme=green
projected_volume_theme=green
subpath_mount_theme=green
```

### 8.1. Why Does Restart Work?

`kubectl rollout restart` updates an annotation in the Deployment's **Pod template**, causing the controller to create a new ReplicaSet/revision and replace Pods according to the rollout strategy. The new Pod initializes while the ConfigMap API already holds the new data:

- Kubelet creates a new container and resolves env references.
- ConfigMap/projected volumes are mounted into the new Pod with corresponding data.
- `subPath` is remounted at Pod creation time.
- The application process runs its configuration-loading step again.

`rollout restart` **does not modify the ConfigMap**; it modifies the Pod template to request Pod recreation.

### 8.2. Do Not Merely Kill a Container or Process Inside the Pod

If a process restarts itself yet the container/Pod is not recreated, do not assume the new environment has been resolved. When consistency with a new ConfigMap version is required, **rolling Pod replacement** is a far more verifiable workflow than an ad-hoc container restart.

### 8.3. Direct Restarts Can Introduce Drift

In GitOps systems, `kubectl rollout restart` is an imperative operation mutating the live Pod template. The sync tool may see the annotation differ from the source and act per its own policy.

A standard production release workflow might be:

- Commit the ConfigMap change to Git.
- Commit a version/hash update into the Pod template to trigger rollout.
- Or use a Kustomize/Helm/GitOps workflow generating versioned manifests.
- Monitor diff, rollout status, and application smoke tests.
- Record the configuration version running in each Pod.

**Do not rely on an unrecorded manual command** when the organization requires reproducible and auditable deployments.

### 8.4. Multi-Replica Considerations

If a Deployment has three Pods, a rolling restart shifts Pods from old to new configuration **in batches**. During that window, two configuration versions can serve requests concurrently.

This is usually acceptable if settings are backward-compatible, yet carries risks for:

- Feature flags changing schemas or protocols.
- Authentication parameters or endpoint names becoming incompatible.
- Database/queue write configurations altering semantics.
- Configurations affecting data readability between old and new Pods.

Design a **transition phase** instead of assuming all Pods switch simultaneously.

---

## 9. Why Might an App Not Use a New File Even After the Volume Updates?

### 9.1. The Application Reads Configuration Only at Startup

A very common pattern:

```text
Process startup
   ↓
read /etc/app-config/app.properties
   ↓
parse into Configuration object in memory
   ↓
serve requests using that object
```

Later the file changes, yet `Configuration` in memory keeps the old values. This is **application behavior**, not a ConfigMap projection bug.

How to handle:

1. **Rolling restart Pods** when configuration changes.
2. Use a reload mechanism supported by the framework.
3. Write a lightweight watcher/poller checking version/mtime/content and re-parsing.
4. If atomic switching is needed, parse new config into a new object, validate, and swap the runtime reference only after success.

### 9.2. Watching an Old Inode Can Miss Updates

In common ConfigMap volume implementations, kubelet writes files into a versioned directory and **swaps a symlink** pointing to the new file set. If an application registers `inotify`/filesystem watchers directly on the **old file's inode**, received events may not resemble an "append to the same file" operation.

Therefore:

- Watch the **mount directory** or track path/version changes, not just a single file inode.
- Reopen the file from its path when an update is detected.
- Handle events such as delete/move/recreate according to filesystem behavior.
- Include periodic polling fallback in case the watcher misses events.
- Debounce and validate configuration before reloading to avoid unnecessary repeated reloads.

Never write application logic depending on `..2026_...` directory names created by kubelet; that is an internal implementation detail.

### 9.3. An Old File Descriptor Can Keep Reading Old Data

A process opens `/etc/app-config/settings.yaml` and keeps the file descriptor, then kubelet flips the symlink to a new file:

```text
Open FD → old inode file
Path /etc/app-config/settings.yaml → new inode file
```

If the application does not reopen the path, subsequent reads from the old FD continue seeing old contents. In Java, close/reopen streams or use lifecycle-aware reload APIs.

This explains why "`cat` from shell already shows the new value yet the app still uses the old one."

### 9.4. Reloading Must Handle Parse Errors

If a ConfigMap is updated with invalid content, for example:

```properties
cache.ttl.seconds=not-a-number
```

a properly designed reloading application should:

- Read the new content.
- Validate schema/ranges.
- Reject applying if invalid.
- Retain the currently running valid configuration, log the error, and alert.
- Emit a metric/config version so operations knows state has diverged from the source.

Do not put the process into a broken state just because an optional key is malformed, unless failing closed is an intentional security/consistency requirement.

**Distinguish clearly:** Kubernetes successfully updated the file, yet the application **deliberately rejected** the new config due to validation failure. In that case, restoring the source ConfigMap or fixing the file is the right action.

---

## 10. When Changing Multiple Keys, Consistency Matters

A ConfigMap can hold multiple interrelated keys:

```yaml
data:
  API_HOST: "api-v2"
  API_PORT: "8080"
  API_PROTOCOL: "https"
```

Suppose `API_HOST`, `API_PORT`, and `API_PROTOCOL` must form a valid group. If an application reads three separate files right as kubelet switches versions, consider read consistency, especially if the app opens each path at different times.

### 10.1. Atomic Writer Does Not Mean "Cluster-Wide Transaction"

The volume update mechanism is typically designed to swap a directory tree via symlink, reducing the risk of seeing half-written files. However:

- It does not guarantee Pods on different nodes update at the same time.
- It does not synchronize with DB migrations or Service endpoints.
- It does not guarantee an application reading multiple files across separate opens sees the same version if an update occurs between reads.
- It does not guarantee multiple ConfigMap sources or multiple volumes on the same Pod update as a single cross-source transaction.

### 10.2. Single Versioned Configuration File Pattern

Instead of splitting 10 related keys into 10 files, you can use one file holding the entire config:

```yaml
data:
  settings.yaml: |
    version: "2026-11-config-v2"
    api:
      host: api-v2
      port: 8080
      protocol: https
    cache:
      ttlSeconds: 30
```

The application:

1. Reads one complete file.
2. Parses the whole into a temporary configuration object.
3. Validates cross-field relationships.
4. Swaps runtime config only when valid.
5. Logs/records metrics for the applied version.

Even with a single file, still define reload failure handling and rollback procedures.

### 10.3. Do Not Synchronize Pods by "Waiting 30 Seconds"

For systems requiring cross-replica consistency, use:

- Versioned ConfigMaps and rolling rollouts/Pod recreation.
- Endpoint readiness tied to config version or appropriate connection conditions.
- Transition periods supporting v1/v2 concurrently in the protocol.
- Dedicated feature-flag services with proper distribution/versioning semantics when changes truly require real-time control.
- Tracking actual version per Pod before moving to the next phase.

Never treat sleeping a fixed duration after `apply` as a reliable synchronization mechanism.

---

## 11. `immutable: true` and Versioned ConfigMaps

A ConfigMap can specify:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-v1
  namespace: cm-live-lab
immutable: true
data:
  THEME: "blue"
```

Once a ConfigMap is marked immutable, its `data` or `binaryData` cannot be updated on that object. Depending on API rules and operations, changing values requires creating a **new ConfigMap** (typically with a different version name) and updating references in the Pod template.

### 11.1. Why Use Immutable?

- Prevents mutating ConfigMap contents used by an already tested release.
- Makes it clear which config a Pod template references.
- Can reduce watch load on the API server at large scale under Kubernetes mechanics.
- Supports clear artifact/version-based rollbacks when old ConfigMaps are retained.

### 11.2. Versioned ConfigMap Workflow

```text
ConfigMap app-settings-v1 (THEME=blue)
   ↓
Deployment template references app-settings-v1
   ↓
Pods run version v1

Create ConfigMap app-settings-v2 (THEME=green)
   ↓
Update Deployment template to reference app-settings-v2
   ↓
Rolling update creates new Pods
   ↓
Verify version v2 on new Pods
```

**Note:** Do not immediately delete `app-settings-v1` as soon as the first Pod comes up on v2; old Pods during rolling updates or rollbacks may still need it.

### 11.3. Why Not Delete and Recreate the Same Name in Production?

With immutable ConfigMaps, some people try deleting the old object and creating a new object **with the same name**. That approach is dangerous because:

- Existing Pods may retain old mounts and not automatically pick up new content.
- New Pods created during the gap when the ConfigMap does not exist can fail.
- Race conditions occur between deletion, controller reconciliation, and Pod scheduling.
- It becomes hard to audit which version belonged to which deployment.
- If GitOps syncs the old object back, you can trigger a conflicting operation loop.

Using **version/digest-based names**, updating Pod templates via PRs, and performing controlled cleanup once no consumers remain is usually much safer.

---

## 12. Kustomize, Helm, and Triggering Rollouts from Source Config

### 12.1. Problem: Editing a ConfigMap Does Not Auto-Change Pod Template

If a Deployment keeps referencing `app-settings`, and you only update `data.THEME`, the Deployment controller sees no change in `spec.template`. Therefore it **does not automatically create a new revision** just because the live ConfigMap changed.

To trigger rollouts on config changes, the deployment workflow can embed the config version/hash into the Pod template.

### 12.2. Kustomize `configMapGenerator`

Kustomize can generate ConfigMaps from literals/files, typically with a **hash suffix** in the name, and update appropriately declared references in the built manifests.

Illustrative directory layout:

```text
k8s/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
    app.properties
```

`kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
configMapGenerator:
  - name: app-settings
    files:
      - app.properties
```

Run:

```bash
kubectl kustomize ./k8s/base
kubectl apply -k ./k8s/base
```

When `app.properties` changes, the generated ConfigMap name **changes based on the content hash**. If the Deployment references the ConfigMap in a way Kustomize recognizes and rewrites, the Pod template also updates its referenced ConfigMap name → triggering a rollout. Always **inspect rendered manifests** to verify actual output.

**Do not equate `kubectl apply -f` with Kustomize generator:** `apply -f` on a fixed-name ConfigMap does not generate hash suffixes or rewrite Pod templates.

### 12.3. Helm Checksum Annotation

A Helm chart can place a checksum of the ConfigMap into a Pod template annotation, per the chart's template definition:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<hash-generated-from-config-template>"
```

This is a **conceptual illustration**, not a standalone runnable Helm template. When configuration changes, the checksum changes → Pod template changes → Deployment rolling update. In real charts, the checksum must be computed from rendered contents using proper Helm template helpers.

If your organization uses Helm or GitOps, follow the official release workflow rather than editing a live ConfigMap and hoping the chart detects the upgrade intent.

### 12.4. Is a Version Label/Annotation a Solution?

Example:

```yaml
spec:
  template:
    metadata:
      annotations:
        config.example.invalid/revision: "2026-11-29-v2"
```

When the Pod template annotation changes, the Deployment creates a new revision. However, this approach **only works if the team remembers to update the version whenever config changes**. A manual version is easily forgotten, leaving Pods unreplaced unexpectedly.

When using a ConfigMap generator, digests/checksums should derive from **reviewed** sources rather than depending on a live value editable outside the pipeline.

### 12.5. Cleaning Up Old ConfigMaps

Standard `kubectl apply` **does not automatically delete all old ConfigMaps** when a generator produces new names. Without pruning/garbage collection managed by a tool, old ConfigMaps can accumulate indefinitely.

Before deleting an old ConfigMap:

1. Find any workloads/Pods referencing it.
2. Check rollout and rollback policies.
3. Confirm no Pods still need it during recreation.
4. Ensure release history and recovery needs are preserved.
5. Delete via an approved workflow, never bulk-deleting by guessed names.

---

## 13. Application-Specific Scenarios

### 13.1. Java/Spring Boot Reading Environment

Java application example:

```java
String theme = System.getenv("CFG_THEME");
System.out.println("Selected theme: " + theme);
```

This value comes from the process environment. When the ConfigMap updates `THEME`, the environment inside the JVM **does not change**. Calling `System.getenv` repeatedly does not turn it into a ConfigMap watch client.

Framework property bindings can be initialized/cached separately; dynamic updates require intentional refresh mechanisms or creating new Pods. Do not assume every Spring Boot version auto-reloads env vars or ConfigMap files.

### 13.2. Java Reading Config Files Each Time

Conceptual example:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("/etc/app-config/theme.txt");
String theme = Files.readString(path).trim();
```

When calling `Files.readString` again after kubelet updates a standard mount, the program **can** observe the new value. There is no SLA on appearance timing; handle `IOException`, transiently unavailable files, or invalid data per application contract.

Avoid re-reading files on every request if configuration is large or performance-sensitive; consider background refresh with snapshotting and validation.

### 13.3. NGINX Using a Config File

If NGINX reads its config file from a ConfigMap volume, updating the file on the mount **does not automatically tell NGINX to re-read config and reload workers**.

You may need:

- A valid reload signal or reload command supported by NGINX.
- An approved controller/reloader watching for changes.
- A rolling restart when adopting a new config version.

Do not build a privileged sidecar just to send signals if the image/Pod Security prohibits it; evaluate architecture and risk instead of blindly copying patterns.

### 13.4. JVM Holding an Old Config File Descriptor

A Java library reading `.properties` at app startup may retain the object in memory. When the ConfigMap file changes, that library has no idea. If using `WatchService`, understand symlink/mount mechanics, handle potentially missed events, and reload safely.

Best practice is placing a **configuration management component** responsible for reading, validating, versioning, and atomically publishing snapshots to the application.

### 13.5. Backward-Incompatible Config Changes

Suppose ConfigMap v1 has:

```text
PAYMENT_PROTOCOL=v1
```

and v2 has:

```text
PAYMENT_PROTOCOL=v2
```

If Pod A uses env v1 while Pod B already reloaded file v2, clients may receive inconsistent responses depending on which backend serves them. The solution is not waiting for faster kubelet sync, but **ensuring protocol compatibility across transitions, staged rollouts, and SLO monitoring**.

---

## 14. `optional`, Missing Keys, and Mount Issues

### 14.1. Required Key References

Example:

```yaml
env:
  - name: APP_THEME
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: THEME
```

If a required ConfigMap/key does not exist when kubelet creates the container, the Pod can enter a container configuration error state such as `CreateContainerConfigError` until the reference is satisfied.

Similarly, with ConfigMap volumes, a missing ConfigMap or key selected in `items` can cause volume setup to fail and keep the container from starting. Read **Pod Events** to identify the exact key, name, and namespace.

### 14.2. `optional: true` Must Be Used Intentionally

You can mark references optional:

```yaml
env:
  - name: APP_THEME
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: THEME
        optional: true
```

or:

```yaml
volumes:
  - name: optional-settings
    configMap:
      name: app-settings
      optional: true
```

`optional` prevents certain missing sources from blocking initialization per each source's semantics. However:

- The application must have sensible defaults when variables/files are absent.
- Never mark configuration **required for security** as optional.
- Do not assume `optional` always creates empty-valued entries; handle absent variables/files properly.
- In a running Pod with a standard mount, a ConfigMap created later may appear after sync; for env in a running container, new variables are **not** added automatically.

### 14.3. What If a File Is Removed from the ConfigMap?

If key `THEME` is removed from `data`:

- Running containers retain the environment created earlier.
- Standard volume mounts can reflect the missing file after kubelet sync.
- An app opening `/tmp/cm-direct/theme.txt` may hit `No such file or directory`.
- New Pods with a required reference to the old key can fail initialization.
- With `subPath` mounts, running Pods do not automatically update for key deletion.

Therefore, **deleting a key** is a potentially breaking change to the configuration API contract; inventory consumers before deploying.

### 14.4. Key Names and File Paths

A ConfigMap can hold key `app.properties`, yet using `items` you can place the file under another name:

```yaml
items:
  - key: app.properties
    path: config/app.properties
```

When mounted at `/etc/myapp`, the path in the container becomes `/etc/myapp/config/app.properties`, subject to API server path rules.

Never use `../` or absolute paths in `path`: Kubernetes validation enforces constraints to prevent escaping the volume root.

---

## 15. Monitoring and Verifying Configuration Version Across All Pods

### 15.1. Do Not Inspect Only the ConfigMap API

To declare a config change successful, evidence may be needed across layers:

| Layer | Verification Check |
| --- | --- |
| Git / manifests | Commit containing reviewed configuration |
| API server | Correct `data`, `resourceVersion`, `immutable` |
| Pod template | Updated referenced name/version/hash if rollout is needed |
| Kubelet volume | Standard mount file updated or new Pod mounted new version |
| Environment | New Pod received variables from new ConfigMap |
| Application runtime | Endpoint/log/metric showing **actual version in use** |
| Readiness/SLO | App serves requests and error rate does not spike |
| Rollback | Can revert to old config and verify data/behavior |

ConfigMap `resourceVersion` is metadata for concurrency/watch, **not a business version safely comparable across arbitrary resources**. To measure application config version, add a **pipeline-generated revision/digest**.

### 15.2. Pod Annotations Can Record Config Revision

Example:

```yaml
spec:
  template:
    metadata:
      annotations:
        config.example.invalid/revision: "v2"
```

When a new Pod is created from template v2, you can inspect the annotation. However, an annotation is only evidence of **deployment intent**, not proof the app parsed and applied the right contents. Combine it with an endpoint or `loaded_config_revision` metric.

### 15.3. Pattern for App Reporting Loaded Configuration

Internal endpoint example:

```json
{
  "loadedConfigRevision": "v2",
  "loadedAt": "2026-11-29T09:00:00Z",
  "reloadStatus": "success"
}
```

This is only a **custom response example**, not a built-in Kubernetes API. In production, ensure the endpoint never exposes Secrets, tokens, passwords, or entire sensitive configurations.

If a rollout has multiple Pods, verify **every replica** or aggregate metrics labeled by Pod/version, rather than calling a Service once.

---

## 16. Symptom-Based Troubleshooting

### 16.1. Quick Diagnostic Command Set

```bash
# Target, ConfigMap, and Deployment
kubectl config current-context

kubectl -n cm-live-lab get configmap app-settings -o yaml
kubectl -n cm-live-lab describe deployment cm-observer

# Pods and events
kubectl -n cm-live-lab get pods -l app=cm-observer -o wide
kubectl -n cm-live-lab get events --sort-by=.metadata.creationTimestamp

# Config reading logs
kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=100

# Volume file paths inside container
kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  sh -c 'ls -la /tmp/cm-direct; cat /tmp/cm-direct/theme.txt; cat /tmp/cm-projected/theme.txt; cat /tmp/subpath-theme.txt'
```

`kubectl exec` requires permission on `pods/exec`, which can differ from `get pods`. If an image has no shell, use purpose-built debug tools or app signals rather than trying `exec sh`.

### 16.2. Symptoms and Suggested Causes Table

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| ConfigMap is `green`, env still `blue` | **Expected env behavior in older containers** | Controlled rolling restart/Pod replacement if env must change |
| ConfigMap `green`, volume still `blue` immediately | Kubelet sync/cache propagation not finished yet | Observe after delay, check logs/Pod Events |
| Volume remains `blue` persistently | Wrong ConfigMap name/namespace, mount, node/kubelet issue | Check API, Pod spec, node, and events |
| Direct volume changed, projected volume did not | Wrong `projected.sources` or `items`, sync, wrong path | Compare both volume specs and file paths |
| `subPath` stays `blue` forever | **Characteristic of not receiving live updates** | Replace Pod or stop using subPath |
| New file present yet app uses old | App caches config, holds old FD, or lacks reload | Reopen/reload, validate, or rolling restart |
| `CreateContainerConfigError` | Required ConfigMap/key missing, wrong env mapping | Pod Events, name/key/optional |
| Pod `ContainerCreating` and `FailedMount` | Invalid ConfigMap/key or mount setup | `describe pod`, inspect `items`, `subPath`, volume |
| Variables from `envFrom` missing | Invalid key, prefix/collision, image env, missing source | `describe pod`, Events, and controlled env print |
| Mounting whole directory makes app files vanish | Volume masks image content at mount path | Pick dedicated config dir, use new path |
| ConfigMap update returns forbidden | RBAC or admission policy | `kubectl auth can-i`, cluster policy |
| `immutable ConfigMap` cannot be edited | `immutable: true` | Create new name/version, update Pod template |
| Pod not Ready after restart | Bad new image/probe/config, quota/capacity | Rollout status, logs, Events, rollback |
| One Pod on v2, another on v1 | Rolling rollout or kubelet sync staggered | Check per-Pod revision and update mechanism |
| File changed yet NGINX does not reload | App does not automatically re-read file | Reload signal/API or rolling restart |
| New Pod fails due to deleted key | Non-backward-compatible config contract | Restore key or release transitional code |
| GitOps reverts live edit | Source of truth differs from cluster | Edit Git/manifests, follow sync policy |
| `kubectl apply` succeeded yet new config unseen | Checked wrong context/namespace/Pod | Context, Pod spec, name, data, app loaded version |

### 16.3. Distinguishing `ConfigMap updated` from `Pod rolled out`

If only the ConfigMap changed:

```text
kubectl apply → configmap/app-settings configured
Deployment     → unchanged
Pod UID        → unchanged
```

This is normal behavior. If environment updates are required, **change the Pod template or replace Pods**.

If you run a rollout restart:

```text
Deployment Pod template annotation changes
New ReplicaSet revision
New Pod UID
env/config reloaded as new Pod initializes
```

At that point monitor the rollout and test the application, not just `kubectl get configmap`.

### 16.4. Volume Mount Correct Yet Application Fails to Parse

For example, a new `.properties` file has a misspelled required key. Kubelet still mounts the file because the data is valid at the ConfigMap level. Yet a Java framework or NGINX may refuse to parse or fall back to bad defaults.

Workflow:

1. Read the exact file inside the container.
2. Compare rendered output against source manifest.
3. Run app-appropriate validator/syntax checks in CI.
4. Check parser/reload logs.
5. Restore previous revision or fix value via PR.
6. Verify Pod Ready and business requests.

Never change `readinessProbe` to always return 200 just to hide a configuration error.

---

## 17. Security Boundaries, RBAC, and Sensitive Data

### 17.1. ConfigMap Is Not for Credentials

Examples that **should never** be stored in a ConfigMap:

```text
DB_PASSWORD
AWS_SECRET_ACCESS_KEY
OAUTH_CLIENT_SECRET
PRIVATE_KEY_PEM
SESSION_SIGNING_KEY
```

Use Secrets or an organization-approved secrets management system, along with RBAC and encryption-at-rest/secret-store policies when needed. Even Kubernetes Secrets do not guarantee absolute safety if read access is broad or values are logged; design end-to-end security.

### 17.2. Environment Variables Have Observability Risks

Environments can leak through debug logs, process dumps, crash reports, diagnostic endpoints, or tools with container access. Therefore even when using Secrets for env, restrict value logging and `exec/debug` access.

In the lab, we only print public values like THEME and REVISION. **Never** copy commands that dump the entire environment of a production application containing credentials into shared output.

### 17.3. ConfigMap Volumes Are Normally Mounted Read-Only

Mounts like:

```yaml
volumeMounts:
  - name: config
    mountPath: /etc/app-config
    readOnly: true
```

Containers should not try writing directly to kubelet-managed files. If an application needs to write runtime files, use another writable volume (such as `emptyDir` for temporary data) and keep read/write paths separate.

If you must copy config to a writable location, remember the copied file is not updated automatically by kubelet; design separate sync/reload logic.

### 17.4. Least-Privilege RBAC

`get/list/watch configmaps` permissions can expose configurations of other workloads in a namespace. Do not grant overly broad permissions just for an app to receive a ConfigMap volume — **kubelet mounts the data**, so the app does not necessarily need to call the Kubernetes API.

A Java app that simply reads `/etc/app-config/theme.txt` needs no ServiceAccount token with `get configmaps` permissions if it does not watch ConfigMaps directly via the API.

---

## 18. Extended Exercises and Scenarios

### Exercise A — Change `LOG_LEVEL`, Keep Pod Untouched

Change `LOG_LEVEL: "info"` to `"debug"` in the ConfigMap without changing the Pod template.

**Question:** What will `CFG_LOG_LEVEL` be inside the running container? What will happen to `/tmp/cm-direct/log-level.txt`?

**Guidance:** The environment variable keeps `info`; the standard volume file can change to `debug` after kubelet's delay. Whether the app uses the new value depends on whether it reloads the file.

### Exercise B — `subPath` in NGINX

An NGINX Pod mounts a ConfigMap key at `/etc/nginx/nginx.conf` via `subPath`. You apply a new ConfigMap and wait several minutes.

**Question:** Why does NGINX still use the old content?

**Guidance:** `subPath` does not receive automatic updates; even with standard mounts NGINX still needs a configuration reload. Consider mounting a dedicated directory or rolling restart.

### Exercise C — Missing Key When Scaling a Deployment

A Deployment has `env.valueFrom.configMapKeyRef.key: API_URL`. A new ConfigMap deletes `API_URL`. Old Pods keep running, while new Pods fail to initialize.

**Question:** What happens at each layer?

**Guidance:** Old Pods retain their environment snapshots; new Pods must resolve the key at container creation and can hit `CreateContainerConfigError`. This is a breaking change to the config contract.

### Exercise D — No Pod Rollout Even After Applying a New ConfigMap

A pipeline only runs `kubectl apply -f configmap.yaml` and reports release success.

**Question:** What has not been proven yet?

**Guidance:** Pod env hasn't changed, app hasn't reloaded, volumes may not have synced yet, and readiness/SLOs haven't been verified. A release strategy and version observation are needed.

### Exercise E — Projected Volume Combining Two Sources

A projected volume contains a ConfigMap and Downward API. The ConfigMap updates, while Pod metadata name never changes.

**Question:** Can you assume every file in a projected volume follows the same update mechanism?

**Guidance:** No. Each source has its own semantics; ConfigMap files can refresh, whereas Pod name is typically immutable over the Pod lifecycle.

### Exercise F — A Java App Reads the File Only at Startup

You observe `cat /tmp/cm-projected/theme.txt` returns `green`, yet the API still serves the `blue` theme.

**Question:** Kubernetes bug or reload design issue?

**Guidance:** Kubelet updated the file; the app likely cached config. Implement proper reload or rolling restart.

### Exercise G — Multi-Pod Rollout

A Deployment has three replicas. The ConfigMap updates, followed by a rolling restart.

**Question:** Why might clients see different responses during the transition?

**Guidance:** Some old Pods still use env v1 while new Pods use env v2. Backward compatibility, readiness, and rollout strategy are required.

### Exercise H — Immutable ConfigMap

ConfigMap `app-settings-v1` has `immutable: true`. The pipeline tries updating `data.THEME` via apply.

**Question:** What is the right fix?

**Guidance:** Create `app-settings-v2`, update references in the Pod template, deploy/verify, and retain the old version for rollback per policy.

### Exercise I — Continuously Changing Config

A feature flag must change within milliseconds cluster-wide. The team plans to use a ConfigMap volume and poll every 1 second.

**Question:** What are the drawbacks?

**Guidance:** Kubelet syncs asynchronously, with no simultaneous broadcast or cluster-wide transaction. Consider a dedicated feature-flag/config service with clear consistency and delivery contracts.

### Exercise J — Sharing ConfigMaps Across Namespaces

A Pod in namespace `prod` tries referencing `dev/app-settings` directly via `configMapKeyRef.name`.

**Question:** Is cross-namespace syntax supported in that field?

**Guidance:** Standard references are scoped to the same namespace; there is no cross-namespace field to resolve ConfigMaps that way. Manage configs per namespace or use an appropriate distribution controller.

---

## 19. Checklist for Changing ConfigMaps in Production Systems

### 19.1. Before Updating

| Item | Verification |
| --- | --- |
| Source | Is the ConfigMap managed by GitOps/Helm/Kustomize or manually? |
| Security | No Secrets/credentials in ConfigMap |
| Consumers | Which Pods/Deployments/StatefulSets/Jobs reference the ConfigMap? |
| Consumption mode | `envFrom`, `env.valueFrom`, direct volume, projected volume, or `subPath`? |
| App behavior | Single read, poll, watch, API reload, or restart required? |
| Contract | Are keys/formats/paths backward-compatible with old Pods? |
| Rollout | Need Pod template hash/version or rolling restart? |
| Capacity | If rolling out new Pods, are requests/quotas/nodes sufficient for surge? |
| Validation | Parse YAML, JSON, `.properties`, NGINX config, schema/ranges |
| Observability | Does the app report loaded config revision, error rate, logs? |
| Rollback | Is the old version kept, PR revertable, and recovery procedure known? |

### 19.2. During Update

1. Check `kubectl config current-context` and namespace.
2. Review ConfigMap diff and corresponding app changes.
3. Check permissions, dry-run/admission if appropriate.
4. Apply via pipeline or official management tool.
5. Inspect API data via `get configmap`.
6. If using live file reload, wait for volume sync and verify the **actual version inside the application**.
7. If using env/subPath/startup-only, trigger a rolling rollout from the declarative source.
8. Monitor Pod Ready, rollout, EndpointSlice if a Service exists, logs/metrics/SLOs.
9. Keep old config ready to roll back if anomalies appear.

### 19.3. After Update

- All required Pods run the desired config revision.
- The application has **applied** the new version, not just kubelet having the new file.
- Probes and business requests pass expectations.
- No stale env vars/ConfigMap keys are left in unintended use.
- No invalid configs or Secrets leaked in logs.
- Git/manifests reflect live version per process.
- Change record and clear rollback criteria are documented.

### 19.4. When Rolling Back

- **Live volume:** reverting the ConfigMap brings the file back to the old value after a delay; the app still needs to reload.
- **Env/subPath:** reverting the ConfigMap alone does not update running containers; Pods must be replaced.
- **Versioned ConfigMap:** point Pod template back to the old version and perform a controlled rollout.
- **Application:** a config change may have caused side effects/data migrations; do not assume reverting config undoes every side effect.

Rollbacks must verify both configuration state and business state.

---

## 20. Cleaning Up the Lab

Before deleting:

```bash
kubectl config current-context
kubectl -n cm-live-lab get deployment,pods,configmaps
kubectl -n cm-live-lab get persistentvolumeclaims
```

If you want to keep the namespace:

```bash
kubectl -n cm-live-lab delete deployment cm-observer
kubectl -n cm-live-lab delete configmap app-settings
```

If the namespace **is dedicated solely to this lesson** and definitely has no other workloads or data:

```bash
kubectl delete namespace cm-live-lab
```

**Warning:** Deleting a Namespace deletes all namespaced resources inside it, including kinds not shown by `kubectl get all`. Never do this on shared, staging, or production namespaces. Deleted ConfigMaps/Pods also do not undo changes the application already sent to external systems outside the cluster.

---

## 21. Common Misconceptions

**"When a ConfigMap updates, environment variables in running Pods update too."**  
False. The environment is set when the container initializes; new Pods/containers via an appropriate workflow are required to pick up new values.

**"Projected volumes always update instantaneously."**  
False. Kubelet must receive changes and sync, which introduces delay; the application must also re-read files.

**"Direct ConfigMap volumes are not live, whereas projected volumes are live."**  
False. Both can receive data refreshes from ConfigMap sources under volume mechanics, aside from exceptions like `subPath`.

**"File having the new value means the app uses the new value."**  
False. Apps may cache, keep file descriptors open, or lack reload support.

**"If using subPath, just wait a few minutes and the file will change."**  
False. `subPath` mounts do not receive automatic ConfigMap updates in running Pods.

**"`kubectl rollout restart` edits the ConfigMap."**  
False. It modifies the Pod template to create new Pods; the ConfigMap must already have been updated by its source/tool beforehand.

**"A ConfigMap with `immutable: true` can still have `data` edited via `kubectl edit`."**  
False. Immutable contents cannot be updated; you must create a new object and update references.

**"Base64 in `binaryData` is secure."**  
False. It is a data representation, not secret encryption.

**"ConfigMap mounts support simultaneous updates across all Pods in a cluster."**  
False. Kubelets on different nodes sync asynchronously; consistency strategies at the release/app layer are needed.

**"Just changing a ConfigMap in Git guarantees the Deployment rolls out."**  
False if the Pod template does not change and deployment tooling does not generate a hash/version annotation or swap referenced names.

**"Putting passwords in ConfigMap is fine because the Pod reads files instead of env."**  
False. File format does not change data sensitivity; use Secret/appropriate secrets management.

**"Changing a ConfigMap restarts containers with a liveness probe."**  
False. Liveness checks endpoint health and does not watch ConfigMap updates. If an app reload errors out, the probe might react as designed, yet that is not a reliable config rollout mechanism.

---

## 22. Self-Assessment Questions

**1.** When changing `ConfigMap.data.THEME` from `blue` to `green`, does a container that initialized `APP_THEME` via `configMapKeyRef` change that variable?

**Hint:** Not automatically. A running container's environment is a snapshot at initialization; Pod replacement is required to guarantee picking up the new value.

**2.** How does `envFrom` differ from `env.valueFrom`?

**Hint:** `envFrom` imports multiple keys optionally with a prefix, whereas `env.valueFrom` maps one key to a specific variable name. Neither live-updates environment variables.

**3.** Why might a ConfigMap volume file update while a Java service keeps serving old configuration?

**Hint:** Java may read the file once and cache the object in memory; reload or restart is required.

**4.** How do a direct `configMap` volume and a `projected` volume with a ConfigMap source differ?

**Hint:** Direct volumes pull data from one ConfigMap source; projected volumes can combine multiple sources and paths. Both can receive refreshes from kubelet for ConfigMap data.

**5.** Does `subPath` automatically pick up new files after a ConfigMap update?

**Hint:** No. `subPath` mounts normally retain the version from mount time in the current Pod.

**6.** Why does `kubectl get configmap` returning `green` not prove the application uses `green`?

**Hint:** We do not yet know whether kubelet synced the volume, the app re-read it, or old env/`subPath` remains.

**7.** Why does `kubectl apply -f configmap.yaml` not create a new Deployment revision?

**Hint:** The Deployment controller watches the Pod template; changing another object's data does not change the template.

**8.** What is the benefit of Kustomize `configMapGenerator`?

**Hint:** It can generate hashed ConfigMap names and rewrite recognized references in rendered manifests, causing the Pod template to change and trigger a rollout.

**9.** A Pod mounts a ConfigMap volume via `subPath`; what should be done to pick up a new value?

**Hint:** Choose rolling restart/Pod replacement, or redesign the mount to use a full volume and reload files.

**10.** Why must ConfigMaps not store DB passwords?

**Hint:** ConfigMaps are for non-sensitive data; object read access can expose values. Base64 is not security encryption.

**11.** If a required ConfigMap key is deleted, what error can new Pods hit?

**Hint:** Possibly `CreateContainerConfigError` or volume setup errors; old Pods with env snapshots may keep running.

**12.** If a projected volume contains ConfigMap and Downward API sources, do all files always update in lockstep?

**Hint:** No. Each source has distinct semantics and lifecycles; there is no cluster-wide cross-source sync transaction.

**13.** How does `immutable: true` affect an update plan?

**Hint:** Cannot update `data`/`binaryData` on that object; create a new ConfigMap version and swap Pod references.

**14.** How do you verify an application actually uses the new config revision?

**Hint:** Loaded revision endpoint/metric, reload success logs, request behavior, and readiness; not just Pod annotations or API data.

**15.** If an app watches an old file's inode and misses events after kubelet sync, what should you check?

**Hint:** Atomic writer/symlink swap; watch the directory, reopen the path, handle move/delete, and add polling fallback.

**16.** Why can updating Pods one by one via rolling restart create mixed config versions?

**Hint:** Old Pods still run with v1 env/config while new Pods load v2. Backward compatibility is needed during transitions.

**17.** When a directly mounted file changes after a minute, can it be called a Kubernetes bug for not changing immediately after apply?

**Hint:** No. Volume update mechanics are eventual; latency depends on kubelet sync and cache propagation.

**18.** If a ConfigMap contains a syntax-broken JSON file, will the API server necessarily reject it?

**Hint:** ConfigMap data can be valid as a string while the JSON inside is invalid. Validation in CI/application and reload failure handling are needed.

**19.** Why should you avoid `chmod 777` or broad API permissions to fix config file update errors?

**Hint:** Volume files are kubelet-managed and typically read-only; overly broad permissions do not solve reload/`subPath` semantics and increase risk.

**20.** If a feature flag needs near-real-time synchronized updates across thousands of Pods, is a ConfigMap volume always the right choice?

**Hint:** No. ConfigMap syncs asynchronously; consider a dedicated config/feature-flag system with clear consistency and delivery contracts.

---

## 23. Reference Table and Recommended Workflow

| Need | Consumption Method | When ConfigMap Changes | How to Deliver New Value to App |
| --- | --- | --- | --- |
| Startup environment variable | `env.valueFrom` | Old container keeps old value | Create new Pod / rolling restart |
| Multiple environment variables | `envFrom` | Old container keeps old variables | Create new Pod / rolling restart |
| Simple config file | `configMap` volume | Kubelet can update after delay | App reopens/reloads or rolling restart |
| Multi-source combined file | `projected` volume | ConfigMap source can update after delay | App reopens/reloads or rolling restart |
| Single file mount via `subPath` | Volume + `subPath` | **Does not auto-update in old Pod** | Create new Pod |
| Immutable ConfigMap | `immutable: true` | Cannot edit object data | Create new ConfigMap, update references |
| Release by config content | Kustomize generator or checksum | Pod template/version changed intentionally | Rolling rollout, verify Pods |
| Complex app compatibility | Versioned config + staged rollout | v1/v2 may coexist temporarily | Validate, readiness, SLO, and rollback |
| Real-time control | Dedicated config service if needed | Has distinct delivery semantics | Design watch/version/consistency |
| Sensitive configuration | Secret/secret store | Per approved mechanism and mount choice | Controlled RBAC/rotation/reload |

**Operational workflow to remember:**

```text
1. Identify the right cluster/namespace and ConfigMap source
2. Determine whether the app reads via env, volume, projected, or subPath
3. Review changes, verify backward compatibility and schema
4. Apply ConfigMap via GitOps/CI-CD and verify in API
5. For live files: wait for kubelet sync and verify app reload
6. For env/subPath/startup-only: update Pod template and rolling restart
7. Verify config version per Pod, rollout, readiness, and SLO
8. Record results, preserve rollback capability, and clean up old versions safely
```

**Conclusion:** ConfigMap decouples configuration from images, yet **Kubernetes API, kubelet volumes, and application memory** are three distinct layers. Environment variables from ConfigMaps are resolved at container initialization and do not change directly in running processes. `configMap` and `projected` volumes with ConfigMap sources can refresh files under **eventual consistency**, but the application must re-read or reload them. Mounting via `subPath` is an exception that **does not receive automatic updates**. Therefore, choosing accurately between **live reload** and **rolling Pod replacement**, paired with versioning, monitoring, RBAC, and rollback, is what creates a reliable configuration update workflow for Kubernetes workloads.

### References

- [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — ConfigMap object, immutability, and volume updates.
- [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — Consuming ConfigMaps via env and volumes.
- [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — Combining ConfigMap, Secret, Downward API, and tokens into one volume.
- [Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Volumes, mounts, and `subPath`.
- [Define Environment Variables for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/) — Configuring container environments in Pods.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod templates, rolling updates, and restarts.
- [Managing Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Distinguishing secret data from ConfigMaps.
- [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — Generators, hash suffixes, and references.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Restricting configuration read/edit permissions.
- [kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/) — Restarting and observing rollouts.
