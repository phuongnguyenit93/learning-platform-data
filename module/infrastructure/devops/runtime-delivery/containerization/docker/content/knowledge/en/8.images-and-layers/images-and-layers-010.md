# Distinguishing `docker save/load` from `docker export/import`

You need to transfer a Docker image from a build machine to an air-gapped server without Internet access. A colleague suggests using `docker export` because it also creates a `.tar` file. After transferring the file to the other machine and running `docker import`, the new image may contain the application files yet lose its default startup command, environment settings, and layer history. The outcome is completely different from using `docker save` and `docker load`.

Both command pairs exchange data via tar files, yet **they operate on two different objects**:

- **`docker image save` / `docker image load`:** packages and restores **images**, including filesystem layers and metadata needed to reconstruct the image in Docker archive format.
- **`docker container export` / `docker image import`:** exports **the filesystem view of a container** and creates a **new image from a flattened root filesystem**. This process does not fully recreate the structure and configuration of the source image.

This distinction connects directly to how Docker stores images/layers, builds with Dockerfile/BuildKit, manages container data, transfers releases, and verifies artifacts in the software supply chain.

## Learning Objectives

After this lesson, you will be able to:

1. Choose `save/load` correctly when backing up or transferring one or more images between Docker daemons.
2. Choose `export/import` when capturing a container's filesystem state as input to create a new image, while understanding the method's limitations.
3. Distinguish preserved vs. lost data: **layers, history, tags, `CMD`/`ENTRYPOINT` config, environment variables, container writable layer, volumes, and logs**.
4. Perform an experiment producing both tar files and prove they are not functionally interchangeable.
5. Inspect an image after loading, verify CPU/OS architecture, permissions, and risks before deployment.

## 1. Reviewing Three Objects: Image, Container, and Root Filesystem

A **Docker image** contains runtime configuration alongside a set of read-only filesystem layers. Image layers can be shared across multiple images and containers. Images are identified by ID/digest; tags are mutable reference names.

When creating a **container**, Docker uses that image as a base, adding a **writable container layer** and creation-time settings such as networks, mounts, environment variables, and run command. Processes inside the container typically see a **merged root filesystem**: image files and container-specific changes appear under the same directory tree.

```mermaid
flowchart TB
    D["Dockerfile + BuildKit"] --> I["Image: config + read-only layers"]
    I --> A["Container A: image + writable layer A"]
    I --> B["Container B: image + writable layer B"]
    I --> S["docker image save"]
    S --> T["Docker image archive (.tar)"]
    T --> L["docker image load"]
    L --> IR["Restored image"]
    A --> E["docker container export"]
    E --> F["Root filesystem archive (.tar)"]
    F --> M["docker image import"]
    M --> NI["New image: flattened filesystem"]
```

**Key takeaway:** `save` goes from **image** to **image archive**. `export` goes from **container** to **filesystem archive**. Two files sharing the `.tar` extension do not have identical internal structure and metadata.

## 2. Quick Comparison Table

| Criterion | `docker save` → `docker load` | `docker export` → `docker import` |
| --- | --- | --- |
| Input object | One or more **images** | One existing **container** |
| Intermediate output | Docker image archive in tar format | Tar of the root filesystem seen by the container |
| Output after import/load | Restored image with layers and image configuration | **New image** from the exported filesystem state |
| Preserves original layer structure | **Yes** | **No**; data is flattened into the imported filesystem |
| Preserves default image metadata (`CMD`, `ENTRYPOINT`, `ENV`, `WORKDIR`, etc.) | **Yes** | **Not by default**; required metadata must be re-supplied via `--change` or another build method |
| Preserves tags in the archive | **Yes**, if the archive contains matching tags | Only gets the new tag specified at import; source image tags are not kept automatically |
| Includes changes in container's writable layer | **No** | **Yes**, in the exported filesystem, unless inside excluded mounts |
| Includes named volume or bind mount data | **No** | **No** |
| Includes original image Dockerfile/layer history | Image metadata/layers are preserved | Does not restore original build history |
| Includes runtime port publishing, network attachments, restart policies | **No** | **No** |
| Includes logs, running processes, RAM state | **No** | **No** |
| Appropriate purpose | Offline image transfer, saving images, distributing to other machines | Taking a filesystem snapshot for experiments, turning a rootfs into an image |

Neither is a **complete backup** of a running application alongside its database, volume data, secrets, networks, and Compose configuration.

## 3. `docker save`: Exporting Image Artifacts with Layers and Metadata

Primary syntax:

```bash
docker image save [OPTIONS] IMAGE [IMAGE...]
```

Example pulling a small image and saving it to a file:

```bash
docker pull alpine:3.21
docker image save --output alpine-image.tar alpine:3.21
```

The full command `docker image save` is equivalent to the familiar `docker save`. `-o` or `--output` writes the archive to a file. If no output is specified, Docker writes tar data to **stdout**.

The created archive contains the information Docker needs to reload the image, including image layers, image configuration, and tags included in the archive. Docker can store multiple images/tags in a single file:

```bash
docker image save -o release-bundle.tar \
  team/api:1.0 team/worker:1.0
```

This illustrative command works only when both images/tags already exist in the active Docker daemon. This is useful when moving multiple services into a restricted network environment.

### What `save` Does Not Take Along

`docker save` reads **images**, so it does not package:

- Files you edited in the writable layer of a running or stopped container.
- Data in named volumes, bind mounts, or external databases.
- Container IDs, runtime networks, port mappings, restart policies, process state, and Docker logs.
- Separate build cache contents that have not become part of the saved image.

If an application is packaged via Dockerfile, modifying source files or running `docker exec` to change files inside a container **does not update the image**. Therefore, a subsequent `docker save` still writes the old image contents until you build a new image or produce a new artifact through another workflow.

### CPU Architecture and Multi-Platform Images

A tag can point to a multi-platform image while the local daemon holds only the pulled variant, depending on image store and configuration. `docker save` can only save platform variants actually available in the image store accessed by the command.

Recent Docker Engine versions support the `--platform` option on `docker image save` and `docker image load` to select a specific variant; support depends on Docker API version and image store. Never assume a tar created on an ARM64 laptop automatically contains an image runnable on an AMD64 server.

Check the platform of a local image:

```bash
docker image inspect alpine:3.21 \
  --format '{{.Os}}/{{.Architecture}}'
```

When using Buildx for multi-architecture builds, verify which manifests/images are actually produced and distributed before choosing an offline export strategy.

## 4. `docker load`: Reloading an Image Archive

Syntax:

```bash
docker image load [OPTIONS]
```

Load a file created by `save`:

```bash
docker image load --input alpine-image.tar
docker image ls alpine
docker image inspect alpine:3.21
```

Short form:

```bash
docker load -i alpine-image.tar
```

When the archive is valid, Docker loads the layers, configuration, and tags inside the archive. If an image/layer already exists, Docker can reuse existing content instead of creating an independent copy on every load.

Running `docker load` **does not create a running container**: to run it, execute `docker run` or declare services with Compose. Likewise, `load` does not restore volumes, networks, or environment variables passed when previous containers were created.

### Transferring Images to an Offline Machine

A simple workflow:

1. On a machine with registry access, select the **exact image/tag**, pull it, and verify its platform.
2. Run `docker image save -o release.tar IMAGE`.
3. Transfer the file via an authorized channel, verifying checksum and file origin.
4. On the receiving machine, confirm the active Docker daemon, then run `docker image load -i release.tar`.
5. Inspect the image after loading with `docker image inspect`, then create containers with appropriate runtime configuration.

You can compute a file checksum using built-in OS tools, for example in Bash/Linux:

```bash
sha256sum release.tar
```

Here the checksum verifies that **the received tar file has the exact same bytes as the sent file**; it does not prove the image is free of malware or comes from a trusted build source. Pair the archive with commit info, image digest, test results, and artifact verification policies.

> **Tag/digest note:** on load, Docker can restore image ID, layers, and tags from the archive. Do not assume registry `RepoDigests` metadata always appears identically as before saving, or confuse the tar file's checksum with the registry manifest digest. The two checksums describe different objects.

### Compressing Files for Network Transfer

Image archives can be large. In Bash/WSL with compression tools, you can use binary streams:

```bash
docker image save alpine:3.21 | gzip > alpine-image.tar.gz
gzip -dc alpine-image.tar.gz | docker image load
```

Modern Docker Engine versions can also read several compressed archive formats directly via `docker image load -i`. For compatibility with older environments, decompressing into a tar stream as shown clarifies the format being loaded.

**On Windows PowerShell 5.1**, text pipelines may not preserve binary byte streams intact; prefer `docker image save -o file.tar` and `docker image load -i file.tar` or tools capable of preserving binary streams. Never pipe binary tar data through a pipeline that converts output into text strings.

## 5. `docker export`: Exporting a **Container's** Filesystem

Syntax:

```bash
docker container export [OPTIONS] CONTAINER
```

Unlike `save`, the required argument is a **container name or ID**. The container can be running or stopped; when needing a consistent data snapshot, stop or quiesce the application appropriately before exporting.

Example:

```bash
docker run --name rootfs-demo alpine:3.21 \
  sh -c 'mkdir -p /opt/demo; printf "saved-at-runtime\n" > /opt/demo/note.txt'

docker container export --output rootfs-demo.tar rootfs-demo
```

Container `rootfs-demo` exited after writing the file. The exported tar contains the filesystem seen by the container, including `/opt/demo/note.txt` created in the writable layer (provided that path is not obscured by an external mount).

Short form:

```bash
docker export -o rootfs-demo.tar rootfs-demo
```

### Why Is `export` Called Flattening the Filesystem?

When one file comes from the base image and another comes from the writable layer, `docker export` represents them as **files in a single unified directory tree**. It does not preserve lower-layer/upper-layer relationships, Dockerfile instruction history, or image metadata in `docker save` format.

Suppose an image has `/etc/app.conf` containing `mode=default` and a container edits it to `mode=debug`. The rootfs archive carries only the final view `mode=debug` at that path. It provides no information about which underlying image layer created `mode=default`.

Similarly, if a container deleted a file from the image, the rootfs archive normally excludes the file hidden in the final view. This differs from `docker save`: an image archive still keeps original layers, including content that appeared in an earlier layer and was deleted in a later layer.

**Never use `export/import` as a trusted method to "scrub traces of secrets."** An exported root filesystem can still contain secrets in remaining visible files; configurations and logs of build systems, backups, volumes, or other artifacts can hold sensitive data. Control secrets from the build and runtime processes onward.

### Export Does Not Include Volume / Bind Mount Data

This is a major limitation that easily causes data loss if misunderstood. `docker export` **does not export data from volumes attached to the container**. If a volume is mounted over a path containing files in the image, export may capture the filesystem content **underneath the mount**, rather than the contents residing inside the volume.

For example, if a database writes to `/var/lib/postgresql/data` via a named volume, exporting the database container **does not create a database backup**. Data must be backed up using DB- or volume-appropriate mechanisms ensuring transactional consistency and tested recovery.

Other information **absent from a rootfs tar** includes:

| Information | Why Export Does Not Carry It |
| --- | --- |
| Default `CMD`, `ENTRYPOINT`, `HEALTHCHECK`, `EXPOSE`, `WORKDIR` | They are image/container configuration, not raw file contents |
| Env passed via `docker run -e` | Process environment variables do not automatically become files in rootfs |
| Networks, IPs, published ports, DNS | Belong to container runtime configuration |
| Named volumes and bind mounts | Reside outside the exported writable layer/rootfs |
| Docker logs and process state | Not part of a filesystem snapshot |
| Source image history and layers | Export flattens the filesystem view |

## 6. `docker import`: Creating a **New Image** from a Root Filesystem Tar

Syntax:

```bash
docker image import [OPTIONS] FILE|URL|- [REPOSITORY[:TAG]]
```

Using the export output from the section above:

```bash
docker image import rootfs-demo.tar rootfs-demo:imported
docker image ls rootfs-demo
docker image history rootfs-demo:imported
```

Docker reads the rootfs tar and creates a **new image**, typically with a flattened filesystem structure compared to the original layers. Because the archive lacks full Docker image configuration, runtime settings from the source image **do not automatically appear** in the new image.

Run by specifying the command explicitly:

```bash
docker run --rm rootfs-demo:imported \
  /bin/sh -c 'cat /opt/demo/note.txt'
```

Expected output:

```text
saved-at-runtime
```

Now inspect the image's default run command:

```bash
docker image inspect rootfs-demo:imported \
  --format '{{json .Config.Cmd}}'
```

An image imported from a raw rootfs typically lacks a useful default `CMD`. If no command is specified on `docker run`, Docker may report that no command is configured. **Having executable files in the filesystem does not mean the image knows which command to run.**

### Using `--change` to Re-Add Key Configuration

`docker image import --change` supports a subset of Dockerfile-compatible metadata instructions, such as `CMD`, `ENTRYPOINT`, `ENV`, `WORKDIR`, `USER`, and `EXPOSE`. Example creating an imported image with a default command:

```bash
docker image import \
  --change 'CMD ["/bin/sh"]' \
  rootfs-demo.tar rootfs-demo:with-cmd

docker run --rm rootfs-demo:with-cmd \
  /bin/sh -c 'cat /opt/demo/note.txt'
```

To verify the newly added metadata:

```bash
docker image inspect rootfs-demo:with-cmd \
  --format '{{json .Config.Cmd}}'
```

In Bash, single quotes preserve the JSON string of `CMD` verbatim; in PowerShell or other shells, quoting rules may differ. Do not chain a long list of `--change` flags just to guess lost settings: for production applications, rebuilding from a **Dockerfile and trusted build process** is far easier to verify.

### Import Does Not Reconstruct Build History

Even with `--change`, the new image still does not restore the original layer chain or command history from `docker export`. A rootfs tar file contains no prior information about:

- Which layers came from the base image.
- Which `RUN`/`COPY` step created each file.
- Whether earlier layers ever held deleted files.
- Build cache and provenance from the original build.

Thus `docker import` suits turning a rootfs tree into an image or running labs, but is not a way to preserve identity, history, and supply-chain provenance of a tested image.

## 7. Hands-On: Comparing Both Tar Files in the Same Environment

This experiment runs on Docker Engine or Docker Desktop using Linux containers and `alpine:3.21`. Commands use Bash/WSL syntax. In PowerShell, place long commands on one line or adjust line-continuation characters.

**Note:** use `rootfs-demo`, `rootfs-demo:imported`, and `rootfs-demo:with-cmd` strictly for this lab. If your machine already has identically named resources to keep, rename them before proceeding.

### Step 1 – Save the Original Image

```bash
docker pull alpine:3.21
docker image save -o alpine-save.tar alpine:3.21
docker image inspect alpine:3.21 \
  --format 'image={{.Id}} cmd={{json .Config.Cmd}}'
```

`alpine-save.tar` can be used with `docker image load` on another Docker daemon. It contains the original image, not the runtime file you are about to create.

### Step 2 – Create a Container and Modify the Filesystem

```bash
docker run --name rootfs-demo alpine:3.21 \
  sh -c 'mkdir -p /opt/demo; printf "saved-at-runtime\n" > /opt/demo/note.txt'

docker diff rootfs-demo
docker container export -o rootfs-demo.tar rootfs-demo
```

`docker diff` shows paths added/changed/deleted in the container filesystem relative to the image. `rootfs-demo.tar` is a logical snapshot of the current root filesystem, not a Docker image archive.

### Step 3 – Import the Rootfs into a New Image

```bash
docker image import rootfs-demo.tar rootfs-demo:imported

docker image inspect rootfs-demo:imported \
  --format 'image={{.Id}} cmd={{json .Config.Cmd}}'

docker run --rm rootfs-demo:imported \
  cat /opt/demo/note.txt
```

Reading the file must return `saved-at-runtime`: the change in the writable layer entered the exported filesystem and was then imported into the new image.

### Step 4 – Reload the Original Image Archive

```bash
docker image load -i alpine-save.tar

docker run --rm alpine:3.21 \
  sh -c 'if [ -e /opt/demo/note.txt ]; then echo found; else echo absent; fi'
```

Expected output is `absent`. You are running from the original Alpine image, which does not contain changes from the `rootfs-demo` container. Since `alpine:3.21` already exists on the daemon, reloading here mainly illustrates syntax; to verify cross-machine transfer, use another authorized Docker daemon/context.

### Step 5 – Compare Image Structure

```bash
docker image history alpine:3.21
docker image history rootfs-demo:imported

docker image inspect alpine:3.21 \
  --format '{{json .RootFS.Layers}}'

docker image inspect rootfs-demo:imported \
  --format '{{json .RootFS.Layers}}'
```

The imported image is a new artifact created from a flattened rootfs. History/layer outputs can vary by Docker Engine, base image, and image store management. What must be demonstrated is that **`save/load` preserves the image**, while **`export/import` turns a filesystem into a different image**.

### Step 6 – Clean Up Lab Resources

Once certain you no longer need the experimental container:

```bash
docker rm rootfs-demo
```

You can remove the imported test images:

```bash
docker image rm rootfs-demo:imported rootfs-demo:with-cmd
```

If `rootfs-demo:with-cmd` was never created, omit it from the command. `alpine-save.tar` and `rootfs-demo.tar` reside in the directory where you ran the commands; delete them only when you no longer need the results. Never remove the Alpine image serving other containers or projects just to finish this lab.

## 8. Both Files Are Tars: Why Can't the Commands Be Swapped?

A Docker image archive from `docker save` is structured to describe images, configuration, and layers. A rootfs tar from `docker export` describes only files and directories of a flattened filesystem.

Consequently:

- `docker image load -i rootfs-demo.tar` can fail because it cannot find the manifest/config structure expected by the Docker image loader.
- `docker image import alpine-save.tar image:wrong` can create an image whose root filesystem contains **Docker save metadata and layer archives** rather than the runnable application filesystem you want. This is **semantically wrong** even though `import` accepts a tar file.
- `docker save rootfs-demo` targets the wrong object if `rootfs-demo` is only a container name; `save` expects an image. Similarly, `docker export alpine:3.21` is wrong if `alpine:3.21` is only an image name.

Never choose commands solely by the `.tar` extension. Always answer two questions first: **Is the input an image or a container? Should the output preserve the original image or just capture the root filesystem?**

## 9. Selection Scenarios in Development and Operations

| Need | Appropriate Approach | Explanation |
| --- | --- | --- |
| Move a built/tested image to an offline server | **`save/load`** | Preserves layers and image config needed to run again |
| Bring multiple project images into an air-gapped lab | **`save/load`** with multiple images/tags | Can package multiple artifacts in one archive |
| Grab a file generated inside a container for inspection | `docker cp` or an appropriate mount | No need to export the entire rootfs when only one file is needed |
| Turn a container's current root filesystem into an experimental image | **`export/import`** | Accepts loss of layer history and default metadata |
| Move PostgreSQL data residing in a named volume | **Data or volume backup/restore**, not either command pair | Volumes are absent from both rootfs export and image save |
| Move Compose config, networks, and runtime secrets | Store manifests/configs and manage secrets via separate workflows | Image/rootfs tars are not deployment environment snapshots |
| Build reproducible, auditable production images | **Dockerfile + BuildKit + registry** (or `save/load` if offline is mandatory) | Manages build inputs, cache, provenance, and test results |
| Save manual changes made inside a container for investigation | Consider `docker commit` or filesystem export for specific cases | `commit` creates a new image; volumes still require separate handling |

### How Does `docker commit` Differ from `export/import`?

`docker commit CONTAINER REPOSITORY:TAG` creates a new image from a container's filesystem changes and related configuration per command capabilities, without requiring exporting a rootfs tar and re-importing. It still **does not put mounted volume data into the image**.

`docker commit` can be useful in experiments or capturing current state for investigation. For production releases, a Dockerfile build workflow is generally more transparent, traceable, reproducible, and testable than saving manual edits.

### An Image Is Not a Backup of a Running Application

Even when using `save/load` properly, migrating a stateful service still requires preparing:

1. **Data and consistency:** database/volume/object-storage backups and tested restores.
2. **Runtime configuration:** env, secrets, ports, networks, healthchecks, CPU/memory limits.
3. **Compatibility:** CPU architecture, kernel, operating system, external dependencies, and data schemas.
4. **Artifact identity:** image digest, tag, deployment manifest, access permissions, and source verification.

A tar file containing all image layers still cannot substitute for those operational steps.

## 10. Security and Integrity When Transporting Archives

Image tars and rootfs tars can carry executables, configurations, and sensitive data. Apply these principles outside lab environments:

**Establish provenance.** Record image digest, commit, build details, test results, and Software Bill of Materials (SBOM) if required by policy. A successful `docker load` only means Docker could parse the archive format, not that its contents come from a trusted origin.

**Verify files before transfer.** Use checksums and controlled transport channels to detect corrupted or tampered files. When publisher assurance is required, apply organizational artifact signing and verification mechanisms rather than relying merely on a filename like `release.tar`.

**Remember old layers can contain secrets.** A `save`-d image carries all image layers. If a secret was `COPY`-ed in an earlier layer and `RUN rm`-ed in a later layer, it can still be recovered from the earlier layer. Exclude secrets from the build context and use BuildKit secret mounts when build-time secret access is needed.

**Do not trust rootfs tars from unknown sources.** An `import`-ed image can contain malicious binaries, abnormal system files, or risky accounts/configs. Inspect contents and restrict runtime privileges. Never start unfamiliar images with elevated privileges, Docker socket mounts, or real secrets before verification.

**Do not treat flattening as proof of cleanliness.** `export/import` strips layer history, yet also erases audit context. It does not prove the new filesystem is vulnerability-free, secret-free, or built via a secure process.

## 11. Common Errors and Troubleshooting Checks

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `docker save` reports image not found | Passed a container name or image/tag missing in active daemon | `docker image ls`, `docker context show`, confirm tag |
| `docker export` reports container not found | Passed an image name or container was removed | `docker ps -a`, confirm container ID |
| `docker load` cannot read tar | File is not a Docker image archive, corrupted, or wrong path | Check tar origin, checksum, compression format |
| Imported image fails with "no command specified" | Rootfs tar does not carry `CMD`/`ENTRYPOINT` | Specify run command, add `--change`, or rebuild properly via Dockerfile |
| Imported image has app files yet misses `ENV`/`WORKDIR` | Source image metadata was lost on export | Re-add needed metadata and verify, preferring Dockerfile |
| Exported database container yet data is missing | Data lives in a volume/bind mount | Back up/restore volume or DB with proper tools |
| Loaded image on target machine yet wrong platform | Archive lacks matching OS/CPU variant | Check `.Os`/`.Architecture`; build/save for the right platform |
| `load` succeeds yet Compose fails to start | Missing runtime env, secrets, networks, volumes, or wrong tag | Check Compose config and dependent resources |
| Saved image archive is huge | Archive preserves many layers, including redundant files from earlier layers | Optimize Dockerfile, multi-stage builds, remove secrets/unneeded files |
| `docker run` shows old content despite editing files in another container | `save` only captures the image, not container writable layers | Build a new image or use the proper data transfer method |

Before modifying or deleting any image/container, verify the target daemon with `docker context show`. A Docker CLI session may be controlling a remote Docker Engine or a different Docker Desktop environment than expected.

## 12. Self-Check Exercises

**Exercise 1 – Offline image transfer.** A team tested `company/api:2.0` on a CI machine and wants to move that exact artifact to a server without registry access. Which command pair would you pick? What else must be transferred to run it properly?

**Exercise 2 – Runtime-created file.** A container is created from `alpine:3.21`, and then `/opt/report.txt` is created using `docker exec`. If you run `docker save alpine:3.21` and `docker load` on another machine, will the file appear? What if you run `docker export CONTAINER` and then import?

**Exercise 3 – Lost metadata.** The original image has `ENTRYPOINT ["node", "server.js"]`, `WORKDIR /app`, `ENV NODE_ENV=production`. After export/import, the new image contains `server.js` yet fails to run properly. Explain the cause and propose a fix.

**Exercise 4 – Volumes.** A Postgres container writes data to the named volume `pgdata`. You create `postgres-rootfs.tar` using `docker export`. Is this a complete database backup? Why or why not?

**Exercise 5 – Layers and security.** A Dockerfile `COPY`s a credential into an image and runs `RUN rm` in the next step. Between `save/load` and `export/import`, which method preserves the source image's layer history? Can flattening be used to declare the image safe?

### Guided Answers

1. **Exercise 1:** Use `docker image save` on CI and `docker image load` on the target machine; verify image platform, checksum, image digest, runtime configuration, secrets, networks, volumes, and operational permissions.
2. **Exercise 2:** `save/load` does not capture a container's writable layer. `export/import` can carry this file into the new rootfs image if it is not inside an excluded mount.
3. **Exercise 3:** Export carries only the filesystem and does not preserve image metadata in archive format; re-supply configuration via `--change` or build properly with Dockerfile/BuildKit.
4. **Exercise 4:** No. `docker export` excludes data in mounted volumes; back up/restore using PostgreSQL-appropriate data mechanisms.
5. **Exercise 5:** `save/load` preserves original layers. Flattening does not guarantee removing all secrets and strips provenance; prevent secrets from entering the image from build time onward.

## Key Takeaways

**`docker save/load` preserves images; `docker export/import` flattens a container's root filesystem into a new image.** The resulting tar formats serve different purposes and are not interchangeable.

- If the goal is **moving a built and tested image elsewhere**, use `save/load` or distribute via a registry under release procedures.
- If the goal is **capturing the current file state seen inside a container**, consider `export/import` after accounting for lost metadata/layers.
- For **persistent data**, perform separate volume or database backups/restores.
- For **production applications**, manage Dockerfile/BuildKit, image digests, platforms, testing, and artifact provenance rather than relying on manual snapshots.

Distinguishing these four commands clearly helps prevent missing startup commands, wrong image versions, overlooked data, and broken traceability during deployment or system recovery.
