# Resource Maintenance and Keeping the Practice Environment Stable

## Distinguishing Dangling Images from Unused Images

When managing a Docker host, the image list often includes images actively used by containers, images that still have tags but are not used by any container, and images that no longer have tags. These three states are not the same. A **dangling image** is an image with no tag and no referencing container. An **unused image** is an image not referenced by any existing container; it may still have a tag. Therefore, every dangling image belongs to the group of images with no container references, but an image with no container references is not necessarily dangling.

This distinction directly affects cleanup. By default, **docker image prune** removes dangling images. **docker image prune -a** is broader: it deletes all images not referenced by at least one existing container, including tagged images. Stopped containers are still existing containers and still hold references to images; looking only at running containers will cause an operator to misjudge which images can be deleted.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Properly distinguishing dangling images from unused images helps control disk usage, preserve artifacts needed for rollback, and avoid accidentally deleting images that stopped containers still need.

### 1. Image, Tag, Image ID, and Container Reference

Before cleaning up, distinguish these identifiers:

- **Image:** an immutable object in terms of filesystem/configuration content used as a template to create containers.
- **Tag:** a mutable name, such as `team/api:1.4` or `team/api:stable`, pointing to an image.
- **Image ID:** the internal identifier of image content/config in Docker Engine, typically displayed as a `sha256` hash.
- **Repo digest:** a digest tied to a manifest or image index in a registry, typically used to pin an exact artifact.
- **Container reference:** a container records the image ID it was created from; it also stores the original image name in its configuration for display/traceability.

A tag is not a copy of an image. Multiple tags can point to the same image ID. When a tag is deleted or updated to another image, the underlying image content may still be kept because another tag or a container still references it.

Check the image list:

~~~bash
docker image ls
docker image ls --no-trunc --digests
~~~

Check both running and stopped containers:

~~~bash
docker container ls
docker container ls -a
~~~

The second command is crucial when determining whether an image is still referenced. An exited container continues to exist in Docker Engine until deleted; the image it uses is still considered referenced by a container.

### 2. What Is a Dangling Image?

A dangling image is an image that has no repository/tag and is not referenced by any container. In Docker CLI output, untagged images usually appear with `&lt;none&gt;` for repository and tag:

~~~text
REPOSITORY   TAG       IMAGE ID       CREATED        SIZE
<none>       <none>    4a12bc34de56   2 hours ago    180MB
~~~

You can list dangling images:

~~~bash
docker image ls --filter dangling=true
~~~

Or get their IDs:

~~~bash
docker image ls --filter dangling=true --quiet
~~~

Situations that commonly create dangling images:

- Rebuilding the same repository/tag moves the tag to the new image; the old image no longer has any tags.
- Deleting the last tag of an image with `docker image rm`.
- Build or retag processes leaving behind intermediate images with no tags and no referencing containers.
- A failed publish/build operation or CI workflow creating temporary images without applying a final tag.

Not every `&lt;none&gt;:&lt;none&gt;` entry should be deleted immediately. Check container references and retention purpose before pruning, especially on hosts shared across multiple environments.

### 3. What Is an Unused Image?

An unused image is an image not referenced by any existing container. Such an image may:

- Have no tag and no referencing container: a dangling image.
- Have one or more tags but no referencing container: an unused tagged image.

Example:

~~~text
REPOSITORY          TAG       IMAGE ID       CREATED       SIZE
team/api            1.4       1ab2cd34ef56   3 days ago    210MB
team/worker         2.1       7ab8cd90ef12   1 day ago     160MB
<none>              <none>    9a10bc11de12   5 days ago    95MB
~~~

Suppose no container references the three images above. `team/api:1.4` and `team/worker:2.1` are unused yet still tagged; `&lt;none&gt;:&lt;none&gt;` is dangling. The default prune command only targets the dangling group. Pruning with `-a` can delete both tagged images because no container is using them.

Having a tag does not mean an image is in use. Tags simply help humans and tools locate images; whether a container references an image is a separate relationship.

### 4. Stopped Containers Still Hold Image References

This is the most common source of accidental deletion. `docker container ls` only lists running containers. To see all containers, use:

~~~bash
docker container ls -a
~~~

Example:

~~~text
CONTAINER ID   IMAGE          STATUS
8d2c...        team/api:1.4   Up 3 hours
9e3a...        team/worker:2.1 Exited (0) 2 days ago
~~~

`team/worker:2.1` is still referenced by the stopped container. Therefore, it does not fall into the unused group under prune rules based on existing containers. If the stopped container is deleted with `docker container rm`, the image may become unused and eligible for `docker image prune -a`.

The reference is held by the container object regardless of whether the container is running. Before deleting a stopped container, check whether it is kept for investigation, auditing, rollback, log inspection, file copying, or restarting.

### 5. Checking Which Image ID a Container Actually Uses

The `Image` field in `docker inspect` is the image ID the container was created from. `Config.Image` is the original reference string, usually the repository/tag name:

~~~bash
docker container inspect --format \
  'Container={{.Name}} ImageID={{.Image}} ConfigImage={{.Config.Image}} Status={{.State.Status}}' \
  api
~~~

Example output:

~~~text
Container=/api ImageID=sha256:1ab2... ConfigImage=team/api:1.4 Status=exited
~~~

`Config.Image` may be a tag that has since changed or no longer exists as a current tag. The image ID identifies the content the container actually references. Therefore, when matching used images, prefer the `.Image` field rather than only comparing `.Config.Image` strings.

List image IDs of all containers:

~~~bash
docker container ls -aq
docker container inspect --format '{{.Id}} {{.Image}} {{.Config.Image}} {{.State.Status}}' $(docker container ls -aq)
~~~

The second command is illustrated for a POSIX-style shell and assumes at least one container exists. If the container list is empty, command substitution produces no arguments; in automated scripts, handle the empty case before calling `inspect`. For PowerShell, pass the ID list using native PowerShell syntax.

### 6. How Tags and Image References Change

Suppose tag `team/api:stable` initially points to image ID A. After building and pushing a new version, the `stable` tag is moved to image ID B:

~~~text
Before:
team/api:stable  ---> image A

After updating tag:
team/api:stable  ---> image B

Old container:
container-old    ---> image A
New container:
container-new    ---> image B
~~~

Image A no longer has a tag, yet `container-old` still references it. Because it still has a container reference, image A is not dangling under the Docker CLI definition and is not unused. Once `container-old` is deleted, image A may become dangling if no other tags or containers reference it.

If image A still has another tag, such as `team/api:1.3`, it is a tagged image. If no container uses it, it is an unused tagged image and is only cleaned up by a broader prune scope.

### 7. Multiple Tags Can Point to One Image

Example:

~~~text
team/api:1.4       \
team/api:stable    +----> image ID 1ab2...
team/api:release   /
~~~

Three tags do not mean three independent images. Deleting one tag does not remove the image if another tag still points to the same image ID or a container references the image.

Inspect tags and digests:

~~~bash
docker image ls --digests team/api
docker image inspect team/api:1.4
~~~

When evaluating disk space, do not sum the `SIZE` of every tag as if each tag stored a separate copy of the data. Docker stores layers that can be shared across multiple images; actual reclaimable space depends on which layers are still used by other images or containers.

### 8. Dangling Images Differ from Build Cache

Images and build cache are two distinct resource types:

- An image is an artifact that can be used to create containers.
- Build cache stores intermediate results to speed up subsequent builds.
- Layers can be shared among multiple images.
- Cache mounts can store dependencies or build tool data separately from the final image.

`docker image prune` cleans up images based on dangling/unused rules. It does not equate to cleaning up all BuildKit cache. Commands related to build cache include:

~~~bash
docker builder prune
docker buildx du
docker buildx prune
~~~

Cache scope depends on the builder/driver and the command used. Do not run `builder prune` simply because you see dangling images; first determine whether space is occupied by images or cache using `docker system df -v`.

### 9. Measuring Disk Space Before Cleanup

View summary:

~~~bash
docker system df
~~~

View details:

~~~bash
docker system df -v
~~~

The output typically separates Images, Containers, Local Volumes, and Build Cache. For images, Docker may show image count, space used, number of images in use, and reclaimable space. Shared layers cause displayed total sizes to differ from the actual space that can be freed.

Before cleaning up, record:

- Number of dangling images.
- Number of unused tagged images.
- Running and stopped containers.
- Build cache usage.
- Volumes and persistent data.
- Images/digests needed for rollback or environment reproduction.

Do not use the sum of `SIZE` in `docker image ls` as an exact figure for space that will be freed. Use `docker system df -v` to understand layer sharing and reclaimable space.

### 10. Default `prune` vs. `prune -a`

The command:

~~~bash
docker image prune
~~~

deletes dangling images. Docker usually prompts for confirmation before proceeding. This is a narrower scope suitable for routine maintenance once dangling rules are understood.

The command:

~~~bash
docker image prune -a
~~~

deletes all images not referenced by at least one existing container. This scope includes tagged images not used by any container. Before running it, verify whether any image is kept as a rollback artifact, deployment cache, or source for upcoming work.

In automation, `-f` can skip the prompt:

~~~bash
docker image prune -a -f
~~~

Only use non-interactive mode when cleanup policy is defined, host scope is clear, retention is appropriate, and jobs have logging/auditing. Do not casually place `prune -a -f` in shared cron jobs or pipelines.

### 11. Time and Label Filters

`docker image prune` supports several filters, depending on the Engine version:

~~~bash
docker image prune --filter "until=168h"
docker image prune -a --filter "until=168h"
~~~

The `until` filter restricts images by creation time, but it does not replace checking references. With `prune -a`, an image still must have no container references to qualify. Newly created unused images may still be cleaned up if they match the filter condition.

Labels can be used to manage temporary images:

~~~dockerfile
LABEL cleanup.scope="ci-temporary"
~~~

And filtered during pruning if supported by policy:

~~~bash
docker image prune -a --filter "label=cleanup.scope=ci-temporary"
~~~

Labels help identify artifacts by convention, not as an absolute protection mechanism. Verify label filter support in the Docker Engine version in operation and ensure labels are applied to the final image.

### 12. Listing Dangling Images Before Deletion

Preview workflow:

~~~bash
docker image ls --filter dangling=true --no-trunc
docker image ls --filter dangling=true --quiet
docker system df -v
~~~

Prune commands lack a standard dry-run mode that lists every object to be deleted before execution. Therefore, record image IDs, tags/digests, and creation times before pruning. In production environments, cross-reference against approved deletion lists and retention policies.

Do not run deletion commands against a stale saved ID list without re-checking. In the meantime, an image might be retagged, a new container created, or a deployment might update references.

### 13. Determining Which Containers Reference an Image

To find containers by image or ancestor, you can use the `ancestor` filter:

~~~bash
docker container ls -a --filter ancestor=team/api:1.4
~~~

The `ancestor` filter can return containers using the specified image or images derived from it, depending on image lineage. This is a useful check, though you must understand its scope; to accurately match containers with image IDs, use `docker container inspect`.

Example of listing containers and image IDs:

~~~bash
docker container ls -aq | xargs -r docker container inspect \
  --format '{{.Name}} {{.Image}} {{.Config.Image}} {{.State.Status}}'
~~~

On Linux, `xargs -r` avoids calling `inspect` when the list is empty. On Windows PowerShell, use native object pipelines/syntax instead of copying POSIX commands verbatim.

If a container is stopped yet retained for investigation, its image remains referenced. To free the image, decide separately whether to delete the old container; do not delete containers solely to make an image eligible for pruning.

### 14. Deleting a Tag Does Not Always Delete Image Content

The command:

~~~bash
docker image rm team/api:1.4
~~~

may only untag `team/api:1.4`. If the same image ID has other tags or container references, the image content is retained.

To remove a specific tag without affecting other tags, specify the exact `repository:tag`. Avoid using the image ID when the goal is only to remove one alias, because operating by ID can affect multiple tags attached to the same image object.

Verify before and after:

~~~bash
docker image ls --no-trunc
docker image inspect team/api:1.4
~~~

After removing the tag, inspecting by that tag will no longer find the reference if untagged; the image may still exist under another tag or via a container reference.

### 15. A Dangling Image May Still Be Held by a Container

Distinguish between an untagged image and an unreferenced image. If the last tag is removed while a container created from that image still exists, the container still holds an image reference by ID. Do not conclude the image can be pruned merely because `docker image ls` shows `&lt;none&gt;`.

Check:

~~~bash
docker container ls -a
docker container inspect --format '{{.Name}} {{.Image}} {{.State.Status}}' CONTAINER
docker image ls --no-trunc
~~~

If a container references that image ID, keep the container or image per operational needs. Once the container is deleted and no other tags/references remain, the image can become dangling and be pruned in the next cleanup.

### 16. Relationship with Multi-Stage Builds and Intermediate Images

Multi-stage builds create multiple stages, not all of which become deployable tagged images. BuildKit may store intermediate results in build cache; some workflows or legacy builders may leave intermediate images visible in the image list.

Do not conflate:

- Final image with a release tag.
- Untagged intermediate image.
- Shared layers.
- BuildKit build cache.

If artifacts are needed for debugging, tag the debug image explicitly or publish separate artifacts per retention policy. Otherwise, clean up cache with appropriate cache tools rather than assuming `docker image prune` will free all build data.

### 17. Impact of Pruning on Rollback and Offline Environments

An image not referenced by existing containers may still be critical:

- Previous release image for rapid rollback.
- Pre-pulled image for offline or restricted-network environments.
- Debug image retained for incident investigation.
- Base image used in upcoming builds.
- Tested image not yet deployed.

Docker does not know the operations team's retention intent. With `prune -a`, tagged images without container references can still be deleted. If images must be kept for rollback or offline deployment, enforce clear retention policies, store images in a durable registry, and pin by digest rather than relying on local images on a single host.

A good rollback workflow should be able to re-pull artifacts by digest from a registry. Local images are only a convenient cache, not the sole reliable release repository.

### 18. Cleaning Up Containers and Images in Controlled Order

If the goal is to reclaim both stopped containers and unreferenced images, understand the sequence:

1. Check running and stopped containers with `docker container ls -a`.
2. Identify which stopped containers must be kept for auditing, logs, debugging, or restarting.
3. Deliberately delete unneeded stopped containers.
4. Re-check image references after containers are deleted.
5. List dangling images.
6. Only use `prune -a` if policy allows deleting unused tagged images as well.
7. Measure post-cleanup space with `docker system df -v`.

`docker container prune` removes all stopped containers matching the filter. It does not only remove containers without image tags; therefore, assess its impact on container logs and metadata separately.

Do not combine `container prune`, `image prune -a`, `volume prune`, and `builder prune` into one blanket command without a policy. Volumes may hold persistent data; image cleanup does not need to delete volumes.

### 19. Distinguishing `image prune` and `system prune`

| Command | Primary Scope |
|---|---|
| `docker image prune` | Dangling images |
| `docker image prune -a` | Images not referenced by existing containers |
| `docker container prune` | Stopped containers |
| `docker volume prune` | Volumes not used by containers, per Engine rules and filters |
| `docker network prune` | Networks not used by containers |
| `docker builder prune` | Builder build cache |
| `docker system prune` | Combined cleanup of stopped containers, unused networks, dangling images, and build cache |
| `docker system prune -a` | Broader image scope, deleting unreferenced images along with other resource types per command |

The `--volumes` option can extend `system prune` to unused volumes. Always read help for the exact Docker version before using combined commands:

~~~bash
docker system prune --help
docker image prune --help
~~~

Images and volumes have different lifecycles. Images are artifacts that can be re-pulled from registries; volumes may hold irreplaceable business data. Never use image cleanup as a pretext to delete volumes.

### 20. Safe Cleanup Workflow on a Shared Host

A practical workflow:

**Step 1 — Snapshot Current State**

~~~bash
docker system df -v
docker image ls --no-trunc --digests
docker container ls -a
~~~

**Step 2 — Identify Dangling Images**

~~~bash
docker image ls --filter dangling=true --no-trunc
~~~

**Step 3 — Cross-Reference Container References**

~~~bash
docker container ls -aq | xargs -r docker container inspect \
  --format '{{.Name}} {{.Image}} {{.Config.Image}} {{.State.Status}}'
~~~

**Step 4 — Mark Images to Retain**

Retain images used for rollback, investigation, offline deployment, or scheduled jobs. Cross-check digests with the release inventory if available.

**Step 5 — Clean Up Dangling Images**

~~~bash
docker image prune
~~~

**Step 6 — Expand to Unused Tagged Images Only When Authorized**

~~~bash
docker image prune -a
~~~

**Step 7 — Re-Measure Space and Verify**

~~~bash
docker system df -v
docker image ls
docker container ls -a
~~~

In production, run within an appropriate maintenance window or supervised cleanup schedule. Record image counts, reclaimed space, timestamp, and operator/automation identity.

### 21. Automating Cleanup with Retention

Do not rely solely on a rule to "delete every image without a container." You may need to retain recent releases or images by label:

- Retain recent release tags in the registry.
- Retain digests referenced by deployment manifests.
- Retain rollback images for an agreed period.
- Delete temporary CI images after a retention period.
- Clean local cache by capacity and schedule without replacing registry retention.

If automating pruning, separate discovery and deletion. Discovery generates a candidate list; policy checks tags/digests, creation time, owner, and deployment status; deletion runs only on the approved set.

On multi-team hosts, a single project's pipeline should not delete shared images without host admin privileges. Use dedicated runners, quotas, registry retention, or label/namespace-scoped cleanup.

### 22. Hands-On Exercise: Observing Dangling and Unused Images

Build a test image:

~~~bash
docker build -t lab/resource-demo:v1 .
docker image ls lab/resource-demo
~~~

Create and stop a container:

~~~bash
docker run -d --name resource-demo lab/resource-demo:v1 sleep 300
docker stop resource-demo
~~~

Check:

~~~bash
docker container ls -a --filter name=resource-demo
docker image ls --filter dangling=true
~~~

The image is still referenced by the stopped container, so it is not yet unused. Delete the lab container:

~~~bash
docker rm resource-demo
~~~

Now the image has a tag but no referencing container. It is an unused tagged image, not dangling. Check:

~~~bash
docker image ls lab/resource-demo
docker image ls --filter dangling=true
~~~

Try removing the tag:

~~~bash
docker image rm lab/resource-demo:v1
docker image ls --filter dangling=true
~~~

If the image no longer has a tag or any container reference, it may appear in the dangling list. Clean up the test image:

~~~bash
docker image prune
~~~

Perform this lab only on a Docker host meant for practice. If an image is shared with other work, do not delete that tag or container.

### 23. Common Misconceptions

| Misconception | Reality |
|---|---|
| Dangling and unused mean the same thing | Dangling means untagged and unreferenced by containers; unused images may still have tags |
| Stopped containers no longer hold images | Exited containers hold references until the container is deleted |
| A tagged image is definitely in use | A tag is just a name; the image may have no referencing container |
| Deleting one tag always frees the image | Other tags or container references can keep image content alive |
| `docker image prune` deletes all unused images | By default it only deletes dangling images; `-a` expands to all images not used by existing containers |
| `docker image prune` cleans build cache | Build cache has its own prune commands |
| Summing image `SIZE` equals reclaimable space | Layers can be shared across images; reclaimable space differs from total `SIZE` |
| `system prune` can be used without affecting data | `system prune` has broader scope; volumes must be reviewed separately |
| Local images without container references are useless | They may be needed for rollback, offline deploys, or upcoming tasks |

### 24. Checklist Before Deleting Images

- [ ] Distinguished dangling images from unused tagged images.
- [ ] Checked all containers with `docker container ls -a`, not only running ones.
- [ ] Verified actual image IDs in the `.Image` field of container inspect.
- [ ] Checked tags, digests, and aliases pointing to the image.
- [ ] Confirmed whether the image is needed for rollback, debugging, or offline deployment.
- [ ] Checked disk usage with `docker system df -v`.
- [ ] Distinguished images from BuildKit cache and volumes.
- [ ] Listed candidates before running prune.
- [ ] Used `docker image prune -a` only when policy permits deleting unused tagged images.
- [ ] Avoided `-f` in automation without clear retention, auditing, and scope.
- [ ] Confirmed stopped containers are no longer needed before deleting containers.
- [ ] Re-measured space and saved post-cleanup results.

Dangling images and unused images are related but not identical concepts. A dangling image is both untagged and unreferenced by any container; an unused image simply has no container references and may still carry tags. Stopped containers still hold image references, tags can move while image IDs remain unchanged, and layers can be shared across multiple images. Use `docker image prune` for dangling images, and use `docker image prune -a` only when you want to clean up unused tagged images after checking retention. Cross-referencing containers, image IDs, digests, build cache, and volumes before cleanup frees space while preserving artifacts required for operations and rollback.
