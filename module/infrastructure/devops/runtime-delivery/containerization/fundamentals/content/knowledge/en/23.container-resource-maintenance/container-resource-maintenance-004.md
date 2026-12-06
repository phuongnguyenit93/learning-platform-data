# Cleaning Up Stopped Containers and Old Images After Verifying Recovery Needs

In the chapter **Resource Maintenance and Keeping the Practice Environment Stable**, this lesson explains how to reclaim disk space from stopped containers and old images while preserving application recovery capability. An exited container might simply be a finished test run, or it might be an instance that just failed and still holds logs, configuration, or unique data inside its writable layer. An old image might no longer be in use, or it might be a required artifact for rollback or environment reproduction. Therefore, cleanup must begin with inventorying and verifying recovery requirements.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtime, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. Maintaining containers and images is part of runtime operations: unneeded resources should be reclaimed in a timely manner, while data, image digests, and recovery information must be retained according to policy.

## Learning Objectives

After this lesson, learners can:

- Distinguish stopped containers, running containers, and unreferenced images.
- Explain how data in a writable layer differs from data in a volume.
- Inspect containers, images, volumes, networks, and disk space currently in use.
- Determine whether a stopped container is still needed for investigation, recovery, or rollback.
- Verify whether an old image can be re-pulled from a registry by digest.
- Use prune commands with appropriate filters and scopes.
- Avoid accidentally deleting containers, images, volumes, or resources belonging to other projects.
- Understand the impact of `docker compose down` and its options for deleting images/volumes.
- Perform step-by-step cleanup that is logged and auditable.
- Apply similar workflows with Podman and rootless environments.
- Design retention policies and resource management labels for CI/CD.

## 1. Why Clean Up Containers and Images?

Every container and image can occupy storage space on the host. During development and deployment, hosts commonly accumulate:

- Exited experimental containers.
- Old containers after application version updates.
- Intermediate images from multiple builds.
- Candidate or release image tags whose retention period has expired.
- Build cache that is no longer useful.
- Unused networks and volumes.
- Leftover logs or temporary data.

Growing disk usage can cause disk pressure, logging failures, inability to pull new images, or inability to create containers. On CI runners, leftover resources also slow down subsequent jobs and cause name, port, or data conflicts.

However, deleting too early can destroy investigative evidence, unbacked-up writable layers, or images needed for rollback. A good cleanup process balances two goals: reclaiming truly unneeded resources while maintaining verified recovery paths.

## 2. Distinguishing Containers, Images, and Volumes

These three resource types have different lifecycles:

| Resource | What Does It Contain? | What Can Deleting It Lose? |
|---|---|---|
| Container | Runtime configuration, metadata, writable layer, and process state | Writable layer, logs/container metadata, and ability to restart that container |
| Image | Filesystem layers and image configuration used to create containers | Ability to create containers from the local image if no other copy exists |
| Volume | Data stored outside the container's writable layer | Application data preserved across container lifecycles |

A container created from an image has its own writable layer. When an application writes to the container filesystem without using a mount, that data resides in the writable layer. Deleting the container deletes this writable layer.

Volumes and bind mounts have more independent lifecycles. Deleting a container does not normally delete named volumes automatically; depending on the command, anonymous volumes may also be retained or deleted. Do not guess data status from whether a container was deleted: inspect mounts and inventory volumes first.

An image is an immutable layered filesystem template. Deleting an image does not delete data in a volume, though it removes a local artifact source for creating new containers. If the image was pushed to a registry and the digest is still retained, it can be re-pulled; this must be verified against actual access permissions and retention.

~~~mermaid
flowchart TD
    I["Image: shared layers"] --> C["Container"]
    C --> W["Dedicated writable layer"]
    C --> V["Volume / bind mount"]
    W --> X["Deleted with the container"]
    V --> P["Can persist after container deletion"]
    I --> R["Can be re-pulled if registry still retains digest"]
~~~

## 3. Stopped Containers May Still Need to Be Kept

An exited container does not mean a useless container. It may contain information needed to answer:

- Why did the process exit?
- What was the exit code?
- Which configuration did the application receive?
- Which image ID/digest was the container created from?
- Which mounts were attached?
- Were any files written to the writable layer?
- Is the container an instance that needs to restart once a dependency recovers?
- Is its state needed for comparison with a new version?

Before deleting, classify the container:

| Container Group | Recommended Action |
|---|---|
| Passed test job, logs saved, no data to retain | Eligible for cleanup |
| Failed container under investigation | Retain until logs and metadata are collected |
| Old instance still needed for rollback or comparison | Retain for the rollback period |
| Container holding unique data in its writable layer | Back up/export data before deleting |
| Container managed by Compose or automation | Clean up via the proper project/workflow to avoid state drift |
| Container exited due to a recent incident | Investigate root cause before deleting |

If you have not determined which group a container belongs to, do not include it in a broad prune command.

## 4. Inventorying Containers Before Cleanup

List all containers, including stopped ones:

~~~bash
docker ps -a
~~~

View only running containers:

~~~bash
docker ps
~~~

Filter exited containers:

~~~bash
docker ps -a --filter status=exited
~~~

Filter containers created but not yet started:

~~~bash
docker ps -a --filter status=created
~~~

Filter by name or image:

~~~bash
docker ps -a --filter name=orders
docker ps -a --filter ancestor=registry.example.com/team/orders-api:1.4
~~~

`ps` is only an inventory step. Before deleting a specific container, record its ID, name, image, status, creation time, stop time, and management labels.

You can inspect basic details:

~~~bash
docker inspect \
  --format 'Name={{.Name}} Image={{.Image}} Status={{.State.Status}} Exit={{.State.ExitCode}} Finished={{.State.FinishedAt}}' \
  old-orders-api
~~~

Check restart policy, labels, and mounts:

~~~bash
docker inspect \
  --format 'Restart={{json .HostConfig.RestartPolicy}} Labels={{json .Config.Labels}} Mounts={{json .Mounts}}' \
  old-orders-api
~~~

Do not rely solely on container names. Names can be reused or manually assigned. IDs and metadata precisely identify the object.

## 5. Collecting Evidence Before Deleting a Container

If a container stopped due to an error, save logs first:

~~~bash
docker logs --timestamps --details old-orders-api
docker inspect old-orders-api
docker diff old-orders-api
~~~

Each command serves a different purpose:

- `logs`: reads stdout/stderr still available from the logging driver.
- `inspect`: records configuration, state, exit code, mounts, and metadata.
- `diff`: lists changes in the container filesystem relative to the initial image.

`docker diff` helps detect paths altered in the writable layer. It is not a full backup and does not indicate whether data in volumes has been backed up.

If evidence must be saved, write it to an operations artifact directory with proper access controls. Never put secrets or sensitive content into public reports. For data that must be kept, use the application backup procedure or copy specific files from the container before deleting it.

Example of copying a file from a stopped container:

~~~bash
docker cp old-orders-api:/var/lib/app/export.db ./recovery/export.db
~~~

`docker cp` can copy data from a stopped container. Protect the resulting file and verify content/consistency according to the data format. Copying a database file in an inconsistent state does not replace a proper backup.

## 6. Inspecting Writable Layers and Mounts

One of the biggest risks when deleting a container is losing data residing in the writable layer. Determine which data was written to the container filesystem and which data resides in mounts.

View mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' old-orders-api
~~~

View filesystem changes:

~~~bash
docker diff old-orders-api
~~~

Cases to watch for:

- Files written to `/app/data` with no mount: may exist only in the writable layer.
- `/var/lib/app` mounted to a named volume: data resides outside the writable layer.
- Bind mount pointing to a host path: data belongs to the host filesystem.
- Automatically created anonymous volume: may not be easily recognizable by business name.
- Tmpfs mount: data resides in memory and is lost when the container stops/is deleted.

Do not assume all application data resides in volumes. Conversely, do not delete a volume simply because its container used it. Verify whether the volume is shared by other containers or needed for restoration.

### Limitations of `export` and `commit`

`docker export` creates an archive of the container filesystem but excludes contents of mounted volumes. `docker commit` creates a new image from the container's filesystem changes but does not package volume data. Neither command replaces an application backup with consistency verification.

To preserve data, choose a method based on data type: database-native backup, volume snapshot, file-level copy while the application is stopped, or platform backup tools.

## 7. Verifying Recovery Needs Before Deleting an Image

An old image may be needed for rollback, container recreation, or investigating a faulty version. Before deleting an image, answer:

1. Does any workload still need this image?
2. Do any running or stopped containers reference this image?
3. Is the image a release artifact that must be retained per retention policy?
4. Does the registry still retain the exact digest?
5. Does the deployment account still have permission to re-pull it?
6. Might the registry restrict regions, projects, or networks?
7. Are there signatures, provenance, or SBOMs to cross-check?
8. Does re-pull time meet RTO targets?
9. Is a managed cache/mirror available and ready?
10. Is there a tested rollback procedure for that image?

Inspect local images:

~~~bash
docker image ls --digests
docker image inspect registry.example.com/team/orders-api:1.4
~~~

Record `RepoDigests` if present:

~~~bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  registry.example.com/team/orders-api:1.4
~~~

A tag is a mutable reference name. A digest identifies specific manifest content and is better suited for verifying rollback artifacts.

### Checking Whether the Registry Retains the Artifact

If an image must be re-pulled, verify the digest in the registry using credentials equivalent to the deployment environment. For example:

~~~bash
docker pull registry.example.com/team/orders-api@sha256:<digest>
~~~

This command illustrates pulling by digest. Use the actual recorded digest and verify the result. Do not treat the registry UI still showing a tag as definitive proof that the digest can still be pulled; retention, replication, permissions, or garbage collection can affect artifacts.

If a recovery source is unverified, keep the local image or copy the artifact to a managed archive before cleaning up.

## 8. Viewing Disk Space Before Cleanup

Docker provides commands to inspect space usage:

~~~bash
docker system df
docker system df -v
~~~

The output categorizes space for images, containers, local volumes, and build cache. Verbose mode provides per-object details and reclaimable estimates.

Understand that:

- Images may share layers; deleting one tag does not mean freeing the entire displayed size.
- Containers may share image layers while each has its own writable layer.
- Volumes may occupy substantial space even with no attached containers.
- Build cache is a separate resource type, not a deployed image.
- Space usage can change while jobs are building, pulling, or writing data.

Run `docker system df` before and after cleanup to measure actual space reclaimed. Do not merely sum image sizes in the listing because layer sharing causes that sum to differ from freed space.

## 9. Deleting a Specific Verified Container

Once evidence is saved and you confirm the container does not need to be kept, delete it by name or ID:

~~~bash
docker rm old-orders-api
~~~

If the container is still running, the regular command refuses to delete it. Stop it deliberately first:

~~~bash
docker stop old-orders-api
docker rm old-orders-api
~~~

Do not use force as the default approach. `docker rm -f` kills processes and deletes the container immediately, causing operators to skip draining, log capture, or status checks.

For exited containers, `docker rm` deletes container metadata and the writable layer. Volumes are managed separately; do not assume all mounted data is either deleted or kept across every command. Check version documentation and specific mounts before adding volume deletion flags.

Verify after deletion:

~~~bash
docker ps -a --filter name=old-orders-api
~~~

No matching container returned is a confirmation sign that the container has been removed from the list. Record the deleted ID and reason in the maintenance log if auditing is required.

## 10. Bulk Cleaning Stopped Containers

Docker supports container pruning:

~~~bash
docker container prune
~~~

This command deletes stopped containers on the daemon the CLI is connected to. Before confirming, review the candidate list with `docker ps -a` and ensure all eligible containers have been classified.

You can restrict by time:

~~~bash
docker container prune --filter "until=168h"
~~~

This example targets stopped containers created before the specified duration according to Docker's filter rules. Time values and syntax should be checked for your Engine version.

You can use a label filter if your workflow attaches cleanup labels when containers are created:

~~~bash
docker container prune --filter "label=cleanup=eligible"
~~~

Label filters enable cleanup by authorized groups. It is safe only when labels are properly managed and cannot be mistakenly attached to containers that must be kept.

### No Default Dry-Run for Prune

Prune commands do not provide a full dry-run preview mode for every resource type. Manually list and inspect candidates before running prune. On production hosts, save the ID list and selection policy in the maintenance record.

If you cannot prove that all stopped containers matching a filter are safe to delete, delete specific containers individually rather than bulk pruning.

## 11. Deleting Dangling and Unused Images

Dangling images are usually images without referencing tags, often appearing after rebuilding a tag. View images and digests:

~~~bash
docker image ls --filter dangling=true
~~~

Delete dangling images:

~~~bash
docker image prune
~~~

By default, this targets eligible dangling images. This is usually narrower than deleting all unreferenced images, though you still need to check the environment and artifact retention policy.

To review images no longer used by containers and perform a broader cleanup:

~~~bash
docker image prune -a
~~~

The `-a` option extends scope to images not referenced by any existing container. Stopped containers are still existing containers and continue to keep images referenced. Therefore, an old image may only become a candidate after its associated containers are deleted.

You can restrict by age:

~~~bash
docker image prune -a --filter "until=720h"
~~~

This illustrative example retains images newer than roughly 30 days as interpreted by Docker's filter. Verify retention periods against policy and version before running.

### Do Not Confuse Unused Images with Unneeded Images

An image with no referencing container may still be required to:

- Roll back to the most recent release.
- Reproduce an environment for investigation.
- Run a periodic job whose schedule has not triggered yet.
- Support offline deployment when the registry is unreachable.
- Meet retention, audit, or release policies.

Therefore, run prune only after cross-checking images against the retained release/rollback list.

## 12. Cleaning Up Containers and Images in Sequence

A common sequence on hosts with many resources:

1. Inventory containers and images.
2. Determine whether exited containers still need logs, writable layers, or rollback.
3. Back up data and save required metadata.
4. Delete approved containers.
5. Check which images became unused.
6. Verify digests and recovery sources for old images.
7. Delete dangling/unused images using approved filters.
8. Inspect volumes separately.
9. Re-measure space and save the maintenance record.

~~~mermaid
flowchart TD
    A["Inventory containers / images"] --> B["Stopped containers?"]
    B --> C["Check logs, metadata, writable layer, and mounts"]
    C --> D{"Still needed for recovery or investigation?"}
    D -->|Yes| E["Retain or back up first"]
    D -->|No| F["Approve container deletion"]
    E --> G["Evaluate image digest and retention"]
    F --> G
    G --> H{"Verified rollback source for image?"}
    H -->|No| I["Keep locally or archive artifact"]
    H -->|Yes| J["Approve image prune with filters"]
    I --> K["Inspect volumes separately"]
    J --> K
    K --> L["Measure space and record audit"]
~~~

This sequence avoids deleting images while old containers still need them, or deleting containers before saving their unique data.

## 13. `docker system prune` Has a Broader Scope

Docker provides a combined command:

~~~bash
docker system prune
~~~

This command can delete unused resource groups such as stopped containers, networks not used by containers, dangling images, and build cache within the version's default scope.

The `-a` option expands image deletion to images not referenced by containers:

~~~bash
docker system prune -a
~~~

The `--volumes` option can extend cleanup to unused volumes according to Docker version semantics:

~~~bash
docker system prune -a --volumes
~~~

This is a broad command. Before running on hosts with important data, read help for the exact version, check each resource group, and verify backups/retention. Never use this combined command as a blind periodic operation in production.

Some versions include additional flags for build cache or filters. Check:

~~~bash
docker system prune --help
docker image prune --help
docker container prune --help
~~~

Do not assume identical behavior across all Docker Engine versions.

## 14. Volumes Must Be Handled Separately

Volumes typically hold application data and can persist after containers are deleted. Inventory volumes:

~~~bash
docker volume ls
docker volume inspect app-data
~~~

Find containers referencing a volume by inspecting relevant containers:

~~~bash
docker inspect --format '{{json .Mounts}}' orders-api
~~~

Docker has a volume prune command:

~~~bash
docker volume prune
~~~

Default scope and options covering named volumes can vary by version. Some versions offer `-a` to extend to all unused volumes, including named volumes. Read `docker volume prune --help` and inspect specific volumes before deleting.

A volume no longer attached to a container may still contain data needed for recovery. Unused status only reflects current reference relationships; it does not prove the data inside has no value.

Before deleting a volume:

- Identify the owner and service that used it.
- Check the last write timestamp if metadata exists.
- Verify backups and restore capability.
- Check whether the volume is used outside current containers.
- Confirm retention and deletion approval.
- Test restoration when data value is high.

Do not include volumes in automated cleanup merely because their corresponding container has exited.

## 15. Docker Compose: Cleaning Up the Right Project

Compose creates and manages containers, networks, and volumes by project. Always use the exact project name when inventorying:

~~~bash
docker compose -p orders-test ps -a
docker compose -p orders-test config
~~~

Stop and remove the project's containers/networks:

~~~bash
docker compose -p orders-test down
~~~

By default, `down` deletes containers and networks managed by Compose for that project. Named volumes and images are not deleted by default.

Some flags have greater impact:

~~~bash
docker compose -p orders-test down --rmi local
docker compose -p orders-test down --volumes
~~~

- `--rmi local` deletes local images built or pulled per Compose rules.
- `--volumes` deletes named volumes declared in Compose and anonymous volumes attached to containers per command behavior.

Do not use either option without verifying rollback and data requirements. A shared or wrong project name can cause cleanup to affect an unrelated environment.

Before running `down`, check the merged Compose config, project name, and volume mappings. If you only want to clean up a single test container, operating on that specific ID/container may be easier to control.

## 16. Podman and Rootless Environments

Podman provides similar commands to list and clean up containers/images:

~~~bash
podman ps -a
podman container prune
podman images --digests
podman image prune
podman system df
podman system prune
~~~

Podman can run rootless or rootful. A user's storage, containers, and images are normally separate from root's store. Therefore:

- Running `podman` as a regular user operates on that user's rootless store.
- Running `sudo podman` operates on the rootful store.
- Do not use `sudo` to "clean more thoroughly" if the target is rootless resources.
- Check the right user, storage path, and connection before pruning.
- Verify volumes and mounts according to the owning user's permissions.

In multi-user environments, cleanup must run under the account or service account that owns the resources. A prune command in a rootless store does not clean up another user's resources, nor should you try to do so by arbitrarily altering permissions.

## 17. Establishing a Retention Policy for Containers and Images

Manual cleanup is not enough for hosts with many pipelines or services. Define retention by resource type:

| Resource Type | Applicable Policy | Pre-Deletion Condition |
|---|---|---|
| Passed smoke test container | Delete immediately after saving report | Tests finished, needed logs saved |
| Failed container | Keep short-term for investigation period | Logs/metadata collected and ticket filed if needed |
| Old release container | Keep until end of rollback window | New version stable and rollback verified |
| Candidate image | Keep by days or build count | No job still referencing it |
| Release image | Keep per release policy | Digest pullable and retention satisfies RTO |
| Dangling image | Clean up periodically | Not needed for cache/debugging and not used by running builds |
| Test volume | Delete after job if dedicated | No data to retain |
| Production volume | Per dedicated backup/retention | Restore point and approval exist |

Specific retention values must reflect operational targets, disk space, release frequency, registry costs, and RTO/RPO. Do not choose retention days based solely on current free space.

### Applying Labels to Manage Lifecycles

When creating containers, apply labels:

~~~bash
docker run -d \
  --label owner=ci \
  --label project=orders \
  --label cleanup=eligible \
  --label created-by=pipeline \
  nginx:alpine
~~~

Labels support inventorying and filtering. Automatically delete only resources carrying pipeline-managed labels, and ensure cleanup labels cannot be accidentally applied to workloads that must be preserved.

For images, use tag conventions and build metadata to distinguish candidates, releases, and debug images. Tags are just reference labels; retention policies must still cross-check digests and release records.

## 18. Automated Cleanup in CI/CD

CI runners frequently create temporary containers and images. A job can clean up its own resources at the end of a pipeline:

~~~bash
docker rm -f smoke-api-4821 2>/dev/null || true
docker network rm smoke-net-4821 2>/dev/null || true
~~~

This illustrates cleanup using job-specific names. If cleaning up candidate images, delete only tags or image IDs created by that job after reports are saved and local artifacts are no longer needed.

Do not let every job run host-wide prune commands on shared runners. One job could delete containers/images belonging to another running job or clear cache another job needs.

A safer model:

1. Each job uses its own name, labels, network, and project.
2. Jobs delete only resources they created.
3. Failed resources are kept for a bounded investigation window.
4. A separate maintenance task inventories orphan resources.
5. The maintenance task prunes only by approved labels/age.
6. Log deleted IDs and before/after disk usage.

With runners sharing a single daemon, cleanup must coordinate with running job states and never infer ownership solely from resource age.

## 19. Controlled Cleanup Scenario

A sample workflow for a development host or CI runner:

### Step 1: Check Space Usage

~~~bash
docker system df -v
~~~

Record space usage before cleanup.

### Step 2: List Stopped Containers

~~~bash
docker ps -a --filter status=exited
~~~

Cross-reference each container with project, owner, logs, and recovery needs.

### Step 3: Save Necessary Evidence

~~~bash
docker logs --timestamps old-test-api
docker inspect old-test-api > old-test-api.inspect.json
docker diff old-test-api
~~~

Store inspect files in a secure location, control access permissions, and strip sensitive info if sharing.

### Step 4: Delete Approved Containers

~~~bash
docker rm old-test-api
~~~

### Step 5: Check Images After Container Deletion

~~~bash
docker image ls --digests
docker image prune
~~~

Expand to `image prune -a` only after checking retention and rollback.

### Step 6: Inspect Volumes Separately

~~~bash
docker volume ls
docker system df -v
~~~

Do not delete volumes without verifying backup/restore and ownership.

### Step 7: Re-Measure Space and Record

~~~bash
docker system df -v
~~~

Save timestamp, host/context, commands executed, deleted resource IDs, before/after space, and the operator or job that executed them.

## 20. Conditions to Halt Cleanup

Do not proceed with deletion if you encounter any of these situations:

- Cannot determine which project or owner a container belongs to.
- Container recently exited after an incident still under investigation.
- Writable layer holds unbacked-up data.
- Volume contains data with an unknown owner.
- Image is the sole copy available for rollback.
- Registry digest retention or pull permissions have not been verified.
- New deployment is not yet stable or the rollback window has not closed.
- A running job references a resource slated for deletion.
- Context points to a daemon other than the intended host.
- Prune filter is broader than the approved scope.

When uncertain, keep the resource and escalate to the service owner or release workflow. Disk space can always be reclaimed later; deleted data or artifacts with no copy may be unrecoverable.

## 21. Troubleshooting Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `docker rm` says container is running | Container not stopped | Check owner and workload; stop in a controlled manner |
| Exited container cannot be deleted | Wrong ID, permissions, or daemon context | Check context, inspect, and permissions |
| Image prune does not delete expected image | Image still referenced by container or not dangling | Check container references and `-a` scope |
| Disk usage drops very little after prune | Shared layers, volumes, or build cache remain large | View `docker system df -v` |
| Volume does not appear in expected prune | Volume still referenced or filter mismatch | Inspect mounts and volume separately |
| Rollback fails after cleanup | Digest/tag gone from registry or missing permissions | Verify retention, pull by digest, and access |
| Accidentally cleaned up another project's resources | Context/project/filter too broad | Stop cleanup, check audit logs, and restore |
| Rootless Podman does not see images | Using different user/store | Check user and Podman storage context |
| `compose down` deletes unexpected data | Used `--volumes` or wrong project name | Check Compose config and volume mappings |
| Test resources keep reappearing | Pipelines create resources without running cleanup | Check job failures and orphan cleanup |

## 22. Checklist Before Deleting Stopped Containers

- [ ] Confirmed the right Docker context/daemon host.
- [ ] Recorded container ID, name, image, owner, and project.
- [ ] Checked stop time and exit code.
- [ ] Read logs if the container terminated abnormally.
- [ ] Inspected restart policy, labels, environment, and mounts.
- [ ] Inspected writable layer with `docker diff` when needed.
- [ ] Verified there is no remaining investigation or rollback need from the container.
- [ ] Backed up/copied data that must be kept before deleting.
- [ ] Checked whether volumes are shared or needed for restoration.
- [ ] Deleted by specific ID or approved narrow filter.
- [ ] Recorded results and verified container disappearance.

## 23. Checklist Before Deleting Old Images

- [ ] Identified repository, tag, image ID, and digest.
- [ ] Checked whether running or stopped containers reference the image.
- [ ] Determined whether the image falls within a release/rollback window.
- [ ] Verified the registry still retains the exact digest.
- [ ] Checked that the deployment account can pull it.
- [ ] Verified signatures/provenance if required by workflow.
- [ ] Cross-checked service retention and RTO.
- [ ] Checked whether any build/deploy job is using the image.
- [ ] Started with dangling image prune if appropriate.
- [ ] Used `image prune -a` only after approving unused image scope.
- [ ] Recorded digests and before/after cleanup disk usage.

## Common Misconceptions

### Exited containers can be deleted immediately

Stopped containers may still hold logs, metadata, or data in the writable layer. Verify investigative and recovery needs first.

### Deleting a container deletes all volumes

Container writable layers and volumes have different lifecycles. Volumes usually persist independently, though deletion options can change behavior. Inspect mounts before acting.

### Untagged images are unnecessary images

Dangling images may still be valuable for investigation or cache. Check retention and build needs before pruning.

### Unreferenced images can definitely be deleted

An image may be the sole artifact for rollback or offline recovery. Verify digests and re-pull capability first.

### `docker image prune` and `docker image prune -a` are the same

The default command mainly targets dangling images; `-a` expands to unreferenced images. The scopes differ significantly.

### `docker system prune` only deletes images

The combined command can delete stopped containers, unused networks, dangling images, and build cache; extra flags widen scope further. Read help and inventory first.

### `docker system prune --volumes` is always safe

Volumes may hold unique data. Delete only after identifying the owner and verifying backup/restore.

### A tag is enough to guarantee rollback

Tags can move or be deleted. Save artifact digests and verify registry retention.

### Running host-wide prune in every CI job

Runners sharing a daemon may contain resources from other jobs. Jobs should clean up only resources they own; a separate maintenance task handles orphans per policy.

### `docker export` is a full container backup

Export excludes mounted volume contents and does not guarantee database consistency. Use backups suited to the data type.

## Self-Check

1. How do containers, images, and volumes differ in lifecycle and data?
2. Why might an exited container still need to be retained?
3. How is the writable layer affected when a container is deleted?
4. What should `inspect` and `diff` verify before cleanup?
5. Why is `docker export` not a complete backup when a container uses volumes?
6. How do image ID, tag, and digest differ in a rollback workflow?
7. Which resource groups does `docker container prune` delete?
8. How does default `docker image prune` differ from `docker image prune -a`?
9. Why view `docker system df -v` before and after cleanup?
10. What risks arise when using `docker system prune --volumes`?
11. How can labels and filters constrain cleanup?
12. Why should host-wide prune not run from every CI job?
13. When using rootless Podman, which store and user must be checked?
14. Before deleting an old image, what must be verified on the registry?
15. Design a container and image cleanup workflow with backup, rollback verification, approval, execution, and audit steps.

By properly inventorying containers, images, and volumes, verifying recovery sources, and cleaning within a narrow scope, operators can control host disk usage while preserving application investigation and rollback capability.
