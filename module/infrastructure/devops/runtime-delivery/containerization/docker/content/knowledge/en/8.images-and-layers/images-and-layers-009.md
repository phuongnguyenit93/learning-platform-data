# Building Images with a Dockerfile vs. Capturing Containers with `docker commit`

A Docker image can be created in two very different ways: **describing build steps in a Dockerfile and running `docker build`**, or **working directly inside a container and using `docker commit` to capture the container's changes into a new image**. Both approaches can produce a runnable image, yet they differ sharply in provenance auditability, reproducibility, cache utilization, and operational safety.

This lesson belongs to the **Images and Layers** chapter of the Docker module. Understanding the difference helps establish packaging workflows with Dockerfile/BuildKit, explain writable layers, optimize caching, secure the supply chain, and handle situations arising during deployment or container troubleshooting.

> **Scope:** Hands-on examples use the Linux container `busybox:1.36`, a working Docker Engine or Docker Desktop, and a dedicated test directory. Never use production containers to create release images. If the BusyBox image is not yet present locally, Docker can pull it from the registry.

## 1. Images, Layers, and Writable Layers

An **Image** is a collection of filesystem content and configuration metadata used to create containers. For typical Linux images, content is organized into shareable **layers**. When creating a container, Docker provides a **dedicated writable layer** for the container on top of the image's read-only layers via an appropriate filesystem/snapshotter mechanism.

```mermaid
flowchart TB
    subgraph IMG["Image: read-only layers"]
        L1["Base image layer"]
        L2["Layer adding files / application"]
        L3["Layer modifying filesystem"]
    end
    L1 --> L2 --> L3
    L3 --> C1["Container A: private writable layer"]
    L3 --> C2["Container B: private writable layer"]
    C1 --> P1["Process A"]
    C2 --> P2["Process B"]
```

For instance, two containers created from the same image can read the same base layers, yet modifying `/app/config.json` inside container A will not automatically alter container B's file. When A is removed, changes existing only in A's writable layer are lost, except for data placed in persistent storage such as volumes/bind mounts.

Key distinctions:

| Concept | Function | Is It a Filesystem Layer? |
| --- | --- | --- |
| Image layer | Represents filesystem changes; images can share identical layers | Yes |
| Image config/metadata | Holds settings such as `CMD`, `ENTRYPOINT`, `ENV`, `WORKDIR`, `USER` | Does not necessarily create a new filesystem layer |
| Container writable layer | Records filesystem changes specific to a container | Yes, managed as a writable snapshot/layer |
| Named volume/bind mount | Provides a data storage path independent of the writable layer | Not part of the image's layers |
| Image tag | Friendly reference name such as `app:1.0` | No; a tag can point to a different image |
| Image ID/digest | Content-based identifier used to verify a specific version | Not the name of a single individual layer |

When explaining Dockerfiles, people often say "each instruction creates a layer," yet to be precise: instructions like `RUN`, `COPY`, and `ADD` produce filesystem changes, while metadata-only instructions such as `CMD` or `ENV` can create history/config records **without creating a new filesystem data layer**. The BuildKit backend and image store can affect how results are stored, cached, and presented.

## 2. Two Paths to Creating Images

```mermaid
flowchart LR
    A["Source code + Dockerfile + build context"] --> B["BuildKit / docker build"]
    B --> I1["Image A: has build recipe"]
    P["Base image"] --> C["docker run creates container"]
    C --> D["Manual file and config edits in container"]
    D --> E["docker commit"]
    E --> I2["Image B: snapshot of changes"]
    I1 --> R["docker run: create new container"]
    I2 --> R
```

| Criterion | Dockerfile + `docker build` | `docker commit` |
| --- | --- | --- |
| Inputs | Dockerfile, build context, base image, build arguments | Existing container and its changes |
| How changes are described | Transparent declarative steps, version-controllable | Manual actions or scripts executed inside the container; hard to reconstruct fully from the image |
| Reproducibility | Can be re-run from source; pin dependencies and external sources to improve repeatability | No automated recipe describing each change |
| Caching | BuildKit can reuse results from build steps | No per-Dockerfile-instruction cache workflow |
| Reviewability | Diff Dockerfile, source code, arguments, and CI | Mainly inspect/diff state afterward; hard to prove exact creation steps |
| Metadata | Declared via `CMD`, `ENV`, `USER`, `LABEL`, etc. | Inherits container/image config and allows limited edits via `--change` |
| Data in volumes/bind mounts | Not automatically baked into the image; only `COPY`/`ADD` from build context or authorized mechanisms include files | **Does not include data in mounted volumes inside the committed image** |
| Typical use | Building applications, CI/CD, production images | Temporary snapshot while debugging, saving an experimental change for analysis |

**Practical conclusion:** Prefer **Dockerfile + build** for releasable, auditable images. Use `docker commit` when you need to quickly preserve an experimental state; once you identify the needed change, translate it into a reviewable, repeatable Dockerfile step or deployment configuration.

## 3. Creating Images with a Dockerfile: Documenting the Build Process

A Dockerfile is a text file describing how to build an image. It shows others **where the image came from and what steps were performed**, especially when committed to Git alongside the application.

### 3.1. Minimal Runnable Example

In **an empty lab directory on a machine with Docker CLI**, create two files:

`Dockerfile`

```dockerfile
FROM busybox:1.36
WORKDIR /app
COPY message.txt /app/message.txt
RUN printf 'build_source=Dockerfile\n' > /app/build-source.txt
CMD ["sh", "-c", "cat /app/message.txt && cat /app/build-source.txt"]
```

`message.txt`

```text
Hello from Dockerfile
```

Then run from the directory containing both files:

```bash
docker build -t image-lab:dockerfile .
docker run --rm image-lab:dockerfile
```

Expected output:

```text
Hello from Dockerfile
build_source=Dockerfile
```

Meaning of each Dockerfile line:

- `FROM` selects the base image and its existing layers.
- `WORKDIR` sets the default working directory inside the image.
- `COPY` brings `message.txt` from the **build context** into the image.
- `RUN` executes a command **at build time**, creating a file in the image filesystem.
- `CMD` specifies the default program **when running a container from the image**, not a command executed during build.

The trailing `.` in `docker build -t image-lab:dockerfile .` is the **build context**, i.e., the source directory the builder is permitted to access. Files outside the context cannot be accessed directly by `COPY` using arbitrary host paths.

### 3.2. Inspecting the Image and Build Steps

```bash
docker image ls image-lab
docker image history image-lab:dockerfile
docker image inspect --format '{{.Id}}' image-lab:dockerfile
docker image inspect --format '{{json .RootFS.Layers}}' image-lab:dockerfile
docker image inspect --format '{{json .Config.Cmd}}' image-lab:dockerfile
```

`docker image history` displays build history records, usually tied to the instructions used. `.RootFS.Layers` displays filesystem layer digests per the image config. **Do not count history lines and conclude there are that many filesystem layers:** metadata instructions and build tooling can produce history entries without data layers.

`docker image inspect` reads configuration and ID. Having tag `image-lab:dockerfile` is merely a name reference; to pin versions on deployment, systems can use registry digests under release control processes.

### 3.3. Caching, Step Ordering, and Reproducibility

BuildKit can reuse results from previous build steps if relevant inputs have not changed. In the example Dockerfile, editing `message.txt` causes `COPY` and subsequent dependent steps to re-run. This does not mean every step across every stage always re-executes; cache calculation depends on the builder and dependency graph.

For larger applications, separate dependency installation from copying frequently changing source code:

```dockerfile
# Illustrative example of cache organization
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

When editing application files without changing `package-lock.json`, the dependency installation step can hit cache instead of re-running. This Node example requires an actual project with compatible `server.js`, `package.json`, and lockfile; it serves only to illustrate step ordering, not as a standalone lab.

Create `.dockerignore` to exclude build output directories, temporary files, `.git`, local dependencies, or files holding sensitive data from the build context when unnecessary. **Never use `ARG` or `ENV` to bake passwords into an image**; with BuildKit you can use secret mounts during build steps per official documentation.

A Dockerfile **does not automatically guarantee identical builds**: if the base image uses a mutable tag, packages are downloaded without pinned versions, or steps rely on external APIs/networks, two builds can receive different contents. To improve reproducibility, pin base images by digest when appropriate, lock dependencies, manage tool versions, and record provenance.

## 4. Capturing a Container with `docker commit`

`docker commit` creates a new image from the filesystem changes of an existing container along with appropriate image configuration. This behavior is helpful when you have **edited or experimented directly** inside a container and want to quickly save the result to test in a new container.

### 4.1. Runnable Example on BusyBox

Create a container from the base image and keep it running:

```bash
docker run -d --name image-lab-work busybox:1.36 sleep 3600
docker exec image-lab-work sh -c 'mkdir -p /app && echo "Hello from commit" > /app/message.txt'
docker exec image-lab-work cat /app/message.txt
```

Changes to `/app/message.txt` reside solely in container `image-lab-work`'s writable layer. Inspect changes against the base image filesystem:

```bash
docker diff image-lab-work
```

Output can contain codes `A` (*added*), `C` (*changed*), or `D` (*deleted*), such as `A /app` or `A /app/message.txt`. `docker diff` shows **which files changed in the container's writable layer**, but does not replace reading a Dockerfile or an exact log of actions performed.

Capture into an image and declare a new default command:

```bash
docker commit --message "Test adding message.txt" \
  --change 'WORKDIR /app' \
  --change 'CMD ["cat", "/app/message.txt"]' \
  image-lab-work image-lab:commit

docker image ls image-lab
docker run --rm image-lab:commit
```

The new container created from `image-lab:commit` will print:

```text
Hello from commit
```

Passing `--change` is necessary in this example because the original container was started with `sleep 3600`. If you commit without changing the default command, the new image could keep using `sleep 3600` or inherited settings, so running the image would not automatically print the file.

Read metadata after commit:

```bash
docker image history image-lab:commit
docker image inspect --format '{{json .Config.Cmd}}' image-lab:commit
docker image inspect --format '{{json .RootFS.Layers}}' image-lab:commit
```

Commit image history usually shows an added filesystem change over the base image, yet **does not replay individual `docker exec` commands** the user typed. You get the *final snapshot*, not a complete recipe to repeat every change.

### 4.2. What Does `docker commit` Save and What Does It Not Save?

| Data / Information Type | Result on Commit |
| --- | --- |
| Files created/modified/deleted in container's writable layer | Reflected in the new image's filesystem |
| Base image layers | Used as the foundation of the new image |
| Appropriate image/container metadata | Inherited or partially edited via `--change` |
| Data in named volumes, bind mounts, or mounted volumes | **Not included in the image created by `docker commit`** |
| Files in temporary mounts like `tmpfs` | Outside the image writable layer and not snapshotted as image file changes |
| Running processes, RAM, TCP connections, and OS state | Not frozen into the image to resume as a live running process |
| Host/runtime flags such as `-p`, `--network`, CPU/RAM limits | Should not be expected to carry over via commit; must be set when running containers |
| Full shell history and sequence of manual actions | Not saved as reliable build documentation |

**Common pitfall:** If you mount a volume at `/data`, create `/data/result.txt`, and run `commit`, a new container launched from the committed image **does not automatically have that volume data**. Some metadata declaring volume paths may exist depending on configuration, yet **the mounted data contents** do not enter the image. Never use `docker commit` as a substitute for volume backups.

### 4.3. Containers Are Temporarily Paused During Commit

Under Docker's default behavior, a container and its processes are **paused during commit** to reduce the risk of snapshotting the filesystem while processes are actively writing data. This **does not turn commit into an application-consistent snapshot** when database transactions, queues, or volume data require coordination.

The Docker CLI has an option not to pause during commit (current docs show `--no-pause`; some versions use `--pause=false`). Skipping the pause lets files change while copying, making results even less consistent. Avoid committing applications actively serving users with continuous writes.

### 4.4. Limitations of `--change`

The `--change` flag applies only **certain** Dockerfile instructions to the new image metadata. Docker supports instructions such as:

```text
CMD
ENTRYPOINT
ENV
EXPOSE
LABEL
ONBUILD
USER
VOLUME
WORKDIR
```

Example:

```bash
docker commit --change 'ENV APP_MODE=debug' \
  --change 'CMD ["cat", "/app/message.txt"]' \
  image-lab-work image-lab:debug
```

You cannot pass `docker commit --change 'RUN apk add ...'` or `--change 'COPY ...'`: **`RUN` and `COPY` are not in the supported list**. To repeat such filesystem changes clearly and reviewably, move to a Dockerfile.

## 5. Key Experiment: Data in Volumes Does Not Enter a Committed Image

This short experiment helps prevent a major backup mistake.

```bash
# Create a dedicated volume for the lab
docker volume create image-lab-data

# Create a container with both a writable layer and a mounted volume
docker run -d --name image-lab-volume \
  -v image-lab-data:/data \
  busybox:1.36 sleep 3600

docker exec image-lab-volume sh -c 'mkdir -p /app; echo layer-file > /app/inside-image.txt'
docker exec image-lab-volume sh -c 'echo volume-file > /data/only-on-volume.txt'

# Commit the image and run a new container WITHOUT mounting the volume
docker commit image-lab-volume image-lab:volume-check
docker run --rm image-lab:volume-check sh -c \
  'cat /app/inside-image.txt; if test -e /data/only-on-volume.txt; then echo unexpected; else echo volume-not-in-image; fi'
```

Expected output:

```text
layer-file
volume-not-in-image
```

`/app/inside-image.txt` resided in the writable layer and thus entered the committed image. `/data/only-on-volume.txt` resided in an external volume and was not committed. This depends on **actual storage location of the file**, not directory naming or whether the container is running or stopped.

Clean up resources created specifically for the experiment:

```bash
docker rm -f image-lab-volume
docker volume rm image-lab-data
```

**Caution:** remove only the `image-lab-data` volume created by this exercise. In production, removing the wrong volume can cause permanent data loss.

## 6. Comparing Results: Both Run, Yet Control Differs

After the experiments, both `image-lab:dockerfile` and `image-lab:commit` work with `docker run`. Use these commands to see the differences clearly:

```bash
docker image ls image-lab
docker image history --no-trunc image-lab:dockerfile
docker image history --no-trunc image-lab:commit
docker image inspect --format '{{json .Config.Cmd}}' image-lab:dockerfile
docker image inspect --format '{{json .Config.Cmd}}' image-lab:commit
```

**How to interpret:**

- The image built from a Dockerfile has instructions reflecting the build steps documented in source. The Dockerfile remains a **file storable in Git**, allowing review whenever base images, libraries, or configurations need updates.
- The committed image holds **the final result** of writable layer changes. `history` cannot recover the commands used to create each file, when dependencies were downloaded, why edits occurred, or which tests ran.
- Both are identified by image ID; tags can move, so record the appropriate image ID or digest in verification logs.

In practice, a committed image can still **boot** on another machine if the environment is compatible and the image is transferred properly, yet reproducing it accurately from source based solely on a committed image is very difficult because there is no build recipe.

### Image Commit Is Not a Process Checkpoint

`docker commit` captures image filesystem/config; it **does not** save CPU registers, RAM, sockets, or running tasks to resume at the exact prior instruction. Restoring a running process via checkpoint/restore requires a different mechanism and specific runtime support; do not conflate that concept with images.

### Image Commit Differs from `docker export`

`docker export` exports a container filesystem to a **tar archive** (omitting full image metadata such as `CMD`/`ENTRYPOINT`). `docker import` can create an image from a tar, though original image metadata may not be preserved like `docker commit`. Meanwhile, `docker save`/`docker load` transfer images along with metadata/layers. These commands solve different needs and should not be treated as equivalents to Dockerfile builds or volume backups.

## 7. Choosing the Right Approach by Scenario

| Scenario | Recommended Approach | Reason |
| --- | --- | --- |
| Build and release APIs, workers, or web apps | Dockerfile + BuildKit | Authoritative source, review, CI/CD, caching, and dependency control |
| Run tests against source changes after every Git commit | Dockerfile + build pipeline | Builds from a known source commit, records artifact version |
| Debugging inside a container and want to quickly save edited files | Temporary `docker commit` | Fast, preserves a snapshot for further inspection |
| Edited a container manually and want to ship the change to production | Translate changes into Dockerfile/source and rebuild | Reproducible, verifiable, and security-reviewable |
| Back up a database stored in a volume | Dedicated DB/storage backup | Commit does not include mounted volume data in the image |
| Change a config variable when running a container | `docker run -e`, `--env-file`, Compose | No need to build a new image just to change runtime config |
| Save an evidence file from a stopped container | `docker cp` | Extracts the exact file needed for investigation without creating a new image |

## 8. Implications for Security, Size, and Supply Chain

**Risk of storing secrets.** If you copy a token into a writable layer and run `docker commit`, the token can enter the new image's layer. If a Dockerfile `COPY`-ed a secret and deleted it in a later `RUN`, the secret may still remain in a lower layer. Therefore, **never embed secrets into layers**; use BuildKit secrets at build time and runtime secret-provisioning solutions per environment policy.

**Risk of "nobody knows what changed."** Image commits are quick yet hide exactly which `apt` or `apk` commands, config edits, or dependency installs were run. Vulnerability scanning, SBOM generation, library tracing, and change approval become much harder than with source-backed build pipelines.

**Image size.** Using multiple Dockerfile steps does not mean the final image is larger than a commit. Image quality depends on which files enter the image, package caches, and data-bearing layers; a large file added and removed later can linger in lower layers. Multi-stage builds bring only final artifacts into the runtime stage, trimming unneeded data. Commits can also drag along caches, temp files, logs, or manually installed dependencies from the writable layer.

**Reproducibility and provenance.** For production images, manage Dockerfiles and source in version control, pin key dependencies, build from logged pipelines, and scan images, generate SBOMs, and sign/attest when appropriate. BuildKit/Buildx supports provenance and SBOM generation depending on configuration; `docker commit` does not produce comparable evidence to a well-controlled build pipeline.

**Runtime differs from image.** Publishing ports with `-p`, attaching networks, volumes, memory/CPU limits, secrets, or user namespaces are runtime/deployment decisions. They do not automatically turn into a complete, re-runnable deployment config simply because an image was committed; store Docker Compose/manifests and related configs alongside the deployment workflow.

## 9. Common Errors and How to Check

| Symptom | Common Cause | Direction to Check |
| --- | --- | --- |
| `docker build` reports file not found for `COPY` | File is outside build context or excluded by `.dockerignore` | Check trailing build directory, Dockerfile path, source files, and ignore rules |
| `docker build` re-runs many steps despite small edits | Suboptimal `COPY`/`RUN` order or changed cache inputs | Put rarely changing steps first, separate lockfile from source, check BuildKit logs |
| Image runs but does not print expected output | Mismatched `CMD`/`ENTRYPOINT` | Inspect `.Config.Cmd` and `.Config.Entrypoint` with `docker image inspect` |
| `docker commit` succeeds yet volume file is missing | File was created in a mount/volume, not the writable layer | Inspect `Mounts` with `docker inspect`; distinguish volumes from image filesystem |
| Committed image is huge | Caches, temp files, redundant data accumulated in writable layer | Check `docker diff`, `docker image history`; move workflow to Dockerfile/multi-stage |
| Committed image lacks config metadata | Missing `CMD` or appropriate `--change` | Inspect image, reconfigure metadata via Dockerfile or supported `--change` |
| `--change 'RUN ...'` fails | `RUN` is unsupported by `docker commit --change` | Make the change in a Dockerfile and rebuild |
| Deleted secret file before commit yet still worried about leaks | Data may linger in layers or other backups/logs | Build a clean image from Dockerfile, rotate exposed secrets, audit sources |
| Using `latest` tag yields different images across machines | Tag can move over time or registries differ | Use version tags and digests when exact artifact pinning is needed |

### What to Record When Investigating

```bash
docker image inspect --format '{{.Id}}' image-lab:commit
docker image history --no-trunc image-lab:commit
docker inspect --format '{{json .Mounts}}' image-lab-work
docker diff image-lab-work
```

These commands only **read state** of images/containers in an environment you are authorized to access. For sensitive data, never paste full `inspect` outputs or environment variables into public issues because metadata can leak tokens, hostnames, paths, or internal settings.

## 10. Self-Check Questions and Hands-On Exercises

1. Why can two containers created from the same image have different files at `/app/config.json`?
2. Which Dockerfile instructions typically create filesystem changes, and why does the row count of `docker history` not necessarily equal the number of data layers?
3. What does `docker commit` capture from the writable layer? Why is it insufficient to back up a named volume?
4. Why is `docker commit --change 'CMD [...]'` allowed, whereas `--change 'RUN apt-get ...'` is unsupported?
5. Why does editing a container directly and committing fail to establish a repeatable `docker build` workflow?
6. If you rebuild a Dockerfile for the same source code, yet base image tags and package managers return different dependencies, is the image guaranteed to match the previous build?
7. Why does deleting a secret in an upper layer not ensure the secret disappears from lower layers?
8. When should you use `docker cp` instead of creating a committed image just to retrieve a debug file?

**Integrated exercise:** Create `image-lab:dockerfile` from the Dockerfile in Section 3 and `image-lab:commit` from the container in Section 4. Run both, inspect `docker image history` and `docker image inspect`, and explain from which image the build recipe can be read back. Then run the volume experiment in Section 5 and document why `layer-file` is present while `volume-file` is absent.

At the end of the exercise, once certain you are working only with the newly created test objects, clean up the test containers/images:

```bash
docker rm -f image-lab-work
docker image rm image-lab:dockerfile image-lab:commit image-lab:volume-check
```

If an image is still used by another container, Docker may refuse removal; verify dependencies before deciding how to proceed. Do not use system-wide prune commands for this exercise.

## References

- [Docker Docs — Dockerfile overview](https://docs.docker.com/build/concepts/dockerfile/): Dockerfiles, images, and the build workflow.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): semantics of `FROM`, `RUN`, `COPY`, `CMD`, and metadata.
- [Docker Docs — docker image build](https://docs.docker.com/reference/cli/docker/image/build/): build syntax, build context, and builder.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): source scope and `.dockerignore` rules.
- [Docker Docs — Build cache](https://docs.docker.com/build/cache/): caching mechanics and optimization methods.
- [Docker Docs — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/): what is saved/excluded, default pause, `--change`.
- [Docker Docs — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): viewing container filesystem changes.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): limiting artifacts in the final image.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): safer secret provisioning for build steps.
