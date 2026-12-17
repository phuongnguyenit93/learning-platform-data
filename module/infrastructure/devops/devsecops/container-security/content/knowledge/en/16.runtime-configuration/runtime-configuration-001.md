# Running with Specific UID, GID, and Verifying Effective Permissions

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Runtime Configuration  
> **Focus:** Defining the Linux identity of a container process via UID/GID, managing permissions on images/volumes, and verifying **actual permissions at runtime**, rather than only looking at a Dockerfile or Kubernetes YAML.

## 1. Learning Objectives and Real-World Problem

After this lesson, you will be able to:

1. Explain UID, GID, primary group, supplementary groups, real/effective/filesystem IDs, Linux capabilities, and file access permissions.
2. Distinguish `USER` in a Dockerfile, `docker run --user`, and Kubernetes fields `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, and `supplementalGroups`.
3. Design images and Pods that run with **specific numeric, non-zero UIDs/GIDs**, while granting exact write permissions to the paths the application needs.
4. Inspect **running processes** using `id`, `/proc/<pid>/status`, and file/volume permissions; distinguish desired configuration from actual runtime effect.
5. Analyze `Permission denied` errors caused by owner, group, mode, mount, read-only filesystem, ACLs, SELinux/AppArmor, or policy.
6. Practice Docker and Kubernetes using lab resources, testing both valid and invalid cases, and recording evidence before moving to production.

**Scenario:** A team has a Dockerfile with `USER app` and a Deployment with `runAsNonRoot: true`. They assume the container is already secure. When running on Kubernetes, the process reports it cannot write to `/var/lib/app`; the operations team temporarily switches to `runAsUser: 0` and runs `chmod -R 777` on the volume. The application runs again, but privileges have been elevated and write permissions have been unnecessarily widened. Meanwhile, a sidecar still uses UID 0 because it has its own `securityContext`.

A proper solution must answer all of the following at the same time:

- **Who is actually running?** Real/effective UID, primary GID, and supplementary groups of each process.
- **What is it allowed to do?** File/directory owner, group, mode, ACLs, capabilities, read-only root filesystem, mount options.
- **Where does it apply?** Image layers, Docker bind mounts, PVC/CSI, `emptyDir`, init containers, and sidecars.
- **Who has permission to change the configuration?** CI/CD, admission policy, RBAC, and operators.

Running as non-root is one layer of **privilege reduction**. It does not replace image scanning, SBOMs, image signing, secrets control, seccomp, or runtime anomaly detection.

## 2. UID, GID, and File Access Permissions in Linux

### 2.1. Process Identity Is Represented Numerically

Linux uses **UID (user ID)** to identify a user and **GID (group ID)** to identify a group. Names such as `app` or `www-data` are only friendly mappings via `/etc/passwd` and `/etc/group` or NSS services. The kernel decides permissions by **numeric ID**, not by name string.

Example:

```text
uid=10001(app) gid=10001(app) groups=10001(app),2000(data-readers)
```

Meaning:

- `10001` is the UID of the process.
- `10001` after `gid` is the primary GID.
- `2000` is a supplementary group enabling access to group resources if mode/ACLs allow.
- UID `0` is commonly referred to as root within the current user namespace, though effective authority still depends on capabilities and namespaces.

**There is no mandatory rule requiring every container to use UID 10001.** This is an illustrative value. Organizations should choose a UID/GID range that does not overlap with meaningful privileges in the environment, avoids conflicts with shared volumes, and aligns with platform policy.

### 2.2. Real, Effective, Saved, and Filesystem IDs

In `/proc/<pid>/status`, the four numbers on the `Uid:` line are typically **real UID, effective UID, saved set-user-ID, and filesystem UID**, in that order. The `Gid:` line follows the same pattern.

```text
Name:   app
Uid:    10001   10001   10001   10001
Gid:    10001   10001   10001   10001
Groups: 10001 2000
CapEff: 0000000000000000
NoNewPrivs: 1
```

- **Real UID:** the standard identity of the process.
- **Effective UID (EUID):** typically governs privilege checks for many operations.
- **Filesystem UID (FSUID):** the identity used in Linux filesystem permission checks; normally matches EUID.
- **Saved UID:** may be involved in identity switching for setuid programs.
- **Groups:** supplementary groups of the process.
- **CapEff:** bitmap of effective Linux capabilities; a non-zero UID alone does not prove there are no dangerous capabilities.
- **NoNewPrivs:** flag preventing a process from gaining new privileges via `execve` per kernel mechanics.

If you only run `whoami` or read `/etc/passwd`, you have not confirmed these values. An application can start with UID 0 and then drop to another UID; or an entrypoint can run under a different identity from the main process. When investigating, **check the exact PID of the application**, rather than assuming `docker exec` shell output tells the whole story.

### 2.3. File and Directory Permissions

Traditional Unix permissions consist of **owner (u), group (g), other (o)**; the `r`, `w`, and `x` bits apply differently to files and directories.

| Permission | On a file | On a directory |
|---|---|---|
| `r` | Read contents | List entry names (when combined with appropriate permissions) |
| `w` | Modify contents | Create, delete, or rename entries inside, usually requiring `x` |
| `x` | Execute file | Traverse/search, access entries by name |
| `u/g/o` | Owner/group/others | Same principle applies to directories |

Example:

```text
drwxr-x---  app  app   /srv/app
drwxrwx---  root shared /data/shared
-rw-r-----  app  app   /srv/app/config.yaml
```

A process with UID `10001` and primary GID `10001` can write to `/srv/app` when ownership matches, but cannot automatically write to `/data/shared` if it does not belong to the `shared` GID. Knowing only `chmod 770` without knowing the owner/group is not enough to conclude write access.

**Practical exceptions:** ACLs, SELinux/AppArmor, read-only mounts, capabilities, user namespaces, NFS root squash, and storage policies can cause outcomes to differ from what the three traditional mode bit sets predict.

## 3. What Risk Does a Non-Root Identity Actually Reduce?

Running a process under a non-zero UID helps:

- Reduce the ability to modify root-owned files in the image and unpermitted paths.
- Limit the blast radius of accidental file read/write bugs when file and volume permissions are configured properly.
- Avoid having privileges typically associated with root inside a container by default.
- Establish a foundation for enforcing `runAsNonRoot`, Pod Security Standards, and admission control policies.

However, **UID 10001 does not automatically equal a secure sandbox**:

1. A non-root process can still be exploited to read/write any file permitted by its UID/GID/ACLs.
2. Granted Linux capabilities can allow privileged actions even when the UID is non-zero.
3. `privileged` containers, host namespaces, container runtime sockets, or sensitive `hostPath` mounts can bypass privilege-reduction goals.
4. A world-writable directory or overly permissive Secret mode can still be accessed even if the process is non-root.
5. The kernel, runtime, and host configuration remain part of the security boundary.

### 3.1. Container Root, Host Root, Rootless, and User Namespaces

Distinguish the following:

| Concept | Meaning | What can be inferred? |
|---|---|---|
| **UID 0 in container** | Process is root inside the container's user namespace | Can carry significant privileges; should not be assumed safe |
| **Non-root UID in container** | Non-zero EUID | Reduces baseline permissions, but capabilities/mounts must still be checked |
| **Rootless Docker/Podman** | Daemon/runtime designed to operate without host root | Protects the host side; does not automatically guarantee the app container uses the desired UID |
| **User namespace remapping** | Maps UID/GID between container and host | UID 0 inside the container may map to a non-zero UID on the host |
| **Kubernetes `runAsUser`** | Selects the UID for the container process | Does not automatically grant volume ownership or drop capabilities |

Running a container with UID 0 inside a user namespace still requires separate evaluation; do not treat remapping as a reason to omit `runAsNonRoot`. Conversely, the numeric UID of a process inside a container may not match the ownership visible on the host if mapping is active. **Do not infer all permissions inside a container from a single `ls -l` output on the host.**

## 4. Configuring UID/GID Directly in the Dockerfile

### 4.1. Using a Numeric USER Instruction and Preparing Writable Paths

Illustrative Dockerfile:

```dockerfile
# Lab example only. Production must select a supported base image and pin by digest.
FROM alpine:3.23

# File ownership operations occur at build time as the base image's default user.
RUN mkdir -p /opt/app /var/lib/app \
    && chown -R 10001:10001 /opt/app /var/lib/app \
    && chmod 0750 /opt/app \
    && chmod 0750 /var/lib/app

# Numeric UID/GID provides explicit identity even when /etc/passwd lacks an app entry.
USER 10001:10001
WORKDIR /opt/app

CMD ["/bin/sh", "-c", "id; exec sleep 3600"]
```

**Notes:**

- `USER 10001:10001` sets the default identity when the container runs and for subsequent relevant Dockerfile instructions. It **does not force every runtime to use that ID**: operators can override it with `docker run --user` or Kubernetes `securityContext`.
- `chown` at build time only changes ownership of files **present in the image layer at that moment**; a bind mount or PVC mounted over that path will use the permissions of the mounted filesystem.
- Using `USER 10001` **does not necessarily** set the primary GID to 10001 as intended. Specify `USER 10001:10001` to make both explicit.
- Using a numeric UID/GID does not require creating a user in `/etc/passwd`. However, some libraries/commands expect a username, home directory, or NSS lookup; in those cases, create an appropriate entry.
- Use `COPY --chown=10001:10001 ...` for application files that need to belong to this user; do not use `chmod 777` across the filesystem.

### 4.2. When the Application Needs a Username and Home Directory

Another approach is creating the group/user inside the image (exact syntax depends on the distro):

```dockerfile
FROM alpine:3.23

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && mkdir -p /opt/app /var/lib/app \
    && chown -R 10001:10001 /opt/app /var/lib/app

USER 10001:10001
WORKDIR /opt/app
CMD ["/bin/sh", "-c", "id; exec sleep 3600"]
```

Group/user names in `adduser` only support name lookups. **Filesystem permissions are still decided by numeric IDs and group membership.** A distroless/minimal image may lack a shell or package manager, so `sh`/`id` commands cannot always be executed in a production container; in that case, use an authorized debug container or runtime telemetry instead of installing debugging tools into the production image.

### 4.3. Controlling Multi-Stage Builds and the Final Image

In a multi-stage Dockerfile, `USER` in a **build stage** does not automatically carry over to the **final stage**. You must verify `USER`, file ownership, and runtime capabilities of the final released stage.

Example:

```dockerfile
FROM alpine:3.23 AS build
WORKDIR /src
# Application build commands here.

FROM alpine:3.23
COPY --from=build --chown=10001:10001 /src/app /opt/app
USER 10001:10001
ENTRYPOINT ["/opt/app"]
```

This is a structural diagram to illustrate ownership; a real image must ensure `/src/app` exists, is executable, and has compatible dependencies. Do not use this verbatim without preparing the binary. **Never conclude the final image is non-root just because the build stage used non-root.**

## 5. Running Docker with Explicit UID/GID and Overrides

### 5.1. Basic Syntax

```bash
docker run --rm --user 10001:10001 alpine:3.23 id
```

This is expected to display the corresponding numeric UID/GID, provided the container image includes the `id` command. You can specify `--user 10001`, though the primary GID might not match expectations; use the numeric pair syntax and verify the result.

```bash
docker run --rm --user 10001:10001 \
  alpine:3.23 sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/self/status'
```

In this case, the `Uid` line must show EUID 10001; `Gid` must show EGID 10001. If `NoNewPrivs` is not 1, specifying UID/GID **is not equivalent** to configuring no-new-privileges.

### 5.2. Image USER Can Be Overridden

```bash
docker image inspect alpine:3.23 \
  --format 'Image USER={{.Config.User}}'

docker run --rm --user 10001:10001 alpine:3.23 id
docker run --rm --user 0:0 alpine:3.23 id
```

The third command demonstrates that anyone authorized to control the Docker daemon can start a UID 0 process inside a container even if another build process configured a non-root identity. **Access to the Docker daemon is typically sensitive with respect to the host**; restrict who can run overrides and enforce appropriate operational/admission policies.

Do not run untrusted third-party images on a production host just to test identity behavior. With Docker, restrict socket/API access, run rootless where appropriate, and combine user namespaces, seccomp, capabilities, and a read-only filesystem.

### 5.3. Adding Runtime Defenses

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  alpine:3.23 \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/self/status; touch /tmp/probe'
```

Meaning:

- `--cap-drop=ALL` removes capabilities granted through standard defaults; verify `CapEff` to confirm effective state.
- `no-new-privileges` prevents processes from gaining additional privileges via exec; it does not block every kernel exploit vector.
- `--read-only` makes the image's root filesystem non-writable, though separate mounts/tmpfs can still allow writes.
- `--tmpfs` provides a minimal writable area for applications needing temporary files. Adding `noexec` only makes sense when the application does not need to execute files from it.
- Some daemons/platforms differ in option support; check the Docker version and host policies before moving to production.

**Conclusion:** choosing a UID/GID is a starting point, not a complete runtime configuration.

## 6. Inspecting Actual Permissions: Processes, Files, and Mounts

### 6.1. Three Complementary Observation Sources

| Source | Command / data | Answers |
|---|---|---|
| **Image configuration** | `docker image inspect ... .Config.User` | Which user does the image intend to select? |
| **Container/Pod configuration** | `docker inspect ... .HostConfig.User`, Kubernetes `securityContext` | Which ID was the runtime requested to run with? |
| **Process reality** | `id`, `/proc/<pid>/status` | Which UID/GID, groups, and caps does a specific PID currently hold? |

If an application changes its own identity via `setuid()`, `setgid()`, a setuid executable, or an entrypoint switching to another process, the main PID's IDs may differ from the initial configuration. Observe **the actual process performing sensitive operations**.

### 6.2. Checking Ownership and Mode

```bash
id
stat -c '%A %a %u:%g %n' /opt/app /var/lib/app
ls -ldn /opt/app /var/lib/app
grep -E '^(Uid|Gid|Groups|CapEff|NoNewPrivs):' /proc/self/status
```

The `stat -c` and `grep` commands in the example fit many GNU/BusyBox environments; a minimal image may not include them. Run them in a lab container that has those tools, or collect the information from the runtime/host via an authorized debugging procedure.

**Do not rely solely on `test -w /dir`:** the result can be affected by current process permissions, ACLs, and mounts; to prove an application can write, safely test creating a file in the appropriate lab or staging directory and then clean up that exact test file.

### 6.3. Correlating Actual Permission Errors

Suppose:

```text
$ id
uid=10001 gid=10001 groups=10001

$ stat -c '%a %u:%g %n' /data
750 0:0 /data

$ touch /data/result
touch: /data/result: Permission denied
```

Preliminary cause: UID 10001 is not owner 0, GID 10001 does not belong to group 0, and `other` lacks appropriate write/search permissions. However, before drawing a final conclusion, you must still check read-only mounts, ACLs, and MAC policies.

The appropriate fix depends on the data source:

- Directory created in the image: fix ownership at build time.
- `emptyDir`/PVC supporting `fsGroup`: configure group access and verify driver behavior.
- Host bind mount: manage host ownership/ACLs under approved permissions; Dockerfile `chown` does not alter host bind mount permissions.
- Read-only volume or ConfigMap/Secret: **do not force writes**; move writable data to a separate volume.
- SELinux/AppArmor denial: apply the appropriate policy/label; do not disable protection globally.

## 7. Permissions of Bind Mounts, Named Volumes, and Image Filesystems

### 7.1. The Same Path Can Have Different Ownership

| Storage location | Who determines owner/mode? | Common error |
|---|---|---|
| **Image layer** | Dockerfile `COPY --chown`, `RUN chown`, file metadata | Non-root app cannot write to root-owned path |
| **Docker bind mount** | Host filesystem, ID mapping/userns, daemon/platform | Container UID does not match host UID |
| **Docker named volume** | Volume metadata and runtime initialization/mount behavior | Existing data from a previous session has a different owner |
| **Kubernetes `emptyDir`** | Kubelet and securityContext/volume setup | Group ownership/permissions mismatch |
| **Kubernetes PVC/CSI/NFS** | Storage provisioner/CSI, mount options, server ACLs | `fsGroup` may not be enforced as expected |
| **ConfigMap/Secret/projected** | Kubelet, `defaultMode`, read-only behavior | App attempts to modify config-mounted files |
| **HostPath** | Host filesystem, SELinux/ACLs, and node policy | Host exposure risk; not automatically fixed by `fsGroup` |

### 7.2. Practical Rules for `chmod`, `chown`, and `umask`

- `chown 10001:10001 /path` changes the owner/group **on the filesystem where the command actually executes**. On a bind-mounted path, the operation may affect the host or fail due to mapping/permissions.
- `chmod 0777` is not a standard fix for write errors. It allows many principals to modify contents; on volumes containing sensitive data, this is a security risk.
- Group-writable mode `0770` or `02770` (setgid directory) can be appropriate for shared groups **once group membership is verified**; review `umask` so newly created files are not inadvertently too permissive.
- Not all files need to belong to the application user; read-only config files can be owned by root with controlled read access.
- For files containing secrets, restrict read permissions more tightly than ordinary config files, and consider appropriate secret stores and mounts.

### 7.3. Caution When Using IDs on the Host

UIDs/GIDs are **numbers within a namespace**, not human names. If a host mount contains a directory where UID 10001 coincides with a host account holding broad privileges, the risk of cross-reading/writing increases. With user namespaces, the numbers seen inside and outside the container may differ; when investigating, determine whether mapping is active before running `chown -R` on the host.

## 8. Kubernetes securityContext: Differences Between Fields

### 8.1. Meaning and Scope Table

| Field | Common placement | Effect | What it does NOT do |
|---|---|---|---|
| `runAsUser: 10001` | Pod/container securityContext | Requests the process run with UID 10001 | Does not change image/volume ownership |
| `runAsGroup: 10001` | Pod/container securityContext | Requests primary GID 10001 | Does not automatically grant write access to all volumes |
| `runAsNonRoot: true` | Pod/container securityContext | Requires avoiding running as root; checked by runtime/kubelet | Does not pick a specific UID if none is declared |
| `fsGroup: 10001` | **Pod-level** securityContext | Adds a group for volume access; for supported volume types, may adjust ownership/permissions | Does not change primary GID or chmod the entire image |
| `supplementalGroups` | **Pod-level** securityContext | Adds supplementary GIDs to container processes | Does not change file owners; extra memberships can increase privileges |
| `fsGroupChangePolicy` | Pod securityContext | Adjusts conditions for applying volume ownership for supported drivers | Does not have the same effect across all CSI/volume types |
| `allowPrivilegeEscalation: false` | **Container-level** securityContext | Sets no-new-privileges under supported conditions | Does not change UID/GID or drop existing capabilities |
| `capabilities.drop: ["ALL"]` | Container securityContext | Removes granted capabilities | Does not change current Unix file permissions |
| `readOnlyRootFilesystem: true` | Container securityContext | Sets the root filesystem read-only | Does not prevent writes to separately mounted volumes/tmpfs |
| `seccompProfile: RuntimeDefault` | Pod/container securityContext | Applies the runtime's syscall filtering profile | Does not change file owners, GIDs, or AppArmor policy |

**Order of precedence:** values in container-level `securityContext` can override the corresponding Pod-level setting for that specific container; therefore inspecting only the Pod level is insufficient. Inspect all containers, initContainers, and ephemeralContainers.

### 8.2. Sample Pod with Explicit UID/GID

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: uid-gid-demo
  namespace: uid-gid-lab
  labels:
    app: uid-gid-demo
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "=== identity ==="
          id
          echo "=== mounted volume ==="
          stat -c '%u:%g %a %n' /data
          touch /data/probe
          echo "write to /data succeeded"
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      emptyDir: {}
```

Explanation:

- The application UID/GID is 10001; `runAsNonRoot` ensures creation fails if the effective configuration attempts to run as root.
- `fsGroup: 10001` assists group access for `emptyDir`; actual permissions after mount must still be verified.
- The image's root filesystem is read-only; only `/data` (the volume) is writable in this lab.
- `allowPrivilegeEscalation: false`, `drop: ALL`, and seccomp reduce privileges across multiple layers.
- The `alpine:3.23` image here is for practice, not a real application release; production requires image digests, signatures/SBOMs, and organizational policies.

### 8.3. Why Specify Both UID and GID?

If you only specify:

```yaml
securityContext:
  runAsUser: 10001
```

you might get EUID 10001 but an unintended primary GID, possibly even GID 0 depending on the image/runtime configuration. Write permission on a single root-group-writable directory is enough to introduce risk. Set `runAsGroup: 10001`, and verify `id -g` and `id -G`.

**Note on supplementary groups:** Kubernetes may merge groups from `/etc/group` inside the image into the supplementary groups list depending on the runtime and configuration. Some versions support `supplementalGroupsPolicy: Strict` to restrict implicit group merging; this feature has support/feature-gate and node-capability conditions, so **verify cluster/kubelet version support before applying**. Do not paste this field into production manifests without confirming support.

## 9. fsGroup: Granting Volume Access Without "chown Everything"

### 9.1. Operating Model

When `fsGroup` is declared, Kubernetes adds that group to the container's group list and **may** adjust group ownership/permissions on mounted volumes if the volume type/driver supports it.

Example:

```text
Pod user: uid=10001, gid=10001, groups=10001,2000
Volume:   /data owner=0 group=2000 mode=2770

=> The process can access/write /data via supplementary GID 2000,
   if ACLs, mounts, SELinux, and storage policy do not block it.
```

This **does not mean** `fsGroup` changes every file in the image to group 2000, nor does it guarantee all PVCs across all CSI drivers have ownership modified in the same way.

### 9.2. CSI and `fsGroupChangePolicy`

- For some volume types, kubelet may apply ownership/permissions; this operation can be time-consuming on very large volumes.
- `fsGroupChangePolicy: OnRootMismatch` can reduce recursive scanning in supported cases; if the root directory's permissions do not match, kubelet reapplies them.
- When a CSI driver supports delegated mount-group handling (such as CSI `VOLUME_MOUNT_GROUP`), group application may be handled by the driver rather than kubelet, and `fsGroupChangePolicy` might not behave as expected.
- For NFS, SMB, `hostPath`, read-only volumes, ConfigMap/Secret, or custom CSI drivers, behavior varies. Some backends use server-side ACLs or mapping instead of `chown`.

**Do not fix PVC errors by arbitrarily running a UID 0 init container with `chown -R` across all data**, especially on shared or large volumes. If controlled permission migration is needed, review cluster security policy, execution duration, snapshots/backups, and impact on other workloads.

### 9.3. Risk of Sharing a GID Across Multiple Pods

If two applications mount the same PVC and use `fsGroup: 2000`, both can read/write data with group permissions. To isolate tenants, isolate PVCs or ACLs/identities; do not rely solely on namespace or ServiceAccount names. Kubernetes RBAC **does not directly govern** Unix permissions for a process reading files inside a volume.

## 10. Runtime Inspection in Kubernetes

### 10.1. Viewing Intended Configuration

```bash
# Lab environment, targeting a specific namespace.
kubectl -n uid-gid-lab get pod uid-gid-demo \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl -n uid-gid-lab get pod uid-gid-demo \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'
```

For a Deployment, inspect both `.spec.template.spec.securityContext` and all `containers[*].securityContext`. However, API configuration only reflects **intent**, which is not sufficient to confirm every executing process.

### 10.2. Inspecting the Running Process

```bash
kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/1/status'

kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'stat -c "%a %u:%g %n" /data; touch /data/runtime-check; ls -ln /data/runtime-check'
```

- `id` from `kubectl exec` shows the ID of the shell started via the container runtime.
- `/proc/1/status` inspects PID 1 of the container. If PID 1 is only a wrapper/launcher, locate the main application PID to inspect.
- `CapEff` and `NoNewPrivs` provide essential Linux privilege context. UID/GID alone is not enough.
- Testing `touch` in `/data` verifies actual write access, provided you confirm this is a safe lab volume containing no sensitive data.
- If the image has no shell, use authorized debug/observability mechanisms; do not elevate container privileges or install tools into production images solely to inspect.

### 10.3. Checking Every Container in a Pod

A Pod can have app containers, sidecars, init containers, and ephemeral containers. Each container can have its own `securityContext` and processes running under different UID/GIDs.

```bash
kubectl -n uid-gid-lab get pod uid-gid-demo -o json \
  | jq '{
      podSecurityContext: .spec.securityContext,
      containers: [.spec.containers[] | {name, securityContext}],
      initContainers: [(.spec.initContainers // [])[] | {name, securityContext}],
      ephemeralContainers: [(.spec.ephemeralContainers // [])[] | {name, securityContext}]
    }'
```

This command runs `jq` on the admin workstation, not inside the image. A CI/admission policy check should iterate through all container entries and detect container-level overrides. An absent `securityContext` field does not automatically mean root: the runtime might use the image `USER`; however, when certainty is required, enforce explicit policies.

### 10.4. Minimum Evidence for Conclusions

| Evidence | Example | Sufficient? |
|---|---|---|
| Dockerfile `USER 10001:10001` | Reviewed source | No: runtime can override |
| Pod YAML `runAsUser/runAsGroup` | `10001/10001` | No: app can change UID or hold other groups |
| `id` and `/proc/<pid>/status` | EUID/EGID, Groups, CapEff | Sufficient to verify IDs/caps of that exact PID at measurement time |
| `stat` and path write test | `/data` writable, `/etc` denied | Demonstrates filesystem permissions within the tested scope |
| Admission policy and audit | Disallow UID 0, privileged, excessive privileges | Increases assurance of uniform enforcement |
| Runtime monitoring | Alerts on unexpected process UID, cap, or mount changes | Ongoing visibility after initial verification |

## 11. Combining with Other Runtime Hardening Layers

### 11.1. Docker and Kubernetes: Corresponding Settings

| Goal | Docker | Kubernetes |
|---|---|---|
| Run numeric UID/GID | `--user 10001:10001` / Dockerfile `USER` | `runAsUser` + `runAsGroup` |
| Ensure non-root | Dockerfile/host policy and process inspection | `runAsNonRoot: true`, admission |
| Reduce capabilities | `--cap-drop=ALL` | `capabilities.drop: ["ALL"]` |
| Restrict privilege escalation | `--security-opt no-new-privileges` | `allowPrivilegeEscalation: false` |
| Read-only root FS | `--read-only` | `readOnlyRootFilesystem: true` |
| Provide writable paths | `--tmpfs` or volume with proper ACLs | `emptyDir`/PVC via `fsGroup`/CSI |
| Seccomp | Profile configured on Docker daemon/container | `seccompProfile.type: RuntimeDefault` |
| Admission policy | Docker host/orchestrator policy | Pod Security Admission/Kyverno/Gatekeeper as applicable |

### 11.2. Misconceptions About Ports and Users

Traditionally, binding to low ports (below 1024) required specific privileges. However, inside containers, the `net.ipv4.ip_unprivileged_port_start` sysctl and runtime settings can change this rule. **Do not assume non-root can never use port 80**, nor grant `NET_BIND_SERVICE` before verifying whether it is actually needed.

Simple design: have the application listen on a high port, such as 8080, and use a Kubernetes Service/Ingress to expose port 80/443 where appropriate. If a privileged port is genuinely required, evaluate minimal capabilities and verify against the target environment.

### 11.3. Securing Secrets by UID/GID

When mounting secrets:

- Confirm file mode, owner/group, and actual group permissions; do not set `defaultMode: 0777` allowing every process to read.
- For Secret/ConfigMap projected volumes, data is typically mounted read-only under its own mechanism and should not be modified directly; applications needing dynamic cache/config writes should use another volume.
- Do not pass passwords to `id`/`ps`/debug logs. Check modes with `stat` rather than printing secret contents.
- A non-root process with permission to read a Secret can still leak its contents if compromised; non-root does not replace least-privilege secret scoping.

## 12. Runbook for Resolving `Permission denied` Without Elevating to Root

### 12.1. Diagnostic Flowchart

```mermaid
flowchart TD
    A["Application reports Permission denied"] --> B["Identify PID and failing path / syscall"]
    B --> C["Check UID/EUID, GID, groups, CapEff"]
    C --> D["stat owner/mode + read-only mount + ACL/MAC"]
    D --> E{"Path source?"}
    E -- "Image filesystem" --> F["Fix COPY --chown / Dockerfile permissions"]
    E -- "emptyDir or PVC" --> G["Check fsGroup, CSI, ACL, and storage policy"]
    E -- "Bind mount / hostPath" --> H["Check host ownership and ID mapping"]
    E -- "ConfigMap / Secret" --> I["Keep read-only, move writable data to another volume"]
    F --> J["Rebuild/redeploy under non-root UID/GID"]
    G --> J
    H --> J
    I --> J
    J --> K{"Re-verify permissions with PID and write test"}
    K -- "Fail" --> B
    K -- "Pass" --> L["Record evidence and policy test"]
```

### 12.2. Eight-Step Procedure

1. Record the full error while redacting secrets; identify the exact process/PID, exact path, and failing operation.
2. Record UID/GID/Groups/CapEff/NoNewPrivs of that process—do not guess from SSH accounts or the Dockerfile.
3. Check whether the path is a mount shadowing a file in the image; verify owner/mode, ACLs, and read-only status.
4. Evaluate SELinux/AppArmor and CSI/NFS mappings if modes appear correct yet access is still denied.
5. Choose the **narrowest** permission fix: `chown` at build time, group grant on a supported volume, ACL adjustment, or changing the write location.
6. Rebuild the image or update the manifest via GitOps/change control; do not silently patch a running container.
7. Run regression tests, verify read/write on the exact intended resource, and confirm unauthorized locations remain non-writable.
8. Save the verification results along with image digest, Pod/container ID, policy version, and approver.

### 12.3. Error Matrix and How to Avoid Them

| Symptom | Possible cause | Check / remediation direction |
|---|---|---|
| App cannot write `/app/logs` | Root-owned image directory | `COPY --chown` or `chown` at build time; prefer stdout for logs |
| App cannot write PVC | Mismatched group/ACL/CSI | Inspect `fsGroup` and driver; plan permission fix |
| App cannot read Secret | Projected volume mode/group disallows | Check mode, UID/GID, group membership; do not widen permissions blindly |
| App reports missing home | Numeric UID lacks passwd/home | Create suitable user/home or set safe `HOME` |
| App cannot write `/tmp` | Read-only root FS, no tmp mount | Add bounded `emptyDir`/tmpfs |
| `runAsNonRoot` fails creation | Image USER is 0 or name cannot be verified non-root | Set explicit numeric UID and verify final image |
| Pod starts but process EUID=0 | Container-level override or self-elevation | Inspect process/PID, policy, and entrypoint |
| `fsGroup` does not change PVC owner | CSI driver/NFS volume handles differently | Check driver/docs and server-side filesystem |
| Host vs container owner mismatch | Userns mapping/rootless/container runtime | Inspect UID mapping before running `chown` |
| User fixes via `chmod -R 777` | Temporary workaround that opens broad access | Roll back overly broad permissions, design user/group ACLs |

**Do not use "test run as root" as a default deployment workaround.** In an approved investigation environment, privileged debugging must be scoped, logged, and time-bound; prioritize unprivileged observation.

## 13. Lab A — Build and Run a Docker Image with Numeric UID/GID

**Goal:** build a lab image with `USER 10001:10001`, verify runtime UID/GID and image ownership, and prove unpermitted directories deny access.

**Prerequisites:** working Docker Engine/CLI, permission to pull public images, Bash/WSL shell or equivalent. Use a dedicated lab machine/environment; do not use untrusted images or production containers.

### 13.1. Create the Dockerfile in a Lab Directory

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
cd "$lab_dir"

cat > Dockerfile <<'EOF'
FROM alpine:3.23
RUN mkdir -p /opt/app /var/lib/app /restricted \
    && chown -R 10001:10001 /opt/app /var/lib/app \
    && chmod 0750 /opt/app /var/lib/app \
    && chmod 0700 /restricted
USER 10001:10001
WORKDIR /opt/app
CMD ["/bin/sh", "-c", "id; exec sleep 3600"]
EOF
```

**Explanation:** `/opt/app` and `/var/lib/app` belong to `10001:10001`; `/restricted` remains root-owned mode `0700`. No named user account is created, demonstrating that the kernel can run a numeric UID directly; `id` is used to verify.

### 13.2. Build and Inspect Metadata

```bash
docker build --pull --no-cache \
  -t local/uid-gid-lab:v1 "$lab_dir"

docker image inspect local/uid-gid-lab:v1 \
  --format 'Image configured USER={{.Config.User}}'
```

Expected: `Image configured USER=10001:10001`. This is only the **image config**, not runtime proof yet.

### 13.3. Run the Container and Inspect the Process

```bash
docker run -d --name uid-gid-lab-app \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  local/uid-gid-lab:v1

docker exec uid-gid-lab-app \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/1/status'

docker exec uid-gid-lab-app \
  sh -c 'stat -c "%u:%g %a %n" /opt/app /var/lib/app /restricted'
```

Expected: actual UID/GID is `10001:10001`, `CapEff` is 0 in this lab configuration, `NoNewPrivs` is 1; `/restricted` has owner `0:0` mode `700`. If `docker exec` cannot run shell/grep in other images, change the inspection method; this lab uses Alpine which has basic utilities.

### 13.4. Test Expected Write Permissions and Denials

```bash
# Root filesystem is read-only, so this step fails even with matching ownership:
if docker exec uid-gid-lab-app sh -c 'touch /var/lib/app/probe'; then
  echo 'UNEXPECTED: write to read-only root filesystem succeeded'
else
  echo 'PASS: root filesystem is read-only'
fi

# /tmp is a separate tmpfs, so writes succeed:
docker exec uid-gid-lab-app sh -c 'touch /tmp/probe && ls -ln /tmp/probe'

# /restricted denies access to UID 10001:
if docker exec uid-gid-lab-app sh -c 'touch /restricted/probe'; then
  echo 'UNEXPECTED: restricted directory was writable'
else
  echo 'PASS: restricted directory denied write'
fi
```

**Key takeaway:** correct ownership **does not override** a read-only mount. `/var/lib/app` belongs to UID 10001, yet the root filesystem still blocks writes. If a real application needs to write there, mount a volume with appropriate permissions or redesign the storage path—do not disable read-only by default just to make `touch` work.

### 13.5. Clean Up Named Lab Resources

```bash
docker rm -f uid-gid-lab-app
docker image rm local/uid-gid-lab:v1
cd /
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Delete only the container, image, and lab directory created here. Do not run `docker system prune` or remove volumes/host directories outside the lab scope.

### 13.6. Lab A Completion Criteria

| Criterion | PASS when |
|---|---|
| Image config | `.Config.User` is `10001:10001` |
| Runtime UID/GID | `/proc/1/status` has effective UID/GID 10001 |
| Capabilities | No unexpected `CapEff`; NNP as configured |
| Image filesystem | `/restricted` is root-owned 0700 |
| Read-only root FS | `touch /var/lib/app/probe` is denied |
| Temp area | `touch /tmp/probe` succeeds |
| Denied permission | `touch /restricted/probe` is denied |
| Cleanup | No `uid-gid-lab-app` container remains |

## 14. Lab B — Bind Mounts: Container UID vs. Host Permissions

**Goal:** understand why `USER`/`chown` inside an image does not change ownership of a host bind mount. This lab only touches a temporary host directory created for the exercise.

**Prerequisites:** Docker on Linux/WSL where bind mounts preserve POSIX UID/GID semantics. Docker Desktop on macOS/Windows, rootless daemons, and user namespace remapping may map permissions differently; if results differ from expectations, check mapping and mount backends before drawing conclusions.

### 14.1. Create a Host Directory with Tight Permissions

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
mkdir -p "$lab_dir/host-data"
chmod 0700 "$lab_dir/host-data"

stat -c '%a %u:%g %n' "$lab_dir/host-data"
id
```

With a typical host user of UID 1000, the directory is `1000:1000` mode `0700`. A container process running as UID 10001 differs from the host UID and will lack POSIX write permission without special mapping/ACLs.

### 14.2. Attempt Write with Mismatched UID

```bash
if docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,src=$lab_dir/host-data,dst=/data" \
  alpine:3.23 \
  sh -c 'id; touch /data/by-10001'; then
  echo 'OBSERVE: write succeeded; inspect UID mapping / host ownership'
else
  echo 'EXPECTED: UID 10001 lacks write access to the host directory'
fi
```

If your host UID happens to be 10001, the command may succeed because ownership already matches. **Do not call that a security flaw without checking the actual UID.** Use a non-matching lab UID or adjust the test in an authorized environment.

### 14.3. Attempt Write with Host Owner UID/GID

```bash
host_uid="$(id -u)"
host_gid="$(id -g)"

docker run --rm \
  --user "$host_uid:$host_gid" \
  --mount "type=bind,src=$lab_dir/host-data,dst=/data" \
  alpine:3.23 \
  sh -c 'id; touch /data/by-owner; ls -ln /data/by-owner'

stat -c '%a %u:%g %n' "$lab_dir/host-data/by-owner"
```

On standard Linux, the file is created when UID/GID map properly and the mount is not read-only. If it fails, check parent permissions, userns, ACLs, SELinux, mount flags, and Docker Desktop file sharing. **Do not use `sudo chown -R 10001` on production data directories** as a generic fix; changing host ownership requires assessing the impact on other processes.

### 14.4. Lab Cleanup

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Remove only the directory just created and its test files. This lab does not modify registry settings, namespaces, or system users.

## 15. Lab C — Non-Root Kubernetes Pod with a Writable Volume

**Goal:** apply `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, and read-only root filesystem, and verify runtime IDs/permissions.

**Prerequisites:** a **lab** cluster or authorized test namespace, `kubectl`/`jq` if needed, permission to create namespaces/Pods, and connectivity to public image registries. Do not run in unapproved production namespaces.

### 15.1. Create a Dedicated Namespace and Manifest

```bash
kubectl create namespace uid-gid-lab

cat > uid-gid-pod.yaml <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: uid-gid-demo
  namespace: uid-gid-lab
  labels:
    app: uid-gid-demo
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          id
          stat -c '%u:%g %a %n' /data
          touch /data/probe
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      emptyDir: {}
EOF
```

No Service/Ingress is required; this Pod is solely for identity verification. If the namespace already exists from an earlier lab, do not delete or recreate it to avoid affecting others' resources; use an appropriate separate lab namespace.

### 15.2. Dry-Run, Deploy, and Check Events

```bash
kubectl apply --dry-run=client -f uid-gid-pod.yaml
kubectl apply -f uid-gid-pod.yaml

kubectl -n uid-gid-lab wait \
  --for=condition=Ready pod/uid-gid-demo \
  --timeout=120s

kubectl -n uid-gid-lab logs uid-gid-demo -c app
```

Expected: logs show `uid=10001 gid=10001` and `/data/probe` write succeeds. If the Pod is not Ready, check `kubectl describe pod` and events; do not rush to add `runAsUser: 0`. The cause could be image pull errors, admission policy, quotas, or `fsGroup`/volume setup.

### 15.3. Verify Runtime Identity and Permission Boundaries

```bash
kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/1/status'

kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'stat -c "%a %u:%g %n" /data /data/probe; touch /data/second-probe'

# Root filesystem is read-only; try creating a file outside the volume in the lab:
if kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
     sh -c 'touch /not-allowed-probe'; then
  echo 'UNEXPECTED: root filesystem writable'
else
  echo 'PASS: root filesystem write denied'
fi
```

Explanation:

- `/data` is a volume, so writes succeed when `fsGroup` and permissions support it.
- `/not-allowed-probe` lies on the read-only root filesystem and must be denied.
- `id` and `/proc/1/status` verify process identity, not merely the manifest.
- If `Groups` contains an unexpected GID, inspect supplementary group merging and cluster policy.
- If `CapEff` is non-zero, analyze runtime policy/capabilities before concluding hardening is complete.

### 15.4. Clean Up the Pod and Namespace Only When Certain Only Lab Resources Exist

```bash
kubectl -n uid-gid-lab delete pod uid-gid-demo

# Only delete the namespace if you just created it yourself and are sure
# no one else's resources exist inside it.
# kubectl delete namespace uid-gid-lab
```

The namespace deletion command is **intentionally commented out**. Verify ownership and other resources before deleting a shared namespace. Do not run labs in production.

### 15.5. Scoring Checklist

| Check | Expected |
|---|---|
| Pod spec | UID/GID 10001, `runAsNonRoot` true |
| Container securityContext | APE false, `readOnlyRootFilesystem` true, drop ALL |
| Pod seccomp | `RuntimeDefault` |
| Runtime process | EUID/EGID 10001; `CapEff` per policy |
| Volume | `/data/probe` and `/data/second-probe` created successfully |
| Root FS | `touch /not-allowed-probe` denied |
| Admission | No policy bypass or unexpected UID 0 |
| Cleanup | Lab Pod deleted, no impact on other resources |

## 16. Case Study Exercise — App and Sidecar Running with Different Privileges

**Context:** A Deployment has two containers: `api` and `log-agent`. The Pod-level `securityContext` specifies `runAsUser: 10001`, `runAsGroup: 10001`. However, the `log-agent` sidecar has a container-level `runAsUser: 0` and mounts `hostPath: /var/log`. The app needs to write to `/data` on a PVC with owner `root:2000` mode `2770`; currently the app does not belong to GID 2000. The operations team plans to fix it with `chmod -R 777 /data`.

**Questions:**

1. Can we conclude "the entire Pod runs non-root" from the Pod-level YAML?
2. Why can't UID/GID 10001 write to `/data`?
3. Should we apply `fsGroup: 2000` and immediately assume it fixes every PVC?
4. What risks does a root sidecar + `hostPath` introduce?
5. What evidence is required before marking the issue remediated?

**Sample analysis:**

- **(1) No.** The sidecar's container-level `securityContext` overrides the UID; you must inspect all containers, init/ephemeral containers, and actual running processes.
- **(2)** The app does not own the directory, its primary GID is not 2000, nor does it belong to group 2000; therefore the `group rwx` bits are insufficient.
- **(3)** `fsGroup: 2000` may be the right fix when the driver and access policy allow it, but you must verify CSI/PVC behavior, supplementary groups, server-side permissions, ownership update duration, and impact on other Pods. Do not arbitrarily change all file permissions or assign an entire tenant to GID 2000 without assessing data sharing.
- **(4)** Root inside a sidecar with `hostPath` can read/modify host logs if mount/namespace permissions allow; review policy, replace with a lower-privilege volume/collector, and block unnecessary `hostPath` mounts.
- **(5)** You need the standardized Pod spec, `id`/`/proc/<pid>/status` for **both containers**, PVC/`hostPath` permissions, write test at the exact target path, admission/audit records, rollout status, and image digest.

**Avoid:** `chmod -R 777` on the PVC, granting `privileged: true` to the sidecar, or switching the app to UID 0 just to "make it work." These are signs of treating symptoms by escalating privileges.

## 17. Testing Policies and CI/CD Before Release

### 17.1. What Should Automated Testing Cover?

| Layer | Test | Why |
|---|---|---|
| Image | Final image has non-root `Config.User` | Catches Dockerfiles missing `USER` |
| Build | App/config files have appropriate owner/mode | Avoids relying on `chmod 777` at deploy time |
| Kubernetes manifest | `runAsUser/runAsGroup/runAsNonRoot` do not conflict | Blocks root Pods / missing policy |
| Every container | No UID 0 overrides, `privileged`, or unusual capabilities | Closes bypasses via sidecars/init |
| Volume | Writable paths are authorized mounts; no writes to Secrets or root FS | Prevents deployment failures |
| Runtime | Verify EUID/EGID, Groups, CapEff, and NoNewPrivs | Proves enforcement |
| Permission denial | Test that unauthorized paths deny writes | Fail-open can be dangerous |
| Storage | CSI/ACL/SELinux satisfy least privilege | Differences across clusters |
| Release | Scan, SBOM, image digest, and signatures verified | Runtime identity is one DevSecOps layer |
| Drift | Monitor policy/privilege changes post-deployment | Don't check only at build time |

### 17.2. Admission Policy Pseudocode

```yaml
# PSEUDOCODE - not an executable Pod Security Admission/Kyverno/Gatekeeper manifest.
runtimeIdentityPolicy:
  applyTo:
    - pods
    - deployments
    - daemonsets
    - statefulsets
    - jobs
    - cronjobs
  requireForAllContainers:
    runAsNonRoot: true
    runAsUser:
      allowedRange: [10000, 65535]
      denied: [0]
    runAsGroup:
      denied: [0]
    allowPrivilegeEscalation: false
    readOnlyRootFilesystem: true
    capabilities:
      drop: ["ALL"]
    seccompProfile: RuntimeDefault
  deny:
    - privileged
    - unnecessaryHostPath
    - unapprovedHostNamespaces
  verify:
    - effectiveIdentityAtRuntime
    - expectedWritableVolumes
```

This is a requirements model, **not directly applicable to Kubernetes**. Pod Security Admission `restricted` enforces many properties but does not mandate a specific numeric UID/GID range for every workload. To enforce a range or deny GID 0 for business rules, use an appropriate policy engine and test all override points. Do not rigidly enforce `10000–65535` if the platform allocates random UIDs outside that range or a workload requires a dedicated identity.

### 17.3. Verification Workflow in Production

1. Review manifests, image config, security policy, CSI support, and write paths.
2. Run a lab with the intended numeric UID/GID, recording fail/pass results.
3. Build, scan the image, generate an SBOM, sign, and release by digest.
4. Deploy to staging with production-equivalent security constraints.
5. Use authorized telemetry/debug mechanisms to check EUID/EGID, groups, CapEff, NoNewPrivs, and permission tests.
6. Inspect sidecar/init/background processes, volume mounts, secrets, and admission policies.
7. Roll out to production by digest; monitor `Permission denied` errors, crash loops, and privilege anomalies.
8. Archive evidence and adjust policies if justified errors occur; never disable protections globally just to "get the release out."

## 18. UID/GID and Permission Verification Implementation Checklist

- [ ] Final Docker image specifies a non-root `USER`, preferring explicit numeric UID/GID.
- [ ] Image runtime does not depend on root-owned files/directories that the application must write to.
- [ ] `COPY --chown` and `RUN chown` during build apply only to image files; volumes are handled separately.
- [ ] Pod/containers have consistent `runAsUser`, `runAsGroup`, and `runAsNonRoot`.
- [ ] Every app container, sidecar, init container, and ephemeral container is checked for overrides.
- [ ] `privileged` and sensitive `hostPath` mounts are not used without justification/approval.
- [ ] Capabilities are minimized, `allowPrivilegeEscalation: false` is set, and seccomp is configured appropriately.
- [ ] Root filesystem is read-only when supported by the app; writable directories have dedicated mounts.
- [ ] Volume permissions are verified against the storage driver; `fsGroup` is not assumed to always apply.
- [ ] Supplementary groups are specified only when genuinely needed, and implicit group merging is checked.
- [ ] `id` and `/proc/<pid>/status` are verified on the actual running process and evidence is stored.
- [ ] Owner/group/mode/ACLs are inspected and read/write tests are executed on the exact paths.
- [ ] `chmod 777` or reverting to UID 0 is never used to mask permission errors.
- [ ] Read-only mounts, SELinux/AppArmor, and userns mappings are checked if permissions look right yet still fail.
- [ ] CI/admission includes positive and negative tests, with fail-closed policies for required environments.
- [ ] All changes are re-released via approved image digests/configs with verified rollouts.

## 19. Common Misconceptions

**"Having `USER app` is enough to prove non-root."** No. The name `app` must map properly; the runtime can override it; the app can switch IDs after startup. Read the actual UID/GID of the running PID.

**"If `runAsUser` is non-zero, the GID is automatically safe."** No. `runAsGroup` and supplementary groups can grant unintended permissions, such as a group owning a shared volume.

**"`fsGroup` changes every file in the image to that group."** False. It applies to supplementary groups and handling of certain supported volumes; it does not `chown` the root filesystem.

**"A non-root process can never hold dangerous capabilities."** False. Linux capabilities can be granted independently; inspect `CapEff` and container `securityContext`.

**"A file with `chmod 755` is writable because the user has read access."** False. `755` typically allows only the owner to write; non-owners lack `w`. Directories also require search/traverse permission.

**"A read-only root filesystem makes everything non-writable."** No. Volumes and `tmpfs` can still be writable if permitted; this is usually the intended design.

**"Running `docker exec id` tells me everything about how the main app runs."** Not necessarily. `exec` spawns a new process; if the app switches user/group, inspect the actual application PID.

**"Kubernetes RBAC controls which processes can read PVC files."** Not directly. RBAC governs Kubernetes API operations; filesystem permissions belong to Linux/storage/CSI/ACLs and mount policies.

**"Changing the whole volume to 777 is fast and safe."** No. It opens access to many processes/tenants; find the root cause and apply the narrowest owner/group/mode.

## 20. Self-Check Questions and Answers

1. What is the difference between UID and GID?
2. In `/proc/<pid>/status`, what is the second column of the `Uid:` line?
3. Why might an image with `USER 10001:10001` still run as root when deployed?
4. Does `runAsNonRoot: true` automatically set UID to 10001?
5. Why is setting only `runAsUser: 10001` insufficient to control group permissions?
6. How does `fsGroup: 2000` differ from `runAsGroup: 2000`?
7. Does Dockerfile `chown /data` fix the owner of a host bind mount when the container starts?
8. Why might a process with EUID 10001 still fail to write to a directory owned by 10001?
9. Why is it necessary to check `CapEff` and `NoNewPrivs` in addition to UID/GID?
10. When a PVC is not writable, why should you not run `chmod -R 777`?
11. If a Pod has a sidecar running as root, is Pod-level non-root sufficient?
12. When might `fsGroupChangePolicy: OnRootMismatch` not behave as expected?
13. Why should write permission not be inferred solely from `test -w` or `ls -l`?
14. For distroless images without a shell, how should verification be performed?
15. What is the minimum negative test for runtime hardening?

**Suggested answers:** (1) UID identifies a user, GID identifies a group; (2) effective UID; (3) Docker/Kubernetes override or the process changes IDs; (4) no, it is a non-root constraint rather than selecting a specific UID; (5) primary/supplementary groups may be unintended; (6) `runAsGroup` sets the primary GID, while `fsGroup` serves volume access and supplementary groups; (7) no, bind mounts have their own metadata; (8) read-only mount, ACL/MAC, parent directory permissions, or different effective identity; (9) additional privileges not reflected in UID; (10) opens overly broad access; (11) no, inspect every container; (12) unsupported CSI/volume or different ownership-handling conditions; (13) ACLs, mounts, namespaces, and actual EUID; (14) authorized debugging tools/runtime telemetry rather than arbitrarily modifying production images; (15) prove unauthorized paths/privileges are denied.

## 21. References

- [Dockerfile reference — USER](https://docs.docker.com/reference/dockerfile/#user) — `USER`, UID/GID, and Dockerfile instructions.
- [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--user`, mounts, read-only, capabilities.
- [Docker Engine Security](https://docs.docker.com/engine/security/) — Security model, capabilities, rootless, and user namespaces.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsUser`, `runAsGroup`, `fsGroup`, supplementary groups.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/restricted policies.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, projected volumes, `hostPath`, and volume lifecycle.
- [Kubernetes — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — CSI volumes and storage differences.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html) — Process credentials and user/group IDs.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Per-process granular privileges.
- [Linux man-pages — proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) — `Uid`, `Gid`, `Groups`, `CapEff`, and process status.

**Key takeaway:** **Non-root is a property of the running process, not a promise in the Dockerfile.** Verify **EUID, EGID, supplementary groups, capabilities, and file/volume permissions** on the exact process, while ensuring images and Kubernetes enforce boundaries against privilege escalation. Fix permission errors using **proper owner/group/mounts**, not by opening all permissions or reverting to UID 0.
