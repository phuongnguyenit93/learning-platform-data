# Sharing Directories, Sockets, and Credentials from Developer Machines

## 1. Why Can Development Containers Become a Weak Security Boundary?

Docker Desktop, Docker Engine, VS Code Dev Containers, Docker Compose, WSL2, and local Kubernetes give developers a consistent toolchain. Yet a devcontainer environment is often **shared source directories**, forwarded an **SSH agent**, attached the **Docker socket**, and occasionally given kubeconfig or cloud credentials from the developer's machine. Those conveniences can transfer the developer's or daemon's privileges to code running inside the container.

Code inside a container is not necessarily trustworthy. Registry dependencies, postinstall scripts, IDE extensions, task runners, or an unreviewed pull request can execute arbitrary commands. If the container has the entire home directory mounted, it can read sensitive files; if it can connect to the Docker socket, it can control the daemon; if given an SSH agent or kubeconfig, it can exercise identities outside the container.

The lesson **"Sharing Directories, Sockets, and Credentials from Developer Machines"**, belonging to the **Specialized Environments** chapter in module **DEVSECOPS_CONTAINER_SECURITY**, adds protection for build and local development environments to end-to-end container security spanning image design, CVE scanning, SBOMs, registry protection, Linux privilege restriction, secrets, Kubernetes Pod Security, RBAC, runtime monitoring, and incident response.

### Objectives

1. Distinguish bind mounts, volumes, tmpfs, Unix sockets, SSH agent forwarding, BuildKit secrets, and Kubernetes hostPath.
2. Explain why a read-only mount is **not** a mechanism to protect data from being read, and why a **:ro** socket mount does not turn the Docker API read-only.
3. Assess the blast radius of **~/.ssh**, **~/.kube**, **~/.aws**, Git/registry credentials, cloud CLI sessions, and the Docker socket.
4. Identify which real path belongs to the Docker daemon host, Docker Desktop VM/WSL, or Kubernetes node.
5. Design devcontainers/Compose with mount allowlists, non-root UID/GID, short-lived secrets, and minimal networking.
6. Practice safe labs: read-only bind mounts, a harmless mock Unix socket, temporary BuildKit secrets, Kubernetes ConfigMaps, and hostPath admission dry-run.
7. Verify positive/negative tests, troubleshoot errors, monitor, and revoke credentials during incidents.

**Scope:** Run only on authorized test hosts/clusters. Do not mount real Docker/containerd sockets, home directories, or production private keys to attempt exploitation; do not modify production daemons or nodes. Practical shell commands use **appropriate Linux Bash or WSL**, and must be adapted for PowerShell.

## 2. Distinguishing Three Privilege Layers

~~~mermaid
flowchart LR
    H["Laptop / Windows / WSL / macOS"] --> F["Host files and credentials"]
    H --> D["Docker daemon / Desktop VM"]
    D --> C["Dev container"]
    F -->|"Intentional bind mount"| C
    H --> A["SSH agent, cloud/kube identity"]
    A -. "Only when forwarded or mounted" .-> C
    C -. "Docker socket if granted" .-> D
    D --> R["Host/VM mounts, images, networks"]
    H -->|"kubectl HTTPS"| K["Kubernetes API and nodes"]
    K --> P["Pod/volumes"]
~~~

- **Container process identity:** UID/GID, capabilities, mount/net namespaces, seccomp, LSM, and filesystem permissions.
- **Daemon identity:** Docker/containerd can create containers, request mounts, or use host resources visible to the daemon. A rootful Docker daemon typically holds very broad host privileges.
- **Developer/external identity:** SSH agent, personal kubeconfig, cloud IAM, Git/registry logins, and credential stores; these are privileges **outside** the container's Linux UID.

Running a container as **UID 10001** does not automatically disable calling a privileged Docker daemon. Mounting a sensitive file with **readonly** still lets the process read that file. Conversely, not passing secrets or sockets to the container in the first place significantly reduces the blast radius.

### 2.1. Four Questions for Every Mount

1. **Where is the source?** Laptop, Linux host, Desktop VM, remote daemon, or Kubernetes node?
2. **Which principal is allowed?** Which container, which UID/GID, at what time, and which scripts/extensions run?
3. **What do the permissions mean?** Read/write files, connect to a socket, SSH signing, or API calls with tokens?
4. **What is the impact scope if exploited?** Sample files, the whole workspace, host daemon, registry, cluster, or cloud account?

## 3. Resource Sharing Mechanisms and Risks

| Mechanism | Purpose | Risks to check |
| --- | --- | --- |
| **Bind mount** | Share source/config/output directories | Reading/writing host files, mounting wrong path, symlinks, and UID mapping |
| **Named volume** | Cache/dependencies/test database | Data persists after `docker rm`, unintended sharing |
| **tmpfs** | Scratch space without persistence | Process can still read temp data; memory/quota limits |
| **Docker Unix socket** | Call Docker daemon API | Can control daemon, create containers/mounts |
| **SSH agent socket** | Request key signing/authentication | Signing capability can be abused |
| **BuildKit secret mount** | Pass temporary secret to a single `RUN` | Script inside `RUN` can intentionally copy/log/exfiltrate |
| **Environment variables** | Runtime config | Leaked via process inspection/logs/env dumps |
| **Kubernetes ConfigMap/Secret** | App configuration/credentials in Pod | Process with volume can still read secret |
| **Kubernetes hostPath** | Host agents needing node access | Exposes node filesystem/sockets/credentials |
| **Host network endpoint** | Connect to test service on laptop | Exposes host admin APIs when auth/firewall is weak |

### 3.1. Bind Mounts Are Paths from the Daemon Side

Illustrative example only on a test machine with an existing **sample-input** directory:

~~~bash
docker run --rm \
  --network none \
  --mount "type=bind,source=$PWD/sample-input,target=/input,readonly" \
  busybox:1.36 ls -la /input
~~~

The source is resolved on **the host seen by the Docker daemon**, not always the laptop running the CLI (especially when the Docker context points to a remote daemon). The **--mount type=bind** syntax normally requires the source to exist; the shorthand **-v** syntax may unexpectedly create a missing source directory.

**readonly** blocks writes through the mount, **not reads** of mounted data. A process with network access can still transmit contents outward. Another mount of the same data with `rw` permissions can also defeat this control.

### 3.2. Mounting All of Home Expands the Blast Radius

Paths easily shared by mistake:

- **~/.ssh/**: private keys, SSH config, `known_hosts`.
- **~/.kube/config**: Kubernetes contexts, tokens/certificates, or exec credential plugins.
- **~/.aws/**, **~/.config/gcloud/**, **~/.azure/**: cloud profiles/tokens/sessions.
- **~/.docker/config.json**: registry logins or credential helper references.
- **~/.git-credentials**, **~/.netrc**, **.npmrc**, **.pypirc**: Git/package tokens.
- **.env**, IDE settings, local service certificates, and caches.

Not every file holds a plaintext token; some use credential helpers or exec plugins. Still, path info, endpoints, and the ability to exercise the identity remain sensitive. **Mounting home:ro** is no substitute for selecting **a subdirectory free of credentials**.

### 3.3. Named Volumes and tmpfs Are Not Vaults

Named volumes conveniently separate data from the project, yet data can persist after container removal. Tmpfs handles temporary files, yet permitted processes can still read the contents. Do not share volumes between untrusted projects to cache credentials. Maintain separate owners, quotas, retention, and cleanup.

## 4. Docker Socket: Permission to Issue Commands to the Daemon

### 4.1. Sockets Differ from Configuration Files

The Docker CLI can communicate with the Docker daemon over a Unix socket, commonly **/var/run/docker.sock** on Linux. The daemon exposes an API to create/modify/delete containers, attach volumes, and manage images and networking. On rootful Docker Engine, access to the Docker socket typically grants very broad host administrative powers, potentially leading to root-equivalent impact. The **docker** group is therefore a high-privilege principal.

Docker Desktop usually runs the daemon inside a VM; impact on the macOS/Windows host depends on file sharing and integration. **Do not** conclude that because the daemon is inside a VM, attaching the socket is harmless. Rootless Docker reduces host-root privileges, yet the daemon can still control resources owned by the user running the daemon.

### 4.2. Why Is `docker.sock:ro` Not Safe?

~~~yaml
# ANTI-PATTERN: do not apply to untrusted containers.
services:
  unsafe:
    image: busybox:1.36
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Read-only here is a **filesystem mount flag**, not an ACL over Docker API methods. A Unix socket is an IPC endpoint. If socket/UID/GID/LSM permissions allow **connect**, a process can send requests that actively control the daemon. Thus **docker.sock:ro** does not mean read-only Docker API.

**Never `chmod 666` a real Docker socket to fix permission errors.** Likewise, never replace it with a Docker TCP API lacking TLS/mTLS and authentication.

### 4.3. Alternatives

- Untrusted PR build jobs: use isolated, ephemeral builders/runners without mounting the production daemon.
- Devcontainers needing the docker CLI: consider a dedicated/rootless daemon or a scoped build service instead of attaching the socket by default.
- Monitoring: if the Docker API must be used, consider an authenticated adapter with a carefully engineered operation allowlist; avoid proxies that are "read-only" in name only.
- Kubernetes: application Pods must not mount the node's Docker/containerd/CRI sockets.

**A socket holding control authority** is an API capability and must be reviewed like granting admin access, not like bind-mounting a text file.

## 5. SSH Agent Forwarding: Signing Authority Without Copying Keys

An SSH agent typically holds keys or bridges to a hardware key. A container forwarded **SSH_AUTH_SOCK** can ask the agent to perform signing/authentication if socket permissions and agent policy permit. Private key bytes are generally not transferred directly, yet **the capability to exercise the identity** can be abused.

**Mounting ~/.ssh readonly** can expose private key bytes. SSH agent forwarding reduces that risk, yet still grants signing capability to any process within the mount's scope and agent lifetime.

Protect with:

1. Deploy keys or identities **read-only to the exact repository**; separate development keys from production/release keys.
2. Forward only during the specific `RUN` step that needs it; never mount permanently into every container.
3. Use `known_hosts` with verified fingerprints; do not disable host key checking.
4. TTLs, confirmation-on-use, or destination constraints where supported by the agent.
5. Network allowlists/egress proxies and auditing of Git/SSH activity.
6. Never pass production signing/SSH identities into untrusted PR builds.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS build
RUN apk add --no-cache git openssh-client
# known_hosts must be generated from a trusted source with verified fingerprints.
COPY known_hosts /etc/ssh/ssh_known_hosts
RUN --mount=type=ssh,required=true \
    git clone --depth=1 git@github.com:ORG/PRIVATE_REPO.git /tmp/src
~~~

~~~bash
# Only when identity, repo, and Dockerfile are approved.
docker build --ssh default -t private-build-demo:local .
~~~

**Limitation:** A BuildKit SSH mount does not by itself stop code in `RUN` from intentionally using the agent to authenticate to another target permitted by that key. `known_hosts` and build step review remain essential.

## 6. Kubeconfig, Cloud CLI, Registry Logins, and Secret Injection

### 6.1. Kubeconfig Is Credential-Bearing Configuration

**~/.kube/config** can hold cluster endpoints, tokens, certificates, current-context, or pointers to exec credential plugins. Mounting it into a devcontainer allows **kubectl inside the container** to call the Kubernetes API with the developer's identity if auth/network conditions allow; it may also hit a production context by mistake.

Never copy personal kubeconfigs into an image or Pod. On Kubernetes, apps use a ServiceAccount with minimal RBAC; when the Kubernetes API is unneeded, set **automountServiceAccountToken: false**. Cloud IAM uses workload identity or provider-specific methods, which are not synonymous with Kubernetes RBAC.

### 6.2. Cloud and Registry Credentials

Cloud CLI profiles (**~/.aws**, **~/.config/gcloud**, **~/.azure**) can contain tokens/caches sufficient to invoke APIs. Docker config can contain registry auth or credential helper references. They do not necessarily contain plaintext passwords, yet the identity source and helper still require protection.

Separate local test credentials from production, prefer short-lived/narrowly scoped tokens, and never forward personal sessions to unreviewed code. Never store private signing keys in source, CI logs, or Pods.

### 6.3. Why ENV, ARG, and COPY Are Not for Build Secrets

- Dockerfile **ENV** can remain in image metadata and be visible via inspect.
- **ARG** is not a secure channel: data can appear in build metadata/history or provenance depending on tooling.
- **COPY secret then RUN rm** still risks leaving bytes in an earlier layer.
- Compose **env_file** passes values into the process and does not encrypt them.
- **Kubernetes Secrets** only Base64-encode data in API representation; API/volume read permissions still require protection.

Use **BuildKit --mount=type=secret** for builds, or a secret manager/Workload Identity for runtime. In practice, a step granted a secret can still intentionally copy or print it; therefore, trust in the Dockerfile/scripts and egress limits remain necessary.

## 7. BuildKit Secret Mount Supplies Credentials Only Within One RUN

~~~mermaid
flowchart LR
    S["Secret provider/CI"] --> BK["BuildKit secret/SSH provider"]
    BK -->|"Only the declared RUN"| RUN["Build step"]
    RUN --> IMG["Final OCI image"]
    RUN -. "Does not automatically copy secret into image" .-> IMG
~~~

**RUN --mount=type=secret,id=demo,required=true** provides a temporary file, typically under **/run/secrets/demo**, to that exact build step. If the secret is missing and **required=true**, that step fails. The mount does not automatically appear in the final image.

**What is not guaranteed:** Scripts inside `RUN` can read, transmit, copy, or log the secret. Therefore, do not pass release credentials to untrusted PRs, do not substitute `ARG`/`ENV` for secret mounts; review Dockerfiles/Features, isolate builders, restrict networking, and use short-lived credentials.

## 8. Dev Containers and Compose Have Multiple Code Execution Triggers

Beyond the Dockerfile, the environment is also shaped by:

- **devcontainer.json**, **workspaceMount**, **mounts**, **runArgs**, **privileged**, **capAdd**.
- **compose.yaml** and Compose overrides.
- Dev Container Features, **onCreateCommand**, **postCreateCommand**, **postStartCommand**.
- VS Code extensions, package-manager postinstall hooks, and IDE tasks.
- SSH agent/Git credential helper integration and port forwarding.

**A freshly cloned repository can contain unreviewed scripts.** Do not enable the Docker socket, SSH agent, and production kubeconfig merely so an IDE can auto-install dependencies.

Sample Compose file for an offline synthetic-file inspection job:

~~~yaml
services:
  inspect:
    image: busybox:1.36
    command: ["sh", "-ec", "ls -la /workspace && sleep 300"]
    user: "10001:10001"
    network_mode: none
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m
    volumes:
      - type: bind
        source: ./public-samples
        target: /workspace
        read_only: true
~~~

Create the **public-samples** directory with appropriate read permissions before running. This is an example of a networkless job, **not** a complete web server configuration; for real apps, add only the needed network/dependencies instead of casually enabling host networking.

## 9. Path Mapping: Linux, Docker Desktop, WSL2, and Remote Docker

| Environment | Where does the bind source reside? | What to verify |
| --- | --- | --- |
| Local Linux Docker Engine | Host filesystem seen by the daemon | UID/GID, ACL, SELinux, rootless |
| Remote Docker context | Remote daemon's host | Does not automatically transfer files from the CLI laptop |
| Docker Desktop macOS/Windows | Host paths shared into the VM/engine | File sharing scope, ACLs, case sensitivity, auth |
| Windows/WSL2 | WSL `/home` or `/mnt/c` with integration mapping | WSL vs. Windows path/permission semantics |
| kind/minikube K8s | Node container/VM/filesystem | `hostPath` is not automatically the laptop |
| Docker Desktop Kubernetes | Node/VM filesystem | Integrated host folders depend on backend |

**host.docker.internal** is a host networking name supported in appropriately configured Docker Desktop and Linux setups, not a file mount or service authentication. **localhost** inside a container normally refers to the container's own namespace. Do not use **--network host** as a blanket fix for DNS/localhost issues, and never expose host management endpoints externally.

## 10. Lab A — Read-Only Bind Mount with Synthetic Data

### 10.1. Preparation

The lab uses Docker on a test host and an approved BusyBox image. Do not use real document directories or credentials. Run in Bash:

~~~bash
set -eu
LAB="$(mktemp -d)"
chmod 755 "$LAB"
mkdir "$LAB/share" "$LAB/private-demo"
chmod 755 "$LAB/share"
chmod 700 "$LAB/private-demo"
printf '%s\n' 'PUBLIC_SAMPLE=ok' > "$LAB/share/config.txt"
printf '%s\n' 'DUMMY_NOT_A_CREDENTIAL' > "$LAB/private-demo/fake.txt"
chmod 644 "$LAB/share/config.txt"
chmod 600 "$LAB/private-demo/fake.txt"
printf 'Lab directory: %s\n' "$LAB"
~~~

### 10.2. Positive Test: Permitted File Only

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB/share,target=/input,readonly" \
  busybox:1.36 sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    test "$(cat /input/config.txt)" = "PUBLIC_SAMPLE=ok"
    echo "PASS: approved input readable"
  '
~~~

### 10.3. Negative Test: Cannot Modify Readonly Mount

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB/share,target=/input,readonly" \
  busybox:1.36 sh -ec '
    if touch /input/forbidden.txt 2>/dev/null; then
      echo "FAIL: unexpected writable bind"
      exit 1
    fi
    echo "PASS: write denied"
  '
~~~

### 10.4. Negative Test: Out-of-Scope File Is Absent

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB/share,target=/input,readonly" \
  busybox:1.36 sh -ec '
    test ! -e /input/fake.txt
    test ! -e /private-demo/fake.txt
    echo "PASS: unrelated host file absent"
  '
~~~

### 10.5. Host Verification and Cleanup

~~~bash
test ! -e "$LAB/share/forbidden.txt"
test -f "$LAB/private-demo/fake.txt"
ls -la "$LAB/share"
printf 'Inspect before cleanup: %s\n' "$LAB"
~~~

**Expected:** The container reads the public file, cannot write to the mount, and cannot see the out-of-scope synthetic file. This is evidence of **mount selection/permissions**, not proof that the entire host lacks other paths if a production config includes other mounts/sockets. After verifying the path, clean up **only the lab directory**, without running `docker system prune` or broad deletions.

## 11. Lab B — Mock Unix Socket: Read-Only Mount Does Not Equal Read-Only API

### 11.1. Prerequisites and Purpose

Do not use the real Docker socket for this lab. Instead, create a **mock Unix domain socket** that only accepts the string `PING` and returns `DEMO-OK`, performs no container management, touches no other filesystem paths, and makes no external network calls.

The goal is to observe **socket connection permissions** separately from the bind mount's `readonly` flag; a read-only mount does not establish an API permission model for the service behind the socket.

**Prerequisites:**

- Linux Docker Engine on a test machine, Bash, host Python 3, and an approved **python:3.12-alpine** image.
- Host user **must not be root**. The container uses the same numeric UID/GID to access the user-created socket; on Docker Desktop, a rootless daemon, or user namespace remapping, permission paths may differ and results may not reproduce identically.
- Do not change socket permissions to **0666** to force the test; specifically never touch the real Docker socket.
- This exercise uses no host paths outside its dedicated temporary directory.

### 11.2. Start the Harmless Server on the Test Host

~~~bash
test "$(id -u)" -ne 0

SOCKET_LAB="$(mktemp -d)"
chmod 700 "$SOCKET_LAB"

python3 -u - "$SOCKET_LAB/demo.sock" <<'PY' &
import os
import socket
import sys

path = sys.argv[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
os.chmod(path, 0o600)
server.listen(1)
try:
    client, _ = server.accept()
    with client:
        request = client.recv(64)
        client.sendall(b"DEMO-OK" if request == b"PING" else b"DENIED")
finally:
    server.close()
PY

SERVER_PID=$!
for i in 1 2 3 4 5; do
  test -S "$SOCKET_LAB/demo.sock" && break
  sleep 1
done
test -S "$SOCKET_LAB/demo.sock"
~~~

The server waits for **a single connection** and returns only a fixed value. It executes no shell commands and does not interact with the Docker daemon.

### 11.3. Negative Test: Without Socket Mount

~~~bash
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  python:3.12-alpine python3 -c '
import os
assert not os.path.exists("/ipc/demo.sock")
print("PASS: socket absent without mount")
'
~~~

**Expected:** PASS. This demonstrates the mock socket is not automatically provided by Docker to every container.

### 11.4. Positive Test: Connect via Readonly Mount When Permissions Permit

~~~bash
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$SOCKET_LAB,target=/ipc,readonly" \
  python:3.12-alpine python3 -c '
import socket
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect("/ipc/demo.sock")
client.sendall(b"PING")
answer = client.recv(64)
client.close()
assert answer == b"DEMO-OK"
print("PASS: socket API accessed through readonly bind")
'
~~~

**Expected on a Linux Engine supporting Unix socket paths with matching UID/GID:** PASS. The container can still invoke the **mock API** despite the `readonly` mount. For a real socket, behavior also depends on inode permissions, LSMs, rootless/user namespace mapping, platform, and backend protocol; **read-only is insufficient as a method restriction mechanism**.

If `Permission denied` or `connection refused` occurs, check path/UID/socket lifecycle and test backend; record **BLOCKED_BY_PLATFORM_MAPPING** instead of chmodding a real socket or enabling privileged mode.

### 11.5. Cleanup

~~~bash
# Server exits after one successful connection.
wait "$SERVER_PID"
printf 'Review socket lab path before deletion: %s\n' "$SOCKET_LAB"
~~~

If the Docker command fails and the server remains waiting, stop the exact process with **kill "$SERVER_PID"** then **wait**; do not use `pkill python` on a shared machine. Delete the lab directory only after verifying its path and ownership.

**Conclusion:** Merely mounting a socket read-only does **not** guarantee read-only API permissions. A rootful Docker socket is sensitive because the daemon can administer containers/host; no real API access is needed to demonstrate the risk.

## 12. Lab C — Temporary BuildKit Secret and Negative Test for Missing Credential

### 12.1. Objective and Prerequisites

The lab uses only the synthetic string **NOT_A_REAL_TOKEN**. Docker BuildKit must be available, the Dockerfile frontend must support secret mounts, the CLI must support **--secret**, and the **busybox:1.36** image must be permitted. This is not a production private registry test.

Objectives:

1. The synthetic secret is present **only in the declared RUN**.
2. The secret does not remain at **/run/secrets/demo** inside the image's runtime container.
3. A **required=true** build fails if the secret is missing.
4. Recognize the limitation: a script that intentionally prints/copies the secret can still leak it.

### 12.2. Create a Lab-Dedicated Directory and Dockerfile

~~~bash
BUILD_LAB="$(mktemp -d)"
chmod 700 "$BUILD_LAB"
umask 077
printf '%s\n' 'NOT_A_REAL_TOKEN' > "$BUILD_LAB/demo-secret.txt"

cat > "$BUILD_LAB/Dockerfile" <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM busybox:1.36
RUN --mount=type=secret,id=demo,required=true \
    sh -ec 'test -s /run/secrets/demo && echo "PASS: temporary build secret exists"'
CMD ["sh", "-ec", "test ! -e /run/secrets/demo && echo PASS:no-runtime-secret-mount"]
DOCKERFILE
~~~

Only synthetic files exist in this directory. **RUN** does not read or print the secret value, only checks that the file is non-empty. In real CI, Dockerfiles and build scripts must still be reviewed because secret mounts do not prevent intentional exfiltration.

### 12.3. Positive Test: Build Providing Synthetic Secret

~~~bash
DOCKER_BUILDKIT=1 docker build \
  --secret "id=demo,src=$BUILD_LAB/demo-secret.txt" \
  --tag buildkit-secret-test-002:local \
  "$BUILD_LAB"

docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  buildkit-secret-test-002:local
~~~

**Expected:** `RUN` prints the temporary PASS; runtime container prints **PASS:no-runtime-secret-mount**. This only proves the BuildKit mount does not automatically appear at runtime. It does not assert data cannot exist in another layer/log if a script intentionally copies it.

### 12.4. Negative Test: Missing Required Secret

~~~bash
if DOCKER_BUILDKIT=1 docker build \
  --no-cache \
  --tag buildkit-secret-test-002:missing \
  "$BUILD_LAB"; then
  echo "FAIL: missing required secret unexpectedly accepted"
  exit 1
else
  echo "PASS: required secret absence rejected"
fi
~~~

**Expected:** Build fails because the secret is missing. If failure is due to inability to pull the base image, BuildKit disabled on the daemon, or unsupported frontend, do **not** interpret it as `required=true` PASS; read the actual error reason.

### 12.5. Observation and Cleanup

~~~bash
docker image inspect buildkit-secret-test-002:local \
  --format 'ImageEnv={{json .Config.Env}}'

docker image rm buildkit-secret-test-002:local

printf 'Inspect build lab path before deletion: %s\n' "$BUILD_LAB"
~~~

Do not use **docker image prune -a**, do not delete shared caches, and do not put real secrets into reports. When using production secrets, also inspect logs, artifact layers, provenance, signing, and build runner permissions.

## 13. Kubernetes hostPath Is a Path on the Node, Not the Laptop

### 13.1. Principle

~~~mermaid
flowchart LR
    LAP["Developer laptop"] -->|"kubectl HTTPS"| API["Kubernetes API server"]
    API --> NODE["Node kubelet / CRI"]
    NODE --> POD["Pod"]
    NODE --> HP["hostPath on node filesystem"]
    NODE --> VOL["ConfigMap, Secret, PVC, emptyDir"]
    VOL --> POD
~~~

Kubernetes **hostPath** is a path on the filesystem seen by the **node's kubelet**. No rule automatically syncs the laptop's **$HOME** with **hostPath** just because a developer runs kubectl.

- **kind** typically runs nodes in Docker containers; `hostPath` on a Pod refers to the node container/its mounts.
- **minikube** uses a node VM/container/host depending on driver.
- **Docker Desktop Kubernetes** generally uses Desktop's node/VM.
- **Remote clusters** have filesystems on remote nodes.

Some platforms offer options like **extraMounts, host folder sharing, or file sync** to bring laptop data to the node; that is an explicit platform-managed privilege step, not a default.

### 13.2. Why Is hostPath Dangerous?

`hostPath` can expose kubelet certificates, node credentials, container runtime sockets, host logs, or the host filesystem. Certain paths combined with privileges/host namespaces allow a container to affect the node. **Never** use `hostPath` as a way to bring laptop kubeconfig/cloud credentials into a Pod.

Alternatives:

- **ConfigMap** for non-sensitive configuration.
- **Secret**, CSI secret store, or workload identity for confidential data.
- **emptyDir** for temporary Pod data.
- **PVC** for data requiring persistence, per StorageClass/ACL.
- Controlled file sync/test input during development, without granting the entire host filesystem.

**Pod Security Standards Restricted** excludes `hostPath` from valid volume types. When Pod Security Admission **enforce Restricted** is active, Pod creation requests containing `hostPath` are typically rejected.

## 14. Lab D — Kubernetes: Replace hostPath with ConfigMap and Dry-Run Block hostPath

### 14.1. Prerequisites and Scope

Use a **test/staging cluster**, kubectl, and permission to create namespaces/ConfigMaps/Pods. Dedicated lab name: **dev-share-lab-002**. If the namespace already exists or belongs to someone else, stop or choose another name and update all manifests/commands consistently.

The BusyBox image is for demo only and contains no real secrets. The namespace should enforce **Pod Security Admission Restricted** to demonstrate the negative test; if the cluster does not enforce it, record the missing precondition and do not create a real `hostPath` Pod.

### 14.2. Create a Dedicated Namespace and Restrict Pod Security

~~~bash
kubectl create namespace dev-share-lab-002

kubectl label namespace dev-share-lab-002 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace dev-share-lab-002 --show-labels
~~~

**Only do this when the namespace is newly created for this lab.** Do not add restrictive labels or alter policies on namespaces hosting other people's workloads.

### 14.3. Provide Synthetic Config via ConfigMap

~~~bash
kubectl -n dev-share-lab-002 create configmap public-demo-config \
  --from-literal=app.conf=MODE-demo

kubectl -n dev-share-lab-002 get configmap public-demo-config
~~~

The demo contains no tokens; ConfigMaps are inappropriate for real credentials. An app reading a config file does not need a ServiceAccount with **get configmaps** permission via the Kubernetes API if the config is mounted by kubelet via PodSpec.

### 14.4. Non-Root Pod Mounting ConfigMap Read-Only

Save the manifest below as **pod-config-002.yaml** in the learner's lab directory (do not modify files in the module repository):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-reader-002
  namespace: dev-share-lab-002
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
        - name: config
          mountPath: /app-config
          readOnly: true
  volumes:
    - name: config
      configMap:
        name: public-demo-config
        defaultMode: 0444
~~~

~~~bash
kubectl apply --dry-run=server -f pod-config-002.yaml
kubectl apply -f pod-config-002.yaml

kubectl -n dev-share-lab-002 wait \
  --for=condition=Ready pod/config-reader-002 --timeout=120s

kubectl -n dev-share-lab-002 exec config-reader-002 -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    test "$(cat /app-config/app.conf)" = "MODE-demo"
    echo "PASS: approved ConfigMap readable"
  '
~~~

**Expected:** Non-root container reads the synthetic config, with no `hostPath` or auto-mounted ServiceAccount token.

### 14.5. Negative Test: Cannot Write to ConfigMap Volume

~~~bash
kubectl -n dev-share-lab-002 exec config-reader-002 -- \
  sh -ec '
    if touch /app-config/unauthorized 2>/dev/null; then
      echo "FAIL: ConfigMap volume unexpectedly writable"
      exit 1
    fi
    echo "PASS: ConfigMap volume is read-only"
  '
~~~

### 14.6. Negative Test: Restricted Admission Rejects hostPath

The following manifest is **strictly for server-side dry-run**; never create it for real. The synthetic path is under **/tmp**, pointing to no Docker socket or credentials:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpath-002
  namespace: dev-share-lab-002
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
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
      volumeMounts:
        - name: hostdir
          mountPath: /host-data
          readOnly: true
  volumes:
    - name: hostdir
      hostPath:
        path: /tmp/nonexistent-demo-002
        type: DirectoryOrCreate
~~~

Save as **pod-hostpath-denied-002.yaml** and run:

~~~bash
kubectl apply --dry-run=server -f pod-hostpath-denied-002.yaml
~~~

**Expected when PSA Restricted enforces:** The API rejects `hostPath` even though the mount states **readOnly: true**. Server dry-run creates no directory on the node. If server dry-run PASSES, **do not deploy the real Pod**; inspect PSA policy, exemptions, and namespace labels, and do not treat this as a safe `hostPath` sandbox feature.

### 14.7. Cleanup

~~~bash
kubectl -n dev-share-lab-002 get pod,configmap

# Delete only if the namespace belongs exclusively to the lab:
kubectl delete namespace dev-share-lab-002
~~~

## 15. Permission Contract for Container Development Environments

### 15.1. Choose Sharing Method by Need

| Need | Suitable solution | Avoid |
| --- | --- | --- |
| Read source only | Bind subdirectory read-only | Mounting entire home |
| Write artifacts/cache | Dedicated output directory/named volume | Granting `rw` to entire workspace |
| Build private dependencies | Short-lived BuildKit secret/SSH `RUN` | `COPY ~/.ssh` or `ARG` token |
| Run Docker builds | Dedicated, scoped daemon/builder | Mounting host `docker.sock` for every app |
| Run Kubernetes client | Test identity on host, explicit context | Bringing personal/prod kubeconfig into Pod |
| Cloud API app | Workload identity, minimal IAM | Mounting laptop cloud profile into Pod |
| App configuration | ConfigMap for non-secrets, Secret/CSI for secrets | Copying real `.env` into OCI layers |
| Local Pod data | Appropriate `emptyDir`/PVC/ConfigMap | `hostPath` to node credentials |
| Mock host API | Authenticated/allowlisted test network endpoint | Broad host networking/daemon TCP API |

### 15.2. Example Permission Contract

~~~text
Project: payments-docs
Trust: repo code reviewed; third-party dependencies still require control
Input mount: ./sample-input -> /workspace/input (ro)
Output mount: dedicated named volume -> /workspace/output (rw)
Disallowed: $HOME, ~/.ssh, ~/.kube, ~/.aws, ~/.docker
Disallowed sockets: docker.sock, containerd.sock
Secrets: none granted in this test job
Network: none (if network needed, destinations must be reviewed)
Linux identity: non-root UID/GID, cap drop ALL, no-new-privileges
Image: pinned digest and scanned/signed per policy
Owner: development team and platform security
Recheck: whenever Dev Container Features, Dockerfile, or mounts change
~~~

A valid permission must have a **purpose, scope, owner, expiration, and revocation plan**. "IDE prompted to enable permission" is not proof of a business requirement.

## 16. Observability Tools and Acceptance Criteria

### 16.1. Inspect Effective Configuration

~~~bash
# On an authorized host/daemon.
docker context show

docker inspect YOUR_CONTAINER \
  --format '{{json .Mounts}}'

docker inspect YOUR_CONTAINER \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'

# In an authorized Kubernetes namespace.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o yaml
kubectl -n YOUR_NAMESPACE describe pod YOUR_POD
~~~

**YOUR_CONTAINER/YOUR_NAMESPACE/YOUR_POD** are placeholders. `docker inspect` may contain local paths, env vars, and sensitive metadata; never copy raw output into public tickets. For Compose, review the final rendered config and all overrides, not just the base file.

### 16.2. Lab Acceptance Table

| Test | Expected result | Conclusion limits |
| --- | --- | --- |
| Bind public file | Read PASS | Input path is mounted |
| Write readonly bind | Write FAIL | Mount/FS permissions block write |
| Out-of-scope synthetic file | Absent | Scoped to tested path, not absolute host isolation |
| Unmounted mock socket | Socket not visible | No IPC granted automatically |
| Readonly-mounted mock socket | Connects per matching Linux permissions | Readonly mount is not API authorization |
| BuildKit `RUN` required secret | PASS with fake secret | Does not auto-copy secret to runtime image |
| BuildKit missing secret | Build FAIL for right reason | `required=true` works |
| K8s ConfigMap volume | Read PASS, write FAIL | Mount provisioned properly; app lacks RBAC to edit ConfigMap |
| K8s `hostPath` dry-run Restricted | DENY | PSA scope enforces for test request |
| No real credential/socket exposure | Config verified | Not proof no other attack paths exist |

To conclude a policy is **enforced**, test not only the manifest but also the **negative test** and enforcement system (Docker daemon/CRI/Kubernetes admission). If the platform differs from Linux Engine or lacks PSA, record **BLOCKED/UNKNOWN** instead of loosening permissions to force a PASS.

## 17. Troubleshooting: Path, Permission, Socket, and Credential Errors

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Bind source does not exist | Wrong path or daemon on another machine | Check Docker context and source on daemon side |
| Container cannot read input | UID/GID, ACL, SELinux, Desktop/WSL mapping | Check owner/mount options, never `chmod 777` |
| `:ro` still leaks data | Container has read permission on source | Reduce scope, do not mount credentials |
| Docker CLI permission denied | Docker socket/group/daemon permissions | Never `chmod 666` socket; design dedicated builder |
| `docker.sock:ro` still controls daemon | Socket is an IPC API endpoint | Remove socket mount, use narrowly scoped service |
| SSH agent not working | Socket path/UID/agent policy/`known_hosts` | Check identity, never copy private key into image |
| Missing BuildKit secret | Wrong ID, CLI omitted `--secret`, frontend unsupported | Use `required=true`, inspect build logs |
| Secret leaked in image/log | Dockerfile/script copied or echoed it | Rotate credential and fix build script |
| Container hits wrong cluster | Unintended kubeconfig `current-context` | Use dedicated test identity/context |
| Docker Desktop fails to map path | File sharing/backend permissions | Use minimal shared-scope path |
| WSL `/mnt/c` permissions differ from `/home` | Windows ACL/DrvFs integration | Use appropriate path and identity, test explicitly |
| K8s `hostPath` misses laptop file | `hostPath` belongs to node | Use ConfigMap/PVC or approved file sync |
| `hostPath` rejected by PSA | Restricted is active | Keep policy, use permitted volume |
| Host `localhost` fails to connect | Different network namespace; `host.docker.internal` unsupported | Investigate DNS/service and auth separately |
| Mock Unix socket fails to connect | Rootless/UID mapping or socket perms | Record incompatibility; never open real Docker socket |

Handling workflow: **(1)** confirm Docker context/cluster; **(2)** read effective mounts/PodSpec; **(3)** distinguish wrong path from file permissions; **(4)** identify whether resource is a socket, token, or file; **(5)** check UID/GID/network; **(6)** apply minimal fix and retest **both positive and negative cases**. Never enable privileged, host networking, or `chmod` whole directories just to clear an error.

## 18. Monitoring and Runbook for Accidentially Shared Credentials

### 18.1. Signals to Monitor

- New Dev Container/Compose mounting **$HOME**, **.ssh**, **.kube**, **.aws**, Docker socket, or containerd socket.
- Build logs/history/provenance containing variables named token/key or output from scripts printing secrets.
- Docker daemon showing containers/mounts/networks inconsistent with developer activity.
- Cloud API or Kubernetes API called from developer identity at unusual times/addresses.
- SSH agent exercising a production identity in a test project.
- Abnormal registry push/tag/signature changes after a local build.
- Pods with `hostPath`/`privileged` or high-privilege ServiceAccounts appearing in application namespaces.
- Kubernetes Pods or Dev Containers calling node-local/metadata endpoints without need.

Record **source category**, container/Pod UID, context, image digest, mount target/mode, policy version, and timestamp; never write raw private keys, bearer tokens, or secret values into normal logs.

### 18.2. Incident Runbook

**Scenario:** An unreviewed repository has a Dev Container forwarding the SSH agent, mounting the Docker socket, and injecting a cloud token via env. After a package postinstall, anomalous registry/cloud activity is detected.

1. **Contain:** Stop the session/container/build per IR procedure, restrict egress, and preserve necessary evidence.
2. **Inventory granted privileges:** Docker context/daemon, socket mounts, bind directories, SSH agent, kubeconfig, cloud/registry credentials, and CI tokens.
3. **Assess host/daemon:** If the Docker socket was exposed, audit containers/images/volumes/networks and host files that could be mounted/written; on Desktop, audit the VM/shared folders too.
4. **Assess credentials:** Distinguish secret files that could be read/copied from agent sockets allowing signing/auth only; both can cause impact.
5. **Revoke/rotate:** Cloud keys, kube tokens/certificates, registry logins, Git/package tokens, and SSH credentials per risk level; invalidate compromised sessions.
6. **Check API audits:** Cloud IAM events, Kubernetes audit/RBAC, Git/SSH operations, registry pushes, image signatures, CI workflow changes.
7. **Recover:** Rebuild containers from verified image/source digests; never reuse suspicious caches/artifacts. Use a clean runner/VM with minimal mounts.
8. **Re-verify:** Test that erroneous host/secret mounts are gone, old credentials are invalidated, and Docker daemon/runtime holds no rogue objects; verify service SLOs.
9. **Prevent recurrence:** Lint Dev Container/Compose, enforce policy blocking privileged/socket mounts, review scripts, separate release signing from PR jobs, and train staff.

**Do not just run `docker rm` and declare safety.** Copied credentials or daemon-driven host modifications can persist after the container is removed.

## 19. Container Development Environment Protection Checklist

### Source, Image, and Build

- [ ] Images pin digests and undergo CVE scanning, SBOM, and signature/provenance checks per risk profile.
- [ ] Review Dockerfiles, Dev Container Features, package hooks, `postCreate` scripts, and IDE tasks.
- [ ] Untrusted PRs run in separate runners/VMs without receiving release keys or cloud admin credentials.
- [ ] Never `COPY` private keys, kubeconfigs, or real `.env` files into images/layers.
- [ ] BuildKit secrets/SSH mounts granted only to the specific `RUN` needing them with minimal identity.

### Filesystem and Mounts

- [ ] Bind mounts cover only required files/directories, with `readonly` inputs where appropriate.
- [ ] Outputs/caches sit in dedicated volumes/directories with owners/retention.
- [ ] Never mount entire home, root filesystem, or credential directories.
- [ ] Identified which daemon host/VM/node owns the source path.
- [ ] UID/GID, ACL, SELinux, rootless/WSL mapping verified with real tests.
- [ ] Never treat `readonly` as proof a secret cannot be read.
- [ ] No symlinks/source paths or mount overrides inadvertently expanding scope.

### Sockets and Identities

- [ ] Never mount Docker/containerd sockets into apps or untrusted code.
- [ ] Never treat `docker.sock:ro` as read-only Docker API permission.
- [ ] Never open Docker TCP API without TLS/mTLS, firewall, and authentication.
- [ ] SSH agent limited in scope/duration; use proper deploy keys and trusted `known_hosts`.
- [ ] Cloud/kubeconfig/registry credentials separated by environment, short-lived tokens, with revocation procedures.
- [ ] Kubernetes Pods use minimal ServiceAccount/RBAC; never copy laptop kubeconfigs.
- [ ] Pod Security Restricted blocks `hostPath`/`privileged` violating policy.
- [ ] NetworkPolicy/host firewall/metadata protections verified separately.

### Validation and Operations

- [ ] Positive tests read/write strictly in intended locations.
- [ ] Negative tests pass for readonly write, out-of-scope file, BuildKit missing required secret, and `hostPath` dry-run.
- [ ] Unix socket lab uses a mock endpoint, **not** the real Docker socket.
- [ ] Effective mounts/PodSpec read back rather than trusting config filenames alone.
- [ ] Auditing enabled for mount changes, daemon contexts, identity forwarding, and anomalous actions.
- [ ] Owners, reviews/expirations defined for high-privilege exceptions.
- [ ] Runbook exists for closing sessions, inspecting daemon/host, and revoking credentials.
- [ ] If the platform lacks test support, record `BLOCKED/UNKNOWN` rather than relaxing security to PASS.

## 20. Case Exercise and Acceptance Criteria

A development team on Windows + WSL2 + Docker Desktop uses a Dev Container:

- Mounts **/mnt/c/Users/developer** to **/host-home:ro**.
- Mounts **/var/run/docker.sock:/var/run/docker.sock:ro**.
- Forwards **SSH_AUTH_SOCK**, passes **CLOUD_ACCESS_KEY** via env, and **ARG NPM_TOKEN** during build.
- Executes **postCreateCommand** from a freshly cloned, unreviewed repository.
- Places **~/.kube/config** with `current-context` occasionally set to production inside the container.
- Uses a kind local cluster and assumes `hostPath` always refers to a laptop directory.

One developer wants to fix this with **user: 10001** and **read_only: true**; another proposes **privileged: true** to bypass permission errors.

### Tasks

1. Diagram the trust boundaries across Windows, WSL, Docker Desktop VM, daemon, container, SSH agent, cloud, and Kubernetes API.
2. Explain why `home:ro` remains dangerous if it contains credentials.
3. Explain why `docker.sock:ro` does not make the Docker API read-only.
4. Design a mount allowlist for source subdirectories only and a dedicated output volume; specify UID/GID and ACLs.
5. Propose BuildKit secrets/SSH mounts instead of `ARG`, `ENV`, and copying private keys; state limitations if build scripts are malicious.
6. Design positive/negative tests like Lab A without using real files.
7. Use Lab B to explain socket semantics without accessing a real daemon.
8. Design CI/Dev Container policy reviewing `postCreateCommand`, Features, package hooks, and image digests.
9. Explain why production kubeconfig must be replaced by a test identity/ServiceAccount.
10. Propose Kubernetes ConfigMap/PVC/Secret instead of `hostPath` and negative dry-run under PSA Restricted.
11. Write a runbook assuming a postinstall script used the SSH agent/cloud identity or Docker socket.
12. Propose monitoring, credential rotation, auditing, and exceptions with owners/expirations.

### Rubric

| Criterion | Evidence |
| --- | --- |
| Mount scope | Only needed paths; distinguishes readonly vs. confidentiality |
| Socket authority | Understands Docker API/SSH agent and control capabilities |
| Secrets | BuildKit secret/SSH mounts, no tokens embedded in layers |
| Platform | Distinguishes WSL/Desktop VM/remote daemon/Kubernetes node |
| Kubernetes | Node `hostPath`, Pod Security, ServiceAccount/RBAC |
| Testing | Positive/negative tests without real secrets or sockets |
| Supply chain | Reviews scripts, digests, scanner/SBOM/signing |
| Operations | Monitoring, IR, rotation, and rollback with owners |

### Self-Check Questions

1. Does a readonly bind mount prevent a process from reading and exfiltrating mounted file contents?
2. How does a Unix socket differ from a text file regarding permissions?
3. Why can `docker.sock:ro` still grant daemon administrative privileges?
4. Is the `docker` group on rootful Linux considered a least-privilege group?
5. What risks does Rootless Docker mitigate, and what does it not protect against?
6. Why is the bind source of a remote Docker context not automatically a laptop path?
7. How does Docker Desktop/WSL filesystem mapping affect UID/GID?
8. Does mounting an SSH agent necessarily copy private key bytes? What risk remains?
9. Why are trusted `known_hosts` and least-privilege SSH identities required?
10. Why are `ARG` and `ENV` not secure build secret mechanisms?
11. How does a BuildKit required secret differ from saving a secret into an image layer?
12. Why can a malicious `RUN` script still steal a secret supplied by BuildKit?
13. Which authentication methods can a kubeconfig contain?
14. Is Kubernetes `hostPath` automatically a directory on the machine running `kubectl`?
15. Which mount type does Pod Security Restricted block in this scenario?
16. Does mounting a ConfigMap automatically grant the Pod Kubernetes API permission to patch that ConfigMap?
17. When detaching the Docker socket, what other credentials may have been exposed and need action?
18. Why is deleting a container after an incident insufficient to conclude the host/cloud/cluster is safe?

## 21. Reference Documentation and Takeaways

**Official documentation to verify version-specific syntax and behavior:**

- Docker — Bind mounts: https://docs.docker.com/engine/storage/bind-mounts/
- Docker — Volumes: https://docs.docker.com/engine/storage/volumes/
- Docker — Build secrets: https://docs.docker.com/build/building/secrets/
- Docker — SSH mounts: https://docs.docker.com/build/building/secrets/#ssh-mounts
- Docker — Protect the daemon socket: https://docs.docker.com/engine/security/protect-access/
- Docker — Rootless mode: https://docs.docker.com/engine/security/rootless/
- Docker Desktop — File sharing/settings: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- Dev Containers specification: https://containers.dev/
- VS Code — Dev Containers: https://code.visualstudio.com/docs/devcontainers/containers
- Kubernetes — Volumes/hostPath: https://kubernetes.io/docs/concepts/storage/volumes/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Container security context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/

### Key Takeaways

- **Mount scope matters more than a readonly flag:** share only necessary data; readonly does not block reading/copying secrets.
- **A Unix socket is an API capability.** `docker.sock:ro` remains a highly sensitive path if processes can connect.
- **SSH agent forwarding does not transfer private key files, yet transfers signing authority.**
- **BuildKit secret mounts avoid automatically writing secrets into images**, but do not protect secrets from malicious `RUN` scripts.
- **Developer kubeconfigs/cloud profiles are not credentials to hand to untrusted Pods/apps.**
- **Docker paths resolve on the daemon host/VM**, whereas **Kubernetes hostPath is the node filesystem**; neither defaults to the laptop.
- **UID/GID, Pod Security, RBAC, NetworkPolicy, image scan/SBOM/signatures, and audit** are complementary layers alongside mount restrictions.
- **Positive and negative tests must use synthetic data**, with owners/rollback, never switching to `privileged` just to make a check PASS.
