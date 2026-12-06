# Limitations of Local Volumes When Moving to Another Host

## 1. Does a Persistent Volume Follow a Container to Another Host?

**No, if using only a standard Docker volume with the `local` driver.** Named volumes keep data when a container is stopped, deleted, and recreated **on the Docker Engine managing that volume**. This persistence does not mean data is copied, synchronized, or automatically recovered when moving a workload to another server.

For example, server A runs PostgreSQL with volume `orders-data` mounted at `/var/lib/postgresql/data`. When deploying the same image and configuration on server B, Docker Engine on B may create a new volume also named `orders-data`. However, that is a **separate storage object**—usually empty or initialized from the image—and does not contain A's transaction data.

```mermaid
flowchart LR
    subgraph A["Host A — Docker Engine A"]
      CA["Container app A"] --> VA["local volume: orders-data\nActual data"]
    end
    subgraph B["Host B — Docker Engine B"]
      CB["Container app B"] --> VB["local volume: orders-data\nDifferent volume, lacks A's data"]
    end
    CA -. "Transfer image/Compose" .-> CB
    VA -. "Does not auto-sync" .-> VB
```

This is the difference between **persistence across container lifecycles** and **portability/availability across hosts**:

- *Persistent*: deleting a container does not lose the named volume as long as the volume remains on the backend.
- *Portable*: data can move to different infrastructure through copying, backup/restore, or host-independent storage.
- *Highly available*: service and data continue serving across node failures based on failover, replication, and consistency design; **creating a volume alone does not provide this**.

This lesson focuses on identifying local volume limits, choosing safe migration approaches, verifying data post-transfer, and avoiding data-loss mistakes when switching servers, using Docker Compose, or scaling across multiple nodes.

## 2. Where Does the `local` Driver Store Data and What Is Its Scope?

Docker Engine manages volumes via **volume drivers**. On a typical Linux host, the default driver is `local`, storing data on the filesystem used by the Docker daemon.

Create and inspect a volume:

```bash
docker volume create transfer-lab
docker volume inspect transfer-lab
```

Illustrative output:

```json
[
  {
    "CreatedAt": "2026-01-01T00:00:00Z",
    "Driver": "local",
    "Labels": null,
    "Mountpoint": "/var/lib/docker/volumes/transfer-lab/_data",
    "Name": "transfer-lab",
    "Options": null,
    "Scope": "local"
  }
]
```

Timestamp and `Mountpoint` are illustrative only. Actual paths depend on Docker Engine, data root, rootless mode, OS, and backend. On Docker Desktop, data may live inside a Linux VM rather than an equivalent path on Windows/macOS. With a remote Docker context, `Mountpoint` belongs to **the remote daemon host**, not the machine running the terminal.

| `docker volume inspect` field | Meaning | What **not** to infer |
|---|---|---|
| `Name` | Volume name within Docker Engine scope | Same name on two hosts equals same data |
| `Driver` | Driver managing the volume, usually `local` | All volumes with this name share a backend |
| `Mountpoint` | Location reported by daemon/driver for the volume | Directly and safely accessible from your laptop |
| `Scope` | Scope declared by driver, usually `local` | Automatically includes backups, sync, or failover |
| `Options` | Driver-specific options | No options means data is safe from disk failure |
| `Labels` | Management metadata | Metadata enforces permissions or storage policies |

### 2.1. Three Types of "Independence" to Distinguish

1. **Independent of containers:** volumes do not vanish solely due to standard container removal.
2. **Not independent of backend:** if the disk/VM/host holding the volume is lost or wiped, volume data can be lost.
3. **Not independent of Docker Engine:** volumes are listed and managed within a daemon/driver scope; the same name on two Engines does not mean they reference the same dataset.

Read-only commands to verify the right Engine before acting:

```bash
docker context show
docker info --format 'Name={{.Name}} Root={{.DockerRootDir}}'
docker volume ls
docker volume inspect transfer-lab --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

One special case: the `local` driver can be configured to mount a network filesystem using appropriate `--opt` flags. In that case, physical data **may sit on a shared backend**. However, seeing `local` or `Scope=local` alone is insufficient to conclude where data lives: inspect options, infrastructure config, and cross-node mount capability. This lesson assumes a **standard local volume without shared-storage configuration**.

## 3. What Travels With an Image, and What Does Not?

Suppose on A you build an image and push it to a registry:

```bash
docker build -t registry.example.com/team/app:1 .
docker push registry.example.com/team/app:1
```

On B, you pull that same reference and create a container:

```bash
docker pull registry.example.com/team/app:1
docker run --name app-b -v orders-data:/data registry.example.com/team/app:1
```

This is a **syntax example**; no real registry/application is provided. Even if A and B run the exact same image digest, Docker Engine on B still does not fetch data from A's local volume.

| Component | When transferring image or reusing Compose on B | Proper way to preserve |
|---|---|---|
| Dockerfile, source baked into image | Reproducible/distributable via build workflow and registry | Pin source, base image, and build artifacts |
| Image filesystem layers | Pulled by image manifest/digest | Registry, image archive, verify digests |
| `CMD`, `ENTRYPOINT`, `ENV` metadata in image | Travels with image config | Check `docker image inspect` |
| Writable layer of running container on A | Not part of original image | Move state to preserve into volumes/backups or external services |
| Named volume `orders-data` on A | **Does not auto-transfer** to Engine B | Backup/restore, replication, or shared storage |
| Bind mount on A such as `/srv/orders` | Host A path, does not auto-appear on B | Migrate directory and permissions, reconfigure path |
| Local Docker networks | Created/managed separately per Engine | Recreate from infrastructure/Compose/automation |
| Secrets, runtime env, permissions, port mappings | Not complete from image alone | Provision separately via config and secret managers |

**Specifically:** `docker save`/`docker load` moves **images**, not mounted named volume data. `docker commit` also does not turn volume mount contents into part of a new image. Never use those two operations to replace application data backups.

## 4. Same Volume Name Does Not Mean Same Data

On host A:

```bash
docker volume create app-data
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.20 sh -c 'echo host-A > /data/identity.txt'
```

On an **independent host B**:

```bash
docker volume create app-data
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.20 sh -c 'echo host-B > /data/identity.txt'
```

Two volumes both named `app-data` hold different contents because two separate Engines manage them. Returning to A and reading `/data/identity.txt` shows `host-A`; on B it shows `host-B`, assuming each host uses separate local storage with no copy step.

**Do not run both command groups against the same Docker Engine** when trying to demonstrate cross-host differences: doing so shares the same volume. Check `docker context show` and `docker info` in each terminal first before drawing conclusions.

```mermaid
flowchart TB
    A["Engine A: volume app-data"] --> DA["identity.txt = host-A"]
    B["Engine B: volume app-data"] --> DB["identity.txt = host-B"]
    A -. "Identical name ≠ shared storage" .-> B
```

Even `docker volume inspect` on both A and B returns `Driver=local` and `Scope=local`. **Identical name, driver, and scope are not proof of identical data.**

## 5. Consequences When Migrating or Replacing Servers

### 5.1. Upgrading a Service to a New Host

An application writes data to `customer-data` on A. Operators deploy on B using the same Dockerfile/Compose without transferring the volume. The app may boot cleanly and even initialize an empty schema, making users think data disappeared. The data may still sit on A, invisible to B.

In that situation, **do not let B accept write traffic** before confirming the right data is present and the cutover process is complete.

### 5.2. Host Failure or Disk Fault

If a `local` volume resides on a failed disk with no off-host copy, launching a new container on B does not recover data. You need backups, restorable snapshots, replication, or a host-independent stateful architecture.

### 5.3. Switching Docker Context

`docker context use server-b` can make `docker volume ls` show a different list; volumes were not "lost" by switching context—you are querying a **different daemon**. Switching back to A shows the old volumes still intact. Verify the active context carefully before running any `volume rm`/`prune`.

### 5.4. Deploying With Docker Compose on Server B

Compose can create new named volumes per configuration, yet **does not copy datasets from the Compose project on server A**. Even setting a fixed `volumes: ... name: app-data` only points to the volume of that name **on the Engine where Compose is running**.

## 6. Data Migration Strategies: Choosing by Workload Type

Three common strategy categories:

| Strategy | Suited for | What to control |
|---|---|---|
| **Backup and restore** | Simple apps, upload files, migrations with a write-freeze window | Freeze timestamp, checksums, file permissions, restore test |
| **Replication / database-native migration** | Databases, workloads needing minimal downtime | Log sequences, replica state, cutover, avoiding split-brain |
| **Shared/remote storage** | Workloads designed for a shared backend with replaceable hosts | Storage connectivity, access modes, locking, latency, consistency, network, backups |

For immutable files or workloads where writes can pause, tar-based backup/restore is straightforward. For **PostgreSQL, MySQL, persistent Redis, message brokers, or apps updating multiple related files**, tarring directly while live can be **inconsistent**. Prefer application- and backend-supported backup/replication/snapshot mechanisms.

Select based on goals:

- **RPO (Recovery Point Objective):** how much data loss can be tolerated during migration or recovery?
- **RTO (Recovery Time Objective):** how long can service be interrupted?
- **Consistency:** does the copy reflect a valid transactional state?
- **Ownership & security:** are UID/GID, permissions, ACLs/xattrs, SELinux labels, encryption keys, and runtime secrets right?
- **Validation & rollback:** how is data verified, and how do you return to A if B fails?

## 7. Practice: Moving a Named Volume From Host A to Host B

This exercise demonstrates **backing up and restoring simple file data**, not a hot database backup workflow. Use only a fresh volume named `transfer-lab` to avoid touching real data.

Prerequisites:

- Two distinct Docker Engines (A and B), or two separate lab machines.
- Docker CLI accessing the right Engine; `alpine:3.20` pullable if not cached.
- A **secure method to copy backup files** from A to B, such as SCP or an internal artifact store with checksums.
- Illustrative commands use POSIX shell (Linux/macOS) with a **local Docker Engine** and bind mounts pointing to daemon-accessible directories. For Docker Desktop, Windows PowerShell, or remote daemons, adjust path syntax accordingly.
- Do not operate on production volumes; never run two applications writing concurrently to real data.

### 7.1. Step A1 — Create Volume and Sample Data on Host A

In a terminal connected to **Engine A**:

```bash
docker context show
docker info --format 'Engine={{.Name}} Architecture={{.Architecture}}'

docker volume create --label lab=volume-migration transfer-lab

docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data \
  alpine:3.20 \
  sh -c 'printf "record-001\nrecord-002\n" > /data/records.txt; cat /data/records.txt'
```

Expected output:

```text
record-001
record-002
```

Confirm from A:

```bash
docker volume inspect transfer-lab \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data,readonly \
  alpine:3.20 cat /data/records.txt
```

`--rm` deletes the helper container upon exit **without deleting the named volume**.

### 7.2. Step A2 — Freeze Data and Create Backup File

In the lab, the write step already finished; no writer is updating the volume. In production, actively **quiesce writes**, use application backups, or take consistent snapshots first.

On host A, create a dedicated backup directory:

```bash
mkdir -p backup-out
```

Use a helper container mounting the source volume read-only and writing the archive to the bind mount:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/from,readonly \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup" \
  alpine:3.20 \
  tar -cf /backup/transfer-lab.tar -C /from .
```

This writes `backup-out/transfer-lab.tar` in a host directory accessible to the Docker daemon. `tar -C /from .` archives files inside the volume; this is a **data tar**, not a Docker image archive. Bind source paths must be verified for the actual OS and Docker context.

Verify file listing and checksum **on host A**:

```bash
tar -tf backup-out/transfer-lab.tar
sha256sum backup-out/transfer-lab.tar
```

Record the SHA-256 via a trusted channel. `sha256sum` is standard on Linux; on macOS use `shasum -a 256`; PowerShell uses `Get-FileHash`. Data inside the tar may be sensitive: apply encryption, read permissions, and retention policies.

> Only use `tar` on test data with no active writers as in this example. A tar taken while a database is writing **is not guaranteed restorable in a consistent state**.

### 7.3. Step A3 → B1 — Transfer the Copy, Not the Volume Name

Transfer **the file** `transfer-lab.tar` from A to host B over an organization-approved secure channel such as SCP or an artifact store. Never transfer `/var/lib/docker/volumes/...` by raw-copying from a live daemon.

Place the copy at `backup-out/transfer-lab.tar` on B. Before restoring:

```bash
# Run on host B after receiving the file.
tar -tf backup-out/transfer-lab.tar
sha256sum backup-out/transfer-lab.tar
docker context show
docker volume ls --filter name=transfer-lab
```

The hash on B must match the hash recorded on A. **If B already has a volume with the same name**, verify its owner and contents first; never overwrite or delete data just to finish a lab. Proceed only once you are certain the volume does not exist yet and the name is safe to use.

### 7.4. Step B2 — Create a New Volume on B

On **Engine B**:

```bash
docker volume create --label lab=volume-migration transfer-lab
docker volume inspect transfer-lab \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'
```

The volume has the same name as on A, yet is currently **B's fresh local volume**. It does not yet have `records.txt`. This is the moment demonstrating that identical names **do not mean data was transferred**.

### 7.5. Step B3 — Restore Data Into Volume B

On host B, assuming the archive was verified and the volume is empty:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/to \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup,readonly" \
  alpine:3.20 \
  tar -xf /backup/transfer-lab.tar -C /to
```

The helper container reads the archive and extracts **into Engine B's named volume**. Never poke directly into Docker's data root; interact only via official mounts. Because this writes data, **use only archives you created/trusted**, on a volume confirmed safe to restore into without data to keep.

Verify:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data,readonly \
  alpine:3.20 \
  sh -c 'cat /data/records.txt; test "$(wc -l < /data/records.txt)" -eq 2'
```

Expected output:

```text
record-001
record-002
```

The line count check validates the lab example. With real data, verify **record counts, checksums, schemas, transaction states, permissions, and app startup**, not merely file existence.

### 7.6. Step B4 — Boot Application and Verify Before Cutover

After restore, test the app on B before admitting live write traffic:

1. Attach the exact volume at **the path the application actually reads/writes**.
2. Use the exact image digest, DB/schema version, environment variables, secrets, and network policies.
3. Run smoke tests; inspect logs/healthchecks and test records.
4. Confirm record counts/file permissions, restorable backups, and final sync state.
5. Shift DNS/load balancer/traffic only after confirming no writer remains active on A or a valid replication/cutover mechanism is active.

**Never leave two app instances independently accepting writes** against two data copies without proper sync/replication design. Doing so causes *split-brain*: both A and B accumulate divergent records missing from the other machine.

### 7.7. Clean Up the Lab

Once the lab is no longer needed and source/target are verified:

```bash
# Run SEPARATELY on each Engine used for the lab.
docker volume inspect transfer-lab
docker ps -a --filter volume=transfer-lab

# Delete ONLY when sure the lab data has no remaining value.
docker volume rm transfer-lab
```

Do not delete backup archives if still needed for verification or recovery. `docker volume rm` **deletes volume data** and must never be put into automated cleanup scripts in environments running real workloads.

## 8. Risks of Copying the Mountpoint Directory Directly

Many users see the output of:

```bash
docker volume inspect transfer-lab --format '{{.Mountpoint}}'
```

and want to run `cp -a` or `rsync` directly from `/var/lib/docker/volumes/.../_data` to machine B. This approach has serious limitations:

- That path belongs strictly to that Docker Engine/driver; Docker Desktop or remote daemons may not expose it to the host terminal.
- Manipulating Docker's internal storage directly can conflict with the daemon, plugins, or running containers.
- Copying while an application/database is writing never guarantees a consistent snapshot.
- File ownership, ACLs, xattrs, sparse files, symlinks, hard links, labels, and filesystem semantics can differ between hosts.
- A volume using an external backend driver may not actually store data at the path you expect.

When transferring data at the filesystem level, prefer **backup/restore through official mounts**, coordinated backend snapshots, or storage-provider tools. For databases, use dedicated dump/backup/restore tools or supported replication.

In real migrations, the example's `tar` **does not guarantee preserving every special metadata type**. Identify whether data requires ACLs/xattrs/SELinux/ownership and pick backup tools accordingly. When restoring on hosts with different user namespace mappings, standardize UID/GIDs through an audited procedure.

## 9. Docker Compose and Limitations When Switching Hosts

Compose example:

```yaml
services:
  notes:
    image: alpine:3.20
    command: ["sh", "-c", "ls -la /data; sleep 3600"]
    volumes:
      - notes_data:/data

volumes:
  notes_data:
    driver: local
```

Suppose you run `docker compose up -d` on A and B with identical configs. Compose normally creates a volume prefixed by project name, such as `myproject_notes_data`, scoped to **each Engine**. Those two volumes are not a shared dataset.

| Compose operation | Volume behavior |
|---|---|
| `docker compose up -d` on A | Creates/uses project volume on Engine A |
| `docker compose down` on A | Normally preserves declared named volumes so data persists |
| `docker compose up -d` on B | Creates/uses matching volume **on Engine B**, does not transfer A's data |
| `docker compose down --volumes` | Can delete project-managed named volumes; **risk of data loss** |
| `external: true` | Only uses a volume already existing outside Compose creation scope on the **connected Engine** |

Even configuring a fixed name:

```yaml
volumes:
  notes_data:
    name: production-notes-data
```

still **does not sync data between hosts A and B**. `name:` only sets the volume object's name on the target Engine.

With external volumes:

```yaml
volumes:
  notes_data:
    external: true
    name: production-notes-data
```

Compose requires `production-notes-data` to already exist on the selected Engine; it does not connect automatically to a similarly named volume on server A. For B to see the same data, you must restore it or configure a genuinely shared storage backend.

## 10. Docker Swarm and Consequences When Services Are Rescheduled

In multi-node Docker environments, services can be moved/rescheduled to another node. With the default `local` driver and no shared storage backend, a volume with the same name on the new node **does not carry content from the old node**.

```mermaid
flowchart TD
    S["Swarm service: app with volume orders-data"] --> N1["Task on Node A"]
    N1 --> V1["A's local volume orders-data"]
    S -->|"Rescheduled due to node fault"| N2["Task on Node B"]
    N2 --> V2["B's local volume orders-data"]
    V1 -. "Does not auto-replicate" .-> V2
```

Therefore, you cannot build database high availability by attaching a `local` volume and expecting the scheduler to move data with the task. Options to evaluate include:

- **Placement constraints:** pin stateful workloads to an appropriate node, though this does not solve node failures or backups.
- **Remote/shared volume drivers:** provide a storage backend reattachable on other nodes, with permission and locking controls.
- **Database replication:** data is replicated across nodes by the app/database with leader, quorum, and failover policies.
- **Backup/restore:** sufficient when RPO/RTO targets tolerate the failover window.

Container scheduling belongs to the orchestrator; **data consistency and storage sharing belong to the application/storage tier**. Never conflate those two responsibilities.

## 11. When Do You Need a Volume Driver or Shared Storage?

Some workloads require decoupling data from the container host. Common directions:

| Solution | Example need | What must be verified |
|---|---|---|
| Network-backed volume plugin | Move workloads across nodes using the same storage pool | Driver compatibility, authentication, mount/unmount, access modes |
| Properly configured NFS or shared filesystem | Shared file serving, low-writer workloads or explicit locking | Network, NFS locking, UID mapping, latency, disconnect behavior |
| Block storage attach/detach | Stateful service reattaching disk to replacement node | Single/multi-node attach modes, fencing, detach times, filesystem integrity |
| Object storage (via SDK/API) | File uploads, static assets, backups | App compatible with API/object semantics; do not treat as POSIX volume |
| Managed database/service | Transactional data needing backups, replication, failover | SLA, consistency, replication lag, cost, security |

**No solution is guaranteed simply by changing `--driver`.** Some volume drivers need plugins, network access, host configuration, and dedicated governance. In Docker, the `local` driver can also take NFS mount options; in that case node migration depends on **each node's** NFS setup, not automatic Docker synchronization.

Two hosts mounting the same shared filesystem does not mean **two application instances may write concurrently**. Distinguish:

- **Single-writer:** only one app node writes, with clear fencing/failover.
- **Multi-writer:** both backend and application support concurrency, locking, and consistency.
- **Read-only replicas:** multiple containers read immutable data or published snapshots.

For databases, sharing NFS across two instances writing the same data directory is normally unsafe unless the database explicitly supports that model. Prefer DB replication or vendor-certified shared storage semantics.

## 12. Database Consistency When Switching Hosts

Migrating a database is not "copy all files while the app runs." Databases hold in-memory buffers, write-ahead logs, checkpoints, and multiple files that must represent **a valid logical point in time**.

Options (depending on engine and operations):

1. **Logical backup:** use dump/export tools capable of DB-consistent snapshots, restore onto B, and verify schemas/records.
2. **DB-supported physical backup:** physical backup handling WAL/binlog/redo and valid recovery.
3. **Coordinated snapshots:** quiesce/flush or consistent snapshots per DB and storage backend docs.
4. **Replication and cutover:** sync B from A, check replication lag, pause writes, promote leader, and shift traffic once ready.

No single `tar` or `docker cp` command guarantees a safe hot backup for all databases. Before migrating, define maximum downtime, RPO/RTO, DNS/endpoint plans, connection secrets, and rollback. **Recoverability** matters far more than an untested backup file sitting on disk.

## 13. Security, Permissions, and Integrity During Migration

### 13.1. UID/GID and Access Permissions

Data may have been created by a UID/GID on host A that differs from the app user on B. For example, volume files belong to UID 1001 while the new container runs `USER 10001:10001`; the app may fail to write.

Safe inspection commands:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data,readonly \
  alpine:3.20 \
  sh -c 'id; ls -ldn /data; ls -lan /data'
```

Cross-check `USER` in image/Compose, user namespaces/rootless mode, permissions, SELinux labels, and filesystem/backend. When adjusting ownership is necessary, operate against a verified copy/backup with exact scope; **never run `chmod -R 777`** or blindly alter permissions across the entire volume.

### 13.2. Backup File Security

- Archives can contain passwords, tokens, or personal data; protect them to the sensitivity level of the source data.
- Check checksums to detect transit errors; where an attacker could alter both file and checksum, use **signing/source authentication** or trusted artifact stores.
- Never extract untrusted archives into critical volumes. Malicious archives can contain dangerous paths or metadata; confine restores to approved targets and trusted tools.
- Restrict user access, audit actions, use encrypted transport, and expire temporary backups per retention policy.
- Never bake volume data into image layers for "convenient distribution": this leaks secrets and freezes stale state into images.

### 13.3. Two Concurrent Systems and Split-Brain

Right after restoring B, A may still receive new requests. Switching traffic without gating writes causes the two datasets to diverge immediately. Procedures normally require single-writer enforcement, traffic draining, connection switching, or database failover.

If cutover fails after B already accepted writes, **do not simply switch back to A** assuming A has complete data. You need a reverse-sync strategy, handling of intermediate transactions, and application-aware rollback controls.

## 14. Auditable Host Migration Runbook

A concise sample runbook:

| Phase | Action | Evidence to record |
|---|---|---|
| **Discovery** | Identify Docker Engine, volume names, driver/options, container mounts | `docker context show`, `docker volume inspect`, `docker inspect .Mounts` |
| **Define targets** | RPO/RTO, source of truth, destination, data owner | Reviewed cutover/rollback plan |
| **Prepare B** | Storage permissions, capacity, image digest, runtime config, network/secrets | Capacity, IAM, readiness checks |
| **Freeze copy** | Stop writes or take consistent backup/replication | Backup timestamp, LSN/log sequence if any, checksum |
| **Transfer data** | Ship over secure channel, verify integrity | Hash, signature/provenance if applicable |
| **Restore** | Mount exact volume at exact path, restore needed ownership/metadata | File count, schema, permissions, restore logs |
| **Test B** | Test data, health, read/write in controlled environment | Smoke test, integration test, record counts, and business checks |
| **Cutover** | Stop writer A, final sync, switch endpoint/traffic | Switchover timestamp, active writer state |
| **Observe & rollback** | Watch logs, error rates, storage usage, backups, and return path | Dashboards, error events, recovery plan |

### 14.1. Read-Only Inventory Command Set Before Migration

```bash
# Run on each Engine, noting host/context clearly.
docker context show
docker info --format 'Name={{.Name}} Root={{.DockerRootDir}}'
docker volume ls
docker volume inspect transfer-lab
docker ps -a --filter volume=transfer-lab

# Once you know which container uses the volume:
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'
docker image inspect IMAGE_NAME --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
```

Replace `CONTAINER_NAME` and `IMAGE_NAME` with real objects. Never run `docker system prune` or `docker volume prune` to prepare for migration: automated cleanup can delete critical unreferenced volumes.

### 14.2. Migration Completion Criteria

Consider host migration complete only when:

- Data on B matches the **final agreed freeze point**, not just a few sample files.
- The application on B runs the intended image/config/platform and executes critical business flows.
- Filesystem permissions, secrets, networking, backups, and maintenance schedules are verified.
- It is confirmed **only one system accepts writes** per design.
- Recovery points and handling plans exist for post-cutover issues.
- Decommissioning time for A and deletion time for old volumes per retention policy are formally approved.

## 15. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Check and resolution |
|---|---|---|
| Same Compose on B shows empty database | Compose created a fresh local volume | Check Docker Engine and actual volumes; restore data or configure shared backend |
| `docker volume inspect` on B misses A's volume | Volume A belongs to another Engine | Check `docker context show`, `docker volume ls` per Engine |
| Two volumes share a name yet hold different data | Local volumes are per-host | Inspect backend/options/identity; never infer by name |
| Ran `docker save`/`docker load`, yet data files are missing | Save/load transfers images, not mounted volumes | Back up/restore volumes independently |
| Restored files exist, yet app fails | Wrong mount target, permissions, schema, dependencies, or inconsistent files | Check `.Mounts`, UID/GID, logs, and restore DB properly |
| Files disappear after creating a new container | App writes outside mount; used a different anonymous volume | Check actual container path and `docker inspect .Mounts` |
| Cannot find `/var/lib/docker/volumes` on laptop | Docker Desktop/remote daemon stores data elsewhere | Operate via mount helper or storage API/backend |
| Tar backup succeeded, yet DB fails to boot on restore | Copied during DB writes, missing WAL/consistency | Use DB backup/recovery tools; run regular restore tests |
| Restore succeeded, yet hits `Permission denied` | UID/GID, ACL/xattr, security context, or filesystem difference | Check permissions and mapping; fix with backups in place |
| Swarm reschedules service and state vanishes | Task moved to a node with a different local volume | Use suitable storage/replication, designed placement, and failover |
| Both hosts accepted writes and diverged | Split-brain lacking replication/leader election | Stop extra writer, reconcile data, recover per DB procedure |
| Volume shows `Scope=local` yet data sits on NFS | Local driver configured with network mount options | Inspect `Options` and each node's NFS config |
| Container B misses new files from image | Volume mount obscures image directory; copy-up skips populated data | Check target, volume contents, file migrations, and versioning |
| Deleted volume on A after cutover, now need rollback | Deleted source/backups too early | Enforce retention, snapshots/backups, and validate B before releasing |
| Transferred archive, yet checksum differs | File altered/corrupted in transit | Do not restore; re-transfer over trusted channel and verify |

## 16. Self-Check Exercises

1. Why does a named volume survive `docker rm` on the same host yet fail to appear automatically on a new host?
2. Two Docker Engines both have a volume named `orders-data` with `Driver=local`. Do they necessarily hold the same data?
3. Does `docker save` on an image preserve database contents stored inside a mounted volume?
4. With Docker Desktop or a remote Docker context, why should you not read/edit `Mountpoint` via paths on your laptop?
5. What will `docker compose up -d` on host B do if the project requires a named volume that does not yet exist on B?
6. What is the difference between `name: orders-data` and actually configuring a shared storage backend?
7. When is a tar file backup sufficient, and when is specialized database backup/replication needed?
8. Why does a matching tar checksum between A and B still not prove the application recovers business logic properly?
9. After restoring B, if A still receives write requests, what is the biggest risk?
10. When Swarm moves a stateful task from node A to node B, does it automatically copy the local volume?
11. Does the `local` volume driver always store files on a host's private local disk? What should you check?
12. If a restored volume triggers `Permission denied`, which permission layers should you inspect?
13. Why shouldn't you run `docker volume prune` before migrating even if volumes show up as unused?
14. How should a strong migration plan document RPO/RTO, checksums, testing, rollback, and when to stop writers?

### Reference Points

- **Questions 1–3:** Named volumes decouple from containers yet belong to their Engine/backend; identical names do not auto-sync; save/load handles images only.
- **Questions 4–6:** Mountpoint belongs to the daemon; Compose creates B's local volume; `name` sets an identifier, not shared storage.
- **Questions 7–8:** Tar suffices for stable/quiesced files; databases require consistency-aware backups. Checksums verify archive bytes, not application logic.
- **Questions 9–11:** Split-brain occurs with two independent writers; Swarm does not replicate local volumes; the local driver can use network backends if configured.
- **Questions 12–14:** Inspect UID/GID, filesystems, and security policies; never prune uncategorized data; runbooks require recovery targets and restore/cutover evidence.

**Conclusion:** Docker named volumes with the `local` driver are a mechanism to **preserve data across container lifecycles on one Docker Engine**, not a distributed storage system. When moving to another host, you must proactively back up and restore, use application replication, or connect to an appropriate shared storage backend. Only once data, permissions, consistency, failover, and rollback are all verified is moving the container truly a safe migration.
