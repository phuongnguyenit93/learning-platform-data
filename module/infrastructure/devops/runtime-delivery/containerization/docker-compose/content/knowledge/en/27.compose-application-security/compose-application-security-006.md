# Managing Secrets Outside Source Code and Controlling File Read Permissions in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Compose Application Security  
> **Lesson:** Managing Secrets Outside Source Code and Controlling File Read Permissions

## Learning Objectives

After this lesson, you will be able to:

1. Identify secrets such as database passwords, API tokens, private keys, and certificates, and distinguish them from non-sensitive configuration.
2. Keep secrets **outside source code, images, Dockerfiles, committed Compose files, and build contexts**, rather than merely disguising a value with an environment variable name.
3. Declare `secrets` at the Compose project level and grant access per service via `services.<name>.secrets`; understand the default mount at `/run/secrets/<name>`.
4. Distinguish an environment variable holding a **secret value** from an environment variable holding only a **file path**, such as `POSTGRES_PASSWORD_FILE`.
5. Explain the impact of host directory/file permissions, container UID/GID, the Docker daemon, SELinux/ACLs, and local Docker Compose file-backed secret mechanics.
6. Understand the limitations of `uid`, `gid`, and `mode` when the secret source is a local file: never treat long syntax as a guarantee every runtime will change actual owner/mode.
7. Design an API + PostgreSQL stack with per-service secrets, networks, volumes, healthchecks, a non-root user, a read-only root filesystem, and smoke tests with/without tokens.
8. Verify who **has read access to a secret file** without printing the secret itself; distinguish file read access from authorization to call protected endpoints.
9. Build workflows for generating local secrets, provisioning temporary CI secrets, rotating/revoking, handling previously committed secrets, and cleaning up safely.
10. Know when dedicated secret managers, TLS, Docker daemon access control, and controls beyond Compose are needed.

## 1. Why Shouldn't Secrets Live Inside Source Code?

Consider an insecure Compose file:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: super-secret-password
~~~

Anyone reading the repository, build artifacts, or configuration can see the password. Container inspection commands can also reveal process environments. Once a value is committed, deleting it from the latest version **does not remove it from Git history or shared copies**.

The same problem happens when:

- Putting tokens in a `Dockerfile` via `ENV API_TOKEN=...` or uncontrolled `ARG`.
- Copying `.env`/`secrets/` into an image via `COPY . .`.
- Writing secrets into logs, tracebacks, shell history, command-line arguments, or test output.
- Placing secrets in a Compose override file and committing it.
- Storing secret files in synced directories or uploading them to public CI artifacts.
- Granting the same secret to every service "for convenience" when only one service needs it.

**Principle:** Secrets must be supplied **at runtime**, from a source with managed access and lifecycle, and **granted only to the services that need them**. Removing secrets from source code is step one; read permissions, distribution, rotation, and auditing complete the protection chain.

### A Safer Flow in the Lab

~~~mermaid
flowchart LR
    HOST["Private directory outside repo<br/>secret files"] -->|"Compose secret source"| API["api<br/>granted api_token"]
    HOST -->|"Compose secret source"| DB["db<br/>granted db_password"]
    UNTRUST["unauth-smoke<br/>no secret"] -->|"HTTP without token"| API
    AUTH["auth-smoke<br/>api_token only"] -->|"HTTP + token"| API
    SQL["db-smoke<br/>db_password only"] -->|"SQL auth"| DB
    DB --> DATA[("pg_data named volume")]
~~~

This flow separates **who holds the secret source on the host**, **which service receives the secret mount**, and **application-level authorization using the secret**.

## 2. Classification: Which Secrets Need Protection?

| Data | Secret? | Basic Handling |
| --- | --- | --- |
| `DB_HOST=db` | Usually no | Regular `environment` |
| `DB_PORT=5432` | Usually no | Regular `environment` |
| `LOG_LEVEL=info` | Usually no | Regular `environment` |
| `POSTGRES_PASSWORD` containing password value | **Yes** | Never hardcode in YAML; use file secret/secret manager |
| API bearer token | **Yes** | File mount, restrict services, authenticate in app |
| TLS private key | **Yes** | Secret store, restrict permissions, rotate, keep out of logs |
| Public certificate | Not necessarily secret | Can use `configs` or file mount |
| Client certificate and private key | Private key **yes** | Separate grants, mTLS authentication |
| DSN containing username/password | **Yes** | Never log or pass in build ARGs |
| Public salt / database name | Depends on design | Do not conflate every config value with a secret |

A secret also has a **usage scope**: DB password is for database access; API token is for HTTP auth; registry token is for image pulls. Never reuse the same value across all three roles.

### 2.1. Protection Objectives

Different goals require different controls:

1. **Confidentiality:** only authorized principals know the value.
2. **Integrity:** files are not tampered with outside approved workflows.
3. **Availability:** services can read valid secrets at startup/rotation.
4. **Auditability:** visibility into who provisioned, who can read via system controls, and when rotation occurred.
5. **Revocation:** ability to invalidate secrets upon expiration or compromise.

Simply running `chmod` on a file does not achieve all five goals. Conversely, using `secrets` in YAML while the host source file is readable by any local user is incomplete protection.

## 3. Moving Secrets Out of the Source Tree and Build Context

### 3.1. Recommended Structure

~~~text
workspace/
├── compose-security-lab/                # repository/project
│   ├── compose.yaml
│   ├── .gitignore
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── .dockerignore
│   │   └── app.py
│   └── docs-or-tests/
└── compose-security-private/            # outside source tree/repository
    ├── db_password.txt
    └── api_token.txt
~~~

With this layout:

- The Compose project and source code live in `compose-security-lab/`.
- Secret source files live **in a sibling directory outside the repository**.
- The API Dockerfile copies only required code; the build context holds no secrets.
- The Compose file references only **file paths**, never literal secret values.
- In CI, the private directory can be provisioned temporarily from a secret manager and removed per runner policy.

### 3.2. `.gitignore` Is Insufficient If a Secret Already Entered Git

Your project's `.gitignore` should still include:

~~~gitignore
.env
.env.*
secrets/
*.pem
*.key
__pycache__/
*.pyc
~~~

However, remember:

- `.gitignore` only prevents Git from tracking **untracked** files matching those patterns.
- If a secret was already committed, adding `.gitignore` **does not erase Git history**.
- Keeping secret files outside the repository from the start adds a layer against accidental commits.
- Avoid overly broad ignore patterns that hide useful `.env.example` templates; use explicit exceptions if needed.

Check whether files are already tracked by Git:

~~~bash
git ls-files
~~~

This illustrates checking your own repository; this lesson does not require reading other files in the module. If a committed secret is discovered, assume it may be compromised and **rotate/revoke it**, rather than merely deleting the line.

### 3.3. `.dockerignore` Protects the Build Context Within Its Scope

With `build.context: ./api`, `api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
secrets/
*.pem
*.key
__pycache__/
*.pyc
~~~

This reduces the risk of sending unintended files to the builder, yet **does not replace source-code hygiene**:

- Never put secrets in `Dockerfile ENV`.
- Never echo tokens in `RUN` assuming later layers erase them.
- Avoid `COPY . .` when the build context holds unnecessary files.
- Do not rely on `.dockerignore` when build scripts explicitly read secret files outside the build context.

When a **build** genuinely needs a token, use BuildKit build secrets and builder policies rather than misusing runtime `secrets` or token `ARG`s.

## 4. Secrets in Compose: Declaring Sources and Granting to Services

### 4.1. Two Declaration Levels

~~~yaml
services:
  db:
    image: postgres:17-alpine
    secrets:
      - db_password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ../compose-security-private/db_password.txt
~~~

**Project level:**

~~~yaml
secrets:
  db_password:
    file: ../compose-security-private/db_password.txt
~~~

Declares a source named `db_password` so Compose knows where the secret comes from.

**Service level:**

~~~yaml
services:
  db:
    secrets:
      - db_password
~~~

Authorizes **service `db`** to receive that secret mount. Services not listing the secret do not automatically receive it.

### 4.2. Default Mount

With standard short syntax, the secret appears **inside the service container** at:

~~~text
/run/secrets/db_password
~~~

An application reading the secret must read **file contents**, usually configured via an environment variable pointing to the path.

For instance, the PostgreSQL Docker Official Image supports:

~~~yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

`POSTGRES_PASSWORD_FILE` holds a **path**. The actual password stays in the secret file, not in the variable's value.

### 4.3. "Declaring a Top-Level Secret" Does Not Grant It to Every Service

~~~yaml
secrets:
  api_token:
    file: ../compose-security-private/api_token.txt
  db_password:
    file: ../compose-security-private/db_password.txt

services:
  api:
    secrets:
      - api_token

  db:
    secrets:
      - db_password

  probe:
    image: python:3.12-alpine
~~~

Here `probe` declares no `secrets`, so Compose **mounts neither secret into it**.

Never add:

~~~yaml
x-all-secrets: &all-secrets
  secrets:
    - api_token
    - db_password
~~~

across every service just to save a few YAML lines. That violates **least privilege** even if the source files remain outside the repository.

### 4.4. Secret Files Are Not an Automatic Secret Manager

Local Docker Compose file-backed secrets have limitations:

- Source files reside **on the host/runner**, not encrypted at rest automatically.
- The Docker daemon, Docker-privileged users, and sufficiently privileged processes inside granted containers can access them.
- Editing the source file **does not guarantee** running apps immediately reload the new value.
- Local Compose does not natively provide secret issuance, expiration, approvals, auditing, and rotation like a dedicated secret manager.
- Platforms and Compose implementations differ in mount mechanics, ownership, permissions, and lifecycle.

**Do not claim "using `secrets` means data is encrypted and hidden from machine admins."** It is a service file-distribution mechanism, not an absolute security vault.

## 5. Environment Variables: Sensitive Value vs. File Path Only

### 5.1. Risk Pattern

~~~yaml
services:
  api:
    environment:
      API_TOKEN: "demo-secret-value"
~~~

Even when interpolated:

~~~yaml
environment:
  API_TOKEN: "${API_TOKEN:?API_TOKEN required}"
~~~

the **interpolated value** still becomes a container environment variable, visible in metadata/runtime inspection or accidental logs.

Variable interpolation avoids hardcoding literals in the Compose file, yet **does not make environment variables a safe secret store**.

### 5.2. File Path Pattern

~~~yaml
services:
  api:
    environment:
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token
~~~

Only the non-sensitive path appears in `environment`; the app opens and reads the file when needed.

Even after reading the secret into RAM, the application must still:

- Never print the value to logs or exceptions.
- Never serialize it into HTTP responses, metrics, or debug endpoints.
- Avoid sharing it unnecessarily across unrelated threads/processes.
- Support reload or restart during rotation.
- Use constant-time comparison such as `hmac.compare_digest` for applicable secret tokens, alongside brute-force/rate-limiting controls.

### 5.3. `.env` and `env_file` Are Not Secret Managers

- `.env`/`--env-file` normally feed **Compose interpolation**.
- Service-level `env_file` injects variables into the **container environment**.
- Both files can be committed, backed up, printed, or read via process inspection.
- Starting a filename with a dot **does not protect its contents**.

Use `.env` for non-sensitive settings and configuration paths where appropriate; choose file-backed secrets or a secret manager for sensitive credentials.

## 6. Host Permissions: Directory Traversal Differs from File Mode

On Linux/POSIX, for a user to open:

~~~text
/home/developer/private/db_password.txt
~~~

that user needs **execute/traverse permission on parent directories** (`x` on directories per DAC) and **read permission on the target file** (`r`), unless overriding capabilities or special ACLs apply.

### 6.1. Common Modes

| Mode | On Files | Risk / Meaning |
| --- | --- | --- |
| `0600` | Owner read/write; none for group/others | Strong for files owned by the exact account reading them |
| `0640` | Owner read/write; group read | Useful for controlled group sharing |
| `0644` | Owner read/write; any user can read **if able to traverse the path** | Risky if exposed outside a private directory |
| `0400` | Owner read-only | Limits modification, though owner can still read |
| `0700` *(directory)* | Owner only can traverse/read/write directory | Prevents other local users from traversing via DAC |
| `0755` *(directory)* | Others can traverse and list if names known | Unsuitable for sensitive secret directories |
| `0777` | Full read/write/execute for all | **Never use** to "fix" `Permission denied` on secrets |

### 6.2. Lab Pattern for a Private Directory

In this lab, we use:

~~~text
compose-security-private/    mode 0700
  api_token.txt               mode 0644
  db_password.txt             mode 0644
~~~

This is an **intentional tradeoff for a local file-backed Compose lab**:

- On a POSIX host, other local accounts cannot traverse `compose-security-private/` when the directory restricts traversal to the owner.
- A `0644` file can be read by a non-root user inside the container once **directly bind-mounted**.
- However, **inside the container receiving the mount**, `0644` can let other UIDs inside that container read the secret. It is not the tightest file permission level.
- If the file is ever moved to a broadly traversable directory, `0644` becomes a risk.
- Do not copy this verbatim as production policy; measure actual runtime permissions and prefer UID/GID/group/ACL/secret-provider controls.

Why doesn't the lab default every file to `chmod 0600`? Local Docker Compose **file-backed secrets** normally use bind mounts. A non-root process inside the container may **fail to read a `0600` file if the host owner UID does not match**. Blindly forcing `0600` without runtime testing breaks app startup. Security must consider **both host and container**, not just a mode number.

### 6.3. Inspecting on Linux

~~~bash
stat -c '%a %u:%g %n' ../compose-security-private
stat -c '%a %u:%g %n' ../compose-security-private/api_token.txt
stat -c '%a %u:%g %n' ../compose-security-private/db_password.txt
~~~

Check the full directory chain if the tool is installed:

~~~bash
namei -l ../compose-security-private/api_token.txt
~~~

On macOS BSD, `stat` uses different flags, e.g.:

~~~bash
stat -f '%Sp %Su:%Sg %N' ../compose-security-private/api_token.txt
~~~

These commands **inspect metadata only** and never print secrets.

### 6.4. Windows and Docker Desktop

On Windows, source permissions are governed by **NTFS ACLs**, not merely Linux-style `chmod` in WSL/PowerShell.

Inspect ACL information with:

~~~powershell
icacls ..\compose-security-private
icacls ..\compose-security-private\api_token.txt
~~~

For Docker Desktop:

- Source paths are shared into the VM/container via Desktop's file-sharing mechanism.
- UID/GID mapping, file modes, bind mounts, and read access can differ from native Linux.
- A file readable from the Windows host is not guaranteed readable by a non-root Linux process across the mount.
- Never alter ACLs across your entire home profile or grant `Everyone:FullControl` to fix errors.
- Test **inside the actual container**, and adjust secret provisioning or ownership cleanly if needed.

## 7. UID/GID and Compose Secrets `uid`/`gid`/`mode`

### 7.1. Docker Enforces Permissions of the Actual Process

A container may declare:

~~~yaml
services:
  api:
    user: "10001:10001"
~~~

This runs the main process with numeric UID and GID 10001 per Engine support. If the secret mount is owned by another user with mode `0600`, the API may raise `PermissionError`.

Never run the entire API as root just to read a secret file without examining permission mechanisms. A root process inside a container gains broader mount and resource capabilities, even within container boundaries.

### 7.2. Long Syntax Looks Like Owner Configuration

~~~yaml
services:
  api:
    secrets:
      - source: api_token
        target: api_token
        # uid: "10001"
        # gid: "10001"
        # mode: 0400
~~~

The Compose Specification defines `uid`, `gid`, and `mode` attributes for container secret files. However, **local Docker Compose does not fully apply `uid`/`gid`/`mode` when the source is a host file**, because it implements file-backed secrets as bind mounts.

Therefore:

- A parser accepting `mode: 0400` **does not prove** the file inside the container actually has that mode.
- Never assume YAML owner/mode settings were applied at runtime.
- Check `id`, `ls -l`, and `stat`/`test -r` inside the container on your real platform.
- With secret managers, orchestrators, or other deployment platforms, support may vary; verify each runtime.

### 7.3. Hardening via Group or ACLs

On native Linux, when an image uses a known process UID/GID, you can evaluate:

- Assigning the host file to a managed group with group-read only (`0640`).
- Applying tightly scoped POSIX ACLs if the filesystem/driver supports them.
- Using a controlled runtime initialization step to provision the secret file with exact owner/mode before dropping to non-root, if truly needed and risk-reviewed.
- Moving to a proper secret provider rather than relying on host file modes.

**Illustrative command for a Linux admin after verifying actual UID/GID**:

~~~bash
# Only when GID 10001 is genuinely the intended authorized group:
sudo chown :10001 ../compose-security-private/api_token.txt
chmod 0640 ../compose-security-private/api_token.txt
~~~

`sudo chown` modifies host ownership; **do not run it blindly in a shared lab**. For database images, `postgres`'s UID/GID may **differ** from the API; never assign GID 10001 to a DB secret without checking the actual image.

### 7.4. Avoid Three Dangerous Shortcuts

Never run:

~~~bash
chmod -R 777 secrets
~~~

Never configure:

~~~yaml
services:
  api:
    privileged: true
~~~

Never mount the Docker socket just to read secrets:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

All three drastically expand privileges and violate least-privilege secret access.

## 8. Restricting Read Access per Service and per Process

Access control must answer two questions:

1. **Which service does Compose mount the secret into?** → `services.<name>.secrets`.
2. **Which process inside that container can read the file?** → owner/mode/ACL/user namespace, root/capabilities, and app logic.

Satisfying only the first question is insufficient if a container runs multiple processes or includes debug shells.

### 8.1. Grant Secrets Only Where Needed

~~~yaml
services:
  api:
    secrets:
      - api_token

  db:
    secrets:
      - db_password

  unauth-smoke:
    image: python:3.12-alpine
    # No secrets: ...
~~~

`unauth-smoke` receives no token file. If it can still hit `/private` without credentials, that indicates an **application authorization bug**, not a reason to give it the secret.

### 8.2. Never Grant the DB Secret to a Reverse Proxy

A proxy only needs HTTP connectivity to the API. Never add `db_password` to Nginx or a load balancer. Limiting secret scope reduces what a compromised proxy can steal.

### 8.3. Non-Root, Read-Only Filesystem, and Capabilities

For a simple API service:

~~~yaml
services:
  api:
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
~~~

These limit what an exploited process can do:

- Non-root restricts UID privileges inside the container.
- `read_only: true` makes the container's root filesystem read-only per runtime; it does not make mounted volumes/secrets unreadable.
- `cap_drop: [ALL]` drops default Linux capabilities.
- `no-new-privileges` blocks certain privilege-escalation paths via `exec`.

They do not guarantee immunity against every container escape and must be tested for app compatibility. An app needing temp writes may require a scoped `tmpfs` or volume; do not drop `read_only` before identifying what is being written.

### 8.4. Logging and Debugging Can Break Secret Isolation

If an app runs:

~~~python
print(open("/run/secrets/api_token").read())
~~~

the secret goes straight to stdout and `docker compose logs`. Mounting a secret into a container does not give developers license to log it while debugging.

When troubleshooting permissions, use:

~~~bash
id
ls -l /run/secrets
test -r /run/secrets/api_token && echo READ_OK || echo READ_DENIED
~~~

Never run `cat`, full `env`/`printenv`, `set -x` shell tracing, or memory dumps on secrets in environments holding real data.

## 9. Complete Lab: API Token and DB Password Outside the Repository

The lab includes five services:

| Service | Granted Secret | Networks | Role |
| --- | --- | --- | --- |
| `db` | `db_password` only | `data_net` | PostgreSQL with named volume and healthcheck |
| `api` | `api_token` only | `frontend` + `data_net` | Non-root HTTP API with `/healthz`, `/ready`, `/private` |
| `unauth-smoke` | **None** | `frontend` | Proves token file is not mounted; request returns 401 |
| `auth-smoke` | `api_token` only | `frontend` | Calls `/private` with valid token header |
| `db-smoke` | `db_password` only | `data_net` | Logs into PostgreSQL and runs SQL assertion |

This is a **local learning environment**, not production authentication design. The sample API token is a shared key demonstrating secret scoping; real apps require TLS, token issuance, expiration, rate limiting, auditing, and per-user/role identities.

### 9.1. Directory Structure

~~~text
workspace/
├── compose-security-lab/
│   ├── compose.yaml
│   ├── .gitignore
│   └── api/
│       ├── Dockerfile
│       ├── .dockerignore
│       └── app.py
└── compose-security-private/
    ├── api_token.txt
    └── db_password.txt
~~~

Files in `compose-security-private` stay **outside the project/repository**, provisioned by local tooling or a CI secret provider.

### 9.2. Creating Secret Source Files on Bash/Zsh

Start from your chosen `workspace` directory:

~~~bash
umask 077
mkdir -p compose-security-lab/api
mkdir -p compose-security-private
printf '%s' 'lab-api-token-not-for-production' > compose-security-private/api_token.txt
printf '%s' 'lab-db-password-not-for-production' > compose-security-private/db_password.txt

# Protect the host path; see section 6 on mode 0644.
chmod 0700 compose-security-private
chmod 0644 compose-security-private/api_token.txt
chmod 0644 compose-security-private/db_password.txt

cd compose-security-lab
~~~

**Why 0644 in the lab?** Because `api` runs as UID 10001 rather than the host owner UID; on some local Docker Compose file-bind mounts, `0600` is unreadable from inside the container. Host directory `0700` blocks other host accounts from traversing the path via DAC, while file mode `0644` lets the non-root process inside containers **explicitly granted the mount** read it.

This is a **lab choice**, not a universal standard. In production, use tighter ACLs, group ownership, or a secret manager, and verify on the target Engine.

### 9.3. PowerShell: Creating Directories and BOM-Free Files

From your chosen `workspace` directory:

~~~powershell
New-Item -ItemType Directory -Force compose-security-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-security-private | Out-Null

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "compose-security-private\api_token.txt"),
  "lab-api-token-not-for-production",
  (New-Object System.Text.UTF8Encoding($false))
)

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "compose-security-private\db_password.txt"),
  "lab-db-password-not-for-production",
  (New-Object System.Text.UTF8Encoding($false))
)

# Inspect and restrict host ACLs per Windows policy.
icacls compose-security-private
Set-Location compose-security-lab
~~~

On Windows, **the commands above only create files**; they do not enforce private ACLs automatically. Before handling real secrets, inspect/restrict NTFS ACLs to the appropriate accounts and services. Never grant `Everyone:FullControl`. Under WSL, pay attention to which filesystem hosts the directory (Linux distro vs. Windows-mounted path).

### 9.4. `api/Dockerfile` and `api/.dockerignore`

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
secrets/
*.key
*.pem
__pycache__/
*.pyc
~~~

The Dockerfile **contains no token literals** and copies nothing from `compose-security-private`. Whenever changing images or build contexts, re-verify that no secret file entered the new context.

### 9.5. `api/app.py`: Reading the Secret File Without Logging Its Value

~~~python
import hmac
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TOKEN_FILE = os.environ.get(
    "API_TOKEN_FILE",
    "/run/secrets/api_token",
)
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def read_token():
    text = Path(TOKEN_FILE).read_text(encoding="utf-8")
    token = text.rstrip("\r\n")
    if not token:
        raise RuntimeError("API token file is empty")
    return token


EXPECTED_TOKEN = read_token()


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_json(200, {"live": True})
            return

        if self.path == "/ready":
            ready = database_tcp_ready()
            self.send_json(
                200 if ready else 503,
                {"ready": ready, "dbTcpReachable": ready},
            )
            return

        if self.path == "/private":
            supplied = self.headers.get("X-API-Token", "")
            if not hmac.compare_digest(supplied, EXPECTED_TOKEN):
                self.send_json(401, {"error": "unauthorized"})
                return
            self.send_json(200, {"authorized": True})
            return

        self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    # Never log EXPECTED_TOKEN, request headers, or file contents.
    print("API initialized; token source file readable", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Key design points:

- Reads the token from a path **configured in environment**, rather than storing the token itself in environment.
- Keeps the value in RAM in `EXPECTED_TOKEN`. Python does not guarantee zeroing secrets from memory when the process exits.
- Uses `hmac.compare_digest` instead of plain string comparison; this does not replace token entropy, rate limiting, or proper authentication design.
- `/private` returns the auth status, **never echoing the token**.
- `/ready` probes TCP to PostgreSQL without running SQL auth/schema checks. `db-smoke` handles that separately.
- The API binds `0.0.0.0` inside the container so test clients on the same network can call it.

### 9.6. Full `compose.yaml`

~~~yaml
name: compose_security_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-security-api:dev
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    environment:
      API_TOKEN_FILE: /run/secrets/api_token
      DB_HOST: db
      DB_PORT: "5432"
    secrets:
      - api_token
    ports:
      - "127.0.0.1:8088:8000"
    networks:
      - frontend
      - data_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  unauth-smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    command:
      - python
      - -c
      - |
        import os
        import urllib.error
        import urllib.request

        assert not os.path.exists("/run/secrets/api_token"), \
            "Unexpected api_token mount in unauth-smoke"
        try:
            urllib.request.urlopen(
                "http://api:8000/private", timeout=5
            )
            raise AssertionError("Unauthenticated request was accepted")
        except urllib.error.HTTPError as exc:
            if exc.code != 401:
                raise
        print("PASS secret not mounted; HTTP 401")
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  auth-smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    user: "10001:10001"
    restart: "no"
    secrets:
      - api_token
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        from pathlib import Path

        token = Path(
            "/run/secrets/api_token"
        ).read_text(encoding="utf-8").rstrip("\r\n")
        assert token, "Empty token"
        req = urllib.request.Request(
            "http://api:8000/private",
            headers={"X-API-Token": token},
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            doc = json.loads(response.read().decode("utf-8"))
            assert response.status == 200
            assert doc == {"authorized": True}
        print("PASS authorized token request; value not printed")
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -h db -U app -d appdb -c 'SELECT current_database();')"
        test "$$result" = "appdb" || {
          echo "FAIL database SQL assertion" >&2
          exit 1
        }
        echo "PASS authenticated SQL query"
    secrets:
      - db_password
    networks:
      - data_net
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  data_net:
    internal: true

volumes:
  pg_data: {}

secrets:
  api_token:
    file: ../compose-security-private/api_token.txt
  db_password:
    file: ../compose-security-private/db_password.txt
~~~

### 9.7. Reading the Configuration by Secret Boundaries

| Service | Secret Reference | Path Read | What Must Not Be Inferred |
| --- | --- | --- | --- |
| `db` | `db_password` | `/run/secrets/db_password` | Does not mean an existing cluster's password updates automatically |
| `api` | `api_token` | `/run/secrets/api_token` | Does not mean anyone can call `/private` |
| `unauth-smoke` | None | No secret mount | Does not mean it cannot call public endpoints |
| `auth-smoke` | `api_token` | `/run/secrets/api_token` | Holds no DB privilege just from having the HTTP token |
| `db-smoke` | `db_password` | `/run/secrets/db_password` | Has no API token |

`api` has a TCP path to DB via `data_net` for readiness checks. It holds no DB password, so the lab executes no SQL queries from the API. In a real product where the API queries the DB, grant DB credentials **to the API** using a least-privilege role (not necessarily the PostgreSQL initialization superuser password) and adjust the threat model accordingly.

### 9.8. Pre-Run Checks

- Sibling files `../compose-security-private/...` must exist on the **machine hosting the Docker Engine / shared source path**, as supported by Compose.
- Files read via local bind-backed secrets must permit reading by the UIDs of `api`, `auth-smoke`, and `postgres`.
- Initial DB startup may take time for `initdb`.
- `api` publishes **only on host `127.0.0.1:8088`** for local testing; the database does not publish 5432.
- API and DB mount no sensitive source code; the API image contains no secrets.
- Profile `test` is inactive during a default `docker compose up -d`.

## 10. Running the Lab Without Exposing Secret Values

### 10.1. Validate the Compose Model

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

`config --quiet` checks Compose structure; it does not prove secret source files are readable at runtime or that container permissions match.

`docker compose config` normally shows secret file paths without inlining file-backed secret contents. In other setups, output can still contain **sensitive environment variables**. Never post full output to public CI logs.

### 10.2. Build API and Start Core Services

~~~bash
docker compose build api
docker compose up -d --wait --wait-timeout 90 db api
docker compose ps -a
~~~

If your Compose plugin lacks `--wait`, start with `up -d` and poll `ps`, health status, and readiness with a deadline.

Expected:

- `db` and `api` run and become healthy.
- Smoke services are not running since they belong to the `test` profile.
- PostgreSQL has named volume `pg_data` at the data directory appropriate for PostgreSQL 17.
- API has `read_only: true`, runs non-root, and reads the token file at startup.
- No host port 5432 is published; only the API publishes loopback 8088.

### 10.3. Call Endpoints Requiring No Token

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/healthz
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/healthz
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

If PostgreSQL is reachable, `/ready` returns HTTP 200 and readiness JSON. That is not yet proof that SQL auth succeeds.

### 10.4. Call `/private` Without Token: Must Be Denied

Bash/Zsh:

~~~bash
curl -i http://127.0.0.1:8088/private
~~~

PowerShell:

~~~powershell
try {
    Invoke-WebRequest http://127.0.0.1:8088/private
} catch {
    Write-Output "Expected unauthorized response: $($_.Exception.Message)"
}
~~~

Expected HTTP **401**:

~~~json
{"error": "unauthorized"}
~~~

If the endpoint returns 200 without a token, that is an **authentication logic bug** or a credential leaked elsewhere; using a Compose secret file cannot fix application logic bugs.

### 10.5. Run the Unprivileged Smoke Test Without Secret

~~~bash
docker compose --profile test run --rm --no-deps unauth-smoke
~~~

Expected:

~~~text
PASS secret not mounted; HTTP 401
~~~

This test checks two independent facts:

1. `/run/secrets/api_token` **does not exist** inside `unauth-smoke`.
2. The API rejects `/private` requests lacking the token.

`--no-deps` makes sense because core services were started and waited on earlier. Omit it if you expect Compose to start API/DB from scratch.

### 10.6. Run the Smoke Test with the Secret Token

~~~bash
docker compose --profile test run --rm --no-deps auth-smoke
~~~

Expected:

~~~text
PASS authorized token request; value not printed
~~~

`auth-smoke` receives **only `api_token`** to build the HTTP header, yet the test **never logs the token**. It only verifies the authorization response.

Avoid running `curl -H "X-API-Token: <value>"` with real values in shell history or CLI arguments in sensitive environments. For production clients, use proper secret handling and TLS; the container test demonstrates keeping the token off the terminal.

### 10.7. Run the DB Smoke Test with the Password File

~~~bash
docker compose --profile test run --rm --no-deps db-smoke
~~~

Expected:

~~~text
PASS authenticated SQL query
~~~

`db-smoke`:

- Reads the password file at `/run/secrets/db_password`.
- Never hardcodes or prints the password into Compose YAML.
- Connects to PostgreSQL via `db:5432` on `data_net`.
- Asserts `current_database() = appdb` and exits non-zero on failure.

This tests **authenticated connectivity**; `pg_isready` earlier was only a listener readiness probe.

### 10.8. Inspect Logs Without Printing Secrets

~~~bash
docker compose logs --timestamps --tail=80 db api
docker compose ps -a
~~~

The lab app intentionally logs neither token nor password. If a real app logs request headers, object representations holding tokens, or connection strings with passwords, fix the logging policy and rotate the exposed values.

## 11. Verifying Who Can Read Files at Runtime

### 11.1. Inspect Process Identity and Metadata

~~~bash
docker compose exec api id
docker compose exec api ls -ld /run/secrets
docker compose exec api ls -l /run/secrets/api_token
docker compose exec api sh -c 'test -r /run/secrets/api_token && echo READ_OK || echo READ_DENIED'
~~~

Expect `api` to run as UID 10001 and print `READ_OK`. This **never prints the token**.

Do not expect `uid/gid/mode` to look identical across every platform; compare real metadata against process privileges and your Docker Compose version.

### 11.2. API Must Not Mount the DB Password

~~~bash
docker compose exec api sh -c 'test ! -e /run/secrets/db_password && echo DB_SECRET_NOT_MOUNTED'
~~~

Returning `DB_SECRET_NOT_MOUNTED` proves **secret scoping** matches intent. If the file appears, check the Compose model and live mounts before concluding there was a leak.

### 11.3. DB Needs No API Token

You can inspect metadata on DB, while avoiding shell commands that could print passwords. Check **absence**:

~~~bash
docker compose exec db sh -c 'test ! -e /run/secrets/api_token && echo API_TOKEN_NOT_MOUNTED'
~~~

The DB service should have only `db_password`. In the PostgreSQL image, read permissions on `db_password` must match the UID used by its entrypoint/database.

### 11.4. Inspect Mounts Without Dumping Files

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Substitute the real IDs:

~~~bash
docker container inspect API_CONTAINER_ID --format '{{json .Mounts}}'
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

Inspect reveals source paths and mount metadata; **never post full output to public logs** if it exposes internal topology or sensitive paths.

### 11.5. Reading Contents Is a Separate Action

Any process with host/Docker daemon privileges or shell access inside a container may attempt to open secret files. The lab's aim is **verifying permissions**, not printing contents.

In real environments, a service being able to read a secret does not mean every developer with `docker compose exec` access to that container should read the value. Manage Docker daemon access, shell access, and audits under least privilege.

## 12. When the Lab Reports `Permission denied`: Pinpoint the Exact Layer

An error like:

~~~text
PermissionError: [Errno 13] Permission denied: '/run/secrets/api_token'
~~~

must never be fixed with `privileged: true` or `chmod -R 777`.

### Diagnostic Order

1. **Does the source file exist?** `../compose-security-private/api_token.txt` must be the right path.
2. **Is the Docker context right?** Local/remote/VM Docker Engines resolve source paths differently.
3. **Does the service list the secret?** Check `services.api.secrets`, not only top-level `secrets`.
4. **Did the container mount the right file?** `docker container inspect .Mounts`.
5. **What UID/GID does the process run as?** `docker compose exec api id`.
6. **What are the actual file mode and owner?** `ls -l /run/secrets/api_token`.
7. **Host directory/file ACLs?** POSIX DAC, SELinux labels, Windows NTFS ACLs, Docker Desktop sharing.
8. **Does the app read the right path?** `API_TOKEN_FILE` must match the mount target.
9. **Was the container recreated after config changes?** Changing secret mount lists/paths usually requires recreation.
10. **Is user namespace remapping or rootless Docker active?** UID mapping affects permissions between host and container.

### 12.1. Fixing by Root Cause

| Cause | Proper Fix |
| --- | --- |
| Wrong file path | Fix path, check `config` and existence; never create an empty file just to "pass" |
| Missing `services.api.secrets` | Grant the exact secret to the exact service and recreate |
| Non-root cannot read mode 0600 | Design proper ACLs, group/UID mapping, or secret provider |
| Windows file sharing denies access | Check Desktop sharing and NTFS ACLs without opening the whole system |
| SELinux denies file bind | Check audit/labels and supported mount options; avoid disabling SELinux globally |
| Empty file | Re-provision secret, fail fast, never fall back to a weak default |
| App confuses `API_TOKEN` and `API_TOKEN_FILE` | Fix app to read the file instead of putting values in env |
| DB password file has unwanted newline/BOM | Generate with proper encoding and no BOM; verify safely without printing passwords |
| Remote Docker Engine cannot see host file | Provision secrets on a path accessible to the Engine/runtime |
| Host permissions fixed yet runtime still stale | Check mount inode/lifecycle and recreate container if needed |

### 12.2. Why `0644` Is Used in the Lab, Yet Not Default for Production

It lets a non-root process read file-backed mounts cleanly in a learning setup. Yet inside the service container, **other processes** could also read it if the mode permits. In production, prefer:

- Single process/app per container.
- Fixed, managed UID/GID.
- Group ownership `0640` or exact ACLs where supported by the runtime.
- Secret managers or orchestrators offering finer mount ownership/mode control.
- Containers stripped of debug shells and broad `exec` access when unnecessary.
- Distinct secrets per service/tenant, rotated periodically and on demand.
- Combining Docker daemon access control, filesystem permissions, and network/application auth.

Never trade away confidentiality unthinkingly just to make startup "green."

## 13. Secret Leakage via Builds, Processes, Logs, and Artifacts

### 13.1. Dockerfiles and Image Layers

Anti-pattern to avoid:

~~~dockerfile
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN
RUN echo "$API_TOKEN" > /etc/myapp/token
~~~

During build, values can be saved into the image, config, layers, history, cache, or logs depending on build mechanics; deleting a file in a later layer **does not reliably purge data from earlier layers**.

If a build must fetch private dependencies, use managed BuildKit build secrets with narrow lifetime and avoid persisting values into layers or artifacts.

### 13.2. Command Lines and Shell History

Never run:

~~~bash
docker compose run api sh -c 'export TOKEN=real-secret; ...'
~~~

with real secrets if commands enter shell history, CI logs, or process argument lists. Prefer provisioning file secrets via runtime mechanisms and having scripts/apps read the file.

### 13.3. Logs and Diagnostic Output

Never log:

- Raw HTTP `Authorization`/`X-API-Token` headers.
- Database DSNs containing passwords.
- Full `os.environ` or `printenv` from production containers.
- Contents of `/run/secrets` via `cat` during debugging.
- Tracebacks containing configuration, HTTP request objects, or secret provider responses.

Safer logging looks like:

~~~text
secret api_token: mounted=true, readable=true, format=nonempty
database SQL auth: success/failure
API /private: status=401/200 (no token payload)
~~~

Do not treat short hashes/fingerprints of secrets as "non-sensitive logs" if tokens have low entropy; offline guessing remains possible. For auditing, use event IDs and metadata that leak nothing guessable.

### 13.4. CI Artifacts and Caches

- Never upload private directories or container snapshots holding secrets as artifacts.
- Never cache build workspaces holding temporary credentials without strict protection policies.
- Never upload full `docker inspect` or environment dumps containing sensitive values.
- Clean runner workspaces per policy, remembering that deleting local files **does not revoke secrets copied elsewhere**.
- Rotate/revoke immediately upon any leak indicator; cleanup does not replace revocation.

## 14. Rotation: Changing a File Does Not Update Every Running Service Immediately

In the lab API:

~~~python
EXPECTED_TOKEN = read_token()
~~~

The token is read **once at process startup**. Updating `api_token.txt` on the host leaves the running API holding the old value in RAM until reloaded, restarted, or recreated.

Furthermore, file-backed mounts can behave differently depending on whether the host file was **overwritten in place (same inode)** or **replaced atomically via rename**. Never assume updating a host file instantly updates the file inside containers on every platform.

### 14.1. Lab: Token Rotation Lifecycle

Controlled workflow in a demo environment:

1. Confirm you are targeting the right lab project and secret source.
2. Verify `auth-smoke` currently passes and `unauth-smoke` gets 401.
3. Generate a new demo token at the managed source.
4. Update the source file through a controlled mechanism.
5. **Recreate the API and test client** so mounts and processes reload the new source.
6. Re-run `auth-smoke` and `unauth-smoke`.
7. Check logs to confirm no token value was printed.

Example commands to reapply config after changing the source:

~~~bash
docker compose up -d --force-recreate api
docker compose up -d --wait --wait-timeout 90 api
docker compose --profile test run --rm --no-deps unauth-smoke
docker compose --profile test run --rm --no-deps auth-smoke
~~~

**Do not treat this procedure as zero-downtime rotation.** Once the new token takes effect, clients still presenting the old token receive 401. For seamless transitions, apps typically need dual-token overlap windows or formal token issuance/revocation policies.

### 14.2. PostgreSQL Passwords Differ from API Tokens

The Docker Official PostgreSQL Image uses `POSTGRES_PASSWORD_FILE` during **first-run cluster initialization**. For an existing named volume holding data:

- Changing the secret file does not automatically alter PostgreSQL role passwords.
- Recreating the DB container against the same volume does not re-run `initdb` or reset users/passwords.
- Updating client secrets before changing the DB role causes authentication failures.
- Updating the DB role before updating clients likewise locks clients out.

Database password rotation therefore needs a **database-specific workflow**: alter the role password with admin privileges, update consumers with an overlap window, and verify via SQL. Never put new passwords directly into SQL CLI arguments or CI logs.

### 14.3. What Does Proper Rotation Require?

| Phase | Required Actions |
| --- | --- |
| Preparation | Identify owner, scope, all consumers, TTL, rollback plan |
| Issuance | Secret manager creates/ingests new secret and protects source |
| Distribution | Provision only to authorized services/identities |
| Activation | Controlled reload/recreate/rollout, plus DB-specific changes if needed |
| Verification | Auth/API/SQL tests and metrics without leaking secrets |
| Revocation | Revoke/expire old value once all consumers have migrated |
| Audit | Log rotation event without logging secret values |

If a secret ever leaked into logs, repositories, or artifacts, **rotation/revocation is mandatory**, not merely changing file permissions.

## 15. Provisioning Secrets in CI/CD Without Committing Files

### 15.1. Runner Secret-Source Thinking

A CI pipeline should fetch secrets from a **CI secret provider/vault** and create temporary files in a private workspace or runner secret mount aligned with job permissions and lifecycle.

Never write:

~~~yaml
environment:
  POSTGRES_PASSWORD: "secret-hardcoded-for-ci"
~~~

in a committed Compose file, even if the runner destroys containers after testing.

### 15.2. Interpolate Paths, Never Put Values in YAML

A CI-friendly variant:

~~~yaml
secrets:
  api_token:
    file: "${SECRET_DIR:?set SECRET_DIR}/api_token.txt"
  db_password:
    file: "${SECRET_DIR:?set SECRET_DIR}/db_password.txt"
~~~

`SECRET_DIR` holds the **directory path** provisioned by the runner, not token/password values. Compose mounts the source files from that path.

Notes:

- `SECRET_DIR` must be interpolated via shell/`--env-file`.
- Files must exist before `up`/`run`.
- File permissions and readability from Docker Engine/Desktop/remote still need checking.
- Absolute paths and shell quoting differ across Linux/macOS/Windows; do not assume all runners share identical filesystem layouts.
- Never enable `set -x` or dump process environments when handling real secrets.

### 15.3. A Reasonable CI Sequence

~~~text
CI secret provider
      │
      ▼
Runner creates private directory/temp files with restricted permissions
      │
      ▼
docker compose config --quiet
      │
      ▼
docker compose up --wait --wait-timeout (core services)
      │
      ▼
Auth + SQL smoke tests from containers granted the right secrets
      │
      ▼
Collect redacted logs
      │
      ▼
Clean up dedicated Compose project, test containers/volumes, and temp files
      │
      ▼
Revoke temporary tokens if policy requires
~~~

Use a unique project name per CI job and avoid fixed host ports when runners share a Docker Engine. `--profile test` and `run --rm` ensure only required test clients run.

### 15.4. Never Share One Over-Privileged Secret Broadly

A CI credential with DB superuser or registry admin rights can cause severe damage if an untrusted test job runs or pulls unvetted images.

Recommendations:

- Issue per-job credentials with narrow scope and short TTL where supported.
- Separate read-only, migration-writer, and admin credentials.
- Never expose production secrets to PRs from untrusted sources.
- Enforce approvals, protected branches/environments, and runner permissions.
- Restrict Docker daemon access, especially when jobs can launch arbitrary containers.
- Never share production Docker sockets or volumes with untrusted test repositories.

### 15.5. Cleaning Up the Right Project and Data

~~~bash
docker compose down
~~~

By default, this preserves the PostgreSQL named volume. The command:

~~~bash
docker compose down -v
~~~

deletes project named volumes and DB data. Use it only for **ephemeral, job-owned CI projects** holding no data to keep; never copy it to dev machines or production.

Deleting secret files on a runner does not guarantee secrets vanished from disk snapshots, caches, or logs. For stricter guarantees, use ephemeral runners, secret managers, and verified storage/scrubbing policies.

## 16. When Secrets Are Committed, Logged, or Mis-Scoped

### 16.1. Secret Once Committed to Git

An incident response plan should include:

1. **Treat the secret as potentially compromised**, without waiting to prove someone read it.
2. Rotate/revoke the value in the credential issuer.
3. Remove the secret from the source tree, configs, and future artifacts.
4. Check Git tracking/history and forks/mirrors/caches per organizational policy.
5. If rewriting Git history, follow a coordinated procedure; history rewrites have wide impact and **never replace revoking the old secret**.
6. Review access permissions, audit logs, and credential scope.
7. Add pre-commit/CI secret scanning to prevent recurrence.

### 16.2. Secret Printed into Logs

- Stop/fix the sensitive logging path immediately.
- Revoke/rotate the credential.
- Restrict access to existing logs; apply retention/redaction per policy.
- Check monitoring, tracing, crash reports, support tickets, and CI artifacts where logs may have been copied.
- Never paste raw logs into external channels to "ask for debugging help."

### 16.3. Secret Mis-Granted to a Service

Suppose `unauth-smoke` accidentally gained:

~~~yaml
services:
  unauth-smoke:
    secrets:
      - api_token
~~~

This expands the set of processes able to read the token. Remediation:

1. Remove the unneeded secret from `services.unauth-smoke.secrets`.
2. Recreate the container so the mount is removed.
3. Verify the file is gone at runtime via `test ! -e`.
4. Assess whether the secret could have been read and rotate if needed.
5. Audit YAML anchors/`extends`/override files so no `secrets: [all]` pattern grants broad access.

### 16.4. Secret Reused for the Wrong Purpose

An HTTP authentication token should never be reused as a database password. Even if both are "unpredictable strings," their scopes, lifecycles, and audits differ.

Keep **application secrets**, **CI secrets**, **image registry credentials**, and **database role passwords** separate to shrink blast radius.

## 17. Security Limits of Compose to State Clearly

### 17.1. Docker Daemon Is a Major Privilege Boundary

Anyone controlling the Docker daemon can usually create containers/mounts, inspect containers, or reach host resources as allowed by the Engine. Granting Docker access often approaches granting sensitive host-level control.

**Never treat `secrets` as isolation against a Docker admin with full host privileges.**

### 17.2. Secret Mounts Do Not Automatically Encrypt HTTP/TCP Traffic

The lab's API token travels over internal/loopback HTTP. Docker networks do not automatically provide end-to-end TLS encryption between services.

For sensitive traffic or multi-host deployments, enforce TLS/mTLS or proper authenticated encryption, managing certificates, private keys, and rotation.

### 17.3. File-Backed Secrets Do Not Automatically Audit "File Reads"

Standard filesystem DAC provides no application-level audit trail for every secret read. Detailed auditing requires OS, secret manager, or application-level telemetry—while **never logging secret values**.

### 17.4. Named Volumes Are Not Free-Form Secret Dumps

In the lab, `pg_data` stores database state. Never write raw API tokens into the DB just because the volume is persistent unless business logic explicitly requires and protects them.

Database/volume backups can contain sensitive data of their own; enforce encryption, read controls, retention, and restore procedures. Named volumes provide persistence, not a backup or secret vault.

### 17.5. Profiles Are Not Access Control

~~~yaml
services:
  admin-tool:
    profiles: ["ops"]
~~~

Placing a service in profile `ops` **does not stop** someone with Docker/Compose access from invoking it directly. Profiles control workflow service selection, not RBAC.

### 17.6. Image Provenance and Supply Chain

A malicious image granted a secret can read and exfiltrate it across any available container network. Therefore control:

- Image sources, versions/digests, scanning, and security patches.
- Build contexts, dependencies, and startup scripts.
- Network egress policies aligned with your threat model.
- Service identities and least-privilege grants.
- Auditing of secret grants and deployment workflows.

Even a properly scoped secret mount into an **untrusted image** can still expose the secret.

## 18. Troubleshooting: Common Errors and Evidence to Collect

| Symptom | Possible Cause | Safe Remediation |
| --- | --- | --- |
| `no such file or directory` on secret source | Wrong relative path or unprovisioned file | Check `secrets.<name>.file` and host source path |
| API fails with Permission denied reading token | UID 10001 lacks access, mode/ACL/SELinux | `id`, `ls -l`, host ACL, inspect mounts; never `chmod 777` |
| DB fails init despite secret file existing | Owner/mode blocks `postgres` user, empty file, or encoding error | Check DB logs, metadata, non-printing access checks |
| Changing `uid/mode` in YAML leaves permissions unchanged | File-backed secret bind mount ignores full metadata override | Check runtime metadata, use group/ACL/appropriate provider |
| API reports empty token | 0-byte file or unexpected newline/formatting | Check file size/encoding metadata and re-provision |
| HTTP `/private` always 401 | Client missing token, stale token, wrong header | Compare lifecycle/mounts and test auth without logging token |
| HTTP `/private` returns 200 without token | Broken auth logic or leaked credential elsewhere | Audit app, tests, route auth; treat as security incident |
| `unauth-smoke` sees token file | Secret granted accidentally via override/anchor | `docker compose config`, remove mount and recreate |
| API reads token yet fails connecting to DB | API not granted DB secret or wrong network/role | Determine business need; grant smallest required scope |
| `POSTGRES_PASSWORD_FILE` updated yet login password unchanged | Cluster on volume was initialized previously | Perform DB-specific role password rotation/migration |
| Host secret file updated yet app uses old value | App caches in RAM, mount/entrypoint hasn't reloaded | Controlled reload/recreate and auth test |
| Secret outside repo invisible to CI | Different runner path, Engine context, or file sharing | Provision files on the right machine at the right time |
| `docker compose config` leaks credentials | Values still placed in `environment`/YAML | Move to file secrets; revoke exposed output |
| Built image contains token | `COPY`/`RUN`/`ARG` baked value into context/layers | Rotate, fix Dockerfile, use build secrets, clean/scan cache |
| `docker compose logs` contains token | App logs raw headers/config | Fix logging, rotate, handle log artifacts |
| Windows host ACLs fail mapping to container UID | Docker Desktop file sharing/NTFS mapping | Inspect real runtime; never grant Everyone full control |
| SELinux blocks file mount | Host labeling/policy | Check audit logs and supported mount labels; avoid disabling SELinux globally |
| Tests pass locally, fail in CI on permissions | Different UID/GID/filesystem/runner | Check ACLs/mounts in CI using metadata-only probes |
| Container over-privileged | Uses `privileged`/root/`docker.sock` to read secrets | Strip excess privileges and fix secret provisioning |
| `down -v` wipes DB | Deleted project named volume | Restore backup if available; fix cleanup policy |
| Staff view secrets via `docker exec` | Overbroad Docker daemon/`exec` permissions | Restrict Docker access, audit, and rotate if needed |

### 18.1. Non-Printing Diagnostic Sequence

~~~text
1. Verify exact Docker context and Compose project
                  │
                  ▼
2. docker compose config --quiet and review secret names/paths
                  │
                  ▼
3. Confirm host/runner source file exists with proper mode/ACL
                  │
                  ▼
4. Confirm target service has the secret in final merged model
                  │
                  ▼
5. Confirm container runtime has expected mount path
                  │
                  ▼
6. id + ls -l + test -r (NEVER cat)
                  │
                  ▼
7. Confirm app reads right *_FILE and parses format cleanly
                  │
                  ▼
8. Run HTTP/SQL assertion tests printing only pass/fail
                  │
                  ▼
9. Fix scope, permissions, or rotation based on root cause
~~~

During investigation, never send secret files, full `env` dumps, or sensitive host paths to unauthorized recipients.

## 19. Pre-Deployment Compose Secret Review Checklist

| Question | Acceptance Criteria |
| --- | --- |
| Are secrets still hardcoded in source/Dockerfile? | No |
| Do secret sources live outside repo/build context? | Yes, or in a proper secret manager |
| Were `.gitignore` and `.dockerignore` reviewed? | Yes; limitations of each understood |
| Did any secret ever appear in Git/history/logs? | If yes, rotated/revoked and remediated |
| Does top-level `secrets` declare only needed sources? | Yes |
| Does each service receive only the secrets it genuinely needs? | Yes, verified in `services.*.secrets` |
| Does `environment` hold only file paths where possible? | `*_FILE` instead of raw values |
| Do services run non-root when feasible? | Yes, UID/GID verified |
| Can the exact intended process read the secret? | Verified with `id`/`test -r`, without printing contents |
| Do host owner/mode/ACLs protect the source? | Yes, on the target platform |
| Are long-syntax `mode`/`uid`/`gid` enforced by runtime? | Verified live, never assumed from YAML |
| Are root filesystem writes restricted appropriately? | `read_only`, scoped tmpfs/volumes |
| Are capabilities/privileges minimal? | No arbitrary `privileged` or `docker.sock` |
| Are DB network/host ports restricted? | DB not published unless required |
| Does app auth test both 401 and 200? | Yes, without leaking tokens |
| Is DB auth verified via SQL tests? | Yes, not only `pg_isready` |
| Are healthchecks accurate and secret-free? | Yes |
| Do logs/tracing/metrics scrub sensitive data? | Yes |
| Does CI use a secret provider and runner ACLs? | Yes, never logging values |
| Is project and named volume ownership clear? | Yes, cleanup never deletes unintended data |
| Has rotation/revocation been rehearsed? | Yes, verifying consumers and DB-specific updates |
| Are Docker daemon and `exec` access controlled? | Yes |
| Do backups and retention cover sensitive data? | Yes |
| Is incident auditing/reporting ready if a secret leaks? | Yes |

This checklist supports `DEVOPS_DOCKER_COMPOSE` goals: running multi-service stacks with networks, volumes, environment variables, secrets, and healthchecks across dev/test/CI while strictly controlling secret read access.

## 20. Self-Check Questions and Practice Exercises

**Exercise 1 — Identifying secrets.** Classify `DB_HOST`, `POSTGRES_PASSWORD`, an API bearer token, a public certificate, and a private key. Why shouldn't all of them be treated identically?

**Exercise 2 — Repos and images.** Explain why adding `.gitignore` fails to clean a password already present in Git history. Why can `COPY . .` with a broad build context also leak secrets?

**Exercise 3 — Two-level Compose secrets.** Compare top-level `secrets.db_password.file` with `services.db.secrets`. If a service sits alongside a top-level secret without listing it, does the file appear inside that container?

**Exercise 4 — Environment vs. file paths.** Why does `POSTGRES_PASSWORD_FILE: /run/secrets/db_password` differ in exposure from `POSTGRES_PASSWORD: "raw-secret"`? Does it protect against someone holding Docker daemon access?

**Exercise 5 — Mount path.** With `secrets: [api_token]`, where does the file appear by default? How do you verify read access without running `cat`?

**Exercise 6 — Directory permissions.** On Linux, why is a `0644` file inside a `0700` directory protected from arbitrary local host users traversing the path? When bind-mounting that file directly into a container, what risks remain with `0644`?

**Exercise 7 — UID/GID.** An API runs as UID 10001 while the host secret file is `0600` owned by a different UID. Why might `Permission denied` occur? Propose a least-privilege fix.

**Exercise 8 — Long syntax.** Are `uid`, `gid`, and `mode` under `services.api.secrets` guaranteed to apply for local file-backed Compose secrets? How do you verify?

**Exercise 9 — Lab setup.** Create `compose-security-lab` and the sibling private folder. Start `db` and `api`, confirm both become healthy, and verify PostgreSQL has no host port.

**Exercise 10 — Without secret.** Run `unauth-smoke`. What two facts must it prove—missing mount and HTTP 401? Why is HTTP 401 alone insufficient to prove the secret file wasn't mounted?

**Exercise 11 — With secret.** Run `auth-smoke` and verify HTTP 200 plus `{"authorized":true}` without printing the token. Does this test service need the DB password?

**Exercise 12 — SQL auth.** Run `db-smoke` with the password file. Why doesn't a healthy `pg_isready` replace an authenticated `psql SELECT` check?

**Exercise 13 — Safe inspection.** Write commands to inspect UID, file mode, and readability inside the API container. Why avoid dumping full `docker inspect` or `printenv` into public CI logs?

**Exercise 14 — Non-root.** What risks do `user: "10001:10001"`, `read_only: true`, `cap_drop: [ALL]`, and `no-new-privileges:true` mitigate? Do they stop a Docker admin from reading secrets?

**Exercise 15 — API rotation.** If an app reads its token once at startup, does editing the host source file automatically update `EXPECTED_TOKEN`? Outline the steps to rotate, recreate/reload, test, and revoke the old token.

**Exercise 16 — PostgreSQL rotation.** Why does editing `db_password.txt` after PostgreSQL initializes a volume not change the role's password automatically? Present a plan coordinating providers and consumers.

**Exercise 17 — CI.** Describe a pipeline that provisions secret files from a runner vault, sets proper source paths, starts/waits on core services, runs auth/SQL tests, collects redacted logs, and cleans up its dedicated project.

**Exercise 18 — Committed secret.** A production credential was once committed and later deleted from the file. Why must it still be revoked/rotated? Where else must you inspect beyond the latest Git commit?

**Exercise 19 — Docker privileges.** Why can anyone with Docker daemon/`exec` access bypass "only the granted process reads the file" in many setups? Propose infrastructure-level access boundaries.

**Exercise 20 — Comparing mechanisms.** When are local file-backed Compose secrets enough for dev/CI, and when is a dedicated secret manager with identity-based grants, auditing, TTL, and rotation required?

**Exercise 21 — Troubleshooting `Permission denied`.** Order the diagnostic steps from secret source path → mount/service scope → UID/GID → host ACL/SELinux → Docker Desktop mapping → app reading `*_FILE`. Never use `chmod -R 777`.

**Exercise 22 — Least privilege.** A teammate wants a YAML anchor to inject both `api_token` and `db_password` into every service for reuse. Explain the blast radius and propose per-service secret mapping.

**Completion criteria:** You keep secrets **outside source code and build contexts**, declare per-service secret grants, explain actual host and container modes/UIDs/GIDs, pass both unauthenticated/authenticated HTTP tests and SQL auth checks without logging values, and maintain proper rotation/cleanup workflows.

## Conclusion

Managing secrets in Docker Compose requires far more than moving a password from `environment` to `secrets`. Responsible design starts by **keeping secrets out of repositories and images**, provisioning secret sources with proper host permissions, mounting files **only to the services that need them**, passing **`*_FILE` paths** to apps, and reading contents without logging values. Real read permissions still depend on UID/GID, ACLs, filesystems, Docker Desktop/Engine, and Compose's file-backed secret behavior—never assume YAML `uid`/`gid`/`mode` always apply. Secret mounts do not replace Docker daemon access controls, TLS, authentication, encryption at rest, auditing, or rotation. Across an API, PostgreSQL, networks, named volumes, healthchecks, and differently scoped test clients, you can verify via metadata-only probes and HTTP/SQL assertions that **only the intended processes receive the intended secrets**, keeping dev/CI stacks reproducible while containing damage if a credential is ever compromised.
