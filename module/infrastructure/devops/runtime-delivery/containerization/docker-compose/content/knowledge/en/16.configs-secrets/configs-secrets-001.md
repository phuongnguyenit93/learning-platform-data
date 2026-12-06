# Distinguishing Regular Configuration from Secret Data

## Objectives and Context

In the **Configs and secrets** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you use Docker Compose to operate multi-container applications with services, networks, volumes, environment variables, and healthchecks. Beyond images and network ports, every application also needs **configuration**: environment name, log level, Redis hostname, timeout durations, data formats, etc. Other values are **secrets**: database passwords, API tokens, private keys, or signing keys.

If you put everything into the same `.env` file and commit it to Git, you can accidentally leak credentials. If you mistake every configuration variable for a secret, reviewing, debugging, and reproducing the stack becomes unnecessarily difficult. Docker Compose provides the `environment`, `env_file`, `configs`, and `secrets` mechanisms; you need to understand what each mechanism is for and **what it does not guarantee on its own**.

After this lesson, you will be able to:

- Identify whether a value is **regular configuration** or **secret data** based on the harm caused if exposed.
- Explain the differences between container environment variables, Compose `configs`, and Compose `secrets`.
- Declare configuration files and secret sources from the host, grant access to the **right services**, and read them via mount paths.
- Understand the security boundaries of Docker Compose running on a single Docker Engine, distinguishing them from Docker Swarm secrets.
- Verify that a secret is **granted to the API but not to other services** without printing the secret value.
- Practice with a Python API + Redis + inspector stack using `configs`, `secrets`, `healthcheck`, and a named volume.
- Design safer workflows for reviewing, storing, rotating, and revoking secrets.

**Principle:** Classify data according to the **sensitivity of the value**, then use the appropriate configuration delivery mechanism. Naming a variable `PASSWORD` does not automatically protect the value; declaring a value via `secrets` also does not replace access governance and secret lifecycle management.

## 1. How Do Regular Configuration and Secrets Differ?

### 1.1. Regular Configuration: Information Controlling Behavior

Examples:

~~~dotenv
APP_ENV=development
LOG_LEVEL=debug
CACHE_HOST=cache
CACHE_PORT=6379
HTTP_TIMEOUT_SECONDS=5
FEATURE_REPORTING_ENABLED=false
~~~

These values determine how the application behaves. In many projects, they can be shared with the development team or stored in the repository. Modifying configuration can affect **availability** or **correctness**, but the values themselves are not necessarily credentials.

Not all regular configuration is harmless: internal hostnames, customer system names, feature flags for unreleased capabilities, or infrastructure paths can still be **internal information requiring restricted sharing**. Data classification must be based on organizational policy, not just syntax.

### 1.2. Secret Data: Exposure Can Grant Access or Cause Harm

Examples:

~~~text
DATABASE_PASSWORD
API_ACCESS_TOKEN
JWT_SIGNING_KEY
TLS_PRIVATE_KEY
CLOUD_SERVICE_CREDENTIALS
THIRD_PARTY_WEBHOOK_SECRET
~~~

If exposing a value could allow someone else to authenticate, forge signed data, make unauthorized API calls, or access resources, treat it as a **secret**. Secrets must be managed across issuance source, read permissions, storage, expiration, rotation, revocation, and auditability.

| Criterion | Regular Configuration | Secret Data |
| --- | --- | --- |
| Examples | `LOG_LEVEL=info`, `CACHE_HOST=cache` | Redis password, API token, private key |
| Impact of exposure | May expose architecture or internal details | Can be used to access, forge, or escalate privileges |
| Data source | Config files, environment variables, Compose `configs` | Secret manager, secure file, Compose `secrets`, or equivalent mechanism |
| Should it be committed to Git? | Possible, after reviewing for sensitive data | **Do not** commit real secret values |
| Can it be printed to logs? | Only if appropriate and free of sensitive internal info | **Do not** print values or expose them in error messages |
| Needs rotation? | Depends on configuration changes | Requires a rotation and revocation plan on expiration or compromise |
| Access permissions | Based on people/applications that need it | **Least privilege**, granted only to components that need the secret |

**Variables with the same name can still hold values belonging to different classes.** `API_TOKEN=lab-placeholder` is a dummy string safe to publish in a lesson; `API_TOKEN=<real-value>` is secret data that must follow security procedures.

## 2. Four Common Mechanisms in Compose

Consider a simple service:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_ENV: development
    env_file:
      - ./api.env
    configs:
      - app_settings
    secrets:
      - api_token

configs:
  app_settings:
    file: ./app.conf

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

Comparison table:

| Mechanism | How does Compose provide it to the container? | When to use? |
| --- | --- | --- |
| `environment:` | `KEY=VALUE` environment variables | Short, clearly named settings that do not require a file |
| `env_file:` | Reads `KEY=VALUE` file and sets environment variables | Multiple configuration variables for the same service |
| `configs:` | Configuration file granted to a service at a mount path | INI/YAML/JSON/properties files or file-based configuration data |
| `secrets:` | Secret file granted to a service at a mount path | Tokens, passwords, private keys that must be restricted to specific receiving services |

Key distinctions to make:

1. **`environment` and `env_file` are not secret stores.** Environment variable values can be viewed via container configuration metadata, environment inspection tools, process dumps, or logs if the program prints them.
2. **`configs` is suitable for data that does not require secret protection.** Config contents can be read by any sufficiently privileged process within a granted service; do not store real passwords in `configs` files just because you want a file mount.
3. **`secrets` expresses the intent to deliver secrets to the right services**, via a file mount rather than placing them directly in environment variables. However, the granted process itself can still read it; if the service is compromised, the secret can be exposed.
4. Regardless of the mechanism used, **the application must read and use** the right variable/path itself. Compose does not log into your database or configure your libraries automatically.

## 3. Compose `configs`: Configuration Data Granted per Service

### 3.1. Declaring a Config from a File

Example host file `app.conf`:

~~~dotenv
APP_TITLE=Demo Compose
CACHE_HOST=cache
CACHE_PORT=6379
~~~

`compose.yaml` file:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    configs:
      - source: app_settings
        target: /etc/demo-app.conf

configs:
  app_settings:
    file: ./app.conf
~~~

Compose declares the logical resource `app_settings` from `./app.conf`, then grants that resource to the `api` service at `/etc/demo-app.conf`.

Points to remember:

- The top-level `configs:` section **defines the source**. It does not mean every service receives the file.
- The `services.api.configs:` section **grants permission to use** the config to the `api` service.
- `target:` specifies the path inside the container. If target is omitted, Compose uses a default location based on the config name; using an explicit path makes application code easier to understand.
- Configs are normally mounted **read-only**; the application should not try to write back to that config file.
- The source file `./app.conf` must exist and have valid content in the format expected by the application.
- A single config can be granted to multiple services if they all need that information.

### 3.2. `configs` Does Not Make the Application Understand File Contents Automatically

If Nginx is granted `/etc/demo-app.conf` containing `APP_TITLE=Demo`, Nginx **does not change its web page automatically** just because the file exists. The application must read the file or be configured to point to it in a syntax the application supports.

Similarly, if you mount a YAML file at the wrong path, Compose may create the mount successfully while the application still runs with default values. Always check the **exact path and format**, not just whether the container is running.

### 3.3. About `uid`, `gid`, and `mode`

The Compose Specification includes long syntax for `configs` with `uid`, `gid`, and `mode`. However, in local Docker Compose deployments with a `file:` source, configs are often implemented using **bind mounts**; exact enforcement of `uid`, `gid`, and `mode` has limitations and is platform-dependent. Do not rely on those attributes as a security guarantee without testing on the actual Docker Engine.

If the application runs under a non-root user, you must verify whether the process **can read** the file at the target path. A properly declared config can still encounter permission errors at runtime.

## 4. Compose `secrets`: Delivering Secrets as Files to Services

### 4.1. Declaring a Secret from a Source File

Suppose the host has `.private/api_token.txt` containing a token (do not commit real values to Git):

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - api_token

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

When Compose grants the secret `api_token` to `api`, the default path inside a Linux container is:

~~~text
/run/secrets/api_token
~~~

The application reads this file when it needs to use the token. Python example:

~~~python
from pathlib import Path

token_path = Path("/run/secrets/api_token")
token = token_path.read_text(encoding="utf-8").strip()
if not token:
    raise RuntimeError("API token is missing or empty")

# Pass the token to the authentication library per the application's API;
# do not print(token), and do not embed it in exceptions or logs.
~~~

**Do not assume the `API_TOKEN` environment variable appears automatically in the container** just because `secrets:` was declared. Secret files and environment variables are two separate mechanisms.

### 4.2. Selective Secret Granting

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - api_token

  inspector:
    image: alpine:3.21
    command: ["sleep", "3600"]

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

`api` is granted the secret. `inspector` is **not** granted the secret because it is not declared under `services.inspector.secrets`.

~~~mermaid
flowchart TD
    S["Secret source on host<br/>.private/api_token.txt"] --> D["Compose top-level secrets<br/>api_token"]
    D --> A["api<br/>/run/secrets/api_token"]
    D -. "Not granted by default" .-> B["inspector<br/>no secret mount"]
    C["Config source<br/>app.conf"] --> E["Compose configs"]
    E --> A
    E --> B
~~~

**Important:** the fact that `inspector` does not receive the secret via Compose does not make the source file on the host completely secure. Someone with host/Docker Engine privileges, an improperly shared volume, or a vulnerability in a service can create another access path. You must evaluate all administrative permissions and mounts across the system.

### 4.3. Long Syntax for Secrets

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - source: api_token
        target: service_token

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

With `target` in this example, the application typically reads:

~~~text
/run/secrets/service_token
~~~

The name `api_token` is the **logical source name in Compose**; `service_token` is the destination filename. Other long-syntax options such as `uid`, `gid`, and `mode` are described by the Compose Specification, but standalone deployments with file sources can be constrained by how Docker uses bind mounts. Verify actual read permissions rather than assuming setting `mode: 0400` in YAML protects the secret on every platform.

## 5. Do Not Confuse Local Compose Secrets with Docker Swarm Secrets

Running `docker compose up` on a single Docker Engine and `docker stack deploy` in Docker Swarm are **two different operating contexts**.

| Aspect | Local Docker Compose with `file:` secret | Docker Swarm secret |
| --- | --- | --- |
| Secret source | Specified host file, potentially in plaintext | Secret created/managed by Swarm |
| How the service receives it | File mounted into container by Compose | Secret granted to Swarm task/service when permitted |
| Service restriction | Only services declaring the secret receive it via Compose | Access permissions per configured service/task |
| Encryption at rest | **Not automatically guaranteed by Compose** for host files | Swarm has mechanisms protecting secrets within its management store |
| Encryption in transit | Do not assume the same guarantees as Swarm | Swarm applies its own secret transport and management mechanisms |
| Host/admin privileges | Privileged users on the host/Engine remain a major threat | Swarm admin privileges and access policies still require protection |

In other words, **switching from `environment:` to `secrets:` in local Compose is generally an improvement in how secrets are delivered and how receiving services are scoped**, but it does not mean Compose has created an encrypted KMS store, automatic rotation, or per-user access management.

If your organization uses Vault, a cloud secret manager, or an internal secrets system, define how to **fetch secrets securely at runtime** without putting real values into Git, logs, CI artifacts, or unprotected host files. Do not assume every environment running Docker Compose supports external secret/config features identically.

## 6. Comparing Risks Between `environment` and Secret Mounts

Suppose an application needs a database password. The following example is **not the preferred choice for a real password**:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      DATABASE_PASSWORD: "${DATABASE_PASSWORD:?Set DATABASE_PASSWORD}"
~~~

The `DATABASE_PASSWORD` value can be interpolated into the Compose model and container configuration. Commands such as `docker compose config`, `docker inspect`, `printenv`, or application logs can expose the value if operators do not control output.

File-based secret form:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - db_password

secrets:
  db_password:
    file: ./.private/db_password.txt
~~~

In this form, the container can read `/run/secrets/db_password`, and the value does not need to be placed directly in `environment:`.

However, note three points:

1. If **the application only supports `DATABASE_PASSWORD`** and not reading from a file, Compose does not automatically convert a secret file into an environment variable. You need an image-supported mechanism such as `DATABASE_PASSWORD_FILE`, or an entrypoint that reads the file and launches the application safely.
2. **The secret content still resides in the source file** on the host when using `secrets.file`; if that file is committed to Git, backed up publicly, or given overly broad read permissions, Compose cannot undo the leak.
3. Anyone with Docker admin privileges, access to the container using the secret, or read access to the source file can still access it. Do not treat a secret mount as absolute security.

### The `*_FILE` Pattern When Supported by the Image

Some images support a configuration variable pointing to a secret file, such as the `SOME_PASSWORD_FILE` convention. When **the exact image/application documents** how it reads this variable, you can write:

~~~yaml
services:
  app:
    image: example/app:1.0
    environment:
      SOME_PASSWORD_FILE: /run/secrets/app_password
    secrets:
      - app_password

secrets:
  app_password:
    file: ./.private/app_password.txt
~~~

The image `example/app:1.0` is for illustration only, not a lab image. The name `SOME_PASSWORD_FILE` is **not a universal mandatory standard** across all applications; you must check the real image documentation.

## 7. Hands-On Lab: Shared Configs, Secret Granted Only to API

This lab deploys three services in the `configs-secrets-lab` project:

- **`api`** runs a Python HTTP server, reading a config file at `/etc/demo-app.conf` and a demo token from `/run/secrets/demo_token`. The API checks the token in the HTTP header using constant-time comparison without printing the value to logs.
- **`cache`** runs Redis with a healthcheck and a named volume `redis_data`. Redis does not receive the API secret.
- **`inspector`** runs Alpine to inspect the granted configuration file, but **is not granted the secret**.

**Prerequisites:** Docker Engine/Desktop and `docker compose` working, able to pull images, and TCP port `18150` on the host unused. Use only the **dummy token** provided by the lesson; never use real secrets.

### Step 1: Create the Directory and Two Source Files

Structure in a dedicated directory:

~~~text
configs-secrets-lab/
├── compose.yaml
├── app.conf
├── .private/
│   └── demo_token.txt
└── .gitignore
~~~

The contents of `app.conf` are **regular configuration**:

~~~dotenv
APP_TITLE=Demo Compose configs
CACHE_HOST=cache
CACHE_PORT=6379
~~~

The contents of `.private/demo_token.txt` are **dummy values only**, not used in any other environment:

~~~text
demo-only-token-123
~~~

Example `.gitignore`:

~~~gitignore
.private/
.env.local
.env.production
~~~

When using source control, **do not commit files containing real secrets**. `.gitignore` only prevents accidentally adding untracked files; it does not remove values committed earlier and does not replace organizational secrets management processes.

### Step 2: Create `compose.yaml`

~~~yaml
name: configs-secrets-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import hmac
        import socket
        from pathlib import Path
        from http.server import BaseHTTPRequestHandler, HTTPServer

        settings = {}
        for raw in Path("/etc/demo-app.conf").read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                settings[key] = value

        token = Path("/run/secrets/demo_token").read_text(
            encoding="utf-8"
        ).strip()
        if not token:
            raise RuntimeError("demo_token is missing or empty")

        class Handler(BaseHTTPRequestHandler):
            def respond(self, status, message):
                payload = message.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                if self.path == "/healthz":
                    self.respond(200, "ok\n")
                    return

                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied, "Bearer " + token):
                    self.respond(401, "unauthorized\n")
                    return

                try:
                    host = settings["CACHE_HOST"]
                    port = int(settings["CACHE_PORT"])
                    with socket.create_connection((host, port), 3) as conn:
                        conn.sendall(b"PING\r\n")
                        redis_reply = conn.recv(64).decode("utf-8").strip()
                except (OSError, ValueError, KeyError):
                    self.respond(503, "cache-unavailable\n")
                    return

                message = (
                    f"title={settings['APP_TITLE']}\n"
                    f"redis={redis_reply}\n"
                )
                self.respond(200, message)

        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18150:8000"
    configs:
      - source: app_settings
        target: /etc/demo-app.conf
    secrets:
      - demo_token
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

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

  inspector:
    image: alpine:3.21
    command: ["sleep", "3600"]
    configs:
      - source: app_settings
        target: /etc/demo-app.conf

configs:
  app_settings:
    file: ./app.conf

secrets:
  demo_token:
    file: ./.private/demo_token.txt

volumes:
  redis_data:
~~~

**Grant scope explanation:**

| Service | Receives `app_settings` config? | Receives `demo_token` secret? | Purpose |
| --- | --- | --- | --- |
| `api` | Yes, at `/etc/demo-app.conf` | **Yes**, at `/run/secrets/demo_token` | Reads configuration and authenticates requests |
| `cache` | No | **No** | Stores Redis data; does not need API token |
| `inspector` | **Yes**, at `/etc/demo-app.conf` | **No** | Verifies per-service config distribution |

**Note:** Although all three services join the default network, sharing a network **does not grant access to another service's secret files**. These are two separate boundaries: the network determines communication paths, while a service's `secrets:` determines which secret mounts Compose provides to that container.

### Step 3: Validate Configuration Before Startup

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

Verify:

- `configs.app_settings.file` points to the right `app.conf` file.
- `secrets.demo_token.file` points to the file inside `.private`.
- `api` and `inspector` have `configs`, while only `api` has `secrets`.
- `cache` has a Redis healthcheck and a named volume.
- API publishes host port `18150` to container port `8000`.

**Do not treat `config` output as a complete security audit.** With file-sourced secrets, it typically shows the reference/source path rather than printing file contents; even so, paths, interpolated variables, and other configuration data can still be sensitive. Do not post raw output to public systems.

### Step 4: Start the Stack and Check Healthchecks

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 api
docker compose exec cache redis-cli PING
~~~

The expected Redis result is `PONG`. Compose uses `depends_on.condition: service_healthy` to start API after Redis is healthy; API has its own healthcheck via `/healthz`.

In the example code, the API does not print the token. Still, the Python HTTP server can log request details (path and status) to stdout/stderr; **never place tokens in URLs** to avoid leaking them into access logs.

### Step 5: Verify Config and Secret Are Granted to the Right Services

In API, check only **existence**, do not print the secret contents:

~~~bash
docker compose exec api python -c "from pathlib import Path; print('config:', Path('/etc/demo-app.conf').is_file()); print('secret:', Path('/run/secrets/demo_token').is_file())"
~~~

Expected output:

~~~text
config: True
secret: True
~~~

In inspector:

~~~bash
docker compose exec inspector sh -c 'test -f /etc/demo-app.conf && echo config-present'
docker compose exec inspector sh -c 'test ! -e /run/secrets/demo_token && echo secret-not-granted'
~~~

Expected output is `config-present` and `secret-not-granted`. Inspector has no secret mount because it was not granted one.

In Redis:

~~~bash
docker compose exec cache sh -c 'test ! -e /run/secrets/demo_token && echo secret-not-granted'
~~~

Expected output is `secret-not-granted`. Redis only needs its own data and is not granted the API token.

**Scope of conclusions:** these checks prove the files are present/absent **at the expected paths inside the three lab containers**, not that the secret is completely unreachable via host privileges or another attack vector.

### Step 6: Test API Behavior with the Dummy Token

Without providing a token:

~~~bash
curl -i http://127.0.0.1:18150/
~~~

Expected result: HTTP `401 Unauthorized` with body `unauthorized`.

Use only the **demo token** written in the lab file:

~~~bash
curl -i -H 'Authorization: Bearer demo-only-token-123' http://127.0.0.1:18150/
~~~

Expected result: HTTP `200 OK`, body similar to:

~~~text
title=Demo Compose configs
redis=+PONG
~~~

- `APP_TITLE`, `CACHE_HOST`, and `CACHE_PORT` are **read from the config file** by Python.
- The demo token is **read from the secret mount** by Python, not from `environment`.
- Redis `PING` is actively sent by Python to `cache:6379` over the Docker network.
- The response contains no token; the service only uses it to decide whether to return `401` or `200`.

**Never pass real tokens directly on the command line as in this demo.** With real tokens, values in shell history, process arguments, or logs can be exposed. Use an appropriate credential management client and follow your organization's credential protection policy.

### Step 7: Test a Missing Secret File to Understand Error Behavior

After recording the successful result, you can **test in the lab directory** by temporarily renaming `.private/demo_token.txt` so Compose cannot find the declared file.

Validate configuration:

~~~bash
docker compose config --quiet
~~~

Depending on the version and when validation runs, `config` may only confirm the model is valid without **verifying that the source file can be mounted**. When creating or recreating the API, a missing secret file will fail, or the startup program will be unable to read the required path.

**Do not run this step on a real stack**; restore the correct filename before continuing. The purpose of this experiment is to understand that Compose does not generate a valid token automatically if the source file is missing.

### Step 8: Changing Configuration or Rotating the Token

To change **regular configuration**, edit `APP_TITLE` in `app.conf`. To change the **demo token**, edit `.private/demo_token.txt`. Then, in this lab, recreate the API so the Python process re-reads both files:

~~~bash
docker compose up -d --force-recreate api
~~~

The Python app reads the files **at startup**, so modifying the source file alone will not necessarily make the running process pick up the new values. In real systems, rotation also requires client-side coordination, expiration windows, grace periods accepting both old and new tokens, and revoking the old token.

Specifically:

- **Do not assume `docker compose restart` will recreate secret/config mounts or reload all values.**
- If an image/application supports dynamic reload, use its documented reload mechanism.
- Local secret files may be bind-mounted from the host; permissions and update timing can vary by platform. **Recreating the container is easy to verify in a lab**, but production workflows need dedicated design.

### Step 9: Clean Up the Lab Environment

Preserve the Redis named volume:

~~~bash
docker compose down
~~~

The `down` command removes project containers and networks, while **preserving by default** the named volume `redis_data`. Host files `app.conf` and `.private/demo_token.txt` **are not deleted by Compose**.

If you confirm all Redis data is only test data and can be removed:

~~~bash
docker compose down --volumes
~~~

The `--volumes` option can remove the Redis named volume. **It does not mean Compose will delete host secret/config source files**; deleting, revoking, or rotating secrets must follow a separate process.

## 8. Security Principles When Working with Configs and Secrets

### 8.1. Do Not Commit Real Secrets to the Repository

Commit a **template** or instructions on how to create the file instead, for example:

~~~text
.private/demo_token.txt.example
~~~

The template file should only describe a dummy value:

~~~text
replace-with-a-non-production-test-token
~~~

Keep files containing real secrets out of Git and control access according to organizational policy. If a secret has already been committed, simply adding `.gitignore` or deleting the line in a new commit is **not enough**: the value may still exist in Git history, CI caches, logs, or clones. Treat the secret as **compromised**, revoke/rotate it, and scrub history according to approved procedures.

### 8.2. Grant the Right Secret to the Right Service

If `api` needs a token to call an external API while `cache` only stores Redis data, do not declare that secret for `cache`. Secret read access should follow **actual operational need**, not a habit of granting everything to every container.

Also minimize container privileges: use non-root users when compatible, drop Linux capabilities, avoid unnecessary Docker socket mounts, avoid privileged mode, and restrict network and host permissions. Secret mounts cannot replace these controls.

### 8.3. Avoid Printing Values in Logs and Diagnostic Tools

The following commands can expose sensitive information if used carelessly:

~~~bash
docker compose config
docker inspect <container-id>
docker compose exec api printenv
docker compose logs api
~~~

`docker inspect` can reveal environment values or mount paths; `config` can print interpolated variables. Applications can log `Authorization` headers, connection strings, or exceptions containing sensitive data if not configured safely.

When verifying a secret, prefer checking **file existence, readability, exact path, or authentication behavior** rather than running `cat /run/secrets/...` to print the value.

### 8.4. Source Secret Files Need Real Protection

For `file:` secret sources, check:

- Who has read permissions on the file on the host?
- Is the file synced to shared folders, backups, or CI artifacts?
- Where does CI obtain the file? Who is permitted to read secrets in the pipeline?
- If the file is in a shared workspace, do other users or containers share access?
- Does the secret have an expiration and a revocation/rotation mechanism?
- Is there a recovery plan if the secret is lost **without keeping uncontrolled plaintext copies**?

Do not rely merely on a `.secret` extension, a `.private` directory name, or a `.gitignore` file to assume a file is encrypted.

### 8.5. Distinguish Secrets from Persistent Application Data

Named volumes are typically used for Redis/PostgreSQL data, uploads, or state. This is **application data with its own lifecycle**, not an automatically secure place to store tokens.

- `docker compose down` keeps named volumes by default.
- `docker compose down -v` can delete Compose-managed named volumes.
- Neither command revokes an issued token.
- Source secret files on the host can remain intact after `down -v`.

When tearing down a test environment, distinguish between **deleting containers/volumes** and **revoking/deleting source secrets**. They are two separate processes.

## 9. When to Use Environment Variables, Configs, Secrets, or a Secret Manager?

| Scenario | Option to Consider | Notes |
| --- | --- | --- |
| `LOG_LEVEL`, `APP_ENV`, internal ports, non-sensitive feature flags | `environment`, `env_file` | Easy to read in Compose and tests |
| Application configuration JSON/YAML/properties files | Compose `configs` | Not a secret store; verify exact target and format |
| API token/password/private key needed by one service | Compose `secrets` or secret manager integration | Keep real values out of Git and logs |
| Application only supports a `PASSWORD` variable | Use `*_FILE` if the image supports it, or a vetted safe entrypoint | Do not assume images automatically know to read `/run/secrets` |
| Secrets requiring centralized rotation, audit, TTL, fine-grained access policies | Organizational secret manager | Compose can be an integration layer; it does not replace a secret governance platform |
| Redis/PostgreSQL data that must survive container recreation | Named volume / persistent storage system | Do not equate volumes with secrets |
| Dummy values in integration tests | Dedicated per-job demo secret file | Never reuse production credentials; clean up per policy |

Using `secrets` does not reduce the need to secure **non-secret** parameters that can still have dangerous effects: for example, accidentally setting `APP_ENV=production`, allowing access to a real database, or enabling debug endpoints. Regular values must also be reviewed and tested.

## 10. Common Troubleshooting

| Symptom | Possible Cause | Verification and Resolution |
| --- | --- | --- |
| `api` cannot find `/run/secrets/api_token` | Forgot to grant `services.api.secrets`, wrong secret name, or container not recreated | Check `docker compose config`, exact service, and path |
| Compose fails because secret file is not found | `secrets.*.file` points to wrong path or source file not created yet | Locate file relative to Compose file and check permissions |
| Config file exists but app still uses defaults | Wrong `target` mount, invalid format, or app does not read the file | Check path/format and how the app loads configuration |
| `inspector` cannot read config | Config not granted, wrong target, or read permission error | Check `services.inspector.configs` and mount |
| `inspector` cannot see secret | Secret was not granted | This may be the **intended result**; do not add permissions blindly |
| App needs `DB_PASSWORD` but only has secret file | App does not support reading secret files natively | Use `DB_PASSWORD_FILE` if image supports it, or a safe startup script |
| Token file edited but API still accepts old token | App read and cached the token at startup | Reload per documentation or recreate container; update clients and revoke |
| Secret appears in logs | App prints variables/headers or errors contain the value | Stop sensitive logging, revoke exposed token, restrict log access |
| `docker compose config` exposes connection string | Secret was interpolated into `environment`/model | Avoid printing/sharing output; switch to secret mounts where appropriate |
| Set `mode: 0400` but file permissions differ from expected | Implementation limitation of bind-mounted file-backed secrets/configs | Check actual runtime permissions; protect source file/host |
| `down --volumes` removed Redis data but token file remains | `-v` manages Docker volumes, does not delete host source files | Revoke/delete token via dedicated process |
| Added secret to `.gitignore` but still visible in Git | File was previously tracked/committed or already distributed | Treat secret as potentially exposed; rotate and scrub history |
| Declared top-level `secrets` but container cannot see it | Secret not granted to the individual service | Add `services.<service>.secrets` only where needed |
| Secret is mounted but API returns `401` | Client sent wrong token, program read/compared incorrectly, or token rotated | Verify authentication behavior without printing real token |
| API returns `503 cache-unavailable` in lab | Redis/network/`CACHE_HOST`/port misconfigured | `docker compose ps`, `logs cache`, `redis-cli PING`, DNS, and container port |

### Three-Layer Diagnostic Workflow

1. **Compose model:** check top-level source declarations, service-level grants, `target`, `ports`, healthchecks, and `depends_on`.
2. **Container runtime:** verify config/secret files exist **in the right place** inside the services that need them, **without printing secret contents**.
3. **Application behavior:** test authenticated endpoints/operations, check status codes, Redis/network connectivity, and confirm logs redact sensitive data.

A valid Compose file alone does not prove the application can read the secret; an existing secret file alone does not prove authentication is configured properly.

## 11. Knowledge Check

**Q1.** Should `LOG_LEVEL=info` and `API_TOKEN=<real-value>` be placed together in `configs`?  
**A:** No. `LOG_LEVEL` is regular configuration; a real API token is secret data and requires appropriate mechanisms and access controls.

**Q2.** If `secrets.api_token` is declared at the top level, does every service automatically receive the token?  
**A:** No. Each service must be granted it via `services.<service>.secrets`.

**Q3.** What is the default path of a secret named `db_password` inside a Linux container?  
**A:** `/run/secrets/db_password`, unless a different target is configured.

**Q4.** What is the key difference between `environment: {API_TOKEN: "..."}` and a secret mount?  
**A:** Environment variables place the value directly into the container's environment; secret mounts deliver the content as a file granted to the service. Secret mounts reduce some exposure risks but do not provide absolute security.

**Q5.** Does a config file at `/etc/demo-app.conf` automatically make Nginx change its page content?  
**A:** No. The application must support or implement logic to read the file at the exact path.

**Q6.** In the lab, why can `inspector` read the config while not having `/run/secrets/demo_token`?  
**A:** It was granted `configs: [app_settings]` but not `secrets: [demo_token]`.

**Q7.** Does using Compose `secrets.file` automatically encrypt the secret file on the host?  
**A:** No. With local Docker Compose, do not assume Docker Swarm's protection mechanisms apply; you must still protect source files and host administrative privileges.

**Q8.** Should you run `cat /run/secrets/api_token` to record its value in CI verification logs?  
**A:** No. Verify existence/readability or authentication behavior instead, without printing secret values.

**Q9.** Is simply editing `.gitignore` after a real token was committed secure enough?  
**A:** No. The token may already reside in history or clones. You must revoke/rotate it and follow incident response procedures.

**Q10.** Does `docker compose down --volumes` automatically delete `.private/api_token.txt` on the host?  
**A:** No. It deletes Docker volumes within supported scope, not source secret files on the host.

**Key takeaway:** Regular configuration guides application behavior; secrets grant access and require lifecycle protection. **Compose `configs` and `secrets` both deliver data as files, but differ in purpose, classification, and granting.** Protecting secrets also requires host, Git, CI, application, rotation, and revocation policies.

## References

- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): declaring, granting secrets to services, file mounts, and application examples.
- Docker Docs — [Compose file reference: Secrets](https://docs.docker.com/reference/compose-file/secrets/): top-level `secrets`, `file`, `environment` sources, and external resources.
- Docker Docs — [Compose file reference: Configs](https://docs.docker.com/reference/compose-file/configs/): top-level `configs`, sources, and config definitions.
- Docker Docs — [Compose services: `configs` and `secrets`](https://docs.docker.com/reference/compose-file/services/): per-service resource grants, short/long syntax, target, and file permissions.
- Docker Docs — [Docker Swarm secrets](https://docs.docker.com/engine/swarm/secrets/): managing and protecting secrets in Swarm, distinct from local file-backed Compose.
- Docker Docs — [Set environment variables within containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): risks and limits of `environment` and `env_file`.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/) and [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): validating the model and cleaning up the stack.
