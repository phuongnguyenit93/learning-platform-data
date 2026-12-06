# Mounting Volumes and Sharing Data Between Containers in the Same Pod

A Kubernetes Pod can run multiple containers cooperating to perform a task. For example, the first container generates a report as a file, while the second container reads that report to send it out. Both containers have their own root filesystems: container A writing `/tmp/report.json` **does not mean** container B automatically sees that file. For both to see the same data area, we declare a **Pod-level volume** and **mount that volume into each container**.

This lesson belongs to the **Pods and Containers** chapter along the journey of learning how Kubernetes orchestrates applications from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. The direct focus here is the data path **between containers in the same Pod**, choosing volume types by data lifecycle, and verifying and operating safely. You will practice with `emptyDir`, then contrast it with ConfigMap, Secret, and PersistentVolumeClaim (PVC).

After this lesson, you will be able to:

- Distinguish a **container's private filesystem** from a **Pod-level declared volume**.
- Explain the relationship among `spec.volumes`, `containers[].volumeMounts`, `name`, and `mountPath`.
- Run a Pod with a writer container and a reader container sharing one `emptyDir`.
- Predict which data survives a **container restart**, which data is lost when a **Pod is replaced**, and when a PVC is needed.
- Use `readOnly`, filesystem permissions, and safe writing patterns to avoid overwrite corruption or data leaks.
- Distinguish mount errors, write-permission errors, out-of-space issues, and application errors through Pod status and Events.

## 1. The Problem: Two Containers Do Not Automatically Share Filesystems

Suppose a Pod contains two containers:

1. **writer:** creates an output file at `/work/result.txt`.
2. **reader:** reads the output to display or process further.

If writing only to the container/image filesystem layer, each container has its own writable layer. Even if both containers use the **same image**, data produced in `writer`'s writable layer does not appear in `reader`'s writable layer.

~~~text
Pod: report-worker
├── Container writer
│   └── Separate filesystem
│       └── /work/result.txt  ← just created by writer
└── Container reader
    └── Separate filesystem
        └── /work/result.txt  ← does not automatically exist
~~~

This differs from **networking within the same Pod**. Containers in a Pod share the Pod network namespace and commonly reach each other via `localhost` and corresponding ports. Yet **sharing a network does not mean sharing a filesystem**, nor sharing all process memory.

To share files, Kubernetes introduces volumes:

~~~text
Pod: report-worker
│
├── spec.volumes:
│   └── shared-data  (e.g., emptyDir)
│
├── Container writer
│   └── volumeMounts:
│       └── shared-data → /work
│           └── /work/result.txt
│
└── Container reader
    └── volumeMounts:
        └── shared-data → /incoming
            └── /incoming/result.txt

        Same file on one volume,
        even though paths inside the two containers differ.
~~~

Each container still has its own root filesystem; **only areas mounted from the same volume share data**. In the example, `writer`'s `/work/result.txt` and `reader`'s `/incoming/result.txt` point to the exact same file inside volume `shared-data`.

## 2. Two Required Configuration Places: volumes and volumeMounts

Kubernetes declares volumes in two layers:

| Declaration | Where It Lives | What It Determines |
| --- | --- | --- |
| `spec.volumes[]` | Pod level | **Data source** of the volume: `emptyDir`, PVC, ConfigMap, Secret, projected, CSI, etc. |
| `spec.containers[].volumeMounts[]` | Inside each container | **Which container** sees the volume, at which path, and whether it is mounted read-only |
| `volumes[].name` | Pod level | Internal identifier for containers to reference the volume |
| `volumeMounts[].name` | Inside container | Must match the name of a volume in `spec.volumes[]` |
| `volumeMounts[].mountPath` | Inside container | Directory/path where the container accesses the volume |
| `volumeMounts[].readOnly` | Inside container | When `true`, this mount blocks writes from that container |
| `volumeMounts[].subPath` | Inside container, optional | Mounts only a subpath within the volume instead of the entire volume |

Minimal structural snippet to show the relationship:

~~~yaml
spec:
  volumes:
    - name: shared-data
      emptyDir: {}
  containers:
    - name: writer
      image: busybox:1.36
      volumeMounts:
        - name: shared-data
          mountPath: /work
    - name: reader
      image: busybox:1.36
      volumeMounts:
        - name: shared-data
          mountPath: /incoming
          readOnly: true
~~~

The YAML above **is not a runnable Pod yet** because it lacks keep-alive commands and metadata, but it shows the same `name: shared-data` referenced in both containers. Each container can pick a different `mountPath`.

### 2.1. Volume Name Is Not the Directory Name

The volume name `shared-data` is only an internal Pod identifier; it does not have to match any directory name. Changing `reader`'s mount from `/incoming` to `/reports` does not change the volume's contents—only the path `reader` uses to access it.

Conversely, if `writer` mounts volume `shared-data` while `reader` mounts a **different** volume, even if both set `mountPath: /work`, no data is shared. Identical path strings inside two containers do not prove they point to the same volume.

### 2.2. Mounting Can Shadow Files Built Into the Image

Suppose an image packages `/app/config/default.yaml`. Mounting a volume onto the **entire `/app/config` directory** hides the image's original contents in that directory while the container runs. The file in the image is not necessarily deleted, yet it is no longer visible at the mounted path.

This explains why an app can report "missing config" after mounting a ConfigMap or PVC directly over a directory holding default files. To avoid this, consider mounting into a dedicated subdirectory or configuring the app to read from the mounted path; when using `subPath`, be aware of config-update limitations discussed later.

## 3. Choosing Volume Types by Data Lifecycle

**Not all volumes serve the same purpose or share the same lifetime.** Some act as Pod scratch space, some inject configuration from the API, and some rely on persistent storage infrastructure.

| Type | Data Source / Use Case | Shared Among Containers in Pod? | Lifecycle and Key Limits |
| --- | --- | --- | --- |
| `emptyDir` | Scratch workspace; cache, container-generated files, intermediate data | Yes, when mounting the same volume name | Lives for the Pod's lifetime on the node; data lost when Pod leaves the node |
| `emptyDir.medium: Memory` | `emptyDir` backed by tmpfs in RAM where supported | Yes | Ephemeral; counts toward memory usage, requires capacity limits |
| `configMap` | Non-confidential configuration supplied by Kubernetes | Yes, mounted into multiple containers | Typically mounted read-only; config updates are not instantaneous |
| `secret` | Sensitive data supplied to containers | Yes, for containers allowed to mount it | Volume mounted read-only; Secrets and access must be protected |
| `projected` | Combines multiple sources like ConfigMap, Secret, ServiceAccount token | Yes | Suits config/tokens; follows each source's rules and update behavior |
| `persistentVolumeClaim` | Storage provisioned via PVC/PV and storage driver | Yes | Can retain data across Pod deletion/recreation while PVC/PV exists and storage supports it |
| `hostPath` | Path on the node's filesystem | Technically yes | Security risks and node coupling; should not be the default for apps |

Do not use `hostPath` as a "quick PVC replacement" in multi-node environments: files are tied to one specific node, host permissions can be overly broad, and a Pod rescheduled to another node will not automatically have that data.

### 3.1. Why Is `emptyDir` the First Choice for Temporary Files Between Sidecars?

`emptyDir` is created when the Pod is assigned to a node. It starts as an empty directory (unless an initialization step writes to it). Multiple containers in the **same Pod** can read/write inside it according to filesystem permissions.

When a container crashes and kubelet restarts **the container within the same Pod**, `emptyDir` still belongs to the existing Pod so data is typically preserved. When the Pod is deleted, evicted, or recreated with a **different UID**, the old Pod's `emptyDir` does not carry over to the new Pod.

Key point to remember: **`emptyDir` means "shared inside the Pod", not "long-term storage"**.

## 4. Complete Hands-On: writer and reader Sharing an emptyDir

This lab needs no StorageClass or PVC—just a cluster capable of running Pods and permission to create Pods in a test namespace. The `busybox:1.36` image provides a shell and file utilities for easy observation.

### 4.1. Environment Preparation

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace volume-lab
~~~

Only create `volume-lab` when you are certain you are on a test cluster and this namespace holds no resources belonging to others. If you lack `create namespaces` permission, use a test namespace assigned by your administrator and adjust the namespace name across commands.

You can check permissions:

~~~bash
kubectl auth can-i create pods -n volume-lab
kubectl auth can-i get pods -n volume-lab
kubectl auth can-i create pods/exec -n volume-lab
~~~

If any returns `no`, you need appropriate RBAC permissions; changing the namespace name will not grant permissions automatically.

### 4.2. Manifest for Two Containers Sharing One Volume

Create `shared-emptydir.yaml` on the machine running `kubectl`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-volume-demo
  labels:
    app: shared-volume-demo
spec:
  restartPolicy: Always
  volumes:
    - name: common-data
      emptyDir:
        sizeLimit: 64Mi
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          count=0
          while true; do
            count=$((count + 1))
            printf 'version=%s\n' "$count" > /data/message.tmp
            mv /data/message.tmp /data/message.txt
            echo "writer published version=$count"
            sleep 5
          done
      volumeMounts:
        - name: common-data
          mountPath: /data
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 64Mi
          ephemeral-storage: 128Mi
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if [ -f /incoming/message.txt ]; then
              cat /incoming/message.txt
            else
              echo "waiting for writer"
            fi
            sleep 5
          done
      volumeMounts:
        - name: common-data
          mountPath: /incoming
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

**Configuration explanation:**

1. `spec.volumes[0]` names `common-data` and declares type `emptyDir`. `sizeLimit: 64Mi` helps cap uncontrolled temporary writes; it is not pre-reserved guaranteed space.
2. Container `writer` mounts `common-data` at `/data` and generates new content every 5 seconds.
3. Container `reader` mounts the **same** `common-data` at `/incoming` with `readOnly: true`. Reader can read the file but cannot write through this mount.
4. `writer` writes to a temporary file `message.tmp` and uses `mv` to replace `message.txt` **on the same filesystem**. This reduces the chance of `reader` seeing a half-written file compared to overwriting the target file directly.
5. Both containers have separate `requests`/`limits` yet share the Pod's volume. `emptyDir` space remains node ephemeral storage and is subject to eviction policies.
6. `restartPolicy: Always` applies at the Pod level, fitting continuously looping containers; if a container exits, kubelet restarts it per policy.

**Note:** using `mv` demonstrates atomic file replacement on a local filesystem when source and target live on the same volume. It does not by itself solve concurrent multi-writer coordination or durability guarantees flushing to disk before power loss.

### 4.3. Deploy and Inspect the Pod

~~~bash
kubectl -n volume-lab apply -f shared-emptydir.yaml
kubectl -n volume-lab wait --for=condition=Ready pod/shared-volume-demo --timeout=120s
kubectl -n volume-lab get pod shared-volume-demo -o wide
kubectl -n volume-lab describe pod shared-volume-demo
~~~

Expected output:

- `READY` shows `2/2` because both `writer` and `reader` are running and ready under standard container conditions.
- `describe pod` lists volume `common-data` of type `EmptyDir` and two mounts with different paths.
- The Pod has **one** IP and is bound to **one** Node. Both containers run on that same node.

If the Pod is `Pending`, inspect Events and requests/node capacity; if `ImagePullBackOff`, check the registry; if `ContainerCreating` stalls, inspect Events for sandbox creation or volume mounting. Do not assume volume functionality is broken before the Pod can even start.

### 4.4. Observe the Shared Data

~~~bash
kubectl -n volume-lab logs shared-volume-demo -c writer --tail=10
kubectl -n volume-lab logs shared-volume-demo -c reader --tail=10
kubectl -n volume-lab exec shared-volume-demo -c writer -- cat /data/message.txt
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/message.txt
~~~

You might see:

~~~text
writer: version=7 at /data/message.txt
reader: version=7 at /incoming/message.txt
~~~

The version number is illustrative; since `writer` updates every 5 seconds, two reads at slightly different instants can show **different versions**. What matters is that `reader` sees the file from the shared mount.

To verify explicitly, write a marker file in `writer` and read it from `reader`:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c writer -- sh -c 'printf "shared-by-volume\n" > /data/marker.txt'
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/marker.txt
~~~

**PASS:** the second command prints `shared-by-volume`. This proves the file is shared through the volume rather than containers sharing a root filesystem layer.

Test `reader`'s read-only mount:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c reader -- sh -c 'echo test > /incoming/new.txt'
~~~

**Expect this command to fail with a read-only filesystem error**. This is the intended outcome of `readOnly: true`; it does not mean the whole volume is unwritable, as `writer` still writes through its writable mount.

### 4.5. Verify the Difference Between Container Restart and Pod Replacement

Record the Pod UID and restart count:

~~~bash
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.status.containerStatuses[?(@.name=="writer")].restartCount}{"\n"}'
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/marker.txt
~~~

If you want to **intentionally** verify a container restart, do this only in a lab namespace/cluster you own. The following terminates PID 1 **inside container `writer`**; the `exec` session may return an error when the container disconnects:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c writer -- sh -c 'kill -KILL 1'
~~~

After kubelet restarts `writer`, observe:

~~~bash
kubectl -n volume-lab get pod shared-volume-demo
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.status.containerStatuses[?(@.name=="writer")].restartCount}{"\n"}'
kubectl -n volume-lab exec shared-volume-demo -c reader -- cat /incoming/marker.txt
~~~

**Expectation:** the Pod UID stays the same, `writer`'s `restartCount` increments, and `reader` can still read the marker file. `emptyDir` belongs to the **Pod**, so the new container instance mounts the same volume again.

Next, to verify data loss upon **Pod deletion**, run in the lab:

~~~bash
kubectl -n volume-lab delete pod shared-volume-demo --wait=true
kubectl -n volume-lab apply -f shared-emptydir.yaml
kubectl -n volume-lab wait --for=condition=Ready pod/shared-volume-demo --timeout=120s
kubectl -n volume-lab get pod shared-volume-demo -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n volume-lab exec shared-volume-demo -c reader -- sh -c 'test ! -e /incoming/marker.txt && echo "old marker absent"'
~~~

**Expectation:** the new Pod has a new UID; `marker.txt` **is gone** because it was not recreated in the new Pod lifecycle. `writer` still generates a fresh `message.txt`, so checking only for `message.txt` **is not enough to prove old data survived**.

This is the key distinction between shared temporary storage and persistent storage.

## 5. Init Container: Writing Preparatory Data for the Main Container to Read

A common coordination pattern is an **init container** preparing data before application containers run. Regular init containers run to completion and exit successfully; the main container starts only after required init containers succeed.

Example generating an HTML page in an init container, then having NGINX serve that exact file. Create `init-shared-volume.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-volume-demo
spec:
  volumes:
    - name: web-content
      emptyDir: {}
  initContainers:
    - name: generate-index
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf '<h1>Content generated by init container</h1>\n' \
            > /work/index.html
      volumeMounts:
        - name: web-content
          mountPath: /work
  containers:
    - name: web
      image: nginx:1.27-alpine
      ports:
        - containerPort: 80
      volumeMounts:
        - name: web-content
          mountPath: /usr/share/nginx/html
          readOnly: true
~~~

Apply and verify:

~~~bash
kubectl -n volume-lab apply -f init-shared-volume.yaml
kubectl -n volume-lab wait --for=condition=Ready pod/init-volume-demo --timeout=120s
kubectl -n volume-lab get pod init-volume-demo
kubectl -n volume-lab exec init-volume-demo -c web -- cat /usr/share/nginx/html/index.html
~~~

**PASS:** container `web` reads the content generated by the init container. Here volume `web-content` persists across the init container finishing and the main container starting because **both belong to the same Pod**.

The advantage of this pattern is separating preparation tasks (generating files, downloading assets, rendering configs) from the serving process. However:

- A regular init container completes upfront; it does not keep syncing files while the app runs. For continuous updates, use a running sidecar or another mechanism.
- Data in `emptyDir` is still lost when the Pod is deleted/recreated; the new Pod runs the init container again to produce new data.
- Mounting `web-content` at `/usr/share/nginx/html` shadows NGINX's built-in image directory contents while the container runs. In this example, that is the intended behavior.

### 5.1. When to Use a Sidecar Instead of an Init Container?

| Need | Commonly Fitting Pattern |
| --- | --- |
| Prepare a file before the app starts | Init container + shared volume |
| Continuously transform or update files while the app runs | Sidecar + shared volume |
| Share non-confidential config files | ConfigMap volume (usually no writer container needed) |
| Share secrets as files | Secret volume mounted only into containers that need them |
| Preserve data across Pod recreation | PVC/PV and appropriate storage backend |

For example, a sidecar reading app logs from a volume only makes sense when an app **must** write logs to a file. In Kubernetes, the preferred way for standard app logs remains writing to `stdout/stderr` so kubelet and log collectors handle them, avoiding unnecessary container lifecycles and file synchronization.

## 6. ConfigMap and Secret: Shared Volumes for Configuration

When the goal is not sharing **application-written files** but distributing **configuration** to one or more containers in a Pod, you can use a ConfigMap or Secret as the volume source.

### 6.1. Example: Mounting a ConfigMap Into Two Containers

Create a ConfigMap in the lab namespace:

~~~bash
kubectl -n volume-lab create configmap app-settings \
  --from-literal=mode=staging \
  --from-literal=featureA=enabled
~~~

In the Bash example above, `\` at the end of lines continues the command on Unix shells. If using PowerShell, write `kubectl -n volume-lab create configmap app-settings --from-literal=mode=staging --from-literal=featureA=enabled` on **one line**.

Snippet mounting the same ConfigMap into two containers:

~~~yaml
spec:
  volumes:
    - name: settings
      configMap:
        name: app-settings
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: settings
          mountPath: /etc/myapp
          readOnly: true
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: settings
          mountPath: /settings
          readOnly: true
~~~

This is an **illustrative snippet** needing `apiVersion`, `kind`, and `metadata` to be a standalone Pod. Container `worker` sees `/etc/myapp/mode`, and `inspector` sees `/settings/mode`. File contents match because both mount the same ConfigMap volume.

A ConfigMap is not suitable for an application to write runtime data into: ConfigMap volumes are mounted **read-only**. If an app needs to edit a config file, copy initial config into an `emptyDir` via an init container and write to that workspace. When doing so, clarify the "source of truth" and how updates to the ConfigMap sync.

### 6.2. Do ConfigMap Updates Immediately Appear Inside Containers?

Do not assume "updating a ConfigMap changes the file in the Pod instantaneously." Kubernetes updates ConfigMap volume data **eventually**, depending on kubelet's sync period and cache; the application must also actively re-read or reload configuration.

An important exception: ConfigMaps or Secrets mounted via **`subPath` do not receive automatic updates** from the volume source in running Pods under standard behavior. If the app reads configuration **via environment variables**, updating the ConfigMap does not alter running process environments either; restarting/rolling out Pods safely is normally required.

### 6.3. Secrets and Access Permissions

A Secret can supply certificates, tokens, or passwords as files. Yet **do not mount every Secret into every container in a Pod** just because they share a Pod:

- Only containers that strictly need to read a secret should declare that mount.
- Never print Secret files to logs or place real values into labs or repositories.
- Permission to read a Secret object via the Kubernetes API and permission to read mounted files inside a container are **two separate layers**.
- Secret `data` is base64-encoded in the API, **not inherently encrypted security**.
- Proper RBAC, encryption at rest, rotation workflows, and scoped identities are needed.

If multiple containers mount the same Secret, each mounted container can read it subject to filesystem permissions. Isolating Secrets by namespace does not replace controlling **which containers get access to the secret**.

## 7. When Data Must Survive Pod Replacement: PVC

`emptyDir` fits caches and intermediate files tied to the Pod lifecycle. For data that must survive Pod deletion, rollouts, or node replacement (when storage supports it), evaluate **PersistentVolumeClaim (PVC)** and corresponding storage classes.

### 7.1. PVCs Are Mounted Similarly to emptyDir

In a Pod, linking still uses `volumes[].name` and `volumeMounts[].name`. The difference is the **source**:

~~~yaml
volumes:
  - name: persistent-data
    persistentVolumeClaim:
      claimName: app-data
containers:
  - name: writer
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: persistent-data
        mountPath: /data
  - name: reader
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: persistent-data
        mountPath: /incoming
        readOnly: true
~~~

This is an **illustrative Pod spec snippet**, not a full manifest. A PVC named `app-data` must exist in the **same namespace as the Pod**, and the PVC must bind to a matching PV. A Pod cannot directly mount a PVC from another namespace merely by specifying `claimName`.

To illustrate dynamic PVC provisioning, declare a PVC such as:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

This PVC manifest assumes the cluster has a **default StorageClass** or a matching pre-existing PV. Otherwise, specify a valid `storageClassName` or ask an administrator to provision storage. With `volumeBindingMode: WaitForFirstConsumer`, the PVC may remain `Pending` until a Pod using the volume is scheduled and selects a suitable node; this is not necessarily an error.

### 7.2. Access Modes Do Not Mean "Number of Containers Allowed to Mount"

| Access Mode | Core Meaning | Relation to Multi-Container Pods |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by **one node at a time** per access mode semantics | **Multiple containers in the same Pod** on that node can share it; RWO does not mean "only one container" |
| `ReadOnlyMany` (ROX) | Volume can be mounted read-only by many nodes if driver/storage supports | Suits read-only data sharing, not active writer updates |
| `ReadWriteMany` (RWX) | Volume can be mounted read-write by many nodes if driver/storage supports | Needed only when design requires sharing across multiple nodes/Pods that support it, not required for two containers in one Pod |
| `ReadWriteOncePod` (RWOP) | Where supported by cluster/CSI, ensures volume is mounted read-write by **a single Pod** cluster-wide | Multiple containers **within that same Pod** can still use the volume; not "one container" |

Access mode governs **node- or Pod-level attach/mount constraints**, not file locking. Two processes writing the same file still risk race conditions and require application-level synchronization.

### 7.3. Does Using a PVC Automatically Guarantee Absolute Durability?

No. A `Bound` PVC shows the claim is bound to a PV, yet does not prove the driver mounts cleanly, files are writable, the backend has backups, or data survives an entire regional outage.

Questions to answer in real systems:

- Which zones/nodes do the driver and StorageClass support? Does attach/detach work if the Pod moves to another node?
- Are backups, snapshots, restore tests, and encryption in place?
- Does the access mode fit replica counts, concurrent write patterns, and topology?
- Is the reclaim policy `Delete` or `Retain` if the PVC is deleted?
- Does the app need file locking/consistency, or should it use a proper database?

A PVC **decouples storage lifecycle from Pod lifecycle** when storage is properly configured. It does not turn multiple app replicas into an automatically synchronized data system.

## 8. File Permissions When Multiple Containers Mount the Same Volume

A shared volume **does not automatically grant read/write permissions to everyone**. Access also depends on:

- UID/GID of processes in each container.
- Ownership and mode bits of mounted files and directories.
- The `readOnly` flag on the mount.
- Container and Pod `securityContext`, and `fsGroup` (where supported by the volume type/driver).
- Cluster security policies and the underlying filesystem.

For instance, `writer` runs as UID 1000 and creates a file with mode `0600`; `reader` runs as UID 2000 with a read-write mount yet still gets **Permission denied** due to Unix filesystem permissions. Conversely, if `reader` has Unix write permissions but its mount has `readOnly: true`, it cannot write through that mount.

### 8.1. Example Group Permission Design

~~~yaml
spec:
  securityContext:
    fsGroup: 2000
  volumes:
    - name: shared-data
      emptyDir: {}
  containers:
    - name: writer
      image: busybox:1.36
      securityContext:
        runAsUser: 1000
        runAsGroup: 2000
      volumeMounts:
        - name: shared-data
          mountPath: /data
    - name: reader
      image: busybox:1.36
      securityContext:
        runAsUser: 1001
        runAsGroup: 2000
      volumeMounts:
        - name: shared-data
          mountPath: /incoming
          readOnly: true
~~~

This is a **configuration snippet illustrating identity and permissions**, without keep-alive `command`s. `fsGroup` can help establish group ownership on supported volume types, yet **it does not automatically guarantee every subsequently created file has the mode or group your app expects**. If `writer` creates a `0600` file, `reader` cannot read it even with the same GID; configure `umask`, file modes, directory permissions, and security policies appropriately.

Different CSI drivers, filesystems, or volume types handle `fsGroup` differently; when errors occur, inspect driver documentation and Events rather than switching the whole Pod to root.

### 8.2. mountPath, readOnlyRootFilesystem, and Container Privileges

`securityContext.readOnlyRootFilesystem: true` makes the container's root filesystem read-only, while a suitable volume can still be mounted **writable** at a dedicated path depending on policy and volume type. This is a useful way to constrain where a process can write.

For example, an application can run with a read-only root filesystem while writing temporary cache into `/cache` mounted from an `emptyDir`. Check whether the image relies on other writable paths like `/tmp` or `/var/run`.

Never use `chmod 777` or root execution as a default fix for file-sharing errors. First determine actual UID/GID, file modes, read-only mounts, and volume capabilities.

## 9. Synchronization When Multiple Containers Read and Write

**Sharing a volume does not mean data is always consistent for applications.** A reader can read mid-write; two writers can overwrite each other; a newly created file that hasn't flushed may not survive a machine crash.

### 9.1. Publishing New Files Safely via Rename

~~~sh
# Writer writes to a temporary file on the same volume
printf 'report-v2\n' > /shared/report.tmp
mv /shared/report.tmp /shared/report.txt

# Reader reads the published file
cat /shared/report.txt
~~~

On filesystems supporting atomic rename within the same filesystem, renaming helps readers observe **either the old file or the new file**, minimizing partially written reads. However:

- This pattern assumes **one writer** or external writer coordination.
- If a reader opened the file before the rename, it may continue reading old content via its open file descriptor.
- Atomic rename does not automatically ensure data has been `fsync`ed to storage hardware.
- Network filesystems or special drivers require checking their specific guarantees.

For multi-writer systems, proper file locking, application protocols, queues, or databases may be needed. `emptyDir` does not provide transactions, mutexes, or consistency protocols.

### 9.2. When to Share Files vs. Use Networking?

| Need | Commonly Fitting Exchange Method |
| --- | --- |
| Two containers in the **same Pod** need temp files or transformed data | Shared volume like `emptyDir` |
| Main container and init container share initialization data | Shared volume in the Pod |
| Different Pods call each other's APIs | Service/DNS, HTTP/gRPC, or network protocols |
| Multiple Pods read/write durable data | Appropriate supported storage, or data systems designed for concurrency |
| Streaming event messages across workloads | Message broker, stream, or appropriate API |

All containers in the same Pod are scheduled onto **the same node**; they share deployment lifecycle and can be replaced together when the Pod is deleted. Do not cram independent services into one Pod solely to share files if they need independent scaling, rollouts, and fault isolation.

## 10. Troubleshooting Volumes Layer by Layer

First check **what state the Pod is in**, then inspect volumes/mounts, and only then inspect the program and filesystem permissions:

~~~bash
kubectl -n volume-lab get pods -o wide
kubectl -n volume-lab describe pod shared-volume-demo
kubectl -n volume-lab get events --sort-by=.lastTimestamp
kubectl -n volume-lab logs shared-volume-demo -c writer --tail=50
kubectl -n volume-lab logs shared-volume-demo -c reader --tail=50
~~~

Once the Pod is Running, inspect paths from **each container**:

~~~bash
kubectl -n volume-lab exec shared-volume-demo -c writer -- ls -la /data
kubectl -n volume-lab exec shared-volume-demo -c reader -- ls -la /incoming
kubectl -n volume-lab exec shared-volume-demo -c writer -- id
kubectl -n volume-lab exec shared-volume-demo -c reader -- id
~~~

| Symptom | Likely Areas to Investigate | Specific Checks |
| --- | --- | --- |
| Pod `Pending` | Scheduler cannot find a node matching resources/constraints, or PVC waiting to bind | `describe pod`, Events, node, and StorageClass |
| Prolonged Pod `ContainerCreating` | Volume mount, storage driver attach, or sandbox creation failure | `FailedMount`/`FailedAttachVolume` Events if present |
| Reader gets `No such file or directory` | Wrong `mountPath`, wrong filename, writer hasn't written yet, or containers mount different volumes | Compare `volumes[].name` with each `volumeMounts[].name` and run `ls` |
| Reader gets `Permission denied` | UID/GID, file/dir mode, `fsGroup`, or read-only mount | `id`, `ls -ln`, `securityContext`, Events |
| Writer gets `Read-only file system` | Wrong `readOnly` mount or writing to a read-only area | Check `volumeMount`, `readOnlyRootFilesystem`, actual path |
| File disappears after rollout | New Pod gets a fresh empty `emptyDir` | Compare Pod UID, controller rollout, and volume type |
| Pod evicted / disk pressure | Node or Pod ephemeral storage limit exceeded | `describe pod/node`, resource limits, Events |
| PVC `Pending` | No matching PV/StorageClass or waiting on `WaitForFirstConsumer` | `describe pvc` and Events |
| PVC `Bound` yet Pod fails to mount | CSI driver, node affinity, multi-attach, backend permissions | `describe pod`, Events, attach/mount status |
| Mounted ConfigMap readable yet unchanged | Sync delay, app hasn't reloaded, or `subPath` used | Check mount type, update timestamp, and app behavior |

### 10.1. Reading Status and Logs Properly

`kubectl get pod` shows a summary status. A container can enter `CrashLoopBackOff` due to missing config files or inability to write to a required directory. That does not mean Kubernetes automatically "resets" `emptyDir`; as long as the Pod UID hasn't changed, data in `emptyDir` still belongs to that Pod.

When a container keeps crashing:

~~~bash
kubectl -n volume-lab describe pod shared-volume-demo
kubectl -n volume-lab logs shared-volume-demo -c writer --previous
~~~

`--previous` retrieves logs from the previous container instance in the same Pod if still retained by the runtime. If the Pod was replaced, look up the old Pod in centralized logging; a new Pod's logs do not contain the previous Pod's container logs by default.

### 10.2. Distinguishing Full Disk From Full Memory

With default node-backed `emptyDir`, data consumes **local ephemeral storage** and can contribute to disk pressure or eviction. Filesystems configured with `emptyDir.medium: Memory` use RAM; tmpfs data counts toward the writing container's memory usage and is bounded by relevant memory limits. `sizeLimit` caps size, yet should not be treated as a pre-allocated resource reservation for the Pod.

When a Pod is `Evicted`, inspect Events, node conditions, and actual usage rather than blindly raising limits. Cleaning up unneeded files, setting proper requests/limits, and sizing storage for load help prevent eviction.

### 10.3. Do Not Use Volumes as a Shortcut Around RBAC

Permission to read a Secret/ConfigMap via the API and permission to read files inside a container are separate layers. Once a sensitive file is mounted into a container, any process with sufficient filesystem permissions can read it even without RBAC `get secret` access via the API. Therefore, protecting data inside a Pod depends on **mount design, securityContext, process permissions, and Secret management**, not API RBAC alone.

## 11. Practice Exercises

1. **Mount analysis:** `writer` mounts volume `shared` at `/producer`, while `reader` mounts the same volume at `/consumer`. Where will `/producer/a.txt` created by `writer` appear inside `reader`, and why?
2. **Lifecycle observation:** using Pod `shared-volume-demo`, write `marker.txt`, restart container `writer`, and check the file. Then delete/recreate the Pod and explain why the marker is gone.
3. **Testing `readOnly`:** why can't `reader` write to `/incoming` even though `writer` can still write to `/data` on the same volume?
4. **Volume selection:** an app generates temporary thumbnails for a sidecar to upload to object storage; if the Pod is lost, thumbnails can be regenerated. Choose `emptyDir` or PVC? What changes if the files are irreplaceable source data?
5. **Synchronization:** `reader` occasionally reads JSON missing a closing `}` while `writer` updates the file. Propose a safer publishing pattern and state its limitations with multiple writers.
6. **Permissions:** `writer` runs as UID 1000 and creates files with mode `0600`; `reader` runs as UID 1001 in the same group 2000. Can `reader` read the file? Why might `fsGroup` not be enough?
7. **ConfigMap:** why is a ConfigMap volume normally unsuitable for a writer to create new files, and why might updating a ConfigMap fail to update mounted data in a container using `subPath`?
8. **PVC:** two containers in the same Pod mount one `ReadWriteOnce` PVC. Will the config be rejected solely because there are two containers? When is `ReadWriteMany` actually needed?
9. **Troubleshooting:** a Pod stays in `ContainerCreating` with `FailedMount` Events. List three categories of causes to check before modifying the image or file-handling code.
10. **Design:** why shouldn't you put two applications that need independent scaling into one Pod just to share a filesystem?

### Self-Check Hints

- Q1: `/consumer/a.txt`, because both mount the same volume and internal paths may differ.
- Q2: Restarting a container in the same Pod retains `emptyDir`; a Pod with a new UID gets a new `emptyDir` without the old marker.
- Q3: `readOnly` applies **to `reader`'s mount**, not forcing `writer`'s mount to be read-only.
- Q4: Regenerable temp files use `emptyDir`; data that must persist requires evaluating PVCs, object storage, and backups.
- Q5: Write temp file + rename on the same filesystem where guarantees hold; multiple writers still require coordination/locking.
- Q6: Mode `0600` grants read/write only to the owner; sharing a group is insufficient without group read bits.
- Q7: ConfigMap is a read-only config source; `subPath` does not receive automatic updates like whole-volume mounts do.
- Q8: No; RWO primarily constrains nodes. RWX relates to multi-node write needs when supported by the driver.
- Q9: PVC binding/StorageClass, CSI attach/mount, filesystem permissions, or volume/node configuration.
- Q10: Containers in one Pod are scheduled together and share the Pod lifecycle; they cannot scale/roll out independently like two separate workloads.

## 12. Cleanup After Practice

Once you have recorded results and verified namespace `volume-lab` contains only your test resources:

~~~bash
kubectl -n volume-lab get pods
kubectl -n volume-lab get configmaps
kubectl -n volume-lab get pvc
kubectl delete namespace volume-lab
~~~

**Only delete the namespace you created for this lab.** Deleting a namespace also deletes all namespaced resources inside it; if extra PVCs were created during testing, deleting a PVC can cause the storage backend to delete the underlying volume depending on reclaim policy. Do not treat `kubectl get all` as a complete inventory of every resource type to review before deleting.

## Key Takeaways

For containers **in the same Pod** to share files, declare a volume in `spec.volumes` and mount the **same volume name** into each container via `volumeMounts`. `mountPath` can differ; `readOnly`, UID/GID, and filesystem permissions determine which process can read or write. `emptyDir` suits temporary data and survives container restarts inside the same Pod, yet **does not survive Pod replacement**. ConfigMap/Secret supply configuration through read-only mounts, while PVC/PV decouple storage from Pod lifecycle where drivers support it. Sharing a volume does not automatically provide synchronization, security, or durability; design must evaluate **Pod lifecycle, access permissions, concurrent updates, and storage behavior** before running in production.
