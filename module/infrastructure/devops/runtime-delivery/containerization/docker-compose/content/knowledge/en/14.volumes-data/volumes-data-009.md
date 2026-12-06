# Understanding External Volume Lifecycles and Administrator Cleanup Responsibilities

## Learning Objectives

In Docker Compose, declaring `volumes` helps containers persist data outside the filesystem layer that is lost when containers are replaced. However, **not every volume in `compose.yaml` is created and deleted by Compose**.

When configuring a volume with `external: true`, you declare that the volume was created and is managed by a system or administrator **outside the current Compose project's lifecycle**. Compose only locates and mounts that volume into containers. This is a valuable option for databases whose data must survive across deployments, controlled shared datasets, or platform-provisioned storage. At the same time, it draws a critical boundary of responsibility: **stopping or removing a stack does not mean an administrator has backed up, destroyed, or cleaned up the volume**.

This lesson belongs to the **Volumes and Data** chapter in the Docker Compose module. After this lesson, you will be able to:

- Distinguish **Compose-managed named volumes**, **external named volumes**, **anonymous volumes**, and **bind mounts** by creation/deletion authority and data lifecycle.
- Declare `external: true` with `name` and explain why the volume must be created before running `docker compose up`.
- Predict the impact of `up`, `stop`, `down`, and `down -v` on external volumes.
- Demonstrate via a self-contained lab that data persists after containers and networks are removed.
- Inspect live volumes with `docker volume ls`, `docker volume inspect`, and containers still referencing the volume.
- Propose workflows for ownership handoff, backups, restore verification, access control, monitoring, and safe volume deletion.
- Identify risks from `docker volume rm`, `docker volume prune`, `docker system prune`, shared volume names, and wrong Docker contexts.

> Application context: multi-container development or integration testing stacks with services, networks, environment variables, healthchecks, secrets, and persistent data. Examples target Docker Compose v2 on a Docker Engine supporting named volumes; driver details, storage plugins, or CI environments may vary and should be verified on target infrastructure.

## 1. Volumes and the Question of Data Ownership

A container has a writable filesystem, yet that writable layer is tied to the lifecycle of a **container instance**. When the container is removed, data sitting solely in that writable layer can be lost. For databases, this is unacceptable: rebuilding images, updating environment variables, or running `docker compose up -d` must never wipe records.

Named volumes solve container-independent persistence:

~~~mermaid
flowchart LR
    A["Compose project<br/>service db"] -->|"mount"| B["Container db<br/>/var/lib/mysql"]
    B -->|"writes data"| V["Docker volume<br/>persistent data"]
    C["New container db<br/>after recreate"] -->|"remounts"| V
    D["docker compose down<br/>removes container/network"] -.->|"does not delete data"| V
~~~

However, **data outliving containers** does not specify who is responsible for deleting it. Two common types of named volumes exist:

~~~yaml
# Compose-managed named volume
volumes:
  db_data:
~~~

~~~yaml
# External named volume
volumes:
  db_data:
    external: true
    name: organization_dev_db_data
~~~

Both are named volumes, yet Compose manages them differently. In the first case, Compose can create the volume if missing; in the second, Compose **requires the volume to already exist** and will not create a new one on `up`.

### Four Storage Types to Distinguish

| Storage type | Typical declaration | Who creates/provisions it? | Key impact |
|---|---|---|---|
| Compose-managed named volume | Top-level `volumes: {db_data:}` and service mount `db_data:/data` | Compose/Docker on stack bring-up, if missing | `down` normally keeps it; `down -v` can delete this declared volume. |
| **External named volume** | `db_data: {external: true, name: organization_dev_db_data}` | Pre-created by an admin, infra script, or external system | Compose only mounts it; `down -v` does not delete that external volume. |
| Anonymous volume | Service mounts a target path without a source name, or image defines `VOLUME` | Allocated by Docker for the container | Easily generates unmemorable volume names; `down -v` can delete anonymous volumes attached to handled containers. |
| Bind mount | `./data:/data` or another host path | Depends on existing host filesystem/path, permissions, and path creation | Compose does not own host directory lifecycles like Docker volumes; file cleanup is an admin decision. |

**Note:** `external: true` is not a new storage driver type and does not enable snapshots, encryption, backups, or deletion protection by itself. It is a **Compose-level lifecycle declaration**.

## 2. What Changes When Declaring `external: true`?

Examine this example:

~~~yaml
services:
  db:
    image: mariadb:11.4
    volumes:
      - db_data:/var/lib/mysql

volumes:
  db_data:
    external: true
    name: organization_dev_db_data
~~~

There are two distinct names:

- `db_data` is the **logical key** used by services in the Compose file to reference the volume.
- `organization_dev_db_data` is the **actual Docker volume name** Compose must look up on the connected Docker Engine.

When running `docker compose up -d`, Compose searches for a volume physically named `organization_dev_db_data`. If the volume does not exist yet, service creation fails at the volume lookup/mount step rather than silently creating an empty volume under another name.

### Why Does `name` Matter?

Compose normally prepends the project name to resources it manages itself, such as `myproject_db_data`. Yet with:

~~~yaml
volumes:
  db_data:
    external: true
    name: organization_dev_db_data
~~~

Compose uses `organization_dev_db_data` **verbatim**, without prepending any project prefix. This lets another project reference the exact same volume when administrators intentionally configure it that way.

You can also interpolate the name from Compose variables:

~~~yaml
volumes:
  db_data:
    external: true
    name: "${EXTERNAL_DB_VOLUME:?Set EXTERNAL_DB_VOLUME}"
~~~

The `:?` syntax requires the variable to be set and non-empty. This is useful when CI/dev/prod target different volumes, though variable sources must be carefully controlled: **selecting the wrong name can mount another environment's data by mistake**.

### `name` Alone Does Not Make a Volume External

These two declarations are not equivalent:

~~~yaml
# Fixed volume name, yet Compose still manages its lifecycle
volumes:
  db_data:
    name: organization_dev_db_data
~~~

~~~yaml
# Fixed volume name AND outside Compose lifecycle management
volumes:
  db_data:
    name: organization_dev_db_data
    external: true
~~~

In the first form, Compose can create the volume if needed and treats it as a model-managed volume eligible for deletion on `down -v`. **Never rely on `name` alone to protect data.** Only `external: true` declares that Compose must not create or delete that volume as part of the project lifecycle.

### Do Not Mix Driver/Management Options with `external: true`

When a volume is provisioned by another system, the top-level external block should focus strictly on **referencing** it:

~~~yaml
volumes:
  shared_data:
    external: true
    name: organization_shared_data
~~~

When `external: true` is set, the Compose Specification accepts only properties valid for referencing an external volume (typically `name`); creation-time fields such as `driver`, `driver_opts`, or `labels` do not belong there. Provision it via Docker CLI, storage plugin/driver, or approved infrastructure tooling **before** Compose uses it.

## 3. Lifecycle Matrix: `up`, `down`, `down -v`, and Docker CLI

Keep this table handy when operating stateful stacks:

| Action | Compose-managed named volume | External volume |
|---|---|---|
| `docker compose config -q` | Validates config, creates no volume | Validates config, creates no volume; does not verify runtime existence. |
| `docker compose up -d` | Can auto-create missing volume and mount into container | Requires volume to exist; Compose looks up and mounts it. |
| `docker compose stop` | Stops container, does not delete volume | Stops container, does not delete volume. |
| `docker compose start` | Starts existing container, reuses mount | Reuses attached external volume if still valid. |
| `docker compose down` | Removes project containers/networks; **usually keeps named volume** | Removes project containers/networks; **keeps external volume**. |
| `docker compose down -v` | Deletes Compose-managed named volumes declared in model and related anonymous volumes | **Does not delete external volume** properly flagged in the model. |
| `docker volume rm NAME` | Docker CLI deletes volume if eligible and unused | **Can still delete it** if eligible: Compose `external` is not a deletion lock. |
| `docker volume prune` or similar prune commands | Can affect unused volumes depending on command/flags/Engine | Can also affect **external volumes currently referenced by no containers**; check exact command/flags. |

**Distinguish two layers:** `external: true` protects the volume from **Compose's own `down -v` cleanup rule**. It does not stop administrators or other Docker tools from running `docker volume rm`, pruning, deleting backend storage, or erasing data directly in the storage system.

> In newer Docker versions, `docker volume prune` may target anonymous volumes by default, while `--all` can expand to unused named volumes. Never assume a prune command behaves identically across all versions. Before running any prune command in an environment with important data, read `docker volume prune --help`, check which objects are targeted, and follow data retention policies.

## 4. Safe Lab: Pre-Create a Volume, Use It in Compose, Remove Stack While Keeping Data

This lab uses a **demo volume** you explicitly create first. Never use a volume name holding a real database or used by someone else.

### 4.1. Lab Objectives

1. Create a named volume using the Docker CLI.
2. Have Compose use that volume in an HTTP service.
3. Write data into the volume and read it via HTTP and a read-only audit container.
4. Run `docker compose down -v` and verify the volume **still exists**.
5. Bring the project back up and confirm the old file retains its content.
6. Only after confirming the exact demo resource, perform controlled manual cleanup.

Directory structure:

~~~text
external-volume-lab/
└── compose.yaml
~~~

No database or real secrets are needed; this exercise focuses on volume lifecycle ownership. To illustrate services, networking, and healthchecks, we use Python's HTTP server alongside a one-off `auditor` service.

### 4.2. Create the Volume **Outside Compose**

From a shell connected to the right Docker Engine:

~~~bash
docker volume create \
  --label purpose=external-volume-lab \
  --label owner=devops-training \
  demo_compose_external_state
~~~

This is **provisioning**. Labels document purpose and ownership to ease administration, though they do not prevent deletion or guarantee data safety.

Verify:

~~~bash
docker volume inspect demo_compose_external_state
docker volume ls
~~~

`inspect` output typically shows `Name`, `Driver`, `Mountpoint`, `Labels`, `Options`, and other Engine/driver details. `Mountpoint` is a path on the **Docker daemon host** or storage backend; on Docker Desktop, remote daemons, or volume plugins, it is not necessarily a host directory you can open directly.

**Never delete or edit contents at `Mountpoint` via out-of-band filesystem operations.** Doing so can corrupt data, bypass permissions, or desynchronize container views.

### 4.3. Declare `compose.yaml`

~~~yaml
name: external-volume-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    volumes:
      - type: volume
        source: shared_state
        target: /srv
    networks:
      - labnet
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

  auditor:
    image: alpine:3.20
    profiles: ["tools"]
    volumes:
      - type: volume
        source: shared_state
        target: /data
        read_only: true
    command: ["sh", "-c", "test -r /data/record.txt && cat /data/record.txt"]

networks:
  labnet:

volumes:
  shared_state:
    external: true
    name: "${EXTERNAL_VOLUME_NAME:-demo_compose_external_state}"
~~~

Read the configuration carefully:

- `shared_state` is Compose's **logical name**. Both `web` and `auditor` reference the same physical volume.
- `external: true` instructs Compose **not to create or delete** this volume.
- `name` selects physical volume `demo_compose_external_state` when `EXTERNAL_VOLUME_NAME` is unset.
- `web` mounts the volume at `/srv`, where the Python HTTP server serves files.
- `auditor` mounts the same volume at `/data` with `read_only: true` to inspect without writing. A read-only mount restricts writes from this container, yet **is not encryption or sensitive-data access control**.
- `profiles: ["tools"]` keeps `auditor` from running continuously. Calling `docker compose run --rm -T auditor` executes the named service even when its profile is inactive.
- `labnet` provides service networking when needed, while `healthcheck` probes whether the HTTP server responds on loopback inside the container. Networks and healthchecks do not govern external volume lifecycles.

### 4.4. Validate and Start

~~~bash
docker compose config -q
docker compose config --volumes
docker compose config
docker compose up -d web
docker compose ps -a
~~~

`config --volumes` prints logical volume names in the model; it **does not prove the external volume exists in Docker Engine**. `docker volume inspect demo_compose_external_state` checks the live runtime resource by its real name.

`docker compose up -d web` locates and mounts the pre-provisioned external volume. If you skipped `docker volume create` and the volume does not exist, Compose fails reporting a missing external volume. This is **desired behavior to avoid silently creating an empty datastore** under a name supposedly managed by infrastructure.

Observe network and healthcheck:

~~~bash
docker compose ps
docker compose logs --tail=50 web
curl -i http://127.0.0.1:8080/
~~~

With an empty volume, the Python HTTP server returns a directory listing and HTTP `200 OK`. This tests server readiness only, not file persistence.

### 4.5. Write a File and Verify from Both Services

Create demo data **inside the volume**, not in the container's temporary filesystem:

~~~bash
docker compose exec -T web sh -c \
  'printf "%s\n" "record-kept-outside-compose" > /srv/record.txt'
~~~

Read from host via HTTP:

~~~bash
curl -i http://127.0.0.1:8080/record.txt
~~~

Expected HTTP `200` with body:

~~~text
record-kept-outside-compose
~~~

Read the same file from a one-off container:

~~~bash
docker compose run --rm -T auditor
~~~

`auditor` reads the exact same content because it mounts the same real volume. `run --rm` deletes the **`auditor` container** once the command exits, not the external volume it mounted.

If `WEB_PORT` was set to something other than 8080, use the actual port from `docker compose port web 8000`. If `EXTERNAL_VOLUME_NAME` overrides the volume name, confirm it points to your **intended demo volume**—never write to or delete an unfamiliar volume.

### 4.6. `down -v` Still Does Not Delete the External Volume

This is the key experiment:

~~~bash
docker compose down -v
docker volume inspect demo_compose_external_state
~~~

By Compose semantics, `down -v` deletes containers, networks, and Compose-permitted volumes under `-v`; **external volumes are not deleted**. `docker volume inspect` must still succeed for the volume created at the start of the lab.

Read back by bringing the service up again:

~~~bash
docker compose up -d web
docker compose exec -T web cat /srv/record.txt
curl -i http://127.0.0.1:8080/record.txt
~~~

Expected content remains:

~~~text
record-kept-outside-compose
~~~

If the file disappeared, verify that **the exact same physical volume name, Docker context/daemon, and mount source** were used across runs. Never conclude Compose deleted the volume solely from an HTTP error; the server might not be ready yet or the mount might point elsewhere.

### 4.7. Controlled Lab Cleanup

First stop and remove lab containers so nothing attaches the volume:

~~~bash
docker compose down
docker ps -a --filter volume=demo_compose_external_state
docker volume inspect demo_compose_external_state
~~~

Inspect `docker ps -a --filter volume=...`: if any other container still uses the volume, **do not proceed with deletion**. Zero local containers on this daemon still does not prove a remote/plugin volume has no other consumers, snapshots, or backups worth keeping; check your system inventory.

**Only when certain this is the demo volume with no needed data and deletion is approved**, an administrator runs:

~~~bash
docker volume rm demo_compose_external_state
~~~

This **deletes the demo volume and its data**. Never put it into default `docker compose down` scripts, never run it on production volumes, and never replace it with a global `docker volume prune` just to save keystrokes.

### 4.8. Missing-Volume Test

Once you have cleaned up **the exact demo volume** via Docker CLI, keep the Compose file and try:

~~~bash
docker compose config -q
docker compose up -d web
~~~

`config -q` still PASSES because the YAML model is valid, yet `up` FAILS because the external volume no longer exists. Understand the difference between **validating a model** and **verifying live infrastructure resources**. Recreate with `docker volume create demo_compose_external_state` to repeat the lab; creating a volume with the same name after deletion **does not restore old data**.

## 5. Lifecycle Diagram and Responsibility Boundaries

~~~mermaid
flowchart TD
    Provision["Admin or IaC<br/>provisions external volume"] --> Existing["Real volume exists<br/>in Docker Engine/storage"]
    Compose["compose.yaml<br/>external: true"] --> Up["docker compose up"]
    Existing --> Up
    Up --> Running["Container mounts volume<br/>reads/writes data"]
    Running --> Down["docker compose down -v"]
    Down --> Retained["External volume remains<br/>not auto-deleted by Compose"]
    Retained --> Next["New project or next up<br/>remounts same volume"]
    Retained --> Decision{"Approved to destroy data?"}
    Decision -->|No| Protect["Keep retaining/backing up/monitoring"]
    Decision -->|Yes| Verify["Verify backups, owner,<br/>consumers, and retention"]
    Verify --> Delete["Admin deletes via appropriate<br/>Docker/driver mechanism"]
~~~

A clear responsibility table for handoffs:

| Responsibility | Compose handles | Admin/platform handles |
|---|---|---|
| Service mount declaration | Specifies which volume attaches to which container at which path. | Approves purpose, access permissions, and sharing limits. |
| External volume provisioning | **Does not create** when `external: true`. | Creates volume via CLI/IaC/driver; chooses backend, size, encryption, policy. |
| Data across container recreates | Reattaches volume per effective model. | Ensures right volume name exists, is protected, and stays app-compatible. |
| Container/network cleanup | Executes per `down` or `down -v`. | Confirms no external consumers still depend on it. |
| External volume deletion | `down -v` **does not delete**. | Decides timing, checks approvals, backups/retention, then deletes manually. |
| Backup/restore | Does not create backups or verify restores. | Designs backups, stores independently, tests restores, monitors failures. |
| Audit and ownership | Compose file documents volume names used. | Manages labels, docs, owners, creation dates, environments, data, and retirement schedules. |

**The "administrator" is not always a single person.** In organizations, provisioning/deletion authority may belong to platform engineering, SRE, DBA, or IaC pipelines. What matters is **clear ownership**, rather than assuming a developer running `down` cleans up every mounted resource.

## 6. Volume Inventory Before Modifying or Deleting

On a Docker Engine, an administrator can inspect:

~~~bash
docker context show
docker volume ls
docker volume inspect demo_compose_external_state
docker ps -a --filter volume=demo_compose_external_state
~~~

### 6.1. `docker context show`: Confirm the Active Engine

Volume names are not globally unique across machines. Two separate Docker daemons can both hold a volume named `organization_dev_db_data` containing completely different data. The active Docker context decides which daemon receives `docker volume inspect`, `docker compose up`, and `docker volume rm`.

Before deleting, verify:

- You are on the right Docker context/daemon.
- The physical volume name matches the effective Compose configuration.
- The volume belongs to the right dev/test/prod environment and the owner approved deletion.
- No other project, host, or external service uses that storage backend.

With remote/plugin volume drivers, `docker volume ls` on one Engine does not necessarily show all consumers outside that Engine. Never treat a local inventory check as proof that deleting shared backend storage is safe.

### 6.2. What Does `docker volume inspect` Show?

Depending on the driver, output may contain:

~~~json
{
  "Name": "demo_compose_external_state",
  "Driver": "local",
  "Mountpoint": "...",
  "Labels": {
    "purpose": "external-volume-lab",
    "owner": "devops-training"
  },
  "Options": null
}
~~~

This is an **illustrative snippet**, not fixed output. Never edit `Mountpoint` manually. For filesystem operations, use procedures supported by Docker/the volume driver and your organization; with a live database, direct intervention risks corruption.

### 6.3. Check Containers Holding References to the Volume

~~~bash
docker ps -a --filter volume=demo_compose_external_state
~~~

Depending on the Docker Engine version, the `volume` filter finds containers mounting that volume. Even **stopped, unremoved** containers can hold references causing `docker volume rm` to report "volume is in use".

Even if the command returns an empty table, check registered consumers in operational records; a volume temporarily unmounted at inspection time may still hold backup/recovery data or be scheduled for use the next day.

**Never blindly run `docker rm -f ...` on every container returned** just to delete a volume: each container may belong to a different team or workload. Identify owners and maintenance windows first.

## 7. `down -v` Is Not a Retention Policy

A dangerous misconception is "once external, it can never be deleted". In reality:

1. **Compose** respects `external: true` and does not delete external volumes during `down -v`.
2. **Docker CLI** still offers standalone volume deletion: `docker volume rm`.
3. **Prune** can delete volumes no longer referenced by containers, depending on scope and flags; `external` is not treated by Docker Engine as a global deletion lock.
4. **Storage backends** may have independent lifecycle policies, quotas, snapshots, retention, or deletion actions.
5. **IaC/admin scripts** can destroy volumes if configuration or permissions allow.

Therefore, external volumes needing long-term retention must be governed by a **retention policy**, not just YAML flags.

### Be Careful with Prune Commands

Commands like:

~~~bash
docker volume prune --help
docker system prune --help
~~~

should be **read carefully before running**. In supported Docker versions, `docker volume prune --all` can include **unused named volumes**, not just anonymous volumes. Those named volumes may hold critical data even though no container currently mounts them.

An external volume **not mounted by any container when prune runs** risks being classified as unused by Docker. Docker has no inherent knowledge of backup workflows, business history, or planned Compose reuse.

**Operational rule:** Never put global prune commands into CI/dev/test teardown scripts without carefully scoping and assessing impact. Clean up **specific test projects** with Compose first; external resources need separate cleanup schedules and approvals.

## 8. Sharing External Volumes Across Projects: Convenience and Risks

Suppose Project A and Project B both declare:

~~~yaml
volumes:
  shared_data:
    external: true
    name: organization_shared_data
~~~

If both services mount `organization_shared_data`, both projects can access **the same data** subject to mount permissions and driver behavior. This can be useful for shared read-only datasets or workflows with explicit sharing protocols.

However, not all workloads are safe when sharing mounts:

- Two independent database processes writing to the same data directory can cause **data corruption** or lock conflicts; never treat volume sharing as a database replication protocol.
- One service writing files can modify data while another service reads it; understand application consistency, locking, and transactions.
- Running `docker compose down` on one side does not delete the external volume, yet the other side still needs coordination when a writer stops to handle connections or consistency.
- Accidentally using the same physical volume name between test and production can let tests overwrite live data, even though services and networks belong to separate projects.
- Read-only mounts restrict writes from appropriate consumers, yet do not replace access controls for sensitive data.

For databases or stateful services, designate **one primary write owner**; other services access data via the service's API/protocol (SQL, HTTP, queue) rather than sharing the database engine's internal data directory.

### External Volumes Are Independent of Networks

Volumes and networks serve two distinct purposes:

~~~text
Network -> services communicate with each other via DNS/TCP/HTTP
Volume  -> containers read/write data in mounted filesystems
~~~

Two services on separate networks can still mount the same external volume if on the same Docker Engine/backend with matching permissions. Conversely, two services sharing a network cannot automatically see each other's filesystems.

This distinction is vital when designing stacks: use `networks` to segment traffic, `volumes` to manage data, `secrets` for credentials, and `healthcheck` to observe readiness. Never use one mechanism as a substitute for another's responsibilities.

## 9. Backups, Restores, and Responsibility for Persistent Data

**External volumes do not create backups automatically.** Nor do internal named volumes get backed up by `docker compose down` or `up`.

Before deleting or moving data, administrators must establish:

1. **Recovery targets:** What RPO (acceptable data loss) and RTO (recovery time) are acceptable?
2. **Consistency:** Is the data static files, SQLite, MariaDB/PostgreSQL, or a transactional/journaled engine?
3. **Backup mechanism:** Native application/database tools, quiesced storage snapshots, or controlled file copies?
4. **Backup storage:** Is it independent of the live volume/daemon, encrypted, and access-restricted?
5. **Restore testing:** Can the backup genuinely restore the application and its data?
6. **Retention/deletion workflow:** Is there a defined retention period and data-owner approval?

### Illustrating Plain-File Backup Using a Temporary Container

For a **lab volume containing plain files only, with no active writers**, on Bash/Linux/macOS:

~~~bash
mkdir -p backups
docker run --rm \
  --mount type=volume,source=demo_compose_external_state,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.20 \
  tar -czf /backup/external-lab-files.tar.gz -C /data .
~~~

This runs a temporary container reading the volume at `/data` and writing an archive into `backups` on the host. `readonly` protects the volume against accidental writes by the backup container. This is an **illustrative example for plain files**, not a production database backup procedure.

**Key caveats:**

- For active MariaDB/PostgreSQL databases, copying raw files with `tar` while the database continues writing **does not guarantee a consistent snapshot**. Prefer official logical/physical database backup tools or properly coordinated snapshots.
- The `backups` directory requires proper permissions and retention. Never commit backups containing sensitive data to Git or public folders.
- `$(pwd)` is Bash syntax; on PowerShell/Windows and Docker Desktop, bind-mount paths must be formatted appropriately.
- An archive file existing does not prove a restore succeeds; practice restoring into a **separate** test volume and verify the data.

Never delete original data solely because `tar` exited 0. Verify contents and follow organizational backup/restore procedures.

### Backups Must Not Share the Same Failure Domain as the Live Volume

Storing backups on the same Docker host, disk, or backend fails to protect against hardware failures or accidental host-level deletion. For important data, keep copies in an independent failure domain per organizational policy, with strict access control and retention.

## 10. Using External Volumes for MariaDB in a Realistic Stack

An example distinguishing **external volumes** from **runtime secrets**:

~~~yaml
name: stateful-app-lab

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
    image: example/private-api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "3306"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend:

volumes:
  db_data:
    external: true
    name: organization_app_db_data

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an **architectural pattern for analysis**, not a verbatim runnable project: `example/private-api:1.0` is a placeholder image not guaranteed to exist; before running, you must create the real volume, supply proper secret files, and use your own API image.

Division of responsibilities:

- The administrator creates `organization_app_db_data` before Compose runs.
- Compose mounts the actual volume into `/var/lib/mysql` on service `db`.
- MariaDB reads passwords from secret files at initialization time, keeping passwords out of `compose.yaml`.
- The API reaches the DB via service name `db` over network `backend` without publishing port 3306 to the host.
- The DB healthcheck supports `depends_on` ordering; it does not guarantee every API query succeeds or replace application retries.
- When `docker compose down -v` runs, Compose does not delete `organization_app_db_data` because it is declared external.

**Warning:** If the volume already contains MariaDB data, database/user/password init environment variables do not re-apply as they would on an empty volume. Updating the password file and expecting MariaDB to reset an existing database password can break connections. Data administration and schema upgrades require dedicated workflows independent of container recreation.

When schema changes or database version upgrades are required, back up, check compatibility, and perform supervised migrations. External volumes preserve bytes, yet **do not guarantee compatibility with newer images**.

## 11. Controlled Volume Deletion: Administrator Checklist

Before running any data-destructive operation, establish an auditable approval checklist:

| Step | Question to answer | Evidence/check |
|---|---|---|
| 1. Verify environment | Right Docker context, host, and storage namespace? | `docker context show`, Engine/backend info. |
| 2. Verify resource | Volume name, labels, and driver? | `docker volume inspect VOLUME_NAME`. |
| 3. Verify owner | Who owns the data and who is authorized to approve deletion? | Ownership docs, ticket/approval. |
| 4. Verify consumers | Which projects, containers, hosts, or apps still use it? | `docker ps -a --filter volume=...` and backend/team inventory. |
| 5. Verify retention | Have retention periods, audits, or legal holds expired? | Retention policy and data owner confirmation. |
| 6. Back up | Is the latest backup complete and stored safely? | Backup logs, integrity verification. |
| 7. Verify restore | Can a sample dataset be restored in another environment? | Restore test record. |
| 8. Execute deletion | Confirmed exact single volume and maintenance window? | `docker volume rm NAME` or approved storage tool. |
| 9. Post-check | Is the volume gone? Do consumers no longer point to the old name? | `docker volume inspect` confirms absence; system monitoring. |

Personal lab environments need not adopt full enterprise approval chains, yet **the principles of verifying names, usage scope, and data-loss consequences** always apply.

### Especially Dangerous Mistake: Accidental Deletion via Environment Variables

Given:

~~~yaml
volumes:
  db_data:
    external: true
    name: "${EXTERNAL_DB_VOLUME:?Set volume name}"
~~~

Run:

~~~bash
docker compose config
~~~

before `up` to inspect which volume name Compose resolves. Never glance at interpolated `config` output and blindly pass an unverified variable into `docker volume rm`. Deletion commands must rely on real volume inventories and owner verification, not dynamically constructed job variables.

In concurrent CI jobs, avoid sharing a writable external volume across jobs without strict isolation. Passing unique project names via `-p` **does not isolate an external volume**, because its explicit name is used verbatim and will collide.

## 12. Common Errors and Diagnostics

| Symptom | Possible cause | Check/remedy |
|---|---|---|
| `docker compose up` says external volume does not exist | Volume not yet created on current Docker Engine/context, or wrong `name`. | `docker context show`, `docker volume inspect NAME`, provision in right location and retry. |
| `docker compose config -q` PASSES yet `up` FAILS | Valid YAML, yet external resource missing or driver cannot mount. | Verify volume exists, driver/plugin, permissions, and Engine logs. |
| External volume still exists after `down -v` | **Working as designed**, not a bug. | Check `external: true`; deletion belongs to admin workflows outside Compose. |
| Volume disappeared after host cleanup despite `external: true` | `docker volume rm`, prune, backend policy, or external system deleted it. | Audit automation history, permissions, and retention policies; restore from backup if available. |
| Container recreated yet data "disappeared" | Wrong mount name/target, switched Docker context, new empty volume, or app writes outside mount. | Compare `config`, `volume inspect`, container `docker inspect`, and actual write path. |
| `docker volume rm NAME` reports volume in use | A container still references it, including stopped unremoved containers. | `docker ps -a --filter volume=NAME`; verify owner and clean up authorized containers. |
| Sharing volume broke database | Two DB engines opened the same data files, or incompatible version/schema. | Stop conflicting access; recover via DB workflow, use DB protocols instead of sharing data dirs. |
| Cannot open `Mountpoint` on host | Docker Desktop, remote daemon, or volume plugin manages path elsewhere. | Use Docker API/CLI or storage driver tools; do not edit host path directly. |
| Volume has data yet container reports `permission denied` | Mismatched UID/GID, mode, SELinux/AppArmor, or driver options. | Check process user, mount permissions, host policies, and driver docs; avoid blind global chmods. |
| Ran `up` with new DB password yet login fails | Old DB data keeps initialized accounts/passwords; new env vars do not migrate them. | Rotate credentials using DB SQL/tools and secret policies. |
| Different CI tests share volume and give flaky results | Fixed shared external name; project names do not split external volumes. | Provision a dedicated volume per run or design controlled data sharing. |
| Backup archive exists yet fails to restore | Backed up while writer active, missing files, or never restore-tested. | Use data-type-consistent backup workflows and test restores regularly. |

### Diagnostic Sequence When a Container Mounts Wrong Data

~~~mermaid
flowchart TD
    A["Wrong data or mount error"] --> B["docker compose config:<br/>logical source, external, name, target"]
    B --> C["docker context show and<br/>docker volume inspect NAME"]
    C --> D{"Does physical volume exist?"}
    D -->|No| E["Check name/context<br/>and provision via admin workflow"]
    D -->|Yes| F["docker compose ps -a<br/>and inspect container mounts"]
    F --> G{"Right volume and path?"}
    G -->|No| H["Fix mount declaration<br/>avoid using wrong volume"]
    G -->|Yes| I["Check user/permissions,<br/>app logs, and contents"]
    I --> J["If data corrupted:<br/>restore from tested backup"]
~~~

During investigation, avoid running `docker volume rm` to "reset the error" on a volume whose ownership is unverified. Deletion is not a harmless debugging step.

## 13. Testing Persistence Properly

Persistent data means **data remains valid across defined lifecycle transitions**, not merely that `docker compose up -d` exited 0.

### A Meaningful Test Sequence

1. `docker compose config -q` accepts the model.
2. External volume exists prior to `up`.
3. Container actually mounts the right volume and writes a test record.
4. Read the record back through the app or an audit container.
5. `docker compose down -v` cleans up eligible project resources while preserving the external volume.
6. `docker volume inspect` confirms the volume still exists.
7. `docker compose up -d` recreates the service and reads back the record.
8. If the app is a real database, test SQL queries and consistency rather than merely checking file existence.

### What This Test Does Not Prove

- That external volumes are safe from `docker volume rm` or pruning.
- That usable backups exist.
- That data can be recovered after disk/cluster/backend failure.
- That the database is safe against two concurrent writer processes.
- That user permissions and secrets are properly protected.
- That the storage driver delivers business-required performance, snapshots, or consistency.

All of these must be addressed via dedicated operational procedures and risk assessments.

## 14. Practice Exercises

### Exercise A — Predicting `down -v` Behavior

Given two declarations:

~~~yaml
# A: Compose-managed
volumes:
  data_a:
~~~

~~~yaml
# B: External
volumes:
  data_b:
    external: true
    name: organization_data_b
~~~

Explain:

1. If no volume exists yet, which type can `up` auto-create?
2. After regular `down`, what happens to data in both volumes?
3. After `down -v`, which volume can Compose delete and which cannot it delete?
4. If an administrator runs `docker volume rm organization_data_b` after all containers are removed, does `external: true` block deletion?

**Passing criteria:** Distinguish Compose management authority from Docker CLI deletion capabilities.

### Exercise B — Proving Data Survives `down -v`

Run the lab in Section 4:

~~~bash
docker volume create demo_compose_external_state
docker compose up -d web
docker compose exec -T web sh -c 'echo saved > /srv/record.txt'
docker compose down -v
docker volume inspect demo_compose_external_state
docker compose up -d web
docker compose exec -T web cat /srv/record.txt
~~~

This is a **condensed version** without labels; run only after confirming the lab volume name is unused by other apps. **Passing criteria:** Read `saved` back after container removal/recreation; explain why Compose has no authority to delete external volumes.

### Exercise C — Investigating `up` When an External Volume Is Missing

Use a **non-existent** demo volume name in Compose and run:

~~~bash
docker compose config -q
docker compose up -d web
~~~

**Passing criteria:** `config -q` can PASS while `up` FAILS at external resource verification. Explain why this is a safety mechanism preventing accidental creation of an empty data volume. Never use a production volume name to trigger errors.

### Exercise D — Comparing `name` and `external`

Analyze both configurations:

~~~yaml
# Configuration 1
volumes:
  db_data:
    name: shared-db-data
~~~

~~~yaml
# Configuration 2
volumes:
  db_data:
    name: shared-db-data
    external: true
~~~

**Passing criteria:** Explain why both use the same physical name yet have different management/deletion rules in Compose; never claim a fixed `name` equals `external`.

### Exercise E — Planning Safe Volume Deletion

Suppose the infrastructure team has a volume `organization_ci_old_reports` with no containers attached on the current Docker Engine. Propose a checklist covering: context verification, inspecting name/labels/driver, owner, past consumer projects, backup and restore test, retention, approval, deletion timing, and post-check.

**Passing criteria:** Never treat "no containers currently mounting it" as "safe to delete immediately". Provide only the plan—do not run deletion commands on non-lab resources.

### Exercise F — Isolating Parallel CI Data

Two CI jobs have unique project names yet both use:

~~~yaml
volumes:
  test_data:
    external: true
    name: shared_test_data
~~~

Describe the risk of data collisions. Redesign so each job uses a pre-provisioned external volume keyed by a unique ID, or a Compose-managed project-scoped named volume if sharing is unneeded. Specify authorized cleanup steps for each design.

### Exercise G — Databases and Consistent Backups

A MariaDB stack uses an external volume at `/var/lib/mysql`. Answer: why does running `tar` while the database is actively writing not guarantee a consistent backup? What approach is better? If upgrading the MariaDB image version while keeping the external volume, why must compatibility/migration be checked?

**Passing criteria:** Recognize that external volumes preserve **raw bytes**, yet do not manage database logic, schema versions, backups, or restores.

## Self-Check Questions

1. Which Compose responsibility does `external: true` in top-level `volumes` declare?
2. Why must an external volume be created before `docker compose up`?
3. How do `docker compose down` and `docker compose down -v` differ for Compose-managed named volumes versus external volumes?
4. Is a volume with `name: organization_data` but without `external: true` considered external?
5. Why can `docker volume prune --all` be dangerous for an external volume not currently mounted by any container?
6. Why must you check `docker context show` before inspecting or deleting a volume of a given name?
7. What information does `docker volume inspect` confirm, and why should `Mountpoint` never be edited directly?
8. Is sharing an external volume safe for two MariaDB containers writing concurrently to the same data directory? Why or why not?
9. Why is backing up a volume different from testing **restores**?
10. After `down -v` followed by `up -d`, if files are missing, which hypotheses must you check before concluding Compose deleted the external volume?
11. How do the roles of `networks`, `secrets`, and `healthcheck` differ from external volumes in a stateful stack?
12. In CI environments, why is setting unique project names insufficient when multiple jobs share a fixed-name external volume?

**Key Takeaway:** `external: true` states that a volume is managed **outside Compose**. Compose requires the volume to exist, mounts it for the service, and preserves it even across `down -v`. Yet **administrators remain responsible** for ownership, storage location, permissions, backups/restores, retention, cross-project sharing, and final deletion decisions. Never confuse "Compose won't delete it" with "data can never be deleted".
