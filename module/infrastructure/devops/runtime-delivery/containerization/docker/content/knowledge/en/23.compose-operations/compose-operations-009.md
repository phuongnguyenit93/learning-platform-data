# Handling Orphan Containers After Configuration Changes

## 1. Operational Problem: Why Do Old Containers Remain After Editing Compose?

During development and deployment, a Docker Compose project may rename a service, drop a component, move a service to another override file, or change enabled profiles. After editing `compose.yaml` and running `docker compose up -d`, an operator may see a warning like:

```text
Found orphan containers ([myproject-oldservice-1]) for this project.
If you removed or renamed this service in your compose file,
you can run this command with the --remove-orphans flag to clean it up.
```

This is an **illustrative message**; exact wording, container names, and formatting vary by Compose version. It indicates Docker Compose detected one or more **containers belonging to the same project that are no longer recognized by the current Compose model as declared services**.

For instance, suppose you rename service `api` to `backend` in YAML. When applying the new config, Compose creates a container for `backend`, yet **the old `api` container still exists** if you skip cleanup. That old container may still be running, holding a host port, consuming CPU/RAM, maintaining database connections, or executing unexpected work.

The right response is not always **"see an orphan, delete immediately."** Some containers look orphaned simply because the operator ran the command in the wrong project, omitted a Compose override file, left a profile disabled, or is mid-transition between services. Deleting the wrong container can cause downtime or lose data inside writable layers/anonymous volumes.

This lesson belongs to the **Compose Operations** chapter of module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Its scope connects Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, Compose, resource controls, supply-chain security, and deployment/operational troubleshooting.

After this lesson, you will be able to:

1. Define a **Docker Compose orphan container** and distinguish it from stopped containers, Linux orphan processes, and dangling images/volumes.
2. Understand how **project name**, active services in the effective model, and container **labels** interact.
3. Identify common causes: renaming/removing services, omitting `-f`, switching profiles, changing project names, or running from the wrong context.
4. Inspect relevant containers via `docker compose ps`, `docker ps -a`, `docker inspect`, and `docker compose config --services`.
5. Evaluate impacts on **network ports, data, queue consumers, credentials, traffic, and resources** before cleaning up.
6. Distinguish `docker compose up -d --remove-orphans` from `docker compose down --remove-orphans` and broader deletion commands.
7. Practice deliberately creating an orphan in a **stateless** project, verifying labels, and removing it safely.
8. Design safe service-renaming/migration workflows that preserve rollback capability and avoid CI/CD orphans.
9. Build a cleanup runbook covering owner verification, backups, traffic draining, acceptance checks, and audit evidence.

## 2. Which Containers Does Docker Compose Call "Orphans"?

### 2.1 Not Every Container Absent from YAML Is an Orphan

To track resources, Compose groups containers, networks, and volumes under a **project**. Compose-created containers normally carry metadata labels including:

- `com.docker.compose.project`: identifies the project owning the container.
- `com.docker.compose.service`: the Compose service name when the container was created.
- Additional version/config/container-number/one-off labels depending on version.

An **orphan container** in Compose terminology is a container recognized as belonging to **the same project** whose service relationship **is no longer in the effective model** of the current Compose command, or is not currently managed as a valid service under that version's logic.

The crucial concept is **effective model**: it does not mean solely the contents of one `compose.yaml` file. The active service set is also shaped by multiple `-f` files, profiles, environment variables, invocation flags, and Compose model resolution.

### 2.2 Detection Flowchart

```mermaid
flowchart TD
    YAML["Compose files + profiles + variables"] --> MODEL["Effective service model"]
    PROJECT["Project name of current command"] --> MATCH["Find containers with matching project labels"]
    ENGINE["Containers on Docker Engine"] --> MATCH
    MODEL --> COMPARE{"Does container's service label still exist in model?"}
    MATCH --> COMPARE
    COMPARE -->|"Yes"| MANAGED["Service container in current model"]
    COMPARE -->|"No"| ORPHAN["Orphan candidate: verify before cleanup"]
    ORPHAN --> SAFETY["Check owner / data / ports / traffic / rollback"]
```

Seeing a container with a project-like name **is not proof enough**. Names can be overridden with `container_name` or set manually. **Project/service labels and the actual config set used** are far more reliable than guessing from names.

### 2.3 A Service-Rename Example

**Before change:**

```yaml
name: orders-demo

services:
  api:
    image: example/orders-api:1.0
  cache:
    image: redis:7.4-alpine
```

**After change:**

```yaml
name: orders-demo

services:
  backend:
    image: example/orders-api:2.0
  cache:
    image: redis:7.4-alpine
```

If an earlier run created a container labeled `com.docker.compose.service=api`, the new run has `backend` instead of `api`. Depending on state and command flags, Compose may warn that `api` is an orphan; `backend` is created as a **new service**, rather than merely "renaming the label" on the running container.

**Consequence:** renaming a service is a **runtime identity change**. It affects service DNS names, dependency graphs, monitoring, reverse-proxy routes, volume mappings, alert rules, and old-container cleanup.

## 3. Distinguishing Orphans from Easily Confused Objects

| Object | Meaning | Is It a Compose Orphan? | How to Inspect |
| --- | --- | --- | --- |
| **Orphan container** | Container in same Compose project whose service isn't in effective model | **Yes**, per Compose logic | `docker ps -a` filtered by project label + `config --services` |
| **Exited** container | Stopped container; may still be a valid service | **Not necessarily** | `docker compose ps -a` / `docker ps -a` |
| **Unhealthy** container | Failing healthcheck; process may still run | **Not necessarily** | `docker inspect .State.Health` |
| Standalone `docker run` container | Not managed by the current Compose project | **Normally no** | `docker inspect` labels/network |
| **One-off container** from `docker compose run` | Container created for a temporary service task | Don't judge by name alone; Compose handling depends on metadata/version | `docker ps -a`, labels, and task purpose |
| **Dangling image** | Image without a pointing tag | **No** | `docker image ls` with filters |
| **Dangling/unused volume** | Volume unreferenced by containers under specific conditions | **No** | `docker volume ls` and `inspect` |
| **Orphan process** in Linux | Process whose parent exited, reparented to init/subreaper | **No**; completely different | Process tools / PID namespace |
| **Stale network** | Network still present after workload changes | **Does not mean** orphan container | `docker network ls/inspect` |

**Never run `docker system prune` just because Compose warned about orphans.** Pruning has broad scope and touches objects unrelated to a renamed service.

### 3.1 Not Every Old Container Will Be Detected by Compose

A container created in a **different project** or on a **different Docker Engine** will not show up as an orphan of the current project even if its service name matches. It can still occupy host ports or resources, so investigate by actual container ID/owner.

Likewise, old containers lacking reliable Compose metadata may fall outside the current command's orphan detection.

### 3.2 What Looks Like "Orphaning" When Multiple Deployments Coexist?

One host may run `orders-dev`, `orders-staging`, and `orders-prod`. All three have an `api` service yet are **three separate projects**. If project naming shifts unintentionally, Compose creates a fresh group of containers while the old group keeps running in **another project**. They will not necessarily trigger an orphan warning during the new `up`.

Always verify **Engine context + project name + service label** instead of relying on a single warning alone.

## 4. Changes That Commonly Produce Orphan Containers

### 4.1 Renaming a Service

The most common case: renaming a key under `services` from `web` to `frontend`, `api` to `backend`, or `worker` to `consumer`. Compose tracks services by **service name** and cannot infer that two different keys represent the same business role unless you orchestrate the transition.

Possible outcomes:

- A new container is created under the new name.
- The old-name container keeps running or remains present.
- DNS `http://api:8080` may keep resolving to the old container on shared networks until cleaned up.
- External monitoring may ingest logs/metrics from both.
- If the new service publishes the same host port, a port conflict error occurs.

### 4.2 Removing a Service from Configuration

A project used to define `debugger`, `metrics`, and `api`. Removing `debugger` from YAML without removing the old container can leave `debugger` running, holding mounts or unapproved access.

Distinguish **deleting a definition from Git** from **actually removing runtime resources**. YAML states the new desired intent; old runtime objects still need controlled teardown during transition.

### 4.3 Running Without an Override File

Suppose one deployment ran:

```bash
docker compose \
  -f compose.yaml \
  -f compose.observability.yaml \
  up -d
```

Next time, someone runs only:

```bash
docker compose -f compose.yaml up -d
```

Services defined solely in `compose.observability.yaml` **drop out of the new command's service set** and appear as orphans. That does not mean the team decided to retire those services.

**Risk:** adding `--remove-orphans` without checking can wipe containers belonging to an operational slice of the stack still needed by ops.

### 4.4 Profile Changes

Compose provides `profiles` to toggle optional groups of services:

```yaml
services:
  api:
    image: example/api:dev

  debugger:
    image: busybox:1.36
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

If you previously launched with the `debug` profile and later run without enabling it, **active services in the model change**. Depending on Compose version and command, containers from the inactive profile may trigger orphan warnings/logic.

Omitting a profile in one invocation **does not automatically mean deleting that service permanently**. Confirm owner and operational plan before cleaning up.

### 4.5 Project Name or Working Directory Changes

Project name comes from `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:`, or directory name per CLI precedence. Two commands:

```bash
docker compose -p orders-staging up -d
docker compose -p orders-prod up -d
```

manage **two distinct projects** even from the same file. Containers from the old project are not orphans of the new project. Accidentally dropping `-p` next time can spawn a third stack under another project name.

**Changing the project name is not how you clean up orphans.** It shifts ownership of newly created objects and can leave parallel stacks running.

### 4.6 File Paths, Selection Variables, and CI Context Changes

Compose files can be chosen via `-f`, `COMPOSE_FILE`, or default file lookup. When CI runs from a different directory or targets the wrong file, the effective service list can omit required components.

Docker context also matters: Compose commands can target a **remote Engine**. Orphan warnings apply to the **currently selected Docker Engine and project**, not automatically all containers on your laptop.

## 5. Why Can Orphan Containers Be Dangerous?

### 5.1 Host Ports Stay Occupied

Suppose old container `web` publishes `127.0.0.1:18080:80`. After renaming it to `frontend` with the same port 18080, the new container fails with:

```text
bind: address already in use
port is already allocated
```

This is a **host port conflict**, not a YAML syntax error. The old container may still be serving traffic on that port. An operator checking only `docker compose ps` under the new model might overlook the old container holding the port.

### 5.2 Outdated Application Versions Keep Serving Traffic

A reverse proxy or internal client might still reach the old container via its old network alias/service name. If upstreams haven't switched to the new service, **deleting the orphan immediately** drops live traffic. Conversely, **leaving the orphan forever** serves unpatched code or stale config.

Proper handling requires knowing: **who calls the old container, whether draining/cutover is needed, and whether the new service is healthy?**

### 5.3 Two Workers May Consume the Same Queue

For queue consumers, cron jobs, or schedulers, old and new containers may pull messages, run periodic jobs, or write to the same database simultaneously. Consequences include:

- Sending emails/notifications twice.
- Running duplicate migrations.
- Increasing DB load and race conditions.
- Lock contention or broken idempotency.
- Processing messages across incompatible schema versions.

An orphan with zero published ports can still cause major business impact. Before cleanup, check worker behavior and **ack, lease, locking, and idempotency**.

### 5.4 Resource and Security Exposure

A running orphan container continues to:

- Consume CPU, RAM, PIDs, disk I/O, and network bandwidth.
- Hold volume mounts, file handles, or ports.
- Run older images with unpatched vulnerabilities.
- Retain stale environments or unrotated credentials.
- Hold internal access no longer allowed by current policy.
- Clutter logging, billing, metrics, or audits.

**Even `Exited` containers** keep metadata, writable layers, logs, and associated references until properly removed. Never judge risk purely by whether status is `running`.

### 5.5 Wrongful Deletion Can Lose Data

Data may reside in:

- Old container's **writable layer**: typically lost upon container removal.
- **Named volumes:** usually outlive containers, yet remain subject to volume/driver commands and admin privileges.
- **Anonymous volumes:** easily lose references on container removal, and certain cleanup flags affect them.
- **Bind mounts:** files stay on the host if the path stays intact, yet the new process needs matching paths/permissions.
- **External services:** DBs, queues, object stores; confirm state is flushed and no in-flight work remains.

**Never treat `--remove-orphans` as a "just hide warnings" flag.** It stops and deletes containers; verify data and recovery readiness first.

## 6. Safe Identification Workflow Before Any Removal Command

### 6.1 First: Confirm the Right Docker Engine and Project

Inside the project directory with authorized access, run **read-only inspection commands**:

```bash
docker context show
docker compose version
docker compose ls
docker compose config --services
docker compose ps -a
```

Explanation:

- `docker context show` confirms the target Engine: local, Desktop, or remote.
- `docker compose version` confirms CLI version; warning text and flags vary by version.
- `docker compose ls` shows Compose projects recognized by the CLI on the Engine.
- `docker compose config --services` lists **service names in the effective model** of the current command.
- `docker compose ps -a` lists Compose containers as supported by the CLI; do not rely solely on this one command to spot every orphan across all versions.

**Security note:** `docker compose config` without filtering can print sensitive environment values. When simply validating syntax, prefer `docker compose config --quiet`; when listing services, `--services` reduces exposed data, though service topologies can still be sensitive.

### 6.2 List All Containers by Project Label

Once you confirmed the project is `orphan-lab-009` (the lab name used later):

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

This lists containers carrying the project label, **including stopped containers**. Never run bare `docker ps` (without `-a`), or you will miss `Exited` orphans.

In practice, substitute the **verified** project name—never guess from filenames or container names.

### 6.3 Inspect Labels of Each Candidate

For a container ID retrieved from `docker ps -a`:

```bash
docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <container-id>

docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.service"}}' \
  <container-id>
```

`<container-id>` is a placeholder to replace with a real ID; do not paste angle brackets into the shell. Criteria for confirming an **orphan candidate**:

1. Project label matches the managed project.
2. Service label is absent from the effective service set of the **exact approved files/profiles**.
3. Evidence confirms the old service was retired or superseded.
4. Ports, mounts, data, jobs, and traffic on that container have been reviewed.

A container in the same project whose service remains in the model and is merely `Exited` **is not an orphan**.

### 6.4 Inspect Mounts, Ports, and Creation Time

Avoid dumping raw `docker inspect` output into CI/chat because configs can leak environment secrets or metadata. Query only specific fields:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  <container-id>

docker inspect \
  --format '{{json .NetworkSettings.Ports}}' \
  <container-id>

docker inspect \
  --format '{{.Created}} {{.State.Status}}' \
  <container-id>
```

`Mounts` reveals volume/bind sources, targets, and options. `Ports` identifies published host ports. `Created` and `State.Status` help build the config-change timeline.

These outputs can still expose **host paths, network details, or sensitive volume names**; share only per access controls. When containers hold multiple mounts, inventory what data is stored and who uses it.

### 6.5 Compare Model vs. Runtime

A brief investigation summary table:

| Field | Current Model | Candidate Container | What to Verify |
| --- | --- | --- | --- |
| Engine context | `local-lab` | Same Engine? | Avoid touching wrong remote host |
| Project label | `orders-prod` | `orders-prod` | Matching ownership scope |
| Service | `backend` | `api` | Rename or override-only service? |
| Image/digest | New release | Old release | Is cutover planned? |
| Host port | 18080 | Holding 18080? | Avoid dropping traffic |
| Mounts | New volume/bind | Old volume/bind | Backups, data migration |
| State | `backend` healthy | Old `api` running | Who is still calling it? |
| Owner/change | New release ticket | Container from prior release | Is cleanup approved? |

This comparison is vital in production, where an orphan warning sometimes signals a bad CLI invocation rather than "junk ready to delete."

## 7. Deciding: Delete, Keep Temporarily, or Fix the Compose Invocation?

### 7.1 Decision Tree

```mermaid
flowchart TD
    WARN["Compose detects orphan"] --> CTX{"Right Engine / project / files / profiles?"}
    CTX -->|"No"| FIX["Fix context and Compose file list; re-check"]
    CTX -->|"Yes"| OWNER{"Officially retired old service?"}
    OWNER -->|"No or unclear"| KEEP["Keep and check owner; avoid --remove-orphans"]
    OWNER -->|"Yes"| DATA{"Data / traffic / jobs / permissions to handle?"}
    DATA -->|"Yes"| MIG["Back up, drain, cut over, smoke test, log evidence"]
    DATA -->|"No"| REVIEW["Review container IDs and deletion scope"]
    MIG --> REVIEW
    REVIEW --> ACTION["Controlled cleanup: --remove-orphans or specific container ID"]
    ACTION --> VERIFY["Verify new service, ports, volumes, logs, and audit"]
```

**Never execute removal before answering: "Is this container genuinely no longer needed?"**

### 7.2 When Can You Clean Up Immediately?

Usually safe when:

- It is your own **dedicated lab project**.
- The old container is stateless with zero live traffic or jobs.
- The service rename/removal is approved and the replacement service works.
- No anonymous-volume or writable-layer data needs saving.
- Required backups and rollback plans are ready.
- The orphan candidate list was verified on the exact Engine/project.

Even in simple cases, use **project-scoped commands**, never daemon-wide pruning.

### 7.3 When Should You Hold Off?

Keep and investigate further if:

- The current Compose invocation may be missing an active override file.
- The service belongs to a maintenance or observability profile disabled in this run.
- Multiple teams share the Docker Engine or project.
- The old container still holds a port serving unmigrated traffic.
- The container mounts a volume with data needing migration/backup.
- An old worker is still processing/ACKing messages or holding distributed locks.
- Deleting it would break the rollback plan.

"Orphan" is a label **from the perspective of one model application**, not an automatic business verdict that the resource has zero value.

## 8. Orphan Cleanup Commands and Their Impact Scope

### 8.1 `docker compose up -d --remove-orphans`

Once the **current model is verified and approved for deployment**, you can run:

```bash
docker compose up -d --remove-orphans
```

This applies/creates/runs services in the effective model while **stopping and removing containers in the same project flagged as orphans** within supported scope.

Caveats:

- Can create or recreate containers on config/image changes.
- Can stop and delete old containers **even while running**.
- Not a "dry-run" preview command.
- If run without `-f` overrides or profiles, Compose can treat real services as orphans.
- Not a zero-downtime strategy; handle cutover, healthchecks, and rollbacks separately.
- Does not guarantee data safety: inspect writable layers and anonymous volumes beforehand.

**Add the flag only after confirming the deletion scope.** In stateless labs, this is the clearest illustration of orphan cleanup.

### 8.2 `docker compose down --remove-orphans`

When **tearing down an entire finished environment**, you can run:

```bash
docker compose down --remove-orphans
```

Unlike `up`, `down` stops/removes **all project containers and networks in the model plus detected orphans**, giving it a **much broader impact than cleaning up one old service**. Never run this in production to clear one orphan while the rest of the stack must stay live.

Never combine rashly with:

```bash
# WARNING: can delete named volumes holding data.
docker compose down --remove-orphans --volumes
```

On stateful stacks, `--volumes` can wipe Compose-declared named volumes and attached anonymous volumes. **A volume is not a backup.** Accidentally wiping database data may be unrecoverable without valid backups.

### 8.3 Removing a Specific Verified Container ID

In production when keeping the current model intact and removing **one verified orphan**, you can target its approved ID:

```bash
docker stop <verified-container-id>
docker rm <verified-container-id>
```

This is **reference syntax**—never pass placeholders or unverified IDs. `docker stop` gives the app a chance to handle stop signals; once stopped, `docker rm` removes it. For stateful workers or databases, still drain and back up before stopping.

Never delete containers by vague name patterns. On shared Docker Engines, **IDs and project/service labels** are the authoritative basis for review.

### 8.4 Commands You Should Not Use to "Clean Orphans"

| Operation | Why It Is Unsuitable as a Default Choice |
| --- | --- |
| `docker system prune -a` | Affects objects Engine-wide, not just project orphans |
| `docker container prune` | Deletes stopped containers Engine-wide, potentially from other projects |
| `docker volume prune` | Risks deleting unmounted volumes still needed for recovery |
| `docker compose down --volumes` | Can wipe persistent project data |
| `docker rm -f` by name pattern | Can kill live workloads and hit the wrong container |
| `docker network prune` | Does not resolve service ownership and can break other stacks |
| Editing `container_name` alone | Does not address model/project labels and creates new conflicts |

A still-running orphan **is not removed by `docker container prune`** because that targets stopped containers; pruning is both inaccurate and dangerous here.

### 8.5 Related Environment Variables

Some Docker Compose versions support:

- **`COMPOSE_REMOVE_ORPHANS=1`:** instructs Compose to auto-remove orphans during eligible update operations.
- **`COMPOSE_IGNORE_ORPHANS=1`:** suppresses project orphan detection/warnings per supported semantics.

These variables **are not safe defaults to enable indiscriminately**.

In shared environments or setups with overrides/profiles, setting auto-remove globally in a shell/CI runner can cause `up` to **delete valid services omitted from the active invocation**. Conversely, ignoring orphans silences a valuable operational warning without cleaning up old containers.

**Prefer explicit, reviewed, and approved commands** over global auto-remove or ignore variables. Check `docker compose help` and your actual Compose CLI docs before relying on these variables in automation.

## 9. Data, Volumes, and Rollback After Orphan Removal

### 9.1 What Data Might the Container Have Held?

Before deleting, classify:

| Data Location | What Happens on Container Removal? | Action Before Cleanup |
| --- | --- | --- |
| Writable layer | Container-specific data is normally lost | Export/back up if needed; verify contents |
| Named volume | Usually outlives containers, yet other flags/commands can delete it | `docker volume inspect`, back up, ensure new service mounts it |
| Anonymous volume | May linger yet easily loses reference; behavior depends on flags | Record ID, back up/migrate before cleanup |
| Bind mount | Files survive on host if path stays, yet permissions/mount paths must match | Verify source path, UID/GID, and permissions |
| External database | Not deleted on container removal, yet transactions may abort mid-flight | Quiesce/transaction consistency, backups, verify data |
| Queues / object storage | Jobs/files remain externally | Drain workers, ack/lease handling, idempotency |

Never treat `docker compose up --remove-orphans` as a safe way to check data. It can alter process lifecycles before you inspect stored contents.

### 9.2 When Renaming a Service, Does Its Named Volume Rename Automatically?

Do not assume so. A volume declared explicitly by key/name can continue serving the new service if it mounts **the same named volume**. However, if the new service changes mount configs, data is not migrated automatically.

Intentional volume reuse across a rename:

```yaml
name: orders-demo

services:
  backend:
    image: example/orders-api:2.0
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
```

If `api` previously mounted `app_data` in the same project, the new service can see that data. **However, running two processes writing to one volume simultaneously can corrupt data** unless the app supports concurrency. Quiesce, lock, and cut over before attaching the volume to the new writer.

### 9.3 Should Rollbacks Keep Old Containers or Known-Good Artifacts?

Keeping an old orphan around as a "rollback plan" is fragile because:

- It may face a changed database schema/state.
- It may hold expired credentials or unapproved old images.
- It can be wiped accidentally by the next `up --remove-orphans`.
- Its networking or host ports may no longer fit.
- It may hold unbacked-up state in its writable layer.

A reliable rollback relies on **image digests, Compose/deployment config revisions, database migration compatibility, backups/restores, and smoke tests**. If an old container must stay temporarily during transition, document the reason, expiration time, and owner.

### 9.4 Data in Logs and Metadata

After a container is removed, local logs and metadata may become hard to retrieve. During incident investigations, capture authorized evidence **before cleanup**, while never pasting raw `docker inspect`/environment dumps or secret-bearing logs into public channels.

## 10. Practice A: Creating and Cleaning Up Orphans in a Stateless Project

**Goal:** start two containers storing no data, rename one service, observe the old container flagged as an orphan, and remove it cleanly with `--remove-orphans`.

**Safety:** run only on an authorized lab Docker Engine. Examples use a POSIX shell (Linux/macOS). Never run on production or shared Engines with unidentified resources; never use `-v`/`--volumes` or `prune`. Images may need pulling if absent from local cache.

### 10.1 Prepare an Isolated Project

Create a fresh directory, e.g.:

```text
orphan-lab-009/
└── compose.yaml
```

Inside it, create `compose.yaml`:

```yaml
name: orphan-lab-009

services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]

  metrics:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

**Explanation:** both services merely run `sleep` to keep containers alive during practice; no public ports, databases, volumes, secrets, or real jobs exist. This is an **observable** minimal model generating no data.

If project `orphan-lab-009` already exists, **stop the lab and pick a unique unused project name**; never delete someone else's colliding resources.

### 10.2 Verify Engine and Configuration

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose ps -a
```

Expected service names in model: `worker` and `metrics`. For an unstarted project, `ps -a` lists no containers.

### 10.3 Launch the Initial Model

```bash
docker compose up -d
docker compose ps -a
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

On an active lab Engine, you will see containers for `worker` and `metrics`. Actual generated names depend on Compose/version and project naming; **never hardcode** generated container names.

### 10.4 Rename the Service Without Changing the Project

Only inside your **newly created lab file**, rename key `worker` to `processor`:

```yaml
name: orphan-lab-009

services:
  processor:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]

  metrics:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

This simulates renaming a service without touching real data. Do not change `name:` or switch Docker context between runs.

### 10.5 Apply the New Config Without Removing Orphans Yet

```bash
docker compose config --services
docker compose up -d
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Typical observations:

- `config --services` lists only `processor` and `metrics`.
- Compose creates a new `processor` container (as needed).
- `metrics` remains in the current model.
- The old `worker` container remains visible in `docker ps -a` with the same project label.
- Compose may print a warning like "Found orphan containers ...".

The essential step is **comparing labels against the model**. Do not rely on container names or expect identical warning text across every version.

### 10.6 Confirm the Candidate's Service Label

From `docker ps -a`, grab the **exact ID of the `worker` container** and inspect:

```bash
docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <worker-container-id>

docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.service"}}' \
  <worker-container-id>
```

Expected project label is `orphan-lab-009` and service label is `worker`. Meanwhile `docker compose config --services` **no longer lists `worker`**. Combining both facts gives clear evidence of an orphan candidate.

### 10.7 Clean Up the Orphan Intentionally

Once sure the entire project belongs to your lab, holds no real data, and the candidate list is verified:

```bash
docker compose up -d --remove-orphans
```

Then re-check:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'

docker compose ps -a
```

Expected result: `processor` and `metrics` remain in the model, while the old `worker` container was removed by orphan cleanup.

**Note:** if no orphan appears in the lab, verify `docker context show`, project name, before/after service names, and whether `worker` was actually created. Never spawn hundreds of containers just to force warnings.

### 10.8 Clean Up the Entire Lab Project Afterward

Inside **the exact lab directory** with the updated file and verified project:

```bash
docker compose down --remove-orphans
```

This stops/removes lab project containers/networks and any lingering orphans within scope. This example **declares no data volumes**, so `--volumes` is unnecessary. Never run the same command on projects holding production databases.

### 10.9 Self-Reflection Questions

1. Does editing `compose.yaml` alone automatically remove old service containers?
2. Why use `docker ps -a` by label instead of looking only at `processor`?
3. What made `worker` an orphan candidate?
4. If `worker` were a real queue consumer, what step must happen before cleanup?
5. Why does `--remove-orphans` working safely in a stateless lab not mean it is automatically safe in production?

## 11. Practice B: Why You Must Keep the Exact Compose File Set

**Goal:** simulate a service living solely in an **override file** and observe the risk of running without `-f`. The exercise keeps using stateless `sleep` containers.

### 11.1 Directory Structure

```text
orphan-override-lab-009/
├── compose.yaml
└── compose.debug.yaml
```

`compose.yaml`:

```yaml
name: orphan-override-lab-009

services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

`compose.debug.yaml`:

```yaml
services:
  debug:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

Do not declare a different project name in the override. Use a unique project name unused on your lab Engine.

### 11.2 Start with Both Files

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  config --services

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  up -d
```

Model includes `api` and `debug`. Both containers carry the same project label.

### 11.3 Later Invoke Only the Base File

```bash
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d

docker ps -a \
  --filter "label=com.docker.compose.project=orphan-override-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

The new model contains only `api`. The `debug` container from earlier remains and gets flagged as an orphan by current Compose logic. Yet **it is a service the operator may still intend to keep**, not necessarily a retired component.

Do not hastily add `--remove-orphans`. Instead, **fix the invocation to pass the full file set** if `debug` remains approved.

### 11.4 Controlled Lab Cleanup

If both services belong to the lab project and the exercise is complete:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  down --remove-orphans
```

This tears down the entire lab project after confirming ownership. In production, fixing the file list is usually far better than **deleting containers accidentally omitted from the model**.

### 11.5 Extending to Profiles

Try turning `debug` into a service with `profiles: ["debug"]` in another lab copy. Compare active services with the profile off vs. on:

```bash
docker compose config --services
docker compose --profile debug config --services
```

Exact behavior depends on CLI features and version; the lesson is **always include the exact profile set when investigating**, rather than assuming every container absent from a profile-less model should be deleted.

## 12. Safe Service-Renaming Workflow in a Release

### 12.1 Never Rename Abruptly While Serving Live Traffic

Suppose the architecture is:

```text
client -> reverse proxy -> service api -> database
```

A new release renames `api` to `backend`. If the reverse proxy still calls `api`, two dangerous states arise:

- The old container stays alive so traffic looks fine, yet it runs outdated code.
- Once `--remove-orphans` runs, the proxy loses the `api` upstream and requests fail.

**Therefore, service renames must pair with upstream/service-discovery updates and a cutover plan.**

### 12.2 A Reviewable Runbook

1. **Document current state:** Engine context, project, service graph, image digests, published ports, networks, mounts, and baseline logs/metrics.
2. **Confirm owners:** who can rename the service and who owns shifting traffic/jobs.
3. **Prepare new artifact:** built/tested/scanned image, registry digest, and approved deployment manifest.
4. **Update all references:** `depends_on`, network aliases, reverse proxies, healthchecks, secrets, monitoring dashboards, and job schedulers.
5. **Protect data:** verify shared volumes, writer ownership, backups/restores, and schema migrations if needed.
6. **Staged deployment:** bring up the new service in staging and verify readiness.
7. **Cutover:** shift traffic/queue routing to the new service; ensure new requests stop hitting the old service.
8. **Drain:** let the old service finish in-flight work and release locks/connections.
9. **Confirm orphan:** match labels, model, and owner, confirming the old service is genuinely retired.
10. **Clean up:** run scoped `--remove-orphans` or target specific container IDs.
11. **Accept:** verify API/workers and database work, old ports are freed, and no duplicate processing occurs.
12. **Record evidence:** timestamp, operator, deleted container IDs, image digests, and rollback notes.

### 12.3 Why Compose Alone Cannot Guarantee Zero Downtime

`docker compose up -d --remove-orphans` creates, stops, removes, or recreates containers per Compose plan and Engine state. It **does not automatically ensure** apps drain requests, DB transactions commit cleanly, reverse proxies switch upstreams atomically, or clients retry properly.

If uninterrupted uptime is required, design load balancers, network routing, readiness probes, session handling, connection draining, and parallel deployments per your platform. Across multiple hosts, a suitable orchestrator or release controller is needed.

### 12.4 When the Old Writer Cannot Stop Immediately

Sometimes the old service must keep running until its queue drains. Instead of deleting immediately:

- Avoid conflicting host port bindings.
- Route new requests solely to the new service.
- Stop producers from feeding new tasks to the old worker.
- Monitor in-flight counts and drain progress.
- Set a shutdown deadline, approver, and rollback trigger.
- Clean up only once evidence proves zero remaining work.

Keeping an orphan during transition **must be a managed state**, never a forgotten leftover.

## 13. CI/CD: Preventing Orphans Caused by Job Config Drift

### 13.1 Root Causes in Pipelines

- Build/test jobs share a static project name on a shared runner.
- Job A spawns `debug` via override; Job B applies only the base file and removes orphans.
- Two branches both use `COMPOSE_PROJECT_NAME=app`, causing ownership collisions.
- A pipeline renames a service without a reviewed cleanup step.
- Pipeline passes different profiles than production or omits `-f` files.
- A job fails before cleanup, leaving containers, networks, and volumes behind.
- A deployment remote context accidentally targets the wrong Engine.

**The key is consistent project identity and models**, not sprinkling `--remove-orphans` onto every command.

### 13.2 Isolate Project Names per Job

**Illustrative** example using a sanitized, validated CI variable:

```bash
docker compose -p "test-job-009" -f compose.yaml up -d
docker compose -p "test-job-009" -f compose.yaml ps -a
docker compose -p "test-job-009" -f compose.yaml down
```

In real CI, project names should be generated **uniquely** per job/run using safe characters to prevent cross-job collisions and command injection from untrusted inputs. Manage cleanup and volume/artifact retention explicitly.

### 13.3 Validate Exact Configuration Before Deploying

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
```

The first validates the model; the second lists services. **Never print full `docker compose config` into CI logs when environments hold secrets**, as interpolated output leaks credentials.

If production uses overrides or profiles, validate **that exact file/profile combination**. Passing validation on a single base file proves nothing about the full deployment model.

### 13.4 Never Enable Auto-Removal Blindly on Shared Runners

Setting `COMPOSE_REMOVE_ORPHANS=1` across an entire runner lets Job A delete Job B's containers if project names ever collide. Setting `COMPOSE_IGNORE_ORPHANS=1` globally hides real configuration drift.

On shared environments:

- Enforce unique namespaces/project names.
- Control Docker Engine/context selection tightly.
- Grant least-privilege Docker API access and isolate trusted vs. untrusted workloads.
- Clean up strictly within the project created by that job.
- Retain logs/audits of stopped/deleted containers.
- Never allow untrusted PRs to run Compose files with production mounts or privileges.

### 13.5 Report Drift Instead of Auto-Deleting

A pipeline can compare **model service names** against **service labels on existing project containers** to produce a drift report without blindly deleting. For production approval, output a summary like:

```text
Project: orders-prod
Model services: backend, cache, web
Existing service labels: api, backend, cache, web
Candidate orphan: api
Action: REVIEW_REQUIRED
```

This report uses **illustrative data**, not real Engine output. It alerts reviewers that an old service remains running and preserves time to inspect mounts/traffic before cleanup.

## 14. Security and Observability When Orphans Appear

### 14.1 Orphans Are a Form of Configuration Drift

A lingering container built from an older configuration can carry:

- Image tags/digests with vulnerabilities patched in the new release.
- Deprecated network settings or exposed ports.
- Old secrets or unrotated tokens.
- Privileged mounts, capabilities, or Docker socket access.
- Outdated resource-limit policies.
- Staging-only sidecars or debug tools.

Hence **reviewing orphans is a security and operational control**, not mere housekeeping.

### 14.2 Yet Auto-Deletion Creates Its Own Risks

Accidentally deleting a logging/monitoring sidecar blinds observability; killing an active worker aborts transactions; deleting a database risks writable-layer data.

A production policy should separate:

- **Detection:** list candidates from labels and model.
- **Assessment:** check owner, data, traffic, risk, and rollback.
- **Approval:** sign off on which resources can stop/delete.
- **Execution:** act within the narrowest approved scope.
- **Verification:** confirm no stale traffic remains and new services are healthy.
- **Audit:** record change evidence and decisions.

### 14.3 Which Signals Should You Monitor?

| Signal | Where to Observe | Meaning |
| --- | --- | --- |
| Project container count | `docker ps -a` by label | Spot count shifts after deployment |
| Service labels absent from model | Compare runtime labels vs. `config --services` | Orphan candidate list |
| Old published ports still listening | `docker inspect` / host network monitoring | Risk of traffic hitting old version |
| CPU/RAM/PIDs of old container | `docker stats` while running | Wasted resources or background work |
| Connections/requests to old service | Reverse proxy, tracing, service metrics | Has cutover finished? |
| Queue depth and active consumers | Queue/broker metrics | Duplicate processing or undrained work? |
| Volume mounts and backup status | `docker inspect` / backup system | Data needing protection prior to cleanup |
| Image version/digest and CVEs | Inventory / image scanner | Risk of running outdated images |
| Container creation timestamp | `docker inspect` | Timeline of config changes and releases |
| Stop/die/destroy events | `docker events` / audit logs | Cleanup evidence or unexpected exits |

`docker events` records Engine events; **it does not prove an orphan deletion was business-valid**. Correlate with release tickets and application checks.

### 14.4 Protecting Sensitive Information During Investigation

Never paste full `docker inspect` dumps into public issues/chats: they can leak env values, CLI arguments, mount paths, network addresses, or sensitive labels. Export only **approved fields** or write a sanitized summary for reviewers.

When investigating old images/credentials, never launch overly privileged debug containers or mount the Docker socket into an application just for "convenient cleanup."

## 15. Common Errors and Controlled Diagnostics

| Symptom | Possible Cause | Controlled Resolution |
| --- | --- | --- |
| `Found orphan containers` warning after rename | Old service key removed from model | Compare labels/model, check traffic/data, clean within scope |
| Orphan remains after `docker compose down` | Container outside current model and `down` lacked `--remove-orphans` | Verify project and consider `down --remove-orphans` if tearing down lab |
| `up` added new service while old keeps running | Compose doesn't rename containers for new service keys | Cut over/assess then clean up; don't mistake for an image update |
| New container hits `port is already allocated` | Old orphan or other service holds host port | Check port bindings and owner; shift traffic then remove old container |
| `docker compose ps` hides orphan yet `docker ps -a` shows it | CLI/model/version display difference or missing file/profile | Filter by project labels and inspect service label |
| Expected orphan not found | Command targets a different project or context | Check `docker context show`, project name, labels, and file selection |
| Two sets of containers for same service name | Two projects or multiple Engines | Confirm `-p`, `COMPOSE_PROJECT_NAME`, and Docker context |
| `--remove-orphans` deleted a still-needed debug service | Latest invocation omitted override/profile | Pin `-f`/profiles consistently; restore service from right config |
| Config changed and YAML passed, old container persists | `config` only checks model, doesn't reconcile runtime | Inspect Docker Engine and run reconciliation workflow |
| `docker compose restart` didn't remove orphans | Restart acts only on targeted existing containers | Use controlled orphan cleanup once verified |
| `docker compose pull` didn't remove orphans | Pull only fetches images, doesn't manage old containers | Separate image lifecycle from container lifecycle |
| `Exited` orphan still appears in `ps -a` | Container stopped but not yet removed | Inspect mounts/logs before removing |
| Old service holds volume with data | Named/anonymous volume or writable-layer data | Back up/migrate data; never run `down -v` |
| API loses connections after orphan deletion | Reverse proxy/app still calls old DNS/service name | Update dependencies/upstreams, smoke test, rollback if needed |
| Two workers double-process jobs | New service and old orphan both poll the queue | Drain, enforce locks/idempotency, stop old consumer cleanly |
| Orphan keeps running outdated image | Missing cleanup or stale inventory | Assess CVEs/permissions, prioritize migration and timely removal |
| `COMPOSE_IGNORE_ORPHANS` hid warnings | Suppressed detection without deleting anything | Disable during audits and inspect containers by labels |
| `COMPOSE_REMOVE_ORPHANS` caused accidental deletions | Auto-removal triggered with missing files/profiles | Never enable globally; enforce clear project names and reviews |
| Cleanup failed due to busy/race container | Workload running or concurrent Compose commands | Stop competing automation, inspect owner/logs, serialize runs |
| `docker rm -f` dropped transactions | Killed process abruptly with in-flight work | Graceful drain/stop, backups, data consistency checks |
| CI job broke another environment | Colliding project names on shared Docker Engine | Unique project names, scoped credentials, isolated jobs |
| Deleted containers yet host disk barely freed | Images/volumes/logs or specific drivers hold space | Measure exact consumers; never prune blindly |
| Container names look different after Compose upgrade | Naming convention differences | Rely on project/service labels instead of hardcoded names |

### 15.1 Scenario: "Orphan Warning Yet the Service Is Still Needed"

Ask:

1. Did `-p` or an environment variable change the project name?
2. Did the previous deployment include `-f compose.observability.yaml`?
3. Was `--profile debug` or another optional profile omitted this time?
4. Did CI check out a different branch or deploy a partial stack?
5. Does the service still have an owner and live traffic/jobs?

If **yes**, fix the invocation or file/profile list rather than passing `--remove-orphans` just to "clean up the logs."

### 15.2 Scenario: "No Warning Yet Old Containers Still Exist"

Possible reasons:

- Old containers belong to a **different project**.
- Docker Engine context changed.
- Labels are missing or insufficient for Compose to match the current project.
- Orphan detection is suppressed or affected by CLI version/invocation.
- Old containers were launched manually outside Compose.

Run an **inventory and ownership check** directly against the Engine; do not invent new projects or rename services just to trigger warnings.

### 15.3 Scenario: "Deleted Orphan Yet Port Conflict Persists"

Another host application or a container from a different project may hold the port. Stop deleting random containers. Inspect host port listeners, published ports, and project labels to identify the true owner.

## 16. Distinguishing Compose Commands in Configuration-Change Workflows

| Command | Primary Effect | Resolves Orphans Automatically? |
| --- | --- | --- |
| `docker compose config --quiet` | Validates model without starting containers | **No** |
| `docker compose config --services` | Lists service names in model | **No**, supports comparison only |
| `docker compose ps -a` | Lists containers within CLI/model scope | **No** |
| `docker compose up -d` | Creates/updates and runs current model | **Does not auto-delete all orphans by default** |
| `docker compose up -d --remove-orphans` | Applies model and removes detected orphans | **Yes**, verify scope first |
| `docker compose stop` | Stops Compose-scoped containers | Not an orphan cleanup command |
| `docker compose restart` | Restarts existing containers | Does not reconcile service renames |
| `docker compose down` | Removes model/project containers/networks per CLI rules | Do not assume all orphans are removed |
| `docker compose down --remove-orphans` | Tears down project and orphans | **Yes**, yet stops/removes entire project |
| `docker compose down --remove-orphans --volumes` | Tears down project/orphans and scoped volumes | **Very high data-loss risk** |
| `docker compose pull` | Fetches images | **No** |
| `docker compose build` | Builds images | **No** |
| `docker container prune` | Deletes stopped containers Engine-wide | Wrong scope and unsafe substitute for Compose cleanup |

Reminder: in production, choose **the smallest operation** that solves the verified problem. If you only need to stop an old worker from taking new jobs, **drain and stop that worker** first rather than running `down --remove-orphans` across the whole system.

## 17. Pre- and Post-Deployment Orphan Handling Checklist

### Before Deploying New Configuration

- [ ] Verified exact Docker Engine context and Compose plugin version.
- [ ] Pinned project name via a clear strategy (`-p`, `name`, or governed environment).
- [ ] Verified **full `-f` file set and profiles** for the target environment.
- [ ] Ran `docker compose config --quiet` and inspected service list without leaking secrets.
- [ ] Recorded current service labels, container IDs, images, ports, and mounts.
- [ ] Classified renamed, removed, or override-moved services.
- [ ] Checked DNS dependencies, reverse proxies, worker queues, and monitoring for renames.
- [ ] Prepared backup/restore and data-migration plans for stateful services.
- [ ] Confirmed who approves cleanup and when old services retire.
- [ ] Ensured global auto-remove orphans is disabled on shared Engines.

### Before Executing Cleanup

- [ ] Candidate list built from **project/service labels**, not container names alone.
- [ ] Verified services weren't merely "hidden" by missing files/profiles.
- [ ] Verified no live traffic, in-flight jobs, or active writers still rely on them.
- [ ] Handled ports, networks, volumes, and critical data.
- [ ] Locked image/config versions and rollback path.
- [ ] Chose `up --remove-orphans`, `down --remove-orphans`, or targeted ID removal appropriately.
- [ ] Avoided `prune` or `down --volumes` just to clear warnings.
- [ ] Captured needed logs/metrics prior to removal if required for incident review.

### After Cleanup

- [ ] Re-filtered `docker ps -a` by project label to confirm old containers are gone.
- [ ] Verified new services are running and **ready**, not merely created.
- [ ] Confirmed published ports and reverse proxies point to the new services.
- [ ] Confirmed zero duplicate queue processing or double-running cron jobs.
- [ ] Verified required named volumes/mounts and data remain intact.
- [ ] Verified CPU/RAM/PIDs and container counts match expected baseline.
- [ ] Confirmed no abnormal error rates in logs/monitoring.
- [ ] Recorded deleted container IDs, timestamp, and approver in ticket/release log.
- [ ] Fixed CI/CD to use consistent project/files/profiles so drift doesn't recur.

## 18. Self-Check Questions

1. **What is an orphan container in Docker Compose?** A container in the same project that no longer belongs to the effective service set managed by Compose in the current command context.
2. **Is every `Exited` container an orphan?** No. It may still be a valid service that is simply stopped.
3. **Is a Linux orphan process the same as an orphan container?** No. They are completely different concepts.
4. **Why can renaming `api` to `backend` create an orphan?** Compose treats the new service key as a different service, leaving the old-labeled container behind.
5. **Do two containers with similar names prove they share a Compose project?** No; inspect labels and project identity.
6. **Which label identifies the project?** `com.docker.compose.project`.
7. **Which label identifies a Compose container's service?** `com.docker.compose.service`.
8. **Why run `docker ps -a` instead of `docker ps`?** To include `Exited` containers.
9. **Does `docker compose config --services` list all containers on the Engine?** No. It lists service names defined in the effective model.
10. **Does `docker compose config --quiet` remove orphans?** No. It only validates the model.
11. **Why can omitting an override file trigger orphan warnings?** Services defined solely in the omitted file drop out of the current model while old containers still exist.
12. **Does disabling a `debug` profile always mean deleting the debugger?** No. Check owner and profile purpose first.
13. **Does changing the project name remove the old project's containers?** No. It creates a separate resource set under a new identifier.
14. **What does `docker compose up -d --remove-orphans` do?** Applies the current model and stops/removes detected orphans within command scope.
15. **Does `docker compose down --remove-orphans` remove only orphans?** No. It tears down the whole project's containers and networks within scope as well.
16. **Why avoid adding `--volumes`?** It can delete named/anonymous volumes holding persistent data.
17. **Can an orphan without published ports still be dangerous?** Yes. It can consume queues/jobs, hold internal access, and consume host resources.
18. **If old `web` holds a host port, what error can the new service hit?** Port binding conflict or `port is already allocated`.
19. **Should you immediately delete an orphan serving live traffic just to clean logs?** No. Perform cutover, draining, smoke tests, and get approval first.
20. **Does a named volume surviving container removal mean data is completely safe?** No. Backups/restores and mount verification are still required.
21. **Does `COMPOSE_IGNORE_ORPHANS=1` delete orphans?** No. It suppresses orphan detection/warnings where supported.
22. **Should `COMPOSE_REMOVE_ORPHANS=1` be set globally on shared CI runners?** Not by default; it risks deleting another model's services if projects collide.
23. **Why record the Docker context during investigations?** Containers live on the target Engine, which may differ from your local laptop.
24. **Can `docker container prune` precisely clean running orphans?** No; it deletes stopped containers Engine-wide and has the wrong scope.
25. **If old and new containers consume the same queue, what is the risk?** Duplicate processing, lock contention, and corrupted state without idempotency.
26. **What proves a service rename is truly complete?** New service ready, traffic/jobs shifted, data protected, and old service verified unneeded.
27. **How can CI prevent cross-project collisions?** Use unique per-job project names and keep `-f`/profile sets consistent.
28. **Which command reads the service label without dumping full environments?** `docker inspect --format` selecting the specific label.
29. **If deleting an orphan breaks the API, what should you inspect?** Upstream DNS, proxy config, image/version, networks, data mounts, and rollback options.
30. **What is the core guiding principle?** Separate **model-based warnings** from **deletion decisions grounded in ownership, data, and real impact**.

**Key Takeaway:** A Docker Compose orphan container is not "a container lacking a parent process," but **a container belonging to the same Compose project that no longer matches the effective declared services**. After renaming/removing services or changing overrides/profiles, **verify the Docker Engine, project name, service labels, ports/mounts, and traffic** before cleaning up. `docker compose up -d --remove-orphans` or `down --remove-orphans` solves genuine orphans, yet **these are real destructive container actions, not warning-hiding flags**. For stateful or production systems, prioritize **backups, cutover, draining, approvals, scoped cleanup, and smoke tests** to remove orphans cleanly without data loss or outages.
