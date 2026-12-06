# Limitations of `docker commit` in Reproducible Build Workflows

In the **Container Image Structure, Layers, and Filesystems** chapter, the **`docker commit`** command lets you create a new image from the current filesystem state of a container. While convenient for quickly saving an experimental environment, it has significant drawbacks when used as a formal build workflow. The resulting image may run, yet development teams struggle to know exactly which steps produced it, which inputs it depends on, and how to recreate the exact same result in the future.

For **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, the ability to build, distribute, and run images must go hand-in-hand with controlling layers, runtime behavior, security, and the deployment lifecycle. A trustworthy image needs clear provenance, a reviewable creation process, managed inputs, and verifiable outputs. A Dockerfile alongside a source-controlled build context generally satisfies these requirements far better than snapshotting a container's state with `docker commit`.

## 1. What Does `docker commit` Do?

A container created from an image has a writable layer sitting above read-only image layers. When processes install packages, create files, or modify configuration in the container filesystem, those changes are typically written to the writable layer.

The **`docker commit`** command creates a new image from changes in the container's writable layer. The new image uses the original image as its base and adds a layer representing the modified state, along with the image configuration captured at commit time. Basic syntax:

~~~bash
docker commit CONTAINER IMAGE_NAME:TAG
~~~

For example, create an Ubuntu container, install tools, and commit:

~~~bash
docker run -it --name tools-lab ubuntu:24.04 bash
~~~

Inside the container shell:

~~~bash
apt-get update
apt-get install -y curl ca-certificates
exit
~~~

Back on the host terminal:

~~~bash
docker commit tools-lab local/tools-lab:manual
docker image ls
~~~

The **local/tools-lab:manual** image can be used to launch new containers with a filesystem containing those changes:

~~~bash
docker run --rm local/tools-lab:manual curl --version
~~~

The `commit` command normally pauses the container while creating the image to reduce the risk of concurrent filesystem changes. You can adjust this behavior via Docker flags, though disabling the pause can produce inconsistent snapshots if a process is actively writing files. Pausing a container also does not replace consistent backups for databases or stateful applications.

Crucially, `commit` captures a container's filesystem state at a single point in time. It does not record the full history of actions that led to that state.

## 2. Why Does `docker commit` Struggle to Produce Reproducible Builds?

A reproducible build workflow requires clearly defined inputs and image-creation steps. When re-running the process with the same controlled inputs, teams should be able to produce equivalent output—or, for deterministic builds, identical image contents.

`docker commit` starts from the end result of manual actions. Those actions may never be written down as code or automated procedures. Consequently, someone looking at the image cannot reliably know what steps are needed to recreate it.

### 2.1. Does Not Record Executed Commands or Author Intent

Suppose an engineer opens a shell inside a container and runs:

- Updates the package index.
- Installs a specific library version.
- Edits a configuration file.
- Creates a system user.
- Copies a binary from a personal laptop.
- Changes directory permissions.
- Deletes temporary files or logs.

Then the engineer runs `docker commit`. The image captures the final filesystem changes, yet lacks any complete declaration of command ordering, rationale, desired versions, or download sources. Another person cannot reliably reproduce it from the image name alone.

A tag like **local/tools-lab:manual** does not prove the image followed a deterministic process either. A tag is a mutable reference label; it is no substitute for provenance metadata or a build recipe.

### 2.2. Depends on Undeclared State

A running container can accumulate differences never recorded in any repository:

- Files manually downloaded from the Internet.
- Packages installed from repositories whose state changes over time.
- Config files edited interactively in an editor.
- Custom environment variables or runtime flags.
- Files created by processes during experiments.
- Libraries or tools copied from a team member's machine.

These factors mean two commits from seemingly identical containers can still yield different images. Even if the final filesystems appear similar, teams cannot easily verify which inputs were used.

### 2.3. Fails to Express the Link Between Source Code and Image

A Dockerfile expresses how an image is built from a base image, packages, source code, and configuration. It can be reviewed, version-controlled, executed in CI, and linked to an application commit.

An image produced by `docker commit` does not inherently reveal:

- Which source repository and commit created it.
- Which version of the Dockerfile or build script was used.
- Which package and dependency versions were installed.
- Which build arguments were supplied.
- Which exact base image digest was used.
- Who approved the change and what test results were observed.
- Which artifact generation or migration steps ran.

You can attach labels, commit messages, or external notes when committing, yet that metadata cannot reconstruct a complete build recipe on its own.

### 2.4. Results Depend on Time and Environment

If a package repository updates, repeating the exact same install command at two different times can install different versions. If a file at a download URL is replaced, the downloaded bytes change. Building on two different CPU architectures can yield different binaries.

`docker commit` merely snapshots whatever happens to exist inside the container. It neither controls those input sources nor tells you whether they changed.

## 3. Limitations Related to Image Layers and Filesystems

Docker images are structured as layers. Containers have dedicated writable layers; `docker commit` creates a new image based on the container's filesystem changes. This build approach carries several consequences you must understand.

### 3.1. Does Not Convey the Meaning of Individual Layers

In a Dockerfile, each instruction such as `FROM`, `RUN`, `COPY`, or `ADD` describes a discrete build step. Image history helps correlate layers with those instructions.

With `docker commit`, the new layer primarily reflects a raw snapshot of filesystem changes. It does not meaningfully explain which packages were installed, which configs were edited, where files came from, or why those changes were needed.

You can run:

~~~bash
docker history local/tools-lab:manual
~~~

to view layer history. However, a committed layer does not reconstruct every shell command executed inside the container. Image history aids inspection, not replace a Dockerfile.

### 3.2. Deleting a File Does Not Erase Data from Underlying Layers

Suppose a secret file was created in an earlier layer and later deleted in the writable layer prior to committing. The merged filesystem of the new image may hide that file, yet data inside the older layer can still exist and be extracted by inspecting layers.

The same issue occurs in Dockerfiles if a secret enters one layer and is removed in a later layer. Never let secrets enter an image at any build step. If a secret has already been packaged, treat it as potentially exposed, rotate the secret, and rebuild the image cleanly from scratch using proper workflows.

### 3.3. Excludes Data in Mounted Volumes

`docker commit` does not include contents of mounted volumes inside the image. When a container mounts a named volume or bind mount, data at the mount path resides in external storage outside the writable layer.

Example:

~~~bash
docker run -d --name db-lab -v pgdata:/var/lib/postgresql/data postgres:17
docker commit db-lab local/db-snapshot:manual
~~~

The image produced by this commit is not a backup of the database data inside volume **pgdata**. It cannot replace database backups or application-consistent storage snapshots.

This is a critical distinction when inspecting images: the filesystem seen by a container merges the image, writable layer, and mounts. `commit` captures only eligible changes in the writable layer, not all data visible inside the container.

### 3.4. The Writable Layer Is Not a Build Context

A build context is the set of files sent to the builder during `docker build`. A Dockerfile declares which files to copy or use. A writable layer holds runtime modifications for a specific container.

Committing a container cannot reconstruct the original build context. Nor does it preserve the source tree, install scripts, or documentation another builder needs to recreate the image.

## 4. Limitations in Testing, Review, and Version Management

Manually crafted images usually bypass many controls enforced on images built from source code in CI.

### 4.1. Hard to Review Changes Before Release

A Dockerfile can be reviewed in a pull request. Reviewers can inspect the base image, package install commands, configuration files, runtime user, and entrypoint. Changes can be discussed and approved before building.

With `docker commit`, reviewers usually receive only the finished image. They can inspect the filesystem, history, and metadata, yet lack a clear diff showing author intent and build steps. Evaluating security or operational impact becomes much harder.

### 4.2. Hard to Re-Run Tests in CI

CI needs an automated process that starts from a clean repository. If an image relies on a container manually configured by an engineer, CI lacks reproducible steps to recreate that state.

Common consequences:

- Inability to rebuild the image cleanly when patching vulnerabilities.
- Inability to test base image upgrades in a controlled way.
- Difficulty producing multi-architecture images.
- Difficulty comparing images across source branches.
- Difficulty proving production images came from reviewed source code.

### 4.3. Tags Can Mask Artifact Changes

A tag can be repointed to a new image after every commit. If `latest` or an internal tag is overwritten, staging and production environments may silently run different images even though deployment configs look identical.

Use traceable tags such as commit SHAs or release versions, and record the immutable digest of every deployed image. A digest identifies the exact artifact bytes pulled by the runtime; a tag is just a mutable label.

### 4.4. Hard to Reconstruct the Software Supply Chain

A production image requires sufficient provenance to investigate incidents and apply patches: base image, dependencies, toolchain versions, source revision, build pipeline, scan results, and artifact digest. `docker commit` does not generate this chain of evidence automatically.

Modern build systems can generate provenance attestations and SBOMs documenting software components and build inputs. This information must tie directly to a controlled build pipeline; it cannot be reliably inferred solely from a committed filesystem.

## 5. Security Risks When Using `docker commit`

A running container can hold sensitive files that must never enter an image. Because `commit` snapshots filesystem changes, temporary files and credentials can be packaged unintentionally.

### 5.1. Secrets and Credentials Persisted Inside Images

Common examples:

- `.env` files containing database passwords.
- Registry tokens or cloud credentials.
- SSH private keys used to fetch source code.
- Config files holding API keys.
- Shell histories or logs recording authentication details.
- Temporary files containing user data.

If these files exist in the writable layer at commit time, they can enter the image. Deleting the file inside a subsequent container does not ensure the data is gone from older images or shared layers.

The right approach is keeping secrets out of build contexts and images altogether. Use BuildKit secret mounts during build steps when temporary build-time access is needed; at runtime, use a secret manager or platform secret injection.

### 5.2. Capturing Personal or Production Data

A container used for incident debugging may contain logs, database dumps, or user uploads. Committing that container turns live operational data into an artifact that might be pushed to a registry and distributed much more broadly than intended.

Before saving or sharing an investigative image, verify what data is allowed to be packaged, who may access it, and how long it may be retained. For production data, use snapshots or backups governed by data policies; never turn running containers into ad-hoc data-copying vehicles.

### 5.3. Does Not Replace Access Controls or Runtime Configuration

`commit` can capture certain filesystem changes and image config options specified via **`--change`**, but it is not a complete runtime environment declaration. Settings such as port publishing, bind mounts, networks, resource limits, capabilities, and security options belong to container creation or runtime orchestration.

Do not assume a committed image carries the source container's full deployment configuration. Declare runtime settings explicitly in Compose files, platform manifests, or deployment tooling.

## 6. Comparing `docker commit` vs. Dockerfile and `docker build`

| Criterion | `docker commit` | Dockerfile and `docker build` |
|---|---|---|
| How created | Snapshots container filesystem changes | Executes declared build steps |
| Reproducibility | Depends on container state and manual actions | Reproducible from managed source, context, and dependencies |
| Reviewability | Hard to audit every action performed | Easy to review Dockerfile and script diffs |
| CI integration | Requires an already modified container | Easily automated from a clean repository |
| Traceability | Does not record recipe, source revision, or dependencies | Links builds to commits, pipelines, and provenance |
| Secrets | Risk of capturing sensitive files in writable layer | Excluded via context rules and handled with secret mounts |
| Mounted volumes | Excludes volume contents | Places only needed inputs into build context or artifacts |
| Runtime configuration | Supports limited image config changes via `--change` | Image config declared in Dockerfile; runtime config declared separately |
| Best suited for | Temporary snapshots, forensics, and experiments | Standard images for development, testing, and production releases |

A Dockerfile does not guarantee fully deterministic builds by itself. If a Dockerfile uses floating base image tags, installs unpinned packages, or downloads unverified URLs, two builds can still differ. A Dockerfile's value lies in making steps explicit and creating clear points to pin and control inputs.

## 7. Alternative Workflow: Turning Manual Actions into a Dockerfile

Once an experimental container is configured properly, use it as a reference to write a reviewable build recipe.

### 7.1. Record Changes Worth Keeping

Inspect changed files in the writable layer with:

~~~bash
docker diff tools-lab
~~~

Output typically uses symbols:

- **A:** added file or directory.
- **C:** changed file or directory.
- **D:** deleted file or directory.

**`docker diff`** identifies filesystem changes, though it does not record full commands, package sources, or intent. Files inside mounted volumes are not reported as writable-layer changes.

Also inspect container settings and image history:

~~~bash
docker inspect tools-lab
docker history local/tools-lab:manual
~~~

Then translate necessary changes into clear build steps. Never blindly copy the entire filesystem diff into a new image; separate application-generated files, caches, logs, secrets, temp files, and genuinely required configuration.

### 7.2. Write a Dockerfile

Instead of manually saving container state, declare the tool environment with a Dockerfile:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["bash"]
~~~

This Dockerfile specifies the base image, required packages, package index cleanup, and working directory. On every build, the builder executes these instructions consistently.

For tighter control, pin the base image by digest rather than relying only on mutable tags. Pin package versions or use package repository snapshots when high determinism is needed. For application dependencies, use lockfiles and verify artifact checksums or signatures whenever possible.

### 7.3. Build from a Managed Context

Place the Dockerfile and needed files in a repository, then build:

~~~bash
docker build -t example/tools:1.0.0 .
~~~

Inspect the resulting image:

~~~bash
docker image inspect example/tools:1.0.0
docker history example/tools:1.0.0
docker run --rm example/tools:1.0.0 bash --version
~~~

Restrict the build context with **`.dockerignore`** to avoid sending `.git`, caches, stale build outputs, secrets, and unneeded files to the builder.

### 7.4. Separate Build and Runtime Steps

An image should contain the application and its runtime dependencies. Environment-specific settings such as database URLs, credentials, resource limits, and networking should be supplied when starting containers or via the orchestration platform.

An application Dockerfile might declare a user and entrypoint like:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 build/libs/catalog-api.jar /app/app.jar

USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The application is compiled in a separate step, while the runtime image receives only the required artifact. For Java projects, a multi-stage build can compile in a JDK stage and copy only the JAR into a JRE runtime stage, keeping compilers and build tools out of production images.

## 8. Making Builds More Reproducible

Achieving repeatable, verifiable builds requires controlling more than just the Dockerfile.

### 8.1. Pin Base Images and Dependencies

Do not rely on mutable tags like **`latest`** for release images. Pair version tags with digests:

~~~dockerfile
FROM ubuntu:24.04@sha256:REPLACE_WITH_VERIFIED_DIGEST
~~~

The digest above is a placeholder; obtain the real digest from a trusted registry before use. Pinning by digest locks the exact base image content.

Lock dependencies as well. For Node.js, commit lockfiles and use lockfile-respecting install modes. For Java, manage plugin, dependency, and repository versions. For Python, pin package versions and consider hash verification for artifacts.

### 8.2. Control Download Sources and Build Arguments

A download URL does not guarantee immutable content. When fetching binaries or archives during a build, verify checksums or signatures against publisher records. Record build arguments since they alter build outputs.

Do not pass secrets via `ARG` or `ENV` if secrets are prohibited from entering image metadata or layers. Use the builder's secret mount mechanism to supply credentials strictly for the scope of the step that needs them.

### 8.3. Standardize the Build Environment

Record the Docker Engine or BuildKit version, build platform, target architecture, and input variables affecting the artifact. For multi-architecture builds, use appropriate tooling such as `buildx` and test images on each target platform.

Not every build produces identical digests if timestamps, generated files, or non-deterministic dependencies exist. When bit-for-bit reproducibility is required, address those non-deterministic sources as well—not just the Dockerfile.

### 8.4. Verify Images Before Release

A pipeline should execute steps suited to the project:

1. Check out a reviewed source revision.
2. Install dependencies from lockfiles or pinned sources.
3. Build the image in a deterministic CI environment.
4. Run unit, integration, and smoke tests.
5. Scan the image for vulnerabilities and embedded secrets.
6. Generate SBOMs and provenance where supported.
7. Tag the image with a version or source revision.
8. Push the image to the registry.
9. Capture the digest and deploy using that digest.

This creates a verifiable trail from source to image and from image to runtime environment.

## 9. When Is `docker commit` Still Useful?

`docker commit` is not a useless command. It remains helpful in narrow, controlled scenarios:

**Incident investigation.** Engineers can snapshot a container's filesystem state for isolated forensic analysis when preserving a hard-to-reproduce state. Handle sensitive data carefully and restrict access to that image.

**Quick experiments.** In lab environments, learners can install tools, tweak settings, and commit to continue an exercise. It is a convenient way to explore container behavior.

**Temporary snapshots.** Inside a controlled local workflow, committing can temporarily save filesystem state before further experiments. Label such snapshots clearly as temporary and enforce cleanup policies.

**Recovering info to author a Dockerfile.** A committed image can preserve a reference state while converting manual setup into a declarative recipe.

Even in these scenarios, record who created it, when, from which source container, why, and its retention window. Never promote a manual snapshot as a standard production image without converting it into a reviewable, repeatable build recipe.

## 10. Common Misconceptions

**Assuming `commit` saves everything visible inside the container.** Mounted volume contents are excluded from the image. Distinguish writable layers from volumes and bind mounts.

**Assuming a committed image can be rebuilt simply by committing again.** `commit` depends on an existing container in that exact state. Once that container or state is gone, the process cannot automatically recreate the image.

**Assuming `docker history` equals a Dockerfile.** History exposes layer metadata and recorded instructions to a point, yet does not restore full scripts, build contexts, sources, and build inputs.

**Assuming deleting a secret before committing suffices if the secret existed in an earlier layer.** Data may still sit in older layers. Keep secrets out of images from the start; if exposed, rotate credentials and rebuild cleanly.

**Assuming image tags are immutable identifiers.** Tags can be moved to point to different images. Use digests to identify exact artifacts.

**Assuming a Dockerfile automatically makes builds reproducible.** A Dockerfile is only one piece. Base images, package repositories, dependencies, downloads, timestamps, and architectures must also be controlled.

**Assuming a running container can be committed without consistency issues.** `commit` pauses the container by default while creating the image, yet a filesystem snapshot still does not replace transaction-aware application or database backups.

## 11. Checklist for Evaluating and Replacing `docker commit`

Before using a committed image in any workflow, check:

- [ ] Do you know the exact source container and base image?
- [ ] Have you identified changed files using `docker diff`?
- [ ] Have secrets, credentials, logs, and user data been excluded?
- [ ] Have you verified whether data to keep resides in the writable layer or mounted volumes?
- [ ] Can the changes be expressed cleanly as a Dockerfile or script?
- [ ] Are base image and dependency versions or digests controlled?
- [ ] Can the image be built from a clean repository in CI?
- [ ] Is the image tested, scanned, and digest-recorded before release?
- [ ] Is there a retention and deletion policy for temporary snapshots?

If answers regarding provenance, dependencies, and rebuildability remain unclear, treat the committed image strictly as an investigative or experimental artifact. Migrate worthwhile changes into Dockerfiles, scripts, and deployment configurations managed in source control.

## 12. Conclusion

`docker commit` creates an image from a container's filesystem changes at a moment in time. It captures the outcome without documenting the full process that produced it. Manual steps, unpinned dependencies, sensitive files, mounted volumes, and runtime configs can all make committed images hard to reproduce, hard to review, and risky to release.

Dockerfiles and automated build pipelines explicitly declare base images, dependencies, input files, and build steps. Combined with version control, lockfiles, digests, testing, scanning, and provenance, teams produce artifacts with clear origin and lifecycle governance. `docker commit` remains useful for temporary snapshots and forensics, whereas production-ready images should originate from controlled, repeatable build workflows.
