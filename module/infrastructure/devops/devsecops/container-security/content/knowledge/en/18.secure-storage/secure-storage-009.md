# Data Remaining After a Container or Volume Is Removed

A container finishing and disappearing from `docker ps -a` **does not mean every byte of data it processed has vanished**. Data can remain in named volumes, bind mounts, writable layers, image layers, build caches, centralized logs, backups, snapshots, or underlying storage devices. Similarly, deleting a Kubernetes Pod, PVC, or an entire namespace does not guarantee prior copies are deleted, and a cloud volume disappearing from the API does not mean physical media has been sanitized as required.

In the **DEVSECOPS_CONTAINER_SECURITY** module, learners build a security mindset across **build → distribution → runtime execution**: building secure images, vulnerability scanning, SBOMs, registries, Linux privilege limits, secrets management, Pod/Kubernetes policies, runtime protection, monitoring, and incident response. This lesson in the **Secure Storage** chapter focuses on **data remanence** — the persistence of data across one or more storage layers after a deletion action at the application/orchestrator layer.

**Key message:** Distinguish three levels of assurance:

1. **No longer visible via logical objects:** the container, file, volume, PVC, or snapshot no longer appears in queried listings.
2. **No longer accessible by unauthorized principals:** all references, copies, backups, credentials, and associated access permissions have been addressed.
3. **Data sanitized per security requirements:** appropriate sanitization/crypto-erasure matching the device type, driver, and lifecycle policy, with verifiable evidence.

Deleting objects via `docker rm`, `docker volume rm`, or `kubectl delete pvc` may achieve the first level, yet **does not automatically prove** the second or third.

## Learning Objectives

After this lesson, you can:

1. Distinguish data in **image layers**, **container writable layers**, **named/anonymous volumes**, **bind mounts**, **tmpfs**, **Kubernetes `emptyDir`**, **PVC/PV**, **CSI snapshots**, and **backups**.
2. Explain data lifecycles after `docker rm`, `docker volume rm`, deleting Pods/PVCs/PVs, deleting snapshots, or changing reclaim policies.
3. Identify residual copies in logs, crash dumps, build caches, snapshots, object storage, replicas, and observability systems.
4. Distinguish **logical deletion**, **garbage collection**, **device sanitization**, **encryption at rest**, and **cryptographic erase**.
5. Build controls to reduce residual data via data classification, retention lifecycles, encryption, RBAC, audits, and per-backend verification.
6. Run a Docker lab using only dummy markers to observe named volumes persisting after container removal, and a Kubernetes lab confirming differences between container restarts, Pod deletion, and `emptyDir`.
7. Inspect StorageClass/PV/snapshot configurations **non-destructively** to assess data risks after PVC deletion and establish a safe handling checklist.

## 1. Why Is Residual Data a Security Issue?

Consider an invoice-processing service. The app receives customer data, writes temporary files, outputs results to a volume, and prints part of each request to logs. When the container is deleted after an incident, the following data can still exist:

- Files in a **named volume** written by the previous container; another container with sufficient rights can remount it.
- Files in a **bind mount** on the host; removing the container does not touch the host directory.
- A Docker image containing a secret accidentally `COPY`'d into a layer, even if a later layer ran `RUN rm`.
- **PV snapshots** or cloud disk snapshots taken before volume deletion.
- **Backups/object storage** created by operations with a different retention schedule.
- **Centralized logs** or CI/CD artifacts containing payloads, tokens, or sensitive file paths.
- Old bytes in block devices, SSD flash translation layers, copy-on-write partitions, or storage-level backups, even after a file is unlinked.

Consequences include exposure of personal data or access keys, violations of retention/deletion requirements, old customer data leaking into new workloads when reusing volumes, or leaks through copies operators assumed were deleted.

This is a **data security** problem, not merely a question of "how many GB of disk were freed".

### Key Terms to Separate

| Concept | Meaning | What to Watch Out For |
| --- | --- | --- |
| **Logical delete** | Removing name references/metadata or API resources | Underlying device bytes, snapshots/backups can still remain |
| **Unlink** | Removing a file name in a filesystem | Processes holding open file descriptors can keep accessing contents until closed |
| **Garbage collection (GC)** | Reclaiming unreferenced objects/blobs | Not equivalent to secure device erasure |
| **TRIM/discard** | Notifying device/backend that blocks are unused | Not a guarantee of sanitization or anti-forensics on all SSDs |
| **Sanitization** | Rendering data unrecoverable per chosen standard/risk | Requires procedures, backend support, evidence, and verification |
| **Cryptographic erase** | Making encrypted data unreadable by destroying required keys | Effective only if properly encrypted, keys isolated, and no copies/replacement keys remain |
| **Retention** | Duration the system must keep copies of data | Deleting too early loses evidence/violates compliance; keeping too long increases risk |

## 2. Map of Where Data Can Remain

```mermaid
flowchart TD
    A["Source / CI / build"] --> B["Image layers and build cache"]
    B --> C["Container runtime"]
    C --> D["Writable layer"]
    C --> E["Named / anonymous volume"]
    C --> F["Bind mount or tmpfs"]
    C --> G["Stdout / stderr / log driver"]
    E --> H["PV / CSI backend / node storage"]
    H --> I["Volume snapshots / replicas"]
    H --> J["Backup / object storage"]
    G --> K["Central logging / SIEM"]
    D --> L["Filesystem / block reuse"]
    F --> M["Host path or RAM / swap"]
```

A deletion at **node C** (container) does not automatically trigger deletion at nodes B, E, G, I, J, or K. Even when a storage backend reclaims blocks, you must consider encryption infrastructure, snapshot/backup lifecycles, and physical storage devices.

| Location | Typically Persists Until? | Deleted When Container Is Removed? |
| --- | --- | --- |
| Image layers in registry/local store | Until references are removed and GC/prune runs | **No**; images are separate from containers |
| Build cache | Until cache expires/is cleaned per policy | **No**; may hold intermediate layers/artifacts |
| Container writable layer | Tied to container; typically detached when container is removed | **Logically deleted** by runtime; does not prove physical bytes were wiped |
| Docker named volume | Independent of container; exists until explicitly deleted | **No** |
| Docker anonymous volume | Docker generates random name; removal rules depend on `--rm`/`-v` | **Do not assume automatic disappearance** across all workflows |
| Docker bind mount | File/directory exists on the host | **No** |
| Docker tmpfs mount | Memory-backed filesystem for mount/container lifetime | After unmount, swap, memory dumps, and host infrastructure still matter |
| Kubernetes `emptyDir` | Across Pod lifetime, including container restarts in same Pod | Container restart: **No**; Pod deletion: kubelet cleans logical data |
| Kubernetes PVC/PV | Managed independently of Pod; follows reclaim policy/backend | **No**; deleting a Pod does not delete a PVC by default |
| CSI VolumeSnapshot, cloud snapshot, backup | Follows snapshot object, `deletionPolicy`, retention, and backend | **No** |
| Centralized logs / SIEM | Follows retention, archive, legal hold | **No** |

### A "Deleted Yet Data Remains" Example

```text
docker run --name api -v invoices-data:/var/lib/app ...
docker rm -f api
docker volume inspect invoices-data           # volume may still exist
docker run --rm -v invoices-data:/data ...     # another container can see old data
```

These lines are an **illustrative model**, not commands to execute on real data. The lab below uses a dedicated volume and dummy marker string.

## 3. Removing a Container Differs from Removing Image Data

### 3.1 Writable Layer: Logical Reference Lost, No Sanitization Guarantee

Most container runtimes use copy-on-write (such as overlayfs) for each container's **writable layer**. Data written to the container filesystem outside volumes/bind mounts typically lands in this writable layer. When the container is removed, the runtime can detach the writable layer and release resources.

However:

- Filesystems/SSDs may keep **old bytes** until blocks are reused or discarded per backend.
- VM/host/block-storage snapshots may have captured contents before deletion.
- Data in open file descriptors may not be released until processes actually terminate.
- Docker Desktop/remote daemons: the writable layer belongs to the **host/VM running Docker Engine**, not necessarily the machine running the Docker CLI.

Therefore, although normal users cannot remount a removed writable layer via standard Docker APIs, **removing a container must not be claimed as "secure erase"**.

### 3.2 Deleting a File in a Dockerfile Does Not Erase Bytes from Earlier Layers

**Unsafe** example:

```dockerfile
# FLAW ILLUSTRATION — DO NOT USE FOR REAL SECRETS
FROM alpine:3.23
COPY demo-token.txt /tmp/demo-token.txt
RUN rm -f /tmp/demo-token.txt
CMD ["sh"]
```

`COPY` creates a layer containing the file; `RUN rm` records a change in a later layer that hides the file in the final merged filesystem, yet **does not delete the prior layer's contents**. Similarly, secrets passed via `ARG`, `ENV`, shell commands, or build logs can appear in metadata/cache/provenance depending on build methods.

**Better approach:** supply build-time secrets via BuildKit `--secret` and temporary mounts `RUN --mount=type=secret`; deliver runtime secrets via secret stores/CSI or Kubernetes Secrets with proper controls. Never copy secrets into images, write them to build args/layers, or print them to logs.

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN --mount=type=secret,id=demo,target=/run/secrets/demo \
    test -s /run/secrets/demo && \
    printf '%s\n' 'Secret was present during build (value not printed)'
CMD ["sh"]
```

Secret mounts reduce the risk of writing values into image layers, yet **do not protect if the build command itself copies/prints the secret to a layer/log or sends it over the network**. Review build commands and credential handling.

### 3.3 Image Store, Cache, and Registry

`docker image rm` removes local image references (subject to remaining tags/containers); `docker builder prune` or cache cleanup commands reclaim unused cache; registries have their own manifest/tag deletion and garbage collection. **Do not** equate "the tag vanished" with "all layer blobs were purged from the registry, mirrors, and backups".

Tracing residual data must cover **local image caches, remote registries, mirrors, build caches, CI artifacts, and backups**. Do not run `docker system prune -a --volumes` as a "sanitization" step because it can wipe resources needed by other workloads while still not guaranteeing block-level sanitization.

## 4. Docker Volumes: Lifetimes and Differences Between Mount Types

| Mount | Nature | Effect When Container Is Removed | What Needs Protection |
| --- | --- | --- | --- |
| Named volume | Managed by Docker, stable name | Persists and can be reused | Host ACLs, remount rights, encryption, and retention |
| Anonymous volume | Docker creates random name | Can be cleaned up under matching removal modes, or remain orphaned | Inventory of unattached volumes, cleanup policy |
| Bind mount | Host path attached to container | Host files are not removed with the container | Host filesystem permissions, path review, read-only mounts |
| tmpfs mount | Data placed on memory-backed filesystem | Usually lost after mount/container ends | Swap/dumps, node memory, process privileges |
| Image layer | Data from image | Independent of container deletion | Registry/cache/copies, build hygiene |
| Container writable layer | Per-container data | Usually removed from admin namespace when container is removed | Storage backend, snapshots, physical remanence |

### Distinguishing Docker Commands

- `docker stop CONTAINER`: stops the process; container and writable layer remain.
- `docker rm CONTAINER`: removes the container object and logical writable layer; **named volumes are not removed**.
- `docker rm -v CONTAINER`: can remove anonymous volumes attached to the container; **named volumes are normally kept**.
- `docker run --rm ...`: auto-removes the container on exit; attached anonymous volumes follow cleanup rules, while **named volumes remain**.
- `docker volume rm VOLUME`: removes the volume object only when no containers reference it; backend effects depend on driver and storage type, **not certified sanitization**.
- `docker compose down -v`: can remove named volumes declared in Compose and project anonymous volumes, though volumes marked `external: true` are excluded. Apply only after knowing the exact data affected.

**Do not infer that an "unused" volume "contains no sensitive data"**: on the contrary, orphaned volumes can hold production data far longer than intended.

### Impact of Permissions on the Docker Host

Anyone with strong Docker daemon access can launch a new container and mount a valid named volume. The `docker` group on Linux typically holds very broad host privileges. Essential controls include:

- Restricting who can call the Docker API and edit Compose stack/volume definitions.
- Never mounting the Docker socket into app containers; avoiding `privileged` unless required.
- Restricting UID/GID, mounting `readOnly` for read-only paths, separating workloads and hosts across trust domains.
- Encrypting volumes/storage per classification, managing keys separately, and rotating permissions.
- Auditing volume attach/detach, access, and deletion per backend capabilities.

## 5. Kubernetes: Container, Pod, PVC, and PV Have Distinct Lifecycles

### 5.1 `emptyDir`: Cleaned Up Per Pod, Not Per Container

`emptyDir` is provisioned when a Pod is assigned to a node, **lives for the Pod's lifecycle**, and is shared among containers in the Pod if mounted. If a container crashes and restarts **inside the same Pod**, `emptyDir` data persists. When the Pod is genuinely deleted from the node, kubelet cleans up `emptyDir` logically.

`emptyDir.medium: Memory` uses tmpfs, typically counted toward memory usage; default `emptyDir` uses a node filesystem. **Neither guarantees unrecoverable physical erasure**; evaluate swap, node snapshots, crash dumps, and infrastructure sanitization policies.

### 5.2 PVC/PV: Deleting a Pod Does Not Delete the Volume

A PVC is a workload's storage claim; a PV represents cluster-bound storage resources; the real backend may be a cloud block volume, NFS, Ceph, SAN, or custom CSI driver.

```mermaid
flowchart TD
    A["Pod"] --> B["PersistentVolumeClaim (PVC)"]
    B --> C["PersistentVolume (PV)"]
    C --> D["StorageClass / CSI driver"]
    D --> E["Storage backend"]
    E --> F["Snapshots / replicas / backups"]
    A -. "Delete Pod" .-> G["PVC/PV usually remain"]
    B -. "Delete PVC" .-> H{"PV reclaimPolicy?"}
    H -- "Retain" --> I["PV Released; data/backend retained"]
    H -- "Delete" --> J["Driver requests backend volume deletion"]
    J --> K["Does not prove snapshot/backup removal or sanitization"]
```

PVC deletion completes only once protection mechanisms and Pods referencing the claim are cleared per Kubernetes/storage rules; finalizers prevent accidental deletion of in-use resources. **Do not use `--force` or manually strip finalizers to bypass data protections**, except under approved incident procedures.

### 5.3 `persistentVolumeReclaimPolicy: Retain` vs. `Delete`

| Reclaim Policy | After PVC Is Deleted | Risks and Responsibilities |
| --- | --- | --- |
| `Retain` | PV and backend usually retained for manual admin handling/reclaim; PV may enter `Released` phase | Old data remains; verify owner, permissions, and proper handling/erasure before reuse |
| `Delete` | Kubernetes/CSI provisioner requests deletion of PV and backend storage asset per driver | Do not assume physical sanitization or deletion of independent snapshots, replicas, and backups |

**Read the actual PV configuration**, not just the current StorageClass: an already-provisioned PV can have its own reclaimPolicy, and policies can be edited by admins. Creating a new StorageClass with `Delete` does not automatically alter existing PVs.

When using `Retain` to preserve forensic evidence, document who is responsible for protecting it, who can attach it, retention duration, and when sanitization is permitted. **Never** leave `Released` PVs holding sensitive data dangling indefinitely.

### 5.4 Snapshots and Backups Are Independent Objects

CSI VolumeSnapshots typically involve:

1. `VolumeSnapshot` — namespaced object requesting or referencing a snapshot.
2. `VolumeSnapshotContent` — cluster-scoped object linked to the backend snapshot.
3. `VolumeSnapshotClass` — declares the driver and `deletionPolicy` for snapshot content.

`deletionPolicy: Delete` or `Retain` on **`VolumeSnapshotContent`/`VolumeSnapshotClass`** governs backend snapshot handling per driver; it **differs** from the PV's `persistentVolumeReclaimPolicy`. Deleting a PVC does not automatically delete VolumeSnapshots, cloud backups, or non-CSI snapshots.

Snapshots can be **incremental/copy-on-write**, depending on older blocks or earlier snapshot chains. Object-storage backups also involve versioning, cross-region replication, and legal holds. Therefore, data deletion requirements must inventory **all copies** and their respective retention rules.

## 6. Residual Data Outside Volumes: Logs, Metrics, Crash Dumps, and Backups

| Recording Location | Sensitive Data Examples | Risk Reduction |
| --- | --- | --- |
| Container stdout/stderr | Request bodies, tokens in debug logs | Never log secrets/sensitive payloads; filter/redact before emitting |
| Node log files/journald | Logs from kubelet, runtime, systemd | File permissions, rotation, retention, encryption/host access |
| Central logging/SIEM | Log copies surviving Pod deletion | Access controls, retention, controlled search/delete per policy |
| Crash/core dumps | Process memory containing tokens/keys | Control core dumps, access rights, retention, and encryption |
| Tracing/APM | URLs, headers, SQL parameters | Mask data, sampling, and access separation |
| Database backups/replicas | Tables/records deleted from primary | Retention, PITR/WAL/binlogs, backup permissions, and data-erasure workflows |
| Image registry/build cache | Secrets COPY'd into layers or build metadata | BuildKit secret mounts, scan history/metadata, cache lifecycle |
| Storage snapshots/mirrors | Prior volume bytes | Snapshot inventory, encryption, lifecycle, and exception reviews |

Kubernetes Secrets encrypted in etcd (if encryption at rest is configured) **do not encrypt every PVC**. Secret mounts via tmpfs or CSI have different lifecycles from an app writing secrets to disk/logs. Never assume "using a Secret object" means all copies of the secret value vanish automatically once the Pod terminates.

If a secret enters an image, log, or backup, proper action typically includes **revoking/rotating the secret**, locating and handling copies, fixing the pipeline to prevent recurrence, and updating control evidence. Simply deleting the container does not eliminate the risk of the old credential still being usable.

## 7. Encryption and Data Deletion: Which Assurances Are Real?

### 7.1 Encryption at Rest Helps, Yet Does Not Cover Every Copy

Storage backend encryption reduces data readability upon device theft or unauthorized block-level access, **provided** keys are securely managed. However:

- Processes permitted to mount the volume and use the decryption key still read data.
- Snapshots/backups may be encrypted with a **different** key, or copied somewhere under a different policy.
- A key shared across multiple volumes **cannot be destroyed to erase a single tenant** without affecting other tenants.
- Key rotation does not immediately destroy all prior key versions or key backups.
- Deleting an API key/application secret differs from destroying a storage data encryption key.

### 7.2 Cryptographic Erase Requires Preconditions

**Cryptographic erase** can be appropriate when data was consistently encrypted using compliant algorithms and key management, and **every key required to decrypt the related ciphertexts has actually been destroyed/rendered unrecoverable** per policy.

Must verify:

1. Data was encrypted before hitting the device; no out-of-scope plaintext swap/dumps/temp files exist.
2. Data encryption keys (DEKs) are sufficiently isolated per object/tenant requiring deletion.
3. Key encryption keys, key backups, escrows, and cached keys can no longer recover the ciphertext.
4. Which snapshots/backups/replicas share the DEK or use another key; whether plaintext copies exist in any pipeline.
5. Deletion evidence and vendor/device confirmation supporting the specified method exist.

Destroying a shared key can cause data loss in other systems; a **change and approval process** is mandatory before crypto-erase. Never mechanically rely on `rm` or `shred` as "secure erasure" on SSDs, thin provisioning, snapshots, CoW filesystems, or distributed storage, because copying and block remapping can leave old bytes behind.

### 7.3 Media Sanitization per Organizational Policy

When decommissioning devices or returning resources to another tenant, options may include **clear, purge, or destroy** following sanitization guidance appropriate to the media type and sensitivity level. These procedures are performed by authorized storage/security teams with verifiable records, or requested from providers for managed storage.

**Do not directly practice** overwriting block devices, wiping disks, running `shred`, or destroying real keys during this course. Such commands can cause out-of-scope data loss and are not guaranteed effective across all platforms.

## 8. Lab A — Proving a Named Volume Retains Data After Container Disappearance

This lab uses only a dummy marker `LAB_FAKE_MARKER_NO_SECRET_2026`, with no real tokens. Objective: distinguish **container** and **named volume** lifecycles, then verify volume deletion **at the Docker API layer**. The lab **does not** prove bytes were sanitized on physical media.

### 8.1 Prerequisites and Safety Checks

Requires working Docker Engine/CLI on a test machine, Bash shell (Linux/macOS/WSL), and permission to pull `alpine:3.23`. Open a dedicated lab directory if keeping notes. Name the volume explicitly and **never overwrite an existing volume**:

```bash
set -euo pipefail
VOL="secure-storage-009-lab"

if docker volume inspect "$VOL" >/dev/null 2>&1; then
  printf 'STOP: volume %s already exists; do not overwrite data\n' "$VOL" >&2
  exit 1
fi

docker volume create "$VOL"
docker volume inspect "$VOL" --format '{{.Name}} {{.Driver}} {{.Mountpoint}}'
```

`Mountpoint` may point to a path managed by the Docker daemon (or Linux VM under Docker Desktop). There is **no** need to directly access/delete that path; all lab steps go through the Docker API.

### 8.2 Write a Dummy Marker into the Volume via a Short-Lived Container

```bash
docker run --rm \
  --mount "type=volume,src=$VOL,dst=/data" \
  alpine:3.23 sh -c \
  'printf "%s\n" "LAB_FAKE_MARKER_NO_SECRET_2026" > /data/marker.txt; cat /data/marker.txt'

# The lab container has exited and --rm removed the container.
docker volume inspect "$VOL" --format '{{.Name}}'
```

**Expected outcome:** marker is printed; the container was removed upon exit; the volume **still exists** because it is a named volume.

### 8.3 Use a New Container to Read the Same Data

```bash
docker run --rm \
  --mount "type=volume,src=$VOL,dst=/data,readonly" \
  alpine:3.23 sh -c '
    test -f /data/marker.txt &&
    test "$(cat /data/marker.txt)" = "LAB_FAKE_MARKER_NO_SECRET_2026" &&
    printf "%s\n" "PASS: data survived deletion of the first container"
  '
```

**Security meaning:** If an attacker/other user has broad enough Docker permissions to remount the volume, they can read remaining data subject to internal filesystem permissions. **Do not** use this step as a method to inspect production data: use only the dummy marker created by the lab itself.

### 8.4 Delete the Exact Lab Volume and Verify at the Object Layer

```bash
# Delete only the fixed-name volume just created by the lab, with no container using it.
test "$VOL" = "secure-storage-009-lab"
docker volume rm "$VOL"

if docker volume inspect "$VOL" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: lab volume still exists' >&2
  exit 1
else
  printf '%s\n' 'PASS: volume object no longer exists in Docker'
fi
```

**A PASS result only proves** the Docker daemon no longer sees the volume object by that checked name. It **does not prove** physical blocks, VM snapshots, driver backends, logs, or backups were sanitized. If volume removal fails due to "in use", check the referencing container; never run `docker system prune --volumes` or wipe all Docker data.

### 8.5 Lessons from Lab A

| Action | Marker Still Readable from Volume? | Lesson |
| --- | --- | --- |
| Write marker via first container | Yes | Data resides in named volume |
| First container exits with `--rm` | Yes, via second container | Container lifecycle differs from volume |
| Second container mounts read-only | Yes | Read/write access separation; volume can be reused |
| `docker volume rm` succeeds | Can no longer mount volume by that name via Docker API | Logical deletion, not a sanitization certificate |

## 9. Lab B — Bind Mount: Removing a Container Does Not Delete Host Files

This lab creates only a **new temporary directory on the test host**, uses a dummy marker, and then cleans up created files. Never mount real directories holding source code, secrets, home directories, or service data.

```bash
set -euo pipefail

# mktemp creates a dedicated path; requires Bash and /tmp.
LAB_DIR="$(mktemp -d "${TMPDIR:-/tmp}/secure-storage-bind.XXXXXXXX")"
printf 'Lab directory: %s\n' "$LAB_DIR"

docker run --rm \
  --mount "type=bind,src=$LAB_DIR,dst=/data" \
  alpine:3.23 sh -c \
  'printf "%s\n" "LAB_BIND_FAKE_DATA" > /data/marker.txt'

# Container is gone, yet the file in the host bind mount remains.
test "$(cat "$LAB_DIR/marker.txt")" = "LAB_BIND_FAKE_DATA"
printf '%s\n' 'PASS: host file survived container deletion'

# Clean up only the file and lab directory created by mktemp.
case "$LAB_DIR" in
  "${TMPDIR:-/tmp}"/secure-storage-bind.*) ;;
  *) printf '%s\n' 'Unexpected lab directory; refusing cleanup' >&2; exit 1 ;;
esac
rm -f -- "$LAB_DIR/marker.txt"
rmdir -- "$LAB_DIR"
printf '%s\n' 'PASS: lab host directory removed'
```

**Note:** When running Docker against a remote daemon, `src=$LAB_DIR` resolves on the **machine running the daemon**, not necessarily the client machine where `mktemp` created the directory. Therefore this lab is only suitable when the Docker daemon runs **directly on the test Linux host** and the bind mount actually points to the newly created path. With Docker Desktop, check VM file-sharing rules; if the path is unclear, **do not run** this example.

Deleting the temporary file with `rm` only cleans the lab's **logical object**, not a certified wipe of physical bytes—which is precisely the point the lesson illustrates.

## 10. Lab C — Kubernetes `emptyDir`: Restarting a Container Differs from Deleting a Pod

This lab uses an isolated namespace, a Pod with `emptyDir`, and a dummy marker. Do not create PVCs/PVs, and do not touch StorageClasses or production backends. Requirements: `kubectl`, a test cluster with permission to create namespaces/Pods, and pullable `busybox:1.36.1`. If the cluster enforces custom registry/Pod Security admission policies, use an organization-approved image rather than loosening protections.

### 10.1 Create the Test Pod

```bash
kubectl create namespace secure-storage-lab
```

In your **personal lab directory**, save `pod-emptydir.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: storage-demo
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Deploy, verify the Pod is Ready, and write the marker:

`fsGroup: 10001` helps non-root processes gain appropriate group permissions on kubelet-managed `emptyDir` volumes; if the cluster/storage plugin applies permissions differently, verify mount permissioning rather than running the workload privileged.

```bash
NS="secure-storage-lab"
kubectl apply -n "$NS" -f pod-emptydir.yaml
kubectl wait -n "$NS" \
  --for=condition=Ready pod/storage-demo --timeout=120s

kubectl exec -n "$NS" storage-demo -- \
  sh -c 'printf "%s\n" "LAB_EMPTYDIR_FAKE_MARKER" > /scratch/marker.txt'

kubectl exec -n "$NS" storage-demo -- \
  sh -c 'test "$(cat /scratch/marker.txt)" = "LAB_EMPTYDIR_FAKE_MARKER"'
```

### 10.2 Check Data After Container Process Restarts

In a lab environment **only on the Pod you created**, you can use `kubectl exec` to signal PID 1 in the container to exit; kubelet restarts the container per default `restartPolicy: Always`, while the Pod keeps the **same UID**.

```bash
BEFORE_UID="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.metadata.uid}')"
BEFORE_RESTARTS="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.status.containerStatuses[0].restartCount}')"

# Only affect the lab container; kubectl exec may return an error when PID 1 exits.
kubectl exec -n "$NS" storage-demo -- sh -c 'kill -TERM 1' || true

# Container restarts asynchronously; wait for restartCount to increase, not just Pod Ready.
RESTARTED=false
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  NOW="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.status.containerStatuses[0].restartCount}')"
  if [ "$NOW" -gt "$BEFORE_RESTARTS" ]; then
    RESTARTED=true
    break
  fi
  sleep 2
done
test "$RESTARTED" = true
kubectl wait -n "$NS" \
  --for=condition=Ready pod/storage-demo --timeout=120s

AFTER_UID="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.metadata.uid}')"
test "$BEFORE_UID" = "$AFTER_UID"
kubectl exec -n "$NS" storage-demo -- \
  sh -c 'test "$(cat /scratch/marker.txt)" = "LAB_EMPTYDIR_FAKE_MARKER"'
printf '%s\n' 'PASS: emptyDir survived container restart within the same Pod'
```

**Note:** How forced restarts behave can vary by image, signal handling, or security policy. If `kill` is denied or the restart count does not increase, record `INCONCLUSIVE`; **do not** take forceful actions on other Pods. Confirm the restart actually happened; an unchanged Pod UID alone is insufficient.

### 10.3 Delete and Recreate the Pod: Logical Data of Fresh `emptyDir`

```bash
kubectl delete pod storage-demo -n "$NS" --wait=true
kubectl apply -n "$NS" -f pod-emptydir.yaml
kubectl wait -n "$NS" \
  --for=condition=Ready pod/storage-demo --timeout=120s

NEW_UID="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.metadata.uid}')"
test "$NEW_UID" != "$BEFORE_UID"

if kubectl exec -n "$NS" storage-demo -- test -e /scratch/marker.txt; then
  printf '%s\n' 'FAIL: marker unexpectedly exists in fresh emptyDir' >&2
  exit 1
else
  printf '%s\n' 'PASS: fresh Pod has no old emptyDir marker'
fi
```

**Meaning:** The new Pod has a different UID and receives a fresh `emptyDir`, losing mount access to the old marker. **Do not** infer that kubelet/node/backend sanitized every old byte on disk. Check how kubelet cleans directories, node storage policies, and disk infrastructure if high security requirements apply.

### 10.4 Clean Up Lab Namespace

```bash
# Delete the namespace only if you created it and nobody else has workloads inside.
kubectl delete namespace secure-storage-lab
```

Do not run `kubectl delete pvc -A`, delete PVs, or delete StorageClasses as part of the lab. CSI/PV configurations will be audited in the next section using **read-only** commands.

## 11. Lab D — Auditing PVC/PV/Snapshot Without Deleting Data

This exercise suits a test cluster or an environment with **read-only** permissions on storage objects. Do not delete real PVCs/PVs/snapshots and do not view customer file contents.

### 11.1 Check StorageClass and PV `reclaimPolicy`

```bash
kubectl get storageclass \
  -o custom-columns=NAME:.metadata.name,PROVISIONER:.provisioner,RECLAIM:.reclaimPolicy

kubectl get pv \
  -o custom-columns=NAME:.metadata.name,STATUS:.status.phase,RECLAIM:.spec.persistentVolumeReclaimPolicy,CLASS:.spec.storageClassName,CLAIM:.spec.claimRef.name

kubectl get pvc --all-namespaces -o wide
```

**How to read:**

- `PV.spec.persistentVolumeReclaimPolicy` is the effective reclaim policy applied to that PV.
- `StorageClass.reclaimPolicy` indicates the setting normally applied when dynamically provisioning new volumes from that StorageClass.
- A PV in `Released` status with `Retain` may still hold old data; do not attempt to attach and read it without approval.
- A `Delete` PV may have its backend deleted asynchronously by the driver; inspect CSI/cloud audits to confirm completion.

Columns or access permissions may vary by Kubernetes version/plugin; if a command returns an RBAC error, record "insufficient audit permissions" instead of escalating your own privileges.

### 11.2 Check Snapshots When Supported by CSI

```bash
# Run only when the cluster has Snapshot CRDs/controller installed.
kubectl get volumesnapshotclass
kubectl get volumesnapshot -A
kubectl get volumesnapshotcontent
```

If the API returns "resource type not found", snapshot CRDs may not be installed; that **does not prove there are no snapshots in the cloud provider, backup tool, or storage backend**. If objects exist, inspect `VolumeSnapshotClass.deletionPolicy`, `readyToUse` status, snapshot source, owner, retention, and off-CSI copies.

### 11.3 Safety Assessment Matrix from Metadata

| Audit Result | Explanation | Action Required |
| --- | --- | --- |
| PV `Retain` / `Released` | Storage backend may hold old data awaiting handling | Assign owner, restrict access, plan reclaim/sanitization |
| PV `Delete`, PVC deleted | Backend resource deletion was requested | Verify CSI/cloud audit; do not assume physical sanitization |
| VolumeSnapshotClass `Retain` | Snapshot content/backend may remain after snapshot object deletion | Inventory remaining snapshots and retention |
| Independent backups still exist | PVC/snapshot policies do not govern backups | Track catalog, expiry, legal hold, encryption, and permissions |
| Cannot read metadata | Insufficient RBAC or API access | Request report from storage admin; never assume "no data exists" |

This audit uses metadata and policies. **Do not try to mount another service's PVC to inspect files** and never "test read" real data as security verification.

## 12. Controlled End-to-End Data Deletion Workflow

A proper workflow should be divided into checkpoints with accountable owners at each layer.

```mermaid
flowchart TD
    A["Deletion request / retention expiry"] --> B["Identify owner and data scope"]
    B --> C{"Legal hold / preservation required?"}
    C -- "Yes" --> H["Preserve with restricted permissions + audit"]
    C -- "No" --> D["Inventory live data + volumes + snapshots + backups + logs"]
    D --> E["Stop new writes / isolate workload when appropriate"]
    E --> F["Delete logical objects per approved runbook"]
    F --> G["Sanitization or crypto-erase per backend"]
    G --> I["Verify no remaining access paths or copies to delete"]
    I --> J["Record deletion + monitor async sync lag"]
```

### Step A — Identify Business and Legal Requirements

Specify which data, owner, classification (public/internal/sensitive), deletion reason, SLA, retention, and legal hold apply. Forbid "wiping clean" data preserved for investigations or operational backups without approval.

### Step B — Inventory Every Copy and Lifecycle

Account for:

- Runtime: container/Pod, writable layer, `emptyDir`, tmpfs.
- Storage: Docker volumes/bind mounts, Kubernetes PVC/PV, CSI driver, cloud disks.
- Replication/snapshots: volume snapshots, backups/PITR, mirrors, database replicas.
- Supply chain: image layers/caches, CI artifacts, build logs, registries.
- Observability: stdout/stderr, tracing, metrics labels, centralized logs, and archives.

Flag storage locations not directly controlled by the app team so storage/security/backup owners can coordinate.

### Step C — Isolate Writes and Access Permissions

Pause processes generating new data within approved scope (jobs, consumers, uploaders), handle client retries/buffers, restrict access, and revoke associated credentials where risky. Every production change requires a runbook, rollback plan, and audit trail.

### Step D — Remove Objects at Each Layer

Use the proper backend admin API, exact object ID, and authorized credentials. When deleting a Docker volume or PVC, verify no workloads still use it. For `Retain` PVs and `Retain` snapshots, an admin must run a dedicated cleanup step; never assume deleting the API object deletes the data.

### Step E — Sanitization/Crypto-Erase and Copies

Choose an approach matching sensitivity and backend capabilities, such as encryption + key lifecycle or provider sanitization. Inventory snapshots/backups/replicas per region and retention rules. Never run manual wipe commands on shared storage/cloud block devices.

### Step F — Verify and Document Evidence

Evidence includes:

- List of resource IDs and before/after timestamps, containing no customer data.
- Logical deletion results (404/not found in API or backend audit) and dependent resources.
- Snapshot/backup catalog, lifecycle state, retention expiry dates, legal holds.
- Cryptographic erase/sanitization attestations from KMS, storage controller, or provider if applicable.
- Approver, executor, exceptions, verification results, and follow-up items.

A `kubectl get pvc` returning "NotFound" is only **one small piece of evidence**: it does not satisfy "no recoverable copies remain".

## 13. Common Scenarios and Appropriate Decisions

| Scenario | Accurate Analysis | How to Handle |
| --- | --- | --- |
| "Deleted the Pod, DB data is still there" | PVC/PV lives independently of the Pod | Check claim, reclaim policy, backups; never delete real DBs to test |
| "Docker volume remains after container deletion" | Named volumes are not tied to container lifetime | Inventory, owner, retention, and mount permissions |
| "Deleting a secret file in Dockerfile is enough" | Older layers may still contain the secret | Rebuild without the secret, rotate secret, handle old images/caches/registries |
| "PVC is gone so the cloud disk is clean" | `Delete` requests backend deletion, not sanitization | Verify CSI/cloud audit, snapshots/backups, and storage sanitization |
| "Snapshots of a deleted PVC vanish automatically" | Snapshots have their own lifecycle/`deletionPolicy` | Inventory CSI and cloud snapshots, retention/holds |
| "Deleted the volume yet data is still in SIEM" | Centralized logging keeps an independent copy | Reduce sensitive logging, handle retention/deletion requests in SIEM |
| "Running `shred` on an SSD guarantees clean erasure" | SSD wear leveling, CoW, snapshots prevent overwriting all copies reliably | Use certified sanitization/crypto-erase procedures |
| "Volume is encrypted so access controls aren't needed" | Workloads holding the key can still read the volume | RBAC, IAM, key access, audits, and tenant separation |
| "Deleting the encryption key deletes all data" | Backups/escrows/shared keys and plaintext copies may remain | Inventory all keys/copies, approve crypto-erase |
| "Container restart clears `emptyDir`" | `emptyDir` follows Pod, not container restarts | Design secret/temp-file lifecycle around Pod and clean up when needed |
| "Attaching a `Retain` PV to a new tenant is always safe" | Backend may retain prior tenant's data | Reclaim and sanitize before reallocation |
| "No `volumesnapshot` CRD means no backups exist" | Snapshots can reside outside Kubernetes | Check backup catalogs, cloud APIs, and storage providers |

## 14. Example Runbook: Credential Leaked into Volume and Logs

Suppose a service received a partner credential and accidentally wrote it to `/var/lib/app/cache` (a mapped volume) while printing part of the value to stdout. The container was removed after the incident.

1. **Stop new copies:** disable the buggy code/logging per procedure and deploy a verified fix.
2. **Revoke/rotate credential:** treat the token as compromised and coordinate with the partner system owner; do not wait for storage cleanup before rotating.
3. **Identify volumes:** trace from manifest/deployment, Docker volume name, or PVC/PV ID; inventory snapshots/backups; restrict mount/attach permissions.
4. **Identify logs:** inspect log drivers, node logs, shippers, SIEM retention, exports, and access permissions; never paste the raw token into tickets.
5. **Preserve evidence if required:** check legal hold/forensic requirements, separate read access, record chain-of-custody; never delete data under active investigation.
6. **Handle all copies:** perform logical deletion and sanitization per each backend's policy, confirmed by storage/backup owners.
7. **Verify:** ensure the old token no longer works, old volume access paths are blocked, and snapshots/backups/retention are handled or have documented exceptions.
8. **Prevent recurrence:** never write secrets to disk/logs, use a secret manager, apply least-privilege runtime permissions, govern volume lifecycles, and enforce log redaction.

**Do not mark complete solely because the container/PVC is absent.** This scenario involves two data stores (volume and logs), plus potential snapshots/backups, so both branches and all secondary copies must be addressed.

## 15. Secure Storage and Data Lifecycle Checklist

- [ ] Maintain a clear inventory of data in images, caches, writable layers, named/anonymous volumes, bind mounts, `emptyDir`, PVC/PV, CSI backends, and logs.
- [ ] Know the owner/tenant of each volume, classification, retention, legal hold, and permitted deletion time.
- [ ] Containers/Pods never bake secrets into images, `ARG`/`ENV`, build logs, or filesystems when secret mounts/managers fit.
- [ ] Docker daemon/API is permissioned, restricting containers from mounting arbitrary volumes or sensitive bind paths; never mount the Docker socket into regular workloads.
- [ ] Never confuse `docker rm` with named volume deletion; maintain inventory and cleanup procedures for orphaned volumes.
- [ ] For bind mounts, know exact host paths and how backups/snapshots affect them.
- [ ] Sensitive data on writable layers/`emptyDir`/tmpfs is designed with proper lifetimes; evaluate swap, core dumps, and node snapshots.
- [ ] Enforce policies for `persistentVolumeReclaimPolicy` and inspect **actual PVs**, not just default StorageClasses.
- [ ] `Retain` PVs have an owner, ACLs, resolution deadline, and handling procedure before reuse by another tenant.
- [ ] `VolumeSnapshotClass.deletionPolicy`, cloud snapshots, backup catalogs, object versioning/replication, and legal holds are inventoried separately.
- [ ] Data at rest is encrypted as required; key lifecycle and crypto-erase plans are reviewed, avoiding shared keys that cannot revoke per tenant.
- [ ] Sanitization procedures match HDD/SSD/cloud/shared storage rather than relying solely on `rm`/`shred`.
- [ ] Retention and redaction exist for container stdout, node logs, tracing, SIEM, CI logs, and crash dumps.
- [ ] Deleting PVCs/volumes is never used as destructive testing in production; labs use only dummy markers and dedicated namespaces/volumes.
- [ ] Deletion reports distinguish "object no longer found", "no unauthorized access path", and "sanitization attested".
- [ ] Verification relies on backend audits, key management, snapshot catalogs, and tracking asynchronous deletion jobs.
- [ ] If a leaked credential is found, follow a runbook to revoke/rotate and handle all copies.

## 16. Self-Check Questions

1. Why does `docker rm -f` not lose data inside a named volume?
2. In a Dockerfile, why does `COPY secret` followed by `RUN rm secret` not guarantee the image holds no secret?
3. What is the difference between a container writable layer, an image layer, and a bind mount?
4. What does a successful `docker volume rm` prove, and what does it **not** prove?
5. In Kubernetes, when a container restarts inside the same Pod, is `emptyDir` data lost? What about a new Pod with a different UID?
6. What is the default impact of deleting a Pod on a PVC/PV mounted by that Pod?
7. How does PV `reclaimPolicy` `Delete` differ from `Retain`? Why does `Delete` not equal secure erase?
8. Which object does `VolumeSnapshotClass.deletionPolicy` govern, and how does it differ from PV `reclaimPolicy`?
9. Why does deleting a PVC or `VolumeSnapshot` in Kubernetes not necessarily delete cloud backups?
10. When is cryptographic erase reasonable, and why is it dangerous with shared keys?
11. Why is `shred` not a guaranteed method on SSDs, CoW filesystems, or snapshots?
12. If a secret was written to both a volume and SIEM, which copies would you address and in what order?
13. What evidence would you keep to prove data was deleted **according to policy**, rather than merely "gone from the UI"?
14. Which labs in this lesson prove only **logical object lifetime** without verifying physical sanitization?

## References

- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): Docker volume lifecycles, named/anonymous volumes, and deletion.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host data and mount scopes.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): memory-backed filesystems and considerations.
- [Docker — Storage drivers](https://docs.docker.com/engine/storage/drivers/): writable layers, copy-on-write, and image layers.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): using secret mounts instead of baking secrets into images/build arguments.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir` and volume types.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, `Retain`/`Delete` reclaim policies, and lifecycles.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): VolumeSnapshot/Content/Class and `deletionPolicy`.
- [NIST — Media Sanitization](https://csrc.nist.gov/projects/media-sanitization): principles for evaluating data erasure methods by media type.

**Key takeaway:** A container disappearing **does not mean its data disappeared**. Named volumes, bind mounts, PVs, snapshots, backups, logs, image layers, and physical devices each have distinct lifecycles. For sensitive data, classify, inventory copies, control permissions and encryption, delete exact objects per policy, select appropriate sanitization, and record independent evidence. Never call a logical delete command "secure erasure" without verifying all residual paths.
