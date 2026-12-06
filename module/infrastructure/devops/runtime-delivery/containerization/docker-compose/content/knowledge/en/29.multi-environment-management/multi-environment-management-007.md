# Managing Remote Docker Contexts and Verifying the Target Machine

A `docker compose up -d` command can look completely normal on a laptop, yet create new containers, networks, and volumes on **a different Docker Engine** over SSH or TCP. If a shell session has the wrong Docker context selected, you can accidentally spin up a test stack on a production server, attach the wrong volume, expose ports on an unintended host, or run `docker compose down --volumes` against a project holding critical data.

The cause does not lie in Compose syntax: **Docker CLI is a client**, while the **Docker daemon/Engine is where containers are created and run**. A context stores connection information to a daemon. When working across multiple environments — laptop, QA machine, CI runner, deployment host — you must know **which daemon actually receives the command**, rather than guessing from directory names, Compose project names, or terminal prompts.

This lesson belongs to the **Multi-environment Management** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Its goal is to manage remote contexts safely, choose explicit endpoints per Compose command, verify daemon identity before write operations, distinguish client-side vs. server-side paths, and practice a two-service lab without opening host ports or bind mounts. These principles apply when building reproducible development or integration-testing stacks with services, networks, volumes, environment variables, healthchecks, secrets, and dependencies.

> **Lesson boundary:** All addresses like `qa-docker.example.internal`, user `deploy`, project `qa-ctxdemo01`, and daemon IDs in examples are **illustrative values** that must be replaced with details of a machine **authorized for testing**. Run resource-creating/deleting commands only after an administrator confirms the exact machine. STEP 4 only writes documentation; no SSH connections or Docker commands are executed on any machine here.

## 1. Docker Context Controls the Command Target, Not the Current Directory

Look at the actual flow:

```text
          Machine running Docker CLI / Compose plugin
          ┌─────────────────────────────────────┐
          │ shell, compose.yaml, .env, source   │
          │ local Docker contexts & SSH config  │
          └──────────────────┬──────────────────┘
                             │
                 Select context/endpoint
                             │
            ┌────────────────┴─────────────────┐
            ▼                                  ▼
  local Engine via socket            remote Engine via SSH
     laptop / VM                        QA or CI host
            │                                  │
            ▼                                  ▼
    local containers,                     remote containers,
    networks, volumes                     networks, volumes
```

A **Docker context** is client configuration for reaching a Docker endpoint, whether a local socket or a remote endpoint. A context typically carries a name, endpoint details, and connection metadata. A context is **not** a Compose project, a Docker network, a Kubernetes namespace, or "a folder holding data."

A **Compose project** is a group of Compose-managed resources **on the selected daemon**. The same project name `myapp` can exist on two different daemons completely independently. Conversely, on **the same daemon**, two people using differently named contexts that point to the same underlying endpoint **operate on the very same `myapp` project**.

| Component | What does it decide? | Do not infer |
| --- | --- | --- |
| `docker context` | Endpoint Docker CLI will use | Does not guarantee the endpoint is a test host just because context is named `qa` |
| `docker --context qa-ssh ...` | Explicitly selects context for **this command** | Does not change the default context for subsequent commands |
| `docker context use qa-ssh` | Changes the default context selected client-side | Does not move containers or volumes between daemons |
| `docker compose -p app-qa` | Project name for resources **on the active daemon** | Does not build a barrier between production and test hosts |
| `-f compose.qa.yaml` | Compose file set and service definitions loaded | Does not determine which Docker Engine receives the command |
| `.env` or `--env-file` | Values for Compose interpolation/container config | Not proof of which endpoint is connected |
| `docker compose ls` | Projects recognized on the target daemon | Does not list projects on other daemons |

**Safety question to answer before `up`/`down`:** "Is the actual Docker daemon receiving this command the approved daemon?" Only afterward ask "Are the Compose project, files, volumes, and secrets right?"

## 2. Listing, Reading, and Selecting Contexts Without Creating Containers

The first commands should be **read-only inspection**, not resource mutation:

```bash
docker context ls
docker context show
docker context inspect qa-ssh
```

`docker context ls` lists available client contexts; `*` in the table usually indicates the currently active default context under CLI rules. `docker context show` prints the active context name. `docker context inspect qa-ssh` reads metadata for the context named `qa-ssh`; if not yet created, it reports not found.

To extract **only the configured endpoint**, avoiding full metadata output when unnecessary:

```bash
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'
```

Output for an SSH context looks like:

```text
ssh://deploy@qa-docker.example.internal
```

This is the **endpoint stored in client-side configuration**; it does not yet prove it reaches a real daemon or a trusted host. DNS could change, SSH host keys could change, the daemon could change, or someone could edit the context to point elsewhere.

### How do `docker context use` and `docker --context` differ?

```bash
# Change the default context for subsequent commands.
docker context use qa-ssh
docker context show

# Target the context ONLY for the command below, without changing defaults.
docker --context qa-ssh info
docker --context qa-ssh compose ls --all
```

In error-prone environments, **prefer the global flag `docker --context <name> ...` on each command**. It keeps the target self-documenting on the command line and reduces the risk of forgetting your default context is still production after finishing work. `--context` is a **Docker CLI** option placed before the `compose` subcommand as shown above.

If you used `docker context use` to switch defaults, **remember the previous default** and restore that exact name afterward — never assume `default` always points to your laptop. In multi-job CI scripts, avoid mutating a shared user's default context; passing the context explicitly is far easier to audit.

### Environment variables that can misdirect the target

Docker CLI also reads configuration sources such as:

```text
DOCKER_HOST
DOCKER_CONTEXT
DOCKER_TLS_VERIFY
DOCKER_CERT_PATH
COMPOSE_PROJECT_NAME
COMPOSE_FILE
COMPOSE_PROFILES
```

`DOCKER_HOST` can select a Docker endpoint directly; `DOCKER_CONTEXT` can select a context by name. They interact with the default context and CLI flags per Docker precedence rules. Passing `docker --context qa-ssh ...` explicitly selects the context for that command; however, in CI, **detect and reject unapproved environment overrides** so script readers never have to guess.

Example checking variables in Bash without dumping the whole secret-bearing environment:

```bash
printf 'DOCKER_HOST is set: %s\n' "${DOCKER_HOST:+yes}"
printf 'DOCKER_CONTEXT is set: %s\n' "${DOCKER_CONTEXT:+yes}"
docker context show
```

Unset variables print blank; to report exact status, the guard script later checks both variables. Never run unrestricted `printenv` in public CI, as it can leak tokens and passwords.

## 3. Creating an SSH Docker Context to an Authorized Remote Machine

Docker supports accessing a daemon over SSH, which is usually far safer than exposing the Docker API on a public TCP port. **Prerequisites before creating a context:** you have an authorized QA machine, an SSH account with necessary permissions, a host key verified from a trusted source, and a running Docker Engine on the target machine.

On the client machine:

```bash
docker context create qa-ssh \
  --docker "host=ssh://deploy@qa-docker.example.internal"
```

This command **creates context metadata on the client**; it does not copy applications, volumes, or images to the server. When using an SSH context, Docker CLI connects over SSH to the remote host and talks to that host's Docker Engine. The remote host needs compatible Docker/SSH setup and the `deploy` account must have daemon access.

Verify the stored endpoint:

```bash
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'
```

### Verify the SSH host key before trusting the target

Never use shortcuts like `StrictHostKeyChecking=no` just to bypass warnings. Host keys must be pinned in `known_hosts` or verified through an organization-approved SSH management mechanism. A non-mutating check:

```bash
ssh -o StrictHostKeyChecking=yes \
    -o BatchMode=yes \
    -o ConnectTimeout=5 \
    deploy@qa-docker.example.internal \
    'hostname'
```

This prints the hostname from the SSH server if authentication succeeds; **hostname is only a reference signal**, not absolute proof that the Docker daemon reached next is the expected daemon. Combine SSH host keys, approved endpoints, and information returned directly by the Docker Engine.

If a host key change is reported, **never blindly delete the `known_hosts` entry** to make the command succeed. Stop and verify whether a planned server replacement occurred or if a connection-redirection risk exists.

### Remote Docker permissions are high-privilege permissions

Users able to control a Docker daemon can typically create containers with dangerous mounts/privileges equivalent to root-level host administration. Adding a user to the `docker` group is **not** a minor permission grant. Use dedicated deployment accounts, restricted SSH keys, per-environment access control, logging/auditing, and keep remote test daemons separate from production.

Never place private SSH keys into Compose YAML, container images, or repositories. Never share Docker context/certificate directories over public channels: an mTLS context can carry sensitive metadata or authentication material when exported.

## 4. Never Expose an Unencrypted Docker API Just for Remote Access

Some older guides show:

```text
tcp://some-host:2375
```

This is an example of an **unprotected TCP endpoint**, **not a command to follow**. The Docker Engine API wields immense power; exposing an endpoint without TLS/auth allows anyone to control containers, filesystems, and the host.

Safer, policy-compliant options:

| Connection method | Nature | What must be verified |
| --- | --- | --- |
| Local Unix socket | Client calls local daemon over socket | Socket permissions, exact context, exact daemon/VM |
| `ssh://user@host` | Docker CLI tunnels over SSH to remote Engine | Host key, SSH identity, user/daemon permissions, approved endpoint |
| TCP with mutual TLS (mTLS) | Client and daemon authenticate via certificates over encrypted link | Trusted CA, server identity, client cert/key, port/firewall, rotation lifecycle |
| Unauthenticated/unencrypted TCP | Docker API over open network | **Never use** for real remote daemons |

If your organization deploys Docker API over TLS on port `2376`, use properly configured Docker contexts/certs and block unnecessary network access. Never lower `TLS_VERIFY`, use untrusted CAs, or send client private keys via chat/tickets. In this lesson, **SSH context** is the primary example to avoid opening Docker API ports.

## 5. Reading Real Docker Daemon Identity Before Sending Write Commands

`docker context inspect` reads only **the client-side endpoint record**; to learn which Docker machine actually responds, **query that endpoint** with read commands:

```bash
docker --context qa-ssh version

docker --context qa-ssh info \
  --format 'name={{.Name}} id={{.ID}} server={{.ServerVersion}} root={{.DockerRootDir}}'
```

Meaningful fields:

- `Name`: name reported by the Docker daemon; useful for matching against inventory, though hostnames can change or collide.
- `ID`: daemon/Engine identifier returned by `docker info`; useful as **a comparison signal against approved inventory**, though not a cryptographic certificate and can change if the Engine is reinstalled/reinitialized.
- `ServerVersion`: version of the Docker Engine receiving commands; distinct from the Docker CLI version on your laptop.
- `DockerRootDir`: data-root of the **target daemon**, typically on the remote machine's filesystem, not the client's project directory.

If an environment/version does not output an expected field, **do not guess the right value** and proceed with writes; inspect `docker --context qa-ssh info` and check another admin-approved identifier. Expected values are stored **independently** in inventory, CI secrets/policies, or QA host provisioning records — never take the current query's own output as "expected."

### Cross-check multiple signals, not just context name

```text
Context name qa-ssh?                 → Insufficient
Endpoint == ssh://deploy@QA-host?    → Better
SSH host key verified?               → Ensures SSH route meets policy
Docker Engine ID == QA inventory?    → Further confirms responding daemon
Project/volumes audited?             → Protects resources targeted by Compose
Credentials lack prod permissions?   → Limits blast radius if mistakes remain
```

A remote Docker host can run many different Compose projects. **Right daemon still does not guarantee right project.** Before altering containers or data, also verify project name, active networks/volumes, secrets, and bind mount paths.

## 6. Fail-Closed CI Guard: Never Run `up` Until Remote Identity Is Verified

A pipeline can require three values from **protected** CI configuration:

```text
APPROVED_CONTEXT=qa-ssh
APPROVED_ENDPOINT=ssh://deploy@qa-docker.example.internal
APPROVED_DAEMON_ID=<ID verified independently and stored in inventory>
```

Add a unique `TEST_RUN_ID`, such as `ctxdemo01`, to form test project `qa-ctxdemo01`. Values **must not** come from pull-request inputs or files editable by unauthorized users. The Bash snippet below only checks **the target and builds the project name**, without creating containers:

```bash
set -eu

: "${APPROVED_CONTEXT:?missing approved context}"
: "${APPROVED_ENDPOINT:?missing approved endpoint}"
: "${APPROVED_DAEMON_ID:?missing approved daemon id}"
: "${TEST_RUN_ID:?missing test run id}"

if [ -n "${DOCKER_HOST:-}" ] || [ -n "${DOCKER_CONTEXT:-}" ]; then
  echo "REFUSE: unexpected Docker endpoint overrides" >&2
  exit 21
fi

case "$TEST_RUN_ID" in
  ''|*[!a-z0-9-]*)
    echo "REFUSE: invalid TEST_RUN_ID" >&2
    exit 22
    ;;
esac

actual_endpoint="$(docker context inspect "$APPROVED_CONTEXT" \
  --format '{{.Endpoints.docker.Host}}')"
if [ "$actual_endpoint" != "$APPROVED_ENDPOINT" ]; then
  echo "REFUSE: Docker context endpoint mismatch" >&2
  exit 23
fi

actual_daemon_id="$(docker --context "$APPROVED_CONTEXT" info \
  --format '{{.ID}}')"
if [ -z "$actual_daemon_id" ] || [ "$actual_daemon_id" != "$APPROVED_DAEMON_ID" ]; then
  echo "REFUSE: connected Docker daemon identity mismatch" >&2
  exit 24
fi

project="qa-$TEST_RUN_ID"
printf 'Verified context=%s project=%s\n' "$APPROVED_CONTEXT" "$project"
```

**Additional mandatory conditions for real guards:**

1. SSH host/certificate identity must be verified at the connection layer before Docker Engine responds.
2. `APPROVED_ENDPOINT` and `APPROVED_DAEMON_ID` come from **trusted inventory**, never auto-populated by copying output from the endpoint just connected in the same job.
3. If the daemon ID changes due to a planned reinstallation, **halt deployment and update inventory through an approval process**, never whitelist arbitrary IDs.
4. `TEST_RUN_ID` must be **unique on that daemon** and bound to job ownership; valid-character checks are necessary yet do not guarantee uniqueness.
5. The guard must run **before** `compose up`, `run`, `down`, `volume rm`, or any side-effecting command. If any step fails, halt the pipeline and never "fall back" to the default context.

**Limitation:** Code capable of modifying SSH identities, Docker contexts, inventory, and pipelines can bypass many guardrails. For strict production/test separation, use test credentials incapable of administering production, separate runners/daemons, and independent network/authorization policies; a Bash script **cannot** serve as the sole security control.

## 7. Low-Risk Remote Lab: Two Services, No Bind Mounts, No Host Ports

To observe command targeting without affecting real services, the lab uses one small Compose file and a **unique QA project**. Service `app` is a long-lived Alpine container with a healthcheck and named volume; `smoke` is a one-off client in the `tools` profile that reads a marker from the same volume.

**Requirements:** QA Docker daemon authorized and verified per sections 5–6; Docker Compose V2 on the client machine; working network/SSH; remote Engine able to pull `alpine:3.20` or already cached. **Never run this lab on a production daemon**, even if the project has prefix `qa`.

### Step 1 — Prepare `compose.remote.yaml` on **the CLI machine**

Create a separate test directory on the client machine and save:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      TARGET_TAG: qa-context-lab
    command:
      - sh
      - -ec
      - |
        printf '%s\n' "$$TARGET_TAG" > /data/target-marker
        echo "APP_STARTED"
        exec sleep 3600
    volumes:
      - app_data:/data
    networks:
      - qa_net
    healthcheck:
      test: ["CMD-SHELL", "grep -qx 'qa-context-lab' /data/target-marker"]
      interval: 4s
      timeout: 2s
      retries: 5
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tools"]
    command:
      - sh
      - -ec
      - |
        grep -qx 'qa-context-lab' /data/target-marker
        echo "PASS: marker read from remote named volume"
    depends_on:
      app:
        condition: service_healthy
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: true
    networks:
      - qa_net

networks:
  qa_net:
    internal: true

volumes:
  app_data: {}
```

Configuration explanation:

- **No `ports`**: the lab opens no host ports on the remote machine, avoiding `localhost` confusion between laptop and QA host.
- **No `./path:/path` bind mounts**: avoids depending on whether a client folder exists on the remote host.
- **Named volume `app_data`** is created **on the QA daemon** when the stack runs there. Data does not transfer back to the laptop.
- **`TARGET_TAG`** is passed into the container. The YAML command writes `$$TARGET_TAG` so Compose leaves `$` for the **in-container** shell; writing `$TARGET_TAG` alone could cause Compose to interpolate from the laptop environment before creating the container.
- **Healthcheck** only reads the marker without writing data; it is not a full business test.
- **`smoke` has profile `tools`** and is invoked directly via `docker compose run --rm smoke`. It does not auto-run during baseline `up -d`, and the one-off container is removed on completion.
- **`qa_net.internal: true`** restricts external network egress per Engine mechanics; do not treat it as an absolute firewall if containers have other networks/paths. The lab grants no Docker socket or cloud credentials.

### Step 2 — Verify the remote target before running resource-creating commands

```bash
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'

docker --context qa-ssh info \
  --format 'name={{.Name}} id={{.ID}} server={{.ServerVersion}}'

docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml config --quiet
```

Proceed with the remaining steps only if endpoint/ID match **the approved QA machine**. `config --quiet` confirms the Compose model parses from the file **on the client**, yet **does not prove** the remote target is safe; calling `docker --context qa-ssh info` is what actually requires the target daemon to respond.

`qa-ctxdemo01` is an example name. On a shared QA daemon, substitute a **unique project name owned by this exercise** so you never collide with others' resources. Never run `up` if that project name already belongs to another person or job.

### Step 3 — Bring up the `app` service on the remote daemon

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml up -d app

docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml ps -a
```

Expect an `app` container running on the QA daemon, becoming `healthy` after passing healthchecks. `smoke` has not run. No ports are published on the host because the Compose file defines no `ports`.

Read logs using the same context:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml logs --tail=30 app
```

Expect to see `APP_STARTED` once the command reaches that line. `logs` streams back **to the CLI machine** over the Docker connection, yet the log source is the container running **on the QA daemon**.

### Step 4 — Run one-off smoke and inspect the named volume

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml run --rm -T smoke
```

Expected:

```text
PASS: marker read from remote named volume
```

This shows one-off `smoke` read the marker written by `app` into the named volume within **the same Compose project on the same target daemon**. It does not imply the laptop has `/data/target-marker` or that another daemon holds similar data.

Inspect directly from the still-running `app` container:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml exec -T app \
  cat /data/target-marker

docker --context qa-ssh volume inspect \
  qa-ctxdemo01_app_data
```

Expect the file to return `qa-context-lab`; the named volume is expected to be named `qa-ctxdemo01_app_data` under default rules. Use `docker --context qa-ssh volume inspect` to view the volume **on the remote host**. Running `docker volume inspect` without a context when default points to your laptop may report "No such volume" and mislead you into thinking data was lost.

### Step 5 — Compare against another daemon read-only

Only when you know an approved local context (for example `default` genuinely points to the local Engine on your machine), you can compare:

```bash
docker --context qa-ssh compose ls --all
docker --context qa-ssh volume ls

# Example only: the default context is NOT always local.
docker --context default compose ls --all
docker --context default volume ls
```

Projects and volumes on the two daemons can differ completely; that is expected behavior. **Never run create or delete commands on `default` just to compare.** One Docker context not showing a resource does not mean a resource on another daemon was deleted.

### Step 6 — Clean up **the right project on the right remote**, keeping volumes if needed

Only after re-confirming the QA context, that `qa-ctxdemo01` belongs to this lab, and no data needs protection:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml down

docker --context qa-ssh volume inspect \
  qa-ctxdemo01_app_data
```

Regular `down` removes project containers and networks without **deleting named volumes by default**. If the volume is no longer needed, deleting it requires a separate decision after auditing ownership; **never** run `docker volume prune`, `docker system prune`, or `down --volumes` on a shared daemon to "clean up quickly."

**Do not confuse removing a context with cleaning up a stack:** `docker context rm qa-ssh` deletes only the context entry **on the client**; it **does not stop or remove containers/volumes on the remote Engine**. Never remove a context before verifying necessary cleanup on the target host.

## 8. Verifying Actual Containers Belong to the Right Daemon and Project

To avoid acting on a similarly named container, use **labels and IDs on the chosen endpoint**:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml ps -a -q app
```

Grab the actual `CONTAINER_ID`, then:

```bash
docker --context qa-ssh inspect CONTAINER_ID \
  --format 'name={{.Name}} image={{.Config.Image}} state={{.State.Status}}'

docker --context qa-ssh inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.project"}}'

docker --context qa-ssh inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.service"}}'

docker --context qa-ssh inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
```

`CONTAINER_ID` is a placeholder; do not run literally. Expected labels for the lab app are `com.docker.compose.project=qa-ctxdemo01` and `com.docker.compose.service=app`. `.Mounts` will show the named volume attached to `/data` inside **the container managed by the remote daemon**.

Verify across multiple layers:

| Evidence | What does it check? | Limitation |
| --- | --- | --- |
| `context inspect` endpoint | Client-side host/protocol config | Does not prove the real daemon is responding |
| `docker --context qa-ssh info` | Real daemon, ID/name/server version | ID is not a security certificate; SSH/TLS identity still needed |
| `compose -p ... ps -a` | Containers in project on target daemon | Does not prove permissions or right app data |
| `docker inspect` labels | Project/service of specific container | Labels do not protect data from unauthorized operations |
| `docker inspect .Mounts` | Actual mount type/source/destination | Source paths belong to the daemon, not necessarily the client |
| `exec`/`run` smoke | Runtime and volume effects of test stack | Does not replace security checks or production egress tests |

Avoid hardcoding container names/IDs in automation: containers get recreated, IDs change, services scale to multiple replicas, and project names vary per job. Resolve IDs dynamically by current context + project + service; when scaled to multiple replicas, check all of them, not only the first ID.

## 9. Client vs. Server Paths: Where Remote Compose Fails Most Often

When running Docker Compose against a remote context, **not every path in the file is processed on the same machine**.

### Compose YAML, `.env`, and build context

- `-f compose.remote.yaml`: Compose plugin usually reads the file from **the CLI machine**. The file does not automatically exist on the remote host just because `up` succeeded.
- `.env`, `--env-file`, and `env_file:`: Compose reads these configuration sources client-side per its semantics to interpolate/supply environment variables. **Do not confuse** container environment variables with an `.env` file sitting on the remote host.
- `build.context: ./api`: with a compatible build backend, the build context is taken from **client source** and sent via the build mechanism to the target builder/Engine. The resulting image lives in the image store of the relevant builder/daemon, **not automatically on your laptop or every other daemon**. With buildx drivers and different outputs, verify where images are loaded or pushed.
- `volumes: [app_data:/data]`: named volumes have no relative host path; they are managed by **the target daemon**. This is a solid choice for remote labs.

### Bind mounts: source is the Docker daemon's filesystem

Compose snippet:

```yaml
# DO NOT blindly copy into remote deployments.
services:
  app:
    image: alpine:3.20
    volumes:
      - ./uploads:/data/uploads
```

**This does not mean `./uploads` on your laptop is uploaded into the remote container.** For bind mounts, Docker Engine needs a **source accessible on the host running the daemon**. How Compose resolves relative paths and remote platforms can cause the config to be rejected, or the resolved path to be missing/wrong on the target host. With short syntax, some setups even create unintended host directories.

For remote deployments:

1. Prefer **named volumes**, object storage, or data services with clear lifecycles when appropriate.
2. When bind mounts are mandatory, use **an absolute path provisioned and verified on the remote host**, with right user/SELinux/permissions and backups; never rely on a developer's local folder.
3. Use long syntax and control `bind.create_host_path` when supported by Compose to prevent accidental directory creation.
4. Verify `docker --context ... inspect ... --format '{{json .Mounts}}'` after creating containers, not just YAML.
5. Never bind mount the Docker socket, real database directories, or production secrets into test containers.

### File-based secrets/configs also need careful verification

`secrets: ... file: ./secret.txt` and `configs: ... file: ...` behave depending on the Compose backend/platform and how files are delivered to containers. **Never assume a secret file on a laptop is securely transferred to a remote Engine**, nor that remote host paths match the client. Verify the platform's actual secret delivery mechanism, source/target file permissions, and credential distribution workflow.

For production systems, prefer an approved infrastructure secret manager/secret store; never print passwords in `docker compose config`, build arguments, or SSH commands/logs. File-based secrets in local/remote setups do not automatically guarantee at-rest encryption or rotation.

### Host ports belong to **the target Docker daemon host**

If a remote service declares:

```yaml
ports:
  - "127.0.0.1:18080:8080"
```

then `127.0.0.1:18080` binds on **the remote Docker host** per its capabilities, **not** on the laptop running the CLI. `curl http://127.0.0.1:18080` on the laptop normally does not reach the remote service. For secure access, use an authorized VPN/ingress, or configured and controlled SSH local port forwarding:

```bash
# Example authorized SSH tunnel run on the client machine.
ssh -N -L 18080:127.0.0.1:18080 \
  deploy@qa-docker.example.internal
```

This tunnel only illustrates how a client can reach **remote loopback** when the remote service actually publishes that port. **The lab in section 7 defines no `ports`, so there is no endpoint to tunnel.** Never open Docker daemon port `2375` or disable host firewalls to work around app access errors.

## 10. Context, Project, and Profile: Three Independent Dimensions

A set of commands can select the same configuration across three distinct operational targets:

```bash
docker --context dev-ssh compose \
  -p storefront-dev -f compose.yaml up -d

docker --context qa-ssh compose \
  -p storefront-qa -f compose.yaml up -d

docker --context prod-ssh compose \
  -p storefront-prod -f compose.yaml up -d
```

These names only illustrate syntax; **never run production deploy commands just to test**. Real operations require approvals, daemon inventories, secrets, paths, policies, and dedicated rollback plans. The same `compose.yaml` file does not imply it is safe to run verbatim across dev, QA, and production.

| Question | What determines it |
| --- | --- |
| Which machine gets Docker resources created on it? | **Context/endpoint** selected for the command |
| Which group do containers, networks, and volumes belong to on that machine? | **Compose project name** |
| Which optional services join when running `up`? | **Profiles** and targeted services |
| What are the final environment variables, images, and mounts? | **`-f` set / env / Compose model** |
| Are containers truly running, healthy, and hitting the right DB? | **Runtime inspection, healthchecks, smoke tests** |

A service under `profiles: [debug]` still runs on **the active context's daemon** when targeted directly; profiles do not change Docker endpoints. Similarly, `-p storefront-qa` **has no protective effect** if you accidentally connect to `prod-ssh` with permission to create resources there.

Never use a fixed `container_name` when multiple projects/replicas are needed, as names collide on **the same daemon**. Resources with `external: true` or fixed names can also be **shared across projects** on the target daemon; project prefixes are not a complete security boundary.

## 11. Managing Context Lifecycles and Infrastructure Changes

Remote contexts also require management like infrastructure endpoints:

### Creating, updating, and inspecting

```bash
# Create context initially once QA endpoint is approved.
docker context create qa-ssh \
  --docker "host=ssh://deploy@qa-docker.example.internal"

# Inspect endpoint/metadata stored on client.
docker context inspect qa-ssh

# Update endpoint ONLY upon an approved server change.
docker context update qa-ssh \
  --docker "host=ssh://deploy@qa-new.example.internal"
```

**Never** update a context to point to another host while keeping the assumption "context `qa-ssh` = old machine." After changes, re-verify SSH host keys, Docker daemon ID/name, project ownership, paths, networks, secrets, and inventory.

### Removing a client context does not remove remote workloads

```bash
docker context rm qa-ssh
```

This deletes only context config **client-side**, and may refuse to remove an active or special context. It **does not replace `docker compose down`** and deletes no remote networks/volumes/containers. Anyone else holding a context/endpoint to that daemon can still manage those resources per their permissions.

Never export or commit Docker contexts/certificates and private keys into Git or public tickets. When SSH credentials are revoked or servers change, update inventory/host keys and CI secrets properly. A context name is not an immutable authentication record.

## 12. Safe Operational Workflow for Multi-Environment CI/CD

A deployment/test pipeline can follow this sequence:

```text
1. Determine target environment from trusted CI config
   ↓
2. Retrieve approved endpoint/SSH identity/daemon ID
   ↓
3. Fail closed if unexpected DOCKER_HOST/DOCKER_CONTEXT is set
   ↓
4. docker context inspect + docker --context ... info (read-only)
   ↓
5. Audit Compose files, overrides, profiles, secrets,
   volumes, bind mounts, ports, and project name
   ↓
6. docker --context ... compose -p ... config --quiet
   ↓
7. docker --context ... compose -p ... up -d
   ↓
8. ps -a / logs / health / smoke tests on the right daemon
   ↓
9. Record context, daemon ID, project, image, results
   ↓
10. Scoped cleanup; never daemon-wide prune/volume rm
```

For CI tests, prefer **a dedicated daemon or VM per job/environment** so test credentials have zero access to production. If forced to share a remote QA daemon, isolate project and volume IDs per job, and avoid fixed host ports and uncontrolled external resources. When exposing ports/public endpoints, enforce network identity and separate ingress checks.

### Illustrative commands after guard passes

Assuming the guard script from section 6 produced `project`, with `APPROVED_CONTEXT` and `APPROVED_DAEMON_ID` verified:

```bash
file="compose.remote.yaml"

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" config --quiet

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" up -d app

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" ps -a

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" run --rm -T smoke
```

This operational template applies **only after the target is approved**; it does not check ownership of pre-existing projects/resources itself, nor guarantee the smoke test is a complete business test. Real pipelines must enforce timeouts, check exit codes, capture logs on failure, avoid printing env/secrets, ensure no volumes/ports are shared with other projects, and authorize cleanup.

### Recording evidence without leaking secrets

A minimal operational log should include: job/run ID, requester, environment, **approved context name + endpoint**, daemon ID/name (if policy allows), Compose project name, commit/image digest, `ps` status, healthcheck, and smoke test results. Never store private SSH keys, client TLS keys, secret contents, or full `docker inspect .Config.Env` in public logs.

Fetching full `docker compose config` can occasionally expose interpolated variables and sensitive paths; prefer `config --quiet` and selective metadata queries. When needed for auditing, use protected log storage with redaction mechanisms.

## 13. Troubleshooting Common Remote Docker Context Issues

| Symptom | Possible cause | Controlled verification/fix |
| --- | --- | --- |
| `docker compose ps` empty on laptop, yet app still runs in QA | Command uses local context instead of QA daemon | `docker context show` then `docker --context qa-ssh compose -p ... ps -a`. |
| `context inspect` shows right endpoint yet `info` returns unexpected daemon | DNS/host changed, endpoint/context altered, or daemon reinstalled | Halt writes, verify SSH host key and inventory, ask admin confirmation. |
| SSH reports `Host key verification failed` | Host key untrusted or changed | Verify fingerprint via trusted channel; never disable host key checking. |
| SSH login succeeds yet Docker reports permission denied | User lacks access to Docker socket/daemon | Check permissions with target host admin; never casually grant docker group/root. |
| SSH transport fails to execute remote Docker command | Target host lacks Docker CLI/Engine, PATH, or SSH policy blocks command | Check Docker capability on remote host and supported user/SSH configuration. |
| TCP context reports certificate/TLS error | CA, server name, or client cert mismatch/expired | Verify PKI and rotation; never switch to port `2375` to bypass TLS. |
| `compose config --quiet` PASSES yet `up` deploys to wrong host | `config` validates Compose files, does not verify daemon ID | Require `docker --context ... info`/guard before side effects. |
| `./data:/data` works locally yet remote files missing | Bind mount source belongs to remote daemon, not auto-copied from laptop | Use named volume or verified remote absolute path; check `inspect .Mounts`. |
| `env_file` readable yet `./config` bind mount fails | Env files and bind sources differ in client/server handling | Distinguish Compose client inputs from Docker Engine sources on remote host. |
| `docker build` finishes yet local machine lacks image | Build used remote builder/daemon or separate output | Check builder/image store and `docker --context ... image ls`. |
| `curl localhost:18080` on laptop fails to reach remote app | `ports` published on remote host | Check remote bind IP, firewall, ingress, or approved tunnel. |
| `default` context also sees remote volume | `default` may point to the same remote daemon or similarly named resources | Compare endpoint and daemon ID per context; never guess "`default`=local". |
| Two differently named contexts modify the same service | Both point to the same Docker Engine/project | Compare `info .ID`, endpoints, project labels; coordinate ownership. |
| Remote DB empty after deploying same Compose file | Different volume/project/daemon, wrong `PGDATA`, or fresh cluster | Check Docker context, project, `.Mounts`, and volumes before migrating or deleting data. |
| `down` completes yet volume remains | `down` keeps named volumes by default | Normal behavior; delete only with approval and exact scope. |
| `context rm` done yet containers keep running | Removing context removes client metadata only | Reconnect via authorized daemon and manage stack with scoped Compose commands. |
| CI picks right context yet breaks production | That context points to prod, has prod rights, or Compose uses external endpoints/resources | Enforce environment isolation, verify endpoint/ID, least privilege, policies, and audits. |

### Five-step issue isolation workflow

```bash
# 1. Inspect the context/endpoint targeted by the script.
docker context inspect qa-ssh --format '{{.Endpoints.docker.Host}}'

# 2. Query that daemon directly; match ID against inventory.
docker --context qa-ssh info \
  --format 'name={{.Name}} id={{.ID}}'

# 3. Read only projects on that exact daemon.
docker --context qa-ssh compose ls --all

# 4. Inspect the exact project and service.
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml ps -a

# 5. Collect scoped logs; never print environments/secrets.
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml logs --tail=40 app
```

If daemon ID verification fails, **never run `up`, `down`, write-capable `exec`, or `volume rm`** to "see if it fixes it." If accidental production execution is suspected, halt side effects, preserve logs, and notify the owning team; never delete resources to cover traces.

## 14. Checklist Before Sending Compose Commands to a Remote Engine

- [ ] Know where Docker CLI runs, where the Docker daemon actually lives, and how both sides connect.
- [ ] Authorized to operate on **the exact approved remote host**; never use a production daemon as a lab playground.
- [ ] Verified context endpoint, SSH host key/TLS certificate, and daemon identity from an independent source.
- [ ] Do not rely on **context name** or `docker context show` alone to prove which machine receives commands.
- [ ] Prefer explicit `docker --context <approved-context> ...` over changing default context and forgetting to restore it.
- [ ] No unexpected `DOCKER_HOST`/`DOCKER_CONTEXT` overrides; CI uses a fail-closed guard.
- [ ] Selected exact `-p`, `-f`, profiles, environment variables, and effective Compose model.
- [ ] Project name is unique per environment/job; does not collide with another user's data on that daemon.
- [ ] No fixed `container_name` or host port causing unintended conflicts.
- [ ] `external` volumes/networks, bind mounts, and source paths reviewed on the **daemon host**, not just the laptop.
- [ ] Do not assume `.env`, Dockerfile build context, bind mounts, and secret files share the same file-transfer mechanics.
- [ ] Unencrypted TCP Docker API disabled; Docker SSH/mTLS credentials protected.
- [ ] Know published ports reside on **the remote host**, not CLI localhost.
- [ ] Verified `ps -a`, logs, healthchecks, labels, mounts, and smoke tests on the right context post-deploy.
- [ ] Cleanup scoped strictly to the permitted project; never run daemon-wide prune or `down --volumes` when data must be kept.
- [ ] Audit trail leaves out secrets, with response procedures if target verification fails.

## 15. Self-Check Questions

**Question 1:** You are inside `project-qa` on your laptop and run `docker compose up -d`. Are the containers guaranteed to run on your laptop? **No.** Check the actual Docker endpoint via context/overrides; current directory does not dictate which daemon receives commands.

**Question 2:** `docker context inspect qa-ssh` returns `ssh://deploy@qa-docker.example.internal`. Can you conclude the QA daemon is definitely right? **Not yet.** That is only client config; verify the SSH host key and `docker --context qa-ssh info`, matching daemon ID/endpoint against independent inventory.

**Question 3:** Does the same `-p shop` across two differently named contexts always collide on resources? **No if both contexts genuinely target separate daemons**; yet **yes it can collide** if both are aliases for the same daemon. Compare endpoints and daemon identities.

**Question 4:** `compose.yaml` sits on your laptop with bind mount `./uploads:/data`. Does Docker automatically upload `./uploads` to the remote Engine? **No.** Bind mount sources belong to a filesystem accessible by the daemon; use a valid remote path or switch to named volumes/suitable storage services.

**Question 5:** Remote Compose publishes `127.0.0.1:18080:8080`. Why does `curl http://127.0.0.1:18080` fail on the laptop? **Because the port is bound on the remote Docker host's loopback**, not the laptop's loopback. Use an approved access channel such as an SSH tunnel if needed.

**Question 6:** Does running `docker context rm qa-ssh` stop containers on the QA machine? **No.** It deletes only client-side context metadata; the remote stack keeps its own lifecycle.

**Question 7:** Why is a passing `docker compose config --quiet` insufficient for running `up` safely? **Because it validates the model, not Docker daemon identity, permissions, external volumes, or whether app endpoints point to production.**

**Question 8:** When using an SSH context, why should `StrictHostKeyChecking` not be disabled for convenience? **Because it removes SSH server identity verification**, increasing the risk of connecting to the wrong host or connection redirection.

**Question 9:** A pipeline checks context name `qa`, yet leaves `DOCKER_HOST` unchecked. What is the risk? **The effective Docker endpoint may differ from what the script author assumed**, depending on config/flag precedence; use explicit context flags plus guards checking overrides and endpoint/daemon ID.

**Question 10:** After `docker --context qa-ssh compose down`, the project disappears yet the named volume still exists. Is that normal? **Yes.** `down` preserves named volumes by default; inspect/delete volume commands must target the exact daemon and project rather than assuming data vanished.

**Conclusion:** Managing remote Docker contexts goes far beyond naming them `dev`, `qa`, or `prod`; what matters most is **verifying the exact Docker daemon that will receive commands**. Use explicit `docker --context ...`, match endpoints/SSH identities/daemon IDs against trusted inventory, and inspect Compose projects, mount paths, volumes, ports, secrets, and live results on **the target machine**. Separating the client filesystem from daemon-side resources and keeping cleanup strictly scoped ensures development, QA, and CI stay reproducible without accidentally modifying or deleting real environment data.
