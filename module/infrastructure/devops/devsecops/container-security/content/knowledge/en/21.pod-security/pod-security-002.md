# RunAsNonRoot, runAsUser, and runAsGroup

## 1. Context: Why Does Linux Process Identity Matter in a Pod?

A container may use an image that has already been scanned for vulnerabilities, has an SBOM, and is pulled from a trusted registry, yet still create significant risk when the application process runs as **UID 0 (root)** without actually needing it. If the application is exploited, root identity inside the container can read or write more files, affect mounted data, and amplify impact when combined with capabilities, hostPath, runtime sockets, or kernel vulnerabilities.

In Kubernetes, three fields—**runAsNonRoot**, **runAsUser**, and **runAsGroup**—help describe and enforce part of a workload's Linux identity:

- **runAsNonRoot** requires that the container not run with UID 0.
- **runAsUser** selects the **UID** for the process.
- **runAsGroup** selects the **primary GID (primary group)** for the process.

These three fields are closely related, yet **they do not replace each other**. A Pod with **runAsUser: 10001** can still have **GID 0** if groups are not managed properly; a Pod with **runAsNonRoot: true** whose image defaults to root may **fail to start**; and a Pod running with non-root UID/GID can still be granted dangerous privileges via privileged mode, capabilities, ServiceAccounts, or host mounts.

This is the lesson **"RunAsNonRoot, runAsUser, and runAsGroup"** in the **Pod Protection** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It situates Linux identity within container security across build, distribution, runtime, secrets management, Pod/Kubernetes policies, and incident monitoring and response.

**Learning Outcomes:**

1. Distinguish UID, primary GID, supplementary groups, file permissions, container root, and Kubernetes API permissions.
2. Accurately explain the effects and precedence of **runAsNonRoot**, **runAsUser**, and **runAsGroup** at the Pod and container levels.
3. Design images with an appropriate **USER** and verify UID/GID at runtime rather than only looking at the Dockerfile.
4. Configure non-root Pods with **fsGroup**, read-only filesystems, minimal capabilities, and seccomp.
5. Diagnose **CreateContainerConfigError**, **Permission denied**, named image USER issues, and unwritable volumes.
6. Practice Docker and Kubernetes labs with positive/negative tests, without using sensitive data or host mounts.
7. Build a Pod Security evaluation checklist and a safe migration plan for moving root applications to non-root.

**Deployment Principle:** Actual UID/GID and file permissions depend on the image, runtime, volume driver, filesystem, Kubernetes version, and admission policy. Before applying to production, test in staging with the **exact image digest**, storage class, and cluster security policies.

## 2. Linux Identity Refresher: UID, GID, and Access Permissions

### 2.1. What Is a UID?

In Linux, a process has an effective user ID (effective UID) used by the kernel when checking many access permissions. **UID 0** is normally root. A non-zero UID does not automatically carry root privileges, though actual capabilities are still influenced by capabilities, file ownership, groups, ACLs, LSMs, seccomp, and how the container is configured.

Example output of the **id** command inside a container:

~~~text
uid=10001(app) gid=10001(app) groups=10001(app),2000(shared)
~~~

Here:

- **10001** is the process UID.
- **10001** after **gid** is the primary GID.
- **2000** is a supplementary group that can be used to access files/volumes granted to that group.
- Names **app**/**shared** are meaningful only if the system can resolve UID/GID to names via the user/group database; **the kernel checks numeric IDs, not friendly names**.

### 2.2. GID 0 Is Not UID 0, but It Still Matters

A process with **UID 10001, GID 0** is not automatically root. However, it can read/write files that grant permissions to the **root (GID 0)** group. If an image or volume contains **root:root** files with group-write permissions, a non-root process belonging to GID 0 can still modify them.

That is why checking **id -u** alone is insufficient. You must check **id -g**, **id -G**, directory permissions, and mounts. When the platform has no specific compatibility reason to use GID 0, designing a dedicated UID and primary GID reduces unnecessary permissions.

### 2.3. How Does Linux Evaluate File Permissions?

Example:

~~~text
-rw-r----- 1 10001 2000 4096 ... report.dat
drwxrws--- 2 10001 2000 4096 ... shared/
~~~

- The file owner has UID **10001**.
- The file's owning group has GID **2000**.
- The file is readable/writable by the owner; group is read-only; others have no permissions.
- The **shared/** directory uses the **setgid** bit (the **s** character in the group field) so new files/subdirectories can inherit the directory's group per filesystem behavior.
- Access also depends on **umask**, ACLs, SELinux/AppArmor, and mount options.

**chmod 777** is not a safe fix when a container reports Permission denied. It opens access to any user able to reach the file within the namespace/filesystem and can expose data to other workloads or the host.

### 2.4. Linux Identity Differs from ServiceAccount Identity

~~~mermaid
flowchart LR
    P["Container process"] --> L["Linux UID / primary GID / supplementary groups"]
    L --> F["Filesystem, volume, socket permissions"]
    P --> SA["Kubernetes ServiceAccount token if granted"]
    SA --> API["API server Authentication / RBAC"]
    P --> N["Network identity, TLS / mTLS"]
    N --> E["Services and business APIs"]
~~~

**runAsUser: 10001** neither grants nor revokes a Kubernetes **RoleBinding**. **ServiceAccount** is the identity used to call the Kubernetes API; UID/GID is the Linux process identity. A Pod is not automatically considered secure merely because both are configured with least privilege.

## 3. Comparing the Three Main Configuration Fields

| Field | Type | Goal | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **runAsNonRoot** | Boolean | Requires the container to run as a user other than UID 0; kubelet/runtime checks before startup | Does not automatically pick a valid UID/GID; does not replace Linux capabilities/privileged |
| **runAsUser** | Integer UID | Sets the UID for the process/container | Does not automatically set the primary GID; does not change ownership of volumes or image files |
| **runAsGroup** | Integer GID | Sets the primary GID for the process/container | Does not grant filesystem access if directories use another owner/group; not equivalent to fsGroup |

These fields belong to **securityContext**. **Pod.spec.securityContext** provides defaults for eligible containers; **container.securityContext** can override same-named Pod-level values for that container.

General configuration example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-baseline
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
~~~

These are only the three identity fields, **not** a production-hardened manifest: seccomp, capability drops, allowPrivilegeEscalation, read-only rootfs where feasible, NetworkPolicy, resource limits, and image verification are still required.

### 3.1. Where Is Each Field Checked?

- With **runAsNonRoot: true**, kubelet/container runtime must not run the initial process under UID 0. If the image declares **USER 0** or declares no USER (defaulting to root) without a non-root override, the container may be refused startup.
- With **runAsUser: 10001**, the runtime is instructed to run the process with that UID without needing the name **app** to exist in **/etc/passwd**. However, some applications require an account entry in passwd (home directory, user lookup).
- With **runAsGroup: 10001**, the runtime is instructed to use that primary GID. Supplementary groups may still be added via **fsGroup**, **supplementalGroups**, or image information depending on how the runtime handles them.
- These fields affect only the targeted processes/containers; they do not modify file permissions inside the image and do not automatically re-own all files on a PVC.

### 3.2. runAsNonRoot Is a Constraint, Not a Conversion

**runAsNonRoot: true** does not perform an operation equivalent to **su app** or **chown -R**. If the image only defaults to root and the Pod does not set a non-zero runAsUser, the proper outcome is usually **Pod failure to start**, accompanied by a container configuration error event.

This is useful: it prevents a new image from accidentally reverting to UID 0. But it also requires the image/application to be prepared beforehand to operate under a non-root UID.

### 3.3. runAsUser Does Not by Itself Prove "Low Privilege"

A Pod declaring **runAsUser: 10001** while setting **privileged: true**, mounting the Docker/containerd socket, mounting a sensitive hostPath, or granting dangerous capabilities can still strongly impact the host. Linux capabilities and user namespaces can alter actual powers; a non-zero UID does not compensate for improper host access configuration.

**runAsNonRoot** should be paired with a controlled **runAsUser** when the image lacks a reliable numeric USER, and a non-zero **runAsGroup** where appropriate.

## 4. Precedence: Image USER, Pod securityContext, and Container securityContext

### 4.1. Image USER Is the Build-Time Default

A Dockerfile/OCI image can declare:

~~~dockerfile
USER 10001:10001
~~~

Without a runtime override, the container process typically runs with this UID/GID. If the image has no **USER**, many images default to UID 0. A named **USER app** instead of a number may prevent kubelet from verifying that the image is definitely non-root when only **runAsNonRoot: true** is set without a numeric **runAsUser**; exact behavior depends on runtime/metadata. Setting an explicit numeric UID avoids ambiguity.

**Do not assume the latest tag keeps the same USER.** In pipelines, pin image digests, inspect image configs, and execute tests; a base image update can alter the UID or working directory.

### 4.2. Pod Level and Container Level

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: override-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
    - name: helper
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

- Container **api** uses the Pod's default UID/GID: **10001:10001**.
- Container **helper** overrides both fields to **10002:10002**.
- **runAsNonRoot: true** still applies if not overridden at the container level; helper with UID 10002 satisfies it.
- A Pod with multiple init containers, app containers, or ephemeral/debug containers requires reviewing each container. Never rely on one container's configuration to assert that all remaining containers are safe.

Specifically, if a container is allowed to override **runAsNonRoot: false** or set **runAsUser: 0**, the shared Pod configuration is not the final safeguard. **Pod Security Admission** or an equivalent admission policy helps enforce this at the API boundary alongside kubelet checks.

### 4.3. Scenarios to Anticipate

| Configuration | Common Behavior/Expectation | Notes |
| --- | --- | --- |
| Image defaults to root, no securityContext | Process may run as UID 0 | Undesirable for regular applications |
| Image defaults to root, **runAsNonRoot: true**, no numeric UID | Container is denied startup because it is root | Fail closed; fix image or set runAsUser |
| Image **USER 10001**, **runAsNonRoot: true** | Can run as UID 10001 | Still need to verify GID and files |
| Named image **USER app**, only **runAsNonRoot: true** | May be rejected because runtime cannot determine numeric UID | Declare numeric runAsUser |
| **runAsUser: 10001**, no runAsGroup | Non-root UID, primary GID may not be as desired | Check **id -g** and image metadata |
| **runAsUser: 10001**, **runAsGroup: 10001**, **runAsNonRoot: true** | Clear UID/GID and non-root requirement | Good starting config, not yet full hardening |
| Container overrides **runAsUser: 0** in non-root Pod | Conflict if runAsNonRoot remains true; admission may reject | Review overrides and policy |

Some of these checks occur when the Pod is admitted, while others occur on the node when kubelet prepares the container. Inspect **API responses**, **Pod status**, and **Events** to pinpoint where an error happened.

## 5. Security Limitations to Understand

### 5.1. Non-Root Is Not a Complete Sandbox

Lowering the UID is an important **least privilege** measure, but it does not by itself prevent:

- Kernel bugs, runtime bugs, permitted syscalls, or privilege escalation vulnerabilities.
- Accessing a Docker/containerd socket mounted into the container.
- Reading tokens, Secrets, or configurations granted to the Pod.
- Network connections to services/metadata endpoints if egress remains open.
- Attacks via additional Linux capabilities, **privileged**, **allowPrivilegeEscalation**, or host namespaces.
- Writing to volumes when the UID/GID is granted write access (including highly sensitive application data).

Therefore, using **runAsNonRoot**, **runAsUser**, and **runAsGroup** is **one layer** in defense-in-depth. You also need image verification/SBOM, registry controls, securityContext hardening, Pod Security, secret isolation, NetworkPolicy, RBAC, and runtime monitoring.

### 5.2. Container Root and Host Root Are Not Identical in Every Environment

Docker Engine/rootless mode, user namespace remapping, and certain sandboxed runtimes can map a container UID to a different UID on the host. Even so, **UID 0 inside the container** still carries high privilege within that user namespace. Do not claim that rootless Docker makes a root-running image equivalent to running non-root inside the container.

Similarly, **runAsUser: 10001** describes the process identity inside the container; permissions on host bind mounts can be affected by UID/GID mapping, ACLs, and SELinux labels. Always verify file access outcomes at runtime.

### 5.3. Volume-Based Attack Patterns

If multiple containers mount the same volume and share a writable UID or GID, they can modify each other's data. Even a UID 10001 container can cause harm if file permissions allow writing across the entire volume. When strong trust boundaries are needed:

- Do not share volumes across untrusted tenants.
- Use separate PVCs, isolated namespaces, and **readOnly** mounts wherever possible.
- Separate UID/GID, POSIX ACLs, or backend storage permissions.
- Use appropriate CSI/SELinux/AppArmor policies.
- Control ServiceAccounts and Pod/PVC creation rights so one workload cannot mount another's data.

**A non-zero UID does not protect data if that very UID has overly broad write permissions.**

## 6. runAsGroup, fsGroup, and supplementalGroups: Three Distinct Concepts

### 6.1. Role of Each Field

| Field | Primary Effect | Scope |
| --- | --- | --- |
| **runAsGroup** | Selects the **primary GID** for the process | Linux process credentials |
| **supplementalGroups** | Adds one or more supplementary GIDs | Linux process credentials |
| **fsGroup** | Adds a GID related to volume access, and may trigger ownership/permission changes on supported volumes | Pod-level securityContext and volumes |
| **fsGroupChangePolicy** | Tunes when kubelet performs permission/ownership changes on volumes supporting that mechanism | Pod-level; depends on volume type/CSI |

**fsGroup is not a synonym for runAsGroup.** A Pod can have **runAsGroup: 10001** and **fsGroup: 2000**: the process has primary GID 10001 and gains group 2000 so it can read/write a volume owned by group 2000.

### 6.2. Example of Group Separation for Shared Data

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: group-access-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    supplementalGroups: [3000]
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: shared
          mountPath: /data
  volumes:
    - name: shared
      emptyDir: {}
~~~

By configuration intent, the process runs as UID **10001**, primary GID **10001**, and holds supplementary groups for volume access (**2000**) and a specific purpose (**3000**). **Group 3000 should only be granted if needed**; every additional group can open access to files/sockets belonging to that group.

The actual groups received can also be influenced by **/etc/group** inside the image depending on how kubelet/runtime handles it. Therefore, run **id** inside the container instead of just reading YAML.

### 6.3. Group Inheritance Behavior from Images

When resolving a user in an image, some runtimes may append groups listed in **/etc/group** for that user. For example, a legacy image has user **app** in a group authorized to read other data; that group may enter the process even though it is not explicitly listed in **supplementalGroups**.

In Kubernetes/runtime versions that support it, **supplementalGroupsPolicy: Strict** can restrict merging groups from the image compared to the default **Merge** policy. **Availability and behavior on unsupported nodes depend on the Kubernetes version, runtime, and feature gates/CRI**; before using it, check the cluster/node and version documentation rather than assuming the field always takes effect. Where unsupported, control the image's `/etc/group` and observe actual groups.

### 6.4. fsGroup and Volume Permission Changes

When **fsGroup** is set, kubelet may adjust group ownership and permissions on certain volumes so the container can access them. However:

- Not every volume/backend allows kubelet to change ownership/permissions.
- With CSI drivers, applying **fsGroup** may be handled by the driver; **CSIDriver.fsGroupPolicy** and mount group support affect behavior.
- **fsGroupChangePolicy: OnRootMismatch** can reduce scanning/re-permissioning overhead on supported volumes compared to **Always**, but it does not apply identically to all volume types and drivers.
- Large volumes with millions of files can make startup chown/chmod take a long time, impacting Pod Ready latency.
- **hostPath** should never be "fixed" by enabling privileged mode to chown host data; that opens host privileges.
- NFS or filesystems with **root_squash**, ACLs, or backend policies can cause ownership changes to fail even when kubelet runs with high privileges on the node.

Before changing fsGroup on a production PVC, test on a data copy/staging environment and measure startup time, actual permissions, and impact on other Pods.

### 6.5. Conditional Behavior of fsGroupChangePolicy

The following fragment is illustrative:

~~~yaml
spec:
  securityContext:
    fsGroup: 2000
    fsGroupChangePolicy: OnRootMismatch
~~~

It controls only **how kubelet handles ownership/permission changes on supported volume types**; it does not change the primary GID and is not a universal mechanism for Secret, ConfigMap, projected volumes, or all CSI drivers. When CSI takes responsibility for mount group handling, kubelet may skip permission changes under **fsGroupChangePolicy**.

## 7. Combining with Other securityContext Fields

Non-root identity needs accompanying runtime constraints:

| Control | Role | Distinction from UID/GID |
| --- | --- | --- |
| **allowPrivilegeEscalation: false** | Prevents processes from gaining extra privileges via mechanisms like setuid/setgid exec under Linux rules | Does not turn UID 0 into 10001 |
| **capabilities.drop: ["ALL"]** | Drops unnecessary Linux capabilities | Non-zero UIDs can still receive capabilities if uncontrolled |
| **seccompProfile: RuntimeDefault** | Applies the runtime's default syscall filter | Does not govern file permissions via UID/GID |
| **readOnlyRootFilesystem: true** | Prevents writes to the container's root filesystem | Does not prevent writes to writable volume mounts |
| **privileged: false** | Avoids broad privileged container mode | Does not pick a non-root UID |
| **hostNetwork/hostPID/hostIPC: false** | Keeps container namespaces isolated from the host by default | Does not replace ServiceAccount/RBAC |
| **automountServiceAccountToken: false** | Avoids auto-mounting Kubernetes API tokens when the app does not need them | Does not control Linux file ownership |
| **resources.requests/limits** | Reduces resource blast radius | Does not solve filesystem authorization |

For instance, a container dropping ALL capabilities may still need to open a port; on many modern Linux systems, ports below 1024 can be bound inside containers when the **net.ipv4.ip_unprivileged_port_start** sysctl is configured accordingly. If the runtime/OS requires privilege to bind low ports, consider using high ports (8080/8443) and mapping via Service/Ingress rather than enabling root just to listen on 80/443. When a specific capability like **NET_BIND_SERVICE** is needed, evaluate true necessity and cluster policy.

**Do not grant NET_ADMIN/SYS_ADMIN or privileged mode to bypass directory permission errors.** Those privileges are not valid fixes for ownership/ACL issues.

### 7.1. Reference Hardened Pod Manifest

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-nonroot-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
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
~~~

This is a safe test Pod rather than a production application: production needs verified image digests, appropriate ServiceAccounts, NetworkPolicy, probes, and proper storage configuration. **runAsUser** and **runAsGroup** do not make **/etc** writable when **readOnlyRootFilesystem** is enabled; that is the desired state.

## 8. Preparing Images to Run Non-Root at Build Time

### 8.1. Avoiding Root Dependency in Entrypoints

A Dockerfile preparing a dedicated user (using Alpine as an example):

~~~dockerfile
# Teaching example: tags must be replaced with verified digests in production.
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && mkdir -p /app /data \
    && chown -R 10001:10001 /app /data

WORKDIR /app

# Illustrates only the path of an artifact built by a trusted pipeline.
COPY --chown=10001:10001 my-app /app/my-app

USER 10001:10001

CMD ["/app/my-app"]
~~~

**my-app** in this example is a hypothetical artifact produced by a pipeline, not a pre-existing file; the Dockerfile will not build without providing that binary. Production images must pin digests, verify signatures/SBOMs, scan for vulnerabilities, remove unnecessary packages/shells, use an appropriate base image, and contain no secrets.

### 8.2. Why Create passwd/group Entries?

The Linux kernel can run with UID **10001** even if **/etc/passwd** has no matching name. However, some applications call **getpwuid**, expect a home directory, shell, passwd lookup, or group names; they can fail when only overriding with a numeric UID if the image is not prepared.

Safe approach: create a fixed numeric user/group in the image or use a base image/runtime supporting arbitrary UIDs, avoiding write permissions on the root filesystem. Do not revert to UID 0 simply because an application reports a missing username.

### 8.3. Who Owns Files After COPY/ADD?

A Dockerfile **COPY** without **--chown** typically creates files owned by root in many Linux build setups. Root ownership of a file is **not necessarily an error** if UID 10001 only needs read/execute; however, directories needing writes (uploads/cache/temp) must have suitable owner/group/permissions.

- Use **COPY --chown=10001:10001** for files the app needs to own.
- Create only explicitly writable directories such as **/data**, **/tmp**, or volumes.
- Do not run **chmod -R 777 /** or allow the app to write across all of **/usr**, **/etc**, or **/app** unnecessarily.
- When enabling read-only rootfs, move required writable paths to **emptyDir**, **tmpfs**, or policy-governed PVCs.
- Before production, verify whether dependencies/entrypoints still require **chown** or package initialization as root at startup.

### 8.4. Build-Time Root Differs from Runtime Root

Dockerfile **RUN** instructions may use root privileges during build time to install packages or create users. What matters is that the **final image** runs under a non-root UID/GID and that the build process is secured (secrets/SSH forwarding, dependency sources, registry, digests).

An entrypoint that starts as root to **chown** a volume and then drops privileges can be replaced by platform-controlled volume provisioning. If a higher-privilege init container is unavoidable, review admission, volume scope, least privilege, and whether CSI permissions can replace it. Do not treat having "su app" at the end of a script as safe enough when the script initially processes untrusted input under UID 0.

## 9. Lab A — Docker: Verifying UID/GID and Write Permissions Under Non-Root

This lab uses **BusyBox**, uses no sensitive hostPath, needs no network, and runs no privileged containers. The goal is to build a **positive** test for valid UID/GID/file access and a **negative** test confirming non-root cannot modify system files.

**Prerequisites:** Working Docker Engine or Docker Desktop, permission to run containers and pull **busybox:1.36**. Run only in a test environment. The volume name **psec-002-volume** is dedicated to this lab; if it collides with someone else's resource, pick a new name.

### 9.1. Inspect the Image's Default Identity

~~~bash
# Reads image metadata only; no network calls inside the container.
docker image inspect busybox:1.36 \
  --format 'Image USER={{json .Config.User}}'

# If the image is not yet local, pull from an approved registry.
# docker pull busybox:1.36
~~~

An empty **Config.User** field means the image does not specify an explicit USER; under standard Docker settings, the process defaults to root. Do not draw conclusions from the name **busybox**—check the actual metadata of the image used. Production uses image digests rather than tags alone.

### 9.2. Run Non-Root, Read-Only Rootfs, and /tmp tmpfs

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  busybox:1.36 sh -ec '
    echo "UID=$(id -u) GID=$(id -g)"
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    printf "ok\n" > /tmp/app-test.txt
    test "$(cat /tmp/app-test.txt)" = "ok"
    echo "PASS: non-root can write approved tmpfs"

    if touch /etc/should-not-exist 2>/dev/null; then
      echo "FAIL: wrote to read-only root filesystem"
      exit 1
    else
      echo "PASS: system filesystem not writable"
    fi
  '
~~~

**Expected:** Both UID and GID are **10001**; writing the test file in **/tmp** succeeds, while writing to **/etc** is denied. The negative result in **/etc** is affected by both the non-root UID **and** the **--read-only** option, illustrating defense-in-depth rather than isolating each layer's individual contribution.

**--network none** prevents external traffic so the lab does not inadvertently reach real services. **no-new-privileges** and **--cap-drop ALL** reduce escalation risk, though they do not turn every image into an absolute sandbox.

### 9.3. Negative Test Isolating UID/GID Permissions

A read-only rootfs is not needed to show that user 10001 cannot modify system files normally owned by root:

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  busybox:1.36 sh -ec '
    if touch /etc/forbidden-by-uid 2>/dev/null; then
      echo "FAIL: unexpected write allowed"
      exit 1
    fi
    echo "PASS: UID 10001 cannot write root-owned /etc"
  '
~~~

This test runs inside a container using a test image without modifying the host. A custom image/FS with a group-writable **/etc** or different permissions may yield different results; that is why actual file modes must be checked. Do not use it as the sole measure of filesystem permissions.

### 9.4. Named Volume: Root Owns Mount Root, App Writes Only to Approved Subdirectory

Create a **new** volume dedicated to the lab:

~~~bash
docker volume create psec-002-volume

# Prepare ONLY a single subdirectory on the lab volume.
# Setup container uses container-internal root, NOT --privileged.
docker run --rm \
  --network none \
  --mount type=volume,source=psec-002-volume,target=/work \
  busybox:1.36 sh -ec '
    mkdir -p /work/app
    chown 10001:10001 /work/app
    chmod 0750 /work/app
    ls -ld /work /work/app
  '
~~~

This preparation step should only be used on a **fresh lab volume**; never chown production data. In real systems, prefer image provisioning, CSI/StorageClass supporting fsGroup, or managed storage permission workflows.

Run the non-root process to verify:

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=volume,source=psec-002-volume,target=/work \
  busybox:1.36 sh -ec '
    echo "UID=$(id -u), GID=$(id -g)"
    printf "user-owned\n" > /work/app/marker.txt
    test "$(cat /work/app/marker.txt)" = "user-owned"
    echo "PASS: app writes its own directory"

    if touch /work/unapproved.txt 2>/dev/null; then
      echo "FAIL: app wrote outside approved directory"
      exit 1
    else
      echo "PASS: app cannot write volume root"
    fi
  '
~~~

**Expected:** Writing **/work/app/marker.txt** PASSES; writing **/work/unapproved.txt** FAILS because the volume root is not writable by user 10001. If rootless Docker or user namespace remapping causes unexpected permissions, check mount ownership and UID mapping before adjusting.

### 9.5. Verification and Cleanup

~~~bash
docker volume inspect psec-002-volume

docker run --rm \
  --network none \
  --user 10001:10001 \
  --mount type=volume,source=psec-002-volume,target=/work,readonly \
  busybox:1.36 sh -ec '
    id
    ls -ld /work /work/app
    ls -l /work/app/marker.txt
    cat /work/app/marker.txt
  '

# Remove ONLY the volume created by this lab when no containers are using it.
docker volume rm psec-002-volume
~~~

Do not run **docker volume prune** or delete volumes containing other people's data. This lab demonstrates Linux process permissions on a volume; it does not prove Kubernetes RBAC or network access controls.

## 10. Lab B — Kubernetes: Non-Root Pod with Primary GID and fsGroup

### 10.1. Objectives and Prerequisites

This Kubernetes lab demonstrates:

1. The Pod runs with **UID 10001** and primary **GID 10001**.
2. The process receives supplementary group **2000** to access **emptyDir** where fsGroup applies.
3. The root filesystem is read-only, while the data volume is writable.
4. A non-compliant Pod is rejected by **admission** in a Pod Security Restricted namespace, and a Pod without an explicit suitable UID can be rejected by **kubelet** when the image defaults to root.

**Requirements:**

- A test/staging cluster with permission to create namespaces, Pods, and run **kubectl exec** in the lab namespace.
- Cluster has **Pod Security Admission** enabled if you wish to observe the admission test step; this depends on the distribution and active policies.
- CNI/CSI and runtime are operating normally. The lab uses **emptyDir** and does not require CSI PVCs.
- Image **busybox:1.36** is permitted to pull or already available; it is a demo image only—production requires pinning digests and verifying signatures.
- Namespace **pod-security-lab-002** may be used only if it does not yet exist or belongs to the learner; never use a production namespace.

### 10.2. Namespace with Pod Security Restricted

Save as **namespace-002.yaml** in your practice directory (do not write into the course repository):

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-security-lab-002
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

~~~bash
kubectl apply -f namespace-002.yaml
kubectl get namespace pod-security-lab-002 --show-labels
~~~

**Warning:** If the namespace already exists with other users' resources, do not apply YAML that alters the security policy labels of a shared namespace. When testing on a cluster without Pod Security Admission support, perform only the safe runtime verification steps and note the missing prerequisite; do not install an admission controller yourself.

### 10.3. Valid Pod Manifest

Save as **nonroot-pod-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-app
  namespace: pod-security-lab-002
  labels:
    app: identity-app
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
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
~~~

Here:

- **runAsNonRoot: true** and **runAsUser: 10001** apply by default to the container.
- **runAsGroup: 10001** sets the primary GID.
- **fsGroup: 2000** supports group permissions for the volume.
- **readOnlyRootFilesystem** blocks writes to the image's root filesystem, whereas **/data** is a dedicated writable mount.
- **automountServiceAccountToken: false** avoids mounting a Kubernetes API token when the app does not need it.
- **seccomp RuntimeDefault**, **capabilities.drop ALL**, and **allowPrivilegeEscalation false** support Pod Security Restricted compliance on many clusters.

### 10.4. Positive Tests: UID/GID, Groups, and Volume

~~~bash
kubectl apply -f nonroot-pod-002.yaml

kubectl -n pod-security-lab-002 wait \
  --for=condition=Ready pod/identity-app --timeout=120s

kubectl -n pod-security-lab-002 exec identity-app -- id

kubectl -n pod-security-lab-002 exec identity-app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    id -G | tr " " "\n" | grep -qx 2000
    echo "PASS: UID/GID and fsGroup membership"
  '

kubectl -n pod-security-lab-002 exec identity-app -- \
  sh -ec '
    printf "POD_SECURITY_LAB_002\n" > /data/marker.txt
    test "$(cat /data/marker.txt)" = "POD_SECURITY_LAB_002"
    ls -ld /data
    ls -l /data/marker.txt
    echo "PASS: writable approved volume"
  '
~~~

**Expected:** **id** reports UID 10001, GID 10001, and supplementary group 2000. The process can write to **/data** if the Kubernetes/volume plugin implements fsGroup as expected. If not, **do not** assume UID/GID is wrong; inspect storage permissions and fsGroup behavior per the troubleshooting section.

**kubectl exec** runs under the lab operator's API/RBAC permissions; do not infer that the app ServiceAccount has **pods/exec** permission.

### 10.5. Negative Test: Root Filesystem Cannot Be Modified

~~~bash
kubectl -n pod-security-lab-002 exec identity-app -- \
  sh -ec '
    if touch /etc/not-allowed-002 2>/dev/null; then
      echo "FAIL: unexpected write to /etc"
      exit 1
    fi
    echo "PASS: root filesystem is not writable"
  '
~~~

The expected result is PASS in the sense that **the write action is denied**. This tests the combined effect of read-only rootfs and non-root identity; to isolate file permissions independently, verify owner/mode/ACL on a separate writable filesystem in the lab environment.

### 10.6. Negative Test: Pod Requesting UID 0 Is Rejected by Restricted Admission

Use **server-side dry-run** only; do not actually create the dangerous Pod. Save as **root-denied-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-uid-zero
  namespace: pod-security-lab-002
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 0
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply --dry-run=server -f root-denied-002.yaml
~~~

**Expected on a cluster with PSA Restricted enabled:** The API server rejects it with a policy error referencing **runAsUser: 0**. If the command PASSES, **do not create that Pod**; check namespace labels, Pod Security Admission version, exemption policies, and other webhooks. Server-side dry-run only checks the API path if dry-run is supported and does not run the process.

**Distinction to make:** Admission failures happen before the Pod is persisted; kubelet failures when checking runAsNonRoot can happen **after** the API has accepted the Pod. The two layers complement each other.

### 10.7. Fail-Closed Case at Kubelet When the Image Defaults to Root

An optional experiment in staging: create a Pod with **runAsNonRoot: true** but **no runAsUser**, using an image whose USER metadata defaults to root while the rest of the PSS fields are valid. A Restricted namespace may accept the Pod because the manifest asks for non-root, yet kubelet subsequently cannot start the root image and reports **CreateContainerConfigError** or an equivalent event.

Example manifest **runtime-denied-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-root-rejected
  namespace: pod-security-lab-002
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply -f runtime-denied-002.yaml

kubectl -n pod-security-lab-002 get pod image-root-rejected
kubectl -n pod-security-lab-002 describe pod image-root-rejected

# Once verified, delete only the blocked Pod:
kubectl -n pod-security-lab-002 delete pod image-root-rejected
~~~

**Expected:** If the image truly uses UID 0, the container does not run. You cannot use **kubectl apply succeeded** alone to conclude the non-root policy was satisfied. Nor is **CreateContainerConfigError** always caused by root: read Events to determine the actual cause.

### 10.8. Verify YAML, Status, and Cleanup

~~~bash
kubectl -n pod-security-lab-002 get pod identity-app -o yaml
kubectl -n pod-security-lab-002 describe pod identity-app

# Only when certain the namespace and all its resources belong to the lab:
kubectl delete namespace pod-security-lab-002
~~~

Deleting a namespace deletes every resource inside it. Do not run it if it contains shared resources or ownership has not been confirmed. Never alter your organization's namespace security policy just to pass a lab.

## 11. Common Errors When Migrating Workloads from Root to Non-Root

| Symptom | Possible Cause | Investigation and Fix |
| --- | --- | --- |
| **CreateContainerConfigError** stating the image will run as root | runAsNonRoot true but image USER is root; no valid runAsUser | Fix image USER or set a verified numeric runAsUser |
| "non-numeric user" or unverifiable USER error | Dockerfile uses a named USER, runtime cannot verify numeric UID | Declare numeric runAsUser and check passwd/group metadata |
| Pod is Ready but **id -g = 0** | runAsGroup unset or image/runtime defaults to GID 0 | Set an appropriate numeric runAsGroup; check file owner/group |
| **Permission denied** writing /app or /var/cache | Image paths owned by root or rootfs is read-only | Move writable paths to emptyDir/PVC, grant proper owner/ACL |
| Pod stuck in **ContainerCreating** with a large PVC | Slow volume group/owner update or CSI mount failure | Events, CSI logs, appropriate fsGroupChangePolicy/FSGroupPolicy |
| Cannot write PVC despite fsGroup set | CSI/NFS/ACL/root_squash does not behave as assumed | Check backend and policy; do not chmod 777 |
| UID 10001 can still read root-group files | Primary/supplementary GID 0 or world-readable files | Check **id -G**, file group, and ACLs |
| App errors "no such user", "HOME not set" | Numeric UID lacks passwd entry/home | Add user entry or use a runtime supporting arbitrary UIDs |
| Binding port 80 gives permission denied | Privileged port/runtime sysctl or other permission | Use a high port and Service mapping; avoid enabling root |
| Init container runs as root despite non-root app | Different init/ephemeral config; PodSecurity not enforced | Review all containers, Pod/Container overrides, PSA |
| PSA Restricted rejects Pod | runAsNonRoot not true, runAsUser=0, missing cap/seccomp/privilege fields | Read the specific message; fix manifest per policy |
| Non-root yet can write multiple unwanted volumes | Shared UID/GID, fsGroup, ACL, or overly broad volume mounts | Separate PVCs, trim groups, mount readOnly, review trust boundaries |
| Token exposed despite non-root process | Token mounted/ServiceAccount over-privileged | Disable automount when unneeded, least-privilege RBAC, rotate secret |
| App fails when readOnlyRootFilesystem=true | Library writes temp/cache/PID/log on rootfs | Declare dedicated temp writable mounts, adjust app paths |

### 11.1. Layered Diagnostic Procedure

1. **API admission:** Was the Pod created? If rejected, check Pod Security policies or admission webhooks.
2. **Kubelet/runtime:** If the Pod was created but the container won't run, check **kubectl describe pod**, Events, and container status. Do not remove runAsNonRoot as a quick fix.
3. **Process identity:** If running, check **id**, **id -u**, **id -g**, **id -G** at runtime (when the image has a shell).
4. **Filesystem:** Check **ls -ld**, **stat**, group, mode, ACL, and mount options on directories needing read/write.
5. **Volume backend:** Check fsGroup, CSI/NFS, StorageClass, chown behavior, and mount permissions.
6. **Application:** Check temp/cache/log paths, HOME, passwd user, TLS certificate paths, and listening ports.
7. **Other boundaries:** Evaluate Pod Security, ServiceAccount/RBAC, Linux capabilities, seccomp, NetworkPolicy, and secrets.
8. **Minimal fix:** Adjust image ownership/UID/GID or mount paths properly; re-run positive/negative tests.

### 11.2. Safe Observation Commands

~~~bash
# Read Pod configuration; substitute namespace/pod you are authorized to inspect.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o yaml
kubectl -n YOUR_NAMESPACE describe pod YOUR_POD

# If image includes sh/id and policy allows exec:
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- id

kubectl -n YOUR_NAMESPACE exec YOUR_POD -- \
  sh -c 'id -u; id -g; id -G; ls -ld /tmp /data'
~~~

**YOUR_NAMESPACE** and **YOUR_POD** must be replaced with real names. Distroless containers may lack a shell/`id`; use metadata, runtime signals, or an ephemeral debug container via an approved process. Never enable privileged mode or add a shell to a production image just to run an audit command.

## 12. Pod Security Standards and Admission Policies

### 12.1. Non-Root Configuration with Restricted Level

Kubernetes **Pod Security Standards (PSS) Restricted** requires containers to run under non-root constraints; in many versions, the Pod or container must declare **runAsNonRoot: true**, and **runAsUser** if set **must not be 0**. This profile also enforces requirements on privilege escalation, capabilities, seccomp, volume types, host namespaces, and Linux settings.

**runAsGroup** and **fsGroup** are not always mandatory for a Pod to pass Restricted; organizations can add custom policies requiring specific or non-zero GIDs. A workload passing PSA Restricted can still have group or volume access unsuitable for business boundaries.

Kubernetes **Pod Security Admission** supports three modes:

| Mode | Effect | When to Use |
| --- | --- | --- |
| **enforce** | Can reject Pod creation/updates that violate policy | Protect production namespaces after testing |
| **audit** | Records violations for audit observation without necessarily blocking | Reviewing system behavior |
| **warn** | Returns warnings to users during operations | Migration preparation phase |

Namespace labels can include **-version** to pin policy to the appropriate Kubernetes version. Use **latest** in labs for convenience, but production must evaluate the risk of policy changes during cluster upgrades and follow a rollout plan.

### 12.2. Admission Does Not Automatically Fix Images

An admission controller checks the PodSpec; it generally does not rewrite **USER** in an OCI image or chown volumes. If a legacy image forces root, applying a non-root policy can cause the Pod to be rejected or fail to start. Successful migration requires coordination among build, application, storage, platform, and security teams.

**Do not exempt an entire namespace to run root** simply because a few legacy images have not been updated. Classify each workload, prioritize rebuilding, and bound exceptions with an owner and expiration.

### 12.3. Additional Controls Beyond PSS When Needed

An organization may use extra admission policies to:

- Require **runAsUser** within an approved UID range for a workload/tenant type.
- Mandate non-zero **runAsGroup** or an assigned group, unless a reviewed exception exists.
- Block unexpected **supplementalGroups** or GID 0 when unneeded.
- Block container-level overrides that weaken Pod-level runAsNonRoot.
- Mandate **readOnlyRootFilesystem**, **capabilities.drop ALL**, and **allowPrivilegeEscalation false** based on risk profile.
- Restrict **hostPath**, shared PVCs, hostNetwork, runtime sockets, and untrusted image registries.
- Verify **ServiceAccountName** and consistency between image and app identity.

**Important:** Policies must be implemented using syntax and features valid for your Kubernetes version or engine (ValidatingAdmissionPolicy, Kyverno, Gatekeeper, etc.), with canary rollouts and negative tests. A conceptual YAML snippet does not mean the cluster is enforcing it.

## 13. Integrating with Security Controls in CI/CD Pipelines

### 13.1. Checking Images Before Merge

A secure pipeline should check:

1. Does the Dockerfile/image config specify a non-zero numeric **USER**?
2. Does the final image differ from the builder stage? **USER root** in the build stage does not mean the runtime stage is also root.
3. Do paths the app needs to write have appropriate owner/group/mode?
4. Do libraries require a passwd entry, HOME, or cache directories?
5. Are there unexpected setuid binaries or unnecessary file capabilities?
6. Has the image been scanned for CVEs, generated an SBOM, been signed, and pinned by digest?
7. Were any Secrets, credentials, or sensitive debug files copied into image layers?

Evaluate the **final image** contents rather than just grepping the Dockerfile: multi-stage COPY, base images, entrypoints, and build systems can alter the actual UID/GID.

### 13.2. Checking Kubernetes Manifests Before Deploy

- For every init/app container, compute the effective securityContext from Pod and container overrides.
- Verify **runAsNonRoot** is true and numeric UID is non-zero when required.
- Check **runAsGroup** and supplementary groups granted match only data needing read/write access.
- Match **fsGroup** with volume/backend types; do not arbitrarily assign a single GID across all namespaces.
- Verify **privileged false**, capabilities drop ALL, seccomp RuntimeDefault, and read-only rootfs.
- Verify the Pod does not mount sensitive hostPaths, use host namespaces, or use overly broad ServiceAccounts.
- Run **server-side dry-run/admission** and then a **canary Pod**; inspect Events, UID/GID, and filesystem tests.
- Retain evidence recording the exact image digest, policy version, StorageClass, runtime/node, and results.

### 13.3. Inspecting Sidecar, Init, and Ephemeral Containers

A Pod containing the main app, service mesh proxy, log collector, or init container can have different UID/GIDs. Sometimes sharing the same **fsGroup** lets two containers read/write a directory, but it also creates shared write access.

- Design groups per volume/Pod based on genuine need.
- Avoid running a root init container solely to chown an entire PVC when CSI provides an appropriate mechanism.
- If a sidecar collects logs, prefer stdout/stderr via a logging pipeline rather than mounting a host log directory.
- When debugging with ephemeral containers, follow Pod Security, restrict **pods/ephemeralcontainers** RBAC, and avoid granting privileged mode just to get a shell.
- A component needing special privileges should have its own namespace/node pool and exception, rather than relaxing privileges for all workloads.

## 14. Runtime Monitoring: Config May Be Right, Behavior Must Be Verified

### 14.1. Signals to Track

| Source | Signal | Potential Alert |
| --- | --- | --- |
| Kubernetes admission/audit | New Pod running as UID 0 or missing runAsNonRoot | Policy bypassed / faulty migration |
| Pod status/events | ContainerConfigError, Permission denied, startup loop | Image USER or volume permission mismatch |
| Runtime telemetry | Process UID/GID and newly spawned processes | Process running with an out-of-baseline identity |
| File access errors | EACCES/EROFS, permission failures | Improper volume ownership/mount |
| Image attestations | USER/capabilities/image digest changed | Supply chain / config drift |
| RBAC audit | App ServiceAccount reading Secrets/Pods beyond need | Credential risk despite non-root process |
| Host audit/CNI logs | Container accessing socket/host endpoint | Boundary crossing via mount/network |
| CSI/storage metrics | Prolonged chown startup, mount failures | fsGroup/backend incompatibility |

**Do not assume that because an image is configured with USER 10001, every runtime process is guaranteed to have UID 10001.** Tools, sidecars, init containers, and exec/entrypoint actions in other environments can spawn processes with different settings. Observing actual processes and PodSpecs is essential.

### 14.2. Sample Operational Alerts

- A Deployment previously running as UID 10001 suddenly spawns a Pod with **runAsUser: 0** or **runAsNonRoot: false**.
- A container unexpectedly receives **privileged**, **SYS_ADMIN**, or a hostPath mount.
- A new image digest triggers **CreateContainerConfigError** across multiple nodes.
- Multiple Pods fail to mount PVCs with fsGroup after a CSI update.
- A sidecar writes data outside its expected volume or shares write groups with an unrelated container.
- A non-root app process makes unusual calls to the Docker socket, kubelet API, or metadata endpoint.

Each alert should reflect the application baseline, cluster policy, namespace, and owner. Do not apply a single UID/GID threshold uniformly to specialized CNI/CSI/system DaemonSets without evaluation.

## 15. Runbook When UID/GID Changes Cause Disruption or Data Exposure

### Scenario A — After Image Upgrade, Pod Fails to Run Due to runAsNonRoot

1. Record old/new image digests, Pod UID, node, runtime, namespace, and rollout time.
2. Check **kubectl describe pod** and Events: rejected by admission or root image detected by kubelet?
3. Inspect the new image's OCI **USER**, multi-stage Dockerfile, and effective **runAsUser** in the manifest.
4. If the image unintentionally reverted to root, halt the rollout and rebuild/roll back per procedure; do not disable runAsNonRoot by default.
5. Test app startup with the desired UID/GID and writable directories.
6. Deploy a canary; verify UID/GID with **id**, health checks, and positive/negative filesystem tests.
7. Add CI policy checks to prevent recurrence.

### Scenario B — Non-Root Cannot Write to PVC

1. Inspect file owner/group/mode and mount options on a test Pod; do not run chown across all production data.
2. Check **runAsUser/runAsGroup**, **id -G**, **fsGroup**, StorageClass, and CSIDriver fsGroupPolicy.
3. Check NFS ACL/root_squash, SELinux labels, or backend-specific access policies.
4. Prepare a controlled permission fix mechanism (a subdirectory/copy/snapshot) or proper CSI configuration.
5. Test on a cloned PVC with representative data; measure latency and data integrity.
6. Perform a staged rollout, monitor EACCES, crashloops, and readiness; keep rollback ready.
7. Do not leave **chmod 777** or a privileged init container as a permanent measure.

### Scenario C — Non-Root UID Can Still Read Sensitive Data

1. Identify the data path, owner/group/ACLs, and actual supplementaryGroups in the process.
2. Check shared PVCs/volumes, Secret projections, group 0, or groups inherited from the image's `/etc/group`.
3. Contain the exposed data; handle credentials if compromised.
4. Reduce supplementary groups, separate volumes and namespaces, and apply controlled ACL/ownership fixes.
5. Review ServiceAccount/RBAC and network paths, since non-root does not restrict those paths automatically.
6. Verify with negative tests from unauthorized identities and add auditing.

### Scenario D — Suspected Container Escape or Host Mount Abuse

If a non-root process can reach a runtime socket or sensitive hostPath, treat this as a trust boundary issue, not merely UID/GID. Isolate the workload, preserve evidence of the PodSpec, host mounts, image digest, and runtime events, check node integrity and relevant credentials, and reprovision the node if indicators of root compromise are strong enough.

**Response Principle:** Find and remove the dangerous privilege path; merely changing **runAsUser** while leaving privileged mode or socket mounts in place does not eliminate the source of risk.

## 16. Implementation Checklist for RunAsNonRoot, runAsUser, and runAsGroup

### Image and Runtime Analysis

- [ ] Final image USER verified by digest; not relying on tags or base image names.
- [ ] Identified whether the application needs a passwd entry, HOME, and which writable directories.
- [ ] Non-zero UID, accurate primary GID; measured with **id** inside the container.
- [ ] **runAsNonRoot: true** enforced, not merely recommended.
- [ ] No init/sidecar/ephemeral container makes unauthorized root overrides.
- [ ] Neither privileged mode, dangerous capabilities, nor hostPath/socket mounts are enabled to work around UID errors.

### Filesystem/Volume Permissions

- [ ] Image artifacts have appropriate owner/group/mode; no arbitrary chmod 777.
- [ ] Root filesystem is read-only where supported by the app; writable paths are explicitly declared.
- [ ] **runAsGroup** is distinguished from **fsGroup** and supplementaryGroups; all values are justified.
- [ ] All effective groups reviewed, including image groups when merged by the runtime.
- [ ] CSI/PVC/NFS/ACL/root_squash and fsGroupChangePolicy tested in staging.
- [ ] Shared PVCs opened only to trusted workload groups; mounted readOnly wherever possible.
- [ ] Verified Secret files are not exposed via unintended groups or mounts.

### Policy, CI/CD, and Identity

- [ ] Pod Security Admission Restricted or equivalent policy tested and assigned an owner.
- [ ] Admission blocks runAsUser=0/weak overrides, hostPath, and privileged per risk profile.
- [ ] Image scan/SBOM/signature, registry policy, and digest pinning are integrated.
- [ ] Least-privilege ServiceAccount/RBAC; token automount disabled if the app does not call the Kubernetes API.
- [ ] NetworkPolicy, seccomp, capability drops, and no-privilege-escalation checked independently.
- [ ] CI/staging includes both positive app tests and negative tests for prohibited actions.
- [ ] Manifest/env changes to UID/GID have review, evidence, and rollback.

### Operations

- [ ] Observability in place for actual UID/GID, EACCES/EROFS, startup/restarts, CSI mounts, and audits.
- [ ] Runbook exists for non-root migration breaking volume permissions.
- [ ] Process exists to handle data exposure via supplementary groups or host mounts.
- [ ] System workload exceptions have an owner, scoped node pool, and review date.
- [ ] Never claim a "Pod is secure" solely because runAsNonRoot is true; other defense layers are evaluated.

## 17. Capstone Exercise

**Scenario:** An invoice-processing application runs on Kubernetes. Its Dockerfile previously used **USER root** to write cache into **/var/cache/invoices**. The PVC currently holds data owned by **root:2000**; a log collector sidecar has read access to the same PVC. The team switched the app to **runAsNonRoot: true**, **runAsUser: 10001** without setting **runAsGroup** or **fsGroup**. The Pod starts failing with Permission denied. A developer proposes enabling **privileged: true** and running **chmod -R 777** across the entire PVC. The cluster enforces Pod Security Restricted on the production namespace.

**Tasks:**

1. Diagram the identities of the app, sidecar, and volume: UID/GID, supplementary groups, and owner/ACLs.
2. Explain the difference between kubelet rejecting a root image and the application being denied writes to the PVC.
3. Design an image/manifest with **runAsNonRoot true**, **runAsUser 10001**, **runAsGroup 10001**, and **fsGroup 2000** where the backend supports it.
4. Propose moving the cache to **emptyDir** or a dedicated writable path without opening permissions across the entire rootfs.
5. Apply **capabilities.drop ALL**, **allowPrivilegeEscalation false**, **seccomp RuntimeDefault**, readOnly rootfs, and a minimal ServiceAccount.
6. Audit the sidecar's permissions: does it truly need write access or read-only? Does it need to share the same fsGroup and PVC?
7. Write positive tests: app starts, can write approved cache, invoice data is preserved, read-only volumes remain readable.
8. Write negative tests: UID 0 is rejected, app cannot write outside allowed directories, sidecar cannot view unauthorized Secrets.
9. Verify on the actual CSI driver/StorageClass, measure startup latency, and draft a rollback plan.
10. Plan a canary rollout with alerts for volume mount/permission errors.

### Acceptance Rubric

| Criterion | Required Evidence |
| --- | --- |
| Understands the three fields | Correctly explains runAsNonRoot/runAsUser/runAsGroup without confusing fsGroup |
| Actually non-root | id -u=10001, id -g=10001, appropriate volume groups |
| Proper data access | App writes where needed; no chmod 777 across volume |
| No elevated privileges | privileged=false, cap drop, seccomp, no-new-privileges |
| Storage compatible | CSI/ACL/fsGroup verified in staging |
| Policy effective | PSA Restricted or admission rejects UID 0 manifest |
| Complete testing | Positive/negative tests with exit codes and evidence |
| Operable | Clear rollout, rollback, monitoring, and owner |

### Self-Check Questions

1. Does **runAsNonRoot: true** automatically pick UID 10001 and change file permissions inside the image?
2. How do **runAsUser** and **runAsGroup** differ?
3. Does UID 10001 with GID 0 mean the process becomes root? What is the risk of group 0?
4. Why can an image declaring a named **USER app** be harder to verify as non-root than a numeric USER?
5. If Pod-level runAsUser=10001 but container-level runAsUser=10002, which value takes effect for that container?
6. What does **fsGroup** add compared to **runAsGroup**, and why might it not work on every CSI volume?
7. Why are **chmod 777** and **privileged** not acceptable fixes for PVC Permission denied errors?
8. When does kubelet reject a container even though the Kubernetes API accepted the PodSpec?
9. Why can a non-root container still expose a Secret or use the Docker socket?
10. Why must actual UID/GID be checked after an image upgrade instead of only reading the Dockerfile?
11. What happens if a sidecar receives a supplementary group that mistakenly grants write access to the app's directory?
12. Does Pod Security Restricted guarantee a non-zero **runAsGroup** on every cluster?

## 18. Reference Documentation and Key Takeaways

**Official documentation to cross-check per version:**

- Kubernetes — Configure a Security Context for a Pod or Container: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Linux kernel capabilities, seccomp, and runtime security (from Kubernetes Security Concepts): https://kubernetes.io/docs/concepts/security/
- Docker — Dockerfile USER: https://docs.docker.com/reference/dockerfile/#user
- Docker — Run containers with resource/runtime options: https://docs.docker.com/engine/containers/run/
- Kubernetes — Volumes and fsGroup behavior: https://kubernetes.io/docs/concepts/storage/volumes/

**Key Takeaways:**

- **runAsNonRoot** is a constraint ensuring processes do not run as UID 0; **runAsUser** is the chosen UID; **runAsGroup** is the chosen primary GID. These three fields support one another but **are not synonymous**.
- **Image USER, Pod securityContext, and container overrides** determine runtime UID/GID. Verify with **id** and Events, not just by reading manifests.
- **fsGroup** assists with volume permissions and acts as a supplementary group—it **does not change the primary GID**; CSI/backends may handle permissions through other mechanisms.
- **Non-root does not mean escalation is impossible** if privileged mode, capabilities, host sockets, Secret mounts, RBAC, or network egress remain overly permissive.
- **Positive tests** prove the application still works and writes to the right places; **negative tests** prove UID 0, rootfs writes, or unauthorized volume access are denied.
- **A safe migration requires image, Pod manifest, volume permissions, admission, and monitoring to all align**, not just adding a single line of YAML.
