# Distributing Environment-Specific Configurations and Secrets

## Objectives and Real-World Scenarios

In the **Multi-environment Management** chapter of the **DEVOPS_DOCKER_COMPOSE** module, the same multi-container application often needs to run across **development**, **test/CI**, **staging**, and **production**. Services can keep the same roles — API, database, cache, gateway, healthchecks, networks, volumes — yet **configuration values, access permissions, and secret data must differ by environment**.

For example:

- Development may run PostgreSQL or Redis inside Docker Compose, with sample data and loopback-only ports.
- Test/CI needs disposable, one-off data and credentials that can be torn down after the pipeline; it must never access the production database.
- Staging usually mirrors production-like topology, healthchecks, and deployment policies, yet **must not share production secrets and data**.
- Production requires secrets provisioned from a controlled secret management system with access control, rotation, backups, monitoring, and rollback procedures; not just a `.env` file sitting on a developer machine.

A dangerous anti-pattern is keeping variables for all environments inside a single `compose.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_ENV: production
      DATABASE_PASSWORD: "actual-production-password"  # DO NOT DO THIS
    ports:
      - "0.0.0.0:8000:8000"
~~~

If a developer reuses this file for debugging, the production password can leak through Git, terminals, container metadata, logs, or config inspection tools. Meanwhile, a public host port could be opened unintentionally.

This lesson focuses on one principle:

> **Keep the application model and image consistent, while distributing ordinary configuration and secrets per environment, only to the right services, with the right lifecycle and permissions.**

After this lesson, you can:

1. Distinguish **Compose interpolation variables**, **container environment variables**, **Compose configs**, and **Compose secrets**.
2. Choose `--env-file`, `environment`, `env_file`, `configs`, or `secrets` appropriately for each kind of data.
3. Avoid confusing `.env` with an encrypted secret vault, and avoid printing secrets via `docker compose config`.
4. Distribute dev/test/staging configurations using **the same `compose.yaml`**, explicitly swapping source files and environment values.
5. Isolate **project names, networks, named volumes, published ports, and credentials** across environments that may run concurrently.
6. Practice with a **Python API + Redis + inspector** stack, using ordinary config files and separate API token files per environment.
7. Verify that **dev tokens cannot authenticate against test**, and services without a secret grant cannot read the secret file.
8. Design a CI/CD workflow delivering secrets from a secret manager into runtime without writing them into repositories/artifacts.
9. Understand rotation, revocation, versioning, auditing, host permissions, and the security limits of local Docker Compose.
10. Diagnose errors caused by picking the wrong env file, wrong paths, overriding variable sources, or attaching the wrong secret.

**Scope:** Examples use Docker Compose V2 running **standalone/local** on Docker Engine. Local Compose file-backed secret rules **differ** from secrets in Docker Swarm or external platform secret managers. The lab uses only mock credentials and contains no real secrets.

## 1. Configuration and Secrets Must Not Share the Same Channel

First classify data by **impact if exposed**, rather than merely checking whether a name contains `CONFIG` or `SECRET`.

| Data category | Examples | Safe to commit to Git? | Recommended distribution |
| --- | --- | --- | --- |
| Ordinary configuration | `APP_ENV=dev`, internal ports, log level | Usually yes, after review | `--env-file` for interpolation, `environment`, or Compose `configs` |
| Environment config sensitive to topology | Internal hostnames, endpoint names, service discovery | Depends on internal policy | Private repo/config management, never print in public logs |
| Authentication secrets | DB passwords, API tokens, OAuth client secrets, private keys | **No** | Secret manager or per-service provisioned secret files |
| TLS certificates | Public certificates and private keys | Public certs may be shared; **private keys never** | Protected secrets/volumes, provisioning and rotation workflow |
| Business data | SQL records, file uploads, backups | **Never** store in Git as source config | Named volumes, DB/object storage, backups, dedicated permissions |
| Deployment selector variables | Project name, environment name, Compose files | May live in scripts/release metadata | CLI `-p`, `-f`, `--env-file`, CI variables |
| Mock test-only secrets | Randomly generated tokens / short-lived mock values | No need to commit even as demo tokens | Temporary files in an ignored folder, deleted after lab |

**A non-password value can still be sensitive.** For instance, internal admin hostnames, cloud account IDs, or backup paths can reveal architecture. Minimum rule: *any value that grants access or helps cross a security boundary must not be broadcast as public configuration*.

A pragmatic policy:

- **Source control:** stores the Compose model, **non-secret** config files, templates, variable name schemas, and instructions to provision secret sources.
- **Secret store:** holds actual secret **values**, scoped by environment and service/application.
- **Deployment job:** authorized to fetch only needed secrets, inject them at deploy time, and avoid logging/attaching values.
- **Container:** receives only the configs and secrets required by that specific service.
- **Audit/rotation:** governs who can read/change secrets, lifetimes, versions, and revocation schedules.

## 2. Four Mechanisms Commonly Confused

Docker Compose offers several configuration mechanisms. They serve **different purposes**, and the same variable name does not imply the same context.

| Mechanism | When read by Compose? | Where do values go? | Use for secrets? |
| --- | --- | --- | --- |
| Default `.env` or `docker compose --env-file FILE` | Compose CLI interpolates `${VAR}` and handles certain CLI vars | **Not automatically** passed into all containers | **Should not** store real secrets |
| `services.api.environment` | When creating the container | Container process environment | **Avoid** placing secrets directly |
| `services.api.env_file` | When creating the container | Container process environment from file | **Not** a secure secrets channel |
| `configs:` + service grant | When creating/mounting config | Config file inside container, usually read-only | **Unsuitable** for secrets |
| `secrets:` + service grant | When granting secret to container | File at `/run/secrets/<name>` or declared target | **Yes**, though local file-backed Compose has limits |

### 2.1. `--env-file` is a model interpolation source, not automatic container export

Example:

~~~dotenv
# env/dev.env — contains ONLY non-sensitive values
LAB_ENV=dev
LAB_HOST_PORT=18451
~~~

In Compose:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_ENV: ${LAB_ENV:?LAB_ENV is required}
    ports:
      - "127.0.0.1:${LAB_HOST_PORT:?LAB_HOST_PORT is required}:8000"
~~~

Run:

~~~bash
docker compose --env-file env/dev.env config --quiet
~~~

Compose uses `LAB_ENV` and `LAB_HOST_PORT` to construct the model. Inside the container, the app receives **`APP_ENV`** because the Compose file declares `environment:`, yet **does not automatically receive `LAB_HOST_PORT`** merely because it exists in `env/dev.env`.

**Precedence warning:** Variables from the **shell/CI environment running Compose** can override same-named values in `--env-file`. Thus `--env-file env/test.env` is not absolute if the runner already exported `LAB_ENV=prod`. Inspect the final model and sanitize conflicting environment variables.

### 2.2. `environment` and `env_file` construct the process environment

Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    env_file:
      - ./config/common.env
      - ./config/dev.env
    environment:
      LOG_LEVEL: debug
~~~

Key/value pairs from `env_file` are injected into the container with file-order override rules; `environment` takes higher precedence than `env_file` for duplicate keys per Compose rules.

However, **process environment is often observable** via Docker admin tools, process inspection, debug output, crash logs, or application config dumps. Do not move from `environment: PASSWORD: ...` to `env_file: .env.production` and assume the password is now secure.

### 2.3. `configs` are ordinary config files, not a secret vault

Example:

~~~yaml
services:
  api:
    configs:
      - source: app_banner
        target: /etc/banner.txt

configs:
  app_banner:
    file: ./environments/dev/banner.txt
~~~

Compose provisions the config file at `/etc/banner.txt`. This is convenient for apps that natively read configuration from files, such as Nginx configs, non-sensitive feature flags, or startup config templates.

**Never place private keys/DB passwords in Compose `configs`** just because the file is mounted read-only. Read-only protects against writes back, not against data being unencrypted or readable by processes receiving the file.

### 2.4. `secrets` supply secret files per service

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - api_token

  observer:
    image: python:3.12-alpine
    # No grant: observer DOES NOT receive api_token.

secrets:
  api_token:
    file: ./.private/dev/api_token
~~~

The secret file appears at `/run/secrets/api_token` **only in granted services** (by default same name). Declaring a secret at top-level **does not grant it to all services**.

**Important limitation of local Docker Compose:** With file-backed secrets, Compose typically mounts the file from the host into the container and **does not build a dedicated KMS/encrypted vault for you**. Privileged users on the host/Docker Engine can still access it. Options `uid`, `gid`, and `mode` have enforcement limits with local file sources; do not assume they behave like Swarm secrets. Verify **actual file mode/owner** and process UID.

## 3. Separating Configuration by Environment: Same Model, Different Value Sources

Picture two independent axes:

~~~mermaid
flowchart TD
    B["Same Compose model / same application"] --> D["Dev deployment"]
    B --> T["Test deployment"]
    B --> S["Staging deployment"]
    B --> P["Production deployment"]
    D --> DC["Dev config + dev secret<br/>dev project / dev data"]
    T --> TC["Test config + test secret<br/>test project / test data"]
    S --> SC["Staging config + staging secret<br/>staging project / staging data"]
    P --> PC["Prod config + prod secret<br/>prod project / prod data"]
~~~

Even if environments share a Docker host or pipeline:

- **Never share credentials** unless explicitly designed and approved.
- **Never share project names** that mix container/network/volume management.
- **Never share fixed host ports** when running concurrently on one Docker Engine.
- **Never share external volumes/databases** across dev/test/prod.
- **Never share secret source paths** just because the logical secret name is `api_token`.
- **Never pass production secrets into PR pipelines** or developer laptops.
- **Never assume `APP_ENV=production` enables security**; it is merely a value read by the app.

One Compose model can be re-deployed across dev/test/staging/prod, yet **secret paths, network exposure, access controls, and release workflows** must be chosen in an auditable way.

### 3.1. Project name is an operational boundary, not an absolute security wall

Run:

~~~bash
docker compose -p env-lab-dev  --env-file env/dev.env  up -d
docker compose -p env-lab-test --env-file env/test.env up -d
~~~

Normally Compose names networks like `env-lab-dev_default` and `env-lab-test_default`, with project-prefixed named volumes. However:

- A Docker Engine admin can still manage **both** projects.
- Services can accidentally use `external: true` or a fixed `volumes.name` to share data.
- Two projects can collide if both publish **the same host port**.
- Docker socket/host mounts/host networking can break boundaries learners assume project names enforce.

**Do not treat name-based project isolation as secure tenant separation.** In production, combine host/daemon permissions, runner identities, networks, and appropriate storage controls.

### 3.2. Same logical name does not mean same secret

We can declare for every environment:

~~~yaml
secrets:
  api_token:
    file: ${LAB_TOKEN_FILE:?LAB_TOKEN_FILE is required}
~~~

In dev, `LAB_TOKEN_FILE=./.private/dev/api_token`; in test, `LAB_TOKEN_FILE=./.private/test/api_token`. Inside each container, the application reads **`/run/secrets/api_token`**, while **the source values differ**.

Invariance of the application interface (`/run/secrets/api_token`) is a benefit: **no code changes are needed to detect the environment**. Protect the distribution system against attaching the wrong source file.

### 3.3. Images and configs have separate lifecycles

In production, normally **build/test one immutable image**, then promote that exact artifact (ideally digest-pinned) through staging and production. Do not rebuild different code just to change a DB host or environment label.

Deployment artifact example, **not the image used in the lab**:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Replace the digest with an actual verified value before deploying. Environment-specific config file/secret injection is a **separate distribution step** from building the image.

A sound workflow records: which image digest, which config version, which secret reference/version, which project, and which user or pipeline executed the change.

## 4. Transparent File Layout for Multiple Environments

An example layout:

~~~text
multi-env-config-lab/
├── compose.yaml
├── app.py
├── .gitignore
├── env/
│   ├── dev.env
│   ├── test.env
│   └── staging.env
├── environments/
│   ├── dev/
│   │   └── banner.txt
│   ├── test/
│   │   └── banner.txt
│   └── staging/
│       └── banner.txt
└── .private/                  # Not committed; created on lab/runner host
    ├── dev/
    │   └── api_token
    ├── test/
    │   └── api_token
    └── staging/
        └── api_token
~~~

Two groups with clear purposes:

- **`env/*.env` and `environments/*/banner.txt`**: contain **only non-sensitive configuration**, safe to store alongside source after review.
- **`.private/*/api_token`**: contain **secret values**, created or provisioned separately outside source control.

In this example, `env/*.env` stores **the path to the secret**, not the secret itself. Paths may still require protection under organizational policy, but should not be confused with the token value.

`.gitignore`:

~~~gitignore
.private/
.env.local
.env.production
backups/
*.pem
*.key
~~~

**Limitation of `.gitignore`:** It does not purge secrets already committed to Git history and does not encrypt host files. If a credential was ever pushed to a repository, **revoke/rotate immediately**, then clean history and access permissions per security procedures.

## 5. Lab: Two Isolated Environments From a Single `compose.yaml`

The lab uses:

- **`api`**: Python 3.12 standard library, reading a banner from Compose config and an API token from Compose secret; exposes `/healthz`, `/readyz`, `/meta`, `/protected`.
- **`cache`**: Redis 7, `PING` healthcheck, AOF, and named volume `redis_data` (one default volume per project).
- **`inspector`**: one-off service in the `audit` profile, granted **the banner config but no secret**, used to test permission scope.

We will run **dev** and **test** concurrently with:

| Environment | Compose project | Host HTTP on Docker host | Config source | Secret source |
| --- | --- | --- | --- | --- |
| dev | `env-lab-dev` | `127.0.0.1:18451` | `environments/dev/banner.txt` | `.private/dev/api_token` |
| test | `env-lab-test` | `127.0.0.1:18452` | `environments/test/banner.txt` | `.private/test/api_token` |
| simulated staging | `env-lab-staging` | `127.0.0.1:18453` | `environments/staging/banner.txt` | `.private/staging/api_token` |

**Staging here is only a simulated lab environment, not a real production environment.** Never use production tokens/DBs for cross-environment tests.

### 5.1. Lab prerequisites

- Docker Engine/Desktop running Linux containers; `docker compose version` works.
- Ability to pull `python:3.12-alpine`, `redis:7-alpine`.
- Host ports 18451, 18452, 18453 not occupied by other applications.
- Python 3 on the operator machine to generate random tokens and run the smoke test script. If Python is unavailable on the host, use another trusted token generator and file editor.
- Use a dedicated directory and newly generated mock tokens; **never** use real secrets or a production Docker context.

Some shell commands below are for Linux/macOS/WSL with `python3`. PowerShell uses different environment variable/path syntax; the YAML files and Python code remain identical in meaning.

### 5.2. Create non-secret configuration

Inside `multi-env-config-lab/`, create the following three files.

`env/dev.env`:

~~~dotenv
LAB_ENV=dev
LAB_PUBLIC_LABEL=development-sandbox
LAB_HOST_PORT=18451
LAB_BANNER_FILE=./environments/dev/banner.txt
LAB_TOKEN_FILE=./.private/dev/api_token
~~~

`env/test.env`:

~~~dotenv
LAB_ENV=test
LAB_PUBLIC_LABEL=integration-tests
LAB_HOST_PORT=18452
LAB_BANNER_FILE=./environments/test/banner.txt
LAB_TOKEN_FILE=./.private/test/api_token
~~~

`env/staging.env`:

~~~dotenv
LAB_ENV=staging
LAB_PUBLIC_LABEL=preproduction-sandbox
LAB_HOST_PORT=18453
LAB_BANNER_FILE=./environments/staging/banner.txt
LAB_TOKEN_FILE=./.private/staging/api_token
~~~

These are **interpolation variables**, not secret values. Names are prefixed with `LAB_` to reduce collision risk with existing shell variables, though this **does not eliminate overrides from the host environment**. Inspect the model before running `up`.

Three banner files:

`environments/dev/banner.txt`:

~~~text
HELLO_FROM_DEV_CONFIG
~~~

`environments/test/banner.txt`:

~~~text
HELLO_FROM_TEST_CONFIG
~~~

`environments/staging/banner.txt`:

~~~text
HELLO_FROM_STAGING_CONFIG
~~~

The banner is non-sensitive data, so the API displaying it via `/meta` is intentional. **Never put secrets inside the banner** and treat `/meta` as a secure channel.

### 5.3. Generate separate tokens for each environment

Create the directory and new tokens **without printing their values**:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

for environment in ("dev", "test", "staging"):
    path = Path(".private") / environment / "api_token"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise SystemExit(
            f"Refusing to overwrite existing {environment} token"
        )
    path.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
    path.chmod(0o600)
    print(f"Created private token for {environment}: [REDACTED]")
PY
~~~

Each file gets a different random token, never printed to the terminal. The script intentionally **does not overwrite existing files**, avoiding accidentally breaking an environment using an older token.

`chmod(0o600)` sets permissions on compatible POSIX systems; on Windows or other volumes/ACLs, **inspect actual filesystem permissions** rather than relying solely on the command.

In the lab, the Python image runs as its default user so file-backed secrets are readable under local mount permissions. Production should run the app as a non-root user and **design source file owner/permissions accordingly**, verified on the real runtime. Never change permissions to `0777` to work around access issues.

**Do not use the tokens above as production passwords.** They are mock secrets for testing authentication.

### 5.4. Write the API `app.py`

~~~python
import hmac
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_ENV = os.environ["APP_ENV"]
PUBLIC_LABEL = os.environ["PUBLIC_LABEL"]
BANNER = Path("/etc/banner.txt").read_text(
    encoding="utf-8"
).strip()
API_TOKEN = Path("/run/secrets/api_token").read_text(
    encoding="utf-8"
).strip()

if len(API_TOKEN) < 24:
    raise RuntimeError("API token was not provisioned correctly")


def redis_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = conn.recv(64)
        return reply.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not log Authorization headers, cookies, or request bodies.
        pass

    def send_text(self, status, text):
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            ready = redis_ready()
            self.send_text(
                200 if ready else 503,
                "ready\n" if ready else "cache-unavailable\n",
            )
            return

        if self.path == "/meta":
            # Only return configuration explicitly classified as non-secret.
            self.send_text(
                200,
                f"environment={APP_ENV}\n"
                f"label={PUBLIC_LABEL}\n"
                f"banner={BANNER}\n"
                "secret_loaded=yes\n",
            )
            return

        if self.path == "/protected":
            auth = self.headers.get("Authorization", "")
            supplied = auth[len("Bearer "):] if auth.startswith(
                "Bearer "
            ) else ""
            if hmac.compare_digest(supplied, API_TOKEN):
                self.send_text(200, "authorized\n")
            else:
                self.send_text(401, "unauthorized\n")
            return

        self.send_text(404, "not-found\n")


print("api started; token value is never logged", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Intentional notes:**

- `APP_ENV`, `PUBLIC_LABEL`, and `BANNER` are **public lab configuration**, safe to display.
- `API_TOKEN` is read from the **secret file**, kept in process memory, and **never** logged or returned in `/meta`.
- `hmac.compare_digest` avoids naive string comparisons, though **it does not turn the lab's plaintext HTTP into production API authentication**.
- `GET /healthz` only reports whether the API process is alive.
- `GET /readyz` tests connecting to Redis. Separating the two avoids turning a Redis outage into a signal that the Python process died.
- The code has no TLS, rate limiting, enterprise security auditing, token revocation list, or least-privilege database. Run only on **lab loopback**.

In the `/readyz` branch, the code calls `redis_ready()` **once** per request and reuses the result for both HTTP status and body. This prevents Redis changing state between two probes and producing mismatched status and response text. It remains a demo readiness check, not a complete production observability system.

### 5.5. Create the shared `compose.yaml` for all three environments

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
    environment:
      APP_ENV: ${LAB_ENV:?LAB_ENV is required}
      PUBLIC_LABEL: ${LAB_PUBLIC_LABEL:?LAB_PUBLIC_LABEL is required}
      PYTHONDONTWRITEBYTECODE: "1"
    configs:
      - source: banner
        target: /etc/banner.txt
    secrets:
      - api_token
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:${LAB_HOST_PORT:?LAB_HOST_PORT is required}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5

  inspector:
    image: python:3.12-alpine
    profiles: [audit]
    configs:
      - source: banner
        target: /etc/banner.txt
    command:
      - python
      - -c
      - |
        from pathlib import Path

        banner = Path("/etc/banner.txt")
        secret = Path("/run/secrets/api_token")

        assert banner.is_file()
        assert not secret.exists(), "inspector must not get API secret"
        print("banner=" + banner.read_text().strip())
        print("api_secret_present=no")

volumes:
  redis_data:

configs:
  banner:
    file: ${LAB_BANNER_FILE:?LAB_BANNER_FILE is required}

secrets:
  api_token:
    file: ${LAB_TOKEN_FILE:?LAB_TOKEN_FILE is required}
~~~

**Why no fixed `name:` in the Compose file?** The lab explicitly picks the project via `-p env-lab-dev` or `-p env-lab-test` so two deployments never share a project.

**Why no `container_name`?** Fixed container names collide across projects and block service scaling. Let Compose generate names per project/service.

**Why not publish Redis?** The API calls `cache:6379` via service DNS inside the project network. The host needs no Redis port. Databases/caches should not expose external ports by default.

**Why not put the token in `environment`?** Secret files are granted exclusively to `api`; `inspector` gets only the config. `docker inspect` can read environment metadata, so avoid `environment: API_TOKEN: ...`.

**Why use a Redis named volume?** To illustrate project-scoped persistent data. Redis uses AOF in the lab, so keys are not lost merely by replacing the container. This is still **not a backup**.

**Security note:** Running the default Python image as root in the lab simplifies reading file-backed secrets. In production apps, prefer non-root, `cap_drop`, `read_only`, secret permissions, and properly built/scanned images — and verify on the real runtime because local file-backed Compose secrets have ownership limits.

## 6. Hands-On: Inspecting the Model and Distributing Values

### Step 1: Validate all three environments **before `up`**

Run from **the root directory containing `compose.yaml`**:

~~~bash
docker compose version

docker compose -p env-lab-dev \
  --env-file env/dev.env \
  config --quiet

docker compose -p env-lab-test \
  --env-file env/test.env \
  config --quiet

docker compose -p env-lab-staging \
  --env-file env/staging.env \
  config --quiet
~~~

`config --quiet` checks syntax, interpolation, and model consistency. It **does not prove** the application will start, the secret file is readable inside the container, or Redis answers requests.

Inspect **only the non-secret config** in the lab environment:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env config
docker compose -p env-lab-test --env-file env/test.env config
~~~

Compare:

- `services.api.environment.APP_ENV` is `dev` or `test`.
- Dev port is 18451; test port is 18452.
- `configs.banner.file` points to each environment's banner file.
- `secrets.api_token.file` points to the corresponding **secret source path**.
- `api` is granted both `banner` and `api_token`.
- `inspector` is granted `banner`, **with no `secrets:`**.

**Use full `config` only in a lab with no interpolated secrets.** In real systems, `docker compose config` can print many environment variables, sensitive paths, or interpolated values to stdout. Avoid sending raw output to public CI logs. Use extra caution with `docker compose config --environment` because it prints the variables used for interpolation.

### Step 2: Distinguish two kinds of relative paths

In the lab:

~~~text
--env-file env/dev.env
LAB_BANNER_FILE=./environments/dev/banner.txt
LAB_TOKEN_FILE=./.private/dev/api_token
~~~

There are **two distinct resolution steps**:

1. `--env-file env/dev.env` is located by the CLI relative to the command's **current working directory** (in the example, the project root).
2. Path values interpolated into `configs.banner.file` and `secrets.api_token.file` inside the **Compose model** are resolved relative to the Compose file's base/project directory (for this single-file lab, the directory containing `compose.yaml`).

If you `cd` elsewhere, passing `env/dev.env` relative to cwd may fail. When using multiple `-f` files or `include`, source/config path resolution has additional rules. **Do not infer paths solely from where `env/dev.env` sits.**

When errors occur, run:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env config --quiet
docker compose -p env-lab-dev --env-file env/dev.env config
~~~

to confirm how paths resolved; **do not arbitrarily change files to production absolute paths** unless you know where the runner executes.

### Step 3: Run dev and test **concurrently**

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env up -d
docker compose -p env-lab-test --env-file env/test.env up -d
~~~

Inspect each project:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env ps --all
docker compose -p env-lab-test --env-file env/test.env ps --all
~~~

API/Redis containers are organized under distinct projects. Host ports differ, so there is no port collision.

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18451/healthz
curl -i http://127.0.0.1:18452/healthz

curl -i http://127.0.0.1:18451/readyz
curl -i http://127.0.0.1:18452/readyz
~~~

Expect HTTP 200 once Python API and Redis are healthy. If `readyz` returns 503, inspect Redis logs/health before blaming the secret file.

### Step 4: Inspect **non-sensitive** config over HTTP

~~~bash
curl http://127.0.0.1:18451/meta
curl http://127.0.0.1:18452/meta
~~~

Expected dev output:

~~~text
environment=dev
label=development-sandbox
banner=HELLO_FROM_DEV_CONFIG
secret_loaded=yes
~~~

Expected test output:

~~~text
environment=test
label=integration-tests
banner=HELLO_FROM_TEST_CONFIG
secret_loaded=yes
~~~

**No token value line.** Only `secret_loaded=yes` is returned to confirm the file was read successfully. Reading a token does not prove it belongs to the right environment — we test cross-environment auth next.

If dev shows the test banner or `APP_ENV=test`, stop and investigate `LAB_*` sources: the shell environment may be overriding `--env-file`, or source paths/Compose targets were misselected.

### Step 5: Test the protected endpoint

Without sending Authorization:

~~~bash
curl -i http://127.0.0.1:18451/protected
curl -i http://127.0.0.1:18452/protected
~~~

Both are expected to return **HTTP 401** with body `unauthorized`.

To test tokens **without printing values to the terminal or embedding them in command arguments**, run a Python script on the host in the lab directory:

~~~bash
python3 - <<'PY'
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def check(token_path, port):
    token = Path(token_path).read_text(encoding="utf-8").strip()
    request = Request(
        f"http://127.0.0.1:{port}/protected",
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urlopen(request, timeout=4) as response:
            return response.status
    except HTTPError as exc:
        return exc.code

cases = [
    ("dev -> dev", ".private/dev/api_token", 18451, 200),
    ("test -> test", ".private/test/api_token", 18452, 200),
    ("dev -> test", ".private/dev/api_token", 18452, 401),
    ("test -> dev", ".private/test/api_token", 18451, 401),
]

for label, token_path, port, expected in cases:
    actual = check(token_path, port)
    assert actual == expected, f"{label}: expected {expected}, got {actual}"
    print(f"{label}: HTTP {actual} [OK]")
PY
~~~

Output:

~~~text
dev -> dev: HTTP 200 [OK]
test -> test: HTTP 200 [OK]
dev -> test: HTTP 401 [OK]
test -> dev: HTTP 401 [OK]
~~~

Within the lab scope, this proves:

- Each API received **the token matching its project/environment**.
- The dev token **is rejected** by the test API.
- The test token **is rejected** by the dev API.
- Environment configs differ not just in names/labels, but **in actual secrets**.

**Never run this cross-check with production secrets/production endpoints.** This is only a lab using two mock tokens on loopback; in production, secure systems must verify permissions through approved procedures without sending secrets across environments.

### Step 6: Prove ungranted services do not get the secret file

Run the one-off `inspector` in dev:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env run --rm --no-deps inspector
~~~

Expected:

~~~text
banner=HELLO_FROM_DEV_CONFIG
api_secret_present=no
~~~

Repeat for test:

~~~bash
docker compose -p env-lab-test --env-file env/test.env run --rm --no-deps inspector
~~~

Expected:

~~~text
banner=HELLO_FROM_TEST_CONFIG
api_secret_present=no
~~~

`inspector` belongs to the `audit` profile, yet because it is **targeted directly**, `docker compose run inspector` runs without enabling the whole profile. `--no-deps` fits here because inspector needs only the banner file, not the API or Redis.

**Security scope of this test:** `inspector` does not receive `api_token` because it is not granted under `services.inspector.secrets`. That is a per-service mount boundary; **it does not prove** someone with Docker Engine/host admin rights cannot read the host source file.

### Step 7: Verify Redis volumes and networks are also project-isolated

Both projects have a cache with logical name `redis_data`, yet Docker Compose usually creates project-prefixed physical volume names.

~~~bash
docker volume ls --filter "label=com.docker.compose.project=env-lab-dev"
docker volume ls --filter "label=com.docker.compose.project=env-lab-test"
docker network ls --filter "label=com.docker.compose.project=env-lab-dev"
docker network ls --filter "label=com.docker.compose.project=env-lab-test"
~~~

Write to the dev cache:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env \
  exec cache redis-cli SET lesson:environment dev-only

docker compose -p env-lab-dev --env-file env/dev.env \
  exec cache redis-cli GET lesson:environment

docker compose -p env-lab-test --env-file env/test.env \
  exec cache redis-cli GET lesson:environment
~~~

Dev is expected to return `"dev-only"`; test returns **`(nil)`**, because test Redis is a **different instance and volume**.

This highlights another common environment bug: even when secrets are separated, if **databases/volumes** are shared, dev can still corrupt test or production data.

**Warning:** Redis separation in the lab relies on self-managed project-specific named volumes, **not** `external: true` or a fixed `volumes.name`. If switching to external volumes, re-verify ownership and isolation.

### Step 8: Recreating dev API must not touch test API

Record current state:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env ps --all
docker compose -p env-lab-test --env-file env/test.env ps --all
~~~

Recreate **only the dev API**:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env \
  up -d --no-deps --force-recreate api
~~~

Then:

~~~bash
curl http://127.0.0.1:18451/meta
curl http://127.0.0.1:18452/meta

docker compose -p env-lab-dev --env-file env/dev.env ps --all
docker compose -p env-lab-test --env-file env/test.env ps --all
~~~

Both APIs are expected to keep returning their own configurations; the dev API container ID may change, while the test API is untouched by dev Compose. Redis named volumes remain intact.

**Distinction:** `docker compose restart api` **does not apply model changes** such as environment, file mounts, or service definitions. When changing deployment config, run `up` so Compose evaluates appropriate recreates; in the lab we use `--force-recreate` to ensure the token is re-read on startup.

### Step 9: Practice token rotation **in test only**

The lab API reads the token **once at process startup**. Thus updating the secret source file alone does not guarantee the running process uses the new token.

Generate a new token for test without printing its value:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

path = Path(".private/test/api_token")
assert path.exists(), "test token file must exist"
path.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
path.chmod(0o600)
print("test token rotated: [REDACTED]")
PY
~~~

Recreate **test API** without recreating Redis:

~~~bash
docker compose -p env-lab-test --env-file env/test.env \
  up -d --no-deps --force-recreate api
~~~

Once the API is healthy, re-run the **test → test** check from step 5; using the new test file should return 200. The dev token must still return 401 against the test API.

**Key lesson:** Updating a secret file and reloading the process are **two separate actions**. With PostgreSQL/MySQL, changing a password file also **does not automatically rotate the password stored inside the database**; rotate credentials on the server, update clients, verify connections, and revoke old tokens/passwords per procedure.

If a service requires zero-downtime rotation, real implementations may need dual-key acceptance, versioned secrets, and a transition window. The simple lab accepts only **one token** at a time and does not demonstrate zero-downtime rotation.

### Step 10: Validate simulated staging without running it

With the simulated staging secret created in step 5.3:

~~~bash
docker compose -p env-lab-staging \
  --env-file env/staging.env \
  config --quiet

docker compose -p env-lab-staging \
  --env-file env/staging.env \
  config --services
~~~

You can intentionally **skip `up` for staging** in this lesson; the goal is confirming the model has valid config/secret sources before deploying that environment.

In production, model validation must run against **real target config sources** on a trusted runner; pulling production secrets down to a developer laptop just to pass `config --quiet` is **inappropriate**. Validate syntax using CI placeholders, then re-validate actual deployment on the trusted runner without exposing secrets.

### Step 11: Clean up projects within the right scope

Stop dev:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env down
~~~

Stop test:

~~~bash
docker compose -p env-lab-test --env-file env/test.env down
~~~

The `redis_data` named volumes are kept by default. If after verifying the right project/volume you **intentionally want to delete the lab cache data**:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env down --volumes
docker compose -p env-lab-test --env-file env/test.env down --volumes
~~~

`down --volumes` can delete persistent project data. **Never use it merely to switch environments or rotate secrets.**

Host files `.private/*/api_token` are **not automatically deleted by `down --volumes`**; credential sources must be cleaned up, revoked, or managed separately. Do not delete those files if another service uses them or retention/rotation policies are unclear.

## 7. Use `-f` Overrides for Structural Differences, Not Full Model Duplication

The lab intentionally **keeps one Compose file** because differences are limited to config values, file sources, and host ports. In real applications, staging/production sometimes need differences in:

- Published ports and TLS gateways.
- CPU/memory limits.
- Healthcheck timeouts/retries.
- Logging drivers and retention.
- Number of application replicas.
- Debug tooling/profiles.
- External databases/storage.
- Network topology and security policies.

When differences are **structural Compose changes** rather than just values, use override files.

Base example:

~~~yaml
# compose.yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_ENV: ${APP_ENV:?required}
~~~

Development override:

~~~yaml
# compose.dev.yaml
services:
  api:
    ports:
      - "127.0.0.1:18451:8000"
    environment:
      LOG_LEVEL: debug
~~~

Invoke in the right order:

~~~bash
docker compose -p example-dev \
  -f compose.yaml -f compose.dev.yaml \
  --env-file env/dev.env \
  config --quiet
~~~

**Do not copy this snippet into a standalone runnable stack**; `example/api:1.0` is a placeholder and `APP_ENV` requires proper setup. The goal is seeing how base + override are structured.

### What to verify when merging

1. **The `-f` order affects results**; later files can override/merge properties per Compose merge rules.
2. Relative paths with multiple `-f` files are usually resolved relative to **the base Compose file**, not automatically relative to each override's directory.
3. An override can accidentally add `privileged: true`, published ports, or secret grants; always inspect the final model.
4. `profiles` toggle services and are **not** a mechanism for separating per-environment secrets or data.
5. `include` has its own path semantics; avoid mixing `-f`, `include`, and interpolation unless the team has clear review conventions.
6. Never expect `docker compose restart` to apply override changes; run `up` with the exact file set.

**Recommendation:** When only endpoints, banners, feature flags, and secret source files differ, prefer one model + explicit parameters. When topology genuinely differs, use **small, reviewable** overrides rather than forking four huge Compose files that drift apart.

## 8. Rules for Granting Secrets per Service

A project may contain API, cache, database, worker, migration job, gateway, and monitoring services. **Do not let every service read every secret.**

~~~mermaid
flowchart TD
    V["Secret store / trusted provisioning"] --> X["ENV A api_token"]
    V --> Y["ENV A db_password"]
    X --> A["API A"]
    Y --> A
    Y --> D["Database A"]
    Z["Ordinary config"] --> A
    Z --> O["Inspector / observer"]
    A --> C["Cache A"]
    X -. "DO NOT grant" .-> O
    Y -. "DO NOT grant" .-> O
~~~

Example:

~~~yaml
services:
  api:
    secrets:
      - api_token
      - db_password

  db:
    secrets:
      - db_password

  inspector:
    # Not granted api_token or db_password.
    image: python:3.12-alpine

secrets:
  api_token:
    file: ${API_TOKEN_FILE:?required}
  db_password:
    file: ${DB_PASSWORD_FILE:?required}
~~~

**This is an access-grant diagram**, not a complete Compose file to run PostgreSQL. Database images need their own variables such as `POSTGRES_PASSWORD_FILE` if supported by the image; declaring `secrets:` alone does not make the database automatically find the file and change its password.

### `*_FILE` is an image convention, not Compose magic

Some official images support:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
~~~

The PostgreSQL entrypoint **supports** `POSTGRES_PASSWORD_FILE`. However, if a custom Python application **does not** support `APP_TOKEN_FILE`, Compose will not turn the file's contents into an `APP_TOKEN` variable. Application code itself must read the file (as in the lab's `app.py`) or a secure startup wrapper must be designed.

### Distinguishing local Compose secrets from Docker Swarm secrets

| Aspect | Local Docker Compose with file-backed secrets | Docker Swarm secrets |
| --- | --- | --- |
| Value source | Usually a file on the host/machine running Compose | Secret object managed by Swarm |
| Granting to services | Listed under `services.<service>.secrets` | Granted per service/task in Swarm |
| Protection at rest | **Does not encrypt your host file** | Swarm has its own management/encryption mechanism |
| UID/GID/mode permissions | Limited for local file bind mounts | Different semantics and enforcement depending on platform |
| Lifecycle/rotation | Must manage source files and recreate/reload apps | Has Swarm secret object/versioning workflow |
| Conclusion | Better than hardcoding in `environment`, yet **not a KMS** | Still does not replace vault/identity/backup policies |

Regardless of approach, **anyone with high privileges on the host/daemon** remains part of the threat model. Never expose the Docker socket to debug services or untrusted tools just because you use `secrets:`.

## 9. Distributing Configs and Secrets in CI/CD

A pipeline should separate **model checks**, **artifact building**, **secret retrieval**, **deployment**, and **verification**.

~~~mermaid
flowchart TD
    C["Commit code + non-secret config"] --> V["CI: lint/test Compose, unit/integration"]
    V --> B["Build immutable image, scan, sign/pin digest"]
    B --> A["Select target dev/test/staging/prod"]
    A --> I["Deploy runner identity<br/>least privilege, approval when required"]
    I --> S["Fetch target-specific secrets from vault/KMS"]
    S --> F["Provision temp secrets into protected runtime source"]
    F --> D["docker compose -p TARGET -f ... --env-file ... up -d"]
    D --> H["Health, readiness, integration smoke"]
    H --> R["Record release metadata, audit, clean temp source"]
~~~

### 9.1. Validating configs using mock secrets in PRs

A PR must not be authorized to read production secrets. Yet it can still validate:

~~~bash
docker compose -p ci-check \
  --env-file env/test.env \
  config --quiet
~~~

In CI, `LAB_TOKEN_FILE` should point to **a test-only secret source** created/provisioned on the runner. If the file is missing, the check fails as an actionable error — **never a reason to grant production secrets to a PR**.

You can generate a random token and test config file inside the job, run `config`, and then delete the temporary files. Real sources must be provisioned from the secret management system during the deploy stage under appropriate permissions.

### 9.2. Rules on identity and environment mapping

| Environment | Who/what has permission to read secrets? | Credential type | Approval required? |
| --- | --- | --- | --- |
| Developer laptop | Mock dev or dev-limited secrets only | Temporary tokens / local DB | Per internal policy |
| PR test runner | Isolated test credentials, short-lived | Ephemeral secrets | No prod access |
| Staging runner | Identity reading staging secret paths only | Staging secrets | May have QA gate |
| Production runner | Dedicated identity reading exact production secret paths only | Prod secrets, versioned | Usually requires change/approval control |

Exact policies depend on the organization, yet **never use a single runner/token with read access to all secrets just to make pipelines simpler**.

### 9.3. Safe deployment shells must handle temporary files carefully

**Procedural** example, not a complete script for production deployment:

~~~sh
#!/bin/sh
set -eu
umask 077

# Only trusted runners may access the secret store.
# fetch_secret_from_vault must be provided by your platform.
# Never echo secrets or enable set -x when handling secret sources.
secret_dir="$(mktemp -d)"
trap 'rm -rf "$secret_dir"' EXIT HUP INT TERM

# fetch_secret_from_vault "env/staging/api_token" > "$secret_dir/api_token"
# docker compose -p approved-staging --env-file env/staging.env ... up -d

echo "Use a trusted secrets integration, validate deployment and cleanup."
~~~

This is a **pseudo-workflow**; it does not fetch or push secrets itself. Do not paste it into production expecting commented functions to run. Real systems require:

- Explicit vault identity and permissions.
- No token logging, no `set -x`.
- Protected temporary files with container-readable ownership/permissions.
- No secrets stored in image build layers, Docker build arguments, or CI artifacts.
- Cleanup/revocation of temporary sources aligned with bind mount semantics and container lifecycles.
- Verification that secrets reached the right service and version.
- A rollback plan if the new version breaks authentication.

**Attention:** If a file-backed secret is bind-mounted from a temporary file and that file is deleted immediately while the container is running, behavior depends on the runtime/mount and how the app reads the file. Never design cleanup assuming "deleting the file on the host guarantees the container can no longer access it." Maintain a source retention policy for the deployment's lifetime or use a platform-managed secret integration.

### 9.4. Run production only with a verified model

Before deploying, verify:

~~~bash
docker compose -p approved-staging \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --quiet
~~~

This example assumes you **actually have `compose.staging.yaml`**. The lab has only `compose.yaml`, so do not run this command without that override.

In production, `config --quiet` alone is insufficient. Review any sensitive values config might expand, networks/ports, security options, mounts, healthchecks, image digests, resource limits, and secret source bindings. Every difference from staging must be justified.

## 10. Rotation and Revocation: More Than Editing One File

A token/password has a lifecycle:

~~~mermaid
flowchart LR
    I["Issue new token"] --> D["Distribute to right ENV/service"]
    D --> L["Reload/recreate related clients and servers"]
    L --> V["Verify auth + health + audit"]
    V --> R["Revoke old token"]
    R --> C["Clean temp sources / logs / permissions"]
~~~

Production procedures usually require addressing:

1. **Issue a new token** in the secret manager with environment/service/version metadata and expiration.
2. **Deliver the new token to the right service**; never reuse staging secrets in production.
3. **Update credentials in the actual auth/DB system** when rotating server-side passwords.
4. **Reload/recreate processes that read secrets at startup** and verify no client still uses the old token.
5. **Test** active connections, readiness, background jobs, and rollback paths.
6. **Revoke the old token** after confirming cutover.
7. **Audit** who changed what, which version, when, and which services were affected.
8. **Clean temporary sources** per host/volume policy; never paste values into chats/tickets.

In the lab, `api` checks only a single token, so after recreate **the old token stops working**. In real systems with multiple replicas and client versions, design overlap compatibility during transition windows or planned downtime.

### A common incident during database rotation

Scenario:

~~~text
Secret source: db_password changed
DB container: still using old cluster, DB role password unchanged
API container: reads new password and connects
=> Authentication failed
~~~

With the official PostgreSQL image, `POSTGRES_PASSWORD_FILE` is used during **new cluster initialization**; editing that file **does not change the role password inside an existing database**. Rotate the role credential via safe DB operations before or alongside updating clients.

**Never delete the PostgreSQL volume to "make the new secret take effect."** That causes data loss.

## 11. Configuration Versioning: A Change Must Never Be a Mystery

A multi-environment release should carry auditable metadata:

| Field | Non-sensitive example |
| --- | --- |
| `environment` | staging |
| `project` | approved-staging |
| `image digest` | sha256:`<verified>` |
| `compose revision` | Tested Git commit |
| `config revision` | Non-secret file commit/version |
| `secret reference` | **Permitted-to-log** vault path, version ID |
| `deployed_by` | Automation name or release identity |
| `deployed_at` | UTC timestamp |
| `health/readiness` | Healthcheck / smoke test results |
| `rollback` | Prior image/config version, secret compatibility plan |

**Never record secret values** in release metadata. In high-security organizations, even secret paths/version IDs require restricted read permissions.

Sound configuration management **promotes images**, **reviews non-secret config diffs**, **references secret versions**, and **verifies runtime state** independently. You do not copy production tokens into staging just to "make the two environments identical."

## 12. Subtle Bugs When Using Multiple Compose Environments

### 12.1. Shell environment overrides `--env-file`

You run:

~~~bash
docker compose --env-file env/test.env config --quiet
~~~

yet the shell exports `LAB_ENV=dev` or `LAB_TOKEN_FILE=./.private/dev/api_token`. Compose may use shell values with higher precedence than the file. Result: **test actually runs with dev config/secrets**.

**How to handle:** inspect shell sources in runners, use collision-resistant variable names, validate safe post-interpolation values, and build deploy wrappers that forbid conflicting targets/paths. Never judge solely by the `--env-file` filename.

### 12.2. Secret path points to another environment

Example:

~~~dotenv
# env/test.env — WRONG
LAB_ENV=test
LAB_TOKEN_FILE=./.private/dev/api_token
~~~

The model can be **completely syntactically valid** yet mount the wrong secret! `config --quiet` usually cannot know "dev tokens must not be used in test" is a business rule.

**How to handle:** verify source path mappings per target, run cross-environment auth tests with mock values (as in the lab), and enforce CI policies rejecting mismatched paths/identities.

### 12.3. Top-level secret exists, yet service has no grant

~~~yaml
secrets:
  api_token:
    file: ./path/to/token
~~~

This definition **is insufficient** if `services.api.secrets` omits `api_token`. The process will not see `/run/secrets/api_token`, even though the source file exists.

**How to handle:** verify per-service grants, `docker compose config`, and mounts inside containers; never copy tokens directly into images to bypass grant errors.

### 12.4. `*_FILE` is not supported by the image

~~~yaml
environment:
  APP_TOKEN_FILE: /run/secrets/api_token
~~~

If the application does not read `APP_TOKEN_FILE`, the token goes unused. `*_FILE` is a **per-image/per-app convention**, not Compose automatically reading files for arbitrary variables.

**How to handle:** check image/app docs, implement safe file-reading logic, and verify at runtime.

### 12.5. Secret file exists, yet non-root app cannot read it

With local file-backed secrets, host file permissions can cause `Permission denied` when the container user is non-root. `uid`, `gid`, and `mode` attributes do not always take effect as expected with file bind mounts.

**How to handle:** check actual UID/GID, source permissions, container `ls -l`/process errors; manage ownership/ACLs via approved mechanisms or suitable secret providers. Never enable `privileged` or `chmod 777` as a workaround.

### 12.6. Two projects share a host port or volume

Even though `-p env-lab-dev` and `-p env-lab-test` differ:

~~~yaml
ports:
  - "127.0.0.1:18451:8000"
~~~

if both models publish 18451, one project fails because the host port is already taken. If `volumes.name` is fixed or `external: true`, both projects can touch the same volume despite distinct project names.

**How to handle:** scope host ports/volume naming per target or use dedicated gateways; review paths and `external` flags before deployment.

### 12.7. Assuming Compose secrets are encrypted on the host

A block like:

~~~yaml
secrets:
  api_token:
    file: ./.private/dev/api_token
~~~

does not mean Docker Compose encrypted the host source file or integrated a KMS. You still need filesystem permissions, disk encryption where appropriate, runner identities, vaults, access logs, and rotation.

### 12.8. Posting `docker compose config` into CI logs

If `environment` holds an interpolated password, `config` can print its plaintext value. Even without secrets, output can expose secret paths, hostnames, or internal ports.

**How to handle:** use `config --quiet` as the default gate; when full model review is required, store it only in systems with proper permissions and redaction. Never post raw output to public pull requests.

### 12.9. Accidentally deploying production from a laptop via the wrong Docker context

`docker compose` sends commands to the **Docker Engine in the active context**. A laptop may have a remote production Engine selected. Using the wrong env file/project name can create or alter containers in an unintended place.

Check:

~~~bash
docker context show
docker compose ls --all
docker compose -p env-lab-dev --env-file env/dev.env config --quiet
~~~

**Never run `up`/`down`** until you confirm the exact Docker context, project, and authorization to operate.

## 13. Distinguishing Model, Provisioning, and Runtime Errors

| Symptom | Error layer | Inspection and resolution |
| --- | --- | --- |
| `LAB_TOKEN_FILE is required` | Interpolation | Missing variable in `--env-file`/shell; check target and key name |
| `config --quiet` fails because source file missing | Provisioning/path | Create proper config/secret file on authorized runner; never pull prod secrets into PRs |
| `config` succeeds yet API crashes on start | Runtime/file permissions | `logs api`, right mount target, owner/mode, non-empty token |
| `/meta` returns `environment=test` with dev banner | Config mapping | Check interpolated `LAB_BANNER_FILE`, source path, and shell overrides |
| `/meta` shows right env yet another env's token returns 200 | Secret mis-provisioned or duplicate token | Check mapping, rotate exposed token, cross-test with mock values |
| `/protected` returns 401 with right token | Token rotated without process reload, wrong file, or bad header | Compare versions/mappings, recreate/reload API in right project |
| Inspector sees `api_token` | Over-granted secret to service | Remove grant from `services.inspector.secrets`, review runtime and host permissions |
| `readyz` 503 while `healthz` 200 | Redis unavailable, API still alive | `ps cache`, Redis logs, healthcheck, network |
| Dev and test cannot run concurrently | Duplicate project name or host port | Use distinct `-p` and ports; never hardcode `container_name` |
| Test Redis contains dev keys | Shared project/volume or external resource | `volume inspect`, Compose model, project names, and storage policy |
| DB password changed in source yet DB auth fails | DB server password not actually rotated | DB admin rotates password safely, coordinate with clients |
| `docker compose restart` fails to update config | Restart does not recreate from model | `up -d` with exact files/env, consider `--force-recreate` in lab |
| Service reads unexpected secrets | Overbroad grants/mounts/Docker host permissions | Least privilege, separate services, restrict Docker socket |
| CI log contains password | Secret placed in `environment` or config/log dumped | Revoke/rotate secret, redact, and fix pipeline |
| `down -v` deletes test data | Named volume removed | Restore backup if available; scope cleanup per environment |
| Right `--env-file` selected yet model is wrong | Matching shell variable overrides env file | Clean runner environment and validate interpolated values |
| Staging calls production API | Misconfigured external URL/credentials | Review external endpoints, egress policy, credential scope, and smoke tests |
| Non-root container cannot read secret | Incompatible source file mode/UID on local bind mount | Set proper ACL/ownership, test at runtime; never enable `privileged` |
| `config --profiles` lists `audit` yet inspector isn't running | Profiles only declare optional services | Target `run inspector` or enable the proper profile |

### Diagnostic order that avoids leaking secrets

~~~bash
# 1. Select the right Docker Engine.
docker context show

# 2. Identify project and model WITHOUT printing secrets.
docker compose -p env-lab-test --env-file env/test.env config --quiet

# 3. Inspect containers, health, and controlled logs.
docker compose -p env-lab-test --env-file env/test.env ps --all
docker compose -p env-lab-test --env-file env/test.env logs --tail=30 api cache

# 4. Query endpoints that do not return secrets.
curl http://127.0.0.1:18452/meta
curl -i http://127.0.0.1:18452/protected

# 5. Verify secret file presence without printing its contents.
docker compose -p env-lab-test --env-file env/test.env \
  exec api python -c "from pathlib import Path; print(Path('/run/secrets/api_token').is_file())"
~~~

If `api` crashed, `exec` cannot run; inspect logs and status first. **Never run `cat /run/secrets/api_token` just to debug and accidentally paste the value into a ticket.**

## 14. Per-Environment Review Checklist

1. **Target identity:** dev/test/staging/prod and Docker context confirmed.
2. **Final model:** exact `-f`/include/profiles, image digest, and `--env-file`.
3. **Project isolation:** project name, host ports, networks, and named/external volumes do not unintentionally overlap.
4. **Configuration classification:** no real credentials in `.env`, `environment`, `env_file`, `configs`, or Git.
5. **Secret sources:** separated by environment/service, versioned, and properly owned.
6. **Service grants:** only services genuinely requiring a secret receive `services.<name>.secrets`.
7. **Interpolation variables:** use `${VAR:?}` for required values; no default production secrets.
8. **Shell/CI sources:** verify no colliding variables override `--env-file`.
9. **Paths:** current working directory, base Compose file, config/secret source paths, and remote Docker context.
10. **Runtime permissions:** file mode/UID/GID, especially for non-root apps with local bind-mounted secrets.
11. **No secret printing:** default to `config --quiet`; full output redacted and access-controlled.
12. **Intentional differences check:** banner sources, ports, DB endpoints, token references, and feature flags per environment.
13. **Never share prod secrets with dev/test:** CI PRs must have zero read access to prod.
14. **Network exposure:** API/database/cache expose no unnecessary host ports; gateway/TLS in production.
15. **Health and smoke tests:** verify liveness, readiness, dependencies, and actual permissions.
16. **Secret rotation:** plan exists to issue, deploy/reload, verify, revoke, and roll back.
17. **Database credentials:** updating a secret source does not automatically alter existing DB passwords.
18. **Storage lifecycle:** `down` differs from `down --volumes`; take backups before destructive operations.
19. **Artifacts:** promote tested images instead of rebuilding different code just for environment selection.
20. **Audit:** record deploy identity, image/config versions, and secret reference/version **without secret values**.
21. **Security review:** audit `privileged`, Docker socket, bind mounts, container permissions, and source images.
22. **Recovery path:** ability to roll back without losing data or replaying revoked credentials.

## 15. Knowledge Self-Check

**Question 1.** Does `docker compose --env-file env/dev.env` automatically pass every variable in that file into the API container?  
**Answer:** No. It provides a model interpolation source. To inject variables into containers, configure `environment` or `env_file` on the service.

**Question 2.** Why is `env_file: [.env.production]` not a secure secret vault?  
**Answer:** It turns values into process environment variables, which can leak via Docker metadata, debug/logs, and runtime administrative access.

**Question 3.** Should real passwords be put in `configs:` if mounted read-only?  
**Answer:** No. Config files hold ordinary data; read-only does not mean encrypted or unreadable.

**Question 4.** Does top-level `secrets: api_token` grant the secret to every service?  
**Answer:** No. Each service must be granted access under `services.<service>.secrets`.

**Question 5.** Why can dev and test APIs both read `/run/secrets/api_token` yet use different tokens?  
**Answer:** The logical secret name/target is identical, while `LAB_TOKEN_FILE` selects different source files per `--env-file` and project.

**Question 6.** If the test API mistakenly uses `.private/dev/api_token`, is `config --quiet` guaranteed to raise an error?  
**Answer:** No. The file may exist and the model is syntactically valid; this is a distribution/authorization error requiring policies and per-environment tests.

**Question 7.** The shell sets `LAB_ENV=dev` when invoking `--env-file env/test.env`. What is the risk?  
**Answer:** The shell value can override the env file; verify final interpolation and sanitize conflicting variables.

**Question 8.** Are `docker compose -p env-lab-dev` and `-p env-lab-test` enough to prevent sharing an external volume?  
**Answer:** No. External volumes or fixed `name:` fields can still be shared by both projects.

**Question 9.** Why does the lab use host ports 18451 and 18452?  
**Answer:** So both projects can run concurrently on the same Engine without contending for the same host IP/port/protocol.

**Question 10.** Does `/meta` returning `secret_loaded=yes` prove the token belongs to the right environment?  
**Answer:** No. It only confirms a file was read; verify mappings and test authentication with the proper token.

**Question 11.** What does the dev token → test endpoint check in the lab expect?  
**Answer:** HTTP 401, proving the dev token is rejected by test.

**Question 12.** Why should production tokens never be tested against staging or vice versa?  
**Answer:** Real credentials must never cross environment boundaries; use sandboxes and approved policies for verification.

**Question 13.** `inspector` is granted the banner config but not the API secret; what should it see?  
**Answer:** It reads `/etc/banner.txt`, yet has no `/run/secrets/api_token` inside its own container.

**Question 14.** Do local file-backed Docker Compose secrets automatically encrypt source files on the host?  
**Answer:** No. Host/file permissions, secret stores, encryption at rest where required, and Docker Engine access controls remain necessary.

**Question 15.** A non-root app cannot read a local secret file. Should you enable `privileged: true` to fix it?  
**Answer:** No. Inspect UID/GID, mounts, host permissions, secret sources, and design proper provisioning.

**Question 16.** Is `POSTGRES_PASSWORD_FILE` understood by Compose for all images, or supported by the PostgreSQL entrypoint?  
**Answer:** It is supported by the PostgreSQL image. Other applications must read files themselves or use their own mechanisms.

**Question 17.** What happens when rotating a DB password file without changing the role password inside an existing database?  
**Answer:** Clients use the new password and authentication fails; updating the file does not change the DB password automatically.

**Question 18.** Does `docker compose restart api` guarantee applying updated environment values in the Compose model?  
**Answer:** No. Restart keeps the existing container object/config; run `up` to recreate when configurations change.

**Question 19.** Why promote the exact same image digest from staging to production?  
**Answer:** Reduces code/build variables; environment differences remain in reviewed configs/secrets and deployment policies.

**Question 20.** Why can `docker compose config` expose sensitive information?  
**Answer:** It can print interpolated environments, secret source paths, hostnames, and metadata; default to `config --quiet` in CI and restrict full output.

**Question 21.** Does `docker compose down --volumes` delete `.private/dev/api_token` on the host?  
**Answer:** No under named-volume deletion rules. Host source files must be managed separately; the command can still delete project volume data.

**Question 22.** Should a PR runner read production secrets just to syntax-check Compose?  
**Answer:** No. Use mock/independent test secrets for PRs; production secrets belong only to trusted deploy runners under least privilege.

**Question 23.** When an environment cannot find a config file despite the right `--env-file` name, what could be the cause?  
**Answer:** Relative paths resolved against a different cwd/base Compose file, missing source file, or shell variable override.

**Question 24.** What should be recorded in release metadata instead of token values?  
**Answer:** Environment, image digest, config revision, permitted secret reference/version, deploy identity, timestamp, and test results.

**Question 25.** If dev and test share the service name `api`, does that make them one shared service?  
**Answer:** No. Distinct project names/networks and data sources create separate deployments; service names are logical within each project.

**Key Takeaway:** **One image/model, multiple configuration sets, and separately provisioned secrets.** `--env-file` handles interpolation, `environment`/`env_file` configure process environments, `configs` provide ordinary config files, and `secrets` grant secret files per service — yet local Compose does not replace a secret vault. Verify the model, grants, projects/volumes/ports, rotation, and live communication **per environment**, never relying solely on selected filenames.

## References

- Docker Docs — [Environment variables in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/): interpolation and container environment variables.
- Docker Docs — [Use an environment file](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, `--env-file`, interpolation sources and precedence.
- Docker Docs — [Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): `environment`, `env_file`, and override sources.
- Docker Docs — [Compose Specification: services environment/env_file](https://docs.docker.com/reference/compose-file/services/#environment): passing variables into containers.
- Docker Docs — [Use configs in Docker Compose](https://docs.docker.com/compose/how-tos/use-configs/): config objects and service grants.
- Docker Docs — [Compose configs reference](https://docs.docker.com/reference/compose-file/configs/): `configs.file`, targets, permissions/limitations.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): secret sources, per-service grants, `*_FILE`.
- Docker Docs — [Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/): top-level secrets and service consumption.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): interpolated models, validation, and JSON output.
- Docker Docs — [Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): merging/overrides and managing environment differences.
- Docker Docs — [Compose project name](https://docs.docker.com/compose/how-tos/project-name/): project separation and naming via `-p`.
- Docker Docs — [Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS and per-project networks.
- Docker Docs — [Compose volumes](https://docs.docker.com/compose/how-tos/volumes/): named volumes, external volumes, and data lifecycles.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): cleanup and `--volumes` risks.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): `POSTGRES_PASSWORD_FILE` and init variables applying only to fresh data directories.
