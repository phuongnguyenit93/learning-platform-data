# Preparing the Project Directory, YAML Editor, and Command-Line Tools for Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Installation and Environment  
> **Topic:** Preparing the project directory, YAML editor, and command-line tools

## Learning Objectives

After this lesson, you will be able to:

1. Confirm that Docker Engine, Docker CLI, and the Docker Compose plugin are working.
2. Create a project directory with `compose.yaml`, configuration templates, environment variables, and a secret.
3. Use a YAML editor to write properly indented configurations and catch errors before running.
4. Start, inspect, stop, and recreate a two-service stack using Compose commands.
5. Troubleshoot common issues involving the daemon, ports, paths, environment variables, secrets, and volume data.

## 1. Checking Required Tools

Docker Compose describes an entire multi-container application in a YAML file, then instructs Docker Engine to create containers, networks, and volumes. Therefore, your workstation needs the following four components:

| Component | Role | How to verify |
| --- | --- | --- |
| **Docker Engine/daemon** | Runs containers and manages images, networks, and volumes | `docker info` |
| **Docker CLI** | Sends commands to Docker Engine | `docker --version` |
| **Docker Compose plugin** | Parses Compose YAML and manages stacks | `docker compose version` |
| **Editor and terminal** | Authors YAML, runs commands, views logs, and inspects the environment | VS Code or equivalent editor; PowerShell, Bash, Zsh |

In modern documentation, use **`docker compose`** with a space. Hyphenated `docker-compose` is the command of the legacy standalone tool, still seen in older guides.

### 1.1. OS-specific notes

**Windows:** Docker Desktop typically uses the WSL 2 backend to run Linux containers. Start Docker Desktop, wait for the Engine to be ready, then use Windows Terminal, PowerShell, or a WSL shell. If you develop primarily inside WSL, keeping source code in the WSL Linux filesystem is usually more convenient for bind mounts and file operations.

**macOS:** Docker Desktop provides Docker Engine via a Linux VM along with the Compose plugin. Open Docker Desktop before running commands from Terminal.

**Linux:** install Docker Engine and the Compose plugin appropriate for your distribution, ensuring the daemon is active and your account has permission to call Docker. Membership in the `docker` group is nearly equivalent to root privileges on the machine; configure permissions per administrative policy or use rootless Docker if supported in your environment.

Note: `docker --version` working alone **does not prove** the Engine is running. You must separately verify connectivity to the daemon.

### 1.2. Verifying from the terminal

~~~bash
docker --version
docker compose version
docker info
docker context show
~~~

- `docker --version`: confirms the CLI is on `PATH`.
- `docker compose version`: confirms the Compose plugin is ready.
- `docker info`: confirms the CLI connects successfully to Docker Engine.
- `docker context show`: shows the active Docker context. If the context points to a remote Engine, where containers are created and where files are mounted may differ from the machine running commands.

If the Engine is running and can pull images from the registry:

~~~bash
docker run --rm hello-world
~~~

This tests container creation capability. Docker may pull the image on the first run; `--rm` removes the container automatically when finished. In environments with a proxy or private registry, configure networking according to your organization's rules.

## 2. Organizing the Project Directory

For multi-container applications, keep declarative files in a clear directory structure shared by the team and CI:

~~~text
compose-lab/
├── compose.yaml            # Declares services and Compose resources
├── .env.example            # Non-sensitive configuration template
├── .env                    # Machine/environment-specific values
├── .gitignore              # Files to exclude from Git
└── secrets/
    └── db_password.txt     # Secret used solely for this practice lab
~~~

In subsequent lessons, you can add `app/`, `Dockerfile`, migrations, initialization scripts, and additional Compose files for dev/test. This lesson sets up the skeleton to test configuration and tooling.

### 2.1. Create with Bash/Zsh

On Linux, macOS, or inside WSL:

~~~bash
mkdir -p compose-lab/secrets
cd compose-lab
touch compose.yaml .env.example .gitignore
pwd
~~~

### 2.2. Create with PowerShell

On Windows:

~~~powershell
New-Item -ItemType Directory -Force -Path compose-lab\secrets | Out-Null
Set-Location compose-lab
New-Item -ItemType File -Force -Path compose.yaml,.env.example,.gitignore | Out-Null
Get-Location
~~~

Subsequent commands assume the terminal is inside the `compose-lab` directory. Compose supports the standard filenames `compose.yaml`/`compose.yml`. For differently named files, specify them explicitly with `-f`, for example:

~~~bash
docker compose -f ./compose.yaml config
~~~

Choose clear directory and file names, avoiding spaces or unnecessary special characters. Paths such as `./secrets/db_password.txt` must accurately reflect the project structure.

## 3. Preparing the YAML Editor

YAML represents data through mappings, lists, and indentation levels. Being off by one indentation level can place `image`, `ports`, or `environment` in the wrong scope. A good editor helps catch these errors early.

### 3.1. Configuring the editor

Example with Visual Studio Code:

1. Install the **YAML** extension (such as Red Hat's YAML extension) for syntax highlighting, autocompletion, and JSON Schema support.
2. Optionally install the Docker extension for Dockerfile and container support.
3. Choose **spaces** instead of tabs, typically 2 spaces per level.
4. Enable visible whitespace characters to spot mistakes easily, and save files as UTF-8.
5. If your editor supports it, associate `compose.yaml` with the Docker Compose Specification schema to validate configuration fields.

Schemas/editors only catch static errors. Whether images can be pulled, ports are free, and services are healthy still requires testing with Docker/Compose.

### 3.2. Reading the structure correctly

Correct:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

Incorrect:

~~~yaml
services:
  web:
  image: nginx:alpine   # image is not nested under web
~~~

`services` is a root-level key; `web` is a service; `image` and `ports` belong to that service. The `-` marks a list item. Enclose `ports` mappings in quotes to represent strings unambiguously. YAML does not allow leading tabs for indentation.

Key syntax patterns to remember:

| Syntax | Example | Meaning |
| --- | --- | --- |
| Mapping | `image: nginx:alpine` | Key/value pair |
| List | `- backend` | List element |
| Quoted string | `"5432"` | Preserves string type |
| Compose interpolation | `${PORT:-8080}` | Reads environment variable or uses default |
| Path | `./secrets/db_password.txt` | Relative file path |

Do not add `version:` at the top of the file. The modern Compose Specification no longer requires this field; it is obsolete.

## 4. Preparing Environment Variables and Secrets

### 4.1. Shared configuration template

Contents of `.env.example`:

~~~dotenv
ADMINER_PORT=8080
DB_USER=app
DB_NAME=appdb
~~~

Copy to `.env`:

Bash/Zsh:

~~~bash
cp .env.example .env
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

Compose reads `.env` to interpolate expressions such as `${ADMINER_PORT:-8080}` in YAML. This is **different** from passing variables into a container: for the application to receive variables, declare them under the service's `environment` or `env_file`. Never put real passwords in `.env.example`.

### 4.2. Preparing a file-based secret

This practice uses PostgreSQL, whose image supports `POSTGRES_PASSWORD_FILE` to read the password from a file provisioned by Compose inside the container.

Create `secrets/db_password.txt` with a password intended only for local development.

Bash/Zsh:

~~~bash
printf '%s' 'local-demo-password-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-password-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

This avoids adding a BOM or unintended trailing newlines. When running, Compose mounts the secret at `/run/secrets/db_password` as declared by the service.

Secrets sourced from host files **are not automatically encrypted**. Control file read permissions and use an appropriate secrets management system for real environments.

### 4.3. Excluding private files from Git

Contents of `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Commit `compose.yaml` and `.env.example` for shared configuration; do not commit `.env` or `secrets/`. In CI, provide passwords via your platform's secret management mechanism rather than reusing laptop secrets.

## 5. Creating a Test Compose Configuration

To confirm the tools work and the project layout is usable, build a two-service stack: **PostgreSQL** to store data and **Adminer** to provide a web interface for logging into the database. This example demonstrates `service`, `network`, `volume`, variable interpolation, `secrets`, `healthcheck`, and `depends_on`.

Populate `compose.yaml`:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: ${DB_USER:-app}
      POSTGRES_DB: ${DB_NAME:-appdb}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

How to read it:

- `services` contains `db` and `adminer`; each service has its own image.
- `db` does not publish ports to the host; Adminer connects to the database via hostname **`db`** on the `backend` network.
- `ports` exposes Adminer only on the host loopback address `127.0.0.1`, making it accessible from a browser on the practice machine.
- `environment` passes variables into the container; expressions like `${DB_USER:-app}` are interpolated by Compose from the environment or `.env`.
- `POSTGRES_PASSWORD_FILE` instructs PostgreSQL to read the secret file inside the container. The top-level `secrets` block defines the source file, and the service must be granted access to that secret.
- `db_data` is a named volume storing PostgreSQL data and is preserved across normal container removals.
- `healthcheck` runs `pg_isready` to verify PostgreSQL accepts connections. `depends_on` with `service_healthy` waits for that status before starting Adminer.
- The `$$` pair in the healthcheck escapes Compose interpolation so the shell inside the container can expand the PostgreSQL environment variables.

`pg_isready` only verifies that the database is ready to accept connections; it does not validate login credentials. Logging in via Adminer verifies the actual account.

This example uses `adminer:latest` for ease of practice. For CI or strictly reproducible stacks, replace it with a pinned, tested image tag or digest, since `latest` can change over time.

### Flow diagram

~~~mermaid
flowchart LR
    T["Editor/terminal"] --> C["compose.yaml + .env"]
    C --> CLI["docker compose"]
    CLI --> E["Docker Engine"]
    H["Browser :8080"] --> A["adminer"]
    A -->|"db:5432"| D["PostgreSQL"]
    D --- V[("Volume db_data")]
    S["Secret file"] -.-> D
    subgraph B["Network backend"]
      A
      D
    end
    E --> B
~~~

## 6. Getting Familiar with Compose CLI Tools

Run these commands inside the `compose-lab` directory.

### 6.1. Validate YAML

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config --images
~~~

- `config --quiet` checks whether Compose can parse the configuration; on success it typically prints nothing.
- `config --services` lists `db` and `adminer`.
- `config --images` lists the images in the stack.

You can run `docker compose config` to view the interpolated configuration. Output may expose sensitive values if the project injects them via variables; do not paste raw output externally without reviewing it first.

### 6.2. Start the stack

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
~~~

`up -d` pulls images if needed, creates networks/volumes, and runs containers in the background. `ps` shows whether services are running or failing. Once DB is healthy and Adminer is running, open a browser to:

~~~text
http://127.0.0.1:8080
~~~

On the Adminer login screen:

| Field | Value |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `app` or the `DB_USER` value |
| Password | Contents of `secrets/db_password.txt` |
| Database | `appdb` or the `DB_NAME` value |

Inside the Adminer container, `localhost` refers to Adminer itself; the service name `db` is the database address on the Docker network.

Verify PostgreSQL from the CLI:

~~~bash
docker compose exec db pg_isready -U app -d appdb
~~~

If you changed `DB_USER` or `DB_NAME` before initializing the database, substitute `app` and `appdb` in the check command accordingly.

### 6.3. Change the host port

If port 8080 is already in use, edit `.env`:

~~~dotenv
ADMINER_PORT=8081
DB_USER=app
DB_NAME=appdb
~~~

Re-run:

~~~bash
docker compose up -d
docker compose ps
~~~

Then visit `http://127.0.0.1:8081`. Adminer's port inside the container remains 8080; `.env` only changes the port published to the host.

### 6.4. Stop, restart, and clean up the stack

~~~bash
docker compose stop
docker compose start
docker compose down
~~~

`stop` halts existing containers; `start` starts them again. `down` removes the stack's containers and networks, but **does not remove named volumes by default**. When you run `up -d` again, the database can reuse the data in `db_data`.

**Do not run `docker compose down -v` when you want to keep data.** The `-v` option deletes the project's named volumes as well.

### 6.5. Isolate runs with project names

~~~bash
docker compose -p demo-a up -d
docker compose -p demo-a ps
docker compose -p demo-a down
~~~

Keep the same `-p` for a given run. Changing the project name operates on a separate stack. Multiple stacks with different project names can still conflict if they publish the same host port.

## 7. Setup Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `docker: command not found` / `docker is not recognized` | Docker CLI not installed or not on `PATH` | Verify Docker installation, open a new terminal |
| `docker: 'compose' is not a docker command` | Missing Compose plugin | Install a compatible plugin and run `docker compose version` |
| `Cannot connect to the Docker daemon` | Engine/Desktop stopped or wrong context | Check `docker info`, `docker context show`, and Engine status |
| `permission denied` accessing Docker socket on Linux | Account lacks proper permissions | Use the approved permission mechanism or rootless setup |
| `yaml: line ... did not find expected key` | Bad indentation, tabs used, missing `:` or quotes | Review YAML in the editor, run `config --quiet` |
| `service ... has neither an image nor a build context` | `image` is indented at the wrong level or missing | Place `image` nested under the respective service |
| `secret ... file does not exist` | Wrong path or secret not yet created | Check `secrets/db_password.txt` in the project |
| `port is already allocated` | Host port 8080 is already in use | Change `ADMINER_PORT` and re-run `up -d` |
| Adminer cannot reach PostgreSQL | Entered `localhost` instead of `db`, DB unhealthy, or wrong credentials | Use server `db`, check `ps` and `logs db` |
| Changed password in file but login fails | PostgreSQL already initialized in volume with the old password | Change the password inside PostgreSQL; do not blindly delete volumes containing data you want to keep |
| Two stacks collide on resources | Same project name or host port | Pick distinct `-p` and host ports |

You can diagnose in this order:

~~~text
docker compose version
         │
         ▼
docker info
         │
         ▼
docker compose config --quiet
         │
         ▼
docker compose ps
         │
         ▼
docker compose logs --tail=50 <service>
~~~

If either of the first two steps fails, fix the CLI/Engine. If `config` fails, inspect the YAML, variables, and input files. If containers are running yet the application has issues, inspect logs and check from inside via `docker compose exec`.

## 8. Conventions for Reproducible Development and Testing Environments

| Data type | Examples | Management approach |
| --- | --- | --- |
| Shared configuration | `compose.yaml`, `.env.example` | Commit to Git, review changes |
| Environment-specific variables | `.env` | Generated from template, configured per machine and CI |
| Secrets | `secrets/db_password.txt` | Do not commit; manage permissions and secret sources |
| Persistent data | Volume `db_data` | Maintain backup, reset, and data lifecycle policies |
| Build artifacts | Application images | Pin tags/digests, use dependency lockfiles |

Compose captures **how containers are wired together**, not every version and state automatically. For two runs to behave consistently, align image tags/digests, input configuration, seed data, project name, and Docker context. For integration testing, include a `docker compose config --quiet` syntax check, followed by health checks and a real interaction across services.

Distinguishing the **host machine** from a **container** is a key principle: the host terminal runs `docker compose`; `docker compose exec` runs commands inside a container; `localhost` in the two environments refers to different targets.

## 9. End-of-Lesson Exercises

1. Run `docker --version`, `docker compose version`, `docker info`, and `docker context show`; explain what each command checks.
2. Create the `compose-lab` directory, configuration files, and secret following the lesson layout; confirm your editor uses spaces.
3. Run `docker compose config --quiet`. Intentionally break the indentation of `image`, observe the error, fix it, and re-verify.
4. Run `docker compose up -d` and `ps`; log into the `db` service from Adminer in your browser.
5. Change `ADMINER_PORT` from 8080 to 8081 in `.env`, recreate the stack, and confirm the new port.
6. Run `down` then `up -d`; explain why the `db_data` volume is preserved and when `down -v` can cause data loss.

**Completion criteria:** From a terminal in the project directory, you can verify Docker/Compose, validate YAML, start and inspect the stack, connect the two services over Docker DNS, change the host port via `.env`, and tear down the stack without accidentally deleting database data.

## Conclusion

Preparing for Docker Compose involves verifying CLI-to-Engine communication, standardizing directory layout, configuring a YAML-aware editor, and cleanly separating shared configuration, environment variables, secrets, and persistent data. Once these steps are solid, you have the foundation to build reproducible multi-service development or integration-test stacks with networks, volumes, healthchecks, and dependency handling.
