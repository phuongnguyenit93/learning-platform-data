# Minimizing Unnecessary Tools, Packages, and Accounts in Runtime Images

In the **Image Security and Software Supply Chain Fundamentals** chapter, a lean runtime image with minimal unnecessary components reduces the attack surface, simplifies patching, and clarifies what is actually permitted inside the application's execution environment. The goal is not merely shrinking image size, but retaining the exact runtime, libraries, system files, and user identities required for the application to operate.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, images are the packaging unit for an application and its dependencies so containers run consistently. An image containing compilers, package managers, shells, debugging tools, unused accounts, or build-only packages carries files and capabilities the runtime process does not need. Every extra component adds another item to patch, configure, and govern. Therefore, separate build and runtime environments, inventory actual dependencies, and verify the application still functions after removing extraneous components.

## 1. Why Minimize Runtime Images?

A runtime image typically needs only:

- The application binary or artifact.
- Required runtime such as JRE, Node.js, Python, or corresponding system libraries.
- Native libraries that the application actually links against.
- CA certificates, timezone data, or locales if needed by the application.
- Default configuration files free of secrets.
- Required runtime directories.
- A user/group identity to run the process.
- Minimal utilities if operational functionality genuinely depends on them.

Components usually unnecessary at runtime:

- Compilers, build tools, and source code.
- Package managers used only to install dependencies.
- Header files and development libraries.
- `git`, `curl`, `wget`, `netcat`, debuggers, or text editors.
- Interactive shells if the application does not need to run scripts.
- Package manager caches and build caches.
- User accounts intended for building or interactive login.
- Daemons, services, and cron jobs outside the application architecture.

### 1.1. Reducing the Attack Surface

An extra package can bring executables, libraries, default configs, and its own dependencies. If a package has a vulnerability, the image gains another item to evaluate and patch. A shell or file-transfer utility can also provide post-exploitation tools if a container is compromised.

Reducing packages and tools helps:

- Leave fewer components to monitor for CVEs.
- Reduce the number of binaries available for abuse.
- Limit interactive execution and lateral movement inside a compromised container.
- Simplify SBOM generation and dependency provenance tracking.
- Reduce download size, storage footprint, and deployment time.
- Reduce the number of configuration files and accounts requiring oversight.

A small image is not automatically secure. A tiny image with outdated binaries, weak configuration, or a vulnerable application still carries risk. Minimization must go hand-in-hand with patching, dependency checks, least privilege, and secure runtime configuration.

### 1.2. Distinguishing Build-Time vs. Runtime Components

Compilers, test runners, and package managers are normally needed when producing artifacts. Runtime needs only the final artifact and the dependencies required to execute it.

Java application example:

| Component | Build Stage | Runtime Stage |
|---|---|---|
| Maven or Gradle | Needed to build | Usually not needed |
| JDK and compiler | Needed to compile | Usually only JRE needed |
| Source code | Needed | Usually not needed |
| Packaged JAR | Output | Needed |
| CA certificates | Depends on build | Needed if making HTTPS calls or TLS validation |
| Debugger and editor | May be helpful | Usually not needed |

Similarly, a Node.js application may need `devDependencies` to build a frontend or transpile TypeScript, while runtime needs only production dependencies and compiled artifacts.

## 2. Separating Build and Runtime Stages with Multi-Stage Builds

Multi-stage builds allow using a tool-rich image to build, then copying only the necessary artifacts into a separate runtime image.

Java with Maven example:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /src
COPY pom.xml .
COPY src ./src

RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre-jammy AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 app \
    && useradd --system \
       --uid 10001 \
       --gid app \
       --home-dir /nonexistent \
       --no-create-home \
       --shell /usr/sbin/nologin \
       app \
    && install -d -o 10001 -g 10001 /app /var/lib/app

WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/app.jar /app/app.jar

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The build stage holds Maven, JDK, source, and build tools. The runtime stage receives only the JRE, CA certificates, application account, data directory, and final JAR.

Key points to watch:

- Each `FROM` instruction starts a new stage; the build stage's `USER` setting does not automatically carry over to the runtime stage.
- Copy only runnable artifacts, not the entire build workspace.
- Do not copy Maven caches, source code, test reports, or build credentials into runtime unless required.
- Create users and prepare permissions inside the runtime stage.
- Use `COPY --chown` so artifacts have proper ownership.
- Pick a runtime base image compatible with the artifact and native libraries.

### 2.1. Do Not Reuse a Single Stage Just to Shorten the Dockerfile

If build and runtime share one stage, every package installed in that stage often persists in the final image. Deleting files in a later layer does not remove data from earlier layers; the data can remain in layer history and bloat the image.

Multi-stage builds solve this by selectively transferring chosen files from the build stage to the runtime stage. This is usually cleaner than installing a compiler and attempting to uninstall it in the same image.

### 2.2. Choosing Artifacts to Copy

Runtime artifacts can consist of more than a single binary:

- JAR or executable file.
- Shared libraries needed at runtime.
- Default configuration files.
- Static assets or templates.
- Certificates or trust stores if not provided by the base image.
- Timezone databases or locale data if required by the application.
- Migration files or startup scripts invoked at runtime.

Do not blindly copy the entire build directory. Identify which files the process actually uses and keep only that exact set.

## 3. Selecting an Appropriate Base Image

The base image affects package count, `libc`, system libraries, default user, package manager, and debuggability.

Common categories:

| Base Image Category | Characteristics | When Suitable |
|---|---|---|
| Full distribution image | Many packages and utilities, easy to operate | Building, debugging, or apps needing many OS components |
| Slim/minimal distribution | Strips many non-essential packages while keeping familiar distro environment | Runtimes needing compatibility and package updates |
| Alpine | Small, uses `musl` libc and `apk` package manager | Apps compatible with `musl` or thoroughly tested on it |
| Distroless | Contains only required runtime and dependencies, usually no shell/package manager | Self-contained apps where debugging uses external tools |
| Scratch | Initially empty filesystem image | Static binaries or workloads supplying all necessary runtime files |

### 3.1. Slim Does Not Mean Tool-Free

A `slim` tag usually trims packages compared to a full image, yet it may still contain a shell, package manager, and system utilities. Inspect the actual image contents instead of relying on the tag name.

Slim images are useful when you want to preserve distro compatibility while trimming recommended packages, documentation, locales, or unused tools.

### 3.2. Considerations for Alpine and musl libc

Alpine is generally small, but it uses `musl` libc instead of `glibc` used by many other distros. Native binaries built for `glibc` may not run directly on Alpine or may need compatibility layers.

Verify:

- Native application dependencies.
- Python or Node.js extensions.
- Cryptographic libraries, database drivers, and image-processing libraries.
- DNS resolver and system library behavior.
- Performance and compatibility in realistic environments.

Do not select Alpine solely because the image is smaller. Build and run tests on the exact target base image intended for deployment.

### 3.3. Distroless and Scratch

Distroless images remove most standard administrative utilities, package managers, and shells. Images typically contain only the required runtime plus curated libraries and system files. This reduces tools available post-compromise, though it makes direct interactive debugging harder.

Scratch is an empty image. It fits static binaries or applications bringing all required dependencies. A dynamically linked binary cannot run in `scratch` without the corresponding dynamic loader and shared libraries.

Before using distroless or scratch, verify whether the application requires a CA bundle, timezone data, `passwd` entries, a temp directory, native libraries, or specific system files.

## 4. Eliminating Build Packages from Runtime

An effective practice is installing only runtime dependencies in the final stage. There is no need to install and uninstall compilers if compilers never enter the runtime stage.

Debian/Ubuntu runtime example:

~~~dockerfile
FROM ubuntu:24.04 AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=build /out/app /usr/local/bin/app

ENTRYPOINT ["/usr/local/bin/app"]
~~~

Depending on the application, specific runtime libraries may be needed. Check binary dependencies and test on the final image.

### 4.1. `--no-install-recommends`

On Debian/Ubuntu, `apt` can install recommended packages in addition to strict dependencies. The `--no-install-recommends` flag prevents installing recommended packages unnecessary for runtime.

Example:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       libpq5 \
    && rm -rf /var/lib/apt/lists/*
~~~

In this example, `libpq5` is the PostgreSQL client runtime library if the app genuinely needs it. Never blindly copy an example package list into another app without checking its dependencies.

### 4.2. Cleaning apt Lists in the Same Layer

If one `RUN` updates `apt-get` and installs packages, and a separate `RUN` deletes `/var/lib/apt/lists`, the index data still remains in the earlier layer. Docker images are composed of immutable layers; deleting in a later layer does not shrink prior layers.

Put updating, installing, and cleaning package indexes into the same `RUN`:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Do not delete essential system files just to save a few megabytes. Clean only regenerable caches and indexes.

### 4.3. Do Not Arbitrarily Uninstall the Distro Package Manager

Attempting to purge `apt`, `dpkg`, or core system packages from a slim image can break dependencies or complicate future patching. If the goal is a runtime without a package manager, consider an appropriate distroless base image or a purpose-built runtime image.

Having a package manager present does not automatically mean an application can use it to escalate privileges. Effective permissions depend on user, filesystem, capabilities, and runtime configuration. Nonetheless, removing unused tools helps reduce the attack surface.

## 5. Using the Package Manager Properly in Alpine

Alpine uses `apk`. The `--no-cache` option avoids storing repository index caches inside the image:

~~~dockerfile
RUN apk add --no-cache ca-certificates
~~~

If packages are needed only for building, install them in the build stage:

~~~dockerfile
FROM alpine:3.20 AS build

RUN apk add --no-cache build-base
WORKDIR /src
COPY . .
RUN make

FROM alpine:3.20 AS runtime
COPY --from=build /src/bin/app /usr/local/bin/app

ENTRYPOINT ["/usr/local/bin/app"]
~~~

In this example, `build-base` appears only in the `build` stage. The runtime stage does not inherit those packages because it starts from a fresh `FROM`.

### 5.1. Virtual Packages for Single-Stage Build Dependencies

If not using multi-stage builds, Alpine supports virtual packages to group temporary build dependencies and remove them after building. However, when uninstalling, ensure you do not delete libraries still required by the runtime binary.

Multi-stage builds generally express the build/runtime boundary more cleanly. Virtual packages suit some simple Dockerfiles, provided dependencies are verified after removal.

## 6. Identifying Truly Required Runtime Dependencies

Never delete packages solely by guessing or name. Applications may indirectly rely on shared libraries, certificates, timezones, locales, or system tools.

### 6.1. Shared Libraries

For dynamically linked Linux binaries, you can use `ldd` in a compatible build or debug environment to view required shared libraries:

~~~bash
ldd /out/app
~~~

Never run `ldd` carelessly on untrusted binaries; in certain cases, `ldd` can lead to executing the binary's loader or components. For untrusted artifacts, prefer an appropriate static ELF analysis tool.

Libraries listed in the output must exist in the runtime image. Verify matching CPU architecture and base image `libc`.

### 6.2. Java Dependencies

For Java, tools like `jdeps` can analyze modules or class dependencies at an appropriate level. However, static analysis does not always detect dynamically loaded classes, JNI, drivers, or runtime-selected providers.

A JRE may suffice for packaged applications; some workloads require a JDK for specific tools or APIs. Verify actual functionality before swapping a JDK for a JRE.

### 6.3. Node.js and Native Addons

Node.js apps may require native addons compiled against the runtime's ABI and `libc`. If an addon is built on `glibc` and run on Alpine/`musl`, the module may fail to load.

Install production dependencies using the appropriate workflow:

~~~bash
npm ci --omit=dev
~~~

If TypeScript compilation or frontend asset bundling is needed, perform it in the build stage and copy only artifacts and production dependencies to runtime. Do not strip `devDependencies` if the application actually invokes them at runtime.

### 6.4. Python Dependencies

Python runtimes may need system shared libraries for packages with native extensions. A wheel built in another environment may be incompatible with the runtime image. Use the same distro/`libc` family or a compatible wheel-building workflow, and test imports in the final image.

Do not keep compilers and header packages in runtime just because they were used to build a Python package. Build wheels in a separate stage, then install those wheels along with runtime dependencies in the final stage.

## 7. System Components You Should Not Delete Blindly

Minimization does not mean deleting every file other than the application binary. Some small files are essential for correct and secure behavior.

| Component | Why It May Be Needed |
|---|---|
| CA certificates | Verifying TLS certificates when making HTTPS calls or connecting to services |
| Timezone database | Converting times across timezones if needed by the application |
| Locale/ICU data | Language handling, collation, formatting, or Unicode behavior per runtime |
| DNS/NSS configuration | Hostname resolution and system identity lookups |
| `/etc/passwd` and `/etc/group` | Some libraries look up UID/GID or usernames |
| Dynamic loader and shared libraries | Launching dynamically linked binaries |
| `/tmp` or temp directory | Runtimes may require temporary files |
| Private CA trust store | Connecting to systems using internal CAs |
| Fonts and fontconfig | Apps rendering PDFs, images, or content requiring fonts |
| `tzdata` | Apps needing timezone data rather than only UTC |

Not every application needs all of these components. Check actual dependencies and behavior before removing them.

### 7.1. CA Certificates

If an application calls HTTPS, the TLS client usually needs a trust store to verify server certificates. An overly minimal image missing a CA bundle can cause TLS connections to fail even when DNS and networking work.

If an organization uses a private CA, add the trusted certificate through a managed process. Never disable TLS verification to work around a missing CA error.

### 7.2. Timezone and Locale

An application operating strictly in UTC might not need the full timezone database. However, apps processing regional times or displaying local times may require `tzdata`.

Similarly, removing locale/ICU data can alter sorting, date formatting, or Unicode handling. Test affected features before dropping packages.

### 7.3. User Database

An image can run under a numeric UID without a username in `/etc/passwd`. The kernel enforces that UID, yet libraries or apps calling `getpwuid`/`getpwnam` may fail to find information.

If the application needs user lookups, keep corresponding entries or create a minimal account. Do not delete `/etc/passwd` completely just to save a file.

## 8. Reducing Interactive and Debugging Tools

Tools such as shells, `curl`, `wget`, `nc`, `ping`, `ps`, `top`, `vi`, and debuggers help during incident investigation, yet do not inherently belong in runtime images.

A shell-less runtime image reduces the ability to execute arbitrary commands after a process is exploited. It also prevents operators from relying on `docker exec -it container sh` by default.

### 8.1. Do Not Install curl Solely for Health Checks Unless Needed

Some Dockerfiles install `curl` so `HEALTHCHECK` can call an HTTP endpoint. If the final image only needs `curl` for a simple check, that package becomes an extra runtime dependency.

Consider alternatives:

- Health endpoints checked externally by the orchestrator.
- A small, separately built healthcheck executable.
- An internal application check mechanism if appropriate.
- Keeping `curl` if genuinely needed and its risk/cost is accepted.

Never write a health check that merely checks if the process exists and treat it as proof the app is ready to serve. Readiness should reflect actual ability to handle workload requests.

### 8.2. Debugging with External Tools

If a runtime image lacks a shell or network utilities, you can use:

- A temporary debug container attached to the same network.
- Ephemeral containers or orchestration platform debug utilities.
- Host metrics, logs, and tracing.
- A dedicated debug image built from the same source containing extra tools.
- Inspect commands and runtime metadata from the host.

Debug containers must be granted appropriate permissions and network access, and cleaned up after investigation. There is no need to bundle debuggers into every production image just in case an incident occurs.

### 8.3. Separating Runtime and Debug Images

You can maintain two build targets:

- A lean runtime image with minimal tools running non-root.
- A debug image with shell, `curl`, or analysis tools for testing environments.

Both should use the same application artifact and core runtime version so debugging reflects production behavior. Never push a debug image to production in place of a runtime image without an evaluation.

## 9. Reducing Unnecessary Accounts and Groups

Accounts in an image may include `root`, an application user, package system accounts, and daemon accounts. A runtime image running one application process usually needs only one minimal identity for that process.

### 9.1. Creating a Dedicated System User

Debian/Ubuntu example:

~~~dockerfile
RUN groupadd --system --gid 10001 app \
    && useradd --system \
       --uid 10001 \
       --gid app \
       --home-dir /nonexistent \
       --no-create-home \
       --shell /usr/sbin/nologin \
       app
~~~

Alpine example:

~~~dockerfile
RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app
~~~

Then prepare ownership and set `USER`:

~~~dockerfile
RUN install -d -o 10001 -g 10001 /app /var/lib/app
COPY --chown=10001:10001 app.jar /app/app.jar

USER 10001:10001
~~~

Application accounts do not need login passwords and typically do not need home directories if unused. If the runtime requires `HOME`, create the directory and assign proper permissions rather than pointing to a nonexistent path.

### 9.2. Do Not Blindly Delete System Accounts

Some packages rely on dedicated users/groups to own files or run services. Deleting system accounts that packages depend on can break applications or utilities.

Do not delete the `root` entry merely to claim an image has no root. The goal is running the application process as non-root and removing unnecessary accounts in a controlled manner. Identify which package created an account, whether it is still used, and whether the underlying package can be removed.

### 9.3. Service Accounts Do Not Need Login Shells

An application user typically does not need interactive login. Use a `nologin` shell and omit home directories as supported by the distro.

However, some entrypoints or applications may assume a shell or `HOME` exists. Test startup scripts and libraries before removing account entries or shells.

### 9.4. UID/GID and Ownership

The kernel checks file permissions using numeric IDs. If a volume or bind mount is created by the host with a different UID/GID, the application user may not be able to write to it.

Verify:

- Runtime UID/GID.
- Owner/group of writable directories.
- Mode bits and ACLs.
- Required supplementary groups.
- User namespace or rootless runtime behavior.
- Docker Desktop or storage driver mechanics.

Never use `chmod 777` to let every account access files. Assign the minimal owner, group, and mode required by the workload.

## 10. Reducing Image Contents Through Layer Management

Docker images consist of immutable layers. Each `RUN`, `COPY`, or `ADD` can create a new layer. Deleting files in a later layer does not eliminate data written in an earlier layer.

Ineffective example:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update
RUN apt-get install -y curl
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
~~~

Earlier layers still retain data created before deletion. Combine installation and cache cleanup:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

An even better approach is using multi-stage builds so build packages never appear in the runtime stage at all.

### 10.1. Shrinking the Build Context

Use `.dockerignore` to exclude files that should not be sent into the build context:

~~~text
.git
node_modules
target
build
dist
coverage
*.log
.env
.env.*
secrets/
tmp/
~~~

This list is an example and must be tailored to the project. Do not exclude artifacts the Dockerfile needs to copy. In particular, never let secrets enter the build context expecting to delete them in a later layer.

### 10.2. Never Copy Caches and Development Files

Directories such as `.git`, host `node_modules`, test reports, editor settings, and build caches usually do not belong in runtime images. Copy only built files or production dependencies from the appropriate stage.

### 10.3. Layer Caching and Reproducibility

Ordering a Dockerfile so dependencies are installed from manifests before copying source code usually improves build cache reuse. However, do not retain build caches inside the runtime image for the sake of caching. Build caches belong to the build phase; runtime needs only artifacts.

## 11. Minimal Runtime Image Example for Node.js

Suppose a Node.js application builds into a `dist` directory and requires only production dependencies.

~~~dockerfile
FROM node:22-bookworm AS build

WORKDIR /src
COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build
RUN npm prune --omit=dev

FROM node:22-bookworm-slim AS runtime

ENV NODE_ENV=production
WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && install -d -o 10001 -g 10001 /app

COPY --from=build --chown=10001:10001 /src/package*.json /app/
COPY --from=build --chown=10001:10001 /src/node_modules /app/node_modules
COPY --from=build --chown=10001:10001 /src/dist /app/dist

USER 10001:10001

EXPOSE 3000
CMD ["node", "dist/server.js"]
~~~

This example assumes `npm prune --omit=dev` produces `node_modules` containing only production dependencies and native addons compatible with the runtime stage. Because build and runtime share the Debian/`glibc` family, native addon compatibility is typically easier to manage than building on `glibc` and running on Alpine/`musl`.

Verify the application does not need files outside `dist`, `package.json`, and `node_modules`. Some frameworks require templates, migrations, static assets, or other metadata; copy them explicitly.

## 12. Runtime Image Example for a Go Binary

A Go application can produce a static binary if the build and dependencies permit. When it does, the runtime image can use `scratch` or distroless.

Example:

~~~dockerfile
FROM golang:1.24 AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM scratch

COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/server /server

USER 65532:65532
ENTRYPOINT ["/server"]
~~~

This example assumes the binary does not need CGO and targets `amd64`. If CGO is enabled, compatible runtime `libc` and shared libraries are needed. If the app resolves users or requires timezone data, you may need to copy additional files or use an appropriate distroless base.

Stripping symbols with `ldflags` reduces size but makes debugging harder. Retain symbols/debug information in a separate artifact if operational workflows need them.

## 13. Do Not Omit Operational Dependencies

A small runtime image must still support the functionality the application promises to deliver.

Before dropping packages, check:

- Does the app make HTTPS or mTLS calls?
- Does it need a DNS resolver, NSS, or hosts file?
- Does it perform timezone or locale conversions?
- Does it render PDFs, images, or fonts?
- Does it invoke external executables like `ffmpeg`, ImageMagick, or `git`?
- Does it use native database drivers or extensions?
- Does it create temporary files or write to a runtime directory?
- Does it need a healthcheck executable?
- Does it need a user database for UID/GID lookups?
- Does it need an internal CA or custom trust store?

If the application calls an external program via a subprocess, that program is a runtime dependency even though it is not declared in the language's package manifest.

### 13.1. Do Not Install Utilities Just to Mask Configuration Errors

For example, TLS errors caused by a missing CA bundle must be fixed by providing the proper trust store, not by disabling certificate verification. DNS errors must be investigated in the resolver and network; installing `curl` does not fix the root cause. Permission errors must be resolved via UID/GID and ownership, not by installing `sudo`.

### 13.2. Keep Operational Tools When Clearly Required

Some images require a small executable to run migrations, send signals, check status, or manage child processes. If that is a mandatory function, keep the exact tool and document the reason in the Dockerfile or build docs.

The principle is removing components with no clear runtime purpose, not stripping every utility at all costs.

## 14. Inspecting the Runtime Image After Minimization

After changing a base image or removing packages, inspect the final image—not just the Dockerfile.

### 14.1. Inspect Image Configuration

~~~bash
docker image inspect example/app:1.0
~~~

Check the default user:

~~~bash
docker image inspect --format '{{.Config.User}}' example/app:1.0
~~~

Check entrypoint and command to see whether runtime invokes an unnecessary shell or script:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' example/app:1.0
~~~

### 14.2. Inspect Layers and Size

~~~bash
docker image ls example/app:1.0
docker history example/app:1.0
~~~

`docker history` shows layers and the commands that created them. Image size is a useful indicator, yet does not fully represent attack surface. Inspect the actual package inventory and files.

### 14.3. Inspect Package Inventory

Depending on the distro, query the package list inside the image using native tools:

~~~bash
dpkg-query -W
~~~

or:

~~~bash
apk info
~~~

If the runtime image has no package manager, generate an SBOM in the pipeline using an external image analysis tool. Never add a package manager to a production image solely for inventory purposes.

### 14.4. Check for Unnecessary Executables

Use filesystem or layer analysis tools from the build environment to find binaries such as compilers, package managers, shells, debuggers, and network utilities. Do not keep inventory tools inside the final image.

When using distroless, having no shell is expected behavior. Verify using image metadata and external analysis tools instead of trying to run `sh` in the container.

## 15. Functional Testing After Component Removal

A tiny image that fails to start is not a good outcome. Test core flows in the final image itself.

Required checks:

1. Container starts and the main process runs.
2. Effective user is non-root as designed.
3. Application reads configurations and secrets via the chosen mechanism.
4. Application writes properly to designated data/cache/temp directories.
5. TLS and DNS function properly.
6. Databases, caches, or external services are reachable.
7. Health checks and readiness work.
8. Shutdown signals and graceful termination work.
9. Required migration files, templates, or static assets are present.
10. Runtime does not depend on removed shells or tools.

Do not just run a `--version` command and declare the image functional. Run integration or smoke tests with dependencies and settings close to deployment conditions.

### 15.1. Testing the Final Image

Example:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
  --user 10001:10001 \
  example/app:1.0
~~~

If the app needs additional writable mounts, declare the exact paths. Tests should reflect real runtime configurations, including UID/GID, volumes, networks, and resource limits.

### 15.2. Use Debug Images When Needed

If the runtime image has no shell, use a debug image of the same application version or an external debug container to inspect networking and filesystems. Do not replace a production image with a tool-heavy image purely for convenience without evaluating the risk.

## 16. Managing Updates and Package Vulnerabilities

Minimizing an image lowers package count, yet remaining packages still need updates.

A sound workflow:

- Select a maintained base image with a regular security update schedule.
- Pin versions or digests for reproducible builds.
- Track base image and runtime updates.
- Rebuild images when security patches arrive.
- Generate an SBOM for released images.
- Scan OS packages and application dependencies.
- Assess exploitability, actual impact, and real execution paths of vulnerabilities.
- Sign images and verify provenance per the organization's supply chain workflow.
- Record base image version, source revision, and build metadata.

Do not pin a digest and forget updates. Pinning identifies exact build inputs; controlled rebuild workflows bring in new patches.

### 16.1. Do Not Just Count CVEs

An image with fewer CVEs is not necessarily safer in every scenario. Evaluate:

- Is the package actually loaded or used?
- Can the vulnerability be triggered through an application entry path?
- Is there an available patch or suitable mitigation?
- Is the package in the final runtime image or only in the build stage?
- Did the scanner accurately detect the distro and package version?

Do not remove needed packages solely to reduce alert counts. Prioritize patches, maintained base images, and removing unused dependencies.

### 16.2. Build Stages Also Need Protection

Multi-stage builds keep compilers and toolchains out of runtime, yet the build stage still handles source code, dependencies, and potentially credentials. Pipelines must protect build secrets, pin dependencies appropriately, control network access, and produce artifacts from trusted sources.

Never use `COPY` to bring a secret file into an image and delete it in a later layer. Use BuildKit build secrets when a build step needs credentials, and prevent credentials from appearing in outputs or unprotected caches.

## 17. Common Pitfalls When Minimizing Images

**Removing packages breaks application startup.** Shared libraries, the dynamic loader, or runtime dependencies may be missing. Analyze the binary and logs in a debug environment.

**Using scratch for dynamically linked binaries.** The binary needs a loader or shared libraries missing from `scratch`. Use a base image with an appropriate runtime or build a static binary if possible.

**Using Alpine with incompatible native addons.** Check `musl`/`glibc` and build dependencies in a compatible environment.

**Removing CA certificates.** HTTPS or mTLS fails certificate verification. Keep the necessary trust store.

**Removing tzdata or locales.** Date/time functions, formatting, or language handling changes. Verify application needs first.

**Removing `/etc/passwd`.** Some libraries fail to look up UIDs or usernames. Retain minimal account entries if needed by the app.

**Running non-root while data directories belong to root.** The application cannot write. Grant proper ownership or group permissions.

**Installing curl for health checks and forgetting why.** Consider external health probes or an appropriate tiny executable; keep `curl` if truly needed.

**Manually removing the package manager.** This can break dependencies or update paths. Choose a base image designed to be minimal.

**Deleting caches in another layer.** Data persists in the prior layer. Combine installation and cleanup in the same `RUN` or use multi-stage builds.

**Measuring only image size.** Small images can still hold outdated packages or exploitable applications. Check SBOMs, package inventories, and runtime configuration.

**Skipping final image tests.** A successful build does not prove TLS, DNS, volumes, health checks, or graceful shutdown work.

## 18. Workflow for Minimizing a Runtime Image

When hardening an existing image, proceed in order:

1. Identify processes, entrypoints, and runtime capabilities.
2. List binaries, libraries, packages, and system files the application genuinely needs.
3. Classify dependencies into build-only, test-only, and runtime.
4. Separate the build stage from the runtime stage using multi-stage builds.
5. Choose the smallest base image that remains compatible and maintained.
6. Install only mandatory runtime packages, avoiding unnecessary recommended packages.
7. Clean package indexes and caches in the same layer if using a package manager.
8. Explicitly copy artifacts and required runtime files.
9. Create a minimal user/group and grant write permissions only to necessary directories.
10. Omit compilers, package managers, shells, and debug tools if unused at runtime.
11. Keep CA certificates, timezone, locale, DNS, and system libraries when depended upon.
12. Generate an SBOM and scan the final image.
13. Run smoke tests, integration tests, and verify the effective user.
14. Test TLS, DNS, storage, health checks, signals, and shutdown.
15. Document base image, digest, package inventory, and rationale for keeping special dependencies.
16. Establish a rebuild workflow to absorb security updates.

Make changes incrementally so you can easily pinpoint which package or file caused a test failure. Once verified, update the Dockerfile and pipeline so future builds reproducibly generate the minimal image.

## 19. Lab: Comparing Build Image and Runtime Image

This lab demonstrates separating build tools from runtime. The example uses a simple Go application; you need Docker Engine and Go source code with an entrypoint at `cmd/server`.

### 19.1. Multi-Stage Dockerfile

~~~dockerfile
FROM golang:1.24 AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime

COPY --from=build /out/server /server

USER 65532:65532
ENTRYPOINT ["/server"]
~~~

The build stage contains the Go compiler and module tooling. The runtime stage has only the binary and minimal distroless static filesystem. The example assumes a static binary needing no extra CA bundle, timezone database, or external files. If the app makes HTTPS calls, choose a distroless base containing CA certificates or copy the appropriate trust store.

### 19.2. Build the Image

~~~bash
docker build -t minimal-app:1.0 .
~~~

### 19.3. Verify User and Metadata

~~~bash
docker image inspect --format '{{.Config.User}}' minimal-app:1.0
docker image inspect --format '{{json .Config.Entrypoint}}' minimal-app:1.0
docker image ls minimal-app:1.0
docker history minimal-app:1.0
~~~

The runtime image must have a non-root user and an entrypoint pointing to the binary. Do not expect a shell or package manager inside distroless.

### 19.4. Run a Smoke Test

~~~bash
docker run --rm minimal-app:1.0
~~~

If the app needs configuration or external dependencies, supply proper config and run functional tests. Use external debugging tools if inspecting networks or filesystems.

### 19.5. Generate an SBOM and Scan the Image

In the pipeline, run SBOM and scanner tools from the build or CI environment to analyze the final image. Store results bound to the published image digest. Never add a scanner inside the runtime image solely to self-scan on startup.

## 20. Minimal Runtime Image Checklist

- [ ] Build stage and runtime stage are separated where possible.
- [ ] Runtime contains only genuinely required artifacts and dependencies.
- [ ] Compilers, source code, test tools, and build caches are absent from runtime.
- [ ] Base image is maintained, compatible, and has controlled version/digest.
- [ ] `glibc`/`musl` differences evaluated if using Alpine.
- [ ] Unnecessary recommended packages are not installed.
- [ ] Package indexes and caches cleaned in the same layer if applicable.
- [ ] Package managers or system files are not removed haphazardly.
- [ ] Shells, `curl`, `wget`, debuggers, and editors kept only with clear runtime justification.
- [ ] Unnecessary users/groups removed in a controlled manner.
- [ ] Application runs under a non-root UID/GID.
- [ ] Write permissions granted only to required runtime directories.
- [ ] CA certificates, DNS, timezone, locale, and native libraries retained per app needs.
- [ ] Health checks do not introduce unnecessary tool dependencies.
- [ ] Debugging performed via separate debug images or tool containers where appropriate.
- [ ] SBOM and scan results generated for the final image.
- [ ] Images rebuilt periodically to absorb security updates.
- [ ] Startup, TLS, DNS, volumes, health, signals, and shutdown tested.
- [ ] No secrets in layers, build context, or unprotected caches.

## 21. Conclusion

Reducing unnecessary tools, packages, and accounts in runtime images limits the components a process can interact with and cuts down patching and inventory overhead. Effective approaches include separating build and runtime stages, choosing a compatible base image, copying only needed artifacts, keeping essential system libraries, and creating a dedicated user/group for the application. Debug tools, compilers, package managers, and build caches belong in separate build or debug environments when runtime does not require them.

Minimization must be grounded in actual dependencies. Stripping CA certificates, timezone data, DNS configuration, user databases, or shared libraries can break the app or weaken TLS verification. After making changes, inspect the final image, generate an SBOM, scan packages, run smoke/integration tests, and verify runtime permissions. A good runtime image is one with minimal required components, kept up to date, and capable of running full functionality with least privilege.
