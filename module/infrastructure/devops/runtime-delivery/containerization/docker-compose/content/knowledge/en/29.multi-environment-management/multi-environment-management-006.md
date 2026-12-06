# Verifying the Effective Configuration Before Running on the Target Host

## 1. A Valid Compose File Does Not Guarantee the Target Host Will Run Correctly

Suppose a development team is preparing to deploy an API along with PostgreSQL using Docker Compose. On a laptop, `docker compose up -d` works. Before running on the staging server, the team switches an `.env` file and adds `compose.staging.yaml`. Every YAML file looks valid, yet actual behavior may differ from expectations:

- The API publishes port `0.0.0.0:8000` because an older override still defines `ports`.
- The service receives `APP_ENV=development` because a shell variable overrides the value in `--env-file`.
- The `./config/app.txt` bind mount points to a file that **does not exist on the Docker daemon host**.
- The command uses the wrong `-p`, causing PostgreSQL to attach **another project's named volume** or initialize a fresh cluster.
- The secret file interpolates to a valid path, yet the file is missing or unreadable.
- `image: myapp:release` on the target host points to a different version than the tested image.
- A service is excluded by active profiles, or a profiled migration job runs unexpectedly.
- A container already exists from a prior deployment; `restart` does not apply new environment variables, mounts, or images.

**Verifying the effective configuration** means checking **the final Compose model** produced by the exact file set, variable sources, project name, and profiles, and then validating those assumptions against **the target Docker host** before bringing the system up.

This lesson, **"Verifying the Effective Configuration Before Running on the Target Host"**, belongs to the **Multi-environment Management** chapter of the **DEVOPS_DOCKER_COMPOSE** module. In this module, Docker Compose is used to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks, building reproducible dev/integration-test stacks and handling dependencies, secrets, persistent data, and runtime incidents. Consequently, preflight must check **operational correctness**, not merely YAML syntax.

**After this lesson, you can:**

1. Distinguish Compose source files, post-merge/post-interpolation models, running container configurations, and target host capabilities.
2. Use `docker compose config --quiet`, `config`, and `config --format json` to confirm final values.
3. Lock down `-f`, `--env-file`, `-p`, profiles, working directory, and Docker context per environment.
4. Inspect bind mount sources/targets, secret files, published ports, networks, named volumes, and image/build platforms.
5. Know which errors `config` catches and what can be verified only on the target host.
6. Run a Python HTTP + PostgreSQL lab with a base config and staging/production overlays; **start only simulated staging** after preflight.
7. Design automated CI/CD gates: valid model, passing security policies, verified paths/secrets, exact image version, rollback plan, and host confirmation.
8. Avoid dangerous actions such as changing volume sources, targeting the wrong project, or running `down --volumes` when only diagnosing configuration.

> **Safety boundary:** This lesson does not deploy directly to a production host. All `up`, `exec`, or `down` commands in the lab apply solely to a test project with confirmed ownership. A passing `config --quiet` **is not** deployment authorization or a guarantee that data will remain untouched.

## 2. Three Kinds of "Valid Configuration" to Separate

### 2.1. Valid source YAML

Example:

```yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_ENV: "${APP_ENV:-development}"
```

Valid YAML that Compose can parse is a **necessary condition**. Yet `${APP_ENV:-development}` can evaluate differently across a dev machine, CI, and a staging host.

### 2.2. Effective Compose model for a given context

When running:

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config
```

Compose reads **the exact selected files**, interpolates variables according to environment and precedence rules, merges configs, resolves paths, and outputs the final model. This is the model to inspect for each environment.

Do not take output from:

```bash
docker compose -f compose.yaml config
```

and treat it as representative of deploying **base + staging**. Two invocations can differ in environment, overrides, project name, profiles, and paths.

### 2.3. Actual containers and target host

A valid model can still fail because:

- Docker Engine on the target host is stopped, out of disk space, or lacks support for the expected platform/image.
- The host port is already in use.
- The registry is unreachable or credentials/pull policy are wrong.
- A bind mount source resolves on the CLI machine but does not exist on the Docker daemon host.
- The volume already contains unexpected data.
- A secret is granted in Compose yet the container process cannot read it or the app misuses it.
- PostgreSQL is not ready, healthcheck is misconfigured, or migrations are incomplete.

Therefore two separate check gates are needed:

```text
Preflight A: Is the Compose model right?
    |  -- config --quiet / config JSON / policy assertions
    v
Preflight B: Are the target host and data ready?
    |  -- Docker context, paths, volumes, ports, images, secrets, backups
    v
Controlled execution
    |  -- pull/build, up, health, tests, logs, rollback decision
    v
Verify runtime matches expected model
```

**Key takeaway:** `docker compose config` needs no running containers; `docker inspect` describes only containers **already created**. Both complement each other and neither replaces the other.

## 3. Locking Down Context: Which Command Produces Which Model?

### 3.1. Six inputs to record

| Input | Example | What happens if environments differ |
| --- | --- | --- |
| Working directory | `/srv/apps/orders` | `--env-file` or CLI file paths are not found |
| File set and `-f` order | `compose.yaml` then `overlays/compose.staging.yaml` | Ports, mounts, environment, or commands merge differently |
| Variable sources | `--env-file env/staging.env` and shell env | Changes image tag, secret path, port, or feature flags |
| Project name | `-p orders-staging` | Containers/networks/named volumes change identity |
| Profiles | `--profile migration` or none | Different services/jobs start |
| Docker context/daemon | `docker --context staging-vm ...` | Containers, volumes, ports, and host bind paths reside on a different host |

You do not need a profile or override for every case; what matters is **putting every choice that alters the outcome into a reproducible command**, rather than implicitly depending on whichever laptop shell is open.

### 3.2. `-f` commands must stay consistent from `config` to `up`

Select a model for staging:

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet
```

If afterward you run:

```bash
docker compose -p orders-staging up -d
```

that second command may use **a different default file set**, not the model just validated. In real execution, pass **the exact same `-p`, `--env-file`, `-f`, file order, and profiles**, or use an audited wrapper to prevent parameter drift.

### 3.3. `--project-directory` and base file order

With multiple `-f` flags, relative paths inside Compose files are resolved according to **the base file** (usually the first file) and project directory. `--project-directory` can alter the resolution context. Do not flip file order merely to make an override "win" without considering path consequences.

Example:

```text
repo/
  compose.yaml
  config/staging.txt
  overlays/compose.staging.yaml
```

Inside `overlays/compose.staging.yaml`, `./config/staging.txt` does not automatically mean `overlays/config/staging.txt`. Inspect the resolved source path via `docker compose ... config`, rather than inferring from where the override sits in an editor.

### 3.4. Profiles do not imply every service has run

A service with:

```yaml
services:
  migrate:
    profiles: ["migration"]
    image: example/migration-tool:1.0
```

may exist in the **Compose definition** yet not be created by a default `up` if the profile is inactive. Conversely, passing `--profile migration` or targeting the service directly can run it.

**Inspect both the definition and the set of services that will start.** `docker compose config --services` (depending on version) helps list services in the model, yet should not be treated alone as proof of running processes. Cross-check profiles, targets, and the actual `up` command.

## 4. Reading the Effective Model With `docker compose config`

### 4.1. Quick check without printing the entire config

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet
```

If the model is invalid, the command returns a non-zero exit code. It can catch:

- YAML syntax or Compose schema errors.
- Missing/empty required variables via `${VAR:?message}`.
- Certain env file/config source errors at resolution time.
- Wrong field types or invalid resource references.

It **does not** prove a host port is free, a mount exists on a remote daemon, an image can be pulled, or a database is migrated.

### 4.2. Inspect merged and interpolated YAML

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config
```

Read key fields:

- `services.*.image` and `build`: image name/tag, build context/Dockerfile.
- `environment`, `env_file`: resolved runtime variables.
- `ports`: host IP, published port, container target, and protocol.
- `volumes`: **type, source, target, read-only**, and volume names.
- `secrets/configs`: file/target, and which services are granted access.
- `networks`, `depends_on`, `healthcheck`, `profiles`.
- `restart`, `user`, `read_only`, `privileged`, `cap_add`, `network_mode`, and sensitive operational permissions if present.

Output may reorder keys relative to source files or expand paths to absolute paths. That is not an error; compare **the meaning of values**.

### 4.3. JSON output for automated policy checks

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json
```

On a runner with `jq`, you can assert conditions such as:

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json |
  jq -e '.services.api != null and .services.db != null'
```

**Never output raw JSON to public artifacts/logs.** `config` can contain environment values, secret paths, or infrastructure details that must not be shared. CI should use `--quiet` or print only policy pass/fail results to stdout.

### 4.4. Other helpful options

Depending on the Docker Compose V2 version, `docker compose config --help` may offer:

| Option | Diagnostic value |
| --- | --- |
| `--services` | Lists service names in the model |
| `--images` | Lists image references in the model; **does not** prove images are pulled |
| `--profiles` | Inspects profile names |
| `--format json` | Input for structured assertions |
| `--environment` | Inspects variable sources used for interpolation when supported |
| `--no-interpolate` | Inspects uninterpolated expressions during debugging |
| `--no-path-resolution` | Inspects unresolved paths during debugging |

Never use `--no-interpolate`/`--no-path-resolution` output as the final deployment model. For real deployment decisions, return to default `config` with the exact selected inputs.

## 5. Variable Interpolation: Right File, Wrong Value Is a Very Common Bug

### 5.1. Distinguish interpolation sources from container environment

Three easily confused mechanisms:

```yaml
services:
  api:
    image: "myorg/api:${RELEASE_TAG:?RELEASE_TAG required}"
    env_file:
      - ./runtime/api.env
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV required}"
```

- `--env-file env/staging.env` is a variable source **for Compose CLI to interpolate YAML**.
- `env_file: ./runtime/api.env` is an environment source **for the service container**.
- `environment` declares container environment directly; matching keys normally take precedence over `env_file`.

Putting `RELEASE_TAG` only in a service's `env_file` **is not a reliable way for Compose to interpolate `image:${RELEASE_TAG}`**. Likewise, setting `APP_ENV` only in the shell does not inject it into a container unless the service references it.

### 5.2. Unset vs. empty

| YAML syntax | Variable unset | Variable set to empty string |
| --- | --- | --- |
| `${X}` | Empty, may warn | Empty |
| `${X:-fallback}` | `fallback` | `fallback` |
| `${X-fallback}` | `fallback` | Empty |
| `${X:?required}` | Fails preflight | Fails preflight |
| `${X?required}` | Fails preflight | Empty |
| `$$X` in Compose command | Preserves `$X` for container shell | Not interpolated by Compose |

Sensitive or target-determining variables like `APP_ENV`, `RELEASE_TAG`, `DB_PASSWORD_FILE`, and `CONFIG_FILE` should normally use `:?` when **empty strings must be rejected**.

### 5.3. Shell can override env files

Suppose:

```dotenv
# env/staging.env
APP_ENV=staging
RELEASE_TAG=staging-001
```

Yet a CI runner or personal shell exports `APP_ENV=development`. Under Compose interpolation source precedence, shell variables can beat file values. Hence `--env-file` **does not isolate you from the shell environment**.

Preflight should sanitize inputs or run in a managed runner environment rather than assuming "the staging file is definitely being used."

In bash/zsh, inspect **only presence state** for sensitive variables:

```bash
if [ "${APP_ENV+x}" = x ]; then
  printf '%s\n' "APP_ENV is set"
else
  printf '%s\n' "APP_ENV is unset"
fi
```

For **non-sensitive** variables, inspect values via `config`. Never print full `env` or `docker inspect .Config.Env` into CI logs when secrets exist.

### 5.4. Escape `$$` when the container shell must read a variable

```yaml
services:
  worker:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        message="inside-container"
        printf '%s\n' "$$message"
```

`$$message` in Compose YAML preserves `$message` for the container's shell. Writing `$message` causes Compose to attempt host interpolation, altering the command before the container starts.

Conversely, inside a shell script `deploy.sh` running **outside YAML**, use `$message` normally; do not copy double-dollar escaping from Compose commands into shell scripts.

## 6. Merging Multiple Files: Final Output Is Not a Copy of the Override

Suppose base has:

```yaml
services:
  api:
    environment:
      APP_ENV: base
      LOG_LEVEL: info
    ports:
      - "127.0.0.1:18080:8000"
```

And overlay has:

```yaml
services:
  api:
    environment:
      APP_ENV: staging
      FEATURE_FLAG: "0"
    ports:
      - "127.0.0.1:28080:8000"
```

After merging:

- `APP_ENV` becomes `staging`; `LOG_LEVEL=info` from base remains; `FEATURE_FLAG=0` is added.
- Both port mappings have **different published ports**, so never assume the old mapping was removed. Compose applies uniqueness rules to `ports`.
- `volumes` mounts merge with uniqueness by target; an overlay can replace a source mount sharing the same target.
- `command`/`entrypoint` and certain other fields have special rules rather than simple text concatenation.

**Safe design:** Never declare host ports or personal bind mounts in base if needed by only one environment. Put them in the proper overlay; for fields needing resets, use supported Compose mechanisms and **always read the final model**.

### 6.1. Interpolation occurs per file before merging

If base uses:

```yaml
environment:
  APP_ENV: "${APP_ENV:-base-default}"
```

and overlay uses:

```yaml
environment:
  APP_ENV: "${APP_ENV:-staging-default}"
```

when `APP_ENV` is unset, the final value from the overlay is `staging-default`; when the shell exports `APP_ENV=production`, both files interpolate that value. Do not treat the final value as dependent solely on merge order without checking **variable sources prior to merging**.

### 6.2. Production configuration must have a "difference policy"

Example permitted differences:

| Field | Staging | Production |
| --- | --- | --- |
| `APP_ENV` | `staging` | `production` |
| `RELEASE_TAG` | Release candidate tag | Approved digest/tag |
| `ports` | Staging loopback port | Production loopback port / proxy |
| `secrets` | Staging secrets | Production secrets |
| `db_data` | Staging project named volume | Production project persistent DB volume |
| `restart` | May be `"no"` in lab | Chosen per operational policy |
| `healthcheck` | Measures readiness accurately | Measures readiness accurately with alerts |
| `debug` | May include filtered test info | Never accidentally enables sensitive debugging |

**List all intentional differences.** If `config` contains an unlisted difference such as `privileged: true`, host root bind, public port, or shared data volume, do not deploy until the reason is verified.

## 7. Paths: The CLI Host Is Not Necessarily the Engine Host

### 7.1. Four path groups to distinguish

| Path | Example | Where is it / how does it resolve? |
| --- | --- | --- |
| Compose file | `-f overlays/compose.staging.yaml` | CLI looks up relative to working directory |
| CLI env file | `--env-file env/staging.env` | Usually relative to CLI working directory |
| Source in Compose | `source: ./config/staging.txt` | Resolves relative to base/project directory when merging `-f` |
| Target in container | `/run/app/message.txt` | Path **inside the container** |
| Bind mount at runtime | Resolved host source | Docker Engine must access it on the **daemon host** |
| Named volume | `db_data:/var/lib/postgresql/data` | Managed by Docker Engine, usually namespaced by Compose project |

With a Docker context pointing from a laptop to a VM, `config` can produce an absolute source path on the laptop while the daemon on the VM has no such path. Remote bind mounts must be designed intentionally: files exist **where the Engine expects**, paths make sense, and permissions are properly granted.

### 7.2. Do not confuse bind mounts with named volumes

```yaml
volumes:
  - ./data:/var/lib/app  # host directory bind
```

differs from:

```yaml
volumes:
  - data:/var/lib/app    # named volume
```

Omitting `./` can send data into a different named volume instead of the expected host folder. Changing `-p` also changes the default named volume name. **Do not conclude "Docker deleted the data" just because a new container lacks files**; check current mount sources/volumes first.

### 7.3. Avoid accidentally auto-creating host directories

For pre-provisioned required config files:

```yaml
volumes:
  - type: bind
    source: ./config/staging.txt
    target: /run/app/message.txt
    read_only: true
    bind:
      create_host_path: false
```

`create_host_path: false` prevents auto-creating a directory when the host source is missing. Still verify that the source is a **file**, target type matches, parent directory exists in the image, and container user has read access.

Never create empty files or run `mkdir` hastily just to get `up` past path errors, especially for database paths, TLS certificates, or secrets.

### 7.4. Secret files and bind sources have different lifecycles

`secrets.*.file` points to the file Compose uses to provision a secret per environment. It is **not identical** to an arbitrary host bind mount. With a remote Docker context, check how your Compose/runtime version handles file-backed secrets and delivery/read permissions; never assume local files automatically appear on a remote daemon.

For production, controlled secret manager/runner provisioning is far more appropriate than hardcoding secrets into YAML or leaking them via logs.

## 8. Checking the Target Host: What `config` Cannot Confirm

### 8.1. Choose the right Docker context

`docker context show` prints the CLI session's default context. When targeting a remote context, specify it explicitly when querying the host:

```bash
docker --context staging-vm info
docker --context staging-vm ps
```

`staging-vm` is just an example context name; do not assume it already exists. **Never call `docker context use` casually in a shared shell** because it changes the default context for subsequent commands.

Once authorized to deploy, management commands should use **the same context**:

```bash
docker --context staging-vm compose \
  -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  up -d
```

Run the final command only after confirming permissions/host and completing preflight. In the lab later, we run on the local Docker context, not a production host.

### 8.2. Host checklist before creating containers

| Item | Question to answer |
| --- | --- |
| Docker daemon | Does context point to the right permitted VM/host/cluster? Is Engine running? |
| OS/architecture | Does the host run Linux containers? Does the image match CPU architecture? |
| CPU/RAM/disk | Are resources sufficient for images, volumes, DB init, logs, and backups? |
| Registry/network | Can the host pull the exact image/digest, with valid credentials and TLS? |
| Published ports | Are required host IPs and ports free of other processes/containers? |
| Bind mounts | Do sources exist on the right daemon host, with right type and permissions? |
| Named volumes | Which volumes exist? Is there old data? Does the actual name change with project? |
| Secrets | Are files/secrets provisioned per environment with right service read access? |
| Network | Do app/DB use proper service DNS, and do external networks exist and allow access? |
| Runtime policy | Do `privileged`, `user`, `read_only`, `cap_add`, and `restart` match policy? |
| Database | Have backups, migrations, data compatibility, readiness, and rollback been addressed? |

**Do not assume `docker compose config` checked every row in this table.** Many rows can be checked only via host/registry access and operational procedures.

### 8.3. Image tags, digests, and builds

`config --images` lists image names in the model; it **does not verify** which digest a tag points to in the registry or whether the image exists on the host. For production:

- Prefer immutable image references via **digests built/tested/approved** under policy.
- Verify architecture/platform, registry, and provenance/signing if enforced by the organization.
- Record digest/image ID before and after rollout.
- Never use `latest` or mutable tags as proof of reproducibility.

In the lab we use `build: ./app` and tag by `RELEASE_TAG` so it runs standalone on a learner's machine. This is a **learning exception**. In real deployments, typically build/test/push images in CI and pull the exact artifact on the target host; never build an uncontrolled image on a production server.

### 8.4. Dry-run execution plan is not absolute verification

Some Compose V2 versions offer `--dry-run` on certain commands, for example:

```bash
docker compose --dry-run up -d
```

Check `docker compose --help`/version for support and limits. Dry-run is useful to **preview the execution plan**, yet cannot guarantee all ports/secrets/images/volumes remain valid at execution time, and does not replace smoke tests or data change approvals.

If dry-run and the actual deployment use **different file sets/envs/contexts/projects**, the dry-run output provides no valid evidence for the real rollout.

## 9. Lab: Two Environments, One Base Config, One Test Host

The lab creates a Python HTTP API and a PostgreSQL instance. Both environments share a **base Compose** while differing in env sources, secrets, host config files, host ports, and project names:

| Component | Test staging | Simulated production |
| --- | --- | --- |
| Override file | `overlays/compose.staging.yaml` | `overlays/compose.production.yaml` |
| CLI env file | `env/staging.env` | `env/production.env` |
| Project name | `preflight-staging` | `preflight-production` |
| `APP_ENV` | `staging` | `production` |
| `RELEASE_TAG` | `stg-001` | `prd-001` |
| Host HTTP port | `127.0.0.1:18088` | `127.0.0.1:18089` |
| Config bind source | `./config/staging-message.txt` | `./config/production-message.txt` |
| DB secret file | `./secrets/staging-db-password.txt` | `./secrets/production-db-password.txt` |
| DB volume | `preflight-staging_db_data` (typical) | `preflight-production_db_data` (typical) |
| Runtime | **Allowed to run only if preflight passes** | **Model check only, no `up`** |

**Important:** "Production" here is **the name of a simulated configuration** in the learning directory. Passwords and image tags in the lab are not real production details. You **must never** use lab commands to deploy to a production server.

### 9.1. Requirements

- Working Docker Engine/Compose V2; use **an intentional local Docker context** for the lab.
- Ability to pull `python:3.12-alpine` and `postgres:16-alpine`.
- Port `18088` on `127.0.0.1` on the test Docker host is free.
- Permission to create new files, directories, test images, networks, and named volumes on the test Engine.
- Use project name `preflight-staging` only if it does not belong to an existing stack/data; if already in use, pick a dedicated lab name and use it consistently.
- Do not use external volumes/databases, never access production, never use real credentials.

### 9.2. Directory tree

```text
target-preflight-lab/
├── compose.yaml
├── .gitignore
├── app/
│   ├── Dockerfile
│   └── server.py
├── config/
│   ├── staging-message.txt
│   └── production-message.txt
├── env/
│   ├── staging.env
│   └── production.env
├── secrets/
│   ├── staging-db-password.txt
│   └── production-db-password.txt
└── overlays/
    ├── compose.staging.yaml
    └── compose.production.yaml
```

From a new lab directory, in bash/zsh:

```bash
mkdir -p app config env secrets overlays
```

In PowerShell, create directories using File Explorer or `New-Item -ItemType Directory`. Most Compose commands run identically across OSes when written on one line; `\` line continuations are bash/zsh syntax and **not** usable directly in PowerShell.

### 9.3. `.gitignore` file

```gitignore
secrets/
*.dump
artifacts/
```

`.gitignore` reduces accidental commits yet **does not encrypt**, remove previously committed data, or block users with filesystem read access. Real CI/prod needs a secret store, ACLs, log redaction, and rotation.

### 9.4. Two config files for host bind mounts

`config/staging-message.txt`:

```text
STAGING-ONLY-CONFIG
```

`config/production-message.txt`:

```text
PRODUCTION-MODEL-ONLY
```

These are mock text files. We will inspect **different source paths in the model**; the staging API reads `STAGING-ONLY-CONFIG` after starting. No production container will be started.

### 9.5. Two CLI env files

`env/staging.env`:

```dotenv
APP_ENV=staging
RELEASE_TAG=stg-001
HOST_PORT=18088
CONFIG_FILE=./config/staging-message.txt
DB_PASSWORD_FILE=./secrets/staging-db-password.txt
```

`env/production.env`:

```dotenv
APP_ENV=production
RELEASE_TAG=prd-001
HOST_PORT=18089
CONFIG_FILE=./config/production-message.txt
DB_PASSWORD_FILE=./secrets/production-db-password.txt
```

**Both hold only non-sensitive values and secret paths**, not DB passwords. `--env-file` uses these values to interpolate YAML fields. If same-named variables are exported in the shell, they can override per precedence rules; use a clean terminal or controlled environment before testing.

### 9.6. Mock secret files for the lab

Only inside the learning directory, create two files with test passwords **used nowhere else**:

```bash
printf '%s\n' 'lab-staging-only-pass' > secrets/staging-db-password.txt
printf '%s\n' 'lab-production-model-only-pass' > secrets/production-db-password.txt
chmod 600 secrets/staging-db-password.txt secrets/production-db-password.txt
```

On Windows, use an editor to write UTF-8 single-line password files with appropriate ACL permissions. Never copy these mock strings as production passwords. In real CI, the runner/secret manager must provision files per security policy without sending contents through chat, commits, or stdout.

**Why include a mock production secret file in the lab?** So you can validate configs and paths for both environments without using real secrets. A real project target must use dedicated approved secret sources provisioned at deploy time.

## 10. Sample API: HTTP Response Reveals Whether the Right Config Ran

### 10.1. `app/server.py` file

```python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


MESSAGE_FILE = Path("/run/app/message.txt")


class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/ready":
            host = os.environ.get("DB_HOST", "db")
            port = int(os.environ.get("DB_PORT", "5432"))
            try:
                with socket.create_connection((host, port), timeout=2):
                    pass
            except OSError:
                self.respond(503, "db-tcp-unavailable\n")
                return
            self.respond(200, "ready\n")
            return

        if self.path != "/":
            self.respond(404, "not-found\n")
            return

        try:
            message = MESSAGE_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            self.respond(500, "config-file-unavailable\n")
            return

        body = (
            f"app_env={os.environ.get('APP_ENV', 'unset')}\n"
            f"deploy_tier={os.environ.get('DEPLOY_TIER', 'unset')}\n"
            f"release={os.environ.get('RELEASE_TAG', 'unset')}\n"
            f"config={message}\n"
        )
        self.respond(200, body)


print("API started on container port 8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Intentional limitation:** `/ready` only attempts a **TCP connection to PostgreSQL**, without authenticating users, querying tables, checking migrations, or running transactions. The lab includes a separate SQL test on the DB container. Production must define deeper readiness tailored to the application.

The `/` response displays **non-sensitive variables** and the config file so learners can verify the environment. Never deploy debug endpoints printing environment variables/secrets in real production applications.

### 10.2. `app/Dockerfile` file

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/app
RUN mkdir -p /run/app
COPY server.py /opt/app/server.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/opt/app/server.py"]
```

Why:

- The API is built from code in `./app`; no personal source bind mount is needed at runtime.
- `/run/app` pre-exists in the image so the config file bind-mounts at `/run/app/message.txt`.
- Non-root UID 10001 can read the host config file if permissions allow.
- Python skips writing `__pycache__` to the read-only rootfs thanks to `PYTHONDONTWRITEBYTECODE=1`.
- The image is only a **lab artifact**, not a digest/provenance-pinned release image as required in production.

## 11. `compose.yaml`: Multi-Service Base Without Publishing Host Ports

Create `compose.yaml` at the lab root:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

  api:
    build:
      context: ./app
    image: "preflight-demo-api:${RELEASE_TAG:?RELEASE_TAG is required}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV is required}"
      RELEASE_TAG: "${RELEASE_TAG:?RELEASE_TAG is required}"
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - type: bind
        source: "${CONFIG_FILE:?CONFIG_FILE is required}"
        target: /run/app/message.txt
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/ready", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    restart: "no"

volumes:
  db_data:

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"
```

### 11.1. Meaning for preflight

| Field | Why it must be checked |
| --- | --- |
| `db.image` | PostgreSQL major version affects data directory and upgrades |
| `db.volumes` | Named volume holding cluster needs exact project/source; does not reset on recreate |
| `db.secrets` | Password file used at init; existing clusters do not auto-update password on secret change |
| `api.image` | Tag reflects interpolated `RELEASE_TAG`; lab builds locally |
| `api.environment` | `APP_ENV`/`RELEASE_TAG` must match selected environment |
| `api.depends_on` | PostgreSQL must pass healthcheck before API is created per condition |
| `api.read_only` and `user` | Restricts rootfs writes, runs non-root; config mount stays readable |
| `api.volumes` | Bind source varies per environment, fixed target and RO |
| `api.healthcheck` | HTTP readiness probes API + TCP to DB, not just process running |
| `secrets.db_password.file` | Secret source interpolates yet requires verifying actual file and permissions |

Notably: **base contains no `ports`**. Thus each overlay needs to add only **one** host mapping without having to remove an old dev mapping. PostgreSQL also does not publish host port 5432; the API uses service DNS `db` and container port 5432 on the Compose network.

### 11.2. Why does the database not use tmpfs?

`/var/lib/postgresql/data` is persistent storage: PostgreSQL writes database files/WAL there. It is attached to named volume `db_data`. Tmpfs sits only at `/tmp` on the API for scratch needs, holding no DB data.

**Never use `down --volumes` to fix config errors**, as it can delete an initialized cluster. When running simulated staging, we preserve the volume via regular `down`.

## 12. Two Overlays: Staging and Simulated Production

### 12.1. `overlays/compose.staging.yaml` file

```yaml
services:
  api:
    environment:
      DEPLOY_TIER: staging
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT is required}:8000"
```

The host port binds only on loopback. With `env/staging.env`, that is `127.0.0.1:18088:8000`. From another container in the same Compose project, use `api:8000`; never use `localhost:18088` for container-to-container calls.

### 12.2. `overlays/compose.production.yaml` file

```yaml
services:
  api:
    environment:
      DEPLOY_TIER: production
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT is required}:8000"
    restart: unless-stopped

  db:
    restart: unless-stopped
```

This is only an **illustrative policy for a production configuration**, not a config ready to drop into an arbitrary company. In real production:

- Host ports may sit behind a reverse proxy or ingress rather than being published directly.
- Restart policies must align with supervision/monitoring and lifecycles, not mask crash loops.
- Backups, database migrations, auth, TLS, resource limits, observability, and policy-compliant access control are required.
- Real secrets, image digests, and storage paths require separate approval.

**In the lab, run only `config` on the production overlay; never run `up`.**

### 12.3. Do not merge both overlays together

Never run:

```bash
docker compose -f compose.yaml \
  -f overlays/compose.staging.yaml \
  -f overlays/compose.production.yaml \
  config
```

thinking it forms a "complete combined config." Both overlays declare `ports` and `DEPLOY_TIER`; the later file may override environment mappings, yet `ports` can retain both published mappings if they differ.

Choose **strictly one deployment path**:

```text
Staging:     compose.yaml + overlays/compose.staging.yaml
Production:  compose.yaml + overlays/compose.production.yaml
```

## 13. Lab A — Staging Preflight Without Creating Containers

### 13.1. Verify CLI, host, and current context

From `target-preflight-lab`:

```bash
docker compose version
docker context show
docker info --format '{{.OperatingSystem}} / {{.Architecture}}'
```

Run host query commands on an **authorized test Docker Engine**, never on an unauthorized production host. If on a remote context lacking support for the lab's host paths, **do not run `up`**; switch to a local context or adjust lab conditions intentionally.

### 13.2. Validate the model with exact files/env/project

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config
```

In single-line PowerShell:

```powershell
docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml config --quiet
docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml config
```

**No containers are created simply by running `config`.**

### 13.3. Staging output checklist

| Field in effective model | Expected result |
| --- | --- |
| `name`/project | `preflight-staging` |
| `api.image` | `preflight-demo-api:stg-001` |
| `api.environment.APP_ENV` | `staging` |
| `api.environment.DEPLOY_TIER` | `staging` |
| `api.environment.RELEASE_TAG` | `stg-001` |
| `api.ports` | **Exactly one** mapping `127.0.0.1:18088→8000` |
| `api.user` | `10001:10001` |
| `api.read_only` | `true` |
| `api.volumes` | One bind source pointing to `config/staging-message.txt`, target `/run/app/message.txt`, RO |
| `db.image` | `postgres:16-alpine` |
| `db.ports` | No host port published |
| `db.volumes` | Named volume `db_data` belonging to staging project |
| `secrets.db_password.file` | Source pointing to **staging** secret file, not production |
| `depends_on.db.condition` | `service_healthy` |

Do not read only the `APP_ENV=staging` line. A public host port or wrong volume source is equally critical and can cause far worse incidents.

### 13.4. Automatically verify invariants via JSON

If `jq` is available:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json |
  jq -e '
    .services.api.image == "preflight-demo-api:stg-001"
    and .services.api.environment.APP_ENV == "staging"
    and .services.api.environment.DEPLOY_TIER == "staging"
    and .services.api.read_only == true
    and .services.api.user == "10001:10001"
    and ((.services.api.ports // []) | length == 1)
    and .services.api.ports[0].host_ip == "127.0.0.1"
    and ((.services.api.ports[0].published | tostring) == "18088")
    and ((.services.db.ports // []) | length == 0)
    and (.services.api.volumes |
         any(.type == "bind" and
             .target == "/run/app/message.txt" and
             .read_only == true))
  '
```

`jq -e` exits non-zero when any condition fails. The command does not print the whole model when passing (typically just `true`), yet the JSON model is still generated inside the pipeline, so control permissions/logs/processes accordingly.

Fields `host_ip`/`published` reflect how Compose JSON commonly represents host mappings; if your CLI renders them differently, inspect that version's output rather than deleting assertions blindly. `jq` is optional for the lab.

### 13.5. Verify resolved source paths

In `config` output, the bind source should resolve to the corresponding absolute path:

```text
.../target-preflight-lab/config/staging-message.txt
```

Not `overlays/config/staging-message.txt`, and not `config/production-message.txt`. The staging secret source path must also point to the exact file under `secrets`.

**Do not rely solely on the source name.** Verify that the real file exists, has the right type, and is readable on the appropriate Docker Engine environment. In bash:

```bash
test -f config/staging-message.txt
test -f secrets/staging-db-password.txt
test -f app/Dockerfile
test -f app/server.py
```

These commands check files **on the machine running the shell**. Against a **remote Docker daemon**, they do not prove the bind source exists on the daemon host. Never switch contexts just to "see if it runs" without authorization.

### 13.6. Cross-check project name against existing resources

Before creating containers/volumes, confirm `preflight-staging` will not collide with real data. Query the **test Docker Engine**:

```bash
docker ps -a --filter label=com.docker.compose.project=preflight-staging
docker volume ls --filter label=com.docker.compose.project=preflight-staging
docker network ls --filter label=com.docker.compose.project=preflight-staging
```

If unrecognized existing resources appear, stop; do not delete them to "make room" for the lab. Choose a new test project name and update all commands consistently, or consult an administrator. In production, existing volumes are normal yet **must be confirmed to hold the data meant to be preserved**.

## 14. Lab B — Simulated Production Preflight, Strictly No `up`

### 14.1. Check effective configuration only

```bash
docker compose -p preflight-production \
  --env-file env/production.env \
  -f compose.yaml -f overlays/compose.production.yaml \
  config --quiet

docker compose -p preflight-production \
  --env-file env/production.env \
  -f compose.yaml -f overlays/compose.production.yaml \
  config
```

Cross-check:

- `APP_ENV=production` and `DEPLOY_TIER=production`.
- `api.image=preflight-demo-api:prd-001`.
- **One** host mapping `127.0.0.1:18089:8000`.
- Bind source points to `config/production-message.txt`.
- Secret source points to `secrets/production-db-password.txt`.
- No host port for PostgreSQL.
- Project name is `preflight-production`, distinct from staging.
- `restart: unless-stopped` is applied to both services per the overlay.

These two commands do not create `preflight-production_db_data`, do not pull images, do not start the database, and create zero simulated production containers.

### 14.2. What if production output contains staging values?

Hypotheses in order:

1. `APP_ENV`/`RELEASE_TAG`/`CONFIG_FILE`/`HOST_PORT`/`DB_PASSWORD_FILE` is exported in the shell, taking precedence over the prod file.
2. Wrong `--env-file env/staging.env` was passed.
3. `overlays/compose.staging.yaml` or both overlays were loaded by mistake.
4. A key in a later file unintentionally overrides an earlier file.
5. Working directory or `--project-directory` altered path resolution unexpectedly.

**Do not run `up` to test it.** Fix the context and re-run `config`; proceed to target-host preflight only once the model matches.

### 14.3. Why "production config passed" does not mean "ready to deploy"

In the lab, `preflight-demo-api:prd-001` is only a name for **a local build if executed**. It has not been built/tested/signed/pushed by CI into the organization's registry. The lab secret file is also just a mock password. A real production host may differ in paths, OS/CPU, image availability, volume state, and networking.

Therefore **a valid model is necessary but insufficient**. For real environments, next steps are target-host inventory, verifying the exact image digest, data/backups, secret provisioning, infrastructure changes, and cutover approval.

## 15. Lab C — Start Staging Only After All Preflights Pass

### 15.1. Create the staging stack on the test Engine

Proceed only if:

1. Staging config passed `config --quiet`.
2. Model output matches the table in section 13.
3. `preflight-staging` is an authorized lab project with no unowned real volumes/data.
4. Host port `127.0.0.1:18088` is free.
5. The active Docker context is **the test Engine with access to the lab files**, not production.

Then:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  up -d --build --wait --wait-timeout 120 db api

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps
```

`up --build` builds the lab API image from its Dockerfile, creates PostgreSQL and the staging named volume, mounts config/secrets per the model, and waits for healthchecks. If your CLI lacks `--wait`, run `up -d --build db api` and inspect `ps`, `logs`, and health equivalently; **never** add a `sleep` and assume the database is ready.

**Never change `-p` or drop `--env-file` between preflight and `up`.** That is a dangerous error that can create a different project or use a different variable source.

### 15.2. Check HTTP responses from staging

```bash
curl -fsS http://127.0.0.1:18088/ready
curl -fsS http://127.0.0.1:18088/
```

Expected results:

```text
ready
```

and:

```text
app_env=staging
deploy_tier=staging
release=stg-001
config=STAGING-ONLY-CONFIG
```

In PowerShell, use `curl.exe` instead of `curl` if `curl` is aliased to `Invoke-WebRequest`.

Crucially, the output proves:

- The API container has `APP_ENV=staging` and `DEPLOY_TIER=staging`.
- The runtime image/tag corresponds to the lab's `RELEASE_TAG`.
- The bind source came from the **staging** file, not production.
- HTTP traffic enters on the expected staging port.

This endpoint is a **learning tool**, not something to copy verbatim into a real API. In production, expose required metadata via access-controlled endpoints, health/metrics, or deployment records.

### 15.3. Inspect actual PostgreSQL and volume

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "SELECT current_database(), current_user;"

docker volume ls \
  --filter label=com.docker.compose.project=preflight-staging
```

`psql` verifies **the database accepts SQL queries**. It is stronger than `pg_isready`, yet still does not replace real application migration/schema tests.

Named volume `db_data` is normally named `preflight-staging_db_data`. Do not read only YAML key `db_data`; when locating real data, verify **the actual volume name and mount source**.

### 15.4. Inspect Docker runtime with `inspect`

Bash/zsh:

```bash
api_id="$(docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -q api)"

db_id="$(docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -q db)"

docker inspect --format '{{json .Mounts}}' "$api_id"
docker inspect --format '{{json .Mounts}}' "$db_id"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$api_id"
docker inspect --format '{{.Config.Image}}' "$api_id"
```

PowerShell:

```powershell
$apiId = docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml ps -q api
$dbId = docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml ps -q db
docker inspect --format '{{json .Mounts}}' $apiId
docker inspect --format '{{json .Mounts}}' $dbId
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' $apiId
docker inspect --format '{{.Config.Image}}' $apiId
```

Expected:

- API has bind source `config/staging-message.txt` → target `/run/app/message.txt`, `RW=false`.
- API has `ReadonlyRootfs=true`.
- DB has the named volume source belonging to the **staging project** → `/var/lib/postgresql/data`.
- API image name is configured as `preflight-demo-api:stg-001`; for immutable image identity, also compare **image ID/digest**.

**`config` is intent; `inspect` is current container state.** If they diverge, the container may not have been recreated, or context, project, or model changed after preflight.

### 15.5. Check container health and logs

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -a

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  logs --timestamps --tail=50 db api
```

If API or DB is unhealthy, inspect healthchecks and logs before altering configuration. For PostgreSQL, healthcheck verifies only that the server accepts connections; if app schemas are wrong or secrets mismatch an existing cluster, smoke/integration tests can still fail.

## 16. Lab D — Intentionally Trigger Preflight Errors Before Touching the Engine

The tests below modify only **lab** files, never production resources. After each experiment, restore the proper file before returning to runtime checks.

### 16.1. Missing required variable

Create `env/missing-port.env` strictly for this exercise:

```dotenv
APP_ENV=staging
RELEASE_TAG=stg-001
CONFIG_FILE=./config/staging-message.txt
DB_PASSWORD_FILE=./secrets/staging-db-password.txt
```

There is no `HOST_PORT`. Provided the shell also does not export `HOST_PORT`, run:

```bash
docker compose -p preflight-staging \
  --env-file env/missing-port.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet
```

**Expected:** the command returns a required-variable error with message `HOST_PORT is required` before creating any container. If it still passes, check whether shell env sets `HOST_PORT`; never strip `:?` just to make preflight green.

### 16.2. Shell variable causes wrong environment

In a separate lab terminal:

```bash
export APP_ENV=development

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config

unset APP_ENV
```

In the temporary output, `APP_ENV` becomes `development` even though `env/staging.env` contains `staging`. This proves why CI preflight **must assert final values**, not just check "the staging file exists."

Avoid clearing real shell values without saving them; use a dedicated terminal for experiments or restore them afterward.

### 16.3. Wrong config file source

In the **lab's** `env/staging.env`, temporarily edit:

```diff
-CONFIG_FILE=./config/staging-message.txt
+CONFIG_FILE=./config/missing-message.txt
```

Running `config` can still produce a valid model because it **does not verify bind source files exist**. Inspecting the source path reveals an absolute path to a missing file. That alone is **sufficient evidence to block deployment** — no need to `up` on the target host to "prove the error."

In bash/zsh:

```bash
test -f config/missing-message.txt
```

This command is **expected to fail**. Restore the env file immediately afterward. `create_host_path: false` in the model helps prevent Docker from auto-creating a bogus host directory if someone tries running `up`.

### 16.4. Mixing staging and production overlays

Run **only `config`** with both overlays:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  -f overlays/compose.staging.yaml \
  -f overlays/compose.production.yaml \
  config
```

Observe:

- `DEPLOY_TIER` becomes `production` because the last file overrides it.
- `ports` does not necessarily keep only the last mapping; because both overlays use **the same `HOST_PORT`** here, duplicate uniqueness keys may merge in some cases, yet never rely on that coincidence to treat loading both as valid.
- `restart` from production gets applied to staging even though the operator did not intend that.

**Conclusion:** The wrong file set can produce a model that is **syntactically valid** yet violates policy. `config --quiet` alone misses business intent; require final-field assertions and a convention permitting only one overlay.

### 16.5. Missing secret file and limits of `config`

Never alter or print password contents. Verify only:

1. `DB_PASSWORD_FILE` in the model points to the right staging source.
2. The host file actually exists where Compose reads it.
3. Read permissions match how the runtime/daemon delivers secret files.
4. The container receives the mount at `/run/secrets/db_password` if runtime is allowed to start.

`config --quiet` checks the model but does not replace actual secret provisioning. In production, a secret file "existing" **also does not prove** the password matches the PostgreSQL role inside a volume with pre-existing data.

## 17. Preflight Gates Before Actually Running on the Target Host

A good preflight should not be a single "Run config" button. Group checks into gates with **output evidence** and blocking conditions:

```text
G0. Permissions and environment identity
       |
G1. Compose inputs: -f, --env-file, -p, profiles, context
       |
G2. Model: YAML/schema/interpolation/merge/paths
       |
G3. Policy: image, ports, secrets, mounts, privileges, networks
       |
G4. Target host: daemon, arch, filesystem, ports, registry, resources
       |
G5. Data: volumes, backups, migrations, rollback boundary
       |
G6. Rollout approval -> execute exact verified model
       |
G7. Runtime: inspect, health, SQL/HTTP/integration tests
```

### 17.1. Gates 0–1: Host and deployment intent

Require knowing:

- Environment name, owner, change ticket/release, and deployment window.
- Target Docker context, verified to belong to the right host.
- Exactly one ordered set of Compose files.
- Non-empty, non-overlapping `--env-file` and project name.
- No shell variables skewing environment-sensitive values.
- Profiles, target services, and whether migration jobs will run.

**Block** if host, image, DB volume, or change scope cannot be verified. Passing `config` does not waive approval requirements.

### 17.2. Gates 2–3: Model and configuration policy

Run `config --quiet`, then extract final fields for policy checks:

| Category | Example condition |
| --- | --- |
| Env/release | `APP_ENV` and release match change request; no `latest` outside policy |
| Ports | Only approved published ports; no unintended `0.0.0.0` |
| Mounts | No Docker socket/host root binds; config files RO; right DB data source |
| Secrets | Right source/target; no hardcoded passwords in `environment` |
| User/capabilities | No `privileged`; non-root/read-only where appropriate |
| Networks | No accidental `network_mode: host` or unapproved external networks |
| Health/dependencies | Meaningful healthchecks; dependencies beyond startup order when readiness is needed |
| Project/resources | Project name, volume/network identities match environment |
| Service selection | Profiles do not run unrequested migration/admin tools |

A file can **pass schema validation** while containing a dangerous RW host bind or using another environment's secret. Policy **cannot be inferred solely from syntax**.

### 17.3. Gate 4: Actual host

Depending on granted permissions, verify Docker context, OS/arch, resources, ports, image digest, and source paths **on the target host itself**. With remote hosts, absolute paths resolved by Compose on a laptop may not exist on the VM.

Possible solutions:

- Package mount configs into managed images/config mechanisms and ship artifacts to the host beforehand.
- Run preflight from a runner on the target host with pre-provisioned working directory and files.
- Use a remote deployment workflow capable of provisioning matching files.
- Limit unmanaged host bind mounts when environments change frequently.

A process occupying a port **can appear after preflight runs**; pre-deploy port checks cannot prevent all races. Execution must still handle bind failures cleanly.

### 17.4. Gate 5: Data and rollback

Specifically for PostgreSQL:

- Confirm volume source and project name before recreating.
- Confirm image major version compatibility with the data directory; major upgrades require supported migrations.
- Maintain backup/restore drills meeting RPO/RTO.
- Plan migrations and block/synchronize writes.
- Do not expect changing `POSTGRES_DB`/`POSTGRES_PASSWORD_FILE` to reconfigure an initialized cluster.
- Rolling back after the new DB accepts writes can lose data if you simply revert the API against an old DB.

Compose preflight **does not replace data assessment**. If backups are missing or a wrong data mount is suspected, halt rollout instead of trying `up --force-recreate` directly.

### 17.5. Gates 6–7: Rollout completion criteria

Once authorized to execute:

1. Run the exact approved command and record release reference/image digest.
2. Inspect `docker compose ps -a`, `logs`, and healthchecks.
3. Inspect actual containers/mounts/images.
4. Run appropriate HTTP smoke and SQL/migration assertions.
5. Monitor error rate, latency, connection pool, and database disk/locks per workload.
6. Shift traffic or complete cutover per procedure; on failure, follow a rollback accounting for newly written data.

**`healthy` proves a healthcheck probe succeeded, not that the application is compatible with the entire schema and data.**

## 18. Automating Model Checks in CI Without Deploying

A pipeline can fail fast right on a pull request or before a maintenance window. It needs no containers just to verify environment names, port numbers, or mount types.

### 18.1. Sample script checking staging only

Example saved in a deployment repo as `ci/preflight-staging.sh` if reusable. The snippet below **only validates** — no `up`, no `down`:

```sh
#!/bin/sh
set -eu

: "${CI_PROJECT:?CI_PROJECT is required}"

case "$CI_PROJECT" in
  ci-*) ;;
  *)
    echo "Refusing non-CI project name" >&2
    exit 2
    ;;
esac

case "$CI_PROJECT" in
  *[!a-z0-9_-]*)
    echo "Invalid project name characters" >&2
    exit 2
    ;;
esac

# This example intentionally avoids inheriting shell overrides.
# Apply only when the pipeline contract gets all 5 values from env/staging.env.
unset APP_ENV RELEASE_TAG HOST_PORT CONFIG_FILE DB_PASSWORD_FILE

test -f app/Dockerfile
test -f app/server.py
test -f config/staging-message.txt
test -f secrets/staging-db-password.txt

docker compose -p "$CI_PROJECT" \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet

docker compose -p "$CI_PROJECT" \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json |
  jq -e '
    .services.api.environment.APP_ENV == "staging"
    and .services.api.environment.DEPLOY_TIER == "staging"
    and .services.api.image == "preflight-demo-api:stg-001"
    and .services.api.read_only == true
    and ((.services.api.ports // []) | length == 1)
    and .services.api.ports[0].host_ip == "127.0.0.1"
    and ((.services.api.ports[0].published | tostring) == "18088")
    and ((.services.db.ports // []) | length == 0)
  ' >/dev/null

echo "PREFLIGHT_PASS: staging Compose model matches policy"
```

**Conditions for proper use:**

- Runner has Docker Compose V2 and `jq`; working directory is the repository root containing the files.
- `CI_PROJECT` is supplied by CI with a unique name like `ci-4821-2`, not colliding with real resources.
- `secrets/staging-db-password.txt` was provisioned on the runner by a secret manager. Never commit secrets.
- Five shell variables are `unset` here **only because** the example contract dictates the env file is the sole source for those five values. If a real pipeline lets CI inject an approved release tag, do not silently `unset` it; update the contract and assertions accordingly.
- The script checks file existence only on **the runner**, not bind source files on a remote daemon host.
- `jq` checks an illustrative policy set, **not** a full security scanner.

**Important:** Inside a `.sh` shell file, use `$CI_PROJECT` with **a single** `$`. The `$$VAR` syntax is exclusively for `command` values inside Compose YAML when preserving variables for the shell **inside the container**.

### 18.2. Never save raw effective models containing secrets in CI logs

For debugging, you can use `docker compose config`, yet review environment values/file paths before emitting output. When a model contains secret variables or sensitive metadata, prefer:

- `config --quiet` to validate.
- `config --format json | jq -e '...policy...' >/dev/null` to return only an exit code.
- Logging project/release/commit and PASS/FAIL, never passwords.
- Redacted configuration artifacts if full review is genuinely needed.

If a secret is ever printed to logs, treat it as a leak incident likely requiring revocation/rotation, not just deleting the latest log line.

### 18.3. Policy gates and approvals are not the same step

A CI job can assert "Compose uses `APP_ENV=staging`, policy-compliant host ports, RO binds." It **cannot self-authorize** touching a production volume, upgrading PostgreSQL major versions, or blocking user traffic during cutover.

In real environments, automated gates generate evidence for human/system approvers. After approval, deployment tooling must execute the exact approved artifact and context without altering inputs between check and rollout.

### 18.4. Recording effective configurations to detect drift

A deployment record can capture:

| Attribute | Example stored in deployment record |
| --- | --- |
| Commit/release | Approved Git commit or build ID |
| Compose CLI | Exact version |
| File set | `compose.yaml` + exact one overlay in order |
| Env source | Source name, version; never secret values |
| Project/context | `-p`, target context/host identity |
| Image | Repo, tag, and **verified digest** |
| Volumes | Name/logical source, backup checkpoint |
| Ports/network | Published host IP/port, related external resources |
| Validation | Passing config/policy checks, smoke/integration tests |

If a model fingerprint is needed, compute a hash of a **redacted version** per an established process; never attach raw effective JSON holding secrets to public artifacts just to hash it. Matching hashes still do not prove identical runtime and data: host state and volume contents remain independent variables.

## 19. Detecting Drift Between Model and Runtime

### 19.1. Three common types of drift

1. **Source drift:** Git/env/config files sit at a different commit than the deployed artifact.
2. **Effective-model drift:** Same source files, yet shell variables, project name, profiles, or Compose version make `config` output differ.
3. **Runtime drift:** Current `config` is right, yet old containers still run another image/env/mount due to missing recreate, out-of-band edits, or wrong context.

Example:

```text
Repository: APP_ENV=production
config output: APP_ENV=production
runtime container: APP_ENV=staging
```

Do not edit YAML to "change" a config that is already right. Inspect container ID, image ID, creation timestamp, Compose labels, and how the prior deployment ran.

### 19.2. `restart` does not apply model changes

Suppose you change `APP_ENV` from `staging` to `production` and run:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  restart api
```

`restart` does not create a new container to apply changed environment variables, mounts, published ports, or images in the model. Run `up` with the right inputs so Compose converges/recreates as needed, then verify with `inspect` and application tests.

**Do not use this step in the lab to turn the staging service into production.** The example only explains why runtime can diverge from a newly updated effective model.

### 19.3. `docker compose config` does not replace `docker inspect`

| Question | Appropriate tool |
| --- | --- |
| Which ports does the post-merge model expose? | `docker compose ... config` |
| How did secret source paths interpolate? | `config` (avoid printing sensitive values) |
| Which mounts are attached to the running container? | `docker inspect .Mounts` |
| Which image is the container using? | `docker inspect .Image`/`Config.Image` and image ID/digest |
| Are any services exited or unhealthy? | `docker compose ps -a`, `logs`, health state |
| Are DB schema and application right? | `psql`/migrations/HTTP/integration tests |
| Does the volume hold the expected data? | Inspect source, query data, backup/reconciliation |

During an incident, never delete old containers before collecting `logs`/`inspect` if needed for investigation.

## 20. Diagnostic Table When the Model Is Valid Yet Deployment Fails

| Symptom | Hypothesis to check | Controlled resolution step |
| --- | --- | --- |
| `config --quiet` reports YAML error | Indentation, mapping/list, `: `, tabs, duplicate keys | Fix parser/model before touching the Engine |
| `required variable is missing` | `${VAR:?}` unset or empty | Identify shell/`--env-file` source and supply exact value |
| Output uses dev variables despite staging env | Exported shell variable takes precedence or wrong overlay | Check controlled environment, `-f`, and final model |
| Config prints unexpected extra host port | `ports` merged; dev overlay still loaded | Keep ports in proper overlay; inspect entire list |
| `DEPLOY_TIER=production` in staging | Both overlays loaded or wrong file order | Select strictly staging overlay; assert final fields |
| `APP_ENV` right yet API uses old mode | Container not recreated; `restart` ignores new env | Run `up` with exact inputs then `inspect`/test |
| `build.context` points to wrong folder | Path resolved via unexpected base/project directory | Inspect `config` source path, check Dockerfile and build inputs |
| `--env-file` file not found | Command invoked from wrong working directory | Use cwd-accurate env path or fix working directory |
| Bind source `config` points to laptop, daemon on VM | Remote Docker context, host path unprovisioned | Provision artifact/file on daemon host or use proper distribution |
| `config` passes yet `up` reports missing bind source | Model does not check existence on daemon host | Check host path, permissions, file vs. dir; never `mkdir` real data blindly |
| Source file turned into a directory | Short bind syntax with missing host source | Switch to long syntax, `create_host_path: false`, fix path |
| Secret path right yet DB init fails | File unreadable or wrong secret source | Check provisioning/permissions; never print passwords to logs |
| Changed secret yet role password unchanged | PostgreSQL cluster already initialized | Rotate via DB/SQL procedure; never delete the volume |
| DB created "fresh" despite expecting old data | Project name/volume source/mount target changed | Inspect volume source and container mount; stop before writing more |
| Newer PostgreSQL major rejects old volume | Data directory incompatible across major versions | Back up and run `pg_upgrade`/logical migration per official docs |
| Host port already in use | Another process/container bound it | Identify owner, update mapping/coordinate ops; never kill blindly |
| `localhost:5432` in API misses DB | Container localhost is not service `db` | Use `db:5432` on the proper Compose network |
| API `running` yet not ready | Healthcheck failing, dependency initializing | Read `ps`, `logs`, `State.Health`; fix readiness |
| `pg_isready` healthy yet API SQL fails | Wrong schema, role, migration, or connection string | Run query/integration tests instead of merely raising timeouts |
| Image tag matches yet code differs from tested release | Mutable tag, cache, or built on target host | Inspect digest/image ID, provenance, release artifact |
| Pull fails on target host | Registry/auth/TLS/network/architecture | Verify pull permissions, platform, exact image reference |
| CI checked staging rightly, deploy ran base-only | Inconsistent `-f` set between gate and rollout | Use fixed wrapper/manifest inputs; record exact command |
| `down --volumes` caused data loss | Wrong project cleanup or policy violation | Never use to debug; restore from backup per procedure |
| CI tests pass yet rollout fails on missing host file | Runner path differs from daemon host | Validate target host separately; design artifact provisioning |
| Config violates permission policy | `privileged`, socket mount, public port, RW bind | Block at gate, require review, fix model before rollout |

### 20.1. Layered troubleshooting principle

When hitting a failure, classify by layer:

```text
config fail -> parser/schema/interpolation/merge/path
config pass, host preflight fail -> filesystem/port/image/secret/volume
host preflight pass, up fail -> Engine/create/startup/config permissions
up pass, healthy fail -> process/probe/dependency/readiness
healthy pass, business fail -> schema/data/auth/contract/migration
```

Fixing the right layer addresses **the root cause**, instead of masking symptoms with `restart: always`, longer `sleep`, opening host ports, or removing healthchecks.

### 20.2. Read logs before blaming missing variables

For instance, PostgreSQL failing to start can stem from:

- Missing/unreadable secret file on initial init.
- Named volume already containing another major version's cluster.
- Wrong data directory ownership or filesystem permissions.
- Full disk or invalid configuration.

`docker compose config` inspects only fields describing those inputs; `docker compose logs db`, `docker inspect .Mounts`, and DB queries reveal actual runtime errors.

## 21. Self-Assessment Exercises

### Question 1. Validating base-only then deploying base+prod

A pipeline runs `docker compose -f compose.yaml config --quiet`, then deploys with `-f compose.yaml -f overlays/compose.production.yaml`. Is this checking the effective production configuration?

**Answer:** No. It validates only base; the production overlay can add ports, volumes, environment variables, or different permissions. Use the exact file set/order/env/project/profiles so preflight represents the rollout.

### Question 2. Why does `--env-file` not guarantee staging values?

`env/staging.env` contains `APP_ENV=staging`, yet the final model prints `APP_ENV=development`. What is the first hypothesis?

**Answer:** The shell/runner may export `APP_ENV=development` with higher precedence than the file, or the wrong file/env set was selected. Inspect variable sources and effective output, not just env file contents.

### Question 3. Same override file yet two different source paths

A developer runs from another directory, changes `--project-directory`, or reverses `-f` order, and the bind source changes. Why?

**Answer:** Compose path resolution depends on base/project directory and file selection context. Do not rely on the override's location in an editor; inspect `source` in `docker compose config` for that exact command.

### Question 4. `config` passes yet secret is still missing

The model has `file: /some/path/db-password.txt`, yet on startup the DB reports unable to read the secret. Is there a contradiction?

**Answer:** No. A syntactically valid path in the model does not prove the actual file exists or is readable at runtime. Verify provisioning, Docker context environment, and Compose/runtime secret mounting.

### Question 5. Two host ports after merging files

Base publishes `127.0.0.1:18080:8000`, overlay publishes `127.0.0.1:28080:8000`. Is the result guaranteed to keep only 28080?

**Answer:** No. `ports` is a sequence with uniqueness rules; two mappings with different published ports can coexist. Inspect the final list and move environment-specific ports out of base whenever possible.

### Question 6. Changing project name "lost the database"?

Old staging used `-p preflight-staging`; an operator switched to `-p staging-new`. PostgreSQL is healthy yet lacks old data. Is the old data definitely lost?

**Answer:** Not yet. Named volumes are namespaced by project and change physical names. The new DB may have just initialized on a new volume; inspect sources for both projects/volumes and never delete or overwrite before confirming.

### Question 7. Should port 5432 be opened to the host for the API to connect?

API and PostgreSQL share a Compose network, and API sets `DB_HOST=db`. Does DB need `ports: ["5432:5432"]`?

**Answer:** No. The API reaches `db:5432` over the container network. Host ports are needed only when clients outside the container network must connect and policy permits it.

### Question 8. How do `--env-file` and service `env_file` differ?

Someone puts `RELEASE_TAG` only inside `services.api.env_file`, with `image: "api:${RELEASE_TAG}"`. Why is the image tag not what they expected?

**Answer:** Service `env_file` supplies environment **to the container**, whereas Compose interpolation uses shell/`.env`/CLI `--env-file` depending on context. Put the release tag in a controlled interpolation source and verify via `config`.

### Question 9. What exactly does `healthy` prove?

API is `healthy` because `/ready` opens TCP to the DB, yet real SQL requests fail with missing tables. Can the rollout be declared passed?

**Answer:** No. TCP healthcheck only proves the DB socket accepts connections. Migrations, authentication, schema/queries, and integration tests are required before accepting rollout.

### Question 10. Valid model on laptop, missing bind source on remote host

`docker compose config` resolves `./config/prod.txt` to `/Users/dev/repo/config/prod.txt`, while Docker context points to a Linux VM. How should this be handled?

**Answer:** Inspect the source path on the daemon host. Files on a laptop do not automatically exist on a VM. Provision artifacts via proper workflows, use an on-host runner, or drop host binds if unsuitable; never test-run and create meaningless host directories.

### Question 11. Right image name yet wrong image artifact

Model says `myorg/api:release-8`; CI tested image A, yet the mutable registry tag now points to image B. Will `config --images` catch this?

**Answer:** Not necessarily. It lists reference names, not digest/provenance verification. Production should use approved immutable image digests/artifacts verified on the host.

### Question 12. Edited YAML then ran only `restart`

`config` prints the new port and `APP_ENV=production`, yet the container still has old port/env. Cause?

**Answer:** `restart` does not recreate containers to apply updated runtime configuration. Run `up` with the approved model, then inspect/test; never randomly rename the project.

### Question 13. Is `--dry-run` enough for approval?

Dry-run prints a successful container creation plan. Can backups and disk/port/secret checks be skipped as a result?

**Answer:** No. Dry-run does not replace real host checks, policies, backups, data compatibility, or smoke tests; host state can also change between preflight and deployment.

### Question 14. Production env file contains plaintext password

A team wants to put `POSTGRES_PASSWORD=real-password` in `env/production.env` and upload `config` output as a public artifact. Is this okay?

**Answer:** No. Use proper secret mechanisms/permissions and avoid exposing credentials via config/logs/artifacts. If accidentally disclosed, handle as a security incident and consider rotation.

### Question 15. CI gate passes yet staging DB volume has unknown origin

Compose JSON policy checks all pass, yet `docker volume ls` on the target host reveals an existing volume matching the project name with unknown ownership. Should `down --volumes` be run to clean it?

**Answer:** No. Block rollout, confirm owner and data first. A passing model gate does not authorize deleting out-of-scope volumes; pick a different lab project name if needed.

### Question 16. Is an empty value accepted?

`HOST_PORT=` in the env file, YAML uses `${HOST_PORT:?HOST_PORT required}`. Will Compose assign a random port or fail?

**Answer:** It fails during interpolation because `:?` requires the variable to be neither unset nor empty. This is an intentional guard; random host ports require dedicated declaration/conditions and inspecting final output.

### Question 17. Both prod and staging files loaded

`config --quiet` still passes yet `DEPLOY_TIER=production` appears in the staging model. What does that prove?

**Answer:** Valid schema does not equal correct intent. Enforce a single-overlay guard, verify input lists, and assert `APP_ENV`/`DEPLOY_TIER`/ports/secret sources.

## 22. Sign-Off Checklist for Effective Configuration

Before running on the target host, operations teams can use this checklist as a **review gate**:

- [ ] I know the owner, release/commit, environment, and target server/container host.
- [ ] Docker context/daemon is verified, not relying on an unchecked default context.
- [ ] Working directory, `--project-directory` (if used), file set, and `-f` order are fixed.
- [ ] Only the right environment's overlay is selected; dev/staging/prod are never mixed accidentally.
- [ ] `-p` is the right project name and does not conflict with other resources/data.
- [ ] I know which profiles/target services are active and which migration jobs may run.
- [ ] `--env-file`, shell variables, and Compose `.env` sources are controlled.
- [ ] I distinguish CLI `--env-file` from service `env_file`/`environment`.
- [ ] I use `:?` for required non-empty variables and verify final values.
- [ ] No real secret values are placed in logs, images, Dockerfiles, or public config artifacts.
- [ ] `docker compose config --quiet` passes for **the exact intended command**.
- [ ] I inspected the effective model via `config`/`--format json`, not just individual source files.
- [ ] Image references/build context and release tag/digest match the tested/approved version.
- [ ] Published ports were reviewed across host IP, host port, target, and protocol.
- [ ] No `privileged`/socket mounts/host networking/RW binds outside policy.
- [ ] Bind sources resolve correctly relative to **base/project directory** and exist/are readable on the daemon host.
- [ ] Config/secret files mount read-only where appropriate and do not accidentally create host directories.
- [ ] Named volume names and mount targets are right; no project change silently switched to a fresh volume.
- [ ] Database image major version is compatible with existing data; backup/restore/migrations are prepared.
- [ ] External networks/volumes have verified ownership and lifecycles.
- [ ] Target host CPU, RAM, disk, registry auth, network, and platform meet requirements.
- [ ] Healthchecks and dependencies reflect proper readiness, not just `running`.
- [ ] Post-deploy business/SQL tests verify schema, roles, and actual data.
- [ ] Rollback plan accounts for new writes, schema/data migrations, and user traffic.
- [ ] CI policy gates pass, yet deployment still follows the formal approval process.
- [ ] Deployment command uses the exact verified `-p`, `--env-file`, `-f`, profiles, and Docker context.
- [ ] Image digest, runtime mounts, health, logs, and deployment milestones are recorded for audit.
- [ ] Never expect `restart` to apply new environment/mounts/ports/images.
- [ ] Never run `down --volumes` or swap volume sources while merely debugging configuration.
- [ ] I distinguish what `config` proves from what must be checked on the host/runtime.

## 23. Safe Lab Cleanup and Conclusion

### 23.1. Collect staging evidence before cleaning up

In `target-preflight-lab`:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -a

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  logs --timestamps --tail=50 db api

docker volume ls \
  --filter label=com.docker.compose.project=preflight-staging
```

If preserving logs/status snapshots for coursework, store them in an authorized location and **never attach secret files**. Never dump full container environments just to prove a single variable.

### 23.2. Stop the staging stack without deleting the named volume

Only once confirmed the project is your own lab project:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  down
```

By default, `down` removes containers/networks while **preserving the `db_data` named volume**. Therefore re-running the same project reuses the existing PostgreSQL cluster. For a fresh clean lab, choose a new project name or run a cleanup procedure on **disposable** test data after verifying ownership and backups; never delete volumes out of habit.

### 23.3. No need to "clean up" simulated production

In the lab, you ran only `config` for `preflight-production`, never `up`. Thus **no containers, networks, or volumes were created to clean up**. Never run `down --volumes` on the simulated production project or any real production project just to "be sure it's clean."

### 23.4. What the lab proved and did not prove

| Evidence | Valid conclusion |
| --- | --- |
| `config --quiet` passed | Model parses/normalizes in the chosen context |
| Staging `config` has right env, port, source | Effective model matches expected staging values |
| Production `config` intentionally differs from staging | Two overlays/env sources yield two distinct models |
| `jq` policy checks passed | A specific set of invariants was verified automatically |
| Staging `up --wait` and HTTP/SQL smoke passed | One lab deployment ran with basic health/connectivity/schema |
| `inspect .Mounts` points to right source | Lab runtime actually uses the intended mount |
| Staging named volume has project prefix | Operational project isolation created separate storage in the lab |
| Production has only `config` output | **No** deployment/backup/host acceptance exists yet for real production |

**Nothing in the lab proves** any arbitrary remote production host shares the same filesystem, registry credentials, OS/arch, data volumes, backups, secret policies, or safe upgrade conditions. Those factors require separate verification and approval prior to rollout.

**Remember:** Verifying the effective configuration before running on the target host is the process of **locking down the exact deployment context** (Compose file set/order, env sources, project name, profiles, Docker context), **reading the final model** via `docker compose config`, and **cross-checking the host, images, ports, paths, secrets, volumes, permissions, and existing data**. `config --quiet` catches errors early, yet does not prove the host is ready or the application satisfies business requirements. Execute only after model, policy, host, and data/rollback plans all pass; then re-verify with `inspect`, healthchecks, logs, and smoke/integration tests. What matters is not "can the YAML file run?", but **does it run the right release, in the right environment, on the right data, on the exact host the team approved?**
