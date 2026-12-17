# AllowPrivilegeEscalation and Container Capabilities

> **Chapter:** Pod Protection  
> **Lesson:** AllowPrivilegeEscalation and Container Capabilities  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — building a container security mindset across image build, distribution, vulnerability/SBOM scanning, registries, secrets, Pod/Kubernetes policies, Linux privilege boundaries, runtime monitoring, and incident response.

## 1. Why Does a Non-Root Container Still Need Privilege Escalation and Capability Limits?

A Pod can declare `runAsNonRoot: true`, yet that **is not enough to conclude the process cannot gain additional privileges**. An executable with setuid/setgid bits, file capabilities, or an overly broad granted capability can alter the scope of a process's privileges. Conversely, setting `allowPrivilegeEscalation: false` does not automatically remove capabilities already granted by the runtime when the container starts.

For example, an application runs as UID 10001 and is granted `CAP_CHOWN` to change ownership of a temporary file. If the container enables `allowPrivilegeEscalation: false`, Linux can still retain the explicitly granted `CAP_CHOWN`; the process exercises that capability under its existing rights. The `no_new_privs` flag prevents a process from gaining further privileges via certain `execve()` mechanisms such as setuid/setgid and file capabilities. It **does not revoke privileges already held**.

Therefore, two separate questions must be answered:

- **Privilege escalation:** Can the process acquire additional privileges when executing a binary or transitioning states?
- **Capabilities:** Which special kernel privileges are currently granted to the process?

The goal is to minimize privileges right at startup, then block self-escalation mechanisms when the process invokes other executables.

### Learning Objectives

After this lesson, learners can:

1. Explain how Linux capabilities replace the monolithic root privilege model and distinguish the capability sets.
2. Explain `no_new_privs`, setuid/setgid, file capabilities, and the meaning of `allowPrivilegeEscalation`.
3. Distinguish `runAsNonRoot`, `privileged`, capabilities, and privilege escalation.
4. Design container `securityContext` following the principle of dropping ALL and adding only essential capabilities.
5. Compare Docker flags with Kubernetes Pod/container securityContext.
6. Understand how Pod Security Standards Baseline and Restricted restrict capabilities differently.
7. Practice verifying `NoNewPrivs`, `CapEff`, and `CAP_CHOWN` behavior in both Docker and Kubernetes.
8. Investigate `Operation not permitted` errors and detect dangerous privilege configurations in images, Pods, and runtimes.
9. Build checklists for admission, CI image review, runtime monitoring, and responding when a container holds more privileges than expected.

**Prerequisites:** understanding of UID/GID, Linux filesystem permissions, Docker images/containers, Pods/Deployments, namespaces, and `kubectl`. The labs use test Linux machines/clusters, BusyBox/Alpine images, and dummy data; no privileged containers or production node root access are needed.

## 2. Root, Non-Root, and Kernel Privileges: Three Concepts Never to Equate

A Linux process has UID/GID, supplementary groups, capabilities, namespace context, LSM profile, seccomp filter, and other constraints. UID 0 (root) is a special identity, but many privileged operations in the kernel are governed by **capabilities**.

| Setting | Meaning | What It Does Not Guarantee on Its Own |
| --- | --- | --- |
| `runAsNonRoot: true` | Requires the container to run as a user other than UID 0 | Does not automatically drop capabilities or prevent reading mounted Secrets |
| `runAsUser: 10001` | Specifies the process UID inside the container | Does not prove host UID mapping or that every file is unreadable |
| `capabilities.drop: ["ALL"]` | Instructs the runtime to strip default Linux capabilities from the container | Does not replace file permissions, seccomp, LSMs, or RBAC |
| `capabilities.add: ["CHOWN"]` | Grants a specific capability so the process can perform that operation | Does not automatically scope the capability to a single file or path |
| `allowPrivilegeEscalation: false` | Sets Linux `no_new_privs` on container processes per Kubernetes semantics | Does not revoke already-granted capabilities; does not replace drop ALL |
| `privileged: false` | Does not run the container in privileged mode | Does not automatically empty all capabilities |
| `readOnlyRootFilesystem: true` | Container root filesystem is read-only | Volume mounts can still be writable |
| Seccomp/SELinux/AppArmor | Restricts syscalls or access operations | Does not replace least-privilege capabilities |

**Principle:** A secure workload requires multiple layers simultaneously. Running non-root, dropping capabilities, blocking privilege escalation, seccomp/LSMs, and restricting mounts/filesystems/networks are complementary controls.

## 3. What Are Linux Capabilities?

Linux capabilities divide subsets of special privileges into smaller units, allowing a process to perform certain operations without running entirely as root.

| Capability | Typical Privilege | Risk If Granted to an Unneeded Application |
| --- | --- | --- |
| `CAP_CHOWN` | Change file owner/group within kernel limits | Can alter ownership to widen file access |
| `CAP_DAC_OVERRIDE` | Bypass certain discretionary file permission checks | Read/write files disallowed by normal UID/GID |
| `CAP_FOWNER` | Bypass certain ownership checks on file operations | Circumvent certain owner-based restrictions |
| `CAP_NET_BIND_SERVICE` | Bind ports below the unprivileged port threshold | Can open privileged ports within the network namespace |
| `CAP_NET_ADMIN` | Modify network config, interfaces, routes, and firewall within scope | Interfere with workload dataplane or network policy |
| `CAP_NET_RAW` | Create raw/packet sockets | Network scanning, raw packet crafting, or certain spoofing attacks |
| `CAP_SETUID` / `CAP_SETGID` | Change process UID/GID under kernel conditions | Switch identities inside the container to reach other accounts |
| `CAP_SETPCAP` | Modify certain capability sets | Can manipulate process privileges if other conditions permit |
| `CAP_SYS_PTRACE` | Trace/inspect other processes within permitted scope | Read memory or interfere with other processes |
| `CAP_SYS_ADMIN` | Broad set of kernel/filesystem/namespace administrative operations | Very broad capability that can severely weaken container boundaries |
| `CAP_SYS_MODULE` | Load/unload kernel modules | Affect the host kernel if namespace boundaries do not block it |
| `CAP_MKNOD` | Create special files/device nodes within permitted scope | Create unnecessary devices or open paths to host devices when combined with other settings |

Names in Kubernetes and Docker are usually written **without the `CAP_` prefix**, such as `CHOWN`, `NET_BIND_SERVICE`, `SYS_ADMIN`. In Linux output, capabilities typically appear with the prefix `CAP_CHOWN`.

### 3.1. Capabilities Are Not Per-File ACLs

Granting `CAP_CHOWN` to a process enables the chown action within kernel scope; it does not restrict the process to changing ownership only on `/work/cache.txt`. Limiting data scope still requires UID/GID, directory permissions, mount flags, namespaces, LSMs, and application design.

Likewise, `CAP_NET_ADMIN` does not mean "allowed only to configure the app's eth0 interface." Effective scope depends on the network namespace and runtime. Do not use capabilities as an authorization policy for business resources.

### 3.2. Capabilities Do Not Equal Unrestricted Host Privileges

Containers run inside user/network/mount namespaces, and runtimes can confine capabilities to a dedicated user namespace. Specific impact depends on the kernel, user namespaces, rootless mode, runtime, and host setup. Nevertheless, dangerous capabilities substantially widen the attack surface and must be reviewed as special exceptions.

## 4. The Five Linux Process Capability Sets

Linux tracks several capability sets per thread/process, observable in `/proc/<pid>/status`:

| Field | Name | General Meaning |
| --- | --- | --- |
| `CapInh` | Inheritable | Capabilities that can be inherited across execve rules when conditions align |
| `CapPrm` | Permitted | Superset of capabilities the process is allowed to make effective under kernel rules |
| `CapEff` | Effective | Capabilities currently used by the kernel to authorize many privileged operations |
| `CapBnd` | Bounding | Limit on capabilities attainable through certain execve transitions |
| `CapAmb` | Ambient | Capabilities preserved across execve of unprivileged executables under Linux-specified rules |

**Do not inspect only `CapEff` and conclude all privileges have been removed.** `CapPrm`, `CapBnd`, `CapInh`, and `CapAmb` help reveal privileges that could emerge through process transitions.

Observation example:

```bash
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/self/status
```

Capability values are displayed in hexadecimal. Use tools like `capsh --decode=<hex-value>` (libcap package) or `getpcaps <pid>` to decode them when available. Do not assume every image contains `capsh` or `getpcaps`.

### 4.1. Effective and Permitted

- A capability in `CapPrm` means the process can raise it to effective according to kernel rules.
- Capabilities in `CapEff` are currently active when the kernel checks many operations.
- A process may hold a capability in permitted that is not yet effective; state and transitions must be evaluated completely.
- Runtimes normally configure these sets at container creation; do not rely on a binary or script adjusting its own capabilities after startup.

### 4.2. Bounding and File Capabilities

Executable files can carry extended attribute capabilities (file capabilities), for example:

```bash
getcap /usr/bin/some-tool
```

When a process executes a binary, Linux applies file capability and process capability set rules to compute new privileges. If an image unintentionally contains file capabilities, a binary may acquire privileges a reviewer would not spot from Pod YAML alone.

In CI, you can check:

```bash
getcap -r / 2>/dev/null
find / -xdev -type f -perm /6000 -print 2>/dev/null
```

Full-filesystem scans can take time and depend on the image/tools; run them in an appropriate build/test stage and do not treat their output as the sole evidence. Setuid/setgid files and file capabilities must have a documented reason, owner, and review.

## 5. `allowPrivilegeEscalation` and `no_new_privs`

### 5.1. Meaning of `no_new_privs`

The Linux `no_new_privs` flag is set on a process and cannot be unset. Once enabled, the process cannot gain additional privileges via privileged transitions on `execve()`, for example:

- Set-user-ID and set-group-ID bits on executables do not grant elevated privileges as they normally would.
- File capabilities do not grant additional privileges via execve as they would when the flag is unset.
- Privilege transitions associated with execve are constrained according to Linux semantics.

The Kubernetes field:

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

maps to Linux `no_new_privs` for container processes. It is a **flag preventing privilege increases via execve**, not a switch that revokes all capabilities.

### 5.2. Example Distinguishing the Two Mechanisms

Suppose a container launches with:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
    add: ["CHOWN"]
```

Expected outcome:

- The process runs as UID 10001.
- `NoNewPrivs: 1`.
- The process still retains `CAP_CHOWN` explicitly granted by the runtime.
- The process cannot leverage setuid executables or file capabilities to obtain additional privileges across execve.

This is a key example: **APE=false and capability additions can coexist**. If the workload does not need `CHOWN`, do not add it merely because it appears in an example.

### 5.3. When Does Kubernetes Force APE Effectively True?

In Kubernetes, `allowPrivilegeEscalation` is always effectively true when a container runs with `privileged: true` or holds `CAP_SYS_ADMIN`. Therefore, setting `allowPrivilegeEscalation: false` cannot neutralize the impact of `privileged` or `SYS_ADMIN`.

Do not rely on defaults to infer production policy when left unspecified. Set `false` explicitly and verify both the final PodSpec and runtime state.

### 5.4. What Does APE=false Not Do?

It does not:

- Remove capabilities granted at container creation.
- Turn UID 0 into a non-root UID.
- Block the process from reading files permitted by its current UID/GID/permissions.
- Block reading mounted Secret volumes, environment variables, or memory accessible to the process.
- Block all dangerous syscalls or kernel bugs.
- Block network egress, API authorization, or application actions.
- Replace seccomp, AppArmor, SELinux, cgroups, or NetworkPolicy.

**Proper combination:** drop unneeded capabilities; set APE=false; run non-root; apply seccomp/LSM; restrict mounts and filesystems; control network/APIs.

## 6. Setuid/Setgid and File Capabilities: Privilege Gain Sources via execve

### 6.1. Setuid/Setgid Bits

An executable with the setuid bit can run with the effective UID of the file owner (often root) if filesystem/kernel and related conditions permit. Setgid can change the effective GID similarly.

Example finding files with setuid/setgid:

```bash
find /usr /bin /sbin -xdev -type f -perm /6000 -print 2>/dev/null
```

Not every setuid file is a vulnerability; some system tools require it. However, in minimal app containers, unjustified setuid files should be removed or explicitly accounted for.

### 6.2. File Capabilities

File capabilities attach one or more capabilities to an executable via extended attributes. Example in a lab environment:

```bash
getcap /usr/bin/ping
```

If an executable carries `cap_net_raw=ep`, a process can receive `CAP_NET_RAW` upon running it per Linux rules. Once `no_new_privs` is enabled, the path to acquiring additional privileges via file capabilities is blocked.

### 6.3. Conditions to Evaluate Together

- Process UID/GID and supplementary groups.
- `CapPrm/CapEff/CapBnd/CapInh/CapAmb`.
- File owner, mode bits, and extended attributes.
- `no_new_privs`.
- User namespace/rootless mode and mount flags.
- Seccomp/LSM policy, kernel version, and runtime.

Do not simply delete the shell or change Dockerfile `USER` and conclude privilege escalation is impossible. An image can still contain setuid binaries, file capabilities, or an app exploiting an already-granted capability.

## 7. Dangerous Capabilities Requiring Careful Review

### 7.1. `CAP_SYS_ADMIN`

This is a very broad capability, often compared to "many administrative privileges bundled together." It covers numerous mount, namespace, and other kernel operations. Exact impact varies with kernel/user namespace/runtime, yet granting `SYS_ADMIN` to a typical application substantially undermines the container model.

Kubernetes also treats having `CAP_SYS_ADMIN` as making APE always true. Do not attempt to combine `allowPrivilegeEscalation: false` to "make SYS_ADMIN safe."

### 7.2. `CAP_NET_ADMIN` and `CAP_NET_RAW`

- `NET_ADMIN` can alter network interface, route, and firewall configurations within its granted scope.
- `NET_RAW` permits raw/packet sockets; most web/API apps do not need it.
- Do not grant these two capabilities merely because an app "needs networking." Most standard client/server apps do not need them.

### 7.3. `CAP_DAC_OVERRIDE`, `CAP_SYS_PTRACE`, and `CAP_SETUID`

- `DAC_OVERRIDE` can bypass certain file permission checks.
- `SYS_PTRACE` can expand ability to inspect or interfere with other processes.
- `SETUID`/`SETGID` allow changing UID/GID within kernel-defined bounds.

They are especially sensitive when a container runs multiple processes, mounts data, or holds credentials. Always ask **why the app needs this capability**, never accepting "just to make it run."

### 7.4. `CAP_NET_BIND_SERVICE`

This capability permits binding ports below the network namespace's unprivileged port threshold. Some clusters/OSes set `net.ipv4.ip_unprivileged_port_start` as low as 0, allowing non-root processes to bind port 80 without capabilities. Before adding it, check sysctl/runtime behavior; consider using high ports such as 8080 and letting Service/ingress map external ports.

**Do not add NET_BIND_SERVICE out of habit** if the app does not need it.

## 8. Kubernetes SecurityContext: Setting Privileges at the Right Level

Kubernetes has two key securityContext locations:

- **Pod-level `spec.securityContext`:** attributes applied as defaults/Pod-wide such as `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, `seccompProfile`.
- **Container-level `containers[].securityContext`:** per-container attributes such as `allowPrivilegeEscalation`, `privileged`, `capabilities`, `readOnlyRootFilesystem`, plus overrides for certain Pod-level fields.

**Capabilities and allowPrivilegeEscalation are configured at the container level**, not inside Pod-level securityContext.

Baseline example for an app needing no special capabilities:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: shop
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
      image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

This is an illustrative template; replace the digest with a real verified digest and add resources, probes, volumes, and policies per application. `readOnlyRootFilesystem` is useful hardening but is not a mandatory requirement of Pod Security Standards Restricted.

### 8.1. Why Drop ALL Before Adding?

Runtimes can have a default capability set. Default sets vary by implementation and version; do not inspect one environment's default list and assume another cluster is identical.

Least-privilege pattern:

```yaml
capabilities:
  drop: ["ALL"]
  add:
    - CHOWN
```

This explicitly expresses a **zero-capability baseline**, adding only justified capabilities. If the workload does not need CHOWN, keep only:

```yaml
capabilities:
  drop: ["ALL"]
```

### 8.2. Each Container Needs Individual Configuration

In a Pod with app containers, sidecars, init containers, and ephemeral debug containers, never assume that configuring one container's securityContext gives all others the same restrictions. Review each container:

- App container.
- Init containers (can run before the app and access the same volumes).
- Sidecars (logging, proxy, secrets agent).
- Ephemeral containers added during debugging per cluster policy.

Do not grant a capability to the entire Pod by editing the wrong YAML level; capabilities are a container-level attribute.

## 9. Docker: Mapping the Corresponding Controls

Docker provides commonly used flags:

| Purpose | Docker Flag | Meaning |
| --- | --- | --- |
| Drop all capabilities | `--cap-drop=ALL` | Strips default capabilities |
| Add a capability | `--cap-add=CHOWN` | Grants only the requested capability |
| Block privilege gain via execve | `--security-opt no-new-privileges=true` | Sets no_new_privs |
| Run non-root | `--user 10001:10001` | Specifies UID/GID |
| Read-only rootfs | `--read-only` | Allows writes only to provisioned writable mounts |
| Limit memory/CPU | `--memory`, `--cpus` | Constrains resources |
| Avoid privileged mode | Omit `--privileged` | Avoids broad capabilities/devices/host access |

Example:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
    echo "temporary data" > /work/demo.txt
    test -s /work/demo.txt
  '
```

**Expected:** non-root process, read-only rootfs, capabilities dropped, and `NoNewPrivs: 1`; temporary file writable in tmpfs. No `--privileged` required.

### 9.1. Dockerfiles Also Need Least Privilege

Example app image:

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY --chown=10001:10001 server /app/server

USER 10001:10001
ENTRYPOINT ["/app/server"]
```

Dockerfile `USER` sets the image's default user; the runtime can still override it if the deployer has permission. Combine it with Docker run/Compose/Kubernetes securityContext and admission policies. A Dockerfile does not by itself configure seccomp, capabilities, and APE for every runtime.

## 10. Pod Security Standards: Baseline and Restricted

Pod Security Admission enforces Pod Security Standards via namespace labels. Two key levels:

| Level | General Capability Policy | When to Use |
| --- | --- | --- |
| **Baseline** | Blocks capabilities outside the allowlist; permits certain common capabilities, including CHOWN | Workloads needing a baseline level, still requiring review of remaining privileges |
| **Restricted** | Requires dropping ALL; permits adding only `NET_BIND_SERVICE` within specified scope | Strict baseline for regular Linux application workloads |

Restricted also requires `allowPrivilegeEscalation: false` and an appropriate seccomp profile; additional non-root/host namespace restrictions apply as well. Consult Pod Security Standards for your running cluster version.

### 10.1. Restricted Does Not Mean Every Behavior Is Safe

- Restricted does not replace RBAC, Secret access control, network egress policy, or app authorization.
- Restricted does not mandate `readOnlyRootFilesystem: true` by default.
- Restricted does not inspect CVEs, SBOMs, image signatures, or provenance.
- A Restricted-compliant workload can still have application bugs and mishandle sensitive data.
- Anyone with root access on the node still sits at a stronger trust boundary than a Pod.

### 10.2. Exceptions Must Have an Owner and Expiration

If a system workload genuinely needs a capability outside Restricted, do not downgrade the entire namespace to Privileged just to run it. Separate the namespace/node pool and apply a narrow admission exception scoped by workload, image digest, service account, owner, and expiration; audit exception usage.

## 11. Lab A — Docker: Proving APE/no_new_privs Does Not Remove Granted Capabilities

**Objective:** create a file in tmpfs, change ownership using `CAP_CHOWN` when the capability is explicitly granted, then run again without the capability and observe the operation denied. Both runs enable no_new_privs.

**Prerequisites:** Docker Engine running Linux containers on a lab host/VM, Bash, and the `alpine:3.21` image. Use an authorized test daemon; do not run on a production host. `CAP_CHOWN` operates only on a file inside the lab container's tmpfs.

### Step 1 — Grant Only CHOWN and Enable no-new-privileges

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=CHOWN \
  --security-opt no-new-privileges=true \
  --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
    touch /work/marker
    chown 10002:10002 /work/marker
    ls -ln /work/marker
    echo "PASS: explicitly granted CHOWN works with no_new_privs"
  '
```

**Expected:**

- Process runs as UID/GID 10001.
- `NoNewPrivs: 1`.
- Capability set holds `CAP_CHOWN` per runtime config; typically `CapEff` is non-zero.
- `chown 10002:10002` succeeds inside tmpfs.
- Root filesystem remains read-only; no other capabilities are requested.

If `chown` is denied, check runtime/user namespace, actual capability sets, and kernel. Do not escalate to `--privileged` to make the test pass.

### Step 2 — Drop ALL, Add No Capabilities

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
    touch /work/marker
    if chown 10002:10002 /work/marker 2>/dev/null; then
      echo "FAIL: CHOWN succeeded without capability"; exit 1
    fi
    echo "PASS: chown denied after dropping all capabilities"
  '
```

**Expected:** `NoNewPrivs: 1`, effective capability sets match drop ALL, and `chown` fails with a permission error. Together, the two steps show:

- APE/no_new_privs is enabled in both cases.
- The first run succeeds because CHOWN was granted by the runtime before the process started.
- The second run fails because that capability is absent and a regular UID cannot arbitrarily change file ownership.

### Step 3 — Interpreting the Results Properly

| Observation | Conclusion |
| --- | --- |
| NNP=1, CapEff includes CHOWN, chown succeeds | APE=false does not remove granted capabilities |
| NNP=1, CapEff=0, chown fails | Drop ALL removed CHOWN privilege |
| Both have RO rootfs | Separate tmpfs mount remains writable |
| No privileged used | You do not need full privileges to practice one capability |

Capability set output depends on runtime/kernel. If decoding is needed, use `capsh --decode` with the hex value from `CapEff` on a host with libcap; never copy Secret values or application data into reports.

## 12. Lab B — Kubernetes: Controlled CHOWN Grant in a Baseline Namespace

**Objective:** create two non-root Pods in a Pod Security Baseline namespace: one Pod with `CAP_CHOWN` explicitly added, the other dropping ALL. Inspect `NoNewPrivs`, `CapEff`, and file behavior. Next, test an unpermitted capability in Baseline and test the CHOWN Pod in a Restricted namespace via server-side dry-run.

**Prerequisites:** test Kubernetes cluster with Linux nodes, `kubectl`, permission to create namespaces/Pods. Image `busybox:1.36.1` must be pullable. Do not modify other users' namespaces or use a production cluster.

### Step 1 — Create a Baseline Namespace

```bash
kubectl create namespace pod-capability-lab

kubectl label namespace pod-capability-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace pod-capability-lab --show-labels
```

Baseline permits `CHOWN` in the PSS Baseline allowlist. Labels `warn/audit=restricted` only warn/record Restricted violations without blocking them. Enforcement here is Baseline.

### Step 2 — Pod with CHOWN and APE=false

Save as `chown-enabled.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: chown-enabled
  namespace: pod-capability-lab
  labels:
    app: chown-enabled
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
          add: ["CHOWN"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
```

Apply and wait for Pod Ready:

```bash
kubectl apply --dry-run=server -f chown-enabled.yaml
kubectl apply -f chown-enabled.yaml

kubectl -n pod-capability-lab wait \
  --for=condition=Ready pod/chown-enabled --timeout=120s
```

If rejected under Baseline, check the Pod Security Standards version and cluster capability allowlist. Do not lower enforcement to force commands through.

### Step 3 — Verify Capabilities and NNP from the Process

```bash
kubectl -n pod-capability-lab exec chown-enabled -c test -- sh -ec '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
  touch /work/marker
  chown 10002:10002 /work/marker
  ls -ln /work/marker
  echo "PASS: CHOWN works while NoNewPrivs is enabled"
'
```

**Expected:** process UID 10001, `NoNewPrivs: 1`, CHOWN capability present in effective/permitted sets, and `chown` on the file inside emptyDir succeeds. `fsGroup` assists group permissions for the volume; actual permissions depend on kubelet/runtime/volume plugin, so verify rather than assume.

### Step 4 — Pod Dropping ALL Without Adding CHOWN

Save as `chown-dropped.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: chown-dropped
  namespace: pod-capability-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
```

```bash
kubectl apply --dry-run=server -f chown-dropped.yaml
kubectl apply -f chown-dropped.yaml

kubectl -n pod-capability-lab wait \
  --for=condition=Ready pod/chown-dropped --timeout=120s
```

Negative check:

```bash
kubectl -n pod-capability-lab exec chown-dropped -c test -- sh -ec '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
  touch /work/marker
  if chown 10002:10002 /work/marker 2>/dev/null; then
    echo "FAIL: CHOWN unexpectedly succeeded"; exit 1
  fi
  echo "PASS: CHOWN denied after drop ALL"
'
```

**Expected:** NNP remains 1, effective capabilities no longer include CHOWN, and `chown` is denied.

### Step 5 — Negative Test: Dangerous Capability Blocked by Baseline

Create `sys-admin-denied.yaml` with a Pod adding `capabilities.add: ["SYS_ADMIN"]` in the same Baseline namespace, keeping appropriate non-root/NNP/seccomp fields:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sys-admin-denied
  namespace: pod-capability-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
          add: ["SYS_ADMIN"]
```

Test admission only, without creating the Pod:

```bash
kubectl apply --dry-run=server -f sys-admin-denied.yaml
```

**Expected:** Pod Security Baseline rejects capability SYS_ADMIN because it is outside the allowlist. If not rejected, check namespace labels, exemptions, and admission config; do not run a real apply for the negative Pod.

### Step 6 — Restricted Allows Adding Only NET_BIND_SERVICE

Create a separate Restricted namespace:

```bash
kubectl create namespace pod-restricted-lab

kubectl label namespace pod-restricted-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest
```

Create a copy of `chown-enabled.yaml` changing the namespace to `pod-restricted-lab`, keeping `drop: ["ALL"]`, `add: ["CHOWN"]`, and other Restricted requirements. Run:

```bash
kubectl apply --dry-run=server -f restricted-chown-denied.yaml
```

**Expected:** admission rejects it because Restricted permits adding only `NET_BIND_SERVICE` under current policy. If an app genuinely needs CHOWN, evaluate an exception or dedicated Baseline namespace with an owner and rationale; do not downgrade the entire cluster to Privileged.

### Step 7 — Inspect Final PodSpec

```bash
kubectl -n pod-capability-lab get pod chown-enabled \
  -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.containers[0].securityContext.capabilities.drop}{"\n"}{.spec.containers[0].securityContext.capabilities.add}{"\n"}'
```

**Expected:** `false`, `["ALL"]`, and `["CHOWN"]`. This is the configuration persisted by the API server; cross-check against `/proc/self/status` to verify actual process state.

### Step 8 — Clean Up Only the Lab Namespaces

```bash
kubectl -n pod-capability-lab delete pod \
  chown-enabled chown-dropped --ignore-not-found

# Delete namespaces you created only after confirming no other resources
# are using them:
# kubectl delete namespace pod-capability-lab
# kubectl delete namespace pod-restricted-lab
```

Do not delete shared namespaces or Pods not belonging to the lab. Negative tests used server-side dry-run, so the SYS_ADMIN Pod was never created.

## 13. Pod Security Restricted and Capability Exceptions

Restricted requires:

- `allowPrivilegeEscalation: false` for all containers per policy.
- `capabilities.drop: ["ALL"]`.
- Only `NET_BIND_SERVICE` permitted in `add`.
- Seccomp profile configured per Restricted requirements.
- Non-root and host/namespace constraints per the standard.

Baseline allows a capability list narrower than Privileged yet broader than Restricted. Exact allowlists change by standard/version selected; CHOWN is permitted under Baseline in current Pod Security Standards. **Pin the enforcement version** in production rather than relying blindly on `latest`, and consult documentation for your exact Kubernetes version.

### 13.1. Exceptions Must Not Become Shortcuts

If a legacy workload requires a capability:

1. Identify the exact syscall/operation needing that privilege.
2. Check whether a high port, init step, or alternate app design can replace it.
3. Grant only the specific capability, never privileged mode.
4. Scope the namespace, ServiceAccount, image digest, and node pool.
5. Document the owner, reason, expiration date, and plan to retire the exception.
6. Monitor related runtime behavior and retest after every image/runtime upgrade.
7. Re-review whenever the application/library changes.

Do not add `SYS_ADMIN` claiming "Docker-in-Docker needs it" without analyzing builder isolation; prefer a dedicated builder service or specialized sandboxed environment.

## 14. Capabilities and Other Linux Controls

| Control | Risk Reduced | Replaces Capabilities? |
| --- | --- | --- |
| User/GID, supplementary groups | Limits file access and process identity | No |
| `no_new_privs` | Prevents privilege gain across execve | No |
| Seccomp | Restricts callable syscalls | No |
| AppArmor/SELinux | Restricts file/process/network actions via MAC policy | No |
| Namespaces | Isolates namespaces and visible privileges/resources | No |
| cgroups | Caps CPU, memory, pids, and resource usage | No |
| Read-only rootfs | Prevents modifying the root filesystem | No |
| NetworkPolicy | Restricts L3/L4 connections where CNI supports it | No |
| RBAC | Controls Kubernetes API access permissions | No |
| Image signature/SBOM/scan | Controls artifact provenance/components | No |

These layers reinforce one another. For instance, `CAP_NET_ADMIN` can alter network configuration inside the namespace; NetworkPolicy might still enforce at the CNI dataplane, yet you should never assume every combination is safe if the app can manipulate interfaces/routes. Specific testing is required.

## 15. Common Errors When Enabling APE=false or Dropping Capabilities

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Operation not permitted` on chown | Lacks CAP_CHOWN; UID does not hold permission | Verify whether runtime chown is truly needed; fix ownership at build time or via volume ownership |
| App cannot bind port 80 | Lacks NET_BIND_SERVICE and port threshold requires capability | Use a high port or evaluate adding NET_BIND_SERVICE per policy |
| Tool cannot open raw socket | Missing NET_RAW | Check if feature can be removed or delegated to a specialized service; do not add blindly |
| Process cannot change UID/GID | Missing SETUID/SETGID or no_new_privs blocks setuid executable | Redesign to run under the target UID from the start; avoid adding privileges just for legacy flow |
| Init container volume permission error | Inappropriate UID/GID/fsGroup | Adjust ownership/permissions in storage/init design; avoid root/privileged across the board |
| Setuid program runs without privilege | APE=false sets no_new_privs | Replace with a process running under proper identity and minimal capabilities |
| Pod rejected by admission | Capability outside PSS allowlist | Read the message, evaluate alternatives/narrow exception |
| CapEff differs from expectation | Runtime defaults, capability add/drop, namespace, or mutation | Inspect final PodSpec and process `/proc/self/status` |
| App runs in Docker but fails in K8s Restricted | Docker grants different capabilities or K8s policy is stricter | Standardize securityContext and test on the target cluster |
| NNP=1 yet app still performs sensitive action | Process already held capability/UID/file permissions beforehand | Drop existing privileges, don't just set APE=false |

**Never resolve errors with `privileged: true`, `--privileged`, or `CAP_SYS_ADMIN` without proving the need and affected boundaries.**

## 16. Image Build and Supply Chain: Preventing Unintended File Privileges

Capabilities can originate from the image filesystem, not only Pod YAML. In DevSecOps workflows:

- Use minimal base images, installing only needed packages.
- Create a non-root user/group and explicit `USER` in the Dockerfile.
- Do not use `chmod u+s` or `setcap` without a reviewed requirement.
- Inspect setuid/setgid files and file capabilities post-build; check metadata/xattrs supported by scanning tools.
- Do not run build steps with higher privileges than necessary; separate builders from runtime workloads.
- Scan CVEs, secrets, SBOM, and provenance; sign images and pin digests.
- Enforce admission controls so workloads cannot run unapproved images.
- Track capability/ownership changes across image versions.

Example CI check in an image test stage:

```bash
find / -xdev -type f -perm /6000 -print 2>/dev/null || true
getcap -r / 2>/dev/null || true
```

These are discovery checks, not a complete policy. Certain filesystem/proc paths or system files may be unreadable; maintain a justified allowlist and review findings. Never ignore file capabilities simply because a CVE scan reports zero vulnerabilities.

### 16.1. File Capabilities in Images Can Surprise Reviewers

Image layers can retain extended attributes depending on filesystem/build tool support. At runtime, the runtime also evaluates the capability bounding set, user namespace, and no_new_privs. Inspect the **actual image artifact** with supporting tools rather than only reading the Dockerfile.

## 17. Runtime Monitoring: Detecting Privilege Drift

Monitor for:

- Pods/containers created with `privileged: true`.
- `allowPrivilegeEscalation` not false or missing per policy.
- Capability additions outside the allowlist, especially SYS_ADMIN, SYS_MODULE, SYS_PTRACE, NET_ADMIN, DAC_OVERRIDE.
- Pods with host namespaces, hostPath, or runtime sockets.
- Container processes with out-of-baseline UID 0, altered capability sets, or unexpected setuid/file capability binaries.
- Uncharacteristic shells/commands/process spawns; suspicious mount, ptrace, raw socket, or kernel module operations.
- Admission exemptions, namespace labels, or policies being downgraded.
- Image digest changes or runtime processes mismatching the intended image/Deployment.

Runtime detection can use audit logs, eBPF/EDR, Falco, or equivalent platforms. Sensors often require elevated host privileges; deploy only reviewed sensors with scoped permissions and protected logs. Never enable uncontrolled privileged DaemonSets just to monitor capabilities.

## 18. Capability Review Process Before Granting

For each requested capability, answer:

1. Which exact kernel operation in the application requires this privilege?
2. Can it be handled in a build/init step or dedicated sidecar instead of app runtime?
3. Can a high port, proper file ownership, or API replace the capability?
4. Is the capability confined to the appropriate namespace/user namespace?
5. Does the app truly need the capability for its entire lifecycle?
6. Can it run with `allowPrivilegeEscalation: false` and all other privileges dropped?
7. Does Pod Security Baseline/Restricted allow it? If not, where is the exception and who approves it?
8. Are there positive/negative tests and observations of `CapEff/CapBnd/NoNewPrivs`?
9. Is capability usage monitored and is an accountable owner assigned?
10. When the workload/image/runtime changes, who re-reviews it?

### 18.1. Decision Matrix

| Need | Preferred Approach | Exception Only When |
| --- | --- | --- |
| Write cache files | UID/GID + properly owned writable volume | Do not use CHOWN if correct ownership can be set upfront |
| Bind HTTP port | High port + Service mapping | Low port genuinely needed and sysctl checked; NET_BIND_SERVICE may apply |
| Change file ownership at startup | Prepare ownership at build/volume setup | CHOWN granted narrowly for short execution |
| Modify network interfaces | Dedicated service/network operator | NET_ADMIN has clear justification, namespace/policy controlled |
| Debug other processes | Controlled debug workflow | SYS_PTRACE only in specific environment/time window |
| Manage mounts/namespaces | Dedicated node/runtime plugin design | SYS_ADMIN requires strong isolation and senior review |
| Load kernel modules | Node management outside the Pod | Do not grant SYS_MODULE to app containers |

## 19. Incident Response When a Container Holds Unexpected Capabilities

1. **Scope the workload:** namespace, Pod, container, node, image digest, service account, and creation time.
2. **Capture state:** Post-admission PodSpec, runtime securityContext, process UID/GID, and capability sets; preserve evidence without running mutating commands.
3. **Contain based on risk:** block egress or scale/cordon per runbook; do not delete the Pod immediately if forensic evidence is needed.
4. **Assess the capability:** which capability was granted, did the process invoke corresponding syscalls/actions, and are privileged/hostPath/socket/host namespaces present?
5. **Inspect the node:** if SYS_ADMIN, runtime sockets, or host compromise signs exist, expand investigation to co-located workloads on the node.
6. **Revoke the privilege path:** fix the deployment/admission/RoleBinding, block invalid image digests or capability policies.
7. **Rotate secrets:** if the process could read credentials, treat related credentials as potentially exposed; revoke/rotate at the provider.
8. **Rebuild/redeploy:** use a verified image, minimal securityContext, and a clean node if needed.
9. **Test:** admission denies disallowed capabilities, positive tests confirm minimal capability, NNP, and appropriate runtime state.
10. **Update baseline:** add policies/scans and owner reviews to prevent recurrence.

Do not declare an incident resolved solely because `allowPrivilegeEscalation: false` was set. Verify existing capabilities were stripped and exposed credentials were protected.

## 20. Pre-Production Checklist

### SecurityContext

- [ ] Container runs non-root with explicitly defined UID/GID.
- [ ] `allowPrivilegeEscalation: false` set explicitly per container.
- [ ] `capabilities.drop: ["ALL"]` applied.
- [ ] Every added capability has technical justification, owner, approval, and review expiration.
- [ ] No `privileged: true` or `CAP_SYS_ADMIN` for standard applications.
- [ ] Init containers, sidecars, and debug/ephemeral containers checked separately.
- [ ] Seccomp RuntimeDefault or a reviewed profile applied.
- [ ] Read-only root filesystem and minimal writable mounts configured where appropriate.

### Policy and Runtime

- [ ] Namespace enforces Pod Security Baseline/Restricted per target and pinned version.
- [ ] Admission policy checks capability additions, privileged mode, and exceptions.
- [ ] Post-admission PodSpec read back and compared against desired manifest.
- [ ] Runtime process state evidenced via `/proc/self/status` or suitable tooling.
- [ ] `CapEff`, `CapPrm`, `CapBnd`, `CapAmb`, and `NoNewPrivs` properly understood.
- [ ] Docker daemon/CRI sockets not mounted into app containers.
- [ ] Runtime/kernel/LSM/seccomp patched and monitored.
- [ ] NetworkPolicy and app authz evaluated independently of capabilities.

### Image and Operations

- [ ] Image uses non-root USER and has no setuid/file capabilities outside the allowlist.
- [ ] SBOM, CVE scan, secret scan, provenance, and image signature verified.
- [ ] Deployments pin verified image digests.
- [ ] CI detects `chmod u+s`/`setcap` or unexpected file capability changes.
- [ ] Positive/negative tests exist for required and prohibited capabilities.
- [ ] Alerts configured for privileged mode, capability drift, UID 0, and anomalous processes.
- [ ] Runbooks ready for node compromise and credential exposure.

## 21. Self-Check Questions

1. Which Linux flag does `allowPrivilegeEscalation: false` map to?
2. Why does APE=false not automatically remove `CAP_CHOWN` granted at container creation?
3. Does `runAsNonRoot: true` mean `CapEff=0`?
4. What is the difference between `CapPrm` and `CapEff`?
5. Why should you drop ALL before adding a capability?
6. Why is `CAP_SYS_ADMIN` a high-risk exception?
7. Which capability can Restricted allow adding under current Pod Security Standards?
8. How do Baseline and Restricted differ regarding CHOWN?
9. Why does Docker `--cap-add=CHOWN` not replace `--security-opt no-new-privileges=true`?
10. Does `readOnlyRootFilesystem: true` turn volume mounts read-only?
11. Why can a non-root container still bind a low port when sysctl permits?
12. Which files need inspection to detect setuid/setgid and file capabilities in an image?
13. Why are capabilities a container-level attribute rather than a shared setting applied automatically to every container in a Pod?
14. If a Pod is rejected by admission for adding CHOWN under Restricted, should the entire namespace be downgraded to Privileged?
15. When runtime state differs from Pod YAML, which components must be checked?

**Suggested Answers:** (1) `no_new_privs`; (2) NNP blocks privilege gain across execve, it does not revoke already-granted capabilities; (3) no; (4) permitted is the set allowed to be used, effective is the set currently active; (5) reduces default privilege surface; (6) covers a vast array of kernel administrative operations; (7) NET_BIND_SERVICE; (8) Baseline includes CHOWN in its allowlist, Restricted allows only NET_BIND_SERVICE; (9) granted capabilities and blocking privilege escalation are separate mechanisms; (10) no; (11) the unprivileged port threshold can be lowered; (12) setuid/setgid bits and extended file capabilities; (13) each process/container has its own runtime configuration; (14) no; (15) admission mutation, runtime/OCI, kernel, user namespace, and final securityContext.

## 22. References

- [Kubernetes: Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, and allowPrivilegeEscalation.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted and capability allowlists.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/warn/audit namespace labels.
- [Docker: Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/) — `--cap-add`, `--cap-drop`, privileged mode, and security options.
- [Linux man-pages: capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capability sets and individual capabilities.
- [Linux man-pages: execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html) — setuid/file capability semantics and `no_new_privs`.
- [Linux kernel: No New Privileges Flag](https://docs.kernel.org/userspace-api/no_new_privs.html) — NNP behavior and limitations.
- [Linux kernel: Seccomp filter](https://docs.kernel.org/userspace-api/seccomp_filter.html) — complementary syscall filtering.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — how runtimes describe processes, namespaces, capabilities, and mounts.

Capability names, policy allowlists, and runtime behavior must be verified against the kernel, Kubernetes version, CRI implementation, and image actually running. Labs illustrate mechanisms; they do not replace real cluster review.

## 23. Key Takeaways

**Capabilities determine which special kernel privileges a process currently holds; `allowPrivilegeEscalation: false` stops a process from gaining more privileges across execve, yet does not revoke privileges already granted.** Therefore, a secure configuration starts with non-root, dropping ALL, adding only truly necessary capabilities, and enabling APE=false. Combine with Pod Security Standards, seccomp/LSM, filesystem/network restrictions, image scanning for setuid/file capabilities, and runtime monitoring. Evidence must cross-check both the post-admission PodSpec and process `CapEff`/`CapBnd`/`NoNewPrivs`. Never use privileged mode or SYS_ADMIN to fix permission errors; locate the exact operation requiring privilege and narrow it to the smallest possible scope.
