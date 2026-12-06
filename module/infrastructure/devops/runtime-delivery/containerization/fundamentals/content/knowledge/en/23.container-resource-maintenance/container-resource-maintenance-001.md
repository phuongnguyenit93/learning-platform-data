# Inventorying Existing Containers, Images, Volumes, Networks, and Build Cache

In the chapter **Resource Maintenance and Keeping the Practice Environment Stable**, inventorying is the first step before performing Docker maintenance. A development environment or server can accumulate stopped containers, old images, unused volumes, experimental project networks, and build cache across many builds. Without knowing which resources exist, who owns them, and which components still reference them, cleanup can cause data loss or disrupt running workloads.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, containers, images, volumes, networks, and build cache have different lifecycles. A container is an instance created from an image; a volume stores persistent data; a network connects endpoints; build cache supports reusing build results. They can be shared across multiple projects and multiple deployments. Therefore, an inventory must identify the right Docker context, daemon, builder, and storage scope before classifying resources. This lesson focuses on how to gather resource states and relationships, produce a verifiable inventory, and prepare data for maintenance decisions.

## 1. Inventory Goals and Scope

A good inventory answers the following questions:

- Which daemon is the Docker CLI controlling?
- Which containers exist, and which ones are running, stopped, or restarting?
- Which images are used by containers, and which ones exist only in the local store?
- Which volumes hold data that must be kept, and which ones are no longer referenced?
- Which network belongs to which project or workload?
- Which builder holds the build cache, and how much disk space does it occupy?
- Which resources are shared across multiple containers or projects?
- Which resources have a clear owner, purpose, environment, and creation time?
- Are there resources with an unidentified owner or purpose that require further investigation?

Inventorying is not merely running a listing command. Resources must be linked to one another. For example, an image might not be used by any running container yet still be referenced by a stopped container; a volume might not currently be mounted by any container yet still contain a backup or data that must be retained; a network might have no endpoints yet still be kept for an upcoming workflow.

### 1.1. Resource Types to Inventory

| Type | Role | Key Information |
|---|---|---|
| Container | Running or previously run instance from an image | ID, name, status, image, command, timestamps, restarts, mounts, networks |
| Image | Filesystem template and metadata to create containers | Repository/tag, digest, image ID, platform, size, referencing containers |
| Volume | Stores data outside the container lifecycle | Name, driver, mountpoint, labels, referencing containers, purpose |
| Network | Connects containers to each other or external environments | Name, driver, scope, subnet, labels, endpoints |
| Build cache | Reuses layers and build results | Builder, cache record, size, last used, reclaimable |
| Builder | BuildKit environment that performs builds | Name, driver, endpoint, platforms, status |
| Context | Connection point from Docker CLI to a daemon | Name, endpoint, TLS/SSH context, and management scope |

### 1.2. Inventorying Differs from Cleanup

Commands such as `ps`, `ls`, `inspect`, `stats`, `system df`, and `buildx du` are primarily for observation. Commands like `prune`, `rm`, `rmi`, and `volume rm` can delete resources or data.

During the inventory phase:

- Collect information first.
- Determine which scope each resource belongs to.
- Check relationships and owners.
- Document what is unknown.
- Flag candidates for separate review.
- Plan cleanup only after the inventory has been reconciled.

Never use deletion commands to test whether a resource is important. One accidental volume deletion can result in unrecoverable data loss.

## 2. Identifying the Right Docker Context and Daemon

The Docker CLI can connect to multiple Docker daemons via contexts. A `docker ps` command does not inherently list all containers across every machine; it only queries the daemon that the current context points to.

### 2.1. Viewing the Current Context

~~~bash
docker context show
docker context ls
~~~

The output shows the currently selected context and all configured contexts. Context names may represent a local daemon, a remote server, or a Docker Desktop environment.

### 2.2. Viewing Context Details

~~~bash
docker context inspect
docker context inspect production
~~~

Context information may include endpoints and connection configurations. Do not share raw output if it contains internal hostnames, paths, or sensitive connection details.

### 2.3. Checking the Actual Daemon

~~~bash
docker version
docker info
~~~

Record:

- Docker client version.
- Docker server/Engine version.
- `OSType` and architecture.
- Daemon operating system.
- Storage driver.
- Cgroup version if displayed.
- Rootless mode or security options if relevant.
- `Docker Root Dir`.
- Container and image counts in the summary section.
- Daemon limits or configurations affecting observation scope.

If the CLI uses a remote context, `Docker Root Dir` belongs to the remote host. Do not infer local laptop resources from a remote daemon's output.

### 2.4. Building an Inventory per Context

If managing multiple environments, intentionally inventory each context:

~~~bash
docker --context default ps -a
docker --context staging ps -a
docker --context production ps -a
~~~

Only use identified contexts with appropriate access permissions. Record the context name in every inventory entry to avoid conflating identically named resources from different daemons.

Container names, image tags, volumes, and networks can overlap between two contexts. IDs and endpoints/contexts help distinguish them.

### 2.5. Docker Desktop and the Linux VM

On Windows or macOS, Docker Desktop typically provides a Linux VM to run Linux containers. Images, writable layers, volumes, and build cache of the Linux daemon may reside inside the VM's disk image rather than regular host directories.

When inventorying:

- Record the Docker context and daemon platform.
- Distinguish Docker VM space from host filesystem space.
- Do not infer physical disk usage from the size of a single image.
- Check Docker Desktop resource/disk settings if host and daemon capacities differ.
- Identify whether the builder runs inside Docker Desktop or on a remote endpoint.

## 3. Inventorying Containers

Containers can be running, stopped, created, restarting, or in an abnormal state. Inventorying only running containers misses many resources that still retain writable layers, metadata, and references to images/volumes/networks.

### 3.1. Listing All Containers

~~~bash
docker ps -a
~~~

Use full IDs for cross-referencing:

~~~bash
docker ps -a --no-trunc
~~~

Common fields:

- `CONTAINER ID`.
- `IMAGE`.
- `COMMAND`.
- `CREATED`.
- `STATUS`.
- `PORTS`.
- `NAMES`.

By default, `docker ps` only displays running containers. The `-a` option includes stopped containers and other states.

### 3.2. Classifying by Status

| Status | Inventory Meaning |
|---|---|
| Up/Running | Main process is running |
| Exited | Main process has terminated; container still holds metadata and writable layer |
| Created | Created but not started |
| Restarting | Runtime is attempting to restart |
| Paused | Process is paused |
| Dead | Abnormal state; runtime inspection required |

An `Exited` container does not mean it can be deleted. It might be a completed batch job, a debug container holding evidence, or a paused workload awaiting investigation.

### 3.3. Listing with Filters

Examples:

~~~bash
docker ps -a --filter status=exited
docker ps -a --filter status=running
docker ps -a --filter label=team=platform
docker ps -a --filter ancestor=nginx:alpine
~~~

Filters help narrow the list. When using label filters, understand that labels may be set on containers or images depending on the specific command and filter.

### 3.4. Customizing Display Tables

~~~bash
docker ps -a --format "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.CreatedAt}}"
~~~

You can include command or ports:

~~~bash
docker ps -a --format "table {{.Names}}\t{{.Command}}\t{{.Ports}}\t{{.Status}}"
~~~

Table output suits quick reading. For automated inventory, use the API or structured JSON output and record the Docker CLI version instead of parsing format-dependent display strings.

### 3.5. Inspecting Containers for Configuration and References

~~~bash
docker inspect api
~~~

Specific fields can be extracted individually:

~~~bash
docker inspect --format 'ID={{.Id}} Name={{.Name}} ImageID={{.Image}} Status={{.State.Status}} Created={{.Created}} RestartCount={{.RestartCount}}' api
~~~

View user, command, and working directory:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}} User={{.Config.User}} Workdir={{.Config.WorkingDir}}' api
~~~

View mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

View networks:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

`inspect` output can contain environment variables, mount paths, and internal details. Extract only needed fields and redact secrets before sharing.

### 3.6. Linking Containers to Compose Projects

Containers created by Compose usually carry labels for project, service, working directory, and configuration files. You can filter by project or service:

~~~bash
docker ps -a --filter label=com.docker.compose.project=catalog
docker ps -a --filter label=com.docker.compose.service=api
~~~

Inside the project directory:

~~~bash
docker compose ps --all
~~~

Record the project name and service name to know which stack the container belongs to. A service may have multiple replicas or leftover containers after recreation.

### 3.7. Checking Stopped Containers That Still Hold Data

Stopped containers still have their own writable layer. If an application wrote data to the container filesystem instead of a volume, that data may exist only inside this container.

Before marking an `Exited` container as a cleanup candidate:

- Check which project the container belongs to.
- Review logs and exit code.
- Check mounts.
- Determine whether data exists only in the writable layer.
- Determine whether the container is kept for debugging or recovery.
- Check whether any workflow will restart it.

Never treat an `Exited` container as worthless solely based on its status.

## 4. Inventorying Images

An image can be used by multiple containers. Layers can be shared across multiple images; therefore, the displayed size is not simply the total physical disk space that would be deleted if a tag is removed.

### 4.1. Listing Images

~~~bash
docker image ls
docker image ls -a
docker image ls --digests
docker image ls --no-trunc
~~~

Common fields:

- `REPOSITORY`.
- `TAG`.
- `IMAGE ID`.
- `CREATED`.
- `SIZE`.
- `DIGEST` if requested.

The `-a` option also displays intermediate or untagged images as presented by the CLI. Some layers may be shared and do not correspond to an independent image.

### 4.2. Finding Untagged Images

~~~bash
docker image ls --filter dangling=true
~~~

A dangling image is typically an image no longer tagged as Docker classifies it. That is not sufficient proof that its content has no value. Check referencing containers, build history, and retention policies before marking it as a candidate.

Non-dangling images may also be unused by any container; conversely, dangling images may still be useful for investigation or caching.

### 4.3. Inspecting Images

~~~bash
docker image inspect example/api:1.4.2
~~~

Useful fields:

~~~bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}} Created={{.Created}}' example/api:1.4.2
~~~

View runtime configuration:

~~~bash
docker image inspect --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' example/api:1.4.2
~~~

Record repository/tag, digest, image ID, platform, creation time, and registry source if available.

### 4.4. Checking Layer History

~~~bash
docker history example/api:1.4.2
docker history --no-trunc example/api:1.4.2
~~~

History helps clarify layers and image build commands. It does not replace an SBOM or package inventory, and it does not show every dependency inside the image.

### 4.5. Images Referenced by Containers

An image might not be used by running containers yet still be referenced by stopped containers. Check the container inventory before classifying images.

You can filter containers by ancestor:

~~~bash
docker ps -a --filter ancestor=example/api:1.4.2
~~~

The `ancestor` filter helps find containers based on an image or image lineage as Docker defines it. When precision is required, match the image ID in container inspect with the image ID in the inventory.

### 4.6. Distinguishing Image Tag, Digest, and Image ID

- A tag is a human-readable, mutable label.
- A registry digest identifies manifest or index content.
- The Docker-displayed Image ID is tied to the local image config object.
- A layer digest identifies layer content.

A tag can point to a new digest after another pull/push. When an inventory supports auditing or rollback, store both tag and digest rather than just the tag name.

### 4.7. Multi-Architecture Images

A tag can point to an OCI index containing manifests for multiple platforms. A pulled local image typically represents the selected platform manifest on that daemon.

When inventorying multi-architecture images:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Record the platform list and index digest if needed. Do not mistake a platform-specific local image for the entire image index in the registry.

## 5. Inventorying Volumes

Volumes hold data outside the container lifecycle and are usually the highest-risk resource during cleanup. Deleting a volume can erase databases, uploaded files, lab data, or backups.

### 5.1. Listing Volumes

~~~bash
docker volume ls
~~~

Filter by driver or label:

~~~bash
docker volume ls --filter driver=local
docker volume ls --filter label=team=platform
docker volume ls --filter dangling=true
~~~

The `dangling` filter helps find volumes not referenced by containers from Docker's perspective. This is only a candidate for investigation, not an instruction to delete.

### 5.2. Inspecting Volumes

~~~bash
docker volume inspect app-data
~~~

Common information:

- `Name`.
- `Driver`.
- `Mountpoint`.
- `Scope`.
- `Labels`.
- `Options`.
- `CreatedAt` if provided by the driver.

`Mountpoint` may be a path on the host/daemon or inside a VM environment. Do not access or modify files directly inside the mountpoint without understanding the storage driver and workload state.

### 5.3. Finding Containers Referencing a Volume

Filter containers by volume:

~~~bash
docker ps -a --filter volume=app-data
~~~

For detailed verification:

~~~bash
docker inspect api
~~~

Cross-check the `Mounts` field of all relevant containers. Include stopped containers, not only running ones.

A volume can be mounted by multiple containers. One container being inactive does not mean the volume is no longer used by another workload.

### 5.4. Named Volumes and Anonymous Volumes

| Type | Characteristics | Points to Note |
|---|---|---|
| Named volume | Named by operator or Compose | Easy to identify and manage by purpose |
| Anonymous volume | Automatically assigned an identifier by Docker | Easy to overlook if relationships are not recorded |
| Bind mount | Points to a host path | Does not appear in `docker volume ls` as a named volume |
| Volume plugin | Managed by a driver/plugin | Lifecycle and storage location depend on the plugin |

Compose may generate volume names with a project prefix. Record the actual name from Docker, not just the logical key in the Compose file.

### 5.5. Bind Mounts Are Not Docker Volumes

A bind mount maps a host path into a container. Inventory bind mounts via container inspect:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Record source, destination, type, and read/write mode. Do not include paths containing sensitive information in broad reports.

A bind mount may point to a source code directory, data directory, or configuration file. Deleting the container does not mean deleting data at the host path.

### 5.6. Recording Data and Ownership

For each volume, identify:

- Owning workload or project.
- Type of data.
- Whether it contains production data.
- Most recent backup/snapshot.
- Retention and storage requirements.
- Containers currently mounting or previously mounting it.
- Whether the data can be regenerated from another source.
- Who approves deletion if needed.

If the contents or owner of a volume are unknown, retain it and flag it for investigation.

## 6. Inventorying Networks

Docker networks define how containers connect to one another, the host, and external networks. Networks can be shared by multiple containers in the same application or created automatically by Compose.

### 6.1. Listing Networks

~~~bash
docker network ls
~~~

Common fields:

- `NETWORK ID`.
- `NAME`.
- `DRIVER`.
- `SCOPE`.

Some default networks:

- `bridge`: default bridge network on Linux Docker Engine.
- `host`: uses the host network namespace per platform semantics.
- `none`: no standard network attached.

Do not delete or attempt to modify default networks as if they were user-created networks.

### 6.2. Inspecting Networks

~~~bash
docker network inspect app_backend
~~~

Useful details:

- Driver and scope.
- Subnet, gateway, and IPAM.
- Labels.
- `Internal` flag.
- `Attachable`.
- Participating containers/endpoints.
- Options.

IP addresses may change when containers are recreated. The inventory should record current endpoints as a timestamped snapshot rather than treating IPs as permanent identifiers.

### 6.3. Finding Containers Attached to a Network

Network inspect can display participating endpoints and containers. Cross-reference with the container inventory to determine service, project, and status.

~~~bash
docker network inspect app_backend
docker ps -a
~~~

A network with no endpoints may simply be unused at the time of inspection. It may still be declared in a project waiting for workloads to start.

### 6.4. Networks Created by Compose

Compose typically creates networks per project with labels identifying the project. Record the project name, logical network key, and actual network name.

~~~bash
docker compose ls
docker compose ps --all
docker network ls
~~~

A project may use an external network shared with another project. Do not mark an external network as belonging solely to one stack simply because one Compose file references it.

### 6.5. Networks Are Not the Same as Port Publishing

Network inventory and port mapping are two different perspectives. Port publishing maps host ports to container ports; it does not create a separate Docker network.

View port mappings:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Record network membership, port bindings, and host interfaces when investigating exposure.

## 7. Inventorying Build Cache

Build cache stores results of build steps so subsequent builds can reuse them. Cache can consume substantial space, especially when building multiple branches, platforms, or dependency layers.

Build cache is neither a runtime image nor application data in a volume. Deleting cache may slow down subsequent builds, though it should not accidentally delete artifacts or runtime data.

### 7.1. Viewing Builders

~~~bash
docker buildx ls
~~~

The output shows available builders, drivers, and endpoints. A builder can be:

- `docker` driver attached to the Docker Engine.
- `docker-container` driver running a dedicated BuildKit container.
- Kubernetes driver.
- Remote builder.

Each builder can have its own cache. Inventorying one builder does not mean all cache across other builders has been inventoried.

### 7.2. Inspecting Builders

~~~bash
docker buildx inspect
docker buildx inspect --bootstrap
docker buildx inspect remote-builder
~~~

Record builder name, driver, endpoint, supported platforms, and status. The `--bootstrap` flag may initialize the builder or required components; if you want a strictly read-only inventory, prefer standard `inspect` and only bootstrap after assessing impact.

### 7.3. Viewing Cache Usage

~~~bash
docker buildx du
docker buildx du --verbose
~~~

This command displays cache usage for the current or specified builder. Depending on Buildx version and driver, output may include records, sizes, last used times, and reclaimable information.

You can specify a builder:

~~~bash
docker buildx du remote-builder
~~~

Check the help output for your installed version if options differ:

~~~bash
docker buildx du --help
~~~

### 7.4. `docker system df`

~~~bash
docker system df
docker system df -v
~~~

This command provides an overview of Docker disk usage, typically covering images, containers, local volumes, and build cache. Verbose mode provides per-object detail.

Distinguish between:

- `Size`: the reported size for the object.
- `Shared size`: data shared with other objects.
- `Unique size`: data belonging solely to that object as calculated by Docker.
- `Reclaimable`: space Docker estimates can be reclaimed under command rules.

Do not add the `Size` of all images to deduce physical disk usage; layers may be shared. `Reclaimable` is also not a guarantee that deleting an object is business-safe.

### 7.5. Build Cache Across Multiple Builders

Buildx can manage multiple builders simultaneously. Cache for remote or Kubernetes builders may live outside the local Docker Root Dir. Record separately:

- Builder name.
- Driver.
- Endpoint.
- Platforms.
- Cache usage.
- Last-used information if available.
- Owner/project or pipeline.
- Retention policy.

Do not use `docker system df` output on a local daemon to conclude that a remote builder's cache has been inventoried.

### 7.6. Cache Mounts and Cache Export/Import

A Dockerfile may use BuildKit cache mounts for package managers or compilers. Cache mounts have a lifecycle belonging to the BuildKit builder and do not necessarily appear as runtime images or volumes.

Pipelines may also export/import cache via registries or other backends. When using external cache, inventory cache storage locations and retention on that system; `docker buildx du` on the current builder does not represent all external cache.

## 8. Space Overview with `docker system df`

`docker system df` is a useful starting point for assessing total Docker space usage.

~~~bash
docker system df
~~~

Illustrative example output:

~~~text
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          18        7         8.2GB     3.1GB (37%)
Containers      12        4         640MB     420MB (65%)
Local Volumes   9         5         12.4GB    1.8GB (14%)
Build Cache     46        0         5.6GB     4.2GB
~~~

The numbers above only illustrate how to read the output, not actual usage.

### 8.1. `Active` Is Not Ownership or Business Status

`Active` is how Docker classifies objects currently in use according to the command's logic. It does not determine who owns the resource, whether the data is valuable, or whether retention has expired.

A volume marked active because a container references it might still contain old data needing archival. An inactive image might still be an approved rollback release.

### 8.2. `Reclaimable` Is Not an Approved Deletion List

`Reclaimable` is an estimate based on Docker's storage relationships. Before deleting, check owner, backups, rollback requirements, container references, and retention policies.

In particular, never interpret a volume's `reclaimable` figure as a recommendation to delete data.

### 8.3. Comparing Over Time

Capturing metrics periodically helps detect growth:

| Day | Images | Containers | Volumes | Build cache | Notes |
|---|---:|---:|---:|---:|---|
| Day 1 | 7.8 GB | 0.4 GB | 10.2 GB | 3.1 GB | Baseline |
| Day 8 | 8.4 GB | 0.6 GB | 10.4 GB | 5.7 GB | Many branch builds |
| Day 15 | 9.1 GB | 0.9 GB | 10.5 GB | 7.2 GB | Review cache growth |

Numbers are illustrative. When comparing, use the same daemon/context, builder, units, and sampling method. Record major changes like deployments, build pipelines, or backup jobs to explain trends.

## 9. Identifying Relationships Between Resources

A useful inventory must express relationships, not just isolated lists.

A service might have relationships like:

~~~text
Compose project: catalog
  ├── Service: api
  │    ├── Container: catalog-api-1
  │    ├── Image: registry.example.com/catalog/api@sha256:...
  │    ├── Network: catalog_frontend
  │    ├── Network: catalog_backend
  │    └── Volume: catalog_uploads
  └── Service: database
       ├── Container: catalog-db-1
       ├── Image: postgres:17
       ├── Network: catalog_backend
       └── Volume: catalog_database
~~~

### 9.1. Linking Containers to Images

Inspect the container to get the image ID; match the image ID against the image inventory. Do not rely solely on tag names because tags can change.

### 9.2. Linking Containers to Volumes

Read `Mounts` from `inspect`. Record volume name or bind source, destination, read/write mode, and container ID.

### 9.3. Linking Containers to Networks

Read `NetworkSettings.Networks` or network inspect. Record network name, endpoints, and container ID.

### 9.4. Linking Projects via Labels

Compose labels group resources by project/service. For manually created resources, operator-applied labels help identify owner, environment, and purpose.

Do not assume all resources have labels. If an owner is missing, record `unknown` and request verification.

## 10. Naming and Labeling Conventions for Inventory

An environment with consistent naming/labeling conventions is easier to inventory and maintain.

Labels to consider:

- `owner`: responsible team or person.
- `team`: owning unit.
- `project`: project or application.
- `environment`: `dev`, `test`, `staging`, `production`.
- `purpose`: `api`, `database`, `cache`, `test-data`, `build`.
- `managed-by`: `compose`, `pipeline`, or management tool.
- `created-by`: person or automation that created it.
- `expires-at`: expiration timestamp for temporary resources.
- `retention`: retention duration or policy.
- `data-classification`: data classification level per internal rules.

Example:

~~~bash
docker run -d \
  --name catalog-api \
  --label owner=platform \
  --label project=catalog \
  --label environment=staging \
  --label purpose=api \
  --label managed-by=compose \
  example/catalog-api:1.0
~~~

Labels aid querying and grouping, though labels themselves do not automatically protect data or enforce retention. Establish a process to update labels and verify accuracy.

### 10.1. Temporary Resources Should Have Expiration Dates

Lab containers, test volumes, and temporary networks should carry `owner` and `expires-at`. During inventory, expired resources can be placed on a review list.

Do not automatically delete based solely on expiration date if data or status has not been confirmed. Expiration is a signal to review according to policy.

### 10.2. Labels Do Not Replace a Registry or CMDB

Labels help group resources inside a Docker daemon, but they do not replace an enterprise inventory or configuration management system. Remote resources, cloud volumes, registry artifacts, and external caches may lie outside the scope of Docker labels.

## 11. Compose Project Resources and Shared Resources

Some resources are created by Compose under a project name; others are declared external and shared across multiple projects.

### 11.1. Listing Projects

~~~bash
docker compose ls
~~~

Combine with:

~~~bash
docker compose ps --all
~~~

Commands must run in the right context and project scope. A Compose project may be built from multiple files or a project name override, so record file/config revisions when traceability is needed.

### 11.2. External Volumes and Networks

In Compose, resources declared `external` are managed outside the project lifecycle. Compose does not create or delete them in the same manner as project-internal resources.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - shared-data:/var/lib/app
    networks:
      - shared-backend

volumes:
  shared-data:
    external: true

networks:
  shared-backend:
    external: true
~~~

The inventory must identify the owner of external volumes/networks and all projects sharing them. Do not attribute a shared resource to a single project without verification.

### 11.3. Stopped Projects with Remaining Resources

When a project is stopped or its containers are deleted, volumes may still persist. Networks or images may also be retained. This may be intentional to preserve data or enable rapid redeployment.

Do not use current project state to conclude that every resource bearing the project prefix can be deleted.

## 12. Inventorying Storage and Data Locations

Docker space may be spread across image layers, container writable layers, volumes, and BuildKit cache.

### 12.1. Image Layers

Image layers are generally immutable and can be shared across multiple images. Docker manages a content store and storage driver. The size shown in `image ls` does not necessarily equal the disk space freed if one image is removed.

### 12.2. Container Writable Layers

Each container has a writable layer. Data written to the container filesystem is normally lost when the container is deleted unless written to a volume or bind mount.

In the inventory, note containers with significant writable layers or workloads that may be writing data to the wrong location.

### 12.3. Volume Storage

Volumes typically hold persistent data. Drivers can be local or external plugins. Mountpoints do not always fully reflect where physical data is stored, especially on Docker Desktop or with volume plugins.

### 12.4. Build Cache Storage

BuildKit cache holds build results and can be managed per builder. Cache may contain intermediate artifacts or build data requiring protection under organizational policy.

Do not treat cache as application data, yet do not assume all cache can be deleted immediately; deletion can impact pipelines, build speeds, and dependency download costs.

### 12.5. Host Space vs. Docker Space

On Linux, `Docker Root Dir` usually indicates the daemon's data management directory. On Docker Desktop, Linux daemon data resides in VM storage. With a remote daemon, data resides on the remote server.

Do not use host filesystem tools to measure a path that does not belong to the daemon being inventoried. Record the measurement source and environment clearly.

## 13. Creating a Standardized Inventory

A minimal inventory table should include these columns:

| Field | Purpose |
|---|---|
| Context/daemon | Defines scope |
| Resource type | Container, image, volume, network, cache |
| Resource ID | Stable identifier |
| Name/reference | Human-readable name or tag |
| Owner/project | Owning team or workload |
| Environment | Environment |
| Status | Current status |
| Created/last used | Resource age or last used time if available |
| References | Related containers/services/projects |
| Size/usage | Size or metric reported by tools |
| Data/purpose | Purpose and data type |
| Retention/expiry | Retention policy |
| Evidence | Command and collection timestamp |
| Review decision | Keep, investigate, cleanup candidate |

### 13.1. Consolidated Inventory Example

| Type | Name/ID | Owner | Reference | Status | Size/usage | Decision |
|---|---|---|---|---|---|---|
| Container | catalog-api-1 | catalog | api image, frontend network | Running | Small writable layer | Keep |
| Container | old-migration | catalog | image 1.8.0 | Exited | Writable layer has data | Investigate |
| Image | catalog-api:2.1 | catalog | catalog-api-1 | In use | 420 MB reported | Keep |
| Image | test-api:branch-17 | unknown | No container reference seen | Local only | 310 MB | Investigate |
| Volume | catalog_database | catalog | catalog-db-1 | Mounted | 8.4 GB | Keep |
| Volume | old-lab-data | unknown | No reference seen | Unreferenced | 1.2 GB | Investigate |
| Network | catalog_backend | catalog | api, database | Active endpoints | N/A | Keep |
| Cache | builder-default | CI | multiple build records | Used recently | 3.6 GB | Review policy |

Names and figures are illustrative only. "No reference seen" is an observation at a point in time, not an automatic decision to delete.

### 13.2. Recording Evidence for Each Inventory

Every inventory should record:

- Date, time, and timezone.
- Person or automation collecting it.
- Docker context.
- Daemon endpoint or environment identifier.
- Builders inspected.
- Docker/Buildx versions.
- Commands executed.
- Inaccessible scopes.
- Redacted fields.
- Snapshot hash or storage location if needed.

If inventories run periodically, retain history to detect rapidly growing resources or ownership changes.

## 14. Ordered Inventory Workflow

You can follow this sequence to avoid missing items:

### Step 1: Lock Scope

Confirm context, daemon, host/VM, builders, and access permissions. Record start time.

### Step 2: Space Overview

~~~bash
docker system df
docker system df -v
~~~

Save output as a baseline. Do not run prune.

### Step 3: Containers

~~~bash
docker ps -a --no-trunc
~~~

Classify status, owner, project, image reference, mounts, and networks.

### Step 4: Images

~~~bash
docker image ls -a --digests --no-trunc
~~~

Cross-reference image IDs/digests with containers and registries.

### Step 5: Volumes

~~~bash
docker volume ls
~~~

Inspect volumes and find referencing containers. Identify data owner and backup status.

### Step 6: Networks

~~~bash
docker network ls
~~~

Inspect networks, endpoints, and projects/owners. Note external/shared networks.

### Step 7: Builders and Build Cache

~~~bash
docker buildx ls
docker buildx du --verbose
~~~

Check each relevant builder; record cache size and last-used information if available.

### Step 8: Standardize Inventory

Merge data by ID/context and link resources. Never merge two identically named resources from different contexts.

### Step 9: Flag Unclear Items

Resources missing an owner, lacking references, or containing unclear data go into the investigate group. Do not delete during the inventory phase.

### Step 10: Review with Owners

Send candidate lists to owners or responsible parties to confirm retention, backups, and cleanup windows.

## 15. Read-Only Collection Script

You can save listing command outputs into a dedicated evidence directory. Example in Bash:

~~~bash
mkdir -p docker-inventory

date -Is > docker-inventory/collected-at.txt
docker context show > docker-inventory/context-current.txt
docker context ls > docker-inventory/contexts.txt
docker version > docker-inventory/docker-version.txt
docker info > docker-inventory/docker-info.txt

docker system df -v > docker-inventory/system-df.txt
docker ps -a --no-trunc > docker-inventory/containers.txt
docker image ls -a --digests --no-trunc > docker-inventory/images.txt
docker volume ls > docker-inventory/volumes.txt
docker network ls > docker-inventory/networks.txt

docker buildx ls > docker-inventory/builders.txt
docker buildx du --verbose > docker-inventory/build-cache.txt
~~~

These commands primarily query state; some environments or builders may not support every command. If a command fails, log the error and uninventoried scope rather than silently skipping it.

### 15.1. Checking Context Before Running Scripts

The script does not automatically iterate over all contexts. Before running, confirm the current context and access permissions. If inventorying multiple contexts, run each scope separately and name evidence files by context.

### 15.2. Output May Contain Sensitive Information

`docker info`, `inspect`, and context metadata may contain hostnames, paths, network ranges, environment variables, or endpoints. Protect the evidence directory, share only necessary fields, and redact before distributing outside the team.

### 15.3. Read-Only Commands Can Still Have Minor Operational Impact

Some `inspect` or Buildx commands call the daemon/builder and generate minor query load. Do not run them in tight loops on busy systems. `buildx inspect --bootstrap` can initialize a builder, so exclude it from default purely read-only inventory scripts.

## 16. Classifying Inventory Results

After collection, do not place all resources into a single deletion list. Classify by level of certainty:

| Group | Condition | Next Step |
|---|---|---|
| In use | Referenced by an active workload or container | Keep and record owner |
| Retained | Kept for rollback, backup, or retention | Keep until review date |
| Unreferenced | No reference seen within inspected scope | Verify owner and purpose |
| Expired candidate | Past expiration per label/policy | Request owner confirmation |
| Unknown | Unknown owner or purpose | Investigate; do not delete |
| Cleanup approved | Confirmed owner, backup, and change window | Move to separate cleanup workflow |

### 16.1. Unused Does Not Mean Unneeded

An image might be retained for rollback. A volume not mounted by a current container might be a backup. An empty network might be pre-created for an upcoming deploy. Build cache might prevent CI from re-downloading dependencies.

An inventory only reflects state at collection time. Keep/delete decisions must combine policy with owner knowledge.

### 16.2. Candidates Need Additional Evidence

For each candidate, note open questions:

- Has an owner confirmed?
- Do any stopped containers reference it?
- Is there a backup or archive?
- Is it within a rollback window?
- Will a pipeline or scheduled job use it?
- Does an external system depend on the network/volume?
- Can it be recreated at acceptable cost?

## 17. Commands to Distinguish from Inventorying

Several commands frequently appear in maintenance guides but can delete resources.

| Command | Primary Effect | Used in Pure Read-Only Inventory? |
|---|---|---|
| `docker ps -a` | Lists containers | Yes |
| `docker image ls` | Lists images | Yes |
| `docker volume ls` | Lists volumes | Yes |
| `docker network ls` | Lists networks | Yes |
| `docker system df -v` | Space usage report | Yes |
| `docker buildx du` | Build cache report | Yes |
| `docker inspect` | Reads metadata | Yes |
| `docker container prune` | Deletes stopped containers matching filter | No |
| `docker image prune` | Deletes images matching filter | No |
| `docker volume prune` | Deletes unreferenced volumes within command scope | No |
| `docker network prune` | Deletes unused networks | No |
| `docker builder prune` | Deletes build cache | No |
| `docker system prune` | Deletes multiple resource groups per options | No |

### 17.1. Never Use Prune as an Inventory Tool

Prune deletes resources based on Docker conditions. It does not ask owners, understand business data meaning, or know your team's rollback requirements.

Run cleanup only after having an inventory, owner confirmation, backup/retention review, and a recovery plan.

### 17.2. Carefully Read Filters and Defaults

Prune commands may support time or label filters. Filter interpretation and scope vary by resource type and version. Before cleanup, read help for the exact command and verify targets via inventory.

Do not run broad prune commands on production or shared environments merely to free disk space quickly.

## 18. Common Mistakes During Inventory

**Using only `docker ps`.** The default command omits stopped containers. Use `-a` to see all containers in the daemon.

**Checking only running images.** Images can be referenced by stopped containers or retained for rollback. Cross-check containers and image IDs.

**Assuming dangling images are useless.** Dangling is a tag state, not a business decision. Check history and retention.

**Assuming unmounted volumes are junk.** Volumes can be backups, archived data, or used by periodic workflows. Verify owner and purpose.

**Overlooking bind mounts.** Bind mounts do not show up like named volumes. Inspect container `Mounts`.

**Assuming empty networks can be deleted.** Networks may be reserved for upcoming deployments or stopped projects. Check labels and Compose config.

**Checking only the default builder.** Remote or container builders have separate caches. List Buildx builders and inspect each one.

**Summing image sizes.** Layers are shared, so the displayed sum may not equal reclaimable physical space.

**Confusing build cache with data volumes.** Cache and volumes have different lifecycles, criticality, and management methods.

**Forgetting Docker context.** Results may belong to a remote daemon or Linux VM rather than the operator's local host.

**Running prune before saving an inventory.** You can lose container metadata, rollback images, volumes, or needed cache.

**Omitting timestamp and source.** A stale inventory or one with an unclear context is insufficient as a cleanup basis.

## 19. Hands-On Exercise: Inventorying a Test Docker Project

This lab creates isolated resources to practice identifying containers, images, volumes, networks, and build cache. Only use names prefixed with `lab-inventory` to avoid confusion with other resources.

### 19.1. Confirm Context

~~~bash
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Record the context and platform on your lab worksheet.

### 19.2. Create a Test Volume and Network

~~~bash
docker volume create lab-inventory-data
docker network create lab-inventory-net
~~~

Inspect:

~~~bash
docker volume inspect lab-inventory-data
docker network inspect lab-inventory-net
~~~

### 19.3. Create a Test Container

~~~bash
docker run -d \
  --name lab-inventory-web \
  --label project=lab-inventory \
  --label purpose=inventory-practice \
  --network lab-inventory-net \
  -v lab-inventory-data:/usr/share/nginx/html \
  nginx:alpine
~~~

List and inspect:

~~~bash
docker ps -a --filter name=lab-inventory
docker inspect lab-inventory-web
~~~

Identify the image ID, volume mount, network endpoint, labels, and container status.

### 19.4. Inventory Images and Space

~~~bash
docker image ls -a --digests
docker system df -v
~~~

Record the `nginx:alpine` image, layer sharing, and reported usage. Do not infer that deleting the tag will reclaim the entire size.

### 19.5. Check Build Cache

Create a builder inventory if the environment already has an appropriate builder; do not alter production builders just for the lab. Check:

~~~bash
docker buildx ls
docker buildx du --verbose
~~~

Record the builder name and cache usage. If no builder or cache records exist, note the result instead of creating extra builders outside lab scope.

### 19.6. Build the Inventory

Fill in the fields:

~~~text
Context:
Container ID:
Container name:
Container status:
Image reference:
Image ID/digest:
Volume name:
Volume mount destination:
Network name:
Network driver:
Labels:
Builder:
Build cache usage:
Collected at:
Owner:
Decision: Keep / Investigate
~~~

In this lab, resources are kept until the lab cleanup step. Do not enter production resources into the test table.

### 19.7. Clean Up Only Lab Resources

After completing the exercise and confirming lab data is not needed:

~~~bash
docker rm -f lab-inventory-web
docker volume rm lab-inventory-data
docker network rm lab-inventory-net
~~~

Delete only the resources created by the lab. Do not run `docker system prune` or `docker builder prune` across the entire daemon.

## 20. Periodic Inventory Report Template

You can use the following template for development machines or shared daemons:

~~~text
DOCKER RESOURCE INVENTORY

Collected at:
Operator/automation:
Context:
Daemon endpoint:
Docker Engine version:
Docker CLI version:
OS/architecture:
Docker Root Dir:
Builder(s):

SUMMARY
- Containers: running / stopped / total
- Images: repositories / tags / total size reported
- Volumes: total / referenced / unreferenced candidates
- Networks: total / built-in / custom / external
- Build cache: builder name / usage / reclaimable
- System df snapshot:
- Host or VM disk information:

CONTAINER REVIEW
- ID:
- Name:
- Project/service:
- Image ID:
- Status:
- Created/started:
- Mounts:
- Networks:
- Owner:
- Decision:

IMAGE REVIEW
- Repository/tag:
- Digest:
- Image ID:
- Platform:
- Referencing containers:
- Created:
- Size/shared/unique:
- Retention:
- Decision:

VOLUME REVIEW
- Name:
- Driver:
- Labels:
- Mount references:
- Data purpose:
- Backup/snapshot:
- Owner:
- Retention:
- Decision:

NETWORK REVIEW
- Name:
- Driver/scope:
- Labels:
- Endpoints:
- Project/owner:
- External/shared:
- Decision:

BUILD CACHE REVIEW
- Builder:
- Driver/endpoint:
- Platform:
- Cache usage:
- Last used:
- Reclaimable:
- Pipeline/owner:
- Retention:
- Decision:

UNKNOWN OR FOLLOW-UP
- Resource:
- Missing information:
- Responsible owner:
- Review deadline:

CLEANUP APPROVAL
- Approved resources:
- Owner confirmation:
- Backup verification:
- Change reference:
- Execution window:
- Rollback/recovery plan:
~~~

Do not fill in guessed information. If data is unavailable or a tool does not support a field, record `unavailable` or `not collected` along with the reason.

## 21. Pre-Maintenance Inventory Checklist

- [ ] Confirmed Docker context and daemon endpoint.
- [ ] Recorded OS, architecture, Docker Engine version, and Docker Root Dir.
- [ ] Identified local, remote, rootless, or Docker Desktop VM environment.
- [ ] Ran `docker system df` and saved baseline.
- [ ] Listed all containers with `docker ps -a`.
- [ ] Classified Running, Exited, Created, Restarting, and other states.
- [ ] Recorded container ID, owner, project, image, mounts, and networks.
- [ ] Listed images, digests, image IDs, and platforms.
- [ ] Cross-referenced images against both running and stopped containers.
- [ ] Listed and inspected volumes.
- [ ] Checked container references for volumes.
- [ ] Identified bind mounts outside `docker volume ls`.
- [ ] Recorded purpose, data owner, backups, and retention for volumes.
- [ ] Listed and inspected networks.
- [ ] Identified endpoints, projects, external/shared networks, and owners.
- [ ] Listed Buildx builders and inspected cache for each relevant builder.
- [ ] Distinguished local cache, remote cache, and external cache.
- [ ] Recorded size, shared size, unique size, and reclaimable in proper context.
- [ ] Standardized the inventory by context and resource ID.
- [ ] Flagged unknown/unreferenced resources for investigation.
- [ ] Protected output containing hostnames, paths, environments, or secrets.
- [ ] Did not run prune/rm commands during the inventory phase.
- [ ] Sent candidates for owner review before planning cleanup.

## 22. Conclusion

Inventorying containers, images, volumes, networks, and build cache is the foundation for keeping a Docker environment stable and maintainable. Start by confirming the context, daemon, and builders, then gather full lists including stopped containers, referenced images, volumes, bind mounts, networks, and cache. Use `inspect` to determine relationships, `system df` and `buildx du` to understand usage, and record owner, purpose, retention, and collection time.

Inventory results should distinguish actively used resources, intentionally retained resources, unreferenced candidates, and resources with unknown owners. An unreferenced or reclaimable status is only a signal for review, not an instruction to delete. Once the inventory has sufficient evidence and owner confirmation, the team has a solid basis to plan separate cleanup actions, protect volume data, and preserve artifacts needed for rollback or environment reconstruction.
