# Persisting Volumes, Restarting, and Safely Cleaning Up Test Environments

When running Kafka in Docker Compose, broker data lives in a storage directory inside the container. If this directory is not attached to a volume or host directory, removing and recreating the container can erase test data. Conversely, keeping a volume too long can cause a subsequent run to unintentionally reuse stale data, cluster IDs, or old configurations.

This lesson explains how to preserve Kafka data across container stops and recreations, inspect active volumes, back up lab data, and delete within the intended scope when starting fresh. Examples focus on local Kafka running via Docker Compose, especially in KRaft mode. Adjust service names, in-container paths, and volume names to match your lab's actual Compose file.

## 1. Distinguishing Container Lifecycle from Data Lifecycle

A container is the runtime environment for the Kafka process. A volume is storage maintained independently of the container lifecycle. When a container is removed, the container's writable filesystem layer is deleted; data inside a named volume remains intact unless the operation explicitly requests deleting that volume.

You can visualize this as:

```mermaid
flowchart TB
    subgraph DockerCompose["Docker Compose project"]
      C["Kafka container<br/>Broker process + filesystem"]
      V[("Named volume<br/>Kafka log and metadata")]
      C -->|"mount at configured data path"| V
    end
    R["Stop / restart / recreate container"] --> C
    D["Remove project with down"] --> C
    D -. "named volume remains" .-> V
    X["Remove volume explicitly / down -v"] --> V
```

| Component | What It Holds | When Container Is Removed |
|---|---|---|
| Container filesystem | Binaries, configs baked into image/container, and temporary files | Lost with the container |
| Named volume | Broker data mounted into the volume | Remains until explicitly deleted |
| Bind mount | Host-machine directory mounted into the container | Data remains in the host directory |
| Anonymous volume | Auto-created Docker volume without an obvious name | Usually survives `down`, but hard to identify and reuse |
| tmpfs | Temporary data in memory | Lost when the container stops or is removed |

For Kafka, data that needs to be retained typically includes topic log segments, indexes, checkpoints, and broker metadata. With KRaft, the metadata quorum state must also be stored durably according to configuration. Mounting an arbitrary directory into the container is not enough; the volume must be mounted at the exact directory Kafka actually uses.

Distinguish three actions:

- **Stop process/container:** Kafka stops running, while the container and volume still exist.
- **Remove container:** the container is deleted; the volume can still remain.
- **Remove volume:** data stored in the volume is deleted. This is normally a lab data reset operation.

## 2. Where Does Kafka Store Data?

Kafka brokers store partition logs in the directory configured by `log.dirs`. If multiple directories are configured, Kafka can spread log data across them. In KRaft, the metadata log normally lives in the first log directory unless configured separately; if `metadata.log.dir` is set, that directory must also be persisted.

Example Kafka properties:

```properties
log.dirs=/var/lib/kafka/data
# Declare only if placing the metadata log in a separate directory:
metadata.log.dir=/var/lib/kafka/metadata
```

If metadata and data use two different paths, mount both:

```yaml
services:
  kafka:
    volumes:
      - kafka_data:/var/lib/kafka/data
      - kafka_metadata:/var/lib/kafka/metadata
    environment:
      KAFKA_LOG_DIRS: /var/lib/kafka/data
      KAFKA_METADATA_LOG_DIR: /var/lib/kafka/metadata

volumes:
  kafka_data:
  kafka_metadata:
```

This example follows common environment-variable mapping conventions of Kafka images. Check whether your image maps `KAFKA_LOG_DIRS` and `KAFKA_METADATA_LOG_DIR` to the corresponding Kafka properties. If the image does not support those variables, configure them directly in `server.properties` or via the image's configuration mechanism. If you do not declare a separate `metadata.log.dir`, there is no need for a separate metadata volume: ensure `log.dirs` is mounted.

With a single data directory, a minimal example is:

```yaml
services:
  kafka:
    volumes:
      - kafka_data:/var/lib/kafka/data

volumes:
  kafka_data:
```

The critical requirement is that the broker configuration actually sets `log.dirs=/var/lib/kafka/data`. Mounting a volume to a different path from `log.dirs` will not protect data that Kafka is writing elsewhere.

Points to remember for KRaft:

- `node.id` must remain stable for the broker data in use.
- Cluster ID and initial formatted metadata are tied to the cluster's storage.
- Do not re-run storage formatting on every container startup.
- Never point two different brokers to the same shared data directory.
- If placing the metadata log at a separate path, persist a volume for that path alongside broker data.

A volume only protects data from container removal. It does not prevent Kafka from deleting records due to retention or compaction policies. For example, a topic with `retention.ms` or `retention.bytes` can still drop old segments even though the volume stays intact. If longer history is needed, design retention and storage accordingly.

## 3. Choosing a Named Volume or a Bind Mount?

Two common approaches to persisting Kafka data are named volumes and bind mounts.

| Criterion | Named Volume | Bind Mount |
|---|---|---|
| Data location | Managed by Docker | Specific directory on the host machine |
| Ease of configuration | Usually simple, using a logical name in Compose | Must pick and manage a host path |
| Inspecting files | Requires Docker tools or a helper container | Can inspect the directory directly on the host |
| Portability | Easy to reattach to another container on the same Docker host | Depends on host paths and permissions |
| Best suited for | Kafka data in typical Docker labs | Direct file manipulation or directory-based backup workflows |

For Kafka labs running on Docker Desktop, a named volume is usually the most convenient choice. Docker manages the storage location, and containers can be recreated while reattaching to the same volume.

Bind mounts fit when a lab requires inspecting files on the host or using existing backup tools. However, on Windows and macOS, bind mounts traverse Docker Desktop's filesystem sharing layer; permissions and I/O performance can differ from named volumes. Kafka writes many segments and indexes, so consider performance before using a host-shared folder for long-running data storage.

Example using a bind mount:

```yaml
services:
  kafka:
    volumes:
      - ./.local-data/kafka:/var/lib/kafka/data
```

In this example, `.local-data/kafka` sits next to the Compose file. Add local data directories to `.gitignore` so lab log segments, metadata, or binary files are not committed to Git. Never configure two brokers to write into the same bind-mounted directory.

Do not rely on anonymous volumes for data that must persist across lab sessions. Volume names are hard to recognize, and subsequent container creations may fail to reattach to the previous volume. Declare a named volume with a clear logical name such as `kafka_data`.

## 4. Checking the Compose Project and Volume Before Acting

Docker Compose namespaces volume names by project. If a volume is declared as `kafka_data`, the actual volume name usually takes the form `<project>_kafka_data`. The default project name may derive from the directory name or be specified via `-p` or `COMPOSE_PROJECT_NAME`.

Choose a stable project name for the lab and use it consistently in commands:

```powershell
docker compose -p kafka-lab config
docker compose -p kafka-lab ps
docker compose -p kafka-lab logs --tail=100 kafka
docker volume ls
```

In this example, `kafka` is the service name in the Compose file. If your service has another name, substitute the corresponding argument. `docker compose config` prints the Compose configuration after environment variable interpolation; use it to verify services, mount paths, and volumes before running.

Locate the volume containing the project and logical volume name, such as `kafka-lab_kafka_data`, then inspect its details:

```powershell
docker volume inspect kafka-lab_kafka_data
```

The output shows the volume name, driver, and Docker-managed mountpoint. That mountpoint may reside inside the Docker Desktop environment; do not assume it is a directly manipulable Windows path.

Before deleting or modifying mounts, verify all three conditions:

1. The Compose project being acted upon is the right project for the current lab.
2. The Kafka container mounts the right named volume to the right `log.dirs` and `metadata.log.dir` (if configured) paths.
3. The volume is not unexpectedly shared with another project or container.

To avoid mixing up projects across labs, pass `-p kafka-lab` to all Compose commands for this lesson. Omitting the flag or using another project name can cause Compose to create a new volume, making it look like old data disappeared while the old volume still exists.

## 5. Stopping, Restarting, and Recreating Containers

Compose commands have different effects. Choose the command matching your goal instead of defaulting to `down -v` for cleanup.

| Command | Effect | Named Volume |
|---|---|---|
| `docker compose stop kafka` | Stops the service container | Preserved |
| `docker compose start kafka` | Starts an existing stopped container | Preserved |
| `docker compose restart kafka` | Restarts an existing container | Preserved |
| `docker compose up -d` | Creates or starts services per configuration | Attaches declared volumes |
| `docker compose up -d --force-recreate kafka` | Recreates the service container | Named volume preserved |
| `docker compose down` | Removes project containers and networks | Named volumes preserved |
| `docker compose down -v` | Removes containers, networks, and Compose-declared project volumes | Deletes project named volumes |

### 5.1. Stopping and Restarting the Broker

When simply pausing the lab:

```powershell
docker compose -p kafka-lab stop kafka
docker compose -p kafka-lab start kafka
```

Or restart the service:

```powershell
docker compose -p kafka-lab restart kafka
```

These commands do not delete volumes. After the broker starts, check status and logs:

```powershell
docker compose -p kafka-lab ps
docker compose -p kafka-lab logs --tail=100 kafka
```

With a single-broker lab cluster, producers and consumers may temporarily lose connectivity during a restart. Applications should include appropriate retry or reconnect handling. In multi-broker clusters, understand replication factors and leader status before stopping a broker.

### 5.2. Recreating the Container After Configuration Changes

When changing environment variables, ports, mounts, or service configuration, running `restart` alone will not make the container pick up the new configuration. Have Compose recreate the container:

```powershell
docker compose -p kafka-lab up -d --force-recreate kafka
```

As long as the volume retains the same logical name and mount path, Compose reattaches the existing named volume. Data continues to persist when the new container runs with matching storage settings.

After changing a mount path or `log.dirs`, check carefully before starting. If the broker points to an empty directory, it can initialize as fresh storage and appear as if data were lost. The old volume may still exist without being mounted where Kafka reads.

### 5.3. Removing Containers While Keeping Data

When you want to rebuild all project containers and networks while preserving Kafka data:

```powershell
docker compose -p kafka-lab down
docker compose -p kafka-lab up -d
```

By default, `down` preserves named volumes declared in Compose. The next `up` reattaches that volume if the project name and volume configuration match.

This is a helpful workflow to verify data truly lives outside the container. If data disappears after this sequence, check volume mounts and storage paths before recreating or formatting storage.

### 5.4. Being Careful with `down -v`

The following command deletes named volumes belonging to the Compose project as well:

```powershell
docker compose -p kafka-lab down -v
```

After this command, data in the project's `kafka_data` volume is deleted. The next `up` will create a fresh empty volume. In projects with multiple named volumes, `-v` can also delete data belonging to other services in the same project. Volumes declared as external follow separate rules and are not deleted by Compose this way.

Never use `down -v` merely to restart Kafka or apply configuration changes. Reserve it for intentionally resetting all lab data once you have verified which volumes will be removed.

## 6. Verifying Data Intactness After Container Recreation

A lab should include a concrete verification step rather than just observing the container enter a running state. You can create a test topic, write a message, recreate the container, and read the message back.

The example below assumes:

- The service is named `kafka`.
- The broker has a listener reachable by commands inside the container at `localhost:9092`.
- The image exposes `kafka-topics.sh`, `kafka-console-producer.sh`, and `kafka-console-consumer.sh` on PATH.

If your lab uses another image or listener, adjust the script path and bootstrap server address accordingly.

Create a single-partition topic for a single-broker lab:

```powershell
docker compose -p kafka-lab exec kafka kafka-topics.sh --bootstrap-server localhost:9092 --create --topic volume-check --partitions 1 --replication-factor 1
```

Open the console producer:

```powershell
docker compose -p kafka-lab exec kafka kafka-console-producer.sh --bootstrap-server localhost:9092 --topic volume-check
```

Enter one line, such as:

```text
message-survives-container-recreate
```

Then exit the producer with Ctrl+C. Verify the message was written:

```powershell
docker compose -p kafka-lab exec kafka kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic volume-check --from-beginning --max-messages 1
```

Recreate the container while preserving the volume:

```powershell
docker compose -p kafka-lab down
docker compose -p kafka-lab up -d
docker compose -p kafka-lab ps
docker compose -p kafka-lab logs --tail=100 kafka
```

Wait until the broker is ready, then read again:

```powershell
docker compose -p kafka-lab exec kafka kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic volume-check --from-beginning --max-messages 1
```

If `message-survives-container-recreate` appears again, topic data survived container deletion and recreation. This is a lab-level persistence test; it does not replace replication testing, backup/restore drills, or production cluster fault-tolerance verification.

You can confirm the attached volume with:

```powershell
docker volume inspect kafka-lab_kafka_data
```

If the actual name differs, look up the exact name via `docker volume ls`. You can also check the container's `Mounts` section using `docker inspect` or Docker Desktop to verify the source volume against the destination path inside the container.

## 7. Backing Up a Volume Before Resetting

For labs, a straightforward way to perform a file-level backup is to stop the broker cleanly, then run a helper container that mounts the volume read-only and archives the data. Do not directly copy segments actively being written by a running broker without a consistent snapshot mechanism.

First, verify the exact volume name with `docker volume ls`—for example, `kafka-lab_kafka_data`. Stop Kafka:

```powershell
docker compose -p kafka-lab stop kafka
```

Next, run a helper container to create a compressed archive. Replace the host path in the example with a real backup directory; Docker Desktop requires file-sharing access to that directory:

```powershell
docker run --rm -v kafka-lab_kafka_data:/source:ro -v "C:\kafka-backups:/backup" alpine sh -c "tar -czf /backup/kafka-data.tar.gz -C /source ."
```

Verify that `C:\kafka-backups\kafka-data.tar.gz` was created with a reasonable size. Then start the broker:

```powershell
docker compose -p kafka-lab start kafka
```

If there is a separate volume for `metadata.log.dir`, back up the metadata volume consistently alongside the data volume. For multi-broker clusters, a coordinated offline procedure is required: stop brokers in a planned order, back up each node's storage along with KRaft metadata, and record cluster IDs, node IDs, and corresponding configurations. Arbitrarily copying a single volume cannot be treated as a full backup of an entire cluster.

A file-level backup of Kafka storage must be restored with matching configurations and cluster identity. Never extract over a directory actively used by a running broker. When practicing a restore, stop the broker, prepare an empty target volume, and follow a defined recovery procedure. In production systems, use proven backup/snapshot mechanisms, test restores periodically, and maintain a KRaft metadata recovery plan. Replication in Kafka provides broker fault tolerance, not a substitute for backups against accidental deletion or widespread corruption.

## 8. Scoped Environment Cleanup

Before cleaning up, decide your exact intent: simply pause the lab, remove containers, delete Kafka data, or remove all test resources. Each goal calls for a different command.

### 8.1. Pausing the Lab Only

```powershell
docker compose -p kafka-lab stop
```

Containers and volumes remain intact. Resume with:

```powershell
docker compose -p kafka-lab start
```

### 8.2. Removing Containers and Networks, Keeping Volumes

```powershell
docker compose -p kafka-lab down
```

Use when you want to recreate containers from Compose configuration while keeping topics and written data.

### 8.3. Deleting Only the Kafka Data Volume

Do this only after confirming current data is no longer needed. First stop the project:

```powershell
docker compose -p kafka-lab down
docker volume inspect kafka-lab_kafka_data
```

Confirm the volume name and project. Then remove that exact volume:

```powershell
docker volume rm kafka-lab_kafka_data
```

If there is a separate metadata volume, delete it only if your goal is to reset the cluster's entire storage and you have verified the exact name. When running `docker compose -p kafka-lab up -d`, Compose creates a fresh volume per the declaration if the old one was removed.

Deleting a volume is a data-loss operation. Never remove a volume based solely on a similar-looking name; verify the project and mount first.

### 8.4. Deleting All Volumes of a Compose Project

```powershell
docker compose -p kafka-lab down -v
```

Use only when you want to reset all named volumes declared in the project along with any anonymous volumes attached to containers. If the project also includes a database, schema registry, or other services using volumes, their data may be deleted too.

### 8.5. Avoiding Host-Wide Cleanup Commands Without Inventory

Commands such as:

```powershell
docker volume prune
docker system prune --volumes
```

have a broader scope than a single Kafka project. They can delete any unreferenced volumes, including volumes from other labs that you meant to keep for reuse. Do not use them as routine cleanup steps for a Kafka lesson. If host-wide cleanup is needed, inventory all volumes and containers first and confirm which data can be discarded.

## 9. Common Issues and Troubleshooting

### New container starts but old topics do not appear

Check whether the project name matches the previous run. If `-p kafka-lab` was used previously and omitted this time, Compose can create a new project and volume. Compare `docker volume ls`, `docker compose config`, and container `Mounts`.

Next, verify `log.dirs` matches the mounted destination. If Kafka writes to `/tmp/kraft-combined-logs` while the volume mounts at `/var/lib/kafka/data`, the volume will not hold the actual data. Do not rush to delete the old volume; locate where the broker wrote its data.

### Broker reports metadata or cluster ID mismatch errors

KRaft storage maintains its own metadata and cluster identity. The volume may contain data from another cluster, or the node ID/quorum configuration may have changed. Inspect configs and logs before intervening. Do not delete metadata or format storage out of guesswork; those actions can destroy the ability to recover existing data.

### Broker starts but older data is gone

The volume may still be mounted correctly, while the topic applied retention or compaction. Check topic settings, retention time, data size, and consumer offsets. Volume persistence does not mean every record is kept indefinitely.

### Old volume does not show up in the current project

Verify the project name and logical volume name. Compose prepends the project prefix to volume names; two different projects create two separate volumes even if both declare `kafka_data`. To reattach an existing volume, configure an external volume or explicit volume name according to Compose rules, and verify before starting the broker.

### Cannot delete a volume because it is in use

Docker refuses to delete a volume still referenced by a container. Stop and remove the owning container/project first, then recheck with `docker volume inspect` and `docker ps -a`. There is no need to force-delete unrelated containers or volumes to resolve this error.

### Broker fails after mounting an empty directory

Check container user read/write permissions, mount destination, and storage configuration. Kafka must be able to create and update files in its data directory. On Docker Desktop, host bind mounts can behave differently regarding permissions and performance; named volumes usually reduce these filesystem sharing issues.

## 10. Recommended Lab Workflow

You can follow this workflow for each lab session:

1. Pick a fixed project name, such as `kafka-lab`, and validate the Compose file with `docker compose -p kafka-lab config`.
2. Confirm `log.dirs` and `metadata.log.dir` (if used) are mounted into named volumes.
3. Start Kafka, verify broker readiness, and create a test topic.
4. Write a few messages and read them back to confirm the producer/consumer flow works.
5. Stop or recreate the container with `stop/start`, `restart`, or `down/up` depending on your goal.
6. Read messages back to verify persistence.
7. If you need to preserve lab results, back up the volume after stopping the broker cleanly.
8. When finished, use `down` to remove containers while preserving data, or delete the specific volume if intentionally resetting the lab.
9. Before any volume deletion, verify the project name, volume name, and data to retain.

## 11. Checklist Before Deleting Data

- [ ] Identified the exact Docker Compose project.
- [ ] Identified the exact Kafka volume name and metadata volume (if any).
- [ ] Verified the volume does not hold data from another lab.
- [ ] Stopped the broker before backing up or deleting storage.
- [ ] Created and verified a backup if data must be kept.
- [ ] Understood that `down` preserves named volumes while `down -v` deletes project volumes.
- [ ] Avoided `docker volume prune` or `docker system prune --volumes` without a full host inventory.
- [ ] After recreating the container, verified the broker and read back test messages.

The core lesson of this lab is separating data lifecycle from container lifecycle. Mount the exact directory Kafka uses, keep the project name consistent, and inspect volumes before acting. When resetting, remove only the intended volume after confirming the data can be discarded. This workflow lets learners repeat labs multiple times while maintaining control over data, KRaft state, and cleanup scope.
