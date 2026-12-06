# Projected Volumes Combining Config, Secrets, Metadata, and Tokens

A Java application running in a Pod needs four categories of information at startup and during operation: **non-sensitive configuration** such as feature flags, **secrets** such as connection credentials, **metadata of the Pod itself** such as name and namespace, and a **service account token** to authenticate to a system that only accepts tokens with a specific audience. If each source is mounted into a separate directory, application configuration becomes scattered and access permissions harder to manage. Kubernetes provides **projected volumes** to aggregate supported sources into **a single read-only file tree** inside the container.

For example, the application can read:

~~~text
/var/run/app-context/
├── config/
│   └── application.properties
├── secrets/
│   └── api-key
├── meta/
│   ├── pod-name
│   ├── namespace
│   └── labels
└── identity/
    └── token
~~~

These files have **different data sources and lifecycles**, even though they sit under one mount path: ConfigMaps/Secrets are updated by Kubernetes; `downwardAPI` reflects permitted Pod metadata; `serviceAccountToken` is a short-lived token provided via TokenRequest and rotated by the kubelet. Placing them together does not mean all contents change simultaneously, have identical security sensitivity, or are automatically reloaded by the application.

This lesson belongs to the **Ephemeral Volumes** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, while practicing deployment, updates, monitoring, and troubleshooting according to **desired state** and safe operations principles.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what a **projected volume** is and why it belongs to volumes tied to the Pod lifecycle rather than replacing persistent storage.
- Distinguish the four core sources: **configMap**, **secret**, **downwardAPI**, and **serviceAccountToken**.
- Write **volumes[].projected.sources** and **volumeMounts** to organize sources into a readable file tree without path collisions.
- Understand **items.key**, **items.path**, **defaultMode**, **mode**, **optional**, and namespace constraints.
- Distinguish volume-level ConfigMap/Secret file updates from application-level config loading; know the limitations of **subPath**.
- Understand `downwardAPI` via **fieldRef** and **resourceFieldRef**, which metadata fields can be reflected, and when values change.
- Describe TokenRequest, **audience**, **expirationSeconds**, token rotation, ServiceAccount permissions, and credential exposure risks.
- Distinguish an **explicitly projected** token from an **automounted** token per Pod/ServiceAccount settings.
- Design file read permissions using UID/GID, **fsGroup**, `defaultMode`, read-only filesystems, and mount scoping.
- Practice a low-privilege Pod using all four sources, **without printing Secrets or tokens to logs**, and safely verify file updates.
- Diagnose **FailedMount**, missing ConfigMap/Secret/keys, wrong paths/modes, unreadable tokens, non-refreshing config, and apps failing to reload.
- Know when to use **emptyDir**, a PVC, CSI ephemeral, or another secret-management tool instead of a projected volume.

## 2. What Problem Does a Projected Volume Solve?

A **projected volume** is a volume defined in **Pod.spec.volumes** using the **projected** field. The kubelet fetches data from the listed sources and presents them as files inside a single volume for containers that declare a mount.

~~~mermaid
flowchart TD
    CM["ConfigMap app-config"] --> V["Projected volume: app-context"]
    SEC["Secret app-credential"] --> V
    META["Pod Downward API"] --> V
    TOK["ServiceAccount TokenRequest"] --> V
    V --> M["Read-only mount /var/run/app-context"]
    M --> APP["Application container"]
~~~

General configuration example:

~~~yaml
spec:
  volumes:
    - name: app-context
      projected:
        sources:
          - configMap:
              name: app-config
          - secret:
              name: app-credential
          - downwardAPI:
              items:
                - path: pod-name
                  fieldRef:
                    fieldPath: metadata.name
          - serviceAccountToken:
              path: identity-token
              audience: my-audience
              expirationSeconds: 3600
  containers:
    - name: app
      volumeMounts:
        - name: app-context
          mountPath: /var/run/app-context
          readOnly: true
~~~

This is a **Pod.spec** snippet illustrating data sources. Because sources can contain identically named keys, in the lab exercise we will configure **items.path** to separate each group into subdirectories.

**A projected volume does not turn Kubernetes into an application database.** The aggregated files are configuration and identity inputs; application-generated data needs another volume if it must be writable or durably stored.

### 2.1. One Volume, Multiple Sources, One Mount Point

With the traditional approach, a Pod might mount each volume separately:

~~~text
/config -> ConfigMap volume
/secret -> Secret volume
/meta   -> Downward API volume
/token  -> ServiceAccount token volume
~~~

With projection, we can organize:

~~~text
/var/run/app-context/config/...
/var/run/app-context/secrets/...
/var/run/app-context/meta/...
/var/run/app-context/identity/...
~~~

Benefits:

- Provides **one root path** that is easy to configure and control in the application.
- Can select **a subset of keys** from each ConfigMap/Secret rather than projecting everything.
- Easy to name paths clearly to avoid confusing public config with credentials.
- Allows applying appropriate file permissions at the volume/entry level.
- Tokens can be **short-lived projected service account tokens**, instead of copying static credentials into a Secret.

There is a trade-off: if one required source or key is missing, **the entire volume may fail to mount** and block Pod startup. A permission issue on one path can also affect the app if it reads all sources at startup.

### 2.2. Where Projected Volumes Fit Among Volume Types

| Volume type | Primary contents | Lifecycle/semantics |
| --- | --- | --- |
| **projected** | Files from ConfigMap, Secret, downwardAPI, serviceAccountToken, and other sources depending on version | Tied to Pod; kubelet recreates/updates per source, not a place to write data |
| **configMap** | Non-sensitive config | Mounts files from a single ConfigMap |
| **secret** | Sensitive values | Mounts files from a single Secret; requires API/FS protection |
| **downwardAPI** | Pod metadata/resource fields | Exposes information about the Pod itself |
| **emptyDir** | Temporary workspace/cache for Pod writes | Created when Pod is assigned to node; exists for Pod lifecycle on node |
| **PVC / PersistentVolume** | Data requiring durable retention per storage backend | Storage lifecycle decoupled from Pod per policy |
| **generic ephemeral volume** | PVC created per Pod | Per-Pod PVC, lifecycle managed by controller |
| **CSI ephemeral volume** | Volume backed by a CSI driver | Depends on driver, source, and individual lifecycle |

**Projected volumes are read-only** and must not be used for logs, uploads, Java heap dumps, Maven caches, lock files, or databases. When an app needs a temporary writable directory, use **emptyDir** or another suitable volume.

### 2.3. Not All Sources Have the Same Security Level

ConfigMaps typically hold non-sensitive data such as feature flags, public URLs, or log levels. Secrets hold credentials and require strict controls. A service account token is a **bearer credential** that can be used to authenticate within its audience and permissions. The Downward API can contain Pod labels/annotations that some organizations use for operational metadata; never put sensitive data into annotations expecting Secret-like protection.

**Sharing a mount directory does not give sources identical access controls, rotation, or SLAs.** Designing which container mounts which volume and the exact file permissions is a mandatory security step.

## 3. Structure of a Pod Projected Volume

The template below clearly separates four path groups:

~~~yaml
volumes:
  - name: app-context
    projected:
      defaultMode: 0440
      sources:
        - configMap:
            name: app-config
            items:
              - key: application.properties
                path: config/application.properties
        - secret:
            name: app-credential
            items:
              - key: api-key
                path: secrets/api-key
        - downwardAPI:
            items:
              - path: meta/pod-name
                fieldRef:
                  fieldPath: metadata.name
              - path: meta/namespace
                fieldRef:
                  fieldPath: metadata.namespace
              - path: meta/labels
                fieldRef:
                  fieldPath: metadata.labels
        - serviceAccountToken:
            path: identity/token
            audience: lab-verifier
            expirationSeconds: 3600
            mode: 0440
~~~

This volume has **one unique name** (**app-context**) and **four `sources` entries**. Each entry is responsible for its own data and paths.

### 3.1. `defaultMode` and `mode`

- **projected.defaultMode** sets the default permission mode for files created in the volume when an individual item does not specify its own mode.
- Supported individual items or **serviceAccountToken.mode** can override the default mode.
- Unix permission mode values are typically declared in octal in YAML, e.g., **0440** (read for owner and group, no write/execute).
- In **JSON**, octal notation is not accepted; **octal 0440 equals decimal 288**. Avoid copying an octal number verbatim into JSON as a decimal integer.
- **Volume/file modes do not change the Pod ServiceAccount's permissions**; distinguish UNIX file permissions from Kubernetes RBAC permissions.

In the lab we use **fsGroup** to help non-root containers read files requiring the matching group. Ownership/mode details—especially for `serviceAccountToken` across different platforms—must be verified in practice; never assume from YAML alone that the app can read every file.

### 3.2. `items.key` and `items.path`

Example ConfigMap:

~~~yaml
data:
  application.properties: |
    banner=stable
    feature.enabled=false
  log-level: INFO
~~~

In the projected source:

~~~yaml
configMap:
  name: app-config
  items:
    - key: application.properties
      path: config/application.properties
~~~

**Only the `application.properties` key** is projected, at **config/application.properties**. The **log-level** key does not appear because **items** explicitly selected specific keys.

If **items** is omitted, keys from the source are projected using default rules. This easily causes **path collisions** when multiple sources share key names; for complex configs, explicitly list keys and paths.

The **items.path** path is **relative to the mount root**. Avoid leading slashes, parent traversal via **..**, and duplicate names. Do not rely on source ordering to overwrite colliding paths; that leads to hard-to-observe configurations or rejection by the API/kubelet depending on the case.

### 3.3. Path Structure Does Not Create Independent Security Namespaces

Any container mounting **app-context** can see the mounted paths if UNIX permissions allow. The **config/** and **secrets/** directories are merely organizational, not an RBAC boundary.

If container A should read config but **must not read secrets/tokens**, **do not mount the entire `app-context` into container A** hoping the `secrets/` folder name protects it. Split volumes, split containers, or adjust mounts/permissions according to least privilege.

### 3.4. Projected Files Cannot Be Edited from Inside the Pod

A projected volume is presented **read-only**; the application cannot modify **/var/run/app-context/config/application.properties** and expect the Kubernetes ConfigMap to change.

Update the **ConfigMap/Secret API object or actual identity source**, then wait for the kubelet to refresh the projection; for config, reload within the app. If an app needs to generate modified files, copy non-sensitive data to an **emptyDir** via an appropriate workflow, understanding that the copy **will not update automatically** and secrets must be protected from disk/backups if copied.

## 4. ConfigMap Source: Non-Sensitive Configuration

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: projection-lab
data:
  application.properties: |
    banner=lab-v1
    feature.enabled=true
  log-level: INFO
~~~

ConfigMap is suitable for:

- Feature flags containing no sensitive data.
- Log levels and application parameters.
- Non-sensitive public/internal service URLs.
- Text configs and templates that need no concealment.

**Do not store database passwords, private keys, tokens, or credentials in a ConfigMap** just because it is easy to edit.

### 4.1. Selecting the Right Key with `items`

~~~yaml
sources:
  - configMap:
      name: app-config
      items:
        - key: application.properties
          path: config/application.properties
~~~

If the ConfigMap exists yet the **application.properties** key does not exist, the kubelet may fail to mount the projected volume when the key is required. The Pod can remain waiting for containers with an Event related to **FailedMount**.

### 4.2. `optional` for ConfigMap

~~~yaml
sources:
  - configMap:
      name: optional-features
      optional: true
      items:
        - key: flags.properties
          path: config/flags.properties
~~~

**optional: true** permits a missing source/key under corresponding semantics, preventing the Pod from being blocked over non-mandatory config. However, the application must handle **the file potentially not existing**.

**Do not use `optional=true` to mask missing mandatory configuration** such as DB connection settings without which the app cannot function. In that case, failing fast or `FailedMount` is safer than starting up with dangerous implicit defaults.

### 4.3. Config Changes Do Not Automatically Change App Behavior

When a ConfigMap updates, the kubelet normally refreshes volume data according to its sync mechanism. However:

- This is **not instantaneous**.
- The application must **re-read the file** or use a file watcher/reload hook.
- A Java process that reads config only at startup will continue using old values until restarted/reloaded.
- If mounted via **subPath**, updates from a projected ConfigMap/Secret **are not reflected like in a regular volume mount**.
- With an **immutable: true** ConfigMap, data cannot be modified in place; you need a new object and updated references/rollout by design.

**The kubelet updating files** and **the Java app loading config into memory** are two separate responsibilities.

## 5. Secret Source: Credentials, Yet Not Automatically Invulnerable

A sample Secret **using dummy data only**:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-credential
  namespace: projection-lab
type: Opaque
stringData:
  api-key: demo-only-not-a-real-secret
~~~

**The value here is not a real credential.** In production, do not commit plaintext Secrets to Git; use an appropriate encryption/secret manager/admission workflow.

In the projected volume:

~~~yaml
sources:
  - secret:
      name: app-credential
      items:
        - key: api-key
          path: secrets/api-key
          mode: 0440
~~~

### 5.1. Mounting a Secret into a Pod Does Not Keep It Hidden from Everyone

- Anyone able to read the Pod filesystem via exec/debug/container compromise can read the file if UNIX permissions permit.
- Permission to create Pods in a namespace can allow referencing a Secret in the same namespace even if the ServiceAccount itself lacks **get secrets** RBAC, because the kubelet fetches the Secret for the Pod. **Pod creation permission is itself sensitive**.
- The Secret API normally represents data as **base64** in YAML/JSON; base64 **is not security encryption**.
- Use **encryption at rest**, least-privilege RBAC, auditing, network policies, admission controls, and a secret manager per organizational standards.
- Do not print Secret values to logs, stdout, HTTP responses, support tickets, or metrics labels.
- Do not copy Secrets into a world-readable directory or image layer inside a Dockerfile.

### 5.2. When Is a Secret Updated?

When the Secret API object is updated, the kubelet can refresh projected file contents after sync/cache delay. Still, the application process **must reload/re-read** to pick up new data.

Cases that leave data stale:

- The app reads the Secret only at startup.
- An open file descriptor is held across symlink swaps and never reopened.
- The volume is mounted via **subPath**.
- The Secret is declared immutable or is overwritten with an old version by GitOps/a controller.
- The Pod/kubelet encounters API sync failures.

Do not design critical credential rotation assuming files change instantaneously and all connection pools automatically switch to the new secret. Plan credential overlap, reload, and rollback strategies where appropriate.

### 5.3. Namespace Scope

ConfigMaps and Secrets referenced by a projected volume must match the **Pod's namespace**. You cannot point directly to a Secret in another namespace using a namespace field inside `SecretProjection`.

If multiple namespaces require a credential, distribute Secrets via an approved policy rather than granting `cluster-admin` to every app or impersonating privileges across namespaces.

## 6. Downward API Source: Metadata and Resources of the Pod Itself

The **Downward API** lets a container read a set of Kubernetes-provided details about the **running Pod** without calling the Kubernetes API directly. Supported fields can be injected into **environment variables** or **downwardAPI volume files**, though the supported fields and update behavior **are not completely identical** between the two mechanisms.

In a projected volume:

~~~yaml
sources:
  - downwardAPI:
      items:
        - path: meta/pod-name
          fieldRef:
            fieldPath: metadata.name
        - path: meta/namespace
          fieldRef:
            fieldPath: metadata.namespace
        - path: meta/pod-uid
          fieldRef:
            fieldPath: metadata.uid
        - path: meta/labels
          fieldRef:
            fieldPath: metadata.labels
        - path: meta/annotations
          fieldRef:
            fieldPath: metadata.annotations
~~~

Suppose Pod **checkout-7c9f** runs in namespace **production** with label **app=checkout**. Once the volume is mounted, the app can read:

~~~text
/var/run/app-context/meta/pod-name    -> checkout-7c9f
/var/run/app-context/meta/namespace   -> production
/var/run/app-context/meta/pod-uid     -> actual Pod UID
/var/run/app-context/meta/labels      -> labels list in Downward API format
/var/run/app-context/meta/annotations -> corresponding annotations list
~~~

**You do not need to grant the container `get pods` RBAC** just to read information already projected by the kubelet via the Downward API.

### 6.1. Which Metadata Should You Use?

| Metadata | `fieldPath` field | Common purpose |
| --- | --- | --- |
| Pod name | **metadata.name** | Tagging logs/metrics with the instance |
| Namespace | **metadata.namespace** | Identifying environment/tenant namespace |
| Pod UID | **metadata.uid** | Pod identifier not reused like names |
| Labels | **metadata.labels** | Classifying version/workload, reading assigned labels |
| Annotations | **metadata.annotations** | Auxiliary metadata supplied by the system |

Do not rely on **Pod name** to construct stable network addresses; Pods can be replaced. For inter-workload communication, use **Service DNS**, not hardcoded Pod metadata.

### 6.2. Accessing a Specific Label

Depending on supported `fieldRef` syntax and representation, subscript syntax can select a specific label:

~~~yaml
- path: meta/app
  fieldRef:
    fieldPath: metadata.labels['app.kubernetes.io/name']
~~~

When deploying, verify API syntax and the actual label keys in the Pod template. Subscripted fields have different semantics from projecting all of **metadata.labels** into a file listing every label.

If a label is updated in Pod metadata, a `downwardAPI` **volume file** can be refreshed during kubelet sync. By contrast, Downward API **environment variables** are generally fixed at container start and do not automatically update when metadata changes.

### 6.3. `resourceFieldRef`: Resource Requests and Limits

The Downward API is not limited to metadata. **resourceFieldRef** can expose certain container resource allocations as files:

~~~yaml
- path: meta/cpu-request
  resourceFieldRef:
    containerName: app
    resource: requests.cpu
    divisor: 1m
- path: meta/memory-limit-mi
  resourceFieldRef:
    containerName: app
    resource: limits.memory
    divisor: 1Mi
~~~

Suppose container **app** has `requests.cpu=250m` and `limits.memory=256Mi`:

~~~text
requests.cpu / 1m      -> 250 (in millicores)
limits.memory / 1Mi    -> 256 (in binary MiB units)
~~~

**containerName** must point to the matching container in the Pod. The fields **requests.cpu**, **requests.memory**, **limits.cpu**, and **limits.memory** have interpretation and default/unspecified behavior governed by Kubernetes API semantics; do not infer live resource usage from these files.

If the cluster supports in-place Pod resource resizing, how resource fields reflect updates may depend on features/versions. Verify empirically instead of writing app logic that assumes every limit change updates instantaneously.

### 6.4. The Downward API Is Not Arbitrary Read Access to All Kubernetes Objects

The Downward API only exposes supported fields of the **current Pod/container**; it does not grant read access to Nodes, Deployments, Secrets, or all annotations in the namespace.

If an app needs to observe other Services/Deployments/Pods, it must use a Kubernetes API client with a **ServiceAccount token**, least-privilege RBAC, and appropriate network policies. **Do not grant broad RBAC** when simple metadata can simply be read via `downwardAPI`.

### 6.5. Be Careful with Data in Annotations

Annotations can contain:

- Tracking/release IDs.
- Operational paths.
- Admission controller metadata.
- Deployment traces.

They are not a place to store credentials. If an organization puts sensitive data in Pod annotations and projects all of `metadata.annotations` into the Pod, any container mounting that file can read those contents.

Only project the fields you actually need, restrict file read permissions, and manage sensitive data with Secrets or a secret manager.

## 7. `serviceAccountToken` Source: Short-Lived Pod-Scoped Identity

**serviceAccountToken** in a projected volume is a special source: the kubelet requests a token via **TokenRequest** for the **Pod's ServiceAccount**, exposes it to the container as a file, and proactively rotates it before expiration per its implementation.

~~~yaml
sources:
  - serviceAccountToken:
      path: identity/token
      audience: lab-verifier
      expirationSeconds: 3600
      mode: 0440
~~~

Fields:

| Field | Meaning | Key point |
| --- | --- | --- |
| **path** | Relative path of the token file inside the mount | Required, must not collide with other sources |
| **audience** | Target service/validator the token is intended for | The validator must verify a matching audience |
| **expirationSeconds** | Desired token lifetime in seconds | API server/cluster may enforce bounds; not a guaranteed exact TTL |
| **mode** | Token file permissions | Coordinate with ownership/UID/GID so the app can read it |

Example file:

~~~text
/var/run/app-context/identity/token
~~~

**This is a sensitive bearer token.** Anyone who can read the token can attempt to authenticate to a system accepting that audience and its permissions. Do not print tokens to logs, shell history, tickets, or application output.

### 7.1. TokenRequest vs. Static Secrets

Legacy patterns stored service account credentials in long-lived Secrets. Projected tokens favor **time-bound tokens bound to an identity/workload** under modern Kubernetes capabilities.

~~~mermaid
sequenceDiagram
    participant P as Pod
    participant K as Kubelet
    participant API as Kubernetes API Server
    participant FS as Projected volume file
    participant V as API/Token validator
    P->>K: Pod requires serviceAccountToken projection
    K->>API: TokenRequest for ServiceAccount/audience
    API-->>K: Time-bound token
    K->>FS: Write token into projection
    P->>FS: Read token file when needed
    P->>V: Send token to matching validator
    Note over K,FS: Kubelet may refresh file before expiration
~~~

**Tokens are bound to the ServiceAccount and Pod via bound-token mechanics**, rather than being permanent passwords. When a Pod is deleted, tokens bound to it are no longer considered valid under proper bound-token checks, though caches or distributed validation can have latency. Do not use this as a reason to skip access revocation or monitoring procedures.

### 7.2. `audience` Determines Where the Token Can Be Used

Example token:

~~~yaml
audience: lab-verifier
~~~

is requested for a **hypothetical `lab-verifier` audience**. It is **not by default** a token for calling the Kubernetes API server. If the app needs to call the Kubernetes API, the audience must match the audiences accepted by the API server per cluster configuration; if authenticating to an external system, that system must verify the token, issuer, expiry, audience, and identity/binding.

For example, an external validator can use **TokenReview** if deployed and appropriately authorized. This **does not automatically grant permission** for the app to call arbitrary APIs.

**Do not set arbitrary audiences assuming any token will be accepted by every system.** Audience is a boundary restricting credential reuse beyond its intended purpose.

### 7.3. `expirationSeconds` and Rotation

When declaring:

~~~yaml
expirationSeconds: 3600
~~~

the Pod requests a token with a desired lifetime of one hour. However, the kubelet may proactively refresh the token before expiration, and actual lifetimes are subject to API server validation and bounds.

The application must:

- **Re-read the token file** when refreshing credentials or when a token nears expiry or is rejected as invalid.
- Never cache **one copy of the token in memory forever** across hours or days.
- Never assume the token only rotates at the exact `expirationSeconds` mark.
- Never continue using an old token after the Pod/ServiceAccount is deleted or permissions change.
- Test that Java libraries reload tokens properly under rotation behavior.

A safe implementation typically **reopens the token path whenever fresh credentials are needed** or uses a token supplier tracking expiry/refresh, rather than caching the token string for the lifetime of the JVM.

### 7.4. No Need to Create a Separate Secret for a Projected Token

When using **serviceAccountToken projection**, the kubelet and TokenRequest manage the credential lifecycle; there is no need to create a manual token Secret and mount it just to authenticate as the same ServiceAccount.

Static token Secrets also carry their own rotation, expiry, revocation, and exposure overhead. **Do not copy a projected token into another ConfigMap or Secret to "keep it stable."**

### 7.5. Distinguishing Automatic Tokens from Explicit Tokens

Kubernetes commonly mounts a service account token into Pods automatically depending on **automountServiceAccountToken** on the Pod or ServiceAccount. Specific volumes/paths and injection behavior can also be altered by admission, controllers, or the platform.

A Pod can declare:

~~~yaml
serviceAccountName: app-context-sa
automountServiceAccountToken: false
~~~

to **disable default auto-mounted tokens**, while **separately declaring an explicit `serviceAccountToken` projected source** when the app truly needs a token with a specific path and audience. The two settings serve different purposes: `automount` controls default injection, whereas a manual projection source is an explicit request in the Pod spec.

This does not mean the Pod has zero tokens: **if you declare an explicit projection, the token still appears at the chosen path**. Check the actual Pod spec and platform admission settings instead of assuming `automount=false` guarantees no credentials exist in the container.

### 7.6. ServiceAccount and RBAC

Example ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-context-sa
  namespace: projection-lab
automountServiceAccountToken: false
~~~

A ServiceAccount **does not automatically have cluster-wide read access**. In the lab, no RoleBinding is created and the `lab-verifier` audience token is not used to call the Kubernetes API. If a real app needs to call the API, define narrow Roles/RoleBindings scoped strictly to the verbs, resources, and namespaces the app truly needs.

A token with a valid identity that lacks appropriate RBAC will still receive **403 Forbidden** when calling the Kubernetes API. Conversely, **401 Unauthorized** can result from an invalid token, wrong audience, expiration, or a validator not accepting the token.

**Never grant `cluster-admin` to a ServiceAccount** to fix a 403 error before identifying the exact missing API action.

### 7.7. The Kubelet May Need to Contact the API Server to Refresh

Projected `serviceAccountToken` relies on the kubelet being able to request/receive new tokens from the API server when needed. If the kubelet, network, or control plane suffers an extended outage, rotation may not occur as expected.

Applications need timeouts, error handling, authentication failure reporting, and recovery behavior when the API server or external token validator recovers. Avoid tight infinite retry loops with an expired token and no alerting.

## 8. File Update Mechanism: Kubelet, Cache, and Atomic Writer

Projected volumes are typically maintained by the kubelet as a set of files on the node, updating contents from sources. File replacement is designed to minimize the chance of an application reading a partially written file, typically using an **atomic writer / symlink swap** on supported platforms.

A conceptual structure (purely illustrative, not a stable filesystem API for apps):

~~~text
/var/run/app-context/
  config/application.properties -> ..data/config/application.properties
  identity/token                -> ..data/identity/token
  ..data -> ..2026_some_revision/
~~~

When content changes, the kubelet can prepare a new set of files and atomically swing the **..data** symlink to the new revision.

### 8.1. Why Must the App Reopen the File?

If a process keeps an open file descriptor to **config/application.properties**, it may still hold the old inode even after the symlink swaps. A subsequent **read()** on the old file descriptor will not necessarily see the new revision's contents.

For Java:

- Calling **Files.readString(path)** each time opens the current path and reads updated content once the kubelet has synced.
- Holding a **FileInputStream** open continuously may keep reading the old revision.
- **FileSystem WatchService** has varying semantics across filesystems/symlinks; many watchers must watch the **directory** or symlink-swap events rather than a single file inode.
- Frameworks like Spring Boot **do not automatically reload every external properties file** just because the file changes; explicit reload/restart/config-refresh support is needed.

**A volume update does not equal the application automatically updating its running configuration.**

### 8.2. No Instantaneous Update Guarantee

Updates to projected ConfigMaps/Secrets/downwardAPI experience latency from:

- Time for the API object change to be observed by the kubelet.
- Kubelet cache/watch strategy and sync period.
- Busy node/kubelet or network issues reaching the API server.
- Atomic projection steps and the application reopening the file.

Do not poll every 1ms expecting instant updates right after `kubectl apply`. Set refresh targets aligned with SLOs and measure empirically.

### 8.3. `subPath` Can Pin Data to a Stale Snapshot

Unsuitable example when live updates are desired:

~~~yaml
volumeMounts:
  - name: app-context
    mountPath: /etc/app/application.properties
    subPath: config/application.properties
    readOnly: true
~~~

A **subPath** bind-mounts a specific path; a container using a projected/ConfigMap/Secret `subPath` **does not receive updates the way a regular volume mount does**.

If files must update, prefer mounting the entire volume into a dedicated directory:

~~~yaml
volumeMounts:
  - name: app-context
    mountPath: /var/run/app-context
    readOnly: true
~~~

and configure the app to read **/var/run/app-context/config/application.properties**. If the app must read a fixed path, consider reconfiguring the app, safely prepared symlinks, or reload-aware copying—do not use `subPath` and expect tokens or configs to rotate automatically.

**Especially dangerous when mounting tokens via `subPath`:** the kubelet may rotate the underlying token while the container keeps seeing the stale credential, causing auth failures after expiration.

### 8.4. Multi-Source Synchronization Is Not a Shared Transaction

ConfigMap, Secret, Downward API, and TokenRequest sources have independent lifecycles. Although the kubelet writes a file snapshot using an atomic writer, no API guarantees **ConfigMap version N, Secret version M, and token revision K update synchronously as a business transaction**.

If application config requires matching versions (for instance, a public certificate paired with its private key), you must:

- Store paired data in one source or versioned objects with a controlled publish flow.
- Use atomic rollouts and readiness rather than half-updated states.
- Validate versions/hashes inside the app before applying together.
- Prepare rollback and overlap windows when rotating credentials.

Do not infer from **a single mount root** that all fields are always business-consistent with one another.

## 9. Filesystem Permissions and Security Boundaries

Even when mounted read-only, an application can fail to read files if UNIX file permissions do not match.

Example of a non-root Pod:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  fsGroup: 20001
  seccompProfile:
    type: RuntimeDefault
~~~

With file mode **0440**, the intent is for owner and group to read while others cannot. **fsGroup** generally helps assign the supplemental group on compatible volumes so non-root containers can read files, though ownership/permission application for projected tokens and volume sources has Kubernetes/runtime specifics. Always **verify inside a lab Pod** rather than assuming every platform behaves identically.

### 9.1. Choosing Safe and Practical Modes

| Mode | Basic permissions | Assessment |
| --- | --- | --- |
| **0400** | Owner read only | Good for secrets if the process runs as the matching owner UID |
| **0440** | Owner and group read | Reasonable when using `fsGroup`/controlled groups |
| **0444** | Any user in the Pod can read | Use only for non-sensitive data or after risk assessment |
| **0644** | Owner read/write, others read | Projected volume remains read-only; mode is too broad for tokens/Secrets |
| **0777** | All users read/write/execute per mode | Inappropriate for token/Secret permissions |

File mode is permission metadata; **`readOnly: true`** on the mount and projected volume mechanics still prevent modifying source contents directly, even if the mode includes write bits.

### 9.2. Mount Scope Matters More Than Just the Mode Number

If a Pod contains:

~~~text
main container: needs config + secret + token
metrics sidecar: only needs metadata and log labels
~~~

do not mount the entire projected volume containing tokens/secrets into the sidecar. Create **two projected volumes** with distinct source lists:

- **app-context**: ConfigMap, Secret, Downward API, Token.
- **metrics-context**: Downward API (Pod labels/name) or non-sensitive ConfigMap.

This is a stronger boundary than letting the sidecar see the `secrets/` path and hoping file modes block it. A compromised container might run with the same UID/GID/permissions as the app or exploit Pod-level privileges depending on security context.

### 9.3. `readOnlyRootFilesystem` vs. Read-Only Projected Mount

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: app-context
    mountPath: /var/run/app-context
    readOnly: true
~~~

- **readOnlyRootFilesystem** restricts the container from writing to the image filesystem.
- **Read-only projected volume** prevents direct modification of config/token files inside the container.
- If the Java app needs to write temp files/logs, add an **emptyDir** at an allowed path with proper capacity/permissions.
- Do not mount Secrets/tokens under directories where the app writes files freely or where a web server publicly serves static files.

### 9.4. Linux and Windows Permissions Are Not Identical

UID/GID, `fsGroup`, and octal mode concepts here primarily apply to **Linux nodes**. Kubernetes supports different volume/security models on Windows; do not mechanically apply Linux **0440 + fsGroup** formulas to Windows workloads.

The lab deliberately selects **kubernetes.io/os: linux** to avoid platform mismatches.

## 10. Lab: A Pod Using All Four Projected Sources

The lab creates a simple Pod named **projected-demo**. The container only reads test config, metadata, and **checks the existence/readability** of the Secret/token. It makes no Kubernetes API calls, creates no public network exposure, has no Service or NodePort, and does not modify Node labels/taints.

**Four sources used in the lab:**

| Source | Resource/field | File in container |
| --- | --- | --- |
| **configMap** | `app-config/application.properties` | `config/application.properties` |
| **secret** | `app-credential/api-key` | `secrets/api-key` |
| **downwardAPI** | Pod name/namespace/labels/annotations | `meta/*` |
| **serviceAccountToken** | `app-context-sa`, audience `lab-verifier` | `identity/token` |

### 10.1. Practice Prerequisites

- A **test** Kubernetes cluster, verified context, and a dedicated assigned namespace.
- Permission to create ConfigMaps, Secrets, ServiceAccounts, Pods in the lab namespace and read Pod status/events; **no cluster-admin needed**.
- At least one Linux node able to schedule and pull **busybox:1.36**.
- Cluster supports **projected serviceAccountToken** and kubelet can request tokens from the API server.
- Pod Security Admission/runtime allows non-root UID 10001 with **fsGroup 20001** and corresponding security contexts.
- Never place real Secrets/tokens in manifests or logs; the Secret data is a **dummy string** purely for illustration.

**Important boundary:** do not run create/modify steps against production. The lab uses **serviceAccountToken audience `lab-verifier`** purely to observe the mounted token file; **do not send this token to the API server or external services**.

### 10.2. Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl get nodes -l 'kubernetes.io/os=linux' -o wide

kubectl auth can-i create namespaces
kubectl create namespace projection-lab

kubectl auth can-i create configmaps -n projection-lab
kubectl auth can-i create secrets -n projection-lab
kubectl auth can-i create serviceaccounts -n projection-lab
kubectl auth can-i create pods -n projection-lab
kubectl auth can-i get pods -n projection-lab
~~~

If you cannot create namespaces, use your **assigned dedicated test namespace** and consistently replace `metadata.namespace` and every **-n** flag. If `projection-lab` already exists, do not overwrite identically named resources without verifying ownership.

**Never create a `cluster-admin` RoleBinding** to solve permission errors in the lab. Ask an administrator for narrow permissions or stop at operations your account is not permitted to perform.

### 10.3. Step 2 — Save `projected-demo.yaml`

This file contains a **ConfigMap**, a **dummy Secret**, a **ServiceAccount**, and a **Pod**; **---** separators delimit the YAML documents.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: projection-lab
data:
  application.properties: |
    banner=lab-v1
    feature.enabled=true
  log-level: INFO
---
apiVersion: v1
kind: Secret
metadata:
  name: app-credential
  namespace: projection-lab
type: Opaque
stringData:
  api-key: demo-only-not-a-real-secret
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-context-sa
  namespace: projection-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: projected-demo
  namespace: projection-lab
  labels:
    app.kubernetes.io/name: projected-demo
    app.kubernetes.io/part-of: volume-lab
  annotations:
    lesson.example.com/revision: one
spec:
  serviceAccountName: app-context-sa
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: app-context
      projected:
        defaultMode: 0440
        sources:
          - configMap:
              name: app-config
              items:
                - key: application.properties
                  path: config/application.properties
          - secret:
              name: app-credential
              items:
                - key: api-key
                  path: secrets/api-key
          - downwardAPI:
              items:
                - path: meta/pod-name
                  fieldRef:
                    fieldPath: metadata.name
                - path: meta/namespace
                  fieldRef:
                    fieldPath: metadata.namespace
                - path: meta/labels
                  fieldRef:
                    fieldPath: metadata.labels
                - path: meta/annotations
                  fieldRef:
                    fieldPath: metadata.annotations
                - path: meta/cpu-request-millicores
                  resourceFieldRef:
                    containerName: inspector
                    resource: requests.cpu
                    divisor: 1m
          - serviceAccountToken:
              path: identity/token
              audience: lab-verifier
              expirationSeconds: 3600
              mode: 0440
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          base=/var/run/app-context
          echo "Lab projected volume mounted"
          echo "Pod: $(cat "$base/meta/pod-name")"
          echo "Namespace: $(cat "$base/meta/namespace")"
          echo "CPU request m: $(cat "$base/meta/cpu-request-millicores")"
          echo "Config:"
          cat "$base/config/application.properties"
          test -r "$base/secrets/api-key"
          echo "Secret file readable: yes (value hidden)"
          test -s "$base/identity/token"
          echo "ServiceAccount token present: yes (value hidden)"
          while true; do sleep 30; done
      volumeMounts:
        - name: app-context
          mountPath: /var/run/app-context
          readOnly: true
      resources:
        requests:
          cpu: 25m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - |
              test -r /var/run/app-context/config/application.properties &&
              test -r /var/run/app-context/secrets/api-key &&
              test -s /var/run/app-context/identity/token
        periodSeconds: 10
        failureThreshold: 3
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

### 10.4. Detailed Manifest Explanation

**ConfigMap and Secret:**

- ConfigMap has one projected key and one **log-level** key that is not projected.
- Secret contains only a dummy string; its value is projected to **secrets/api-key**.
- Container prints the **non-sensitive** ConfigMap, yet only runs **test -r** on the Secret without printing its value.

**ServiceAccount:**

- ServiceAccount **app-context-sa** receives no extra RoleBindings.
- **automountServiceAccountToken: false** avoids automatically mounting the default credential.
- The **serviceAccountToken** source in the projected volume still requests a **dedicated token** with audience **lab-verifier**; do not assume this token works for the Kubernetes API.
- The container only uses **test -s** to verify the file is non-empty, **without running `cat` on the token**.

**Downward API:**

- Pod name, namespace, labels, and annotations come from Pod metadata.
- **resourceFieldRef.containerName=inspector** matches the actual container.
- `requests.cpu=25m` and `divisor=1m` produce an expected value around **25** in the corresponding file.

**Filesystem/security:**

- Container runs as UID **10001**, `fsGroup` **20001**.
- Mode **0440** aims to keep files readable by owner/group and not world-readable.
- No `privileged`, `hostNetwork`, `hostPID`, `hostPath`, or expanded ServiceAccount API permissions.
- Read-only root filesystem and read-only projected mount; not a place to write logs or caches.
- Readiness probe checks required files **without exposing contents**.

**Testing note:** File group ownership behavior—especially for token projections—can depend on node/runtime; if readiness fails due to permissions, consult the troubleshooting section. Never "fix" this in real environments by switching the Pod to `privileged`/root or setting **0444** on Secrets/tokens.

### 10.5. Step 3 — Server Dry-Run and Apply

~~~bash
kubectl apply --dry-run=server -f projected-demo.yaml
kubectl apply -f projected-demo.yaml

kubectl -n projection-lab get pods -o wide
kubectl -n projection-lab wait \
  --for=condition=Ready pod/projected-demo --timeout=180s
kubectl -n projection-lab get pod projected-demo -o yaml
~~~

**Server dry-run** checks API validation and admission; it does not guarantee the kubelet has mounted all sources or that the token is readable by the container's UID. If `wait` times out, read Pod Events/`describe` instead of repeatedly re-applying.

### 10.6. Step 4 — Read Logs Safely

~~~bash
kubectl -n projection-lab logs pod/projected-demo -c inspector --tail=30
~~~

Expected output similar to:

~~~text
Lab projected volume mounted
Pod: projected-demo
Namespace: projection-lab
CPU request m: 25
Config:
banner=lab-v1
feature.enabled=true
Secret file readable: yes (value hidden)
ServiceAccount token present: yes (value hidden)
~~~

**Do not print or copy tokens or Secrets.** If logs stop before the remaining lines, the container likely exited at **test -r** or **test -s** due to a missing file or permission error; inspect Pod status and earlier logs.

### 10.7. Step 5 — Inspect Mount Structure

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -la /var/run/app-context

kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -l /var/run/app-context/config

kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -l /var/run/app-context/secrets

kubectl -n projection-lab exec projected-demo -c inspector -- \
  ls -l /var/run/app-context/identity
~~~

Listings may contain symlinks/hidden directories managed by the atomic writer. **Do not rely on internal directory names like `..data` as a stable API**; only configure apps to read the declared file paths.

Verify Secret/token files **without printing data**:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  /bin/sh -c 'test -r /var/run/app-context/secrets/api-key && echo secret-readable'

kubectl -n projection-lab exec projected-demo -c inspector -- \
  /bin/sh -c 'test -s /var/run/app-context/identity/token && echo token-present'
~~~

If a check fails, the answer is not blindly changing permissions to **0777**. Inspect UID/GID, `defaultMode`, `fsGroup`, and source mount Events.

### 10.8. Step 6 — Inspect Downward API

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/pod-name

kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/namespace

kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/cpu-request-millicores
~~~

The values describe the **running Pod** and its resource requests, not the entire cluster. **Do not try to use the Downward API to read Secrets in other namespaces or inspect unrelated Pods.**

### 10.9. Step 7 — Update ConfigMap and Observe File

Execute **only on the lab ConfigMap**:

~~~bash
kubectl -n projection-lab patch configmap app-config --type=merge \
  -p '{"data":{"application.properties":"banner=lab-v2\nfeature.enabled=true\n"}}'

kubectl -n projection-lab get configmap app-config \
  -o jsonpath='{.data.application\.properties}{"\n"}'
~~~

Keep the Pod Running, wait through a kubelet sync interval, and read the file again:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/config/application.properties
~~~

Expected after sync:

~~~text
banner=lab-v2
feature.enabled=true
~~~

If immediately after patching the file still shows **lab-v1**, do not conclude projected volumes do not support updates. Distinguish **API ConfigMap changed**, **kubelet has not synced yet**, and **app still holds old config in memory**.

**This lab does not use `subPath`**; when mounted via `subPath`, file contents can stay pinned. In production with GitOps, update the managed **config source** instead of patching manually so a reconciler does not revert the change.

### 10.10. Step 8 — Update Annotation and Observe Downward API

A safe metadata change on the **lab Pod**:

~~~bash
kubectl -n projection-lab annotate pod projected-demo \
  lesson.example.com/revision=two --overwrite

kubectl -n projection-lab get pod projected-demo \
  -o jsonpath='{.metadata.annotations.lesson\.example\.com/revision}{"\n"}'
~~~

Check the file:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  cat /var/run/app-context/meta/annotations
~~~

After kubelet sync, the file should reflect **revision=two**. Only edit the lab Pod. Never store tokens/passwords or secrets in annotations.

**Pod name/namespace files do not change** because those two attributes are immutable during a Pod's lifetime.

### 10.11. Step 9 — Verify Token Rotation Semantics Without Exposing the Token

In the manifest, the token is requested with **expirationSeconds: 3600**. The kubelet can replace the token before expiry, though the lab does not require running for hours and **there is no need to inspect JWT contents**.

Simply verify the file remains projected:

~~~bash
kubectl -n projection-lab exec projected-demo -c inspector -- \
  /bin/sh -c 'test -s /var/run/app-context/identity/token && echo token-file-present'
~~~

**Never use `cat`, `head`, `base64`, `jwt` decode, or log the token** to prove it exists. Real token expiry/rotation is verified in integration tests dedicated to the token validator with redacted logs, not in a basic lab.

### 10.12. Step 10 — Clean Up Resources

~~~bash
kubectl -n projection-lab delete pod projected-demo --ignore-not-found
kubectl -n projection-lab delete serviceaccount app-context-sa --ignore-not-found
kubectl -n projection-lab delete secret app-credential --ignore-not-found
kubectl -n projection-lab delete configmap app-config --ignore-not-found
~~~

If **projection-lab** was created solely by you and **contains no other people's resources**, you may delete the namespace per lab procedures. **Never delete a shared namespace** or any Secret/ServiceAccount outside this lesson.

After cleanup, the Pod is gone and the Pod's projection is no longer a data location. ConfigMap/Secret objects are separate API resources and must be deleted individually or via namespace lifecycle; **deleting a Pod does not automatically delete ConfigMaps/Secrets**.

## 11. Supplemental Lab: Controlled Failure Modes

Use this section **theoretically or in an isolated lab namespace**—never deliberately induce errors on a shared/production cluster. The goal is symptom recognition, not causing outages.

### 11.1. Missing ConfigMap

If the Pod projection references **app-config** yet the ConfigMap does not exist, the kubelet may emit a **FailedMount** Event and the container will not start without the required file.

~~~text
Pod desired state -> volumes projected configMap app-config
ConfigMap app-config -> Missing
Kubelet -> cannot complete mount
Container -> not started
~~~

Investigate:

~~~bash
kubectl -n projection-lab get configmap app-config
kubectl -n projection-lab describe pod projected-demo
kubectl -n projection-lab get events --sort-by=.metadata.creationTimestamp
~~~

Fix by **creating/updating the right ConfigMap**, not by changing Service types, NodePorts, or Pod replicas.

### 11.2. Secret Exists Yet Lacks the Required Key

The Pod asks for **app-credential/api-key**, yet the Secret only contains key **password**. For a required key, the volume cannot project as desired. Errors/Events typically mention the missing key.

Fix: restore the Secret with the right key, or update the Pod spec/source per approved desired state. Do not enable **optional: true** if the app has no safe way to run without the credential.

### 11.3. Token File Exists Yet Java Client Gets 401

Common causes:

- Token audience **lab-verifier** is not the audience of the API server or called service.
- Token expired because the app cached the old string and failed to re-read the file.
- Validator issuer/trust configuration does not match.
- Bound Pod/ServiceAccount was replaced/deleted.
- Token was truncated/corrupted when read by the app.
- Validator enforces an additional policy the token does not satisfy.

Distinguish **401 Unauthorized** (invalid/expired token, wrong audience/issuer/binding) from **403 Forbidden** (identity accepted, lacks permission). Even if status codes vary by service, this classification logic is very helpful.

**Do not grant `cluster-admin`** to fix an audience mismatch or expired token.

### 11.4. File Updated Yet App Still Uses Old Values

Inspecting via `kubectl exec ... cat` shows the ConfigMap is v2, yet the Java app still reports v1:

1. Check if the app only reads config at startup.
2. Check if the app caches a properties map or connection pool holding the old credential.
3. Check if an old file descriptor is kept open or a watcher tracks the old inode.
4. Check if there is a stale copy in **emptyDir** or a pinned `subPath`.
5. Check whether a reload signal/endpoint or rollout restart is required.

If a restart is necessary, perform it via **Deployment rolling update strategy**, respecting readiness/PDB/capacity and desired-state sources. **Never delete all production Pods simultaneously** just to refresh a property.

### 11.5. Pod Pending Due to Scheduling Is Unrelated to Projection

Not every non-running Pod is a projected volume issue. If Events report **Insufficient memory**, **untolerated taint**, **node affinity mismatch**, **PVC topology**, or image pull errors, fix the right scheduling/runtime layer.

Volume projection happens during container preparation by the kubelet on the node, whereas the scheduler must find a node first. Do not confuse **Pending because no node fits** with **ContainerCreating/FailedMount** due to a missing volume source.

## 12. Integrating with Java Applications

In Java, treat projected files as **mutable configuration** or **credentials with their own lifecycle**, not immutable data loaded once and ignored.

### 12.1. Reading Non-Sensitive ConfigMaps

Java 17+ example reading a properties file:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class ProjectedSettings {
    private static final Path ROOT = Path.of("/var/run/app-context");

    public static Properties loadProperties() throws IOException {
        Path source = ROOT.resolve("config/application.properties");

        Properties properties = new Properties();
        try (var reader = Files.newBufferedReader(source)) {
            properties.load(reader);
        }
        return properties;
    }

    public static String readPodName() throws IOException {
        return Files.readString(ROOT.resolve("meta/pod-name")).trim();
    }

    private ProjectedSettings() {}
}
~~~

**Important:** calling **loadProperties()** only at startup will not apply updates after the kubelet replaces files. The app must explicitly re-invoke it, use a refresh framework, or perform a rollout restart per your chosen operational model.

### 12.2. Credential Supplier Re-Reading Fresh Files When Needed

A conceptual example (not a full Kubernetes client library):

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ProjectedCredentials {
    private static final Path ROOT = Path.of("/var/run/app-context");

    public static String readServiceAccountToken() throws IOException {
        // Read current path; do not cache token long-term without refresh logic.
        // Never log the returned value.
        return Files.readString(ROOT.resolve("identity/token")).trim();
    }

    public static String readApiKey() throws IOException {
        // Only invoke when genuinely needed; never put in exception messages/logs.
        return Files.readString(ROOT.resolve("secrets/api-key")).trim();
    }

    private ProjectedCredentials() {}
}
~~~

In practice, frameworks and security clients often provide a dedicated **credential provider/token supplier** or refresh mechanism. Prefer those when they properly support short-lived tokens, TLS, and HTTP connection management.

**Do not do:**

~~~java
// Never use in production:
// System.out.println(ProjectedCredentials.readServiceAccountToken());
// log.info("apiKey={}", ProjectedCredentials.readApiKey());
~~~

Never put credentials into structured logs, trace attributes, exception stack messages, metric labels, or HTTP responses.

### 12.3. Use Logical Paths, Not Internal Symlinks

Applications should open **/var/run/app-context/config/application.properties**, not directly read internal directories kubelet uses for its atomic writer such as **..data** or **..timestamp**.

If a file watcher is required:

- Watch the **mount directory**, not just a file's specific inode.
- Verify **create/rename/symlink swap** events emitted by the runtime/CNI/kernel.
- Consider bounded polling as a fallback version check if watchers prove unreliable.
- Parse and **validate the entire new config** before applying it.
- If the new config is invalid, retain the prior valid config and emit a metric/event rather than letting the app randomly crash-loop.
- Do not reload credentials or config thousands of times per second chasing near-real-time updates unnecessarily.

### 12.4. Multiple Interdependent Files

Suppose an app reads:

~~~text
config/application.properties      -> API endpoint URL
secrets/api-key                    -> credential for the API endpoint
identity/token                     -> token for an external validator
~~~

If the URL and credential change across two separate sources, the app can briefly read **new endpoint + old credential**. Projected volumes do not guarantee an application-level transaction across Kubernetes objects.

Good strategy:

1. Deploy the new backend and credential first.
2. Maintain an overlap window for old/new credentials when feasible.
3. Update configurations in a reviewed sequence.
4. Validate both sources together before switching over.
5. Use version markers or signed configs if strict consistency is required.
6. Monitor auth errors and roll back if incompatible.

### 12.5. Avoid Leaking Secrets into Uncontrolled Heap Dumps

Java often keeps credentials as `String` objects on the heap or in security client caches. A read-only volume prevents modifying the file, not storing tokens/secrets in process memory. For sensitive systems:

- Minimize unnecessary in-memory copies.
- Never enable public heap dumps on OOM without storage protection, access controls, retention, and encryption.
- Never let debug endpoints dump environment variables or full configurations.
- Define diagnostic/support collection policies that scrub Secrets/tokens.
- Restrict Pod filesystem read access and debugger attachment via RBAC.

## 13. Integrating with Deployments, ConfigMap/Secret Versioning, and Desired State

A standalone lab Pod is convenient for observation, while production normally uses a **Deployment** or **StatefulSet** to manage desired replicas.

### 13.1. Where Configuration Lives Under a Deployment

The projected volume resides in **spec.template.spec** of the Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout-api
    spec:
      serviceAccountName: checkout-api-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        fsGroup: 20001
      volumes:
        - name: app-context
          projected:
            defaultMode: 0440
            sources:
              - configMap:
                  name: checkout-config-v2
                  items:
                    - key: application.properties
                      path: config/application.properties
              - secret:
                  name: checkout-credential-v3
                  items:
                    - key: api-key
                      path: secrets/api-key
              - downwardAPI:
                  items:
                    - path: meta/pod-name
                      fieldRef:
                        fieldPath: metadata.name
              - serviceAccountToken:
                  path: identity/token
                  audience: external-verifier
                  expirationSeconds: 3600
                  mode: 0440
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:1.2.0
          volumeMounts:
            - name: app-context
              mountPath: /var/run/app-context
              readOnly: true
~~~

This is a **structural illustration**, not a complete apply-ready Deployment. You must add resource requests/limits, probes, security contexts, real image/certificate/registry references, and proper ServiceAccount policies.

Names like **checkout-config-v2** and **checkout-credential-v3** demonstrate the **versioned objects** pattern. With immutable objects, creating a new versioned object and updating the Pod template reference causes the Deployment to roll out new Pods. Do not hardcode a fake version assuming it already exists in the cluster.

### 13.2. Why Changing a ConfigMap Does Not Automatically Trigger a Rolling Update

When editing **data** of a projected ConfigMap, the kubelet may update files in existing Pods. However, the **Deployment controller does not necessarily replace Pods**, because the Deployment's **spec.template** did not change.

If the app reads config only at startup, choose from:

- **Dynamic file reloading** via framework/application logic.
- **Versioned ConfigMap/Secret names** and updating the Deployment template to create new Pods.
- Updating a template annotation with a version/config hash (managed in Helm/GitOps) to trigger a rollout.
- **`kubectl rollout restart deployment/...`** per runbook if permitted and rollout capacity is accounted for.

Be cautious if placing a checksum **of a weak/low-entropy Secret** in a public annotation; even a hash can leak information via guessing. Use versioning/rollout mechanisms matching your security requirements without exposing sensitive content or hashes.

### 13.3. RollingUpdate and Projected Sources

During a rollout:

- Old Pods may use old file versions while new Pods use new ones.
- Services should route traffic only to **Ready** Pods.
- If the new Secret/ConfigMap version does not exist yet, new Pods may get stuck in **FailedMount**.
- The Deployment may fail to reach **availableReplicas**, stalling the rollout.
- PDB, `maxSurge`, `maxUnavailable`, and node capacity affect Pod replacement time.
- When introducing a new token audience, the external validator must be updated beforehand so new Pods can serve traffic.

**Create and verify ConfigMaps/Secrets/ServiceAccounts before updating the Pod template reference.** Do not delete old objects while old Pods are still running or the rollback window remains open.

### 13.4. Secret Rotation Across Multiple Replicas

With three replicas and a recently updated Secret API object:

~~~text
Pod A: kubelet on node-A already projected the new credential
Pod B: kubelet on node-B has not synced yet
Pod C: app read the new file yet its connection pool still holds the old credential
~~~

A transition window can occur. For zero-downtime systems:

1. Provision the new credential on the backend/identity provider first.
2. Allow both old and new credentials during an overlap window if policy permits.
3. Update the projected Secret/config and reload clients.
4. Monitor authentication errors across all Pods.
5. Revoke the old credential only after confirming all Pods have switched over.
6. Maintain a rollback plan if any replica fails.

Never design key rotation by observing a single Pod at a single timestamp.

### 13.5. HPA and Pod Scheduling

HPA can scale up Deployment replicas, creating additional Pods that must mount the projected volume. If a referenced ConfigMap or Secret was accidentally deleted, **existing Pods may keep running** while new Pods fail to mount, preventing HPA from reaching desired replicas.

This incident can masquerade as a capacity problem. Diagnostics must distinguish:

- Scheduler **has no node meeting requests**.
- Kubelet **cannot mount the projected source**.
- Image **cannot be pulled**.
- Readiness probe fails even though the mount succeeded.

All of these lower the Ready Pod count, yet their root causes and fixes differ.

## 14. Identity Security: Audience, RBAC, and Pod Creation Privileges

A projected service account token is a credential carrying the ServiceAccount's identity. Secure configuration requires more than just mode `0400`/`0440`.

### 14.1. Least Privilege at the API Layer

An application ServiceAccount does not inherently need Kubernetes API permissions. If it needs no API access:

- Set **automountServiceAccountToken: false**.
- **Do not declare a `serviceAccountToken` source**.
- Do not create RoleBindings "just in case."

If a token is needed to authenticate to an external system, use a correspondingly narrow `audience` and ensure the validator checks issuer, signature, and binding. If Kubernetes API access is needed, grant minimal Roles/RoleBindings scoped to exact resources and verbs.

### 14.2. Pod Creation Permissions Can Reach Secrets

A user without **get secrets** RBAC who has permission to create Pods in a namespace can, in many setups, create a Pod mounting a Secret and read its data from the container. Therefore:

- **Create/update Pods/Deployments** permissions are sensitive.
- Admission policies and namespace isolation matter.
- Do not treat denying RBAC `get secrets` as sufficient to protect Secrets from anyone who controls workload specs.
- Restrict `exec`/`debug`/`attach`, especially on Pods mounting production credentials.
- The Pod's runtime ServiceAccount does not need `get secrets` RBAC just for the kubelet to mount a Secret referenced by the Pod.

### 14.3. Do Not Distribute Tokens to Every Container

If a Pod has an app, proxy sidecar, and metrics sidecar, only containers needing the token should mount the volume containing it. **Per-container `volumeMounts`** are a separation tool inside a Pod; however, containers share other surfaces (network namespace, process visibility depending on Pod settings), so sensitive data requires defense in depth.

### 14.4. Beyond the Four Sources Covered Here

Kubernetes may introduce additional projected volume sources across versions and feature gates, such as trust bundles or Pod certificates. This lesson focuses on the four requested sources: **ConfigMap, Secret, Downward API, and `serviceAccountToken`**. Do not adopt a new source in production manifests without verifying API version, feature status, runtime support, and certificate/trust rotation procedures.

## 15. Design Mistakes to Avoid

### 15.1. Using a Projected Volume as a Writable Directory

Do not do:

~~~yaml
volumeMounts:
  - name: app-context
    mountPath: /var/log/app
~~~

and let the app write logs there. Projected volumes are not for writable data. Direct logs to stdout/stderr, or use `emptyDir`/PVC where needed per policy.

### 15.2. Projecting an Entire Secret When Only One Key Is Needed

If a Secret contains **database-password**, **external-api-key**, and **private-key**, yet the container only needs `external-api-key`, use **items** to pick that exact key instead of projecting everything. This reduces exposure and debugging confusion.

### 15.3. Letting Secret and ConfigMap Paths Collide

~~~yaml
sources:
  - configMap:
      name: config-a
  - secret:
      name: secret-b
~~~

If both contain **config.json**, the projected paths collide. **Do not rely on `sources` ordering as a safe override rule**. Instead, specify explicitly:

~~~yaml
sources:
  - configMap:
      name: config-a
      items:
        - key: config.json
          path: public/config.json
  - secret:
      name: secret-b
      items:
        - key: config.json
          path: private/config.json
~~~

Also avoid duplicate **volumes[].name** entries and colliding **mountPath** values across volumes in the same container.

### 15.4. Using `optional` for Mandatory Credentials

If a Secret has **optional: true** and does not exist, the Pod can start without the secret file. If the app falls back to a weak credential, skips auth, or defaults unexpectedly, that becomes a security vulnerability.

Only use `optional` for genuinely optional data where the app implements safe **fail-closed** logic when needed.

### 15.5. Using `subPath` for Tokens That Rotate

When a token file is bound via `subPath`, the container can keep seeing the stale version after the kubelet updates the source; once that token expires, authentication fails. Mount the whole projected volume or use a supported re-read mechanism; do not try to "refresh" by copying the token to a static location.

### 15.6. Printing Tokens to Debug

Never run:

~~~bash
# DO NOT RUN against real tokens/Secrets:
# kubectl exec <pod> -- cat /var/run/app-context/identity/token
# kubectl exec <pod> -- cat /var/run/app-context/secrets/api-key
~~~

Safely verify **file existence/readability**, Pod Events, file permissions, API object references, and authentication results **without leaking credentials**. If you must inspect JWT claims, use an approved, redacted workflow—never paste JWTs into public tools.

### 15.7. Using Environment Variables for Dynamically Rotated Credentials

Env vars are fixed at container startup in most scenarios. For Secrets/configs needing live refresh while running, projected volumes plus application reload are generally more suitable than env injection. Still, a volume alone does not force an app to reload; choose based on runtime and framework capabilities.

## 16. Projected Volume Troubleshooting Workflow

When a Pod fails to become Ready or a container cannot find files, separate the layers:

~~~mermaid
flowchart TD
    A["Pod not behaving as expected"] --> B{"Has the Pod been scheduled to a Node?"}
    B -->|No| S["Check requests, taints, nodeAffinity, node capacity"]
    B -->|Yes| C{"Did the projected volume mount succeed?"}
    C -->|No| V["FailedMount: ConfigMap, Secret, key, token source"]
    C -->|Yes| D{"Do files have expected path/mode and can process read them?"}
    D -->|No| P["items.path, permissions, fsGroup, mountPath"]
    D -->|Yes| E{"Is the data updated?"}
    E -->|No| U["API source vs. kubelet sync, subPath"]
    E -->|Yes| F{"Did the app reload and use the right source?"}
    F -->|No| R["Cache, Java reader, token supplier, app rollout"]
    F -->|Yes| G["Check auth/audience/RBAC and business logic"]
~~~

### 16.1. Step 1 — Inspect Pod Status and Events

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Check:

- Does the Pod have **spec.nodeName**, or is it Unschedulable?
- Does a **FailedMount** Event mention a ConfigMap/Secret/volume name?
- Is the container state **Waiting**, **Running**, or **Terminated**?
- Are there `ReadinessProbe` failures caused by file permissions?
- Are there image pull errors or scheduling errors unrelated to volumes?

**Do not conclude the volume failed just because the Pod is Pending**; status and Events classify the layer.

### 16.2. Step 2 — Verify Source References, Names, and Keys

~~~bash
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get configmap <configmap-name>
kubectl -n production get secret <secret-name>
kubectl -n production get serviceaccount <sa-name>
~~~

For Secrets, **check only the object and key list per your permissions**, never dumping Base64 values onto screens or logs. If your role allows viewing Secret metadata without reading data, ask the owning team to confirm key names without exposing credentials.

Compare:

- `Pod.spec.volumes[].name`.
- `Pod.spec.volumes[].projected.sources`.
- Matching `configMap`/`secret` **name** in the same namespace.
- Do **items[].key** entries exist?
- Are **items[].path** entries valid without colliding with other paths?
- Does `Pod.spec.serviceAccountName` exist?
- Are `serviceAccountToken` `path`/`audience`/`expirationSeconds` valid and supported by the cluster?

### 16.3. Step 3 — Check Mount Paths and File Permissions

~~~bash
kubectl -n production get pod <pod-name> \
  -o jsonpath='{.spec.containers[*].volumeMounts}{"\n"}'

kubectl -n production describe pod <pod-name>
~~~

If permitted to exec under safe procedures:

~~~bash
kubectl -n production exec <pod-name> -c <container-name> -- \
  ls -la /var/run/app-context

kubectl -n production exec <pod-name> -c <container-name> -- \
  /bin/sh -c 'test -r /var/run/app-context/config/application.properties && echo config-readable'
~~~

**Do not `exec` to `cat` real Secrets/tokens.** If the container image lacks **/bin/sh** or **ls**, use observation tools suited to the image/runtime and debug policy; do not swap a production image just to get a shell.

If the file exists yet is unreadable, inspect:

- Pod/container **runAsUser, runAsGroup, fsGroup**.
- Projected **defaultMode** and item **mode**.
- Which containers actually mount the volume.
- Is **mountPath** right, and is it shadowed by another volume?
- Does the platform have specific ownership behavior for ServiceAccount tokens?

### 16.4. Step 4 — Compare API Source with Container Files

When a ConfigMap changes yet the app sees old values:

1. Confirm **ConfigMap.data** in the API is at the new version (without exposing Secrets).
2. Confirm the Pod still references the matching ConfigMap/Secret **name**.
3. Confirm the file is **not read via `subPath`**.
4. Wait/measure across a reasonable kubelet sync interval.
5. Read the path via a fresh process to distinguish an updated file from a stale open file descriptor.
6. Evaluate whether the app supports reloading.

If the Secret updated in the API yet the app still uses the old credential, inspect auth client caching and overlap windows; never print Secrets to compare by eye.

### 16.5. Step 5 — Distinguish Token Errors from RBAC

An API request using a token can return:

| Symptom | Possibility | What to investigate |
| --- | --- | --- |
| **401 Unauthorized** | Invalid/expired token, wrong audience/issuer/binding | Token supplier, audience, validator, kubelet rotation |
| **403 Forbidden** | Identity authenticated, lacks permissions | ServiceAccount, Role, RoleBinding, admission |
| Timeout / TLS error | Network/DNS/certificate error | Service DNS, CNI, NetworkPolicy, trust store |
| Requests succeed initially then fail later | Cached token expired | Does the app reopen the token file? |
| Fails only on Pods on one Node | Kubelet/node sync/volume runtime issue | Node events and kubelet/platform logs |
| Containers in same Pod read differently | Inconsistent mounts/UID/GID | Per-container `volumeMounts` and `securityContext` |

**Do not modify RBAC when the real issue is an unaccepted audience.** Conversely, a valid token does not grant a ServiceAccount permission to act.

## 17. Common Symptoms and Causes Table

| Symptom | Possible cause | Controlled remediation |
| --- | --- | --- |
| **FailedMount** because ConfigMap does not exist | Wrong name/namespace or object not yet applied | Create the right object before Pod/Deployment |
| **FailedMount** because Secret key is missing | `items.key` does not exist | Fix key/path or source of truth |
| Pod runs yet expected file is absent | `optional` source, wrong `items`, or different `mountPath` | Compare Pod volume spec with filesystem |
| Secret file exists yet non-root process fails to read | UNIX permissions/ownership/`fsGroup` | Inspect mode/UID/GID; do not use `0777` |
| ServiceAccount token file not created | TokenRequest/kubelet/API issue or wrong path/spec | Pod Events, node/control plane, config |
| Token file exists yet API returns 401 | Invalid audience/expiry/issuer | Fix audience and token refresh |
| API returns 403 | ServiceAccount RBAC lacks permission | Grant narrow Role/RoleBinding in the right namespace |
| `automount=false` yet token still exists | Explicit `serviceAccountToken` projection present | Inspect live `volumes`/`volumeMounts` |
| Token expires after running for hours | App cached old token file or `subPath` used | Reload token path when needed, remove `subPath` |
| ConfigMap API updated yet file temporarily stale | Kubelet sync/cache/watch delay | Wait/measure sync, check kubelet health |
| ConfigMap file updated yet Java still uses v1 | App reads only at startup | Framework reload or Pod rollout |
| Secret rotated yet connections still use old one | Connection pool/token supplier cache | Controlled credential and connection refresh |
| Projected volume rejects writes | It is a read-only volume | Use `emptyDir`/PVC for writable data |
| Two sources share same filename/path | Unpredictable collision/override | Separate subdirectories via `items.path` |
| Downward API labels do not change in env | Env vars static from startup | Use volume files and reload when needed |
| Invalid `resourceFieldRef` | Wrong `containerName`/`resource`/`divisor` | Check container name and schema |
| New Pod gets `FailedMount` while old Pods keep running | Referenced object deleted/changed mid-rollout | Restore source, manage versions |
| Immutable ConfigMap cannot be edited | `immutable: true` | Create versioned object and update template |
| File permissions right yet sidecar without token need sees it | Entire volume mounted into sidecar | Split volumes/mounts per container |
| Secret/token exposed in logs | Code/debug printed data | Revoke credential, redact, incident response |
| Windows cluster rejects `fsGroup` pattern | Different platform semantics | Design separately and verify docs/runtime |
| No suitable Pod Node | Scheduler constraint, not volume | Inspect `FailedScheduling` and resource requests |
| Changing ServiceAccount did not change permissions as expected | RoleBindings/token identity, Pod lifecycle | Check SA, RBAC, and Pod rollout |
| Config and credential update out of sync | Two API objects update independently | Versioning/rollout/overlap window |
| Container uses hardcoded `/etc/app` path | `mountPath` differs from path app reads | Fix app config or mount path safely |
| Kubelet fails to refresh token during API server outage | TokenRequest temporarily unavailable | Monitor node/control plane, recovery policy |
| GitOps overwrites newly patched ConfigMap | Desired-state source was not updated | Fix Git/controller ownership |
| Stale file persists via open file descriptor | Atomic writer swapped symlink, process holds old inode | Close/reopen the path properly |
| Pod file tree shows `..data` | Normal atomic writer mechanism | Do not manually modify internal symlinks |
| `ReadinessProbe` fails despite file having data | Wrong mode/permissions or command/path | Test permissions as app UID, check probe events |

## 18. Pre-Production Design Checklist

### Sources and Paths Design

- [ ] Is **projected** truly the right volume type rather than PVC/`emptyDir`?
- [ ] Are all four selected sources genuinely needed by each container?
- [ ] Are referenced ConfigMaps/Secrets in the same namespace as the Pod?
- [ ] Are **items.key** and **items.path** accurate with no collisions/overlaps?
- [ ] Are subdirectories separated into **config**, **secrets**, **meta**, and **identity**?
- [ ] Is `optional` reserved solely for truly optional data?
- [ ] Are chosen `downwardAPI`/`resourceFieldRef` fields confirmed supported on the cluster?
- [ ] Are immutable or versioned ConfigMaps/Secrets used where rollouts are required?

### Identity and Security

- [ ] Does this container truly need **serviceAccountToken**?
- [ ] If yes, does **audience** match the validator and purpose?
- [ ] Does **expirationSeconds** align with policy and token-refresh libraries?
- [ ] Is **automountServiceAccountToken** set intentionally to avoid accidentally mounting default tokens?
- [ ] Does the ServiceAccount have **minimal RBAC** or zero permissions if not calling the API?
- [ ] Are Pod/Deployment creation, Secret get/patch, and `exec` permissions restricted?
- [ ] Do UNIX file modes and ownership work with **runAsUser/fsGroup** on the real platform?
- [ ] Are tokens/Secrets mounted only into containers that need them and never printed in logs/metrics?
- [ ] Are Secrets governed by encryption/secret manager/audit policies?
- [ ] Are egress policies and TLS/identity validation enforced for systems receiving tokens?
- [ ] Is there an incident/rotation procedure if a token/Secret is exposed?

### Updates and Operations

- [ ] Does the application reload ConfigMap/Secret/token files when contents change?
- [ ] Is **subPath** avoided for sources that must update?
- [ ] Has kubelet sync delay been measured and an appropriate update SLO defined?
- [ ] Is credential rollover backed by an overlap window so unsynced replicas do not fail?
- [ ] Does the Deployment rollout configure readiness/`maxSurge`/`maxUnavailable` and adequate capacity?
- [ ] Are ConfigMaps/Secrets created before new Pods reference them?
- [ ] Is there a versioning/checksum or rollout mechanism if the app reads only at startup?
- [ ] Does GitOps/controller ownership avoid conflicts with hot-patching?
- [ ] Are metrics/Events alerting on `FailedMount`, auth failures, and config drift?
- [ ] Is there a runbook separating scheduler-Pending Pods from mount failures?
- [ ] Are cleanup and rollback ready for ConfigMap/Secret versions after stability verification?

## 19. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "A projected volume is a temporary write disk." | It is a read-only set of files from supported sources |
| "One projected volume equals one Secret." | It can combine ConfigMap, Secret, downwardAPI, and tokens |
| "Having a `secrets/` folder blocks sidecars automatically." | The boundary is mounts, permissions, and container security |
| "Updating ConfigMap data restarts the Deployment." | Files may update, yet Pods/apps do not automatically restart/reload |
| "Secrets always update instantaneously." | Kubelet sync/cache introduces delay |
| "Kubernetes automatically reloads properties inside Java." | App/framework must reload or roll out |
| "`subPath` receives updates like a directory mount." | `subPath` can remain pinned to an old version |
| "`readOnly` mount means root processes cannot read the Secret." | Read-only blocks writes, not reads when authorized |
| "Secret base64 is encryption." | Base64 is merely encoding |
| "The Pod's ServiceAccount needs `get secrets` to mount a Secret." | Kubelet fetches the Secret; Pod creation/ref permissions are also sensitive |
| "Denying `get secret` stops anyone from creating a Pod to read a Secret." | Anyone controlling Pod specs can declare a volume reference |
| "Downward API is the entire Kubernetes API." | Only supported Pod/container fields |
| "`metadata.labels` in env updates automatically when labels change." | Env vars are usually fixed at startup; volume files can update |
| "`resourceFieldRef` shows live CPU consumption." | It reports declared requests/limits, not live usage |
| "`automount=false` guarantees no token ever exists." | Explicit projection can still mount a token |
| "Any token audience can call the Kubernetes API server." | The API server/validator must accept that audience |
| "`expirationSeconds` is the exact interval the token changes." | It is the desired lifetime; kubelet refreshes on its own schedule |
| "Projected tokens can be safely logged for debugging." | They are sensitive bearer credentials |
| "Swapping a service account token grants admin rights." | RBAC and validation still determine permissions |
| "All sources update together like a DB transaction." | Each has its own lifecycle and timestamps |
| "Secrets/ConfigMaps can be referenced cross-namespace directly in `source`." | Namespaced source refs must reside in the Pod's namespace |
| "Deleting a Pod deletes ConfigMaps and Secrets." | Those API objects have independent lifecycles |
| "`readOnlyRootFilesystem` bans all volume types." | Separate writable volumes can still be mounted if designed |
| "Setting `0444` on tokens to fix permission errors is always safe." | World-readable expands credential read exposure |
| "Scaling replicas fixes `FailedMount` on a missing Secret." | Additional Pods continue failing on the missing source |
| "All projected sources work identically across all versions." | Sources/features depend on API version and platform |

## 20. Self-Assessment Questions

1. How does a projected volume differ from **emptyDir** in purpose and writability?
2. What are the four core sources combined in this lesson?
3. What role does **volumes[].projected.sources** play in `Pod.spec`?
4. How does **items.key** differ from **items.path**?
5. Why should config, secrets, metadata, and tokens be placed in separate subdirectories?
6. If a ConfigMap and a Secret both have a **settings.json** key, how do you avoid path conflicts?
7. If a required Secret key does not exist, how might the Pod behave?
8. When should **optional: true** be used, and when does it mask a serious error?
9. Why should a ConfigMap never hold a database password?
10. What object do **metadata.name**, **metadata.namespace**, and **metadata.labels** in the Downward API describe?
11. What is the update difference between Downward API **environment variables** and **volume files**?
12. Does `resourceFieldRef` **requests.cpu** report live CPU usage or requested resources?
13. How is a value of **250m** with divisor **1m** typically rendered?
14. How does a projected ServiceAccount token differ in lifecycle from a static Secret token?
15. What does **audience** mean when a token is consumed by an external validator?
16. Does **expirationSeconds: 3600** guarantee the token rotates strictly once per hour?
17. Why does a Java client need a mechanism to reopen the token file when credentials rotate?
18. Can a Pod with **automountServiceAccountToken: false** still have an explicit projected token?
19. Why can a ServiceAccount with a valid token still receive **403 Forbidden**?
20. When a token is rejected with **401**, which causes should you investigate?
21. Why can a projected file be updated on disk while a Java app still uses the old config?
22. How does **subPath** affect updates to ConfigMap/Secret/tokens?
23. How does the **..data** symlink relate to the file update mechanism?
24. Why is `defaultMode` **0440** alone insufficient to guarantee a process with UID 10001 can read the file?
25. What role does **fsGroup** play on Linux, and why must effectiveness be verified?
26. If a sidecar only needs the Pod name, should you mount the entire volume containing Secrets/tokens into the sidecar?
27. Why must Pod-creation permissions be guarded just as carefully as Secret-read permissions?
28. If a ConfigMap and Secret change in two separate steps, how does the app risk reading an inconsistent state?
29. Does changing ConfigMap data automatically trigger a Deployment `RollingUpdate`?
30. When using versioned Secrets, how should you update the Deployment and preserve a rollback window?
31. In the lab, why use **test -r**/**test -s** on the Secret/token instead of **cat**?
32. How do you distinguish a Pod Pending due to scheduling from a Pod stuck on **FailedMount**?
33. When a container image lacks **sh** or **ls**, how should you debug a projected volume according to procedure?
34. Why does **readOnlyRootFilesystem: true** not replace a read-only projected volume?
35. If the API server has an outage, how can `serviceAccountToken` refresh be affected?
36. When should you choose a PVC, CSI ephemeral, a Secret manager, or External Secrets instead of a simple projected volume?

**Key takeaway:** **A projected volume aggregates ConfigMap config, Secret data, Downward API metadata, and `serviceAccountToken` into a single read-only Pod file tree.** Each source has **different paths, modes, access permissions, refresh mechanisms, and lifecycles**: ConfigMap/Secret/downwardAPI may be updated by the kubelet with latency, while tokens are requested per **audience/expirationSeconds** and must be re-read by the application on rotation. **Do not use `subPath` for data that must refresh**, never print Secrets/tokens to logs, restrict RBAC and mounts, and verify the full chain **API objects → kubelet projection → file permissions → app reload/authentication** when troubleshooting. In production, manage versioning, rollouts, rotation, observability, and rollbacks from your desired-state sources.
