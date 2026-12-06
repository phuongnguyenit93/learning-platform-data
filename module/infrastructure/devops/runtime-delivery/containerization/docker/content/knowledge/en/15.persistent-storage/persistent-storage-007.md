# Scope of Volume Sharing Across Multiple Containers

Docker containers are frequently created, stopped, and replaced during development or operations. However, data such as user uploads, processing outputs, search indexes, or application state requires a **lifecycle independent of containers**. Docker volumes provide a storage area managed by Docker Engine that can be mounted into one or more containers.

A common point of confusion is: **multiple containers can mount the same named volume on the same Docker Engine, yet two Docker hosts having volumes with the same name do not automatically share data**. Likewise, the fact that Docker allows multiple containers to mount a volume read-write **does not guarantee the application can write concurrently without corrupting data**.

This lesson belongs to the **Persistent Storage** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects Docker Engine, volumes, networking, Docker Compose, resource limits, and operational security to explain sharing boundaries, permissions, consistency, and deployment troubleshooting.

## 1. The Docker Volume Model

A Docker volume is a **storage object managed by Docker Engine**. A container sees the volume only at the path where it is mounted into the container's filesystem namespace.

~~~mermaid
flowchart LR
    A["Container A<br/>/app/data"] -->|"Mount read-write"| V["Named volume<br/>shared-data"]
    B["Container B<br/>/mnt/input"] -->|"Mount read-only"| V
    C["Container C<br/>no mount"] -.->|"Cannot automatically see data"| V
    V --> S["Volume driver / storage backend"]
~~~

In this model, containers A and B use different internal paths yet **reference the same storage region**. Container C does not automatically see the volume in its filesystem merely because it runs on the same host.

### 1.1. Volumes Differ From Writable Layers and Bind Mounts

| Mechanism | Data source | Lifecycle and purpose |
| --- | --- | --- |
| Container writable layer | Private writable layer on container filesystem | Lost with container when removed; suited for temporary data |
| **Named volume** | Named volume object managed by Docker | Reusable, reattachable across container replacements |
| Anonymous volume | Auto-ID volume without a user-chosen name | May remain, yet hard to locate and share reliably |
| Bind mount | Host path **on the Docker daemon host** | Suited for source code and host-coupled data |
| tmpfs | Temporary memory region managed by runtime/host | Not persistent storage once mount is gone |

Both a volume and a bind mount can appear at a path like `/data` inside a container. Sharing the same **target path** does not mean they share the same source; conversely, two different target paths can point to the same volume.

### 1.2. Volumes Are Not Owned by the Container That First Wrote Data

Suppose container A writes `/data/message.txt` on the named volume `shared-data`. Once A is deleted, the volume's data typically remains. Container B, created later and mounting the **same `shared-data` object**, can read the file.

Conditions that must hold:

- B connects to the same Docker Engine or an appropriately configured shared backend.
- B mounts the exact volume name and read path.
- The data has not been deleted or corrupted.
- B has filesystem permissions to read.
- The storage backend remains healthy without I/O errors.

**Named volumes are not backups.** If application A deletes data inside the volume, B loses access to that data as well.

## 2. Volume Identification and Sharing Scope

### 2.1. Same Docker Engine: Same Source Name Usually Means the Same Volume

With the standard `local` driver, a Docker daemon manages named volumes by name. Two containers on the same daemon mounting `source=shared-data` use the exact same volume object.

~~~text
Docker Engine on host X
  |
  +-- Volume: shared-data
       |
       +-- Container A -> /data
       |
       +-- Container B -> /mnt/shared
~~~

The mount point names `/data` and `/mnt/shared` are chosen per container; the **source volume** is the shared data identifier key.

### 2.2. Different Docker Engines: Same Name Does Not Guarantee Same Data

~~~text
Host X / Docker daemon X           Host Y / Docker daemon Y
  volume: shared-data                volume: shared-data
        |                                  |
       Data X                             Data Y
        |                                  |
    Container A                        Container B
~~~

If both use the standard local volume driver, **Data X and Data Y are separate**. Docker does not automatically sync them. This remains true even when both hosts participate in the same overlay network or Docker Swarm, unless a dedicated storage backend performs sharing.

Check the active Docker context:

~~~bash
docker context show
docker context ls
~~~

Running `docker volume inspect shared-data` against daemon X versus daemon Y can return **two different results** despite identical names.

### 2.3. Docker Desktop Adds a VM Layer

On Docker Desktop, the Linux daemon may run inside a virtual machine. The `Mountpoint` field returned by `docker volume inspect` is usually a path within the **daemon/VM** environment, not necessarily a directory directly manipulable from Windows/macOS where the terminal is open.

Manage data through Docker volume commands, authorized containers with mounts, and proper backup tools; avoid editing files directly inside the daemon's internal data directories.

### 2.4. Volume Scope Is Not Network Scope

- Two containers on **different Docker networks** can still mount the same volume on one daemon.
- Two containers on **the same Docker network** can still use two completely separate volumes.
- Overlay networking transports network packets; **it does not automatically provide a distributed filesystem**.
- A Compose project is an application-organization boundary, **not an ACL system blocking anyone with Docker API privileges from mounting a volume**.

## 3. Practice: Three Containers Accessing One Named Volume

Prerequisites: Docker Engine running, Docker CLI permissions, Linux containers, and the `alpine:3.21` image. The examples use no secrets or network ports.

To avoid overwriting another app's data, use the name `shared-volume-lab-007`. Before starting:

~~~bash
docker volume inspect shared-volume-lab-007
~~~

If the volume **already exists**, choose a different practice name and substitute it consistently across all commands. If Docker returns `no such volume`, that is normal when the name is unused.

### Step 1. Create and Inspect the Volume

~~~bash
docker volume create shared-volume-lab-007
docker volume inspect shared-volume-lab-007
~~~

Part of the output may look like:

~~~json
{
  "Name": "shared-volume-lab-007",
  "Driver": "local",
  "Mountpoint": "/var/lib/docker/volumes/...",
  "Scope": "local"
}
~~~

This is an **illustrative sample**, not full JSON or exact paths for all hosts. `Driver: local` and `Scope: local` describe the default backend scope; they do not imply cross-host sharing capability.

### Step 2. Container A Creates a File

~~~bash
docker run -d \
  --name volume-writer-lab-007 \
  --mount type=volume,source=shared-volume-lab-007,target=/shared \
  alpine:3.21 \
  sh -c 'printf "created by writer\n" > /shared/message.txt; sleep 3600'
~~~

This starts a background container and writes a file into `/shared`, the named volume's mount point. `sleep` keeps the container alive for inspection and follow-up commands.

~~~bash
docker exec volume-writer-lab-007 cat /shared/message.txt

docker inspect volume-writer-lab-007 \
  --format '{{json .Mounts}}'
~~~

Expected file output:

~~~text
created by writer
~~~

Pay special attention to `Type`, `Name`, `Destination`, and `RW` of the mount. This runtime evidence is far more reliable than just reading the intended `docker run` command.

### Step 3. Container B Mounts the Same Volume Read-Only

~~~bash
docker run --rm \
  --mount type=volume,source=shared-volume-lab-007,target=/mnt/shared,readonly \
  alpine:3.21 \
  cat /mnt/shared/message.txt
~~~

Container B prints:

~~~text
created by writer
~~~

Even though A used `/shared` and B used `/mnt/shared`, **both see the same file** due to sharing the source volume. B is mounted `readonly`, so it cannot alter contents through this mount. A can still write; read-only is a property **of B's mount**, not a global lock on the volume.

### Step 4. Container C Appends Additional Data

~~~bash
docker run --rm \
  --mount type=volume,source=shared-volume-lab-007,target=/data \
  alpine:3.21 \
  sh -c 'printf "updated by C\n" >> /data/message.txt'

docker exec volume-writer-lab-007 cat /shared/message.txt
~~~

Expected output:

~~~text
created by writer
updated by C
~~~

This is a **controlled sequential write test**, not proof that two concurrent writers are safe. File locking, transactions, and consistency conditions are discussed in Section 7.

### Step 5. Remove A While Keeping Data Accessible

~~~bash
docker rm -f volume-writer-lab-007

docker run --rm \
  --mount type=volume,source=shared-volume-lab-007,target=/data,readonly \
  alpine:3.21 \
  cat /data/message.txt
~~~

The file still contains its data because the named volume exists independently of container A.

### Step 6. Clean Up Only the Lab Objects

Only when sure the volume belongs to this lesson and data is no longer needed:

~~~bash
docker volume rm shared-volume-lab-007
~~~

If Docker reports the volume is in use:

~~~bash
docker ps -a --filter volume=shared-volume-lab-007
~~~

Check referencing containers before deleting. Do not use `docker volume prune` or `docker system prune --volumes` on a shared host just to finish a lesson.

## 4. Read-Only, Read-Write, and Filesystem Permissions

Each container has its **own mount configuration**, even when sharing the same source volume.

| Factor | Writer container | Reader container |
| --- | --- | --- |
| Source volume | `shared-data` | `shared-data` |
| Target | `/var/app/data` | `/mnt/input` |
| Mount mode | Read-write | Read-only |
| File reads | Subject to file permissions | Subject to file permissions |
| Writes via mount | When backend and permissions allow | Blocked by read-only mount |
| Sees writer's updates? | Yes | Yes, subject to write mechanism and consistency |

### 4.1. Read-Only Does Not Protect Secrets From Being Read

`readonly` blocks writes through the consumer's mount. It **does not stop the consumer from reading secrets**, does not prevent other containers from writing, and does not stop anyone with Docker daemon access from launching another container mounting the same volume.

Therefore, an untrusted service **should not** mount a volume containing private keys or user data just because the administrator added `:ro`. Docker API access rights, trust boundaries, and file permissions still matter.

### 4.2. UID/GID and File Permissions May Differ Between Containers

One container runs as UID `1000`, another as UID `65532`. Both processes access **the same file**, yet `open` or `write` outcomes depend on UID/GID, owner, mode, ACLs, SELinux, rootless/user namespaces, and the backend.

When diagnosing:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'User={{.Config.User}} Mounts={{json .Mounts}}'

docker run --rm \
  --mount type=volume,source=VOLUME_NAME,target=/data,readonly \
  alpine:3.21 ls -ln /data
~~~

`CONTAINER_NAME` and `VOLUME_NAME` are placeholders; substitute real objects. `ls -ln` prints permissions and numeric UID/GIDs. Never resolve issues with `chmod -R 777` or `--privileged` without understanding the root cause.

### 4.3. Mounting the Same Volume Does Not Mean the Same Path Inside the Image

If image A is configured to write at `/app/logs`, yet at runtime you mount a volume at `/data`, the application still writes to the filesystem layer at `/app/logs` **unless reconfigured**. Always compare the actual path the app writes to against `.Mounts[].Destination`.

In particular, `WORKDIR` and `VOLUME` in a Dockerfile do not automatically place all relative application paths inside the desired volume.

## 5. Sharing Volumes Between Services in Docker Compose

Example `compose.yaml`:

~~~yaml
services:
  writer:
    image: alpine:3.21
    command: ["sh", "-c", "echo hello-compose > /shared/hello.txt; sleep 3600"]
    volumes:
      - type: volume
        source: shared
        target: /shared

  reader:
    image: alpine:3.21
    command: ["cat", "/mnt/shared/hello.txt"]
    volumes:
      - type: volume
        source: shared
        target: /mnt/shared
        read_only: true

volumes:
  shared: {}
~~~

Both services mount the same key `shared`, so they share the volume Compose manages for the project.

Start `writer` first, then verify the file was created:

~~~bash
docker compose up -d writer
docker compose exec writer cat /shared/hello.txt
docker compose run --rm --no-deps reader
docker compose ps
~~~

Once the file exists, `reader` prints `hello-compose`. If `writer` has not finished creating the file right after starting, inspect logs and retry after confirming the write succeeded. `depends_on` with `service_started` does not prove the writer has finished producing required data.

### 5.1. Compose Keys vs. Actual Volume Names

In the file above, `shared` is a **Compose logical key**, whereas the actual named volume is typically named with a **project prefix**, such as `myproject_shared`.

Therefore:

- Project A with `shared` → typically creates `projectA_shared`.
- Project B also with `shared` → typically creates `projectB_shared`.
- Those two volumes are **different**, even though the services use the same YAML key.

Verify the actual name instead of guessing:

~~~bash
docker compose ps -q writer
docker volume ls
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
~~~

Replace `CONTAINER_ID` with the real ID returned by `docker compose ps -q writer`.

### 5.2. `down` and `down --volumes` Differ

~~~bash
# Stops and removes project containers/networks; normally preserves named volumes
docker compose down
~~~

Normal `docker compose down` **preserves** declared named volumes. On subsequent `up`, they can be reused.

Conversely:

~~~bash
# ONLY use to clean up test data after confirming
docker compose down --volumes
~~~

`--volumes` requests deleting named volumes managed by the Compose project and related anonymous volumes. On real data, this can be an irreversible destructive action if no backup exists. Confirm the exact project, volume, owner, and retention beforehand.

## 6. Sharing Between Two Compose Projects: External Volumes

When project A and project B must share one volume on **the same Docker daemon**, do not expect two default `data` keys to match. Create a volume with an explicit owner and independent lifecycle:

~~~bash
docker volume create cross-project-data
docker volume inspect cross-project-data
~~~

Then declare in each Compose file that needs it:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/shared

volumes:
  data:
    external: true
    name: cross-project-data
~~~

Meaning:

- `external: true`: Compose expects the volume to already exist and **does not manage creation/deletion** of this object as part of the project lifecycle.
- `name: cross-project-data`: uses that exact physical name without adding a project prefix.
- Two Compose projects on the same daemon can share the same volume this way.
- Services can have different names and do not need to be on the same Docker network.

If the external volume does not exist, Compose normally errors instead of silently creating a new empty volume. This avoids accidentally masking data loss when a volume name is mistyped.

### 6.1. How Does `name` Without `external` Differ?

~~~yaml
volumes:
  data:
    name: cross-project-data
~~~

`name` omits the project prefix, yet the volume is still declared as a Compose-**managed** resource, so it risks being affected by `down --volumes` when shared with another project. For cross-project sharing, using `external: true` with an independent governance process is usually clearer.

Never treat a Compose project as a security isolation boundary. Any principal with sufficient Docker API access to mount the external volume can access its data subject to filesystem permissions.

## 7. Concurrent Writers: Docker Does Not Solve Race Conditions Automatically

Docker allows multiple containers to mount the same volume read-write if the driver supports it. However, **a Docker volume is not a transaction manager or distributed lock service**.

~~~mermaid
flowchart TD
    A["Writer A"] --> V["Same volume"]
    B["Writer B"] --> V
    V --> Q{"Does application handle concurrency?"}
    Q -->|Yes| S["Consistent by design"]
    Q -->|No| R["Lost updates / corrupted data / partial reads"]
~~~

Risk examples:

- Two writers updating the same file can overwrite data or interleave contents.
- A reader may read a file partially written by a writer.
- A database engine may require locks, journals/WAL, or **a single server owning the data directory**.
- Network filesystems and volume plugins can have semantics different from local filesystems regarding locking, caching, atomic renames, fsync, or dropped connections.
- A file-copy step does not equate to a transaction commit.

### 7.1. Suitable Sharing Patterns

| Pattern | Organization | Use case |
| --- | --- | --- |
| Single writer – multiple read-only readers | One service writes, consumers mount read-only | Config files / finalized outputs |
| Immutable artifacts | Writer outputs new versioned files and publishes a manifest/path | Batch pipelines, file publishing |
| Application-level locking | Multiple writers use locks/protocols tested against the backend | Workloads supporting write concurrency |
| Dedicated database | One DB manages data files; apps communicate via DB protocol | Transactional data, SQL |
| Object storage / queue | Services exchange via APIs with distributed semantics | Multi-host, high scale, task processing |

**Never mount the same PostgreSQL/MySQL data directory read-write into two database servers and call it replication or high availability.** Use proper database HA/replication architectures and documentation.

### 7.2. Read-Only Does Not Make Data Consistent on Its Own

Container B with a read-only mount can still observe **an incomplete intermediate state** while A is writing. When consumers require complete data, the application should use controlled publishing patterns such as writing a temp file then renaming atomically, checksums/manifests, locks, or backend snapshots.

Read-only also does not provide version history, rollbacks, or backups. If the writer deletes data, readers are affected.

## 8. Docker Swarm and Multiple Hosts: Local Volumes Do Not Sync

Suppose a Docker Swarm service runs replicas across three nodes:

~~~text
Node A -> local volume shared-data -> Data A
Node B -> local volume shared-data -> Data B
Node C -> local volume shared-data -> Data C
~~~

If each node uses the standard `local` driver, these three volumes **are not a single shared store**, despite sharing a name and belonging to the same Swarm cluster.

An overlay network only solves network communication. When the scheduler moves a task to another node, the app may see a new empty volume or that node's local data rather than the data from the old node.

### 8.1. When to Use a Remote/Shared Volume Driver?

Only when the backend genuinely meets your requirements:

1. Which hosts receive access? Can it be mounted concurrently?
2. Does it support single-node read-write, multi-node read-write, or read-only only?
3. How do locking, cache coherence, fsync, and atomic operations behave?
4. Where are UID/GID authorization, IAM, TLS, encryption, and auditing enforced?
5. If a worker dies, how do volume detach/attach, failover, and recovery work?
6. Are backups, snapshots, and disaster recovery compatible with the application?
7. During a network partition, does the app stay consistent or risk split-brain?

A remote driver or `Scope: global` metadata **does not prove** multiple concurrent writers are safe. Consult backend documentation and test on a production-equivalent topology.

### 8.2. Alternatives to Multi-Host Shared Volumes

In many architectures, using a dedicated database, object storage, or message queue fits better than directly sharing a filesystem across multiple nodes. They provide application protocols and semantics built to handle concurrency, retries, and consistency.

For single-replica workloads, node-pinned storage combined with **placement constraints** and a recovery strategy may be considered; do not mistake this for high availability.

## 9. Mounting Over Populated Directories: Copy-Up and Obscuring

### 9.1. Empty Volumes Can Receive Content From the Image

When an empty volume is mounted onto an image directory that contains files, Docker defaults to **copying existing content into the volume** under matching conditions. This is commonly called *copy-up*.

~~~text
Image: /app/default.json
  |
  +-- First mount of empty named volume at /app
                 |
                 +-- Docker may populate default.json into the volume
~~~

Later, container B mounting the same volume sees the volume's content rather than receiving a separate fresh copy.

If the volume **already has data**, the volume's data appears at the mount point and **obscures** the image's contents at the same path. This is a common reason an executable or config file in an image seems to "disappear" once a mount is added.

### 9.2. The `volume-nocopy` Option

You can disable initial population when mounting a volume using the corresponding option:

~~~bash
# Illustrative syntax; run only after inspecting image and volume
docker run \
  --mount type=volume,source=my-volume,target=/app,volume-nocopy \
  my-image:1.0
~~~

In Compose, long volume syntax supports `volume.nocopy` where the schema/version permits.

**Unlike volumes, bind mounts do not auto-copy existing image contents into the host directory.** They normally obscure contents at the target path. Never rely on copy-up as a database migration mechanism; use the application's initialization/migration tools.

## 10. Backup, Restore, and Data Lifecycle

| Operation | Typical impact on named volume |
| --- | --- |
| `docker stop CONTAINER` | Container stops; volume retains data |
| `docker rm CONTAINER` | Removes container; named volume is not auto-deleted |
| New container mounting same volume | Can reuse the data |
| `docker compose down` | Usually preserves named volumes |
| `docker compose down --volumes` | Can delete project-managed volumes, **very dangerous** |
| `docker volume rm NAME` | Requests deleting volume and backend data when no longer in use |
| Switch Docker context | May see a different volume with the same name |
| `docker image rm IMAGE` | Does not auto-delete container named volumes |

### 10.1. Backing Up Files via a Helper Container

After confirming the volume truly belongs to your application and applying an appropriate **snapshot/quiesce** step, you can stream data out to an archive on the CLI machine:

~~~bash
docker run --rm \
  --mount type=volume,source=mydata,target=/data,readonly \
  alpine:3.21 \
  tar -czf - -C /data . > mydata-backup.tar.gz
~~~

In this example, `mydata` is a placeholder for a **real volume**. The `>` redirection saves the archive on the machine running the Docker CLI; with a remote Docker daemon, bytes stream over the connection to the CLI.

**Important:** the helper's read-only mount does not stop other writers from writing. For active databases, file-level copies can be **inconsistent**. Use database/backend-supported backups or proper checkpoint/snapshot/quiesce procedures.

Backups need restricted access, encryption when required, retention, and **restore testing**. An archive file existing does not prove the application can recover.

### 10.2. Safe Restore

When restoring data:

1. Identify the exact Docker daemon/context and target volume.
2. Have a valid backup and verify checksums/versions.
3. Stop or coordinate writers appropriately.
4. Restore into a **new test volume**, verifying owner/mode and data.
5. Run functional checks before pointing the application to the restored data.

Never overwrite a production data directory actively used by multiple services just because a helper container has access.

## 11. Security When Sharing Volumes

Volumes are not secret stores and are not a security boundary against someone authorized to control Docker Engine.

Risks to review:

- **Data exposure:** a read-only reader can still read all accessible data.
- **Data corruption/destruction:** a compromised container can delete or encrypt shared data.
- **Docker socket:** control over a rootful daemon typically equals sweeping host privileges, including launching containers that mount any volume.
- **UID/GID mismatches:** identical usernames in images do not guarantee matching permissions on the same filesystem.
- **Remote storage secrets:** drivers/backends may require credentials, which should be managed via secrets/host policies.
- **Backup leakage:** backups can contain personal data and private keys.
- **Coupling:** two Compose projects sharing a volume can break each other if one alters schemas or deletes files.

Operational checklist: identify volume owner, enforce single writer or concurrency protocol, minimal RO/RW modes, UID/GIDs, backup/restore, encryption, capacity quotas/alerts, driver/backend details, and data deletion policies. Never mount an entire data volume into a service that does not need access.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Two containers on same host do not see the same file | Wrong source volume or different daemon/context | `docker context show`, `docker inspect .Mounts` |
| Two Swarm nodes have same volume name, different data | `local` driver stores per node | Check hosts, driver, backend, and placement |
| Reader cannot write | Read-only mount or insufficient filesystem permissions | Check `RW`, UID/GID, and file modes |
| Reader cannot read | UID/GID/ACL/SELinux or file permissions | Inspect user, `ls -ln`, app logs |
| File exists in image, missing when container runs | Mount obscures target file | Compare image layout and `.Mounts[].Destination` |
| New container sees "unfamiliar" files | Volume was previously used or populated via copy-up | Inspect volume, review lifecycle |
| Project A and B do not share despite same `data` key | Compose prefixes by project name | Compare physical names; consider external volume |
| `down -v` caused data loss | Removed Compose-managed named volumes | Backup/restore; review cleanup policies |
| Two writers corrupted data | Missing concurrency control or unsuitable backend | App logs, locks, database documentation |
| Backup cannot restore database | Files copied while writer was active | DB-aware backup and restore testing |
| `docker volume rm` says volume in use | Container still references it, including stopped containers | `docker ps -a --filter volume=...` |
| `Mountpoint` missing on laptop | Volume lives on daemon host/VM | Docker context, Docker Desktop |
| Container added new volume, yet sees empty | Wrong source mounted or running on another host | Check `docker volume inspect` and `.Mounts` |
| Shared volume causes multiple services to run out of space | Shared backend/quota exhausted | Storage metrics, inodes, error logs, and alerts |

### 12.1. Reusable Diagnostic Command Set

~~~bash
# 1. Right Docker daemon?
docker context show

# 2. Which volume, driver, and mountpoint?
docker volume inspect VOLUME_NAME

# 3. Which containers reference it?
docker ps -a --filter volume=VOLUME_NAME

# 4. For each container, inspect actual mounts
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'

# 5. Check running user inside the container
docker inspect CONTAINER_NAME --format 'User={{.Config.User}}'

# 6. Are data access errors logged?
docker logs --tail 100 CONTAINER_NAME
~~~

Replace placeholders with real names/IDs. Across multiple Docker hosts, repeat checks on **each daemon** instead of checking a volume name once and assuming the data matches.

Answer three questions before fixing anything: **(1) which volume object and backend is it; (2) where does each container mount it, RO/RW, and as which user; (3) does the app have proper concurrency and backup rules?**

## 13. Self-Check Questions

1. **Do two containers on the same Docker Engine mounting the same named volume at different paths see the same data?** Yes, if the backend and permissions allow.
2. **Does removing the container that created a file automatically delete the named volume?** Normally no.
3. **Do two Docker hosts both having a local volume named `shared-data` automatically sync?** No.
4. **Can containers on different networks mount the same volume?** Yes, because networking and storage are separate scopes.
5. **Do two Compose projects declaring the same `data` key automatically share a volume?** No; actual volume names usually carry the project prefix.
6. **What is needed to share a volume across Compose projects?** Intentionally create a named volume and use `external: true` with the exact physical name on the same daemon/backend.
7. **Does a reader's RO mount stop another writer from writing?** No.
8. **Does RO prevent a reader from reading secrets inside a volume?** No; RO only forbids writes through that mount.
9. **Does mounting the same volume RW into two database servers automatically create replication?** No; follow the database's protocol and HA design.
10. **Does an overlay network share local volumes across multiple hosts?** No.
11. **Why do files in an image disappear after mounting?** The mount obscures content at the same path; the volume may hold older data.
12. **When mounting an empty volume over an image directory with files, what can Docker do?** It can copy image contents into the volume by default.
13. **How do `docker compose down` and `down -v` differ?** `-v` requests deleting Compose-managed volumes; very dangerous for real data.
14. **Does a read-only mount on a backup helper guarantee a consistent snapshot?** No; other writers can still write.
15. **What is a reliable check that two containers share the same volume?** Compare source/type/name/driver in `Mounts` on the right Docker daemon and verify with harmless test data.

## References

- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, mounts, sharing, and copy-up.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): comparing bind mounts with volumes.
- [Docker Docs – docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): creating volumes and configuring drivers.
- [Docker Docs – docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): volume metadata.
- [Docker Docs – Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): logical keys, `external`, `name`, and lifecycles.
- [Docker Docs – Compose service volumes](https://docs.docker.com/reference/compose-file/services/#volumes): configuring read-only mounts.
- [Docker Docs – docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): removing containers/networks and volume-deletion options.
- [Docker Docs – Back up, restore or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes): backing up volume data.

**Mental model:** **Same named volume on the same Docker daemon/backend → multiple containers can see the same data**, even mounted at different paths. **Same volume name on two hosts using the `local` driver → not automatically the same data.** Compose manages volumes per project by default; use external volumes for intentional sharing. **Being able to mount the same volume does not guarantee safe concurrent writes**: control writers, RO/RW modes, filesystem permissions, consistency, backups, and storage drivers before deploying to production.
