# Reading Secrets from Files Inside Containers Instead of Embedding Them in YAML

## Lesson Objectives

After completing this lesson, you will be able to:

- Explain why passwords, API tokens, and access keys should not be written directly in `compose.yaml`, Dockerfiles, or committed template files.
- Declare a file-sourced **Compose secret**, grant access to the right service, and identify the default `/run/secrets/<secret_name>` path inside Linux containers.
- Configure applications to **read secret contents from a file** instead of receiving secret values through `environment`, using `*_FILE` variables when supported by the image or writing file-reading logic yourself.
- Clearly distinguish **runtime secrets**, **Compose configs**, **environment variables**, **BuildKit build secrets**, and **registry credentials**.
- Create a two-service lab: one service granted a secret, one service without secret mount access, then verify results **without printing the secret value**.
- Recognize limits around security, permissions, secret updates, host storage, and compatibility between local Docker Compose and other deployment platforms.
- Apply secrets management workflows in reproducible development, CI, and integration testing while preventing credential leaks in Git, logs, and images.

This lesson belongs to the **Configs and secrets** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on using Docker Compose to declare and run multi-container applications across services, networks, volumes, environment variables, and healthchecks; practicing reproducible development or integration testing stacks; and handling dependencies, secrets, persistent data, and runtime failures. In that context, a secret is a **sensitive application input** that must be delivered to the right service, at the right time, with minimal exposure.

## 1. The Problem: Embedding Passwords Directly in YAML

Consider an example **you should not use**:

```yaml
# DO NOT USE — only illustrates an insecure configuration pattern
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: "example-hardcoded-password"
      POSTGRES_DB: appdb
```

In this example, the value after `POSTGRES_PASSWORD` is only a dummy string, not a real credential. Yet hardcoding passwords in Compose YAML causes clear problems:

1. The YAML file is easily committed to Git, copied to other machines, or attached to tickets.
2. Configuration inspection tools such as `docker compose config` can display interpolated environment values.
3. Container environment variables can be read via sufficiently privileged inspection tools, application logs, or debugging mechanisms.
4. When multiple services share one YAML file, it is very easy to grant credentials accidentally to services that do not need them.
5. Rotating a password requires editing the configuration or variable source and redeploying, risking exposure in operational history.

Another approach that looks better uses interpolation:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "${DB_PASSWORD:?DB_PASSWORD is required}"
```

This avoids writing the password **verbatim** in YAML, yet the value still becomes a **container environment variable**. Furthermore, when rendering the interpolated configuration, that value still risks appearing in the output.

**Goal of this lesson:** put the **file path** into configuration when needed, while keeping the **secret content** outside YAML so the application reads it at runtime.

## 2. The Compose Secret Model: Declaration and Granting Are Two Separate Steps

Docker Compose supports top-level `secrets` to declare secret sources and `services.<service>.secrets` to grant that secret to a specific service.

Simple example:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Note that `example/api:1.0` is an illustrative image; actually running it requires an image and application capable of reading the secret file.

### 2.1. Reading the Model Component by Component

| Component | Role |
| --- | --- |
| `secrets.api_token.file` | Points to the **source** file on the host containing the secret content. |
| `services.api.secrets` | Allows **service `api`** to receive the `api_token` secret. |
| `/run/secrets/api_token` | File path **inside the Linux container** normally mounted when using the default name. |
| Contents of `./secrets/api-token.txt` | Secret value delivered to the application, **never appearing verbatim in YAML**. |

Overall flow:

```text
Secret provisioning environment (vault / CI / operator)
             |
             v
Host file: ./secrets/api-token.txt
             |
             | top-level secrets.api_token.file
             v
Docker Compose + runtime
             |
             | services.api.secrets grants access
             v
Container api: /run/secrets/api_token
             |
             | application opens file and reads contents
             v
Authenticates to database / external API / protected service
```

**Key rule:** declaring a secret under top-level `secrets` **does not automatically mount it into every service**. Each service must be granted permission through its own `secrets` field.

### 2.2. A Secret Is a File, Not Automatically an Environment Variable

Docker Compose provides secrets to Linux containers as **files**, without automatically setting a variable like `API_TOKEN` holding the secret value.

If an application only reads `process.env.API_TOKEN`, adding `secrets: [api_token]` to YAML is **not enough**: the application must be configured or updated in code to read `/run/secrets/api_token`.

This is the most important takeaway of the lesson: **getting a secret into a container** and **coding the application to use that secret** are two separate steps.

### 2.3. Service Scope and Security Boundaries

A secret is mounted only into granted services—for instance, `api` has access while `worker` does not if undeclared. However, this is **not** absolute isolation against someone with Docker Engine/host administrative privileges or a compromised process inside the granted service itself.

Local Docker Compose typically delivers file-backed secrets via a **single-file bind mount** at runtime. It does not guarantee that the source file on the host disk is encrypted, rotated, or managed like a vault system. Achieving those guarantees requires additional protections at the host, infrastructure, and credential management layers.

Per current Docker documentation, this Compose secret mechanism applies to **Linux containers**; Windows containers have limitations on this bind-mount behavior, so do not copy `/run/secrets` examples verbatim onto Windows containers.

Source: [Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

## 3. Short Syntax and Long Syntax for Service Secrets

### 3.1. Short Syntax

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

The default filename inside a Linux container is:

```text
/run/secrets/api_token
```

This name is the **Compose secret name**, not necessarily the basename of the source file `api-token.txt`.

### 3.2. Long Syntax: Renaming the Mounted File

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: service_api_key
    environment:
      API_TOKEN_FILE: /run/secrets/service_api_key

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Here:

- `source: api_token` references the secret defined at the top level.
- `target: service_api_key` is the **filename inside `/run/secrets/`**.
- `API_TOKEN_FILE` contains only the **path**, not the token.
- The application must actually read `API_TOKEN_FILE` and open the corresponding file.

In the Compose Specification, `target` can also be a valid absolute path if a different location is needed; however, standardizing on `/run/secrets/` generally keeps applications easy to inspect and separates secret data from source code.

### 3.3. `uid`, `gid`, and `mode`: Distinguishing Spec from Local Execution

Long syntax includes attributes related to ownership and read permissions, for example:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: service_api_key
        uid: "1000"
        gid: "1000"
        mode: 0400

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

**Do not assume these values take effect across every runtime.** In local Docker Compose when the secret source is a **file**, Docker documentation notes that `uid`, `gid`, and `mode` **are not applied** that way because Compose uses a bind mount underneath. Therefore, do not rely on these fields as the sole measure to ensure container user `1000` has read permission.

To deploy safely:

1. Check the UID/GID and permissions of the source file on the host.
2. Check the exact user running the application process inside the container.
3. Verify real read permissions with `test -r` or an equivalent test; do not print the secret value.
4. Restrict permissions on the host file; never grant `chmod 777` just to get it working.
5. Evaluate the target environment's secret mechanism if strict file permissions are required.

Source: [Docker Compose Container Specification — service secrets](https://docs.docker.com/reference/compose-file/container-spec/).

## 4. How Do Applications Read Secret Contents from Files?

Two cases must be distinguished:

1. An image already supports the **`*_FILE` variable convention**.
2. Your own custom application needs **file-reading code** and error handling for missing/unreadable secrets.

### 4.1. Images Supporting `*_FILE`: PostgreSQL Example

Several Docker Official Images such as PostgreSQL and MySQL support variables like `POSTGRES_PASSWORD_FILE` or `MYSQL_PASSWORD_FILE`, corresponding to **reading the password value from a file**.

Example for `postgres:16-alpine`:

```yaml
name: pg-secret-example

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/postgres-password.txt
```

In this configuration:

- `POSTGRES_PASSWORD_FILE` holds the **file path**, not the password.
- Service `db` is granted read access to secret `db_password`.
- The file inside the container is `/run/secrets/db_password`, with contents sourced from `./secrets/postgres-password.txt` on the host.
- `db_data` is a **named volume** retaining PostgreSQL data, a function completely separate from secrets.
- The healthcheck tests whether PostgreSQL accepts connections, not whether credentials were granted with least privilege.

**Do not set both `POSTGRES_PASSWORD` and `POSTGRES_PASSWORD_FILE` simultaneously** without a clear reason and understanding of the image's entrypoint logic. For the official PostgreSQL image, initialization variables normally only take effect when the data directory **has not yet initialized a database**. If `db_data` already contains a database, changing the password file **does not automatically change the SQL password** of the existing user.

Always check the exact official image tag; **not every image supports `*_FILE`**. Putting `CUSTOM_API_TOKEN_FILE` in `environment` only passes a path string—it does not make an arbitrary application know how to read it.

### 4.2. Custom Applications: Python Example

Suppose your Python application needs a token to call an external API. Instead of reading `API_TOKEN` from the environment, it receives a **path**:

```yaml
services:
  api:
    image: example/python-api:1.0
    environment:
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Illustrative Python reading code:

```python
import os
from pathlib import Path

def load_api_token() -> str:
    path = Path(os.environ.get(
        "API_TOKEN_FILE", "/run/secrets/api_token"
    ))

    # Fail clearly if the file does not exist or lacks read permission.
    token = path.read_text(encoding="utf-8")

    # Strip newlines only when appropriate for the token format.
    token = token.rstrip("\r\n")
    if not token:
        raise RuntimeError("API token file is empty")

    return token

def main():
    token = load_api_token()
    # Use token in the HTTP client per the API provider.
    # NEVER print(), log(), or return the token in a response.
    print("API token was loaded from the configured file")

if __name__ == "__main__":
    main()
```

This example only illustrates **how to read the file**; `example/python-api:1.0` is a hypothetical image and cannot run until you build the corresponding application.

Coding principles to maintain:

- Return a clear error when the secret file **is missing, empty, or unreadable**.
- Do not print full paths containing sensitive names if organizational policy hides metadata; above all, never print contents.
- Only strip newline characters when dictated by the secret provider's format. For binary keys, certificates, PEMs, or tokens with significant whitespace, **read bytes or preserve exact contents** rather than calling `strip()` blindly.
- Loading the secret into application memory may be necessary, but never push it back into environment variables, URL query strings, error messages, or debug reports.
- If the application needs to **re-read the secret after rotation**, design explicit reload behavior rather than assuming the file updates seamlessly on its own.

### 4.3. Shell and Startup Processes

An entrypoint script can read a secret file if an application only accepts the secret via a flag or variable, though risks must be evaluated carefully. Example:

```sh
#!/bin/sh
set -eu

SECRET_FILE=/run/secrets/api_token
test -r "$SECRET_FILE" || {
  echo "Required secret file is not readable" >&2
  exit 1
}

# Prefer passing the file path if the application supports it.
exec /usr/local/bin/my-api --token-file "$SECRET_FILE"
```

This is a **design pattern** that only works if the executable supports `--token-file`. Avoid `export TOKEN="$(cat /run/secrets/...)"` as a default habit because it puts the secret value back into the process environment.

If an API only accepts a direct password, review official documentation to pick the lowest-risk credential handoff mechanism. Never pass passwords in command-line arguments where process inspection can expose them.

## 5. Where Should Secrets Live in a Repository and in CI?

A transparent layout:

```text
application/
├── compose.yaml
├── .gitignore
├── .dockerignore
├── secrets/
│   └── ...                  # Real files created by machine/dev/CI, uncommitted
├── secrets.example/
│   └── README.md            # Documents required secret names, no real values
└── app/
    └── ...
```

`.gitignore`:

```gitignore
# Do not put real credentials into Git.
secrets/
*.pem
*.key
```

`.dockerignore` at the **root of the build context**:

```dockerignore
# Do not include host secrets in the build context.
secrets/
**/.env
**/.env.*
```

Explanation:

- `.gitignore` keeps untracked local files out of Git, yet **does not erase secrets previously committed in history**.
- `.dockerignore` prevents sending secret files into the build context or leaking them into images via `COPY . .`; it **does not replace `.gitignore`**.
- Compose can still reference a secret file via `secrets.<name>.file` at runtime even when the folder is excluded from the Docker build context—these are two separate mechanisms.
- Patterns like `*.pem`/`*.key` are policy examples; do not block public certificate config files blindly without understanding their purpose. Use rules reviewed for your repo.

### 5.1. Provisioning Secrets in Development

Sensible sequence:

1. The team documents **required secret names, formats, and approved sources**; never put passwords in docs.
2. Developers fetch values from a secret manager or generate low-privilege test credentials.
3. Save to a local file ignored by Git with restricted filesystem permissions.
4. Validate with `docker compose config --quiet` and run the stack on a test daemon.
5. Never send secret files over chat, issue trackers, artifacts, or commits; revoke values if exposed.

Linux/macOS/WSL example:

```bash
mkdir -p secrets
umask 077

# Command creating a DUMMY example, not a real credential:
printf '%s' 'lab-not-a-real-secret' > secrets/lab-token.txt
```

In real applications, secret values must come from approved sources, never typed as real tokens into commands saved in shell history. This example only creates **harmless lab data**.

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
Set-Content -Path secrets/lab-token.txt -Value 'lab-not-a-real-secret' -NoNewline
```

The file path must be shared by Docker Desktop into Linux containers if using the Desktop backend. Windows permissions/ACLs differ from POSIX, so do not assume `umask` or `chmod` behave identically.

### 5.2. Provisioning Secrets in CI

In CI, do not pull `secrets/db_password.txt` from Git. Pipelines should:

- Fetch credentials from a **CI secret store**, vault, or short-lived workload identity.
- Write them to a job-scoped temporary file with restricted read permissions at the path matching `secrets.<name>.file`.
- Run `docker compose config --quiet` and `docker compose up -d` with consistent `-f`, `-p`, Docker context, and working directory.
- Ensure only required services receive the secret, without emitting secrets into logs, process arguments, test reports, or CI artifacts.
- Clean up temporary files with the job lifecycle and **revoke/rotate** credentials if exposed.

If your CI system supports passing secrets via a safer native mechanism than temporary files, use it depending on platform capabilities. Docker Compose also supports top-level secrets with an `environment` source, though that **does not mean** every environment variable becomes completely secure: secrets still require proper provisioning and management. In this lesson, the focus is on **applications reading secrets from files**, not hardcoding them in YAML.

## 6. Distinguishing Secrets, Configs, Environment, and Other Secret Types

| Mechanism | What Is It For? | Example | Suitable for Passwords? |
| --- | --- | --- | --- |
| **Compose secrets** at service runtime | Delivers sensitive data as files to **specified services**. | `/run/secrets/db_password` | **Yes**, with secure source, provisioning, and host permissions. |
| **Compose configs** | Delivers **non-sensitive** configuration files to services. | `/etc/nginx/conf.d/default.conf` | **Should not** be used to store passwords. |
| **`environment`** / `env_file` | Supplies environment variables to container processes. | `LOG_LEVEL=info` | Carries exposure risks; prefer secret files when supported. |
| **`--env-file`** / `.env` | Supplies values for Compose **YAML interpolation**. | `IMAGE_TAG=1.2.3` | Not a secure secrets store by default. |
| **BuildKit build secrets** | Supplies temporary credentials during **image build** steps. | `RUN --mount=type=secret,...` | Yes, for **build time**; does not replace runtime secrets. |
| **Docker registry credentials** | Grants Docker CLI/builder permission to pull or push private images. | `docker login --password-stdin` | Do not put in Compose runtime secrets just to pull images. |
| **Named volume** | Stores persistent data across container recreations. | `db_data:/var/lib/postgresql/data` | Not a dedicated secret delivery and protection solution. |

### 6.1. `configs` and `secrets` Differ in Purpose

Example of an Nginx service needing only a public configuration file:

```yaml
services:
  web:
    image: nginx:alpine
    configs:
      - source: web_config
        target: /etc/nginx/conf.d/default.conf

configs:
  web_config:
    file: ./config/default.conf
```

`configs` fits non-sensitive config data such as routing rules, feature flags, or logging formats. `secrets` fits controlled information such as API keys and passwords.

**Do not decide based on filename:** a `config.yaml` file can still contain tokens. Classify by **content and sensitivity**, not file extension.

### 6.2. Runtime Secrets Differ from Build Secrets

Compose example:

```yaml
services:
  api:
    build:
      context: ./api
      secrets:
        - npm_token
    secrets:
      - runtime_token

secrets:
  npm_token:
    file: ./secrets/npm-token.txt
  runtime_token:
    file: ./secrets/runtime-token.txt
```

Here:

- `services.api.build.secrets` grants `npm_token` **during build steps** requested by the Dockerfile.
- `services.api.secrets` grants `runtime_token` **when the container runs**.
- Declaring a secret at the top level does not automatically grant it to both build and runtime.

Dockerfile using a BuildKit secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=npm_token,required=true \
    test -s /run/secrets/npm_token
```

This Dockerfile example only checks for secret presence during the build step; it is not a full npm application. In real systems, `RUN` commands must use credentials safely to fetch dependencies **without writing secrets into image layers or logs**.

A BuildKit secret mount lives only for **the granted build step** and does not appear in containers started from the final image. Conversely, runtime secrets do not help a Dockerfile pull private dependencies unless `build.secrets` is declared.

### 6.3. Registry Authentication Is Not Handled by `services.secrets`

To pull a private image, Docker CLI/builder needs credentials **before the container exists**. Thus:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com -u "$REGISTRY_USER" --password-stdin
```

is a pattern for supplying registry credentials from a secure source, completely separate from service `secrets`. Do not add `REGISTRY_PASSWORD` to `services.api.environment` expecting Compose to pull private images.

## 7. Hands-On Lab: One Service Reads a Secret File, Another Is Ungranted

This lab uses the `alpine:3.20` image. The secret holds only a **harmless** test string, not a real password. The goal is to verify **paths, mount permissions, and per-service grants**, without printing file contents.

### 7.1. Preparation

Prerequisites:

- Running Docker Engine, Linux containers, and Compose plugin available.
- Able to pull `alpine:3.20` from the registry if not already cached locally.
- Run in a test Docker context/dev daemon, never on a production project.
- Lab directory contains only demo data, no real credentials.

Create the directory:

```text
compose-secret-file-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
└── secrets/
    └── lab-token.txt
```

The contents of `secrets/lab-token.txt` are only:

```text
lab-not-a-real-secret
```

This line is **public dummy data**, sufficient to verify mounts. With real secrets, never put contents in docs, YAML, or shell history.

**`.gitignore`:**

```gitignore
secrets/
```

**`.dockerignore`:**

```dockerignore
secrets/
```

No Dockerfile is needed in this lab since we use the official Alpine image. `.dockerignore` serves as a reminder of the rule if the project later gets a build context containing `secrets/`.

### 7.2. Write `compose.yaml`

```yaml
name: compose-secret-file-lab

services:
  reader:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - >
        if test -r /run/secrets/reader_token;
        then echo secret-file-readable;
        else echo secret-file-missing; exit 1;
        fi
    secrets:
      - source: lab_token
        target: reader_token

  outsider:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - >
        if test -e /run/secrets/reader_token;
        then echo unexpected-secret-access; exit 1;
        else echo no-secret-granted;
        fi

secrets:
  lab_token:
    file: ./secrets/lab-token.txt
```

Breakdown:

- Top-level `lab_token.file` reads the value from `./secrets/lab-token.txt` on the host.
- `reader.secrets` uses long syntax and renames the mounted file to `reader_token`.
- `reader` verifies `/run/secrets/reader_token` **is readable** via `test -r`, then prints only a message containing no secret.
- `outsider` tests the exact same path but **has no `secrets` grant**, so the file is expected to be absent inside that container.
- Both services run short commands and exit; `docker compose run --rm` fits this lab better than `up -d`.
- No `environment` carries secret values and no `cat` command prints file contents.

### 7.3. Create the Test Source File and Validate YAML

From the lab directory, in Linux/macOS/WSL Bash:

```bash
mkdir -p secrets
umask 077
printf '%s' 'lab-not-a-real-secret' > secrets/lab-token.txt

docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

In PowerShell, create the test file with:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
Set-Content -Path secrets/lab-token.txt -Value 'lab-not-a-real-secret' -NoNewline
docker compose config --quiet
```

Expect `config --quiet` to return exit code `0` and `--services` to list `reader` and `outsider`. Static validation does not prove secret files mount with the right permissions for the application; proceed to the next steps.

### 7.4. Check the Granted Service

```bash
docker compose run --rm reader
```

Expected:

```text
secret-file-readable
```

This proves `reader` can read the mount at `/run/secrets/reader_token`. **No secret content appears** in output. If the result is `secret-file-missing`, check the path, permissions, and YAML secret grant.

You can also verify the **file type** without reading contents:

```bash
docker compose run --rm reader /bin/sh -c 'test -f /run/secrets/reader_token && echo regular-file'
```

Expected: `regular-file`.

### 7.5. Check the Ungranted Service

```bash
docker compose run --rm outsider
```

Expected:

```text
no-secret-granted
```

This demonstrates **per-service granting**: `outsider` does not receive the `lab_token` mount.

Understand the exact scope of this test: it proves **the grant-based mount mechanism in the lab**, not immunity against someone with host root privileges, Docker Engine management access, or a vulnerability inside the container permitted to read the secret.

### 7.6. Test a Missing Secret Source Error — Lab Only

In a separate lab project or after backing up the test file, temporarily change the path:

```yaml
secrets:
  lab_token:
    file: ./secrets/does-not-exist.txt
```

When re-running `reader`, Compose/Engine may report an error preparing or mounting the secret because the file does not exist. **Fix:** provide the source file at the right path and permissions before running; never replace it with `environment: API_TOKEN=...` as a "quick fix."

Restore `file: ./secrets/lab-token.txt` after the test.

### 7.7. Clean Up Resources

```bash
docker compose down
```

Because `run --rm` deletes one-off containers upon exit, `down` primarily cleans up remaining project networks/resources. **`down` does not delete the host secret file** at `./secrets/lab-token.txt`.

When you want to delete the lab file, remove **only the exact dummy file you created** after confirming your current directory. Do not run bulk delete commands inside directories containing real secrets or other projects' database volumes.

## 8. Verifying on Real Services Without Exposing Secrets

In applications using secrets, verification should be split across three layers.

### 8.1. Validate the Configuration Model

```bash
docker compose config --quiet
docker compose config --services
```

Check the essential items:

- Is the top-level secret declared with the exact name?
- Does the service needing the secret have `secrets:`?
- Does the secret's `target` match the filename/path the app intends to read?
- Does `environment.<NAME>_FILE` hold the exact **path**?

On real projects, avoid printing full `docker compose config` or `config --environment` into CI logs because **other** `environment` fields may contain interpolated sensitive info, even though file-based secrets do not print their contents.

### 8.2. Check the File Mount Inside the Container

For a running service with a suitable shell:

```bash
docker compose exec api sh -c 'test -r /run/secrets/api_token && echo readable'
```

This is a template: replace `api` and the path with your actual service and target. The command prints only a status message; never run `cat`, `xxd`, or `env` to dump credentials.

You can use `docker inspect <container-id>` to inspect mount metadata; however, do not rely on metadata output alone to assert that the application **has read** the secret or that the credential **is accepted by the provider**.

### 8.3. Verify the Application

Once the application reads the secret:

1. Check startup logs **do not contain** secret values.
2. Run a functional test: the application performs an authorized operation or connects to the database/API successfully.
3. Verify meaningful errors if the secret file is missing or unreadable.
4. Ensure healthchecks do not print token contents or pass passwords on command lines.
5. For databases, verify SQL/schema privileges and persistent data, not just mount existence.

**Do not run `printenv` or `docker inspect` to print full configuration and upload logs** in environments with real secrets.

## 9. When Changing Secrets: Reload, Recreate, and Rotation

Secrets regularly need changing due to expiration, scheduled rotation, or exposure incidents. **Changing a secret file on the host does not mean the application is already using the new value.**

Multiple state layers exist:

1. The host secret source file has just been updated with new content.
2. Whether the mounted file inside the container reflects the new content depends on the mount mechanism, how the file was written, and the runtime.
3. Does the application re-read the file or read it only once at startup?
4. Does the external service (DB, API provider) accept the new credential?

### 9.1. Why Editing a File Alone May Not Suffice

In local Docker Compose, file-backed secrets are typically bind-mounted files. If a secret manager or editor updates the file via **atomic replacement** (writing a new file then renaming), the active mount may continue pointing to the old file object in some environments. Even if the container sees the new bytes, the application may have cached the credential in memory.

Therefore, never treat editing a file as a complete rotation operation. A controlled workflow may require **recreating the container** to re-establish the mount and restart the application to re-read the file:

```bash
docker compose up -d --force-recreate api
```

This command is only an example for an `api` service that can be replaced without losing data. For databases or high-uptime systems, prepare a dedicated update, healthcheck, and rollback plan.

### 9.2. PostgreSQL Passwords After Initialization

The PostgreSQL image uses `POSTGRES_PASSWORD_FILE` during **database initialization**. Once a named volume contains initialized data, editing the secret file and recreating the container **does not automatically run SQL to change the password** of existing users.

A rotation workflow must coordinate:

- Generating/delivering the new credential via a secret manager.
- Changing the password inside the database using an approved SQL/administrative method.
- Updating client applications to use the new password.
- Testing authentication and healthchecks, rolling back if necessary.
- Revoking old credentials according to policy.

Never resolve this with `docker compose down -v` because that flag can wipe the database data volume.

### 9.3. A Multi-Service System Needs Least Privilege

For example, API and worker have two distinct tokens:

```yaml
services:
  api:
    image: example/api
    secrets:
      - api_token

  worker:
    image: example/worker
    secrets:
      - worker_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
  worker_token:
    file: ./secrets/worker-token.txt
```

Do not grant both tokens to both services "just to be safe." If a service does not need a credential, **do not grant that secret**. When one token leaks, scoped permissions contain the blast radius.

## 10. Security Boundaries to Remember

### 10.1. Compose Secrets Do Not Mean Data Is Encrypted on the Host

The file `./secrets/db-password.txt` remains a real file on the host or runner; users with suitable host privileges can read it. With local Docker Compose, secret files are bind-mounted; **do not claim** Docker encrypts them at rest like a dedicated vault service.

This differs from **Docker Swarm secrets**, which have distinct distribution and storage mechanisms. Do not carry Swarm security claims verbatim onto local Docker Compose.

### 10.2. Root/Daemon Privileges and Limits of Service Isolation

- The Docker daemon and privileged host administrative accounts are part of the **trust boundary**.
- A service granted a secret can read it; if the application itself is exploited, the secret is at risk of exposure.
- Mount only necessary secrets; never run `privileged: true` without a controlled infrastructure reason.
- Do not let debug scripts casually print secret files, include them in core dumps, or send them in unnecessary HTTP requests/logs.
- If strict permissions are required for non-root containers, test them explicitly rather than relying on `uid`/`gid` for file sources in local Compose.

### 10.3. Unused Secrets Must Not Enter the Build Context

Even when using only runtime secrets, Docker builds can accidentally pull host files via `COPY . .` without an appropriate `.dockerignore`. Inspect the **build context** and Dockerfile, not only `secrets`.

If a token was ever committed or baked into an image/layer, deleting the file and adding `.gitignore` **does not remove copies in history**. Revoke/rotate the token and clean up artifacts/caches/history per organizational policy.

### 10.4. Do Not Confuse Secrets with Persistent Data

Secret files are access-control inputs; **named volumes** are where databases store data files. Changing a secret does not migrate data, and keeping a volume does not guarantee a token remains valid. In PostgreSQL/Redis stacks, both must be managed independently.

## 11. Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `/run/secrets/api_token` does not exist | Service not granted `secrets`, wrong secret/target name. | Check top-level `secrets`, `services.<name>.secrets`, and `target`. |
| Top-level `secrets` exists yet app cannot read it | Source declaration does not grant service access; or UID/permission mismatch. | Grant secret to the right service, use `test -r`, and verify host/runtime permissions. |
| `config --quiet` succeeds yet `up` fails on secret | Source file missing or daemon cannot mount it; validation did not test filesystem fully. | Check actual file, path, Docker context, and read permissions. |
| File exists yet service reports unreadable | Non-root user, source permissions, Docker Desktop file sharing, or security policy. | Check UID/GID, ACL/SELinux, and `uid`/`gid`/`mode` limits for file-backed secrets. |
| App still reports missing `API_TOKEN` | App only reads env variables, not secret files. | Use `API_TOKEN_FILE` if supported or update code to read the file. |
| `POSTGRES_PASSWORD_FILE` is right yet DB rejects new password | Database already initialized in named volume; variable only affects init stage. | Follow SQL password-change workflow; do not wipe real volumes. |
| Edited host secret yet container reads old version | Single-file bind/atomic replace, app cache, or container not recreated. | Inspect mount existence **without printing contents**, plan controlled rotation/recreation. |
| `docker compose config` exposes password | Password still sits in `environment` or normal interpolated variable. | Switch to file-backed secrets where appropriate, avoid logging full config; rotate if exposed. |
| Ungranted service can still read the file | Another bind mount, broad host access, privileged container, or different config file than assumed. | Audit all mounts, daemon permissions, and `-f`/project files. |
| CI cannot find `./secrets/db-password.txt` | Job did not provision file, wrong working directory, different Docker context/runner filesystem. | Provision temp file from CI secret store and verify path before `up`. |
| Windows container image does not receive secret file like Linux lab | Compose file-backed secrets have limits on Windows containers. | Consult secret mechanisms supported on target Windows platform; do not copy `/run/secrets`. |
| Registry token put in `services.secrets` yet pull is unauthorized | Runtime secrets are not used for image pull auth prior to container creation. | Use appropriate Docker CLI credentials/helpers. |
| App prints raw secret into logs | Unsafe code/logging, not masked automatically by YAML. | Remove logging, secure artifacts, and revoke exposed credential. |
| Dockerfile needs npm token yet only `services.api.secrets` exists | Runtime secrets are not granted to the Docker build step. | Add `build.secrets` and BuildKit secret mount if build needs a token. |

In all cases, **never run `cat /run/secrets/...` to paste output into chats/tickets**. Check existence and readability, or run an end-to-end authentication test without disclosing the value.

## 12. Self-Assessment Exercises

### Question 1 — Is a Secret File Read Automatically?

Compose:

```yaml
services:
  api:
    image: example/api
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

The `api` application looks for its value only in the `API_TOKEN` environment variable.

**Question:** Does the secret automatically appear in `API_TOKEN`?

**Answer:** No. Compose mounts `/run/secrets/api_token` for the granted service. The application must read the file or be configured via a **path** variable such as `API_TOKEN_FILE` if supported.

### Question 2 — Top-Level Secret and Service Scope

There are two services, `api` and `worker`. Only `api` declares `secrets: [db_password]`; top-level `secrets.db_password.file` exists.

**Question:** Does `worker` automatically receive `/run/secrets/db_password`?

**Answer:** No. Compose secrets are granted per service; appearing at the top level does not mount them into every service. Check other mounts if the running environment has additional configuration.

### Question 3 — Choosing How to Deliver a PostgreSQL Password

Choose the better approach for the official PostgreSQL image supporting `POSTGRES_PASSWORD_FILE`:

A. Write `POSTGRES_PASSWORD: "actual-password"` in Compose and commit it.

B. Set `POSTGRES_PASSWORD_FILE: /run/secrets/db_password`, provision `secrets.db_password` from a source file outside Git, and mount it into the right service.

**Answer:** B, because Compose YAML contains only a path, not the secret value. Still, the source file and host machine must be protected, and changing the file after DB initialization does not change the password inside the database.

### Question 4 — Build Secret or Runtime Secret?

A pipeline needs a token to download private packages **at build time**, while the API needs an access key for an external service **at runtime**.

**Answer:** Dependency token uses `build.secrets` and Dockerfile BuildKit `RUN --mount=type=secret`; runtime token uses `services.api.secrets`. Do not use `ARG`/`ENV` to pass real secrets into images.

### Question 5 — Permissions and UID

A Linux service running as UID 1000 cannot read a protected secret source file on the host. The team adds `uid: "1000"` and `mode: 0400` to `services.api.secrets`, yet the error remains.

**Answer:** With local Docker Compose using **file-backed secrets**, those fields are not necessarily enforced; current Docker documentation notes they are ignored in that file-source mechanism. Check source/daemon permissions and actual readability, and choose a secret delivery mechanism suited to the runtime rather than opening permissions system-wide.

### Question 6 — Managing Rotation

A PostgreSQL service has been running long-term with a named volume. You update `./secrets/db-password.txt` and run `docker compose up -d --force-recreate db`; clients still fail to log in with the new password.

**Answer:** Mounting a new secret does not change the SQL password already stored in an initialized database volume. You need a coordinated rotation workflow across both the database and clients, with proper testing and rollback.

### Question 7 — Designing a Non-Disclosing Secret Verification Lab

You need to prove `reader` has the secret and `outsider` does not. Should you print the entire file and screenshot the output?

**Answer:** No. Use `test -r` or `test -f` in `reader`, expect `test -e` to be false in `outsider`, and print **status messages** without printing values. In real applications, add controlled functional checks without writing credentials to logs.

### Completion Checklist

- I know how to declare **top-level `secrets`** and grant **`services.<service>.secrets`** individually to services needing access.
- I understand the file inside Linux containers normally sits at `/run/secrets/<name>`, while content comes from a secure file source outside YAML.
- I do not confuse `*_FILE` with an environment variable holding a password; the application must support or read the file itself.
- I know the differences between **secrets**, **configs**, `environment`, **build secrets**, **registry credentials**, and **named volumes**.
- I know local Compose file-backed secrets do not guarantee encryption at rest or exact file permissions on every runtime.
- I can verify secret mounts, grant scopes, and functionality **without printing secret values**.
- I know secret rotation may require recreation, application reload, and changing credentials on the target service; never delete data volumes to change a password.
- I do not commit source secrets, include secret files in build contexts, leave tokens in logs, and I know how to revoke them if exposed.

## References

- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — per-service runtime secret grants, file mounts, and the `*_FILE` convention.
- [Docker Docs — Compose Secrets](https://docs.docker.com/reference/compose-file/secrets/) — top-level `secrets`, `file`, `environment`, and `external`.
- [Docker Docs — Container specification / secrets](https://docs.docker.com/reference/compose-file/container-spec/) — service secret grants, `target`, `uid`, `gid`, `mode`, and file-source limits in local Docker Compose.
- [Docker Docs — Compose Configs](https://docs.docker.com/reference/compose-file/configs/) — non-sensitive configuration files and per-service delivery.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/#secrets) — `build.secrets`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts for build steps without storing credentials in images.
- [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/) — credentials for Docker to pull/push private images, distinct from runtime secrets.
- [Docker Docs — PostgreSQL official image](https://hub.docker.com/_/postgres) — initialization variables, `POSTGRES_PASSWORD_FILE`, and data directory notes by image/tag.
