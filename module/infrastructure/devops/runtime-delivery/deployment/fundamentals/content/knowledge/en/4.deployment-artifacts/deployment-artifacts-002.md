# Executables, Application Packages, Container Images, and Static Assets

Before deploying an application, the development team needs to determine precisely what will be transferred from the build environment to the target environment. Build outputs can be executables, application packages, container images, or static files. Each artifact type has different packaging methods, dependencies, startup mechanisms, and distribution requirements.

A **deployment artifact** is an output created and verified from source code and build inputs. It is stored, version-identified, and delivered to the runtime environment. The artifact must carry enough information for repeatable deployment, traceability back to the build that produced it, and integrity verification prior to use. Understanding artifact types accurately helps pipelines choose the right testing, storage, distribution, and startup steps.

## 1. Executables: Programs Compiled or Packaged to Run

An executable is an output that can be loaded by the operating system or runtime to run a program. For native applications, compilers and linkers can produce binary files such as ELF on Linux, PE on Windows, or Mach-O on macOS. For Java applications, the output is usually bytecode in a JAR file or a set of classes; the Java runtime loads the bytecode and executes it on the JVM. Other platforms also have their own formats and runtimes.

For example, a service written in Go can be compiled into a binary for Linux x86-64. That binary can run directly on a compatible Linux machine without installing a compiler. However, this does not mean it has zero dependencies: the program may require system libraries, CA certificates, configuration, access permissions, or a kernel version that meets its requirements.

For executables, the pipeline needs to account for:

- **Operating system and CPU architecture:** a Linux ARM64 binary cannot run natively on Windows x86-64. The build platform must produce the right target for the destination environment.
- **Runtime and libraries:** Java applications need a compatible JVM; native applications may depend on dynamic libraries or the OS ABI.
- **Execution permissions:** files need appropriate permissions and paths; do not grant broader write or administrative privileges than necessary.
- **Startup parameters:** command-line arguments, environment variables, and working directory can affect how the program behaves.
- **Debug information:** symbols and map files may be needed for troubleshooting, but do not necessarily need to be publicly distributed alongside production binaries.

Executables are typically well-suited for CLI tools, agents, small workers, or services installed directly onto VMs/hosts. They offer OS-level control over startup, but the installation environment must guarantee compatible runtimes and libraries.

## 2. Application Packages: Bundling the Program and Metadata into a Distribution Unit

An application package groups the files needed to install or run an application according to a convention. A package can contain binaries, libraries, assets, sample configuration files, installation scripts, metadata, and upgrade instructions. It helps the distribution system know which package is installed, which version is present, and which dependencies must be satisfied.

Common examples:

- **JAR/WAR:** JARs typically contain classes, resources, and metadata for Java applications; WARs package web applications according to the servlet container deployment model.
- **Operating system packages:** DEB and RPM contain files, metadata, dependencies, and scripts for installing/uninstalling on their respective Linux families.
- **Platform application packages:** packages for .NET, Node.js, or other runtimes can contain assemblies, restored dependencies, modules, and metadata.
- **Release bundles:** ZIP or TAR files can contain binaries, libraries, static files, and deployment scripts structured according to team conventions.

An application package is not synonymous with a container image. A package is typically installed onto an existing operating system or runtime. A container image is a filesystem image accompanied by configuration metadata so a container runtime can create an execution environment from that image. A DEB package can be installed inside a container image; a JAR can be copied into an image to run on a JVM.

When creating a package, clearly define:

- Product name, version, and supported platforms.
- List of files, installation paths, and dependencies.
- Install, upgrade, and uninstall scripts or hooks if the format supports them.
- Default configuration and how environment-specific configuration is supplied.
- Compatibility rules between package versions, data, runtimes, and related packages.
- How to verify the package after installation and how to revert to a previous version.

A package manager can resolve dependencies and record installation state, but the pipeline must still test installation, upgrade, and removal processes. A successfully installed package does not guarantee the service inside will start or serve traffic properly.

## 3. Container Images: Filesystem and Metadata for a Reproducible Runtime Environment

A container image is an immutable artifact consisting of filesystem layers and configuration metadata. The container runtime uses the image to create a container, applying the command, entrypoint, environment variables, user, and runtime settings. Images are typically stored in a container registry and referenced by repository name along with a tag or digest.

Examples:

```text
registry.example.com/commerce/orders-api:2.4.1
registry.example.com/commerce/orders-api@sha256:<digest>
```

A tag like `2.4.1` is readable and convenient in configuration. A digest identifies exact image content and does not change if a tag is reassigned. For production deployments requiring traceability, store the tested and deployed digest alongside corresponding version metadata.

A Dockerfile illustrating the image creation process:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders-api.jar app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In this example, the base image provides the Java runtime, the JAR file is copied into the image, and the container runs as a non-root user. `EXPOSE` documents the port the application expects to use; it does not automatically open network ports or create external routes. Port mapping, Services, or ingresses are configured at the deployment/runtime layer.

Key properties of a container image:

- **Layers:** filesystem layers reused and cached during builds or pulls. Modifying a layer can affect size and distribution time.
- **Base image:** determines the underlying OS, system libraries, and runtime. Base images must be updated when security patches are released.
- **Entrypoint and command:** define the main process when the container starts; must be designed to handle stop signals and exit cleanly.
- **User and permissions:** should run with the least-privileged user possible, restricting writable filesystems and device access.
- **Architecture:** the image needs manifests and variants matching node architectures, such as amd64 or arm64.
- **Registry:** where images are stored, controlling pull/push permissions, retention, replication, and accessibility from the deployment environment.

Container images help package an application along with most of its runtime dependencies, making the artifact easy to move across environments. However, the image does not contain everything the runtime environment needs. Secrets, environment-specific configuration, data volumes, network policies, CPU/memory limits, and access permissions are typically supplied when creating the container or by the orchestration platform.

## 4. Static Assets: Files Distributed for Client or Server Delivery

Static assets are files distributed without needing compilation or per-request business logic processing. Examples include HTML, CSS, bundled JavaScript, fonts, images, icons, videos, downloadable files, and public documentation.

For web applications, the frontend build process typically transforms source code into an output directory containing HTML, CSS, JavaScript, and accompanying assets. This output set can be deployed to a web server, object storage, or CDN. Browsers fetch the files by URL and execute or render them.

Example output structure:

```text
dist/
  index.html
  assets/
    app.8f31c2.js
    app.19a0d4.css
    logo.2a71b0.svg
```

Content-hashed filenames allow long-term caching because when content changes, the URL changes as well. `index.html` is usually cached for a shorter period or requires revalidation so clients receive references to the new bundles. If stale HTML references assets deleted too early, users may encounter resource loading errors after a release.

When deploying static assets, pay attention to:

- **Cache policy:** configure `Cache-Control`, ETag, or Last-Modified appropriately for hashed files and entry point files.
- **Atomic publish:** upload all new assets before updating the entry point or routes to avoid pages referencing files that do not yet exist.
- **CDN invalidation:** invalidate only necessary paths; hashed files usually do not need cache purging if new URLs are generated.
- **MIME types and compression:** servers must return correct Content-Types and can serve gzip/Brotli for suitable files.
- **Paths and base URL:** the application must be built with the appropriate public path when served from different domains or subpaths.
- **Security:** inspect public files to avoid exposing source maps, internal configuration files, credentials, or non-client data in the distribution directory.

Static assets generally do not require a continuously running application process to be served if object storage or a CDN handles distribution. However, releasing them still requires versioning, integrity verification, caching controls, and a plan to revert to a previous version.

## 5. Comparing Artifact Types

| Artifact type | Typical contents | How it is used | Primary dependencies |
|---|---|---|---|
| Executable | Binary or bytecode | Run directly or via runtime | OS, CPU architecture, runtime, libraries |
| Application package | Binary, libraries, resources, install metadata | Installed onto an existing host or runtime | Package manager, dependencies, permissions, and system layout |
| Container image | Filesystem layers and runtime metadata | Pull image then create container | Container runtime, node architecture, configuration, and external resources |
| Static assets | HTML, CSS, JS, images, fonts, and downloads | Served via web server, object storage, or CDN | URLs, MIME types, caching, domain, and distribution config |

Artifact types can be nested. A container image can contain binaries and packages; a package can contain static assets; a web app can use an image to build, yet upload the final output to a CDN. When designing a pipeline, distinguish the output artifact of each step so build-only images are not confused with the files actually being released.

## 6. Versioning, Immutability, and Traceability

Artifacts need clear identifiers. A common approach is using release versions, build numbers, or commit SHAs combined with checksums/digests. Tags are human-readable, while checksums detect content modifications.

Example metadata for a build might record:

```yaml
name: orders-api
version: 2.4.1
sourceCommit: 4d2a91c
buildId: ci-1842
artifact:
  type: container-image
  reference: registry.example.com/commerce/orders-api
  digest: sha256:<digest>
```

This metadata illustrates traceability information; actual structure depends on the artifact management system. What matters is connecting the artifact to its source commit, pipeline run, build tools, and test results.

The immutability rule means that once an artifact is published, its content is not modified in place. If changes are needed, the pipeline creates a new artifact with a new identifier. Do not rebuild an already-released version and overwrite the same tag without being able to distinguish content. Doing so could cause staging and production to run different content while displaying the same version string.

To enhance traceability, store:

- Source code commit or revision.
- Versions of tools and dependencies used for the build.
- Build ID, timestamp, and pipeline identity.
- Artifact digest/checksum and digital signature if available.
- Test results, vulnerability scans, and policy checks.
- SBOM (Software Bill of Materials) listing components/dependencies in the artifact.

At deployment time, the target environment should reference an artifact built and verified earlier. If the same binary/image must pass through staging and then production, the pipeline promotes that exact artifact instead of rebuilding from source in each environment. Environment-specific configuration is supplied at the deployment step.

## 7. Artifact Security and Quality

Because an artifact is a direct input to the runtime environment, the pipeline must control both origin and content. A validly formatted artifact can still contain vulnerable dependencies, leftover files, secrets, or programs that do not match the intended commit.

Commonly applied checks:

- **Source verification:** only build from permitted repositories, branches/tags, and commits; control permissions to edit pipelines.
- **Dependency management:** pin versions or checksums where appropriate, scan dependencies, and update vulnerable libraries.
- **Secret scanning:** prevent tokens, private keys, and credentials from leaking into binaries, packages, image layers, source maps, or static bundles.
- **Image/package scanning:** inspect OS packages, libraries, default configurations, and outdated components.
- **SBOM and provenance:** store component inventories along with evidence that the artifact was produced by a trusted pipeline.
- **Signing and verification:** sign artifacts or release metadata, then verify signatures before deployment if supported by the system.
- **Registry permissions:** separate push from pull permissions, use short-lived credentials when possible, and restrict write access to release tags.

Not every artifact requires the exact same set of checks. Native binaries require format, architecture, and system dependency checks; container images require layer, user, base image, and digest checks; static assets require public content, source map, header, and cache configuration checks. Common steps like provenance, checksums, and secret scanning remain valuable across many types.

## 8. Choosing Distribution and Deployment Methods

The artifact type partly dictates the deployment approach:

1. **Executables:** transfer files to the host or VM, verify checksum, grant required permissions, place configuration, and register with a service manager to start.
2. **Application packages:** publish to a package repository, install the exact version on the host, check dependencies, and run hooks under controlled procedures.
3. **Container images:** push image to a registry, deploy using digest or immutable tag, supply runtime configuration/secrets and resources via an orchestrator.
4. **Static assets:** upload the output bundle to object storage or a web server, verify paths, update manifest/HTML, and adjust cache/CDN settings.

After distribution, the pipeline must verify the actual artifact was received properly. For binaries or packages, compare checksums on the host; for containers, inspect the running image digest; for static assets, test-fetch critical URLs and compare content/hashes. Only then should health checks, live requests, and operational signals of the application be evaluated.

Rollback also differs by artifact type. Binaries/packages can reinstall the previous version if data and runtime remain compatible. Containers can update workloads back to the prior digest. Static assets can switch the entry point or manifest back to the prior version, though older files must be kept long enough so clients/caches holding old HTML can still load them. Do not delete old artifacts immediately after release if they are still needed for rollback or actively used by running instances.

## 9. Example: Release Pipeline for a Web Application with an API

Suppose a system consists of a frontend, `orders-api`, and a reconciliation job. The pipeline may produce the following outputs:

| Component | Artifact | Storage location | Deployment method |
|---|---|---|---|
| Frontend | Hashed HTML/CSS/JS/static images bundle | Object storage or CDN origin | Upload new version, verify assets, update entry point |
| `orders-api` | Container image with digest | Container registry | Promote tested digest, update workload, and run health check |
| `reconcile-payments` | Image or package with job execution command | Registry or package repository | Schedule execution, monitor status and outcomes |

Outputs may be produced in the same pipeline from a single commit, yet released and rolled back on separate lifecycles. For instance, a CSS change might only require updating static assets; an API change requires updating the container image; a change in reconciliation logic requires checking both the job and the data schema it reads/writes.

```mermaid
flowchart TD
    A[Source code and dependencies] --> B[CI build and test]
    B --> C[Frontend static bundle]
    B --> D[Orders API image]
    B --> E[Reconciliation job artifact]
    C --> F[Object storage / CDN]
    D --> G[Container registry]
    E --> H[Artifact registry]
    G --> I[Deploy API and health check]
    H --> J[Schedule job and verify execution]
    F --> K[Verify URLs, hashes, and cache]
```

The critical point is that each artifact must have its own version and verification evidence. A successful frontend upload does not prove the API is ready; a successful image pull does not prove the job completed accurately; a job returning exit code 0 must still be reconciled against business outcomes.

## 10. Common Misconceptions

- **Treating source code as a deployment artifact:** source is a build input; production environments typically receive generated and verified binaries, packages, images, or static outputs.
- **Assuming a container image contains the entire environment:** an image does not inherently hold secrets, persistent data, network policies, or production-specific configurations.
- **Using mutable tags as the sole identifier:** tags are convenient, but digests identify exact content.
- **Rebuilding when promoting across environments:** rebuilding can produce a different artifact; promote the exact tested artifact and supply environment configuration at deploy time.
- **Assuming static assets do not need versioning:** browser and CDN caches can retain stale files; content hashes, cache policies, and proper publish ordering are required.
- **Deleting old artifacts immediately after release:** doing so can break rollback capability or leave running instances without a source to recover from.
- **Embedding secrets in images or bundles:** images and static files can be widely distributed; secrets must be supplied at runtime through an appropriate management mechanism.

When handing off a release, explicitly document the artifact type, version, digest/checksum, build source, storage location, target environment, and verification results. This enables the team to know precisely what content is being deployed, reuse verified artifacts, and choose the right recovery path if a release fails.
