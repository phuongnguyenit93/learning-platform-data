# Exposing Debug Ports and Restricting Access Scope

## Lesson Objectives

After completing this lesson, you can:

- Trace a debugger connection from an IDE on the development machine to a process inside a container, distinguishing the **address the debugger listens on inside the container** from the **address Docker publishes on the host**.
- Declare `ports` in short syntax `127.0.0.1:HOST_PORT:CONTAINER_PORT` and long syntax with `host_ip`, `published`, `target`, and `protocol`.
- Explain why `9229:9229` or `0.0.0.0:9229:9229` is risky, and why `expose` or Dockerfile `EXPOSE` is not an access control mechanism.
- Separate debug ports from the Compose base using a development-only override file, verify `ports` merging, and remove the port when debugging ends.
- Practice the Node.js inspector with Docker Compose: run a normal HTTP server, enable the inspector inside the container, attach via `127.0.0.1:9229`, then return to a non-debugger configuration.
- Recognize differences among Node.js debug ports, Python `debugpy`, and Java JDWP; avoid unintentionally leaving debuggers enabled in CI/prod.
- Handle Docker Desktop/WSL 2/remote Docker daemon setups, port conflicts, wrong bind addresses, `network_mode: host`, IDE attach, and container network security boundaries.
- Create a minimal verification checklist before sharing a Compose stack with teammates or pipelines.

This lesson belongs to the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**. The module teaches how to declare and operate multi-container apps using services, networks, volumes, environment variables, and healthchecks; build reproducible dev or integration-testing stacks; and manage dependencies, secrets, persistent data, and runtime issues. A debugger port is invaluable for breakpoints or inspecting call stacks, yet it exposes a **highly privileged access surface** quite different from an ordinary HTTP port.

## 1. Start with a Network Diagram: Where Does the IDE Connect?

Suppose a Node.js API runs in service `api`, while the IDE runs on the same development host.

```text
              HOST RUNNING LOCAL DOCKER
┌───────────────────────────────────────────────────────┐
│ IDE / Chrome DevTools                                 │
│   │                                                   │
│   │ TCP connection to 127.0.0.1:9229                  │
│   ▼                                                   │
│ Docker published port: 127.0.0.1:9229                 │
└───┬───────────────────────────────────────────────────┘
    │ Docker forwards across container network
    ▼
┌───────────────────────────────────────────────────────┐
│ api container                                         │
│  Node inspector: 0.0.0.0:9229                         │
│  HTTP server:    0.0.0.0:3000                         │
│          ▲                                            │
│          └── other containers on same network can     │
│              also reach api:9229 unless blocked       │
└───────────────────────────────────────────────────────┘
```

**The two `0.0.0.0` / IP addresses at the two layers mean different things:**

1. `--inspect=0.0.0.0:9229` is the **address the Node process listens on inside the container**. On a normal bridge network, Docker needs the process listening on an address reachable via the container interface; listening only on `127.0.0.1` **inside the container** is usually insufficient for port publishing.
2. `127.0.0.1:9229:9229` in Compose is the **host address where Docker publishes the port**. Binding only host loopback avoids directly exposing this port on all LAN/public host interfaces in standard setups.

**Do not swap the two layers.** Putting `127.0.0.1` in the Node command and `0.0.0.0` in Compose is not an equivalent configuration.

### 1.1. Four Questions to Answer

Before enabling debugging, determine:

- **Which process** speaks the debugger protocol? Node inspector, `debugpy`, JDWP, Delve, or another tool?
- Which **port and interface inside the container** does it listen on?
- Which **host IP:port** will Docker publish?
- Who can reach that port: the IDE on the host, another host process, a container on the same network, machines on the LAN, VPN, or the Internet?

A setup is only valid when all four questions are answered—not merely when the IDE shows an **Attach** button.

## 2. Docker Compose `ports`: Host IP, Host Port, and Container Port

### 2.1. Short Syntax

```yaml
services:
  api:
    image: node:22-alpine
    ports:
      - "127.0.0.1:9229:9229"
```

In `HOST_IP:HOST_PORT:CONTAINER_PORT`:

| Part | Example | Meaning |
| --- | --- | --- |
| `HOST_IP` | `127.0.0.1` | IP on the **host** where Docker publishes. |
| `HOST_PORT` | `9229` | Port the IDE connects to on the Docker host. |
| `CONTAINER_PORT` | `9229` | Port the debugger process listens on **inside the container**. |
| `/PROTOCOL` | `/tcp` | Transport protocol, defaults to TCP. |

Wrap the entire mapping string in double quotes. YAML can misparse numbers or colon sequences if unquoted, especially in complex mappings.

**Comparison:**

```yaml
ports:
  # Recommended for local debuggers on standard Docker Engine/Desktop:
  - "127.0.0.1:9229:9229"

  # AVOID for debuggers without separate network protection:
  # - "9229:9229"
  # - "0.0.0.0:9229:9229"
```

When `HOST_IP` is omitted, Docker typically publishes on **all host interfaces**, not only loopback. The port may become reachable from LAN/VPN or externally depending on routing and firewalls.

### 2.2. Long Syntax with `host_ip`

```yaml
services:
  api:
    image: node:22-alpine
    ports:
      - name: node-inspector
        target: 9229
        published: "9229"
        host_ip: 127.0.0.1
        protocol: tcp
```

This is equivalent for basic port semantics. Fields:

- `target`: container port.
- `published`: host port, written as a string.
- `host_ip`: host bind address, e.g., `127.0.0.1`.
- `protocol`: `tcp` for Node inspector, `debugpy`, and JDWP.
- `name`: descriptive label for the mapping, not a hostname/DNS entry or ACL.

Long syntax works well when you want explicit clarity during code review or dynamic per-environment overrides.

### 2.3. Do Not Confuse `expose` with `ports`

```yaml
services:
  api:
    image: node:22-alpine
    expose:
      - "9229"
```

`expose` **does not create a host port mapping**. It documents a port intended for internal network communication. Conversely, another service **on the same Compose network** can connect to `api:9229` whenever the process is listening, even without declaring `expose`.

Similarly, `EXPOSE 9229` in a Dockerfile is metadata/documentation of intended ports; it does not publish ports to the host.

**Security takeaway:** removing `ports` or `expose` does not automatically block peer containers on the same network from reaching the debugger. Inspect the **listener, network topology, and actual permissions**.

### 2.4. Do Not Combine `ports` with `network_mode: host`

```yaml
# Do not use this pattern with network_mode: host
services:
  api:
    image: node:22-alpine
    network_mode: host
    ports:
      - "127.0.0.1:9229:9229"
```

`network_mode: host` shares the host's network namespace where supported; `ports` does not apply as in bridge networking, and Compose may report an error. Worse, if the app runs `--inspect=0.0.0.0:9229` in host networking, the debugger listens directly on **every host interface**.

For this lesson, **use the default bridge network and loopback publishing**, never host networking as a "quick fix" for IDE connection issues.

Sources: [Docker Docs — Compose ports](https://docs.docker.com/reference/compose-file/services/#ports), [Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/), and [Compose networking](https://docs.docker.com/compose/how-tos/networking/).

## 3. Why Debug Ports Are Far More Dangerous Than Normal HTTP Ports

Debuggers are built to **control execution**: set breakpoints, inspect variables, evaluate expressions, inspect stacks, and sometimes mutate state. Many debug protocols **lack strong built-in authentication**.

Node.js warns that exposing the inspector on a public address or `0.0.0.0` reachable by untrusted parties can allow **arbitrary code execution** inside the debugged process. Python `debugpy` issues the same warning. Java JDWP must likewise be treated as a high-privilege port.

An attacker does not need to pass through the app's HTTP authentication flow. Once a debugger grants code execution, they can read anything the application has access to, including config files or secrets mounted into that service.

### 3.1. Exposure Levels

| Configuration / Access Path | Who Can Attempt to Connect? | Assessment for Debugging |
| --- | --- | --- |
| Debugger disabled | No debug listener in container. | **Safer**; default for CI/prod. |
| Listener active, no host port published | Processes/containers with network route to listener. | Still needs network isolation; does not mean "nobody can connect." |
| `127.0.0.1:9229:9229` | Processes on Docker host and local IDE; edge paths depend on runtime. | Starting choice for **trusted local dev**. |
| `[::1]:9229:9229` | Host IPv6 loopback if backend supports it. | Can restrict to IPv6; don't infer IPv6 publishing from IPv4. |
| `192.168.x.y:9229:9229` | Devices able to reach that LAN address, per routing/firewall. | Avoid unless sharing is explicitly required and controlled. |
| `9229:9229` or `0.0.0.0:9229:9229` | Host interfaces and networks able to reach them. | **Avoid** for sensitive debuggers. |
| `network_mode: host` + debugger on `0.0.0.0` | Listener appears in host network namespace. | High risk; do not use in lab pattern. |

**Do not treat `127.0.0.1` as an absolute security boundary.** Other processes on the same host can still connect, and peer containers on the same Docker network can reach the container port directly unless isolated separately.

**Docker Engine version caveat:** Docker documentation notes that in Engine releases **prior to 28.0.0**, hosts on the same L2 network segment could reach localhost-published ports under certain conditions. This reinforces keeping Engine updated and never relying on loopback host binding as the sole defense for a code-executing debugger.

Special network setups like direct routing, host networking, proxies, or custom firewalls can also behave differently. If remote debugging is truly necessary, use an authenticated VPN/SSH tunnel and verify network policies rather than exposing the debugger on the LAN.

### 3.2. Minimum Protection Rules

1. **Keep debuggers disabled in base/production images unless needed.** Launch the debug listener only when explicitly requested.
2. Publish on **host loopback** for local dev; never default to wildcard all-interface mappings.
3. Never attach debuggers to services holding production credentials, customer data, or the Docker socket when mock dev environments are an option.
4. Grant **least privilege and minimal secrets**; avoid `privileged: true`, `network_mode: host`, and sensitive host bind mounts.
5. Limit untrusted containers from sharing a network with a service running a debugger.
6. When remote access is required, use a **controlled SSH tunnel/VPN** instead of publishing the port directly.
7. When ending a session, **stop the debug listener and remove the host port mapping**, rather than merely closing the IDE window.
8. Never share inspector WebSocket URLs, crash dumps, or variable screenshots containing tokens in chats or tickets.

Sources: [Node.js — Debugging: Security implications](https://nodejs.org/learn/getting-started/debugging), [Node CLI — `--inspect`](https://nodejs.org/api/cli.html#--inspecthostport), [debugpy README](https://github.com/microsoft/debugpy).

## 4. Designing a Dev Workflow Using a Separate Compose File

### 4.1. Keep the Base File Free of Debug Ports

`compose.yaml` should describe normal execution with no published debug port:

```yaml
name: debug-port-lab

services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "app.js"]
    ports:
      - "127.0.0.1:8088:3000"
```

This snippet alone won't run yet because `app.js` isn't provided; the lab in section 5 adds the file and bind mount.

When started with:

```bash
docker compose -f compose.yaml up -d
```

the service opens HTTP port 8088 on host loopback, with **no debugger listener or host port**.

### 4.2. Add Debugging Only via `compose.debug.yaml`

`compose.debug.yaml`:

```yaml
services:
  api:
    command: ["node", "--inspect=0.0.0.0:9229", "app.js"]
    ports:
      - "127.0.0.1:9229:9229"
```

Use **both files explicitly**:

```bash
docker compose -f compose.yaml -f compose.debug.yaml config --quiet
docker compose -f compose.yaml -f compose.debug.yaml up -d
```

Compose merges in order:

- `command` in the debug file **replaces** the base command.
- `ports` are **merged/appended** per uniqueness rules. HTTP port `127.0.0.1:8088:3000` from base stays, and debug port `127.0.0.1:9229:9229` is added.
- Unchanged fields like image, volumes, and networks remain intact.

**Important warning:** if base already had an unsafe mapping like `"9229:9229"`, adding `"127.0.0.1:9229:9229"` in the debug file **does not necessarily remove** the old mapping. Two entries with different host IPs can coexist or conflict at bind time. **Fix/remove unsafe mappings at the source**; always inspect `docker compose ... config` before `up`.

### 4.3. Why Not Use `compose.override.yaml`?

Docker Compose by convention **auto-loads `compose.override.yaml`** alongside `compose.yaml` on default commands depending on invocation. Putting a debug port in the default override risks developers **unintentionally enabling the debugger** just by running `docker compose up`.

Naming it explicitly `compose.debug.yaml` and requiring `-f compose.yaml -f compose.debug.yaml` ensures operators deliberately opt into sensitive privileges. Also **never copy the debug file into CI/prod deployment bundles**.

### 4.4. Do Not Slap `profiles: [debug]` Onto the Main Service

Compose profiles toggle **entire services**, not individual `ports` fields inside a service. Adding:

```yaml
services:
  api:
    profiles: [debug]
```

to `api` causes the service **not to start in normal mode**. That is rarely what you want when you only want port 9229 added during a debug session.

Profiles work better for **separate auxiliary services**, such as a debug dashboard/tool with `profiles: [debug]`, while the main API stays active normally. To swap `command` and add a port on **the same service**, explicit `-f` override files are easier to control.

Sources: [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/), [Merge Specification](https://docs.docker.com/reference/compose-file/merge/), [Compose profiles](https://docs.docker.com/compose/how-tos/profiles/).

## 5. Hands-On Lab: Normal HTTP API and Localhost-Only Node.js Inspector

This self-contained lab uses Node.js's built-in runtime inspector and a standard-library HTTP server. No `npm install`, database, secrets, or critical data volumes are needed.

### 5.1. Prerequisites and Structure

Requirements:

- Docker Compose plugin and Docker Engine or Docker Desktop running Linux containers.
- Ability to pull `node:22-alpine` if not cached.
- Host ports 8088 and 9229 unused.
- Work on a trusted development machine, never a public/shared runner; use no real credentials in the demo.

Create a separate directory:

```text
debug-port-lab/
├── app.js
├── compose.yaml
└── compose.debug.yaml
```

Only **create the YAML and JavaScript files in your own lab directory** when practicing; this Markdown document provides contents to copy without modifying the current repository.

### 5.2. File `app.js`

```javascript
const http = require("node:http");

let requestCount = 0;

const server = http.createServer((req, res) => {
  requestCount += 1;

  res.writeHead(200, {
    "content-type": "text/plain; charset=utf-8",
  });
  res.end("app-ok requests=" + requestCount + "\n");
});

server.listen(3000, "0.0.0.0", () => {
  console.log("HTTP_READY port=3000");
});

process.on("SIGTERM", () => {
  console.log("SIGTERM_RECEIVED");
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 5000).unref();
});
```

Explanation:

- The HTTP server listens on `0.0.0.0:3000` **inside the container** so Docker can forward host port 8088 to it.
- `requestCount` is a simple variable for setting breakpoints or inspecting in an IDE; contains no sensitive data.
- The `SIGTERM` handler demonstrates graceful listener shutdown when Compose stops the container.
- Nothing in the code opens a debugger on its own. The inspector appears only when **`command`** passes `--inspect`.

### 5.3. File `compose.yaml`: Normal Mode

```yaml
name: debug-port-lab

services:
  api:
    image: node:22-alpine
    working_dir: /app
    init: true
    command: ["node", "app.js"]
    volumes:
      - type: bind
        source: ./app.js
        target: /app/app.js
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8088:3000"
```

Here:

- Source file `app.js` must **exist** on the host; `create_host_path: false` prevents Docker from silently creating a mistyped directory.
- `read_only: true` lets the container read source without modifying host files.
- `init: true` handles PID 1 init responsibilities; it is not a debug-port restriction mechanism.
- The HTTP port is published on host loopback; there is no port 9229.
- This mode suffices for ordinary development when breakpoints aren't needed.

### 5.4. File `compose.debug.yaml`: Enable Only When Needed

```yaml
services:
  api:
    command: ["node", "--inspect=0.0.0.0:9229", "app.js"]
    ports:
      - "127.0.0.1:9229:9229"
```

Never move `--inspect=0.0.0.0:9229` or the debug port mapping into the shared `compose.yaml`. The override must be **selected deliberately**.

Note about the inspector listening on `0.0.0.0` inside the container: another container on the same Compose network can reach `api`'s port 9229. The lab has only one service, but in a multi-service stack, review network isolation and peer container trust.

### 5.5. Step 1 — Run in Normal Mode

From `debug-port-lab`:

```bash
docker compose version
docker context show
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
```

On Linux/macOS/WSL, test HTTP:

```bash
curl --fail --silent --show-error http://127.0.0.1:8088/
```

On PowerShell, use `curl.exe` to avoid alias differences:

```powershell
curl.exe --fail --silent --show-error http://127.0.0.1:8088/
```

Expected response:

```text
app-ok requests=1
```

If prior requests already ran, the counter may exceed 1.

In normal mode, this command:

```bash
curl --connect-timeout 2 http://127.0.0.1:9229/json/version
```

**is expected to fail to connect** because the service has neither started the inspector nor published port 9229. Failing here is the desired behavior. On PowerShell, use `curl.exe` with the same options.

### 5.6. Step 2 — Inspect Debug Configuration Before Opening the Port

Run:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  config
```

In the `config` output, verify:

| Field | Expectation |
| --- | --- |
| `api.command` | Includes `--inspect=0.0.0.0:9229`. |
| HTTP mapping | `127.0.0.1:8088` → container `3000`. |
| Debug mapping | `127.0.0.1:9229` → container `9229`. |
| Any unsafe mapping to port 9229? | **No** `0.0.0.0:9229` or mapping omitting host IP. |
| `api.volumes` | Read-only bind of `app.js` preserved from base. |

Compose's normalized output may display `ports` in long syntax and in a different order from the source YAML. Don't compare byte-for-byte; check the actual `host_ip`, `published`, and `target`.

If the effective model contains an extra all-interfaces debug mapping, **do not run `up`** until you remove the configuration source generating it.

### 5.7. Step 3 — Enable Debugger Using the Explicit File Set

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  ps

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  port api 9229
```

Because `command` and `ports` changed, Compose normally **recreates** the `api` container to apply the new configuration. `docker compose restart` **cannot** apply new port mappings because restarting an old container does not reconfigure port bindings.

`port api 9229` is expected to output a host mapping equivalent to:

```text
127.0.0.1:9229
```

Exact output formatting can vary by Docker Engine/Compose/backend; the key requirement is that port 9229 binds **only to host loopback**.

### 5.8. Step 4 — Verify Node Inspector Without Attaching an IDE

From the **host running local Docker**, query the Node inspector discovery endpoint:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:9229/json/version
```

Expect JSON containing inspector/browser protocol metadata. This is not an application API endpoint. Never paste this JSON publicly because it can contain debugger session metadata.

Test the HTTP server again:

```bash
curl --fail --silent --show-error http://127.0.0.1:8088/
```

Port 8088 still responds even with the inspector enabled, unless the app is paused by an IDE at a breakpoint.

**Do not use `--inspect-brk` in the basic lab** if you need the HTTP server up immediately: that flag pauses execution from startup and can stall healthchecks or HTTP commands until a debugger attaches.

### 5.9. Step 5 — Attach an IDE and Map Source Code

Example **VS Code Node Debugger** configuration to enter in the IDE:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "type": "node",
      "request": "attach",
      "name": "Attach Node in Compose (local)",
      "address": "127.0.0.1",
      "port": 9229,
      "localRoot": "${workspaceFolder}",
      "remoteRoot": "/app"
    }
  ]
}
```

In the lab:

- `address` points to host loopback, **not** service DNS `api`.
- `port` is the published **host port**, not HTTP port 3000.
- `localRoot` is the VS Code folder containing `app.js`; `remoteRoot` is the code directory inside the container.
- If your IDE opened a parent folder, adjust source mappings so breakpoints match the files.
- Place a breakpoint inside the `createServer` callback, then send an HTTP request to `127.0.0.1:8088`.

When execution pauses at a breakpoint, the API hanging or responding slowly is the **expected debugging effect**, not a Docker networking failure.

You can also use Chrome DevTools per Node.js docs if supported. Never share inspector WebSocket URLs or allow untrusted browsers/extensions to attach to the inspector.

### 5.10. Step 6 — Verify Access Scope Properly

On the dev host:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  port api 9229
```

The output must show host IP `127.0.0.1`. On a Linux host, you can inspect listeners/forwarding with tools like `ss -lntp`; on Windows PowerShell, `Get-NetTCPConnection -LocalPort 9229` can be used where appropriate. Docker Desktop uses a VM/proxy, so host-side listener representation differs from native Linux.

If you have an **authorized LAN test machine** allowed by internal policy, you can verify the debug port is **unreachable via the Docker host's LAN IP**. Never expose ports to the Internet or open firewall rules solely to test a lab.

**Scope limit of this test:** even if LAN machines cannot reach `host:9229`, peer containers on the same Docker network can still connect to `api:9229`. Host loopback binding **is not a container-network-level ACL**.

### 5.11. Step 7 — Turn Off the Debugger Completely After the Session

To tear down the dev debug stack:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  down
```

Then, if you want to run the normal API again:

```bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml config --quiet
```

The debug override is gone from both command and port mappings on the newly created base API. Verify with `ps` and a connection attempt on port 9229: it **must no longer be published** by the lab project.

Simply closing the IDE or stopping the debugger client **is not enough**: if the service still runs with `--inspect` and `ports`, the debug endpoint stays open.

The lab has no data named volumes, so `down` safely cleans up the lab's Compose resources. For stacks with production-like PostgreSQL/Redis data, never run `down -v` just to close a debug port.

## 6. Python `debugpy` and Java JDWP: Same Principles, Different Protocols

### 6.1. Python with `debugpy`

Example **only for images where `debugpy` is installed** and module `myapp` exists:

```yaml
services:
  api:
    image: example/python-api:dev
    command:
      - python
      - -m
      - debugpy
      - --listen
      - 0.0.0.0:5678
      - -m
      - myapp
    ports:
      - "127.0.0.1:5678:5678"
```

Explanation:

- `--listen 0.0.0.0:5678` sets the **debugpy listener inside the container**.
- `127.0.0.1:5678:5678` publishes to host loopback.
- The IDE connects to host `127.0.0.1` port 5678.
- `--wait-for-client` pauses application startup until a debugger attaches; avoid in CI/healthchecks unless intentional.
- Peer machines/containers on the same network can reach the `debugpy` listener unless blocked. Per `debugpy`, anyone able to connect can execute code inside the debugged process.

Do not swap a production image's run/entrypoint for `debugpy` without verifying the runtime module and actual startup command. With auto-reloading Flask/FastAPI/Django servers, debuggers may attach to the supervisor process rather than the worker; verify the process model.

Source: [debugpy README](https://github.com/microsoft/debugpy).

### 6.2. Java JDWP

Example for **Java 9+ JVMs supporting JDWP** where `/app/app.jar` actually exists:

```yaml
services:
  api:
    image: example/java-api:dev
    command:
      - java
      - "-agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=*:5005"
      - -jar
      - /app/app.jar
    ports:
      - "127.0.0.1:5005:5005"
```

- `address=*:5005` tells JDWP to listen on container interfaces using modern JVM syntax.
- `suspend=n` lets the app start without waiting for the debugger; `suspend=y` pauses waiting for attach.
- `127.0.0.1:5005:5005` publishes only to host loopback for a local IDE.
- JDWP grants broad power over the Java runtime; never expose port 5005 to untrusted networks.

**Listener syntax varies across JVM versions.** For older Java releases and different runtimes, check the documentation for the running JVM; this snippet is not universal for every image.

### 6.3. Quick Reference Table

| Technology | Common Container Debug Port | In-Container Listener | Recommended Host Publish |
| --- | --- | --- | --- |
| Node.js inspector | `9229/tcp` | `--inspect=0.0.0.0:9229` | `127.0.0.1:9229:9229` |
| Python debugpy | `5678/tcp` | `--listen 0.0.0.0:5678` | `127.0.0.1:5678:5678` |
| Java JDWP | `5005/tcp` | `address=*:5005` on supported JVMs | `127.0.0.1:5005:5005` |

These ports are **common conventions**, not mandatory. If a host port collides, change the host port—e.g., `127.0.0.1:19229:9229`—and point the IDE to **19229**, while Node inside the container keeps **9229**.

## 7. When the Docker Daemon Is Not Running Directly on the IDE Host

### 7.1. Docker Desktop and WSL 2

With Docker Desktop on macOS/Windows, Linux containers run inside a Desktop-managed VM/backend. Host loopback published ports are normally forwarded by Desktop so your host IDE can reach `127.0.0.1:9229`.

Still verify:

- Docker Desktop is actually running Linux containers and the Docker context points to the intended daemon.
- The host port isn't already taken by another app or blocked by security software.
- Whether VS Code/the IDE runs on the Windows host or inside a WSL 2 distro; loopback paths across namespaces depend on backend and WSL settings.
- The in-container debug listener binds `0.0.0.0` or an appropriate container interface, not only the container's own `127.0.0.1`.

Never hardcode a VM/bridge IP like `172.17.0.1` instead of published ports; it doesn't solve identifying the proper debug host and can change across Desktop or network restarts.

### 7.2. Remote Docker Context

Suppose your IDE runs on Laptop A while `docker context show` points to Docker Engine on Server B.

This configuration:

```yaml
ports:
  - "127.0.0.1:9229:9229"
```

binds the port on **host B running the Docker daemon**, not Laptop A. The IDE on the laptop cannot reach `127.0.0.1:9229` directly because Laptop A's loopback differs from Server B's loopback.

**Never "fix" this by switching to `0.0.0.0:9229:9229`** when the server sits on a LAN or the Internet. Instead, use an authenticated tunnel from the laptop to host B, such as an approved SSH tunnel:

```bash
ssh -N \
  -L 127.0.0.1:9229:127.0.0.1:9229 \
  developer@remote-docker-host
```

Explanation:

- The first `127.0.0.1:9229` in `-L` is the listener **on the laptop**.
- The target `127.0.0.1:9229` is where the SSH server **on machine B** connects.
- Works only when machine B's SSH server can reach the Docker daemon's host-published port.
- The laptop IDE connects to `127.0.0.1:9229` through the tunnel.
- SSH protects transport and authentication, yet you must still use approved keys/accounts and close the tunnel when done.

On remote CI runners, never open debug ports to public networks to "attach on build failure"; prefer sanitized logs, traces, test artifacts, or short-lived isolated debug environments.

### 7.3. Limitations of `127.0.0.1`

- Host loopback blocks certain external network paths, yet **does not block other processes on the same host**.
- The debugger remains reachable by container IP/port from another container on the **same Docker network**.
- Docker Engine versions older than `28.0.0` have a security caveat regarding localhost-published ports from the same L2 network.
- Docker Desktop, rootless mode, firewalls, direct routing, and IPv6 behave differently; test **on the actual target platform** rather than reading YAML alone.

Thus, restricting the host IP is **one attack-surface reduction layer**, not a substitute for network isolation, least privilege, or keeping real credentials out of debug containers.

## 8. Systematic Debugger Attach Troubleshooting

| Symptom | Common Cause | Check and Fix |
| --- | --- | --- |
| `Connection refused` at `127.0.0.1:9229` | Inspector not enabled, service not recreated, or host port unpublished. | Check `command` in `config`, `ps`, and `docker compose port api 9229`. |
| `ports` looks right yet inspector fails to connect | Debugger listens only on `127.0.0.1` **inside the container**, not container interface. | Check startup command and listener config; bind appropriate container interface in trusted environments. |
| IDE connects via TCP yet fails to attach | Protocol mismatch: Node inspector ≠ `debugpy` ≠ JDWP; wrong IDE extension version. | Pick matching debug adapter and protocol for the runtime. |
| HTTP works on 8088 yet debug fails | HTTP and debugger are **two separate listeners**. | Inspect port 9229 independently; don't assume from HTTP health. |
| Port 9229 already in use | Old IDE/server, another container, or host process occupies port. | Change host port to `19229`; keep container port 9229, update IDE. |
| `--inspect-brk` prevents API from coming up | Node pauses at startup waiting for debugger. | Use `--inspect` when API must start immediately; use `--inspect-brk` only deliberately. |
| Debugger reachable from LAN | `9229:9229` or `0.0.0.0` mapping, or special network/daemon setup. | Remove wildcard host mapping, bind loopback, update Engine, inspect firewall. |
| Unsafe host mapping remains after adding override | `ports` merges lists; old entries aren't removed automatically. | Inspect merged `config`, remove unsafe line from base/template. |
| Another container on same network reaches `api:9229` | Host loopback bind controls only host publishing, not internal ACLs. | Review network membership and peer isolation; avoid broad secrets/privileges. |
| `docker compose restart` doesn't open new port | Port mappings are set at container creation. | Run `up -d` with exact `-f` files so Compose recreates when config changes. |
| `docker compose run api` doesn't publish debug port | `run` omits service ports by default. | When truly needed, use `run --service-ports` or `--publish` with loopback host IP; avoid port collisions. |
| Laptop IDE can't reach `127.0.0.1` on remote context | Published port resides on the **remote daemon host**. | Use an approved SSH tunnel/VPN; never publish on all interfaces. |
| Breakpoints don't match source | Local and container paths differ; bind mount missing, transpilation/source maps. | Set `localRoot`/`remoteRoot` or runtime source maps. |
| Removed debug override yet port stays open | Old container wasn't recreated/downed, or auto-loaded override remains. | Verify `config`/`ps` with exact files; run `down` then `up` base. |
| `expose: ["9229"]` without host port | `expose` does not publish host ports. | Distinguish internal comms from host publishing; never treat `expose` as security. |
| `ports` errors with `network_mode: host` | Host networking disallows/ignores port publishing. | Use bridge networking for lab; don't switch network mode to open debugger. |
| Logs contain inspector WebSocket URL or sensitive data | Runtime/IDE prints debug info or code logs objects holding secrets. | Restrict logging, never expose endpoints, rotate leaked credentials. |

### 8.1. Layered Verification Procedure

1. **Inspect config sources:** Does the base file have debug flags? Which overrides are selected? Are `COMPOSE_FILE`/`-f` accurate?
2. **Inspect model:** Does `docker compose -f compose.yaml -f compose.debug.yaml config` show expected `command`, `host_ip`, `published`, and `target`?
3. **Inspect container runtime:** Are `docker compose ... ps` containers running with expected port mappings published?
4. **Inspect process:** Is the debugger actually active in the app? Is Node `--inspect`, `debugpy --listen`, or JDWP agent running?
5. **Inspect host endpoint:** From the actual Docker host, connect to `127.0.0.1:HOST_PORT`; for Node check `/json/version`.
6. **Inspect IDE:** Correct adapter, correct host port, matching source maps, no startup-blocking breakpoint.
7. **Inspect security:** No all-interface mappings left, no untrusted peer containers, no production secrets.
8. **Clean up and re-verify:** Close IDE, stop debugger via `down` or recreate from base, verify port is closed.

**Note:** `docker compose config --quiet` checks static configuration only; it does not prove the process is listening or allowed by firewalls.

## 9. Integrating with Multi-Service DevOps Workflows

In projects with an API, PostgreSQL, Redis, and workers, you do not need to publish DB/Redis/debugger ports just so containers can talk to each other. Containers on the same network use service names and **in-container ports**, e.g., `db:5432` and `cache:6379`.

Illustrative dev model (not runnable as-is because `example/api:dev` is hypothetical):

```yaml
services:
  api:
    image: example/api:dev
    environment:
      DB_HOST: db
      CACHE_HOST: cache
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"

  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10

  cache:
    image: redis:7-alpine

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

From this config:

- `db` and `cache` need no `ports` for internal connections.
- `db_data` stores PostgreSQL data, **unrelated** to the debug port workflow.
- `db_password` is supplied via a secret file; never print it in debugger screenshots or logs.
- `depends_on: service_healthy` coordinates startup, yet the API must still retry/reconnect if the DB goes down later.
- To debug the API, add the debug command/listener and host port only in an explicit **dev override**.
- Because debuggers can inspect runtime memory, use dummy data rather than production credentials.

### 9.1. CI and Staging

In normal CI:

- Do not load `compose.debug.yaml`.
- Do not enable `--inspect-brk` or `--wait-for-client` that hang jobs.
- Never publish debug ports on shared runners.
- To investigate failures, collect sanitized logs/traces/test outputs.
- Only enable remote debugging in isolated, short-lived debug environments with a designated owner and authenticated access paths.

In staging or production, use stricter approval workflows and controls than a single `ports` line. Never turn a convenient local setting into a long-lived administrative port.

### 9.2. Mandatory Review Questions

Before approving a Compose change containing a debug port:

1. Is the debug listener enabled **only** in dev mode?
2. Does the host mapping explicitly specify `127.0.0.1` or an approved equivalent access policy?
3. Are any debug ports inherited from base, `extends`, or other overrides?
4. Can untrusted containers on the same network connect directly to the debug port?
5. Are secrets, the Docker socket, real data, or elevated privileges present in the debug container?
6. Are instructions provided to shut down the debugger and verify port closure after the session?
7. Where does the Docker daemon run, and who can reach the published port in practice?
8. Can logs, IDE captures, or artifacts leak values from application memory?

## 10. Self-Assessment Scenarios

### Scenario 1 — Two Different `0.0.0.0` Addresses

You see:

```yaml
command: ["node", "--inspect=0.0.0.0:9229", "app.js"]
ports:
  - "127.0.0.1:9229:9229"
```

**Question:** Why does Node listen on `0.0.0.0` while the host publishes only `127.0.0.1`?

**Answer:** Because those are **two separate network namespaces/layers**. `0.0.0.0` in `command` makes Node listen on the container interface; `127.0.0.1` in `ports` restricts host publishing to loopback. Still, the debugger remains reachable from peer containers on the same network, so it is not absolute isolation.

### Scenario 2 — Confusing Host and Container Ports

Compose uses `"127.0.0.1:19229:9229"`. Which port should the IDE connect to?

**Answer:** A local host IDE connects to `127.0.0.1:19229`. Node still listens on `9229` inside the container. Changing the host port avoids port conflicts without changing the app's debugger port.

### Scenario 3 — `ports` Opening Ports Unintentionally

`compose.yaml` contains `"9229:9229"` and `compose.debug.yaml` adds `"127.0.0.1:9229:9229"`.

**Question:** Does the override remove the first mapping?

**Answer:** No. `ports` is a list merged per Compose rules, and entries with different host IPs can coexist or conflict. Remove the broad mapping from the base/template and inspect the final model via `docker compose config`.

### Scenario 4 — Wrong In-Container Bind Address

Node runs `--inspect=127.0.0.1:9229` **inside the container**; Compose publishes host loopback to container port 9229, yet the IDE cannot attach.

**Answer:** With standard bridge networking, Docker forwarding needs a listener reachable on the container interface, whereas Node listened only on the container's internal loopback. Use a suitable container listener such as `0.0.0.0:9229` **only when** host publishing/networks are restricted and the debug environment is trusted.

### Scenario 5 — Using a Profile to Toggle a Port

A team adds `profiles: [debug]` onto service `api` intending only to enable port 9229 during dev, yet `api` disappears during normal runs.

**Answer:** `profiles` toggles **the entire service**, not just `ports`. For the same service, use a separate override file; use profiles for standalone debug tooling/services when appropriate.

### Scenario 6 — Remote Docker Daemon

The Docker CLI on a laptop uses a remote context pointing to a CI host. Compose publishes `127.0.0.1:9229:9229`; the laptop IDE cannot connect to `127.0.0.1:9229`.

**Answer:** The port is published on the **remote Docker daemon host**, not the laptop's loopback. Use an authorized SSH/VPN tunnel or an isolated debug environment; never change it to `0.0.0.0` carelessly to expose it remotely.

### Scenario 7 — Using `docker compose run`

A service defines `ports` properly, yet `docker compose run api` starts a one-off container and the IDE sees no port.

**Answer:** `docker compose run` **does not publish service ports by default**. You can use `run --service-ports` if truly needed and the host port is free, though for long-running servers using `up` with the debug override is simpler.

### Scenario 8 — Is Closing the IDE Enough?

A developer closes VS Code, leaving the API running Node `--inspect` and Compose publishing `127.0.0.1:9229`.

**Answer:** Not enough. The debug listener and host mapping remain active. Shut down the debug stack or recreate the service from the base config, then verify port 9229 is no longer published.

### Completion Checklist

- I distinguish the **in-container debug listener** from the **host-published port**.
- I use `ports: ["127.0.0.1:9229:9229"]` or `host_ip: 127.0.0.1` instead of defaulting to `9229:9229`.
- I understand debuggers can grant code execution and should never be opened on untrusted networks.
- I know `expose`/`EXPOSE` does not publish ports and is not an ACL for peer containers.
- I use an explicit `compose.debug.yaml` with `-f` instead of putting debug ports in base config.
- I inspect merged `ports` to avoid retaining broad mappings from other files.
- I verify with `docker compose port`, `ps`, `config`, and appropriate endpoints.
- I configure matching host ports in the IDE and map `localRoot`/`remoteRoot` as needed.
- I understand remote daemons/WSL 2/Docker Desktop can affect host `localhost` reachability.
- I know when to use an SSH tunnel, when to shut down the debugger, and never to put production secrets into debug sessions.

## References

- [Docker Docs — Publishing ports](https://docs.docker.com/engine/network/port-publishing/) — host bind IP, public vs. localhost differences, and Docker Engine pre-28.0.0 caveat.
- [Docker Docs — Compose `ports`](https://docs.docker.com/reference/compose-file/services/#ports) — short/long syntax, `host_ip`, `published`, and `network_mode: host` limits.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — override files and `ports` merge rules.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) — profiles toggle services, not individual fields.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/) — inspecting runtime published ports.
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/) — ports unpublished by default, `--service-ports` option.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — container DNS, network isolation, and host port mapping.
- [Node.js — Debugging](https://nodejs.org/learn/getting-started/debugging) and [`--inspect`](https://nodejs.org/api/cli.html#--inspecthostport) — inspector security, listeners, and DevTools protocol.
- [Microsoft debugpy](https://github.com/microsoft/debugpy) — `debugpy --listen`, `--wait-for-client`, and code-execution warnings when ports are accessible.
- [VS Code — Node.js Debugging](https://code.visualstudio.com/docs/nodejs/nodejs-debugging) — attaching to processes and mapping `localRoot`/`remoteRoot`.
