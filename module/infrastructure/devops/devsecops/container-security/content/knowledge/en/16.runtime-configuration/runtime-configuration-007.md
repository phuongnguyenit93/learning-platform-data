# Restricting Device Access and Mount Operations

## 1. Context and Objectives

A container can run an image that has been vulnerability-scanned, digitally signed, and pulled from a trusted registry yet still put the entire host at risk if launched with access to too many devices or an improperly mounted system directory. For example, an app that only needs to read a configuration file gets the entire host **/** mounted, or a container needing a GPU runs **--privileged** instead of receiving only the required device and permissions. When a process inside the container is compromised, these excessive grants become pathways to read data, alter the host, or control the runtime.

Within the **Runtime Configuration** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, the lesson **Restricting Device Access and Mount Operations** explains how to constrain a container's access surface at runtime. It serves as an additional defensive layer complementing image security, SBOMs, registries, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response.

**Learning objectives:**

1. Identify boundaries between the image, container filesystem, host filesystem, and Linux devices under **/dev**.
2. Distinguish **--device**, device cgroups, **--privileged**, Linux capabilities, and mount options.
3. Choose bind mounts, named volumes, or `tmpfs` according to data needs, restricting read/write access and mount propagation.
4. Configure Docker and Kubernetes to grant only genuinely required paths/devices, restricting **hostPath** and container runtime sockets.
5. Verify via `inspect`, negative tests, and mount inspection whether privileges are truly constrained.
6. Design owned, monitored exceptions for workloads needing GPUs, TUN, FUSE, or specialized devices.

**Scope:** This lesson uses Docker Engine on Linux and Kubernetes running Linux container runtimes as examples. In Docker Desktop, rootless Docker, managed Kubernetes services, or environments using user namespaces, device/SELinux behavior may differ. Details depending on kernel, cgroups, drivers, and cluster policies must be verified on a test node before deployment.

## 2. Two Privilege Boundaries to Understand

Containers rely on Linux isolation mechanisms: mount namespaces, device cgroups, capabilities, seccomp, LSMs (AppArmor/SELinux), and user namespaces (if configured). **These mechanisms complement one another; they are not interchangeable switches.**

| Boundary | Examples | Security question |
| --- | --- | --- |
| **Devices** | **/dev/kvm**, **/dev/dri**, **/dev/net/tun**, **/dev/fuse** | Which device nodes may the process open, read, write, or create? |
| **Filesystem mounts** | **/etc/config**, **/data**, **/run**, **/var/run/docker.sock** | Which host or volume paths can the container see, and can it modify them? |
| **Linux capabilities** | **CAP_SYS_ADMIN**, **CAP_MKNOD**, **CAP_NET_ADMIN** | Which privileged kernel operations can the process invoke? |
| **Seccomp/LSM** | **RuntimeDefault**, AppArmor, SELinux | Which syscalls and objects are blocked even when visible to the process? |
| **Unix identity** | UID/GID, user namespaces | Who holds DAC read/write permissions on the inode? |
| **Kubernetes policy** | Pod Security Admission, Kyverno/Gatekeeper | Does the Pod declare privileged settings or mounts violating standards? |

Illustrative model:

~~~mermaid
flowchart TD
    A["Application inside container"] --> B["Mount namespace: which paths are visible"]
    A --> C["Device cgroup: which devices are accessible"]
    A --> D["Capabilities / seccomp / LSM"]
    B --> E["Host filesystem, volumes, tmpfs"]
    C --> F["Drivers, kernel, /dev devices"]
    D --> E
    D --> F
    E --> G["Actual resources on the node"]
    F --> G
~~~

**Key distinctions:**

- Having a special file like **/dev/something** present in a container **does not guarantee** the process can use the device: device cgroups, file permissions, drivers, and LSMs can still deny it.
- Being permitted access to a device major/minor **does not make the device path appear** inside the container. The runtime or device manager must also provide the device node.
- A bind mount specifies filesystem path and mode; **it does not replace device cgroup policies** when the path is a device node.
- **--read-only** protects the container's root filesystem separately; **it does not automatically make volumes or bind mounts read-only**.
- Running with a non-root UID is necessary, yet **cannot compensate** for mistakenly mounting a directory containing data that UID is already allowed to read.

## 3. Understanding Linux Device Access

### 3.1. Device Nodes, Major/Minor Numbers, and `r/w/m` Permissions

Linux represents devices via block devices or character devices. Each device node carries a **major** number identifying the driver/device class and a **minor** number identifying the specific device. On a Linux host, inspect device details:

~~~bash
ls -l /dev/null /dev/zero /dev/urandom

# View file type and major/minor if stat supports it.
stat /dev/null
~~~

These paths are basic devices typically present in normal containers. **Do not assume every path in `/dev` is safe to expose additionally.**

With Docker **--device**, permission sets are typically expressed as:

| Character | Meaning | Example impact |
| --- | --- | --- |
| **r** | Allows reading via device cgroup | Reads data from the granted device |
| **w** | Allows writing via device cgroup | Sends data/commands to the device |
| **m** | Allows creating device nodes (`mknod`) for matching major/minor | Expands ability to create nodes if kernel/filesystem rights permit |

Device cgroup **rwm** permissions **are not the same** as filesystem mount **:ro/:rw**. Each operates at a different layer.

### 3.2. Granting Exactly One Device with Docker `--device`

A workload authorized to use one specific device can be launched with:

~~~bash
# Illustrative for a Linux host with /dev/dri/renderD128 and matching app rights.
docker run --rm \
  --device=/dev/dri/renderD128:/dev/dri/renderD128:rw \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  registry.example.com/team/renderer:approved
~~~

Paths and images are placeholders; do not run before identifying the device, driver, UID/GID, and workload documentation. Depending on Docker version, **rwm** is the default if no mode is specified. Even when the device cgroup allows read/write, the container user needs matching DAC/LSM permissions; many GPU devices require specific group IDs or runtime/device plugin setup.

**Reduce privileges where possible:** If a workload only reads, try **:r** on devices that genuinely support read-only operations. Never assume video/GPU processing devices work read-only: driver communication often uses `ioctl` requiring write-open access. Verify driver requirements, measure, and test.

### 3.3. Why Avoid `--privileged` as the Default Solution?

~~~bash
# DANGEROUS CONFIGURATION EXAMPLE, DO NOT USE FOR NORMAL APPS:
docker run --privileged \
  --device=/dev/kvm \
  registry.example.com/team/app:tag
~~~

**--privileged** vastly expands container privileges, granting numerous capabilities, broad device access, and relaxed runtime security boundaries. It renders least privilege meaningless and increases host impact risk. A device failing under **--device** may be due to UID/GID, LSM, seccomp, or drivers; enabling **--privileged** merely masks the cause while opening unnecessary privileges.

Sensible investigation order:

1. Check the device node on the host and inside the container; does the path exist?
2. Inspect UID/GID and permissions on the device node.
3. Inspect **HostConfig.Devices**, **DeviceCgroupRules**, capabilities, and seccomp/LSM.
4. Read runtime/driver logs to identify the exact denied operation.
5. Add only **the exact** required permission/device with documented rationale, and retest without `privileged`.

### 3.4. Device Cgroup Rules and Dynamic Devices

Docker provides **--device-cgroup-rule** for cases where an app needs major/minor devices whose nodes appear dynamically:

~~~bash
# SYNTAX ILLUSTRATION ONLY, DO NOT RUN ON UNVERIFIED HOSTS:
docker run \
  --device-cgroup-rule='c 189:* rm' \
  registry.example.com/team/device-agent:approved
~~~

This rule illustrates character device major **189**, all minor numbers, and **r/m** permissions. This is **not a safe default USB configuration**: wildcards can expose more devices than intended, and device nodes still must be created/passed into the container. Real designs must tie to device identity, lifecycle, and permission scope. Under cgroup v2, device enforcement mechanics differ from cgroup v1; rootless runtimes may not support all operations.

In Kubernetes, prefer **device plugins** or platform-supported device allocation models over broad wildcard rules, because device plugins coordinate device inventory with kubelet and scheduling.

## 4. Mount Operations: Choosing the Right Type and Permissions

### 4.1. Bind Mounts, Named Volumes, and `tmpfs`

| Type | Characteristics | Primary risks | Good use cases |
| --- | --- | --- | --- |
| **Bind mount** | Maps a host path into the container | Reading/altering host data, leaking secrets, filesystem impact | Read-only input directories, explicit config paths |
| **Named volume** | Docker-managed storage location | Accidental volume sharing, overly broad write perms, wrong retention | App data persisting across containers |
| **tmpfs** | In-memory mount existing for container/mount lifecycle | Excessive RAM use; sensitive data may linger in process/swap depending on infra | Temporary files and scratch data |
| **Image root filesystem** | Image layers plus writable layer when runtime allows | Malware dropping files, temp persistence, or tampering with app contents | Enable read-only root filesystem where feasible |
| **hostPath (Kubernetes)** | Exposes a node path inside a Pod | Node dependency, cross-tenant boundary breaks, host exposure | Narrow exceptions for trusted system agents |

Docker example with a read-only bind mount:

~~~bash
# Create /srv/app-config with proper access permissions before running.
docker run --rm \
  --mount type=bind,source=/srv/app-config,target=/etc/app-config,readonly \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --user 10001:10001 \
  registry.example.com/team/app:approved
~~~

Image and paths are illustrative; successful execution still depends on whether the app runs as UID **10001**, tolerates a read-only filesystem, and gets required write paths. **--tmpfs** lets the process write temp files without unlocking root filesystem writes. Depending on environment, `tmpfs` data interacts with memory accounting and swap, so never assume `tmpfs` is an absolute secret vault.

### 4.2. Read-Only Does Not Mean "Unreadable"

Setting **readonly** on a bind mount prevents writes via that mount while still letting processes read contents. Mounting **/home**, **/etc**, **/root**, or directories holding secrets read-only still allows sensitive data to be read and exfiltrated over the network or via logs.

Minimize both path scope and Unix permissions:

~~~bash
# Narrow scope: mount only the approved configuration directory.
--mount type=bind,source=/srv/myapp/public-config,target=/config,readonly

# High risk: mounting all of /etc from the host exposes many files even when readonly.
--mount type=bind,source=/etc,target=/host-etc,readonly
~~~

These two lines are illustrative flags, not standalone shell commands. **Never mount an entire host directory just to grab one small file.**

### 4.3. `-v` vs. `--mount`

Docker supports bind mounts via **-v host:container:ro** or **--mount type=bind,...**. When a bind source path does not exist, **-v** often auto-creates a directory on the host, masking configuration errors; **--mount type=bind** normally fails with an error if the source path is missing. For administrative clarity, prefer **--mount** and validate sources before running.

Named volume:

~~~bash
docker volume create app-data-007

docker run --rm \
  --mount type=volume,source=app-data-007,target=/var/lib/app \
  registry.example.com/team/app:approved

# Only after confirming no container uses it and no data needs retention:
# docker volume rm app-data-007
~~~

**--read-only** on the root filesystem does not automatically make named volumes read-only. If an app only needs to read a volume, specify **readonly** explicitly on that volume mount.

### 4.4. Mount Propagation and Nested Mounts

Linux supports propagation modes including **private**, **shared**, and **slave** plus recursive variants. In Docker, bind mounts typically default to **rprivate**. Enabling **rshared** allows mount events on one side to propagate to the other depending on host settings and conditions.

| Type | General behavior | Assessment |
| --- | --- | --- |
| **rprivate** | Does not propagate mount events in either direction | Appropriate default for most applications |
| **rslave** | Receives one-way mount events from master per propagation rules | Use only if the workload genuinely requires it |
| **rshared** | Can propagate mount events bidirectionally | Higher privilege; requires careful review |

~~~bash
# Illustrative syntax; use only in specialized mount-management labs.
docker run --rm \
  --mount type=bind,source=/mnt/source,target=/mnt/inside,bind-propagation=rprivate \
  registry.example.com/team/app:approved
~~~

Setting **read-only** does not replace controlling **mount propagation**. Mount operations also depend on capabilities like **CAP_SYS_ADMIN**, LSMs, mount namespaces, and kernel policies. Never grant **CAP_SYS_ADMIN** as a "quick fix" for file write or normal app mount errors.

### 4.5. SELinux/AppArmor and Host Paths

On SELinux-enabled hosts, bind mounts may fail because labels deny container access. Docker provides **:z**/**:Z** suffixes for shared/private relabeling on bind paths; **relabeling modifies security labels on host files**. Never apply them arbitrarily to **/etc**, **/home**, system directories, or multi-workload data. Prefer application-specific directories, manage labels via administrative processes, and understand your runtime's behavior.

AppArmor/seccomp and SELinux enforce permissions at distinct layers. Setting **--security-opt seccomp=unconfined** or disabling AppArmor to bypass mount errors widens the attack surface drastically. Identify the exact blocked syscall before proposing any exception.

## 5. Especially Dangerous Mounts

### 5.1. Container Runtime Sockets

Mounting **/var/run/docker.sock** or the containerd socket can let processes inside the container control the host's container daemon/runtime. With a default rootful Docker daemon, attackers can launch new containers, mount arbitrary host paths, and seize authority far beyond the application's role.

~~~bash
# HIGH-RISK CONFIGURATION, for recognition only:
docker run \
  -v /var/run/docker.sock:/var/run/docker.sock \
  registry.example.com/tools/helper:tag
~~~

Appropriate alternatives by use case:

- CI needing image builds: use dedicated builders/runners, remote BuildKit with authentication/authorization and scoped tokens.
- Agents needing metrics only: use read-only APIs/proxies with strict endpoint allowlists instead of full daemon sockets.
- Workloads interacting with Kubernetes: grant Kubernetes API access via a least-privilege ServiceAccount and RBAC rather than mounting the container runtime socket.
- In-cluster builds: evaluate rootless Kaniko/BuildKit or managed build services instead of requesting node-level privileges by default.

### 5.2. Other Sensitive Paths

| Path or device | Typical risk |
| --- | --- |
| Host **/**, **/etc**, **/home**, **/root**, **/var/lib/** | Reading/modifying host configs and other tenants' data |
| Host **/proc**, **/sys** | Exposes kernel/process details; enables sensitive operations if over-privileged |
| **/dev/kvm** | Exposes kernel virtualization interface; requires dedicated drivers and privileges |
| **/dev/dri/** | Accesses GPU/video devices, memory regions, or vulnerable drivers |
| **/dev/net/tun** | Creates virtual network interfaces when paired with matching privileges; expands network surface |
| **/dev/fuse** | Enables userspace filesystems if granted device and mount operations |
| **/dev/mem**, host block disk devices | Extreme risk to host data and integrity |
| **/var/run/secrets/kubernetes.io/serviceaccount** | Kubernetes API token; privilege depends on ServiceAccount RBAC |

Never mount the host's entire **/dev** directory into a container. When a device is needed, grant only the managed device and verify driver permissions. If a workload does not call the Kubernetes API, set **automountServiceAccountToken: false** to avoid injecting tokens unnecessarily.

## 6. Layered Defense in Docker

A hardened baseline configuration for an application needing no host devices:

~~~bash
docker run --rm \
  --name app-hardened \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=128 \
  --memory=256m \
  --network=none \
  --mount type=bind,source=/srv/app-config,target=/config,readonly \
  registry.example.com/team/app@sha256:REPLACE_WITH_REVIEWED_DIGEST
~~~

**Replace placeholders before running:** the image digest must be a real 64-character hex digest and the host source must exist. **--network=none** suits only offline workloads; replace with a restricted network when connectivity is required. UID/GID must match file and process requirements. This is a *conceptual baseline*, not a guarantee every app runs unchanged.

Effect of each layer:

1. **--read-only** restricts modifying the root filesystem.
2. **--tmpfs /tmp** provides bounded temporary write space; `noexec`/`nosuid` reduce certain abuse on that path.
3. **--user** avoids running as UID 0.
4. **--cap-drop=ALL** removes default Linux capabilities; add back only proven necessities.
5. **no-new-privileges** prevents acquiring privileges through normal exec mechanisms.
6. **--mount ... readonly** restricts reads strictly to the chosen configuration directory.
7. Avoids **--privileged**, host sockets, and **--device** when unneeded.
8. Limits networking, processes, and memory to contain post-exploitation blast radius.

If an image needs writes to **/run** or **/var/cache**, identify the exact path and provision a dedicated **tmpfs**/**volume** rather than turning off the read-only root filesystem entirely.

## 7. Lab A — Verifying Read-Only Bind Mounts and Read-Only Root Filesystems

**Purpose:** Run a simple Alpine container reading a host input directory, writing temp files to `tmpfs`, and proving writes to the bind mount or root filesystem are blocked.

**Requirements:** Compatible Linux Docker Engine/daemon and Bash shell. This lab creates only a dedicated **runtime-007-lab** directory inside the current directory and a container named **runtime007-lab**. **Never run in a production directory**; pick an empty directory you own. File-modifying commands target only the lab directory.

### 7.1. Prepare Test Data

~~~bash
mkdir -p "$PWD/runtime-007-lab/input"
printf 'input-approved\n' > "$PWD/runtime-007-lab/input/message.txt"

# Readable by non-root user inside the container.
chmod 755 "$PWD/runtime-007-lab" "$PWD/runtime-007-lab/input"
chmod 644 "$PWD/runtime-007-lab/input/message.txt"
~~~

### 7.2. Run the Container with Least Privilege

~~~bash
docker run -d \
  --name runtime007-lab \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=8m \
  --mount "type=bind,source=$PWD/runtime-007-lab/input,target=/input,readonly" \
  alpine:3.21 \
  sleep 600
~~~

The Alpine tag serves lab learning; production must pin scanned, verified digests. If a container with that name already exists, check ownership and choose a new name rather than deleting someone else's container.

### 7.3. Verify Permitted Operations

~~~bash
docker exec runtime007-lab sh -eu -c '
  test -r /input/message.txt
  cat /input/message.txt
  printf "scratch-ok\n" > /tmp/result.txt
  cat /tmp/result.txt
'
~~~

**Expected result:** Prints **input-approved** and **scratch-ok**. Writing to **/tmp** succeeds because it is backed by a dedicated `tmpfs` mount.

### 7.4. Negative Tests: Writes Must Be Denied

~~~bash
# Must FAIL: input bind mount is readonly.
if docker exec runtime007-lab sh -c \
  'printf "tampered\n" > /input/message.txt'; then
  echo "FAIL: container wrote to input"
else
  echo "PASS: container could not modify input"
fi

# Must FAIL: container root filesystem is readonly.
if docker exec runtime007-lab sh -c \
  'touch /etc/runtime007-should-not-exist'; then
  echo "FAIL: container wrote to rootfs"
else
  echo "PASS: container could not write to rootfs"
fi
~~~

When both checks fail with permission denied or read-only filesystem, that is the **expected outcome**. However, errors could also come from UID/GID or file modes. To attribute the block accurately to mount state, inspect mount configuration in the next step rather than relying solely on exit codes.

### 7.5. Read Actual Runtime Configuration

~~~bash
docker inspect runtime007-lab \
  --format 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect runtime007-lab \
  --format '{{json .HostConfig.Devices}}'

docker inspect runtime007-lab \
  --format '{{json .HostConfig.CapDrop}}'

docker inspect runtime007-lab \
  --format '{{json .Mounts}}'

# Inside container: view actual mount namespace.
docker exec runtime007-lab sh -c 'cat /proc/self/mountinfo'
~~~

**Expected:** **Privileged=false**, **ReadonlyRootfs=true**, empty additional host devices list, `/input` bind mount has **RW=false**, and `/tmp` is `tmpfs`. `mountinfo` shows actual Linux mount options. Reading **Mounts** is crucial: write failures from file permissions alone do not prove a mount is read-only if `inspect` reports **RW=true**.

### 7.6. Clean Up Lab Resources

~~~bash
# Stop/remove only the container created in this lab.
docker rm -f runtime007-lab

# Lab data remains in runtime-007-lab/input.
# Delete manually only after confirming you no longer need the exercise.
~~~

Do not run broad cleanup commands across the host. To ensure no sensitive temporary files remain, use only synthetic data as above and delete only explicitly owned paths.

## 8. Lab B — Granting a Single Pseudo-Device to Learn `--device`

This exercise **requires no real GPU or USB hardware**. It uses **/dev/zero**, a standard Linux character device, to illustrate mapping an extra device node to a chosen path inside the container.

**Prerequisites:** Linux Docker Engine supporting device mapping; under rootless Docker or Docker Desktop, host device access may be limited or refer to the VM rather than the physical host.

### 8.1. Verify Absence When Not Granted

~~~bash
docker run --rm \
  --network none \
  --cap-drop ALL \
  alpine:3.21 \
  sh -c 'test ! -e /dev/lab-zero && echo "PASS: no lab device present"'
~~~

**/dev/lab-zero** is an arbitrary container path; **/dev/zero** may already exist by default. This test checks *additional mapping*, not that every default container device disappears.

### 8.2. Grant Only the Needed Path

~~~bash
docker run --rm \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --device=/dev/zero:/dev/lab-zero:r \
  alpine:3.21 \
  sh -ec '
    test -c /dev/lab-zero
    head -c 8 /dev/lab-zero | od -An -t u1
  '
~~~

**Expected:** **/dev/lab-zero** is a character device, and 8 bytes read equal **0**. Mode **:r** illustrates device cgroup read restriction; it is not a filesystem read-only mount and does not block all driver syscalls by itself.

If the runtime rejects the device even though the host path exists, inspect Docker daemon permissions, cgroup version, rootless mode, security profiles, and host paths. Never add **--privileged** just to force the lab to run.

### 8.3. Key Takeaways

- **--device** maps the device node and enforces device cgroup permissions without mounting all of host **/dev**.
- A device may require extra groups, capabilities, or driver setups; document exceptions with evidence.
- Pseudo-devices are illustrative only. Real devices like GPUs, USB hardware, or **/dev/kvm** need separate threat modeling and should never be tested with elevated privileges on production hosts.
- Never use **--device-cgroup-rule** with wildcards as a default substitute for scoped device allocation.

## 9. Kubernetes: Restricting Mounts and Devices Properly

In Kubernetes, Pods declare **volumes** and **volumeMounts** instead of **docker run** flags. Containers remain governed by Linux kernel/runtime mechanisms on the node, alongside kubelet, ServiceAccounts, admission controllers, and Pod Security Standards.

### 9.1. Using Read-Only ConfigMaps and Bounded `emptyDir`

The Pod below mounts no host paths, grants no host devices, runs as a non-root UID, locks its root filesystem read-only, and writes only to a bounded temp volume:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime007-safe
  labels:
    app: runtime007-safe
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /config/app.conf
          echo "runtime-ok" > /tmp/result.txt
          sleep 3600
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: config
          mountPath: /config
          readOnly: true
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: config
      configMap:
        name: runtime007-config
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
~~~

**Create the ConfigMap in your lab namespace before creating the Pod:**

~~~bash
kubectl create configmap runtime007-config \
  --from-literal=app.conf=approved-config

kubectl apply -f runtime007-safe-pod.yml

kubectl logs runtime007-safe

kubectl exec runtime007-safe -- sh -c \
  'test -r /config/app.conf && test -f /tmp/result.txt'

# Negative test: must not be able to write to the ConfigMap mount.
kubectl exec runtime007-safe -- sh -c \
  'echo changed > /config/app.conf'
~~~

The final command is **expected to fail**. **runtime007-safe-pod.yml** in the commands above is where you save the YAML during the lab, not an auto-generated file.

**Notes:**

- **ConfigMaps** must not store passwords; use Kubernetes Secrets or dedicated secret management systems per policy. Even when Secrets are mounted as files, any process permitted to read inside the Pod can read their contents.
- **emptyDir.medium: Memory** is typically backed by `tmpfs`, and data disappears when the Pod is deleted; manage memory/quotas carefully. Never use it for persistent storage.
- For production, replace the BusyBox tag with a verified digest, specify **resources.requests/limits**, and align with Pod Security Admission and network policies.
- Real application UID/GID, file-write needs, and syscalls must be tested before enabling a read-only rootfs.
- Admission policies must inspect **initContainers** and **ephemeralContainers**, not just the first container.

### 9.2. `hostPath` Is Not the Default Way to Expose Devices

Kubernetes **hostPath** mounts a node path into a Pod and can expose host filesystems or device nodes. The example below is solely for recognizing configurations that require review:

~~~yaml
# HIGH-RISK EXAMPLE - DO NOT USE FOR STANDARD APPLICATIONS
volumes:
  - name: host-data
    hostPath:
      path: /var/lib
      type: Directory
containers:
  - name: demo
    volumeMounts:
      - name: host-data
        mountPath: /host-var-lib
        readOnly: false
~~~

This snippet is illustrative, not a full Pod manifest. **hostPath** introduces node dependency, breaks tenant boundaries, and risks reading/modifying host data. Even **readOnly: true** can leak secrets. Both **Pod Security Standards Baseline and Restricted** prohibit `hostPath`, so required exceptions must be analyzed and governed at cluster/namespace and node-pool levels.

Never assume mounting a device file directly via **hostPath** equals a device plugin: device cgroups, permissions, and resource scheduling still require management; workloads may fail or receive excessive privileges.

### 9.3. Device Plugins and Extended Resources

For GPUs, accelerators, or specialized hardware, Kubernetes typically uses vendor- or platform-managed **device plugins**. Plugins advertise extended resources on nodes; kubelet coordinates device allocation and runtime configuration when containers start.

Skeleton Pod example requesting an organization-defined extended resource:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: device-consumer-example
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.com/team/worker@sha256:REPLACE_WITH_VERIFIED_DIGEST
      resources:
        limits:
          example.com/accelerator: 1
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
~~~

**This is a structural example, not a Pod runnable on any cluster.** A plugin must advertise **example.com/accelerator** alongside a compatible image. Some devices require extra driver/runtime permissions, groups, or syscall/capability allowances. Never enable **privileged** to fix Pending Pods or driver errors. Inspect:

~~~bash
kubectl describe node NODE_NAME
kubectl describe pod device-consumer-example
~~~

Replace **NODE_NAME** with an actual test node. If the device is not advertised or exhausted, the Pod stays Pending; that is a capacity/scheduling issue, not a reason to switch to `hostPath`.

### 9.4. Pod Security and Supplementary Policies

**Pod Security Admission** with the **Restricted** profile enforces key safeguards such as disallowing `privileged`, restricting capabilities, and banning `hostPath`. However, do not assume Restricted inspects every aspect of mounts: storage rights, volume provisioning, RBAC, dedicated admission rules, and network policies remain essential.

Design-level policy example (**not directly executable Kyverno/Gatekeeper schema**):

~~~yaml
runtimePolicy:
  forbidPrivileged: true
  forbidHostPath: true
  disallowHostRuntimeSockets: true
  requireReadOnlyRootFilesystem: true
  requireNoPrivilegeEscalation: true
  requireDropCapabilities: ["ALL"]
  requireSeccompRuntimeDefault: true
  allowedVolumeTypes:
    - configMap
    - secret
    - projected
    - emptyDir
    - persistentVolumeClaim
  exceptions:
    needOwner: true
    needExpiryDate: true
    requireDedicatedNodePool: true
~~~

For real deployments, translate these rules into your target engine's versioned schema, testing **initContainers**, ephemeral containers, CSI volumes, and scoped exceptions. Standard Pod Security profiles do not mandate **readOnlyRootFilesystem**; if your organization requires it, add a dedicated admission policy.

## 10. Kubernetes Mount Mechanics Requiring Attention

### 10.1. `readOnlyRootFilesystem`, Read-Only Volumes, and File Permissions

These three controls operate independently:

1. **securityContext.readOnlyRootFilesystem: true** restricts writes to the container image's root filesystem.
2. **volumeMounts[].readOnly: true** mounts that specific volume into the container read-only.
3. UNIX permissions, `fsGroup`, SELinux, and CSI drivers govern access inside the volume according to backend mechanics.

**Do not treat `readOnlyRootFilesystem` as proof that PVCs are read-only.** A container with a read-only rootfs can still write to a PVC or `emptyDir` mounted `rw`. For read-only data, set `readOnly` on the `volumeMount` itself, verify node/storage permissions, and test writes as the real user.

### 10.2. `mountPropagation`

Kubernetes supports **mountPropagation** values **None** (default), **HostToContainer**, and **Bidirectional** where supported by the runtime. **Bidirectional** allows mounts created inside the container to propagate back to the host; on many platforms it requires privileged containers and suits only specialized mount-management agents.

For ordinary applications, keep the default propagation. If a CSI/node agent truly needs propagation, isolate its namespace, workload, and node pool under a reviewed exception.

### 10.3. `subPath` and Nested Paths

**subPath** mounts a specific subdirectory or file from a volume; it helps organize layouts, yet increases path, permission, and lifecycle complexity. Never construct mount paths from untrusted input; keep kubelet/runtime patched against symlink and `subPath` vulnerabilities. ConfigMaps/Secrets mounted via **subPath** do not receive automatic updates like standard projected volumes. Test exact behavior on your Kubernetes version.

### 10.4. CSI and Storage Access Controls

A PersistentVolumeClaim (PVC) can point to shared backends with differing access modes. **ReadWriteOnce**, **ReadOnlyMany**, and **ReadWriteMany** describe backend attach/mount capabilities; they do not replace file permissions/ACLs inside the volume or **volumeMount.readOnly**. Review StorageClasses, CSI drivers, encryption, and access controls together with the app.

## 11. Troubleshooting When Devices or Mounts Fail

| Symptom | Possible causes | Safe diagnostic path |
| --- | --- | --- |
| **permission denied** on **/dev/...** | Device cgroup, UID/GID, SELinux/AppArmor, driver | Check node, device mapping, identity, runtime/driver logs |
| **operation not permitted** on mount | Missing capability, seccomp/LSM block, mount namespace | Identify syscall and cause; never enable `privileged` blindly |
| **read-only file system** | Rootfs or volume mount is read-only | Inspect **docker inspect Mounts/ReadonlyRootfs** or Pod spec |
| **file not found** on bind mount | Wrong source path, mount shadowing path, wrong node | Verify actual source and container target |
| Docker **-v** creates odd directories | Missing source auto-created as a directory | Prefer **--mount**; validate source before running |
| Pod Pending requesting a device | Plugin not advertising extended resource, node out of devices | **kubectl describe node/pod**; do not switch to `hostPath` arbitrarily |
| Pod rejected by admission for `hostPath` | Namespace enforces Pod Security Baseline/Restricted | Redesign volume or file reviewed exception; never disable cluster policy |
| Pod runs yet app fails writing **/tmp** | Read-only rootfs without a scratch volume | Add bounded `emptyDir`/`tmpfs` at exact path |
| Secret read errors after enabling non-root | File mode/ownership, `fsGroup`, or CSI/secret projection | Inspect UID/GID and least-privilege permissions |
| Works only with **--privileged** | Exact permissions unidentified or special driver requirement | Isolate driver, capabilities, seccomp, device mapping, and review exception |

When debugging, prioritize **inspect**, runtime logs, and node tests. Never log tokens, Secret contents, or sensitive host-mount data in support logs.

## 12. Auditing and Detecting Over-Privileged Access

Runtime security design requires both pre-deploy configuration checks and live monitoring.

### Pre-Deploy Configuration Checks

- For Docker, check **HostConfig.Privileged**, **HostConfig.Devices**, **HostConfig.DeviceCgroupRules**, **CapAdd**, **ReadonlyRootfs**, **SecurityOpt**, and **Mounts** via **docker inspect**.
- For Kubernetes, check Pod specs, namespace Pod Security labels, `hostPath`/`volumeMounts`, seccomp/capabilities, ServiceAccounts, and extended device resource requests.
- At CI/policy gates, reject mounting **/**, container runtime sockets, dangerous devices, or **mountPropagation: Bidirectional** absent approved exceptions.
- Bind exceptions to an owner, ticket, node pool, exact device/path list, expiration date, and monitoring requirements.

### Runtime Monitoring

Signals to watch:

- A container abruptly accesses devices unused in its baseline.
- Suspicious **mount**, **umount2**, **mknod** syscalls, or unusual `ioctl` activity (depending on workload and sensor coverage).
- Connections to **docker.sock**, containerd sockets, or new container creation spawned from application processes.
- Writes to paths expected to remain read-only, attempts to read host paths, or opening sensitive credential files.
- Pods created with **privileged**, **hostPath**, new capabilities, or unexpected device resources.

Use Kubernetes audit logs, runtime security tools (e.g., Falco/eBPF agents if deployed), LSM audits, and container runtime logs. Tune rules to avoid false positives from legitimate system agents, GPU drivers, and platform components.

## 13. Incident Response for Mount or Device Misuse

**Scenario:** A file-upload container is exploited; its Pod spec includes an unnecessary writable `hostPath` pointing to another data directory.

1. **Scope:** Capture Pod/container IDs, image digest, node, user, device mappings, mounts, capabilities, ServiceAccount, and change timestamps.
2. **Contain:** Block new Pods with that config via admission; restrict traffic and access to affected storage. Preserve forensics before deleting containers/volumes if evidence is needed.
3. **Assess impact:** Determine which host/PVC files were read/modified, which secrets may be exposed, and whether runtime sockets were reached; inspect neighboring nodes if privileges expanded.
4. **Revoke access:** Remove unneeded `hostPath` or `--device`, rotate exposed secrets/tokens, audit registry/CI permissions, and tighten ServiceAccount RBAC.
5. **Recover:** Rebuild and verify patched images if needed; redeploy Pods with read-only rootfs and strictly required volumes/devices; roll out gradually while monitoring health.
6. **Verify:** Re-run positive/negative tests, admission tests, and runtime checks confirming the old exposure is gone.
7. **Prevent recurrence:** Standardize policies per namespace, node pool, and device-allocation mechanism; alert on exceptions.

Never delete an old Pod and declare everything safe: if `hostPath` allowed host writes or attackers reached a container runtime socket, node integrity, credentials, and co-located workloads may require full reassessment.

## 14. Comprehensive Scenario Exercise

**Context:** A team runs three services:

- **api-service** only reads config and writes temporary files.
- **media-worker** needs access to a managed GPU on the node.
- **node-monitor** needs node metrics without controlling the Docker daemon.

Developers currently plan to run all three with **--privileged**, mounting **/dev** and **/var/run/docker.sock** for convenience.

**Proposed alternative configurations:**

1. For **api-service**, apply read-only rootfs, read-only ConfigMap/bind mount, `emptyDir`/`tmpfs`, non-root, `no-new-privileges`, and dropped capabilities.
2. For **media-worker**, allocate the device via device plugin, extended resource limits, and minimal driver permissions; approve exceptions only with verified measurements.
3. For **node-monitor**, replace the full socket with a read-scoped collector/API/proxy or managed metrics endpoint.
4. Specify which paths/devices must be banned or require approval under Kubernetes policies.
5. Define at least one positive test and one negative test per service.
6. Describe how to collect **docker inspect**, Pod spec, audit, and runtime event evidence if misuse is suspected.

### Acceptance Matrix

| Category | Acceptance evidence |
| --- | --- |
| Device scope | No `privileged`, no full `/dev` mount; devices explicitly named or allocated via plugin |
| Host data scope | Exact narrow bind paths, read-only when writes unneeded; no Docker socket mounts |
| Writable paths | Read-only rootfs; temp/PVC write areas have clear owners, quotas, and permissions |
| Identity and syscalls | Non-root, dropped capabilities, `no-new-privileges`, matching seccomp/LSM |
| Runtime verification | `inspect`/`mountinfo` plus passing write/access tests aligned with policy |
| Kubernetes policy | `hostPath` and `privileged` denied unless covered by reviewed exceptions |
| Incident readiness | Configuration provenance, monitoring, and host isolation/revocation plans |

## 15. Pre-Production Configuration Checklist

### Devices

- [ ] Workload genuinely needs the host device, with documented function and owner.
- [ ] **--privileged** is not used outside narrow, reviewed exceptions.
- [ ] Full **/dev**, **/proc**, **/sys**, or host root are never mounted.
- [ ] When using **--device**, only verified paths and **r/w/m** permissions are granted.
- [ ] On Kubernetes, device plugins with resource limits and node pools are preferred.
- [ ] Broad major/minor wildcards are avoided when exact devices can be managed.

### Mounts

- [ ] Container runtime sockets and unnecessary host secret directories are not mounted.
- [ ] Bind/volume/`tmpfs` chosen appropriately for data lifecycle.
- [ ] **--mount type=bind** is used with verified existing sources and proper ownership.
- [ ] Bind/ConfigMap/Secret volumes are read-only whenever writes aren't needed; file modes checked.
- [ ] Root filesystem is read-only; only approved temp/data write paths are exposed.
- [ ] Mount propagation stays default private/`None` unless genuinely required and reviewed.
- [ ] SELinux/AppArmor/permissions checked; confinement never disabled as a quick fix.

### Policy and Verification

- [ ] Pod Security and admission policies block `privileged`/`hostPath` outside exceptions.
- [ ] Non-root, **allowPrivilegeEscalation=false**, dropped capabilities, and seccomp `RuntimeDefault` verified.
- [ ] Negative tests executed: writes to read-only mounts blocked; ungranted devices absent/unusable.
- [ ] Live config inspected via **docker inspect**, Pod specs, and `mountinfo`.
- [ ] Logs/metrics capture anomalous mounts, device accesses, and privilege changes.
- [ ] Any required exception documents rationale, approver, scope, and review date.

## 16. Self-Check Questions and Key Takeaways

**Question 1.** Why does **--read-only** on a container not make data in a **rw** bind mount read-only?

*Hint:* The root filesystem and volume/bind mounts have independent write controls.

**Question 2.** What is the difference between **--device /dev/foo:/dev/foo:r** and **--mount type=bind,...,readonly**?

*Hint:* One governs device cgroups and device nodes; the other governs filesystem paths and mounts.

**Question 3.** Why does **--privileged** drastically increase risk when an app only needs a GPU?

*Hint:* It opens wide kernel, device, and LSM privileges unrelated to the requested hardware.

**Question 4.** Why does `hostPath` with **readOnly: true** still carry risks?

*Hint:* Sensitive data can still be read, and the Pod stays tied to actual node paths.

**Question 5.** Which fields in **docker inspect** confirm Lab A's configuration?

*Hint:* **Privileged**, **ReadonlyRootfs**, **Devices**, **CapDrop**, **Mounts**, and bind target permissions.

**Question 6.** When a Pod requesting **example.com/accelerator: 1** stays Pending, what is the first diagnostic step?

*Hint:* Check the device plugin and node allocatable resources rather than enabling `privileged`.

**Question 7.** Why can mounting **docker.sock** be far more dangerous than a read-only config file?

*Hint:* A socket can control the daemon to spawn new containers/mounts rather than merely reading file bytes.

**Key takeaways:**

- **Constrain devices via device cgroup permissions and explicit device mapping; constrain data via mount scope and read-only modes.** Verify both alongside UID/GID, capabilities, seccomp, and LSMs.
- **Never use `--privileged` or broad `hostPath`s** when you can grant one device, one narrow directory, or a runtime-managed volume.
- **A read-only rootfs does not make all mounts read-only**; declare explicit permissions on every bind/volume.
- In Kubernetes, **device plugins + Pod Security/admission + workload identity** are far safer than letting Pods touch the node directly.
- Verify using declared config, live runtime state, and negative tests; monitor incidents to revoke risky exceptions promptly.
