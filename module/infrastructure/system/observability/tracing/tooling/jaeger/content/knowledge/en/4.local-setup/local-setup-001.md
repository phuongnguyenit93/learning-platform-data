# Choosing a Release and Pinning the Binary or Container Image Version

When installing Jaeger for learning, testing, or deployment, you should select the right release and explicitly specify the version of the binary or container image. Running the same version ensures reproducible test results, verifies configurations against the exact intended software, and keeps upgrades or rollbacks controllable.

Jaeger v2 is distributed as a single binary or a single container image. That binary can run in roles such as all-in-one, collector, query, or ingester depending on the configuration. Therefore, choosing the right Jaeger v2 artifact is the first step; the specific role is determined when configuring and launching the program.

## Determining the Release Line to Use

Before downloading the program, check the official Jaeger Download page and GitHub Releases. These two sources show the latest version, supported operating systems and architectures, binary files, container images, and change notes.

As of **08-12-2026**, the Jaeger Download page lists **2.23.0** as the latest release. This is the example version used in the commands throughout this lesson; when practicing at another time, re-check the release page to confirm the latest stable version and its corresponding notes. Jaeger v1 reached end-of-life on **31-12-2025**, so new environments should start with the Jaeger v2 line.

Official sources:

- Download page: https://www.jaegertracing.io/download/
- Releases: https://github.com/jaegertracing/jaeger/releases
- Jaeger v2 documentation: https://www.jaegertracing.io/docs/2.23/

### Reading Version Numbers

Jaeger uses version numbers in the **MAJOR.MINOR.PATCH** format, for example **2.23.0**:

| Component | Meaning When Choosing a Version |
| --- | --- |
| **MAJOR** – 2 | Major architecture line. Jaeger v2 is built on the OpenTelemetry Collector and introduces major changes compared to v1. |
| **MINOR** – 23 | Release adding features, adjusting behavior, and potentially containing changes that require reading the release notes. |
| **PATCH** – 0 | Bug-fix release within the corresponding minor line. You should still read the release notes before updating. |

Do not just look at the highest number and update immediately. Choose a version that satisfies all of the following conditions:

1. It is an official release, not a snapshot from a development branch.
2. It supports the operating system and CPU architecture of the machine or node running Jaeger.
3. It is compatible with the Jaeger configuration, storage backend, and related components in use.
4. It has clear release notes, especially regarding breaking changes, deprecations, storage schema, and upgrade requirements.
5. It has been tested in a corresponding environment before being promoted to a shared or production environment.

For a new hands-on lab, you can start with the latest stable release to use current documentation and examples. For an operating system already in production, choose a version vetted by your organization and plan upgrades separately; do not automatically change versions just because a new tag is available.

### Distinguishing Stable, Snapshot, and Debug Builds

The Download page distinguishes official release images from development variants:

| Type | Purpose | Usage |
| --- | --- | --- |
| Release with version number, e.g. **2.23.0** | Official release | Use for learning, testing, and deployment after reviewing release notes. |
| **latest** | Tag pointing to the newest image in the registry at pull time | Convenient only for quick trials; do not use as a pinned version identifier. |
| **snapshot** | Image built from the tip of the main branch on each commit | Use to test unreleased features or reproduce bugs on a development build. |
| **debug** | Image including debugger tools such as Delve | Use when debugging is needed; do not choose as a standard production image. |
| **debug-snapshot** | Snapshot with debugger | Use only for development and investigation activities. |

The **latest** tag does not record the exact release used by a deployment. Two machines pulling the same tag at different times may receive different images. Snapshots can change continuously and lack the stability guarantees of a release. Therefore, configuration files and installation guides should specify a concrete version number.

## Choosing Between a Binary and a Container Image

Jaeger v2 provides both a standalone binary and a container image. Both run the same product but fit different environment management workflows.

| Criterion | Binary | Container image |
| --- | --- | --- |
| Distribution format | Archive by OS and CPU architecture | Image by registry and platform architecture |
| How it runs | Directly on the host or under a process manager | Docker, Podman, Docker Compose, or Kubernetes |
| Configuration | Pass YAML file via command-line flags | Mount YAML file into container and pass its path via flags |
| Dependency management | Depends on host libraries and environment as needed | Runtime and libraries packaged inside the image |
| Content pinning | Record archive version and verify checksum/signature | Record version tag and preferably image digest |
| Best suited for | Personal machine testing, OS service installation, or non-container environments | Consistent environments, CI/CD, Compose, and Kubernetes |

Choose the form that fits your environment's operational model. If your organization deploys with containers, use the official image to avoid packaging binaries inconsistently across machines. If running directly on a personal machine, select the right OS/CPU archive and verify its integrity before extracting.

## Selecting the Right Binary for Your OS and CPU Architecture

The GitHub Releases page provides archives for macOS, Linux, and Windows. File names reflect the version, operating system, and architecture, for example:

~~~text
jaeger-2.23.0-linux-amd64.tar.gz
jaeger-2.23.0-linux-arm64.tar.gz
jaeger-2.23.0-darwin-arm64.tar.gz
jaeger-2.23.0-windows-amd64.zip
~~~

The file names above illustrate how to read artifacts; choose the exact file listed in the release you download. Do not take a Linux archive to run directly on Windows or confuse an amd64 archive with arm64.

You can check the machine architecture:

~~~bash
uname -s
uname -m
~~~

Some common values:

| OS Output | Architecture Output | Typically Corresponding Artifact |
| --- | --- | --- |
| Linux | **x86_64** | **linux-amd64** |
| Linux | **aarch64** | **linux-arm64** |
| Darwin | **x86_64** | **darwin-amd64** |
| Darwin | **arm64** | **darwin-arm64** |
| Windows | **AMD64** | **windows-amd64** |

On Windows PowerShell, you can inspect the process architecture with:

~~~powershell
$env:PROCESSOR_ARCHITECTURE
~~~

If running in a virtual machine, container, or Kubernetes node, determine the architecture of the actual execution environment. A development machine may be arm64 while a deployment node is amd64. With a multi-architecture image, the container runtime can pick the matching manifest per node; with a binary, you must download the exact archive for the target platform.

## Verifying the Binary Before Use

Download the archive and the checksum file from the same release on the official GitHub Releases page. Jaeger publishes a checksum file suffixed with **.sha256sum.txt** for platform archives. Compute the SHA-256 hash of the downloaded file and compare it against the value in the checksum file.

On Linux:

~~~bash
sha256sum jaeger-2.23.0-linux-amd64.tar.gz
~~~

On macOS:

~~~bash
shasum -a 256 jaeger-2.23.0-darwin-arm64.tar.gz
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\jaeger-2.23.0-windows-amd64.zip -Algorithm SHA256
~~~

The computed value must match the corresponding checksum on the release page exactly. If they differ, do not extract or run that file; re-download the artifact and verify the download source.

Jaeger also publishes cryptographic signatures for archives. When security procedures require verifying the release origin, download the corresponding **.asc** signature file and verify it with GPG using the artifact signing public key published on the official Download page:

~~~bash
gpg --verify jaeger-2.23.0-linux-amd64.tar.gz.asc jaeger-2.23.0-linux-amd64.tar.gz
~~~

A valid signature message is meaningful only when the public key has been obtained and verified from a trusted source. Checksums detect files that were altered or corrupted during download; signatures verify that the archive was signed by the project's release key. Do not copy a checksum from an unknown site and treat it as proof of authenticity.

After extracting, run the version check command:

~~~bash
./jaeger --version
~~~

The output should show the selected version, for example **jaeger version v2.23.0**. If the binary is installed in PATH, you can invoke **jaeger --version**. This command confirms the actual program being executed; the archive name alone does not prove the file inside was not replaced.

## Selecting and Pinning the Container Image

Jaeger v2 provides an official image named **jaeger** under the Jaeger organization. The registry used in the Getting Started documentation is:

~~~text
cr.jaegertracing.io/jaegertracing/jaeger
~~~

The Download page also links to the project's images on Docker Hub and Quay.io. Whichever registry you choose, make sure to use the Jaeger v2 image and a specific version tag. For example, with version 2.23.0:

~~~bash
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker run --rm cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --version
~~~

The output must show **v2.23.0**. This is the verification step for the image before wiring it into Compose or Kubernetes manifests.

### How Version Tags and Digests Differ

A version tag is human-readable and identifies a release:

~~~text
cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

A tag expresses the intent to use version 2.23.0, but a tag in a registry is a mutable reference and can be moved if the publisher or someone with access changes it. A SHA-256 digest identifies the exact content of the image manifest. When you need to pin the exact tested image, pin by digest:

~~~text
cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
~~~

Do not fill in an example digest manually or copy a digest from another version. Retrieve the actual digest from the registry after selecting the right tag:

~~~bash
docker buildx imagetools inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

This command displays the manifest and digest of the image. Record the digest corresponding to the multi-architecture manifest if deploying across multiple node types. Then use that exact digest in your deployment configuration. Even if you only have a single platform, you should still record the digest of the actual tested image.

Version tags help with reading configurations and release notes; digests ensure deployments use the exact same content. In release records, store both along with the registry, architecture, pull timestamp, and verification results.

### Pinning the Image in Docker Compose

In the Compose file, specify the concrete tag:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
~~~

Once you have retrieved the digest and want to pin the content, replace the **image** value with the digest reference:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
~~~

Keep the version tag in deployment docs, comments, or release metadata so operators know which Jaeger release this digest corresponds to. Do not use environment variables defaulting to **latest** in shared Compose files.

### Pinning the Image in Kubernetes

In a Pod or Deployment, you can use a concrete tag:

~~~yaml
spec:
  containers:
    - name: jaeger
      image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
      ports:
        - name: query
          containerPort: 16686
        - name: otlp-grpc
          containerPort: 4317
        - name: otlp-http
          containerPort: 4318
~~~

For environments requiring exact repeatable deployments, replace the tag with the verified digest:

~~~yaml
spec:
  containers:
    - name: jaeger
      image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
~~~

If the cluster has both amd64 and arm64 nodes, verify that the image manifest includes all required platforms. A multi-architecture manifest digest allows the runtime to select the sub-image matching the node. If you use a single-architecture manifest digest, the Pod may fail to start on nodes with another architecture.

Do not set **imagePullPolicy: Always** as a substitute for version pinning. The pull policy controls when kubelet checks the registry; it does not make a tag immutable. A digest reference still identifies the same content even when a node has to re-pull the image.

## Pinning Versions in Development Workflows

Versions should be declared in a single controlled and reviewable place. If using environment variables in Compose or scripts, assign an explicit version number:

~~~bash
JAEGER_VERSION=2.23.0
docker pull cr.jaegertracing.io/jaegertracing/jaeger:$JAEGER_VERSION
~~~

Do not set the default value to **latest** in shared template files. For image digests, store a separate variable containing the verified digest and construct the image reference from that value in the deployment pipeline. Avoid letting each environment pull the newest tag at startup time.

A version record can include:

| Field | Example to Record |
| --- | --- |
| Product | Jaeger |
| Major line | v2 |
| Release version | 2.23.0 |
| Distribution form | Binary or container image |
| Platform | Linux amd64, Linux arm64, Windows amd64, etc. |
| Download source | Jaeger Download or GitHub Releases |
| Image registry | cr.jaegertracing.io, Docker Hub, or Quay.io |
| Image tag | 2.23.0 |
| Image digest | Verified manifest SHA-256 |
| Integrity verification | SHA-256 or GPG signature for binaries |
| Accompanying configuration | Commit or version of the Jaeger YAML file |
| Verification results | Version command, startup, OTLP ingest, and UI query |

Saving the configuration file alongside version information is especially important with Jaeger v2 because the binary uses OpenTelemetry Collector-style YAML configuration. A new release can change components, feature gates, or configuration options. Recording the configuration run with each version helps determine whether an error comes from a software change or a configuration change.

## Checking Compatibility Before Upgrading

Before moving from your current version to a new version, read the release notes for all intermediate releases, especially these sections:

- **Breaking changes**: changes that may cause existing configurations, APIs, or behaviors to stop working.
- **Deprecations**: options marked as deprecated and when they may be removed.
- **Storage changes**: schema changes or actions required before/after the upgrade.
- **OpenTelemetry Collector components**: receivers, processors, exporters, connectors, or extensions added, removed, or modified in behavior.
- **Security fixes**: security patches that should be prioritized for deployment.

Jaeger strives to maintain configuration compatibility across releases, but that does not mean every old configuration remains immutable. Release notes are the basis for deciding whether YAML updates, pipeline re-testing, or storage preparation steps are required.

In an architecture with separated roles, Jaeger collector and query are stateless; trace state resides in the storage backend. When a release has a breaking change between components, deployment documentation recommends upgrading from the end of the pipeline back to the front: **query first, ingester next if Kafka is used, then collector**. This ensures the component receiving data already runs the new version before the component sending data to it. If a release changes the storage schema, follow the specific instructions in the release notes before upgrading processes.

For local all-in-one using memory storage, temporary trace data is lost when the process stops. For persistent backends, you need a dedicated backup, schema compatibility, and rollback plan; reverting to an older image does not automatically reverse applied schema changes.

## Recommended Process for Selecting and Locking a Version

Follow this order when preparing a local environment:

1. Open Jaeger's Download page and GitHub Releases; identify the latest stable v2 release or the version approved by your organization.
2. Read the release notes to check breaking changes, deprecations, and storage/configuration requirements.
3. Choose the binary by OS/CPU or the official image by registry and platform.
4. For binaries, download the corresponding checksum and signature; verify them before extracting or running.
5. For images, pull the specific version tag, inspect the version inside, and retrieve the manifest digest.
6. Record the version, digest or checksum, platform, registry, and accompanying configuration in the deployment record.
7. Run a smoke test in the local environment: start Jaeger, verify the process reports the right version, send an OTLP trace, and confirm the trace appears in the Jaeger UI.
8. Only after testing passes should you update the version reference in shared configurations or deployment pipelines.

When a rollback is needed, restore the exact tag/digest or archive previously saved in your records. Do not reuse **latest** to roll back because that tag may already point to a different release.

## Common Mistakes When Choosing a Version

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using **latest** in Compose or Kubernetes | Each pull may receive a different version | Choose a concrete tag and record the digest. |
| Using Jaeger v1 images such as **jaeger-collector** or **jaeger-query** for v2 guides | Deploying the wrong product line and configuration style | Select the Jaeger v2 **jaeger** image per the Download page. |
| Selecting the wrong CPU architecture | Binary fails to run or image fails to start on the node | Check OS/architecture before downloading; inspect multi-arch image manifests. |
| Using snapshot for a stable environment | May encounter unreleased changes and hard-to-reproduce behavior | Use a versioned release build. |
| Recording only the tag without the digest | Cannot prove which exact image ran | Save the digest along with the tag and registry. |
| Skipping binary checksum/signature verification | Cannot detect corrupted archives or untrusted sources | Verify checksum and signature per official instructions. |
| Upgrading without reading release notes | Configuration or storage may be incompatible | Check breaking changes and upgrade plans before changing versions. |
| Rolling back the binary while keeping an altered storage schema | Older version may fail to read new data | Check schema requirements and prepare backup/rollback before upgrading. |

## References

- [Jaeger – Download and artifact checksums](https://www.jaegertracing.io/download/)
- [Jaeger – GitHub Releases](https://github.com/jaegertracing/jaeger/releases)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 – Deployment and upgrades](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger – Version compatibility guarantees](https://github.com/jaegertracing/jaeger#version-compatibility-guarantees)
