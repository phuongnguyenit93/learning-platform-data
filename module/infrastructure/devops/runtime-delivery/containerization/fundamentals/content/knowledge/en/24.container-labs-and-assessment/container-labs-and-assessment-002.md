# Lab Observing the Writable Layer When Recreating a Container from the Same Digest

Every container created from an image gets its own writable filesystem layer for the duration of that container's lifecycle. Image layers are shared as read-only; changes made while the container runs are stored in the container's writable layer. When a container is removed and a new container is created from the same image digest, Docker creates a new writable layer. Therefore, files created or modified in the old writable layer do not automatically appear in the new container, even though the image digest has not changed.

This lab provides direct observation of the differences between image layers, the writable layer, and volumes. Learners will pin an image by digest, create a container, write and modify files, observe changes with `docker diff`, inspect the image ID and container ID, and then remove the container and recreate it from the same digest. The results must demonstrate that the image remains unchanged, the container ID changes, and data residing only in the old writable layer disappears. An extension places data into a volume to compare storage lifecycles.

This content belongs to the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles.

## 1. Objectives and Expected Outcomes

After completing this lab, learners will be able to:

- Explain the role of read-only image layers and a container's writable layer.
- Pin an image by registry digest instead of relying on mutable tags.
- Create a container and write files into its writable layer.
- Use `docker diff` to observe added, changed, or deleted files.
- Use `docker inspect` to distinguish image reference, image ID, and container ID.
- Remove a container and recreate it from the same digest.
- Prove that the new container's writable layer is a fresh write layer.
- Distinguish data in the writable layer from data stored in a volume or bind mount.
- Choose appropriate storage aligned with an application's data lifecycle.

Expected outcomes:

| Component | Before Removing Container | After Recreating from Same Digest |
|---|---|---|
| Image digest | Unchanged | Unchanged |
| Image ID/config digest | Unchanged on the same platform | Unchanged |
| Container ID | Has value A | Has value B different from A |
| File created in writable layer | Exists | Does not exist |
| Changes observed via `docker diff` | Has changes | Old changes no longer present |
| Data on separate volume | Exists if volume is preserved | Still exists when the same volume is reattached |

## 2. Background: Image Layers and the Writable Layer

Container images are typically represented as multiple filesystem layers. Layers are created during the build process and distributed alongside the image manifest. When creating a container, the runtime stacks the image layers in order to form the filesystem visible inside the container, then adds a writable layer dedicated to that container.

Conceptual model:

~~~text
Filesystem seen by processes in the container
                  |
                  v
       +-----------------------+
       | Writable layer        |  <- container changes
       +-----------------------+
       | Image layer 3         |  <- read-only
       +-----------------------+
       | Image layer 2         |  <- read-only
       +-----------------------+
       | Image layer 1         |  <- read-only
       +-----------------------+
       | Base image            |  <- read-only
       +-----------------------+
~~~

With an OverlayFS-based storage driver, image layers can serve as lower layers and the container's writable layer as the upper layer. An overlay mount presents them as a unified filesystem. The exact implementation depends on the storage driver or snapshotter; not every runtime uses OverlayFS, but the writable-layer lifecycle principle remains essential to understand.

### 2.1. Read-Only Image Layers

Image layers contain the filesystem created during the image build, such as:

- Application executables and libraries.
- Default configuration files.
- Installed runtimes and packages.
- Directories and contents copied (`COPY`) into the image.

Multiple containers can share the image layers of the same image. While a container runs, file writes do not modify these shared layers directly. Copy-on-write or an equivalent mechanism keeps the original layers unchanged.

### 2.2. Container Writable Layer

The writable layer holds changes occurring during a container's lifecycle, such as:

- New files created in the container's filesystem.
- Modified contents of image files.
- Files or directories deleted via whiteout or equivalent metadata.
- Certain filesystem metadata changes.

The writable layer belongs to a specific container. When the container is removed, this write layer is typically discarded along with the container. Creating a new container from the same image creates a new write layer that initially contains none of the changes that existed only in the old write layer.

### 2.3. Copy-on-Write

If a process modifies a file that originates from an image layer, the runtime does not edit the read-only layer. Through copy-on-write, the file is copied up into the writable layer and changes are written there. When reading the unified filesystem, the process sees the new version. Other containers using the same image still see the original content.

For example, an image contains `/etc/app.conf` with default values. Container A edits the file to a test configuration. Container B created from the same image still sees the default configuration because it has its own writable layer.

### 2.4. Deleting Files in the Unified Filesystem

When deleting a file originating from an image layer, the runtime does not delete content from the read-only layer. It records metadata masking that file in the unified filesystem, typically represented as a whiteout in the OverlayFS model. Thus, when a new container is created from the original image, the file reappears if the image still contains it.

### 2.5. The Writable Layer Is Not for Persistent Data Storage

The writable layer is suitable for temporary changes within a container's lifecycle, but unsuitable as the sole storage location for data that must survive recreate, rollback, or rescheduling. Important data should be stored in volumes, managed bind mounts, or external storage services as required by the application.

## 3. Distinguishing Image Digest, Image ID, and Container ID

The lab must pin the exact artifact before observing the writable layer. Three/four identifiers need to be distinguished:

| Identifier | Description | Lifecycle |
|---|---|---|
| Image tag | Human-readable name such as `busybox:1.36` | Can be moved by the registry to point to different content |
| Registry digest | Digest of a manifest or image index, e.g., `repository@sha256:...` | Identifies specific registry content |
| Image ID | ID of the image config used locally by Docker Engine | Unchanged when the same image config is used |
| Container ID | Identifier of a specific container created from an image | Changes each time a new container is created |

Do not use a tag as proof that two containers use the same artifact if the tag is mutable. The lab must retrieve the full digest and use that digest in all container creation commands.

### 3.1. Digest of Multi-Platform Images

If a digest points to a multi-platform OCI image index, the host selects the child manifest matching its OS and architecture. On the same host and same platform, creating two containers from the same index digest selects the same variant, provided the registry and runtime access that exact content.

To keep comparisons straightforward in the lab, use the same Docker daemon, OS/architecture, and platform. Record the daemon's platform alongside the image ID. Do not compare image IDs across two architectures and conclude the image changed, because child manifests and image configs can differ by platform.

## 4. Preparing the Lab Environment

Requirements:

- Working Docker Engine and Docker CLI.
- Permission to pull images from a registry.
- Permissions to create, inspect, stop, and remove containers.
- A Bash terminal or equivalent shell.
- A BusyBox image with a shell can be used to create test files.

This example uses BusyBox 1.36. The tag is used only for the initial pull and to look up the digest. Once the digest is obtained, all remaining steps must use the image reference with the full digest.

### 4.1. Checking Docker

~~~bash
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}} name={{.Name}}'
docker buildx version
~~~

Record the Docker Engine version, OS type, architecture, and Docker context. If the Docker CLI connects to a remote daemon, containers are created on that daemon; do not confuse the terminal host with the host actually running the containers.

### 4.2. Pulling the Test Image

~~~bash
docker pull busybox:1.36
~~~

This command fetches the image to determine its digest and prepare the lab. Do not use this tag for subsequent container creation steps.

### 4.3. Retrieving the Full Registry Digest

~~~bash
docker image inspect --format '{{json .RepoDigests}}' busybox:1.36
~~~

The output is typically a list of repository digests. Choose the full reference belonging to the BusyBox repository, in the form:

~~~text
busybox@sha256:FULL_DIGEST
~~~

The value `FULL_DIGEST` is only a placeholder in the documentation. Replace it with the actual digest returned by the registry and Docker. If `RepoDigests` is empty, query the registry with an appropriate OCI tool or use a digest-form image reference provided by your pipeline; never fabricate a digest.

Assign the actual digest to a variable:

~~~bash
IMAGE_REF='busybox@sha256:FULL_DIGEST'
~~~

Verify that the variable is a digest-based reference:

~~~bash
printf '%s\n' "$IMAGE_REF"
~~~

Do not include a tag in `IMAGE_REF`. If the digest belongs to another repository or a private registry, preserve the exact hostname/repository in the reference.

### 4.4. Pulling Again by Digest

~~~bash
docker pull "$IMAGE_REF"
docker image inspect "$IMAGE_REF"
~~~

This step confirms the digest can be pulled and the image is present in the local store. Record the Image ID, OS, and architecture:

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' "$IMAGE_REF"
~~~

If the digest cannot be pulled, stop the lab and check the repository, access permissions, or digest value. Do not switch to another tag without noting that it represents a different artifact.

## 5. Creating the First Container

Choose an easily recognizable name and ensure it is not already in use:

~~~bash
docker ps -a --filter name=layer-lab
~~~

If an old container named `layer-lab` already exists, inspect it first. Remove only test containers confirmed to belong to the lab; never remove containers belonging to other workloads.

Create a background container:

~~~bash
docker run -d \
  --name layer-lab \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

BusyBox provides a shell and `sleep` in the test image. The loop process keeps the container running so commands can be executed inside via `exec`. If using another image, verify it contains a compatible shell and command.

Check status:

~~~bash
docker ps --filter name=layer-lab
docker inspect --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} status={{.State.Status}}' layer-lab
~~~

Record:

- Container ID (run 1).
- `Config.Image`: the reference used to create the container.
- `Image`: the actual image ID.
- `State.Status`.
- `Created` and `StartedAt` timestamps if detailed records are needed.

Verify the container has no volume mount on the test path:

~~~bash
docker inspect --format '{{json .Mounts}}' layer-lab
~~~

In the basic lab, do not mount a volume at `/lab-data`. If the test path resides on a volume or bind mount, the file will not represent the writable layer and `docker diff` results may differ from expectations.

## 6. Creating Files in the Writable Layer

Create a new directory and file inside the container:

~~~bash
docker exec layer-lab sh -c 'mkdir -p /lab-data && printf "created by container A\n" > /lab-data/note.txt'
~~~

Read the contents:

~~~bash
docker exec layer-lab sh -c 'cat /lab-data/note.txt'
~~~

The file `/lab-data/note.txt` is created in the container's filesystem. Because this path is not a volume or bind mount, the change is written to the writable layer.

### 6.1. Modifying an Existing File in the Image

To observe copy-on-write behavior, you can edit a file in BusyBox if the image has a suitable file. However, file contents and paths may vary by image. A more reliable approach is to create a file and then modify it:

~~~bash
docker exec layer-lab sh -c 'printf "updated in container A\n" >> /lab-data/note.txt'
docker exec layer-lab sh -c 'cat /lab-data/note.txt'
~~~

This is a newly created file in the writable layer that is then updated there. If you want to observe copy-on-write on an original image file, pick a file guaranteed to exist in the image, read its original content, modify it in the container, and compare it against another container created from the same digest.

### 6.2. Creating and Deleting Additional Files

~~~bash
docker exec layer-lab sh -c 'printf "temporary\n" > /tmp/lab-temporary.txt'
docker exec layer-lab sh -c 'rm /tmp/lab-temporary.txt'
~~~

The temporary file is created and deleted within the same writable layer. `docker diff` may reflect changes based on the final filesystem state and storage driver metadata. Do not expect every intermediate operation to always appear as a complete event history.

## 7. Observing Changes with `docker diff`

Run:

~~~bash
docker diff layer-lab
~~~

`docker diff` lists changes to the container's filesystem relative to the image, using common indicators:

| Indicator | Meaning |
|---|---|
| `A` | Added: path was added |
| `C` | Changed: path was modified |
| `D` | Deleted: path was removed |

Illustrative example output:

~~~text
A /lab-data
A /lab-data/note.txt
~~~

Actual output depends on the image, runtime, and files created by running applications. Other changes from processes or the entrypoint may appear. Focus on the paths created by the lab and confirm they lie outside any mounts.

### 7.1. Saving Evidence Before Removal

Save outputs to host files:

~~~bash
docker diff layer-lab > layer-diff-before.txt
docker inspect layer-lab > layer-container-before.json
~~~

These evidence files reside on the host, not in the container's writable layer. An `inspect` file may contain environment variables, mount paths, or sensitive metadata; store it only in a dedicated lab directory and do not share it publicly without reviewing it first.

You can export only the needed fields:

~~~bash
docker inspect --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} created={{.Created}} status={{.State.Status}}' layer-lab > layer-identity-before.txt
~~~

### 7.2. Interpreting `docker diff` Correctly

`docker diff` is a snapshot of filesystem changes Docker records for a container relative to its image. It is not a complete operation log, does not display file contents, and does not accurately measure layer disk usage. Nor is it a tool for listing data inside volumes.

If you need file contents, use `docker exec` while the container is running or `docker cp` to copy files to the host. If you need size measurements, use `docker ps -s` or appropriate storage/runtime tools; size results do not replace file-level inspection.

### 7.3. Verifying the File Still Exists Before Removal

~~~bash
docker exec layer-lab sh -c 'test -f /lab-data/note.txt && cat /lab-data/note.txt'
~~~

Record the expected content and confirm the file truly resides in the writable layer. This serves as the baseline comparison against the new container after recreation.

## 8. Recording the Image ID and Container ID

Retrieve the details:

~~~bash
docker inspect --format 'container_id={{.Id}} requested_ref={{.Config.Image}} image_id={{.Image}}' layer-lab
~~~

Record the Image ID separately:

~~~bash
docker inspect --format '{{.Image}}' layer-lab
~~~

Record the Container ID separately:

~~~bash
docker inspect --format '{{.Id}}' layer-lab
~~~

These two values serve different roles. Image ID represents the image config used by the container; Container ID identifies an instance. When creating a new container from the same image digest on the same platform, the Image ID typically remains the same while the Container ID changes.

If the same digest is a multi-platform OCI image index, the host must use the same platform for comparison. The index digest remains constant while child manifests and image configs differ between `amd64` and `arm64`.

## 9. Removing the First Container

Before removing, check the name and ID to avoid removing the wrong workload:

~~~bash
docker inspect --format 'name={{.Name}} id={{.Id}} image={{.Image}}' layer-lab
~~~

Stop the container:

~~~bash
docker stop --time 10 layer-lab
~~~

Then remove it:

~~~bash
docker rm layer-lab
~~~

When a container is removed, its dedicated writable layer is discarded according to the runtime's storage lifecycle. The image remains in the local image store unless deleted separately. Because `/lab-data/note.txt` existed only in the old writable layer, it no longer belongs to any existing container filesystem.

### 9.1. Do Not Confuse Stop with Remove

`docker stop` only stops the container's processes; it does not remove the container or delete its writable layer. If you start the same stopped container again, changes in its writable layer remain intact.

`docker rm` removes the container and its associated write layer. Creating a new container from the same image is a separate operation that creates a new writable layer.

## 10. Creating the Second Container from the Same Digest

Reuse the exact pinned `IMAGE_REF` variable:

~~~bash
docker pull "$IMAGE_REF"
docker run -d \
  --name layer-lab \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Do not reuse the `busybox:1.36` tag in this step. Pulling by digest confirms the artifact did not change between the two container creations.

Check identity:

~~~bash
docker inspect --format 'container_id={{.Id}} requested_ref={{.Config.Image}} image_id={{.Image}} status={{.State.Status}}' layer-lab
~~~

Expected results:

- `Config.Image` is still the digest-based `IMAGE_REF`.
- Image ID matches the image ID recorded before removal.
- Container ID differs from run 1's container ID.
- Container is in the `running` state.

### 10.1. Verifying the Old File Is Gone

~~~bash
docker exec layer-lab sh -c 'if test -f /lab-data/note.txt; then echo "UNEXPECTED: file exists"; exit 1; else echo "PASS: file absent"; fi'
~~~

Expected output is `PASS: file absent`. The file was created in container A's writable layer, and that write layer was discarded when container A was removed.

### 10.2. Observing `docker diff` on the New Container

~~~bash
docker diff layer-lab
~~~

If the new container has not created or modified files yet, `/lab-data/note.txt` will not appear as a lab change. Other changes from the image entrypoint or processes may appear; inspect specifically for the lab-created paths before drawing conclusions.

Save evidence:

~~~bash
docker diff layer-lab > layer-diff-after.txt
docker inspect --format 'container_id={{.Id}} requested_ref={{.Config.Image}} image_id={{.Image}} created={{.Created}}' layer-lab > layer-identity-after.txt
~~~

## 11. Comparing the Two Container Runs

Summarize the evidence:

| Evidence | Container A | Container B | Conclusion |
|---|---|---|---|
| Image reference | Same digest | Same digest | Requested artifact remained unchanged |
| Image ID | `IMAGE_ID` | `IMAGE_ID` | Same image config on the same platform |
| Container ID | `CONTAINER_ID_A` | `CONTAINER_ID_B` | Two distinct instances |
| File `/lab-data/note.txt` | Present | Absent | Old writable layer was not reused |
| `docker diff` | Had lab changes | No old lab changes | New write layer starts from image state |

Fill the table with actual values from your saved outputs. Do not submit placeholders such as `IMAGE_ID` or `CONTAINER_ID_A` as evidence.

### 11.1. Conclusions from the Experiment

If the digest and image ID remained unchanged while the container ID changed and the test file disappeared, the lab has confirmed:

1. The image artifact did not change.
2. The new container is a new instance.
3. The writable layer attached to the old container was not reused.
4. Changes existing only in the writable layer are not guaranteed to survive recreation.

If the file still exists, check whether the path is mounted from a volume/bind mount, whether the old container was actually removed, whether the `run` command accidentally targeted the same container, and whether the file exists in the base image.

## 12. Extension: Comparing the Writable Layer with a Volume

A volume has a lifecycle independent of a container. Data on a volume can persist after a container is removed, provided the volume itself is not deleted and the new container reattaches that exact volume.

### 12.1. Creating a Named Volume

~~~bash
docker volume create layer-lab-data
docker volume inspect layer-lab-data
~~~

Create container A mounting the volume at `/persistent`:

~~~bash
docker run -d \
  --name volume-lab-a \
  --mount type=volume,source=layer-lab-data,target=/persistent \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Write one file to the volume and one file to the writable layer:

~~~bash
docker exec volume-lab-a sh -c 'printf "kept in volume\n" > /persistent/kept.txt'
docker exec volume-lab-a sh -c 'printf "temporary in container\n" > /tmp/temporary.txt'
~~~

Verify mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' volume-lab-a
~~~

### 12.2. Removing the Container While Keeping the Volume

~~~bash
docker rm -f volume-lab-a
~~~

This command removes the container; the named volume is not deleted because no volume-removal option was used. Create a new container and reattach the same volume:

~~~bash
docker run -d \
  --name volume-lab-b \
  --mount type=volume,source=layer-lab-data,target=/persistent \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Verify:

~~~bash
docker exec volume-lab-b sh -c 'cat /persistent/kept.txt'
docker exec volume-lab-b sh -c 'if test -f /tmp/temporary.txt; then echo "UNEXPECTED"; exit 1; else echo "PASS"; fi'
~~~

Expected results:

- `/persistent/kept.txt` still exists because it resides on the reattached named volume.
- `/tmp/temporary.txt` does not exist because it resided in container A's writable layer.

### 12.3. Volume Cleanup

After saving evidence and confirming data is no longer needed:

~~~bash
docker rm -f volume-lab-b
docker volume rm layer-lab-data
~~~

Remove only the volume created by the lab. Do not run `volume prune` in shared environments because it may delete volumes not belonging to the lab.

## 13. Extension: Bind Mounts

A bind mount attaches a host path into the container filesystem. Because the data resides on the host, it exists independently of the writable layer. Example:

~~~bash
mkdir -p ./layer-lab-host-data
printf "stored on host\n" > ./layer-lab-host-data/host-note.txt

docker run -d \
  --name bind-lab \
  --mount type=bind,source="$(pwd)/layer-lab-host-data",target=/host-data,readonly \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

A `readonly` mount allows the container to read data without writing through the mount. To test persistent writes across recreate, you can use a read-write mount in a separate lab and verify the file on the host afterward.

Bind mounts depend on the host filesystem and paths. With Docker Desktop or a remote daemon, the source path may be handled via a VM or another host; understand where the data actually resides.

## 14. `docker diff` Is Not a Complete Change History

`docker diff` is useful for observing filesystem differences between a container and its image, but it has limitations:

- It does not display the contents of modified files.
- It does not record every operation in chronological order.
- It does not accurately measure writable layer disk usage.
- It does not replace inspecting mounts.
- It does not list data residing on volumes as part of the writable layer.
- Output may vary depending on the storage driver or snapshotter.

For deeper analysis:

- Use `docker cp` to copy files to the host.
- Use `docker inspect` to check `Mounts` and image identity.
- Use `docker ps -s` to view Docker's reported container size information.
- Use runtime storage driver or snapshotter tools when analyzing disk usage.
- Use application logs or filesystem auditing if an operation history is needed.

Do not directly modify Docker's internal storage directories to look for files. Doing so can corrupt metadata or runtime data.

## 15. Factors That Can Skew Lab Results

### 15.1. Using a Tag Instead of a Digest

If a tag is used on the second run, the registry may have moved the tag to a different image. In that case, a missing file might result from a new image rather than a new writable layer. Pin the digest from the start and reuse that exact reference.

### 15.2. File Located in a Volume or Bind Mount

If the test path is mounted, data can survive container removal. Check `docker inspect` `Mounts` and choose an unmounted path for the writable-layer test.

### 15.3. Container Was Only Restarted

`docker restart` stops and starts the same container, so the writable layer is preserved. The lab requires removing the container and creating a new one. Compare Container IDs to confirm.

### 15.4. File Already Exists in the Image

If the base image already contains a file at the test path, the file will appear in the new container. Choose a unique filename or a dedicated lab directory and verify it does not exist before writing.

### 15.5. Application Creates Files at Startup

Some images create caches, PID files, logs, or runtime configs in the writable layer. `docker diff` may show output even before the learner performs any action. Record a baseline right after container startup, then compare changes introduced by the lab.

### 15.6. Cross-Platform Comparison

The same OCI index digest can select different child manifests on AMD64 and ARM64. In this lab, use the same Docker daemon and platform to compare image IDs. If running across multiple platforms, record the child manifest and image ID separately for each platform.

## 16. Review Questions and Extended Exercises

1. Why do two containers from the same image digest have different Container IDs?
2. Why can the Image ID stay the same while the Container ID changes?
3. What happens to a file created in the writable layer when a container is only stopped and started again?
4. What happens to that file when the container is removed?
5. Why does `docker diff` not display file contents?
6. Why does a file in a named volume still exist after recreating the container?
7. Why should database data not be stored in the writable layer?
8. If a digest is an OCI image index, why can the Image ID differ between ARM64 and AMD64?
9. If `docker diff` shows changes outside the lab directory, what should be checked before drawing conclusions?
10. How can you prove two container creations used the exact same artifact rather than merely the same tag?

### 16.1. Exercise: Modifying an Original Image File

Choose a text file already present in the test image. Create two containers from the same digest:

- Container A modifies the file and writes new content.
- Container B only reads the initial file.
- Compare the contents, image ID, and `docker diff`.

The expected result is that A's modification does not alter the filesystem visible in B. Both containers share the read-only image layers while having separate writable layers.

### 16.2. Exercise: Measuring the Writable Layer

Create a large file in the writable layer and observe `docker ps -s` before and after. Then remove the container and recreate it. Compare the displayed size with `docker diff`.

Note: writable layer size can reflect how the storage driver calculates usage and can be affected by copy-on-write, sparse files, or metadata. Do not deduce exact physical disk usage solely from the displayed figure.

### 16.3. Exercise: Proving Volume Independence

Repeat the experiment with a named volume, using two different containers. Write to the volume in container A, remove A, attach the volume to B, and verify the data. Then create B without attaching the volume to confirm the file does not reside in the new writable layer.

## 17. Lab Grading Criteria

| Criterion | Required Evidence | Pass Condition |
|---|---|---|
| Artifact pinning | Image reference with full digest | No mutable tag used during container creation |
| Image identification | Image ID, OS, and architecture output | Image identity and platform recorded |
| Writable change created | Lab-created file in container A | File lies outside all mounts |
| Change observation | `docker diff` output before removal | Test path is visible |
| Proper container removal | Container ID and remove command | Container A no longer exists |
| New container created | Run 2 Container ID and Image ID | Container ID differs; Image ID unchanged on same platform |
| Data loss verification | `test` output showing file absent | Old writable-layer file absent in B |
| Volume distinction | `inspect Mounts` output and file check | Volume file persists when volume is reattached |
| Report | Comparison table and explanation | Conclusions based on digest, IDs, diff, and actual files |

## 18. Result Report Template

~~~text
LAB: Writable layer lifecycle
IMAGE_REF:
PLATFORM:
IMAGE_ID:

CONTAINER_A_ID:
CONTAINER_A_CREATED:
DIFF_BEFORE_REMOVE:
TEST_FILE_CONTENT_BEFORE_REMOVE:

CONTAINER_B_ID:
CONTAINER_B_CREATED:
IMAGE_ID_AFTER_RECREATE:
DIFF_AFTER_RECREATE:
TEST_FILE_PRESENT_AFTER_RECREATE:

VOLUME_NAME (if extension completed):
VOLUME_FILE_PRESENT_AFTER_RECREATE:

CONCLUSION:
~~~

Do not fill in guessed values. Extract values from Docker output and record the collection timestamp. If an error occurs, preserve the exact error message and explain which step did not pass.

## 19. Environment Cleanup

After completing the lab, stop and remove the containers created by the lab:

~~~bash
docker rm -f layer-lab
docker rm -f bind-lab
docker rm -f volume-lab-a
docker rm -f volume-lab-b
~~~

Some commands may report that a container does not exist if the corresponding extension was not performed. Remove only the exact lab container names. If a named volume was created, remove it separately after confirming the data is no longer needed:

~~~bash
docker volume rm layer-lab-data
~~~

The image can be kept for other labs. Do not run `docker system prune` or `docker volume prune` on a shared host to clean up the lab.

## 20. Conclusion

Image layers are shared, read-only filesystem layers; the writable layer belongs to a specific container. When a container is created, the runtime constructs a unified filesystem from the image layers and a new write layer. Changes in the writable layer do not affect the original image or other containers. When a container is only restarted, the container and its writable layer are preserved. When a container is removed and recreated from the same digest, the old write layer is discarded and the new write layer starts clean from the image.

This lab demonstrates this behavior by keeping the image digest constant, writing a file in container A, observing `docker diff`, removing A, and creating B from the same digest. The Image ID stays the same on the same platform, the Container ID changes, and the file residing only in the old writable layer disappears. Data that must persist across recreates must be placed in a volume, bind mount, or external storage system with an independently managed lifecycle.
