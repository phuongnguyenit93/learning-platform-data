# Handling Missing Configuration or Secret Files Before Application Startup

In the **Configs and secrets** chapter, Docker Compose helps declare **configuration files** and **sensitive data files** that individual services are permitted to read. However, a syntactically valid `configs:` or `secrets:` declaration does not guarantee that the source file exists, holds valid content, has read permissions, or will be ready at the right path when the application process starts.

For example, PostgreSQL uses `POSTGRES_PASSWORD_FILE=/run/secrets/db_password`; if the secret file has not been prepared, Compose can fail when creating the container. If the file exists yet is empty, the service may refuse to initialize the database. An API reading `/etc/lab/app.ini` can fail if the file was deleted, lacks a section, or lacks read permission. These problems should be caught **as early as possible**, before a development or integration testing stack ends up half-started.

This lesson teaches a **fail-fast** workflow for Docker Compose: validate source files before `up`, validate Compose configuration, verify mounted files inside containers, have applications validate content and exit clearly when required inputs are missing. You will practice on a **Python API + PostgreSQL** stack with an internal network, named volume, secret, and healthcheck, while learning safe handling without printing passwords to logs or deleting database data to fix config errors.

## 1. Distinguishing Config, Secret, Environment, and Volume

Not every input an application needs belongs in environment variables or a Docker image. Compose provides mechanisms with distinct roles:

| Mechanism | Suitable Data | How Service Receives Data | Key Notes |
| --- | --- | --- | --- |
| `configs` | Non-secret configuration: INI, YAML, JSON, templates, policies | File mounted into granted container | Verify path, structure, and read permissions. |
| `secrets` | Passwords, API tokens, certificates/private keys needing protection | File mounted into granted container | Never print contents; local file-backed Compose is not an encrypted vault. |
| `environment` | Regular runtime variables: host, port, mode, file paths | Key/value in process environment | Unsuitable for hiding passwords in inspectable model/metadata. |
| `env_file` | Set of runtime variables for a service | Environment variables passed to service | Not equivalent to a secret file mount. |
| `.env` for Compose CLI | Interpolation variables like `${APP_PORT:-8080}` | Substitutes values into Compose model | **Does not automatically pass all variables into containers.** |
| `volumes` | Databases, uploads, persistent caches, or host binds | Filesystem mount with its own lifecycle | Does not replace configs/secrets; protect persistent data. |

Two examples:

~~~yaml
services:
  api:
    environment:
      APP_CONFIG_FILE: /etc/lab/app.ini
    configs:
      - source: api_settings
        target: /etc/lab/app.ini

configs:
  api_settings:
    file: ./config/app.ini
~~~

~~~yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**`APP_CONFIG_FILE` and `POSTGRES_PASSWORD_FILE` hold only paths** that the program needs to open. File contents are supplied through `configs`/`secrets`. Setting `APP_CONFIG_FILE=/etc/lab/app.ini` **does not create** `app.ini`; similarly, `POSTGRES_PASSWORD_FILE` does not generate a password.

### Configs and Secrets Are Not Images or Persistent Volumes

- A source `file: ./config/app.ini` or `file: ./secrets/db_password.txt` is a **file prepared by the operator/CI**. It is not a volume auto-populated by Docker on the app's behalf.
- Compose attaches contents only to **services declared with grants**. Other services do not receive that file automatically just by sharing a network or project.
- A secret file remains sensitive data **wherever its source resides**. In local Docker Compose, file-backed sources are commonly implemented via bind mounts; never claim they are automatically encrypted or stored in a secret vault.
- Configs and secrets can behave differently across local Docker Compose, Docker Swarm, and other platforms. Ownership/mode options must be verified in the **actual runtime in use**, not assumed from YAML.
- PostgreSQL data in a named volume has a separate lifecycle from configs/secrets. Editing a password file does not mean the database automatically changed existing user passwords.

## 2. Types of "Missing File" Errors to Distinguish

The same application message "cannot read config" can stem from several causes:

| Situation | Symptom | What to Check |
| --- | --- | --- |
| Source file **does not exist** | Host `test -f` fails; Compose may report source/mount error | Filename, directory, relative path, CI file provisioning. |
| File is a **directory instead of a file** | Invalid file mount; runtime reports "is a directory" | Check path type with `test -f` or matching OS tool. |
| File is **empty** | File exists yet secret/config lacks a value | `test -s`, file size; app validates required content. |
| File has content yet is **invalid** | App misses key, parse error, out-of-range value | Validate schema/sections/keys; don't check existence alone. |
| File unreadable due to **permissions** | `Permission denied`, `EACCES` | Process UID/GID, mode/ACL, parent directory traversal, mount policy. |
| **In-container path** is wrong | Host source exists yet app opens wrong target | Match `target` and `*_FILE` variable; inspect mount. |
| Service **not granted** config/secret | File missing at expected path | Check `services.<name>.configs/secrets`; top-level declaration alone is insufficient. |
| File replaced yet app uses **old value** | Runtime reads config once at startup | Need controlled restart/recreate/reload and rotation verification. |
| External config/secret missing | Compose/platform reports external object not found | Provision object on target platform beforehand; don't assume Compose creates it. |

Separate **existence**, **readability**, **non-emptiness**, **validity**, **provenance**, and **runtime availability**. A single command rarely validates all six.

## 3. Fail Fast: Check Before Creating Containers

When a required file is missing, it is better to **halt deployment** before `docker compose up` initializes half of a stack. Compose is not a transaction system guaranteeing all-or-nothing service creation; some dependencies or containers may already start before another service errors out.

A recommended flow:

~~~mermaid
flowchart TD
    A["Config and secret sources provisioned by operator/CI"]
    A --> B{"Source file exists, is a regular file,<br/>is readable, and is non-empty?"}
    B -->|"No"| X["Stop before docker compose up"]
    B -->|"Yes"| C["Validate structure of non-secret contents"]
    C --> D{"Is docker compose config -q valid?"}
    D -->|"No"| Y["Fix YAML / interpolated vars / configuration"]
    D -->|"Yes"| E["docker compose up -d --build --wait"]
    E --> F{"Containers running and healthchecks passing?"}
    F -->|"No"| G["ps/logs/inspect mount; check runtime user"]
    F -->|"Yes"| H["Test endpoints, connections, and real data"]
~~~

**`docker compose config -q` is necessary but insufficient.** It validates the model and interpolation; depending on version/source type, it may catch certain file errors. However, **never rely solely on it** to prove source files have valid content, container processes can read them, apps accept the config, or secrets are valid. Check those separately.

### 3.1. POSIX Shell: Checking Required Files

Suppose a project needs `config/app.ini` and `secrets/db_password.txt`; you can run this preflight **at the project root**:

~~~sh
#!/bin/sh
set -eu

for file in ./config/app.ini ./secrets/db_password.txt; do
  if [ ! -f "$file" ]; then
    printf 'Required regular file missing: %s\n' "$file" >&2
    exit 1
  fi

  if [ ! -r "$file" ]; then
    printf 'Required file unreadable to preflight user: %s\n' "$file" >&2
    exit 1
  fi

  if [ ! -s "$file" ]; then
    printf 'Required file is empty: %s\n' "$file" >&2
    exit 1
  fi
done

docker compose config -q
docker compose up -d --build --wait
~~~

Key details:

- `-f` confirms a **regular file**, avoiding directory mistakes.
- `-r` confirms **the preflight account** can read it; **insufficient** to prove the app's in-container UID can read it.
- `-s` confirms non-zero byte size; a file containing only whitespace may still lack valid content.
- The script prints only **file paths** on failure, **never secret contents**.
- `set -e` halts the script if `docker compose config -q` or `up` exits non-zero.
- `set -u` catches unset shell variables inside the script itself; it does not replace checking Compose's required interpolation variables.
- If the preflight script is stored elsewhere, change into the **exact project directory** before invoking commands or pass explicit absolute paths. Do not confuse shell `./...` relative to working directory with Compose `file: ./...` resolved relative to the Compose file.

In real systems, add **content validation** for `app.ini` and credential management policies before build/push/release. The lab below adds structural validation right inside Python code to prevent "non-empty yet nonsensical" files from slipping through.

### 3.2. Windows PowerShell: Equivalent Preflight

In PowerShell environments, check files correspondingly:

~~~powershell
$requiredFiles = @(".\config\app.ini", ".\secrets\db_password.txt")

foreach ($file in $requiredFiles) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Required regular file missing: $file"
    }

    if ((Get-Item -LiteralPath $file).Length -eq 0) {
        throw "Required file is empty: $file"
    }
}

docker compose config -q
if ($LASTEXITCODE -ne 0) {
    throw "Compose configuration validation failed"
}

docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) {
    throw "Compose startup/healthcheck failed"
}
~~~

`Test-Path` and `Length` do not prove a user/process inside a Linux container can read the source across Docker Desktop's sharing layer. When ACLs or mount permissions are in doubt, inspect the container and Docker Engine. This example assumes **source files are already provisioned**; it never logs passwords or generates default secrets.

## 4. File Paths: Distinguishing Host Source and In-Container Target

Given:

~~~yaml
configs:
  api_settings:
    file: ./config/app.ini

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

`file` points to the **source** path where Compose reads the project/daemon share; relative paths in `file:` resolve based on the Compose file and config merge rules. This **differs** from how a shell resolves `./config/app.ini` from its current working directory.

In services:

~~~yaml
services:
  api:
    configs:
      - source: api_settings
        target: /etc/lab/app.ini

  db:
    secrets:
      - db_password
~~~

- `/etc/lab/app.ini` is the **target inside the API container**.
- For short-syntax `- db_password` on a Linux container, the default target path is **`/run/secrets/db_password`** inside the **DB container**.
- Top-level configs and secrets only declare **sources**; each service needs **usage grants** under its own `configs` or `secrets`.
- A file sitting inside the project does not enter containers automatically unless explicitly mounted, copied, or provisioned.
- Case differences in paths might work on one host OS yet fail on a Linux filesystem. Keep names consistent and verify in CI.

**Do not fix errors by pointing the app to the host path.** For instance, Python should not open `./secrets/db_password.txt` when the file is mounted at `/run/secrets/db_password` inside the container. Match **source → target → path variable → process behavior**.

## 5. Multi-Container Lab: API Reads Config File, PostgreSQL Reads Secret

The lab consists of:

1. **`db`**: PostgreSQL initialized with a password from a **secret file**, a persistent named volume, and a healthcheck.
2. **`api`**: Python HTTP server using an INI config file for environment mode and PostgreSQL hostname/port; before binding its port, the program **verifies the file exists, is readable, and has valid keys**. API depends on DB being healthy and publishes HTTP only on host loopback.
3. **`backend`**: network allowing API to resolve service hostname `db`.
4. **Host preflight**: checks both source files before calling Compose.

This example focuses on **input validation and data paths**; API tests only TCP connectivity to PostgreSQL, **without SQL authentication**. The goal is distinguishing config/secret errors from network and database readiness issues, not building a production API.

### 5.1. Project Structure

Create `configs-secrets-lab`:

~~~text
configs-secrets-lab/
├── compose.yaml
├── .env
├── app/
│   ├── Dockerfile
│   └── app.py
├── config/
│   └── app.ini
└── secrets/
    └── db_password.txt
~~~

Secret files must be provisioned by the operator/CI. For a personal lab, create a **dedicated test password** without reusing real credentials. Never put file contents into Git, logs, screenshots, or published docs.

`.env`:

~~~dotenv
API_PORT=8080
APP_IMAGE_TAG=dev
~~~

These two variables serve **Compose interpolation**, not passwords. Never write real passwords in `.env` thinking it acts as a secret-protection mechanism.

### 5.2. Non-Secret Config File

`config/app.ini`:

~~~ini
[app]
mode = development

[database]
host = db
port = 5432
~~~

Fields:

- `[app].mode` is an environment label returned by API in its HTTP response for easy verification.
- `[database].host=db` is the **Compose service name** on the `backend` network, not API's `localhost`.
- `[database].port=5432` is the **PostgreSQL container-internal port**; DB does not need to publish 5432 to the host for API to connect.

This config holds no passwords or tokens, so its format can be validated and shared when needed. If a real config holds sensitive values, separate them into secrets and control tool output.

### 5.3. PostgreSQL Secret File

Create `secrets/db_password.txt` with a strong single-line lab password using an editor or your environment's secret provisioning mechanism. **Never use real passwords or production accounts.** Keep the file out of Git, configure `.gitignore`, and manage host permissions/ACLs properly.

**Compatibility note on permissions:** with local Docker Compose file-backed secrets, mounts typically rely on bind mounts. A source file locked read-only to a host UID can trigger `Permission denied` for an unprivileged container process, especially on Linux Engine, rootless Docker, or user namespaces. Never blindly apply `chmod 600` assuming every image can read it; protect source files per host policy **and** verify the runtime user actually reads the mounted path. Also never use `chmod 777` to work around errors.

### 5.4. API Dockerfile

`app/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /opt/app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

The Python program runs under an unprivileged UID/GID. The config file must be mounted read-only with suitable read permissions for this UID. Running the Dockerfile as root instead of `10001` could mask permission errors, so the lab deliberately uses non-root for realistic verification.

### 5.5. Python API Validating Config Immediately at Startup

`app/app.py`:

~~~python
import configparser
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def load_settings(path):
    parser = configparser.ConfigParser(interpolation=None)

    try:
        with open(path, "r", encoding="utf-8") as stream:
            parser.read_file(stream)
    except (OSError, UnicodeError, configparser.Error) as exc:
        raise ValueError(
            f"Cannot read valid application config at {path}: "
            f"{type(exc).__name__}"
        ) from exc

    if not parser.has_section("app") or not parser.has_section("database"):
        raise ValueError("Missing required [app] or [database] section")

    mode = parser.get("app", "mode", fallback="").strip()
    host = parser.get("database", "host", fallback="").strip()
    port_text = parser.get("database", "port", fallback="").strip()

    if not mode or not host:
        raise ValueError("Required app.mode or database.host is empty")

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError("database.port must be an integer") from exc

    if not 1 <= port <= 65535:
        raise ValueError("database.port must be between 1 and 65535")

    return mode, host, port


class Handler(BaseHTTPRequestHandler):
    def database_tcp_ready(self):
        try:
            with socket.create_connection(
                (self.server.db_host, self.server.db_port),
                timeout=2,
            ):
                return True
        except OSError:
            return False

    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not found")
            return

        ready = self.database_tcp_ready()
        status_code = 200 if ready else 503
        if self.path == "/health":
            payload = {"status": "ok" if ready else "dependency_unavailable"}
        else:
            payload = {
                "mode": self.server.app_mode,
                "database_tcp_reachable": ready,
            }

        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if __name__ == "__main__":
    config_path = os.environ.get(
        "APP_CONFIG_FILE",
        "/etc/lab/app.ini",
    )

    try:
        mode, db_host, db_port = load_settings(config_path)
    except ValueError as exc:
        # Print only the configuration error class/message, never secret data.
        print(f"STARTUP CONFIG ERROR: {exc}", file=sys.stderr)
        sys.exit(78)

    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    server.app_mode = mode
    server.db_host = db_host
    server.db_port = db_port
    print(f"Application started in mode={mode}", flush=True)
    server.serve_forever()
~~~

Core points:

- The app opens **`APP_CONFIG_FILE`** at startup. If unreadable or invalid INI, it **exits non-zero** instead of silently running with bad settings.
- It validates both required sections, non-empty strings, and a valid port range. A file containing just a few invalid characters cannot pass this step.
- Error messages report **error type and file location**, without printing secrets. Even though this file holds non-sensitive settings, error handling still follows non-disclosure principles.
- `/health` tests opening TCP to DB. That test **does not verify password auth or prove SQL queries succeed**; it is another layer after preflight.
- If DB temporarily drops connectivity, HTTP endpoints return 503. Real systems need retries/backoff, timeouts, structured logging, and proper health/readiness design.
- `USER 10001:10001` reminds you to verify read access **inside the container**, not just for the user running host preflight scripts.

### 5.6. Complete Compose YAML

`compose.yaml`:

~~~yaml
name: configs-secrets-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: labuser
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"']
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    image: "configs-secrets-lab-api:${APP_IMAGE_TAG:-dev}"
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      APP_CONFIG_FILE: /etc/lab/app.ini
    configs:
      - source: api_settings
        target: /etc/lab/app.ini
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  backend: {}

volumes:
  db_data: {}

configs:
  api_settings:
    file: ./config/app.ini

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

`configs.api_settings.file` reads the **source file on the host/project**. `services.api.configs.target` sets **where the file appears inside the container**. API finds that location via `APP_CONFIG_FILE`. Likewise, `secrets.db_password.file` is the password source, `services.db.secrets` grants the secret to DB, and PostgreSQL reads it via `POSTGRES_PASSWORD_FILE`.

**Mapping the two layers:**

| File / Path | Where Does It Exist? | Who Needs to Read It? |
| --- | --- | --- |
| `./config/app.ini` | In host/CI project source | Docker Compose/Engine needing source file access. |
| `/etc/lab/app.ini` | Inside `api` container | API process running as UID `10001`. |
| `./secrets/db_password.txt` | Secret source provisioned by operator/CI | Compose/Engine and secret provisioning flow. |
| `/run/secrets/db_password` | Inside `db` container | PostgreSQL entrypoint as required by image. |
| `/var/lib/postgresql/data` | Inside `db`, backed by named volume `db_data` | PostgreSQL writing persistent data. |
| `127.0.0.1:8080` | Published API port on host, after `API_PORT` interpolation | Browser/curl on the host. |

DB declares no `ports`, so API connects via `db:5432` on the shared network. API uses `depends_on.condition: service_healthy` to wait for DB health at startup, though this **does not** replace handling connection drops later in the app.

## 6. Running the Standard Flow: File → Config → Up → Runtime Checks

### 6.1. Verify Source Files Before `up`

At the project root, with simple commands (POSIX shell):

~~~bash
test -f ./config/app.ini
test -r ./config/app.ini
test -s ./config/app.ini

test -f ./secrets/db_password.txt
test -r ./secrets/db_password.txt
test -s ./secrets/db_password.txt
~~~

Using the full script in section 3 bundles checks into a single step that halts immediately on failure. Do not run those commands sequentially while ignoring exit codes; a failing `test` does not automatically abort an interactive shell.

Validate the model:

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

`config` can show source paths and config variables. It is **not a test of reading the config as UID 10001**. Never publish `docker compose config` output publicly if sensitive values could have been placed in environment fields or interpolated variables.

### 6.2. Start Up and Check Status

~~~bash
docker compose up -d --build --wait
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
~~~

`--build` builds the API image before applying. `--wait` asks Compose to wait for services to become running/healthy per declared healthchecks; depending on Compose version, if unsupported, run `docker compose up -d --build` and watch `ps`/`logs`. On first boot, PostgreSQL initializes its data directory before becoming healthy; API starts once `depends_on` is satisfied.

Expected outcomes when files are valid and readable:

- `db` becomes healthy once PostgreSQL accepts connections.
- `api` runs as `10001:10001` and listens on HTTP port `8000` inside the container.
- API `/health` returns HTTP 200 once TCP to `db:5432` succeeds.
- Named volume `configs-secrets-lab_db_data` retains DB data across container recreations unless the project/volume name changes or the volume is deleted.

### 6.3. Observe Mounted Files at the Right Paths

Never print secret contents. Verify presence and readability safely:

~~~bash
docker compose exec api sh -c 'id; test -r /etc/lab/app.ini && echo "config readable"'
docker compose exec api sh -c 'ls -ldn /etc/lab /etc/lab/app.ini'
docker compose exec db sh -c 'test -r /run/secrets/db_password && echo "secret readable"'
docker compose exec db sh -c 'test -s /run/secrets/db_password && echo "secret nonempty"'
~~~

`exec db` here checks using the container's default configured user. To know the exact user reading secrets during startup, inspect the entrypoint/image and runtime; **do not assume `exec` always runs with the same effective user as every subprocess**.

Test API from the host:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

If `API_PORT` differs from 8080, check the actual port with `docker compose port api 8000`. Expected response when TCP to PostgreSQL succeeds:

~~~json
{
  "mode": "development",
  "database_tcp_reachable": true
}
~~~

Health response:

~~~json
{"status":"ok"}
~~~

These JSON payloads **contain no passwords**. API reporting healthy **does not prove PostgreSQL authentication or migrations succeeded**—those require appropriate SQL/client tests.

## 7. Failure Lab 1: Missing Config File at the Source

Perform this **on the lab project**, never on a stack holding real data. Once you have baseline results, stop the stack while **preserving the named volume**:

~~~bash
docker compose down
~~~

Temporarily rename `config/app.ini` to `config/app.ini.bak` using your file manager or shell. On POSIX shell:

~~~bash
mv ./config/app.ini ./config/app.ini.bak
~~~

Now run the source check:

~~~bash
test -f ./config/app.ini
~~~

The result is a **non-zero exit code** because the main file is missing. The preflight script from section 3 stops **before calling `up`**, reporting only the missing path. This avoids half-creating the stack.

If you skip preflight and run `docker compose up -d api`, depending on version/implementation, Compose or Engine may error while reading/mounting the config source. **Do not rely on identical error message wording across every Docker Compose/Engine version.**

Restore the file:

~~~bash
mv ./config/app.ini.bak ./config/app.ini
~~~

Then re-run preflight and `up` to verify configuration is restored. On Windows PowerShell, use `Rename-Item` or File Explorer on the matching paths. Never delete the original config file just to simulate an error: **renaming and restoring** is much safer.

### Source Errors Differ from In-Container Path Errors

If the source file exists yet `APP_CONFIG_FILE` inside the container points to the wrong path, host preflight can **PASS** while the app still fails. Inspect three values:

1. Which source file does `configs.api_settings.file` point to?
2. Which path does `services.api.configs.target` mount to?
3. Which path do `APP_CONFIG_FILE` and Python code actually open?

**All three paths must align in their roles**, even though their names may differ.

## 8. Failure Lab 2: Missing, Empty, or Unreadable Secrets

### 8.1. Missing Secret

In the lab project, stop the stack (`docker compose down`); temporarily rename the secret file without printing contents:

~~~bash
mv ./secrets/db_password.txt ./secrets/db_password.txt.bak
test -f ./secrets/db_password.txt
~~~

Preflight must report missing and abort. Restore with:

~~~bash
mv ./secrets/db_password.txt.bak ./secrets/db_password.txt
~~~

When a secret file is missing, some Compose versions detect it while loading the project/config, while others fail during service creation. In every case, a **fail-fast host check** gives clear messages and avoids depending on where the runtime detects it.

### 8.2. Empty Secret

A 0-byte file satisfies **existence**, yet is invalid as a DB password. Check with `test -s ./secrets/db_password.txt` or `(Get-Item ...).Length` in PowerShell. **Never print password contents to the terminal.**

If PostgreSQL initializes fresh data with an empty password, the official image normally refuses unsafe initialization without a valid password or explicit auth setting. Still, **never use PostgreSQL's startup failure as your first check**; empty files must be caught at preflight.

Caution: if `db_data` already holds an initialized database, replacing the password file with an empty file or another string may not trigger the same init error. That **does not mean the secret file is valid**, because initialization only runs on an empty data directory. Never delete named volumes to reproduce init errors if the data matters.

### 8.3. Unreadable Secret Due to Permissions

A file may be readable by the account running preflight yet unreadable by the container process. Possible causes:

- Host source file has permissions/ACLs incompatible with the container user.
- Rootless Docker Engine or user namespaces map UID/GID differently.
- File-backed secrets behave differently under bind mounts compared to orchestrator secret stores.
- File or parent directories lack traversal/read permissions; SELinux or host policies restrict access.
- Misconfiguration mounts the secret at a path differing from `POSTGRES_PASSWORD_FILE`.

Never fix this with `chmod 777` or switching every service to root. Inspect the source/mount, the reading process's UID/GID, parent directory permissions, platform policies, and least-privilege requirements. While diagnosing, **never copy or print secret contents**.

## 9. Failure Lab 3: Config Exists Yet Structure Is Invalid

Suppose `config/app.ini` has content, yet you edit it to:

~~~ini
[app]
mode = development

[database]
host = db
port = not-a-number
~~~

Preflight `test -f -r -s` will **PASS** because the file exists and is non-empty. Yet the Python API calls `int(port_text)` at startup; `database.port must be an integer` causes the process to exit with code `78`.

Unlike missing source mounts, this fault is caught by **application-layer validation**. Inspect:

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=50 api
~~~

If the container was previously running and a file-backed config was edited, whether the update takes effect depends on mount behavior and when the app reads the file. To reliably test startup after fixing the config in the lab, run `docker compose up -d --force-recreate api` (avoid running that carelessly on production data). Expected logs show `STARTUP CONFIG ERROR` and the field to fix, **without leaking secrets**.

Restore:

~~~ini
[app]
mode = development

[database]
host = db
port = 5432
~~~

Once the file is valid, run `up` again to recreate/start API properly. Note that the lab's Python app **reads config once at startup**; editing the host file while the process runs will not make it adopt new values automatically.

### Layered Validation Principles

| Layer | What It Can Validate | What It Cannot Validate |
| --- | --- | --- |
| Host preflight | Source file exists, regular file, readable by host user, non-empty | Actual in-container UID, application semantic correctness. |
| `docker compose config -q` | Compose structure and required variable interpolation; some source errors depending on implementation | Full content schemas or whether secrets are valid. |
| Runtime mount check | File exists at right container path and check user can read it | Whether values are valid for the app or backend. |
| Application startup validation | Sections/keys/ports/password formats per app logic | Whether external services are healthy or credentials are accepted by backends. |
| Health/integration tests | Endpoints respond, dependencies connect, business operations run | Every production scenario or future configuration changes. |

A reliable workflow combines all layers—**never substitute healthchecks for preflight**, or preflight for application self-validation.

## 10. Why Don't `depends_on` and Healthchecks Fix Missing Files?

`depends_on` orders startup; `service_healthy` makes Compose wait until a dependency is healthy. Yet it **does not create config/secret files** and does not fix permissions.

In the lab:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

means API only starts after PostgreSQL is judged healthy during startup. If `app.ini` is missing or invalid, API will still fail to start even when DB is healthy. If the DB secret is missing, DB may fail to start, leaving API with no healthy dependency to proceed.

**Healthchecks are not a secret-creation mechanism either.** The API healthcheck simply probes HTTP `/health`. If the app crashes before starting its HTTP server due to bad configuration, the healthcheck cannot "fix" the error; it merely makes the unhealthy state observable.

Troubleshooting sequence:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 api
docker compose port api 8000
~~~

If a container failed creation due to a mount error, `docker compose logs` may have no app logs for that service. Read the **error from `docker compose up`** and inspect source files/Engine instead of searching for logs inside a container that never started.

## 11. File-Backed Compose Configs/Secrets and Actual Ownership

Compose long syntax allows specifying `uid`, `gid`, and `mode` for configs/secrets. However, in **local Docker Compose with file sources** implemented via bind mounts, those owner/mode attributes may **not be enforced as expected**. Never rely purely on YAML to assert a non-root process can read a file.

Illustrative long syntax example:

~~~yaml
services:
  api:
    configs:
      - source: api_settings
        target: /etc/lab/app.ini
        mode: 0444
~~~

In local file-backed setups, verify actual mode/owner using `ls -ln` and `stat` inside the container. Differences between Linux Engine, Docker Desktop, rootless/userns, and other deployment platforms can affect readability. **Never drop host secret file permissions carelessly** just to get a lab step passing.

For production environments, design config/secret provisioning to fit the real runtime: vaults/secret managers, files provisioned via config management, host permissions, scheduled updates, and auditing. A Compose file containing `secrets:` does not prove those protections exist.

### Inspecting Mounts with Docker Engine

Get the actual container IDs:

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Then run:

~~~bash
docker container inspect <CONTAINER_ID>
~~~

Under `Mounts`, compare `Source`, `Destination`, `Type`, and `RW`. For local Compose file-backed configs/secrets, you may see mount source details tied to the host file; do not assume identical JSON representations across every Engine/Compose version.

**Never paste inspect output or sensitive logs into public issues.** Even if secret file contents are absent from inspect, environment values, mount paths, resource names, and other metadata may still be sensitive.

## 12. Secret Rotation and Config Updates: Avoiding State Mismatches

Suppose the stack is running with a DB password in `db_password.txt`. Later you edit the file or issue a new secret version. Never assume that:

- Running containers immediately re-read the source file.
- A file-backed bind mount reflects new content identically across all platforms and file-replacement methods.
- PostgreSQL changes an existing user's password just because `POSTGRES_PASSWORD_FILE` changed.
- `docker compose restart` re-provisions all configs/resources into the desired state.
- A secret version can be swapped instantaneously without updating dependent clients/services.

With PostgreSQL, `POSTGRES_PASSWORD_FILE` primarily participates in **initialization** on an empty data directory. Once a DB exists, rotating passwords requires official database admin commands, synchronizing client credentials, and coordinating cutover timing. Deleting volumes to force re-initialization is **dangerous** because it wipes data.

A safe change workflow should include:

1. Identify which secrets/configs the app uses at runtime and its actual reload mechanism.
2. Identify dependent components and transition/rollback plans.
3. Deliver new files securely, keeping required read permissions; never log values.
4. Validate files and applications in a test environment.
5. Recreate/redeploy or reload services properly per runtime; do not expect every mount type to hot-reload.
6. Verify business connectivity, healthchecks, audits, and persistent data after the change.

Even non-secret configs need versioning, validation, backups, and rollback capability when structure changes. For secrets, maintain a **rotation/revocation workflow** and restrict who holds read access.

## 13. Common Myths

**"Having `secrets:` at the bottom of YAML means every container gets the password."** False. A service must declare `secrets: - db_password`. Other services do not receive that file automatically.

**"I set `POSTGRES_PASSWORD_FILE`, so Docker will create the password file automatically."** False. The variable holds only a path; you must supply the source secret in the right location and mount it to the service.

**"`docker compose config -q` succeeded, which means the config file is semantically valid."** False. It validates the Compose model, not application schema validation.

**"A 0-byte file can still work as a secret because YAML has no error."** Wrong. Preflight should block empty files, and apps/entrypoints should reject invalid values.

**"If the config file isn't visible in the container, I need to open a port."** Unrelated. File mounts belong to storage/configs/secrets; `ports` controls network host publishing.

**"If a password is missing, set a default dev password in the Dockerfile."** Bad practice. That easily leaks weak credentials into images, CI logs, or other environments. On missing secrets, **fail closed** and supply credentials through controlled sources.

**"Run `cat /run/secrets/db_password` into logs to debug."** Never. Check file existence, readability, and non-emptiness via boolean or byte-size checks without disclosing contents.

**"Running the service as root fixes all config permission errors."** Not guaranteed. Root does not bypass all read-only mounts, SELinux policies, rootless mappings, or missing sources. Running as root also widens risk if the app is exploited.

**"`down --volumes` creates a fresh new DB password."** Dangerous. Named volumes store data you want to keep; password rotation must happen inside the database, without deleting data.

## 14. Troubleshooting Table by Symptom

| Symptom | Primary Possibility | Resolution Step |
| --- | --- | --- |
| `docker compose up` fails creating `api`, reporting missing config source | `./config/app.ini` missing or wrong path | `test -f`, check case and path relative to Compose file; supply right source. |
| `db` fails creation due to missing secret source | `./secrets/db_password.txt` missing | Preflight; provision secret securely before `up`. |
| `db` starts then exits due to empty password | Secret file is 0 bytes or invalid at init | Check `-s`, password generation policy, and logs without secrets. |
| `api` exits with code 78, logging `STARTUP CONFIG ERROR` | INI parse failure, missing section/key, or invalid port | Inspect **non-secret** config file, fix schema, recreate/start. |
| Host source file readable, API throws `PermissionError` | Non-root UID cannot read mount | `id`, `ls -ln`, `Mounts`, ACL/SELinux/userns. |
| Host file exists yet app reports file not found | `target` and `APP_CONFIG_FILE` mismatch | Align source → target → env path. |
| `db` healthy yet API unhealthy | API config/healthcheck error or cannot reach DB | `ps`, API logs, config path, `db` DNS, and port 5432. |
| `api` healthy yet real query reports auth failure | TCP reachability differs from password/SQL auth | Run real integration test with client; check credential rotation. |
| Updated config source yet app uses old values | App reads only at startup or mount update unseen | Check reload/recreate and runtime path; don't infer from host file. |
| Password changed in source yet DB accepts old password | PostgreSQL already had data; init env doesn't update passwords | Change password via SQL/admin workflow and sync secrets. |
| Only one service can read secret | Different `services.<name>.secrets` scope or permissions | Check per-service declarations and runtime users. |
| Many errors appear only after `up` despite valid config | Preflight didn't check sources/contents/runtime | Add file, schema, readability, and integration checks. |
| Works on Desktop yet fails on Linux server | File-sharing layer, UID/ACL/mount behavior differs | Verify on target Engine; standardize file/secret provisioning. |
| DB data "lost" after changing project name | Compose attached a different volume | Check volume names/labels before initializing or deleting. |

### Short Investigation Workflow

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 api
docker volume ls --filter "label=com.docker.compose.project=configs-secrets-lab"
~~~

If failure occurs **before the container is created**, inspect `docker compose up` error output, source files, and Docker context first. If the container was created yet the app exited, inspect app logs and mounts/runtime user first. If the container is healthy yet business operations fail, verify authentication, database schemas, and real connectivity.

## 15. Hands-On Exercises

**Exercise 1 — Trace Sources and Targets.** From the lab's `compose.yaml`, identify the host paths for the config/secret, the targets inside each container, and the environment variables holding paths. Why is `POSTGRES_PASSWORD_FILE` not equivalent to `POSTGRES_PASSWORD`?

**Exercise 2 — Preflight on Missing Config.** Temporarily rename `config/app.ini`, run the existence check, and then `docker compose config -q`. Note which step catches the error in your environment; why is an explicit file preflight before `up` still needed? Restore the file afterward.

**Exercise 3 — Empty Secret.** Without reading/printing password contents, check file size to verify whether a secret is empty. If testing the failure, use a fresh lab project with disposable data; explain why an already initialized PostgreSQL named volume can mask an empty-password init error.

**Exercise 4 — Invalid Structure.** Change `port=5432` to `port=invalid` in `config/app.ini`, then watch API startup and logs. Why does `test -s` pass while the program still exits with an error code? Write an additional semantic validation check before deployment.

**Exercise 5 — Missing Read Permission.** Suppose the host config file belongs to a different owner while the container runs as UID `10001`. Describe the inspection sequence using `id`, `ls -ldn`, `stat`, and `Mounts`; why shouldn't you use `chmod 777` or switch the app to root?

**Exercise 6 — Configs Are Not Secrets.** Classify: environment name, DB hostname, port, API token, DB password, certificate private key, and HTML template file. Place each into `configs`, `secrets`, `environment`, or volumes with explanations.

**Exercise 7 — Wrong Path.** Suppose `configs.api_settings.file` is right while `APP_CONFIG_FILE=/etc/lab/other.ini`. What does host preflight report? What does API report? How do you reconcile source/target/runtime paths?

**Exercise 8 — Network and Healthchecks.** Suppose DB is healthy yet API returns 503 because the config set `host=localhost`. Why doesn't `localhost` inside API reach the DB container? Which service hostname fixes it and how do you verify?

**Exercise 9 — Password Rotation.** You replace `db_password.txt` in a project with an existing PostgreSQL named volume. Explain why that cannot be treated as changing the SQL user's password, and propose a rotation sequence without data loss.

**Exercise 10 — CI Workflow.** Write the step order: fetch secrets from secret manager for runner, create non-sensitive config, check source existence/non-emptiness/readability, validate schema, run `docker compose config -q`, `up -d --build --wait`, check services/health, run integration tests, and clean up without accidentally deleting volumes.

**Exercise 11 — Verify Secret Grant Scope.** Add a `worker` service without `secrets` and check whether `/run/secrets/db_password` exists inside it. Predict the outcome and explain why sharing a project/network does not grant secret read access.

**Exercise 12 — Cross-Platform Failure.** A stack runs on Docker Desktop yet fails file-backed secret permissions on rootless Linux Engine. Which layers will you inspect before altering images or Compose YAML? List assumptions you must not carry over from a developer laptop.

**Passing criteria:** you clearly distinguish host sources from container targets for configs/secrets; write preflight checks blocking missing/empty files; use `docker compose config -q` appropriately; make apps validate content and fail fast; verify UID/GID, mounts, healthchecks, and networks; keep credentials out of logs; never reset volumes to fix secrets; and maintain reproducible multi-container stacks on supported environments.

## Key Takeaways

**Configs and secrets work reliably only when sources are fully provisioned, at the right paths, readable, and hold valid content before the application needs them.** Verify **source files** on the host/CI, **Compose structure** via `docker compose config -q`, **actual mounted files** inside containers, and **content schemas** at the application layer. Use secret files or secret managers instead of embedding passwords in Dockerfiles or YAML; never log sensitive values. `depends_on` and healthchecks coordinate and observe runtime readiness, yet never create missing files. For PostgreSQL and services using named volumes, never confuse editing a secret source with changing passwords stored inside the database; run controlled rotations and preserve data.
