# Sharing Volumes Across Multiple Containers and Concurrent Write Constraints

An application may be split into multiple containers: a request-handling container, a background worker, a data ingestion process, and a report-reading process. Sometimes these containers need to access the same set of files. Docker volumes allow attaching the same storage area to multiple containers, but seeing the same files does not automatically guarantee safe write operations. If multiple processes update the same file or the same record without coordination, data can be overwritten, updates can be lost, or data can end up in an inconsistent state.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study the writable layer, named volumes, bind mounts, and tmpfs. This lesson focuses on sharing named volumes across containers, distinguishing read/write permissions per mount, and choosing concurrency control mechanisms suited to the data type.

## 1. One volume can be used by multiple containers

A named volume is a storage area managed by Docker independently of a single container's lifecycle. Multiple containers on the same Docker Engine can mount the same named volume at different paths:

~~~text
                 Docker Engine
             ┌───────────────────┐
             │  named volume     │
             │  shared-data      │
             └─────────┬─────────┘
                       │
             ┌─────────┴─────────┐
             │                   │
       ┌─────▼─────┐       ┌─────▼─────┐
       │ Container │       │ Container │
       │ writer    │       │ reader    │
       │ /data RW  │       │ /data RO  │
       └───────────┘       └───────────┘
~~~

Example creating a volume:

~~~bash
docker volume create shared-data
~~~

Attach the volume to the first container in read/write mode:

~~~bash
docker run -d --name producer \
  --mount type=volume,source=shared-data,target=/data \
  alpine sh -c 'i=0; while [ "$i" -lt 10 ]; do date -Iseconds >> /data/events.log; i=$((i+1)); sleep 2; done'
~~~

The second container attaches the same volume in read-only mode:

~~~bash
docker run --rm --name report-reader \
  --mount type=volume,source=shared-data,target=/data,readonly \
  alpine sh -c 'while [ ! -s /data/events.log ]; do sleep 1; done; cat /data/events.log'
~~~

The reader sees the file created by the producer in the same volume. The two containers do not share a writable layer; data is shared through the volume mount.

You can mount the same volume at a different path in each container. For example, an application reads at `/var/lib/app`, while a reporting tool reads at `/reports`. The path inside each container is each workload's choice; the underlying data area remains the same volume.

## 2. Sharing scope depends on the volume driver

Sharing capability is not identical across all volume types:

| Storage Type | Typical Scope | Multi-Container Access |
|---|---|---|
| Named volume with `local` driver | The Docker Engine/host where the volume was created | Can be mounted into multiple containers on the same Engine |
| Bind mount | A path on the host | Can mount the same path into multiple containers on the host |
| Volume using NFS or storage plugin | Depends on server and driver | Can be shared across multiple hosts if backend supports it |
| tmpfs mount | Temporary memory mount attached to a container | Private per mount/container; not a shared named volume or persistent data |

Named volumes using the `local` driver normally exist only on the Docker Engine host. If two containers run on two different hosts, creating a volume with the same name on each host does not mean they see the same storage area. To share across multiple nodes, you need a storage backend or volume driver that supports shared access, and you must verify the backend provides locking, caching, and consistency semantics that meet application requirements.

In Docker Swarm or orchestrator environments, local volumes may be created individually on each node. When a task moves to another node, data in an old local volume does not automatically migrate with it. You need storage capable of attaching/mounting on the destination node, or you should design the application to store data in an external service.

## 3. Read/write permissions are set per mount

Volumes are normally mounted read/write unless specified otherwise. You can restrict a container to read-only:

~~~bash
docker run --rm \
  --mount type=volume,source=shared-data,target=/data,readonly \
  alpine cat /data/events.log
~~~

With short syntax:

~~~bash
docker run --rm -v shared-data:/data:ro alpine ls -la /data
~~~

In Docker Compose, you can use long syntax:

~~~yaml
services:
  report-reader:
    image: alpine
    command: ["sh", "-c", "cat /data/events.log"]
    volumes:
      - type: volume
        source: shared-data
        target: /data
        read_only: true

volumes:
  shared-data:
~~~

Read-only mode applies to that container's mount. It does not make the volume globally read-only. Another container can still mount the same volume read/write and modify data; the reader can observe new contents according to filesystem/backend semantics.

This is useful for role separation:

- Writers or data-management services receive write permissions.
- APIs or read-only jobs mount read-only.
- Report-serving containers cannot accidentally modify source files.

A read-only mount reduces the risk of unintended writes, but does not govern conflicts between writers. If two containers both mount RW, the application must still coordinate writes.

## 4. Inspecting actual mounts on each container

Use `inspect` to confirm which containers use which volumes and mount permissions:

~~~bash
docker inspect producer
docker inspect report-reader
~~~

Extract just mount details:

~~~bash
docker inspect --format '{{json .Mounts}}' producer
docker inspect --format '{{json .Mounts}}' report-reader
~~~

In the output, pay attention to:

- `Type`: mount type, such as `volume` or `bind`.
- `Name`: volume name.
- `Source`: storage path on the host/backend side.
- `Destination`: mount path inside the container.
- `RW`: whether the mount allows writing.

Inspect volume metadata:

~~~bash
docker volume inspect shared-data
~~~

Driver and mountpoint details confirm which driver owns the volume and where it is managed. With volume plugins or remote storage, the displayed path may not be a direct data directory that applications should manipulate on the host.

## 5. Why can multiple writers corrupt logical data?

A filesystem provides file read/write operations, yet does not inherently understand the business meaning of data. Two containers can see the same file and write concurrently without knowing about each other's operations.

For example, a file holding a counter:

~~~text
counter.txt = 10
~~~

Two writers both run logic to read and increment by one:

~~~text
Writer A: reads 10
Writer B: reads 10
Writer A: writes 11
Writer B: writes 11
~~~

The final result is 11, even though two increments occurred and the correct result should be 12. This is a lost update, a form of race condition.

Common risks:

- **Lost update:** a later writer overwrites an earlier writer's change.
- **Partial write:** a reader reads a file while a writer is midway through writing and receives incomplete content.
- **Interleaved output:** multiple processes appending concurrently cause long records or multiple writes to interleave.
- **Duplicate work:** two workers process the same file or job because there is no claim/lock mechanism.
- **Inconsistent pair:** two related files are updated at different times, causing a reader to see an incompatible combination of data.
- **Stale read:** caching or remote filesystem semantics prevent one client from immediately observing changes made by another client.

Simply having both containers mount the volume only proves they have an access path to the storage area. It does not provide automatic transactions or business-level locking.

## 6. Choosing an access model before letting multiple containers write

Before deploying, decide which model the workload fits:

| Model | Organization | When Suitable |
|---|---|---|
| Single writer, multiple readers | One single service updates data; remaining containers mount RO | File data has a single update authority |
| Multiple writers, separate files | Each worker writes its own files or directories | Independent tasks that can be aggregated later |
| Multiple writers with locking | Writers share a locking protocol | Must update the same file resource and backend supports locks |
| Queue and workers | Writers enqueue jobs; workers claim processing via queue semantics | Background tasks that can be distributed and retried |
| Transactional database | Containers access the same database via transactions | Structured data needing consistency and frequent updates |
| Distributed storage with coordination | Backend provides consistency/locking by contract | Multiple hosts need access to the same data |

Do not assume increasing the number of containers means increasing the number of writers. A single-writer architecture can be simpler and safer: multiple readers serve read load, while one service is responsible for updates.

## 7. Restricting writes via mount permissions and role separation

A simple way to limit concurrent writes is to grant write permission to only one container or one service. For example, a producer writes to the volume while a consumer only reads:

~~~yaml
services:
  producer:
    image: alpine
    command: ["sh", "-c", "while true; do date -Iseconds >> /data/events.log; sleep 5; done"]
    volumes:
      - shared-data:/data

  consumer:
    image: alpine
    command: ["sh", "-c", "while [ ! -f /data/events.log ]; do sleep 1; done; tail -f /data/events.log"]
    volumes:
      - type: volume
        source: shared-data
        target: /data
        read_only: true

volumes:
  shared-data:
~~~

The producer is the sole writer; the consumer reads logs. This configuration reduces the risk of the consumer accidentally modifying files. It does not prevent a second producer container from being deployed outside Compose with an RW mount, so replica counts and deployment permissions must be managed at the system level.

If there are multiple instances of the same writer service, control replica counts or switch to a write coordination mechanism. Do not treat a read-only mount as a global lock.

## 8. File locking: locking when updating shared data areas

If multiple processes need to update the same file, OS-level file locks can be used. On Linux, common mechanisms include `flock` and `fcntl` record locks. These are typically advisory locks: processes are only protected if all writers adhere to the locking protocol.

A Python example using `flock`:

~~~python
from pathlib import Path
import fcntl
import os

data_dir = Path("/data")
counter_file = data_dir / "counter.txt"
lock_file = data_dir / "counter.lock"
data_dir.mkdir(parents=True, exist_ok=True)

with lock_file.open("a+") as lock:
    for _ in range(100):
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            try:
                current = int(counter_file.read_text())
            except FileNotFoundError:
                current = 0

            temporary = data_dir / f".counter-{os.getpid()}.tmp"
            with temporary.open("w") as output:
                output.write(f"{current + 1}\n")
                output.flush()
                os.fsync(output.fileno())

            os.replace(temporary, counter_file)
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
~~~

Every writer must lock the same `/data/counter.lock` file before reading and updating the counter. While one process holds an exclusive lock, other writers following the same protocol must wait until the lock is released. Writing a temporary file and using `os.replace` on the same filesystem ensures readers opening the file see either the complete old version or the complete new version, reducing the chance of reading partially written content.

Important considerations:

- Locks are advisory; a program that does not use the same lock can still write to the file.
- All writers must use the same lock path and protocol.
- The lock file must reside on storage genuinely shared among all writers.
- `flock`/`fcntl` semantics depend on the filesystem, kernel, mount options, and volume driver. NFS, SMB, FUSE, or storage plugins may behave differently; check backend documentation and test on the real environment.
- Atomic rename is only meaningful when the temporary file and target file reside on the same filesystem. It does not replace locking when multiple writers perform read-modify-write.
- If durability across power loss or host crashes is required, consider `fsync` on both file and directory after rename along with the storage backend's durability guarantees.

For critical data, self-implemented file locks may not suffice. Databases or transactional storage generally provide better concurrency control and recovery mechanisms.

## 9. Distinguishing file locks, atomic writes, and transactions

These mechanisms solve different problems:

| Mechanism | Solves | Does Not Automatically Solve |
|---|---|---|
| File lock | Coordinates processes adhering to the same resource-access protocol | Non-compliant writers, unreliable lock backends, multi-file transactions |
| Atomic rename/replace | Prevents readers from seeing target files mid-write when replacing on the same filesystem | Lost updates if multiple writers read the same version and replace without locking |
| Database transaction | Groups data operations into a consistent unit per isolation level | Side effects outside the database or file operations outside the transaction |
| Queue/claim mechanism | Distributes work so one worker claims processing per queue semantics | Concurrent file updates outside the queue if workers lack idempotency/locking |

For instance, writing a temporary file and renaming prevents readers from reading a truncated file mid-write. However, if two writers both read value 10, compute 11, and each rename their own file in turn, the result is still 11. To prevent lost updates, lock around the entire read-compute-write cycle or use a data store with atomic update operations.

## 10. When to use a database or message queue?

If data consists of structured records and multiple containers need concurrent updates, a database is usually more suitable than editing files together in a volume:

- Transactions group multiple changes into one unit.
- Isolation levels define how transactions observe each other's changes.
- Unique constraints and row-level locking help preserve invariants.
- Atomic updates such as incrementing a counter in one SQL statement avoid application-side read-modify-write patterns.
- Dedicated tools exist for backups, replication, and recovery.

Example incrementing a counter in a database:

~~~sql
UPDATE counters
SET value = value + 1
WHERE name = 'processed_jobs';
~~~

The database executes the update under its concurrency control mechanism. The application still needs to handle transactions, retries, and errors according to the database in use.

A message queue fits when multiple workers need to pick up independent tasks. The queue can manage message delivery, visibility timeouts, or acknowledgements to coordinate processing. Workers should still be designed idempotently because retries or duplicate deliveries can occur depending on the system.

Volumes remain useful for sharing large files, artifacts, static data, or batch outputs. However, if files are being used as a makeshift database with multiple writers, consider moving structured state into a database.

## 11. File ownership and UID/GID across containers

Even when multiple containers mount the same volume, access permissions still depend on file UID, GID, mode, and ACLs on the filesystem. Container A running as UID `10001` may create files that container B running as UID `20002` cannot write to.

Example creating a shared group with GID `2000` and a directory with the setgid bit:

~~~bash
docker run --rm \
  --mount type=volume,source=shared-data,target=/data \
  alpine sh -c 'chgrp 2000 /data && chmod 2770 /data'
~~~

Workloads can then run with distinct UIDs yet share the same group:

~~~bash
docker run -d --name writer-a \
  --user 10001:2000 \
  --mount type=volume,source=shared-data,target=/data \
  alpine sh -c 'umask 0007; echo writer-a >> /data/shared.log; sleep 3600'
~~~

Other containers need the same GID or appropriate ACL permissions. Setgid on a directory causes child files/directories to inherit the parent directory's group on filesystems supporting the corresponding POSIX semantics. `umask` determines which permission bits are masked out at file creation; it does not grant permissions the process lacks.

Avoid using `chmod 777` as a default workaround. Overly broad permissions can let unrelated processes modify or delete data. Standardize UID/GID, groups, directory permissions, and runtime users across images.

Rootless Docker and user namespace remapping can map container UID/GIDs to different host IDs. In that case, numeric UID/GIDs seen inside the container do not necessarily match file owner IDs on the host. Verify mappings and actual permissions in the deployment environment.

## 12. Sharing volumes with Docker Compose

In a Compose project, declare a named volume at the top level and attach it to multiple services:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - shared-data:/var/lib/app

  worker:
    image: example/worker:1.0
    volumes:
      - shared-data:/work

  report:
    image: example/report:1.0
    volumes:
      - type: volume
        source: shared-data
        target: /input
        read_only: true

volumes:
  shared-data:
~~~

All three services share the same named volume. `api` and `worker` have default read/write access; `report` is read-only. Clearly specify which data regions `api` and `worker` may write to concurrently and whether locking or separate subdirectories are required.

Compose usually prefixes created volume names with the project name. Two different projects may create two distinct volumes even if both declare the key `shared-data`. If multiple projects need to use the same volume, declare a fixed volume `name` or use an `external` volume:

~~~yaml
volumes:
  shared-data:
    external: true
    name: organization-shared-data
~~~

When using an external volume, Compose requires that volume to already exist and does not manage its creation/deletion lifecycle like ordinary project volumes. Multiple projects writing to one volume require clear conventions for permissions, directories, locking, and backups.

## 13. Sharing volumes across hosts

A local named volume cannot be shared between two Docker hosts merely by giving it the same name. Each Engine has its own storage area and metadata. For multiple hosts to access data together, you need a multi-host backend, such as NFS or a compatible storage plugin.

Before selecting a backend, verify:

- Whether the driver supports concurrent mounting on multiple hosts.
- Whether the system supports read/write from multiple clients or only one node mounted RW.
- Whether locking works across hosts and which protocol is used.
- How caching, close-to-open consistency, and metadata visibility are guaranteed.
- On network loss, whether clients may continue writing or must fail closed.
- How split-brain, stale writers, and reconnect recovery are handled.
- Backups, snapshots, restores, and performance limits.

NFS or SMB does not automatically turn every file operation into a transaction. An application assuming a local filesystem may encounter issues on a network filesystem, particularly with locking, `mmap`, `fsync`, and caching. Test the real workload on the exact server/client versions and mount options.

For distributed applications needing multiple writers across multiple nodes, a database or object storage with a coordinating API is often easier to manage than a shared filesystem volume.

## 14. Testing sharing and concurrent writes

You can test a named volume with the following procedure.

### Step 1: Create the volume

~~~bash
docker volume create shared-lab
~~~

### Step 2: Write from the first container

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data \
  alpine sh -c 'echo created-by-a > /data/from-a.txt'
~~~

### Step 3: Read from the second container

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data,readonly \
  alpine cat /data/from-a.txt
~~~

The output must show the content created by the first container. This confirms two containers on the same Engine access the same named volume.

### Step 4: Test the read-only restriction

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data,readonly \
  alpine sh -c 'echo forbidden > /data/should-fail.txt'
~~~

The write command must fail because the mount is read-only. Then confirm a container with RW permission can still create files:

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data \
  alpine sh -c 'echo writer-can-write > /data/from-writer.txt'
~~~

This demonstrates that read-only applies to a specific mount, not the volume globally.

### Step 5: Inspect mounts and clean up the lab

~~~bash
docker volume inspect shared-lab
docker run --rm --mount type=volume,source=shared-lab,target=/data,readonly alpine ls -la /data
docker volume rm shared-lab
~~~

Only remove the volume after ensuring no containers need the data. Named volumes normally persist after containers are removed; removing the volume deletes the data managed by that volume.

## 15. Operating and backing up shared data

When multiple containers access a volume, manage the data lifecycle clearly:

- Identify which services hold write permissions and which are read-only.
- Document file schemas, formats, and update protocols.
- Use locks or transactions if multiple writers update the same resource.
- Maintain consistent backups; for actively changing data, coordinate snapshots or application backup mechanisms.
- Test restores periodically, not just whether backup files exist.
- Monitor capacity, inodes, latency, and I/O errors.
- Do not remove a volume while other containers still depend on it.
- When replacing containers, reattach the exact volume and verify file ownership.

Backing up by copying files while an application is writing can produce inconsistent copies. For databases or journaled file formats, use backup mechanisms supported by the application/backend or pause/freeze writes according to appropriate procedures.

## 16. Common errors and troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Two containers both mount, yet do not see the same data | Using two different volumes or two different hosts with the `local` driver | `docker inspect` Mounts, `docker volume inspect` |
| Reader cannot write | Reader's mount is read-only or UID/GID lacks permission | Check `RW`, `id`, `ls -ln`, and directory permissions |
| Writer reports permission denied | Mismatched UID/GID, mode, ACL, or user namespace | Check container user and file ownership |
| Counter loses increments | Lost update from multiple writers doing unlocked read-modify-write | Add shared locking or use a database transaction |
| File read with missing content | Reader opens file while writer is mid-write | Write temp file then rename; use locks if logical consistency is needed |
| Locks work on host A, but not on host B | Network filesystem/driver has different locking semantics | Check backend, mount options, and driver documentation |
| Data vanishes when container moves nodes | Used a local volume on another node | Use multi-host storage or pin workload to the node holding data |
| Volume fills up | No limits/cleanup or logs/caches grow continuously | Monitor capacity and configure retention |
| Container removed, yet data remains | Named volumes have an independent lifecycle | Manage volumes separately; only delete intentionally |

When diagnosing, confirm the right volume first, then check mount mode, file permissions, host placement, and concurrency protocols. Do not try to fix lost updates merely by changing permissions; access permissions and atomicity are two separate issues.

## 17. Safe design principles

- Share named volumes only when containers genuinely need the same file data.
- Grant read-only to consumers that do not need to write.
- Prefer a single writer or partition data regions per worker whenever possible.
- If multiple writers must update the same file, use a locking protocol adhered to by all writers and tested on the storage backend.
- Use atomic replace to avoid partial target files; combine with locks to prevent lost updates.
- Move structured data and complex concurrent updates to a database.
- Use queues to distribute work and design idempotent workers.
- Standardize UID/GID and directory permissions; avoid `chmod 777`.
- Never assume local volumes automatically share across multiple hosts.
- Test backups, restores, capacity, and behavior when the backend loses connectivity.

## 18. Key takeaways

- Multiple containers on the same Docker Engine can mount the same named volume and see the same data.
- Named volumes with the `local` driver normally belong to a single host; the same name on two hosts does not mean the same data area.
- Read-only is a property of a specific mount; other containers can still mount the same volume RW.
- Docker volumes do not automatically provide transactions or business locks for writers.
- Multiple writers can cause lost updates, partial writes, interleaved output, and inconsistent data.
- Prefer single-writer/multiple-reader or partitioned data regions before choosing multi-writer.
- `flock`/`fcntl`-style file locks are usually advisory; every writer must comply and the storage backend must support corresponding semantics.
- Atomic rename replaces files cleanly on the same filesystem, but does not by itself prevent lost updates.
- Database transactions and message queues are more suitable when data is structured or multiple workers need coordination.
- UID/GID permissions, mount mode, host placement, backups, and restores must all be controlled.

Effective volume sharing requires clearly specifying which container reads, which writes, and how multiple writers coordinate. By separating access roles, choosing the right concurrency mechanism, and testing on the actual storage backend, containers can share data while preserving consistency and recoverability.
