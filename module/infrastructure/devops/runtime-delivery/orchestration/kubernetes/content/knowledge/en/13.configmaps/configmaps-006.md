# Update Limitations When Mounting with subPath and Application Config Reload Needs

> **Chapter: ConfigMap.** Part of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, this lesson connects to understanding Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on clusters under **desired state** and safe operational principles. The focus is distinguishing **the ConfigMap updated in the API** from **the configuration file seen by the container** and **the configuration values the application is actually using**, especially when using `subPath`.

## Learning Objectives

After studying this lesson, you will be able to:

1. Explain how ConfigMaps supply configuration to Pods via **standard volumes**, **`subPath` mounts**, **environment variables**, or API queries, and identify the update mechanics of each.
2. State why **a container using a ConfigMap as a `subPath` volume mount does not receive ConfigMap content updates on the existing mount**.
3. Distinguish the three steps: **ConfigMap in API changes** → **mounted volume file changes** → **application reloads configuration**; without assuming they happen simultaneously or automatically.
4. Describe ConfigMap update latency from kubelet watching/syncing and limitations when applications read files once or keep old file descriptors open.
5. Compare **dynamic reload**, **rollout restart**, **versioned/immutable ConfigMap**, and controlled automation strategies.
6. Practice with two Deployments reading the same ConfigMap via **directory mount** and **`subPath` mount**, observing differences when editing the ConfigMap and when recreating Pods.
7. Diagnose applications using stale configuration without arbitrarily disrupting production workloads.

## 1. Do Not Confuse Three Kinds of "Current Configuration"

A ConfigMap is a **namespaced** Kubernetes object holding **non-sensitive** configuration data, primarily via `data` (UTF-8 strings) or `binaryData` (base64-encoded values when written in YAML). Applications do not necessarily read ConfigMaps directly from the Kubernetes API: typically, kubelet supplies contents to Pods as volume files or injects them as environment variables at container creation.

A change like `MODE=blue` → `MODE=green` has **three distinct state layers**:

| Layer | What Does It Hold? | When Does It Change? |
|---|---|---|
| **1. ConfigMap object on the API server** | `data.MODE: green` after `kubectl apply`. | When the update request is accepted by the API. |
| **2. File currently mounted into container** | For example `/etc/myapp/app.conf`. | For **standard ConfigMap volumes**, kubelet updates **after a delay**; for an existing **`subPath` mount**, it receives no live updates. |
| **3. Values the app is actually using** | Configuration variables parsed/loaded into memory, connection pools, feature flags. | Only when **the app actively re-reads**, receives a reload signal, or restarts with new data. |

```mermaid
flowchart LR
    U["kubectl apply / GitOps"] --> CM["ConfigMap in Kubernetes API"]
    CM -->|"kubelet syncs asynchronously"| PV["Standard ConfigMap volume"]
    CM -.->|"subPath bind mount does not live-update"| SP["Mounted subPath file"]
    CM -->|"Injected at container creation"| ENV["Environment variables"]
    PV -->|"App re-reads / reloads itself"| APP["Process effective configuration"]
    SP -->|"Needs a new mount when new content is wanted"| POD["Pod replaced"]
    POD --> APP
    ENV --> APP
```

The diagram shows that **the Kubernetes layer can change successfully while the application has not changed yet**. That distinction matters during rollouts, blue/green operations, proxy config updates, or post-release incident debugging.

### 1.1 Ways to Deliver a ConfigMap

| Usage Method | Example | When Same-Named ConfigMap Is Edited | What to Keep in Mind |
|---|---|---|---|
| **Mount whole ConfigMap directory** | `volumeMounts[].mountPath: /etc/myapp/config` | Kubelet normally updates files **asynchronously** in running Pods. | App may still hold old config if it does not re-read. |
| **Mount single file with `subPath`** | `mountPath: /etc/myapp/app.conf`, `subPath: app.conf` | **Does not update content on existing mount**. | Creating a new Pod/mount is the reliable way to pick up new content. |
| **Environment variables `env`/`envFrom`** | `configMapKeyRef`, `configMapRef` | **Unchanged in running process/container**. | Container/Pod recreation is needed to receive new env vars. |
| **App calls Kubernetes API** | Client reads `ConfigMap.data` when permitted | Can see new content when actively reading/watching API. | Requires RBAC, retry/cache/watch handling, and permission controls. |
| **Projected volume containing ConfigMap** | `volumes[].projected.sources[].configMap` | Normally updates asynchronously; **when mounted via `subPath`, also no live update**. | Verify each source, file path, and how the app reads. |

**Note:** changing ConfigMap data **does not automatically create a new Deployment revision**, and Kubernetes **does not automatically invoke reload commands inside applications**. You must design the path that turns configuration into effective runtime state.

## 2. How Are Standard ConfigMap Volumes Updated?

A Pod can mount all keys of a ConfigMap as files in a directory. ConfigMap example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: config-lab
data:
  app.conf: |
    MODE=blue
    FEATURE_LIMIT=10
  MODE: blue
```

PodSpec snippet using a standard volume:

```yaml
volumes:
  - name: config
    configMap:
      name: app-settings
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: config
        mountPath: /etc/demo
        readOnly: true
```

Once the Pod is created, the container can read `/etc/demo/app.conf` and `/etc/demo/MODE`. For **non-immutable** ConfigMaps, when the object on the API changes, kubelet can eventually update the files in the volume of a living Pod.

### 2.1 "Auto-Update" Does Not Mean "Instantaneous"

Kubelet syncs volume contents using a watch and sync schedule. Propagation time depends on the configured change-detection mechanism—such as **watch**, **TTL cache**, or **direct polling**—and the kubelet sync period.

Kubernetes documentation often describes maximum delay as:

> **Kubelet sync period + cache/watch propagation delay**.

For example, a kubelet configuration with a sync period around one minute does not mean every cluster guarantees updating files in exactly 60 seconds. Managed cluster mechanics, controller/node load, and API paths affect real timings. Never use ConfigMap updates as a real-time synchronization signal for workloads needing strict latency bounds.

**How to measure accurately:** record when the API ConfigMap changed, when the container saw the new content, and when the application confirmed applying it. Those three timestamps can differ.

### 2.2 File Updates via Atomic Replacement

Kubernetes commonly uses an *atomic writer* mechanism for projected configuration volumes in containers: a new version of the files is prepared, then the link to the active file set is switched. That is why observers see links such as `..data` in the mount directory.

Implications for applications:

- **Reopening the file path** when a fresh read is needed shows the post-update content.
- If a process keeps an **open file descriptor** to the old content, continued reads on that descriptor still see old data because it points to the pre-swap file/inode.
- A watcher attached only with `inotify` on the **old file inode** can miss how Kubernetes swaps links; watch the appropriate path/directory and **reopen the file** by design. Do not assume every file-watcher library is compatible.
- A volume update does not mean a business change has been safely applied; the app may need to parse/validate thoroughly before switching effective configuration via its own mechanism.

### 2.3 Mounting an Entire Directory Can Mask Image Contents

If an image already contains `/etc/myapp/conf.d/default.conf` and you mount an entire ConfigMap at `/etc/myapp/conf.d`, existing files there are **obscured** by the volume mount. This is a common reason operators choose `subPath` to override **one** file while keeping other files in the directory intact.

However, the benefit of "mounting just one file" comes with a trade-off: **file contents mounted via `subPath` are not automatically refreshed**. If the application needs runtime config updates, consider mounting the whole ConfigMap into **a separate directory** (e.g., `/etc/myapp/dynamic-config`) and pointing the app to the file there instead of mounting over the original config directory.

## 3. What Is `subPath` and Why Does It Block Live Updates?

`volumeMounts[].subPath` lets a container mount **a subpath** of a volume at a specific location. With ConfigMaps, this is often used to mount **one key as one file** inside an already populated configuration directory.

Example:

```yaml
volumes:
  - name: config
    configMap:
      name: app-settings
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: config
        mountPath: /tmp/app.conf
        subPath: app.conf
        readOnly: true
```

How to read this:

- `volumes[].configMap.name: app-settings` specifies the data source.
- `subPath: app.conf` selects a subpath matching the key/file inside the volume.
- `mountPath: /tmp/app.conf` specifies the path visible to the container.
- Kubelet creates a **bind mount** for that subpath when the Pod/container is set up.

When the ConfigMap changes, the parent volume's update mechanism can swap target files/links. **The `subPath` bind mount attached to the initial file/path does not follow the new link**, so the container **continues seeing the old content** at `/tmp/app.conf`.

This is a **design limitation of the mount type**, not a bug where kubelet "hasn't waited long enough." Waiting several minutes or tuning `syncFrequency` will not make an existing `subPath` file switch to the new version.

### 3.1 Distinguishing `subPath` from `subPathExpr`

`subPathExpr` builds a subpath using supported environment-variable expansion expressions; it is **not** a ConfigMap watching mechanism. A container using a ConfigMap via `subPathExpr` also **does not receive live updates** on that mount. Do not use `subPathExpr` trying to "fix" `subPath`'s limitation.

### 3.2 What Happens When a Key Is Modified or Deleted?

With a **directory mount**:

- When the key remains in the ConfigMap and its content changes, kubelet updates the corresponding file after a delay.
- When the key is deleted, the corresponding file disappears from the new projected file set; the app must handle missing files/keys.
- If `items` selects a subset of keys, only the specified file paths appear; missing a required key can cause mount/Pod startup failures.

With an **existing `subPath` mount**, do not expect the bound file to change or disappear when the ConfigMap changes. When the Pod/container is recreated, kubelet sets up a fresh mount from current configuration, and **may fail if the source key/path no longer exists**.

### 3.3 Answering the Key Question: "Restart Container" or "Replace Pod"?

In a Deployment, the predictable operational choice is **rolling out to replace Pods**, forcing kubelet to create **new mounts** from the current ConfigMap. `kubectl rollout restart deployment/...` updates the Pod template annotation, making the Deployment roll out new Pods according to its strategy; it **does not merely send SIGHUP to a running process**.

If kubelet restarts a container inside the **same Pod**, do not rely on that as a standard procedure to guarantee `subPath` mounts are rebuilt with new data. For verifiable results, **create a new Pod** and observe the data at the mount after the new Pod starts.

## 4. Environment Variables Also Do Not Live-Update

Another easily confused case:

```yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: MODE
```

Kubelet reads the `MODE` value when creating the container and supplies it as `APP_MODE` to the process. After the ConfigMap changes, **the running process's environment variable keeps the old value**. This differs from directory-mounted files that kubelet can update.

`envFrom.configMapRef` also follows the rule of injecting variables at container startup. ConfigMap key names invalid as environment variable names can be skipped during `envFrom` injection; in the example above, `MODE` is a valid name, while filename `app.conf` is **not a suitable environment variable name** to use as an env key without explicit mapping via `configMapKeyRef`.

Additionally, ConfigMaps have an `immutable: true` flag: once enabled, `data`/`binaryData` cannot be updated nor can the immutable flag be reversed on that object. To release new configuration, create a **new ConfigMap name**, update references in the Pod template, and roll out; avoid hastily deleting/recreating with the same name since existing Pods/mounts and references may not behave as expected.

## 5. Does the Application Need to Reload Configuration?

**Possibly yes**, depending on the application. Seeing a new file at the volume path and **the application using the new file** are two different things.

| Application Pattern | What Does the App Do with the File? | Is Auto-Updating Directory Mount Enough? |
|---|---|---|
| Reads file **per request** or before each job | Opens path and reads fresh during processing. | **Can be enough** after kubelet updates; ensure proper caching/consistency. |
| Reads **once at startup** | Parses file and keeps config in memory. | **Not enough**; needs explicit reload or Pod replacement. |
| Watches file/directory itself | Watches then re-parses configuration. | **Can be enough**, if watcher handles volume link swaps and errors. |
| Server supporting reload signal | E.g., software supporting `SIGHUP`/custom reload command. | Needs a mechanism invoking reload **after the new file content is ready**. |
| Uses env `configMapKeyRef` | Reads environment variable injected at startup. | **No**; usually requires replacing container/Pod. |
| Uses `subPath` | File at existing bind mount keeps old content. | **No**; reloading the process still reads the old file unless mount is recreated. |

### 5.1 Three Controlled Update Strategies

**Strategy A — Hot reload with directory mount:** App re-reads files or exposes a reload endpoint/signal; volume avoids `subPath`. Verify new content is present, parse/validate before applying, retain prior config on parse error, log active version, and have a rollback mechanism. Suitable for proxies, web servers, or apps with explicit dynamic config support.

**Strategy B — Pod replacement via rollout:** Use when config is startup-only, when the app lacks reload support, or when `subPath` is mounted. Create a new Pod template revision (e.g., changing ConfigMap reference or using `kubectl rollout restart`) so the Deployment creates Pods with fresh mounts/envs. Readiness, rolling update, capacity, and drain timings must be configured to minimize disruption.

**Strategy C — Versioned/immutable ConfigMaps:** Create a new ConfigMap with a version name or content-hash suffix (e.g., `app-settings-v2`), update `Deployment.spec.template.volumes[].configMap.name` to that name, and let the Deployment roll out a new revision. This makes config **reproducible** across Pods of a revision and rollback clearer, provided old config versions are retained.

### 5.2 Kubernetes Does Not Send Automatic Reloads

Kubelet is only responsible for providing files via volumes; Kubernetes **does not by default send SIGHUP**, call reload APIs, or tell applications to re-parse config when a ConfigMap changes.

If using an external reloader controller/sidecar:

- Know **which objects it watches** and whether its action is **triggering a rollout**, **sending a signal**, or **calling an application API**.
- Use least-privilege RBAC; avoid granting write access across all Deployments/Secrets in the cluster.
- Control debouncing, rollout rate limiting, and concurrent changes to avoid continuous update loops.
- Test multiple ConfigMaps changing together, invalid config updates, and rollbacks.
- Remember a sidecar in the same Pod **cannot automatically signal another container's process**; that depends on shared process namespaces, signal permissions, or the app's reload interface.

An installed webhook/operator/reloader **is not a built-in default feature of ConfigMap**. When Pods roll out automatically after a ConfigMap changes, identify that controller or CI/CD automation.

### 5.3 Pay Attention to "Config Present" vs. "Reload Completed"

With directory mounts, a pipeline should not run:

1. Apply ConfigMap;
2. Immediately send reload to all Pods;
3. Assume kubelet has already finished updating files on every node.

That can cause some Pods to reload the **old file** while other nodes already see the new file. If tight synchronization is required, use **versioned ConfigMaps + Pod template rollouts** or explicit confirmation of the active config version served by each app, instead of relying on a fixed sleep.

## 6. Lab: Comparing Directory Mount vs. `subPath` Mount

This exercise uses two Deployments reading the same ConfigMap:

- `cm-directory-reader` reads the file via a **full-directory volume mount** `/etc/demo/app.conf`.
- `cm-subpath-reader` reads the same key via a **single-file `subPath` mount** `/tmp/app.conf`.

Each process inside both containers **actively opens the file with `cat` every 15 seconds**. This design intentionally removes startup-only reading so learners clearly see **the difference at the mount layer**. Afterward we distinguish this from real apps that cache configs.

### 6.1 Full Manifest

Save the following to `config-lab.yaml`. Namespace `config-lab` must exist before applying.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  namespace: config-lab
data:
  app.conf: |
    MODE=blue
    FEATURE_LIMIT=10
  MODE: blue
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cm-directory-reader
  namespace: config-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cm-directory-reader
  template:
    metadata:
      labels:
        app: cm-directory-reader
    spec:
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "--- directory reader $(date -u) ---"
                cat /etc/demo/app.conf
                sleep 15
              done
          volumeMounts:
            - name: settings
              mountPath: /etc/demo
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
      volumes:
        - name: settings
          configMap:
            name: demo-settings
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cm-subpath-reader
  namespace: config-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cm-subpath-reader
  template:
    metadata:
      labels:
        app: cm-subpath-reader
    spec:
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "--- subPath reader $(date -u) ---"
                cat /tmp/app.conf
                sleep 15
              done
          volumeMounts:
            - name: settings
              mountPath: /tmp/app.conf
              subPath: app.conf
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
      volumes:
        - name: settings
          configMap:
            name: demo-settings
```

**Why use BusyBox?** Solely to inspect file contents easily. In real systems, the image/app must have its own config-loading mechanism; reading files periodically with `cat` **does not prove a business application supports hot reload**. The image tag and security settings here are illustrative and may require mirrors or different lab policies.

### 6.2 Check Cluster and Namespace

Read-only commands:

```bash
kubectl config current-context
kubectl get namespace config-lab
kubectl get nodes
```

Only if the namespace does not exist yet and you have permission in a **lab cluster**, run:

```bash
kubectl create namespace config-lab
```

Do not run labs directly on production. If only a pre-assigned namespace is available, update `metadata.namespace` across all three objects consistently.

### 6.3 Dry-Run and Deploy (Write Commands in Lab)

```bash
kubectl apply --dry-run=client -f config-lab.yaml -o yaml
kubectl apply --dry-run=server -f config-lab.yaml
kubectl diff -f config-lab.yaml

# After confirming lab context and permissions:
kubectl apply -f config-lab.yaml

kubectl rollout status deployment/cm-directory-reader -n config-lab --timeout=120s
kubectl rollout status deployment/cm-subpath-reader -n config-lab --timeout=120s
kubectl get pods -n config-lab -o wide
kubectl get configmap demo-settings -n config-lab
```

`kubectl diff` may return exit code `1` because expected changes exist. Server-side dry-run requires appropriate RBAC, admission, and namespace; passing dry-run **does not confirm** image pull success or file mounting.

### 6.4 Read Initial State

```bash
kubectl logs -n config-lab deployment/cm-directory-reader --tail=10
kubectl logs -n config-lab deployment/cm-subpath-reader --tail=10
```

Expected both print:

```text
MODE=blue
FEATURE_LIMIT=10
```

If either Deployment is not Ready, check `kubectl describe pod`, events, image pull, securityContext, ConfigMap source, and mount paths before drawing conclusions about update behavior.

### 6.5 Update Only the ConfigMap, Leaving Both Deployments Unchanged

Save **a separate file** named `configmap-updated.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  namespace: config-lab
data:
  app.conf: |
    MODE=green
    FEATURE_LIMIT=20
  MODE: green
```

Then:

```bash
kubectl apply --dry-run=server -f configmap-updated.yaml
kubectl diff -f configmap-updated.yaml

# Write: modify only the lab ConfigMap:
kubectl apply -f configmap-updated.yaml

# Inspect object content on API:
kubectl get configmap demo-settings -n config-lab -o yaml
```

**Extremely important:** do not run `kubectl apply -f config-lab.yaml` right after this step if the old file still says `MODE=blue`; applying the old manifest would **overwrite it back to blue**, muddying results. With GitOps, update the corresponding config source in Git, otherwise the controller may revert the ConfigMap to its old state.

### 6.6 Observe Both Mounts in Existing Pods

Wait for kubelet to sync (which may take a while depending on the cluster), then re-read logs:

```bash
kubectl logs -n config-lab deployment/cm-directory-reader --since=5m
kubectl logs -n config-lab deployment/cm-subpath-reader --since=5m
```

**Expected on Pods that were not recreated:**

| Deployment | Before Update | After Kubelet Syncs ConfigMap |
|---|---|---|
| `cm-directory-reader` | `MODE=blue`, `FEATURE_LIMIT=10` | **Switches to `MODE=green`, `FEATURE_LIMIT=20`** because the `cat` loop reopens the file. |
| `cm-subpath-reader` | `MODE=blue`, `FEATURE_LIMIT=10` | **Continues reading blue/10** at the existing `subPath` mount. |

This does not mean `cm-directory-reader` "reloaded the application" automatically: **the loop was explicitly written to re-read**. If an app reads config only at startup, it would still use blue/10 even after the file on disk became green/20.

If you want to verify the Pod file directly, pick actual Pod names from `kubectl get pods`:

```bash
kubectl get pods -n config-lab -l app=cm-directory-reader
kubectl get pods -n config-lab -l app=cm-subpath-reader

# Replace <directory-pod> and <subpath-pod> with actual Pod names:
kubectl exec -n config-lab <directory-pod> -c reader -- cat /etc/demo/app.conf
kubectl exec -n config-lab <subpath-pod> -c reader -- cat /tmp/app.conf
```

Before inferring a bug from discrepancies, confirm the Pod **was not replaced** after the update. If a new Pod was created due to a crash, rollout, or node failure, it would get a fresh mount and alter the test result.

### 6.7 Replace the Pod So `subPath` Receives the New Configuration

To make `cm-subpath-reader` pick up current content, run in the lab:

```bash
# Write command: creates a new Pod template revision and replaces Pods per Deployment strategy.
kubectl rollout restart deployment/cm-subpath-reader -n config-lab

kubectl rollout status deployment/cm-subpath-reader -n config-lab --timeout=120s
kubectl logs -n config-lab deployment/cm-subpath-reader --tail=12
```

The **new Pod** of `cm-subpath-reader` is expected to read `MODE=green`, because kubelet sets up a new mount from the current ConfigMap. This operation is not a hot reload: the old Pod is replaced, and the new Pod must be scheduled, pull its image if needed, and start.

With `replicas: 1`, replacement can cause downtime depending on rollout strategy, readiness/capacity, and the application. For production, design replica count, startup/readiness probes, `maxSurge`, `maxUnavailable`, and graceful shutdown appropriately.

### 6.8 Safe Cleanup of Lab Resources

Only when you own all three objects and no one else depends on them:

```bash
kubectl delete deployment cm-directory-reader cm-subpath-reader -n config-lab
kubectl delete configmap demo-settings -n config-lab
```

The `delete` commands **modify the cluster**; do not delete namespace `config-lab` by default because it might contain other users' resources. Deleting a ConfigMap while Pods still reference it can cause new Pod creation failures or alter behavior of Pods needing config files.

## 7. Production Configuration Delivery Solutions

### 7.1 Option 1 — Live Updates with Directory Mount

Choose when the application supports re-reading or reloading. Recommended workflow:

1. Put configuration files in a ConfigMap, mount the **entire directory** at a dedicated path like `/etc/myapp/dynamic`.
2. Validate contents before applying, ideally checking config schema/syntax using the app's own mechanism.
3. Apply the ConfigMap through the approved management system.
4. Wait for Pods to confirm seeing the new config **version/hash**, instead of sleeping an arbitrary guessed duration.
5. Trigger reload if the app requires it, or let a tested watcher handle it.
6. Verify metrics, logs, readiness, and live requests; roll back config properly if errors appear.

You must know whether the app parses multiple files together, whether it requires **business-level atomic** updates, and whether it keeps caches/old file descriptors.

### 7.2 Option 2 — Versioned ConfigMaps and Explicit Rollouts

Example creating an immutable ConfigMap (illustrative):

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-v2
  namespace: config-lab
immutable: true
data:
  app.conf: |
    MODE=green
    FEATURE_LIMIT=20
```

In `Deployment.spec.template.spec.volumes`, change:

```yaml
volumes:
  - name: settings
    configMap:
      name: app-settings-v2
```

Because the reference sits in the **Pod template**, the Deployment sees the template change and executes a new rollout. New Pods are created with a configuration snapshot from ConfigMap `app-settings-v2`. To roll back, retain ConfigMap `app-settings-v1` and restore **the reference in the Pod template**, rather than calling undo after deleting the old ConfigMap.

Advantages:

- Every application revision references an explicit config name.
- Easy to audit image + config hash and measure which version a Pod runs.
- Does not depend on whether the app supports hot reload or avoids `subPath`.
- Can roll back atomically to the old image/config pair **if both artifacts still exist**.

Trade-offs: requires lifecycle management for old ConfigMaps, resource quotas/counts, and safeguards against deleting configs still used by active revisions or within the rollback window.

### 7.3 Option 3 — Hash/Checksum Annotation in Pod Template

Some Helm charts/GitOps pipelines compute a checksum of rendered config contents and write it to a **Pod template** annotation:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-of-rendered-config-content"
```

This is an **illustrative value**, not a real checksum; automation must compute it from the exact rendered manifest content. When the ConfigMap changes, the checksum changes → Pod template changes → Deployment rolls out. Crucially, the annotation must be in **`spec.template.metadata.annotations`**, not merely on `Deployment.metadata.annotations`.

This updates Pods even when the ConfigMap name stays unchanged and the app reads config only at startup. However, rolling back to an old template **does not restore the ConfigMap content** if the same-named object was modified; thus checksum annotations are **not equivalent** to versioned/immutable ConfigMaps for reproducibility/rollback.

### 7.4 Which Solution Should You Choose?

| Requirement | Typically Suitable Approach | Notes |
|---|---|---|
| App supports safe reload, want fewer restarts | Mount **directory**, watch file changes, and reload with verification. | Do not use `subPath`; handle atomic writer, latency, and parse errors. |
| App reads only at startup | Controlled Pod rollout when config changes. | Readiness, capacity, replica count, impact on in-flight requests. |
| Want to replace just one file in image's default directory | `subPath` + **accept needing Pod replacement**, or mount ConfigMap to another directory and point app there. | Do not advertise `subPath` as hot reload. |
| Need reproducible rollback by image + config | **Versioned/immutable** ConfigMap referenced in Pod template. | Retain old versions and check external dependencies outside Pods. |
| Many charts/repos have auto-rollout mechanisms | Checksum annotation or governed reloader controller. | Avoid update loops and GitOps conflicts. |
| Sensitive configuration/credentials | **Secret** and proper secrets management, never ConfigMap. | Secret volumes via `subPath` have the same update limitation. |

## 8. Troubleshooting: ConfigMap Updated Yet Application Still Sees Old Version

Follow the path **API object → PodSpec → filesystem → process → traffic**. Do not delete or restart multiple workloads before knowing which step failed.

| Symptom | Possible Cause | Check |
|---|---|---|
| `kubectl get cm -o yaml` still shows old value | Applied to wrong namespace/context, GitOps overwrite, stale manifest file. | Context, namespace, `metadata.resourceVersion`, Git/release source. |
| API has `green` yet file in Pod is `blue` | Using `subPath`, kubelet hasn't synced yet, different key/path, Pod unreplaced, special immutable/overlay. | Pod `volumeMounts` and `volumes`, update time, exact Pod/container and file path. |
| Directory mount file switched to `green`, app still uses `blue` | App caches at startup, holds old FD, or watcher inactive. | Reload logs, app config version, test behavior, file watcher, supported reload command. |
| Pod using env still shows `blue` | Env injected at start, no live update. | `env`/`envFrom` in PodSpec, Pod creation time; rollout if needed. |
| After `rollout restart` Pod still shows `blue` | Rollout hasn't created new Pod, Pod not Ready, config reverted by GitOps, wrong mount source, external app cache. | ReplicaSet/Pod age, rollout status, CM content, mount path, and app logs. |
| New Pod fails to start after deleting/renaming key | Required key missing or referenced ConfigMap missing. | `kubectl describe pod`, mount errors in events, `items`, and `configMapKeyRef`. |
| Edited CM yet Deployment has no new revision | Changing ConfigMap object **does not alter Pod template**. | `kubectl rollout history`, `Deployment.spec.template`, reloader automation. |
| File has new content yet watcher didn't fire | Atomic writer swapped symlink/inode; watcher only watches old inode. | Check watcher type, watch directory/link, and reopen logic. |
| `immutable: true` ConfigMap rejects `data` edits | Data is immutable in API. | Create new version ConfigMap, update Pod template ref; avoid delete/recreate same name while Pods use it. |
| Some Pods see green, others see blue | Node kubelets sync asynchronously, apps reload at different times, old/new Pods mixed. | Compare update timestamps, file hash/version, and image/Pod revision per Pod. |

### 8.1 Useful Observation Commands

```bash
kubectl config current-context
kubectl get configmap demo-settings -n config-lab -o yaml
kubectl get deployment cm-directory-reader -n config-lab -o yaml
kubectl get deployment cm-subpath-reader -n config-lab -o yaml
kubectl get pods -n config-lab -o wide
kubectl get events -n config-lab --sort-by=.metadata.creationTimestamp
kubectl rollout history deployment/cm-subpath-reader -n config-lab
```

Select the right Pod/container and inspect declared mounts and runtime contents. Do not infer from `kubectl get configmap` alone: it reflects API data **at read time**, not whether the app loaded it.

### 8.2 When to Use `kubectl rollout restart`?

Use when:

- The task is **reinitializing Pods from current configuration**.
- You confirmed the right namespace/context and workload-owning controller.
- The app lacks hot reload or `subPath`/env holds stale config.
- Sufficient capacity/replicas, readiness, and graceful shutdown are in place.

Avoid overusing when:

- You have not verified the current ConfigMap holds the **right contents**.
- The real cause is an external API/Service/DB/outage.
- The ConfigMap holds broken configuration; restarting will make **all new Pods fail**, potentially worsening the outage.
- The system is managed by GitOps/Helm and the declared source hasn't been updated yet.
- You merely want to "reload" an app holding long-lived sessions/connections when official hot reload is already supported.

### 8.3 Do Not Confuse with Secrets, PVs, or App-Written Files

ConfigMap is configuration data served via the Kubernetes API. It is **not** a filesystem for applications to write persistent data. ConfigMap volumes are typically mounted read-only; applications should not overwrite those files directly to store state. If writable runtime files are needed, use an appropriate volume like `emptyDir` or PVC, and design copy/reload mechanics as required.

Secrets have similar mount/env syntax to ConfigMaps yet carry security policies/encryption options depending on the cluster; **Secrets also do not magically hot-reload if mounted with `subPath`**. Never put passwords, tokens, or private keys into ConfigMaps; handle Secrets, RBAC, auditing, and file permissions properly.

## 9. Real-World Scenarios and Engineering Choices

### Scenario A — NGINX Needs New Configuration While Running

An NGINX proxy reads its configuration file at startup, mounted via a **ConfigMap directory**. Kubelet has updated the file yet NGINX continues serving old routing.

**How to handle:** verify the file content is new, validate NGINX syntax, use a **supported and approved** NGINX reload mechanism or roll out Pods. Kubernetes **does not automatically run `nginx -s reload`** after a ConfigMap change. Do not merely edit `containerPort` or modify the Service if the issue is an un-reloaded process.

### Scenario B — Mounting One File with `subPath`

An application must keep several default files in `/etc/app`, so it mounts `app.conf` via `subPath`. The ConfigMap changes from `blue` to `green`, yet even triggering an application reload command still reads `blue`.

**Explanation:** reloading the process still reads the **old bind mount**. To pick up changes without redesigning, you must **create a new Pod**. If hot reload is desired, redesign to mount a dedicated directory instead of `subPath`, and ensure the application genuinely re-reads the file.

### Scenario C — Running `rollout undo` Yet Config Does Not Revert

A Deployment changed its image and a same-named ConfigMap was also edited. When running `kubectl rollout undo deployment/...`, the Pod template reverts yet new Pods still mount the **edited ConfigMap**.

**Explanation:** Deployment revisions **do not snapshot mutable ConfigMap contents separately**. For reproducible rollbacks, use versioned ConfigMaps and swap references in the Pod template, or manage ConfigMap rollback via a separate configuration source.

### Scenario D — Multiple Pods Having Inconsistent Config

An application has five Pods across multiple nodes; some see the new config, others do not yet. Immediately after apply, the system is asked to prove all replicas enforce the new policy.

**Choice:** do not promise instantaneous uniformity with standard ConfigMap projected volumes. Use a mechanism that publishes the loaded config version, verify every Pod has reloaded before shifting traffic, or use versioned ConfigMaps + tested rollouts; consider a dedicated dynamic configuration service if stronger synchronization is needed.

### Scenario E — Configuration Using `envFrom`

A service reads `FEATURE_MODE` from environment variables at startup. The ConfigMap changes yet the process does not receive the new value.

**Explanation:** the process environment is created at container start. You need a new Pod or a redesign toward a reloadable configuration source; updating a ConfigMap does not mutate process environments.

## 10. Practice Exercises and Review Questions

**Context:** a team deploys two workloads on the same lab cluster. The requirement is to change `MODE=blue` to `MODE=green` without putting secret data in a ConfigMap.

1. Create `config-lab` on an authorized lab cluster, deploy `config-lab.yaml`, and read logs from both `cm-directory-reader` and `cm-subpath-reader`.
2. Apply `configmap-updated.yaml` separately. Predict which file path will change after kubelet syncs and which will keep the old value.
3. Compare "process reading file every 15 seconds" in the example with "process loading config only at startup." Why can effective configuration results differ even after the directory mount updates?
4. Run `rollout restart` on **only** Deployment `cm-subpath-reader`. Verify the Pod is replaced and the file at the new Pod's `subPath` mount contains `green`.
5. Describe the changes needed if configuration versions must be cleanly rollbackable without depending on mutating the same-named ConfigMap.
6. If rollout policy prohibits Pod restarts, how would you redesign the mount path and the application's reload API?
7. If a ConfigMap updates at 10:00 yet at 10:00:05 a Pod still reads the old file, does that prove kubelet is broken? Which timestamps should be inspected?
8. Explain why a file watcher tracking only the old inode may miss projected volume changes.
9. Why shouldn't an `immutable: true` ConfigMap be forced into holding new data in place?
10. Distinguish updating the contents of a `Secret` from non-sensitive configuration in a ConfigMap.

**Suggested answers:** (1–2) Directory mount updates asynchronously; existing `subPath` mount keeps old version. (3) Kubelet changing a file does not alter parsed configuration in RAM. (4) New Pod creates a fresh mount from current data. (5) Versioned/immutable ConfigMaps + Pod template references and old-version retention. (6) Mount a dedicated directory, app supports re-read/reload/watch and reports effective version. (7) No, kubelet has sync/cache latency; compare API update, file update, and app-effective timestamps. (8) Atomic writer swaps symlinks/inodes; watchers on the old file don't necessarily receive expected events. (9) The immutable flag blocks data edits; use a new object and rollout. (10) Secrets require permissions and sensitive-data handling; both Secrets and ConfigMaps using `subPath` do not live-update.

## Official References

- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — ConfigMap usage, updating ConfigMaps, and `subPath` limits.
- [Kubernetes: Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — Mounting ConfigMaps, `subPath`, env, and updating configuration.
- [Kubernetes: Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Projected volume semantics, `subPath`, and update limits.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Managing sensitive data and using Secret volumes.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollout/restart and Pod template revisions.
- [Kubernetes: Kubelet Configuration](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/) — Sync parameters and ConfigMap/Secret change detection strategies.

## Conclusion

When updating a ConfigMap, distinguish **the API object changed**, **the file inside the container changed**, and **the application reloaded configuration**. For ConfigMaps mounted **as an entire directory**, kubelet updates files **after a delay**, yet the application still needs to re-read or reload. With **`subPath`**, existing bind mounts **do not receive live updates**, so a process reload alone is insufficient; normally you must **create a new Pod**. Environment variables likewise only capture values at container creation. For safe operations, choose hot reload, rollout restart, or versioned/immutable ConfigMaps based on application capabilities; verify step by step via file state, effective config version, readiness, and real traffic rather than relying solely on `kubectl apply` output.
