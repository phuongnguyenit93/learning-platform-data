# Secrets, Configs, and Granting Them to Tasks

In Docker Swarm, an application can run across multiple worker nodes and be replaced by the scheduler when new versions roll out. When the application needs a database password, TLS private key, or configuration file, baking those values into images, environment variables, or copying them by hand onto every node introduces leak risks, version drift, and rotation headaches.

**Swarm secrets and Swarm configs** are two resource types designed for **service tasks**:

- **Secret** holds sensitive data such as passwords, tokens, and private keys. Swarm stores the object in the control plane, distributes it to authorized tasks, and on Linux mounts the decrypted content as a file inside an in-memory filesystem.
- **Config** holds **non-sensitive** configuration data such as Nginx configs, feature flags, or routing rules. Swarm delivers it as a file to authorized tasks, without the RAM-disk secret protections.
- **Service** defines desired state (image, replicas, secret/config references, mount targets, and policies). **Task** is an execution unit of the service on a node. When a new task launches from the service spec, the runtime mounts the granted files.

**Creating a secret does not grant it to every container.** For a task to read the file, you must explicitly **grant the object in the service spec**; standalone containers launched with `docker run` cannot directly access Swarm secret/config objects.

This lesson belongs to the **Docker Swarm** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, linking supply-chain security, Docker Engine, images/containers, Compose, volumes, and rollout operations. You will practice on a **dedicated lab Swarm** using synthetic data without printing secrets to logs.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish secret, config, service, task, manager, worker, and object lifecycles.
2. Explain how Swarm delivers secrets/configs to tasks, Linux mount paths, and Windows limitations.
3. State the security boundaries of Raft, mTLS, in-memory secrets, and Docker daemon ownership.
4. Use `docker secret create/ls/inspect/rm` and `docker config create/ls/inspect/rm`.
5. Grant objects via `docker service create --secret/--config` specifying `source`, `target`, `uid`, `gid`, and `mode`.
6. Verify task file delivery via service inspect/logs and file permission checks **without printing plaintext secrets to the console**.
7. Rotate objects via v2 objects, rolling updates, verification, and controlled rollback.
8. Author stack files using `secrets`/`configs` and explain differences between `docker stack deploy` and `docker compose up`.
9. Diagnose missing objects, permission errors, wrong targets, task update failures, and apps failing to reload credentials.
10. Build a checklist covering least privilege, release gates, auditing, and cleanup.

**Scope:** Linux Swarm services serve as the primary examples. Admin commands require **Swarm manager** access; never run `docker swarm init` on machines hosting real workloads.

## 2. Swarm grants data to services, then to tasks

~~~mermaid
flowchart TD
    ADMIN["CI / Swarm admin"] --> MANAGER["Swarm manager<br/>service spec + encrypted Raft log"]
    S["Secret token_v1"] --> MANAGER
    C["Config settings_v1"] --> MANAGER
    MANAGER --> SERVICE["Service api: grant secret + config"]
    SERVICE --> A["Task replica A on node 1"]
    SERVICE --> B["Task replica B on node 2"]
    A --> FA["/run/secrets/demo_token<br/>/etc/demo-settings.ini"]
    B --> FB["/run/secrets/demo_token<br/>/etc/demo-settings.ini"]
    MANAGER --> OTHER["Service metrics: granted separate config only"]
    OTHER -.-> NO["Cannot naturally read api's token"]
~~~

Distinct lifecycles by object:

| Object | Role | When does it change? |
| --- | --- | --- |
| Swarm secret | Immutable object holding sensitive data | Create v2 when bytes must change |
| Swarm config | Immutable object holding settings | Create v2 when content changes |
| Service | Desired state and list of granted objects | `service update` or `stack deploy` |
| Task | Unit created by scheduler to run a replica | Replaced on failure, scale, or spec update |
| Task container | Process, network, and filesystem view | Mounts files at task start; unmounts at task stop |
| Manager | Control plane, Raft, grant policy, scheduling | Admin access must be tightly protected |
| Worker | Executes scheduled tasks | Receives payloads only for relevant tasks |

Multiple services can share a secret **if explicitly granted**, though never merely by sharing an overlay network. Tasks receive files because the service holds a grant reference—not by discovering object names over DNS.

### 2.1. Grant and revocation flow

~~~mermaid
sequenceDiagram
    participant CI as Operator/CI
    participant M as Swarm manager
    participant W as Worker
    participant T as Task process
    CI->>M: docker secret create token_v1
    M->>M: Store in encrypted Raft log
    CI->>M: service create --secret token_v1
    M->>W: Schedule task + grant data
    W->>T: Mount secret as file (Linux in-memory)
    T->>T: Read path when needed
    CI->>M: service update to token_v2
    M->>W: New desired task spec
    W->>T: Stop old task and remove mount
    W->>T: Start new task with v2
~~~

**Bytes inside a running task's file are never updated in place** merely by creating secret v2. Updating the service spec prompts Swarm to spawn new tasks per the update strategy. During a rolling update, old and new tasks temporarily use **two different versions** simultaneously.

### 2.2. Tasks may run on nodes other than the manager

`docker service ps` on a manager tells you which node runs each task. Running `docker ps` on a manager lists only **containers on the manager daemon**; it does not display containers on workers. To `docker exec` into a task, connect to the **exact executing node** with container privileges.

## 3. Comparing secrets, configs, and other mechanisms

| Criterion | Swarm secret | Swarm config |
| --- | --- | --- |
| Intended for | Credentials, certificate private keys, tokens | App configs, Nginx configs, non-sensitive policies |
| Per-service grant | Yes | Yes |
| Default Linux file path | `/run/secrets/<secret_name>` | `/<config_name>` |
| Linux runtime mount | In-memory filesystem | File mount without secret RAM-disk isolation |
| Manager state | Encrypted Raft log | Also stored in encrypted Raft log, yet **not treated as secret** |
| Automatically becomes `ENV`? | No | No |
| Mutate object bytes in place? | No | No |
| Linux file owner/mode | Configurable | Configurable |
| Size limit | ~**500 KB**/object | ~**500 KB**/object |
| Usable with standalone `docker run`? | **No** | **No** |
| How to update | Create new → update service → retire old | Create new → update service → retire old |

The difference between configs and secrets **is not just the object name**. Docker Docs explain that both live inside the encrypted Raft log on managers, yet configs **are not designed to protect secrets at runtime** and do not use secret RAM-disk mounts. Never store passwords in configs merely because transport is encrypted.

### 3.1. Compared with environment variables

~~~text
DB_PASSWORD=actual-secret-value     ← avoid putting credentials in service env
DB_PASSWORD_FILE=/run/secrets/dbpw   ← non-sensitive file path only
~~~

Docker **does not automatically read secrets into env vars**. The entrypoint or application must support `*_FILE` or read the file directly. Env vars frequently leak in `docker service inspect`, logs, crash dumps, or telemetry; prefer secret files for passwords.

### 3.2. Compared with other storage options

- **Dockerfile `ARG`/`ENV`:** data leaks into image metadata, history, provenance, and logs; never put runtime secrets there.
- **BuildKit secret mount:** supplies credentials strictly during `RUN` at build time; never provides runtime credentials to services.
- **Named volume:** persistent storage like databases/uploads; separate lifecycle/backups, not secret management.
- **Bind mount:** requires source files present on every eligible node (or shared backend); error-prone for distributing credentials manually.
- **External secret manager:** valuable for dynamic credentials, IAM, auditing, and TTL rotation; requires explicit app integration.

## 4. Data protection: manager Raft, workers, and Linux tmpfs

### 4.1. Managers and the control plane

When an object is created, its payload travels to the manager over an mTLS-protected management channel. Secrets and configs are stored in the **encrypted Raft log**, replicated across managers for HA.

This **does not stop anyone with manager access from reading secrets**. An administrator authorized to deploy a service with that secret—or modify an image/entrypoint—can read its contents, making the Docker API/manager a **highly privileged security boundary**.

### 4.2. Only tasks with grants receive payloads

On Linux, decrypted secrets mount as files in an **in-memory filesystem** inside the task. Files unmount when the task stops; nodes not running a granted task never receive the decrypted secret. Configs mount as files without the secret RAM-disk guarantee.

**Never claim “secrets can never touch disk anywhere.”** An application holding read access can write the secret to a volume, stdout, cache, crash dump, or network. Host root admins and infrastructure memory/swap protections remain part of the threat model.

### 4.3. When a node temporarily loses manager connectivity

A running task with already-delivered data normally keeps access to its mounted secret/config when a worker disconnects from managers. Updates wait until the node regains desired state. Therefore, `--secret-rm` must not be viewed as **instant revocation** at the endpoint during a network partition.

For emergency revocation, rotate/revoke credentials **at the target system** (database, API provider, CA) and isolate the node per incident response procedures.

### 4.4. Swarm autolock and backups

Swarm autolock requires an unlock key to decrypt the Raft encryption key after manager restarts. When enabled, store the unlock key securely for on-call operators and manager recovery. This is a **cluster-wide operational decision**, never done casually in labs or production without change control.

Treat manager state backups as sensitive cluster data. Never copy Raft state files around like ordinary config files.

## 5. Limits of service-scoped security

- Any process inside a granted task can read the secret to do its job; if compromised, an attacker inherits that access.
- Default Linux file mode `0444` allows other users/processes **inside the same task container** to read the file (though not unrelated containers).
- UID/GID/mode tighten file permissions inside the container, yet do not replace app authorization, mTLS, network isolation, or host root controls.
- Never mount `/var/run/docker.sock` into ordinary services: it grants control over the rootful daemon.
- Never dump secrets to `docker logs` just to “confirm contents.”
- Emergency revocation requires updating credentials on the target backend, not just Swarm objects.
- Changing service image, entrypoint, placement, or task permissions all alter how secrets can be accessed.

### 5.1. Critical differences in Windows containers

Windows containers **lack a Linux-style tmpfs** for Swarm secrets. Docker Docs note that secrets in running Windows task containers may be stored as plaintext on the container root filesystem and deleted when the container stops. Enable BitLocker on Docker root volumes per Windows security guidance.

Windows uses internal directory/symlink paths defaulting to `C:\ProgramData\Docker\secrets` or `C:\ProgramData\Docker\configs`; **Linux UID/GID/mode flags are unsupported**. Never copy `/run/secrets` paths or Linux file permissions verbatim onto Windows services.

## 6. Preflight: verify you are on the lab Swarm manager

Before creating objects:

~~~bash
docker context show
docker version
docker info --format 'SwarmState={{.Swarm.LocalNodeState}} ControlAvailable={{.Swarm.ControlAvailable}}'
docker node ls
docker service ls
docker secret ls
docker config ls
~~~

Explanation:

- `SwarmState=active`: daemon participates in a Swarm.
- `ControlAvailable=true`: daemon normally acts as an administrable manager.
- `docker node ls` requires a manager; workers return a not-a-manager error.
- If `SwarmState=inactive`, never initialize Swarm arbitrarily on hosts holding real data or workloads.

**Lab prerequisites:** a test Docker Engine/Linux VM in Swarm mode with manager access and ability to pull `alpine:3.21`. If no Swarm exists yet, have an administrator set up a **dedicated lab cluster** per `docker swarm init` and advertise-address docs, or complete only the reading/design sections.

### 6.1. Use synthetic data only

This lab uses prefix `swlab007_` and synthetic literal `demo-only-swarm-007-v1`. These are **not real credentials**. Before acting, verify service, config, and secret names are unclaimed:

~~~bash
docker service ls --filter name=swlab007_
docker secret ls --filter name=swlab007_
docker config ls --filter name=swlab007_
~~~

If collisions exist, pick a new prefix **consistently** across every command. Never delete or overwrite someone else's objects; `create` rejects duplicate names.

## 7. Creating secrets and configs

### 7.1. Secret via stdin

~~~bash
printf 'demo-only-swarm-007-v1\n' \
  | docker secret create swlab007_token_v1 -
~~~

The `-` instructs Docker CLI to read bytes from stdin. Outside labs, secret payloads should originate from a secret manager or protected file—**never put real passwords into command lines, Git, logs, or CI YAML**.

~~~bash
docker secret ls --filter name=swlab007_
docker secret inspect swlab007_token_v1 \
  --format 'Name={{.Spec.Name}} ID={{.ID}}'
~~~

`docker secret inspect` returns metadata, **never exposing plaintext secret bytes from the control plane**. Hiding bytes from `inspect` does not stop a compromised manager from deploying a service configured to read the secret.

### 7.2. Config via stdin

~~~bash
printf 'version=1\nfeature_enabled=true\n' \
  | docker config create swlab007_settings_v1 -
~~~

~~~bash
docker config ls --filter name=swlab007_
docker config inspect swlab007_settings_v1 \
  --format 'Name={{.Spec.Name}} ID={{.ID}}'
~~~

Configs can be inspected/read more permissively than secrets; never store sensitive data in them. Both secrets and configs are capped at roughly **500 KB** per object; neither fits database dumps or large binaries.

### 7.3. Both objects are immutable

There is no command to mutate `swlab007_token_v1` or `swlab007_settings_v1` in place. Editing the **local source file** passed to `create` never updates the Swarm object. To rotate, create `v2`, update the service spec, and remove v1 once unreferenced.

## 8. Granting to services via `--secret` and `--config`

Without a custom target, on Linux:

~~~text
Secret: swlab007_token_v1
  → /run/secrets/swlab007_token_v1

Config: swlab007_settings_v1
  → /swlab007_settings_v1
~~~

To avoid editing app code during rotation, bind a stable target path:

~~~text
Secret source v1/v2 → /run/secrets/demo_token
Config source v1/v2 → /etc/swlab007-settings.ini
~~~

### 8.1. Create a service with explicit owner and file mode

~~~bash
docker service create \
  --name swlab007_reader \
  --replicas 1 \
  --user 10001:10001 \
  --restart-condition none \
  --secret source=swlab007_token_v1,target=demo_token,uid=10001,gid=10001,mode=0400 \
  --config source=swlab007_settings_v1,target=/etc/swlab007-settings.ini,uid=10001,gid=10001,mode=0444 \
  alpine:3.21 \
  sh -c '
    if test -s /run/secrets/demo_token && test -r /run/secrets/demo_token; then
      echo "secret file readable; content intentionally hidden"
    else
      echo "secret missing or unreadable" >&2; exit 1
    fi
    if test -r /etc/swlab007-settings.ini; then
      grep "^version=" /etc/swlab007-settings.ini
    else
      echo "config missing or unreadable" >&2; exit 1
    fi
    sleep 3600
  '
~~~

This command **mutates the Swarm cluster**; run only in the lab after creating both objects. `--user 10001:10001` pairs with secret ownership/mode `10001:10001,0400` so the app reads the secret without needing root. Because the config is non-sensitive, the example uses `0444`.

**Note:** Docker Docs state the default Linux mode is `0444`, not “root-only.” `uid`, `gid`, and `mode` restrict permissions **inside the task container**, while the granted process can still read its authorized files. Never use `chmod 777` or `--privileged` as a lazy workaround for permission errors.

### 8.2. Target and source are not the same thing

In `--secret source=swlab007_token_v1,target=demo_token`, `source` is the Swarm object name and `target` is the **filename** placed inside `/run/secrets/` on Linux. For configs, `target=/etc/swlab007-settings.ini` is an **absolute file path**.

Another service cannot read `/run/secrets/demo_token` just by knowing the path unless granted the secret in its own spec. File presence follows task mounts, not Docker DNS namespaces.

## 9. Verifying services and tasks without printing secrets

On the Swarm manager:

~~~bash
docker service ls --filter name=swlab007_reader
docker service ps --no-trunc swlab007_reader

docker service inspect swlab007_reader \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'

docker service inspect swlab007_reader \
  --format 'Configs={{json .Spec.TaskTemplate.ContainerSpec.Configs}}'

docker service logs --tail 30 swlab007_reader
~~~

Expected logs from a healthy running task:

~~~text
secret file readable; content intentionally hidden
version=1
~~~

**You never need to print secret values to prove the app can read the file.** Inspection confirms `SecretID`/`SecretName`, target path, UID/GID/mode, and references without exposing raw secret bytes via `docker secret inspect`.

### 9.1. Inspect file permissions on the executing node

~~~bash
docker service ps --no-trunc swlab007_reader

# Lists containers only on the current daemon, not cluster-wide
docker ps --filter label=com.docker.swarm.service.name=swlab007_reader \
  --format 'ID={{.ID}} Name={{.Names}}'
~~~

If the task runs on the **current node** and you verified its container ID:

~~~bash
docker exec CONTAINER_ID \
  sh -c 'id; ls -l /run/secrets/demo_token /etc/swlab007-settings.ini'
~~~

`CONTAINER_ID` is a placeholder. This prints metadata only, never secret contents. In multi-node clusters, a manager cannot `docker exec` into a task on another worker via its local Engine API; connect to the right node/daemon per diagnostic permissions.

### 9.2. Secrets do not appear in container images

Secrets are **runtime mounts** for Swarm tasks, never copied into image layers. Never run `docker commit` experimentally on tasks holding real secrets; even though Swarm mounts stay out of images, an application itself might copy secrets into writable layers, logs, or caches.

If secret data shows up in a built image or backup archive, investigate **application behavior** rather than claiming “Docker secrets broke.”

### 9.3. One task reads the file; multiple tasks share the grant

When scaling the service:

~~~bash
# Mutates cluster; run only in lab with sufficient resources
docker service scale swlab007_reader=2
docker service ps swlab007_reader
~~~

Every replica reads the granted secret/config per the shared service spec. **This does not mean Swarm stores secrets in a shared mutable volume across replicas.** Each task gets its own isolated mount—far safer than manually syncing host directories to every worker.

In production, tasks can be rescheduled onto different nodes at any time. Keeping credentials outside images lets tasks scale/replace cleanly without rebuilding images, though `--replicas=2` alone never makes a stateful app HA.

## 10. Object lifecycle: create, grant, revoke, delete

~~~mermaid
flowchart LR
    C["Create secret/config object"] --> O["Immutable object in Swarm"]
    O --> G["Grant in service task template"]
    G --> T["Scheduler spawns task"]
    T --> M["Task mounts file"]
    M --> U["service update: add/rm references"]
    U --> N["New task per new spec"]
    N --> STOP["Old task stops and mount unmounts"]
    STOP --> RM["Delete old object only when unreferenced"]
~~~

Command matrix:

| Operation | Secrets | Configs |
| --- | --- | --- |
| Create object | `docker secret create` | `docker config create` |
| List objects | `docker secret ls` | `docker config ls` |
| Inspect metadata | `docker secret inspect` | `docker config inspect` |
| Grant at service create | `docker service create --secret` | `docker service create --config` |
| Add grant on update | `docker service update --secret-add` | `docker service update --config-add` |
| Remove grant | `docker service update --secret-rm` | `docker service update --config-rm` |
| Delete object | `docker secret rm` | `docker config rm` |

**No operation edits bytes of an existing secret/config in place.** Mid-rollout, some tasks run v1 while others run v2; never revoke v1 at the backend before all tasks finish transitioning.

### 10.1. Why can deleting an object be rejected?

~~~text
secret 'swlab007_token_v1' is in use by ... service
~~~

This protection prevents deleting **an object still referenced by a service**—it is not a Unix filesystem permission error. Steps:

1. Identify all services referencing the object.
2. Update or remove the reference per change plan.
3. Wait for rollout convergence and verify new tasks.
4. Once zero references remain, delete the object if retention/rollback policies permit.

**Never delete a production service just to let Docker delete a secret.**

## 11. Rotating secrets: swap source, keep target stable

To avoid changing application code on every credential rotation, use versioned object names with a **stable target path**:

~~~text
Swarm source 1: swlab007_token_v1  ──┐
                                     ├── /run/secrets/demo_token
Swarm source 2: swlab007_token_v2  ──┘
                 (one selected per task spec)
~~~

### 11.1. Create the lab's v2 secret

~~~bash
printf 'demo-only-swarm-007-v2\n' \
  | docker secret create swlab007_token_v2 -
~~~

In production, creating secret v2 normally **requires provisioning the v2 credential first on the database/provider**. Docker does not generate app passwords or update external IAM permissions automatically.

### 11.2. Update the service to swap only the secret

~~~bash
docker service update \
  --secret-rm swlab007_token_v1 \
  --secret-add source=swlab007_token_v2,target=demo_token,uid=10001,gid=10001,mode=0400 \
  --update-parallelism 1 \
  --update-delay 5s \
  --update-failure-action pause \
  swlab007_reader
~~~

This mutates the **service spec**, prompting Swarm to replace tasks per rolling update settings. It does not edit v1 file bytes or hot-swap secrets inside old processes.

If errors occur during update:

~~~bash
docker service ps --no-trunc swlab007_reader
docker service inspect swlab007_reader \
  --format 'UpdateStatus={{json .UpdateStatus}}'
docker service logs --tail 100 swlab007_reader
~~~

With `--update-failure-action pause`, rollout halts on failure so operators can investigate. Inspect actual state rather than assuming `exit 0` from the CLI means every replica is healthy.

### 11.3. Three real rotation phases

| Phase | Target system (e.g. DB/API) | Swarm service | Requirement |
| --- | --- | --- | --- |
| Prepare | Create/enable v2 credential, keep v1 valid if policy allows | Still uses v1 | Both credentials work concurrently |
| Switch | Ensure v2 authenticates cleanly | Grant v2, roll tasks in batches | Health/readiness, traffic, logs |
| Retire | Revoke v1 once zero clients use it | Drop v1 ref, respect rollback policy | Assess rollback/downtime impact |

If the backend **supports only one credential at a time**, plan a maintenance window and proper update order; Swarm secret rotation **does not automatically guarantee zero downtime**.

### 11.4. Why rollback must consider v1

~~~bash
# Run only when approved in the target environment
docker service rollback swlab007_reader
~~~

Rollback restores the previous service spec, including v1 secret references. If password/token v1 was already revoked on the backend, rolling back the container **does not revive v1**.

During a credential-leak incident, **never re-enable compromised old credentials** just for rollout convenience. Deploy forward with clean fallback images/configs/credentials meeting security policy.

## 12. Rotating configs: new object with stable target path

Create config v2:

~~~bash
printf 'version=2\nfeature_enabled=false\n' \
  | docker config create swlab007_settings_v2 -
~~~

Update the service:

~~~bash
docker service update \
  --config-rm swlab007_settings_v1 \
  --config-add source=swlab007_settings_v2,target=/etc/swlab007-settings.ini,uid=10001,gid=10001,mode=0444 \
  --update-parallelism 1 \
  --update-delay 5s \
  --update-failure-action pause \
  swlab007_reader
~~~

Verify:

~~~bash
docker service ps --no-trunc swlab007_reader
docker service inspect swlab007_reader \
  --format 'Configs={{json .Spec.TaskTemplate.ContainerSpec.Configs}}'
docker service logs --tail 50 swlab007_reader
~~~

Expected output from the new task:

~~~text
secret file readable; content intentionally hidden
version=2
~~~

**If an app reads config only at startup, swapping the config object won't reload running processes directly.** Task replacement restarts the app against the new file, though you must still verify `service update`, health/readiness, and the live version served by processes.

### 12.1. Swapping secret and config in a single update

Once both v2 objects exist, both references can swap in **one service spec update** rather than two separate task replacements:

~~~bash
# Pattern when the service currently references both v1 objects
docker service update \
  --secret-rm swlab007_token_v1 \
  --secret-add source=swlab007_token_v2,target=demo_token,uid=10001,gid=10001,mode=0400 \
  --config-rm swlab007_settings_v1 \
  --config-add source=swlab007_settings_v2,target=/etc/swlab007-settings.ini,uid=10001,gid=10001,mode=0444 \
  --update-parallelism 1 \
  --update-failure-action pause \
  swlab007_reader
~~~

**Do not run right after lab steps 11 and 12:** by then the service already runs v2 and has no v1 references left to remove. This is an **alternative single-rollout pattern** when swapping secret and config together.

Batching object updates requires ensuring compatibility between them—for instance, app v2 expecting config schema v2 and credential v2. Avoid bundling unrelated changes that complicate failure triage.

### 12.2. Config versioning and naming conventions

Suggested naming patterns:

~~~text
payments_db_password_202611
payments_app_settings_20261130
web_tls_key_2026q4
nginx_config_v18
~~~

Never embed **secret values** in object names or labels. Include only management metadata: owning service, environment, version, change reference, and rotation schedule.

### 12.3. Templated configs have special caveats

Swarm configs support `--template-driver golang` on supported Engines, rendering template content per task context at container creation.

~~~bash
# Pattern only when a valid template file has been prepared
docker config create \
  --template-driver golang \
  app_config_template_v1 \
  /path/to/app-config.tmpl
~~~

Never use templates to print secrets into configs. **Config templates are not an external secret manager**, and metadata/env injected into templates risks exposure. Templating also preserves object immutability.

## 13. How real applications read secrets and configs

### 13.1. App reads files directly

Python example reading a secret **without printing contents**:

~~~python
from pathlib import Path

secret_path = Path("/run/secrets/db_password")
config_path = Path("/etc/myapp/settings.ini")

db_password = secret_path.read_text(encoding="utf-8").rstrip("\n")
app_config = config_path.read_text(encoding="utf-8")

if not db_password:
    raise RuntimeError("Database password file is empty")

# db_password is used strictly to open the DB connection safely;
# never place it in logs, metrics, or exception text.
~~~

`rstrip("\n")` handles trailing newlines. **Do not strip whitespace blindly on real credentials**: some systems treat spaces/newlines as part of the secret; parse according to exact secret format specs.

### 13.2. Some images support `*_FILE` environment variables

Pattern:

~~~yaml
environment:
  DB_PASSWORD_FILE: /run/secrets/db_password
~~~

However, **`DB_PASSWORD_FILE` is not a universal Docker standard**; check whether the specific image/entrypoint implements it. MySQL, MariaDB, Postgres, and custom apps may use different variable names or omit support entirely.

### 13.3. DB passwords and TLS certificates have distinct lifecycles

- **DB passwords:** updating the secret file does not alter an existing database user's password. Many official DB images honor `*_FILE` **only when initializing an empty data directory**; existing persisted DB data retains whatever credential was stored originally.
- **TLS certificates/private keys:** web servers may load them once at startup, requiring reload or task restart, plus matching cert chains and keys.
- **OAuth/API tokens:** providers may allow overlapping dual tokens or enforce instant revocation, shaping update/rollback strategy.
- **Feature configs:** apps may require restart or implement hot reload per their own semantics.

**Swarm manages file delivery, not the application's reload semantics.**

## 14. Docker Stack: declaring secrets/configs in Compose-style YAML

`docker stack deploy` manages **Swarm services** from Compose-compatible files. Example referencing **pre-created objects with `external: true`**:

~~~yaml
services:
  api:
    image: alpine:3.21
    user: "10001:10001"
    command:
      - sh
      - -c
      - 'test -r /run/secrets/demo_token && grep "^version=" /etc/swlab007-settings.ini && sleep 3600'
    secrets:
      - source: app_token
        target: demo_token
        uid: "10001"
        gid: "10001"
        mode: 0400
    configs:
      - source: app_settings
        target: /etc/swlab007-settings.ini
        uid: "10001"
        gid: "10001"
        mode: 0444
    deploy:
      replicas: 1
      update_config:
        parallelism: 1
        order: stop-first
        failure_action: pause

  observer:
    image: alpine:3.21
    command: ["sh", "-c", "cat /public-settings.ini; sleep 3600"]
    configs:
      - source: app_settings
        target: /public-settings.ini
    deploy:
      replicas: 1

secrets:
  app_token:
    external: true
    name: swlab007_token_v2

configs:
  app_settings:
    external: true
    name: swlab007_settings_v2
~~~

Save as `swlab007-stack.yml` in a **dedicated lab folder**. `swlab007_token_v2` and `swlab007_settings_v2` must already exist on the **target Swarm**. Here:

- `api` receives both the secret and the config.
- `observer` receives **only** the config, never the secret.
- `source: app_token` is the **YAML logical key**, mapped to Swarm object `name: swlab007_token_v2`.
- `target: demo_token` sets the Linux secret filename inside the task.
- `deploy.update_config` governs task replacement during service updates.
- Mounted files are read-only by default; declaring writable mode bits does not make them writable.
- `alpine:3.21` is a demo image; production requires pinned digests/signatures and real apps.

### 14.1. Validate YAML before deploying

~~~bash
docker stack config --compose-file swlab007-stack.yml
~~~

This evaluates input config, yet **does not prove external objects exist on the manager or that tasks will start**. Verify explicitly:

~~~bash
docker secret inspect swlab007_token_v2 \
  --format '{{.Spec.Name}}'
docker config inspect swlab007_settings_v2 \
  --format '{{.Spec.Name}}'
~~~

### 14.2. Deploy the stack on the lab Swarm manager

~~~bash
docker stack deploy \
  --compose-file swlab007-stack.yml \
  swlab007

docker stack services swlab007
docker stack ps --no-trunc swlab007

docker service inspect swlab007_api \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'

docker service inspect swlab007_observer \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'
~~~

`swlab007_api` and `swlab007_observer` are the expected stack-prefixed service names. `docker service inspect` proves the service spec grants those references—**not that the service has zero bugs or never leaks data itself**.

### 14.3. `docker stack deploy` vs. `docker compose up`

| Aspect | `docker stack deploy` | `docker compose up` |
| --- | --- | --- |
| Target | Swarm services via manager | Containers and networks on local Docker Engine/context |
| Secrets | Swarm secret objects | Local file bind mounts / Compose mechanism |
| Configs | Swarm configs | Compose/runtime mechanism; not identical |
| Scheduling | Swarm tasks across nodes | Single Docker Engine/Compose deployment |
| `deploy.replicas` | Swarm scheduler | Only partially handled by Compose options |
| `build:` | **Does not build images in stack deploy** | Builds images via Compose |
| `depends_on` | Not a Swarm startup-order gate | Compose has local ordering/condition behavior |
| Manager access | Required | No Swarm manager needed |
| Permissions for `secrets.file` | Swarm task secret/config grants | Local Compose bind mounts may ignore `uid/gid/mode` |

For a stack to run, **images must exist in a registry pullable by all nodes** or be present where scheduled. `docker stack deploy` never replaces `docker buildx build --push`. The lab uses public Alpine so no pre-build is needed.

### 14.4. Declaring source files in a stack deploy

Another stack file might declare:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt

configs:
  nginx_config:
    file: ./nginx.conf
~~~

`docker stack deploy` creates **Swarm objects** from local files on deploy; with `external: true`, it reuses existing objects and fails if missing. Source files live on the **machine running the deploy CLI**, not paths accessed directly by workers later.

**Never commit `./secrets/db_password.txt` to repositories.** For real credentials, prefer CI secret managers + audited Swarm create/rotation workflows, with clear ownership of object lifecycles.

### 14.5. Never assume all Compose features run in Swarm

`docker stack deploy` supports a **subset/legacy version** of the Compose schema; newer `docker compose`-only features may be ignored or incompatible. Specifically, top-level Compose `environment:` secret sources are **unsupported by `docker stack deploy`** per docs.

Example **suitable only for supported local Compose**, not portable verbatim to stacks:

~~~yaml
secrets:
  token:
    environment: MY_TOKEN
~~~

Use managed source files or `external:` Swarm secret objects instead. Always read warnings emitted by `docker stack deploy`, never assuming passing `docker compose config` means Swarm stack behaves identically.

## 15. Rolling updates and zero-downtime: assumptions to verify

Changing a service secret/config reference **replaces tasks**. A policy like:

~~~text
replicas = 3
parallelism = 1
order = stop-first
delay = 5s
failure_action = pause
~~~

governs available replicas and rollout duration. With `stop-first`, Swarm stops the old task before starting the new one, so **zero downtime is not guaranteed** with low replica counts or slow startups.

`start-first` reduces serving gaps yet creates **overlapping tasks**: verify port-binding conflicts, volume locking, database migrations, network capacity, and credential overlap before enabling.

### 15.1. Revoked secrets may persist in old tasks

Running tasks—especially on workers disconnected from managers—retain access to previously delivered files until stopped and unmounted. Separate:

- **Revoking grant on Swarm service spec:** blocks future tasks under the updated spec from receiving it.
- **Revoking credential at target system:** invalidates the password/token/certificate at the auth backend.
- **Stopping/rotating tasks:** moves workloads to the new version and terminates processes holding the old secret.

None of those steps replaces the other two. During a leaked-token incident, apply **fail-closed** controls and deliberate response rather than waiting passively for rollouts to finish.

### 15.2. Auditing rollouts and healthchecks

~~~bash
docker service ps --no-trunc swlab007_reader
docker service inspect swlab007_reader \
  --format 'UpdateStatus={{json .UpdateStatus}}'
docker service inspect swlab007_reader \
  --format 'Spec={{json .Spec.TaskTemplate.ContainerSpec}}'
~~~

`Spec` can include **environment variables and metadata**. Dump full specs only in authorized environments and sanitize before sharing logs; never put raw `DB_PASSWORD` into env vars on real services.

Healthchecks should verify useful behavior while **never printing secrets** or passing credentials in URL query strings.

## 16. Least-privilege design for service tasks

Start by asking **what does this service genuinely need?**

| Service | Secret to grant | Config to grant | What NOT to grant |
| --- | --- | --- | --- |
| `api` | Dedicated API DB role token | App settings | Root DB password, other services' certs |
| `proxy` | TLS private key and certificate when secured properly | Reverse-proxy config | DB credentials |
| `worker` | Dedicated queue credential | Worker settings | HTTPS proxy private key |
| `metrics` | Scrape token only if required | Metrics config | Application DB password |
| `migration-job` | Time-bounded migration credential | Migration flags | Permanent credentials kept after job ends |

**Sharing a Swarm network does not mean sharing secret permissions.** Restrict grants at the service spec, drop capabilities, run non-root where possible, never mount the Docker socket, harden manager/worker hosts, and keep secrets out of env vars and images.

### 16.1. Target paths and Linux permissions

When running non-root:

~~~text
process user: 10001:10001
secret file:  /run/secrets/demo_token
owner/mode:   10001:10001, 0400
config file:  /etc/swlab007-settings.ini
mode:         0444
~~~

If the secret mounts as `root:root 0400`, UID 10001 fails with `Permission denied`. Fix **UID/GID/mode on the service grant per policy** rather than attempting `chmod` on Swarm's read-only mount.

### 16.2. File permissions vs. object management permissions

`mode=0400` controls OS file read access inside the task; it does not control **who can run `docker service update` to grant an object**. Manager CLI/API authorization requires separate controls (admins, CI identities, network boundaries, auditing).

### 16.3. Avoid printing secrets in logs or health output

Anti-patterns:

~~~bash
# Examples NEVER TO RUN against real secrets:
docker exec CONTAINER_ID cat /run/secrets/db_password
set -x
echo "$DB_PASSWORD"
~~~

Safe verification checks file existence/size/permissions, tests real backend connectivity with redacted errors, and audits version-change events. **Never put token/password contents into CI stdout, JSON logs, crash reporters, metrics labels, or command arguments.**

## 17. Windows tasks: distinct design requirements

Swarm secrets and configs support Windows services, yet **never assume Linux parity**:

- No RAM-disk/tmpfs stores decrypted secrets in memory like Linux.
- Docker Docs warn that secrets inside running Windows containers may exist as plaintext on the container root filesystem until container stop.
- Enable BitLocker on Docker root volumes to protect data at rest.
- Windows uses `C:\ProgramData\Docker\secrets` and `C:\ProgramData\Docker\configs` via internal directories/symlinks; never hardcode internal implementation paths.
- Linux UID/GID/mode attributes **do not apply** like Linux.
- Verify Windows task identities/ACLs with appropriate user/system permissions.
- Windows apps must read Windows target paths; `/run/secrets/...` is not the default path.

Linux Alpine/`--user 10001` lab examples **cannot transfer verbatim** to Windows services.

## 18. Controlled lab cleanup preserving rollback windows

Once verified that services/stacks belong strictly to the lab, clean up in order:

~~~bash
# 1. Stop the service created by docker service create (lab only)
docker service rm swlab007_reader

# 2. If the isolated lab stack was deployed, remove that stack
docker stack rm swlab007

# 3. Verify zero services still reference the objects
docker service ls --filter name=swlab007_
docker secret ls --filter name=swlab007_
docker config ls --filter name=swlab007_
~~~

Only once **zero service references remain**, delete the synthetic lab objects:

~~~bash
docker secret rm swlab007_token_v1 swlab007_token_v2
docker config rm swlab007_settings_v1 swlab007_settings_v2
~~~

`docker stack rm` deletes objects **created/owned by the stack**, whereas `external: true` objects keep independent lifecycles and are not automatically removed with the stack. Wait for tasks to terminate and verify references before removing objects.

**In production:** keep retention/rollback windows, check all referencing services, back up, and audit. Never run `docker swarm leave --force` to clean up a lab on a shared host; that can break or disrupt the cluster.

## 19. Symptoms and diagnostic guide

| Symptom | Possible cause | First read/check step |
| --- | --- | --- |
| `This node is not a swarm manager` | CLI points to a worker, not a manager | `docker context show`, `docker info .Swarm` |
| `This node is not a swarm manager` despite logging into right host | Wrong daemon/context, or node role changed | `docker node ls` on authorized manager |
| `This node is not a swarm manager` on `docker secret ls` | Secret admin commands require a manager | Check Swarm membership/role |
| `This node is not part of a swarm` | Swarm mode inactive | `docker info`; use dedicated lab cluster |
| `secret not found` on service create/update | Wrong object name/cluster, or not created yet | `docker secret ls`, `docker context show` |
| `config not found` on service deploy | Wrong external object name | `docker config ls`, stack YAML mapping |
| `secret already exists` | Immutable object name collision | List objects, create a new versioned name |
| `config already exists` | Edited local file doesn't update existing object | Create new config version, update reference |
| `secret is in use by service` on `rm` | Service spec still references it | `docker service inspect`, remove grant first |
| `config is in use by service` on `rm` | Service still holds grant | `--config-rm`, roll out, then clean up |
| App misses `/run/secrets/demo_token` | Wrong target name or grant missing | `service inspect .Spec.TaskTemplate.ContainerSpec.Secrets` |
| App reads `/run/secrets/token_v1` yet only `demo_token` exists | Confused `source` and `target` | Inspect service spec, align app/file path |
| Secret file `Permission denied` | Non-root user UID/GID/mode mismatch | `docker service inspect`, `ls -l`, `id` on task |
| Config file `Permission denied` | Target/mode, parent path, LSM | Inspect configs, read-only runtime checks |
| Config file unchanged after editing local source | Swarm configs are immutable snapshots | Create v2, run service update |
| New task runs yet app still uses v1 | App cache, wrong source/target, backend credential unchanged | Check app reload behavior, spec, service logs |
| Rolling update stops at `paused` | New task failed or healthcheck timed out | `service inspect .UpdateStatus`, `service ps --no-trunc` |
| Stack `observer` also receives secret | Stack YAML granted secret too broadly | Review `services.observer.secrets`, inspect service |
| `docker ps` on manager misses task | Task scheduled onto another worker node | `docker service ps`, `NODE` column |
| `docker exec` doesn't find container ID | CLI talking to different node's daemon | Connect SSH/context to task node, verify ID |
| `docker compose up` uses `secrets.file` with no Swarm object | Local Compose uses different delivery | Compare `compose up` vs. `stack deploy` |
| `docker stack deploy` rejects `environment:` secret | Compose-only feature | Use `file:` or `external:` |
| Stack warns `build` unsupported/ignored | Swarm stack never builds images | Push image to registry beforehand |
| Task fails pulling image on worker | Image missing from registry or lacking auth | `docker service ps --no-trunc`, registry access |
| Secret file updated yet DB rejects password | DB backend account password unchanged | Verify backend credential rotation |
| Old task keeps using v1 during network partition | Worker retains delivered mount | Check node state, external revoke policy |
| Swarm secret appears in app logs | App or startup script printed secret | Stop leak, redact, rotate credential |
| Config contains a token in inspect output | Secret misclassified as config | Migrate to secret and rotate credential |
| Windows service lacks `/run/secrets` | Windows differs from Linux | Check Windows target paths/ACLs and docs |
| Windows UID/GID/mode ignored | Linux attributes ignored on Windows | Use Windows security model |
| `service logs` empty | Driver/config issue or process logged nothing | `service ps`, node logs, app behavior |
| Stack removed yet external object remains | `external: true` outlives stack | Check references and remove separately |
| Cannot remove old secret after rotation | Another service still references v1 | List referencing service specs, coordinate owners |

### 19.1. Read-only incident procedure

~~~bash
# A. Right manager and swarm?
docker context show
docker version
docker info --format 'Swarm={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'

# B. Do objects exist?
docker secret ls
docker config ls

# C. What does the service spec grant?
docker service inspect TEN_SERVICE \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'
docker service inspect TEN_SERVICE \
  --format 'Configs={{json .Spec.TaskTemplate.ContainerSpec.Configs}}'

# D. Which node runs the task and what errors occurred?
docker service ps --no-trunc TEN_SERVICE
docker service inspect TEN_SERVICE \
  --format 'UpdateStatus={{json .UpdateStatus}}'

# E. Retrieve bounded/redacted logs only
docker service logs --tail 100 TEN_SERVICE
~~~

Replace `TEN_SERVICE` with a real service name; never run placeholders. While read-only, these commands **can expose sensitive endpoints, image names, labels, or environment metadata**—sanitize outputs before sharing.

### 19.2. Diagnostic tree

~~~mermaid
flowchart TD
    A["Task cannot read secret/config"] --> M{"Connected to Swarm manager?"}
    M -->|No| CTX["Fix Docker context / manager role"]
    M -->|Yes| OBJ{"Does source object exist?"}
    OBJ -->|No| MAKE["Check version / external source"]
    OBJ -->|Yes| GRANT{"Does service spec grant right object?"}
    GRANT -->|No| SP["Fix service/stack declaration"]
    GRANT -->|Yes| TASK{"Did new task start on target node?"}
    TASK -->|No| PS["docker service ps / rollout errors"]
    TASK -->|Yes| FILE{"File path + UID/GID/mode match?"}
    FILE -->|No| PERM["Fix target/ownership per policy"]
    FILE -->|Yes| APP{"Did app reload credentials/config?"}
    APP -->|No| RESTART["Check startup/reload and backend rotation"]
    APP -->|Yes| OK["Test connectivity, log redaction, release readiness"]
~~~

Follow this order so you never mistake **a missing Swarm object** for **a wrong app path**, nor confuse **successful file mounting** with **an updated credential on the backend DB**.

## 20. Common production scenarios

### 20.1. Delivering TLS keys to a reverse proxy

A reverse proxy needs a private key, certificate, and listener config:

~~~text
Service gateway:
  secret gateway_tls_key_2026q4 → /run/secrets/tls.key
  secret gateway_tls_cert_2026q4 → /run/secrets/tls.crt
  config gateway_nginx_v18 → /etc/nginx/conf.d/default.conf
~~~

While public TLS certificates aren't secret, private keys **must be protected**. Docker secrets do not replace CA policy, revocation, hostname/SAN validation, TLS tuning, or mTLS between services.

When Nginx needs a reload, perform a rolling task update or authorized reload—never assume creating secret v19 automatically updates running tasks.

### 20.2. Database passwords: client and backend alignment

Suppose an API uses `db_password_v1`:

1. Create the v2 credential inside the database per DB tooling.
2. Create Swarm secret v2 from a secure source.
3. Grant v2 to the API service while keeping v1 valid during transition if policy allows.
4. Monitor task updates, connection pools, retries, and auth errors.
5. Revoke v1 inside the database once zero old clients remain.
6. Delete Swarm secret v1 after the rollback window and once unreferenced.

**Never declare a database password rotated just because `docker secret ls` shows a new object.** DBs often store credentials inside persisted storage and ignore `*_FILE` variables on restarts once initialized.

### 20.3. A worker isolated from managers

Tasks keep reading already-granted secrets while their node is disconnected. Running `docker service update --secret-rm` on a manager does not instantly strip cached secret access on an unreachable worker.

Incident runbooks must separate:

- Revoking identity/credentials at the external provider.
- Recovering or isolating the worker node.
- Safely draining/redeploying tasks once connectivity returns.
- Assessing node compromise and preserving forensic evidence.
- Auditing service specs and secret grants post-incident.

### 20.4. Secrets work with `compose up` yet fail with `stack deploy`

Both `docker compose up` and `docker stack deploy` accept `secrets`, yet:

- Modern Compose `environment:` sources are **unsupported** in Swarm stack deployments.
- Local Compose file secrets bind-mount directly and may ignore `uid`/`gid`/`mode` depending on source type.
- Stack requires images pullable by cluster nodes.
- Certain Compose keys are ignored by stack.
- Stack manages Swarm objects or references external objects rather than merely host paths.

Always test on **Swarm staging** matching production nodes, OS, and Engine versions; never substitute `docker compose config` for `docker stack config`.

## 21. Assumptions to keep out of security designs

### 21.1. “Secrets live in tmpfs, so they cannot leak”

False. Secrets mount in an in-memory file **on Linux tasks**, yet apps can still print them to logs, send them over networks, pass them in shell args, or copy them to persistent volumes. Memory dumps, host admins, swap, and Windows behavior still require independent controls.

### 21.2. “Configs live in encrypted Raft, so passwords fit there”

False. Configs lack secret runtime protections and are treated as inspectable non-sensitive configuration. Always use Swarm secrets for sensitive data.

### 21.3. “Matching secret object names across Swarms is enough”

No. Dev and prod clusters can share a secret name with different bytes. That is often a helpful **pattern** so apps use one consistent path per environment—provided right credentials stay in right environments. Never copy prod credentials into dev “to match data.”

### 21.4. “Creating secret v2 updates all tasks immediately”

No. Service specs must update, tasks must replace, workers must receive new grants, and apps must read files; rolling overlaps and network partitions affect timing.

### 21.5. “Deleting a Swarm secret revokes the token”

No. Target systems may still accept that token. Revoke at the provider/DB/CA and roll workloads for complete rotation.

### 21.6. “Mode `0444` lets every service in the cluster read it”

No. File mode applies strictly **inside tasks granted the mount**. Services without a grant never receive the file even if they know its name.

### 21.7. “Passing healthcheck means passing security”

No. A healthcheck may read a config and return HTTP 200 without verifying identity, credential scope, log redaction, or least-privilege grants. Functional tests and security reviews remain distinct.

## 22. Swarm secrets/configs deployment checklist

### 22.1. Before creating objects

- [ ] Selected the right Docker context and Swarm manager.
- [ ] Classified secrets vs. configs; **zero credentials in configs**.
- [ ] Secret inputs originate from trusted sources, never printed in build logs/CI stdout.
- [ ] Confirmed app target paths and whether `*_FILE` is supported.
- [ ] Confirmed owner UID/GID, file mode, and task runtime user.
- [ ] Named objects with version, owning service, and environment.
- [ ] Restricted manager/API admin access and escrowed unlock keys per procedure.
- [ ] Checked ~500 KB size limit and Linux vs. Windows behavior.

### 22.2. Before deploying service/stack

- [ ] Services receive grants **strictly for objects they need**.
- [ ] Configs contain zero tokens, private keys, passwords, or sensitive data.
- [ ] Images built/pushed to a registry pullable by all required nodes.
- [ ] Tasks run non-root where possible with proper file permissions—no `--privileged` workarounds.
- [ ] Rolling update parallelism/order/failure action match replica count.
- [ ] Backend credentials have clear overlap/revocation procedures.
- [ ] Retained v1 secret/config rollback window per policy.
- [ ] Verified `docker stack config` and Swarm deployment compatibility.
- [ ] Avoided `environment:` secrets in `docker stack deploy`.
- [ ] Zero live secrets in labels, command arguments, env vars, or service logs.

### 22.3. After deploying/rotating

- [ ] `docker service ps --no-trunc` shows expected tasks/nodes in stable state.
- [ ] `docker service inspect` shows exact secret/config sources and targets.
- [ ] App reads files cleanly **without logging plaintext secrets**.
- [ ] Application tests confirm the new credential works against real backends.
- [ ] Old tasks stopped using v1 before planned revocation.
- [ ] Evaluated partitioned/offline workers and rollback scenarios.
- [ ] Revoked old external credentials on target systems when ready.
- [ ] Removed unreferenced old objects per owner/retention windows.
- [ ] Verified logs, crash reports, backups, and metrics contain zero leaked secrets.
- [ ] Recorded version, update status, changes, and audit trails.

## 23. Self-check questions

1. **What is a Swarm secret?** An object storing sensitive data delivered by managers to explicitly authorized service tasks.
2. **What are Swarm configs for?** Non-sensitive configuration distributed as files to tasks.
3. **Does creating a secret let every container read it?** No; it must be granted on the service.
4. **What is a task?** A service execution unit scheduled onto a node.
5. **How does a Swarm manager differ from a worker?** Managers maintain state/scheduling; workers execute tasks.
6. **Which command checks whether a daemon is a manager?** `docker info` checking `Swarm.LocalNodeState` and `ControlAvailable`.
7. **Do Swarm secrets work directly with standalone `docker run`?** No; they are a Swarm service feature.
8. **What is the default Linux path for a secret file?** `/run/secrets/<secret_name>`.
9. **What is the default Linux path for a config file?** `/<config_name>`.
10. **How do `source` and `target` differ?** `source` is the Swarm object name; `target` is the filename/path inside the task.
11. **Does Docker auto-populate `DB_PASSWORD_FILE`?** No; the app/entrypoint reads the file and operators configure any env path variable.
12. **Why keep passwords out of environment variables?** Env vars leak easily through inspect outputs, logs, and process metadata.
13. **How are objects stored in Raft?** Management objects are stored in the managers' encrypted Raft log.
14. **Can encrypted Raft configs substitute for secrets?** No; runtime mounts and security semantics differ.
15. **Where are decrypted Linux task secrets mounted?** As files in an in-memory filesystem.
16. **Do workers not running a granted task receive that secret?** No under Swarm's distribution model.
17. **What is the approximate size limit of a secret/config?** Roughly 500 KB per object.
18. **Does `docker secret inspect` return plaintext?** No; metadata only.
19. **What does `docker service inspect` show about secrets?** Object references, mount targets, and file permissions in the service spec.
20. **Does mode `0444` let every service in the cluster read the secret?** No; only processes inside tasks granted that mount.
21. **Why specify `uid=10001,gid=10001,mode=0400`?** To let a non-root app read the secret without exposing it to other users in the task.
22. **Can you update secret v1 bytes in place?** No; create v2 and update the reference.
23. **Can you edit config v1 bytes in place?** No; create a new config object.
24. **Why swap source to v2 while keeping target `demo_token`?** Applications avoid changing file paths.
25. **Does updating a service secret immediately swap files inside running tasks?** No; the scheduler replaces tasks per update policy.
26. **Why use rolling updates?** To transition replicas to the new task spec safely in controlled steps.
27. **Does `stop-first` guarantee zero downtime?** No; depends on replica count and startup readiness.
28. **What risks does `start-first` introduce?** Overlapping tasks, port/volume conflicts, and extra resource load.
29. **Why keep v1 right after creating v2?** Running tasks or rollbacks may still reference and require it.
30. **Does service spec rollback restore a revoked DB password?** No.
31. **Can a running task on a disconnected worker keep reading an old secret?** Yes, until the task stops and unmounts.
32. **Why revoke credentials externally too?** Removing a Swarm grant does not invalidate tokens/passwords at the backend provider.
33. **Are `docker stack deploy` and `docker compose up` secrets identical?** No; stack uses Swarm objects, while Compose may use local bind mounts.
34. **Does `docker stack deploy` build Dockerfiles?** No; images must be built and pullable.
35. **Does `docker stack deploy` support `environment:` secret sources?** No per Docker Docs; use `file:` or `external:`.
36. **What does `external: true` declare?** The object already exists and is managed outside the stack; never created/overwritten from a local file.
37. **Does `docker ps` on a manager show worker containers?** No; local daemon lists only local containers.
38. **Why is `docker service ps` essential?** Shows task placement, desired/current states, and errors.
39. **Are Windows secrets identical to Linux tmpfs?** No; requires separate filesystem/BitLocker/ACL handling.
40. **Is putting a real token in a config safe?** No; reclassify and migrate to a secret.
41. **What must you avoid with `docker service logs`?** Printing raw secrets, tokens, or passwords.
42. **When should old objects be deleted?** Once service grants are removed, rollback windows expire, and backend credentials are revoked if needed.
43. **Why is a compromised manager dangerous?** Grants control over service specs and control-plane resources.
44. **Does secret rotation automatically rotate certificates or DB accounts?** No.
45. **What is the best Swarm config/secret pattern?** Versioned immutable objects, least-privilege grants, stable targets, and verified rollouts.

## 24. Official references

- [Docker Docs – Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Raft storage, service grants, Linux/Windows mounts, rotation, and limits.
- [Docker Docs – Store configuration data using Docker Configs](https://docs.docker.com/engine/swarm/configs/): config objects, default mounts, templating, and rotation.
- [Docker Docs – Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): service tasks, grants, updates, and networking.
- [Docker Docs – docker service create](https://docs.docker.com/reference/cli/docker/service/create/): `--secret`, `--config`, source/target/uid/gid/mode flags.
- [Docker Docs – docker service update](https://docs.docker.com/reference/cli/docker/service/update/): `--secret-add/rm`, `--config-add/rm`, rolling update/rollback flags.
- [Docker Docs – docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/): inspecting task templates and service specs.
- [Docker Docs – docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task states, node placement, and errors.
- [Docker Docs – docker service logs](https://docs.docker.com/reference/cli/docker/service/logs/): reading task stdout/stderr.
- [Docker Docs – docker secret inspect](https://docs.docker.com/reference/cli/docker/secret/inspect/): secret metadata without plaintext.
- [Docker Docs – docker config inspect](https://docs.docker.com/reference/cli/docker/config/inspect/): config metadata.
- [Docker Docs – Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): stack deployment and Compose compatibility.
- [Docker Docs – Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): file delivery differences under `docker compose up`.
- [Docker Docs – Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/): file/environment/external declarations and stack limits.
- [Docker Docs – Compose configs reference](https://docs.docker.com/reference/compose-file/configs/): configs YAML and service attachment.
- [Docker Docs – Compose services specification](https://docs.docker.com/reference/compose-file/services/): secret/config target, uid/gid/mode.
- [Docker Docs – Protect manager encryption keys with swarm autolock](https://docs.docker.com/engine/swarm/swarm_manager_locking/): autolock/unlock and manager operational risks.
- [Docker Docs – Swarm mode security](https://docs.docker.com/engine/swarm/how-swarm-mode-works/pki/): mTLS and node identities.
- [Docker Docs – BuildKit secrets](https://docs.docker.com/build/building/secrets/): build-stage credentials, distinct from runtime Swarm secrets.

**Mental model:** **Swarm secrets are for sensitive data; configs are for non-sensitive data.** Both are **created as immutable objects on managers**, then **granted in service specs**; the scheduler delivers them as files to **individual tasks**, never globally to all containers. Linux secrets mount in an in-memory filesystem at `/run/secrets/<name>`, while configs mount differently. **Rotation = create v2 object → update service references/roll tasks → verify app and backend → revoke old credential → delete old object once unreferenced.** Never leak raw secrets into env vars, images, logs, or command outputs; never confuse `docker compose up` with `docker stack deploy`; and never assume replacing a Swarm object automatically updates passwords at target backends.
