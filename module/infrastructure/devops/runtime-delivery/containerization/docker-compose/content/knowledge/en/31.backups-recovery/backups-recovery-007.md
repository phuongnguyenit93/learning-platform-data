# Handling Accidental Volume Deletion, Project Renaming, or Wrong Mount Paths in Docker Compose

## Learning Objectives

A running Docker Compose application can suddenly return empty data after a deployment while containers and healthchecks still report `running` or `healthy`. At least three distinct scenarios are frequently confused: **the volume was genuinely deleted**, **changing the project name caused Compose to use a different volume**, or **a wrong bind mount path shadowed data that still exists**. The correct response differs dramatically. Running `docker compose down -v`, `docker volume prune`, or re-seeding the database before diagnosing can turn a quick configuration fix into real data loss.

This lesson belongs to the **Backups and Recovery** chapter of the `DEVOPS_DOCKER_COMPOSE` module. It supports declaring and operating multi-container Compose stacks with services, networks, volumes, environment variables, and healthchecks, while establishing backup, restore, and incident-response practices on development, testing, or production hosts.

After this lesson, you will be able to:

1. Distinguish named volumes, anonymous volumes, bind mounts, and external volumes, and know exactly which **Docker daemon host** owns the data.
2. Classify “missing data” into **data destroyed**, **looking at the wrong volume/project/daemon**, **wrong mount shadowing a directory**, or **application opening the wrong database/path**.
3. Apply an initial response workflow—**stop writes, preserve evidence, avoid creating/deleting extra resources**—then inspect the Compose project, config files, actual mounts, and remaining volumes.
4. Understand the effects of `-p`, `COMPOSE_PROJECT_NAME`, top-level `name`, working directory, and `volumes.<key>.name`/`external`.
5. Use `docker compose config`, `ps -a`, `docker inspect` (`.Mounts`), `docker volume ls`, and `docker volume inspect` to trace the right volume without guessing by name.
6. Build a lab with **Nginx web**, **Alpine seed**, and **Alpine verify** featuring a named volume with marker data, read-only mounts, and healthchecks using synthetic data only.
7. Simulate renaming a project so a fresh empty volume appears, then locate the old volume without overwriting data.
8. Simulate a bind mount pointing to an empty folder, observe the mount shadowing data, inspect the path on the daemon host, and fix the Compose model.
9. Create a checksummed `tar` backup from a **stabilized** volume, verify the archive, restore into a **new volume**, and verify via hashes/app markers.
10. State the limits of copying raw filesystems while a database is writing; distinguish consistent backups, DB dumps/snapshots, RPO/RTO, PITR, and periodic restore drills.
11. Build a runbook for cases where a volume was genuinely deleted, without claiming Docker has a “trash bin” to undelete it, and know when backups/snapshots or forensics are needed.
12. Protect credentials, private data, Docker daemon privileges, backup encryption/retention, and prevent drills from damaging staging/production data.

> **Scope and safety:** By default, the lab **does not delete any volume**. Backup/restore examples use static data in a demo project and create a new target to avoid overwriting. Never run delete, format, prune, or restore commands on production volumes without authorization, verified backups, and an incident response plan. No `docker compose up` command guarantees data recoverability on its own.

## 1. “Data Loss” Is a Symptom, Not a Conclusion

When users report “the database is empty after deploy,” that is not enough to conclude the volume was deleted. First ask:

- Is the application running on the **right Docker context/host**?
- Is Compose using the **right project name**?
- Is the container mounting the **right volume/source** at the **right target**?
- Is the application reading the right database/schema/path?
- Is the data **still in the old volume** while the new container mounts a different volume?
- Is the data **shadowed by an empty bind mount**, rather than deleted?
- Was the volume genuinely removed/pruned, or did the database reset itself via an init script/migration?
- Is there a **restore-tested** backup/snapshot/PITR?

### Four Scenarios That Look Alike

| Scenario | Symptom Users See | Where Could Original Data Be? | First Action |
|---|---|---|---|
| Named volume actually deleted | New container initializes empty data; inspecting old volume shows not found | Backups, storage snapshots, external providers, or another copy | **Stop writes**, preserve logs/audits, check backups. |
| Changed `-p`/project name | Stack runs normally using new volume `projectB_data` | Old volume `projectA_data` still exists on the same daemon | Check project name and list/inspect old volumes. |
| Wrong bind mount path | Files/DB disappear, or Docker auto-created an empty source directory | Original named volume or a different host directory | Inspect `docker inspect .Mounts` and actual paths; **do not re-seed**. |
| Wrong app config/schema | Mount and volume match, yet queries return no records | Different database/schema/table/namespace; query or credentials changed | Inspect app config, logs, and controlled read-only queries. |

A `200 OK` healthcheck may only test that the HTTP server is alive; it **does not prove** business records exist. For critical data, run semantic checks: markers, record counts, checksums, migration versions, or read-only business queries.

## 2. Initial Response Flow: Prioritize Doing No Further Harm

~~~mermaid
flowchart TD
    A["Empty/missing data detected"] --> B["Stop write jobs, migrations, seeds,<br/>auto-cleanup where authorized"]
    B --> C["Record host/context, project,<br/>image, timestamp, config revision"]
    C --> D["docker compose config / ps / inspect<br/>volume ls / volume inspect"]
    D --> E{"Original volume still on daemon?"}
    E -->|Yes| F{"Container mounts right source/target?"}
    F -->|No| G["Wrong project, bind path,<br/>anonymous, or external mapping"]
    F -->|Yes| H["Investigate app DB/path/schema,<br/>entrypoint, and data"]
    E -->|No| I["Identify delete action, backups,<br/>snapshots/provider/PITR"]
    G --> J["Attempt read-only recovery<br/>or restore into a new volume"]
    H --> J
    I --> J
    J --> K["Verify integrity and<br/>recovery plan before cutover"]
~~~

**Priority number one: avoid writing more data where critical data might reside.** For example, a database service might run an init script when its data directory is empty. Hastily running `up -d` or re-seeding onto a newly created wrong volume can mix new and old data, making recovery harder.

In production incidents, halting writers or switching the system to maintenance/read-only mode must follow organizational authorization and incident response procedures. Never stop or delete an entire production stack using a command copied from a tutorial.

### What to Capture Before Making Further Changes?

A minimal evidence bundle:

~~~text
incident-evidence/
├── timestamp-and-context.txt
├── compose-effective-redacted.txt
├── compose-ps.txt
├── service-logs.txt
├── container-mounts.txt
├── volume-list.txt
├── volume-metadata.txt
├── last-known-good-release.txt
└── backup-inventory.txt
~~~

These filenames describe **operational artifacts**, not files you must create in the lab. Never dump full environments, secrets, `docker inspect`, or raw `docker compose config` into public tickets/CI; many fields contain credentials and sensitive paths.

## 3. Four Mount Types and Their Different Lifecycles

### 3.1. Compose-Managed Named Volumes

~~~yaml
services:
  db:
    image: example/database:approved
    volumes:
      - db_data:/var/lib/database

volumes:
  db_data:
~~~

This is a **conceptual snippet**; actual database images and paths depend on the engine—do not copy it as a runnable stack. With project name `shopdev`, a named volume is typically created as:

~~~text
shopdev_db_data
~~~

When switching project name to `shoptest`, Compose can create a **different volume** `shoptest_db_data`. The old data is not automatically deleted; the new container simply no longer mounts the old volume.

`docker compose down` preserves named volumes by default. By contrast, `docker compose down -v` can delete Compose-managed named volumes and anonymous volumes attached to project containers, depending on origin and ownership; it is a **data-destructive** action, not harmless cleanup.

### 3.2. Anonymous Volumes

~~~yaml
services:
  cache:
    image: example/cache:approved
    volumes:
      - /var/cache/app
~~~

This is a volume mount **with no explicit declared name**. When a container is replaced or removed, relocating the anonymous volume is harder because there is no logical `db_data` name in the model. `down -v` can delete container anonymous volumes; never rely on anonymous volumes for database data requiring clear restore and ownership processes.

Some images declare `VOLUME` in their Dockerfile, so you must inspect **actual** container mounts. Never read Compose YAML alone and conclude no volumes exist.

### 3.3. Bind Mounts

~~~yaml
services:
  app:
    image: example/app:approved
    volumes:
      - ./data:/app/data
~~~

`./data` is a **directory path on the Docker daemon host** resolved per Compose's invocation path rules. It is **not** a named volume and typically **does not** appear in `docker volume ls`. If the source is wrong, the app may read an empty directory by mistake.

With short syntax (and corresponding compatibility rules), Compose may auto-create a missing host source directory. Thus a typo in a path can silently create a **new empty directory** instead of failing loudly.

With long syntax, to block auto-creating paths in supporting Compose versions:

~~~yaml
services:
  app:
    volumes:
      - type: bind
        source: ./data
        target: /app/data
        bind:
          create_host_path: false
~~~

`create_host_path: false` catches **non-existent paths**. It **does not** catch a path that exists yet is the **wrong, empty directory**; you still must verify source paths and contents.

### 3.4. External Volumes

~~~yaml
services:
  db:
    image: example/database:approved
    volumes:
      - db_data:/var/lib/database

volumes:
  db_data:
    external: true
    name: shared-db-data
~~~

Compose looks for an existing volume named `shared-db-data` managed/created outside the project instead of generating a project-prefixed one. This is helpful for explicitly mapping an existing volume, but carries risks:

- Multiple projects may unknowingly point to **the same data**.
- Never let two database processes **concurrently write** to a single data directory that does not support multi-writer.
- External volumes are not automatically lifecycle-managed like internal named volumes; backup/cleanup belongs to the resource owner.
- Changing `name` or `external` is not a data migration operation.
- If the volume does not exist, `external: true` typically causes Compose to error rather than silently create one; that acts as a useful guardrail when targeting a specific volume.

## 4. Project Name and Volume Name: Trace Using the Model, Never Guess

Docker Compose determines project name from sources of varying precedence, including `-p`/`--project-name`, `COMPOSE_PROJECT_NAME`, top-level `name`, or directory name per CLI rules. A single deploy passing a different project name moves containers, networks, and volumes into a new namespace.

Example:

~~~bash
docker compose -p labalpha up -d
docker compose -p labbeta up -d
~~~

If the model declares:

~~~yaml
volumes:
  app_data:
~~~

Docker volume names are typically:

~~~text
labalpha_app_data
labbeta_app_data
~~~

These are two separate volumes. **No automatic data copy happens** between them just because the service name or container mount target matches.

### What Does Not Change with Project Name?

| Resource | Normally Scoped by Project? | What to Check |
|---|---|---|
| Compose-created named volume without fixed `name` | Yes | Actual name, labels, mount target. |
| Compose-created default/user-defined network | Yes | Project name, external networks, aliases. |
| Service container | Yes | Compose labels/project, image ID, mounts. |
| Host port on the same daemon | **No** | Ports can collide between two projects. |
| External volume or volume with fixed `name` | **Not automatically** | Multiple projects can mount the same resource. |
| Bind mount source directory | **Not automatically** | Path on the daemon host. |
| Docker daemon/context | **No** | Two Docker contexts can target different hosts/data. |
| Registry/local image tags | **Not automatically** | Tags and image cache may share the daemon. |

**Note:** `volumes: app_data: name: app_fixed` removes the project prefix for that volume. Hence `labalpha_app_data` is only an assumption when **not** using absolute/external names; verify with `docker compose config` and `docker volume inspect`.

## 5. Safe Diagnostics Before Running the Lab or Recovering

Run the commands below only against a Docker daemon you are **authorized to manage**.

### 5.1. Confirm the Daemon and Compose Project

~~~bash
docker context show
docker compose version
docker version

docker compose -p labalpha -f compose.yaml config -q
docker compose -p labalpha -f compose.yaml config --volumes
docker compose -p labalpha -f compose.yaml ps -a
~~~

`config --volumes` lists **logical** volume names in the model per CLI version; cross-check `name`/`external` fields in the effective model and volume metadata to find the physical name. These commands are examples—before creating the lab `compose.yaml`, there is nothing yet to validate.

### 5.2. List Volumes on the Daemon

~~~bash
docker volume ls
docker volume ls --filter label=com.docker.compose.project=labalpha
docker volume inspect labalpha_app_data
~~~

Docker Compose normally attaches labels to Compose-managed resources. Still, do not rely solely on labels to prove a volume belongs to the current project: external volumes, legacy volumes created differently, or reassigned resources may lack expected labels.

**Never create a new volume just to make `docker volume inspect` “pass.”** If the old name is unverified, creating a matching or wrong volume can make the app see empty data and mask evidence of the incident.

### 5.3. Inspect Exact Container Mounts

If the container exists:

~~~bash
cid="$(docker compose -p labalpha -f compose.yaml ps -q web)"

if [ -n "$cid" ]; then
  docker inspect --format \
    '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination "rw=" .RW}}{{end}}' \
    "$cid"
fi
~~~

Key fields:

| `.Mounts` Field | Meaning |
|---|---|
| `Type` | `volume`, `bind`, or another mount type. |
| `Name` | Named/anonymous volume name if any; bind mounts usually have no corresponding name. |
| `Source` | Host mountpoint or host bind source path. |
| `Destination` | Path visible to processes inside the container. |
| `RW` | Whether mounted read-write or read-only in the container; **not** full backend storage ACLs. |

`docker inspect` requires a principal with Docker daemon permissions. Never upload full inspect JSON to public artifacts; it may reveal sensitive environment variables, labels, and host paths. The sample above prints only mount metadata, and even that needs proper access control.

### 5.4. Compare Against the Path the Application Actually Uses

For instance, the database writes to `/var/lib/database` while the volume is mounted at `/data`. The container has a volume, yet the database writes into the **container writable layer**, losing data when the container is recreated.

Therefore cross-check **three sources**: (1) app/image path config, (2) `services.<service>.volumes.target`, and (3) `docker inspect .Mounts.Destination`. A mount “existing” does not guarantee it protects the real data directory.

## 6. Safe Lab: Nginx Reading Static Data from a Named Volume

The lab uses static data so `tar` backup steps run with **no active writer**, avoiding simulating a live writing database with an inconsistent filesystem copy.

### 6.1. Project Layout

~~~text
compose-volume-recovery-lab/
├── compose.yaml
├── compose.bind.yaml
├── compose.use-old-volume.yaml
├── .env.alpha
├── .env.beta
├── .gitignore
├── site-empty/
└── backups/
~~~

Run in Bash/Linux/macOS/WSL on an authorized Docker Engine/Desktop:

~~~bash
mkdir -p compose-volume-recovery-lab
cd compose-volume-recovery-lab
mkdir -p site-empty backups
~~~

Only create the lab where no real data resides. Never run `docker volume prune`, `down -v`, `rm -rf`, or sync files from production into this project.

`.gitignore` for the lab:

~~~gitignore
backups/
site-empty/
.env.local
secrets/
~~~

`.env.alpha` and `.env.beta` contain only demo ports, no secrets. In real projects, use a secret manager and proper Git ignore policies; **`.gitignore` does not prevent leaking previously committed files**, nor does it replace backup encryption and access controls.

### 6.2. `compose.yaml`

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT}:80"
    volumes:
      - type: volume
        source: app_data
        target: /usr/share/nginx/html
        read_only: true
        volume:
          nocopy: true
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/index.html || exit 1"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  seed:
    image: alpine:3.20
    profiles: ["tools"]
    network_mode: none
    volumes:
      - app_data:/data
    command:
      - sh
      - -ec
      - |
        # Do not overwrite an existing record.
        if [ -e /data/record.txt ]; then
          echo "STOP: existing record must not be overwritten" >&2
          exit 8
        fi
        printf '%s\n' \
          'record_id=DEMO-0042' \
          'owner=labalpha' \
          'record_version=1' > /data/record.txt
        printf '%s\n' \
          '<!doctype html>' \
          '<html lang="vi"><body><h1>Recovery lab</h1>' \
          '<p>Record DEMO-0042 from original volume</p>' \
          '</body></html>' > /data/index.html
        cd /data
        sha256sum record.txt > record.sha256
        echo "SEED: wrote demo files into app_data"

  verify:
    image: alpine:3.20
    profiles: ["tools"]
    network_mode: none
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: true
    command:
      - sh
      - -ec
      - |
        cd /data
        test -s record.txt
        test -s index.html
        sha256sum -c record.sha256
        grep -q '^owner=labalpha$' record.txt
        echo "VERIFY: ORIGINAL_MARKER_OK"

volumes:
  app_data:
~~~

### Why Is It Designed This Way?

- `web` only **reads** from the volume at `/usr/share/nginx/html`, never writing business data.
- `seed` runs **manually** via profile `tools`, outside `up web`. It refuses to write if `record.txt` already exists, reducing the risk of overwriting demo data.
- `verify` mounts the volume read-only and checks the marker and `record.txt` checksum. It creates/writes no new records.
- `volume.nocopy: true` on `web` prevents Docker from copying existing `/usr/share/nginx/html` files from the Nginx image into a **fresh empty named volume**. Without `nocopy`, Docker could copy-up the image's default index page on first mount, creating the false impression that “web still has a page” even though real data is missing.
- No service mounts the Docker socket or real secrets. Profile `tools` is only a service selector; **it is not a security permission**.
- `network_mode: none` on `seed`/`verify` shows they need no networking to manipulate volume files.
- No `depends_on` from `web` to `seed`: the lesson intentionally separates controlled data initialization from auto-init that could mask a missing volume.

### 6.3. Two Env Files for Two Projects

`.env.alpha`:

~~~dotenv
WEB_PORT=8080
~~~

`.env.beta`:

~~~dotenv
WEB_PORT=8081
~~~

Host ports are **not** isolated by project name, so beta uses 8081 to observe both stacks on the same daemon without port conflict.

### 6.4. Consistent Compose Wrapper Functions

In a Bash session from the lab folder:

~~~bash
dca() {
  docker compose -p labalpha \
    --env-file .env.alpha \
    -f compose.yaml "$@"
}

dcb() {
  docker compose -p labbeta \
    --env-file .env.beta \
    -f compose.yaml "$@"
}
~~~

These functions are shortcuts to reduce the chance of passing the wrong `-p`, env file, or Compose file. Redefine them in any new terminal session. If using a remote Docker context, re-verify the **daemon and host paths** before operating.

## 7. Create Original Data and Verify on Project Alpha

### 7.1. Preflight

~~~bash
docker context show
docker compose version

dca config -q
dca config --volumes
~~~

Once the model validates, run `seed` **once** on the demo volume:

~~~bash
dca --profile tools run --rm -T seed
~~~

Because the project name is `labalpha` and the logical volume `app_data` has no fixed `name`/`external`, Docker Compose normally creates:

~~~text
labalpha_app_data
~~~

Verify with real commands:

~~~bash
docker volume ls --filter label=com.docker.compose.project=labalpha
docker volume inspect labalpha_app_data
~~~

If an earlier run created `labalpha_app_data` with `record.txt`, `seed` stops rather than overwriting. **Never delete a volume just to re-seed without knowing what data resides inside it.**

### 7.2. Start `web` and Run `verify`

~~~bash
dca up -d web
dca ps -a

curl -i http://127.0.0.1:8080/index.html

dca --profile tools run --rm -T verify
~~~

Expected:

- `/index.html` returns HTML containing `Record DEMO-0042 from original volume`.
- `verify` prints `record.txt: OK` from `sha256sum -c` and `VERIFY: ORIGINAL_MARKER_OK`.
- `web` shows healthcheck `healthy` once the HTTP endpoint passes.
- `seed`/`verify` are one-shot containers using `--rm`, so they need not stay in `ps -a` after finishing.

If `verify` fails, do not proceed to switching projects. Inspect `dca config`, `docker volume inspect`, mounts, logs, and file permissions; **never edit the marker to force a match**, since the goal is proving the original data exists.

### 7.3. Capture Actual Mounts of Alpha Web

~~~bash
web_alpha="$(dca ps -q web)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination "rw=" .RW}}{{end}}' \
  "$web_alpha"
~~~

Expect a line `volume labalpha_app_data ... /usr/share/nginx/html rw=false` (formatting/source path varies by Docker Engine). This proves Nginx **is mounting alpha's volume**, not just “some html folder.”

## 8. Back Up Alpha Volume After the Writer Has Exited

The lab has a one-shot `seed` writer that has exited, and Nginx is read-only. Thus we can archive the named volume in a stable state. **Never apply this hot-`tar` pattern by default to an actively writing PostgreSQL, MariaDB, or Redis.**

### 8.1. Check the Source and Output Directory

~~~bash
docker volume inspect labalpha_app_data
mkdir -p backups
~~~

**Important:** Mounting a named volume via Docker can **create a brand-new volume if the name does not exist**. Therefore verify `docker volume inspect labalpha_app_data` succeeds **before** mounting to back up; if inspect reports not found, **stop** rather than backing up a newly created empty volume.

### 8.2. Create `tar` and Checksum from a Temporary Container

On local Bash/WSL where the Docker daemon can access the current host directory:

~~~bash
docker run --rm --network none \
  --mount type=volume,source=labalpha_app_data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.20 sh -ec '
    cd /source
    tar -cf /backup/app-data-alpha.tar .
    cd /backup
    sha256sum app-data-alpha.tar > app-data-alpha.tar.sha256
  '
~~~

Explanation:

- The source named volume is mounted **read-only** at `/source`.
- The host backup directory is bind-mounted read-write at `/backup` so the container can write the archive and checksum.
- The helper container needs no network (`--network none`), never mounts the Docker socket, and removes itself upon completion.
- `tar -cf` copies **currently present files** in the volume; it does not “take a consistent snapshot” if a database is writing.
- `sha256sum` on the archive helps detect storage/transit tampering or corruption, **not** full application or transactional consistency.
- `$(pwd)/backups` must exist on the **daemon host** per the bind mount mechanism; with a remote Docker context or different OS, never assume a laptop folder is the remote daemon's bind source.

### 8.3. Verify the Archive Before Treating It as a Valid Backup

~~~bash
(
  cd backups
  sha256sum -c app-data-alpha.tar.sha256
  tar -tf app-data-alpha.tar
)
~~~

Expected output includes:

~~~text
./
./record.txt
./record.sha256
./index.html
~~~

If the hash or archive listing fails, **do not** consider the backup successful. In environments with potentially sensitive data, list only needed filenames and restrict backup file permissions; never print data contents arbitrarily.

### 8.4. What `tar` Backup Still Does Not Solve

- Does not guarantee consistency if a database is actively writing.
- Does not save image digests, Compose configs, encryption keys, or data in external services.
- Does not guarantee the archive remains readable months later or that a restore can serve the app.
- If the file sits on the **same disk/host** as the original volume, losing the disk/host loses both backup and data.
- Does not define retention, access controls, auditing, RPO/RTO, or disaster recovery drills.

Beyond the lab, critical backups must move to protected independent storage with checksums, access controls, encryption, and retention per organizational policy.

## 9. Incident One: Changing Project Name and Thinking Data Was Lost

### 9.1. Run the Same Model Under Project Beta

Suppose someone changes the deployment command from `-p labalpha` to `-p labbeta` while keeping `compose.yaml` unchanged.

~~~bash
dcb config -q
dcb up -d web
dcb ps -a

curl -i http://127.0.0.1:8081/index.html
~~~

**What you can observe:**

- Container `web` in project beta may still be `running` because the Nginx process started.
- Healthcheck `/index.html` may report `unhealthy` because the volume has no files yet.
- `curl` may receive HTTP 403/404 instead of the page with `DEMO-0042`.
- Project beta got a **new** named volume `labbeta_app_data`, not alpha's volume holding the data.
- **Alpha's volume was not deleted by changing `-p`.** Beta Nginx is simply reading elsewhere.

Because the lab sets `volume.nocopy: true`, Docker will not copy the Nginx image's default index page into a new empty volume, making the symptom obvious. With other images/containers, auto-init or volume copy-up could make the app return HTTP 200 even while real data lives elsewhere; thus HTTP 200 is insufficient proof of data recovery.

### 9.2. Compare Alpha and Beta Volumes

~~~bash
docker volume inspect labalpha_app_data
docker volume inspect labbeta_app_data

docker volume ls --filter label=com.docker.compose.project=labalpha
docker volume ls --filter label=com.docker.compose.project=labbeta
~~~

Inspect names, labels, creation times, and mountpoints of both volumes. You do not need to read `Mountpoint` directly on the host: on Docker Desktop or remote daemons, data may sit inside a VM or another storage backend; Docker daemon permissions and volume drivers control access.

Capture beta `web` container mounts:

~~~bash
web_beta="$(dcb ps -q web)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination}}{{end}}' \
  "$web_beta"
~~~

Expect it to point to `labbeta_app_data`, whereas alpha web pointed to `labalpha_app_data`.

### 9.3. Confirm Original Data Is Intact — Read-Only

~~~bash
docker volume inspect labalpha_app_data

docker run --rm --network none \
  --mount type=volume,source=labalpha_app_data,target=/data,readonly \
  alpine:3.20 sh -ec '
    cd /data
    test -s record.txt
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    echo "ORIGINAL_VOLUME_PRESENT"
  '
~~~

The first command **must succeed** before the `docker run` command. If the volume name does not exist, stop and check backups/snapshots; never let a mistyped mount silently create an empty volume under the name being investigated.

**Sound conclusion:** If records and checksums in alpha are intact while beta lacks them, this is a **project name / volume mapping mismatch**, not physical data loss. Do not overwrite alpha or blindly delete beta.

### 9.4. Preferred Remedy: Return to the Original Project Name

In a deployment mishap, the simplest fix may be running operations with the **exact old project name** after checking host/context and runtime changes:

~~~bash
dca ps -a
dca --profile tools run --rm -T verify
curl -i http://127.0.0.1:8080/index.html
~~~

If alpha services were stopped by a separate action (which does not happen in the default lab), an administrator can reuse `-p labalpha` with a **reviewed Compose model** to start the stack on alpha's volume. That is an operational change requiring schema/app version and write-permission checks; never blindly start or migrate production data simply because the old volume was found.

## 10. Mapping an Old Volume into a New Project via `external: true`

Sometimes a team **wants to keep the new project name** yet access a volume from an earlier project. Compose supports explicit name mapping. Here we only allow **Nginx read-only access**—never share a data directory between two database writers.

### 10.1. `compose.use-old-volume.yaml`

~~~yaml
volumes:
  app_data:
    external: true
    name: labalpha_app_data
~~~

Key points:

- `app_data` remains the logical key mounted by `web`.
- `external: true` tells Compose the resource already exists outside beta's lifecycle; Compose will not create it.
- `name: labalpha_app_data` points explicitly to the **old physical volume name**, bypassing the `labbeta_` prefix.
- Before using this, inspect and verify it is the exact volume holding the data to recover.

### 10.2. Verify the Merged Model Before Replacing Containers

~~~bash
docker volume inspect labalpha_app_data

dcb -f compose.use-old-volume.yaml config -q
dcb -f compose.use-old-volume.yaml config
~~~

Confirm in the effective config output that `app_data` is `external` with `name: labalpha_app_data`. In real systems, `config` output can expose interpolated environment variables; review internally and avoid dumping raw config to public logs.

### 10.3. Start Beta Nginx Reading Alpha's Volume

~~~bash
dcb -f compose.use-old-volume.yaml up -d --no-deps web

curl -i http://127.0.0.1:8081/index.html

web_beta_reconnected="$(
  dcb -f compose.use-old-volume.yaml ps -q web
)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination "rw=" .RW}}{{end}}' \
  "$web_beta_reconnected"
~~~

Expect beta's page to display `DEMO-0042` and its mount to show `labalpha_app_data` with `rw=false`. **The data reappeared by fixing the mapping**, not via `restore` or re-running `seed`.

### Mandatory Warnings

1. **Never use this pattern to let two DB processes write to one volume.** Most DB engines cannot safely have two instances writing concurrently to the same data directory; doing so risks severe corruption even across separate networks or projects.
2. In the lab, alpha and beta Nginx only mount **read-only**. In real systems, stop/quiesce writers before switching to an old volume, and check schemas, ownership, backups, and planned downtime.
3. With `external: true`, management/deletion/backup ownership of the volume does not automatically belong to beta. Do not assume `down -v` on beta manages alpha's volume.
4. This override file is for **lab investigation only**; for long-term deployments, establish clear ownership and an approved data handover. Never use it as a “shared database volume across environments” hack.
5. If unsure whether alpha's data matches the beta app version, **back up and restore into a new volume** instead of pointing the new app directly at old live data.

### 10.4. Clean Up Project Beta While Keeping Alpha's Volume Intact

When finished with the mapping drill:

~~~bash
dcb -f compose.use-old-volume.yaml down
~~~

**Do not add `-v`.** Alpha's volume is not meant to be deleted, and the lab keeps both the backup and data for the remaining exercises. Moving on to the bind-mount scenario, you can keep using the already-seeded alpha project.

## 11. Incident Two: Wrong Bind Mount Path Shadowing the Original Volume

A common mishap after editing Compose YAML:

- Initially, the app mounts a named volume holding data at `/usr/share/nginx/html`.
- A developer adds a bind mount of an empty host folder **at the same target**.
- Processes inside the container see the empty host folder instead of the volume contents.
- Operators assume the named volume was wiped; in reality, the old data **was not deleted**—it is simply **not mounted at the target being read**.

### 11.1. Intentionally Create an Empty Host Directory

~~~bash
mkdir -p site-empty
~~~

In this lab, `site-empty` is empty by design. In production, an auto-created wrong path can look identical, though you must never assume every empty directory was created by Docker.

### 11.2. `compose.bind.yaml` — Override `web`'s Mount

~~~yaml
services:
  web:
    volumes:
      - type: bind
        source: ./site-empty
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
~~~

Both files specify **the same target** `/usr/share/nginx/html`. Under Compose merge rules for service volumes, target path is a key factor determining which mount replaces or merges. **Always inspect the effective model**; never simply assume every YAML list is replaced wholesale.

Note `create_host_path: false`:

- Catches an error if `./site-empty` does not exist on the daemon host per supported Compose semantics.
- Yet **does not** error if `site-empty` exists and happens to be empty—exactly the scenario simulated here.
- Does not create a snapshot/backup before mounting, nor check ownership or contents.
- On a remote Docker context, the bind path must exist where the daemon actually manages the filesystem; client-side path resolution does not prove it exists on the remote host.

### 11.3. Inspect Configuration Before Running

~~~bash
dca -f compose.bind.yaml config -q
dca -f compose.bind.yaml config
~~~

Confirm in the output that final `web.volumes` uses **type `bind`**, source `site-empty`, and target `/usr/share/nginx/html`. If the model contains conflicting mounts for the same target or differs from expectations, **stop at `config`** and do not run `up`.

### 11.4. Apply the Wrong Bind Mount in Project Alpha

~~~bash
dca -f compose.bind.yaml up -d --no-deps web

curl -i http://127.0.0.1:8080/index.html

web_alpha_bind="$(
  dca -f compose.bind.yaml ps -q web
)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination}}{{end}}' \
  "$web_alpha_bind"
~~~

Expected:

- HTTP returns `404` or `403` because Nginx no longer sees `index.html` in the target.
- `Mounts` for `web` shows `Type=bind` and `Source` pointing to `site-empty`, no longer to alpha's named volume at that target.
- `docker volume inspect labalpha_app_data` still shows alpha's volume intact.
- `web` may be `running` yet `unhealthy` because the `/index.html` healthcheck fails.

**Never run `seed`** to write new files into the wrong folder or a different volume. Doing so muddies the incident without recovering the original data source.

### 11.5. Verify Original Data in the Unmounted Volume

~~~bash
docker volume inspect labalpha_app_data

docker run --rm --network none \
  --mount type=volume,source=labalpha_app_data,target=/data,readonly \
  alpine:3.20 sh -ec '
    cd /data
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    echo "DATA_STILL_IN_NAMED_VOLUME"
  '
~~~

If this passes, the data **did not disappear**. Someone changed the path mounted into the process.

### 11.6. Restore the Correct Mount Without Deleting Data

Drop the bind override from the invocation and return to base:

~~~bash
dca config -q
dca up -d --no-deps web

curl -i http://127.0.0.1:8080/index.html

dca --profile tools run --rm -T verify
~~~

Compose recreates `web` to apply the mount configuration. Because `app_data` is still alpha's original volume, Nginx once again sees `index.html` and `verify` passes.

**Lesson takeaway:** Recreating a container to fix a mount **does not delete the volume**. Conversely, a wrong bind mount does not automatically wipe the old volume; it makes the container read/write **somewhere else**. However, if the app already wrote new data to the wrong path, evaluate differences on both sides before switching so new changes are not lost.

## 12. Variations of Wrong Mounts Beyond the Lab

### 12.1. Wrong Database Target Path

Suppose a real DB engine expects `/var/lib/postgresql/data` or an image-specific path, yet the volume mounts at `/data`. The database writes into the container writable layer. On recreate, that data can vanish even though named volume `db_data` exists and is completely empty.

**How to investigate:** read the image documentation, check effective `volumes.target`, `docker inspect .Mounts`, and the actual directory the engine uses. Never rely solely on a volume being named “db_data.”

### 12.2. Wrong Relative Path When Using Multiple `-f` Files

~~~bash
docker compose \
  -f deploy/compose.yaml \
  -f deploy/overrides/dev.yaml \
  config
~~~

Relative paths across multiple Compose files resolve according to base/project directory rules, not necessarily relative to each override file's own folder. If an override specifies `./data` and the author assumes it is relative to `deploy/overrides/`, the actual source may point elsewhere.

**How to prevent:** check `docker compose config` and `docker inspect .Mounts.Source`. When structuring repos, keep paths explicit, set the project directory clearly, and avoid relying on arbitrary working directories.

### 12.3. Remote Docker Daemons and Docker Desktop

When the Docker CLI talks to a remote Engine, bind mount sources belong to the **daemon host's filesystem**, not automatically the laptop. On Docker Desktop, host paths are shared across a VM layer, so paths shown in `docker inspect` may differ from Windows/macOS filesystem paths.

When debugging, ask “which host is the container running on?” before asking “why does `./data` on my laptop have files the container cannot see?”

### 12.4. SELinux, UID/GID, and File Permissions

Sometimes path and mount are right, yet processes cannot read/write:

- Host file ownership or POSIX permissions deny the container's UID/GID.
- SELinux labels/contexts do not allow access (on SELinux-enabled hosts).
- Filesystem mounted read-only while the application needs write access.
- Network filesystems/volume plugins have different ACL or locking semantics.
- Docker Desktop file-sharing permissions are not configured properly.

Never rush to `chmod -R 777`, `--privileged`, or disabling SELinux just to “test.” Identify the process UID/GID, mount mode, file permissions, security labels, policies, and apply the least-privileged fix.

### 12.5. Symlinks and Auto-Created Paths

A bind source can be a symlink, a path created by a deployment tool, or an empty directory auto-created due to a typo in short syntax. Before fixing it, check the **canonical/actual path and ownership** on the daemon host. Never delete a directory that “looks wrong” before verifying whether the application wrote data into it.

### 12.6. Anonymous Volumes Shadowing Bind Sources or Image Data

Some images declare `VOLUME` on their data directory, and Compose mounts can have overlapping targets. Actual precedence and ordering must be read from `docker inspect .Mounts`. When data is missing, check remaining anonymous volumes instead of only `docker volume ls --filter name=<project>`.

## 13. Incident Three: The Volume Was Genuinely Deleted

Unlike the previous two scenarios, once Docker actually deletes a volume, Docker Engine **has no universal `docker volume undelete` command**. Recovery depends on backups, storage-backend snapshots, replicas, database logs/PITR, or host/provider forensics.

### 13.1. Common Paths to Real Data Loss

- Running `docker compose down -v` on a project with named volumes that needed preservation.
- Running `docker volume rm <volume>` on the wrong target once no container uses it.
- Running `docker volume prune` with overly broad scope/options, deleting volumes deemed unused; default/`-a` semantics can vary by Docker version.
- Shared-daemon CI cleanup scripts colliding on project or volume names with other workloads.
- Deleting/resetting filesystems or storage pools at the host/provider layer outside Docker.
- Changing project names, creating an empty volume, running seed/migrations, then deleting the **original volume** thinking it was “unused.”
- Changing mount types/targets so data landed in the container writable layer; removing the container makes that data inaccessible via normal volume workflows.

### 13.2. Immediate Response: Never Recreate a Volume with the Old Name and Call It Recovery

Creating a new volume with **the same name** creates a brand-new, empty resource unless a storage backend recovery mechanism was explicitly executed. For example:

~~~bash
docker volume create labalpha_app_data
~~~

This is a **create-volume command**, not a command to restore old records. **Never run this while investigating a volume whose deletion is not yet verified**: it masks the prior state and can cause backup/restore scripts to target the wrong resource.

If `docker volume inspect labalpha_app_data` returns not found:

1. Verify the right Docker context/daemon and project name.
2. Search with `docker volume ls`, labels, custom/external names, and the underlying host/provider.
3. Preserve deployment events/audits/logs, cleanup scripts, and the timestamp when data vanished.
4. Stop creating or writing new volumes on the same storage if disk-level forensics might be needed.
5. Inventory **independent backups, snapshots, replicas, or PITR** and verify readability.
6. Choose a **new, isolated restore target** to verify before routing traffic back.

### 13.3. Potential Recovery Sources

| Source | Recovery Capability | What to Check |
|---|---|---|
| Pre-incident backup file/tar | Restores backed-up contents if archive is valid. | Timestamp, checksum, consistency, app compatibility. |
| Filesystem/block storage snapshot | Restores filesystem at snapshot timestamp. | Application consistency of snapshot; test-restore onto a different volume/disk. |
| Volume driver/provider backup | May provide driver-level snapshot/restore. | Plugin, provider permissions, docs, retention. |
| DB dump | Restores schema/data at dump timestamp. | Dump completeness, engine version, encoding, users/privileges. |
| PITR via WAL/binlog/AOF per engine | Recovers close to incident time if complete logs and base backup exist. | Gaps, timelines, recovery point, duration, integrity. |
| Replica still holding data | Potential recovery source after checking replication and consistency. | Did it also replicate the delete or corruption? Avoid blind failover. |
| Host/storage forensics | Might salvage partial data depending on filesystem/SSD/driver. | Requires specialists; **never promise data can be salvaged**. |

**Without an appropriate backup, snapshot, replica, or log, data may be unrecoverable.** The honest response is accurately reporting uncertainty and evaluating loss against RPO/RTO—never fabricating “dummy data” and calling it recovery.

### 13.4. Why You Should Not Immediately Run Recovery Tools on the Affected Host

Actions like creating volumes, building images, pruning, large pulls, or copying files write to the storage needing recovery and can overwrite remaining blocks, reducing forensic salvageability. When real production data deletion is suspected without complete backups, isolate writes per incident response guidelines and engage storage/forensics owners. Do not install or run recovery tools that break the evidence chain.

## 14. Restore a Backup into a **New Volume** Instead of Overwriting Original Data

The lab goal is proving the created archive restores **into a separate target**. We do not delete `labalpha_app_data`, stop alpha web, or write to the original volume.

### 14.1. Verify the Backup First

~~~bash
(
  cd backups
  sha256sum -c app-data-alpha.tar.sha256
  tar -tf app-data-alpha.tar
)
~~~

Use only archives created in the lab or from a trusted source. For external archives, check for path traversal, symlinks/hardlinks, and dangerous metadata before extracting; never extract an untrusted `tar` onto sensitive hosts or volumes.

### 14.2. Create an Explicitly Named New Target Volume

In this lab, we pick `restore_lab_data`. **Preflight:** confirm this volume name does not already exist:

~~~bash
docker volume inspect restore_lab_data
~~~

Only if it returns `No such volume` and you verified the daemon, create it:

~~~bash
docker volume create restore_lab_data
docker volume inspect restore_lab_data
~~~

**If `restore_lab_data` already exists:** stop and choose a new name after checking who owns it. `docker volume create` can be idempotent on existing names; never rely on that to assume existing data can be overwritten.

### 14.3. Restore the Archive into the Empty Volume

~~~bash
docker run --rm --network none \
  --mount type=volume,source=restore_lab_data,target=/restore \
  --mount type=bind,source="$(pwd)/backups",target=/backup,readonly \
  alpine:3.20 sh -ec '
    # Refuse restore if target is not empty.
    test -z "$(ls -A /restore)" || {
      echo "STOP: target volume is not empty" >&2
      exit 9
    }
    tar -xf /backup/app-data-alpha.tar -C /restore
    cd /restore
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    echo "RESTORE_VERIFY_OK"
  '
~~~

This command never mounts `labalpha_app_data`; it reads the archive from the host and writes into **`restore_lab_data`**.

**Why check that target is empty?** Extracting over an existing database/application directory mixes two versions. For databases, that is even riskier because metadata/log files can become incompatible. The lesson intentionally aborts on non-empty targets instead of mixing data.

### 14.4. Second Verification via Read-Only Mount

~~~bash
docker volume inspect restore_lab_data

docker run --rm --network none \
  --mount type=volume,source=restore_lab_data,target=/data,readonly \
  alpine:3.20 sh -ec '
    cd /data
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    grep -q "DEMO-0042" index.html
    echo "SECOND_VERIFY_OK"
  '
~~~

`RESTORE_VERIFY_OK` and `SECOND_VERIFY_OK` confirm the **synthetic files and checksum** match inside the new volume. That is a file-level restore drill, **not** proof of transactional database consistency.

### 14.5. Run Nginx Reading the Restored Volume (Optional)

To verify the application can serve the restored volume, create a **test-only** override `compose.restore.yaml`:

~~~yaml
volumes:
  app_data:
    external: true
    name: restore_lab_data
~~~

Use project `labrestore` with a separate env file/port, for example:

~~~dotenv
WEB_PORT=8082
~~~

Assuming this file is saved as `.env.restore`, run:

~~~bash
docker compose -p labrestore \
  --env-file .env.restore \
  -f compose.yaml \
  -f compose.restore.yaml \
  config -q

docker compose -p labrestore \
  --env-file .env.restore \
  -f compose.yaml \
  -f compose.restore.yaml \
  up -d web

curl -i http://127.0.0.1:8082/index.html
~~~

**Warning:** `compose.restore.yaml` maps every service referencing logical `app_data` to the restore volume. In this scenario **run only read-only `web`**, never `seed` or any writer on the restore target. When done with the drill:

~~~bash
docker compose -p labrestore \
  --env-file .env.restore \
  -f compose.yaml \
  -f compose.restore.yaml \
  down
~~~

Do not pass `down -v`; the restore volume is evidence of the restored data and should be managed under its own policy.

## 15. Principles When Recovering a **Truly Lost** Volume

The lab demonstrates technical mechanics, while real incidents also require:

1. **Isolated restore target:** use a new volume or host/storage to avoid overwriting forensic evidence or touching the running project.
2. **Clear backup provenance:** timestamp, backup ID, checksum, encryption key availability, engine version, retention.
3. **Accurate application model:** verified image digest, DB engine/data format, environment, secrets, networks, mount targets, and project name.
4. **Consistency:** for databases, use appropriate backups/dumps/snapshots, inspect checkpoints/WAL/binlogs and engine recovery logs.
5. **Application verification:** read-only business queries, checksums/sample data, schema versions, and connectivity checks independent of HTTP health.
6. **Controlled traffic cutover:** stop old writers, confirm single active writer or valid replication topology, update mounts/connections, verify health and smoke tests.
7. **Fallback plan:** if restore fails checks, preserve source/evidence without overwriting; consider an earlier backup or forward fix.
8. **Audit:** record operator, commands, timestamps, RPO/RTO choices, and potential data loss.
9. **Security:** never use broad Docker daemon privileges/`privileged` just to salvage files; never upload backups containing real data to public tickets.
10. **Postmortem:** trace why the volume was deleted and add guardrails: scheduled backups, scoped CI cleanup, policies restricting `down -v`/prune, project name/context verification.

A `tar` file with a valid hash is a **necessary condition**, not sufficient to prove application recovery succeeded.

## 16. Why the Lab's Hot `tar` Pattern Cannot Apply to Every Database

The lab uses Nginx reading static files after a finished `seed`. That differs completely from a database actively processing transactions, updating indexes, WAL/binlogs, AOF, or multiple coordinated files simultaneously.

### 16.1. Filesystem Captures May Not Be Point-in-Time Consistent

Suppose a database updates three files together:

~~~text
data/
├── table.dat        # data
├── index.dat        # index
└── log.dat          # journal/WAL
~~~

A `tar` command might read `table.dat` before transaction T commits and read `index.dat` after T commits. The archive mixes states from two timestamps. Even if every file is readable and `sha256sum` passes on the archive, the database may refuse to start or have logical corruption.

Therefore distinguish:

| Method | Nature | When Appropriate? |
|---|---|---|
| `tar` on **immutable/quiesced** data | File-level copy over copy duration, not inherently atomic. | Static data, or writers stopped and verified idle. |
| Cold backup with DB properly stopped | Copies files once DB flushed/closed per engine procedure. | During maintenance windows when engine docs allow it. |
| Logical dump | Exports schema/data over DB protocol; transactionally consistent per engine. | Controlled restores/migrations, DB or subset backups; duration/PITR vary by engine. |
| Engine-aware physical backup | Copies files plus matching logs/checkpoints managed by engine tools. | Large DBs needing fast backup/restore with verified version compatibility. |
| Filesystem/storage snapshot | Captures volume/disk via backend mechanism. | Needs app freeze/checkpoint coordination or engine-supported crash-consistency. |
| Base backup + WAL/binlog/PITR | Recovers to a specific timestamp/transaction when logs are continuous. | Systems needing low RPO with explicit operator/engine procedures. |

**An extractable backup does not guarantee a recoverable database.** Verify by booting an isolated restore instance and running data/business checks.

### 16.2. PostgreSQL: Controlled `pg_dump` Pattern

An example **for pattern illustration only—do not run in the Nginx lab since it has no PostgreSQL service**:

~~~bash
# Assumes Compose project has a "db" service running PostgreSQL,
# a principal with SELECT/dump rights, and PGUSER/PGDATABASE
# with valid authentication configured.
docker compose exec -T db \
  sh -ec 'exec pg_dump -U "$PGUSER" -Fc "$PGDATABASE"' \
  > backups/postgres.dump
~~~

Notes:

- `-T` disables pseudo-TTY so the binary/custom dump stream is not altered by TTY processing.
- `-Fc` is PostgreSQL custom format for `pg_restore`; inspect with `pg_restore -l` and **rehearse actual restores** into a fresh DB.
- User, database, and authentication must be provisioned accurately; the snippet only works when a real service provides those variables and tools.
- `pg_dump` follows PostgreSQL's single-database snapshot consistency, yet does not automatically back up global objects/roles, replication config, or external systems.
- Never place passwords in command args or upload stdout from failed auth errors containing credentials; use approved secret/identity mechanisms.
- For PITR, use base backups + WAL archiving and dedicated recovery procedures; `pg_dump` alone does not provide PITR.

**Never** run `pg_dump` to a file without checking exit code, file size, format, and restorability. A large file size is not proof of a valid backup.

### 16.3. MariaDB/MySQL: Logical Dumps and Transactional Consistency

For MariaDB/MySQL, operators typically use `mariadb-dump`/`mysqldump` matching the DB version. `--single-transaction` supports consistent snapshots for **transactional engines such as InnoDB** under proper engine conditions; it does not automatically make non-transactional tables, concurrent DDL, or external dependencies consistent.

Verify:

- Compatible service/engine versions and dump flags.
- Required privileges, and whether views/triggers/routines/events are exported completely.
- Whether every table uses a transactional engine.
- How binary logs/PITR/replication positions are recorded.
- Charset/collation settings, users/grants, and restore ordering.
- Whether app migrations run concurrently during the dump.

Never replace a verified database backup workflow with `docker run alpine tar ... /var/lib/mysql` on a live volume simply because it is shorter.

### 16.4. Redis: RDB/AOF and Named Volumes

This lab does not use Redis, yet real Compose applications may configure Redis with:

- RDB snapshots per Redis configuration.
- AOF with fsync/rewrite policies.
- Replication and provider backup mechanisms.

Depending on durability mode, restore may lose a window of recent changes even when the image and named volume recover. Use proper Redis backup procedures to capture a consistent set of files and test restarting. Randomly copying AOF files while Redis rewrites/writes can produce unstable copies.

### 16.5. SQLite and File-Storing Applications

SQLite uses journals/WAL and a dedicated backup API. Copying an open `database.sqlite` file while omitting WAL/SHM or skipping the backup API/transaction boundaries can lose recent writes or corrupt the copy.

For applications storing upload files, determine whether a “record” spans both files and DB metadata. Backing up an uploads directory without backing up the matching DB state at the same recovery point causes dangling references.

### 16.6. Database Restore Procedures Always Need an Isolated Test Environment

A solid restore drill typically does:

1. Select the backup matching the timestamp/release; verify hashes and encryption keys.
2. Stand up a **fresh, isolated** DB instance with a new volume / separate host.
3. Restore using the engine's tooling.
4. Wait for recovery replay/checkpoints/migrations per engine guidelines.
5. Run integrity checks and read-only application queries.
6. Verify table counts, row counts, key relationships, schema versions, and authorized sample records.
7. Measure restore duration and latest recovered data timestamp against RPO/RTO.
8. Plan application/traffic cutover only once acceptance criteria pass.

Never test restores by **writing directly onto the live production volume** you are trying to protect.

## 17. RPO, RTO, and “Is the Backup Restorable” Are Three Different Questions

### 17.1. RPO — How Much Data Loss Is Acceptable?

**Recovery Point Objective (RPO)** is the maximum time gap of data loss a system can tolerate when recovering from an incident.

Suppose policy specifies a 15-minute RPO. If the latest valid backup is hours old with no WAL/binlog/PITR, the system **fails RPO** even if the technical restore succeeds.

Never calculate RPO from when an archive file finished uploading. Measure **which consistent recovery point the backed-up data reflects** and what subsequent changes can be replayed.

### 17.2. RTO — How Fast Must the Service Recover?

**Recovery Time Objective (RTO)** is the target maximum duration to restore the service after an incident. It includes:

- Detection and responder mobilization time.
- Verifying backups and provisioning new storage/instances.
- Decompressing, restoring, replaying logs, and running migrations.
- Health checks and business reconciliation.
- Traffic cutover, verification, and communications.

A tiny archive restores quickly; large databases with WAL and many dependent services take much longer. **Never treat `docker compose up -d` returning 0 as the end of RTO** before the application passes business acceptance.

### 17.3. RPO/RTO Drive Backup Policy

| Requirement Level | Architecture Typically Needed |
|---|---|
| Acceptable to lose all demo data | No long-term backup needed; clearly mark disposable. |
| Acceptable to lose up to a day | Periodic backups and matching restore drills. |
| Needs low RPO | Frequent backups, continuous logs/replication/PITR per engine. |
| Needs low RTO | Tested restore automation, standby/replicas, pre-sized capacity and runbooks. |
| Must survive host/disk failure | Off-host / cross-zone backups, controlled copies and retention. |
| Must prove compliance | Scheduled restore tests, audits, encryption, access reviews, failure reporting. |

No `volumes:` block in Compose satisfies all these requirements by itself. Named volumes solve **storage attachment lifecycles**, not a complete recovery strategy.

## 18. Backup Policy and Restore Drills

### 18.1. Backups by Data Lifecycle

For multi-container applications with DBs, upload objects, and configuration, inventory clearly:

| Component | Needs Backup? | Typically Appropriate Approach |
|---|---|---|
| Transactional database | Yes if business data must be kept | Engine-aware backup/dump + logs/PITR if required. |
| Uploaded files/attachments | Yes | Coordinated storage snapshot/copy preserving metadata. |
| Reconstructible cache named volume | Depends on requirements | Can skip if cache miss/rebuild is acceptable. |
| Logs/audit | Depends on retention/compliance | Centralized logging, controlled archiving. |
| Compose YAML, Dockerfiles, migrations | Yes via VCS/release artifacts | Git revision + approvals/signatures. |
| Runtime secrets / encryption keys | Needs dedicated management strategy | Secret manager/escrow/rotation; never pack plaintext into arbitrary tars. |
| Registry images | Must preserve rollback/pull artifacts | Registry retention, immutable digests, provenance. |
| Docker daemon configuration | Depends on infrastructure | Infrastructure-as-code, host config backups. |

A container volume backup is just **one piece** of a recovery plan. Without decryption keys or matching runtime secrets, even a fully restored database cannot serve the application.

### 18.2. Keep at Least One Host-Independent Copy

Saving `backups/app-data-alpha.tar` on the same disk is fine for a lab, but gives zero protection against host loss. In production, store managed copies in independent storage (following 3-2-1 or an equivalent policy) with encryption, access controls, retention, and restore testing.

Never upload database dumps containing personal data to public CI artifacts, chat channels, or issue trackers. Scope access by role and audit it.

### 18.3. Checksums Differ from Application Integrity

- `sha256sum -c`: proves the archive/file matches a stored hash, **not** that its origin is trusted or DB transactions are consistent.
- Archive listing: proves the archive contains entries, **not** that the app reads the schema correctly.
- Successful restore: proves tooling extracted/loaded up to a point, **not** that user-facing behavior passes.
- Application queries: prove partial business invariants, **not** that every single DB record is valid.

A sound recovery plan layers **multiple verification levels**, recording outcomes and timestamps.

### 18.4. Periodic Restore Tests

To avoid ending up with “nightly backups nobody has ever tried restoring,” run drills:

1. Pick a scheduled backup—not only the very latest one.
2. Restore on a **separate** host/volume, never touching production's active data directory.
3. Verify engine startup, schemas, sample records, constraints, and service readiness.
4. Time how long it takes until users can execute target functions.
5. Record whether RPO/RTO targets were met and any errors encountered.
6. Clean up the test environment per ownership and retention; never delete source backups.
7. Log action items, refine pipelines, and repeat.

## 19. The “Changed Project Name” Pipeline Scenario and Prevention

### 19.1. Common Unintended Changes

Suppose last week you deployed from directory `myapp`, so the default project was `myapp`. This week CI renamed the working directory to `myapp-release`, or an operator passed `-p myapp-prod-new`. Without a pinned project name, the default volume name shifts.

Other variants:

- Top-level `name:` newly added to the Compose file.
- `COMPOSE_PROJECT_NAME` exported in the shell or CI environment.
- Invocation changed `-f` files or `--project-directory`.
- A CI job uses a build-ID project name while mistakenly expecting stateful data to persist across runs.
- Docker context pointed to a new daemon lacking the old host's volumes.

Do not see an empty `myapp-release_db_data` resource and assume `myapp_db_data` vanished. Check both old projects and daemons.

### 19.2. Pin the Project Name in Runbooks

~~~bash
docker compose \
  -p myapp-prod \
  --env-file .env.production \
  -f compose.yaml \
  config -q
~~~

This is a syntax example; real environments need approved env files and project names. Use **the exact same `-p`, `-f`, env source, and Docker context** across preflight, `up`, `ps`, `logs`, backups, and rollbacks.

Do not embed commit SHAs or timestamps into the project name of a stateful database that relies on a fixed named volume. Project-per-job works great for **disposable CI**, yet creates a brand-new volume per deploy if misapplied to production.

### 19.3. Is Hardcoding Volume `name:` Always the Answer?

Configuration like:

~~~yaml
volumes:
  db_data:
    name: myapp-prod-db-data
~~~

removes reliance on the project prefix. However, it also enables **multiple Compose projects** on the same daemon to point at the same storage.

For production, define who owns the volume, whether sharing is allowed, which containers get RW access, which backup/cleanup jobs touch it, and when `external: true` is appropriate. Never hardcode names just to “look consistent” while neglecting data governance.

### 19.4. Moving to a New Project: Migrate, Do Not Just Rename `-p`

When intentionally changing project name, plan carefully:

1. Inventory volumes/data and schema versions of the old project.
2. Take a consistent backup/dump/snapshot at a recovery point.
3. Prepare the new project with proper networks, secrets, images, and permissions.
4. Restore or reattach the volume under single-writer rules; never share a DB data directory concurrently.
5. Cut over traffic once smoke and data verification pass.
6. Keep a rollback window; do not delete the old volume too early.
7. Update the new name in deploy automation, backup jobs, monitoring, and runbooks.
8. Retire old resources only with approval and verified backups.

For a read-only static site like this lab, reattaching via an external volume is a reasonable test. For real databases, **verified copy/snapshot/restore** provides far cleaner operational boundaries than mounting the old live volume across two apps.

## 20. Automated Pre-Write Checks

You can add a **read-only preflight** to catch wrong mounts before an app starts writing. The pattern below fits **lab alpha**, which already has markers and a real volume.

### 20.1. Verify the Source Volume Exists

~~~bash
docker context show
docker volume inspect labalpha_app_data
~~~

If inspect fails, **do not run `seed` or recreate the volume**. Investigate wrong context/project or resource loss.

### 20.2. Verify the Container Mounts the Right Type and Target

Assuming alpha `web` is running:

~~~bash
web_id="$(dca ps -q web)"

if [ -z "$web_id" ]; then
  echo "STOP: web alpha is not running" >&2
else
  docker inspect --format \
    '{{range .Mounts}}{{if eq .Destination "/usr/share/nginx/html"}}{{printf "%s:%s:%t" .Type .Name .RW}}{{end}}{{end}}' \
    "$web_id"
fi
~~~

Expected:

~~~text
volume:labalpha_app_data:false
~~~

If output shows `bind::false` or a different volume name, do not write data inside the container before verifying the real source.

### 20.3. Read-Only Marker and Checksum Check

~~~bash
dca --profile tools run --rm -T verify
~~~

**Precondition:** you already confirmed alpha's volume exists. Running `verify` when the volume is missing can cause Docker to create a new empty volume per the model; therefore the `inspect → verify` order matters.

### 20.4. Verify Backups Beyond File Existence

~~~bash
(
  cd backups
  test -s app-data-alpha.tar
  test -s app-data-alpha.tar.sha256
  sha256sum -c app-data-alpha.tar.sha256
)
~~~

Then schedule periodic **restore drills** confirming the file restores to a fresh volume and the app reads it cleanly.

## 21. Production Incident Runbook: From Symptom to Recovery Decision

### Phase A — Mark the Timestamp and Preserve Evidence

Record:

- When was it first noticed? Since what timestamp is data missing per the application?
- Which project/daemon/host/context is active, and who recently deployed or ran cleanup?
- Did image releases, config revisions, or schema migrations change recently?
- Did any seed, init, prune, `down -v`, external volume change, or automation job run?
- Estimated data loss, user impact, and severity.
- Approved RPO/RTO for this service.

If safe to do so, place writers into maintenance/quiesce mode per the runbook. Never delete containers/volumes just to “clean things up.”

### Phase B — Capture Model and Mount Metadata

Run read-only commands in the verified context:

~~~bash
docker context show
docker compose -p <project> -f compose.yaml ps -a
docker compose -p <project> -f compose.yaml config --volumes
docker volume ls
docker volume inspect <volume-expected>
~~~

`<project>`/`<volume-expected>` are **templates**—substitute verified values; do not paste angle brackets into the shell and never create volumes from guessed names. In real environments using `--env-file` or multiple `-f` flags, pass the **exact deployment invocation**, not a simplified `-f compose.yaml`.

Next inspect `.Mounts` of the target container, logs, and data-path configs. Never post full `docker inspect` output or secret files to public channels.

### Phase C — Classify Accurately

| Inspection Finding | Action Branch |
|---|---|
| Old volume intact; new container uses different project | Restore the exact `-p` or perform a controlled migration / external mapping. |
| Old volume intact; container mounts wrong bind source | Fix mount source/target and recreate required services; check data on both sides. |
| Volume/mount correct yet DB queries return empty | Investigate schemas, DB names, init/migrations, privileges, and data corruption. |
| Old volume absent on inspected daemon | Check other daemons/contexts first; if truly deleted, use backup/snapshot/PITR. |
| Backup fails checksum or restore | Never apply to production; locate another valid backup/snapshot. |
| Restore passes filesystem checks yet app fails | Check engine compatibility, permissions, schemas, secrets, and app-level verification. |

### Phase D — Isolated Trial Recovery

Choose a recovery point, restore onto a separate volume/host, run integrity checks and read-only app smoke checks. For DBs, follow engine-aware procedures. Never take shortcuts by copying raw files into a live database directory without explicit engine guidance.

### Phase E — Traffic Cutover Decision

An accountable owner confirms:

- Recovery point and potential data loss are acceptable.
- New instance has proper data state and schemas.
- Two writers are not opening the same DB data directory in an invalid topology.
- Secrets, identities, and access controls match the environment.
- Original backups and incident evidence remain preserved.
- Rollback/fallback plans and post-restore observers are assigned.

### Phase F — Postmortem

Root cause must not stop at “someone ran `down`.” Explain **why permissions, guardrails, or scripts allowed an action impacting critical data**, then fix:

- Docker daemon / CI runner permissions.
- Separating stateful named volumes from disposable cleanup.
- Pinning project names and Docker contexts.
- Checking mount sources/targets before startup.
- Off-host backups and restore drills.
- Alerting when volume identities or DB markers change unexpectedly.
- Auditing resource-deletion scripts and verifying ownership scope.

## 22. Mistakes That Worsen Incidents

### Mistake A — Using `down -v` to “Reset and Retry”

If the app is accidentally reading an empty volume, running `down -v` can wipe the active project's volume, destroying newly written data or adding confusion. Against another project, it can destroy real data if scope is misidentified.

**Instead:** verify context, project, and mounts; clean up only **disposable** resources against an approved list.

### Mistake B — Creating a Volume with the Old Name and Calling It a Restore

`docker volume create old_name` merely creates a new empty volume if the name is absent. It recovers zero deleted bytes, restores zero transaction logs, and changes nothing about RPO.

**Instead:** restore a verified backup/snapshot, preferably into a new target.

### Mistake C — Running Auto-Seed/Migrations Immediately on Seeing Empty Data

If the container is reading the wrong volume/project, a fresh seed creates a “valid-looking database with no real data,” masking the symptom. New writes may then require manual merging back into the original data.

**Instead:** halt writers/seeds, locate the original volume, and compare data sources before inserting records.

### Mistake D — Pointing Two Database Writers at One External Volume

Two DB servers writing concurrently to one standard data directory risk severe corruption. Differing project names do not make it safe.

**Instead:** migrate/back up/restore and cut over to a single writer, or use engine-supported replication/clustering.

### Mistake E — Trusting HTTP 200 / Healthchecks as Proof of Data Intactness

An app can return health 200 by checking only its process. It might even auto-create empty schemas/data and keep passing healthchecks.

**Instead:** verify read-only business invariants, markers, schema versions, and valid counts.

### Mistake F — Tarring a Live Writing DB Without Testing Restore

An archive with a passing checksum can still hold inconsistent DB files copied across different timestamps.

**Instead:** use engine-aware backups or documented quiesced/cold backups, and drill restores.

### Mistake G — Keeping Backups Only on the Same Disk

When the disk/host fails, both primary data and backups are lost together.

**Instead:** independent storage, encryption, retention, access controls, and restore verification.

### Mistake H — Treating a Bind Path as a Named Volume

`./data:/data` does not appear as a named volume in `docker volume ls`; `docker volume inspect data` is not how you inspect it.

**Instead:** inspect `docker inspect .Mounts.Source`, daemon host path, and permissions.

### Mistake I — Using CI Project Names for Production Databases

A CI run using a build-ID project name fits disposable data. Applied to stateful production, every deploy can spin up a fresh named volume and look like data vanished.

**Instead:** pinned/managed project names and approved migration paths.

### Mistake J — Deleting the Source Backup After a Test Restore Passes

One passing restore check does not guarantee zero logic bugs in other transactions or eliminate post-cutover rollback needs.

**Instead:** keep multiple recovery points per retention and follow change/incident policies before deletion.

## 23. Quick Troubleshooting Table

| Symptom | Likely Cause | Check Before Writing/Deleting |
|---|---|---|
| `docker compose up` creates an “empty” DB right after changing `-p` | New named volume under new project. | `-p`, `COMPOSE_PROJECT_NAME`, `docker volume ls`, labels. |
| `old_project_db_data` exists yet app sees no records | App mounts another volume or queries another schema. | `docker inspect .Mounts`, DB config, read-only query. |
| `docker volume inspect app_data` says not found | Logical name vs. physical name. | Effective model and `<project>_app_data`. |
| `docker volume inspect old_volume` says not found | Wrong context or volume truly deleted. | `docker context show`, driver/provider inventory, backups. |
| Web HTTP 403 after changing project | Beta volume empty; `nocopy` blocked default index copy. | Beta/alpha volumes, mount target, marker file. |
| Web HTTP 200 yet business data missing | Default image content or auto-init created blank page/schema. | App-level marker, actual volume identity. |
| Bind mount source is a new empty folder | Typo/relative path and auto-create. | Effective config, `.Mounts.Source`, host path. |
| `create_host_path: false` still missed wrong source | Wrong directory already existed. | Verify canonical path and expected files. |
| Files exist on laptop yet missing in container | Remote daemon / Docker Desktop path difference. | Docker context, daemon host mounts/file sharing. |
| Mounted volume right yet DB has no data | DB uses a different target path or schema. | Database config/path, inspect mounts, image docs. |
| Permission denied reading volume | UID/GID, ACL, SELinux, or read-only mount. | Process identity, file labels/permissions, logs. |
| `down` ran yet volume remains | Named volumes preserved by default. | `docker volume ls` and `inspect`. |
| `down -v` lost named volume | Command removes project-scoped volumes. | Backups/snapshots/PITR; never fabricate data. |
| `docker volume prune` ran | Can delete unused volumes per options/version. | Audits/logs/volume inventory, backups; stop further pruning. |
| Archive hash passes yet DB fails to start | Inconsistent hot raw backup or version mismatch. | Engine-aware restore logs, backup metadata, compatibility. |
| Restore says target non-empty | Target volume already existed or had files copied in. | Choose a new target; **never** overwrite-extract. |
| Restore succeeds yet web sees no files | Nginx mounts a different volume or wrong target. | Effective Compose model and container mounts. |
| Cannot open tar from remote Docker daemon | Backup bind path absent on daemon host. | Storage location, controlled remote upload/download workflow. |
| CI re-seeds after every deploy | Seed runs in startup path with new volume. | Compose profiles, one-shot init, project identity. |
| Two DBs share external volume causing file corruption | Multi-writer unsupported. | Stop writes cleanly, engine recovery/backup; never run concurrently again. |
| Cannot find old backups | Unmanaged retention/paths/identities. | Backup catalog, off-host store, audits. |
| RPO missed despite passing restore | Backup too old or missing WAL/binlogs. | Recovery point metadata and PITR availability. |
| RTO missed despite `up -d` exiting 0 | Data restore/validation/traffic cutover took longer than planned. | Timestamp when app is accepted and users regain access. |

## 24. Practical Exercises

### Exercise A — Distinguish Real Loss from Looking at the Wrong Volume

With lab alpha seeded, start beta and compare `curl`/`volume inspect` outputs. Prove the original data still lives in `labalpha_app_data`.

**Completion criteria:** state both distinct volume names and explain why changing `-p` never deletes old records.

### Exercise B — Recover Using the Exact Project Name

Suppose a deploy script changed the project name from `labalpha` to `labbeta`. Propose how to verify context and run **read-only** checks on the old project before touching the database.

**Completion criteria:** never run `docker volume create` to fabricate a volume from a guessed name.

### Exercise C — Read-Only External Mapping

Use `compose.use-old-volume.yaml` so beta web reads `labalpha_app_data`, confirming `rw=false` in mounts.

**Completion criteria:** understand this is mapping recovery for static data, **not** a pattern for two DB writers sharing a volume.

### Exercise D — A Bind Mount Shadowing Data

Use `compose.bind.yaml`, inspect `docker inspect .Mounts`, then recover using base. Compare markers before and after.

**Completion criteria:** explain why alpha's data stayed intact even while web returned 403/404.

### Exercise E — Error When Path Already Exists

Add `create_host_path: false`, yet the source is a real empty host directory. Why does Compose still start while the application sees no files?

**Completion criteria:** distinguish auto-create protection from validating expected path contents.

### Exercise F — Relative Paths Across Two `-f` Files

An override in another directory declares `./uploads:/data`. Inspect `docker compose config` and container mounts to determine which folder the source resolves to.

**Completion criteria:** never deduce source paths solely from the override file's location without reading the effective model.

### Exercise G — Create and Verify Backup

Back up `labalpha_app_data` via read-only mount, `tar`, and SHA-256; inspect archive listing.

**Completion criteria:** valid archive, passing hash, and explain why this is only valid once writers stop.

### Exercise H — Restore to a New Volume

Use `restore_lab_data` with the empty-target guard, verify SHA-256 and marker read-only. Never delete alpha's volume.

**Completion criteria:** `RESTORE_VERIFY_OK`/`SECOND_VERIFY_OK` outputs with original data intact.

### Exercise I — Untrusted Archive Copy

A `tar` file downloaded from the Internet contains `../` paths or symlinks pointing outside. Explain why it must never be extracted directly onto a host or production volume.

**Completion criteria:** include archive/provenance checks, sandboxing, and least privilege.

### Exercise J — Volume Truly Deleted Without Backups

Suppose a production named volume was deleted and no backup is found. Draft an honest incident notice: never claim “recoverable,” list snapshots/replicas/PITR to investigate, and halt writes.

**Completion criteria:** never create a “volume with the same name” and claim data was restored.

### Exercise K — Hot Database and Raw Tar

A MariaDB service is actively writing; an operator tars the live volume with Alpine and gets a passing hash. Explain why the backup may still be inconsistent; design an engine-aware dump/snapshot/restore drill solution.

### Exercise L — RPO and RTO

A system has a tight RPO target, yet the latest valid backup is very old and no PITR exists. Even if restore succeeds, does it meet RPO? Outline what must be timed to verify RTO.

### Exercise M — Access Permissions and Secrets in Backups

A database dump contains customer info, and encryption keys/credentials may appear in config files. Design backup protection: encryption, secret management, access/auditing, retention, and exposed-artifact response.

### Exercise N — Off-Host Backups

Lab archives sit on the same disk as the volume. What can a single disk failure destroy? Design an off-host transfer/verification schedule and restore drills.

### Exercise O — Preflight Against Wrong Volumes

Write a read-only script verifying the right Docker context, `-p`, volume name, mount target, and marker before allowing a database writer to start.

**Completion criteria:** the script rejects missing volumes or wrong mounts; it never creates a new volume to pass the check.

### Exercise P — CI Cleanup Scope

A CI job uses a `-p` colliding with staging and calls `down -v` after tests finish. Analyze the risk and propose ephemeral runners, unique projects, volume ownership, and policies bounding cleanup scope.

### Exercise Q — Application Writing to the Container Layer

A real DB image writes to `/var/lib/database`, while Compose mounts a volume at `/data`. Explain why data can disappear on recreate and what to check before fixing it.

### Exercise R — Old and New Data Exist in Two Places

After running for a day on a new volume due to a project rename, the team finds the old volume. Both hold distinct transactions. Propose a DB/business-layer reconciliation plan rather than overwriting volume files.

**Completion criteria:** never point two DBs at one data directory; evaluate conflicts, transaction logs, and valid data from both sides.

## 25. Review Questions

1. Why is an “empty database” not proof that the named volume was deleted?
2. What are the differences between named volumes, anonymous volumes, and bind mounts?
3. Why do `-p labalpha` and `-p labbeta` usually create two different named volumes?
4. Which fields/settings determine Compose's project name?
5. How does `volumes.app_data.name` change the relationship with the project prefix?
6. What does `external: true` accomplish when restoring a mapping to an old volume?
7. Why must two database servers never write concurrently to one standard external volume?
8. How do `docker compose down` and `down -v` differ in data lifecycle impact?
9. Should you run `docker volume create old_name` to “undelete” a lost volume?
10. Why run `docker volume inspect` before mounting an investigated volume name?
11. Which fields of `docker inspect .Mounts` help identify wrong mounts?
12. Why shouldn't `Mounts.Type=bind` be checked using `docker volume inspect`?
13. What error does `create_host_path: false` prevent, and what does it not prevent?
14. When using multiple `-f` flags, how can a relative bind source differ from expectations?
15. Why does a remote Docker context affect bind mount paths?
16. What does `volume.nocopy: true` accomplish in the Nginx lab?
17. Why can Nginx be `running` yet return 403 on an empty volume?
18. When can default index files from an image get copied into a new named volume?
19. Why does the lab's static file backup differ from a database hot backup?
20. Is a passing SHA-256 on an archive enough to prove DB transactional consistency?
21. Why is restoring into a brand-new empty volume safer than extracting over an existing data directory?
22. What risks exist when extracting an untrusted `tar`?
23. If a volume was genuinely deleted, what recovery sources might still exist?
24. When should you halt writes instead of immediately running `up -d`?
25. How do you distinguish a volume error from a database name/schema error?
26. Why is a green healthcheck insufficient acceptance criteria after recovery?
27. What does RPO describe regarding the recovered data point?
28. What does RTO measure beyond container startup time?
29. What backup/log sources does PITR require per engine?
30. Why can backups stored on the same host be lost together with primary data?
31. When intentionally changing projects, how should data be migrated?
32. Why shouldn't a database auto-seed when detecting a new empty volume?
33. Should a Docker socket or registry token ever appear in public backup artifacts?
34. If a writer container already wrote data to a new volume, should you blindly revert to the old volume and discard new data?
35. What evidence and guardrails help prevent repeated accidental volume deletion?

## 26. Incident Response Checklist for Volumes, Project Names, and Mounts

| Question | Evidence / Condition to Proceed |
|---|---|
| Looking at the right Docker daemon/context? | `docker context show`, authorized host/identity. |
| Did the project name change? | `-p`/`COMPOSE_PROJECT_NAME`/`name` and deployment revision. |
| Are Docker/Compose versions recorded? | CLI/server versions when analyzing semantics. |
| Is effective Compose config accurate? | `-f` files, env sources, exact `volumes` names/targets. |
| What does the existing container actually mount? | `docker inspect .Mounts` by type/name/source/destination/RW. |
| Does the old named volume exist? | `docker volume ls`/`inspect` exact name, labels/driver. |
| Is the bind source the right path on the daemon host? | Resolved path, existence, owner, permissions, SELinux/ACL. |
| Is the app using the right data directory/DB/schema? | Engine docs, app config, read-only queries. |
| Have writers/seed jobs causing further drift been stopped? | Maintenance/quiesce approval and logs. |
| Could new data sit at the wrong path? | Inventory/read-only copy before switching mappings. |
| Is there any risk of two writers sharing a volume? | Ownership, topology/replication plan. |
| Does the backup have timestamp, checksum, encryption key? | Backup catalog and test read. |
| Does the backup have application consistency? | Engine-aware backup/snapshot/dump workflow. |
| Is the restore target fresh and empty? | Volume inspect, ownership, isolation. |
| Was the archive checked for safety before extraction? | Provenance, file list, traversal/symlinks. |
| Did a test restore succeed? | Integrity/app verification, schema, sample records. |
| Are RPO/RTO met? | Recovery point/time and timestamp when service is accepted. |
| Is there a cutover/rollback decision? | Owner approval, maintenance window, fallback plan. |
| Avoided `down -v`/prune as a fix? | Explicit cleanup/runbook scope. |
| Are source backups and investigation logs preserved? | Post-cutover retention/access/audit. |
| Was the root cause remediated? | Pinned project, mount guards, off-host backups, CI policy. |

## 27. Summary of Three Investigation Branches to Remember

| Branch | Ask First | Typical Resolution |
|---|---|---|
| **Changed project name** | Does `docker volume inspect <old-project>_<volume>` find the data? | Restore exact `-p`, or run controlled migration / read-only external mapping. |
| **Wrong mount path** | Do `docker inspect .Mounts.Source/.Destination` point right? | Fix source/target, recreate needed services, preserve old data, evaluate data written to wrong path. |
| **Volume truly deleted** | Is there a backup/snapshot/replica/PITR proving a recovery point? | Stop writes, keep evidence, restore to a new volume, verify the app, then cut over. |

**Remember:** **Not every “data loss” symptom in Docker Compose means lost bytes.** Changing project names can create a fresh named volume while the old volume remains intact; wrong bind mounts can completely hide data at the read target; genuinely deleted volumes have **no universal undelete command** and rely on verified backups/snapshots/PITR. Before any recovery action, verify Docker context, project name, effective Compose model, container mounts, and volume identity. Never run seeds, `down -v`, or `prune` reflexively. A backup is trustworthy only when it can **restore into an isolated target, pass integrity checks, and prove the application actually reads the data**.
