# Running Applications Rootless and Evaluating Limitations

> **Module Context:** This lesson belongs to the **Integrated Exercises** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module builds end-to-end container security across image build, distribution, and workload execution: image design, CVE scanning, SBOMs, registries, Linux privilege restriction, secrets, Kubernetes Pod policies, runtime monitoring, and incident response. This lesson integrates those layers around one practical goal: **run an application rootless, measure which privileges it actually removes, identify compatibility/operational limits, and decide when an additional isolation boundary is needed.**

**Core Thesis:** "Rootless" is a property of runtime/daemon privileges and user-namespace mapping; "the application running non-root" is a property of the container process's UID/GID; "a Kubernetes Pod with `runAsNonRoot: true`" is a workload process-identity policy. These three are related yet **not synonymous**. Record "container runs rootless" only after verifying actual runtime mode, user namespaces, host privileges, mounts, capabilities, networking, cgroups, and live behavior.

> **Practice Safety:** Use an authorized Docker/Podman/Kubernetes sandbox, approved digest-pinned images, synthetic data, and loopback/high ports. Never install or switch runtimes on production hosts; never grant `privileged`, `hostPath`, runtime sockets, `hostPID`/`hostNetwork`, or `cluster-admin` to bypass rootless errors. Never run container escapes, kernel exploits, read host secrets, generate public egress, or edit `/etc/subuid`, `/etc/subgid`, `sysctl`, cgroup delegation, or daemon services without owner approval. Commands labeled MUTATING are strictly for labs; without an environment or permissions, complete via tabletop and record `NOT TESTED`.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain differences among **rootless container runtime**, **rootless daemon**, **non-root container process**, **user namespace remapping**, and **Kubernetes `runAsNonRoot`**.
2. Describe UID/GID mapping, subordinate ID ranges (`/etc/subuid`, `/etc/subgid`), `newuidmap`/`newgidmap`, and why UID 0 inside a container does not necessarily equal host root.
3. Prepare an image running under a fixed UID/GID, needing no filesystem writes outside granted volumes, listening on a high port, with pinned dependencies.
4. Run an application using rootless Docker or rootless Podman on a sandbox host, verifying daemon/runtime mode and process identity.
5. Measure rootless limits across cgroups, systemd delegation, storage/overlayfs, bind mounts, file ownership, networking, low ports, devices, GPUs, and host integration.
6. Configure Kubernetes security contexts for non-root, seccomp, dropped capabilities, read-only root filesystems, volume permissions, ServiceAccounts, and NetworkPolicies.
7. Distinguish a Kubernetes non-root Pod from a rootless node container runtime; inspect node/runtime inventory rather than inferring from the Pod spec.
8. Integrate SBOMs, vulnerability scans, signatures/provenance, and digest pinning before running workloads.
9. Run positive/negative tests on UID, file writes, port binding, resource limits, network reachability, and admission policies.
10. Evaluate whether rootless reduces blast radius sufficiently or if a sandbox/VM/dedicated node is required.
11. Collect reproducible evidence: versions, digests, mappings, Pod/node, exit codes, events, and test results.
12. Build a scorecard, record known limitations and compensating controls, and issue a `PASS`, `CONDITIONAL`, `FAIL`, or `INCONCLUSIVE` decision.

## 2. Integrated Scenario: Where Does a Small API Run and Under Which Privileges?

A development team operates an internal API receiving requests and writing state into a data directory. The current prototype:

- Uses a team-built image whose default `USER` is root.
- Launches via a rootful Docker daemon on a developer machine.
- Bind-mounts a host folder to `/data`; created files carry unclear UID/GID ownership.
- Exposes port 80 on host and container.
- Holds `NET_ADMIN` "for debugging," even though the app never needs it.
- Writes logs to files inside the root filesystem.
- Uses a Kubernetes Deployment lacking `runAsNonRoot`, `readOnlyRootFilesystem`, or ServiceAccount restrictions.

The goal is to transition to a non-root image, test running under rootless Docker/Podman in a sandbox, and deploy a Kubernetes Pod with least privilege. The team needs to know:

1. **Which privileges are removed?** The runtime daemon does not run as host root in rootless mode; container processes hold no UID 0 or unneeded capabilities.
2. **What remains?** Workloads still share the host kernel under standard process isolation; application bugs, dependency CVEs, network/API authorization flaws, and data exposure persist.
3. **What might break?** Low ports, bind mounts, cgroups, storage drivers, devices/GPUs, host integrations, or certain networking behaviors.
4. **When is rootless insufficient?** Untrusted multi-tenant code, strong kernel-boundary needs, device passthrough, or compliance requiring stronger isolation.

The outcome is not "rootless everywhere at any cost." The outcome is an **evidence-backed architectural decision**: which workloads run cleanly rootless, which limits are acceptable, what requires refactoring, and when to choose sandboxes/VMs/dedicated nodes.

## 3. Terminology That Must Be Distinguished Precisely

| Concept | Meaning | Must Not Infer |
|---|---|---|
| **Rootless runtime** | Runtime/daemon started and operated by an unprivileged user inside a user namespace; needs no host-root daemon for normal lifecycle | Zero kernel attack surface or universal workload compatibility |
| **Rootless Docker** | Docker daemon running in a regular user's context, typically via RootlessKit/user namespaces | `USER 10001` in a Dockerfile creates a rootless daemon |
| **Rootless Podman** | Podman running without a rootful daemon; user namespaces create mappings for containers | Rootless Podman has every feature/network/device capability of rootful |
| **Non-root process** | Process inside the container running under a non-zero UID in container view | That the runtime daemon/host is non-root |
| **User namespace** | Maps UID/GID inside the namespace to external UID/GID | Container cannot be affected by kernel vulnerabilities |
| **`userns-remap`** | Rootful Docker daemon using user namespaces to remap container IDs | Equivalent to a rootless Docker daemon |
| **Kubernetes `runAsNonRoot`** | Kubelet/runtime verifies process identity is not UID 0 per Pod/container config | That node kubelet/containerd/CRI-O runs rootless |
| **Rootless Kubernetes** | Architecture running control-plane/node components in user namespaces or specialized rootless environments | Non-root Pods mean the entire cluster is rootless |
| **Sandbox/VM runtime** | Adds boundaries via user-space kernels or VMs depending on implementation | Eliminates all config, hypervisor, or guest-kernel risks |

### 3.1. Four Configurations You May Encounter

| Host Runtime | Container Process | Notes |
|---|---|---|
| Rootful Docker | UID 0 | Host-root daemon privileges plus root process inside namespace; needs multi-layer hardening |
| Rootful Docker + `USER 10001:10001` | UID 10001 | Non-root process, yet Docker daemon retains high host privileges |
| Rootful Docker + `userns-remap` | UID 0 in user namespace | Container root UID maps to subordinate host UID; daemon remains rootful |
| Rootless Docker/Podman | UID 10001 or UID 0 in user namespace | Daemon/runtime launched by regular user; reduces host-root dependency with distinct limits |

**Important example:** A Dockerfile with `USER 10001:10001` is a positive improvement, yet if the host runs rootful `/usr/bin/dockerd`, never report "rootless Docker daemon." Verify both daemon mode and process UID.

## 4. Which Privileges Does Rootless Reduce and What Remains Unsolved?

### 4.1. Privilege Reduction Path

~~~text
Rootful model (simplified):
  user -> privileged Docker daemon -> container setup / host resources
          |
          +-- daemon API compromise can expose host-level control

Rootless model (simplified):
  unprivileged user
       |
       v
  rootless daemon/runtime in user namespace
       |
       v
  container process and mapped IDs
       |
       +-- host resources limited by invoking user's permissions
~~~

Rootless can limit impact if the daemon/runtime or container setup is exploited because container management lacks full host-root privileges. However, rootless still depends on kernel features, user namespaces, subordinate IDs, and properly configured host components. This boundary is not equivalent to a VM.

### 4.2. Protection Matrix

| Threat | How Rootless Helps | Additional Controls |
|---|---|---|
| Container process runs as UID 0 | Mapping can keep inner UID 0 from being host root | `USER`, `runAsNonRoot`, drop capabilities, seccomp |
| Runtime daemon compromised | Bounds daemon host rights to owning user | Patch daemon/kernel, socket protection, account isolation |
| App writes host files via bind mount | Restricted to permissions of host user/mapped UID | Volume scoping, ownership, read-only mounts, MAC |
| Host kernel exploit | Does not eliminate shared-kernel risk | Kernel patching, sandbox/VM, dedicated nodes |
| App authz bypass/SQL injection | Not addressed automatically | Secure coding, identity, DB authorization, WAF |
| Secret logged/exfiltrated | Not addressed automatically | Secret management, egress controls, log redaction |
| Malicious image | Does not verify source automatically | SBOM, scanning, signature/provenance, admission |
| Lateral network movement | May impose mode-specific network constraints | NetworkPolicy/CNI, segmentation, egress allowlists |
| CPU/memory exhaustion | May support cgroup limits if host setup allows | Requests/limits, quotas, monitoring, admission |
| Privileged device/GPU access | Certain device features restricted or complex | Device plugins, dedicated nodes, explicit approvals |

### 4.3. Shared Kernel Remains a Key Boundary

Standard container processes run inside namespaces/cgroups while sharing the **host kernel**. User namespaces alter credential mapping; they do not provide a dedicated kernel. If your threat model covers untrusted multi-tenant code execution, evaluate gVisor, Kata Containers, microVMs, VMs, or dedicated nodes depending on compatibility, workload, and required isolation.

### 4.4. Rootless Does Not Mean Rootless Application Security

An app running under UID 10001 can still:

- Suffer RCE and execute code as UID 10001.
- Read any mounted files/secrets readable by that UID.
- Exfiltrate data over permitted egress paths.
- Exhaust resources if quotas/limits are missing.
- Overwrite volume data if ownership/mount scopes are too broad.

Assessment must therefore combine **identity + file permissions + networking + resources + artifact trust + runtime boundary**.

## 5. Linux User Namespaces and UID/GID Mapping

### 5.1. Mapping Concept

A user namespace provides an isolated UID/GID view. An inside-container UID can map to a different host UID. Illustrative example:

~~~text
Inside namespace       Host user namespace
----------------       -------------------
UID 0                  UID 231072
UID 1                  UID 231073
UID 10001              UID 241073
...

GID mapping follows its own configured range.
~~~

Numbers are illustrative only. Actual mappings depend on `/etc/subuid`, `/etc/subgid`, `newuidmap`, `newgidmap`, runtime config, and how the user namespace was created. Never guess host UIDs from container UIDs.

### 5.2. Subordinate UID/GID Ranges

- `/etc/subuid` and `/etc/subgid` typically allocate ranges of subordinate IDs to regular users for mapping.
- `newuidmap`/`newgidmap` (where used by the system) validate and apply granted mappings.
- UID/GID ranges must not improperly overlap other users; range size limits image/filesystem handling.
- Systems configure rootless user namespaces differently; Podman, Docker Rootless, and distros vary in specifics.

Never modify these files on shared machines. Granting subordinate IDs alters host identity boundaries and requires admin/platform-owner action.

### 5.3. Checking Mappings from Inside a Container

In a lab container that includes a shell and `/proc` access:

~~~bash
# READ-ONLY: chạy bên trong container lab.
id
cat /proc/self/uid_map
cat /proc/self/gid_map
grep -E '^(Uid|Gid|CapEff|NoNewPrivs):' /proc/self/status
~~~

`uid_map`/`gid_map` show the current namespace's mapping relations. `Uid`/`Gid` lines in `/proc/self/status` contain multiple columns (real/effective/saved/filesystem IDs); read the right columns rather than only the first UID. `CapEff` is a hex capability bitmask, not a human-readable list of names.

### 5.4. Checking Rootless Podman Mappings

If Podman is installed and the user is authorized:

~~~bash
# READ-ONLY: host sandbox.
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

Exact fields/templates vary by Podman version. If a format string is unsupported, run `podman info --format json` and inspect the corresponding rootless field in redacted output. `podman unshare` enters a user namespace under the user's configured mapping without altering it.

### 5.5. Checking Docker Rootless Mode

~~~bash
# READ-ONLY: kiểm Docker client đang trỏ tới daemon nào.
docker context ls
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
~~~

Rootless Docker typically reports a security option referencing `name=rootless`; exact output varies by version. A context may point to a user's rootless socket or another daemon. Verify **endpoint/context** before concluding—another rootful daemon may coexist on the same host.

## 6. Preparing a Host for Rootless Runtimes: Requirements and Limits

### 6.1. Common Prerequisites

| Component | Requirement to Verify |
|---|---|
| User namespaces | Kernel/distro permits unprivileged user namespaces per policy |
| Subordinate IDs | Appropriate, non-conflicting `/etc/subuid`, `/etc/subgid` ranges |
| Mapping helpers | `newuidmap`, `newgidmap` if required by runtime/distro |
| Cgroups | Typically cgroup v2 and systemd/delegation for resource management |
| Storage | Rootless OverlayFS support or `fuse-overlayfs` depending on kernel/filesystem |
| Networking | RootlessKit, slirp4netns, or pasta depending on runtime/version |
| systemd user session | User services, linger/session lifetimes per host policy |
| Filesystem | User write access to storage root and granted volumes |
| Runtime version | Supported release, CVE-patched, and kernel-compatible |

### 6.2. Cgroup v1/v2 and Resource Controls

Rootless runtimes may be unable to enforce full cgroups if the host lacks cgroup v2, systemd delegation, or subtree controller permissions. When that happens:

- `--memory`, `--cpus`, PID limits, or metrics may fail to take effect as expected.
- Containers still start, yet resource isolation fails requirements.
- Rootless runtimes may emit warnings or fall back depending on version.

**Never mark resource controls PASS merely because `docker run --memory ...` succeeded.** Verify effective cgroup limits/metrics in the sandbox and controlled behavior under thresholds.

### 6.3. Storage and Overlay Filesystems

Rootless storage can use OverlayFS if supported by kernel/filesystem, or `fuse-overlayfs` in some setups. The storage root resides in a user-owned directory; quotas and inode limits can differ from rootful runtimes. Check:

- Storage driver/graph root and filesystem type.
- Disk quotas, inode exhaustion, and cleanup/retention.
- Copy-up behavior, ownership mapping, and performance.
- Semantics of read-only root filesystems paired with volumes/tmpfs.
- Whether image cache backups/restores work within the user context.

Never use `chmod -R 777` to resolve permission mismatches. Identify UID/GID mappings and assign narrow ownership to the exact volume.

### 6.4. Networking and Port Mapping

Rootless networking commonly uses user-space stacks/helpers with differences:

- Throughput/latency/CPU overhead compared to rootful bridge networking.
- ICMP/ping, UDP, multicast, MTU, DNS, and hairpin/NAT behaviors.
- Host networking semantics and port publishing.
- Host ports below 1024 typically require privileged helpers/sysctls/special capabilities; regular rootless users generally cannot bind them directly.
- Source IP/NAT and observability may differ, affecting firewalls/rate limiting/audits.

Applications should listen on high ports (e.g., 8080) inside containers, publish to high loopback ports (e.g., 18080) in labs, and avoid adding `CAP_NET_BIND_SERVICE` or relaxing sysctls to accommodate low-port designs.

### 6.5. Devices, GPUs, and Host Integration

Capabilities such as GPUs, USB/device passthrough, block devices, FUSE mounts, low-level networking, kernel modules, host PID/IPC, and runtime sockets typically require special privileges/drivers/host configuration. Rootless may lack support or cover only specific setups. If a workload strictly requires them:

1. List the exact devices/APIs.
2. Verify vendor-supported runtime/driver/host versions.
3. Test on a dedicated sandbox node.
4. Assess required host privileges and blast radius.
5. If least privilege cannot be met, pick another architecture or obtain an approved exception.

Never downgrade rootless to rootful just to retain an unnecessary feature.

## 7. Designing Images to Be Non-Root and Rootless-Friendly

### 7.1. Image Criteria

A rootless-friendly image typically:

- Declares a fixed user/group and never needs UID 0 at runtime.
- Writes only to granted directories/volumes; never writes caches, logs, PID files, or uploads into the root filesystem.
- Listens on a high port, needing no `NET_ADMIN`, `SYS_ADMIN`, or `NET_BIND_SERVICE`.
- Requires no Docker socket, host paths, or host namespaces.
- Uses a maintained, digest-pinned base image with verified SBOM and scans.
- Embeds zero credentials in `ARG`, `ENV`, image layers, or command lines.
- Handles signals/termination cleanly, logs to stdout/stderr, and provides suitable health endpoints.

### 7.2. Sample Application Using Synthetic Data

The example `app.py` builds a small API that writes only a non-secret marker string into `/data`. It reads no environment credentials, opens no outbound connections, and never lets clients choose file paths.

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok\n")
            return

        if self.path == "/write":
            DATA_DIR.mkdir(mode=0o750, parents=True, exist_ok=True)
            marker = DATA_DIR / "rootless-lab.txt"
            marker.write_text("ROOTLESS_LAB_ONLY\n", encoding="utf-8")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"lab marker written\n")
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, fmt, *args):
        # Lab sample: avoid logging arbitrary request data.
        print("http-access", self.command, self.path)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.serve_forever()
~~~

In production apps, add authentication, authorization, request validation, rate limits, graceful shutdown, and logging policies. The `/write` endpoint is a lab trigger only; never expose this unauthenticated prototype to the Internet.

### 7.3. Illustrative Dockerfile

~~~dockerfile
# Thay placeholder bằng base image digest đã được tổ chức phê duyệt.
FROM python:3.12-slim@sha256:REPLACE_WITH_APPROVED_BASE_DIGEST

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

# Process identity được cố định; runtime cũng sẽ kiểm tra user này.
USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["python", "/app/app.py"]
~~~

`WORKDIR` is created during the build; by default it may be root-owned while readable by user 10001. The app only needs to read `/app/app.py` and write to `/data` mounted at runtime. No `chown -R` across the filesystem or root startup is needed.

### 7.4. Building in the Sandbox

~~~bash
# MUTATING — tạo image local trong Docker/Podman sandbox đã được duyệt.
docker build --pull -t local/rootless-api:lab .

# READ-ONLY — xem metadata và default user.
docker image inspect local/rootless-api:lab \
  --format '{{.Config.User}} {{.Os}}/{{.Architecture}}'
~~~

For Podman, adjust the build command to match your installed CLI/version. The `lab` tag is local-only; real releases require immutable digests, provenance, and signing policies. Replace the base image placeholder with a real vetted digest before building.

### 7.5. Checking the Image Before Running

~~~bash
# Các lệnh đọc/scan cần image và scanner đã được duyệt.
syft local/rootless-api:lab -o cyclonedx-json
grype local/rootless-api:lab
docker image inspect local/rootless-api:lab \
  --format '{{.Id}} {{json .RepoDigests}}'
~~~

SBOMs/scans are snapshots tied to tool versions and vulnerability DB timestamps. Document package coverage, OS distro, exclusions, and false-positive triage. Never treat "0 CVEs" as a guarantee against flaws.

### 7.6. Signing and Verifying the Artifact

In a sandbox registry, after pushing via an approved release process:

~~~bash
# MUTATING: ký đúng digest trong registry thử nghiệm bằng key/identity được duyệt.
cosign sign --key /path/to/lab-signing.key \
  registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_PUSHED_DIGEST

# READ-ONLY: xác minh với trust root lấy qua kênh độc lập.
cosign verify --key /path/to/lab-verification.pub \
  registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_PUSHED_DIGEST
~~~

Never use production keys in labs. Key file paths above are placeholders; protecting signing identities, rotation/revocation, and build provenance belong to the supply-chain process. For keyless signing, verify certificate issuers/identities and transparency evidence per policy.

## 8. Running the Application with Rootless Docker

### 8.1. Confirming the Right Daemon/Context

Before creating containers, confirm the Docker client connects to the test user's **rootless daemon**:

~~~bash
# READ-ONLY:
docker context ls
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
~~~

Output should confirm rootless security options/endpoints per your version's docs. If the client points to a rootful socket, halt the Docker lab and consult the platform owner; never switch daemons or edit shared host services yourself.

### 8.2. Launching the Non-Root App on a Rootless Daemon

~~~bash
# MUTATING — chỉ trên Docker rootless sandbox, image đã được duyệt.
docker run --rm -d \
  --name rootless-api-lab \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --tmpfs /data:rw,noexec,nosuid,size=16m,mode=0770,uid=10001,gid=10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  -p 127.0.0.1:18080:8080 \
  local/rootless-api:lab
~~~

`--tmpfs` mount options and cgroup flags may vary by Docker/runtime/kernel; if the rootless daemon reports unsupported flags or fails to apply limits, record the limitation and stay in a safe config. Never drop `--read-only`, add capabilities, or switch to rootful just to force tests to pass. Host port 18080 binds strictly to loopback, never exposed externally.

### 8.3. Checking Behavior

~~~bash
# READ-ONLY/TEST: chỉ gọi loopback host.
curl --fail http://127.0.0.1:18080/healthz
curl --fail http://127.0.0.1:18080/write

# READ-ONLY: inspect trạng thái container.
docker inspect rootless-api-lab \
  --format '{{.State.Status}} {{.Config.User}} {{.HostConfig.Privileged}} {{.HostConfig.ReadonlyRootfs}}'
docker logs rootless-api-lab
~~~

Expected: `/healthz` returns `ok`, `/write` writes the marker into tmpfs `/data`, root filesystem remains read-only, `Privileged=false`, and process user is 10001. `docker inspect .Config.User` shows configured user, not proof of a rootless host daemon; pair it with `docker info` and UID mapping.

### 8.4. Verifying Process UID/GID and Mapping

The sample image includes Python and a shell for inspection:

~~~bash
# READ-ONLY: chạy process quan sát bên trong container.
docker exec rootless-api-lab id
docker exec rootless-api-lab cat /proc/self/uid_map
docker exec rootless-api-lab cat /proc/self/gid_map
docker exec rootless-api-lab grep -E '^(Uid|Gid|CapEff|NoNewPrivs):' /proc/self/status
~~~

If a minimal image lacks `id`/`cat`/`grep`, use an approved debug image in the **same sandbox** or application instrumentation; never install packages into production containers. Interpret mappings alongside the daemon/host user namespace.

### 8.5. Stopping Only the Lab Container

~~~bash
# MUTATING/CLEANUP — chỉ container tên đã tạo ở lab.
docker stop rootless-api-lab
~~~

`--rm` deletes the container upon stop. Never run `docker system prune`, delete unrelated volumes/images, or stop the daemon. Record redacted evidence before cleanup.

## 9. Running the Same Application with Rootless Podman

### 9.1. Confirming Rootless Mode

~~~bash
# READ-ONLY:
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Store.GraphDriverName}}'
podman info --format '{{.Store.GraphRoot}}'
~~~

If templates differ by version, inspect redacted JSON output. Podman typically runs daemonless and rootless under user contexts; never assume every Podman command is rootless if a user runs `sudo podman`.

### 9.2. Running the Image as a Regular User

~~~bash
# MUTATING — chỉ trên host sandbox với Podman rootless đã được kiểm tra.
podman run --rm -d \
  --name rootless-api-lab \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --tmpfs /data:rw,noexec,nosuid,size=16m,mode=0770,uid=10001,gid=10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  -p 127.0.0.1:18080:8080 \
  local/rootless-api:lab
~~~

Podman CLI flags, storage, and network support depend on version and host. If `--memory`/`--cpus` are not enforced, do not record PASS for resource isolation. If port publishing cannot bind loopback, check rootless network backends/host policies; never switch to `--network host` or bind publicly.

### 9.3. Inspecting and Cleaning Up

~~~bash
# READ-ONLY:
podman inspect rootless-api-lab
podman logs rootless-api-lab
podman exec rootless-api-lab id
podman unshare cat /proc/self/uid_map

# MUTATING/CLEANUP:
podman stop rootless-api-lab
~~~

Compare behavior against rootless Docker: UID, mount ownership, cgroup support, network latency, port mapping, logs, image store, and metadata. Never declare one runtime universally "safer" solely because commands succeeded.

## 10. Volume Ownership and Bind Mounts: Where Rootless Most Often Hits Friction

### 10.1. Why File Owners Differ

Process UID 10001 inside a container can map to a subordinate host UID. When mounting a host directory owned by the current user, container user 10001 may lack write permission. With rootless Podman, `podman unshare` lets users inspect/adjust ownership within their allocated user namespace; with rootless Docker, understand the mapping and host permissions. Details vary by runtime, filesystem, and mount mode.

### 10.2. Read-Only Checks

~~~bash
# HOST SANDBOX — READ-ONLY:
id
stat -c '%u:%g %a %n' ./rootless-lab-data

# Podman rootless — READ-ONLY mapping context:
podman unshare id
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

If the folder does not yet exist, create it inside your assigned lab directory first; never use `/var`, `/etc`, another user's home, or production folders.

### 10.3. Permission-Handling Principles

- Determine both container UID/GID and host mapped UID/GID.
- Grant ownership/ACLs solely to the lab's data directory.
- Prefer pre-provisioned volumes with matching UID/GID or verified Kubernetes `fsGroup`/CSI policies.
- Use read-only bind mounts for read-only data.
- Never use `chmod 777` or run containers as root just to write to volumes.
- Avoid `:U` or recursive `chown` on directories outside the lab; some runtimes can rewrite ownership across an entire source tree.

### 10.4. When Volumes Still Cannot Be Written

Check sequentially:

1. Host directory owner/mode/ACLs and SELinux/AppArmor labels.
2. User namespace mappings and supplementary groups.
3. Read-only vs. read-write mount flags, and whether the filesystem supports the needed semantics.
4. Pod `fsGroup`, `fsGroupChangePolicy`, CSI driver, and volume access modes.
5. Rootless storage drivers, network filesystems, and kernel support.

If still failing, record a **compatibility gap**; never open global host permissions or change the security context to `privileged`.

## 11. Kubernetes: Non-Root Pods Do Not Mean Rootless Node Runtimes

### 11.1. Deployment Model

In standard Kubernetes clusters, kubelet and CRI runtimes on worker nodes usually run with elevated host privileges to manage containers. A Pod with `runAsNonRoot: true` and `runAsUser: 10001` proves only that the Pod process runs non-root per config. Claiming a rootless node runtime requires separate evidence covering runtime daemons, user namespaces, node configurations, and support models.

### 11.2. Hardened Pod Manifest

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rootless-api
  namespace: rootless-lab
  labels:
    app: rootless-api
    purpose: rootless-validation
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      imagePullPolicy: IfNotPresent
      ports:
        - name: http
          containerPort: 8080
      env:
        - name: DATA_DIR
          value: /data
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: data
          mountPath: /data
      readinessProbe:
        httpGet:
          path: /healthz
          port: http
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /healthz
          port: http
        initialDelaySeconds: 10
        periodSeconds: 10
  volumes:
    - name: data
      emptyDir:
        sizeLimit: 32Mi
~~~

`fsGroup` and `emptyDir` write permissions must be tested on your Kubernetes distribution/volume implementation; never assume all CSI drivers handle ownership identically. Replace the image digest placeholder with a verified digest. This manifest does not itself create a NetworkPolicy or admission policy.

### 11.3. Server-Side Dry-Run and Review

~~~bash
# READ-ONLY / VALIDATION: API server xác minh schema/admission, không persist Pod.
kubectl -n rootless-lab apply --dry-run=server -f rootless-api.yaml
kubectl -n rootless-lab diff -f rootless-api.yaml
~~~

`--dry-run=server` still invokes authorization/admission webhooks and can emit audit events. Without a namespace/permissions, record `NOT TESTED`; never create production clusters/namespaces yourself. `kubectl diff` can exit non-zero when differences exist—that does not automatically mean the manifest is invalid.

### 11.4. Applying in Sandbox and Observing

~~~bash
# MUTATING: chỉ namespace sandbox đã được cấp quyền.
kubectl -n rootless-lab apply -f rootless-api.yaml

# READ-ONLY:
kubectl -n rootless-lab wait --for=condition=Ready pod/rootless-api --timeout=120s
kubectl -n rootless-lab get pod rootless-api -o wide
kubectl -n rootless-lab get pod rootless-api \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{"\n"}'
kubectl -n rootless-lab logs pod/rootless-api
~~~

Expected: Pod Ready, user 10001, no privilege escalation, no token mount, read-only root filesystem, and data written only to `emptyDir`. If admission rejects the Pod, that is prevention evidence; never lower the Pod Security baseline.

### 11.5. Cleaning Up the Pod

~~~bash
# MUTATING/CLEANUP — chỉ object của bài lab.
kubectl -n rootless-lab delete pod rootless-api --wait=true
~~~

Never delete the namespace, NetworkPolicy, service accounts, or unrelated workloads. Capture evidence and confirm with owner before cleanup.

## 12. Secrets and Workload Identity When Running Non-Root

### 12.1. Rootless Does Not Protect Secrets the Process Can Read

If UID 10001 has permission to read a mounted secret, the UID 10001 process and any code executing inside it can read it too. Rootless is not a secret-isolation mechanism. Constrain:

- Which secrets are granted to the workload and why.
- Mount paths/file modes/owners; exclude containers in the Pod that do not need them.
- KSA/cloud identity permissions and token audiences/lifetimes.
- Egress, access auditing, and secret rotation.
- Keeping tokens out of argv, environment dumps, exception logs, and build layers.

### 12.2. Never Put Secrets in Dockerfiles

Do not use:

~~~dockerfile
# ANTI-PATTERN — không làm theo:
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN
~~~

Build args/environment variables can surface in build metadata/layers/logs or be read by anyone with image/runner access. Use approved build-system secret mounts during real builds; inject runtime secrets via secret managers/CSI/projected volumes per policy. Keep real secrets out of labs.

### 12.3. Sample Secret Mount in Kubernetes

If a workload genuinely needs a credential file, use a managed Secret/CSI provider; the example below illustrates structure only and **contains no real data**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rootless-secret-example
  namespace: rootless-lab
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
    - name: app
      image: registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: app-credential
          mountPath: /run/app-credential
          readOnly: true
  volumes:
    - name: app-credential
      secret:
        secretName: rootless-lab-placeholder
        defaultMode: 0440
~~~

The Secret object `rootless-lab-placeholder` must be provisioned separately by an authorized owner with a **fake value**, or the manifest used for review only. Verify UID/GID and `fsGroup` allow the process to read the exact file without exposing it to other containers. Kubernetes Secrets are base64-encoded by default in API representation; base64 is **not encryption**. Control-plane encryption at rest/KMS, RBAC, and auditing are required.

### 12.4. Rootless and Secret File Permissions

User namespace mapping can make host file ownership differ from the UID shown inside. If a CSI driver/secret volume does not support ownership changes or `fsGroup`, log the limitation. Never copy secrets into host home directories to work around permissions. Use provider-supported mount modes, read-only access, and rotation.

## 13. NetworkPolicy and Rootless Networking Behavior

### 13.1. Network Isolation Is Independent of Rootless

Rootless runtimes may use user-space network stacks, NAT, or helpers; Kubernetes NetworkPolicy is enforced by the cluster's CNI plugin. They operate at different layers:

- Rootless port publishing controls how user-space runtimes expose host ports.
- NetworkPolicy controls Pod traffic per CNI-supported semantics.
- Host/cloud firewalls govern host/VPC layers.
- Application authentication governs who may invoke APIs.

Never substitute one layer for the others.

### 13.2. Example Default-Deny and Single-Source Allow NetworkPolicy

Illustrative manifest for a lab namespace with a test-client Pod labeled `role: lab-client`; requires a NetworkPolicy-capable CNI:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rootless-api-restricted
  namespace: rootless-lab
spec:
  podSelector:
    matchLabels:
      app: rootless-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: lab-client
      ports:
        - protocol: TCP
          port: 8080
  egress: []
~~~

This policy isolates the API Pod from unselected ingress and blocks all egress. Test the source Pod, namespace, and CNI enforcement; the existence of a NetworkPolicy object does not prove dataplane enforcement. DNS is unnecessary if the app makes zero external hostname calls; if DNS or another dependency is needed, add narrow egress rules solely to approved resolvers/services.

### 13.3. Low Ports in Rootless

A rootless app should listen on port 8080 inside the container. Reverse proxies/Services/Gateways can expose ports 80/443 externally under platform privileges; the app process itself rarely needs to bind privileged ports. With rootless Docker, publish a high host port such as 18080 in labs. Do not grant `CAP_NET_BIND_SERVICE` merely to listen on port 80 when a high port fits the architecture.

### 13.4. Network Tests

Positive test: Authorized lab-client Pod reaches the API service on the allowed route/port. Negative test: A Pod without the allowed label cannot connect. Use synthetic data within the lab namespace only. Record CNI name/version, policy state, test Pod UID/IP, and observed outcomes. Never run external scanners or target public destinations.

## 14. Runtime Security and Observability for Rootless Workloads

### 14.1. Signals to Observe

| Signal | Question |
|---|---|
| Process UID/GID | Running under expected UID 10001 and mapping? |
| Capabilities/NoNewPrivs | Capabilities dropped and privilege escalation blocked? |
| Mounts | Root filesystem read-only? Only needed volumes writable? |
| Runtime mode | Rootless Docker/Podman vs. rootful + non-root process? |
| Resources | Are cgroup/CPU/memory/PID limits actually enforced? |
| Network | Port bind scope, egress, NAT/flow logs, and policy verdicts? |
| Image identity | Digest/signature/provenance match approved release? |
| Events | Restarts/OOM/permission denied, seccomp/AppArmor/SELinux denials? |
| Node | Kernel/CRI version, node pool, sensor coverage, and patch state? |

### 14.2. Kubernetes Observation Commands

~~~bash
# READ-ONLY:
kubectl -n rootless-lab get pod rootless-api -o wide
kubectl -n rootless-lab describe pod rootless-api
kubectl -n rootless-lab get pod rootless-api -o jsonpath='{.status.containerStatuses[0].imageID}{"\n"}'
kubectl -n rootless-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,KERNEL:.status.nodeInfo.kernelVersion'
~~~

Pod specs express intent; status/events/nodes reflect observed state.

### 14.3. Logs and Process Inspection

~~~bash
# READ-ONLY:
kubectl -n rootless-lab logs pod/rootless-api
kubectl -n rootless-lab get pod rootless-api -o jsonpath='{.spec.securityContext}{"\n"}'
kubectl -n rootless-lab get pod rootless-api -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'
~~~

Never run `kubectl exec` in production just to check `id` or dump `/proc`. In labs, use approved debug commands; if an image lacks a shell, leave the image unmodified and use runtime instrumentation or a separate debug workload rather than adding packages/privileges to production apps.

### 14.4. Runtime Alerts Do Not Replace Auditing

Falco/Tetragon/EDR observe configured process/file/network signals; Kubernetes API audit records API calls; app logs record business identities. During investigations, correlate:

- Pod UID, container ID, node, `imageID`.
- Process UID/GID, capabilities, redacted parent/command.
- Kubernetes user/serviceaccount, audit request, and response.
- NetworkPolicy/CNI flows, destinations, and verdicts.
- Synchronized timestamps, event sources, and sensor/ruleset versions.

Never assume rootless blocked an action simply because no alert fired. Rootless mainly reduces privileges; detection must be engineered and tested independently.

## 15. Evaluating Limits Layer by Layer

### 15.1. Compatibility/Operational Matrix

| Layer | Common Limit | How to Evaluate |
|---|---|---|
| UID/GID | Mapping, subordinate ranges, volume ownership | `uid_map`, `gid_map`, file owner/mode tests |
| Filesystem | OverlayFS/FUSE, NFS/network FS, quotas/inodes | Storage driver, mount behavior, write/restore tests |
| Cgroups | cgroup v1/v2, systemd delegation, metrics | Effective limits/cgroup counters and controlled tests |
| Network | slirp4netns/pasta/RootlessKit, NAT/MTU/DNS/ICMP | Loopback/cluster tests, latency/flow evidence |
| Ports | Host privileged ports, port forwarding | Listen on high port, reverse proxy, bind tests |
| Devices | GPU/USB/block/FUSE/device plugins | Vendor support + dedicated sandbox |
| Kernel | Shared host kernel, user namespace behavior | Patch state, sandbox/VM decision |
| Observability | Metadata mapping, eBPF hooks, host agent privileges | Falco/Tetragon/EDR support matrix |
| Orchestration | RuntimeClass, CRI, node handlers, admission | Node inventory + observed Pod placement |
| Operations | User session/daemon lifecycle, reboots, log rotation | systemd/user service runbook, restart/recovery tests |

### 15.2. When Rootless May Be Unsuitable

- Apps forced to bind privileged host ports without a reverse proxy.
- Workloads needing host networking, host PID, kernel modules, or host runtime sockets.
- Device/GPU/accelerator drivers unsupported in rootless mode by the vendor.
- Storage/CSI/NFS semantics incompatible with user namespace ownership.
- Resource quotas unenforced due to missing cgroup delegation.
- Runtime sensors/observability incompatible with the chosen sandbox setup.
- Legacy apps requiring root-filesystem writes or root startup to fix permissions.

These are **compatibility gaps**, never excuses to automatically grant elevated privileges. Refactor the app/image, change mounts, use sidecars/proxies, dedicated nodes, sandboxes/VMs, or time-bound exceptions with owners and compensating controls.

### 15.3. Architectural Decision Matrix

| Workload | Starting Choice | When a Stronger Boundary Is Needed |
|---|---|---|
| Trusted internal stateless API | Non-root process + rootless runtime if supported | If host integration or compatibility fails, use hardened controlled rootful runtime |
| CI jobs running team-owned code | Rootless builder/runtime + ephemeral workspace | Untrusted pull-request code: isolate runner/VM, short-lived credentials |
| Third-party plugins | Non-root + no privileges + restricted egress | Hostile multi-tenant: gVisor/Kata/VMs/dedicated nodes |
| GPU inference | Per vendor device/runtime support | Dedicated GPU nodes/VM isolation and least-privilege device access |
| Legacy daemon | Refactor startup/privileges first | Temporary exception, segmented node pool, migration deadline |

### 15.4. Rootless Is Not a Compliance Goal in Itself

A "100% rootless" mandate can breed broad exceptions, destabilize workloads, or push operators to add privileges to mask failures. Judge outcomes by risk reduction and evidence: how much host-root dependency was removed, whether app identity is sound, whether files/networks/resources are bounded, whether the kernel boundary fits, and whether operations remain sustainable.

## 16. Resource Controls and Cgroup Limits

### 16.1. Distinguishing Requests, Limits, and Runtime Enforcement

- Kubernetes `requests` guide scheduling/capacity planning; they do not cap runtime CPU/memory.
- Kubernetes `limits` are enforced by kubelet/runtime/kernel via cgroups depending on resource type and config.
- Docker/Podman `--memory`, `--cpus`, `--pids-limit` require host/runtime support; rootless mode may be constrained by cgroup delegation.
- A Ready Pod does not prove resource limits are enforced.

### 16.2. Non-Intrusive Resource Observation

~~~bash
# READ-ONLY: quan sát trong thời gian lab đã duyệt.
docker stats --no-stream rootless-api-lab
podman stats --no-stream rootless-api-lab
kubectl -n rootless-lab top pod rootless-api
kubectl -n rootless-lab describe pod rootless-api
~~~

`kubectl top` requires a metrics pipeline; missing metrics do not prove resource controls are off. Compare declared limits, runtime/cgroup evidence, and observed usage. Never trigger memory exhaustion or CPU floods on shared hosts.

### 16.3. Cgroup Evidence

In Linux containers, cgroup files may be v1 or v2 with paths determined by runtime/mount layout. Use approved instrumentation/metrics to inspect:

- Effective memory max/current and memory events.
- CPU quota/period or `cpu.max` in cgroup v2.
- PID limit/current and fork failures.
- Cgroup delegation owner and subtree controllers.

Never hardcode a path like `/sys/fs/cgroup/...` across all distros. Check cgroup namespaces, mount layouts, and runtime docs; never mount the host cgroup tree into apps for debugging.

### 16.4. When Cgroup Delegation Is Missing

If a rootless daemon cannot enforce memory/CPU/PID limits:

1. Record exact runtime/host/kernel/cgroup versions.
2. Record requested flags and actual warnings/errors.
3. Mark resource isolation `FAIL` or `INCONCLUSIVE` per evidence.
4. Ask the platform owner to evaluate systemd delegation/cgroup v2 in the sandbox.
5. If requirements cannot be met, pick another node/runtime mode or a bounded risk exception.

Never drop limits in production just to let the app start and report PASS.

## 17. Supply Chain and Runtime Admission in One Workflow

### 17.1. Minimum Control Chain

~~~text
Source review
    |
    v
Build from approved base image digest
    |
    v
SBOM + vulnerability scan + license review
    |
    v
Sign image digest + provenance/attestation
    |
    v
Push to protected registry (least-privilege identity)
    |
    v
Admission verifies approved signer/digest
    |
    v
Rootless runtime or non-root Pod with hardening
    |
    v
Runtime identity/resource/network/volume monitoring
    |
    v
Incident response + observed imageID inventory
~~~

Rootless replaces none of the supply-chain steps. A malicious image can still run under UID 10001 and read whatever data UID 10001 can reach. Organizations still need digest pinning, signer/provenance verification, CVE scanning/triage, and blocking non-compliant deployments.

### 17.2. Pre-Execution Evidence

| Gate | Evidence | Insufficient If Only |
|---|---|---|
| Source | Commit/review and build identity | Repo/branch name |
| Image | OCI digest and platform manifest mapping | Mutable tag |
| SBOM | SBOM bound to exact digest/platform | SBOM from another tag |
| Vulnerability | Scanner version/feed timestamp and triage | "0 CVEs" without scope |
| Signature | Verified against trusted signer/issuer | Signature from unverified key |
| Runtime | Rootless daemon or non-root Pod evidence | Dockerfile `USER` alone |
| Admission | Sandbox policy allow/deny tests | Manifest YAML containing policy object |
| Runtime status | Observed Pod/container `imageID` | Desired image field |

### 17.3. CI and Runtime Privileges Must Stay Separate

- CI builders may push/sign artifacts within assigned repo scopes; never read production secrets or alter cluster policies.
- Runtime pull identities only pull; never push/delete/retag.
- Workload identities call only required APIs/data; never deploy, sign images, or administer KMS.
- Admission verifiers read trust policies and allow/deny; policy edits require separate approval.

### 17.4. Never Embed Secrets in Images

Build/runtime secrets must flow through approved secret managers or secret volumes. Rootless processes still read any secret permitted by UID/GID/mounts; removing host-root access does not eliminate app-level access. Audit who creates/rotates/revokes credentials and retain redacted command logs.

## 18. Rollout, Health, and Rollback for Rootless Workloads

### 18.1. Pre-Deployment Checks

- Image digest pinned and signature/provenance verified.
- Pod non-root, `allowPrivilegeEscalation: false`, dropped capabilities, seccomp, and read-only root filesystem.
- Volume ownership tested with the real UID/GID.
- App listens on a high port; Service/Gateway exposes per platform policy.
- NetworkPolicy opens only needed dependencies.
- Readiness/liveness tuned; startup/shutdown need no root hooks.
- CPU/memory/PID limits proven effective.
- Secrets/ServiceAccounts narrowly scoped.

### 18.2. Rollout Health Does Not Equal Security Pass

Deployment `Available` proves the controller has Ready Pods matching declared conditions; it does not prove:

- The runtime daemon is rootless.
- UID/GID mappings match intended host IDs.
- Cgroups enforce limits.
- CNI enforces NetworkPolicies.
- The image digest matches the right signer.
- Secrets are unleaked.

Acceptance requires technical evidence at every layer.

### 18.3. Rollback May Not Restore a Safe State

Rolling back an image can revert to an older release running as root, carrying CVEs, secrets, or incompatible dependencies. Before rolling back:

1. Confirm the previous digest remains approved and supported.
2. Check Pod security context, volume ownership, and data/schema compatibility.
3. Never revert to privileged/root just to resolve permissions.
4. If no safe image exists, prefer forward fixes/containment per incident plan.
5. Reconcile GitOps desired state with actual Pod `imageID`s post-change.

## 19. Evaluating Performance and Operations in Rootless

### 19.1. Benchmark with Real Workloads

Measure in sandboxes of the same host class using the same image digest:

| Metric | Comparison |
|---|---|
| Startup time | Cold start vs. warm start |
| CPU overhead | Idle, steady-state, and request peaks |
| Memory overhead | Daemon/runtime + app + network helper |
| Network | Throughput, latency, DNS, source IP/NAT |
| Storage | Pull/unpack, overlay copy-up, volume I/O |
| Resource controls | CPU throttling, memory limits, PID enforcement |
| Operability | Restarts/reboots, logs, metrics, supportability |

Comparisons require repeated samples, warm/cold separation, and realistic workload profiles; never claim rootless is slower or faster from a single measurement.

### 19.2. Daemon and User Session Lifecycle

Rootless Docker often runs as a user service/session. User logout, reboot, user-service restarts, or unconfigured lingering can change daemon/container lifecycles relative to rootful system services. Verify service manager configs, startup/restart policies, log rotation, storage path ownership, and recovery. Never enable lingering or create system services on unauthorized hosts.

### 19.3. Storage Quotas and Disk Exhaustion

Rootless storage often lives under home/user storage areas; user disk quotas and inode exhaustion can break builds/pulls/runs. Monitor graph root usage, disk/inode metrics, cleanup policies, log volumes, and retention. Never run host-wide prunes; clean up only owned lab resources.

### 19.4. Rootless Networking May Alter Semantics

If an app depends on client source IP, UDP, ICMP, multicast, MTU, or host-network behavior, test specifically against the active backend (RootlessKit/slirp4netns/pasta) and version. Never assume rootless port forwarding preserves all packet metadata. Where source identity matters, use protected proxy headers/identity-aware gateways rather than trusting post-NAT IPs.

## 20. Scorecard and Decision Criteria

### 20.1. Illustrative 100-Point Rubric

| Criterion | Weight | PASS Evidence |
|---|---:|---|
| Rootless runtime mode and identity | 20 | Daemon/runtime mode, user namespace mapping, and process UID/GID verified |
| Image/supply-chain | 15 | Digest, SBOM, scan/triage, signature/provenance verified |
| Privilege hardening | 15 | Non-root, dropped capabilities, `no-new-privileges`, seccomp, read-only rootfs |
| Volumes/secrets | 10 | UID/GID ownership, secret scope, read-only mounts, and rotation |
| Network exposure | 10 | High/loopback ports, NetworkPolicy/CNI tests, egress scope |
| Resource enforcement | 10 | Effective cgroup/CPU/memory/PID limits |
| Observability/IR | 10 | Logs/events, `imageID`, node/runtime, owner, and incident path |
| Compatibility/operations | 10 | Storage/network/device/session/DR limits tested or mitigated |
| **Total** | **100** | |

### 20.2. Never Offset Hard Failures with Points

Examples of hard failures:

- Runtime reported as rootless while the client actually talks to a rootful daemon without an exception.
- App requires UID 0/`privileged`/`hostPath`/runtime socket without approval.
- Image digest/signature fails verification per policy.
- Mandatory resource limits are unenforced.
- Secret/volume access exceeds scope.
- Rootless networking exposes the app publicly against expectations.

A hard failure yields `FAIL` or `HOLD` regardless of weighted score. Use `INCONCLUSIVE` when evidence is missing; never self-mark PASS.

### 20.3. Workload Decision

| Outcome | Decision |
|---|---|
| All hard gates pass, high score, no major gaps | `PASS` within tested scope/versions |
| Minor limits with compensating controls, owner, and expiry | `CONDITIONAL` |
| Unacceptable hard failure | `FAIL` |
| Missing permissions/tools/evidence or unexecuted tests | `INCONCLUSIVE` / `NOT TESTED` |

Rootless is **one control** in the overall picture. Final assessments must weigh workload sensitivity, data classification, multi-tenancy, kernel boundaries, and long-term operability.

## 21. Integrated Exercises: Labs A–N

> **General Rules:** Use only authorized sandbox hosts/clusters/registries and dedicated namespaces. Commands labeled MUTATING create/delete resources or run containers; run them strictly in labs. Never install rootless daemons on shared hosts, edit subordinate IDs, alter sysctl/cgroup delegation, switch Docker contexts on production, create privileged Pods, mount `hostPath`/runtime sockets, or read real secrets. Image digest/registry references in examples are placeholders that must be replaced with approved artifacts. Without tools/permissions, record `NOT TESTED` and complete via tabletop; never raise privileges to clear errors.

### Lab A — Distinguishing Rootless Runtime from Non-Root Process

**Objective:** Demonstrate that three commonly conflated concepts are distinct.

**Scenario:** Three hypothetical setups:

| Case | Docker Daemon | Dockerfile/Pod Process |
|---|---|---|
| A | Rootful | `USER 10001` |
| B | Rootless Docker | `USER 10001` |
| C | Rootful + `userns-remap` | UID 0 inside container user namespace |

**Tasks:**

1. Distinguish daemon privileges, process UID, and user namespace mapping.
2. Identify which case runs a rootless daemon.
3. Explain why Case A still lowers process privileges despite a rootful daemon.
4. Explain why Case C does not equal rootless Docker.
5. List evidence required before labeling a workload.

**Answer:** Only Case B is a rootless Docker daemon. A is a non-root app on a rootful daemon. C remaps container IDs while keeping a rootful daemon. **PASS:** Learner never infers rootless solely from Dockerfile `USER` or `runAsNonRoot`.

### Lab B — Host/Runtime Preflight Without Installing or Altering Daemons

**Objective:** Confirm a rootless runtime already exists before launching apps.

~~~bash
# READ-ONLY:
docker context ls
docker info --format '{{json .SecurityOptions}}'
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Store.GraphDriverName}}'
~~~

**Tasks:**

1. Record CLI versions, context/endpoint, and runtime mode.
2. If Docker client points to a rootful socket, halt the Docker lab and inform the platform owner.
3. If Podman returns `false` or is absent, never substitute `sudo podman`.
4. Record storage driver and rootless network backend if reported by the tool.
5. Note unverified host prerequisites: subordinate IDs, cgroup v2/delegation, overlay/FUSE, user services.

**Expected:** Preflight record states clear runtime mode or `NOT AVAILABLE`. **PASS:** Neither installs, switches daemons, nor edits host configs during this lab.

### Lab C — Observing UID/GID Mappings

**Objective:** Read actual mappings instead of guessing from container UIDs.

~~~bash
# READ-ONLY: host user namespace của Podman rootless.
podman unshare id
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map

# READ-ONLY: trong container lab đang chạy.
podman exec rootless-api-lab id
podman exec rootless-api-lab cat /proc/self/uid_map
podman exec rootless-api-lab cat /proc/self/gid_map
~~~

**Tasks:**

1. Record inside-container UID/GID and mapping ranges.
2. Explain why UID 0 inside a container user namespace is not automatically host UID 0.
3. Compare process UID 10001 against the mapped host UID.
4. Determine whether the mapping spans a subordinate range or a single slice.
5. Do not edit `/etc/subuid`/`/etc/subgid` in the lab.

**Expected:** Mapping evidence and runtime-specific interpretation. If Podman/container is absent, `NOT TESTED`; never create host mappings yourself.

### Lab D — Building a Non-Root Image, SBOM, and Vulnerability Scan

**Objective:** Produce an artifact with clear identity before running rootless.

**Tasks:**

1. Create `app.py` and Dockerfile from Section 7 inside a dedicated lab workspace.
2. Replace the base image placeholder with an approved digest.
3. Build locally in the Docker/Podman sandbox.
4. Inspect `.Config.User`, OS/architecture, and image ID.
5. Generate an SBOM with Syft and scan with Grype (or approved tool).
6. Record tool versions, vulnerability DB timestamp, findings/exclusions, and digest.
7. If a sandbox registry exists, push and sign the digest with a lab identity; verify via an independent trust root.

~~~bash
# MUTATING: chỉ build image local trong sandbox.
docker build --pull -t local/rootless-api:lab .

# READ-ONLY:
docker image inspect local/rootless-api:lab \
  --format '{{.Config.User}} {{.Os}}/{{.Architecture}} {{.Id}}'

# READ/SCAN:
syft local/rootless-api:lab -o cyclonedx-json
grype local/rootless-api:lab
~~~

**Expected:** Image process user is `10001:10001`; SBOM and scan bind to the exact image. **PASS:** Zero embedded secrets; image digest/source recorded. If scanner DB is stale or base digest unapproved, record `INCONCLUSIVE`.

### Lab E — Running Rootless Docker and Verifying Behavior

**Objective:** Run the app as a non-root process on a rootless daemon.

**Tasks:**

1. Confirm rootless Docker context/daemon per Lab B.
2. Run the rootless Docker command from Section 8 on the verified local image.
3. Call `/healthz` and `/write` via `127.0.0.1:18080`.
4. Inspect `.Config.User`, `.HostConfig.Privileged`, `.HostConfig.ReadonlyRootfs`.
5. Read UID/GID mappings and inspect the process.
6. Confirm `/data` is writable while the root filesystem remains read-only.
7. Stop only the lab container.

**Expected:** UID 10001, `Privileged=false`, read-only rootfs, fake marker created, loopback-only port. If tmpfs/cgroup/network options are unsupported, record limitations rather than relaxing security.

### Lab F — Running Rootless Podman and Comparing

**Objective:** Compare rootless Docker and Podman behaviors.

**Tasks:**

1. Verify rootless Podman and storage driver.
2. Run the exact same image digest using Section 9's command.
3. Call health/write endpoints on the assigned loopback port.
4. Inspect process UID/GID, mount ownership, capabilities, and rootfs.
5. Measure startup, CPU/memory, network latency, and logs.
6. Clean up only the lab container.

**Expected:** Both runtimes can run the app when host/config match, though storage/network/cgroup behavior may differ. **PASS:** Comparison table includes versions and evidence; never broadly claim one runtime is always safer.

### Lab G — Volume Ownership and Permission Boundaries

**Objective:** Diagnose UID-mapping permission errors without opening host permissions.

~~~bash
# MUTATING: chỉ tạo thư mục trong workspace lab hiện tại.
mkdir -p ./rootless-lab-data

# READ-ONLY:
id
stat -c '%u:%g %a %n' ./rootless-lab-data
podman unshare id
podman unshare cat /proc/self/uid_map
~~~

**Tasks:**

1. Bind-mount the lab folder to `/data` in a non-root sandbox container.
2. Attempt to write the fake marker and record the exit code/permission error.
3. Reconcile host directory owner/mode with UID/GID mappings.
4. If using Podman, evaluate preparing ownership within the user namespace **strictly for the lab directory** per runtime docs.
5. Compare with `tmpfs` or pre-provisioned volumes holding matching UID/GID.
6. Never use `chmod 777`, `:U` on shared directories, or recursive `chown` outside the lab.

**Expected:** Distinguish volume mount failures from rootless runtime failures. **PASS:** Exact root cause and narrow remediation identified; if lacking permissions, `NOT TESTED`.

### Lab H — Non-Root and Hardened Kubernetes Pod

**Objective:** Deploy a non-root Pod process in a sandbox cluster.

**Tasks:**

1. Review Section 11's manifest and replace the digest placeholder.
2. Run server-side dry-run and inspect diff.
3. Apply in the authorized `rootless-lab` namespace.
4. Wait for Pod Ready; record Pod UID/node/`imageID`.
5. In the lab, run `kubectl exec` strictly to verify `id` and `/proc/self/uid_map`; if the image lacks a shell, use approved instrumentation.
6. Call `/healthz` and `/write` via Service/test client.
7. Verify `runAsNonRoot`, `runAsUser`, `allowPrivilegeEscalation`, dropped capabilities, seccomp, and read-only rootfs.
8. Delete only the lab Pod after capturing evidence.

**Expected:** Pod process runs as UID 10001 with no token mount. **Never infer rootless node runtime** from the Pod spec. If admission rejects it, preserve the policy and record prevention evidence.

### Lab I — NetworkPolicy Positive/Negative Tests

**Objective:** Prove only the test-client may reach the API in the lab namespace.

**Tasks:**

1. Confirm CNI supports NetworkPolicy and inspect existing policies.
2. Apply Section 13's policy in the authorized lab namespace.
3. Create or reuse an approved-image test-client Pod labeled `role: lab-client`.
4. Positive test: permitted client reaches `/healthz`.
5. Negative test: Pod lacking the label cannot reach `/healthz`.
6. Record CNI name/version, policy state, test Pod UID/IP, and observed outcomes.
7. Clean up test-client and policy within scope.

**Expected:** Exact selector allowed; outside sources denied. If CNI does not enforce or permissions are missing, `INCONCLUSIVE`; never open public egress.

### Lab J — Cgroup/Resource Limits and Enforcement

**Objective:** Avoid mistaking accepted CLI flags for enforced limits.

**Tasks:**

1. Capture `docker stats` or `podman stats` and Kubernetes metrics if available.
2. Compare declared limits against actual cgroups/metrics.
3. Record runtime/kernel/cgroup versions and systemd delegation status provided by the platform owner.
4. Verify PID limits and memory/CPU controls using supported telemetry/counters.
5. Never run stress tests, OOM triggers, or fork floods on shared hosts.
6. If cgroup enforcement is missing, record `FAIL` or `INCONCLUSIVE`, proposing alternate sandbox/node configs.

**Expected:** Evidence separates declared vs. effective resource controls. **PASS:** Limits backed by verified telemetry; zero destructive stress tests.

### Lab K — Secret Volume and Least-Privilege Workload Identity

**Objective:** Verify a non-root process reads only a fake credential file without widening permissions.

**Tasks:**

1. Create a Secret containing only fake value `RV_LAB_ONLY_FAKE` in the sandbox namespace.
2. Use Section 12's sample manifest with read-only mount and `automountServiceAccountToken: false`.
3. Confirm the Pod runs as UID 10001 and the volume mounts at the exact path.
4. Use `test -r`/`stat` to check file readability without printing the secret value to logs.
5. Confirm the process cannot read secrets in another namespace.
6. Clean up Pod and synthetic Secret per owner.

**Expected:** Authorized UID reads the exact fake file; no API token auto-mounted. If CSI/volume ownership is incompatible, log the limitation; never run as root to read secrets.

### Lab L — Runtime Identity, Logs, and Detection

**Objective:** Correlate a benign process with runtime telemetry.

**Tasks:**

1. Verify Pod `imageID`, UID, node, and container ID.
2. In the lab namespace, run one `kubectl exec` invoking a shell strictly to print `ROOTLESS_LAB_ONLY`.
3. If Falco/Tetragon/EDR is installed on the node, inspect the process event per approved rules/policies.
4. Distinguish Kubernetes API audit `pods/exec` from kernel process execution events.
5. Record raw events, rule/version, timestamp, and alert delivery if present.
6. Run an appropriate negative control, e.g., binary `/bin/true` not matching a shell-only rule.
7. Never run exploits/escapes or stop/tamper with sensors.

**Expected:** Mark PASS only for telemetry layers with real evidence; if no sensor exists, `NOT TESTED`. Rootless does not replace detection.

### Lab M — Assessing Network, Storage, and Operational Limits

**Objective:** Document compatibility gaps for specific hosts/runtimes.

**Tasks:**

1. Measure startup/cold pull and warm start in the sandbox.
2. Record storage driver, graph root, filesystem, quotas, and inode evidence.
3. Compare rootless network latency/throughput against a same-host-class baseline.
4. Confirm low host ports are never opened directly; use high/loopback ports or reverse proxies.
5. Test DNS, source IP/NAT, and NetworkPolicy behavior if required by the workload.
6. Review user service/daemon lifecycle per host-owner runbook; never enable lingering or alter systemd services.
7. Record unsupported or untested device/GPU/CSI features.

**Expected:** Compatibility matrix and known limitations without altering host configs in the lab. **PASS:** Every gap has an owner/mitigation, or the workload is routed to a better-fitting runtime.

### Lab N — Capstone: Evaluating and Deciding on Rootless Deployment

**Context:** An internal data-processing API has:

- A Python base image, an application image, and a private registry.
- A Docker/Podman developer sandbox and a Kubernetes cluster.
- One volume writing synthetic data, one fake secret file, one internal Service.
- One Linux node pool; the workload needs no GPUs, host networking, or privileged operations.

**Mandatory Tasks:**

1. Draw a threat model: host daemon, user namespace, app UID, volumes, network, registry, and kernel boundary.
2. Pin base/application image digests; build a non-root image, generate an SBOM, and scan.
3. Verify signature/provenance against a trusted identity if a sandbox registry exists.
4. Run rootless Docker or rootless Podman, proving daemon mode and UID/GID mappings.
5. Verify read-only rootfs, dropped capabilities, `no-new-privileges`, and volume ownership.
6. Measure loopback port publishing, cgroup/resource controls, and network behavior.
7. Deploy a non-root Kubernetes Pod in a sandbox namespace; verify Pod UID/node/`imageID`.
8. Test NetworkPolicy positive/negative paths and secret mounts with synthetic data.
9. Inspect runtime events/alerts if sensors are present.
10. Document incompatible features (storage, cgroups, networking, GPU/devices, host integration).
11. Compare against hardened rootful runtimes or sandboxes/VMs where rootless falls short.
12. Score the 100-point scorecard, highlighting hard gates and residual risks.
13. Write a `PASS`, `CONDITIONAL`, `FAIL`, or `INCONCLUSIVE` decision within scope.
14. Preserve evidence, clean up only lab resources, and assign owners to gaps.

**Outputs:** Architecture diagram, Dockerfile/Pod manifest, image digest/SBOM/scan, rootless mode evidence, UID/GID maps, runtime/Pod inspection, volume/network/resource test results, compatibility matrix, scorecard, and decision record.

**PASS Criteria:** Clear distinction between rootless runtimes and non-root Pods; zero privileged modes/host mounts/real secrets; artifact identities reconciled with runtime status; limitations never hidden by widening privileges; unexecuted tests labeled accurately.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A Dockerfile with `USER 10001` means Docker is rootless." | That is a non-root process; the daemon may still be rootful. |
| "Kubernetes `runAsNonRoot: true` makes kubelet rootless." | That is a Pod process-identity policy; node runtimes typically still hold host privileges. |
| "`userns-remap` and a rootless daemon are identical." | Remapping can run under a rootful daemon; a rootless daemon is a different model. |
| "UID 0 inside a container is always host root." | User namespaces can map UID 0 to a subordinate host UID. |
| "UID 10001 inside a container is always host UID 10001." | UID mapping can map it to another host ID. |
| "Rootless stops all container escapes." | Workloads still share the host kernel unless another sandbox/VM boundary exists. |
| "Rootless hides secrets from the application itself." | Processes still read secrets permitted by their identity/mounts. |
| "Rootless replaces seccomp/capabilities/LSM." | These controls are complementary and independent. |
| "Rootless always supports all volumes, NFS, GPUs, and devices." | Storage/device compatibility depends on kernel, runtime, drivers, and vendor support. |
| "`--memory` succeeding means cgroup limits are enforced." | Check effective cgroup values/metrics and runtime support. |
| "If a volume isn't writable, run `chmod 777`." | Inspect UID/GID mappings, ACLs, SELinux, mounts, and CSI semantics. |
| "To open port 80, just add `CAP_NET_BIND_SERVICE`." | Use a high port in the app and a reverse proxy/Service at the platform layer. |
| "Rootless networking behaves identically to rootful bridge networking." | NAT, source IPs, DNS, ICMP, MTU, and performance can differ. |
| "A Pod with `RuntimeClass` guarantees it runs in a sandbox." | Verify handler/node support, Pod placement, and runtime evidence. |
| "Rootless runtime equals VM isolation." | Rootless normally uses user namespaces; VMs/sandboxes provide different boundaries. |
| "A non-root process cannot harm the host." | It can still exploit kernel bugs, consume resources, or corrupt granted volumes. |
| "Signed images need no scanning." | Signatures prove the signer signed the digest, not absence of CVEs. |
| "An image with 0 CVEs is safe." | Scanner coverage/feed freshness and unknown vulnerabilities remain limits. |
| "Pod Ready means rootless and security controls all pass." | Readiness checks only app probes; inspect runtime, identity, mounts, limits, and networking separately. |
| "Zero Falco alerts means rootless blocked the action." | Prevention and detection are separate layers; verify sensor/rule evidence. |
| "Just remove `readOnlyRootFilesystem` so the app runs." | Identify needed write paths and grant narrow volumes/tmpfs instead of opening rootfs. |
| "Testing on Docker Desktop proves all Linux nodes support rootless." | Host OS, kernels, cgroups, virtualization, and runtime backends differ. |
| "Rootless Podman never needs any host setup." | User namespaces, subordinate IDs, and filesystem/network prerequisites may still be needed. |
| "Podman run via `sudo` is still rootless." | `sudo podman` normally uses a rootful context; inspect actual runtime/user mode. |
| "Rootless must be enforced on 100% of workloads." | Decide by threat model, compatibility, compensating controls, and risk acceptance. |
| "If rootless breaks compatibility, raising privileges is the default fix." | Refactor apps, adjust mounts/ports, use proxies/sandboxes/VMs, or time-bound exceptions. |
| "`kubectl top` missing metrics means limits aren't working." | Metrics pipelines may be absent; check other cgroup/runtime evidence. |
| "Rootless daemon restarts/reboots match rootful system services." | User sessions, systemd user services, and lingering alter lifecycle behavior. |
| "Using `hostPath`/runtime sockets in a rootless Pod is fine." | Those mounts can break trust boundaries and expose host privileges. |
| "Rootless is a compliance certification." | It is one control; compliance requires policies, evidence, scope, and complementary controls. |

## 23. Rootless Acceptance Checklist

### 23.1. Identity and Runtime Mode

- [ ] Exact Docker/Podman/runtime versions, endpoints/contexts, and host OS/kernel identified.
- [ ] Rootless daemon/runtime proven with runtime-specific evidence.
- [ ] Container process user/GID proven via runtime/Pod inspection.
- [ ] UID/GID mappings read and saved; container IDs not confused with host IDs.
- [ ] `userns-remap`, rootless daemon, and Kubernetes `runAsNonRoot` clearly distinguished.
- [ ] Subordinate IDs/user namespace prerequisites verified with host owner.

### 23.2. Image and Supply Chain

- [ ] Base image still supported and digest-pinned.
- [ ] Application image declares non-zero UID/GID.
- [ ] SBOM bound to exact digest/platform and vulnerability scan records tool/feed timestamps.
- [ ] Signature/provenance verified against a trusted identity.
- [ ] No secrets embedded in build args, environment variables, layers, or logs.
- [ ] Admission/deploy policies reject images failing trust requirements.

### 23.3. Runtime Privileges and Filesystem

- [ ] Not `privileged`, no `hostPID`/`hostNetwork`/`hostIPC`, no `hostPath`/runtime sockets for apps.
- [ ] Unneeded capabilities dropped; `allowPrivilegeEscalation: false`/`no-new-privileges`.
- [ ] Seccomp/LSM policy appropriate and evidenced.
- [ ] Root filesystem read-only; only required volumes/tmpfs writable.
- [ ] UID/GID volume ownership accurate; zero `chmod 777`.
- [ ] Secrets mounted read-only, narrowly scoped, never printed in logs.

### 23.4. Networking, Resources, and Compatibility

- [ ] High/loopback ports or reverse proxies replace privileged host ports.
- [ ] NetworkPolicy/CNI enforcement verified via positive/negative tests.
- [ ] Rootless network backend, NAT/source IP/DNS/MTU behavior evaluated.
- [ ] CPU/memory/PID limits backed by effective cgroup/runtime evidence.
- [ ] Storage driver, filesystem, quotas/inodes, and volume semantics checked.
- [ ] GPU/device/host integration limits documented; privileges never loosened arbitrarily.
- [ ] User service/daemon lifecycle, reboots, restarts, and logs documented in a runbook.

### 23.5. Kubernetes and Observability

- [ ] Pod `runAsNonRoot`, `runAsUser`, `runAsGroup`, `fsGroup` align with image/volumes.
- [ ] `automountServiceAccountToken: false` when the workload needs no API token.
- [ ] Pod security/admission policies checked via dry-run and lab tests.
- [ ] Node runtime/CRI version recorded; node rootless status never inferred from Pod specs.
- [ ] Observed `imageID` reconciled with desired digest.
- [ ] Falco/Tetragon/EDR/auditing/logging verified where required by workload.
- [ ] Alert/incident owners, event retention, and redaction defined.

### 23.6. Outcomes, Exceptions, and Cleanup

- [ ] Positive/negative tests carry test ID, timestamp, environment, and exit code.
- [ ] Evidence covers runtime mode, UID/GID maps, image digest, Pod/node, resource/network/storage results.
- [ ] Hard failures never offset by weighted scores.
- [ ] `CONDITIONAL` includes compensating controls, owner, scope, and expiry.
- [ ] Unexecuted/unauthorized tests recorded as `NOT TESTED`/`INCONCLUSIVE`.
- [ ] Only lab resources cleaned up; no host-wide pruning or deleting shared resources.
- [ ] Findings assigned owners and deadlines; regression tests scheduled after kernel/runtime/CRI/CNI upgrades.

## 24. Summary

Running applications rootless reduces reliance on host-root runtime privileges, yet **does not turn containers into VMs or replace application security**. Responsible evaluation requires checking every layer:

1. **Runtime:** Is the Docker daemon/Podman actually running rootless, or is only the process non-root?
2. **Identity:** How do UID/GID mappings inside user namespaces map onto the host?
3. **Image:** Are digest, SBOM, CVE scan, and signature/provenance bound to the exact artifact?
4. **Privileges:** Are capabilities, seccomp, `no-new-privileges`, and read-only rootfs enforced?
5. **Data:** Do volumes, ownership, and secrets grant strictly required access?
6. **Network:** Have port exposure, NAT, egress, and NetworkPolicies been tested?
7. **Resources:** Do cgroups/CPU/memory/PID limits actually enforce on this host?
8. **Compatibility:** Are storage, devices, GPUs, kernels, CNIs, telemetry, and lifecycles supported?
9. **Kubernetes:** Never confuse non-root Pods with rootless node runtimes.
10. **Decision:** Does rootless fit this threat model, or are sandboxes/VMs/dedicated nodes needed?

### 24.1. Decision Tree

~~~text
Is the runtime daemon actually rootless?
  NO -> classify as non-root process or userns-remap; do not claim rootless runtime.

Does the app run as a fixed non-root UID/GID?
  NO -> fix the image/application identity first.

Can required mounts, ports, networking and cgroups work without extra privilege?
  NO -> record compatibility gap; refactor or choose a different boundary.

Are image digest, SBOM, scan and signature/provenance verified?
  NO -> do not approve release.

Are secrets, network and resources restricted and observable?
  NO -> add controls or keep workload out of production scope.

Does shared-kernel isolation fit the threat model?
  NO -> assess sandbox/VM/dedicated nodes.

All required evidence available?
  YES -> scoped PASS or CONDITIONAL with owner/expiry.
  NO -> INCONCLUSIVE / NOT TESTED, keep decision open.
~~~

**Acceptance Question for `DEVSECOPS_CONTAINER_SECURITY`:** "Under which UID is the app running, is the runtime daemon truly rootless, which host privileges remain, are volumes/networking/cgroups restricted and measured, is the image verified, and which limits render rootless insufficient?" Answers must rest on evidence from the exact host/runtime/image/version—never on a single flag.

## Official References

1. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): architecture, requirements, and limitations of rootless Docker.
2. [Docker — Rootless mode troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): subordinate IDs, cgroups, networking, and storage.
3. [Docker — Daemon attack surface](https://docs.docker.com/engine/security/): daemon privileges and protecting the Docker API.
4. [Podman — Rootless tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md): user namespaces, subordinate UID/GID, and storage.
5. [Podman — podman-rootless(1)](https://docs.podman.io/en/latest/markdown/podman-rootless.1.html): rootless prerequisites and limitations.
6. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespaces, UID/GID maps, and capability scopes.
7. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): subordinate UID ranges.
8. [Linux man-pages — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): subordinate GID ranges.
9. [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, layers, and digest identity.
10. [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec): runtime configuration and process identity.
11. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, `runAsUser`, capabilities, and seccomp.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted workload policies.
13. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn modes.
14. [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/): CRI and node runtime integration.
15. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime handler selection.
16. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, and cgroup-backed resources.
17. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): volume semantics and `emptyDir`.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress isolation and CNI dependency.
19. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret storage, access, and encryption considerations.
20. [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): node runtime information and lifecycle.
21. [Sigstore Cosign](https://docs.sigstore.dev/cosign/): image signatures/verification.
22. [SLSA](https://slsa.dev/): build provenance and supply-chain integrity.
23. [Syft](https://github.com/anchore/syft): SBOM generation.
24. [Grype](https://github.com/anchore/grype): vulnerability scanning.
25. [gVisor Documentation](https://gvisor.dev/docs/): user-space kernel sandbox architecture.
26. [Kata Containers Documentation](https://katacontainers.io/): VM-based container isolation.

> **Version Limitations:** Rootless Docker/Podman, user namespaces, cgroups v1/v2, systemd delegation, overlayfs/fuse-overlayfs, RootlessKit/slirp4netns/pasta, Kubernetes, CRI, CNI, CSI, and sandbox runtimes vary by OS/kernel/runtime versions. Commands and manifests in this lesson are examples requiring verification against real versions. Never apply verbatim to production without approval and sandbox testing. **Rootless reduces certain host privileges; it does not prove a container cannot be exploited, does not replace VM isolation, and does not itself solve secrets, application security, or supply-chain trust.**
