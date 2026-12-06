# Reading Disk Usage Reports with `docker system df`

## 1. Purpose and Scope

Docker stores multiple types of data while building and operating containers: images, shared layers, container writable layers, volumes, and build cache. When disk space decreases, operators need to know which components are occupying space, which parts are still in use, and which parts can be reclaimed. The **docker system df** command provides an overview report of the disk space managed by the Docker daemon.

Reading the report properly helps avoid two common mistakes: adding up image sizes as if every layer were independent, or deleting volumes/caches solely because the report shows they occupy significant space. An image may share many layers with other images; a volume may hold a database or user files; build cache may shorten build times. The reclaimable figure is an estimate of what can be reclaimed based on current reference relationships, not an automatic recommendation to delete.

This lesson belongs to the chapter **Resource Maintenance and Keeping the Practice Environment Stable** of the module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. The module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Disk usage reporting is an important observability tool for keeping the container environment stable and planning controlled cleanup.

After this lesson, learners can:

- Run `docker system df` and interpret the `TOTAL`, `ACTIVE`, `SIZE`, and `RECLAIMABLE` columns.
- Read detailed reports using `docker system df -v`.
- Distinguish image size, shared size, unique size, and container writable layers.
- Understand how Docker calculates volume and build cache space.
- Identify why the sum of image sizes does not equal actual disk usage on disk.
- Distinguish disk space managed by the Docker daemon from total host disk space.
- Cross-reference reports with `docker ps`, `docker image ls`, `docker volume ls`, `docker builder du`, and `df`.
- Assess risks before pruning images, containers, volumes, or build cache.
- Establish a safe disk usage monitoring and space reclamation workflow.

## 2. What Is `docker system df` Used For?

### 2.1. Reporting Space Managed by Docker

Run:

~~~bash
docker system df
~~~

The command displays the amount of space the Docker daemon accounts for across main object groups:

- **Images:** images and associated layer data.
- **Containers:** container data, especially the writable layer.
- **Local Volumes:** volumes managed by Docker using the local volume driver.
- **Build Cache:** cache created during image builds.

This is a report from the Docker Engine that the CLI is currently connected to. If the Docker CLI uses a remote context, the output describes the remote daemon rather than the machine running the CLI. Before analyzing, confirm the target Docker context and daemon.

### 2.2. Not a Tool for Measuring the Entire Disk

`docker system df` does not replace `df -h` or host filesystem monitoring tools. It focuses on Docker-managed data and how Docker classifies objects.

Some data may fall outside the report's scope or be managed through separate mechanisms:

- User-selected bind mount directories on the host.
- Data on external storage backends outside Docker.
- Overall filesystem space, metadata, and OS-reserved space.
- Log files or auxiliary data depending on the logging driver, configuration, and version.
- Data residing inside a Docker Desktop VM or separate runtime environment, depending on the platform.

Therefore, use `docker system df` to understand Docker resources, then cross-reference it with the host's filesystem and storage status.

### 2.3. Reports Reflect the Current Daemon

If a machine has multiple Docker contexts, each context may point to a different daemon and storage area. Check:

~~~bash
docker context show
docker context ls
docker info --format '{{.DockerRootDir}}'
docker version
~~~

`DockerRootDir` shows the daemon's configured data directory on the host. With Docker Desktop, this path may reside inside the Desktop-managed Linux/VM environment rather than directly on Windows or macOS.

Do not switch contexts to another daemon and compare numbers as if they belonged to the same data store.

## 3. Reading the Summary Report

### 3.1. Example Output

An illustrative report might look like:

~~~text
TYPE            TOTAL     ACTIVE    SIZE        RECLAIMABLE
Images          12        5         4.8GB       2.1GB (43%)
Containers      7         3         420MB       85MB (20%)
Local Volumes   6         4         1.7GB       300MB (17%)
Build Cache     18        0         2.4GB       2.4GB
~~~

The numbers above are only for illustrating how to read the report, not results from an actual daemon. Column names and display formatting may vary by Docker CLI version.

### 3.2. Column Meanings

| Column | Meaning |
|---|---|
| TYPE | Docker object group being summarized |
| TOTAL | Total number of objects recorded by the daemon in the group |
| ACTIVE | Number of objects currently in use or referenced according to the group's rules |
| SIZE | Disk space Docker calculates for the object group |
| RECLAIMABLE | Estimated space Docker could reclaim if unneeded objects are deleted |

`ACTIVE` does not carry the same operational meaning for every group. For images, an image referenced by a container may be considered active even if that container is stopped. For volumes, check whether the volume has associated containers. For build cache, usage status depends on cache records and the builder.

### 3.3. How to Read Quickly

Read in order:

1. Identify the group with the largest `SIZE`.
2. Compare `ACTIVE` with `TOTAL` to understand how many objects are referenced.
3. Review `RECLAIMABLE` to estimate how much can be reclaimed.
4. Open the detailed report with `-v` to identify specific objects.
5. Cross-reference with workloads and retention policies before deleting.

Do not choose a group to delete based solely on `SIZE`. A large volume may be a production database; a large image may be the only running image; a large build cache may save significant CI time.

## 4. Viewing the Detailed Report with `-v`

### 4.1. Syntax

~~~bash
docker system df -v
~~~

The `-v` or `--verbose` option displays greater detail per group, typically covering images, containers, volumes, and build cache.

The detailed report answers questions such as:

- Which image repository/tag occupies the most space?
- How much image space is shared with other images?
- Which container has a large writable layer?
- Which volume is linked to containers and what is its size?
- Which build cache records are large, recently used, or unused for a long time?

### 4.2. Using the Detailed Report to Find Root Causes

If Images occupies a lot of space, inspect shared/unique sizes and referencing containers. If Containers occupies a lot, look for abnormally growing writable layers. If Volumes occupies a lot, identify the data owner and backups. If Build Cache occupies a lot, check which builder owns the cache and whether it needs to be kept for CI.

A group with a large `SIZE` is not necessarily safe to clean up. The detailed report is a scoping step; reclamation decisions must be based on the role and lifecycle of the data.

## 5. Understanding Image Size: `SIZE`, `SHARED SIZE`, and `UNIQUE SIZE`

### 5.1. Images Consist of Layers

An image is composed of multiple layers. A new image can reuse existing layers from a base image or another image. Docker stores layers by content and can share the same layer across multiple images.

~~~mermaid
flowchart TD
    A["Image api:v2"] --> B["Application layer api:v2"]
    B --> C["Shared runtime layer"]
    D["Image worker:v1"] --> E["Application layer worker:v1"]
    E --> C
    F["Image nginx"] --> G["Nginx layer"]
    G --> H["Shared Alpine layer"]
~~~

The diagram illustrates layer sharing relationships. In practice, layers are shared when their content and corresponding digests match; two layers that only share a name or base tag are not necessarily the same layer.

### 5.2. `SIZE`

In the Images detail section, `SIZE` typically represents the image size as reported by Docker, which can be the combined virtual size of the image's layers. It is not necessarily the independent number of additional bytes that image occupies on the filesystem.

If two images share a 500 MB layer, adding the `SIZE` of both may count that layer twice. Therefore, do not sum the `SIZE` column across all images to infer unique physical disk usage.

### 5.3. `SHARED SIZE`

`SHARED SIZE` is the portion of the image's size shared with other images in the Docker store. Shared layers must still be retained if other images reference them.

A layer appearing in multiple images is not multiplied into independent copies just because there are multiple tags. Deleting a tag or image does not necessarily reclaim a layer if another image still needs it.

### 5.4. `UNIQUE SIZE`

`UNIQUE SIZE` is the portion of the image's size exclusive to that image and not shared with other images as calculated by Docker at reporting time. This helps show how much dedicated data that image adds.

However, unique size does not mean that exact entire amount is guaranteed to be reclaimed immediately upon deleting the tag. The image may still be referenced by a container; layers may still be used by other objects or affected by storage mechanisms and metadata.

### 5.5. Example of Shared Size Calculation

Suppose:

| Image | SIZE | SHARED SIZE | UNIQUE SIZE |
|---|---:|---:|---:|
| api:v1 | 1.2 GB | 800 MB | 400 MB |
| api:v2 | 1.3 GB | 800 MB | 500 MB |
| worker:v1 | 950 MB | 600 MB | 350 MB |

You cannot add 1.2 + 1.3 + 0.95 GB and conclude the daemon uses 3.45 GB for these three images. Shared sizes are referenced multiple times. Docker accounts for total space by stored layers/objects, not by independently summing `SIZE` across rows.

### 5.6. Tags and Image IDs

Multiple tags can point to the same image ID. One image can have multiple `repository:tag` names, but adding tags does not create a new set of layers. Use:

~~~bash
docker image ls --digests
docker image inspect api:v2
~~~

to view tags, digests, and metadata. When analyzing, distinguish tags, image IDs, manifest digests, and layer digests; they represent different reference levels.

## 6. Understanding Container Size

### 6.1. Containers Have Their Own Writable Layer

When creating a container from an image, Docker creates a writable layer for that container. Files created or modified inside the container filesystem can cause this layer to grow.

The Containers section in `docker system df -v` typically lists:

| Field | Meaning |
|---|---|
| CONTAINER ID | Container ID |
| IMAGE | Image the container was created from |
| COMMAND | Main command |
| LOCAL VOLUMES | Number of associated local volumes as reported |
| SIZE | Size of the container's writable layer |
| CREATED | Creation time |
| STATUS | Container status |
| NAMES | Container name |

### 6.2. Container `SIZE` Is Not Total Data Visible to the Application

A container sees a unified filesystem from image layers, the writable layer, and mounts. The `SIZE` column in the container report focuses on the writable layer, not the sum of the image plus volumes.

If an application writes to a named volume or bind mount, that data is not counted as part of the container's writable layer. If an application mistakenly writes to `/var/lib/app` without a mount, the writable layer can grow rapidly.

### 6.3. Cross-Referencing with `docker ps -s`

~~~bash
docker ps -s
~~~

Depending on the version and container state, this command displays the writable layer size and virtual size. Virtual size includes the base image data plus the writable layer as presented by Docker; it is not separate physical disk space to be added again.

You can inspect a specific container in detail:

~~~bash
docker inspect api
docker diff api
~~~

`docker diff` shows files added, changed, or deleted in the writable layer. This is a way to find applications unexpectedly writing logs, caches, or large data into the container filesystem.

### 6.4. A Large Writable Layer Is a Signal to Investigate

Common causes include:

- The application writes logs to files inside the container instead of stdout/stderr.
- Uploaded files or business data are not mounted on a volume.
- Unbounded caches or caches not cleaned up by TTL.
- Leftover temporary files and build artifacts.
- Processes writing dumps or core files.
- The application creating new files on every run without deleting old ones.

Do not delete a container just to reduce `SIZE` before determining whether data in the writable layer needs to be kept. If the data needs to persist, back it up and move it to an appropriate volume or storage before recreating the container.

## 7. Understanding Volume Size

### 7.1. Volumes Have a Lifecycle Independent of Containers

Named volumes are managed by Docker and can persist across container deletion and recreation. Volumes typically hold databases, uploaded files, or application data that must be retained.

In the verbose report, the Local Volumes section may display:

| Field | Meaning |
|---|---|
| VOLUME NAME | Volume name |
| LINKS | Number of containers currently linked to the volume as reported |
| SIZE | Volume size Docker can determine |

### 7.2. `LINKS` Is Not the Number of Writing Processes

`LINKS` describes the relationship between volumes and containers, not how many processes currently have files open or are writing data. A container may be stopped yet still configured with the volume attached. Therefore, cross-reference the container list and actual mounts.

### 7.3. Volume Size Depends on Driver and Environment

Volume reporting is typically most useful for local volumes that Docker can measure. For volume driver plugins, network filesystems, or external backends, size may not be fully reported or may be calculated differently.

For bind mounts, the source is a host path managed by the operator. Bind mount contents are not treated as a local Docker volume for `docker system df` to summarize in the same way. Use `du`, `df`, or storage backend tools to inspect the source.

### 7.4. A Large Volume Does Not Mean Junk

A volume may contain databases, backups, uploads, queue data, or data required for retention. Before deleting:

1. Identify which service/project owns the volume.
2. Confirm whether any container uses or will reuse it.
3. Review the data and retention policy.
4. Confirm backups can be restored.
5. Delete only according to an approved data management process.

Do not use `docker volume prune` as an unchecked periodic cleanup operation. A volume not attached to a container at the moment of pruning may still contain data needed for later recovery.

## 8. Understanding Build Cache

### 8.1. Cache Makes Builds Faster

Docker BuildKit stores the results of build steps to reuse when the corresponding inputs and configuration have not changed. Cache may contain:

- Results of `RUN` commands.
- Layers created from `COPY` or `ADD`.
- Cache mounts for package managers or compilers.
- Intermediate build results.
- Cache records managed by the builder.

Build cache can grow over time, especially when CI builds many different branches, commits, platforms, or targets.

### 8.2. Build Cache Is Not a Running Image

Cache serves the build process and is not necessarily the content of the final image. Deleting cache can cause subsequent builds to re-download dependencies or re-run expensive steps. It normally does not delete images already pushed to a registry or running containers.

### 8.3. Reading Build Cache in the Report

The summary Build Cache section shows the total number of records, records in use as calculated by the builder, `SIZE`, and `RECLAIMABLE`. With the verbose report, you may see:

- Cache record ID.
- `CACHE TYPE`.
- `SIZE`.
- `CREATED`.
- `LAST USED`.
- `USAGE`.
- `SHARED`.

Field names and details depend on the BuildKit/builder version. Cache may be shared or referenced by multiple build records; do not mechanically sum rows when sharing relationships exist.

### 8.4. Viewing Builder Cache Usage

~~~bash
docker builder du
~~~

For a specific Buildx builder:

~~~bash
docker buildx du
docker buildx ls
docker buildx inspect --bootstrap
~~~

These commands let you inspect cache for the currently selected builder. If an organization has multiple builders or remote builders, usage and cache lifecycles may differ. Identify the right builder before pruning.

## 9. Understanding `RECLAIMABLE`

### 9.1. Reclaimable Is an Estimate Based on Reference Relationships

`RECLAIMABLE` indicates the space Docker estimates can be reclaimed if objects no longer needed under reference rules are deleted. This figure is not a guarantee that deleting a specific object will immediately free that exact number of bytes.

Shared layers, containers referencing images, volumes linked to containers, and in-use cache records all affect reclaimability.

### 9.2. Example with Images Sharing Layers

Suppose two images both reference a base layer. Deleting the first image cannot reclaim the base layer if the second image still needs it. Only unreferenced data can be freed.

This explains why:

- `docker image rm` may remove a tag while freeing very little space.
- Deleting one image does not change the `SIZE` of remaining images in a simple linear way.
- `RECLAIMABLE` in the report does not necessarily equal the sum of `UNIQUE SIZE` values seen by the user.
- A container referencing an image can prevent that image from being deleted.

### 9.3. Reclaimable Volumes Must Be Reviewed Carefully

A volume with no linked containers may be considered reclaimable, yet it may still contain essential data. Docker does not know the business meaning of the data. Having no links only describes the current relationship, not that the volume is worthless.

### 9.4. Reclaimable Cache Depends on the Builder

Old cache may not have been used in recent builds yet still be helpful when returning to an earlier branch, release, or target. Deleting cache can reduce disk usage immediately while increasing build time and network downloads on the next run.

Set cache retention based on release cycles, storage capacity, build cost, and the ability to fetch dependencies from registries.

## 10. Distinguishing Docker Space from Host Disk Space

### 10.1. Cross-Referencing with `df`

On a Linux host:

~~~bash
df -h
df -h "$(docker info --format '{{.DockerRootDir}}')"
~~~

The first command shows filesystem space; the second checks the filesystem containing the Docker root directory if the path is accessible from the host. With Docker Desktop or a remote daemon, the daemon path may not exist directly on the client machine.

### 10.2. Checking the Docker Root Directory

You can check:

~~~bash
docker info --format '{{.DockerRootDir}}'
~~~

On Linux, Docker root is commonly under `/var/lib/docker`, though it can be configured differently or use a newer storage layout. Do not assume a fixed path.

### 10.3. Bind Mounts Fall Outside Volume Measurement

For example, a container mounting a directory:

~~~bash
docker run -d \
  --name web \
  --mount type=bind,source=/srv/web-data,target=/var/lib/web \
  nginx:alpine
~~~

Data in `/srv/web-data` resides on the host. To measure it:

~~~bash
du -sh /srv/web-data
df -h /srv/web-data
~~~

Bind mount source data can occupy most of a disk even though the Local Volumes section of `docker system df` does not show it as a local Docker volume.

### 10.4. Container Logs and Storage Backends

Container logs depend on the logging driver and rotation configuration. Some drivers store logs locally on the host; others forward logs to external systems. If the host runs out of disk space but `docker system df` does not explain the full usage, inspect logs, journals, the Docker Desktop disk image, containerd snapshotters, and related storage backends.

Do not manually delete files inside the Docker root or overlay storage directories while the daemon is running. Use the Docker CLI, logging driver settings, and appropriate storage management tools to avoid corrupting metadata or container filesystems.

## 11. Workflow for Reading Disk Usage Reports

You can follow this sequence:

### Step 1: Confirm the Right Daemon

~~~bash
docker context show
docker info --format '{{.Name}} {{.DockerRootDir}}'
docker version
~~~

Record the daemon being inspected, the host, and the Docker root directory.

### Step 2: Obtain the Summary Report

~~~bash
docker system df
~~~

Record `TOTAL`, `ACTIVE`, `SIZE`, and `RECLAIMABLE` for Images, Containers, Local Volumes, and Build Cache. When comparing over time, save results with the timestamp and context.

### Step 3: Obtain the Detailed Report

~~~bash
docker system df -v
~~~

Look for images with large unique size, containers with large writable layers, large volumes, and old cache. Do not delete anything in this step.

### Step 4: Cross-Reference Images

~~~bash
docker image ls
docker image ls --digests
docker ps -a --size
~~~

Identify duplicate tags, unused images, referencing containers, and abnormal writable layers.

### Step 5: Cross-Reference Volumes

~~~bash
docker volume ls
docker volume inspect app-data
docker inspect api --format '{{json .Mounts}}'
~~~

Identify which workload owns each volume, source/destination, whether data must be retained, and current backup status.

### Step 6: Cross-Reference Build Cache

~~~bash
docker builder du
docker buildx ls
docker buildx du
~~~

Identify the builder in use, cache records, last used time, and impact if deleted.

### Step 7: Cross-Reference Host Filesystems

~~~bash
df -h
docker info --format '{{.DockerRootDir}}'
~~~

If the Docker root is directly accessible, check the corresponding filesystem. Measure bind mounts, logs, and external storage with separate tools.

### Step 8: Plan Reclamation

Classify each object as:

- Keep because it is actively used by a workload.
- Keep according to retention or rollback policy.
- Eligible for deletion after owner confirmation.
- Needs backup/migration before deletion.
- Needs further investigation because the report does not account for the disk usage.

## 12. Prune Commands and Their Effects

### 12.1. Image Prune

~~~bash
docker image prune
~~~

By default, this command removes dangling images as defined by Docker. To remove all images not referenced by any container:

~~~bash
docker image prune -a
~~~

The `-a` option has a broader scope and may delete images needed for rollback or upcoming deployments if no container currently references them. Check tags/digests and the registry first.

### 12.2. Container Prune

~~~bash
docker container prune
~~~

This command deletes stopped containers. Each container's writable layer is deleted along with the container. If data inside that layer needs to be preserved, back it up or move it beforehand.

### 12.3. Volume Prune

~~~bash
docker volume prune
~~~

This command deletes volumes not used by containers according to Docker's prune rules. A volume not currently attached may still contain backups or data from a paused workload. Verify ownership and retention before running it.

### 12.4. Build Cache Prune

~~~bash
docker builder prune
~~~

You can use age filters or appropriate options to limit which cache is deleted. With Buildx, select the right builder before cleaning cache. Deleted cache can be rebuilt, though the next build may be slower.

### 12.5. System Prune

~~~bash
docker system prune
~~~

This combined command removes unused objects within Docker's default scope, usually stopped containers, unused networks, dangling images, and unneeded build cache. The `-a` option expands image scope; `--volumes` can include unused volumes in deletion.

Do not run `docker system prune -a --volumes` as an unchecked routine operation. It can delete rollback images, stopped containers holding writable layer data, build cache, and unattached volumes.

## 13. Analyzing Practical Scenarios

### 13.1. Large Images `SIZE` but Small `RECLAIMABLE`

Possible causes:

- Many images are referenced by containers.
- Layers are shared across multiple images.
- Most space belongs to layers still needed.
- Only a small number of objects are unreferenced.

Action: view the verbose report, identify old images, referencing containers, and unique layers. Remove unneeded tags per release policy; do not try to manually delete shared layers.

### 13.2. Containers `SIZE` Continuously Growing

Possible causes:

- Application writing logs to files in the writable layer.
- Uploaded files without a mounted volume.
- Caches or temporary files without retention.
- Processes generating large dumps or artifacts.

Action: use `docker ps -s`, `docker diff`, and application logs to locate the path. Move persistent data to volumes or external storage; configure log rotation and proper cache cleanup policies.

### 13.3. Volumes Occupying Significant Space

Possible causes:

- Database growing with business data.
- Old backups stored inside the volume.
- Uploads without retention.
- Old volumes with no remaining linked containers.
- Forgotten test environment volumes.

Action: inspect the volume, identify the owner, and verify backups and retention. Move backups to independent storage or expire old data per policy. Do not delete volumes based solely on `LINKS` being 0.

### 13.4. Build Cache Growing Rapidly

Possible causes:

- CI building on every commit or branch.
- Building multiple architectures and targets.
- Cache without retention.
- Dockerfiles causing frequent cache invalidation.
- Remote builders retaining cache for long periods.

Action: check `docker builder du` or `docker buildx du`, set retention, optimize Dockerfiles and cache mounts, and prune only old cache on the specific builder.

### 13.5. `df` Reports Nearly Full, but `docker system df` Is Not Large

Possible causes:

- Large bind mount data.
- Container logs or system journals.
- Docker Desktop VM data.
- Storage driver/containerd metadata.
- Deleted files still held open by processes.
- Non-Docker applications writing to the same filesystem.

Action: identify the full filesystem with `df -h`, locate large directories with appropriate OS tools, and inspect logging drivers and backends. Do not assume `docker system df` accounts for all host disk usage.

## 14. Example of Reading a Verbose Report

Suppose a hypothetical report shows:

~~~text
Images space usage:

REPOSITORY       TAG      IMAGE ID      CREATED        SIZE      SHARED SIZE   UNIQUE SIZE   CONTAINERS
orders-api       2.0      abc123        2 days ago     1.1GB     650MB         450MB         2
orders-api       1.9      def456        30 days ago    1.0GB     650MB         350MB         0
orders-worker    2.0      ghi789        2 days ago     900MB     600MB         300MB         1

Containers space usage:

CONTAINER ID   IMAGE          SIZE
111aaa         orders-api:2.0  120MB
222bbb         orders-api:2.0  8MB

Local Volumes space usage:

VOLUME NAME        LINKS   SIZE
orders_db-data     1       12GB
orders_uploads     2       4GB
old_test_data      0       700MB

Build cache usage:

ID          CACHE TYPE   SIZE     LAST USED
cache-a     regular      1.2GB    10 days ago
cache-b     source.local 400MB    2 hours ago
~~~

Conclusions you can draw:

- `orders-api:1.9` has no referencing containers at report time; confirm whether it is needed for rollback before deleting.
- `orders-api:2.0` and `orders-worker:2.0` share part of their layers, so do not sum `SIZE` to estimate independent space.
- Container `111aaa` has a 120 MB writable layer; check which files were written into the layer.
- `orders_db-data` and `orders_uploads` are large linked volumes; they are not candidates for automatic cleanup.
- `old_test_data` has no links, yet still requires owner and retention confirmation before deletion.
- `cache-a` has not been used for a while and can be evaluated for pruning per policy, whereas `cache-b` was used recently.

Numbers and names in this example are completely hypothetical. Detailed column layouts may differ by Docker version.

## 15. Planning Capacity Management

### 15.1. Tracking Trends Over Time

A single `docker system df` run is just a snapshot. To understand growth rates, collect periodically:

- Total space by group.
- Docker root filesystem usage.
- Number of new images/tags per day.
- Largest writable layers.
- Rapidly growing volumes.
- Build cache per builder.
- Log and bind mount usage.

Compare using the same Docker context and units. Record sample timestamps to identify abnormal spikes.

### 15.2. Setting Alert Thresholds

Thresholds can be set per host filesystem and per data group:

- Alert when the Docker root filesystem exceeds a utilization threshold.
- Alert when a database volume grows faster than expected.
- Alert when a container writable layer exceeds normal bounds.
- Alert when build cache exceeds quota or retention.
- Alert when log storage grows continuously.

Thresholds should be based on actual capacity, growth rate, and time needed to respond. Do not apply one uniform `SIZE` threshold to all workloads.

### 15.3. Classifying Data by Retention

| Object | Suggested Policy |
|---|---|
| Current production image | Retain per release and rollback policy |
| Old release image | Retain the required number of versions |
| Stopped container | Determine stop reason and writable layer data before deleting |
| Named volume | Manage by owner, backup, and data retention |
| Anonymous volume | Verify owner, reattach, or delete per procedure |
| Build cache | Limit by builder and cache age |
| Bind mount | Manage with host filesystem/backup policies |
| Logs | Rotate, retain, and forward to centralized logging |

### 15.4. Separating Images, Data, and Cache Responsibilities

Images should contain the application and required dependencies. Business data belongs in volumes or storage services. Build cache serves build pipelines. Logs should be routed through logging drivers or stdout/stderr by design.

Separating these groups makes reports easier to interpret and prevents accidentally deleting data just to shrink image space.

## 16. Hands-On Exercise: Reading Disk Usage Reports

This lab uses Docker Engine in a lab environment. Do not run prune on a production machine or shared daemon.

### Step 1: Record Initial State

~~~bash
docker context show
docker system df
docker system df -v
df -h
~~~

Record `SIZE` and `RECLAIMABLE` for each group along with host filesystem capacity.

### Step 2: Create a Test Image and Container

~~~bash
docker pull alpine:3.21
docker run -d --name df-lab alpine:3.21 sleep 3600
docker exec df-lab sh -c 'dd if=/dev/zero of=/tmp/sample.bin bs=1M count=20'
~~~

This creates a 20 MB dummy file in the container's writable layer. Do not use real data.

### Step 3: Create a Named Volume

~~~bash
docker volume create df-lab-data
docker run --rm \
  --mount type=volume,source=df-lab-data,target=/data \
  alpine:3.21 \
  sh -c 'dd if=/dev/zero of=/data/sample.bin bs=1M count=30'
~~~

Volume data is kept separate from the temporary container's writable layer.

### Step 4: View Reports After Creating Data

~~~bash
docker system df
docker system df -v
docker ps -s
docker volume inspect df-lab-data
~~~

Observe the writable layer of `df-lab`, the `df-lab-data` volume, and related images/layers. Results may differ depending on image, storage driver, and how Docker measures space.

### Step 5: Inspect Writable Layer Changes

~~~bash
docker diff df-lab
~~~

Find `/tmp/sample.bin` in the output. This file belongs to the lab container's writable layer.

### Step 6: Clean Up Lab Resources in a Controlled Manner

~~~bash
docker rm -f df-lab
docker volume rm df-lab-data
~~~

Delete only the resources created by this lab. Then run again:

~~~bash
docker system df
~~~

Compare figures before and after. Some layers or cache may remain due to sharing or retention by the builder.

## 17. Checklist Before Reclaiming Space

Before running any prune or remove command, confirm:

- Connected to the right Docker context and daemon.
- Saved `docker system df` and `docker system df -v` reports.
- Cross-referenced Docker space with host filesystems.
- Distinguished image `SIZE`, `SHARED SIZE`, and `UNIQUE SIZE`.
- Inspected container writable layers and data to preserve.
- Identified owner and purpose of each volume.
- Critical volumes have backups with verified restore capability.
- Bind mounts and external storage backends were measured separately.
- Identified builders and cache records before pruning.
- Checked whether old images are needed for rollback.
- Understood the scope of the prune command.
- Not deleting volumes solely because `LINKS` equals 0.
- Not deleting writable layers before verifying data.
- Recorded post-reclamation usage to confirm results.

## 18. Conclusion

`docker system df` provides a snapshot of space managed by the Docker daemon across images, containers, local volumes, and build cache. `docker system df -v` drills down into individual images, writable layers, volumes, and cache records. When reading images, distinguish `SIZE`, `SHARED SIZE`, and `UNIQUE SIZE` because multiple images may share layers. For containers, `SIZE` primarily reflects the writable layer; data in volumes or bind mounts has its own lifecycle and accounting.

`RECLAIMABLE` is an estimate based on object deletability and reference relationships. It does not prove data is worthless or safe to delete. A volume with no linked containers may still hold essential data; an image with no referencing containers may still be required for rollback; old build cache may save time on the next build.

Combine Docker reports with `docker ps -s`, `docker diff`, `docker volume inspect`, cache inspection tools, and host `df`/`du`. Confirm the right daemon, owner, retention, and backups before pruning. Tracking space trends, separating images from business data, and setting clear cache/log policies will keep the container environment stable without losing critical data.
