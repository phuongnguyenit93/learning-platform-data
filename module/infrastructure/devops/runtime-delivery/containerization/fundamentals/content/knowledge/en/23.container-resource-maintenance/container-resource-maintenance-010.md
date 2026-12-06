# Establishing an End-of-Lab Teardown Procedure and Verifying Resource Reclamation

In the chapter **Resource Maintenance and Keeping the Practice Environment Stable**, this lesson guides how to establish a procedure for wrapping up a container lab and verifying that temporary resources have been reclaimed. A lab session can create containers, networks, volumes, images, build cache, port mappings, and background processes. Merely closing a terminal or stopping the main container does not guarantee those resources are cleaned up; conversely, accidentally deleting shared volumes or images can destroy data and disrupt other projects.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. Controlled end-of-lab teardown returns CPU, RAM, ports, networks, and storage to the environment while preserving data or artifacts required for subsequent lessons.

## 1. End-of-Lab Teardown Is a Verifiable Process

A good cleanup procedure answers four questions:

1. **What did the lab create?** Containers, Compose projects, networks, volumes, images, cache, port bindings, processes, or temporary files.
2. **Which resources belong to the lab?** Based on project names, labels, naming conventions, paths, and creation-time records.
3. **Which resources must be kept?** Source code, outputs, database snapshots, named volumes, images, or reports required by the exercise.
4. **How do we confirm reclamation?** Inspect containers/processes, networks, ports, volumes, images/cache, and resource usage after cleanup.

Cleanup is not merely running a single deletion command. You must inventory first, stop workloads in order, delete within the right scope, verify outcomes, and document what was retained.

```mermaid
flowchart TD
    A[Lab ends] --> B[Inventory resources and ownership]
    B --> C[Classify: retain vs. reclaim]
    C --> D[Stop applications and workers in a controlled manner]
    D --> E[Reclaim lab containers and networks]
    E --> F[Decide on volumes, images, and cache]
    F --> G[Verify processes, ports, storage, and Docker state]
    G --> H{Unexpected resources remain?}
    H -->|Yes| I[Investigate owner and handle within proper scope]
    I --> G
    H -->|No| J[Record cleanup complete]
```

## 2. Identifying Resource Types Created by a Lab

Container runtimes create multiple resource types with different lifecycles. Not everything is removed when a container stops.

| Resource | When Container Stops | When Container Is Deleted | May Require Separate Cleanup? |
|---|---|---|---|
| Processes inside container | Main process terminates or container transitions to stopped | No container processes remain | Check for child processes/daemons running outside the container if any |
| Container metadata and writable layer | Container remains in stopped state | Container and writable layer are deleted | Yes, if container was created outside Compose |
| Compose-created project network | Usually persists when only stopping services | `compose down` deletes project-managed networks | Yes, if it is an external/shared network |
| Named volume | Persists | Persists by default after `compose down` | Delete only when data is unneeded and owner is confirmed |
| Anonymous volume | May remain after container stop/delete | May remain depending on command and options | Inspect carefully, especially when using `down -v` or `--renew-anon-volumes` |
| Bind mount | Directory/files remain on host | Host data is not deleted with container | May need to delete lab files inside the created folder |
| Image | Remains in image store | Does not disappear just because container was deleted | Can delete if unused by other containers and unneeded |
| Build cache | Remains managed by builder | Does not disappear on container deletion | Can prune per builder and retention policy |
| Port mapping | No longer published once container stops | Binding is released after container stops/is deleted | Check for other host listeners |
| Docker network endpoint | Endpoint stops when container disconnects | Endpoint is removed with container | Network may remain if used by other projects/endpoints |

The key distinction is between **container stopped**, **container removed**, and **persistent data removed**. These three states are not synonymous.

## 3. Determining Ownership Before Deletion

Before cleaning up, confirm which project or lab owns each resource. Avoid deleting based on generic names like `db`, `redis`, `backend`, or simply because a network/volume currently has no running container using it.

### 3.1. Using Compose Project Names

Compose attaches labels to project-managed resources. You can inspect containers and projects:

```bash
docker compose ps -a
docker ps -a --filter label=com.docker.compose.project=orders-lab
```

Replace `orders-lab` with the project name used at launch. If `-p`, `COMPOSE_PROJECT_NAME`, or a different directory was used, the project name may differ from the folder name.

View container labels:

```bash
docker inspect orders-api --format '{{json .Config.Labels}}'
```

Compose labels generally identify the project, service, and working directory. Do not assume all Docker resources carry Compose labels; resources created with `docker run` or custom scripts may lack them.

### 3.2. Labeling Lab Resources

For directly created containers, apply clear labels:

```bash
docker run -d \
  --name cleanup-lab-web \
  --label purpose=training-lab \
  --label lab=container-basics-01 \
  nginx:alpine
```

Labels simplify inventorying and filtering resources:

```bash
docker ps -a --filter label=lab=container-basics-01
```

For networks/volumes, attach labels at creation if supported by the driver/API. Document resource names in lab instructions so cleanup requires no guesswork.

### 3.3. Recording Resources at the Start

A lab startup checklist or log should record:

- Compose project name.
- Container names/IDs.
- Network names.
- Named/anonymous volume names and purposes.
- Image references/digests built or pulled.
- Published host ports.
- Bind mount directories and outputs to keep.
- Background host processes/services started outside Docker.

Recording initial state distinguishes lab-created resources from pre-existing resources on the machine.

## 4. Stopping Workloads in Safe Order

Before deleting containers, stop applications and workers in an orderly fashion to prevent corrupting in-flight writes.

A common sequence:

1. Stop sending new requests or messages to lab services.
2. Stop schedulers, producers, or jobs generating more work.
3. Wait for workers to finish or return messages to queues per lab design.
4. Flush data and close application connections.
5. Stop databases/caches/brokers after clients have stopped writing.
6. Stop remaining containers.

Docker sends a stop signal to the main process and waits for a grace period. Example:

```bash
docker stop --time 20 cleanup-lab-web
```

If the application handles `SIGTERM` properly, it can drain requests and close resources before the runtime forces termination. If the container does not stop within the timeout, Docker may send `SIGKILL`. Increasing the timeout does not replace proper graceful shutdown logic in the application.

With Compose:

```bash
docker compose stop
```

This stops service containers while keeping containers, networks, and volumes so they can restart. Once you confirm the lab is finished and want to remove project-managed containers/networks, run `docker compose down` in the next step.

## 5. Reclaiming Containers and Networks with Docker Compose

If the lab runs via Compose, prefer cleaning up using the exact project file and project name:

```bash
docker compose ps -a
docker compose down --remove-orphans
```

`docker compose down` stops and removes containers belonging to the project along with Compose-created project networks. `--remove-orphans` removes containers belonging to the same project that are no longer defined in the current Compose model.

Run the command from the proper Compose directory or explicitly pass `-f` and `-p`:

```bash
docker compose -f ./compose.yaml -p orders-lab down --remove-orphans
```

Before running, verify that the file and project name match the lab being torn down. Do not run `down` in an unfamiliar directory because Compose might target a different project.

### 5.1. `down` Does Not Delete Every Resource Type

By default, `docker compose down`:

- Stops and deletes service containers in the project.
- Deletes Compose-managed networks for the project, including the default network.
- Keeps named volumes.
- Keeps images.
- Does not delete external networks or external volumes.
- Does not delete data in host bind mounts.

This behavior is helpful when data must be retained to continue the lab or inspect results after class.

### 5.2. Delete Volumes Only After Confirming Data Is Unneeded

```bash
docker compose down -v
```

The `-v` flag tells Compose to delete named volumes declared in the project and anonymous volumes attached to containers. External volumes are not deleted. This can erase database data and uploads; use it only when volumes belong to a disposable lab, data can be discarded, and the exact project is confirmed.

To keep the database for the next session, run `docker compose down` without `-v`. Record retained volume names so learners know the data remains.

### 5.3. External Networks and Volumes

Compose does not delete resources declared `external: true` because they lie outside the project lifecycle. If a lab creates separate external resources, clean them up with appropriate commands after confirming no other project uses them.

Never delete shared networks or volumes simply because the current lab has finished. An external resource may be shared across multiple projects.

## 6. Reclaiming Containers Created with the Docker CLI

If containers were created via `docker run`, list them first:

```bash
docker ps -a --filter label=lab=container-basics-01
```

Once the right container is confirmed:

```bash
docker stop cleanup-lab-web
docker rm cleanup-lab-web
```

If the container is already stopped, `docker rm` deletes it directly. For multiple containers, pass verified IDs rather than running a blanket deletion command.

You can filter by label to stop/remove the exact group:

```bash
docker stop $(docker ps -q --filter label=lab=container-basics-01)
docker rm $(docker ps -aq --filter label=lab=container-basics-01)
```

These command substitutions suit Unix-like shells when empty lists are handled carefully. In PowerShell, retrieve the list explicitly and check it before calling `docker stop`/`docker rm`, for example:

```powershell
$ids = docker ps -aq --filter "label=lab=container-basics-01"
if ($ids) {
  docker rm -f $ids
}
```

`docker rm -f` sends a kill signal and immediately removes the container; use it only when skipping graceful shutdown is acceptable or the container is already stopped. For stateful applications, prefer a normal `stop` first.

## 7. Handling Volumes and Bind Mounts

Volumes carry the highest risk of data loss during cleanup.

### 7.1. Listing and Inspecting Volumes

```bash
docker volume ls
docker volume inspect orders-lab_db-data
```

Check:

- Volume name and driver.
- Labels/project if present.
- Docker-managed mountpoint.
- Which containers have the volume attached.
- Whether data must be kept for the lesson or next run.

Do not directly access or edit files inside Docker Desktop VM storage without proper guidance. Use the application or a helper container to back up/export data.

### 7.2. Deleting a Specific Named Volume

Only after confirming the volume belongs to the lab and data does not need to be kept:

```bash
docker volume rm orders-lab_cache
```

If the volume is in use by a container, Docker will refuse deletion. Do not try to force deletion while workloads still depend on it; identify the owning container and stop the right project first.

### 7.3. Bind Mounts Are Not Automatically Deleted by Docker

Example:

```yaml
volumes:
  - ./lab-output:/output
```

The `lab-output` folder is a directory on the host. `docker compose down` does not delete its contents. To reclaim it, delete only the output folder created by the lab after confirming it contains no deliverables or user data.

Never delete a source repository directory simply because it was bind-mounted into a container.

### 7.4. Anonymous Volumes

Anonymous volumes have non-memorable names and can linger after container deletion. Use `docker inspect` to view container mounts before deleting. If data must be kept, copy/export it first. If it is temporary data with confirmed ownership, delete the specific volume or use `compose down -v` in the right project.

## 8. Reclaiming Images and Build Cache

Images and build cache can occupy significant space, yet they may be shared across multiple containers or projects.

### 8.1. Viewing Images Before Deleting

```bash
docker image ls
docker image inspect registry.example.com/lab/orders-api:1.0
```

Images referenced by existing containers cannot usually be deleted yet. Local images may be used by other labs or kept for rollback.

### 8.2. Deleting Specific Images

```bash
docker image rm registry.example.com/lab/orders-api:1.0
```

Delete lab images only after confirming they are not needed and not referenced by other containers. If layers are shared with other images, deleting one image does not necessarily free all layer space.

### 8.3. Viewing and Reclaiming Build Cache

```bash
docker builder du
docker builder prune
```

`docker builder prune` removes cache no longer used under builder policy. Cache accelerates future builds, so it does not necessarily need to be cleared after every lab. On shared machines or builders serving multiple projects, check usage and retention first.

Buildx can manage separate builders/caches. Check the active builder and usage before pruning; cache on another builder may be unaffected by commands run on the current builder.

## 9. Using Scoped Prune Commands and Understanding Impact

Docker offers convenient prune commands, though their scope is usually broader than one Compose project.

| Command | Primary Scope | Points to Note |
|---|---|---|
| `docker container prune` | All stopped containers on the Docker Engine | May delete stopped containers from other projects |
| `docker network prune` | Networks not used by containers | May delete endpointless networks intended for future use |
| `docker image prune` | Dangling images | Keeps unused tagged images |
| `docker image prune -a` | Images not referenced by any container | May delete images needed for next runs/rollback |
| `docker volume prune` | Volumes not used by containers per Engine rules | Risk of data loss in unattached volumes |
| `docker system prune` | Stopped containers, unused networks, dangling images, and build cache | Multi-resource scope, not limited to one project |
| `docker system prune -a` | Extends image prune to all images not used by containers | May require re-pulling/rebuilding many images |
| `docker system prune --volumes` | Adds unused anonymous volumes per Engine behavior | Risk of deleting temporary data or unattached volumes |

Do not run broad prune commands as the default step after every lab on shared machines. First inventory specific resources and use `rm`/`volume rm` on confirmed names. If pruning is needed, read the confirmation prompt and verify which Engine the Docker context points to.

### 9.1. Using `docker system df` to View Disk Usage

```bash
docker system df
docker system df -v
```

Output shows image, container, local volume, and build cache usage, along with Docker-calculated reclaimable space. `RECLAIMABLE` does not mean every byte is immediately reclaimed on the host filesystem; shared layers or storage backends can affect results.

### 9.2. No Universal Dry-Run Across All Prunes

Do not assume prune commands have a dry-run mode. Use `docker ps -a`, `docker network ls`, `docker volume ls`, `docker image ls`, and `inspect` to preview objects beforehand. When confirmation prompts list counts or sizes to be deleted, read carefully before agreeing.

## 10. Verifying Ports and Processes Have Been Freed

Stopped containers stop publishing their port mappings, yet another host process may still hold the same port. Verify from the host.

### 10.1. Checking Docker Port Mappings

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port cleanup-lab-web
```

Once a container is deleted, `docker port` no longer finds it. Check the remaining container list for any host ports used in the lab.

### 10.2. Checking on a Linux Host

```bash
sudo ss -ltnp
sudo ss -lunp
```

Check a specific lab port, e.g. TCP 18080:

```bash
sudo ss -ltnp 'sport = :18080'
```

If a listener remains, identify the process/PID before acting. It may be another host service unrelated to the lab.

### 10.3. Checking on a Windows Host

In PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 18080 -ErrorAction SilentlyContinue
Get-NetUDPEndpoint -LocalPort 18080 -ErrorAction SilentlyContinue
```

If Docker Desktop uses WSL2/VM, port forwarding may pass through Desktop components. Combine checks across Docker mappings, Windows listeners, and Docker Desktop/WSL state.

### 10.4. Checking Remaining Processes

```bash
docker ps
docker top cleanup-lab-web
```

`docker top` works only while the container exists. After container deletion, check for host processes started separately by scripts/labs, such as dev servers, tunnels, proxies, or helpers. Never kill processes solely by name or port without confirming ownership.

## 11. Verifying CPU, RAM, and Storage Have Been Returned

### 11.1. Container State

```bash
docker ps -a
docker stats --no-stream
```

Deleted containers no longer appear in the listing. `docker stats` displays resource usage for remaining running containers; the absence of lab containers is a positive indicator, though non-Docker processes must still be checked.

### 11.2. Docker Storage

```bash
docker system df -v
docker volume ls
docker image ls
docker builder du
```

Compare before and after the lab if a baseline exists. Confirm which volumes were kept, which images were removed, and whether cache was pruned as intended.

### 11.3. Host and Docker Desktop Disk

On Linux, check:

```bash
df -h
du -sh ./lab-output
```

On Windows:

```powershell
Get-PSDrive -PSProvider FileSystem
```

On macOS:

```bash
df -h
```

With Docker Desktop, Docker Engine stores data inside a VM disk image. Deleting images/containers/volumes increases available space inside Docker, though the host disk image file does not necessarily shrink immediately. Sparse disk behavior, compaction, and storage paths vary by platform/version. Never manually delete Docker Desktop disk images or internal directories to force space reclamation.

### 11.4. VM CPU and RAM

When containers stop/are deleted, their processes and most memory return to the kernel/VM. The Docker Desktop VM may retain some memory/disk allocation for cache or runtime. Thus, host RAM metrics do not necessarily drop by the exact last memory usage of the container. Confirm containers/processes stopped and monitor resources per Desktop management mechanisms.

## 12. Reclaiming Resources in Docker Desktop Environments

Docker Desktop adds a Linux VM/WSL2 layer, so verify both Docker Engine state and host integration.

Verification workflow:

1. Run `docker compose down` for the exact project.
2. Check `docker ps -a`, `docker network ls`, `docker volume ls`.
3. Check port listeners on Windows/macOS.
4. Check for remaining dev server processes or terminal tasks on host/WSL.
5. Run `docker system df` to inspect remaining images/cache/volumes.
6. Shut down WSL distributions or the VM only after confirming no other workloads use them.

On Windows, `wsl --list --running` helps identify active distributions. Do not run `wsl --shutdown` as a default cleanup step if other projects or Docker Desktop services still rely on WSL.

On macOS, quit Docker Desktop or stop the VM only after all required containers/projects have finished. Closing a terminal window does not guarantee background processes stopped.

## 13. Preserving Learning Artifacts Before Cleanup

Before deleting resources, classify data:

| Data | Typical Decision | How to Preserve |
|---|---|---|
| Modified source code | Keep | Commit or save patch per workflow |
| Deliverable test reports/logs | Keep | Copy/export into the exercise output folder |
| Database state for next session | Keep | Named volume or consistent backup |
| Temporary database in one-off lab | Delete after confirming | `compose down -v` on exact project or delete specific volume |
| Container writable layer | Usually reclaim | Copy needed files out before deleting |
| Image reused in later lessons | Keep | Record tag/digest and do not prune |
| Build cache | Depends on space and need | Keep valuable cache or selectively prune |
| Bind mount source directory | Keep | Do not delete repo; clean only identified temp output files |

If logs must be saved, capture them before deleting the container:

```bash
docker logs --timestamps cleanup-lab-web > ./lab-output/container.log
```

Output paths must reside in a prepared, writable directory. Never store secrets, tokens, or personal data inside submitted logs.

## 14. Sample Cleanup Workflow for a Compose Lab

Suppose a lab has `api`, `db`, a default network, and named volume `db-data`. The goal is to remove containers/networks while keeping the database for the next class session.

### Step 1: Inventory

```bash
docker compose -p orders-lab ps -a
docker network ls
docker volume ls
docker system df
```

Record containers, networks, and volumes belonging to `orders-lab`. Identify which volumes must be retained.

### Step 2: Save Required Deliverables

```bash
mkdir -p ./lab-output
docker compose -p orders-lab logs --timestamps > ./lab-output/compose.log
```

If test reports or output files sit inside a container, copy them to the designated directory before deletion.

### Step 3: Stop and Remove Project Containers/Networks

```bash
docker compose -p orders-lab down --remove-orphans
```

Do not pass `-v` because `db-data` must be retained.

### Step 4: Verify Volumes and Containers

```bash
docker compose -p orders-lab ps -a
docker volume inspect orders-lab_db-data
docker network ls
```

Confirm project containers are gone, the project network is gone if Compose-managed, and volume `orders-lab_db-data` still exists.

### Step 5: Record State

Clearly note: containers/networks reclaimed; database volume intentionally retained; images and build cache retained for reuse. Do not claim all resources were deleted if volumes/images remain intentionally kept.

## 15. Sample Cleanup Workflow for a Disposable Lab

If all data is temporary and nothing needs to be kept:

```bash
docker compose -p disposable-lab ps -a
docker compose -p disposable-lab down --remove-orphans -v
```

Then verify:

```bash
docker ps -a --filter label=com.docker.compose.project=disposable-lab
docker network ls
docker volume ls
```

`down -v` deletes only Compose-managed project volumes per Compose rules; it does not delete external volumes, bind mount folders, or all images/cache. If lab-built images should be deleted, inspect and remove specific images after confirming no other containers/projects use them.

## 16. Cleanup Verification Evidence

A lab exercise should conclude with a brief cleanup record containing:

| Item | Evidence |
|---|---|
| Containers | `docker ps -a` shows no containers for the lab project/label |
| Networks | Temporary network deleted or shared network explicitly noted as kept |
| Volumes | Volume deleted or intentionally recorded as retained |
| Images | Temporary images deleted or kept for reuse/rollback |
| Build cache | Before/after usage or decision to retain cache |
| Host ports | No remaining lab Docker mappings; other listeners identified |
| Processes | No remaining non-Docker lab processes |
| Storage | `docker system df` and output/host usage recorded |
| Learning outputs | Logs/reports/source saved in the right place |

Example cleanup record:

```text
Lab: container-basics-01
Compose project: orders-lab
Containers: removed
Project network: removed
Database volume: retained for next exercise
Temporary output: exported to ./lab-output
Images: retained for reuse
Build cache: retained
Published port 18080: released by lab container
Host processes: no remaining lab process found
Verification: docker ps/network/volume/system df checked
```

The record must reflect actual verification results. Never mark "all resources removed" when volumes, images, or cache are intentionally retained.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Volume still present after `docker compose down` | Compose preserves named volumes by default | Inspect volume and decide deliberately to keep or delete |
| Stopped containers still appear in `docker ps -a` | `stop` does not remove containers | Remove exact containers via `compose down` or `docker rm` |
| Port still in use | Host process or another container holds listener | Check `docker ps` and `ss`/PowerShell listeners before acting |
| Network still exists | External/shared network or endpoints remain | Inspect network, labels, and container attachments |
| Volume cannot be deleted | A container still has the volume attached | Find owning container, stop the right workload, retry |
| Host disk usage does not drop after image deletion | Shared layers, cache, or uncompacted Docker Desktop disk image | Check `docker system df`; check Desktop disk reclaim mechanisms |
| Host CPU/RAM stays high | Non-Docker processes, WSL/VM, or other services still running | Inspect host processes and remaining workloads |
| `docker system prune` deleted more than expected | Command applies engine-wide, not scoped to one Compose project | Inventory beforehand; avoid broad prunes on shared hosts |
| Deliverable logs lost after `rm` | Logs/outputs were not exported before deletion | Collect logs and artifacts prior to cleanup |
| Database data lost after `down -v` | Named volumes deleted due to `-v` flag | Restore from backup if available; classify volumes before cleanup next time |
| WSL still running after lab | Distribution or Docker Desktop has other workloads | Verify workloads before shutting down WSL/VM |

## 18. End-of-Lab Teardown Checklist

**Before Cleanup**

- Confirm exact Compose project or lab labels.
- List related containers, networks, volumes, images, ports, and processes.
- Distinguish data to keep from data eligible for deletion.
- Export deliverable logs, test reports, and output files.
- Check whether other projects share networks/volumes/images.

**During Cleanup**

- Stop producers/workers and drain workloads.
- Stop containers with an appropriate grace period.
- Delete containers and networks for the exact project.
- Delete volumes only after confirming data does not need to be kept.
- Selectively delete images/cache based on ownership and retention.
- Avoid engine-wide pruning by default on shared machines.

**After Cleanup**

- Check `docker ps -a` and the Compose project.
- Inspect remaining networks/volumes/images and reasons for keeping them.
- Confirm host ports are no longer held by the lab.
- Confirm non-Docker lab processes have stopped.
- Check Docker disk usage and host resources.
- Write the cleanup record and store learning artifacts.

## 19. Operational Principles

- Every lab should have clear project names, labels, and resource naming conventions.
- Inventory and confirm ownership before deleting.
- Stop applications in dependency order, prioritizing graceful shutdown.
- Use `docker compose down` to reclaim containers/networks of the exact project.
- Understand that `down -v` can erase volume data.
- Distinguish named volumes, anonymous volumes, and bind mounts.
- Delete images and build cache as needed; consider shared layers and reusability.
- Use broad pruning only after inventorying the entire Docker Engine intentionally.
- Verify ports, processes, networks, volumes, disk, CPU, and RAM after cleanup.
- Preserve deliverable logs/outputs before deleting containers.
- Explicitly document both reclaimed resources and retained resources.

## 20. Conclusion

Wrapping up a container lab requires a repeatable workflow: inventory and confirm ownership, classify data, stop workloads in a controlled manner, reclaim containers/networks, make explicit decisions for volumes/images/cache, and verify processes, ports, and storage. `docker compose down` is the right starting point for Compose-managed project resources; `down -v` should only be used once volume data is confirmed disposable. Prune commands operate broadly and require caution on shared hosts.

Cleanup is considered complete only when evidence shows temporary resources have been reclaimed as intended, retained data remains safe, and no unexpected lab processes or ports remain. Recording a cleanup summary lets learners prove environment state, resume future lab sessions smoothly, and avoid disrupting other projects.
