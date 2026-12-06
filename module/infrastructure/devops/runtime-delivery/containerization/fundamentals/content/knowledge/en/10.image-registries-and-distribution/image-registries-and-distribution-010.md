# Transferring Images via Archives When a Registry Is Unreachable

In the **Controlled Image Registries and Distribution** chapter, registries are the standard way to store and distribute container images. However, some environments cannot access a registry due to air-gapped networks, security policies, intermittent connectivity, or deployment systems inside isolated network zones. In those situations, you can package an image into an archive, transfer the file through an authorized channel, and load the archive into the image store on the target host.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on saving images as archives, offline handoff, loading images in the target environment, and verifying integrity prior to deployment.

After this lesson, learners can:

- Explain when to transfer images via archives instead of pushing/pulling via a registry.
- Use **docker image save** to package an image and its required layers.
- Use **docker image load** to import an archive into the Docker image store.
- Compress, transfer, and verify archive checksums.
- Distinguish an image archive from a container filesystem export.
- Recognize constraints involving CPU architecture, tags, digests, metadata, and volume data.
- Protect archives and verify image provenance during handoff workflows.

## 1. When Should You Transfer Images via Archives?

Normally, a build machine pushes an image to a registry and a deployment machine pulls it down:

~~~text
Build host -> Registry -> Deployment host
~~~

This workflow is convenient when both sides can connect to a registry with proper authentication. Archives are useful when:

- Production environments have no Internet access.
- Data centers or OT/edge networks are isolated.
- Target hosts only accept files over controlled transfer media.
- Registry connectivity is unstable or blocked by firewalls.
- An approved image version must be carried into an air-gapped network zone.
- Image snapshots must be preserved for future deployment or recovery.

The archive workflow looks like:

~~~text
Host with image -> Archive -> File transfer channel -> Target host -> Image store
~~~

Archives substitute for the registry pull/push step in that specific handoff. They do not fully replace a registry as a system for version governance, access control, retention, replication, and auditing. As image counts or release frequency grow, consider an internal registry or controlled artifact distribution system.

## 2. What Does an Image Archive Contain?

A container image consists of image configuration and filesystem layers. When saving an image into an archive, Docker packages the components required to restore the image, including:

- Manifests describing the image and referenced layers.
- Image configuration such as entrypoint, command, environment, user, and working directory.
- Filesystem layers.
- Tag information stored inside the archive.

**docker image save** saves the image along with all required parent layers. Thus, the target machine does not need to download those layers from a registry when loading the archive.

An image archive is not a full snapshot of a running container's state. It does not automatically include:

- The writable layer created from changes after container creation.
- Volume or bind mount contents.
- Network settings, port mappings, or container runtime configuration.
- Processes, memory, sockets, and live execution state.
- Secrets injected separately at deployment time.
- Logs produced by the container if those logs are not inside the image.

If an application stores data in a named volume, back up that volume through its own procedure. You cannot use **docker image save** to back up business data inside volumes.

## 3. Saving Images with `docker image save`

Suppose the build machine already has the image:

~~~bash
docker image ls
~~~

Apply an explicit tag before saving:

~~~bash
docker image tag myapp:build-42 registry.internal.example/team/myapp:1.4.2
~~~

This tag ensures the target machine receives an image name consistent with deployment configs. If no registry reference is needed, use an internal tag such as **myapp:1.4.2**.

Save one image to an archive:

~~~bash
docker image save --output myapp-1.4.2.tar registry.internal.example/team/myapp:1.4.2
~~~

Or use the shorthand form:

~~~bash
docker save -o myapp-1.4.2.tar myapp:1.4.2
~~~

Both commands produce an image archive in Docker archive format for use with **docker image load**. The archive is a tar file containing the image and its required layers, not a flattened root filesystem.

You can save multiple images in a single archive:

~~~bash
docker image save -o release-bundle.tar \
  myapp:1.4.2 \
  worker:2.7.0 \
  redis:7.4
~~~

Bundling multiple images reduces the number of file transfers when the target host needs a set of images for the same release. However, large archives are harder to resend incrementally when only one image changes. Choose packaging granularity matching release scale.

Inspect the generated archive:

~~~bash
ls -lh myapp-1.4.2.tar
sha256sum myapp-1.4.2.tar
~~~

The first command checks file size; the second generates a SHA-256 checksum for comparison after transfer. Checksums must be transmitted over a trusted channel or signed to establish provenance.

## 4. Compressing Archives to Reduce Transfer Size

Tar archives can be large. You can compress with gzip:

~~~bash
docker image save myapp:1.4.2 | gzip -c > myapp-1.4.2.tar.gz
~~~

This streams stdout from **docker image save** into gzip and writes the compressed file, avoiding an uncompressed intermediate tar file.

Verify size and integrity:

~~~bash
ls -lh myapp-1.4.2.tar.gz
gzip -t myapp-1.4.2.tar.gz
sha256sum myapp-1.4.2.tar.gz
~~~

**gzip -t** validates the compressed stream structure. It does not verify whether the image came from a valid publisher.

When the target machine receives a gzipped archive, you can decompress to a stream and load directly:

~~~bash
gzip -dc myapp-1.4.2.tar.gz | docker image load
~~~

Or extract to a tar file first:

~~~bash
gzip -dc myapp-1.4.2.tar.gz > myapp-1.4.2.tar
docker image load --input myapp-1.4.2.tar
~~~

Extracting an intermediate file requires extra disk space. Streaming via pipe works well when the target machine handles streaming cleanly and does not need to keep the uncompressed tar file.

## 5. Transferring Archives to the Target Host

Archives can be transferred via media or file-transfer protocols permitted by the organization:

- Controlled and scanned removable storage media per policy.
- SFTP or SCP over an authenticated SSH channel.
- Bastion or staging host inside an approved network zone.
- Internal artifact repository supporting large files.
- Unidirectional file-transfer workflows into isolated networks.

Example using SCP:

~~~bash
scp myapp-1.4.2.tar.gz deploy@node-offline:/srv/image-import/
~~~

This example uses SSH to the target host; it requires no registry. In completely disconnected environments, use approved offline transfer media.

When transferring files, ensure:

1. The receiving machine has enough disk space for both the archive and the loaded image.
2. Files are placed in a directory accessible only to authorized deployers.
3. The transfer channel protects integrity and confidentiality when needed.
4. Checksums are verified upon receipt.
5. Release details, tags, digests, or version identifiers accompany the archive.

Never rely solely on a filename like **myapp-latest.tar.gz** to identify a version. Filenames can be renamed or collide; always cross-check metadata and checksums.

## 6. Loading Archives with `docker image load`

On the target machine, load the tar archive:

~~~bash
docker image load --input myapp-1.4.2.tar
~~~

Or via stdin:

~~~bash
cat myapp-1.4.2.tar | docker image load
~~~

For gzipped archives, a clean compatible approach is decompressing via pipe:

~~~bash
gzip -dc myapp-1.4.2.tar.gz | docker image load
~~~

Docker reads the archive and restores the image along with its stored tags into the local image store. The **load** command does not start containers and creates neither volumes nor networks.

Inspect the loaded image:

~~~bash
docker image ls
docker image inspect myapp:1.4.2
~~~

View ID, operating system, and architecture:

~~~bash
docker image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  myapp:1.4.2
~~~

If the archive holds multiple images, inspect every required tag. If an expected tag is missing, review which references were passed to `save` and which tags are present in the archive.

## 7. Verifying Integrity and Correct Image After Transfer

Verification involves multiple layers. Do not treat a single check as sufficient for every goal.

### Checking the Archive File Checksum

On the source machine:

~~~bash
sha256sum myapp-1.4.2.tar.gz
~~~

On the target machine:

~~~bash
sha256sum myapp-1.4.2.tar.gz
~~~

Both values must match. You can generate a checksum file:

~~~bash
sha256sum myapp-1.4.2.tar.gz > myapp-1.4.2.tar.gz.sha256
~~~

After transferring both the archive and checksum file via a trusted channel:

~~~bash
sha256sum -c myapp-1.4.2.tar.gz.sha256
~~~

A checksum confirms the received file matches the file used to compute that checksum. If an attacker could swap both the archive and checksum, the checksum does not prove publisher authenticity. When provenance verification is required, use digital signatures or a trusted metadata distribution channel.

### Comparing Image IDs

Capture the image ID on both source and target hosts:

~~~bash
docker image inspect --format '{{.Id}}' myapp:1.4.2
~~~

When the exact same image is saved and loaded unaltered, the image ID normally stays identical because IDs derive from image configuration. Comparing image IDs catches loading the wrong image or tags pointing to different content.

An image ID is the digest of the image configuration, not synonymous with a registry manifest digest. Never treat these two values as the same type of digest.

### Checking Platform and Running a Smoke Test

~~~bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' \
  myapp:1.4.2

docker run --rm --pull=never myapp:1.4.2 --version
~~~

The first command inspects the recorded OS and architecture. The second instructs Docker not to pull from a registry on versions supporting this flag, running the image command with an extra argument. Adjust the command to fit the actual application.

A successful image load does not guarantee the application will run on the target host. Verify CPU architecture, runtime, configuration, secrets, volumes, networking, and external dependencies before deploying.

## 8. Distinguishing `docker image save/load` from `docker export/import`

These two pairs of commands serve different purposes:

| Command | Input/output | Primary contents |
|---|---|---|
| **docker image save** | Image -> archive | Packages image, config, manifest, layers, and tags |
| **docker image load** | Archive -> image store | Restores image from an archive |
| **docker container export** | Container -> tar filesystem | Exports a container's filesystem as a flat file tree |
| **docker image import** | Tar filesystem -> new image | Creates a new image from a filesystem archive |

Example of **docker container export**:

~~~bash
docker container export --output container-rootfs.tar my-running-container
~~~

This exports the container's filesystem without preserving layer history, image configuration, tags, or build metadata like an image archive does. It also excludes contents of volumes mounted into the container.

Creating an image from a filesystem export:

~~~bash
docker image import container-rootfs.tar imported-app:1.0
~~~

The imported image is a fresh image built from a filesystem. Metadata such as `ENTRYPOINT`, `CMD`, `USER`, `ENV`, and build history are not automatically restored as with save/load; reconfigure them if needed.

If the goal is transferring a built image to deploy on another machine, use **save/load**. Only use **export/import** when intentionally exporting a container filesystem and accepting a new image with altered metadata.

## 9. Image Archives Are Not Container and Volume Backups

An image is an immutable template used to create containers. A container may have its own writable layer and mount external data sources. These components have separate lifecycles.

Example:

~~~text
Image myapp:1.4.2
  ├── image filesystem and metadata
  └── used to create containers

Container app-01
  ├── container-specific writable layer
  ├── volume app-data
  ├── bind mount /etc/myapp
  └── network and runtime configuration
~~~

The `save` command only packages the image. If migrating an entire stateful application, plan separately:

- Save the image with save/load.
- Back up volumes using tools suited to the data type.
- Export deployment configs, networks, port mappings, and non-sensitive environment variables.
- Re-provision secrets through a secret manager or secure channel on the target host.
- Ensure data consistency before backing up, especially for active databases.

Never treat an image archive as a complete backup of a running system.

## 10. Attention to CPU Architecture and Multi-Platform Images

Container images contain platform metadata such as OS and architecture. Common examples:

- **linux/amd64** for x86-64 systems.
- **linux/arm64** for 64-bit ARM systems.

An image running on an amd64 build host may not run on an arm64 target host. Before saving an archive, confirm the target platform and verify the corresponding image was built or pulled.

Check the local image:

~~~bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' \
  myapp:1.4.2
~~~

For multi-platform images, a registry tag can point to a manifest list or OCI index holding multiple platforms. Whether save/load preserves and how the image store represents multiple platforms depends on Docker Engine version, image store implementation, and build tooling. Never assume a single `save` command in every environment automatically carries all architecture variants.

When transferring multiple platforms offline:

1. Identify all target platforms.
2. Use a builder or image tool capable of exporting multi-platform archives, such as OCI archives.
3. Verify the archive actually contains the required manifests/platforms.
4. Confirm tools on the target machine support that format and multi-platform index.
5. Test loading and running each platform in its matching environment.

Buildx can export images in OCI format:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --output type=oci,dest=myapp-multi.oci.tar \
  .
~~~

This produces an OCI image archive, distinct from a Docker archive created by **docker image save**. Do not assume every **docker load** tool or older image store handles both identically; pick compatible import tooling and test before adopting in a release workflow.

## 11. Docker Archive Format vs. OCI Archive Format

These two formats are related yet should not be treated as identical:

- **Docker image archive:** typically created with **docker image save** and loaded with **docker image load**.
- **OCI image layout/archive:** follows the Open Container Initiative specification, containing layout metadata, index, manifest, config, and blobs.

Some tools convert between formats. For example, Skopeo supports copying images among registries, Docker archives, and OCI archives when installed with the required transports:

~~~bash
skopeo copy docker://registry.example.com/team/myapp:1.4.2 \
  oci-archive:myapp-1.4.2.oci.tar:myapp:1.4.2
~~~

On the target machine, Skopeo can load an image from an OCI archive into the Docker daemon using supported transport syntax:

~~~bash
skopeo copy oci-archive:myapp-1.4.2.oci.tar:myapp:1.4.2 \
  docker-daemon:myapp:1.4.2
~~~

Available transports and multi-platform index preservation depend on tool version. Read the help documentation for your installed version and test in a compatible environment. When simply moving one local image between two Docker Engines, save/load is typically the simplest path.

## 12. Securing Archives During Handoff

An archive can contain the entire image filesystem, including config files, binaries, packages, and any data accidentally added to a layer. If a build wrote a token or private key into one layer and deleted it in a later layer, the archive can still contain that sensitive data.

Before distributing:

- Review the Dockerfile and layer history to catch credentials baked into images.
- Scan images per organizational security procedures.
- Exclude secret files from the build context when unnecessary.
- Restrict read permissions on archives across source hosts, staging storage, and target hosts.
- Use authenticated, encrypted transfer channels when archives contain internal assets.
- Verify checksums and signatures or provenance when required by policy.
- Set retention periods and clean up archives once no longer needed.

A SHA-256 checksum only detects changes relative to a trusted checksum. It does not prove who built the image or whether the image is safe. Proving provenance requires release metadata, artifact signatures, or proper attestations.

A Docker archive also does not automatically carry every signature, SBOM, provenance record, or OCI referrer attached to an image in a registry. If your organization relies on such evidence for release approval, export and transfer them separately per workflow and verify them in the target environment.

## 13. Controlled Offline Image Transfer Workflow

A workflow can be standardized into these steps:

1. **Select image:** confirm approved repository, tag, digest, or image ID.
2. **Verify origin:** confirm the image was built and scanned per organizational workflow.
3. **Prepare tags:** apply a stable release tag, avoiding ambiguous names like `latest`.
4. **Save archive:** run `docker image save` or an appropriate OCI export tool.
5. **Compress and checksum:** compress if needed and compute SHA-256 on the exact file being transferred.
6. **Package metadata:** include release identifier, platform, checksum, and signatures/provenance if available.
7. **Transfer:** use approved transfer media or channels.
8. **Verify on target:** validate checksums before loading.
9. **Load image:** run `docker image load` or format-compatible import tool.
10. **Inspect image:** confirm tag, image ID, OS/architecture, and configuration.
11. **Check deployment readiness:** ensure secrets, volumes, networks, and runtime configs are supplied separately.
12. **Record handoff:** log operator, timestamp, checksum, and loaded version.

This workflow separates file integrity, publisher authenticity, and application readiness—three goals requiring distinct checks.

## 14. Hands-On: Transferring an Image via Archive

Suppose **build-node** holds **catalog-api:2.3.1** and **deploy-node** cannot access a registry. Both machines can exchange files via an approved medium.

### Step 1: Inspect the Image on the Source Host

~~~bash
docker image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  catalog-api:2.3.1
~~~

Record the image ID and platform for comparison on the target host.

### Step 2: Save and Compress the Image

~~~bash
docker image save catalog-api:2.3.1 | gzip -c > catalog-api-2.3.1.tar.gz
sha256sum catalog-api-2.3.1.tar.gz > catalog-api-2.3.1.tar.gz.sha256
gzip -t catalog-api-2.3.1.tar.gz
~~~

### Step 3: Transfer Files

Transfer both the archive and checksum file to the staging directory on **deploy-node** over an authorized channel. If using offline media, protect devices and files per internal data policies.

### Step 4: Verify and Load on the Target Host

~~~bash
sha256sum -c catalog-api-2.3.1.tar.gz.sha256
gzip -dc catalog-api-2.3.1.tar.gz | docker image load
~~~

Never load an archive if checksum verification fails. Request re-transmission from a trusted source and investigate the discrepancy.

### Step 5: Cross-Check the Image

~~~bash
docker image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  catalog-api:2.3.1
docker image ls catalog-api
~~~

Compare image ID and platform against the values recorded on the source host. If the tag is missing or the ID differs, halt deployment and inspect the archive and publishing source.

### Step 6: Run a Non-Pull Smoke Test

~~~bash
docker run --rm --pull=never catalog-api:2.3.1 --version
~~~

Adjust flags for the specific application. If the application requires external configuration or dependencies, supply them via an approved deployment mechanism. This smoke test only checks that the chosen command runs in that environment and does not replace integration testing.

## 15. Common Misconceptions

**"docker image save backs up a running container."** `save` packages the image. Writable layers, volumes, networks, and process state are not backed up with it.

**"docker image load starts the application."** `load` only imports the image into the image store. You still create containers via `docker run` or an orchestrator.

**"docker export is equivalent to docker save."** `export` writes a flattened container filesystem archive; `save` preserves image structure, layers, and metadata needed to reload the image.

**"Renaming an archive file renames the image tag."** The archive filename does not determine the tag. Tags live in the image archive's metadata and can be inspected after loading.

**"A matching checksum proves the image came from a trusted publisher."** A checksum only confirms the file matches the received checksum. Proving origin requires obtaining the checksum via a trusted channel or verifying digital signatures/provenance.

**"One archive always runs on every architecture."** Images specify concrete OS and architecture metadata. Verify image platform against target hosts and check how multi-platform archives are packaged.

**"An image archive contains runtime secrets and volume data."** An archive may hold files baked into layers, including leaked secrets. Runtime volumes and secrets are managed separately; `save` does not back up volumes.

**"OCI archives and Docker archives are always interchangeable."** These two formats differ structurally. Use compatible import/export tools and verify results.

## 16. Check Your Understanding

Explain or work through the following scenarios:

1. A build host and production host share no registry access. Describe the steps to save an image, compress it, transfer it, verify checksums, and load it.
2. Why must a checksum file travel via a trusted channel? What happens if both the archive and checksum are replaced?
3. A container uses a volume holding business data. Why is `docker image save` insufficient to migrate the entire application to another host?
4. When should you use `docker export/import` instead of `docker save/load`? Which metadata can be lost on export/import?
5. An image saved on an amd64 host must run on an arm64 host. What must be verified or prepared prior to transfer?
6. Why is an image ID not the same type of digest as a registry manifest digest?
7. An approved image has an SBOM and signature in the registry. Why should you not assume `docker save` automatically carries all related attestations?
8. An archive passes checksum verification yet contains a private key in an earlier layer. Can the image be considered safe? How must the credential be handled?

## 17. Key Takeaways

- Use **docker image save** to package an image and required layers; use **docker image load** to import archives into the image store.
- Archives support moving images across private networks, offline media, or registry-isolated environments.
- Compress archives with gzip, compute SHA-256, and verify checksums before loading.
- Checksums verify file integrity against a trusted value; signatures or provenance verify publisher authenticity.
- **save/load** preserves images and metadata suited for distribution; **export/import** operates on container filesystems and creates new images.
- Image archives exclude container writable layers, volumes, networks, and runtime state.
- Always check tags, image ID, OS/architecture, and deployment requirements on the target host.
- Safeguard archives as internal artifacts because layers can still hold sensitive data once written into the image.
