# ReadOnlyRootFilesystem, allowPrivilegeEscalation, and Linux Capabilities

## 1. The Real-World Problem: A Container Works, but Holds Excessive Privileges

A web application runs in a `Deployment` serving HTTP on port 8080. To "quickly fix" a startup issue, the development team runs the container as root, enables `privileged: true`, and leaves the container filesystem writable by default. The app works, yet if a remote code execution vulnerability is exploited, the compromised process can modify files in the container's filesystem layer, leverage pre-granted Linux capabilities, and seek privilege escalation paths.

Three Kubernetes settings help mitigate these risks:

- `readOnlyRootFilesystem: true`: mounts the **container's root filesystem read-only**.
- `allowPrivilegeEscalation: false`: instructs the Linux runtime to prevent processes from gaining more privileges across `exec`, typically via the kernel `no_new_privs` flag.
- `capabilities: {drop: ["ALL"]}`: drops default Linux capabilities from the container; `add` back only minimal capabilities if genuinely required by the app.

**These three mechanisms are not equivalent, do not replace one another, and do not form an absolute security boundary.** A non-root container can still expose any data its UID is permitted to read, call APIs using a mounted token, send network traffic, or trigger application faults. A container with a read-only root filesystem can still write to separately mounted volumes if permissions allow.

This lesson belongs to the **Workload Security** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It focuses on applying security settings to Pods/Deployments, verifying runtime behavior, and integrating ServiceAccounts, RBAC, networking, storage, scheduling, and safe desired-state workload operations.

### Learning Objectives

After completing this lesson, you will be able to:

1. Explain precisely what `readOnlyRootFilesystem` protects and what **remains writable**.
2. Describe the role of `allowPrivilegeEscalation: false` and the boundaries of Linux `no_new_privs`.
3. Distinguish **root UID**, `privileged`, and **Linux capabilities**, avoiding conflating the three.
4. Use `capabilities.drop: ["ALL"]` and add only justified capabilities such as `NET_BIND_SERVICE`.
5. Place fields accurately across `containers[].securityContext`, `initContainers[].securityContext`, and `Pod.spec.securityContext`.
6. Explain relationships with Pod Security Standards **Baseline/Restricted**, `runAsNonRoot`, and `seccompProfile: RuntimeDefault`.
7. Fix applications needing to write to `/tmp`, caches, or PID files using narrowly scoped writable volumes **without** disabling hardening controls.
8. Verify a non-root HTTP Deployment on port 8080 with a read-only root filesystem, no privilege escalation, and no capabilities.
9. Distinguish failures caused by Pod Security admission, read-only filesystems, Linux permissions, missing capabilities, seccomp, or app configuration.
10. Design safe rollout, control-vs-test verification, auditing, rollback, and cleanup workflows.

> **Practice Scope:** Create resources only in the dedicated **`workload-security-lab`** namespace. Never create `privileged`, `hostNetwork`, or `hostPath` Pods to test "escalation," never run exploits, never request root on nodes, and never alter admission policies or Pod Security labels on shared namespaces. Insecure examples in the theory sections **must not be applied to a cluster**.

## 2. Three Distinct Protection Layers in a Pod

### 2.1. Comparison Table

| Mechanism | Primary Restriction | Does Not Guarantee |
| --- | --- | --- |
| `readOnlyRootFilesystem: true` | Blocks modifications to the **container root filesystem** | Does not block writes to **writable mounted `emptyDir` or PVCs** when UID/GID permits; ConfigMap/Secret volumes are normally read-only regardless; does not restrict networking |
| `allowPrivilegeEscalation: false` | Prevents gaining additional privileges via privileged executables/setuid/file capabilities on Linux via `no_new_privs` | Does not strip existing privileges; does not turn a root process into non-root |
| `capabilities.drop: ["ALL"]` | Drops Linux capabilities the runtime would grant the container | Does not change UID/GID, make the filesystem read-only, or block token/API usage |
| `runAsNonRoot: true` | Requires processes not run with root UID | Does not drop capabilities or disable all access |
| `runAsUser: 10001` | Sets a specific UID inside the container | Does not ensure the UID can read/write mounts or image files |
| `privileged: false` | Disables privileged container mode | Does not guarantee other capabilities are dropped |
| `seccompProfile: RuntimeDefault` | Applies the container runtime's default seccomp profile | Does not replace RBAC, Linux capabilities, or file permissions |
| `automountServiceAccountToken: false` | Omits automatic mounting of the standard API token | Does not alter granted RBAC permissions or remove other credentials |
| NetworkPolicy / RBAC | Restricts Pod traffic / Kubernetes API permissions | Does not directly alter Linux security context |

These layers operate on **different attack surfaces**. Good design combines them under least privilege, followed by functional testing to confirm the app still works.

### 2.2. Defense-in-Depth Diagram

```mermaid
flowchart TB
    APP["Application process in container"] --> UID["Non-root UID/GID"]
    APP --> NNP["NoNewPrivs: cannot escalate privileges"]
    APP --> CAPS["Drop ALL Linux capabilities"]
    APP --> FS["Read-only container rootfs"]
    FS --> VOL["Intentional writable volume: /tmp"]
    APP --> SECCOMP["Seccomp RuntimeDefault"]
    APP --> TOKEN["Do not mount API token if unneeded"]
    APP --> NET["NetworkPolicy / app auth"]
    POLICY["Admission + Pod Security"] -. "validates spec" .-> APP
```

**Design question:** For every existing privilege, ask what the application **actually needs to do its job**. An HTTP server typically does not need `CAP_SYS_ADMIN`, root, or write access to `/etc`. If an app creates temporary files, it needs a writable directory—and that directory should be provisioned explicitly.

## 3. `readOnlyRootFilesystem`: What Is a Read-Only Root Filesystem?

### 3.1. The Root Filesystem Belongs to the Container, Not the Whole Pod

A container image consists of filesystem layers. Normally, the runtime adds a writable layer so processes can create or modify files inside the root filesystem according to Linux permissions. With:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

the container's root filesystem is mounted read-only. Writing to any path on the rootfs (without an overriding volume mount) typically fails with `Read-only file system`, whether the process is root or non-root.

**This is a per-container property**, not a single setting under `Pod.spec.securityContext`. If a Pod contains an app container, sidecars, and init containers, evaluate each container individually.

### 3.2. Which Paths Typically Live on the Rootfs?

Examples of paths apps commonly try to write:

| Path / Behavior | Common Cause | What Happens with RO Rootfs? |
| --- | --- | --- |
| `/tmp/app.tmp` | Temporary files, uploads, unzip | Fails to write unless `/tmp` has a volume mount |
| `/var/log/app.log` | File-based logging | Cannot create/modify file without writable mount |
| `/var/cache/nginx` | HTTP proxy cache, nginx temp files | Startup or requests may fail |
| `/run/app.pid` or `/var/run` | PID files, Unix sockets | May fail if directory is on rootfs |
| `/etc/app/config.yml` | Self-modifying config at boot | Fails to write; separate config from data |
| `/usr/local/lib/...` | Runtime installer/package updates | Fails to write; bake packages into image at build |
| `/home/app/.cache` | Library or SDK caches | Fails to write without writable mount |
| `/opt/app/uploads` | Uploads/business data | Requires proper volume and retention strategy |

Never conclude "the app needs to run privileged" just because logs show `EROFS` or `Permission denied`. First distinguish an **RO filesystem** from a **UID/GID lacking write permission**.

### 3.3. Read-Only Rootfs Does **Not** Make Every Filesystem in the Pod Read-Only

Kubernetes mounts volumes independently of the root filesystem. Example:

```yaml
# Container spec excerpt
volumeMounts:
  - name: tmp
    mountPath: /tmp
  - name: data
    mountPath: /data
  - name: config
    mountPath: /etc/app/config
    readOnly: true
```

If `tmp` is a writable `emptyDir` and `data` is a writable PVC, the process can still write to them subject to filesystem permissions, even with `readOnlyRootFilesystem: true`.

**Do not confuse**:

- `readOnlyRootFilesystem: true`: belongs to container `securityContext`.
- `volumeMounts[].readOnly: true`: applies to **a specific volume mount**.
- `PersistentVolumeClaim.accessModes` such as `ReadWriteOnce`: describes how a volume can be mounted across nodes/topology, not a read-only mount flag.
- `imagePullPolicy`: controls image pulling, unrelated to rootfs write permissions.

### 3.4. Match Volume Types to Data Lifecycle

| Need | Suitable Option | Caution |
| --- | --- | --- |
| Disposable temp files, cache | Bounded `emptyDir` | Deleted when Pod terminates; consumes ephemeral storage budget |
| Temp files avoiding node disk | `emptyDir.medium: Memory` | Backed by tmpfs; counts against memory, requires `sizeLimit` and memory limits |
| Data surviving Pod recreation | PVC/PV | Requires reclaim policy, backups, access modes, node/zone topology |
| Non-sensitive app config | Read-only ConfigMap mount | Never use ConfigMaps as runtime write storage |
| Secrets | Secret mount / secret manager | Minimize exposure; never copy Secrets into writable rootfs |
| Logs | stdout/stderr | Runtime/collector gathers logs; avoid self-managed log files |

The goal is to **open only the specific mount paths requiring writes**, not to disable `readOnlyRootFilesystem` for the entire container.

### 3.5. Volume Write Access Still Depends on UID/GID

A read-write `emptyDir` does not automatically mean user `10001` can create files there. Directory ownership/mode, `fsGroup`, Pod `securityContext`, volume plugin, and platform policy all play a role.

Pod excerpt:

```yaml
# Pod.spec excerpt
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: 16Mi
```

`fsGroup` can assign the group on supported volumes per kubelet/plugin policy. Never assume `fsGroup` behaves identically across all CSI/PVCs; inspect actual mount ownership. **Never use a privileged `initContainer` to run `chmod 777` across paths** just to avoid understanding UID/GID.

### 3.6. What RO Rootfs Does **Not** Solve

- Data on a writable PVC mount can still be modified or deleted by a process with permission.
- Secrets remain readable if mounts or environment variables expose them.
- Mounted API tokens can still be used per RBAC grants.
- Network egress remains open unless restricted by policy or firewalls.
- Kernel or runtime vulnerabilities are not eliminated.
- Privileged processes, `hostPath` mounts, or device access still carry their own risks.
- Read-only rootfs does not replace image signing, SBOMs, or vulnerability scanning.

## 4. `allowPrivilegeEscalation: false` and Linux `no_new_privs`

### 4.1. Meaning on Linux

Example:

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

On Linux, this tells the runtime to block container processes from **gaining additional privileges when executing a binary** via the kernel's `no_new_privs` mechanism.

The classic Linux example is an executable carrying a `setuid` bit or file capabilities. If a non-root process runs a binary whose metadata would normally elevate privileges, `no_new_privs` prevents that privilege gain under kernel rules.

You do not need to create `setuid` binaries or run exploits on a cluster to understand this. Simply understand how a process can acquire extra privileges upon `exec`, and why blocking escalation reduces that attack path.

### 4.2. `no_new_privs` Does Not Mean "Zero Privileges"

If a process already runs as UID 0 or already holds runtime-granted capabilities, `allowPrivilegeEscalation: false` **does not remove existing privileges**. It does not:

- Change root UID to UID 10001.
- Revoke read access to mounted Secrets or ConfigMaps.
- Drop Linux capabilities already granted to the container.
- Block network connections or Kubernetes API calls.
- Turn a privileged container into a safe sandbox.
- Patch CVEs in the image, kernel, or runtime.

Therefore, pair it with `runAsNonRoot`, `capabilities.drop`, `seccomp`, and restricted mounts/tokens.

### 4.3. Interaction with `privileged` and `CAP_SYS_ADMIN`

Under Kubernetes semantics, `allowPrivilegeEscalation` **is effectively always true** when a container runs with `privileged: true` or holds `CAP_SYS_ADMIN`. These settings conflict with preventing privilege escalation.

**Anti-pattern to recognize, never apply:**

```yaml
# Read-only example: do not deploy
securityContext:
  privileged: true
  allowPrivilegeEscalation: false
  capabilities:
    add: ["SYS_ADMIN"]
```

Do not assume `allowPrivilegeEscalation: false` provides real protection here. `privileged` and `SYS_ADMIN` carry vast authority; Pod Security Admission will reject this configuration.

### 4.4. Observing `NoNewPrivs` Safely

On Linux, `/proc/self/status` typically contains a `NoNewPrivs` field:

```text
NoNewPrivs:   1
```

You can inspect it inside a lab Pod using `kubectl exec` and `grep`. A value of `1` is **one runtime configuration indicator**; it does not prove every kernel, admission, RBAC, or network boundary is secure.

If the runtime/OS restricts reading `/proc` or uses different field names, rely on the Pod spec, admission output, and runtime documentation. Never run setuid binaries or kernel probes to verify it.

### 4.5. Windows Containers Differ from Linux

`allowPrivilegeEscalation` and Linux capabilities are **Linux-specific** concepts. Windows containers use a distinct token/privilege model and Windows-specific security options. Never copy Linux settings like `runAsUser: 10001`, `capabilities.drop`, or `seccompProfile` blindly onto Windows workloads.

When a manifest sets `spec.os.name: windows` or targets Windows nodes, verify Pod Security Standards and schema compatibility for your Kubernetes version; never mistake an ignored Linux field for enforced protection.

## 5. Linux Capabilities: Root Is No Longer a Single Switch

### 5.1. What Are Capabilities For?

Linux breaks traditional root powers into granular **capabilities**. Instead of "all root privileges or none," a process holds specific capability sets. Container runtimes may grant a default set of capabilities unless dropped.

Examples:

| Capability (omit `CAP_` prefix in YAML) | Typical Ability | Why Review |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Bind to "privileged" Internet ports per Linux config | Web apps should prefer high port 8080 when possible |
| `NET_RAW` | Raw/packet sockets | Rarely needed for web apps; enables sensitive network techniques |
| `NET_ADMIN` | Modify network configs, routes/firewalls per namespace | High risk; never grant to fix DNS errors |
| `SYS_ADMIN` | Very broad administrative operations | Extremely sensitive; avoid granting to apps |
| `SYS_PTRACE` | Trace/debug other processes per kernel rules | Increases memory inspection risk |
| `DAC_OVERRIDE` | Bypass some DAC file permission checks | Undermines filesystem permissions |
| `SETUID` / `SETGID` | Manipulate UID/GID per kernel rules | Unneeded for most HTTP services |
| `CHOWN` | Change file ownership per kernel rules | Should not be granted just to fix random app ownership |
| `MKNOD` | Create device special files per kernel rules | Unneeded for most workloads |
| `KILL` | Signal processes bypassing normal permission checks | Restrict unless genuinely needed |

Names in Kubernetes `securityContext.capabilities` **omit the `CAP_` prefix**: write `NET_BIND_SERVICE`, not `CAP_NET_BIND_SERVICE`. Kernel documentation or `/proc` output may display the `CAP_NET_BIND_SERVICE` form.

### 5.2. Linux Capability Sets

When reading kernel or process status, you may encounter:

- **Permitted:** superset of capabilities the process can enable as effective under kernel rules.
- **Effective:** capabilities currently active for kernel permission checks.
- **Inheritable:** capabilities preserved across `exec` under specific rules.
- **Bounding:** upper ceiling on capabilities acquirable via `exec`.
- **Ambient:** mechanism preserving certain capabilities across ordinary binary execution under Linux rules.

In `/proc/self/status`, corresponding hex bitmasks appear as `CapPrm`, `CapEff`, `CapBnd`, `CapInh`, and `CapAmb`. Reading hex bitmasks **does not alone prove** an app is fully hardened; interpret them against runtime and kernel rules.

### 5.3. Dropping All Capabilities in a Container

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

This is an appropriate baseline for web apps, APIs, queue consumers, and batch jobs that do not perform special kernel operations.

**Do not confuse `drop: ["ALL"]` with `privileged: false`.** `privileged: false` does not prevent the runtime from granting default capabilities; `drop ALL` explicitly requests dropping them.

### 5.4. Add Back Only When Confirmed Necessary

If a process truly must bind a low port (below the network namespace's `net.ipv4.ip_unprivileged_port_start` threshold), you might need:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

However:

- Some runtimes, nodes, or network namespaces configure `net.ipv4.ip_unprivileged_port_start` below the traditional **1024** default, allowing non-root binding on port 80 without capabilities.
- Prefer listening on **8080** and using `Service.port: 80` → `targetPort: 8080`. Kubernetes Services decouple external and container ports.
- If `NET_BIND_SERVICE` is genuinely needed, validate it via functional testing and security review.
- Never add `SYS_ADMIN`, `NET_ADMIN`, or `DAC_OVERRIDE` by "trial and error until errors stop."

**Pod Security Restricted** on Linux requires `drop: ["ALL"]` and permits only select exceptions such as `NET_BIND_SERVICE`; arbitrary dangerous capabilities are rejected.

### 5.5. Capabilities Do Not Replace Rootfs or UID Restrictions

A UID 10001 process with `NET_BIND_SERVICE` remains non-root; a UID 0 process with `drop ALL` can still exercise UID 0 DAC file access in certain scenarios despite lacking capabilities. File permissions, namespaces, kernel syscalls, and capability checks operate independently.

Never conclude "we dropped ALL so root is safe" or "we set `runAsNonRoot` so we don't need `drop ALL`." Enable both unless an approved exception dictates otherwise.

## 6. Which Fields Go on the Pod vs. the Container?

### 6.1. Correct YAML Structure

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-example
  namespace: workload-security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: python:3.12-alpine
      command: ["python", "-B", "-m", "http.server", "8080"]
      securityContext:
        privileged: false
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

This structural example illustrates field placement; the full lab later includes volumes, readiness probes, and resources.

- Pod `spec.securityContext` sets defaults usable by containers such as UID/GID, `fsGroup`, and `seccompProfile`.
- `spec.containers[].securityContext` sets `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, `capabilities`, and `privileged`.
- Container-level settings **override** Pod-level settings when supported at both scopes.
- The three core hardening fields **have no equivalent at `Pod.spec.securityContext`** to apply Pod-wide.

### 6.2. Sidecars, Init Containers, and Ephemeral Containers

A Pod can contain:

- `containers[]`: main app and regular sidecars.
- `initContainers[]`: initialization containers, including sidecar-style init containers where supported.
- `ephemeralContainers[]`: debug containers attached via the dedicated API when permitted.

Do not inspect only the `app` container while overlooking an `initContainer` running as root, holding dangerous capabilities, or having a writable rootfs. Under Kubernetes Pod Security Standards, validation applies across all relevant container slots, including init and ephemeral containers.

A privileged `initContainer` can alter volume ownership/permissions, creating unintended access for the app afterward. Never use this pattern in the lab just to run `chmod 777` on a directory.

### 6.3. Fields on Deployment/StatefulSet/Job Live in the Pod Template

For a Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example
  namespace: workload-security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: example
  template:
    metadata:
      labels:
        app: example
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: app
          image: python:3.12-alpine
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

Use this as a field placement reference. For controllers, modifying `spec.template.spec` triggers a **new Pod rollout**; never try to patch `securityContext` onto an already-created Pod like editing a ConfigMap.

### 6.4. Why Container-Level and Pod-Level Must Be Reviewed Together

For example, a Pod with `runAsNonRoot: true` where a container overrides `runAsUser: 0` will encounter validation or startup errors at admission/runtime. Similarly, Pod-level `RuntimeDefault` seccomp overridden by container-level `Unconfined` violates Restricted policy.

To verify the effective configuration, inspect the **Pod object persisted after admission**, not just Helm values or source manifests; admission webhooks can mutate or default fields. When conflicts arise, check Pod Events and organizational policies.

## 7. Pod Security Standards: Baseline vs. Restricted

### 7.1. Pod Security Standards Are Policy Specifications

Kubernetes defines three broad profiles:

- **Privileged:** virtually unrestricted Pod security fields under PSS.
- **Baseline:** blocks common privilege escalations, such as privileged containers and dangerous capabilities.
- **Restricted:** stricter, enforcing non-root, no privilege escalation, dropped capabilities, and safe seccomp on Linux.

Having Pod Security Standards documented **does not mean Pod Security Admission is actively enforcing them**. Inspect actual namespace policies and active admission controllers (PSA, Gatekeeper, Kyverno, etc.).

### 7.2. Key Linux Requirements in Restricted

Depending on Kubernetes and PSS version:

| Field / Capability | Baseline | Restricted on Linux |
| --- | --- | --- |
| `privileged: true` | Forbidden | Forbidden |
| `allowPrivilegeEscalation` | Not required to be `false` by Baseline alone | Required `false` on Linux per standard |
| `capabilities.drop` | Not required to drop `ALL` | Must include `ALL` |
| `capabilities.add` | Safe subset only per Baseline | Only `NET_BIND_SERVICE` if needed |
| `runAsNonRoot` / `runAsUser` | Not required non-root by Baseline | Non-root configuration required |
| `seccompProfile` | Explicit `Unconfined` forbidden per conditions | `RuntimeDefault` or valid `Localhost` required |
| Host namespaces, `hostPath`, host ports | Heavily restricted | Stricter or matching restrictions |
| `readOnlyRootFilesystem` | **Not a default requirement** | **Also not required by PSS Restricted** |

**Frequently misunderstood detail:** `readOnlyRootFilesystem: true` is great hardening, yet **is not one of the default mandatory conditions of Pod Security Restricted**. If your organization mandates RO rootfs, it comes from an additional Kyverno/Gatekeeper/admission policy or internal security baseline.

### 7.3. PSA enforce, warn, and audit Differ

Namespaces can carry Pod Security Admission configuration labels:

```yaml
# Illustrative metadata for reading ONLY; DO NOT apply to shared namespaces
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

- `enforce`: rejects non-compliant Pods at admission.
- `warn`: returns client warnings on Pod creation without blocking.
- `audit`: records audit annotations on violating requests per configuration.
- `*-version`: pins the standard version or selects `latest`.

**Never enable `enforce: restricted` on a production namespace** yourself; it can block rollouts or new Jobs for existing workloads. In the lab, only inspect existing labels/admission rather than altering shared cluster policies.

### 7.4. A Pod Accepted by PSA Is Not Automatically "Secure"

PSA validates Pod specs against the configured standard; it does not scan images for CVEs, validate app auth logic, verify proper Secret usage, secure every network path, or detect application RCE.

A Restricted-compliant Pod should still have:

- Updated images pinned by digest in production.
- RO rootfs if supported by the app.
- Unmounted API tokens if unneeded.
- Least-privilege RBAC and governed Pod/Namespace labels.
- NetworkPolicy and application auth/TLS.
- Appropriate resource requests/limits, probes, logging, and backups.

## 8. Designing a Sound Manifest for a Non-Root Web App

### 8.1. Secure Baseline Configuration

This demo uses **Python's standard library HTTP server** to avoid Nginx's need to write `/var/cache/nginx` or PID files. It listens on TCP **8080**, serves an `index.html` from a read-only ConfigMap, and needs no runtime filesystem writes.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: secure-http-content
  namespace: workload-security-lab
data:
  index.html: |
    HARDENED WEB OK
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-http
  namespace: workload-security-lab
  labels:
    app: secure-http
spec:
  replicas: 1
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: secure-http
  template:
    metadata:
      labels:
        app: secure-http
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: python:3.12-alpine
          command: ["python"]
          args:
            - "-B"
            - "-m"
            - "http.server"
            - "8080"
            - "--bind"
            - "0.0.0.0"
            - "--directory"
            - "/www"
          securityContext:
            privileged: false
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 3
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: content
              mountPath: /www
              readOnly: true
      volumes:
        - name: content
          configMap:
            name: secure-http-content
---
apiVersion: v1
kind: Service
metadata:
  name: secure-http
  namespace: workload-security-lab
spec:
  type: ClusterIP
  selector:
    app: secure-http
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Why is this configuration well-suited for the lab?**

1. `runAsUser: 10001` and `runAsNonRoot: true` avoid UID 0.
2. `readOnlyRootFilesystem: true` blocks writes to the rootfs.
3. `allowPrivilegeEscalation: false` prevents privilege gain via exec.
4. `capabilities.drop: ["ALL"]` removes unneeded capabilities.
5. `seccompProfile: RuntimeDefault` applies the runtime seccomp profile.
6. `automountServiceAccountToken: false` because the HTTP server does not call the Kubernetes API.
7. `python -B` prevents writing `__pycache__` bytecode files during imports.
8. `http.server` creates no PID or log files; logs go to stdout/stderr.
9. The ConfigMap is read-only; no `hostPath`, PVCs, or node privileges are used.
10. The app listens on 8080, while the Service accepts TCP 80 and forwards to 8080.
11. Readiness/liveness probes and requests/limits verify startup and operation.
12. No public Ingress, NodePort, or LoadBalancer is exposed; the Service is `ClusterIP` only.

### 8.2. This Is a Lab, Not a Production HTTP Server

`python -m http.server` is suitable for **static test content**, not as a production app server with full authentication, TLS, and hardening. In real systems, use maintained frameworks/servers with graceful shutdown, logging, config management, and validated security controls.

The `python:3.12-alpine` tag here is illustrative. In production, pin **immutable image digests**, scan for CVEs/SBOMs, pull from controlled registries, and verify image provenance. Never treat `imagePullPolicy: Always` as a substitute for image provenance.

### 8.3. Benefits of Application Port 8080

An app serving users over HTTP port 80 **does not have to** bind port 80 **inside the container**:

```yaml
# Service.spec and container port excerpt
spec:
  ports:
    - port: 80
      targetPort: 8080
```

Because the HTTP server listens on 8080, it avoids needing `NET_BIND_SERVICE` in most environments. Services, Gateways, or Ingresses handle routing from the frontend port to the backend port—reducing capability requirements rather than running as root.

## 9. Lab A — Preflight and Inspecting Current Security Context (Read-Only)

### 9.1. Practice Prerequisites

- An organization-approved **dev/lab cluster**; never switch to production if the lab lacks permissions.
- `kubectl` configured with a clearly verified context.
- Read access to namespaces and Pods/Deployments, or sample outputs supplied by the platform team.
- Python image pullable in Labs B/C; if public registries are blocked, use an **equivalent platform-approved image** and test first.
- The lab does not require changing admission, node runtimes, or installing privileged tools.

Commands below use **`kind-lab-k8s`** as an example context; **replace it with your verified context**.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get namespace workload-security-lab
```

The final command should return `NotFound` if the dedicated namespace does not exist yet. **If the namespace already exists, stop and inspect its owner and resources** instead of overwriting or deleting it.

### 9.2. Check Permissions and Admission Labels

```bash
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s \
  get namespace default --show-labels
kubectl --context=kind-lab-k8s \
  api-resources --namespaced=true
```

`get namespace default --show-labels` is **read-only** and does not imply the lab namespace uses the same admission mode. If the cluster runs PSA, Gatekeeper, or Kyverno, review actual policies; Lab B's server dry-run will catch policy violations.

### 9.3. Inspect a Pod You Are Authorized to Read

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pod POD_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deployment DEPLOYMENT_NAME -o yaml
```

Replace `APP_NAMESPACE`, `POD_NAME`, and `DEPLOYMENT_NAME` only with objects you are authorized to read, and **never read Secrets**. Look for:

- `Pod.spec.securityContext.runAsNonRoot`, `runAsUser`, `runAsGroup`, and `seccompProfile`.
- `Pod.spec.containers[].securityContext.readOnlyRootFilesystem`.
- `allowPrivilegeEscalation`.
- `capabilities.drop/add` and `privileged`.
- `initContainers[]` and sidecars, since a secure main container does not offset an over-privileged sidecar.
- `automountServiceAccountToken` and `volumes`/`volumeMounts`.

**An omitted field is not universally equivalent to `false` or `true`.** Know your cluster's runtime defaults and admission policies. In particular, `readOnlyRootFilesystem` generally defaults to `false` if omitted, while default capabilities depend on the runtime.

### 9.4. Observation Table

| Container | UID/GID | RO Rootfs? | Escalation? | Drop Capabilities? | Seccomp | Writable Mounts |
| --- | --- | --- | --- | --- | --- | --- |
| `app` | Per manifest/runtime | Yes/No | Yes/No | ALL/other | Profile | Verified paths |
| `sidecar` | ... | ... | ... | ... | ... | ... |
| `init` | ... | ... | ... | ... | ... | ... |

**Lab A is complete** when you identify the risks and scope of **each container**, rather than concluding "the Pod has `securityContext`, so it is safe."

## 10. Lab B — Deploy a Hardened HTTP Server and Run Positive/Negative Tests

### 10.1. Create a Dedicated Namespace

Before creating, confirm context and verify the namespace is unclaimed:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace workload-security-lab
kubectl --context=kind-lab-k8s create namespace workload-security-lab
kubectl --context=kind-lab-k8s -n workload-security-lab \
  auth can-i create configmaps
kubectl --context=kind-lab-k8s -n workload-security-lab \
  auth can-i create deployments.apps
kubectl --context=kind-lab-k8s -n workload-security-lab \
  auth can-i create services
```

If `get namespace` returns an existing object, **stop**. If you lack permissions to create a namespace, stick to the read-only exercises and never reuse a production namespace.

### 10.2. Save and Apply the Manifest

Save the full YAML from section **8.1** as `secure-http.yaml`. Validate first:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f secure-http.yaml
```

Server dry-run validates API schema and admission (where supported by admission plugins) **without launching containers**, so it does not prove the app can read the ConfigMap or serve HTTP.

Once server dry-run succeeds and permissions are verified, apply:

```bash
kubectl --context=kind-lab-k8s apply -f secure-http.yaml
kubectl --context=kind-lab-k8s -n workload-security-lab \
  rollout status deployment/secure-http --timeout=180s
kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deploy,pods,service -o wide
kubectl --context=kind-lab-k8s -n workload-security-lab \
  describe deployment secure-http
```

**Stop if the rollout fails.** Inspect Events, image pull status, scheduling, SecurityContext constraints, and startup logs; never add `privileged` or capabilities just to force startup.

### 10.3. Positive Test: Application Still Serves HTTP

Use Python already present **inside the container** to query loopback without launching another test Pod:

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- \
  python -B -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/", timeout=5).read().decode().strip())'
```

Expected output:

```text
HARDENED WEB OK
```

This proves the server returns static content over loopback **inside the current Pod**. It does not verify Service/Gateway routing or NetworkPolicy on its own; check readiness and Service endpoints to test the full network path.

### 10.4. Verify Non-Root Identity and Mount Metadata

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- id

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- \
  sh -c 'grep -E "^(NoNewPrivs|CapEff|CapPrm|CapBnd):" /proc/self/status'

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- \
  sh -c 'grep " / " /proc/self/mountinfo'
```

General expectations:

- UID/GID is `10001`, not `0`.
- `NoNewPrivs: 1` on Linux when `allowPrivilegeEscalation: false` is enforced.
- Effective/permitted/bounding capabilities of the lab process are dropped per spec; decode hex bitmasks properly before drawing conclusions.
- Root mount shows read-only mode per runtime; `mountinfo` lines can be long and vary between containerd, CRI-O, and OS.

**Do not treat a grep line as full security certification.** These observations corroborate the manifest and behavioral tests; never attempt privileged syscalls or exploits.

### 10.5. Negative Test: Cannot Write to Rootfs

Pick `/tmp`, which is normally world-writable inside Linux images, **with no writable volume mounted at `/tmp`** in Lab B's manifest.

Verify preconditions:

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- true

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- ls -ld /tmp
```

If `/tmp` does not exist or lacks write permissions under its mode/UID, it is **not** a valid place to distinguish an RO mount from Linux file permissions. Inspect `mountinfo` instead or use an approved image with a world-writable `/tmp`.

Attempt to create an isolated temporary file:

```bash
if kubectl --context=kind-lab-k8s -n workload-security-lab \
     exec deploy/secure-http -c web -- \
     sh -c 'touch /tmp/rootfs-probe-003'; then
  echo "UNEXPECTED: write succeeded; inspect mounts and securityContext"
else
  echo "Write denied candidate: check mountinfo + Pod health before PASS"
fi
```

Because the rootfs is read-only and `/tmp` has no mounted volume, `touch` is expected to fail (typically `Read-only file system`). **Entering the `else` branch alone is not a PASS**: a failing `kubectl exec` on a non-Running Pod also hits `else`. Combine the positive HTTP test, `exec -- true`, `/tmp` mode, and `mountinfo` to confirm the cause.

### 10.6. Inspect the Persisted securityContext After Admission

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deployment secure-http -o yaml

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get pods -l app=secure-http -o yaml
```

Compare fields in the **post-admission Pod spec** against the Deployment template. If an admission webhook mutated a field, consult organizational policy rather than patching the live Pod. New Pods created by the Deployment will inherit `securityContext` from the accepted template.

### 10.7. Criteria to Mark Lab B PASS

Mark the security verification as passed **within lab scope** only when:

1. The Pod is scheduled, container Ready, and HTTP loopback returns the expected body.
2. Process runs as UID/GID 10001 (non-root).
3. Pod/Container spec has `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, and `drop: ["ALL"]`.
4. `/tmp` is confirmed as a rootfs path without a separate writable volume; file creation fails due to the RO mount.
5. Runtime metadata (`NoNewPrivs`/capabilities) aligns where exposed by the OS.
6. No Kubernetes API token is auto-mounted per configuration.
7. No `privileged`, `SYS_ADMIN`, `hostPath`, or node policy edits were needed.
8. Zero impact outside the lab namespace.

If any criterion is unclear, record **INCONCLUSIVE** with the reason instead of claiming all protections worked.

## 11. Lab C — Keep Rootfs RO While Allowing Writes to `/tmp`

### 11.1. When an App Needs Temporary Files

Not every app runs without temporary files. Libraries handling uploads/zips, cryptography, or caching often need `/tmp`. Instead of setting `readOnlyRootFilesystem` to `false`, mount a **scoped volume** at `/tmp`.

Model:

```mermaid
flowchart LR
    APP["Process UID 10001"] --> ROOT["Container rootfs: read-only"]
    APP --> TMP["/tmp: writable emptyDir, 16Mi"]
    APP --> CONTENT["/www: read-only ConfigMap"]
    ROOT -. "no writes" .-> NO["/etc, /usr, /var on rootfs"]
```

### 11.2. Deployment Manifest with Writable `/tmp`

Save `secure-http-tmp.yaml`. It reuses the `secure-http-content` ConfigMap created in Lab B:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-http-tmp
  namespace: workload-security-lab
  labels:
    app: secure-http-tmp
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secure-http-tmp
  template:
    metadata:
      labels:
        app: secure-http-tmp
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: python:3.12-alpine
          command: ["python"]
          args:
            - "-B"
            - "-m"
            - "http.server"
            - "8080"
            - "--bind"
            - "0.0.0.0"
            - "--directory"
            - "/www"
          securityContext:
            privileged: false
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: content
              mountPath: /www
              readOnly: true
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: content
          configMap:
            name: secure-http-content
        - name: scratch
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
```

**Explanation:**

- `readOnlyRootFilesystem: true` **remains unchanged**.
- `/www` stays a read-only ConfigMap.
- `/tmp` becomes a RAM-backed `emptyDir` mount with a capacity limit.
- `fsGroup: 10001` assists group permissions when the volume plugin/kubelet handles ownership; verify at runtime.
- Neither a privileged `initContainer` nor `chmod 777` is used.
- `emptyDir` does not persist after the Pod exits; with `medium: Memory`, it consumes RAM, requiring proper memory limits and `sizeLimit`.

### 11.3. Apply and Verify Pod Readiness

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f secure-http-tmp.yaml
kubectl --context=kind-lab-k8s apply \
  -f secure-http-tmp.yaml

kubectl --context=kind-lab-k8s -n workload-security-lab \
  rollout status deployment/secure-http-tmp --timeout=180s

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deploy,pods -o wide
```

If the Pod does not become Ready, inspect Events and mount permissions rather than widening privileges. Storage drivers vary in `fsGroup` handling; `emptyDir` typically works smoothly in labs, yet still verify actual directory mode.

### 11.4. Positive Test: Writes Succeed in the Permitted Volume

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http-tmp -c web -- \
  sh -c 'id; ls -ld /tmp; touch /tmp/allowed-probe-003 && echo "TMP_WRITE_PASS"'

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http-tmp -c web -- \
  python -B -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/", timeout=5).read().decode().strip())'
```

Expected: `TMP_WRITE_PASS` and `HARDENED WEB OK`. If `touch` fails with `Permission denied` despite a writable volume, check `ls -ld /tmp`, UID/GID/`fsGroup`, and Pod Events—do not mistake it for a failure of `readOnlyRootFilesystem`.

### 11.5. Negative Test: Rootfs Did Not Become Globally Writable

Confirm `readOnlyRootFilesystem: true` remains in the Pod spec; inspect `/proc/self/mountinfo` for both the root mount and `/tmp` mount if allowed. You may attempt writing to **another path on the rootfs that the user would normally have permission to write** outside `/tmp` if the image provides one; never use a path UID 10001 lacks permission to write anyway to claim proof of RO.

Comparing the two manifests directly provides a clean check:

| Test | Lab B | Lab C |
| --- | --- | --- |
| Rootfs read-only? | Yes | Yes |
| Separate `emptyDir` mounted on `/tmp`? | No | Yes |
| `touch /tmp/...` | Expected blocked if `/tmp` is world-writable on RO rootfs | Expected to succeed with right mount/group permissions |
| HTTP server Ready? | Yes | Yes |
| Non-root UID, escalation false, drop ALL? | Yes | Yes |
| Kubernetes API token auto-mounted? | No | No |

**Key takeaway:** A needed writable subdirectory can be provided **without** removing RO rootfs protection for the whole container.

### 11.6. Limits of `emptyDir.medium: Memory`

When using tmpfs:

- Temp files consume memory; never permit unbounded writes.
- `sizeLimit` caps the volume, yet container memory limits, Pod scheduling, and usage monitoring remain essential.
- Deleting the Pod deletes `emptyDir` data.
- Never store raw Secrets or durable business data there unless explicitly permitted by threat model and policy.
- If the app writes large uploads or temp files, design dedicated storage paths and capacity rather than using the sample `16Mi`.

## 12. Anti-Patterns and Proper Fixes

### 12.1. "App can't write `/var/log`, enable root"

**Wrong:** setting `runAsUser: 0` or `privileged: true` to create log files.

**Better:** send application logs to `stdout/stderr`. If file logs are strictly required (rarely preferred), mount a dedicated volume with proper owner/mode, capacity limits, and log rotation instead of granting excessive kernel privileges.

### 12.2. "Nginx needs cache/temp/PID, turn off RO rootfs"

Before disabling `readOnlyRootFilesystem`, inspect Nginx/process logs:

- Is it trying to write `/var/cache/nginx`?
- Is it writing a PID file under `/run` or `/var/run`?
- Is a root-level entrypoint modifying `/etc/nginx/conf.d`?
- Can complete configs be baked into the image beforehand?
- Can temp/PID paths point to `/tmp` or a separate `emptyDir`?
- Can it run non-root listening on 8080 instead of 80?

Provision one or a few minimal writable volumes and re-test. Never mount `/etc` or all of `/var` writable indiscriminately, as that allows modifying configs, scripts, or sensitive files.

### 12.3. "App failed to bind port 80, add SYS_ADMIN"

**Wrong:** granting `SYS_ADMIN` or `privileged` just to open an HTTP port.

**Better:** configure the app to listen on **8080** and let the Service map `80 → 8080`. If binding a low port is mandatory and kernel policy blocks non-root, evaluate `NET_BIND_SERVICE` or an approved platform mechanism—never broad capabilities.

### 12.4. "App needs to chmod a volume, use a privileged initContainer"

**Wrong:** granting root/privileged and running `chmod -R 777` on volumes holding valuable data.

**Better:** establish proper UID/GID/ownership, `fsGroup` where supported, ownership during image/storage provisioning, or a minimally scoped init workflow reviewed by security.

Never assume `fsGroup` works identically across all CSI drivers; read volume driver documentation and Pod Events.

### 12.5. "With `allowPrivilegeEscalation: false`, we don't need to drop caps"

False, because the flag blocks **gaining privileges via exec**, not existing capabilities. A process with effective capabilities prior to exec can still invoke privileged syscalls. Dropping ALL and adding only what is needed remains a separate step.

### 12.6. "With drop ALL, leaving rootfs writable is fine"

Incorrect. RCE under the process UID can still tamper with app scripts, temporary files, or data if the filesystem is writable. RO rootfs reduces tampering inside the container filesystem, though it does not block writes to writable mounts or memory.

### 12.7. "Passing PSS Restricted means rootfs is definitely RO"

False: the **Restricted** standard enforces Linux capabilities, no privilege escalation, non-root, and seccomp, yet **does not mandate** `readOnlyRootFilesystem: true` by default. If your organization mandates RO rootfs, identify which supplemental admission policy enforces it.

### 12.8. "Dropping all Linux capabilities breaks every app"

Most web and worker apps run cleanly with `drop ALL` on high ports. Specialized workloads like network agents, storage drivers, or tools needing kernel-level operations may require specific capabilities, which should be handled as **reviewed exceptions**, not a reason to over-privilege standard apps.

## 13. Testing Admission Without Launching Privileged Containers

### 13.1. What Does Server Dry-Run Test?

`kubectl apply --dry-run=server -f ...` sends the request to the API server to test schema and admission where dry-run is supported. It **does not instantiate the Pod**, so it cannot prove runtime security behavior or app readiness.

Run it on the **hardened** manifests of Labs B/C before applying. If admission reports `violates PodSecurity "restricted"`, inspect the field name and all evaluated containers.

### 13.2. Reading an Anti-Pattern Excerpt — DO NOT APPLY

```yaml
# DO NOT APPLY: insecure configuration analysis snippet
securityContext:
  privileged: true
  readOnlyRootFilesystem: false
  allowPrivilegeEscalation: true
  capabilities:
    add:
      - SYS_ADMIN
      - NET_ADMIN
```

Red flags:

- `privileged: true` breaks normal container isolation boundaries.
- `readOnlyRootFilesystem: false` leaves the rootfs writable.
- `allowPrivilegeEscalation: true` leaves runtime escalation paths open.
- `SYS_ADMIN`/`NET_ADMIN` are overly broad and inappropriate for web apps.
- Missing `drop ALL`.

Never deploy this Pod "just to see if PSA blocks it," because if admission is not enforcing, you end up running a genuinely privileged container. Rely on YAML review, project policies, and **compliant manifests** to verify admission.

### 13.3. Why Passing Admission Is Not Enough

Possible gaps:

- The namespace uses `warn`/`audit` rather than `enforce`.
- Admission does not check `readOnlyRootFilesystem` because PSS Restricted does not mandate it.
- Kubernetes runtime/config does not support a given OS-specific field.
- The image cannot run non-root despite the API server accepting the YAML.
- The app needs a writable path and fails with `EROFS` after startup.
- Sidecars or init containers are inconsistently configured.
- The Pod passes security profiles while NetworkPolicy or RBAC remains overly permissive.

**Separate three verification loops:** static schema/admission → runtime behavior → application functionality.

## 14. Diagnosing securityContext Issues by Symptom

### 14.1. Safe Observation Commands

```bash
kubectl config current-context

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deployment secure-http -o yaml

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get pods -l app=secure-http -o wide

kubectl --context=kind-lab-k8s -n workload-security-lab \
  describe deployment secure-http

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context=kind-lab-k8s -n workload-security-lab \
  logs deployment/secure-http -c web
```

Avoid running `kubectl exec` as root or launching privileged debug containers in production; start with logs, Events, and Pod specs. If read access is restricted on a cluster, escalate to the platform owner rather than requesting elevated privileges.

### 14.2. Common Errors Table

| Symptom | Likely Causes to Check | Safe Remediation |
| --- | --- | --- |
| `Read-only file system` on file creation | App writes to rootfs without writable mount | Log to stdout or mount bounded `emptyDir` at minimal path |
| `Permission denied` despite writable volume | UID/GID, owner/mode, `fsGroup`/CSI | Inspect `id`, `ls -ld`, volume driver; never enable `privileged` |
| `RunAsNonRoot` startup error | Image `USER=0` or unverifiable username | Set numeric non-zero UID or compatible image |
| `cannot bind to port 80` | Low-port restriction, missing `NET_BIND_SERVICE`, or port conflict | Move app to 8080 behind Service `targetPort` |
| PodSecurity `restricted` rejection | `privileged`, APE true, caps not dropped, seccomp/non-root, etc. | Check spec against PSS version; fix all containers |
| Pod runs yet app fails on `/tmp` | RO rootfs and app needs temp space | Mount bounded `emptyDir` and verify permissions |
| `operation not permitted` on syscall | Missing capability, seccomp, user namespace, LSM, kernel policy | Check syscall/error/plugin logs; never add `SYS_ADMIN` blindly |
| Unexpected `NoNewPrivs: 0` | Field unapplied, different container/platform, runtime issue | Inspect Pod spec, OS, `securityContext`, admission/CRI |
| Unexpected bits in `CapEff` | Added capabilities, runtime defaults, or `privileged` | Review each container and runtime settings |
| HTTP probe fails after hardening | App not listening, or cache/PID/config write failed | Inspect logs and paths; keep hardening where possible |
| Volume mount failure | `fsGroup`/CSI, SELinux, node, PVC, permissions | Check Pod Events, driver docs, and storage ownership |
| `kubectl exec` 403 | RBAC lacks `pods/exec` for operator | Do not widen debug rights if logs suffice |
| App API request returns 401/403 | Token automount false, SA/RBAC, API audience | Determine if app actually needs Kubernetes API |
| Pod fails to schedule | Resource requests, taints/affinity, PVC topology | Do not blame everything on `securityContext` |
| Sidecar causes admission failure | Sidecar/init missing Linux security fields | Harden every container or apply policy properly |
| Image pull failure | Registry credentials, CA, or network | Distinguish `ImagePullBackOff` from `securityContext` |
| Writable `/tmp` exhausts RAM | `emptyDir.medium: Memory`, `sizeLimit`, memory limits | Cap temp storage, tune workload and cleanup |
| App-protected files modified via PVC | PVC is a writable mount unaffected by RO rootfs | Restrict volume permissions and data access policies |

### 14.3. Distinguishing `EROFS` from `EACCES`

Two distinct error classes are frequently conflated:

- `EROFS / Read-only file system`: the filesystem/mount forbids writes.
- `EACCES / Permission denied`: permissions/ownership, LSM policy, mount flags, or other checks deny the operation.

A UID 10001 process attempting to write `/etc` will be blocked **even on a writable rootfs** because the user lacks file permissions. Thus, **never rely on `touch /etc/...` alone as proof of a read-only rootfs**. Lab B uses `/tmp` when the directory is world-writable and verifies `mountinfo` for a proper control test.

### 14.4. When "Operation not permitted" Appears

Not every `EPERM` comes from a missing Linux capability; it can stem from:

- User namespace mappings or process UID.
- Seccomp syscall restrictions.
- AppArmor/SELinux policies.
- Read-only mounts or filesystem flags.
- Container runtime/OCI settings.
- Kernel security modules or disabled features.
- Invoking syscalls inappropriate for containers, such as `mount`, `ptrace`, or network admin calls.

Record the failing syscall/operation from logs (if provided by the app), inspect the manifest and runtime policy, and decide whether to **redesign the app behavior** or grant the narrowest capability via change review.

### 14.5. Troubleshooting Flowchart

```mermaid
flowchart TD
  A["Pod fails after hardening"] --> B{"Did API admission accept?"}
  B -->|No| C["Read PSS/admission reason and fields"]
  B -->|Yes| D{"Did Pod schedule / container start?"}
  D -->|No| E["Read Events: image, nonroot, seccomp, scheduling, mounts"]
  D -->|Yes| F{"HTTP/app positive test PASS?"}
  F -->|Yes| G["Verify runtime: uid, NoNewPrivs, CapEff, root mount"]
  F -->|No| H["Logs: EROFS, EACCES, EPERM, port, temp, config"]
  H --> I["Fix writable path/UID/app; keep least privilege"]
  G --> J["Record evidence, roll out gradually"]
```

## 15. Combining with ServiceAccount, RBAC, NetworkPolicy, and Storage

### 15.1. SecurityContext Controls Only One Layer

A non-root container with `drop ALL` and RO rootfs can still:

- Call `https://kubernetes.default.svc` if it has a token and network path.
- Read mounted Secrets and ConfigMaps.
- Exfiltrate data outbound if NetworkPolicy/firewalls allow.
- Modify data on writable PVCs.
- Exercise application/database credentials it holds.
- Access downstream services permitted by application auth.

Therefore, workload hardening must encompass **identity/access**, **network**, **data**, and **runtime**.

### 15.2. Multi-Layer Architecture

```mermaid
flowchart LR
    SA["Dedicated ServiceAccount"] --> RBAC["Minimal RBAC"]
    NP["NetworkPolicy ingress/egress"] --> APP["App container"]
    SEC["runAsNonRoot + seccomp + drop ALL + NNP"] --> APP
    RO["readOnlyRootFilesystem"] --> APP
    VOL["Small writable volume with quota"] --> APP
    IMAGE["Signed/scanned immutable image"] --> APP
    OBS["Logs, Events, audit, metrics"] -. "observes" .-> APP
```

Verify each layer independently. A passing HTTP probe only confirms the app is ready; it does not validate Kubernetes API permissions, capability sets, or persistent data safety.

### 15.3. ServiceAccount Tokens

In Lab B's manifest:

```yaml
spec:
  automountServiceAccountToken: false
```

This makes sense because the web server never calls the Kubernetes API. If an operator or controller genuinely requires the API, do not disable credentials blindly; use a **dedicated ServiceAccount, minimal RBAC, and rotated projected tokens**, while keeping `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false`, and `drop ALL` wherever possible.

Disabling token automount **does not** alter the SA's RBAC grants or eliminate other credentials; it simply removes one default credential exposure vector.

### 15.4. Persistent Data and VolumeMounts

`readOnlyRootFilesystem` does not protect writable PVCs. For databases or stateful workloads:

- Ensure data is written only to designated volumes.
- Set proper UID/GID/`fsGroup` aligned with the CSI driver and filesystem.
- Distinguish `PV/PVC Bound` from Pod mount/Ready.
- Check `reclaimPolicy` before deleting PVCs.
- Maintain backups/snapshots, retention, and recovery plans.
- Restrict volume access across containers/replicas.
- Never replace PVCs with `hostPath` just to "make writes easier" without a proper security/ownership design.

### 15.5. Workload Scheduling and Autoscaling

When a Deployment scales up replicas, **every new Pod** must satisfy `securityContext` and receive proper writable mounts. If a template change fails PSA on rollout, HPA raising desired replicas will not scale the app.

For StatefulSets, Jobs, and CronJobs, `securityContext` resides in their respective Pod templates; image/UID/volume updates must account for their distinct lifecycles. Never expect an already-running Pod to switch to an RO rootfs simply because you updated an external template.

## 16. Rollout Workflow and Change Control

### 16.1. Pre-Change Inventory

Before enabling hardening in production:

1. Identify all containers in every workload, including sidecars and init containers.
2. Inventory current UID/GIDs and capabilities used per runtime/app documentation.
3. List all paths the application needs to write: temp, cache, PID, sockets, logs, uploads, database files.
4. Separate **durable data** (PVC) from **disposable scratch** (`emptyDir`).
5. Confirm the app can run non-root on a high port.
6. Check Pod Security Admission, Gatekeeper/Kyverno, seccomp/AppArmor/SELinux.
7. Inventory ServiceAccount tokens and API calls, removing unnecessary ones.
8. Establish functional tests, readiness, latency, error rate, and memory/ephemeral storage metrics.
9. Prepare a rollback plan and identify approving owners.
10. Validate in staging/canary before broad rollout.

### 16.2. Controlled Rollout Sequence

A helpful sequence:

1. **Build the image properly**: avoid runtime `apt install`/`chown` on the rootfs.
2. **Run non-root** and fix image permissions using deterministic UID/GIDs.
3. **Drop capabilities** and switch to a high port if possible.
4. **Disable privilege escalation**; ensure the app needs no setuid executables.
5. **Enable `readOnlyRootFilesystem`** and provision specific writable paths.
6. **Apply `RuntimeDefault` seccomp**, verifying syscall compatibility.
7. **Disable token automount** if the workload does not call the Kubernetes API.
8. **Verify** Pod Ready, business functionality, spec/runtime security, and negative writes.
9. **Roll out in waves**, monitoring 4xx/5xx, latency, OOMs, restarts, and probe failures.
10. **Roll back from source of truth** if needed, rather than hastily granting `privileged` on a live Pod.

This order is not rigid; where Restricted policy is already enforced, all required fields must be applied together to pass admission. The key is **testing small, measuring, and never escalating privileges reflexively**.

### 16.3. Reviewing Diffs in GitOps/Helm

Common template rendering mistakes:

- `allowPrivilegeEscalation` misplaced under Pod-level `securityContext`.
- `readOnlyRootFilesystem` applied only to the app, missing the sidecar.
- `capabilities.drop` omitted because Helm values did not merge as expected.
- `runAsUser` overrides the image default, breaking file read access.
- `volumeMounts[].readOnly` mistakenly placed under `volumes[]`.
- A chart injects a root `initContainer` by default to fix permissions.
- A mutating webhook alters `securityContext`, causing the live Pod to differ from source.
- Service still maps `targetPort: 80` after the app moved to 8080.
- Debug Jobs or ephemeral containers omitted from policy review.

**Always inspect rendered manifests and the post-admission Pod spec.** Never approve solely from `values.yaml`.

### 16.4. Rollback Still Needs Guardrails

If a Pod fails to run after enabling RO rootfs, rolling back to an approved revision may be required for availability. Yet rollback **is not permission to enable `privileged`**. Identify the failing path, fix the image or writable volume, and roll forward again.

When `allowPrivilegeEscalation: false` breaks a legacy workflow relying on setuid/file capabilities, review the design or isolate the privileged task outside the main app container. Every exception needs an owner, expiration date, threat model, and monitoring.

### 16.5. Recording Audit Evidence

```text
Cluster / namespace / workload / image digest:
Pod UID, container name, OS/node:
runAsUser/runAsGroup/runAsNonRoot:
readOnlyRootFilesystem:
allowPrivilegeEscalation:
capabilities.drop/add:
privileged:
seccompProfile:
automountServiceAccountToken:
Writable volumes/mount paths, fsGroup:
PSA/other admission policy observed:
Positive app test + readiness:
Negative rootfs write test + preconditions:
NoNewPrivs/CapEff/mountinfo observations (if available):
Logs/Events, performance, rollout result:
Rollback path, owner, approval:
Verdict: VERIFIED / FAILED / INCONCLUSIVE
```

Never paste API tokens, Secrets, or private application data into tickets or CI logs just to prove `securityContext` was applied.

## 17. Lab Namespace Cleanup Without Affecting Others' Data

### 17.1. Re-Verify Context and Ownership

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deployments,pods,services,configmaps
kubectl --context=kind-lab-k8s \
  get namespace workload-security-lab
```

The lab creates only a ConfigMap, Deployments/Pods, and a ClusterIP Service. Lab C's `emptyDir` is ephemeral; no PVCs/PVs or cloud storage resources are provisioned.

### 17.2. Clean Up Only Your Dedicated Namespace

**Only when** `workload-security-lab` was created solely by you for this lesson and holds no other users' data or workloads:

```bash
kubectl --context=kind-lab-k8s \
  delete namespace workload-security-lab
```

Deleting a namespace deletes **all namespaced resources** inside it, not just those from this lesson. On a shared namespace, **never delete the namespace**; delete only the specific Deployment, Service, and ConfigMap whose ownership you verified.

**Never delete** Pod Security Admission policies, Kyverno/Gatekeeper resources, runtime classes, node labels, ClusterRoles, or host directories during cleanup. There is no reason to use `cluster-admin` in this lesson.

## 18. Self-Assessment Exercises and Scenarios

### Exercise 1 — What Do the Three Hardening Knobs Solve?

Explain the protection boundaries of `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, and `capabilities.drop: ["ALL"]`. Why cannot one field replace the other two?

### Exercise 2 — Root UID vs. Linux Capabilities

One container runs as UID 0 with `drop ALL`. Another runs as UID 10001 with `NET_ADMIN`. Compare the two risks. Why is "non-root" insufficient proof that no special capability is held?

### Exercise 3 — EROFS Error at Boot

A non-root app writes logs to `/var/log/app.log` and hits `Read-only file system`. Propose preferring stdout/stderr; if a volume is required, specify the mount path, write permissions, and quota, and explain why `privileged: true` must not be enabled.

### Exercise 4 — `/tmp` Is Writable While Rootfs Is RO

A Pod sets `readOnlyRootFilesystem: true`, yet `touch /tmp/test` succeeds. Is the security control broken? Use `volumeMounts`, `emptyDir`, UID/GID, and `/proc/self/mountinfo` to explain.

### Exercise 5 — Permission Denied Is Not Read-Only

`touch /etc/config` fails when the app runs as UID 10001. Can you conclude the rootfs is RO? Design a better test using a directory that would otherwise be writable without an RO mount.

### Exercise 6 — NoNewPrivs and setuid

Describe what is restricted when `allowPrivilegeEscalation: false` on Linux. Why does a process already running as root or holding capabilities not lose those privileges?

### Exercise 7 — Privileged and SYS_ADMIN

A manifest sets `allowPrivilegeEscalation: false` alongside `privileged: true` and `capabilities.add: ["SYS_ADMIN"]`. Why is this configuration contradictory? How will Restricted Pod Security Admission respond?

### Exercise 8 — Drop ALL and Add NET_BIND_SERVICE

An HTTP app wants to bind port 80 while running non-root. Describe two solutions: changing the listener to 8080 behind a Kubernetes Service, or adding the minimal capability where required by the kernel. When is `NET_BIND_SERVICE` unnecessary?

### Exercise 9 — Pod-Level vs. Container-Level

A Deployment sets `runAsNonRoot` and `seccompProfile` at the Pod level, yet omits `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, and `capabilities` on a sidecar. Identify where in `spec.template.spec` fixes must go.

### Exercise 10 — Does PSS Restricted Mandate RO Rootfs?

Distinguish typical mandatory Linux controls in Restricted (non-root, APE false, `drop ALL`, seccomp) from `readOnlyRootFilesystem`. If an organization wants to enforce RO rootfs, what kind of admission/validation policy is conceptually needed?

### Exercise 11 — Nginx Fails to Start with RO Rootfs

An Nginx container fails trying to write `/var/cache/nginx`, `/run/nginx.pid`, and configs in `/etc`. Design the image/volume/port/non-root setup instead of turning off all hardening.

### Exercise 12 — Writable tmpfs and Memory

An app processes temporary uploads in `emptyDir.medium: Memory` with `sizeLimit: 16Mi`. If uploads reach 100Mi, what are the risks? Distinguish `sizeLimit`, memory limits, Pod lifetime, and persistent PVCs.

### Exercise 13 — Seccomp or Capabilities?

An application invokes a special syscall and receives `Operation not permitted`. Name at least five potential failure sources (UID/GID, seccomp, capabilities, LSM, mount/runtime) and a diagnostic sequence without blindly adding `SYS_ADMIN`.

### Exercise 14 — ServiceAccount Tokens

A web server applies all three core hardening settings yet still auto-mounts a Kubernetes API token authorized to read Secrets. What risk remains? Propose separate controls for SA/RBAC/automount/NetworkPolicy and verification.

### Exercise 15 — Helm/GitOps Review

A chart configures `securityContext` on the main app yet omits it on a root `initContainer` and a sidecar, while the Service `targetPort` remains 80 after the app switched to 8080. List the defects, how to inspect the rendered Pod template, and rollout PASS criteria.

### Exercise 16 — Designing a Verification Pipeline

Write pseudocode checking: dedicated cluster/context and lab namespace; server dry-run; rollout Ready; HTTP positive test; non-root UID; `NoNewPrivs`/capability metadata; rootfs negative write with preconditions; writable `/tmp` exception; and cleanup. Distinguish **PASS, FAIL, and INCONCLUSIVE** if `kubectl exec` errors out.

## 19. Summary and Official References

- **`readOnlyRootFilesystem: true` protects only the container root filesystem**; writable volumes remain usable per permissions. Apps needing temp files should mount small, scoped writable volumes rather than disabling RO rootfs.
- **`allowPrivilegeEscalation: false`** on Linux uses `no_new_privs` to block privilege gain via exec; it does not remove root UID or already-granted capabilities.
- **`capabilities.drop: ["ALL"]`** is a strong baseline for ordinary apps; add back only proven requirements such as `NET_BIND_SERVICE` when low-port binding is unavoidable.
- **`privileged: false`, `runAsNonRoot`, `seccompProfile: RuntimeDefault`, and `automountServiceAccountToken: false`** are complementary layers that do not replace the three core settings.
- **Place hardening fields at container-level `securityContext`**, checking every app, init, and sidecar container; UID/GID/seccomp defaults can live at the Pod level.
- **PSS Restricted does not mandate `readOnlyRootFilesystem` by default**, though it is strongly recommended and may be enforced by custom admission policies.
- **EROFS differs from EACCES.** Inspect logs, Pod Events, `mountinfo`, UID/GID, and volume ownership; never grant `privileged` to bypass permission errors.
- **Use Service port 80 → Pod port 8080** so non-root apps do not need low-port capabilities.
- **Passing admission YAML checks does not prove runtime functionality.** Verify HTTP success, precondition-checked negative writes, runtime config, and rollback.
- **Operate safely:** dedicated lab namespace, no privileged containers, no altering node/runtime policies, monitor rollouts, and clean up strictly by ownership.

### Official Documentation

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/)
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)
- [Kubernetes — Linux Capabilities](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#set-capabilities-for-a-container)
- [Kubernetes — Volumes: emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir)
- [Kubernetes — Managing Resources for Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Linux kernel manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)
- [Linux kernel manual — PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html)
