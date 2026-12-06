# Simulating Port, DNS, Write Permission, and Out-of-Memory Faults

A team has just packaged an API into a Docker image, run it with Docker Compose, and observed the container showing `Up`. The browser cannot reach the API via the host port; the frontend service occasionally reports not finding a hostname; a file-writing job reports `Permission denied`; and another service suddenly exits with code 137. If you only try `docker compose restart`, all four faults may still recur because they originate at **four different boundaries**: port forwarding, name resolution on the network, filesystem permissions, and memory/cgroup resources.

This lab belongs to the **End-to-End Practice** chapter of the Docker module, connecting knowledge of Docker Engine, image/container, Compose, bridge network, volume, process/healthcheck, cgroup, permissions, and troubleshooting. Learners will create **an isolated Compose project**, intentionally inject four faults, collect evidence, explain root causes, fix the right layer, and re-verify — **without disabling the firewall, elevating the container to privileged, or deleting data outside the lab**.

**Expected output:** a before/after evidence table for each incident, four diagnoses clearly distinguishing root causes, the fixed lab configuration, and a runbook for handling the same classes of faults on staging/production. Never consider a container automatically restarting as the end of an incident.

## 1. End-to-End Thinking: From Client to Application and Resources

~~~mermaid
flowchart TD
    CLIENT["Host browser / curl"] --> PUB["Host IP:HOST_PORT"]
    PUB --> MAP["Docker port publishing"]
    MAP --> LISTEN["Container IP:APP_PORT<br/>application listener"]
    PROBE["Container probe"] --> DNS["Docker DNS / service name"]
    DNS --> LISTEN
    LISTEN --> APP["Application process"]
    APP --> FS["Writable volume / UID / ACL"]
    APP --> MEM["Cgroup memory / OOM policy"]
    FS --> RESPONSE["Application completes task"]
    MEM --> RESPONSE
~~~

These four types of faults can occur independently, yet from the user's perspective all of them can manifest as failed requests, timeouts, or HTTP 5xx.

| Fault group | Right diagnostic question | Key measurement |
|---|---|---|
| **Port** | Is the host port forwarding to the right container port? Which port is the app listening on? | `docker compose port`, internal health, HTTP from host |
| **DNS** | Does the name `api` resolve from the **calling container**? Are the two services on the same network? | `socket.getaddrinfo` from probe, network attachment |
| **Write permission** | Does the app UID have permission to write to the **exact mount target**, and is the filesystem writable? | `id`, `ls -ld`, Python test write into volume, logs |
| **Memory** | Was the container killed by kernel OOM, an application error, or another signal? What are the limit and memory peak? | `docker inspect .State.OOMKilled`, ExitCode, logs, cgroup |

### 1.1. From "There Is an Error" to "There Is Evidence"

Use this sequence:

~~~text
Symptom from the exact client
    → Identify the failing layer
    → Cross-check with a control check at the preceding/following layer
    → Propose one small change
    → Apply strictly within the lab scope
    → Re-verify with the same client + logs + state
    → Document the root cause and how to prevent recurrence
~~~

Do not change `ports`, hostname, UID, and memory limit simultaneously: when everything changes at once, you can no longer tell which action caused the result.

### 1.2. Table Distinguishing Common Messages

| Message / symptom | Hint | Cannot yet conclude |
|---|---|---|
| `Could not resolve host` or `Name or service not known` | DNS / name / network scope | That the app is dead |
| `Connection refused` | Possible missing listener or active rejection | Always caused by firewall |
| `Connection timed out` | Route, firewall DROP, unresponsive host/application | Only caused by Docker DNS |
| HTTP 200 inside API, host fails | Port mapping, bind address, host path | That healthcheck suffices for end-to-end |
| `PermissionError: [Errno 13]` | UID/GID/ACL/file mode/SELinux or policy | Fix with `chmod 777` |
| `Read-only file system` | Rootfs/mount is set read-only | Same root cause as UID mismatch |
| Exit code `137` | Process received SIGKILL (128+9), possibly OOM | Definitely OOMKilled |
| `OOMKilled=true` | Runtime recorded container was OOM-killed | Memory limit should be raised unconditionally |
| Exit code `1` + traceback | App exception / config / permission | Docker Engine is broken |

**Important:** A `healthy` container only proves *the container's healthcheck* passed; a healthcheck calling loopback may completely miss host publishing or inter-service DNS faults.

## 2. Safety Boundaries and Lab Prerequisites

The lab intentionally simulates faults; **do not run on production, and do not use an unauthorized Docker context**. The commands below are instructions for a personal machine or an assigned sandbox Engine.

### 2.1. Minimum Prerequisites

- Docker Engine running Linux containers, supporting the Docker Compose plugin and user-defined bridge networks.
- Ability to pull `python:3.12-alpine`, or substitute an organization-approved Python image with equivalent capabilities. Using a tag in the lab is for learning convenience; production should choose a vetted digest.
- At least ~512 MiB of free host/VM memory for the lab containers; the OOM exercise uses cgroup hard limits and therefore requires a backend that enforces limits.
- Host IPv4 loopback port **18088** available. If occupied, choose another host port and replace it consistently across files and commands.
- Permission to create a **lab project, network, and named volume**. The lab does not create host bind directories and does not mount the Docker socket.
- Working inside a dedicated practice directory, such as `docker-e2e-fault-lab`; do not share the directory with another Compose project.
- Confirm the project name `e2e-fault-lab-009` does not collide with an existing project; if it collides, change `name:` for the lab and re-check resources.

### 2.2. Actions Not to Take

- Do not run `--privileged`, `network_mode: host`, `pid: host`, or grant `CAP_SYS_ADMIN`.
- Do not disable UFW/firewalld, do not expose the Docker API port, and do not modify daemon.json.
- Do not run `docker system prune`, `docker volume prune`, or `docker compose down -v` on a shared Engine.
- Do not perform OOM testing on a server that is already low on memory or running important workloads.
- Do not use production registries, databases, or secrets in the lab project.
- Do not run `chown -R` on production directories. The lab only changes ownership on **its dedicated named volume**, using a helper container with a narrow mount scope.
- Do not run unbounded stress tests; the memory test service here does not restart and only allocates a small capped amount.

### 2.3. Check Docker Context and Project Name

~~~bash
docker context show
docker info --format 'engine={{.Name}} os={{.OperatingSystem}}'
docker compose version
docker compose ls
docker volume ls
~~~

You must identify the exact Engine. With Docker Desktop, the Engine runs inside a Linux VM/WSL, so VM resources may differ from host RAM figures. With a remote Docker context, every container/volume/cgroup in the lab will be created **on the remote daemon host**; never assume running commands from a laptop is automatically local/safe.

## 3. Lab Architecture: One Project, Four Isolatable Faults

~~~mermaid
flowchart LR
    HOST["Browser/curl on host"] -->|"127.0.0.1:18088"| PUB["Docker published port<br/>intentionally mis-mapped 8081"]
    PUB -.-> API["api:8080<br/>Python HTTP server"]
    PROBE["probe container<br/>wrong API_HOST"] -->|"DNS lookup"| API
    WRITER["writer UID 10001"] -->|"write /data"| VOL["writer_data volume<br/>owner root 0700"]
    ADMIN["perms helper<br/>lab-only UID 0"] -->|"change owner"| VOL
    OOM["memstress<br/>48 MiB cgroup"] --> PRESSURE["Allocate 96 MiB memory"]
~~~

| Compose service | Role | Initial state |
|---|---|---|
| `api` | HTTP server on port 8080, localhost healthcheck | Host publishing intentionally forwards to 8081 |
| `probe` | Client container on the same bridge network | `API_HOST=api-typo.invalid` (wrong name) |
| `perms` | Permission helper **for the lab volume only** | Can set owner root:root, mode 0700 |
| `writer` | Non-root process UID/GID 10001 writing a file | Denied if volume is root:root mode 0700 |
| `memstress` | Process allocating byte arrays and touching memory pages | Limited to 48 MiB memory, used for OOM observation |
| `labnet` | Project user-defined bridge network | Service discovery by name `api` |
| `writer_data` | Dedicated named volume for file-write exercise | Contains no real data |

To prevent test containers from starting unnecessarily, `probe`, `perms`, `writer`, and `memstress` use **Compose profiles**. Calling a service directly by name lets Compose activate that service without enabling the entire profile.

## 4. Creating a Reproducible `compose.yaml` File

Inside `docker-e2e-fault-lab`, create exactly this single `compose.yaml` file. The configuration **intentionally contains faults** in the default port mapping and DNS — this is not a production configuration.

~~~yaml
name: e2e-fault-lab-009

services:
  api:
    image: python:3.12-alpine
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=8m
    environment:
      BIND_ADDRESS: "0.0.0.0"
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -u
      - -c
      - |
        import os
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path not in ("/", "/healthz"):
                    self.send_error(404)
                    return
                body = b"api-ok\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        bind = os.environ.get("BIND_ADDRESS", "0.0.0.0")
        print(f"listen={bind}:8080", flush=True)
        ThreadingHTTPServer((bind, 8080), Handler).serve_forever()
    ports:
      - "127.0.0.1:18088:8081" # INTENTIONAL FAULT: app listens on 8080
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
    networks:
      - labnet

  probe:
    image: python:3.12-alpine
    profiles: ["tools"]
    environment:
      API_HOST: "api-typo.invalid" # INTENTIONAL FAULT: wrong DNS name
    networks:
      - labnet

  perms:
    image: python:3.12-alpine
    profiles: ["tools"]
    user: "0:0"
    volumes:
      - writer_data:/data
    command:
      - sh
      - -c
      - "chown 0:0 /data && chmod 700 /data && ls -ld /data"

  writer:
    image: python:3.12-alpine
    profiles: ["writing"]
    user: "10001:10001"
    read_only: true
    volumes:
      - writer_data:/data
    command:
      - python
      - -u
      - -c
      - |
        from pathlib import Path
        p = Path("/data/proof.txt")
        p.write_text("writer-ok\n", encoding="utf-8")
        print(f"wrote {p}", flush=True)

  memstress:
    image: python:3.12-alpine
    profiles: ["memory"]
    user: "10001:10001"
    read_only: true
    restart: "no"
    mem_limit: 48m
    memswap_limit: 48m
    command:
      - python
      - -u
      - -c
      - |
        import time
        blocks = []
        for i in range(24):
            block = bytearray(4 * 1024 * 1024)
            for offset in range(0, len(block), 4096):
                block[offset] = 1
            blocks.append(block)
            print(f"allocated={(i + 1) * 4}MiB", flush=True)
            time.sleep(0.05)
        print("allocation completed", flush=True)
        time.sleep(1)

networks:
  labnet:
    driver: bridge

volumes:
  writer_data:
~~~

### 4.1. Why Does This Config Never Touch Host Data?

There are no bind mounts to `/srv`, `/var/run/docker.sock`, or personal paths. All data written in the exercise is stored in the `writer_data` volume whose actual name is prefixed with the Compose project. Containers `api` and `writer` run non-root and have read-only root filesystems. Helper `perms` only mounts the lab volume at `/data`; it **has UID 0 inside the container**, but **has no `--privileged` or Docker socket**. In production, ownership changes must be governed separately and should not default to a root helper.

### 4.2. Reason for Choosing the Python Standard Library

`http.server` and `urllib.request`/`socket` let us test HTTP, DNS, and the filesystem without installing curl, dig, netcat, npm, or diagnostic tools into a production image. The Python container here is **for the lab only**, not a production web server with appropriate TLS, authentication, or attack hardening.

### 4.3. Why Intentionally Mis-Map 18088:8081?

The app calls `ThreadingHTTPServer(..., 8080)`; the container's healthcheck calls `127.0.0.1:8080`, so it can report healthy. Yet the host's published port forwards to **container port 8081**, where no listener exists. This demonstrates that **a passing healthcheck does not prove host reachability**.

### 4.4. Why Set `API_HOST=api-typo.invalid`?

This is an invalid hostname with the `.invalid` suffix reserved for name-resolution testing; it is **not the service name `api`** on the Compose network. Containers on the same network locate each other by service name or configured alias; Docker embedded DNS does not guess past typos.

### 4.5. Why Touch Every Memory Page in `memstress`?

The operating system can allocate virtual address space without immediately committing all physical pages. The loop assigning `block[offset]=1` on each 4 KiB page ensures the process actually touches memory instead of merely registering an allocation intent; `mem_limit/memswap_limit` enforce caps at the cgroup level when the Engine supports them.

## 5. Preflight the Compose File Without Creating Containers

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config --volumes
docker compose config --images
~~~

Expect `config --quiet` to exit with code 0 if your Compose version understands the file and the image/names are syntactically valid; the remaining commands list services, profiles, volumes, and images. Never infer that:

- A valid file parse means port 18088 is free.
- Docker automatically knows the app listens on 8080 just because `ports` specifies target 8081.
- Docker will fix the hostname `api-typo.invalid` for you.
- The Python image is safe for production without going through registry policy.
- Docker Desktop or a remote Engine enforces memory cgroups identically to every Linux host.

If `memswap_limit` is not supported by the Engine/Compose, record that **the memory lab cannot run as designed** on that host; do not report OOM PASS from assumed outcomes. Choose a supported Linux Engine/sandbox or walk through the memory section as a tabletop exercise.

## 6. Baseline Measurements Before Fault Injection

The lab starts with two intentional faults, yet first you must verify that **the API is alive inside its container**. Start only `api`:

~~~bash
docker compose up -d api
docker compose ps -a
docker compose logs --tail 30 api
~~~

`docker compose up -d api` may pull the image if not cached locally; run only on an authorized Engine. Once ready, logs must show a line like:

~~~text
listen=0.0.0.0:8080
~~~

Verify health from inside:

~~~bash
docker compose exec -T api python -c \
  'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8080/healthz",timeout=3); print(r.status, r.read().decode()); r.close()'
~~~

Expect HTTP `200` and `api-ok` printed. Do not expect TLS from the app: the Python test server only uses HTTP in the lab.

Test from the `probe` container on the same network:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; r=urllib.request.urlopen("http://api:8080/healthz",timeout=3); print(r.status, r.read().decode()); r.close()'
~~~

Expect `200 api-ok` as well. This command **intentionally uses the correct hostname `api`**, not the faulty `API_HOST` variable; this proves the network/HTTP path works before reproducing the DNS fault separately.

Table:

| Check location | URL | Expected |
|---|---|---|
| Inside `api` | `127.0.0.1:8080/healthz` | 200 |
| From `probe` on `labnet` | `api:8080/healthz` | 200 |
| Host published port | `127.0.0.1:18088/healthz` | **FAIL in initial state** |
| Container healthcheck | Local port 8080 | Healthy despite wrong host mapping |

If the first two tests fail, **do not move on to the port-publishing fault**. Inspect logs, image/Engine, network, and the app listener first.

## 7. Incident 1 — Host Published Port Pointing to the Wrong Container Port

### 7.1. Reproduce on the Exact Client Path

From the Docker host (on Windows PowerShell use `curl.exe`):

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

This command is designed not to receive HTTP 200. Depending on the NAT/userland-proxy backend, you may see connection refused, reset, empty reply, or timeout. **Do not tie the lab result to a single error string.**

However:

~~~bash
docker compose ps
docker compose logs --tail 20 api
docker compose port api 8081
~~~

will show that `api` can be healthy, the app is listening on 8080, and Docker publishes **host 18088 to container 8081**. `docker compose port api 8080` will have no matching host mapping under this faulty configuration.

### 7.2. Distinguish Three Different Ports

~~~text
Host IP:          127.0.0.1  (host loopback, not the API container)
Host port:        18088
Mapped container: 8081       ← WRONG
Application port: 8080       ← RIGHT
~~~

Docker port publishing does not auto-detect which port a process listens on; `EXPOSE 8080` metadata (if present in the image) also **does not change mapping 8081 into 8080**.

### 7.3. Fix Exactly One Line

In `compose.yaml`, change:

~~~yaml
ports:
  - "127.0.0.1:18088:8081"
~~~

to:

~~~yaml
ports:
  - "127.0.0.1:18088:8080"
~~~

Keep the hostname, network, image, and Docker firewall unchanged.

~~~bash
docker compose config --quiet
docker compose up -d api
docker compose port api 8080
curl -i --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

`docker compose up -d api` picks up the port configuration change and may recreate the container; `docker compose restart api` **does not** apply changes to an already created host port binding. Once the app is ready, expect the host to receive `HTTP/1.0 200 OK` and body `api-ok`. Python's `BaseHTTPRequestHandler` may default to HTTP/1.0; that is not a sign of breakage.

### 7.4. Why Not Open Port 18088 to the Internet to Fix It?

The wrong port sits **inside the target mapping**. Changing the host bind from `127.0.0.1` to `0.0.0.0` does not change container target 8081 and can expose the lab across the LAN. Never disable the firewall or switch to `network_mode: host` once the root cause has been proven to be `8081` instead of `8080`.

## 8. Bind Address Variant: API Healthy Yet Other Containers Cannot Connect

The main scenario simulates a port-mapping fault, but you must distinguish it from a fault with similar symptoms: the application binding only to `127.0.0.1` **inside the container**.

With the port mapping **already fixed to 18088:8080**, change:

~~~yaml
environment:
  BIND_ADDRESS: "0.0.0.0"
  PYTHONDONTWRITEBYTECODE: "1"
~~~

to:

~~~yaml
environment:
  BIND_ADDRESS: "127.0.0.1"
  PYTHONDONTWRITEBYTECODE: "1"
~~~

Apply with:

~~~bash
docker compose up -d api
docker compose ps
~~~

Expected behavior:

- `docker compose exec api` calling `127.0.0.1:8080`: **PASS**.
- Container `probe` calling `api:8080`: **FAIL**, even though DNS `api` still resolves.
- Host browser calling `127.0.0.1:18088`: **FAIL**, because traffic is forwarded to the container IP while the app only accepts container loopback.
- The internal loopback healthcheck may remain **healthy**.

Restore `BIND_ADDRESS` to `0.0.0.0`, run `docker compose up -d api`, and re-test both client paths. **`0.0.0.0` inside a container is a wildcard bind address, not a URL for clients to enter, nor does it mean publishing on every host interface.**

### 8.1. Log Two Distinct Causes in the Ticket

| Fault | App loopback | Probe `api:8080` | Host `18088` | Root cause |
|---|---|---|---|---|
| Host maps to port 8081 | PASS | PASS | FAIL | Host publishing |
| App listens only on container 127.0.0.1 | PASS | FAIL | FAIL | App bind address |
| Correct configuration | PASS | PASS | PASS | Lab path passes |

This is why you must test **from the container itself → a container on the same network → the host**, rather than concluding from `healthy`.

## 9. Incident 2 — Wrong DNS From a Client Container

### 9.1. Set Preconditions Before Testing DNS

Before this section, ensure the configuration is restored:

~~~yaml
environment:
  BIND_ADDRESS: "0.0.0.0"
  PYTHONDONTWRITEBYTECODE: "1"
ports:
  - "127.0.0.1:18088:8080"
~~~

~~~bash
docker compose up -d api
docker compose ps
~~~

If the API is not listening or not on the same network, client commands may fail at the **TCP/app layer**, causing misinterpretation of DNS errors.

### 9.2. Reproduce the Hostname Fault From the Exact Namespace

Service `probe` has:

~~~yaml
environment:
  API_HOST: "api-typo.invalid"
~~~

Run **inside the probe container**:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import os,socket; h=os.environ["API_HOST"]; print("lookup=",h,flush=True); print(socket.getaddrinfo(h,8080,type=socket.SOCK_STREAM))'
~~~

Expect Python to raise `socket.gaierror` / name resolution failure and exit non-zero. This is an **intentionally induced error result**, not a sign to reset all of Docker. The `.invalid` suffix is reserved for invalid names in public DNS; in environments with special DNS/hosts overrides, still verify the actual outcome.

**Why run from `probe`?** Docker embedded DNS operates within the container's network namespace and network attachments. Running `nslookup api` on your laptop failing is normal because Compose service names **do not automatically exist in host DNS**.

### 9.3. Control Experiment: Right Name on the Same Network

Override `API_HOST=api` **for a single probe run only**:

~~~bash
docker compose run --rm --no-deps -e API_HOST=api probe python -c \
  'import os,socket; h=os.environ["API_HOST"]; print(socket.getaddrinfo(h,8080,type=socket.SOCK_STREAM))'
~~~

Expect one or more valid container addresses, not the host IP of port 18088. Next, test real HTTP:

~~~bash
docker compose run --rm --no-deps -e API_HOST=api probe python -c \
  'import os,urllib.request; h=os.environ["API_HOST"]; r=urllib.request.urlopen("http://"+h+":8080/healthz",timeout=3); print(r.status, r.read().decode()); r.close()'
~~~

Expect `200 api-ok` once the API is ready. The evidence proves **the container network and app listener still work**, and only the endpoint name was wrong.

### 9.4. Fix the Configuration Durably

In `compose.yaml`, change `probe.environment.API_HOST`:

~~~yaml
environment:
  API_HOST: "api"
~~~

Then re-run `docker compose run --rm --no-deps probe ...` **without `-e`**. The command now picks up the correct default name from the Compose model.

When editing an environment variable of **an already-created container service**, `docker compose restart` does not automatically replace environment values captured at container creation time; `docker compose up` is usually required so Compose recreates it. In this lab `probe` is a one-off container, so each new `run` reads the current config.

### 9.5. Distinguish DNS Lookup From TCP Reachability

~~~mermaid
flowchart TD
    TEST["Probe: API_HOST:8080"] --> DNS{"getaddrinfo succeeds?"}
    DNS -->|"No"| NAME["Wrong name, alias, shared network, or DNS"]
    DNS -->|"Yes"| TCP{"TCP connect succeeds?"}
    TCP -->|"No"| BIND["Wrong container port/bind address/network policy"]
    TCP -->|"Yes"| HTTP{"HTTP /healthz returns expected?"}
    HTTP -->|"No"| APP["App route, TLS/proxy/readiness"]
    HTTP -->|"Yes"| GOOD["Container-to-container path passes"]
~~~

A successful `getaddrinfo` **does not** prove port 8080 is listening. Conversely, a `Connection refused` error after DNS succeeds must never be "fixed" by adding `extra_hosts` and pinning dynamic container IPs.

### 9.6. DNS Errors Are Not Always Typos

| Symptom | What to check | Fix |
|---|---|---|
| `api-typo.invalid` does not resolve | Hostname value in env | Use `api` |
| `api` does not resolve despite correct spelling | Are probe and api on the same network? | Check `networks` and project name |
| `api` resolves but connect fails | Listener/port/health | Test TCP to `api:8080` |
| Internet DNS fails while `api` resolves | Upstream DNS/egress/proxy | Check allowed resolvers/routes |
| DNS returns stale IP after recreate | App cache/stale hosts entry | Re-resolve/retry, remove static IP |
| Host browser cannot resolve `api` | Service names exist only in Docker network | Use host published port/ingress |
| `localhost:8080` inside probe fails | That is probe's loopback | Call `api:8080` |

You can inspect the lab network:

~~~bash
docker network inspect e2e-fault-lab-009_labnet
~~~

This is the **expected Compose-project network name**; if you changed `name:`, obtain the actual name using `docker network ls` or container inspect data instead of hard-coding the old name. Network inspect output may contain internal IPs/metadata; share only within an appropriate scope.

## 10. Incident 3 — Non-Root UID Cannot Write to Named Volume

### 10.1. Why Shouldn't `writer` Run as Root?

`writer` has:

~~~yaml
user: "10001:10001"
read_only: true
volumes:
  - writer_data:/data
~~~

This separates **process runtime privileges** from **permissions on mounted data**. A read-only root filesystem restricts writes into the image layer, while **a mounted named volume remains writable** if UID/GID and filesystem policy permit.

Do not run the application as root or `privileged` merely to bypass a write permission error. In production, changing volume ownership must follow change control and preserve data safety.

### 10.2. Intentionally Lock the Volume to root:root Mode 0700

Before running, verify you are on the right Docker context and lab project. Then:

~~~bash
docker compose run --rm --no-deps perms
~~~

The `perms` service is invoked directly despite belonging to profile `tools`; it runs a **UID 0 helper mounted only to the lab named volume**:

~~~text
chown 0:0 /data
chmod 700 /data
ls -ld /data
~~~

The output may resemble:

~~~text
drwx------  2 root root ... /data
~~~

This simulates file owner/mode without altering production host volumes. If `chown` is denied due to rootless mode, user namespaces, or the volume driver, **stop and record this as an environment limitation** rather than relaxing `--privileged` or host mounts to force it through.

### 10.3. Collect the Writer Identity

Before writing files, check the writer container's UID/GID:

~~~bash
docker compose run --rm --no-deps writer python -c \
  'import os; print("uid=",os.getuid(),"gid=",os.getgid())'
~~~

Expect `uid=10001 gid=10001` on Linux containers. Running as UID 10001 does not grant write access to a directory owned by UID 0 with mode 0700.

### 10.4. Reproduce the Write Fault

~~~bash
docker compose up -d writer
docker compose ps -a writer
docker compose logs --tail 50 writer
~~~

`writer` simply runs a script writing `/data/proof.txt` and exits. Because `/data` is root-owned mode 0700, Python normally reports:

~~~text
PermissionError: [Errno 13] Permission denied: '/data/proof.txt'
~~~

You will normally see the container `Exited (1)`. **`Exited (1)` is the expected result for this test case**, not a sign that Docker Engine failed. If the script writes successfully, check the volume's owner/mode: `perms` may not have run or the data driver behaves differently.

### 10.5. Separate UID Errors From Read-Only Rootfs Errors

One observation step:

~~~bash
docker compose run --rm --no-deps perms sh -c 'ls -ldn /data'
~~~

Expect owner UID 0, GID 0, mode 0700. `writer` has UID 10001, GID 10001.

Distinguish them:

| Symptom | Mechanism |
|---|---|
| `Permission denied` writing `/data` owned by root:root mode 0700 | POSIX file permissions |
| `Read-only file system` writing to rootfs without a writable mount | `read_only: true` or read-only mount |
| `Permission denied` even though UID/mode look right | Possibly ACL, SELinux/AppArmor, userns, volume driver |
| `No space left on device` | Disk/inodes/quota, not file mode |
| Writer starts fine yet DB fails | Outside a simple volume-file write test |

Never solve every error with `chmod 777`, `user: root`, or removing `read_only: true`.

### 10.6. Fix Volume Ownership Strictly Within Lab Scope

Only because this is a **self-created lab volume**, we can run the mount-scoped helper to set ownership to the writer's UID/GID:

~~~bash
docker compose run --rm --no-deps perms sh -c \
  'chown 10001:10001 /data && chmod 700 /data && ls -ldn /data'
~~~

The output should show owner UID 10001 / GID 10001 and mode 0700. Production mechanisms must account for **actual UID/GID, ACLs, SELinux labels, drivers, and backups**. A `chown` operation must never be assumed safe for a database volume or shared storage.

Recreate the writer container to run the script with the new permissions:

~~~bash
docker compose up -d --force-recreate writer
docker compose ps -a writer
docker compose logs --tail 50 writer
~~~

Expect writer to print a line like `wrote /data/proof.txt` and exit with code 0. Use `--force-recreate` because writer previously exited; re-running must be explicit rather than relying on stale state.

Verify the file from an **observation-oriented read** (the helper still mounts RW, though the command is read-only):

~~~bash
docker compose run --rm --no-deps perms sh -c 'cat /data/proof.txt'
~~~

Expected:

~~~text
writer-ok
~~~

Caution: `perms`'s default command **resets ownership back to root**; when inspecting only, you must override the command with `sh -c 'cat ...'` as above. Accidentally running `docker compose run perms` again after fixing will reintroduce the mode 0700 ownership fault.

### 10.7. Why Not Drop Non-Root Privileges?

UID/GID 10001 is an application isolation decision; you should **provision proper ownership and mounts** rather than widening process privileges. Production can use controlled init jobs, storage-driver ACLs, or corresponding Kubernetes/Swarm mechanisms; never default to `chown`ing entire host trees to force it to work.

**Data lesson:** A named volume has a lifecycle independent of containers. `docker compose up`/recreate does not automatically alter existing ownership. A permission error can keep recurring across many restarts unless the root cause in storage provisioning/policy is fixed.

## 11. Variant: Write Permission and Read-Only Filesystem Are Two Different Errors

To observe the difference, after `writer` successfully writes to the volume:

1. The app runs with `user: 10001` and rootfs has `read_only: true`.
2. It **can write** `/data/proof.txt` because the mounted volume belongs to UID 10001.
3. It **cannot write** `/etc/fault-lab.txt` on the root filesystem because rootfs is read-only; `/tmp` is also not writable unless a tmpfs or volume is provisioned.

Only when permitted for learning or testing, try:

~~~bash
# IN THE LAB WRITER CONTAINER ONLY; intentionally triggers read-only rootfs error.
docker compose run --rm --no-deps writer python -c \
  'from pathlib import Path; Path("/etc/fault-lab.txt").write_text("x")'
~~~

The result is designed to fail, typically `OSError: [Errno 30] Read-only file system`. Do not infer this error shares the same root cause as the earlier `Permission denied`.

**Recommendation:** keep rootfs read-only and mount **only the write paths genuinely needed** (data, cache, temp). For Java apps, inspect `java.io.tmpdir`, log paths, and directories libraries write to; configure narrowly scoped tmpfs/volumes. Never turn the whole container writable or privileged to avoid identifying write paths.

## 12. Incident 4 — Out of Memory: Distinguishing OOM Kill From Other Exits

### 12.1. Cgroup Limits Do Not Create Extra RAM

In `memstress`:

~~~yaml
mem_limit: 48m
memswap_limit: 48m
restart: "no"
~~~

Where supported by the runtime, `mem_limit` caps container memory, and setting `memswap_limit` equal to `mem_limit` prevents additional swap usage under Docker's memory+swap accounting model. A Docker Desktop VM also imposes an overall limit above containers; host memory pressure is a separate concern.

**Do not run the OOM test on an Engine without cgroup memory enforcement, or on a machine low on RAM.** If the Engine reports memory/swap limits unsupported, mark that lab part **SKIPPED due to environment limitation** rather than claiming Docker OOM-killed it.

### 12.2. Why Allocate 96 MiB and Touch Pages?

The script in the Compose file allocates 24 blocks of 4 MiB each, totaling up to ~96 MiB unless killed earlier. It uses a loop touching each page so physical memory is actually charged, then holds references in `blocks`. With a 48 MiB limit on a compliant runtime, the process may be kernel OOM-killed before the loop finishes.

The process reads no secrets, makes no Internet calls, creates no files, and spawns no child processes. `restart: "no"` prevents a restart loop, and the expected data size stays within small lab bounds.

### 12.3. Run the Test in the Sandbox Engine

~~~bash
docker compose up -d memstress
docker compose ps -a memstress
docker compose logs --tail 60 memstress
~~~

`docker compose up -d memstress` starts the process and returns, while the script may exit very quickly. Check `ps -a` after a few seconds. Logs may print several `allocated=...MiB` lines and stop abruptly; Docker does not necessarily print the word "OOM" into process stdout when the kernel delivers SIGKILL.

### 12.4. Verify Actual State via Docker Inspect

Find the container ID:

~~~bash
docker compose ps -a -q memstress
~~~

In Bash/WSL/macOS shells:

~~~bash
CID="$(docker compose ps -a -q memstress)"
docker inspect "$CID" \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} status={{.State.Status}}'
docker inspect "$CID" \
  --format 'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}}'
~~~

On PowerShell, run:

~~~powershell
$cid = docker compose ps -a -q memstress
docker inspect $cid --format '{{.State.OOMKilled}} {{.State.ExitCode}}'
docker inspect $cid --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}'
~~~

**Expected when cgroup OOM actually occurs**:

~~~text
oom=true exit=137 status=exited
~~~

`137 = 128 + 9` is the standard shell exit code when a process receives `SIGKILL`. **Do not infer OOM from 137 alone**: `docker kill`, external signals, or another stop mechanism can also deliver SIGKILL. The `State.OOMKilled=true` field adds runtime evidence recording that the container was OOM-killed.

If `OOMKilled=false` and the process exits 0 on its own, memory cgroups may not be enforced as expected, the workload may not have crossed the effective limit, or the kernel/Engine/platform behaves differently. Inspect `HostConfig.Memory`/`MemorySwap`, daemon warnings, and cgroup capabilities; **do not force 1 GiB allocations** just to get a screenshot.

### 12.5. Do Not Rely Only on `docker stats` to Conclude

~~~bash
docker stats --no-stream
~~~

`docker stats` provides a resource snapshot of running containers; `memstress` may have died before sampling and therefore won't appear. Using `docker inspect` together with logs provides far stronger evidence for a brief OOM event.

Additionally, a Python `MemoryError` (allocation fails while the process can still handle it) **differs** from a kernel OOM kill. Both warrant investigating the memory budget, yet observation and exit codes differ.

### 12.6. Fix by Reducing Memory Demand, Not Immediately Raising Limits

Inside `memstress.command` in the lab file, change:

~~~python
for i in range(24):
~~~

to:

~~~python
for i in range(3):
~~~

The script now touches at most 12 MiB from the blocks, typically below the 48 MiB cgroup limit even with Python runtime overhead. Keep `mem_limit/memswap_limit` unchanged to verify the fix takes effect **if the environment enforces limits**.

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate memstress
docker compose ps -a memstress
docker compose logs --tail 60 memstress
~~~

If the process completes, `Exited (0)` and `OOMKilled=false` represent a clean outcome for the lighter workload. **Collect initial OOM status before `--force-recreate`**, because recreating deletes the old container and its inspect evidence.

### 12.7. When Should You Raise the Memory Limit?

Raise it only when justified by:

- Actual memory usage and workload profile (heap, native, threads, cache, allocations).
- Available host/VM capacity and impact on other containers.
- Whether it is a memory leak or a short peak; can the app be optimized or concurrency reduced?
- Java `-Xmx` and container-awareness, and remaining headroom for metaspace/native memory.
- Orchestrator memory requests/limits and OOM/restart policy.
- Cgroup memory/swap, file cache, and runtime cgroup v1/v2 metrics.
- Budget and SLOs, plus impact on databases and other backends.

**Replacing 48 MiB with 4 GiB just to silence errors without checking the host can turn a single-container incident into a host-wide outage.** Fix memory demand and capacity policy properly, and never treat a restart loop as auto-recovery.

## 13. Optimizing Diagnostic Skill: Test Where the Fault Occurs

| Test | Context | If pass | If fail |
|---|---|---|---|
| `docker compose config --quiet` | Compose CLI | Model parses cleanly | YAML/interpolation error |
| `docker compose ps -a` | Engine/Compose project | Container status visible | App/HTTP readiness unknown |
| `docker compose logs api` | API process | Startup log visible | App failed before listener |
| `urllib localhost:8080` inside API | API network namespace | App local listener OK | App/port/process |
| `urllib api:8080` from probe | Docker bridge + DNS | Container network and app OK | DNS/bind/port/network |
| `curl 127.0.0.1:18088` on host | Host port forwarding | Publishing path OK | Mapping/host bind/firewall |
| `getaddrinfo(API_HOST)` from probe | DNS from exact client | Name resolves | Wrong name/network scope |
| `id` and `ls -ldn /data` | UID and volume permissions | Permission metadata visible | Check ACL/SELinux distinction |
| Writer creates `/data/proof.txt` | Non-root container + volume | Storage writable for exact UID | Owner/mode/read-only/quota |
| `inspect OOMKilled/ExitCode` | Container lifecycle | OOM root cause evidenced | Analyze signal/app exit |
| `HostConfig.Memory` | Engine resource limits | Limit configured | Enforcement not yet proven |
| Business smoke from real client | End-to-end | Functional requirement met | Locate first failing hop |

**Never use an inside-the-container measurement to claim the entire path from host/client works.**

## 14. Capturing Evidence and Maintaining Reproducibility

For each fault, record:

~~~text
Project name / Docker context / Engine name
Time of test / image reference
Fault introduced (one precise change)
Expected failure and its location
Observed command + exit code + sanitized output
Cross-check from one neighboring network/permission/resource layer
Root cause and evidence
Minimal remediation
Observed success after remediation
Security/capacity impact and rollback
~~~

Example record for the port fault:

~~~text
Fault: api.ports target=8081; app listens 8080
Internal health: PASS 200
Probe api:8080: PASS 200
Host 127.0.0.1:18088: FAIL
Port inspect: host18088 -> container8081
Fix: change target to 8080; recreate api
After: host HTTP 200, internal HTTP 200
Root cause: published container port mismatch
~~~

Example for the volume fault:

~~~text
Fault: /data owned by UID0 mode0700
Writer runtime identity: UID10001/GID10001
Writer error: PermissionError [Errno 13]
Fix: set ownership UID10001 only on isolated lab volume
After: writer exit 0, proof.txt content=writer-ok
Root cause: mismatch between runtime identity and volume owner
~~~

Never attach access tokens, DB passwords, production `docker inspect .Config.Env`, or private network topology beyond the authorized sharing scope to evidence reports.

## 15. Reproducing Multiple Faults Without Confusing Causes

After the four isolated cases, learners can drill **multiple simultaneous faults**, while **not fixing all of them at once**:

1. Set the API host mapping back to `8081` (port fault).
2. Set `probe.API_HOST` to `api-typo.invalid` (DNS fault).
3. Run `perms` to reset volume ownership to root:root mode 0700 (write fault).
4. Change `memstress` back to `range(24)` (memory fault).
5. Record the initial state, then fix **only one fault per turn**, checking at the corresponding client path.

If both port and DNS are wrong, someone only calling `http://api-typo.invalid:18088` from `probe` will fail at **DNS** before reaching the port layer. You cannot tell from that error whether mapping 8081 is right or wrong; you must cross-check with `api:8080` and `docker compose port api 8081`.

If `writer` hits a permission error at the same time `memstress` OOMs, they occur on **two independent services**. Never fix writer permissions by raising `mem_limit`, and never fix memory by running `chown`.

### 15.1. Ordered Diagnostic Matrix

| Turn | Test | Result when all faults are active | Action |
|---|---|---|---|
| 1 | API loopback 8080 | PASS | Confirm app is alive |
| 2 | Probe `api:8080` | PASS | App network healthy |
| 3 | Host `127.0.0.1:18088` | FAIL | Fix mapping 8081→8080 |
| 4 | Probe using `API_HOST` | FAIL DNS | Fix hostname to `api` |
| 5 | Writer into `/data` | FAIL permission | Fix volume owner to right UID |
| 6 | Memstress `OOMKilled` | TRUE if cgroup enforced | Reduce allocation, verify cgroup |
| 7 | All tests | PASS | Record evidence and final state |

**Note:** Testing `api:8080` from `probe` in turn 2 differs from `probe` calling `API_HOST=api-typo.invalid` in turn 4. That isolates the hostname fault and is not a contradictory result.

## 16. Staging/Production Remediation Runbook: Minimal and Reversible

### Step 1 — Verify the Right Target

~~~bash
docker context show
docker compose ps -a
docker compose config --quiet
~~~

In real environments you must pass the exact `-f`, `-p`, profiles, and context. Never run educational fault-injection commands against production.

### Step 2 — Identify the Exact Symptom and Timeline

When did it start: right after deploy, after a Compose change, after volume permission updates, or as traffic increased? Capture the client URL/source, stack trace, exit code, `OOMKilled`, HTTP status, and resource metrics for that exact timeframe.

### Step 3 — Layer Isolation

- DNS fails to resolve: check name and shared network, do not adjust memory.
- DNS passes yet TCP fails: check listener/container port and network policy.
- Internal API OK yet host fails: check published host IP/port and firewall.
- Permission fails on data mount: check owner, UID/GID, read-only flags, and SELinux.
- Exit 137: inspect `OOMKilled` and memory usage; do not attribute to OOM unconditionally.

### Step 4 — Protect Data, Secrets, and Rollback Capability

Before changing UID/GID on a production volume, back up data and verify mappings/ownership. Before raising memory limits on a multi-tenant host, verify spare capacity. Before opening a host port, verify security policy. Never use `compose down --volumes`, `system prune -a --volumes`, or `privileged` to resolve these incidents.

### Step 5 — Minimal Change and Verification

Fix the exact field, permission, or resource; apply via `docker compose up` whenever the configuration requires recreating containers, not just restarting stale containers. Re-verify **from the real client**, logs, and health, ensuring no new exposure was introduced.

### Step 6 — Record Root Cause and Prevention

Add appropriate checks into CI/CD:

- Assert Compose port mappings against the actual application listener.
- Integration tests from a **real client container on the same network** using service DNS.
- Non-root volume write tests and mount-permission checks before deploy.
- Memory load tests, `OOMKilled` monitoring, and capacity budgeting.
- Backups, rollout gates, and a rollback plan for config/data incompatibility.

**A good runbook clearly states *which specific fault was fixed* and *which issues remain unaddressed*.**

## 17. Resources and Safe Permissions After Fixes

These four simulated faults often tempt beginners into harmful workarounds:

| "Quick fix" | Why it is dangerous / misses root cause | Proper measure |
|---|---|---|
| Publish `0.0.0.0:18088:8081` | Still targets wrong container port and may expose service publicly | Fix target 8080, keep host loopback if local-only |
| Add `extra_hosts` to every service | Pins dynamic IPs, hides incorrect network membership | Use Compose service names / shared network |
| Run writer as `user: root` or `privileged` | Escalates app privileges, masks volume ownership fault | Provision proper UID/GID/mount |
| `chmod 777` across volume/host | Anyone can write, breaks security boundary | Least privilege for required identity |
| Disable `read_only: true` entirely | Opens unrestricted writes to rootfs | Mount narrowly scoped write paths |
| `restart: always` for OOM | Can cause crash loops without fixing memory leak | Check `OOMKilled`, fix allocation/capacity |
| Raise `mem_limit` arbitrarily high | Can starve the host/VM and sibling services of RAM | Size based on metrics and headroom |
| Remove memory limits | Loses isolation against runaway allocations | Configure sensible limits, test workload |
| Disable firewall | Expands attack surface | Fix port mapping, preserve ingress policy |
| Delete volume and recreate | Data loss / permission cause remains unsolved | Fix permissions on the actual volume and verify backups |

Production standards may include user namespaces, SELinux/AppArmor, read-only rootfs, non-root images, cgroup limits, and registry policies. This lab does not require disabling any of them.

## 18. Distinguishing Docker Desktop, Linux Engine, and Remote Contexts

The exact same Compose file can exhibit different symptoms when the host OS, Engine mode, or storage driver changes. **Never use platform differences as an excuse to skip verification.**

### 18.1. Native Linux Engine

On Linux, daemon bridges/veths, cgroups, filesystem ownership, and the host firewall attach directly to the Engine machine. With rootless mode, user namespaces, or specialized volume plugins, `chown` and cgroup enforcement can behave differently from rootful Engine.

Conditions to confirm:

- Docker network driver is user-defined bridge.
- Kernel/cgroups support memory limits and `memswap_limit` as used in the lab.
- Named volume ownership/mode maps cleanly under any active user namespace.
- Host port 18088 is unused.
- The CLI operator has Engine access without exposing the Docker socket to app containers.

### 18.2. Docker Desktop on Windows/macOS

Docker Desktop normally runs Linux containers inside a VM/WSL and forwards published ports to the host OS. Therefore:

- Host browsers testing `127.0.0.1:18088` are a valid path when Compose publishes on loopback.
- Container IPs on a bridge network are typically **not** addresses you should type into the host browser.
- The Docker Desktop VM's memory ceiling differs from total Windows/macOS RAM; you may need to check it beforehand if constrained, though never raise VM memory just to "guarantee a kill."
- Volumes are managed inside the Engine/backend VM, not directly as Windows Explorer paths.
- Rootless/userns/permission behavior in the backend may differ from a bare Linux host.

PowerShell does not use Bash `CID="$(docker compose ...)"` syntax. The memory section provides a PowerShell version using `$cid`; for curl on Windows, use `curl.exe` to avoid PowerShell's built-in alias.

### 18.3. Remote Docker Engine

If `docker context show` points to a remote server:

~~~text
Docker CLI: laptop
Docker Engine: remote Linux host
Host published 127.0.0.1:18088: remote host loopback
Named volume: remote Engine storage
OOM cgroup: remote Engine kernel
~~~

Running `curl http://127.0.0.1:18088` **on your laptop** when the Engine is remote does not test the server's host port path. For this lab, use an authorized local/sandbox Engine, or run the check from the authorized remote host itself. Never switch published addresses to `0.0.0.0` and open firewalls to compensate for localhost confusion.

### 18.4. When Cgroups or Permissions Differ From Expected

If `memswap_limit` is rejected by the Engine, that exercise cannot prove OOM as planned. If the `perms` helper cannot `chown` the volume due to a user namespace or driver, do not bypass restrictions: document clearly that the environment does not support that condition and switch to an authorized sandbox.

**An environment limitation is a valid reported outcome** when backed by solid evidence. Never create a real incident on a host just to force screenshots to match the guide.

## 19. Consolidating Results From All Four Faults Into One Evidence Table

After finishing all fixes, build this table:

| Fault | Before-fix evidence | Minimal change | After-fix evidence | Valid conclusion |
|---|---|---|---|---|
| Port 8081/8080 | Internal `200`, host FAIL, mapping target 8081 | `ports` target → 8080 | Host `200` and probe `200` | Wrong target port |
| Wrong DNS hostname | `getaddrinfo(api-typo.invalid)` fails, `api` resolves | `API_HOST=api` | Probe resolves + HTTP `200` | Wrong hostname/config |
| Volume write permissions | Writer UID 10001, /data owner 0 mode 0700, `PermissionError` | Chown **lab volume** to UID 10001 | Writer exit 0, `proof.txt` valid | UID/mode mismatch |
| Limit-induced OOM | `OOMKilled=true`, exit 137, memory cap active | Reduce touched bytes 96→12 MiB | Exit 0, OOMKilled=false | Workload exceeded memory budget |

If an "after-fix" check fails, never mark it PASS. Continue finding the root cause or record `SKIPPED: platform unsupported` with evidence.

### 19.1. Timing of Evidence Collection Matters

Collect evidence **before recreating**, because old container IDs, logs, and inspect states can be overwritten. Distinguish:

- **Config evidence:** `compose.yaml` and rendered `docker compose config`.
- **Runtime evidence:** `docker compose ps -a`, `docker inspect`, runtime mounts/ports.
- **Client evidence:** curl/socket checks from the exact expected location.
- **Application evidence:** logs, HTTP responses, written files.
- **System evidence:** cgroup/Engine/host capacity and operator context.

A pass at one layer never represents all other layers.

### 19.2. Never Copy Secrets Into Records

In this dummy-data exercise, logs contain only `api-ok` and `writer-ok`. On real systems, never paste `docker inspect .Config.Env`, tokens, connection strings, credential helpers, SSH keys, or personal data into open tickets.

## 20. Final End-to-End Lab Acceptance Along Exact Client Paths

Run only after you have:

- Fixed API host mapping to `127.0.0.1:18088:8080`.
- Set `api.BIND_ADDRESS=0.0.0.0`.
- Fixed `probe.API_HOST=api`.
- Set `writer_data` ownership to UID/GID 10001, mode 0700.
- Reduced `memstress` from `range(24)` to `range(3)` if the memory lab is supported.
- Confirmed the right Docker context and that all prior steps ran inside the lab project.

### 20.1. Check API and Host Port

~~~bash
docker compose config --quiet
docker compose up -d api
docker compose ps
docker compose port api 8080
curl -fsS --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

Expect body `api-ok`. `curl -f` may omit HTTP headers while exiting 0 on a valid HTTP response. If the API is not immediately ready after `up -d`, inspect logs/health and perform bounded retries rather than ignoring failures.

On PowerShell:

~~~powershell
curl.exe -fsS --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

### 20.2. Check DNS From Client Container

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import os,urllib.request; h=os.environ["API_HOST"]; r=urllib.request.urlopen("http://"+h+":8080/healthz",timeout=3); print(r.status,r.read().decode());r.close()'
~~~

Expect `200 api-ok`. If a DNS error appears from `probe`, check the Compose service name/network before touching host ports.

### 20.3. Check File Using Writer Identity, Not the Root Helper

~~~bash
docker compose run --rm --no-deps writer python -c \
  'from pathlib import Path; print(Path("/data/proof.txt").read_text(encoding="utf-8"))'
~~~

Expect `writer-ok` (possibly with a newline). This command runs under UID/GID 10001 mounting the same volume, proving the actual application identity can read the file it created. This **does not prove persistence across host failures**, only permissions within the lab.

### 20.4. Check Memory After Fix

~~~bash
docker compose ps -a memstress
docker compose ps -a -q memstress
~~~

Get the container ID of `memstress` run **after** fixing the script, then inspect:

~~~bash
# Bash/WSL/macOS:
CID="$(docker compose ps -a -q memstress)"
docker inspect "$CID" \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}}'
~~~

Expect `oom=false exit=0` if the script completed cleanly. If you have not re-run `memstress` after the fix, do not mark PASS; if the environment does not support cgroups, document the limitation clearly and mark this item skipped.

### 20.5. Full Lab Checklist

~~~text
[ ] Compose model parses: PASS
[ ] api local health: 200
[ ] probe api:8080: 200
[ ] host 127.0.0.1:18088: 200
[ ] Default API_HOST equals "api"
[ ] writer UID/GID: 10001:10001
[ ] writer volume proof: writer-ok
[ ] memstress after fix: exit 0, OOMKilled=false (if supported)
[ ] Host port not opened beyond loopback
[ ] No privileged mode, Docker socket, or host bind data
[ ] Initial fault records and per-fault fixes documented
~~~

**Passing acceptance does not mean production-ready:** the lab uses a Python HTTP server with no TLS/auth, educational image tags, and a single host/volume. Production requires registry provenance, secrets, image scanning, data backups, and dedicated ingress/security policies.

## 21. Bringing Checks Into CI/CD and Pre-Deploy Gates

These four incident classes drop sharply when pipelines verify proper conditions **before release**, instead of merely checking whether containers are `Up`.

### 21.1. Port Faults

- Maintain a single source of truth for `APP_PORT` and published targets.
- Unit/integration tests verify the app actually listens on the expected port.
- Run `compose config --quiet` and policy linting to catch non-standard mappings rather than treating YAML parsing as sufficient.
- Smoke test from the host/ingress network in staging.
- Forbid arbitrary `0.0.0.0` publishing for internal APIs; review exposed surfaces.

### 21.2. DNS Faults

- Use Compose service DNS names/aliases scoped by network.
- Run integration tests **from an actual client container**.
- Never put `localhost` in configuration connecting two containers.
- Never hard-code dynamic container IPs; implement retry/backoff across service recreates.
- Test network membership, profile configs, and DNS resolution.

### 21.3. Write Permission Faults

- Run build/runtime tests with the **same UID/GID and mount ownership** as production.
- Specify explicit writable paths (volumes, tmpfs) while keeping rootfs read-only where possible.
- Test SELinux/AppArmor/ACL/volume drivers in matching environments.
- Include reviewed owner/mode provisioning steps rather than running the app as root.
- Never use `chmod 777` to turn tests green; tests must prove least-privilege permissions work.

### 21.4. Memory Faults

- Run load tests and JVM tuning against realistic profiles and cgroup limits.
- Alert on `OOMKilled`/restart counts, memory pressure, CPU throttling, and host/VM capacity.
- Set restart policies with backoff and observability rather than infinite crash loops.
- For Java, budget heap, metaspace, thread stacks, and native buffers together.
- Reserve headroom for deploys/rollbacks, databases, and co-located workloads.

### 21.5. Enforceable Release Gate Table

| Gate | Evidence | On failure |
|---|---|---|
| Artifact/source | Valid image digest/provenance/scan | HOLD |
| Compose model | Correct ports, networks, env, volume config | HOLD |
| Network | DNS/TCP/HTTP from client test path | HOLD |
| Runtime UID | Non-root, able to write permitted paths | HOLD |
| Memory | No OOM under target load, host has headroom | HOLD |
| Data | Volume/persistence/backup/rollback verified | HOLD |
| Security | Only necessary ports/secrets/permissions | HOLD |
| Recovery | Runbook, previous digest, and acceptance test ready | HOLD |

**A gate whose state is UNKNOWN never counts as PASS.** Read-only commands like `docker compose config` are necessary conditions, not sufficient ones.

## 22. Scoped Lab Cleanup While Preserving Evidence

### 22.1. Before Deleting, Confirm the Right Engine/Project

~~~bash
docker context show
docker compose ps -a
docker compose ls
docker volume ls
~~~

Verify the project is `e2e-fault-lab-009` (or your renamed project) and not a production project sharing the name. Verify the generated volume name as well before considering deletion.

### 22.2. Stop and Remove Only Lab Containers/Networks

Inside the lab directory:

~~~bash
docker compose down
~~~

By default, `down` stops and removes containers and networks managed by the project, while **not removing named volumes**. This prevents losing `writer_data` evidence before learners inspect results.

### 22.3. If You Truly Need to Delete the Lab Volume

**Do not do this by default.** Only once you have confirmed it belongs to the lab project, holds no data you need to keep, and is unused by any service, consider deleting **that single confirmed volume** with:

~~~bash
# TEMPLATE AFTER CONFIRMING THE EXACT ENGINE AND LAB VOLUME NAME.
docker volume inspect e2e-fault-lab-009_writer_data
docker volume rm e2e-fault-lab-009_writer_data
~~~

If you used a different project name, the volume name differs. `docker volume rm` is an **irreversible data deletion** in normal setups; avoid it without clear authorization. Never run `docker volume prune` or `docker system prune -a --volumes`, as they can affect resources outside the lab.

### 22.4. Do Not Delete Evidence Before Reporting

Redacted outputs and screenshots should be saved in your learning log or appropriate ticket. Capture `OOMKilled` and exit code **before** recreating `memstress`; capture permission modes **before** running `chown`; capture the old mapping **before** fixing the port. When only the post-fix config remains without before-fix evidence, it becomes hard to prove you identified the true root cause.

## 23. Real-World Scenario: Compound Fault After a Java Release

**Scenario:** A Spring Boot 3 API runs on a remote Linux Docker Engine where Compose service `api` configures `server.port=8080` while setting `ports: ["127.0.0.1:18088:8081"]`. The frontend container uses `API_URL=http://api-backend:8080` while the actual service name is `api`. The application switched to UID 10001, yet the data volume remained root:root mode 0700. The JVM runs inside a container with a 256 MiB memory limit and `-Xmx256m`, leaving no budget for metaspace, native memory, or thread stacks. At startup, the release reported `healthy` via container loopback, yet user requests return 502, file-export jobs fail on permissions, and some containers get `OOMKilled`.

### 23.1. Why Is There No Single "Magic Fix Command"?

- Frontend DNS fails because `api-backend` does not exist on the network; it cannot even reach port 8080.
- Host publishing targets the wrong port 8081 even though the app listens on 8080.
- Volume writes fail because UID 10001 lacks permission on root:root mode 0700 ownership.
- A 256 MiB max JVM heap **excludes** native memory; a 256 MiB memory cgroup can OOM under load.
- An API localhost healthcheck never tests frontend DNS, host publishing, data writes, or memory under peak load.

### 23.2. Diagnostic Sequence

| Order | Check to run | What to determine |
|---|---|---|
| 1 | Correct context/Engine/Compose config | Avoid editing the wrong cluster |
| 2 | API logs + loopback `8080` | Is the local process alive? |
| 3 | Probe `api:8080` from frontend network | Are DNS and container listener reachable? |
| 4 | Host `127.0.0.1:18088` and `compose port` | Is target 8081 wrong? |
| 5 | Inspect `API_URL` and network aliases | Is the frontend pointing to the wrong name? |
| 6 | Check UID/GID and data volume owner | Does it have needed write permissions? |
| 7 | Inspect `OOMKilled`, memory limit, JVM heap/native | Limit vs app leak vs traffic load? |
| 8 | Test business endpoint after changes | Are 502s, file exports, and performance passing? |

### 23.3. Controlled Remediation Decisions

1. Preserve backups and verify volume/data inventory; never `chown` across the host.
2. Fix the frontend endpoint to `http://api:8080` on the shared network.
3. Fix the host published target `8081` to `8080`, keeping loopback if ingress is local-only.
4. Provision volume ownership to the proper UID/GID respecting ACLs and storage owners; test file writes.
5. Profile heap/native memory and choose limits matching workload data and host capacity; do not raise blindly.
6. Apply config changes via planned Compose recreate, keeping rollback ready.
7. Verify HTTP from frontend, host/ingress, file output, and memory load tests.
8. Document the root cause of **each distinct fault** instead of lumping them together as "Docker network broke."

**If application data or schema changed during the release**, rolling back the image does not restore data; you need backups and a DB migration plan from your deployment and recovery runbooks.

## 24. Self-Directed Exercises and Grading Rubric

### 24.1. Individual Exercises

Using the lab project, perform without reading the fix sections during execution:

1. Using read-only commands, distinguish a port-mapping fault from a bind-address fault without modifying the Docker firewall.
2. Prove that a wrong hostname **inside `probe`** produces a different symptom than a TCP listener failure.
3. Capture evidence that `writer` runs as UID 10001, volume ownership is root:root mode 0700, and `PermissionError` occurs; fix only the lab volume.
4. Verify `OOMKilled=true`, exit code, and memory limit before changing the workload; document if your environment lacks cgroup support.
5. Fix all four faults, re-run the acceptance table, and preserve the final source configuration.
6. Clean up the project without unintentionally deleting the named volume.

### 24.2. 100-Point Grading Rubric

| Criterion | Max points | Passing condition |
|---|---:|---|
| Correct Docker context, project, safe scope | 10 | No production actions, no touching external data |
| Port fault | 15 | Before/after mappings captured, host & internal tests run |
| DNS fault | 15 | Failing/passing `getaddrinfo` from probe and HTTP after fix |
| Write permission fault | 15 | UID/mode, exception, owner fix, and proof file captured |
| Memory fault | 15 | `OOMKilled`/ExitCode/limit inspected and remediation justified |
| Layered root-cause isolation | 10 | No confusing DNS/port, permission/read-only, or exit 137/OOM |
| Safety and data protection | 10 | No privileged mode, host mounts, disabled firewall, or prune |
| End-to-end verification, docs, and cleanup | 10 | Tested on real clients, before/after recorded, scoped cleanup |
| **Total** | **100** | Real evidence, never submitting expected outputs as executed |

If memory cgroups are unsupported, learners may be evaluated on **limitation analysis, test design, and OOM explanation** at the instructor's discretion; never falsify results for points.

### 24.3. Self-Check Questions

- **Does `EXPOSE 8080` automatically publish a host port?** No.
- **Is host port 18088 the port the API process listens on inside the container?** No; the API listens on 8080.
- **Can `ports: 18088:8081` appear healthy while the host fails?** Yes, if the app only listens on 8080.
- **Does `docker compose restart` update a container's port binding?** No; recreate/`up` is needed.
- **Does `localhost` inside `probe` reach another API container?** No, unless sharing a network namespace in a special topology.
- **If `api` resolves from `probe` yet HTTP fails, must DNS be broken?** No; check port, bind address, network policy, and readiness.
- **Do Docker DNS service names exist automatically on the host browser?** No.
- **What fault occurs when `writer` UID 10001 fails writing to a root:root mode 0700 volume?** POSIX owner/mode mismatch.
- **Does `read_only: true` forbid writing to every RW named volume?** No; volumes are separate mounts with their own permissions.
- **Should you run `chmod 777` to fix data volume errors?** No.
- **Was the root helper in the lab given `--privileged`?** No, only a controlled mount to the dedicated volume.
- **Does exit 137 always prove OOM?** No; you must inspect `State.OOMKilled`.
- **Why touch memory page by page?** To make it much more likely cgroups charge real physical memory.
- **Can you remove `mem_limit` to cure a memory leak?** No; investigation and sizing are required.
- **Does a `docker stats` snapshot guarantee catching an OOM event?** No.
- **Where does Docker Desktop cap RAM?** Also via VM/backend limits, distinct from host RAM.
- **Which machine does a localhost bind belong to in a remote Docker context?** The daemon host, not the laptop.
- **Is reporting `SKIPPED` due to unsupported cgroups dishonest?** No, provided clear evidence and reasons are presented.
- **Can a 200 healthcheck be equated with business service readiness?** No.
- **What must be preserved after fixing?** Logs, inspect outputs, client URL/source, config, before/after evidence, and cleanup proof.
- **What is the best security principle here?** Fix at the exact failing layer while keeping permissions, ports, and resources minimal.

**Conclusion:** An end-to-end Docker lab must prove **at which boundary the system broke**, not just "retry until it works." In this lab, a wrong container target port broke host access even though the API was healthy; wrong DNS prevented the client from finding the service; UID 10001 could not write to a root:root mode 0700 volume; and memory cgroups could OOM-kill a process exceeding its budget. Remediation means **fixing one exact cause, re-measuring from the exact client path, and protecting the host and data**. Success does not mean every command exits 0: intentionally injected fault checks must fail **for the right reason**, and post-fix checks must prove the issue is gone.

## References

- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): host ports, container ports, and `EXPOSE`.
- [Docker Docs — Docker bridge networking](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and service names.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): Docker DNS service discovery in Compose.
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/): `ports`, `environment`, `profiles`, `user`, `read_only`, `mem_limit`, and `memswap_limit`.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory limits, OOM, and swap.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, lifecycle, and mount ownership.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, file access, and read-only mounts.
- [Docker Docs — Docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): container status, `OOMKilled`, and runtime metadata.
- [Docker Docs — Docker Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off diagnostic containers, profile behavior, and `--rm`.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreate and apply config changes.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): verifying local vs remote Engines.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon and container runtime isolation.

Expected results in this guide are **illustrative** and depend on Docker Engine/Compose versions, Linux cgroups, Docker Desktop/VM setup, and storage drivers. When practicing, compare **logs, Docker inspect, filesystem permissions, and real client outputs**; never treat expected sample output in this document as proof that you executed a check successfully.
