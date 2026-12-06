# Understanding the Scope of Each Prune Command Before Applying Filters

In the chapter **Resource Maintenance and Keeping the Practice Environment Stable**, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. As a Docker host accumulates stopped containers, old images, unused networks, volumes, and build cache, prune commands help reclaim disk space. However, each command has its own resource scope; choosing the wrong command or filter can delete data that must be kept, destroy rollback capability, or force future builds to re-download and recompile.

The key principle is to **identify which resource types a command can delete first, then apply filters to narrow the candidate set**. Filters do not transform one prune command into another, nor do they inherently guarantee data safety. You must know which daemon the Docker context points to, what counts as unused, which options widen scope, and which data cannot be recovered once deleted.

## 1. What Is Pruning?

Pruning is the cleanup of resources no longer referenced or used according to Docker's criteria. Prune commands do not share the same scope:

| Command | Primary Resource Type | Default Scope |
| --- | --- | --- |
| `docker container prune` | Container | Stopped containers |
| `docker image prune` | Image | Dangling images, typically untagged images |
| `docker network prune` | Network | Networks not used by any container |
| `docker volume prune` | Volume | Local volumes not referenced by containers; defaults focus on anonymous volumes |
| `docker builder prune` | Build cache | Build cache no longer retained per builder policy |
| `docker buildx prune` | Buildx builder cache | Cache belonging to the selected builder |
| `docker system prune` | Multiple resource types | Stopped containers, unused networks, dangling images, and build cache; volumes require separate options |

"Unused" must be interpreted per resource type. For instance, a stopped container can still reference a volume; that volume is not necessarily unused. An image may have no tag yet still be used by an existing container. A network may carry no traffic yet still have containers attached.

Pruning generally affects the currently selected Docker daemon or builder, not the entire registry or every machine in the infrastructure. Confirming the target before running the command is mandatory.

## 2. Distinguishing the Scope of Each Prune Command

### `docker container prune`

This command deletes stopped containers. Running containers are excluded from `container prune` candidates.

~~~bash
docker container prune
~~~

Exited containers may still contain metadata, logs, or writable layers useful for investigation. Deleting a container also deletes its writable layer and attached logs. Data written to separate volumes normally persists if those volumes are not deleted.

Use filters to select only old containers or those carrying matching labels:

~~~bash
docker container prune \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

This example targets stopped containers that are old enough per `until` and carry `ci.ephemeral=true`. For `container prune`, `until` is based on container creation time per Docker semantics; it does not necessarily mean "stopped for seven days." Check `--help` and documentation for your daemon version if policies depend on time thresholds.

### `docker image prune`

By default, this deletes dangling images: images without tags and without container references.

~~~bash
docker image prune
~~~

The `-a` or `--all` flag expands scope to all images not used by existing containers, including tagged images. Thus, images pulled for rollback without active containers can be deleted if `image prune -a` runs.

~~~bash
docker image prune -a
~~~

You can filter by age or label:

~~~bash
docker image prune -a \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Image prune does not delete images currently referenced by containers. However, when an image is deleted, layers are reclaimed only if no other image still references them. Shared layers can continue occupying disk space.

### `docker network prune`

This command deletes networks not used by any container. Default Docker-created networks such as `bridge`, `host`, and `none` are not normal cleanup targets for this command.

~~~bash
docker network prune
~~~

You can filter by label or creation time if supported by your version:

~~~bash
docker network prune \
  --filter "until=168h" \
  --filter "label=owner=ci"
~~~

A network with no traffic may still be attached to containers. Docker evaluates container reference relationships, not merely network traffic. Inspect a network before deleting if it belongs to a Compose project, integration environment, or shared system.

### `docker volume prune`

Volumes often store long-lived data such as databases, uploads, or application state. This group requires the greatest caution.

~~~bash
docker volume prune
~~~

By default, `volume prune` focuses on anonymous volumes not referenced by containers. The `--all` flag expands scope to all named volumes not referenced by containers:

~~~bash
docker volume prune --all
~~~

Combine with filters when management labels exist:

~~~bash
docker volume prune --all \
  --filter "label=retention=ephemeral"
~~~

Use label filters only when volumes are labeled under a trusted convention. A volume may contain vital data even if its name sounds temporary. Before deleting, inspect the volume, check owner, purpose, backups, and restore capability.

### `docker builder prune`

This command cleans build cache for the default builder used by the Docker CLI:

~~~bash
docker builder prune
~~~

The `--all` flag expands from dangling cache to all build cache no longer retained per builder criteria:

~~~bash
docker builder prune --all
~~~

You can retain a portion of cache storage or filter cache by age, depending on CLI/builder version:

~~~bash
docker builder prune \
  --filter "until=168h" \
  --keep-storage 20GB
~~~

Deleting cache does not remove images pushed to registries, though subsequent builds may re-download dependencies and re-run costly steps. Shared cache can also serve multiple projects; evaluate impact on build speed and cost.

### `docker buildx prune`

Buildx can manage multiple builders and caches across different workers. The prune command affects the currently selected builder or a builder specified via the CLI option for your version:

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
docker buildx prune
~~~

Buildx builders can use `docker`, `docker-container`, Kubernetes, or remote drivers. Cache may reside outside the local daemon. Do not assume `docker system df` displays cache across all Buildx builders. Check the active builder and use Buildx `du` commands to view relevant cache usage and records.

### `docker system prune`

This is a combined command that can delete multiple resource types at once:

~~~bash
docker system prune
~~~

Default scope includes:

- Stopped containers.
- Networks not used by containers.
- Dangling images.
- Build cache no longer retained per builder criteria.

The `-a` or `--all` flag expands image cleanup to all images not used by containers, including tagged images:

~~~bash
docker system prune --all
~~~

The `--volumes` option adds cleanup of anonymous volumes not referenced by containers:

~~~bash
docker system prune --all --volumes
~~~

This combined command does not automatically delete every named volume. To clean unreferenced named volumes, examine `docker volume prune --all` separately. Never use `system prune --all --volumes` as a generic "free up space" command without first inventorying rollback images and volume data.

## 3. Visualizing Scope with a Diagram

~~~mermaid
flowchart TD
    P[docker system prune] --> C[Stopped containers]
    P --> N[Unused networks]
    P --> I[Dangling images]
    P --> B[Build cache]
    A[--all / -a] --> IA[Expands images to all images not used by containers]
    V[--volumes] --> VA[Adds unreferenced anonymous volumes]
    VP[docker volume prune --all] --> VN[Adds unreferenced named volumes]
    BP[docker builder/buildx prune] --> BC[Cache of the selected builder]
~~~

This diagram illustrates general scope. Specific options and cache types may vary by Docker CLI, Engine, builder driver, and version. Always review `--help` for the command in use before applying it in automation.

## 4. "Unused" Does Not Mean "Not Running"

A resource can be inactive yet still referenced:

| Resource | Status | Eligible for Prune? |
| --- | --- | --- |
| Stopped container | Not running | Yes, `container prune` can delete it |
| Running container | Running | Excluded from `container prune` |
| Image referenced by stopped container | Not necessarily running | Usually retained because it is still referenced |
| Network referenced by stopped container | No traffic | Still considered in use |
| Volume referenced by stopped container | No new writes | Still considered in use |
| Named volume with no container references | May hold old data | Can be deleted by `volume prune --all` |
| Old build cache | Not a runtime container/image | Can be deleted by `builder prune` per policy |

Key point: stopped containers still exist and can hold references to images, networks, and volumes. Deleting containers can make related resources become unused, making them eligible for subsequent prunes.

Therefore, do not run a back-to-back sequence of prune commands without checking the impact of each step. Deleting containers first can turn previously referenced volumes or networks into targets for the next command.

## 5. How Filters Narrow the Candidate Set

Filters are additional conditions applied to the resource set a prune command already manages. Filters do not alter the command's resource type.

Example:

~~~bash
docker image prune -a --filter "until=168h"
~~~

This command still cleans only images; `-a` expands scope to images not used by containers, while `until` restricts by image age. It does not delete containers, networks, or volumes.

Common filter types:

| Filter | General Meaning | Notes |
| --- | --- | --- |
| `until` | Selects resources older than a timestamp or duration | Interpretation depends on resource type/command |
| `label` | Selects resources with matching labels | Label must exist on the evaluated resource |
| `label!=` | Excludes resources with matching labels | Use only if supported by command/version |
| Builder-specific filters | Selects cache by state, type, or cache properties | Do not apply image/container filters to build cache unless builder supports them |

Example filtering ephemeral containers:

~~~bash
docker container prune \
  --filter "label=ci.ephemeral=true"
~~~

Example excluding images marked to keep:

~~~bash
docker image prune -a \
  --filter "label!=retention=keep"
~~~

Example filtering CI-owned networks:

~~~bash
docker network prune \
  --filter "label=owner=ci"
~~~

Label filter syntax and supported keys must be verified via `--help`/documentation for your running version. Do not assume all prune commands support the exact same set of filters.

### Filters Do Not Replace Scope-Expanding Flags

| Command Component | Role |
| --- | --- |
| `docker image prune` | Targets dangling images |
| `docker image prune -a` | Expands to images not used by containers |
| `docker volume prune` | Cleans unused anonymous volumes by default |
| `docker volume prune --all` | Expands to unused named volumes |
| `docker system prune` | Runs cleanup across multiple default resource groups |
| `docker system prune --all` | Expands image scope |
| `docker system prune --volumes` | Adds anonymous volumes to scope |
| `--filter` | Narrows candidates within the selected command/options |
| `--force` | Skips interactive confirmation; not a filter |

A command with a very narrow filter can still be dangerous if `-a` or `--all` has expanded the targeted resource classes. Conversely, a filter never causes `container prune` to start deleting images.

## 6. Understanding the `until` Filter Before Setting Timeouts

The `until` filter typically accepts a timestamp or duration. Example:

~~~bash
docker image prune -a --filter "until=168h"
~~~

The usual intent is to target only images older than roughly seven days. However, that cutoff is compared against the timestamp metadata of the resource type the command processes; it is not always the time the resource stopped being used.

Distinguish between:

- Image age is usually based on image creation time.
- Container age is based on container creation time, not necessarily time since stopping.
- Networks and volumes have their own timestamp metadata.
- Build cache has age/last-used semantics managed by the builder.

A policy to "delete resources inactive for seven days" cannot be accurately implemented simply by applying `until=168h` to every prune command without checking per-command semantics.

When running against a remote daemon, timestamps are evaluated on the daemon/builder side per the tool's mechanism. Keep system clocks synchronized and record cleanup execution times.

## 7. Using Labels as Retention/Deletion Policies

Labels help classify resources upon creation. Example CI container:

~~~bash
docker run -d \
  --label ci.ephemeral=true \
  --label owner=team-orders \
  --label retention=7d \
  example/orders-api:test
~~~

Then you can target containers with matching labels:

~~~bash
docker container prune \
  --filter "label=ci.ephemeral=true"
~~~

Images can also be labeled in a Dockerfile:

~~~dockerfile
LABEL ci.ephemeral=true
LABEL owner=team-orders
LABEL retention=7d
~~~

Not all label metadata propagates or applies identically across every resource type. For images, labels in the image config filter images; for containers, labels can be added at container creation; for volumes/networks, labels must be declared when creating those resources.

A labeling convention should include:

- Responsible owner or team.
- Environment such as `dev`/`test`/`staging`/`prod`.
- Resource purpose.
- Retention class.
- Keep or cleanup-exclusion status.
- Ticket/change reference if the resource is temporary.

Do not rely solely on self-declared labels from untrusted code to delete sensitive resources. Cleanup pipelines must verify owner, project, and daemon scope.

## 8. Inventorying Before Pruning

Docker does not provide a universal dry-run mode across every prune command. `docker system df` shows usage, but it is not an exact simulation of the list that will be deleted.

Start by confirming the daemon/context:

~~~bash
docker context show
docker info
~~~

If the context points to a remote daemon, prune commands affect that daemon. Do not guess the target from your terminal's hostname.

Check space usage:

~~~bash
docker system df
docker system df -v
~~~

List containers:

~~~bash
docker ps -a
docker ps -a --filter status=exited
~~~

List images:

~~~bash
docker image ls -a
docker image ls --filter dangling=true
~~~

List networks and volumes:

~~~bash
docker network ls
docker volume ls
docker volume inspect VOLUME_NAME
~~~

Check Buildx builders/cache:

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
~~~

Listing commands help identify candidates, though they do not replace checking reference relationships, owners, and retention policies. For critical data, confirm backup/restore capability before deleting.

## 9. Why `docker system df` Is Not a Dry-Run

`docker system df` reports Docker's disk usage and reclaimable space as calculated by Docker. It does not necessarily tell you exactly which resources will be deleted after a series of filtered prune commands.

Reasons:

- Layers can be shared across multiple images.
- Images unused by containers may still be needed for rollback.
- Volumes may contain irreplaceable data.
- Label or `until` filters alter the candidate set.
- Buildx cache may reside on other builders.
- Resources may be created or used during inventorying.
- Remote contexts may point to a different daemon than expected.

Treat `df` as a usage observation step, then inspect specific resources via `ps`, `image ls`, `volume inspect`, `network inspect`, and `builder du`. If an exact deletion list is required, use a dedicated inventory tool simulating the same filter criteria or inspect resources individually; never assume prune commands offer a dry-run.

## 10. Safe Cleanup Workflow by Resource Type

A cautious runbook might include:

1. Confirm Docker context and target builder.
2. Record pre-cleanup usage with `docker system df -v` and `docker buildx du`.
3. List resources by type.
4. Identify owner, environment, labels, and purpose.
5. Check whether images are needed for rollback/offline deployment.
6. Check whether volumes hold data to preserve and whether backup restoration has been tested.
7. Choose a specific prune command; do not start with a broad `system prune`.
8. Apply verified narrow filters.
9. Read the confirmation prompt and resource counts before proceeding.
10. Run cleanup within a maintenance window on shared hosts.
11. Re-verify resources, space, and workloads after cleanup.
12. Log operator, target daemon, command, filters, timestamp, and outcome.

Example cleaning old CI containers:

~~~bash
docker container prune \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Only afterward evaluate candidate images with the same label:

~~~bash
docker image prune -a \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

The two commands have different scopes. Deleting containers can cause images/volumes/networks to lose references; inspect data before running the next command.

## 11. Example Cleanup Policies by Group

### Temporary CI Containers

Label containers at creation:

~~~bash
docker run --label ci.ephemeral=true \
  --label owner=ci-runner-01 \
  example/test-runner:latest
~~~

Clean stopped containers by age and label:

~~~bash
docker container prune \
  --filter "until=72h" \
  --filter "label=ci.ephemeral=true"
~~~

If a container is still running, `container prune` does not delete it. A separate stop/terminate workflow is needed once you confirm the job finished and the process is no longer needed.

### Temporary Build Images

~~~bash
docker image prune -a \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Use only if images were built with matching labels and do not need to be kept as release candidates. Release images should follow a different retention policy and be preserved by digest.

### Build Cache

~~~bash
docker builder prune \
  --filter "until=168h" \
  --keep-storage 20GB
~~~

The goal is to clean old cache while keeping a target amount of cache storage as supported by the builder/CLI. Before placing into cron or CI, check `docker builder prune --help` because supported flags and filters can vary by version.

### Temporary Volumes

~~~bash
docker volume prune \
  --filter "label=retention=ephemeral"
~~~

The default command does not cover named volumes within the same scope as `--all`. If you run:

~~~bash
docker volume prune --all \
  --filter "label=retention=ephemeral"
~~~

then unreferenced named volumes can also become candidates. Never apply an ephemeral label to volumes holding databases or user data.

## 12. Impact on Compose Projects

Compose has its own `down` command:

~~~bash
docker compose down
~~~

This stops and removes containers and networks created by the Compose project, while keeping named volumes declared in the project by default. The `-v` or `--volumes` option can delete named volumes declared in the Compose file and anonymous volumes attached to containers; external volumes are not deleted that way.

~~~bash
docker compose down --volumes
~~~

This is not a prune command. It is scoped to the Compose project and can erase the project's persistent data. Never use `down --volumes` as a default cleanup step for development or production databases.

Docker prune operates on daemon resources based on unused criteria, not just a single Compose project. If multiple projects share a daemon, a broad prune command can affect another project's resources if they meet the eligibility criteria.

## 13. Build Cache and the Cost of Pruning Too Frequently

Build cache prevents re-running unchanged steps. When cache is deleted:

- Dependencies may need to be re-downloaded.
- Package managers must re-resolve/re-install.
- Compilers must recompile.
- Multi-stage builds take longer.
- CI may increase network egress and registry load.
- Concurrent jobs may contend for resources on cold caches.

Do not schedule full build cache pruning too frequently merely because disk usage grows. Measure cache hit rates, build durations, cache sizes, and growth rates before selecting retention.

With Buildx remote builders, cache may be shared or stored on separate workers. Cleaning cache on builder A does not mean cache on builder B is cleaned. Explicitly record builder name and storage target in automation.

## 14. Protecting Volumes and Long-Lived Data

Volumes can store data an image cannot regenerate:

- Database files.
- User uploads.
- Queue state.
- Indexes or search data.
- Separately managed certificates and config files.
- Valuable test datasets.

Before pruning volumes:

1. Run `docker volume inspect` to view driver, mountpoint, and labels.
2. Identify which containers previously used the volume.
3. Confirm whether the data can be regenerated.
4. Check the most recent backup and test restoration.
5. Verify retention, owner, and environment.
6. Delete by label or approved list.
7. Verify applications still retain required data after cleanup.

An unreferenced volume does not mean useless data. It might be a temporary backup, data awaiting migration, or a volume from a container deleted outside standard workflows.

## 15. Pruning on Shared Hosts and CI Runners

A shared Docker daemon is a shared resource pool. One cleanup job can impact another job's build or test.

Risks:

- Another job needs a local image for offline testing.
- Cache is wiped just as another pipeline prepares to build.
- Stopped containers kept for debugging are lost.
- Networks/volumes created for an unfinished workflow disappear.
- Runners serve different projects with different retention policies.

Safeguards:

- Isolate daemons/runners by trust group and criticality.
- Use labels carrying owner, project, and retention class.
- Run scheduled cleanup with locking when necessary.
- Avoid broad pruning inside every pull-request job.
- Restrict prune permissions to runner-administration identities.
- Retain release images and critical cache per policy.
- Log audit records and alert when cleanup exceeds thresholds.
- For ephemeral runners, prefer destroying the entire VM/worker after jobs instead of manually cleaning shared resources.

If runners use remote Docker contexts, coordinate cleanup where the daemon is managed. Never let jobs from untrusted repositories choose contexts and run prune on shared hosts.

## 16. Local Daemon Pruning Differs from Deleting Registry Images

`docker image prune` and `docker system prune` clean local resources on the selected daemon. They do not delete images on registries like Docker Hub or private registries.

Deleting artifacts on a registry is a separate repository/tag/manifest/blob management operation. Registry garbage collection can have major impact and its own retention policies.

Distinguish between:

| Storage Location | Management Method |
| --- | --- |
| Local Docker images | `docker image prune` or `system prune` |
| Local containers/networks/volumes | Per-type prune commands |
| Local/selected builder cache | `docker builder prune` or `docker buildx prune` |
| Remote registry tags/manifests | Registry API, retention policies, or registry admin tools |
| Registry blob storage | Registry garbage collection workflows |
| Volume/database backups | Separate backup lifecycle and storage retention |

Deleting local images does not delete artifacts in a registry, yet if the registry has already purged the artifact or access is lost, local pruning can remove the last usable copy. Check registry retention before deleting critical local images.

## 17. Common Mistakes When Choosing Scope

| Symptom | Cause | Prevention |
| --- | --- | --- |
| Lost rollback images | Used `image prune -a` on unreferenced images | Retain release digests per retention policy |
| Database lost data | Used `volume prune --all` or `compose down -v` | Inspect volumes and backups before deleting |
| CI builds suddenly slow | Cleaned build cache too broadly/frequently | Monitor cache hit rates and keep reasonable storage |
| Test network vanished | Pruned networks before inventorying containers/projects | Run network inspect and check project owners |
| Resources deleted on another daemon | Docker context pointed to remote host | Confirm `docker context show` and `docker info` |
| Filter selected wrong items | Missing/wrong labels or unsupported filter | Check resource labels and command `--help` |
| Newly created resources selected | Used `until` without knowing resource semantics | Verify timestamps and metadata |
| Still short on disk after cleanup | Shared layers or data outside prune scope | Check `system df -v` and host storage |
| Cleanup disrupted other jobs | Shared daemon without coordination | Dedicated runners, locks, and owner-scoped cleanup |
| Assumed registry was cleaned | Confused local pruning with registry deletion | Check local daemon and registry separately |

## 18. Checklist Before Running Prune

| Item | Question to Confirm |
| --- | --- |
| Target | Do Docker context and daemon match the right host? |
| Scope | Is the command deleting containers, images, networks, volumes, or cache? |
| Expansion | Are `-a`, `--all`, or `--volumes` widening the scope? |
| References | Are resources still referenced by containers or projects? |
| Labels | Do labels reliably reflect owners and retention policies? |
| Age | Which timestamp does `until` evaluate for this resource type? |
| Volumes | Must data be preserved, and are backups restorable? |
| Images | Are images required for rollback or offline environments? |
| Cache | How will clearing cache affect build times and costs? |
| Builder | Which Buildx builder is active and where does its cache reside? |
| Shared host | Do other jobs/projects share the same daemon? |
| Preview | Have specific resources been inventoried; is it clear `df` is not a dry-run? |
| Confirmation | Is `--force` bypassing prompts? Is it truly necessary? |
| Audit | Are command, filters, target, operator, and results logged? |
| Verification | Have disk usage and workloads been checked after cleanup? |

## Common Misconceptions

**"docker system prune deletes all Docker resources."** It only cleans resource groups within default scope under unused conditions; volumes require flags, named volumes follow separate rules, and registries are separate systems.

**"Filter until=168h means everything inactive for seven days."** `until` applies based on each resource type's metadata and semantics; for containers, the cutoff may be creation time rather than stop time.

**"Tagged images cannot be deleted by image prune."** `image prune -a` can delete tagged images if no container references them.

**"Volumes not used by running containers can be deleted."** Stopped containers can still reference volumes. Conversely, volumes with no container references may still hold data that must be retained.

**"Mounting a volume means data is permanent."** Volumes are a storage mechanism; durability and recoverability depend on drivers, host/storage backends, and backup policies.

**"docker system df is a dry-run."** It is a disk usage report, not an exact simulation of which resources a specific filter will delete.

**"Read-only or label filters guarantee safety."** Filters only narrow candidates by condition; you must verify labels, target daemon, and data contents.

**"Local pruning deletes images in the registry."** Local daemons and registries have separate lifecycles. Deleting local images does not delete remote artifacts.

**"Frequent pruning is always good."** Overly broad cleanup destroys cache, slows builds, and can remove artifacts needed for rollback.

## Conclusion

Each prune command manages a specific resource group and defines "unused" differently. `container prune` deletes stopped containers; `image prune` defaults to dangling images and `-a` expands to images not used by containers; `network prune` cleans unreferenced networks; `volume prune` requires special attention to anonymous vs. named volumes; `builder`/`buildx prune` manages builder cache; and `system prune` combines multiple groups without replacing specialized cleanup commands.

Before applying filters, confirm the Docker context, understand default scopes, identify scope-expanding options like `-a`, `--all`, and `--volumes`, and only then choose `until` or label filters. Use `system df`, resource listings, `inspect`, and `builder du` to inventory; remember these reports are not dry-runs. For volumes, rollback images, and shared builders, require explicit retention, backups, and approvals. Safe cleanup is a targeted, evidence-backed, and post-verified operation—not a broad prune dropped into cron without understanding its impact.
