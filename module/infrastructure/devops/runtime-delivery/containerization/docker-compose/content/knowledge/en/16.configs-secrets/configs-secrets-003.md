# Declaring Secrets from Supported Sources and Granting Per-Service Access in Docker Compose

## Learning Objectives

A Docker Compose stack can run multiple services: an API serving HTTP, a worker processing tasks, a database storing data on a named volume, and a gateway acting as a reverse proxy. Not every service needs the same passwords or tokens. For example, the API needs credentials to access the database, while the gateway only forwards HTTP and **should not** be granted those credentials.

In the **Configs and secrets** chapter, we learn how to declare **secret sources** at the top level of a Compose file, then **grant access individually to each service** via `services.<service>.secrets`. This is an *explicit grant* model: declaring that a secret exists in the model does not mean every container receives it.

After this lesson, you will be able to:

1. Distinguish the three common ways to reference secret sources in Compose: `file`, `environment`, and `external`, and recognize each environment's support conditions.
2. Write short and long syntax to grant secrets per service, rename the mounted file with `target`, and understand `uid`, `gid`, and `mode` along with implementation limits.
3. Read secrets from `/run/secrets/<name>` instead of putting passwords directly into `environment`, `command`, or `build.args`.
4. Build a lab with an API, a probe, and an auditor to prove two containers on the same network **do not automatically share secret read access**.
5. Validate the model with `docker compose config`, and test access via `exec`/`run` without printing secret values to logs.
6. Apply the secret mechanism in a MariaDB stack with networks, healthchecks, and persistent volumes; distinguish runtime secrets from build secrets.
7. Diagnose missing secrets, invalid sources, wrong names, wrong file permissions, platform support gaps, and expired credentials.

> **Technical scope:** examples use Docker Compose v2 running applications on a standard Docker Engine, without assuming Docker Swarm. Support levels for `secrets.environment`, external secrets, long syntax, and file attachment mechanisms depend on Compose/Engine versions, platforms, and backends. Verify `docker compose version` and `docker compose config` in your actual environment. Local Docker Compose **does not automatically provide a vault managing secret lifecycles or encrypting host source files**.

## 1. Why Use Secrets Instead of Writing Passwords in Compose?

Look at an example you should not use:

~~~yaml
services:
  api:
    image: example/api:dev
    environment:
      DB_PASSWORD: "a-real-password-would-be-dangerous-here"
~~~

The password value is written straight into the YAML. If this file is pushed to Git, attached to a ticket, or shared in a screenshot, the password can leak. Even if replaced with `${DB_PASSWORD}` from the host environment, the value can be interpolated into the effective configuration, appear in `docker compose config`, or show up in runtime metadata visible to anyone able to inspect Docker.

The preferred design is to grant a **secret file** only to the service that needs to read it:

~~~yaml
services:
  api:
    image: example/api:dev
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

In this example:

- `secrets.db_password.file` describes the secret data source on the host.
- `services.api.secrets: [db_password]` grants that secret to the `api` service.
- `DB_PASSWORD_FILE` contains only the **file path**, not the password itself.
- The application must support reading the file at that path. Not every image supports the `_FILE` suffix. An arbitrary `DB_PASSWORD_FILE` variable **does not automatically make a program read a file**.

This is an important distinction: Compose can mount the secret file, while the application or entrypoint decides how to consume its contents.

### Three Distinct Boundaries

~~~mermaid
flowchart LR
    Src["Secret source<br/>file / environment / external"]
    Def["Top-level secrets<br/>declares logical name"]
    Grant["services.api.secrets<br/>explicit grant"]
    Mount["Container api<br/>/run/secrets/db_password"]
    App["App reads file<br/>when credential is needed"]
    Other["Container gateway<br/>not granted secret"]

    Src --> Def --> Grant --> Mount --> App
    Def -.->|"Not granted automatically"| Other
~~~

**Top-level source** is not a **service grant**. There are two independent steps: (1) define what the secret is and where it comes from; (2) define which services are allowed to read it.

## 2. Secret Sources That Compose Can Use

Docker Compose supports secret source types per the Compose Specification and platform capabilities. For modern local Docker Compose, the two common sources for practice are **file** and **environment**. The **external** form references a secret already provisioned outside the current model, but only works when the actual platform/backend supports it properly.

| Source | Top-Level Declaration | Meaning | What Must Be Ensured |
|---|---|---|---|
| File on the machine running Compose | `file: ./secrets/api_token.txt` | Reads contents from a source file. | File exists, has proper read permissions, is excluded from Git, and is protected on the host. |
| Environment variable of the Compose process | `environment: JOB_PASSPHRASE` | Reads contents from an environment variable passed to Compose. | Variable has a value, version supports it, CI/shell secret source is handled carefully. |
| External secret | `external: true` with `name` if needed | Uses a secret already existing on the platform. | The platform actually supports external secret references and the resource is provisioned. |

### 2.1. `file` Secret Source

~~~yaml
secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

The path `./secrets/api_token.txt` points to a project source file. Compose reads or references the file according to its implementation semantics, then makes it available at the secret mount of granted services.

**Do not put token contents directly into YAML.** This example declares a **path**, not a credential.

Points to remember:

- The file must exist before any container needing the secret starts. If missing, Compose operations can fail during service creation or mounting.
- The source file must be protected by filesystem permissions, CI policies, backup rules, and exclusion from Git.
- With local Compose, file secrets may be implemented as a form of read-only bind mount; do not assume the source file is encrypted on the host disk.
- Relative paths depend on how Compose resolves files/projects and `-f`/`--project-directory` flags. When running from another environment, verify `docker compose config` and actual source files.
- If running a non-root user inside the container, verify real read permissions. Never casually run `chmod 777` on a secret file to work around `permission denied`.

### 2.2. `environment` Secret Source

~~~yaml
secrets:
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

This is **not** `services.<service>.environment`. It is a **top-level secret source**, telling Compose to take the secret content from an available environment variable named `JOB_PASSPHRASE`.

Example using only a **lab dummy value** in Bash:

~~~bash
export JOB_PASSPHRASE='demo-only-passphrase'
~~~

In PowerShell:

~~~powershell
$env:JOB_PASSPHRASE = "demo-only-passphrase"
~~~

In real pipelines, credentials should be injected via CI secret features or a secrets manager; avoid typing real tokens directly into commands saved in shell history. Some Docker Compose versions support `environment` as a secret source, though not all deployment methods (such as older Swarm workflows) support it identically. Test immediately with `docker compose config -q` and a non-sensitive lab.

**Do not equate this with:**

~~~yaml
services:
  worker:
    environment:
      JOB_PASSPHRASE: "${JOB_PASSPHRASE}"
~~~

The snippet above passes the **content** into the worker's runtime environment variable. It does not create a separately granted secret file and can expose the credential in configuration metadata. If the application can read files, prefer delivering via `secrets`.

### 2.3. `external` Secrets and Local Environment Limits

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - organization_api_token

secrets:
  organization_api_token:
    external: true
    name: organization_api_token_v1
~~~

This configuration requires a secret named `organization_api_token_v1` to **already exist** where the Compose platform in use can reference it. Compose does not create that external secret from a new source file.

**Do not treat this example as a lab guaranteed to work with `docker compose up` on a regular local Docker Engine.** Docker Engine provides managed secrets in Docker Swarm, but Swarm secrets and how `docker compose up` implements local secrets **are not automatically the same backend**. Running `docker secret create` in Swarm does not guarantee a standard local Compose run will consume that secret via `external: true`. Use it only after confirming the documentation and support of your target deployment platform.

Also, with `external: true`, the intent is solely a **reference**: do not declare source-creation fields like `file` or `environment` at the same time expecting Compose to merge them.

### 2.4. `name` Is the Source Name, Not a Service Permission

~~~yaml
secrets:
  app_credential:
    file: ./secrets/credential.txt
    name: shared-app-credential
~~~

`app_credential` is the logical key in the model; `name` sets the actual name the platform uses when supported. This **does not mean** every service has read permission. Source names and service access permissions are two different concepts; only services listing the secret under `services.<service>.secrets` receive the mount from Compose as declared.

## 3. Granting Per Service: Short Syntax and Long Syntax

### 3.1. Short Syntax

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - db_password

  gateway:
    image: nginx:1.27-alpine
    # No secrets section

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Only `api` is granted `db_password`. The `gateway` container does not automatically get `/run/secrets/db_password` from sharing the project, sharing the network, or having the top-level secret declared.

With source name `db_password`, the default location inside a Linux container is typically:

~~~text
/run/secrets/db_password
~~~

The path can vary by container platform; this lesson uses Linux container examples. The mount is a file, not an environment variable. If a service needs multiple secrets, list each name:

~~~yaml
services:
  api:
    secrets:
      - db_password
      - api_token
~~~

### 3.2. Long Syntax

Long syntax lets you specify both the source and the filename as seen inside the container:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - source: db_password
        target: database_password
      - source: api_token
        target: api_token

secrets:
  db_password:
    file: ./secrets/db_password.txt
  api_token:
    file: ./secrets/api_token.txt
~~~

Inside the `api` container, the application can read:

~~~text
/run/secrets/database_password
/run/secrets/api_token
~~~

The `source` name must match a **top-level secret key**. The `target` name is the filename/path seen by the service, not a command to create a new copy of the secret on the host. If `target` is omitted, the destination name usually defaults to `source`.

**Practical case:** A legacy library expects a credential file named `database_password`, while the platform manages the source under `db_password`. Long syntax lets you map the name without restructuring the source secret store.

### 3.3. `uid`, `gid`, and `mode`: In the Spec, Yet Implementation Must Be Verified

The Compose Specification includes additional attributes in long syntax:

~~~yaml
services:
  api:
    secrets:
      - source: api_token
        target: api_token
        uid: "1000"
        gid: "1000"
        mode: 0440
~~~

The intent is to specify ownership and read permissions of the secret file inside the container. `mode` uses Unix-style octal permissions; write bits are not meant to make a secret mount writable. However:

- **Local Docker Compose with `file`-sourced secrets may use bind mounts**, so `uid`, `gid`, and `mode` are not fully supported/enforced the way a platform secret store managing virtual files does.
- Do not assume the file will have the exact UID/GID/mode from the YAML across every OS or version.
- When an application runs as `USER 1000`, test actual file readability under that exact user; you may need to adjust source file permissions and secret provisioning mechanisms.
- A permission of `0440` does not replace **per-service** granting. Another process in the same container with suitable filesystem permissions can still read the file.

For the lab below, we **do not depend** on `uid`, `gid`, or `mode` to ensure portability. Those options should be tested separately per platform.

### 3.4. A Grant Is Not an Intra-Container Process Isolation Policy

If the `api` service is granted a secret, processes inside the **`api` container** can read the mount path depending on filesystem permissions and the running user. Compose provides no mechanism stating "only process A inside a container can read it, process B in the same container cannot" just from `services.api.secrets`.

Therefore, for untrusted software, grant secrets only to containers whose source code, dependencies, and entrypoints are vetted. Do not mount the Docker socket or run privileged containers unnecessarily; anyone with Docker Engine administrative privileges can inspect or control containers and is not stopped by another service lacking the secret.

## 4. Reproducible Lab: API, Probe, and Auditor

The lab objective is to prove three distinct outcomes:

1. API is granted a **file-based secret** and reads the file without printing its content.
2. Auditor is granted an **environment-based secret** without receiving API's secret.
3. Probe **is granted no secrets at all**, yet can still test API over HTTP on the same network.

This is a self-contained Compose exercise using public images and dummy secrets. No database or private registry is needed to run it.

### 4.1. Project Structure

~~~text
secret-grant-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
└── secrets/
    └── api_token.txt
~~~

Create the secret source file and directory on Linux/macOS/WSL:

~~~bash
mkdir -p secrets
printf 'dummy-api-token-not-for-production\n' > secrets/api_token.txt
~~~

On Windows, you can use an editor to create a UTF-8 file containing a single line with the demo value. Ensure file read permissions fit the Docker Engine and container user; later, when using real credentials, use secure file provisioning / a secret store, restrict permissions, and keep them out of Git.

Create `.gitignore`:

~~~gitignore
secrets/
.env
.env.*
~~~

If the project later includes an image build step, `.dockerignore` excludes sensitive paths from the build context:

~~~dockerignore
secrets/
.git/
.env
.env.*
~~~

`.gitignore` prevents accidental commits, while `.dockerignore` prevents sending files into the build context. **Neither encrypts files on your machine.** Keep secrets in secure storage and do not rely on ignore files as your sole security control.

Prepare the second secret source variable with a dummy value:

~~~bash
export JOB_PASSPHRASE='demo-only-passphrase'
~~~

If using PowerShell:

~~~powershell
$env:JOB_PASSPHRASE = "demo-only-passphrase"
~~~

Keep the variable in the environment of the terminal running the Compose commands. When using real secrets in CI, pull from the runner's secret management tool rather than pasting values directly into commands.

### 4.2. The `compose.yaml` File

~~~yaml
name: secret-grant-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /srv
    command:
      - /bin/sh
      - -ec
      - |
        test -s "$$APP_TOKEN_FILE"
        echo "api: required secret file is readable"
        exec python -m http.server 8000 --bind 0.0.0.0
    environment:
      APP_TOKEN_FILE: /run/secrets/api_token
      APP_MODE: development
    secrets:
      - source: api_token
        target: api_token
    networks:
      - appnet
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    volumes:
      - api_data:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  probe:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        test ! -e /run/secrets/api_token
        test ! -e /run/secrets/job_passphrase
        wget -q -O /dev/null http://api:8000/
        echo "probe: HTTP works; no secret was granted"

  auditor:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - appnet
    secrets:
      - source: job_passphrase
        target: job_passphrase
    command:
      - /bin/sh
      - -ec
      - |
        test -s /run/secrets/job_passphrase
        test ! -e /run/secrets/api_token
        echo "auditor: only the assigned secret is readable"

networks:
  appnet:

volumes:
  api_data:

secrets:
  api_token:
    file: ./secrets/api_token.txt
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

**How to read this configuration:**

| Service | Granted Secret | Ungranted Secret | Why |
|---|---|---|---|
| `api` | `api_token`, mounted as `api_token` | `job_passphrase` | API only needs the token to verify at startup. |
| `probe` | None | Both | Probe only tests HTTP; sharing a network does not confer secret read access. |
| `auditor` | `job_passphrase` from environment source | `api_token` | Only the audit job is granted its own secret source. |

In the `api` service, `$$APP_TOKEN_FILE` **intentionally has two dollar signs**. Compose preserves a single dollar sign for the container's shell so `/bin/sh` resolves `APP_TOKEN_FILE` at runtime. Writing `$APP_TOKEN_FILE` would make Compose attempt host-side interpolation before the container starts.

The script only runs `test -s` and prints a static message; it **does not `cat` or `echo` the secret value**. The HTTP server can serve the `api_data` volume at `/srv`; using a named volume merely illustrates persistent data and does not replace secrets management.

### 4.3. Validate Compose Before Creating Containers

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

`config -q` checks YAML syntax and secret-source support in your current version. `config` shows that `api` has `api_token`, `auditor` has `job_passphrase`, and `probe` has no secret grants.

Do not use `docker compose config` to publish documentation containing real credentials: other `environment`/`args` fields in real projects may be interpolated and printed. In this lab, `JOB_PASSPHRASE` is used purely as a secret source; even so, avoid posting full host output or environment variables to public logs.

If `config` or `up` reports lack of support for the `environment` source, check your Compose version. You can replace `job_passphrase`'s source with a safely created dummy file (`file: ./secrets/job_passphrase.txt`) to continue demonstrating **per-service grants**, and note the support difference. Do not replace it with hardcoded plaintext in the service's `environment`.

### 4.4. Start API and Verify HTTP

~~~bash
docker compose up -d api
docker compose ps -a
docker compose logs --tail=50 api
curl -i http://127.0.0.1:8080/
~~~

Expected behavior if `WEB_PORT` is not overridden:

- API verifies `/run/secrets/api_token` is non-empty, then starts the Python HTTP server.
- Logs contain only `api: required secret file is readable` and server/request info, **no token**.
- The service becomes `healthy` once the healthcheck reaches HTTP on port 8000.
- A host request to `127.0.0.1:8080` returns HTTP `200` and a directory listing of `/srv`; initially the `api_data` volume may be empty.

If the host port was changed via `WEB_PORT`, look it up with:

~~~bash
docker compose port api 8000
~~~

The `8000` argument is the **container-internal** port, and the output returns the published host IP/port. Do not replace `http://api:8000` between containers on the same network with the published host port; those are two separate connection paths.

### 4.5. Check Permissions on API Without Exposing the Token

~~~bash
docker compose exec -T api sh -ec \
  'test -s /run/secrets/api_token && echo "api token is readable"'

docker compose exec -T api sh -ec \
  'test ! -e /run/secrets/job_passphrase && echo "auditor secret not mounted in api"'
~~~

Both commands are expected to exit `0`. The first **only checks** that the file exists and is non-empty; the second checks that API does not have the auditor's secret mounted.

In production environments, do not run `docker compose exec api cat /run/secrets/...` for debugging and paste the output into tickets, terminal recordings, or CI logs. To verify a secret is valid, test the application's authentication behavior or run a check that does not reveal the value.

### 4.6. Run Probe Without Secrets Yet With Network Access

~~~bash
docker compose run --rm -T probe
~~~

Expected output:

~~~text
probe: HTTP works; no secret was granted
~~~

Probe is on the same `appnet` network as API, so it can call `http://api:8000/`. However, probe has no `secrets:`, so it receives neither the `api_token` nor the `job_passphrase` mount under the Compose model.

This is a key demonstration:

**Network connectivity between services and secret file read permissions are two independent decisions.**

A service can communicate with an API over HTTP without having to read the API's internal tokens. Conversely, being granted a secret does not automatically grant network reachability or database query permissions; the target application still requires authentication and authorization.

### 4.7. Run Auditor with an Environment-Sourced Secret

~~~bash
docker compose run --rm -T auditor
~~~

Expected output:

~~~text
auditor: only the assigned secret is readable
~~~

`auditor` is permitted to read `/run/secrets/job_passphrase` and is not granted `/run/secrets/api_token`. The `JOB_PASSPHRASE` value is taken from the environment Compose received, without needing to appear in container logs or command lines.

If the command fails, verify the source variable was exported in **the exact terminal session running Compose** and that your Compose version supports `environment` sources. Do not print the value with `echo "$JOB_PASSPHRASE"` while investigating.

### 4.8. Stop and Clean Up the Project

~~~bash
docker compose down
~~~

This command cleans up containers and networks in the project scope; the named volume `api_data` is normally preserved. If you want to delete **lab data** inside Compose-managed volumes, `down -v` can remove them, so use it only when you accept losing test data.

Note: `down` and `down -v` **are not tools for revoking passwords/tokens**. The source file `./secrets/api_token.txt` stays on the host; `JOB_PASSPHRASE` may remain in the terminal session; credentials may still be valid on the issuing system. For real tokens, revocation/rotation is a separate workflow.

## 5. Comparing Secret Sources and Permission Scopes

### 5.1. A Secret Can Be Granted to Multiple Services, But Each Must Be Specified

For example, both database and API need the same DB access credential, whereas gateway does not:

~~~yaml
services:
  db:
    image: mariadb:11.4
    secrets:
      - db_password

  api:
    image: example/api:dev
    secrets:
      - db_password

  gateway:
    image: nginx:1.27-alpine
    # Do not grant db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

The same secret source is listed in two different services. This behavior is intentional, not "the secret is project-wide so everyone can read it."

Conversely, declaring only:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

when **no service has `services.<name>.secrets`** does not make Compose mount that file into every container.

### 5.2. Granting by Least Privilege

A sensible division of access:

| Service | Permissions Needed | Should Not Be Granted |
|---|---|---|
| `gateway` | Public endpoint config, TLS certificates if gateway actually terminates TLS | MariaDB/Redis passwords, private package registry tokens. |
| `api` | Secrets to connect to databases or third-party APIs it uses | Database root password, unrelated job secrets. |
| `worker` | Queue credentials and services the worker must call | Gateway secrets if unneeded. |
| `db` | Initialization/user passwords, root password if image requires it | External API tokens or build tokens. |
| `smoke-test` | Usually needs no secrets to probe public/internal endpoints | Production credentials just to "make tests convenient." |

If a service only needs public data or non-sensitive settings, use `environment` or `configs` as appropriate; do not grant secrets simply because the source exists.

### 5.3. Secret Read Access Differs from Network and Application Permissions

A container granted a secret can read the **file** per filesystem permissions; that does not ensure it can reach the database if it is not on the same network or a firewall blocks it. Conversely, a service on the DB's network can open TCP to `db:3306` yet still must supply valid credentials and hold proper SQL privileges.

~~~mermaid
flowchart TD
    A["Service needs to call database"] --> B{"Shared network?"}
    B -->|No| C["Configure service.networks<br/>and proper DNS"]
    B -->|Yes| D{"Service granted secret?"}
    D -->|No| E["Grant only required secrets<br/>under services.<name>.secrets"]
    D -->|Yes| F{"App reads right file?"}
    F -->|No| G["Check _FILE / path / read permissions"]
    F -->|Yes| H["Verify authentication, DB privileges,<br/>healthcheck, and query results"]
~~~

A healthy flow must pass every layer: network → secret file → valid credential → business permissions.

## 6. Applying This with MariaDB, Secrets, and Persistent Volumes

With the MariaDB image supporting `*_FILE` variables, you can pass runtime passwords via secret files instead of plaintext in `environment`. Consider this pattern:

~~~yaml
name: database-secret-lab

services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/api:dev
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an **architectural pattern for analysis**, not a verbatim runnable project: `example/api:dev` is an illustrative image, and the API must actually contain code reading `DB_PASSWORD_FILE`; before running, an administrator must create both valid secret files.

Explanation:

- `db` is granted **two** secrets: the app user password and the root password as supported by the MariaDB image.
- `api` is granted **only `db_password`**. The API has no reason to receive the root password; even though it shares a network with the DB, `db_root_password` is not mounted.
- `MARIADB_PASSWORD_FILE`, `MARIADB_ROOT_PASSWORD_FILE`, and `DB_PASSWORD_FILE` contain **paths**, not the passwords themselves.
- `db_data` is a named volume retaining database data across container recreations. It is not a secret store; do not place secret source files inside the DB volume just because both are persistent.
- `depends_on: condition: service_healthy` makes API wait until DB is ready at startup. DB being healthy does not prove all API SQL queries will succeed; proper authenticated tests and retries are still needed.
- Both API and DB share the `backend` network, yet **only services granted a secret receive the corresponding secret file**.

### Secrets and Database Data Have Different Lifecycles

When initializing an empty MariaDB volume, the image uses environment variables and password files to create the required accounts and data. If you change the secret file content on the host later, **an existing initialized database does not automatically change SQL account passwords** just because the container is recreated. You need a rotation procedure: update credentials on the DB side, update the secret file/secret store, redeploy consumers, and test connectivity.

To protect data, maintain independent backups/restores and control `docker compose down -v`: the `-v` flag can delete the project's `db_data` named volume, wiping test data. Preserving the secret files cannot recover deleted database data.

## 7. Distinguishing Secrets, Configs, Environment, and Build Secrets

The chapter covers both **configs** and **secrets** because both deliver configuration files to applications, yet their functions and protection requirements differ.

| Mechanism | Example | When to Use? | What to Avoid |
|---|---|---|---|
| `environment` | `APP_MODE=development` | Non-sensitive runtime settings, features, internal hostnames. | Putting plaintext passwords/tokens directly in configuration. |
| `env_file` | `env_file: ./app.env` | Supplying a set of runtime environment variables to a service. | Confusing with `.env` interpolation; casually sharing files containing secrets. |
| `configs` | Nginx config files, feature settings, non-secret app parameters | Delivering config files to the right services. | Assuming configs store sensitive data with the same protection as secrets. |
| `services.<name>.secrets` | `/run/secrets/db_password` | Delivering per-service scoped runtime secret files. | Over-granting to gateway/probe, logging file contents, treating local files as a vault. |
| `build.secrets` | `RUN --mount=type=secret,id=npmrc` | Dockerfile needs a token to install dependencies during **build**. | Expecting build secrets to appear automatically when the container runs. |
| `build.ssh` | `RUN --mount=type=ssh` | Needing an SSH agent to access private Git during build. | Copying private keys into image layers. |
| `volumes` | `db_data:/var/lib/mysql` | Retaining long-term data or sharing files as needed by the app. | Using a volume to store passwords as a default "secret manager." |

Example using the same secret concept across two separate stages:

~~~yaml
services:
  api:
    build:
      context: .
      secrets:
        - npmrc
    secrets:
      - db_password

secrets:
  npmrc:
    file: ./secrets/npmrc
  db_password:
    file: ./secrets/db_password.txt
~~~

- `build.secrets: [npmrc]` supplies `npmrc` to the **Dockerfile build**. The Dockerfile must use `RUN --mount=type=secret,id=npmrc` in the step that needs it.
- `services.api.secrets: [db_password]` grants `db_password` to the **running container**.
- Both must have corresponding top-level sources; sharing the top-level section does not erase the build/runtime boundary.
- The Dockerfile cannot see `db_password` during build because it is only granted at runtime; conversely, API runtime cannot see `npmrc`.

### When to Use `configs`?

Server configurations such as Nginx `default.conf`, non-sensitive feature flags, or config descriptor files can be delivered via `configs` when supported appropriately by the platform. `configs` and `secrets` share the concept of per-service grants, yet data protection criteria, backing stores, and per-environment security guarantees must not be equated.

If a config file mixes public URLs and an access token, it is best to separate the token into its own secret so the config file only contains **a path/reference**, or have the app read the token via a secret file instead of treating the entire file as non-sensitive config.

## 8. Managing File Permissions: Why Does `permission denied` Still Happen?

Even with `services.api.secrets` properly declared, an application may fail to read a secret in these cases:

1. **The host source file is unreadable by Docker/daemon.** With file sources, host filesystem policies, rootless Docker, Docker Desktop, or remote engines can affect mounts.
2. **The application runs as a user without read permission on the mounted file.** Long syntax intends to control `uid`, `gid`, and `mode`, yet local Compose file-backed secrets have enforcement limits.
3. **The service reads the wrong path.** For instance, `target: database_password` while the code tries to open `/run/secrets/db_password`.
4. **The file is mounted but empty.** `test -e` checks existence, whereas `test -s` checks non-emptiness. Empty credentials can cause database authentication failures.
5. **The app does not support `_FILE`.** Setting `MY_PASSWORD_FILE` in `environment` creates no new behavior unless the entrypoint/application is coded to read it.
6. **Platform rules differ.** Windows containers, remote builders, Swarm, and certain secret drivers have different paths, ownership, and implementation mechanisms.

### How to Check Without Exposing Contents

Use a command returning only success/failure:

~~~bash
docker compose exec -T api sh -ec \
  'test -r /run/secrets/api_token && test -s /run/secrets/api_token && echo "readable"'
~~~

If it fails, inspect permission metadata within allowed limits rather than printing file contents. In images with the relevant tools, you can check the current user with `id` and file status with `ls -l` or `stat` (note that filenames can also be sensitive in some environments). Do not run `chmod 777` just to "make it work."

Also avoid trying to `chmod` a mounted file inside the container as a default fix: secret files are typically mounted read-only and permission changes may not be supported. Fix the source, driver, or grant configuration and verify under the actual executing service/user.

## 9. Common Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| Compose reports secret `api_token` is undefined | Service declares `secrets: [api_token]` but top-level source is missing or misspelled. | Compare `services.api.secrets` and `secrets.api_token`. |
| Top-level secret exists but container cannot see file | Secret not granted in `services.<service>.secrets`. | Check the effective model and test `test -e` inside the service needing access. |
| `file: ./secrets/api_token.txt` errors on `up` | File missing, path resolved against wrong project directory, or invalid mount permissions. | Check directory, path, file permissions, and Docker context. |
| `environment: JOB_PASSPHRASE` does not work | Variable not passed to Compose process or version/deployment mode lacks environment source support. | Check env source in runner/terminal without printing values, Compose version, and config. |
| `external: true` cannot find secret | Platform lacks a secret of that name or local Compose does not support that external backend. | Check platform docs/capabilities; do not assume Swarm secrets work in local `up`. |
| API reads `/run/secrets/db_password` but target differs | Long syntax changed the destination name. | Check `target` and use the matching path in application configuration. |
| `permission denied` even though file exists | User/UID/GID, source permissions, or local bind mount limitations. | Test reading as the executing user; check host permissions and platform. |
| Secret exists in `api` but not in `gateway` | This may be the **intended design** if gateway was not granted it. | Review requirements and grants; do not blindly grant secrets to all services. |
| Image does not recognize `PASSWORD_FILE` variable | App/entrypoint does not support this convention. | Check image documentation or update code to read the file; do not assume Compose translates `_FILE` into password content. |
| Secret just updated yet app still fails auth | App caches credentials, target system not rotated yet, or service not properly reloaded/recreated. | Check rotation steps on both server and consumer sides, plus safe logs/healthchecks. |
| `docker compose config -q` passes yet API fails to start | Valid YAML parsing does not prove source files, permissions, and file-reading code work. | `docker compose ps -a`, `logs api`, and non-disclosing file readability check. |
| CI logs leak token | Debug script prints variables, `cat`s file, echoes commands, or prints interpolated environment. | Prevent data printing, restrict logs/artifacts, revoke exposed credential, and audit storage locations. |

### Quick Investigation Flow

~~~mermaid
flowchart TD
    A["Service cannot use secret"] --> B["docker compose config:<br/>top-level and service grants"]
    B --> C{"Valid secret source?"}
    C -->|No| D["Check file / environment /<br/>external platform support"]
    C -->|Yes| E{"Mount file exists<br/>in right service?"}
    E -->|No| F["Check secrets list,<br/>source, target, and deployment mode"]
    E -->|Yes| G{"Process can read file?"}
    G -->|No| H["Check user, permissions,<br/>path, and uid/gid/mode limits"]
    G -->|Yes| I["Check app _FILE support,<br/>credential validity,<br/>and target service auth"]
~~~

Asking questions layer by layer is more effective than blindly swapping credentials: model → source → grant → mount → permission → application → target system.

## 10. Changing, Rotating, and Revoking Secrets

Declaring `secrets` is only **a way to deliver a secret into a container**, not a complete credential lifecycle management system.

### 10.1. When Changing Secret Content

Some local Compose source files may reflect file content updates immediately in the mount, whereas other deployments use snapshots or immutable secret objects; applications may also read credentials only once at startup.

Therefore, **do not assume** editing the source file makes the application use the new password immediately. In real environments:

1. Identify which secret source is used and record its version.
2. Provision a new credential via the source system/secret store.
3. Update the **target** service (database, third-party API, queue) to accept the new credential with minimal disruption.
4. Reload or recreate consumer containers when the application needs to re-read the file.
5. Test authentication and application behavior, checking logs/healthchecks for leaks.
6. Revoke the old credential once no consumers still need it.

If a production password ever appeared in logs or Git, merely removing the line from YAML is **not enough**; revoke/rotate it and remediate old copies according to security policy.

### 10.2. `docker compose down` Is Not Secret Revocation

When running:

~~~bash
docker compose down
~~~

Compose cleans up project containers and networks. It **does not delete source files on the host**, revoke tokens at the provider, clear environment variables in your terminal, or wipe backups containing credentials. For external secrets, retention and deletion belong to the provisioning platform, independent of `down`.

### 10.3. Never Expose Tokens in Tests, Logs, and Artifacts

Example you should never write in CI:

~~~bash
docker compose exec -T api cat /run/secrets/api_token
~~~

Likewise, do not print secrets with `echo`, attach full `printenv`, or enable `set -x` in shells handling credentials.

Prefer a **non-disclosing** check:

~~~bash
docker compose exec -T api sh -ec \
  'test -s /run/secrets/api_token && echo "secret present"'
~~~

This result only proves the mounted file has content, **not that the value is correct** or that the application authenticates successfully. For functional verification, perform a real request/transaction and log only the status code or a non-sensitive summary.

## 11. Verification Checklist for a Multi-Service Stack

Before handing off a Docker Compose project containing an API, database, worker, gateway, and secrets:

| Item to Check | Tool / Method | Passing Criterion |
|---|---|---|
| Every secret has a clear source | Inspect top-level `secrets` | No plaintext passwords, no confusing duplicate source names. |
| Source is supported | `docker compose version`, `config -q`, test on target platform | Not relying on syntax that only works in another environment. |
| Minimal service grants | `docker compose config` | API/DB/worker receive only the secrets they strictly need. |
| Host source files are secure | Verify file existence, permissions, and Git/CI policy | Secrets uncommitted; permissions not overly broad. |
| Application knows how to read the file | Image docs/app code, test `_FILE` | Path and reading logic align with `target`. |
| Container can read the file | `exec -T ... test -r`, `test -s` | Correct service/user, without printing secret content. |
| Ungranted services have no mount | `run --rm -T probe` or equivalent check | Sharing a network does not automatically grant secrets. |
| Business connectivity works | Healthcheck, HTTP request, DB query, job integration test | Credentials are actually valid and dependencies are ready. |
| Persistent data | Named/external volume, read/write/restore test | Do not confuse secrets with durable data storage. |
| Rotation and revocation | DBA/platform/security procedure | Know how to replace credentials without leaks or loss of recovery. |
| Properly scoped cleanup | `docker compose down` and dedicated admin procedures | Do not accidentally wipe data volumes or production secret files. |

Note that `docker compose config -q` validates only the model, not whether containers have runtime file permissions or whether credentials authenticate successfully. On new deployments, combine **configuration + runtime + real transactions**.

## 12. Hands-On Exercises

### Exercise A — Grant Secret to API But Not Gateway

Starting from this configuration:

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine

  api:
    image: example/api:dev

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Add a short-syntax grant **only under `api`**, and state the default secret file path inside a Linux container.

**Reference answer:**

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine

  api:
    image: example/api:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Passing criteria: Gateway does not automatically receive `/run/secrets/api_token` because it is not in the grant list. The image name `example/api:dev` is illustrative; running it requires a real image whose application reads the secret.

### Exercise B — Convert Short Syntax to Long Syntax

Given the service:

~~~yaml
services:
  worker:
    image: alpine:3.20
    secrets:
      - job_passphrase

secrets:
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

Convert the grant to long syntax with `source: job_passphrase` and `target: worker_passphrase`. Identify the file path the worker will read.

**Reference answer:**

~~~yaml
services:
  worker:
    image: alpine:3.20
    secrets:
      - source: job_passphrase
        target: worker_passphrase

secrets:
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

The expected path inside a Linux container is `/run/secrets/worker_passphrase`. Changing `target` alone does not create a `WORKER_PASSPHRASE` environment variable or update application scripts automatically.

### Exercise C — Observe Permission Boundaries in the Lab

Create the project from section 4 and run:

~~~bash
docker compose up -d api
docker compose run --rm -T probe
docker compose run --rm -T auditor
docker compose exec -T api sh -c 'test ! -e /run/secrets/job_passphrase'
~~~

**Passing criteria:** `probe` reaches API via DNS `api` without any secret mount; `auditor` has `job_passphrase` without `api_token`; API receives only its own secret. Explain why **network membership** does not automatically confer a **secret grant**.

### Exercise D — Spot Password Exposure Risks

A teammate writes:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_ROOT_PASSWORD: "super-secret-value"
~~~

Convert the design to use `MARIADB_ROOT_PASSWORD_FILE` and a `file`-sourced secret, and list additional steps to protect source files and verify the application. Do not put real values in Git or logs. If the database already has a data volume, explain why updating the secret file does not automatically change the root password in the database.

### Exercise E — Understand Limits of `external: true`

Suppose a project has:

~~~yaml
secrets:
  external_api_key:
    external: true
    name: organization_external_api_key
~~~

List the prerequisites before running: the platform has a suitable secret backend, the secret already exists, the Compose implementation supports external references, the service is granted the secret, and the app knows how to read the file. Clearly explain why a standard local Docker Engine or simply running `docker secret create` in Swarm is not enough to **automatically guarantee** `docker compose up` consumes that secret.

### Exercise F — `permission denied` with a Non-Root Process

Suppose an image runs `USER 1000` and the code reads `/run/secrets/api_token` yet receives a permission error. Propose a diagnostic sequence: check `target` path, source file permissions, actual container user/UID, local Compose support for `uid`/`gid`/`mode`, and then adjust according to infrastructure policy.

**Passing criteria:** Do not pick `chmod 777` or printing the secret file for debugging as default fixes.

### Exercise G — Plan Rotation for API and Database

Design a procedure to replace `db_password` in a MariaDB + API stack, including steps: provision new credential, update login credential on the DB side, update secret source, roll out/recreate the right consumers, verify queries, revoke old credential, and roll back on failure. State clearly where Compose helps with file mounting and where DBA/platform/security responsibilities lie.

## Review Questions

1. Why does merely declaring `secrets: {api_token: ...}` at the top level not allow the `api` container to read the secret?
2. How do `file`-sourced secrets and `environment`-sourced secrets differ in where they pull data? Does an `environment` secret source mean the same thing as `services.api.environment`?
3. If `gateway` shares a network with `api`, can `gateway` automatically open `/run/secrets/api_token`? Why or why not?
4. What is the difference between short syntax and long syntax in `services.api.secrets`?
5. What does the `target` option change? Does it create a new credential or a new environment variable?
6. Why must `uid`, `gid`, and `mode` be verified in practice with file sources in local Docker Compose?
7. When is `external: true` appropriate, and what must be confirmed before using it outside Swarm?
8. Why is setting `DB_PASSWORD_FILE` in `environment` insufficient if the image does not support reading that file?
9. At what stage of the image/container lifecycle do `build.secrets` and `services.api.secrets` differ?
10. Does `docker compose config -q` exiting `0` guarantee the application can read the secret and authenticate successfully?
11. If you replace the password file while MariaDB is using a named volume with existing data, what must you do to actually update the credential?
12. After `docker compose down`, are the host secret file and the credential on the target service automatically revoked or deleted?

**Key takeaway:** In Docker Compose, **top-level `secrets` defines sources**, while **`services.<service>.secrets` grants permissions**. Use `file` or `environment` when supported by the platform; use `external` only after verifying the corresponding backend. Each service should receive only the secrets it needs, applications must actively read mounted files, and real read permissions must be verified inside the container. Secrets help isolate credentials, but they do not replace source-file security management, rotation, business-level authorization, network isolation, backups, and operational procedures.
