# Compose Application Security

## Assessing the Risks of Mounting the Docker Socket or Sensitive Host Directories

Docker Compose allows containers to use **bind mounts** to access files and directories on the host. This is very convenient during development for mounting source code, application certificates, configuration files, or test artifacts. However, the exact same mechanism can open a **dangerous access path from a process inside a container to host data and administrative privileges**, especially when mounting the **Docker Engine socket** or directories containing sensitive information.

The two examples below are **patterns to examine for risk, not configurations to deploy**:

~~~yaml
# DO NOT run this illustrative configuration.
services:
  untrusted_tool:
    image: example/untrusted-tool:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /etc:/mnt/host-etc:ro
~~~

The first line can grant the process permission to **communicate with the Docker Engine API** over the Unix socket. On a standard Docker daemon running as root, daemon control typically carries risk **nearly equivalent to host administrative privileges**: the process can instruct the daemon to perform privileged actions on the Docker host. Notably, the **:ro** suffix on the socket path **does not make the Docker Engine API read-only**.

The second line does not grant Docker API access, yet it exposes **files inside the host's `/etc`** to the container. Although a read-only mount blocks direct file modification through that mount, it **does not prevent the application from reading permitted contents**, and if the application can send data outward, that information can be exfiltrated.

This lesson belongs to the **Compose Application Security** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module covers declaring and operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, and secrets; building reproducible development/integration testing environments, protecting data, and troubleshooting. This lesson focuses on **assessing risks before mounting host resources**, without equating "inside a container" or "mounted read-only" with safety.

> **Core principle:** Mount **only the exact data needed**, with the **narrowest scope** and **least privilege**. Never pass the Docker socket into a container just for convenience. If a workload genuinely requires Docker API access, treat it as an infrastructure control-plane privilege decision requiring a separate review.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **bind mounts**, **named volumes**, **Compose secrets**, and the **Docker Engine socket**.
2. Explain why mounting **/var/run/docker.sock** is a fundamentally different security decision from mounting a config file.
3. Understand that **:ro** restricts filesystem access through the mount, yet **does not impose read-only semantics on the Docker API protocol**.
4. Recognize high-risk host directories such as **.ssh**, **.aws**, **.kube**, **/etc**, **/var/lib/docker**, and folders containing keys, tokens, or application data.
5. Analyze threat models: untrusted images, compromised dependencies, code-execution bugs, CI jobs running external code, and Docker Engine privileges.
6. Classify impacts: **data reading**, **data modification**, **daemon control**, **lateral movement to other workloads**, and **loss of availability**.
7. Design a Compose service that mounts only a required mock file/directory read-only, runs with low privileges, and has no network connectivity in a lab.
8. Observe a **simulated Unix control socket**: a client with a **read_only: true** mount can still send commands that mutate server state over the socket protocol.
9. Distinguish risks across rootful, rootless, Docker Desktop, and remote daemons without assuming all environments behave identically.
10. Use **docker compose config** and a checklist before allowing workloads on developer machines, CI runners, or production hosts.
11. Propose alternatives: avoiding socket mounts, controlled artifact sharing, scoped APIs, and separating trust boundaries.
12. Distinguish mitigations such as **user**, **cap_drop**, **read_only**, and **security_opt** from an actual privilege boundary.

### 2. Container Isolation Does Not Mean Every Mount Is Harmless

Containers share a kernel with the Linux host and are isolated via mechanisms such as namespaces, cgroups, filesystem permissions, and runtime security policies. Compose configuration can reduce default access, yet **a bind mount is an intentional exception into the host filesystem**.

Suppose the host has:

~~~text
host-project/
├── public/
│   └── app-config.json
└── private/
    └── credentials.txt
~~~

If you mount only **public/app-config.json**, the container cannot automatically see **private/credentials.txt** through that mount alone. However, mounting **host-project/** or a broader parent directory exposes unneeded files as well.

~~~mermaid
flowchart LR
    Host["Host filesystem"] --> Public["public/app-config.json"]
    Host --> Private["private/credentials.txt"]
    Public --> Narrow["Bind only needed file"]
    Private -. "Not mounted" .-> Narrow
    Host --> Wide["Bind entire parent folder"]
    Wide --> App["Process in container"]
    Narrow --> App
    Wide --> Private
~~~

**Read permission is governed by multiple layers:** whether the path is mounted, mount mode, file UID/GID and permissions, user namespace/LSM, and runtime mechanics. Having a mount does not guarantee every file is readable; however, **widening mount scope increases the resources a process can attempt to access**.

### 3. Four Mechanisms to Distinguish Before Assessing Risk

| Mechanism | Example | Who Manages Contents? | Risks to Evaluate |
|---|---|---|---|
| **Host file bind mount** | **./config/app.yml → /app/config.yml** | Primarily host-managed | Exposing unneeded files, reverse write risk if RW |
| **Host directory bind mount** | **./src → /workspace** | Host directory and container process | Reading/writing many files, source tampering, shadowing image files |
| **Named volume** | **db_data → /var/lib/postgresql/data** | Docker volume driver and workload | Data loss if deleted, attaching volume to wrong container |
| **Compose secret** | **db_password → /run/secrets/db_password** | File source/secret provider per Compose environment | Granted services can still read the secret; file-backed secrets are not auto-encrypted |
| **Docker Engine socket bind** | **docker.sock → docker.sock** | Docker daemon/API, not just a data file | Can grant control over containers, images, volumes, networks, and host resources via daemon |

**Named volumes also require access control.** A container granted a mount to a database volume can read or modify data per filesystem and process permissions. Named volumes **do not imply encryption, backups, or absolute isolation**.

**Compose secrets** help declare and scope resources per service, usually as runtime files. Yet in local Compose with **file-backed secrets**, contents still originate from a host file; do not treat this as an encrypted vault. A process authorized to read the secret inside a container can still leak it if compromised.

### 4. What Actually Is the Docker Socket?

On many Linux Docker Engines, the local control endpoint is a **Unix domain socket**, typically located at:

~~~text
/var/run/docker.sock
~~~

A client permitted to connect to the socket can talk to the **Docker Engine API**. This API instructs the daemon to perform operations such as:

- Listing and inspecting containers, networks, images, and volumes.
- Creating, starting, stopping, and removing containers under daemon privileges.
- Configuring mounts, networks, and runtime attributes when creating containers.
- Viewing metadata/logs that may contain environment variables or sensitive details.
- Performing administrative actions that alter Docker resource state.

In a typical **rootful** daemon setup, the Docker daemon holds high privileges on the host. When a workload inside a container can issue commands to that daemon, the privilege boundary between the workload and the host can erode severely. A process does not need direct access to **/etc/shadow** via its current bind mounts if it can tell the daemon to launch another workload with broader privileges or mounts.

**Analysis conclusion:** Docker API access must be treated as infrastructure administration privilege, **not merely "reading a socket file."**

Further distinctions:

- **Rootful daemon:** daemon control typically carries huge impact on the host and other workloads.
- **Rootless Docker daemon:** daemon and containers run under user-level privileges, reducing some host-level impacts; however, controlling that daemon still allows manipulating workloads, volumes, and resources managed by that user/daemon. **Rootless does not make Docker socket access harmless.**
- **Docker Desktop:** Docker Engine usually runs inside a Linux VM with platform filesystem/path sharing. Exact privileges and impacts differ from native Linux; **do not assume every socket mount grants direct desktop-OS root**, yet it still grants control over the Docker environment and shared data.
- **Remote Docker context:** The endpoint may use TCP/TLS/SSH or another transport instead of a local Unix socket. Not seeing **/var/run/docker.sock** in a container **does not prove the workload lacks Docker daemon access** if it holds remote credentials/endpoints.

### 5. Why Mounting `docker.sock:ro` Does Not Make the Docker API Read-Only

A highly misleading example:

~~~yaml
# RISK PATTERN: for review only, DO NOT run.
services:
  watcher:
    image: example/untrusted-watcher:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

The **:ro** suffix (or **read_only: true** in long syntax) enforces read-only mode **at the filesystem mount layer**. It does not provide an API filter allowing only **GET**-like requests and blocking state-changing requests.

A Unix socket is an **inter-process communication endpoint through the kernel**, not a plain text file that clients merely read. Once inode/socket permissions allow connecting, a process can exchange requests and responses with the server behind the socket; whether a control request is permitted depends on the API server and its authorization policy.

Diagram:

~~~mermaid
flowchart TB
    C["Process in container"] --> M["Mount docker.sock :ro"]
    M --> S["Unix socket IPC"]
    S --> API["Docker Engine API"]
    API --> D["Docker daemon with real privileges"]
    D --> Containers["Containers / networks / volumes"]
    D --> Host["Host resources per daemon privileges"]
    Note["read-only mount ≠ read-only API authorization"] -.-> M
~~~

Therefore:

- **`:ro` on a socket** may protect mount metadata at the filesystem layer, **without restricting which Docker API operations the endpoint accepts**.
- **`read_only: true` on the service's root filesystem** likewise does not block requests sent over a mounted socket.
- **`cap_drop: [ALL]` and a non-root `user`** reduce many local privileges, yet if the process **can still connect to a full-privilege Docker API**, that remains a severe risk.
- **`network_mode: none`** blocks most container TCP networking, yet **does not cut off a mounted and connectable Unix socket**.

**Do not run dangerous Docker API commands to "test whether the socket has permissions" on a host with real data.** The lab below uses a **mock Unix socket** with harmless API commands to prove the protocol principle without touching the real Docker socket.

### 6. Risks of Mounting Sensitive Host Directories

The paths below are a **checklist for reviews**, not a list to try mounting:

| Common Host Source | Assets Potentially Exposed | Risk |
|---|---|---|
| **/var/run/docker.sock** | Docker Engine API | Control over Docker daemon and all resources it manages |
| **/** | Most of the host filesystem via mount | Huge data scope, risk of reading/modifying host files |
| **/etc** | System config, some account/cert files | Exposes configuration, identity info, or keys if present |
| **~/.ssh** | Private keys, SSH config, known hosts | Exposes access credentials to other hosts/services |
| **~/.aws** or cloud provider credential dirs | Cloud access keys, profiles, sessions | Exposes cloud access far beyond the Docker host |
| **~/.kube** | `kubeconfig`, credentials/certs | Control over Kubernetes clusters per credential permissions |
| **/var/lib/docker** | Runtime/image/volume data per daemon | Exposes workload state or corrupts data if writable |
| **/var/lib/... of databases** | PostgreSQL/MySQL/Redis data files | Data exposure, corruption if shared or written improperly |
| **Sensitive `/proc`, `/sys`, or host namespaces** | Process/kernel info depending on config | Host info disclosure, enlarged attack surface |
| Repository **secrets/** folder | Passwords, tokens, certificates | Credential leakage and lateral movement to other systems |
| Backup dump folders | Customer/financial data, business records | Data exfiltration, retention/compliance violations |

Some paths belong to native Linux hosts; on Windows/macOS and Docker Desktop, equivalents or path-sharing mechanisms differ. During reviews, verify **where paths actually resolve** rather than guessing solely from YAML strings.

**Not every file inside a sensitive directory is readable under every UID/LSM**, yet mounting an entire unnecessary directory still creates a much larger blast radius than mounting only the single permitted file.

### 7. Read Access Is a Security Impact, Even When Mounted `:ro`

Suppose a container defines:

~~~yaml
services:
  report:
    image: example/report:dev
    volumes:
      - type: bind
        source: ./secrets
        target: /mnt/secrets
        read_only: true
~~~

At the filesystem level, the container cannot modify files in **/mnt/secrets** through that mount if read-only enforcement holds. However, if the process has read permissions, it can still:

1. Load passwords/tokens/private keys into memory.
2. Write contents into application logs, error traces, or HTTP responses due to bugs.
3. Transmit contents over the network to any reachable endpoint.
4. Use those credentials to access other services with the secret's permissions.

Thus, **read-only primarily addresses direct integrity risks through the mount**, not **confidentiality**. A host directory mixing public and confidential data should be separated upfront rather than mounting the whole folder and hoping the process "won't open the other file."

**A stolen read-only secret file can still cause data modification on other systems** via APIs authorized by that secret. That is why you must assess the **blast radius of credentials**, not only host filesystem writability.

### 8. Threat Model: Who Controls the Code Inside the Container?

Mount assessments must examine who can execute code inside the workload:

| Actor / Entry Vector | Real-World Example | Question to Ask |
|---|---|---|
| Untrusted image | Image pulled from an unapproved registry or publisher | Who built the image? Were digest/source/dependencies verified? |
| Compromised dependency | Malicious npm/Python package fetched during build or startup | Can code execute during install or request handling? |
| Application vulnerability | Upload/parser/command injection leading to code execution | If an attacker gets RCE in the container, which mounts can they see? |
| CI running pull-request code | Contributor test/build script running on a self-hosted runner | Can untrusted PRs read sockets, host files, or CI secrets? |
| Misconfiguration by admin/automation | Overbroad mount added as a quick fix | Who reviews Compose diffs and Docker Engine access? |
| Log/artifact collection | Dumping files or environments into CI logs | Can secrets/data leave the host boundary? |
| Sidecar/monitoring | Reverse proxy or agent trying to discover containers | Does it truly need full Docker API or just filtered metadata? |

The core question: **If that process is completely hijacked, what can an attacker do with its current mounts?** That is a stronger security perspective than asking "does our normal app code read those files?"

A functionally working app with a single RCE vulnerability can turn a convenience mount into a data exfiltration or control-plane path.

### 9. Impact Matrix by Mount Type

| Mount | Confidentiality | Integrity | Control Plane / Lateral Movement | Initial Assessment |
|---|---|---|---|---|
| Single non-secret config file, RO | Low if truly free of secrets | Low via mount | Low | Acceptable with review |
| Source code directory, RW | May expose source | Can alter host source/build outputs | Depends on toolchain/CI | Medium to high |
| Customer backup/data directory, RO | **High** | Low directly via mount | Secrets in backups can raise risk | High |
| Private keys/cloud credentials dir, RO | **Very high** | Indirect impact via credentials | **Very high**, per credential permissions | High/critical |
| Database data directory, RW | **High** | **High**, corruption risk | May affect other services | High/critical |
| Docker Engine socket, even `:ro` | **High** | **High via API** | **Very high** per daemon privileges | Critical if endpoint has full privilege |
| Entire host filesystem RW | **Very high** | **Very high** | Multiple impact paths | Critical |

This is a **qualitative classification for discussion**, not a universal scoring formula. Actual risk scores depend on rootful/rootless setup, UID permissions, daemon authorization, data sensitivity, image trust, network egress, and monitoring controls.

**Beware of "RO means low risk."** A read-only backup mount containing personal data can pose a massive data-exposure risk; a read-only socket granting Docker API privileges can cause damage far beyond a typical writable file mount.

### 10. Preparing a Safe Lab: No Real Docker Socket

The lab uses **two separate simulations**:

1. **Simulated host directory**: create a public folder and a "private" folder containing only harmless dummy data. Compare a container mounting only the public directory against one intentionally over-mounting the private directory.
2. **Simulated Unix control socket**: a Python server creates **/run/mock/control.sock** on a named volume, supporting three harmless commands: **PING**, **COUNT**, and **INCREMENT**. A client mounts that volume **read_only: true**, yet still sends **INCREMENT** and mutates the server's counter. This demonstrates that read-only mode on a socket path **is not protocol command authorization**.

**This lab NEVER reads or mounts /var/run/docker.sock, ~/.ssh, ~/.aws, /etc, or any real sensitive host directory.** Never reproduce the bad examples from the start of this lesson on a machine holding real data.

Requires Docker Engine, Compose plugin v2, terminal, editor, and initial network access to pull **python:3.12-slim**. Run all commands below from a dedicated lab directory.

~~~text
compose-mount-security-lab/
├── compose.yaml
└── demo-host/
    ├── public/
    │   └── message.txt
    └── simulated-private/
        └── fake-token.txt
~~~

Create those exact files. Contents of **demo-host/public/message.txt**:

~~~text
PUBLIC_CONFIGURATION_FOR_LAB
~~~

Contents of **demo-host/simulated-private/fake-token.txt**:

~~~text
FAKE_TOKEN_FOR_SECURITY_DEMO_ONLY
~~~

Strings starting with **FAKE_** are dummy placeholders with no login privilege and must never be reused as real secrets.

**If host file permissions are overly restrictive**, the container's non-root user may fail to read the sample file. That demonstrates filesystem permissions working, not that the mount is absent. Adjust permissions only inside the **lab directory**, never on real host credentials or the Docker socket.

### 11. Creating the Compose File with Two Experiments

Create **compose.yaml**:

~~~yaml
name: compose-mount-security-lab

services:
  safe_reader:
    image: python:3.12-slim
    user: "10001:10001"
    read_only: true
    network_mode: "none"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: ./demo-host/public
        target: /data/public
        read_only: true
    command:
      - python
      - -c
      - |
        from pathlib import Path
        public = Path("/data/public/message.txt")
        private = Path("/data/simulated-private/fake-token.txt")
        print("public_exists:", public.is_file())
        print("public_readable:", public.read_text().strip() == "PUBLIC_CONFIGURATION_FOR_LAB")
        print("private_visible:", private.exists())

  overbroad_reader:
    image: python:3.12-slim
    profiles: ["audit"]
    user: "10001:10001"
    read_only: true
    network_mode: "none"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: ./demo-host/public
        target: /data/public
        read_only: true
      - type: bind
        source: ./demo-host/simulated-private
        target: /data/simulated-private
        read_only: true
    command:
      - python
      - -c
      - |
        from pathlib import Path
        fake = Path("/data/simulated-private/fake-token.txt")
        print("private_visible:", fake.is_file())
        try:
            content = fake.read_text()
            print("private_readable:", content.startswith("FAKE_TOKEN_"))
            print("private_length:", len(content))
        except PermissionError:
            print("private_readable: false (file permissions)")

  mock_daemon:
    image: python:3.12-slim
    profiles: ["toy"]
    network_mode: "none"
    volumes:
      - type: volume
        source: mock_socket
        target: /run/mock
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket

        path = "/run/mock/control.sock"
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass

        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(path)

        # Lab mock socket only; NEVER do this on a real Docker socket.
        os.chmod(path, 0o666)
        server.listen(8)
        count = 0
        print("MOCK CONTROL READY", flush=True)

        while True:
            conn, _ = server.accept()
            with conn:
                request = conn.recv(128).strip()
                if request == b"PING":
                    answer = b"PONG\n"
                elif request == b"COUNT":
                    answer = f"{count}\n".encode()
                elif request == b"INCREMENT":
                    count += 1
                    answer = f"{count}\n".encode()
                else:
                    answer = b"ERR\n"
                conn.sendall(answer)
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import socket; s=socket.socket(socket.AF_UNIX); s.settimeout(2); s.connect('/run/mock/control.sock'); s.sendall(b'PING\\n'); assert s.recv(128).strip() == b'PONG'"
      interval: 2s
      timeout: 3s
      retries: 10
      start_period: 3s

  mock_client:
    image: python:3.12-slim
    profiles: ["toy"]
    user: "10001:10001"
    read_only: true
    network_mode: "none"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: volume
        source: mock_socket
        target: /run/mock
        read_only: true
    command:
      - python
      - -c
      - |
        import socket

        def request(command):
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(3)
                sock.connect("/run/mock/control.sock")
                sock.sendall(command + b"\n")
                return sock.recv(128).decode().strip()

        print("before:", request(b"COUNT"))
        print("increment_response:", request(b"INCREMENT"))
        print("after:", request(b"COUNT"))

volumes:
  mock_socket:
~~~

**Read the configuration carefully before running:**

- **safe_reader** receives only the public file; no private path is mounted.
- **overbroad_reader** intentionally adds the **simulated-private** directory, which holds dummy data. It still enforces **read_only: true**, non-root user, `cap_drop`, RO root filesystem, and `network_mode: none`.
- **mock_daemon** creates a **lab-only Unix socket**, not the Docker API. It modifies only an **in-memory `count` variable inside its own Python process**, controlling no containers or host resources.
- **mock_client** mounts named volume **mock_socket** with **read_only: true**; it has no TCP networking and no Docker socket.
- **mock_daemon** sets **0666 permissions on the dummy socket** so the lab's non-root user can connect. **Never run `chmod 666` on a real Docker socket.**
- **profiles: ["audit"]** and **profiles: ["toy"]** keep demonstration services out of default runs. **Profiles are not an authorization mechanism**: anyone with Docker privileges can still invoke these services explicitly.

**Why not use a real API?** To isolate Unix IPC mechanics from high-privilege Docker daemon operations and avoid examples that modify Docker host resources. The mock only reads and increments a harmless integer in the server process.

### 12. Preflight: Verify the Model and Paths

Run:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Check the effective configuration:

| Service | What Is Mounted? | Experiment Objective |
|---|---|---|
| **safe_reader** | Only **demo-host/public** RO | Container cannot see fake-private |
| **overbroad_reader** | Public RO and simulated-private RO | Read access can still exist despite RO |
| **mock_daemon** | Named volume **mock_socket** RW | Harmless IPC server |
| **mock_client** | **mock_socket** RO | Read-only mount does not block socket protocol |

**config --quiet** checks schema/syntax only; **it does not prove the Compose file is secure**. **config** may reveal resolved host paths, so avoid printing or sharing output containing sensitive info when working with real files.

**Warning about Docker access:** Anyone running **docker compose config** or **docker inspect** from a Docker-authorized account may already hold strong privileges over the daemon. In this lab, run only the stated commands against dummy data without extending tests to real host resources.

### 13. Experiment A — Narrow Mount Permits Reading Only the Public File

Run the safe service as a one-shot task:

~~~bash
docker compose run --rm --no-deps safe_reader
~~~

Expected when the public file is readable:

~~~text
public_exists: True
public_readable: True
private_visible: False
~~~

Explanation:

- **/data/public/message.txt** appears because it was explicitly mounted.
- **/data/simulated-private/fake-token.txt** does not appear because there is no mount for it.
- Even though **simulated-private** resides in the same host project, the container cannot automatically see it when only **public** is mounted.
- **network_mode: none** in the lab also removes network exfiltration paths; most importantly, the container **was never granted the private path**.

If **public_readable** throws `PermissionError`, check the **dummy file** permissions and user mapping. Never fix it by running the container `privileged` or loosening permissions on real directories. The goal is proving **mount scope** and **least privilege**, not "forcing every host file to be readable."

### 14. Experiment B — Read-Only Does Not Hide Contents of a Mounted Private Directory

Run:

~~~bash
docker compose --profile audit run --rm --no-deps overbroad_reader
~~~

Expected on lab files with standard read permissions:

~~~text
private_visible: True
private_readable: True
private_length: ...
~~~

**private_length** depends on character count and line endings in the file you created; the lesson requires no fixed number.

What happens:

1. Compose exposes **demo-host/simulated-private** to `overbroad_reader` inside the container.
2. Because the mount has **read_only: true**, modifying files via the mount is restricted.
3. The non-root process can still **open and read** it if filesystem permissions allow.
4. The container prints only status and length—**never the fake token content**—reinforcing the habit of keeping secrets out of logs.

**Risk lesson:** If this directory held **private keys, cloud credentials, or real backups**, a read-only mount still creates unnecessary data exposure. In real applications with network egress, an app flaw could transmit the read data outward. **Never use RO mode as an excuse to mount every secret into every container.**

**Note:** If host file permissions make `private_readable` false, that acts as an extra safeguard. Yet mount scope remains broader than needed: filenames and metadata may still leak, and future UID/permission or image changes could render the data readable. Narrow the mount scope in design from the start.

### 15. Experiment C — A Read-Only Unix Socket Does Not Imply a Read-Only Protocol

This is the core simulation for the Docker socket section, **without using a real Docker socket**.

Start the mock server:

~~~bash
docker compose --profile toy up -d mock_daemon
docker compose --profile toy ps -a
docker compose --profile toy logs --tail=30 mock_daemon
~~~

Expect the server to print **MOCK CONTROL READY** and become healthy after its healthcheck. It creates **/run/mock/control.sock** inside named volume **mock_socket**.

Now run the one-shot client:

~~~bash
docker compose --profile toy run --rm --no-deps mock_client
~~~

Expected on the first run (with a freshly started mock daemon starting at count 0):

~~~text
before: 0
increment_response: 1
after: 1
~~~

Run the client again:

~~~bash
docker compose --profile toy run --rm --no-deps mock_client
~~~

While the same `mock_daemon` keeps running, expected output:

~~~text
before: 1
increment_response: 2
after: 2
~~~

**Why is this notable?**

- The client **cannot perform normal filesystem writes through the volume mount** because **read_only: true** is set.
- The client can still **connect to the Unix socket** if permissions on the socket inode permit.
- The client sends **INCREMENT** over the socket; the **server** receives it and mutates the server's own `count` state.
- This is **state mutation via an API/protocol**, not the client directly writing files through the mount.

This is the conceptual mechanism explaining why **`:ro` on the Docker socket is not read-only Docker API authorization**. With the real Docker API, available commands and impacts depend on daemon/authorization and can be vastly more severe than a mock counter.

**Do not overgeneralize that every socket permits connections:** socket inode permissions, UID/GID, LSMs, mount namespaces, and server policies still govern what can connect or operate. The mock grants permissions on a **dummy socket** solely to illustrate the protocol, not as advice to alter real Docker socket permissions.

### 16. Inspecting Mounts via CLI Without Reading Sensitive Data

To verify actual mounts of **mock_daemon** while it runs:

~~~bash
docker compose --profile toy ps -q mock_daemon
~~~

Substitute **CONTAINER_ID** with the real ID:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
~~~

Expect to see named volume **mock_socket** mounted at **/run/mock**. Because the one-shot **mock_client** container is removed by **--rm** after running, no ID remains to inspect; rely on **docker compose config** and test output, or run within an observable workflow.

Do not use **docker inspect** to extract secrets or data from other containers. In real environments, mount metadata can contain **sensitive host paths** and interpolated configuration. Retain or share only necessary diagnostic data.

### 17. Experiment D — Changing Access Conditions Changes the Trust Boundary

Compare the results of the three tests:

| Model | Granted Target | Can Read Data? | Can Trigger State-Changing Impact? |
|---|---|---|---|
| **safe_reader** | Public directory RO only | Only granted public data | No control API mounted in this check |
| **overbroad_reader** | Public RO and fake-private RO | Can read fake-private per file permissions | Cannot write files directly through RO mount; reading can still leak data |
| **mock_client** | Unix control socket on RO volume | Can receive server responses | **Yes**, sends INCREMENT so the server alters its state |

**A mount is not merely "a path."** It can grant access to **static data**, **live database files**, **IPC sockets**, or a **control plane**. The very same **volumes** syntax in Compose can create completely different levels of risk.

When reviewing a mount, ask **what the mount target represents** and **whether a control endpoint sits behind that path**, rather than looking solely at the **read_only** label.

### 18. Cleaning Up the Lab Safely

When finished:

~~~bash
docker compose --profile audit --profile toy down
~~~

Default **down** stops/removes containers and project networks while **preserving named volume `mock_socket`**. Restarting **mock_daemon** removes the old dummy socket and creates a new one. `count` is an in-memory variable in `mock_daemon`, so restarting the process resets `count` to 0; it is not a business-data persistence example.

**No need for `down -v`** to finish the lab. If you deliberately want to remove `mock_socket`, verify the project name and volume ownership first; never run bulk deletion commands on a Docker host holding real Redis/PostgreSQL data.

Removing the dedicated **compose-mount-security-lab** practice directory when no longer needed can be done with ordinary file tools, without touching any confidential host directories.

### 19. How to Review a Docker Socket Mount in Compose

When spotting a line like:

~~~yaml
# READ FOR REVIEW ONLY. Do not deploy.
volumes:
  - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

conduct a **security review** using these steps:

1. **Verify the source:** Which Docker daemon's socket is it? A Linux host path, Docker Desktop VM socket, forwarded socket, or another endpoint?
2. **Verify the caller:** Which image/service mounts it, where does the image come from, and who controls updates to the image and code inside?
3. **Actual API scope:** What data/actions does the service need? Only listing containers, or actually creating/stopping containers?
4. **Daemon privileges:** Rootful or rootless? Are daemon-side authorization policies/guardrails in place? Does this workload share a daemon with production/databases?
5. **Blast radius:** Which projects, volumes, networks, secrets, and host paths fall under daemon control?
6. **Entry vectors:** Does the service expose HTTP ports, parse untrusted payloads, load plugins, run PR code, or use unvetted dependencies?
7. **Network & exfil:** Does the service have internet egress? If the API lets it alter other containers, is disabling egress on this service alone enough?
8. **Alternatives:** Can you provide an exported metadata file, a filtered event feed, or an action-scoped API broker instead of the full socket?
9. **Approval decision:** Who owns risk acceptance? Are there logs and a re-review trigger when the image/daemon/environment changes?
10. **Revocation plan:** If the workload is compromised, how do you cut access, audit daemon resources, and rotate potentially exposed secrets?

**An essential acceptance condition:** If a service does not require the Docker API to perform its primary function, **do not mount the socket**. This is usually safer and simpler than trying to make a full-control socket "read-only."

### 20. Alternatives to Mounting the Docker Socket Directly

| Need | Design Alternative to Evaluate | Limitations to Keep in Mind |
|---|---|---|
| Dashboard only needs container names/status | Export filtered metadata from a trusted infra task | Protect the export pipeline and omit sensitive fields |
| Reverse proxy needs to know backends | Service DNS, static upstreams, or narrow-privilege discovery service | May require routing updates on scale/recreate |
| CI needs to build images | Run builds on a controlled runner or isolated builder | Never grant PR code access to a production daemon |
| Automation needs to start/stop containers | Build a task broker/API with action/target allowlists and auth | The broker itself becomes sensitive and needs auditing/policy |
| Monitoring needs logs/metrics | Expose scoped observation endpoints or restricted collectors | Never grant collectors full Docker API just for convenience |
| Workload needs config files | Mount exact non-secret file/directory RO | Read access and config changes still require control |
| Workload needs passwords/tokens | Grant the right secret to the right service with minimal TTL/role | Running process can still read its granted secret |
| Dev needs Docker CLI inside a container | Consider running CLI on host/runner or an isolated daemon | Do not confuse having Docker CLI in an image with needing the host socket |

A **Docker socket proxy** with API/method allowlists can reduce privileges relative to the full socket, yet **does not automatically form a flawless trust boundary**. A seemingly "read" endpoint can still expose metadata/secrets; an allowed container-creation endpoint can carry huge impact. Evaluate **specific requests/fields/actions, API versions, and bypass vectors**, and isolate the proxy from untrusted workloads.

With Docker authorization plugins, mTLS, or remote daemons, policies must be explicitly designed and tested. **Encrypted transport does not mean the client only has read permissions.**

### 21. Special Risks on CI and Self-Hosted Runners

In CI environments, risk grows when **not fully trusted code** runs close to a Docker host:

- A pull request from an external contributor can alter test scripts, Dockerfiles, Compose YAML, or dependencies.
- If jobs have full Docker Engine access on a **shared self-hosted runner**, untrusted code can access containers/volumes of other jobs within daemon capabilities.
- If jobs also receive registry/cloud credentials, a flaw or malicious dependency can impact infrastructure beyond the Docker host.
- Long-lived shared runners raise the chance of leftover files, caches, volumes, or credentials across runs.
- Changing only **-p project-name** groups Compose containers/networks/volumes, **without isolating Docker API privileges** when all jobs share one daemon.

**Organizational principle:** Untrusted CI should run on isolated, ephemeral runners/daemons where appropriate, with minimal-scope credentials and controlled cleanup. Never mount the host Docker socket into test containers just so they can invoke `docker compose` or inspect sibling containers.

A better approach lets a **trusted CI orchestrator** drive Compose from outside the test container:

~~~text
CI orchestrator (trusted context)
    ├─ docker compose up dependencies
    ├─ docker compose run test_runner
    ├─ collect exit code and filtered logs
    └─ docker compose down specific project

Test runner container
    ├─ talks to test API/database over internal network
    ├─ needs no Docker socket
    └─ needs no host cloud credentials
~~~

**Do not turn the test runner into a Docker administrator** when its job is solely to call HTTP APIs and assert data.

### 22. What Do Hardening Layers Do—and Not Do?

Example service needing only to read a public config file:

~~~yaml
services:
  app:
    image: example/app:reviewed
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: ./config/public.yml
        target: /app/public.yml
        read_only: true
~~~

**This is an illustrative structural pattern**, not a real application image to run. The controls:

| Control | What It Typically Improves | What It Does Not Automatically Guarantee |
|---|---|---|
| **non-root user: UID:GID** | Reduces container filesystem/process privileges when host mapping aligns | Does not neutralize a Docker API endpoint the process can already connect to |
| **service `read_only: true`** | Restricts writes to the container root filesystem | Does not make RW volumes RO; does not prevent reading secrets |
| **bind `read_only: true`** | Restricts writes through that mount | Does not block reading or sending commands over an IPC socket |
| **`cap_drop: [ALL]`** | Reduces process Linux capabilities | Does not render a service with a privileged Docker socket harmless |
| **`no-new-privileges`** | Blocks some privilege-escalation paths via `exec` | Does not limit Docker API methods if the API allows them |
| **`network_mode: none`** | Eliminates most container TCP/IP networking | Does not automatically block a mounted Unix socket |
| **Avoiding `privileged`** | Avoids bypassing multiple isolation mechanisms | Risks remain if secrets or the Docker socket are mounted |
| **Proper Seccomp/AppArmor/SELinux** | Reduces syscalls/file access or execution domains per policy | Does not replace scope and control-plane privilege review |
| **Rootless/user namespaces** | Reduces/remaps OS privilege scope of daemon/workloads | Does not eliminate risk of reading data already granted to the workload |

**Hardening must preserve correctness.** An app that writes caches needs a dedicated, bounded RW temp/cache directory when the rootfs is RO. Never treat hardening as pasting random flags and skipping functional and real-permission testing.

**Never claim "non-root is completely safe."** If a socket file lets a non-root user connect to a high-privilege daemon, API power remains vast. Conversely, if filesystem permissions genuinely block the connection, the process lacks socket access; verify which mechanism is actually enforced.

### 23. Caution When Mounting Host Paths on Docker Desktop/Windows/macOS

Docker on Windows/macOS typically runs Linux containers inside a VM or integration layer. A bind mount **./demo-host/public** is mapped by Docker Desktop from the host directory into the container through the platform's file-sharing subsystem.

This introduces differences you must check:

- **/etc** inside a Linux container is not the same filesystem as **/etc** on macOS.
- A socket path inside the VM is not necessarily a native socket of the desktop OS.
- File permissions from NTFS/macOS/WSL can be translated across the file-sharing layer, so UID/GID and RO behavior may differ from expectations.
- Mounting **./** from a repository can accidentally expose sensitive files even without pointing to a system directory.
- An absolute path may resolve on the **Docker daemon host** rather than the CLI machine when using a remote daemon; verify the Docker context.

**Do not rely on path names alone to claim the host is protected or exposed.** In real assessments, verify daemon location, resolved mount sources, and the platform's permission model.

### 24. Designing Narrow Mounts for Real Applications

Instead of mounting the entire repository:

~~~yaml
# Pattern requiring review due to broad scope.
services:
  app:
    image: example/app:dev
    volumes:
      - .:/workspace
~~~

consider mounting only the exact paths needed:

~~~yaml
services:
  app:
    image: example/app:dev
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
      - type: bind
        source: ./config/public.yml
        target: /workspace/config/public.yml
        read_only: true
~~~

If the app needs to write caches or outputs:

~~~yaml
services:
  app:
    image: example/app:dev
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
      - type: volume
        source: app_cache
        target: /workspace/cache

volumes:
  app_cache:
~~~

Here host source stays RO and outputs write to a dedicated volume. This is an example of **narrowing privileges and host mount scope**, though the app still needs trusted images, minimal privileges, and input/output controls.

**Avoid placing secret files next to public configs unless unavoidable.** Separate non-sensitive config paths from directories storing private keys, tokens, or dumps. When a service needs a secret, grant that exact secret via an appropriate mechanism with bounded lifetime and permissions.

### 25. Checking Source Paths Before Deploy

A review should answer:

1. **What path does `source` resolve to after interpolation?** Empty or wrong env vars can widen a mount unexpectedly.
2. **Does it point to a file or directory?** Typos or missing paths can fail or create unexpected directories depending on syntax/version.
3. **Are symlinks involved?** The real target may lie elsewhere than the visible name; verify on the actual filesystem/platform.
4. **Is it inside the project, or pointing to system/credential folders?**
5. **Where is the target inside the container?** Does it shadow image files, code, dependencies, or other secrets?
6. **Do RO/RW and UID/GID satisfy least privilege?**
7. **Who controls the image and code running under the mount?**
8. **Are resources granted outside mounts?** Networks, devices, Docker API endpoints, privileged mode.
9. **Can the mount be replaced by copying build artifacts, service configs, or scoped secrets?**
10. **Are auditing, rotation, and cleanup ready in case of exposure?**

In **bind** long syntax, some Compose versions support disabling automatic creation of missing host directories:

~~~yaml
services:
  app:
    image: example/app:dev
    volumes:
      - type: bind
        source: ./config/public.yml
        target: /app/public.yml
        read_only: true
        bind:
          create_host_path: false
~~~

This helps prevent path typos from creating unintended directories, yet **does not verify the file is safe, valid, or free of secrets**. Verify support in your Compose version before relying on it.

### 26. Inspecting Compose Config Without Leaking Sensitive Content

Use the exact set of Compose files and project name:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config
~~~

**config --quiet** checks Compose schema/expression validity; it does not scan image vulnerabilities or validate mount safety. **config** displays merged YAML, resolved paths, volumes, secrets, users, and other security fields.

When reviewing in CI/production:

- Do not automatically print full **docker compose config** into public logs if it contains interpolated variables, sensitive mount paths, or protected config details.
- Check for **docker.sock** or host credential directories across all merged files, not only the base file. An override can introduce risky mounts.
- Inspect **volumes** on every service, including profiled services or rarely executed workflows.
- Do not confuse **profiles** with security: a service with **profiles: [admin]** can still be explicitly targeted and started by anyone with Docker access.
- Do not read only the Dockerfile: runtime Compose mounts can shadow image filesystems or add privileges absent from the Dockerfile.
- Check **secrets**, **devices**, **privileged**, **pid**, **network_mode**, **userns_mode**, **cap_add**, and any boundary-altering settings.

**Approval note:** Never assume exit 0 from `config` means a security review PASSED. It only validates the Compose model; whether a mount is secure requires a threat model and real verification.

### 27. Common Misconceptions

**Misconception A — "Mounting `docker.sock:ro` only allows viewing containers."**

False. **RO on a bind mount** is not a Docker API filter. A full-privilege Docker Engine endpoint can still accept resource-mutating requests. Remove the full socket or enforce permissions at the actual API/daemon layer.

**Misconception B — "Running user 10001 is safe even with the socket mounted."**

Insufficient. Non-root users reduce filesystem read privileges, yet if the process can connect to an administrative endpoint, API power is not constrained by UID alone.

**Misconception C — "A credentials directory mounted RO cannot cause data loss."**

False. Readable credentials can let an actor access and modify resources outside the container, even outside the Docker host.

**Misconception D — "Adding `profiles: [admin]` hides a dangerous service."**

False. Profiles affect only default service selection in Compose commands; they **do not authenticate users or forbid targeting the service**.

**Misconception E — "Without published ports, a container cannot exfiltrate secrets."**

Unreliable. A service may still have network egress over the default network or other endpoints. Having no inbound ports does not mean egress is blocked.

**Misconception F — "No network blocks the Docker socket."**

Insufficient. A mounted Unix socket is a local IPC channel, independent of whether the container has a TCP network interface.

**Misconception G — "Named volumes and backups are automatically protected by Docker."**

Incorrect. Volumes require separate backups, access control, and lifecycle rules. Any container granted an unneeded volume can read/write per mount permissions.

**Misconception H — "Sharing `docker.sock` under different Compose project names isolates them."**

Incorrect for Docker API permissions. Project labels/names are not an authorization boundary if the client holds global daemon access.

### 28. Troubleshooting and Security Review

| Observation / Finding | Cause or Misconception | Remediation |
|---|---|---|
| Service has **docker.sock:ro** | Assumed RO mount makes API RO | Block design or review Docker API privileges; find socket-free alternative |
| Third-party image demands `docker.sock` | Product uses Docker discovery/control | Identify required endpoints, vet vendor, isolate daemon/broker |
| Non-root container still reads secret | File permissions/UID mapping allow it, and path is mounted | Do not mount unneeded secrets; enforce least privilege |
| Mounting **./** exposes `.aws`/`.ssh` in repo/workspace | Overbroad bind scope | Mount narrow `src`/`config`; reorganize data directories |
| RO rootfs yet process alters backend via API | RO rootfs does not limit network/socket APIs | Enforce authorization on the control plane |
| **network_mode: none** yet `mock_client` still INCREMENTs | Mounted Unix socket IPC | Intended demonstration behavior; remove unnecessary sockets |
| **Permission denied** reading dummy file in lab | Non-root user or host file permissions block reading | Check dummy file; never loosen permissions on real directories |
| **Cannot connect** to mock Unix socket | Mock server not ready, wrong socket path/permissions | Check `mock_daemon` logs/health, volume/path; start server before client |
| File mount turns into a directory | Missing source path/typo and auto-create behavior | Verify source, use `create_host_path: false` where supported |
| CI PR can run Docker commands on shared runner | Runner grants overly broad daemon scope | Isolate runner/daemon, restrict code/credentials, use ephemeral workers |
| Container has RO cloud credentials yet accesses cloud | Token privileges do not depend on RO mount | Remove credentials, reduce scope, rotate, audit |
| Docker Desktop differs from native Linux | Different filesystem sharing/daemon VM | Check Docker context, mount source, actual permissions |
| **docker compose config** does not warn about socket risk | Valid schema is not security policy | Perform manual review/policy scan and threat modeling |
| Rare-profile service has dangerous mount | Reviewer checked only default services | Review all services, profiles, and overrides |
| Mounted secrets leak in logs | App/debug tool prints files/env/errors | Stop logging secrets, rotate, control log retention |
| Workload has `privileged` and full socket | Multiple isolation bypasses | Strip excess privileges, isolate environments, conduct strict review |
| Credentials leaked, unknown if abused | Missing audit/rotation | Revoke tokens, check logs, change permissions, assess blast radius |

**Safe diagnostic sequence:** Identify file set → read effective config → list mounts, user, and API endpoints → identify sensitive assets → evaluate image/process trust → determine worst-case impact if compromised → remove or narrow mounts → re-review before running.

### 29. When a Dangerous Mount Has Already Been Deployed

Do not merely edit YAML and assume the risk is gone. Check whether the process may already have read secrets or used daemon privileges:

1. **Identify service/container, lifetime, and environment** (dev, CI, staging, production).
2. **Assess trust of image, source, and processed inputs**, checking for indicators of compromise per policy.
3. **Reduce/revoke privileges:** edit Compose to remove the mount, recreate containers under the updated config, and stop risky workloads if needed and authorized.
4. **Assess potentially exposed data:** tokens/keys, backups, host configs, Docker metadata, and info from sibling workloads.
5. **Rotate/revoke potentially read credentials**, rather than just removing the file from the container.
6. **Audit Docker daemon resources**: containers, networks, volumes, images, and unexpected changes within that privilege scope.
7. **Examine integrity of the host/runner and artifacts** if untrusted code had full Docker API access.
8. **Record the incident and update policies**, adding reviews or automated checks to prevent recurrence.

In production, follow your organization's incident response procedures without destroying logs/evidence or taking irreversible destructive steps. A **`compose up -d`** container recreate updates only future runtime config; it **does not automatically revoke leaked keys or undo prior resource changes**.

### 30. Practice Questions and Exercises

**Exercise 1 — Distinguishing data from control privileges.** One container mounts a config file RO; another mounts the Docker socket RO. Why can't both be classified at the same risk level just because both specify **:ro**?

**Exercise 2 — Avoid mounting secrets.** A service needs only **./config/public.yml**, yet Compose bind-mounts all of **./config/** which also holds production tokens. Write a narrower long-syntax mount and explain the eliminated risk.

**Exercise 3 — Reading is still dangerous.** A cloud credentials directory is mounted read-only. Why must an auditor still evaluate the token's cloud permissions and the container's egress?

**Exercise 4 — Mock socket.** Run the `mock_daemon` and `mock_client` lab. Explain why **read_only: true** on the volume does not stop the client from sending **INCREMENT**, and why this test needs no real Docker socket.

**Exercise 5 — Docker API authorization.** A monitoring tool claims it uses the Docker socket only to read metadata. List five security review questions to answer before deciding to grant the socket.

**Exercise 6 — Rootless.** Compare rootful and rootless daemons. Why does rootless reduce blast radius without making full Docker API access harmless?

**Exercise 7 — UID and mounts.** A container runs as user 10001 with `cap_drop: ALL`, yet mounts a secret file readable by that UID. Can it read the secret? Which permission/scope needs changing to avoid granting unneeded secrets?

**Exercise 8 — Profiles are not RBAC.** A service under the `admin` profile mounts the socket. Why is this still a security issue even though default **docker compose up** does not start it?

**Exercise 9 — Untrusted CI.** A shared self-hosted runner handles external PRs and production deployments with Docker daemon access. Propose how to separate runners/daemons, scope credentials, and isolate projects.

**Exercise 10 — Docker Desktop.** Why shouldn't you assume every mount on Docker Desktop has the same impact as host root on native Linux? What should be checked regarding daemon location and shared directories?

**Exercise 11 — Risk matrix.** Rank these mounts by impact: public config RO, private key RO, database directory RW, Docker socket RO. Explain confidentiality/integrity/control-plane impact in context.

**Exercise 12 — Response to token exposure.** A container was able to read **~/.aws** via a bind mount before a vulnerability was found. Why isn't removing the mount and restarting enough? List steps for rotation, auditing, and privilege reduction.

**Exercise 13 — No network.** If a container has no TCP network yet has a Unix socket to a control server, can it still cause changes on the server? Use the harmless mock lab to prove it.

**Exercise 14 — Preventing path typos.** Why inspect source paths before `up` and consider **create_host_path: false**? What does this help with, and what does it not solve?

**Exercise 15 — Backups vs. host mounts.** An app needs access to a vetted export file, but currently mounts all of **/var/lib/docker/volumes**. Propose how to place just that artifact into a dedicated volume/file to minimize privileges.

**Exercise 16 — Socket proxy.** Why does a Docker socket proxy with an API allowlist reduce risk while still requiring review of request methods, backend privileges, metadata, and bypass possibilities?

**Exercise 17 — Security review checklist.** Given a Compose file with **user**, **privileged**, **cap_add**, **volumes**, **secrets**, **network_mode**, and **profiles**, describe the order for determining effective privileges rather than judging single flags in isolation.

**Exercise 18 — Cross-app mount exposure.** An API and a database share a Docker host; the API container mounts the Docker socket despite not needing container control. If the API suffers RCE, how can sibling workloads/volumes be impacted within daemon scope?

### 31. Compose Security Approval Checklist

- [ ] I know the actual Docker daemon/context for each environment.
- [ ] I inspect all merged Compose files, not just the base file.
- [ ] I audit **every service**, including services enabled only under profiles.
- [ ] I distinguish filesystem bind mounts from IPC/control-plane sockets.
- [ ] I do not assume **docker.sock:ro** means a read-only API.
- [ ] I understand the Docker socket typically grants very high privileges in rootful environments.
- [ ] I account for differences across rootless/remote/Desktop rather than applying mechanical assumptions.
- [ ] I know which host directories may hold credentials, backups, or private data.
- [ ] I never mount **/**, **/etc**, home directories, or secret folders just for debugging convenience.
- [ ] I use narrow bind mounts and **read_only** when writes are unneeded.
- [ ] I remember that read-only does not stop **reading** or **exfiltrating** mounted files.
- [ ] I do not treat profiles, Docker project names, or omitted published ports as security access controls.
- [ ] I use non-root users, `cap_drop`, `no-new-privileges`, and RO rootfs where suitable.
- [ ] I understand hardening flags do not make a full-control Docker API safe.
- [ ] I keep secrets separated from non-sensitive configuration.
- [ ] I evaluate trust of images, dependencies, PR code, and CI runners.
- [ ] I avoid granting the Docker socket to test containers and untrusted workloads.
- [ ] I choose socket-free alternatives whenever possible.
- [ ] I review network egress, log redaction, and secret rotation.
- [ ] I enforce real authorization/access controls if an API broker is strictly required.
- [ ] I ran the lab using only **dummy data and the mock Unix socket**, never the host Docker socket.
- [ ] I have a re-review plan whenever images, daemon privileges, or mounts change.
- [ ] I never run **docker compose down -v** or `prune` carelessly to resolve a security finding.
- [ ] I know removing a mount does not revoke secrets or undo prior actions.

### 32. Summary

The lab illustrates two very different boundaries:

- A **narrow mount** lets the application see only necessary data; an **overbroad directory mount**, even RO, exposes files the application does not need.
- A **Unix socket** is a communication endpoint; **RO on the filesystem mount does not restrict actions allowed by the server's protocol**. With the Docker socket, the server is the Docker daemon—a component holding power over containers and many host resources within daemon scope.

Finish the lab project with:

~~~bash
docker compose --profile audit --profile toy down
~~~

This command does not touch any real Docker socket and preserves named volume **mock_socket** by default. Cleaning up the exact project avoids accidentally affecting stacks holding Redis/PostgreSQL volumes on the same host.

**Expected outcome:** You can inspect a Compose model and assess **which host assets are exposed to containers**, **who could abuse those privileges if a workload is compromised**, and **which consequences are not solved by `:ro` or surface hardening flags**. Whenever encountering Docker socket or sensitive directory mounts, you know to question the control plane, data exposure, blast radius, and least-privilege alternatives instead of treating them as harmless technical paths.
