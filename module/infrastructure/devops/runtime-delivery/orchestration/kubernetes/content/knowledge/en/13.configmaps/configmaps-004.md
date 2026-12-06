# Selecting Keys, Paths, and File Permissions When Mounting Configuration

An application has three configuration files: `application.yaml`, `logging.properties`, and `feature-flags.json`. The development team wants the container to see only the first two files; `application.yaml` must be placed at `/etc/shop/app/config.yaml`, and `logging.properties` must be placed at `/etc/shop/logging.properties`. Both files also need read permissions matching the account running the application. In Kubernetes, **there is no need to repackage the image just to change configuration contents and paths**: you can store non-sensitive configuration in a **ConfigMap**, then select keys, relative paths, and modes when projecting it as a volume.

However, using a ConfigMap volume is not as simple as "copying files into a container." Several questions must be answered accurately:

- Which file will each ConfigMap key become?
- When `items` is declared, which keys are mounted and which are excluded from the volume?
- How does `path` differ from `mountPath` and `subPath`?
- Does `defaultMode`/`mode` actually make the volume writable?
- Why does editing a ConfigMap not change the file inside the container immediately, or ever if using `subPath`?
- How do you choose file read permissions when running non-root applications without granting overly broad permissions?

This lesson belongs to the **ConfigMap** chapter of the Kubernetes track: from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, monitoring, and safe desired-state operations. The focus here is **selecting projected files from a ConfigMap and designing access permissions**, not turning ConfigMaps into secret stores or writable application disks.

After this lesson, you will be able to write manifests using `volumes[].configMap.items`, `defaultMode`, and `volumeMounts`, inspect actual files inside Pods, diagnose mount/permission errors, and choose an update strategy suited to your application.

## 1. Where Does ConfigMap Sit in the Configuration Path?

**ConfigMap** is a **namespaced** API object storing **non-secret** configuration key-value pairs. Common values live under `data` (UTF-8 strings) or `binaryData` (binary data represented in base64 in the API).

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
  namespace: shop-dev
data:
  application.yaml: |
    server:
      port: 8080
    feature:
      recommendations: true
  logging.properties: |
    level=INFO
    format=json
  feature-flags.json: |
    {"checkoutV2": false}
~~~

This is a configuration source with **three keys**. When declaring a ConfigMap volume without `items`, Kubernetes normally projects every key in `data`/`binaryData` as **a file named after the key** inside the mount directory.

~~~text
ConfigMap shop-config (namespace shop-dev)
  data:
    application.yaml      → YAML content
    logging.properties    → properties content
    feature-flags.json    → JSON content
                  |
                  v
Pod.spec.volumes:
  name: config-volume
  configMap:
    name: shop-config
                  |
                  v
container.volumeMounts:
  name: config-volume
  mountPath: /etc/shop
                  |
                  v
Container sees:
  /etc/shop/application.yaml
  /etc/shop/logging.properties
  /etc/shop/feature-flags.json
~~~

In this architecture, kubelet fetches the corresponding ConfigMap and sets up the projected files for the container. The application simply reads files at the designated paths; it **does not necessarily need to call the Kubernetes API** or hold RBAC `get configmaps` permissions on its own ServiceAccount.

### 1.1. What Are the Fundamental Limits of ConfigMap?

| Characteristic | What to Remember |
| --- | --- |
| Scope | ConfigMap belongs to **one namespace**; Pods reference ConfigMaps in the **same namespace** |
| Data | `data` holds strings; `binaryData` holds base64-encoded binary content |
| Size | ConfigMap is not meant for large data; the common ConfigMap size limit is **1 MiB** |
| Security | Do not use ConfigMaps for passwords, tokens, private keys, or data needing secrecy |
| Lifecycle | ConfigMap is an independent object; Pods/Deployments reference it by name and do not create it automatically |
| Synchronization | ConfigMap volumes can update under kubelet's eventual model; not instantaneous |
| Writing data | A ConfigMap volume is a **read-only configuration source**, not where applications store state |

If an application needs a configuration file tens of MiB in size or a writable data store, consider image artifacts, PVCs, object storage, or another suitable configuration distribution architecture.

### 1.2. Do Not Confuse ConfigMap with Secret

ConfigMaps and Secrets can be mounted as files using very similar YAML structures, yet **ConfigMap is not designed to store sensitive data**. Data in a ConfigMap can be viewed by identities with ConfigMap read permissions in the namespace, and may appear in manifests/logs during debugging.

`binaryData` containing base64 is **not security encryption**. If you need to store tokens, passwords, or private keys, use an approved secrets management mechanism: Kubernetes Secret combined with RBAC, appropriate storage encryption, external secret managers, and credential rotation when required.

## 2. volumes, volumeMounts, key, and path: Four Layers to Connect Correctly

A Pod that wants to consume a ConfigMap as files has two basic parts:

1. **`spec.volumes[]`:** declares a volume and its ConfigMap source.
2. **`spec.containers[].volumeMounts[]`:** selects which container receives the volume, where it mounts, and read-only options.

Configuration snippet example:

~~~yaml
spec:
  volumes:
    - name: shop-settings
      configMap:
        name: shop-config
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: shop-settings
          mountPath: /etc/shop
          readOnly: true
~~~

This is an **illustrative Pod spec snippet**, missing `apiVersion`, `kind`, and `metadata`. In a complete Pod, if ConfigMap `shop-config` has the three keys from the previous section, the container can read:

~~~text
/etc/shop/application.yaml
/etc/shop/logging.properties
/etc/shop/feature-flags.json
~~~

From here:

- `volumes[].name: shop-settings`: **Pod-internal** volume alias.
- `configMap.name: shop-config`: name of the ConfigMap API object to fetch from the Pod's namespace.
- `volumeMounts[].name: shop-settings`: references the **exact volume alias**, not automatically the ConfigMap name.
- `volumeMounts[].mountPath: /etc/shop`: **absolute path inside the container** where volume contents appear.

The volume name and ConfigMap name **can be different**, as long as they are linked properly. A very common mistake is putting the ConfigMap name in `volumeMounts[].name` while `volumes[].name` uses another name; the manifest can be rejected by API validation because the mount references a non-existent volume.

### 2.1. Diagram Explaining items[].key and items[].path

~~~mermaid
flowchart TB
    CM["ConfigMap: shop-config"] --> K1["Key: application.yaml"]
    CM --> K2["Key: logging.properties"]
    CM --> K3["Key: feature-flags.json"]
    K1 --> I1["items: key application.yaml<br/>path app/config.yaml"]
    K2 --> I2["items: key logging.properties<br/>path logging.properties"]
    I1 --> M["Volume shop-settings<br/>mountPath /etc/shop"]
    I2 --> M
    M --> F1["/etc/shop/app/config.yaml"]
    M --> F2["/etc/shop/logging.properties"]
    K3 -.->|"Not included in items"| X["Does not appear in volume"]
~~~

**`items[].key`** selects an existing key in the ConfigMap. **`items[].path`** specifies the **relative path inside the volume** to hold that key's value. Combining it with `mountPath` gives the absolute path visible to the container.

\[
\text{Path inside container}
=\text{mountPath}+\text{items[].path}
\]

This is logical path joining: Kubernetes creates subdirectories according to `path`, not arbitrary string concatenation. For instance, `mountPath: /etc/shop` and `path: app/config.yaml` result in `/etc/shop/app/config.yaml`.

### 2.2. When Is items Needed?

If `items` is **not** declared, valid keys in the ConfigMap are projected under their default names.

When `items` **is** present:

- Only **the listed keys** are projected from the ConfigMap into the volume.
- Every entry must reference an existing `key` in the ConfigMap, unless an appropriate optional source handling mechanism is used.
- `path` can differ from `key` and can create subdirectories inside the volume.
- Separate `mode` values can be configured per file.
- Unlisted keys **do not appear** in that volume, though they still remain in the ConfigMap API object.

Example:

~~~yaml
volumes:
  - name: shop-settings
    configMap:
      name: shop-config
      items:
        - key: application.yaml
          path: app/config.yaml
        - key: logging.properties
          path: logging.properties
~~~

When mounting this volume at `/etc/shop`, `/etc/shop/feature-flags.json` **does not exist**, even though the ConfigMap still has key `feature-flags.json`. This narrows what gets placed into the container's filesystem, though it is not a mechanism for per-key read access control in the Kubernetes API.

## 3. Choosing File Paths: path, mountPath, and subPath

Three easily confused fields:

| Field | Location | How Value Is Interpreted | Example |
| --- | --- | --- | --- |
| `items[].path` | `volumes[].configMap.items[]` | **Relative path inside the volume**, names the projected file | `app/config.yaml` |
| `volumeMounts[].mountPath` | Container | **Absolute path inside the container**, where the volume or part of it attaches | `/etc/shop` |
| `volumeMounts[].subPath` | Container, optional | Attaches only **an existing subpath inside the volume** at mountPath | `app/config.yaml` |

### 3.1. Important Rules for path

`items[].path` is a **relative** path within the volume area, such as `config/app.yaml`. Do not use:

- Absolute paths like `/etc/app.yaml` inside `items[].path`.
- `..` segments to traverse outside the volume.
- Paths pointing outside the volume tree or colliding with other keys.
- Paths with invalid names under API/platform rules.

When you need a file under `/etc/app`, use `mountPath: /etc/app` and `path: config.yaml`; do not set `path: /etc/app/config.yaml`.

**Paths and filenames are case-sensitive** in typical Linux environments. `Config.yaml` and `config.yaml` are two distinct names; if the application reads the wrong case or directory, Kubernetes may mount successfully while the app still reports file not found.

### 3.2. Mounting an Entire Directory

~~~yaml
volumeMounts:
  - name: shop-settings
    mountPath: /etc/shop
    readOnly: true
~~~

This is the most common approach. Kubelet projects selected keys as files in a directory tree. When the ConfigMap changes, kubelet's update mechanism can refresh volume data after a delay, allowing appropriately designed applications to re-read the new version.

However, if the image **already contains files** inside `/etc/shop`, mounting a volume onto that exact directory can **mask the original contents from the image** while the container runs. Files in the image are not deleted; rather, the filesystem tree at the mount point is shadowed by the volume.

For example, if the image has `/etc/shop/certificates/ca.pem` and a ConfigMap volume mounts over the entire `/etc/shop` directory, `ca.pem` may no longer be visible at the expected path. Check mount points and consider a dedicated subdirectory or a clearer configuration layout.

### 3.3. Using subPath to Mount Exactly One File

Suppose a program **must** find its configuration at `/etc/legacy-app.yaml`, while you do not want to mount over all of `/etc`. You can use:

~~~yaml
volumeMounts:
  - name: shop-settings
    mountPath: /etc/legacy-app.yaml
    subPath: app/config.yaml
    readOnly: true
~~~

For a volume with `items[].path: app/config.yaml`, `subPath` references **the projected path inside the volume**. It does not automatically reference key `application.yaml` if that key was remapped via `items`.

This mounts **one specific file**, avoiding masking the entire `/etc` directory.

**Important limitation:** a ConfigMap file mounted via `subPath` **does not receive automatic ConfigMap updates** inside a running Pod under standard projection mechanics. To make the application see a new version through `subPath`, you usually need to **create a new Pod** or roll out the workload so it remounts from current configuration.

Therefore, before using `subPath` for a legacy path, ask whether the application needs hot reload. If runtime updates without restarts are needed, mounting an entire directory at a separate path and configuring the application to read that path is usually simpler.

### 3.4. One Pod Can Mount the Same ConfigMap Both Ways

A container can use **two volumeMounts** referencing the same volume if the mount paths do not conflict:

~~~yaml
volumeMounts:
  - name: shop-settings
    mountPath: /etc/shop
    readOnly: true
  - name: shop-settings
    mountPath: /etc/legacy-app.yaml
    subPath: app/config.yaml
    readOnly: true
~~~

With this setup, after updating the ConfigMap:

1. `/etc/shop/app/config.yaml` will reflect the new content **after a delay**.
2. `/etc/legacy-app.yaml` will still retain the old content because it is mounted via `subPath`.

This is not a random bug: **the two mount methods have different update semantics**. The lab section will observe this exact phenomenon.

## 4. File Permissions: defaultMode and mode

Placing a file at the right path is not enough: the process inside the container must also have permission to read it. Kubernetes lets you configure Unix-style permission bits on projected ConfigMap files:

- `volumes[].configMap.defaultMode`: default mode applied to volume files that do not specify an individual mode.
- `volumes[].configMap.items[].mode`: override mode for a specifically selected file.

Example:

~~~yaml
volumes:
  - name: shop-settings
    configMap:
      name: shop-config
      defaultMode: 0444
      items:
        - key: application.yaml
          path: app/config.yaml
          mode: 0400
        - key: logging.properties
          path: logging.properties
          mode: 0444
~~~

### 4.1. Reading Octal Modes

| Mode | File Owner | Group | Others | Common Interpretation |
| --- | --- | --- | --- | --- |
| `0644` | read/write | read | read | Common default for ConfigMap files |
| `0444` | read | read | read | Any identity can read per filesystem permissions |
| `0400` | read | — | — | Only owner has read bit |
| `0440` | read | read | — | Owner and group have read bit |
| `0640` | read/write | read | — | Has write bit for owner in mode, **does not make ConfigMap volume writable** |

Here the numbers represent **Unix filesystem permission bits**, not Kubernetes role names. Actual owner/group must be verified inside the container; do not assume every driver or securityContext shares identical ownership behavior.

In Kubernetes YAML manifests, users normally write `defaultMode: 0444` or `mode: 0400` in **octal notation**. When represented in JSON or read back from the Kubernetes API in decimal, the corresponding values appear as `292` for `0444` and `256` for `0400`. **Do not mistake a displayed value of 292 for permission 0292**.

In YAML files, the parser implementation governs how numeric literals are interpreted. If manipulating JSON, use the corresponding **decimal** value—do not write digits 8/9 as octal codes. Some manifest management tools also convert numeric formats when rendering; verify the object accepted by the API and actual file permissions.

### 4.2. Mode Is File Permission, Not Volume Writability

A ConfigMap volume is provided by Kubernetes as a **read-only source**. Therefore:

~~~yaml
defaultMode: 0644
~~~

does not mean the application can successfully modify that file. A write bit in the mode cannot turn a read-only mount into writable storage. If you try:

~~~bash
kubectl -n NAMESPACE_NAME exec POD_NAME -- sh -c 'echo edited >> /etc/shop/logging.properties'
~~~

the application normally receives an error like `Read-only file system`. This is **by design** for ConfigMap projection, not an owner/group error.

Similarly, `volumeMounts[].readOnly: true` clearly expresses intent and improves configuration readability, yet the ConfigMap source itself remains read-only. Do not use `readOnly: false` as a trick to make a ConfigMap writable.

### 4.3. Mode 0400 Can Block Non-Root Applications

A common error:

~~~text
Projected file:
  owner: root
  mode: 0400

Container process:
  uid: 10001
  gid: 10001

Application opens /etc/shop/app/config.yaml:
  Permission denied
~~~

Mode `0400` grants the read bit only to the **owner**. If kubelet creates the file owned by UID 0 and the process runs as UID 10001, the application may fail to read it even though both the ConfigMap and Pod exist.

To resolve following least-privilege principles:

1. Determine the actual running UID/GID via `id` or container metadata.
2. Check owner/group/mode of the **target file itself** (avoid inferring from symlinks).
3. Consider `0444` for **completely non-secret configuration** that multiple UIDs need to read, if permitted by policy.
4. If group-only read access is needed, evaluate `0440` and group/`fsGroup` mechanisms appropriate for the volume type and environment.
5. Do not switch the whole container to root and do not open permissions arbitrarily just to mask manifest mistakes.

**`fsGroup` is not a magic "fix all permissions" button.** How kubelet/drivers handle ownership and permissions can vary by volume type and version. For critical configurations, verify using a real Pod on the target cluster rather than guessing.

### 4.4. Why Does ls -l Sometimes Look Confusing?

Kubernetes commonly uses an **atomic writer** mechanism to project ConfigMap volumes. Inside, symlinks such as `..data` may appear, with key files pointing via symlinks to the actual data version.

As a result, `ls -l` can display permissions of the **symlink** (which often looks world-accessible), differing from permissions of the **target file**. In labs, prefer:

~~~bash
kubectl -n NAMESPACE_NAME exec POD_NAME -- ls -lL /etc/shop/app/config.yaml
kubectl -n NAMESPACE_NAME exec POD_NAME -- stat -L -c '%a %u:%g %n' /etc/shop/app/config.yaml
~~~

`stat`/`ls` commands depend on utilities present in the image; BusyBox in the lab includes suitable utilities. Distroless images may lack a shell or `stat`; in that case use an authorized debug image, ephemeral container per RBAC, or another observation method instead of modifying production images arbitrarily.

## 5. Key Selection Can Fail at Pod Creation Time

When `items` is declared and the ConfigMap has key:

~~~yaml
data:
  application.yaml: |
    mode: staging
~~~

but the volume requests:

~~~yaml
items:
  - key: missing-key
    path: app/config.yaml
~~~

by default Kubernetes **cannot set up the projection for the requested key**. The Pod can get stuck in container creation, with Events showing volume setup failures such as `FailedMount` or a missing-key message.

### 5.1. What Does optional: true Change?

A ConfigMap volume can declare:

~~~yaml
volumes:
  - name: optional-settings
    configMap:
      name: optional-app-config
      optional: true
~~~

When an optional ConfigMap does not yet exist, the Pod can still be created without projected files from that source. For selected keys that do not exist, `optional` can omit creating the missing entry instead of blocking the mount.

**Do not set `optional: true` on mandatory application configuration just to get a Pod to Running.** The application may silently run with wrong defaults or read a missing file. If configuration is essential, let errors surface clearly and design proper health checks and alerts.

### 5.2. Common Scenarios

| Scenario | Behavior / Risk | How to Verify |
| --- | --- | --- |
| ConfigMap missing in Pod's namespace | Volume fails to set up when source is required | `kubectl -n NS_NAME get configmap CM_NAME` and `describe pod` |
| `items[].key` misspelled | File not created or mount fails | `kubectl get cm -o yaml`, Pod Events |
| `items[].path` invalid | Manifest may be rejected by API validation | Dry-run, validation message |
| Two items share the same target path | Collision risk, invalid configuration | Inspect each `items` entry and schema validation |
| App path differs from `mountPath + path` | Pod Running but app does not see file | `kubectl exec ... ls`, app logs |
| Mounted onto directory with existing image files | Original files masked at mount point | Check manifest, image layout, and mount |
| File mode 0400 and non-root process | `Permission denied` | `id`, `stat -L`, securityContext |
| Using `subPath` and updating ConfigMap | File does not auto-update in running Pod | Compare directory volume vs. subPath mount |
| App reads config only once at startup | File updates yet process retains old values | Reload/restart logic, app config logs |

To inspect details:

~~~bash
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp
kubectl -n NAMESPACE_NAME get configmap CONFIGMAP_NAME -o yaml
~~~

In multi-replica systems, one failing Pod does not mean other replicas are failing too. Confirm Pod template, namespace, ConfigMap version, and individual Pod status before making fixes.

## 6. Updating ConfigMap: Why Do Files Not Change Immediately?

ConfigMap is an API object; `kubectl apply` on a new ConfigMap only updates data in the API. Running Pods see new values depending on the **consumption method** and kubelet's sync mechanism.

| How Config Enters Container | When ConfigMap Changes | Action Usually Needed by App |
| --- | --- | --- |
| **Mount ConfigMap as full volume/directory** | Projected files usually update **after a delay** | Re-read file or reload configuration |
| **Mount single file via `subPath`** | Does not auto-receive projection updates in running Pod | Create new Pod / rollout to remount |
| **`env`/`envFrom` from ConfigMap** | Running process's environment variables **do not change** | Create new Pod / rollout |
| **App calls API itself to get ConfigMap** | Depends on watch/poll logic and app permissions | Handle cache, versioning, and API errors |
| **Copy ConfigMap to emptyDir during init** | Copy in emptyDir does not change when source changes | Re-sync/re-copy process or restart |

### 6.1. Volume Update Latency

Kubelet periodically syncs projected volumes and may use caching/watching for ConfigMaps. Observed latency typically equals **kubelet's sync period plus data/cache propagation latency**. There is no guarantee that all Pods switch contents immediately after `kubectl apply` returns success.

For applications requiring live updates:

- Mount the volume into a dedicated directory, avoiding `subPath`.
- Design the application with a re-read/reload mechanism (file polling, watcher, SIGHUP, or reload API depending on framework).
- Avoid assuming a per-file watcher receives direct in-place write events: the atomic writer may swap **symlinks/paths to a new version** instead of modifying files in place.
- Test what happens if a reload occurs between two updates, especially with multiple interdependent files.

If the application only reads configuration on startup, **the file changing is not enough**; the app will keep using old values until restarted or reloaded.

### 6.2. Consistent Config Versions Across Multiple Pods

If a Deployment has three Pods, editing a ConfigMap does not guarantee all three read the new values **simultaneously**. For a window of time, Pods using old config and Pods seeing new config can coexist.

When config changes affect protocols, schemas, routes, or flags that cannot be mixed, a more controllable governance approach is:

1. Create ConfigMaps by **version or content hash**.
2. Update the Pod template to reference that exact ConfigMap name.
3. RollingUpdate guided by readiness and availability constraints.
4. Observe new Pods and roll back by explicit version if needed.

Do not expect updating a same-named ConfigMap to act like an atomic transaction across every Pod in a Deployment.

### 6.3. Immutable ConfigMap

A ConfigMap can be created with:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config-v1
immutable: true
data:
  application.yaml: |
    mode: staging
~~~

When `immutable: true`, `data`/`binaryData` of that object cannot be edited, nor can immutability be "toggled back" to continue editing the same object. When configuration changes are needed, create a **new ConfigMap name**, update the workload to reference it, and roll out Pods.

The benefit of versioned management is being able to correlate a Pod template with the configuration content at deployment time. However, you need a cleanup workflow for old ConfigMap versions once you are sure no workloads depend on them.

## 7. Lab: Selecting Two Keys and Changing Paths

This lab uses namespace `configmap-lab` and image `busybox:1.36`. You will create a **three-key** ConfigMap, yet the Deployment mounts only **two keys** at chosen paths. Then you will check file modes and update the ConfigMap to see the difference between directory mount and `subPath`.

### 7.1. Prerequisites and Safety Scope

You need:

- A test cluster able to pull `busybox:1.36` or an approved image mirror.
- Permission to create/delete a namespace or an assigned lab namespace, create ConfigMaps and Deployments, read Pods, and run `exec`.
- Never use a ConfigMap name serving production applications.
- Use only **dummy** config contents, containing no tokens, passwords, or private keys.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace configmap-lab
~~~

The last command may return `NotFound`, which is expected if the namespace has not been created yet. If the name already exists and is not under your management, **do not delete or reuse it**. Once you have confirmed the right test cluster:

~~~bash
kubectl create namespace configmap-lab
kubectl auth can-i create configmaps -n configmap-lab
kubectl auth can-i create deployments -n configmap-lab
kubectl auth can-i create pods/exec -n configmap-lab
~~~

If permissions are lacking, stop write steps and ask an administrator to grant an appropriate namespace/permissions; do not use cluster-admin just to practice ConfigMaps.

### 7.2. Create a Three-Key ConfigMap

Save as `shop-config-v1.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
data:
  application.yaml: |
    app:
      name: shop
      greeting: hello-v1
  logging.properties: |
    level=INFO
    format=json
  feature-flags.json: |
    {"checkoutV2": false}
~~~

Apply and verify:

~~~bash
kubectl -n configmap-lab apply -f shop-config-v1.yaml
kubectl -n configmap-lab get configmap shop-config -o yaml
~~~

The ConfigMap has **three keys** in the API. We will **select exactly two keys** to inject into the container.

### 7.3. Deployment Mounting Two Keys, with Mode and subPath

Save `configmap-reader.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: configmap-reader
spec:
  replicas: 1
  selector:
    matchLabels:
      app: configmap-reader
  template:
    metadata:
      labels:
        app: configmap-reader
    spec:
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "configmap-reader started"
              while true; do sleep 3600; done
          volumeMounts:
            - name: selected-config
              mountPath: /etc/shop
              readOnly: true
            - name: selected-config
              mountPath: /etc/legacy-app.yaml
              subPath: app/config.yaml
              readOnly: true
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
      volumes:
        - name: selected-config
          configMap:
            name: shop-config
            defaultMode: 0444
            items:
              - key: application.yaml
                path: app/config.yaml
                mode: 0400
              - key: logging.properties
                path: logging.properties
                mode: 0444
~~~

Points to note:

| Item | Result |
| --- | --- |
| `items[0].key` | Selects `application.yaml` |
| `items[0].path` | Renames/re-paths to `app/config.yaml` |
| `items[0].mode` | Sets target file mode to `0400` |
| `items[1].key` | Selects `logging.properties` |
| `items[1].path` | Places file at `logging.properties` |
| `defaultMode` | Applies `0444` to files without an individual `mode` |
| `feature-flags.json` | Not listed in `items`, so excluded from projection |
| `mountPath: /etc/shop` | Mounts the entire selected file tree |
| `subPath: app/config.yaml` | Mounts only this file at `/etc/legacy-app.yaml` |

The BusyBox container in the lab runs with the image's default privileges and without `runAsNonRoot`, so it can read a `0400` file in normal circumstances. **Do not copy mode `0400` into a non-root production application without checking UID/GID and actual file permissions.**

Apply:

~~~bash
kubectl -n configmap-lab apply -f configmap-reader.yaml
kubectl -n configmap-lab rollout status deployment/configmap-reader --timeout=120s
kubectl -n configmap-lab get deployment,pods -o wide
~~~

### 7.4. Verify Where Files Appear

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -la /etc/shop
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -la /etc/shop/app
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/logging.properties
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/legacy-app.yaml
~~~

Expected:

~~~text
/etc/shop/app/config.yaml
  app:
    name: shop
    greeting: hello-v1

/etc/shop/logging.properties
  level=INFO
  format=json

/etc/legacy-app.yaml
  (same content greeting hello-v1 at Pod creation time)
~~~

Check the excluded key:

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- sh -c 'test ! -e /etc/shop/feature-flags.json && echo "feature-flags.json not projected"'
~~~

**PASS:** prints `feature-flags.json not projected`. The key remains in the ConfigMap API yet is **not mounted into the container** because it is omitted from `items`.

### 7.5. Verify Actual Permissions

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- id
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -lL /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- ls -lL /etc/shop/logging.properties
kubectl -n configmap-lab exec deployment/configmap-reader -- stat -L -c '%a %u:%g %n' /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- stat -L -c '%a %u:%g %n' /etc/shop/logging.properties
~~~

Expected mode of `app/config.yaml` corresponds to `400` and `logging.properties` corresponds to `444` as displayed by `stat`. If you observe something different, check API-accepted mode, ownership, securityContext, volume type, and kubelet version; do not look only at the symlink from `ls -l`.

Try writing to the ConfigMap volume **on the lab Pod**:

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- sh -c 'echo changed >> /etc/shop/logging.properties'
~~~

**PASS for read-only behavior:** the command fails with an unwritable error. `defaultMode: 0444` or `mode: 0400` controls file permissions; the volume source being read-only is **a separate constraint**.

## 8. Lab: Updating ConfigMap and Comparing subPath

### 8.1. Create Data Version v2

Save `shop-config-v2.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
data:
  application.yaml: |
    app:
      name: shop
      greeting: hello-v2
  logging.properties: |
    level=DEBUG
    format=json
  feature-flags.json: |
    {"checkoutV2": true}
~~~

The v2 file has the **same ConfigMap name** in the same namespace and replaces the data. Do not use `immutable: true` in this lab because the goal is to observe updates.

~~~bash
kubectl -n configmap-lab apply -f shop-config-v2.yaml
kubectl -n configmap-lab get configmap shop-config -o yaml
~~~

After allowing time for kubelet to sync (which may take multiple sync/cache cycles), inspect:

~~~bash
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/app/config.yaml
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/shop/logging.properties
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/legacy-app.yaml
~~~

Expected:

| Path | After ConfigMap Update, Before Creating New Pod |
| --- | --- |
| `/etc/shop/app/config.yaml` | Eventually switches to `greeting: hello-v2`, if volume sync works normally |
| `/etc/shop/logging.properties` | Eventually switches to `level=DEBUG` |
| `/etc/legacy-app.yaml` | **Still holds `hello-v1`** because it is mounted via `subPath` |
| `/etc/shop/feature-flags.json` | Still **absent** because it is not in `items` |

**Do not conclude it failed if the standard volume file still shows v1 right after `kubectl apply`.** Updates are eventual; keep observing or check kubelet status if it takes too long. The key step of this exercise is comparing the two paths **after the directory mount has updated**.

### 8.2. When subPath Also Needs to See v2

Since a Deployment manages the Pod, you can trigger a rollout (only in the lab namespace):

~~~bash
kubectl -n configmap-lab rollout restart deployment/configmap-reader
kubectl -n configmap-lab rollout status deployment/configmap-reader --timeout=120s
kubectl -n configmap-lab exec deployment/configmap-reader -- cat /etc/legacy-app.yaml
~~~

The new Pod remounts contents from the current ConfigMap, so `/etc/legacy-app.yaml` will show `hello-v2` if the rollout and mount succeed.

**Note:** `rollout restart` modifies Pods. In production, perform it only according to the update process and proper availability strategy; restarts can cause disruption if replica count/readiness/termination are not properly designed.

### 8.3. Evaluating Lab Results

| Test | PASS | Meaning |
| --- | --- | --- |
| Selected files | Only two keys have corresponding files | `items` filters keys |
| Re-pathing | `application.yaml` appears at `app/config.yaml` | `items[].path` determines position in volume |
| File permissions | Two files have configured modes | `mode` overrides `defaultMode` |
| Writing to volume | Fails as expected | ConfigMap is a read-only source |
| Directory mount update | Eventually reads v2 | Projection is updated by kubelet over time |
| `subPath` mount update | Still reads v1 in old Pod | `subPath` does not hot reload |
| New Pod rollout | `subPath` reads v2 | New Pod created to remount new config |

If you lack permission to create Deployments, have no image registry, or lack `exec` under RBAC, record `BLOCKED` with the reason. Do not claim runtime verification if you only read the manifests.

## 9. Applications That Must Modify Config Files: Copying to emptyDir

Many legacy applications need to modify certain configuration values at startup, such as generating files from templates using runtime parameters. **Never write back to a ConfigMap volume.** An appropriate pattern is:

1. Mount the ConfigMap read-only at `/config-source`.
2. Have an init container **copy** needed files to an `emptyDir`.
3. Have the application container mount `emptyDir` at a writable working directory.
4. The application modifies the copy without touching the original ConfigMap.

Illustrative Pod spec snippet:

~~~yaml
spec:
  volumes:
    - name: source-config
      configMap:
        name: shop-config
        items:
          - key: application.yaml
            path: application.yaml
    - name: writable-config
      emptyDir: {}
  initContainers:
    - name: prepare-config
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cp /source/application.yaml /writable/application.yaml
      volumeMounts:
        - name: source-config
          mountPath: /source
          readOnly: true
        - name: writable-config
          mountPath: /writable
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: writable-config
          mountPath: /etc/shop
~~~

This is **not yet a complete Pod**, because `apiVersion`, `kind`, and `metadata` must be added to deploy it. The copy in `emptyDir` is temporary data scoped to the **Pod lifecycle**; when the Pod is replaced, the init container runs again to produce a fresh copy.

**Updating the source ConfigMap does not automatically update the copy in emptyDir.** If reload is needed, there must be a sync mechanism between the source volume and writable volume, or a Pod rollout. The design must clarify when a fresh copy is taken and avoid multiple containers writing configuration concurrently without synchronization.

If running non-root, the init container must create files with appropriate UID/GID/mode so the main container can read/write them. Do not solve this with a blanket `chmod 777` for all files; grant least-privilege permissions according to actual owner/group.

## 10. Using ConfigMap via Environment Variables: When File Permissions Do Not Apply

Not every application reads configuration from files. For example:

~~~yaml
containers:
  - name: app
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    env:
      - name: LOG_LEVEL
        valueFrom:
          configMapKeyRef:
            name: shop-config
            key: log-level
~~~

In the case of `env.valueFrom.configMapKeyRef`:

- `key` selects the **value** placed into the environment variable and creates no files in the container.
- `items[].path`, `defaultMode`, and `volumeMounts` **are not involved**.
- The environment variable value in the current process does not change when the ConfigMap is updated; a new Pod/restart is needed to get the new version.
- Key `log-level` must actually exist in the corresponding ConfigMap (this example only illustrates structure; the lab ConfigMap does not have that key).

`envFrom.configMapRef` can load multiple keys as environment variables according to valid naming rules; keys invalid as environment variables may be skipped with a warning Event. Therefore **do not assume a dotted key such as `logging.properties` will become an environment variable read by the app as intended**. For YAML/properties file configurations, volumes are usually clearer and less dependent on environment variable naming rules.

### 10.1. Choosing File vs. Environment Variable?

| Need | Typically Suitable Consumption Method |
| --- | --- |
| Multi-line files: YAML, JSON, properties | ConfigMap volume, using `items` to select keys and filenames |
| A few simple application parameters | `env`, or `envFrom` if framework fits |
| Need file hot reload and app has a watcher | Directory mount, avoid `subPath` and design reload |
| Need file at an exact legacy path | `subPath`, but expect rollouts on updates |
| Need to edit config at runtime | Copy to `emptyDir` or suitable writable config method |
| Sensitive data | Secret or external secret manager, do not use ConfigMap |

## 11. Designing Access Permissions Under Least Privilege

When production applications have multiple containers or run non-root, choosing keys/paths/modes impacts both **data safety** and **operability**.

### 11.1. Mount Only Truly Needed Keys

If a ConfigMap holds configurations for two services, container A should not receive files used only by container B unnecessarily. You can use two volumes referencing the **same ConfigMap** while selecting different `items`, then mount into each respective container.

~~~yaml
volumes:
  - name: api-settings
    configMap:
      name: shared-config
      items:
        - key: api.yaml
          path: config.yaml
  - name: worker-settings
    configMap:
      name: shared-config
      items:
        - key: worker.yaml
          path: config.yaml
~~~

This is an illustrative snippet in `spec.volumes`; each container picks the right volume in `volumeMounts`. This reduces unnecessary files appearing in a container's filesystem, though it does not replace RBAC on the ConfigMap API or sandbox isolation between containers in the same Pod.

### 11.2. Choosing Mode by Data Type and UID

Non-secret configuration read by multiple non-root containers can use mode `0444` if policy permits. If only one UID needs read access, a tighter mode like `0400` can work **when actual ownership matches that UID**. If group read access is needed, `0440` is a permission option, though UID/GID and `fsGroup` behavior must be verified.

Do not set an overly strict mode and then quietly run the container as root. Conversely, do not open `0777` hoping to fix every error: ConfigMap remains read-only, and overly broad permissions may violate application policies.

### 11.3. ConfigMap Is Not a Security Boundary

Selecting only a subset of `items` does not make the remaining keys "secret" in the API. Anyone permitted to read the ConfigMap can still see the entire object's contents. If a key requires confidentiality, **remove it from the ConfigMap and manage it with an appropriate secret mechanism**.

Avoid pasting `kubectl get cm -o yaml` into public logs/tickets before reviewing its contents. Even though ConfigMap is designed for non-sensitive data, operational mistakes can still cause users to accidentally place credentials inside one.

### 11.4. Preventing Configuration Drift

In systems using GitOps/Helm/Kustomize, editing ConfigMaps directly via `kubectl edit` can be overwritten by the management tool. A stable operational workflow:

1. Identify the managed configuration source.
2. Edit contents and file permissions in the source manifest.
3. Review `items`, `path`, `mode`, and the paths read by the application.
4. Deploy via revision/rollout suited to the application's hot-reload capabilities.
5. Observe readiness, config error logs, and actual version.

For high-impact configurations, include the config version/hash in the Pod template or ConfigMap name so each change leaves a clear trail, preventing three replicas from accidentally running three incompatible versions.

## 12. Diagnosing from Symptoms to Root Cause

When a Pod fails to start or fails to read a file, distinguish **Kubernetes projection errors**, **path errors**, **filesystem permission errors**, and **application reload logic errors**.

~~~mermaid
flowchart TD
    A["App reports failure to read configuration"] --> B{"Is Pod running?"}
    B -->|No| C["Check ConfigMap exists,<br/>items.key, and FailedMount Events"]
    B -->|Yes| D{"Is file at expected path?"}
    D -->|No| E["Compare mountPath + items.path,<br/>subPath, and namespace"]
    D -->|Yes| F{"Is file readable?"}
    F -->|No| G["Check mode, owner, UID/GID,<br/>readOnly, and securityContext"]
    F -->|Yes| H{"Is content up to date?"}
    H -->|No| I["Check kubelet sync,<br/>subPath/env, and app reload"]
    H -->|Yes| J["Check schema, parser,<br/>and application semantics"]
~~~

### 12.1. Safe Read-Only Command Set

~~~bash
kubectl config current-context
kubectl -n NAMESPACE_NAME get configmap CONFIGMAP_NAME -o yaml
kubectl -n NAMESPACE_NAME get deployment DEPLOYMENT_NAME -o yaml
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp
~~~

Commands that read ConfigMaps can display all non-secret values; review before sharing output. If projected files contain sensitive values by mistake, fix the source, rotate exposed credentials, and handle the incident appropriately.

### 12.2. Inspecting Paths and Permissions Inside the Container

For images with a shell:

~~~bash
kubectl -n NAMESPACE_NAME exec POD_NAME -c CONTAINER_NAME -- id
kubectl -n NAMESPACE_NAME exec POD_NAME -c CONTAINER_NAME -- ls -la /etc/shop
kubectl -n NAMESPACE_NAME exec POD_NAME -c CONTAINER_NAME -- ls -lL /etc/shop/app/config.yaml
kubectl -n NAMESPACE_NAME exec POD_NAME -c CONTAINER_NAME -- cat /etc/shop/app/config.yaml
~~~

`exec` commands require corresponding RBAC (in many setups, `create` permission on the `pods/exec` subresource). Do not escalate your privileges if you lack permission to debug production.

### 12.3. Troubleshooting Decision Table

| Symptom | Likely Root Cause | Remediation |
| --- | --- | --- |
| Pod stuck in `ContainerCreating`, with `FailedMount` | Missing ConfigMap or missing required key | Fix CM name/key/namespace, check `optional` |
| API rejects manifest | Invalid `items.path`, malformed mount structure, or out-of-range mode | Fix YAML, dry-run, and reapply |
| Pod Running but file missing | Wrong `mountPath`/`items.path`, key excluded from `items` | Inspect Pod spec, `ls`, and app path |
| `Permission denied` | Mode `0400`, mismatched UID/GID, or other policy | `id`, `stat -L`, securityContext, fsGroup |
| `Read-only file system` when app writes file | Writing directly to a ConfigMap volume | Use `emptyDir`/PVC for writable files |
| ConfigMap file updates yet app uses old config | Process only reads at startup | Design reload or controlled rollout |
| File via `subPath` does not change | Projection limitation of subPath | Recreate Pod; avoid subPath if hot reload is needed |
| Some replicas have new value, others old | Kubelet updates asynchronously, apps do not reload simultaneously | Manage versions and roll out via Pod template |
| Image files "disappear" after mount | Volume masks original directory | Move mountPath to a dedicated directory or mount only a file |
| ConfigMap has right data yet parser fails | Invalid content schema/syntax even with right key/path | Validate YAML/JSON/properties in CI, test startup |
| `immutable` blocks ConfigMap edits | ConfigMap declared immutable | Create a new name/version and update workload |

## 13. Applied Exercises

1. **Path joining:** a Pod mounts a volume at `/etc/service`, and `items` contains `key: config.yaml` and `path: conf/runtime.yaml`. From which absolute path does the application read the file?
2. **Key filtering:** a ConfigMap has three keys `a.yaml`, `b.yaml`, `c.yaml`, while `items` selects only a and b. Where does key c still exist and can the container see it through that volume?
3. **SubPath:** in `items`, key `app.properties` is mapped to `config/application.properties`. If you want to mount only this file at `/opt/app/app.properties`, what must `subPath` be set to?
4. **Permission:** a projected file has mode `0400` and owner UID 0; the app runs as UID 10001. Why might the app get `Permission denied`? Propose two fixes without running the whole app as root.
5. **Read-only:** why does `defaultMode: 0644` not make a ConfigMap volume writable?
6. **Updates:** editing ConfigMap from v1 to v2. Why can a directory mount pick up v2 slowly while a `subPath` mount keeps v1?
7. **Application reload:** the file shows `hello-v2` after an update yet the API still returns `hello-v1`. Where could the bug lie outside Kubernetes?
8. **Security:** why is omitting key `api-token` from `items` not enough to protect the token if it remains stored in the ConfigMap?
9. **Immutable:** an `immutable: true` ConfigMap is used by a Deployment. When values need to change, why does managing a new name/version make more sense than trying to edit the old object?
10. **Mount masking files:** an image has `/etc/shop/default.yaml`, and a ConfigMap is mounted over all of `/etc/shop`. Why might the original file no longer appear inside the container?
11. **Multiple replicas:** three Pods of the same Deployment mount a ConfigMap, yet during an update only one Pod reads the new content. Is this necessarily a kubelet bug?
12. **Writable config:** an application must generate a final configuration file from a ConfigMap template. Describe the two volumes and the role of an init container suited for this.

### Reference Answers

- **Question 1:** `/etc/service/conf/runtime.yaml`.
- **Question 2:** c remains in the ConfigMap API; it is not projected into the volume when omitted from `items`.
- **Question 3:** `config/application.properties`, because `subPath` references the projected path inside the volume, not the original key name.
- **Question 4:** the read bit is only granted to owner UID 0; appropriate mode/group and verified UID/GID or a different mount/file-permission design are needed.
- **Question 5:** ConfigMap is a read-only volume source; mode controls file permissions and does not alter its read-only nature.
- **Question 6:** projection updates are eventual; `subPath` is a bind mount to the initial file version and does not follow new projections.
- **Question 7:** the application may cache/parse config at startup, lack reload support, or fail during reload.
- **Question 8:** anyone with ConfigMap API read permission can still see the key, even if it is not mounted into a container.
- **Question 9:** immutable forbids modifying data or reversing immutability; using a new object and rolling out is easier to trace.
- **Question 10:** the mount masks the image's file tree at the mount point; switch mount directory or select a single file with subPath accepting the update trade-off.
- **Question 11:** not necessarily; kubelet and applications update asynchronously across Pods.
- **Question 12:** read-only ConfigMap volume as source, `emptyDir` as writable destination; init container copies/transforms, and app reads the copy.

## 14. Checklist Before Taking ConfigMap Volumes to Production

| Check Item | How to Do It | Desired Result |
| --- | --- | --- |
| Right cluster/namespace | `kubectl config current-context` and `-n` flag | No referencing wrong ConfigMap |
| ConfigMap source exists | `kubectl -n NS_NAME get cm CM_NAME` | Right name, namespace, and version |
| Mount only needed keys | Review `configMap.items[]` | No extraneous files placed in container |
| Exact key names | Cross-check `data`/`binaryData` | No missing keys or case mismatches |
| Correct paths | Join `mountPath` with `items[].path` | Application locates files |
| Do not mask key image files | Check mount directory | Do not break existing config/library paths |
| Appropriate file permissions | `defaultMode`/`mode`, `id`, `stat -L` | Non-root container can read without overly broad permissions |
| Clear update strategy | Directory mount, `subPath`, env, or copy | Know whether hot reload or rollout is needed |
| No sensitive data | Review ConfigMap and pipeline | Secrets live in proper secret mechanisms |
| Valid config contents | Validate schema/YAML/JSON/properties in CI | Avoid Ready Pods with failing app parsers |
| Versioned rollout when needed | ConfigMap name/hash + Pod template | Rollback capability and traceability |
| Monitor after rollout | Pod readiness, logs, and business metrics | Confirm new config actually takes effect |

## 15. Cleaning Up the Lab

When finished, confirm namespace `configmap-lab` contains only your resources:

~~~bash
kubectl -n configmap-lab get deployment,pods,configmaps
kubectl -n configmap-lab get pvc
kubectl -n configmap-lab get events --sort-by=.lastTimestamp
~~~

If you only want to clean up the two lab resources without **deleting a shared namespace**:

~~~bash
kubectl -n configmap-lab delete deployment configmap-reader --ignore-not-found
kubectl -n configmap-lab delete configmap shop-config --ignore-not-found
~~~

If `configmap-lab` was created solely by you, contains no resources outside this lab, and you have reviewed everything that needs keeping, you can delete the namespace:

~~~bash
kubectl delete namespace configmap-lab
~~~

**Note:** deleting a namespace is a destructive operation affecting many namespaced resources, not just Deployments and ConfigMaps. `kubectl get all` does not list all Secrets, PVCs, and custom resources. Never delete a namespace containing others' data/workloads; if the lab was run in a shared namespace, delete only the two resources you own when they are no longer used.

## Key Takeaways

When mounting a ConfigMap as files, **`spec.volumes[].configMap.name` chooses the ConfigMap in the Pod's namespace; `items[].key` selects keys; `items[].path` sets the file's relative path; and `volumeMounts[].mountPath` determines where the volume appears in the container**. `defaultMode` and `items[].mode` specify file permissions, yet ConfigMap volumes **remain read-only** and effective permissions also depend on UID/GID, ownership, and securityContext. Mounting an entire directory can receive ConfigMap updates after a delay, whereas `subPath` does not auto-update files in a running Pod; applications that only read config at startup still need reload or rollout. Choosing the right keys, paths, permissions, and update strategy keeps application configuration consistent, diagnosable, and safe, without **turning ConfigMaps into Secrets or writable data stores**.
