# Identifying the Active Docker Context and Target Host

When working with Docker, the critical question is not only **“Can the Docker command run?”** but also **“Which Docker Engine will this command affect?”**. A single computer can have a local Docker Engine, Docker Desktop, and one or more remote Docker Engines. If you choose the wrong target, a seemingly harmless command like `docker compose ps` may display the wrong stack, while `docker compose down` could stop an application on another server.

In the **Installation and Environment** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson guides you through identifying the **Docker context**, finding the endpoint that Docker CLI/Compose is using, verifying which Docker Engine server is actually responding, and switching contexts in a controlled manner. This is a foundational skill for building multi-service Docker Compose stacks with networks, volumes, environment variables, healthchecks, and reproducible integration tests, as well as diagnosing dependency, secret, and persistent data issues.

## 1. What Is a Docker Context?

A **Docker context** is a named configuration that tells the Docker CLI how to connect to a Docker endpoint along with related connection details. For standard Docker commands, this endpoint points to a Docker Engine daemon (`dockerd`) via a Unix socket, Windows named pipe, SSH, or secured TCP.

A context is not a container, image, Compose project, or “application environment” in the sense of API configuration variables. It is **the mechanism for selecting the target Docker daemon for a command**.

| Concept | Question answered | Examples |
|---|---|---|
| Docker **context** | Which endpoint is the CLI targeting? | `default`, `desktop-linux`, `staging`. |
| Docker **endpoint** | Over which address/transport does it connect to the daemon? | `unix:///var/run/docker.sock`, `ssh://deploy@stage.example.com`. |
| Docker **Engine** | Which daemon actually creates/runs containers? | Engine on a laptop or staging VM. |
| Compose **project** | Which services, networks, and volumes belong to the same application? | `docker compose -p demo up -d`. |
| Compose **service** | What type of container runs in the project? | `api`, `db`, `redis`. |

For example, using the exact same `compose.yaml` file, running under context `local` places all containers/networks/volumes on the local Engine; running under context `staging` creates those resources on the staging Engine. Service and project names may be identical on both Engines, yet the two sets of resources exist independently.

### Relationship between CLI, context, and Engine

```mermaid
flowchart TD
    Dev["User / CI"]
    Cmd["docker ... / docker compose ..."]
    Sel["Select effective endpoint:<br/>--context, DOCKER_CONTEXT,<br/>DOCKER_HOST, or default context"]
    CLocal["Context local"]
    CRemote["Context staging"]
    ELocal["Local Docker Engine"]
    ERemote["Remote Docker Engine"]
    ResourcesA["Containers / networks / volumes<br/>on local machine"]
    ResourcesB["Containers / networks / volumes<br/>on staging host"]

    Dev --> Cmd --> Sel
    Sel --> CLocal
    Sel --> CRemote
    CLocal --> ELocal --> ResourcesA
    CRemote --> ERemote --> ResourcesB
```

This is a conceptual diagram and does not mean a single command goes to both Engines: **each execution selects one effective target** (unless an external tool explicitly initiates additional connections outside that command's scope).

## 2. Why Choosing the Right Context Matters Especially for Docker Compose

Docker Compose V2 is typically invoked as `docker compose` and uses the connection to the Docker Engine chosen by the Docker CLI. Compose reads the service model from the YAML file on the calling machine, then instructs the target Engine to create, start, stop, or remove resources.

For instance:

```bash
docker compose ps
docker compose up -d
docker compose down
```

These commands act on the **currently selected Engine**. Specifically:

- `ps` shows only containers belonging to the Compose project on the target Engine; not seeing an expected service does not necessarily mean the service is absent on another Engine.
- `up -d` creates or updates containers, networks, and volumes on the target Engine.
- `down` stops/removes project containers and networks on the target Engine; by default it does not delete named volumes, yet it can still disrupt a service if run against the wrong host.
- `down -v` also removes Compose-managed volumes for the project; run this only after verifying the target and confirming data may be deleted.
- `ports` publishes ports on the **Engine host**, not automatically on the machine running the CLI—especially with a remote Docker Engine.
- Bind mounts like `./data:/var/lib/app` must be understood in terms of the target runtime/daemon's capabilities and filesystem paths. With a remote Engine, a relative bind mount path does not automatically turn into data on your laptop; Compose may reject relative paths or encounter missing directories. Named volumes are generally better suited when data belongs on the target Engine.

Therefore, before operating on a stack, answer **two independent questions**: (1) Which context/endpoint did the CLI select? (2) Which machine is the responding daemon actually running on?

## 3. Checking Configured Contexts

### 3.1. List existing contexts

```bash
docker context ls
```

Illustrative output (actual names and endpoints vary by machine):

```text
NAME            DESCRIPTION                 DOCKER ENDPOINT
default         Current DOCKER_HOST based   unix:///var/run/docker.sock
desktop-linux * Docker Desktop              unix:///home/user/.docker/desktop/docker.sock
staging         Staging via SSH             ssh://deploy@stage.example.com
```

The `*` symbol marks the context currently selected/displayed by the CLI. This example is illustrative; on Windows you may see `npipe:////./pipe/docker_engine`, and Docker Desktop may create a `desktop-linux` context. Do not rely on a hardcoded context name because names and endpoints vary by installation method and version.

The following command prints the active context name:

```bash
docker context show
```

Example output:

```text
desktop-linux
```

**Note:** the printed context name is helpful, yet not sufficient on its own to prove which daemon actually receives commands. Environment variables such as `DOCKER_HOST`, `DOCKER_CONTEXT`, or global Docker flags can alter the effective target. Sections 4 and 5 show how to inspect those layers.

### 3.2. Inspect a context's endpoint

```bash
docker context inspect staging
```

This command can return JSON describing the name, endpoint, TLS configuration, and connection metadata location. To retrieve only the Docker endpoint:

```bash
docker context inspect staging --format '{{.Endpoints.docker.Host}}'
```

Example:

```text
ssh://deploy@stage.example.com
```

To inspect the default/active context, run `docker context inspect` without a name; if a command uses a flag or environment variable specifying a context, also confirm the real target with `docker info`.

Common endpoints:

| Example endpoint | Meaning |
|---|---|
| `unix:///var/run/docker.sock` | Daemon Unix socket, typical on Linux. |
| `npipe:////./pipe/docker_engine` | Windows named pipe to access the Docker daemon per machine configuration. |
| `ssh://deploy@stage.example.com` | Connects to a remote host's Engine over SSH. |
| `tcp://stage.example.com:2376` | TCP endpoint; requires proper TLS/authentication setup. |

**A context name does not prove which server it points to.** For example, a context named `staging` could easily be pointing to production due to manual configuration. Always inspect both the endpoint and the details returned by the Engine.

## 4. Endpoint Selection Precedence: Context, Environment Variables, and Command Flags

Docker supports selecting the connection target in several ways:

| Selection method | Example | Scope |
|---|---|---|
| Saved context | `docker context use staging` | Sets the default choice for subsequent Docker commands using the same CLI config directory. |
| `DOCKER_CONTEXT` variable | `DOCKER_CONTEXT=staging` | Selects the context via process environment; takes precedence over the saved default context and `DOCKER_HOST`. |
| `DOCKER_HOST` variable | `DOCKER_HOST=ssh://deploy@stage.example.com` | Specifies a daemon endpoint, which can override the endpoint of the saved context. |
| `--context` flag | `docker --context staging ps` | Selects the context directly for **one command**; overrides endpoint-selection environment variables. |
| `--host` / `-H` flag | `docker --host ssh://deploy@stage.example.com ps` | Specifies the endpoint directly for one command. Avoid mixing with `--context` in the same command. |

Under normal mechanisms, this can be summarized as:

1. If `docker --context <name> ...` is given, the command uses the explicitly named context.
2. Without a target flag, `DOCKER_CONTEXT` selects the context when set.
3. Without `DOCKER_CONTEXT`, `DOCKER_HOST` can specify the endpoint directly.
4. Without those overrides, the CLI uses the context chosen via `docker context use` or the appropriate default.

The `--host` flag is another explicit way to choose an endpoint; to avoid ambiguity, use **one** explicit mechanism per command. The CLI and plugins can have their own flags; when diagnosing issues, always record the **exact full command** executed.

### 4.1. Check current environment variables

On **Linux/macOS (Bash/Zsh)**:

```bash
printf 'DOCKER_CONTEXT=%s\n' "${DOCKER_CONTEXT:-<unset>}"
printf 'DOCKER_HOST=%s\n' "${DOCKER_HOST:-<unset>}"
```

On **Windows PowerShell**:

```powershell
Write-Output "DOCKER_CONTEXT=$env:DOCKER_CONTEXT"
Write-Output "DOCKER_HOST=$env:DOCKER_HOST"
```

An empty value means the variable is unset or empty; in PowerShell, if you need to distinguish the two states, inspect `Get-ChildItem Env:DOCKER_*` to see whether the variable exists. **Do not dump all environment variables** when just looking for endpoints, as they may contain unrelated sensitive information.

For example, suppose a terminal has:

```text
DOCKER_CONTEXT=
DOCKER_HOST=ssh://deploy@stage.example.com
```

Here, Docker commands do not simply rely on the saved default context; the endpoint provided by `DOCKER_HOST` must be accounted for. If `DOCKER_CONTEXT=desktop-linux` is also set at the same time, `DOCKER_CONTEXT` takes precedence over `DOCKER_HOST`.

### 4.2. Check the context storage location

The CLI typically stores configuration in `~/.docker` on Linux/macOS or the user's Docker config directory on Windows. The `DOCKER_CONFIG` variable can change which config directory is used. As a result, **two terminals, two OS accounts, or two CI sessions may see different context lists** on the same machine.

Do not manually edit Docker CLI configuration files just to switch endpoints. Use `docker context ...` commands and re-verify the state afterward.

## 5. Verifying Which Docker Engine Is Actually Responding

This is the most critical step before modifying data or stacks.

### 5.1. Check client and server

```bash
docker version
```

Normally the output has two parts:

- **Client:** the Docker CLI version on the calling machine.
- **Server:** the version of the Docker Engine the CLI connected to.

If only Client appears and Server reports a connection error, the Docker CLI may be installed while the Engine is stopped, the endpoint is wrong, SSH is unreachable, or socket permissions are insufficient.

A concise check:

```bash
docker version --format 'Client={{.Client.Version}} | Server={{.Server.Version}}'
```

When the server is unreachable, the command may error instead of printing a server version. Do not treat having a **Client** version as proof that the target Engine is running.

### 5.2. Read what the server actually reports

```bash
docker info
```

In the output, the **Server** section includes fields such as hostname, Engine version, operating system, container/image counts, and runtime configuration. You can summarize it:

```bash
docker info --format 'ServerName={{.Name}} | ServerVersion={{.ServerVersion}} | OS={{.OperatingSystem}}'
```

**Hypothetical** example output:

```text
ServerName=stage-docker-01 | ServerVersion=27.x | OS=Ubuntu 24.04 LTS
```

**The hostname reported by the Engine itself is not absolute proof of identity**, as hostnames can collide or change. For critical servers, cross-check the SSH/TLS endpoint, hostname, network environment, and infrastructure identity provided by the operations team. Never assume based solely on the word `staging` in a context name.

### 5.3. Minimal verification flow before running Compose

```bash
docker context ls
docker context show
docker info --format 'ServerName={{.Name}} | OS={{.OperatingSystem}}'
docker compose config --quiet
docker compose ps
```

Meaning of each step:

1. `context ls` and `context show` show the CLI's context selection; run `context inspect` when you need the endpoint.
2. Check `DOCKER_CONTEXT`, `DOCKER_HOST`, and command-line flags if overrides are suspected.
3. `docker info` verifies the **actual daemon responding**.
4. `docker compose config --quiet` validates the Compose configuration on the calling machine; **it does not prove which server is targeted**.
5. `docker compose ps` inspects Compose project resources on the **effective Engine**.

Whenever you switch terminals, use a different CI runner, log in as another user, or toggle Docker Desktop, repeat this check.

## 6. Selecting Contexts in a Controlled Manner

Suppose a context `staging` exists. First inspect the endpoint and verify the Engine without changing your default selection:

```bash
docker context inspect staging --format '{{.Endpoints.docker.Host}}'
docker --context staging info --format 'ServerName={{.Name}} | OS={{.OperatingSystem}}'
docker --context staging ps
```

Note the syntax of placing the **global flag before the subcommand**: `docker --context staging compose ps`. This makes the target explicit right where Compose is invoked.

### 6.1. Select a context for a single command

```bash
docker --context staging compose ps
```

This is useful in scripts or CI: each operation has an explicit target, and anyone reading the command does not need to rely on the terminal's active context.

If you need to deploy a stack to staging **after verifying the endpoint and project**, for example:

```bash
docker --context staging compose -p demo-stack config --quiet
docker --context staging compose -p demo-stack up -d
docker --context staging compose -p demo-stack ps
```

`-p demo-stack` sets the project name; it does **not** select the Docker Engine. Keep the two axes distinct: `--context` selects the Engine, whereas `-p` selects the project name on that Engine.

### 6.2. Switch the default context for subsequent commands

```bash
docker context use staging
docker context show
docker info --format 'ServerName={{.Name}}'
```

After completing your work, switch back to the previous context recorded via `docker context show`:

```bash
docker context use default
```

Switching back to `default` is only an **example** when that was actually your original context. If your machine uses Docker Desktop with `desktop-linux` or another context, return to **your exact original context name**; do not assume `default` always points to the desired Engine.

**Note on override variables:** `docker context use` changes the saved choice; it does not necessarily change the effective endpoint of a shell where `DOCKER_CONTEXT` or `DOCKER_HOST` is set. After every switch, re-verify with `docker info` or pass `--context` explicitly.

### 6.3. Create an SSH context for a remote Docker Engine

This is an administrative example; use it only with servers you are authorized to access:

```bash
docker context create staging --docker "host=ssh://deploy@stage.example.com"
docker context inspect staging --format '{{.Endpoints.docker.Host}}'
docker --context staging info --format 'ServerName={{.Name}}'
```

This requires SSH access to the server, a running Docker Engine, and a remote account with appropriate permissions for the Docker daemon. SSH keys/agents can be used according to your existing SSH configuration. Never work around permission errors by loosely opening Docker socket permissions: control over the Docker daemon typically carries very high impact on the host.

For direct TCP connections, only use configurations with proper authentication and TLS. Avoid exposing the Docker daemon over unencrypted/unauthenticated TCP (such as port 2375) on networks exposed to unintended access.

## 7. Real-World Scenarios with Docker Compose

### Scenario A: Same `compose.yaml`, different results

A project has two services:

```yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "8080:80"

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Provide DB_PASSWORD}"
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

With `DB_PASSWORD` supplied from an appropriate configuration source, run:

```bash
docker --context desktop-linux compose -p training-stack up -d
docker --context desktop-linux compose -p training-stack ps
```

These two commands target the local Engine (assuming context `desktop-linux` exists and points to the local machine). If you then run:

```bash
docker --context staging compose -p training-stack ps
```

the output may be empty even though the stack is running normally locally. Reason: `staging` points to a **different Engine**, while `-p training-stack` is only the project name on the selected Engine.

If a user accidentally runs `docker --context staging compose -p training-stack up -d`, Compose may spin up a new stack on staging. When switching contexts, verify both **target** and **project** before running create/delete commands.

With the PostgreSQL service in this example, data in the named volume `db_data` resides on whichever Engine received the command; this is also why `docker compose down -v` should never be treated as a harmless “cache cleanup”.

### Scenario B: Visiting `localhost` does not show the application

You use a context pointing to `stage-docker-01` and declare:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
```

After `up -d`, visiting `http://localhost:8080` on your laptop shows nothing. That can be completely normal: `8080` is published on the **host running the staging Engine**, not on your laptop. You must reach the staging host via its appropriate network address, or use an authorized SSH tunnel/VPN/reverse proxy, while also checking firewalls and host IP bindings.

The same applies to `127.0.0.1:8080:80`: the port binds only to the **target Engine host's** loopback interface, not the loopback interface of the CLI machine.

### Scenario C: Bind mount works locally but fails remotely

Local Compose has:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

When switching to a remote Docker Engine, the `./site` folder on the developer's machine does not automatically exist on the server. Depending on configuration and platform, Compose may report that relative paths are unsupported for remote runtimes or the daemon may fail to find the directory. For reproducible deployments, consider **packaging the content into the image**, or explicitly preparing volumes/data on the target host.

### Scenario D: Terminal A runs local, Terminal B runs staging

Terminal A has context `desktop-linux` selected; Terminal B has `DOCKER_HOST=ssh://deploy@stage.example.com` set by a setup script. Both run `docker compose ps` yet see different results. This does not mean Compose is malfunctioning: each terminal has **its own set of environment variables and effective endpoint**.

When troubleshooting, capture `docker context show`, `DOCKER_CONTEXT`/`DOCKER_HOST` values, and `docker info` output from **the exact terminal experiencing the issue**.

## 8. Diagnosing Common Errors

| Symptom | Possible causes | Verification / resolution |
|---|---|---|
| `Cannot connect to the Docker daemon` | Engine stopped, wrong endpoint, missing socket permissions, SSH/TLS failure. | `docker context inspect`; check `DOCKER_HOST`/`DOCKER_CONTEXT`; run `docker version` and `docker info` to view the Server-side error. |
| `permission denied` at `/var/run/docker.sock` | User lacks permission for Docker's Unix socket. | Check socket permissions and system Docker access policy; avoid overly permissive changes. |
| Docker Desktop is running but CLI cannot see Engine | Wrong context, backend/Engine not ready, or environment variable override. | `docker context ls`; `docker info`; check Docker Desktop status and override variables. |
| `docker compose ps` does not show expected service | Wrong context, wrong project name, or stack is not running. | Verify `docker info`, `docker compose ls`, `docker compose -p <project> ps` on the right Engine. |
| Remote over SSH reports `Permission denied` / timeout | Wrong user, SSH key, network issue, or remote account lacks Docker permissions. | Verify valid SSH access to the server and remote Docker permissions; inspect context endpoint. |
| `docker compose up` succeeds but `localhost` is unreachable | Container and port run on the remote Engine host. | Inspect `docker info` and `docker compose ps`; check IP/port on the **target host**. |
| Compose reports missing mount or unsupported path | Bind mount points to a path absent on the remote host, or relative path is unsupported. | Check paths on the Engine host; consider using an image or volume. |
| Removed stack in one place but resources remain elsewhere | Ran `down` under a different context/project. | Compare Engines via `docker info` and project names; clean up only after verification. |

### Layered troubleshooting workflow

```mermaid
flowchart TD
    Start["Docker/Compose command gives unexpected results"]
    S1["Inspect full command:<br/>--context, --host, -p"]
    S2["Check DOCKER_CONTEXT,<br/>DOCKER_HOST, and context ls/show"]
    S3["Inspect endpoint via context inspect"]
    S4{"Does docker info reach<br/>the right Engine?"}
    S5["Fix connectivity, permissions,<br/>Docker Desktop, or SSH/TLS"]
    S6["Verify Compose project:<br/>compose ls / compose ps"]
    S7["Check service logs,<br/>healthcheck, ports, network, volume"]

    Start --> S1 --> S2 --> S3 --> S4
    S4 -->|No| S5
    S4 -->|Yes| S6 --> S7
```

This layering avoids editing `compose.yaml` when the real cause is connecting to the wrong Docker Engine.

## 9. Checklist Before Operating on Stateful Environments

Before running commands such as `up`, `down`, `rm`, `volume rm`, or data-modifying actions, check:

1. **Endpoint:** Does `docker context inspect <context>` point to the expected host/daemon?
2. **Overrides:** Do `DOCKER_CONTEXT`, `DOCKER_HOST`, or `--host` redirect the actual target?
3. **Server:** Does `docker info` confirm the right host and Engine are responding?
4. **Compose project:** Do the directory/Compose file and `-p`/`COMPOSE_PROJECT_NAME` match the intended project?
5. **Data:** Which volumes must be preserved? Will the planned command delete containers/networks/volumes?
6. **Paths and ports:** Which **Engine host** do bind mounts and `ports` apply to?
7. **Sensitive information:** Are environment variables and secrets supplied properly to the stack without exposing passwords in captured commands, logs, screenshots, or unnecessary shared outputs?

For CI, prefer an **explicit context per command** or a fixed endpoint configuration per job, and verify the host before deployment/cleanup steps. This reduces reliance on saved runner state, especially on reused runners.

## 10. Self-Check Exercises

### Exercise 1: Analyze the command target

A terminal has:

```text
Context selected via docker context use: default
DOCKER_HOST=ssh://deploy@stage.example.com
DOCKER_CONTEXT=desktop-linux
```

Questions:

1. If you run `docker ps` without extra flags, which mechanism determines the target?
2. If you run `docker --context staging ps`, which target is requested?
3. Which command verifies which Docker Engine is actually responding?

**Answers:** (1) `DOCKER_CONTEXT=desktop-linux` takes precedence over `DOCKER_HOST` and the saved default context. (2) Context `staging` is explicitly selected for that command. (3) `docker info` or `docker --context staging info`, cross-checking Server details against the verified endpoint.

### Exercise 2: Two projects with the same name

You have the same `store-api` project on two different Engines. Running:

```bash
docker --context staging compose -p store-api ps
```

shows no containers, while the local API is still reachable. Can you conclude Compose deleted the project?

**Answer:** No. First inspect the local stack with `docker --context <local-context> compose -p store-api ps`, where `<local-context>` is your actual local context name. A Compose project name does not list resources on another Engine.

### Exercise 3: Choosing a safe action

You plan to run `docker compose down -v` to clean up a test database, but you recently used SSH against a remote Docker Engine. Name at least three checks to perform before running it.

**Suggested answer:** Identify the context/endpoint with `docker context inspect`; verify the host with `docker info`; check the Compose project name and volumes to be deleted on the right Engine; ensure the data is disposable or already backed up. When uncertain, do not run destructive commands.

---

**Remember:** `docker context ls/show` shows the selection configuration; `docker context inspect` reveals the endpoint; `DOCKER_CONTEXT`, `DOCKER_HOST`, and command flags can override the target; **`docker info` verifies which Docker Engine actually responds**. With Docker Compose, confirming the right Engine before acting is essential for reproducible stack deployments and protecting data.
