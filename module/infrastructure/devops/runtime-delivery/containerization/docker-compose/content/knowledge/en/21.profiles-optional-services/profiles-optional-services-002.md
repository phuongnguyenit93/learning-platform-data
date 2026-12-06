# Declaring Profiles for Administrative, Testing, and Diagnostic Tools

## 1. The Problem: One Stack, Yet Not Every Tool Needs to Run

When building a multi-container application with Docker Compose, a development stack typically needs **core** services such as web/API and a database. Sometimes we also need **auxiliary** services:

- **Administrative tools**: database query interfaces, internal dashboards, data import tools.
- **Testing tools**: containers that run smoke tests or integration tests and then exit.
- **Diagnostic tools**: containers containing a shell and utilities to inspect DNS, HTTP, networking, logs, or configuration.

If all of them are declared as default services, every `docker compose up -d` run could launch unnecessary admin interfaces, create idle diagnostic containers, or trigger tests unintentionally. That wastes resources, widens the access surface, and makes operations harder to predict.

**Docker Compose profiles** solve this problem by **including or excluding optional services from the runtime model of a Compose command**, while keeping the declarations in the same `compose.yaml`.

This lesson belongs to the **Profiles and Optional Services** chapter, module **DEVOPS_DOCKER_COMPOSE**. You will practice designing a stack with web, PostgreSQL, Adminer, a smoke test, and a debug container; learn when to use `--profile`, `COMPOSE_PROFILES`, or explicit service targeting; and verify boundaries across dependencies, networks, secrets, volumes, healthchecks, and access permissions.

> **Design principle:** Services required for the application to function normally **should not carry a profile**; administrative, testing, and diagnostic services **should have clear, meaningful profiles**. Profiles are a **service selection** tool, not an authorization or firewall mechanism.

## 2. How Do Profiles Work?

### 2.1. Declaring Profiles at the Service Level

```yaml
services:
  web:
    image: nginx:stable-alpine

  db:
    image: postgres:17-alpine

  adminer:
    image: adminer:4
    profiles: ["admin"]
    depends_on:
      - db

  diagnostic:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sleep", "3600"]
```

This is a **structural illustrative example**, not a ready-to-run stack: PostgreSQL needs initialization password/volume configuration, and services need appropriate networks and access controls in a real environment.

Interpretation:

- `web` and `db` **do not have** `profiles` → always included in the default enabled service model.
- `adminer` has `profiles: ["admin"]` → only selected if the `admin` profile is activated or the user **explicitly targets** the `adminer` service.
- `diagnostic` has `profiles: ["debug"]` → same behavior for `debug`.
- The `profiles` syntax is an **array of names**, even when there is only one profile.

### 2.2. Visualizing Service Sets by Profile

```mermaid
flowchart TD
    Core["Core services always selected<br/>web, db"]
    Profiles{"Which profile does the Compose command enable?"}
    Admin["adminer<br/>profiles: [admin]"]
    Test["smoke_test<br/>profiles: [test]"]
    Debug["diagnostic<br/>profiles: [debug]"]
    Core --> Profiles
    Profiles -->|"No profile"| Core
    Profiles -->|"admin"| Admin
    Profiles -->|"test"| Test
    Profiles -->|"debug"| Debug
```

The diagram depicts **service selection**, not a mechanism that automatically attaches all dependencies. When a selected service has `depends_on`, Compose must still verify whether the dependency constraints are valid within the profile-filtered model.

### 2.3. Selection Rules

| Service declaration | No profile enabled | Enable `admin` | Enable `test` | Enable `admin` and `test` |
|---|---|---|---|---|
| No `profiles` | **Selected** | **Selected** | **Selected** | **Selected** |
| `profiles: ["admin"]` | Skipped | **Selected** | Skipped | **Selected** |
| `profiles: ["test"]` | Skipped | Skipped | **Selected** | **Selected** |
| `profiles: ["admin", "test"]` | Skipped | **Selected** | **Selected** | **Selected** |
| `profiles: ["debug"]` | Skipped | Skipped | Skipped | Skipped |

A service with multiple profiles uses **OR** logic: matching **at least one** corresponding profile is enough. It does not wait for every name in the array to be enabled together.

Valid profile names follow the pattern in the Compose Specification `[a-zA-Z0-9][a-zA-Z0-9_.-]+`. Use meaningful names such as `admin`, `test`, `debug`, `dev-tools`. Avoid names with spaces or `/` characters; do not confuse **profile name** with **project name**.

## 3. Three Ways to Enable Optional Services

### 3.1. Enabling One Profile for a Single Command

```bash
docker compose --profile admin up -d
```

When `admin` is enabled, Compose selects **the core services** and **every service tagged with the `admin` profile**. No YAML edits or copying to a separate Compose file are needed.

To start only the core services:

```bash
docker compose up -d
```

To enable both admin and debug:

```bash
docker compose --profile admin --profile debug up -d
```

`--profile` is a **Compose-level** option, placed before the `up`/`config`/`down` subcommand using standard syntax.

### 3.2. Using COMPOSE_PROFILES

In Bash/Zsh:

```bash
COMPOSE_PROFILES=admin docker compose up -d
COMPOSE_PROFILES=admin,debug docker compose up -d
```

Or in a shell where the variable is exported:

```bash
export COMPOSE_PROFILES=admin,debug
docker compose up -d
```

In PowerShell:

```powershell
$env:COMPOSE_PROFILES = "admin,debug"
docker compose up -d
```

**Note:** When `COMPOSE_PROFILES` is left set in a terminal or pipeline, subsequent Compose commands may continue enabling those profiles. If you want to return to the default, remove or reset the variable in your shell; in PowerShell you can use:

```powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
```

In Bash:

```bash
unset COMPOSE_PROFILES
```

A `.env` file used for Compose configuration can also contain `COMPOSE_PROFILES`. Do not overlook this source when an optional tool unexpectedly activates in CI.

### 3.3. Explicitly Targeting a Profiled Service

This is a **very important** point for test/debug tools:

```bash
docker compose run --rm smoke_test
```

If `smoke_test` declares `profiles: ["test"]`, Compose **allows invoking that service directly** even if the command lacks `--profile test`.

Similarly:

```bash
docker compose up -d adminer
```

can start **only the `adminer` service** and its valid dependencies even though the `admin` profile is not explicitly enabled.

However, **do not assume** that invoking one profiled service will start **every other service in the same profile**. Compose only selects the specified service and its valid dependencies unless you actually enable the profile for the entire model.

| Command | Primary meaning |
|---|---|
| `docker compose up -d` | Starts services **without profiles**. |
| `docker compose --profile admin up -d` | Starts core services along with **all services belonging to `admin`**. |
| `docker compose --profile test --profile debug up -d` | Starts core, test, and debug. |
| `docker compose run --rm smoke_test` | Runs a **one-off** container of `smoke_test` and valid dependencies; does not enable all other test services. |
| `docker compose up -d adminer` | Starts the explicitly targeted `adminer` service and valid dependencies. |

Running `run` is a different decision from `up`: `run` creates a one-off container, `--rm` deletes the one-off container when it finishes, and it **does not automatically publish service ports** unless `--service-ports`/`-p` is used. Therefore, for a web UI admin tool like Adminer, use `up -d adminer` rather than `run adminer` when you need access to the declared host port.

### 3.4. Enabling All Profiles — Only When Truly Needed

Docker Compose supports:

```bash
docker compose --profile "*" config --services
```

The asterisk is quoted so the shell does not expand it into a list of files. This command lets you inspect the model when **all profiles** are active together.

Be careful if changing it to `up -d`: enabling all profiles can launch one-off test services, admin tools, and diagnostic containers together. **Do not use `--profile "*" up` as an operational habit.**

## 4. Choosing Profiles by Function: admin, test, and debug

### 4.1. The admin Profile: Administrative Tools

A database management interface can be useful in development, yet does not necessarily need to run all day.

```yaml
services:
  adminer:
    image: adminer:4
    profiles: ["admin"]
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:18081:8080"
    depends_on:
      db:
        condition: service_healthy
```

- `profiles: ["admin"]` ensures the UI only runs when needed.
- `ADMINER_DEFAULT_SERVER: db` points to the **database service name** on the Compose network, not the host port.
- `127.0.0.1:18081:8080` publishes Adminer on the **Docker host loopback**, rather than exposing it on all host interfaces by default.
- `depends_on.db.condition: service_healthy` requires the database to have a suitable healthcheck to wait on during startup.

**Security:** Profiles **are not access permissions**. Anyone with control over the Docker Engine can still invoke `adminer` directly even if the profile is inactive. Restrict DB accounts, protect secrets, avoid exposing Adminer to the Internet, and evaluate appropriate networking/firewalls/authentication. For a remote Engine, `127.0.0.1` refers to the loopback **of the host running the Engine**, not automatically your laptop's loopback.

### 4.2. The test Profile: Jobs That Run and Exit

```yaml
services:
  smoke_test:
    image: python:3.12-alpine
    profiles: ["test"]
    command: ["python", "-c", "print('test example')"]
    restart: "no"
```

A test container generally **does not need to stay running long-term**. Use:

```bash
docker compose run --rm smoke_test
```

to run it on demand and clean up the one-off container upon completion. The `run` command propagates the test program's exit code according to CLI behavior, making it suitable as a pass/fail signal for CI.

If you run `docker compose --profile test up -d`, Compose may create a test service container that finishes and enters the `Exited` state; that **does not mean the test needs to be kept running in the background**. For a clear test workflow, invoking the test once purposefully is usually easier to manage.

A real test should verify endpoints/credentials for the right environment, use a finite timeout, and avoid corrupting production service data.

### 4.3. The debug Profile: Active Diagnostic Tools

```yaml
services:
  debug:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sleep", "3600"]
```

A diagnostic container should:

- Only run **when investigating an incident**.
- Be on the **Docker network to inspect**; if it needs to call the API/DB, use the service name and container port.
- Have **least privilege**: avoid `privileged: true`, avoid mounting `/var/run/docker.sock`, avoid bind-mounting the entire host filesystem or unnecessary secret files.
- Have a clear lifecycle: prefer `docker compose run --rm debug ...` when only one command is needed, rather than leaving a debug container running permanently.
- Never print tokens, URLs containing credentials, or personal payloads to output/logs.

For deeper networking needs (such as tcpdump), use an image/capabilities approved specifically for that environment; do not add `NET_ADMIN` or broad root privileges by default just to run a DNS check.

## 5. Dependencies: Profiles Do Not Solve All Constraints Automatically

Enabling/disabling services with profiles is a **model filtering** mechanism, whereas `depends_on` is a constraint between services in the effective model. The two mechanisms must be consistent.

### 5.1. Good Design: Optional Depends on Core

```yaml
services:
  db:
    image: postgres:17-alpine
    # Needs init/password and healthcheck configuration for real runs.

  adminer:
    image: adminer:4
    profiles: ["admin"]
    depends_on:
      - db
```

Here, `db` has no profile, so it is always present in the model. Enabling `admin` or targeting `adminer` creates no missing-service constraint. This is a very solid pattern: **the tool depends on the core application, not the other way around**.

### 5.2. Bad Design: Core Depends on Optional

```yaml
services:
  api:
    image: your-api-image:dev
    depends_on:
      - debug_sidecar

  debug_sidecar:
    image: alpine:3.21
    profiles: ["debug"]
```

When running `docker compose up` without enabling `debug`, `api` is selected while `debug_sidecar` is filtered out of the model. The `depends_on` constraint is unsatisfied, so Compose may report an **invalid configuration/model error**, instead of automatically activating the debug profile.

**Fix:** Remove the API's mandatory dependency on the debug tool if debugging is truly optional; or redesign the dependency/shared profile when the dependency genuinely serves only a special mode. Do not use profiles to hide a mandatory core dependency.

### 5.3. The Cross-Profile Dependency Trap

```yaml
services:
  test_data:
    image: alpine:3.21
    profiles: ["test"]

  debug_tool:
    image: alpine:3.21
    profiles: ["debug"]
    depends_on:
      - test_data
```

Enabling **only** `debug` selects `debug_tool`, yet `test_data` remains excluded because it only belongs to `test`. Compose **does not automatically enable another profile** simply because `depends_on` references a service in that profile. Per the Compose Specification, the configuration can become invalid.

How to handle it:

- If the debug tool always needs this dependency, place the dependency service **without a profile** when it is truly core.
- If both truly belong to the same mode, assign an appropriate **shared profile**, e.g., `test_data.profiles: ["debug", "test"]`, and verify all cases.
- If two modes must be coordinated explicitly, enable **both**: `docker compose --profile debug --profile test ...`.
- Avoid designs where users must guess hidden relationships across multiple profiles just to run a tool.

**Note on explicit targeting:** When specifying `docker compose run debug_tool`, Compose evaluates the profile of **`debug_tool`**, rather than automatically ensuring a dependency in an unrelated profile is brought in. Verify the validity of the dependency graph before relying on this mechanism.

### 5.4. Profiles Do Not Filter All Top-Level Resources

The Compose Specification defines **services** (and jobs in supported versions) as the target of profiles. Top-level declarations such as `networks`, `volumes`, `configs`, and `secrets` **do not automatically become "profiled" resources**.

This does not mean Docker Engine must create every volume/network immediately; resource creation still depends on the services actually started. However, declaring a top-level secret also **does not automatically grant it to every container** — each service must still be granted the secret via `services.<name>.secrets`.

A debug service **does not** gain permission to read a secret merely because it is enabled alongside an app that uses that secret.

## 6. Self-Contained Lab: Core web+Postgres, Adminer via admin, Test via test, Debug via debug

The lab uses common images and requires no application code builds. It focuses on **profile selection** and demonstrates:

1. Default run starts only **web and database**.
2. Enabling `admin` starts **Adminer**.
3. Explicitly targeting `smoke_test` via `run --rm` even without enabling `test`.
4. Explicitly targeting `debug`, using Docker DNS to diagnose the network.
5. No optional service is automatically granted the database secret.

### 6.1. Preparing the Directory

Create a dedicated practice directory, for example:

```text
compose-profiles-lab/
├── compose.yaml
├── site/
│   └── ready.txt
└── secrets/
    └── db_password.txt
```

**Use dummy data strictly for the lab.** The file `db_password.txt` holds a demo development password; do not reuse it on real systems and do not commit it to Git. In Bash/Zsh:

```bash
mkdir -p site secrets
printf 'OK\n' > site/ready.txt
printf 'training-only-password' > secrets/db_password.txt
```

In PowerShell (using ASCII encoding for simple content):

```powershell
New-Item -ItemType Directory -Force -Path site, secrets
Set-Content -Path site/ready.txt -Value "OK" -Encoding Ascii
Set-Content -Path secrets/db_password.txt -Value "training-only-password" -NoNewline -Encoding Ascii
```

The official PostgreSQL image supports `POSTGRES_PASSWORD_FILE` to read the password from a secret file. Once the database volume is initialized, editing the password file **does not automatically change the password inside the existing database**. The lab assumes the volume has no initialized cluster yet or was initialized with the demo password beforehand.

### 6.2. Complete compose.yaml File

```yaml
name: compose-profiles-lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /site
    volumes:
      - type: bind
        source: ./site
        target: /site
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8000"
    networks:
      - appnet
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - appnet
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  adminer:
    image: adminer:4
    profiles: ["admin"]
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:18081:8080"
    networks:
      - appnet
    depends_on:
      db:
        condition: service_healthy

  smoke_test:
    image: python:3.12-alpine
    profiles: ["test"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_healthy
      db:
        condition: service_healthy
    restart: "no"
    command:
      - python
      - -c
      - |
        import socket
        import urllib.request

        with urllib.request.urlopen("http://web:8000/ready.txt", timeout=3) as r:
            assert r.status == 200
            assert r.read().strip() == b"OK"

        with socket.create_connection(("db", 5432), timeout=3):
            pass

        print("SMOKE_TEST_PASS")

  debug:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sleep", "3600"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_started

networks:
  appnet: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

The services without `profiles` are **web** and **db**. The services with `profiles` are **adminer**, **smoke_test**, and **debug**.

### 6.3. Analyzing the Lab Design

| Service | Profile | Access method / intent | Dependency | Has DB secret? |
|---|---|---|---|---|
| `web` | **None** | Internal HTTP `web:8000`, host loopback `18080` | None | No |
| `db` | **None** | Internal PostgreSQL `db:5432` | None | **Yes**, via file |
| `adminer` | `admin` | GUI on loopback `18081`, connects to DB via service DNS | DB healthy | No; logs into DB using demo credentials |
| `smoke_test` | `test` | Tests web HTTP + TCP connection to DB, finishes and exits | Web and DB healthy | No |
| `debug` | `debug` | Checks DNS/HTTP on the Compose network | Web started | No |

Important design points:

- PostgreSQL port 5432 is not published to the host. Adminer, test, and debug are on the **same Docker network** as the DB, so they use the name `db` and container port `5432`.
- PostgreSQL healthcheck uses `pg_isready`: this only indicates the server is accepting connections; **it does not prove credentials are correct or migrations are complete**.
- `smoke_test` checks HTTP and **TCP reachability** to the database, not a full integration test that logs in or runs real SQL. If SQL checks are needed, add a test client with separate scoped privileges and test data.
- `adminer` does not need the `db_password` file mounted; the practitioner logs in using the **demo** password created in `db_password.txt`, while debug tools should not mount that file by default.
- The database has a **named volume** to persist data across service recreation; profiles do not change volume lifecycle rules.
- `web` does not use the DB directly in this lab, so **do not create a fake dependency** `web depends_on db`.

### 6.4. Preflight: Inspecting the Model Before Running

From the `compose-profiles-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --profiles
docker compose config --services
```

`config --profiles` is expected to list `admin`, `debug`, and `test`, with display order depending on the version. This list shows **which profiles are declared**, not that they are running.

`config --services` with no profile enabled checks **the services currently selected in the model**, expected to be `web` and `db`. If `COMPOSE_PROFILES` is already set in your shell or `.env`, the output may differ; inspect variable sources when auxiliary tools appear unexpectedly.

View the model when enabling `admin`:

```bash
docker compose --profile admin config --services
```

Expected to show `web`, `db`, `adminer`; it does not automatically add `smoke_test` or `debug`.

### 6.5. Default Run: Core Services Only

```bash
docker compose up -d
docker compose ps
```

Expect `web` and `db` to be created/started. `adminer`, `smoke_test`, and `debug` **do not run automatically** if no profile is enabled and no service is targeted.

Check `web`:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=3).read().decode().strip())"
```

Expected:

```text
OK
```

From the local Docker host, you can also call:

```bash
curl http://127.0.0.1:18080/ready.txt
```

If the Docker Engine is on a remote context, the loopback port is on the remote host; do not assume `localhost:18080` on your laptop is reachable.

### 6.6. Enabling the admin Profile and Managing the DB

```bash
docker compose --profile admin up -d
docker compose --profile admin ps
```

Expected to include three services: `web`, `db`, `adminer`. Once the database is healthy, access Adminer on the host running the local Engine:

```text
http://127.0.0.1:18081/
```

Login details **strictly for the lab**:

| Adminer field | Value |
|---|---|
| System | PostgreSQL |
| Server | `db` |
| Username | `labuser` |
| Password | Demo value in `secrets/db_password.txt` |
| Database | `labdb` |

Never enter real system passwords into an Adminer instance that is not properly governed/controlled. Binding loopback restricts the network surface, yet **is not an additional authentication measure**; for a remote Engine or Docker Desktop, verify actual access policies.

Stop only Adminer when no longer needed:

```bash
docker compose --profile admin stop adminer
```

`stop` preserves the created container so it can be started again; to clean up containers for a profile set, see the **end-of-lab cleanup** section. Do not use `down` while you still want web/database running, because `down` applies to the core services in the model.

### 6.7. Running the Smoke Test Once Without Enabling the Profile

```bash
docker compose run --rm smoke_test
```

This is a **targeted service**: Compose automatically selects `smoke_test` (which has the `test` profile) and starts declared valid dependencies if needed. Other services belonging solely to `test` **do not run along with it by default**.

Expected output:

```text
SMOKE_TEST_PASS
```

If the command exits with a non-zero status, the test failed and you should check its output/health status rather than concluding Compose profiles are broken. This Python command verifies an HTTP response from `web` and a TCP connection to the DB; **it does not check the DB password or SQL queries**.

In CI, use the test's exit code in the pipeline. `--rm` deletes the one-off container after it finishes, but **does not delete the database named volume** and **does not automatically tear down the entire core stack**.

**Distinction:** If you run `docker compose --profile test up -d`, `smoke_test` is selected as a service and may finish in the `Exited` state. That is not the right way to keep tests "alive" long-term.

### 6.8. Running the Diagnostic Tool on the Right Network

One-off command for internal inspection:

```bash
docker compose run --rm debug sh -c 'wget -qO- http://web:8000/ready.txt && nslookup db'
```

Expect `OK` from `web` and DNS details for the `db` service. The Alpine image includes basic BusyBox utilities; if a custom image tag lacks `wget` or `nslookup`, check available tools and choose an appropriate image instead of declaring the network broken.

`run --rm debug` only creates **one one-off debug container** and does not start Adminer or the test. The names `web` and `db` resolve via the `appnet` Docker network; using host port `18080` from inside another container would be confusing it with container port `8000`.

To open an interactive session when the terminal supports it:

```bash
docker compose run --rm debug sh
```

Inside the debug shell, you can run:

```sh
wget -qO- http://web:8000/ready.txt
nslookup db
```

Exit `sh` to remove the one-off container. Do not mount the Docker socket, host filesystem, or secrets just to run these two commands.

### 6.9. Enabling Multiple Profiles Simultaneously

To see both Adminer and the debug tool:

```bash
docker compose --profile admin --profile debug up -d
docker compose --profile admin --profile debug ps
```

Here `debug` is a long-running service executing `sleep 3600`, while `adminer` runs an HTTP server; `smoke_test` is not selected because `test` is not active. This example illustrates how **enabling an entire profile** differs from **invoking a one-off debug service**.

If you only need a single debug command, `docker compose run --rm debug ...` saves resources and is easier to clean up.

### 6.10. Cleaning Up the Lab Within Scope Without Deleting Data

If you previously enabled admin/debug, you can clean up the stack with enough profiles so Compose sees the optional services:

```bash
docker compose --profile admin --profile test --profile debug down
```

`down` does not stop only optional tools; it also stops and removes **core services** and networks managed by Compose, so only run it when you genuinely want to end the entire lab.

**Do not use** the following command if you want to keep PostgreSQL data:

```bash
docker compose --profile admin --profile test --profile debug down -v
```

`down -v` can delete the named volume `db_data` and all data inside it. A failed test or inability to log into Adminer **is no reason** to delete the volume.

**Important note:** After running a profile with `up -d`, calling `docker compose up -d` again **does not guarantee stopping tools started earlier**. Use `stop adminer` or `down` with the corresponding profiles when you want explicit lifecycle control.

## 7. Why Do Profiles Not Replace Environments or Access Control?

### 7.1. Profiles Are Not Security

Having an `adminer` service skipped during `docker compose up` does not mean someone with access to the Docker Engine is **forbidden** from running Adminer. They can invoke that service directly. Therefore:

- Enforce proper access control on the **Docker Engine** and host.
- Do not use `profiles` to protect secrets.
- Only grant `secrets`, `configs`, or sensitive bind mounts to services that genuinely need them.
- Do not publish database ports if internal tools can connect via Docker DNS.
- Grant least-privilege database accounts; separate read/write accounts if an admin UI exists.
- Do not place diagnostic tools on a production network merely because the `debug` profile seems "hidden."

### 7.2. Profiles Are Not a Project Boundary

Two different projects can both enable `admin`:

```bash
docker compose -p app-dev --profile admin up -d
docker compose -p app-test --profile admin up -d
```

The two projects have container/volume/network names separated according to standard rules, yet if both publish `127.0.0.1:18081` on **the same Engine**, the second project may hit a **host port conflict**.

`-p` manages project identity, while `--profile` manages **which services are selected** within a project. They solve two different problems.

### 7.3. Not Every Tool Should Persist Permanently

A diagnostic tool with access to the internal network can widen the inspection surface. A test service running under the `test` profile can modify data if the test script is written that way.

For dev/test:

- Use `run --rm` for one-off tasks.
- Use test databases and dummy data; avoid operating on volumes shared with production.
- Place debug resources behind a profile and **do not enable this profile by default in CI/deploy**.
- Retain sufficient logs for investigation without printing passwords/tokens in output.
- Ensure cleanup never touches volumes outside the test scope.

## 8. Profiles Compared to Other Ways of Splitting Configuration

Profiles are a way of selecting **services**, not a tool for transforming every property of a service.

| Mechanism | Problem solved | Example |
|---|---|---|
| `profiles` | Should an optional service be selected? | Enable Adminer only when `admin` is active. |
| `-f compose.yaml -f compose.dev.yaml` | Override/extend service or resource configuration | Dev bind-mounts source, changes host port. |
| `--env-file` / `.env` | Supply values for configuration interpolation | Choose host port, image tag, environment variables. |
| `-p` / `COMPOSE_PROJECT_NAME` | Separate container/network/volume identity per project | Two stacks running side by side. |
| `depends_on` + healthcheck | Coordinate dependencies at startup | Adminer waits for DB healthy. |
| `networks` | Control connection paths between services | Debug joins the right network to inspect. |
| `secrets` / `configs` | Supply sensitive data/config per service | DB receives password file; debug does not automatically receive it. |

If you want to enable **Adminer** while also **changing memory limits, image tags, or web commands** per environment, profiles alone do not perform those overrides. You can combine profiles with Compose override files or interpolated variables, using a clear design.

Do not create multiple profiles like `admin-prod` or `admin-test` to replace authorization or environment management strategies. In production, administrative tools should follow dedicated approval processes, networks, and credentials.

## 9. Common Mistakes When Using Profiles

### 9.1. Core Service Accidentally Assigned a Profile

```yaml
services:
  api:
    image: your-api-image:dev
    profiles: ["dev"]
```

If `dev` is not enabled, the API is filtered out of the model during `docker compose up`. For services that **must always be present**, remove `profiles`. Use an override file if you only want to change API configuration in development.

### 9.2. Optional Tool Depends on a Service in Another Profile

```yaml
services:
  test_db:
    image: postgres:17-alpine
    profiles: ["test"]

  debugger:
    image: alpine:3.21
    profiles: ["debug"]
    depends_on:
      - test_db
```

Enabling `debug` alone can make the dependency graph invalid because `test_db` is excluded. Design a shared profile, explicitly enable both, or split the dependency appropriately.

### 9.3. Enabling a Profile While Assuming the Tool Runs Only Once

`docker compose --profile test up -d` can run tests as a service; once the test finishes, the container may remain listed in the `exited` state. If you want a one-off test with an exit code for CI, use `docker compose run --rm smoke_test`.

### 9.4. Invoking a Tool Directly and Assuming All Tools in That Profile Start

A `debug` profile has two services: `debug_shell` and `log_viewer`. Running:

```bash
docker compose run --rm debug_shell sh
```

does not automatically start `log_viewer`. If you want the whole group, enable `--profile debug` when running `up`; if you want one tool, target it explicitly as above.

### 9.5. Admin Tool Port Occupied

Adminer in the `admin` profile publishes host port `18081`; another project is also using this port. A port-allocated error is a **host port conflict**, not a profile activation failure. Change the host port or stop the right service after verifying—do not delete the database volume.

### 9.6. `down` Fails to Clean Up All Enabled Tools

After running `docker compose --profile admin up -d`, calling `docker compose down` without enabling the profile may only consider core services. To clean up still-running tools, include the same profiles during `down` or call `stop`/`rm` on the specific services, depending on what your Compose version and commands support.

### 9.7. Profile Active Due to Forgotten Environment Variable

A CI runner has `COMPOSE_PROFILES=debug`, causing the debug service to appear unexpectedly when calling `docker compose up`. Inspect the shell/`.env` and `docker compose config --services`; unset the variable in the appropriate scope before running a command expected to start only core services.

### Quick Troubleshooting Table

| Symptom | Possible cause | Check/Fix |
|---|---|---|
| `docker compose up` does not create Adminer | Adminer is in an inactive profile | `--profile admin up -d` or call `up -d adminer`. |
| Enabling debug fails due to missing dependency | Dependency is in another excluded profile | Inspect `depends_on`, enable the appropriate profile, or redesign. |
| Calling `run debug` leaves host port closed | `run` does not publish service ports by default | Use `up` for GUI/web tools; only use `--service-ports` deliberately when the port is free. |
| Test finishes and stays `Exited` | One-off test was run using `up` | Use `run --rm` when a one-time test job is needed. |
| Enabling admin succeeds, yet core DB is not ready | `depends_on` uses only `service_started` or DB healthcheck is wrong | Use a DB healthcheck and `condition: service_healthy`. |
| Debug tool cannot resolve hostname `db` | Not on the same network, or DNS/service not running | Check `networks`, `docker compose ps`, and test DNS. |
| Adminer is unreachable from host | Loopback bound on a **remote Engine**, port conflict, or firewall | Verify Docker context/host port; do not expose on all interfaces indiscriminately. |
| Profile accidentally enabled in CI | `COMPOSE_PROFILES` from shell/`.env` | Unset/override variable; verify against `config --services`. |
| Same project, yet stopped tool missing elsewhere | Command selected only core/another profile or tool was stopped | Check `docker ps -a` by project; enable the right profile when operating. |
| Volume deleted after running tests | Used `down -v` instead of `run --rm`/`down` | Restore from backup if available; never use `-v` in routine cleanup. |

## 10. Recommended Operational Workflow

### Starting a Development Day

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

Only core should be running. If database administration is needed:

```bash
docker compose --profile admin up -d adminer
```

When finished:

```bash
docker compose --profile admin stop adminer
```

If a quick check is needed:

```bash
docker compose run --rm smoke_test
```

If a DNS/HTTP error occurs:

```bash
docker compose run --rm debug sh -c 'nslookup db; wget -qO- http://web:8000/ready.txt'
```

Clean up **everything** only when you want to end the stack:

```bash
docker compose --profile admin --profile test --profile debug down
```

### Integrating into CI

- Assign a **job-specific project name** if multiple jobs share one Engine, avoiding container/network/volume collisions.
- Do not enable `admin` or `debug` by default; only enable `test` when test tools genuinely need it.
- Use `docker compose run --rm smoke_test` and inspect the exit code.
- Healthchecks/`depends_on` reduce startup races but **do not replace retries and integration tests**.
- Never use production databases or production external volumes for tests.
- Clean up the right project according to retention policy; never run `down -v` uncontrollably.

### Deploying to Shared Environments

- Audit `COMPOSE_PROFILES` and all `--profile` flags in scripts.
- Never treat "inactive" as an access restriction: anyone with Docker Engine access can still invoke the tool.
- Never give debug containers the Docker socket or unnecessary credential mounts.
- Ensure admin tool ports are not public; prefer VPNs, tunnels, gateways, and authentication per organizational policy.
- Design backup/rollback for persistent data; profiles do not manage the database lifecycle for you.

## 11. Profile Design Checklist

1. **Identify core services**: without which services can the application no longer serve traffic?
2. **Keep core without profiles**, avoiding dependence on a shell variable someone might forget to set.
3. **Name profiles by purpose**: `admin`, `test`, `debug`; avoid ambiguous names.
4. **A service may belong to multiple profiles** when sensible; remember matching **any single** profile suffices.
5. **Optional depends only on core**, or compatible profiles; verify `depends_on` across every expected activation mode.
6. **Choose the right command**: `up` for long-running GUIs; `run --rm` for one-off tests/diagnostics.
7. **Inspect the model first**: `docker compose config --profiles` and `config --services` for active profiles.
8. **Keep networks and ports minimal**: do not publish DB just because Adminer or debug needs internal access.
9. **Grant secrets per service**, never by default to test/debug tools.
10. **Know `COMPOSE_PROFILES` sources**: shell, `.env`, CI variables; prevent unexpected tool activation.
11. **Build deliberate cleanup**, remembering `down` without profiles may not remove individually started tools.
12. **Do not delete named volumes needlessly** when turning off a profile or encountering a test failure.
13. **Verify on the right Docker Engine/context**, especially when host ports bind only to loopback.
14. **Do not use profiles as a security layer**; independent Engine permissions, auth, networking, and operational procedures are required.

## 12. Self-Check Exercises

### Question 1 — Which services run by default?

```yaml
services:
  app:
    image: nginx:stable-alpine

  db:
    image: postgres:17-alpine

  ui:
    image: adminer:4
    profiles: ["admin"]

  test:
    image: alpine:3.21
    profiles: ["test"]
```

You run `docker compose up -d` with no profiles enabled. Which services are selected?

**Answer:** `app` and `db`. `ui` and `test` are skipped when their respective profiles are inactive, unless explicitly targeted.

### Question 2 — One service with two profiles

```yaml
services:
  inspector:
    image: alpine:3.21
    profiles: ["admin", "debug"]
```

If only `debug` is enabled, is `inspector` selected?

**Answer:** Yes. The `profiles` list has **OR** semantics, not AND; matching one profile is enough.

### Question 3 — Does targeting a test require enabling the profile?

`smoke_test` belongs to the `test` profile. Which command is appropriate to run it once and remove the container afterward?

**Answer:** `docker compose run --rm smoke_test`. The target service is selected even without `--profile test`, and Compose resolves valid declared dependencies.

### Question 4 — Does invoking one debug service start all debug services?

There are two services, `shell_tool` and `trace_tool`, both in the `debug` profile. You run `docker compose run --rm shell_tool sh`. Does `trace_tool` start automatically?

**Answer:** No. Explicit targeting selects only the target and required dependencies; to start the whole group, enable `--profile debug` for `up`.

### Question 5 — Cross-profile dependency

`debug_tool` belongs to `debug`, yet has `depends_on` for `test_data`, which belongs only to `test`. Does enabling only `debug` guarantee it can run?

**Answer:** No. The dependency service may be excluded from the model, rendering the configuration invalid. A shared profile, explicit activation of both, or dependency adjustment is required.

### Question 6 — Does a profile block access to Adminer?

Adminer belongs to the `admin` profile and does not run by default. Can someone with permission to control the Docker Engine run `docker compose up -d adminer`?

**Answer:** Yes. Profiles are a **service selection** mechanism, not an ACL. Protect Adminer with appropriate Engine permissions, networks, authentication, and secrets.

### Question 7 — Why does `run` lack a host port?

`adminer` has `ports: ["127.0.0.1:18081:8080"]`, yet you run `docker compose run --rm adminer` and do not see the UI on host port 18081. Why?

**Answer:** `docker compose run` does not publish service ports by default. Use `docker compose up -d adminer` for long-running web tools, or `--service-ports` for special cases when the host port is free.

### Question 8 — Difference between project name and profile

Two commands:

```bash
docker compose -p demo-a --profile admin up -d
docker compose -p demo-b --profile admin up -d
```

Does this guarantee the two projects will not collide on host ports?

**Answer:** No. `-p` separates project identity and volumes/networks according to normal rules; both still share the same host port space on one Engine. If both publish 18081, they can conflict.

### Question 9 — Does `down` delete volumes automatically?

You ran `--profile admin up -d` with PostgreSQL using `db_data`. Should you run `docker compose down -v` just to turn off Adminer?

**Answer:** No. Use `docker compose --profile admin stop adminer` to stop only the GUI. `down -v` can delete PostgreSQL data, which is unrelated to turning off the tool.

### Question 10 — Detecting an accidentally enabled profile

CI reports `debug` was created even though the pipeline only called `docker compose up -d`. What should you check?

**Answer:** Check `COMPOSE_PROFILES` in shell/`.env`/runner and the output of `docker compose config --services`; unset the variable or redefine the proper profile set before deploying.

---

## References

- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — Compose Specification: profiles](https://docs.docker.com/reference/compose-file/profiles/)
- [Docker Docs — Compose services: profiles](https://docs.docker.com/reference/compose-file/services/#profiles)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — COMPOSE_PROFILES](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Startup order with depends_on and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

**Remember:** Use **`profiles`** to select **administrative, testing, and diagnostic** services without making them run on every `docker compose up`. Keep core services without profiles; enable groups via `--profile`/`COMPOSE_PROFILES`, or target a single tool explicitly with `run --rm`/`up`. Profiles do not fix dependencies across incompatible groups, do not publish ports for `run`, do not grant secrets, and **are not a security boundary**. Verify the actual model, use Docker networks and healthchecks for their intended purpose, clean up tools under the right profiles, and protect named volumes.
