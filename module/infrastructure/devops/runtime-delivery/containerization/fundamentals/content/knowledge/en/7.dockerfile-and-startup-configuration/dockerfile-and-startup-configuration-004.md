# Copying Files with COPY and Choosing When to Use ADD

> **Chapter:** Writing Dockerfiles and Startup Configuration

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners practice packaging applications into images, managing layers, and configuring runtimes, filesystems, networking, storage, resources, and the deployment lifecycle. A well-crafted Dockerfile brings the right files into the image, keeps the build context lean, leverages caching, and controls file ownership and permissions.

The two instructions commonly used to bring data into an image are `COPY` and `ADD`. Both can copy data from a source into the image's filesystem. `COPY` fits most standard copying operations. `ADD` offers extra capabilities such as automatically extracting local archives and fetching data from remote sources where supported by the builder. Choosing the right instruction keeps Dockerfiles readable, auditable, and consistently reproducible.

## 1. What do COPY and ADD do during a build?

A Dockerfile is processed sequentially by the builder to create image layers. Upon encountering `COPY` or `ADD`, the builder retrieves data from an allowed source, places it at the destination path inside the image filesystem, and creates the corresponding layer.

General flow:

```mermaid
flowchart TD
    A["Build context and allowed sources"] --> B["Dockerfile: COPY or ADD"]
    B --> C["Builder checks source and options"]
    C --> D["Places files into image filesystem"]
    D --> E["Creates image layer"]
    E --> F["Image used to create containers"]
```

Three concepts should be distinguished:

- **Build context:** the set of files and directories sent by the client to the builder for the build. With a dot in the build command, the context is typically the current directory.
- **Instruction source:** the path or data source specified in `COPY` or `ADD`. Ordinary local sources must reside within the build context.
- **Destination path:** the location where the file or directory will appear in the image's filesystem.

Example:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY config.yaml /app/config.yaml
COPY scripts/ /app/scripts/
```

When building from a directory containing `Dockerfile`, `config.yaml`, and `scripts/`, the two instructions copy the configuration file and the contents of the scripts directory into the image. When a container is created from the image, the application can read those files at the destination paths.

## 2. Basic syntax of COPY

Shell form:

```dockerfile
COPY <src> <dest>
```

JSON form:

```dockerfile
COPY ["<src>", "<dest>"]
```

The JSON form is useful when filenames or paths contain spaces, because each argument is clearly separated without needing shell word-splitting rules.

Example copying a single file:

```dockerfile
WORKDIR /app
COPY application.jar /app/application.jar
```

Example copying multiple files into a directory:

```dockerfile
COPY application.jar config.yaml /app/
```

When specifying multiple sources, the destination must be a directory. Wildcards can be used:

```dockerfile
COPY *.jar /app/
COPY config/*.yaml /app/config/
```

Names containing spaces should use the JSON form:

```dockerfile
COPY ["release notes.txt", "/app/docs/release notes.txt"]
```

Local source paths are resolved from the build context root. For example, if you run `docker build -f docker/Dockerfile .` from the project directory, the context is the current directory; the source `src/main.jar` is resolved from the context root, not from the directory containing the Dockerfile.

The destination path is a path inside the image filesystem. A destination starting with a forward slash is an absolute path. A relative destination is resolved from the current `WORKDIR`; if no `WORKDIR` has been set yet, relative paths start from the root directory according to Dockerfile rules.

Example:

```dockerfile
WORKDIR /opt/service
COPY app.jar .
COPY config.yaml config/
```

The result is `/opt/service/app.jar` and `/opt/service/config/config.yaml`. When reading a Dockerfile, track the active `WORKDIR` at the position of each copy instruction to determine the exact destination.

## 3. Allowed COPY sources and build context scope

### 3.1. Copying from the build context

For local sources, `COPY` pulls data from the build context. Example:

```text
project/
├── Dockerfile
├── .dockerignore
├── app/
│   └── service.jar
├── config/
│   └── application.yaml
└── scripts/
    └── start.sh
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app/service.jar /app/service.jar
COPY config/application.yaml /app/config/application.yaml
COPY scripts/start.sh /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

Build from the `project/` directory:

```bash
docker build -t service-demo:1.0 .
```

The trailing dot designates the current directory as the build context. The source `app/service.jar` is looked up within that context.

Sources like `../shared/config.yaml` do not allow Docker to access arbitrary files outside the context. The builder normalizes paths and does not expose files outside the context boundary this way. If data from another directory is needed, choose an appropriate build context, reorganize the workspace, or use a named build context supported by the builder.

### 3.2. Using .dockerignore to limit data sent to the builder

A `.dockerignore` file at the build context root excludes unnecessary files from the context. This reduces transferred data, speeds up builds, and limits accidentally putting secrets or personal files into the image.

Example:

```text
.git
.env
.env.*
node_modules
target
build
dist
*.log
*.tmp
Dockerfile.dev
```

Patterns in `.dockerignore` should be tailored to the project structure. If you exclude a directory containing an artifact that the Dockerfile needs to copy, `COPY` will not find the source. Therefore, check both ignore rules and source paths when a build fails with a file-not-found error.

Do not place passwords, tokens, private keys, or sensitive configuration files into the build context unnecessarily. If the application needs a secret during build time, use BuildKit's secret mount mechanism; avoid copying secrets into the image or writing them into layers with regular build commands.

## 4. Copying from another build stage or image

`COPY` is not limited to taking data from the build context. The `--from` option lets you copy from a build stage, another image, or a named context supported by the builder.

Multi-stage build example for a Java application:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src/ src/
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/service.jar /app/service.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Here:

1. The `build` stage receives the source code and compiles the application.
2. The final stage receives only the `service.jar` artifact from the build stage.
3. The final image does not need to contain Maven, source code, or intermediate build files.

The source path after `--from` is resolved from the root filesystem of the source stage or image. It is not resolved from the build context. For example, `/workspace/target/service.jar` is a path inside the `build` stage.

You can copy from an existing image:

```dockerfile
COPY --from=nginx:stable /etc/nginx/nginx.conf /tmp/nginx.conf
```

With named build contexts, the `COPY --from=<name>` syntax also lets you pull files from a context declared when invoking the build. How contexts are declared depends on the build tool and builder version.

When using `--from`, make it clear whether the source is a stage, image, or context. Naming stages with `AS build` or `AS assets` makes Dockerfiles easier to read than using numeric stage indices.

## 5. Ownership and permissions when copying

Files copied into an image carry an owner and permissions. By default, if unspecified, files on Linux images are typically created with root ownership and modes determined by builder rules. This can prevent an application running as an unprivileged user from reading or writing needed files.

### 5.1. Using --chown

The `--chown` option sets the owning user and group for copied files or directories:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
RUN mkdir -p /app/data
COPY --chown=10001:10001 application.jar /app/application.jar
COPY --chown=10001:10001 config/ /app/config/
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/application.jar"]
```

You can use user/group names if those names exist in the target image; otherwise, use numeric UID/GID to avoid relying on name resolution. With user namespaces or rootless runtimes, image UID/GID values may also be mapped when running on the host.

### 5.2. Using --chmod

The `--chmod` option sets permissions on copied files in supporting builders:

```dockerfile
COPY --chmod=0555 start.sh /usr/local/bin/start.sh
```

Full example:

```dockerfile
FROM alpine:3.20
COPY --chmod=0555 start.sh /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

Permission `0555` allows owner, group, and others to read and execute without write permission. Choose modes based on actual function: scripts that must execute need the execute bit; config files typically only need read permission for the application user. Do not grant broad write permissions if the application does not require them.

`--chown` and `--chmod` can be combined:

```dockerfile
COPY --chown=10001:10001 --chmod=0444 application.yaml /app/config/application.yaml
```

Detailed support and syntax for these options can depend on the Dockerfile frontend and builder. If using newer syntax, declare an appropriate frontend version at the top of the Dockerfile and confirm the deployment environment's builder supports it.

## 6. What additional capabilities does ADD have?

Basic form:

```dockerfile
ADD <src> <dest>
```

`ADD` can perform the following copy operations:

- Copy local files and directories from the build context just like `COPY`.
- Automatically extract certain local archives recognized as tar formats into the destination.
- Fetch data from remote URLs.
- With supporting builders, fetch contents from a remote Git repository.

These extra capabilities can be convenient, but they also make Dockerfile behavior less obvious if readers cannot immediately tell whether a source is a local file, an archive, or a remote resource.

Therefore, a maintainable rule is to use `COPY` for ordinary copying and reserve `ADD` for cases where one of its specific features is genuinely needed.

## 7. When ADD auto-extracts local archives

A key difference of `ADD` is automatic extraction of local tar-format archives detected by content, such as uncompressed tar, gzip, bzip2, or xz.

Example source structure:

```text
project/
├── Dockerfile
└── vendor.tar.gz
```

Dockerfile:

```dockerfile
FROM alpine:3.20
ADD vendor.tar.gz /opt/vendor/
```

During the build, the archive's contents are extracted into `/opt/vendor/`. The destination directory is created if needed. As a result, the files inside the archive appear in the image, rather than just a single `vendor.tar.gz` file.

If you use `COPY` for the same source:

```dockerfile
COPY vendor.tar.gz /opt/vendor/
```

Docker simply copies the archive as a single file; it does not auto-extract it. This is a legitimate reason to choose `ADD` in Dockerfiles that need to unpack a local archive.

Distinguish local archives from archives downloaded via URL. `ADD` downloading a file from a URL does not auto-extract that archive. If a URL returns a `tar.gz` file, the result is the downloaded file placed at the destination. To extract it, run an explicit extraction command or download the artifact via a workflow with checksum verification.

An archive is only auto-extracted when the builder recognizes it as a supported tar format. A ZIP file is not automatically extracted by this mechanism. If you need to unpack a ZIP file, use an appropriate tool in a controlled build step.

## 8. Fetching data from URLs or Git with ADD

### 8.1. Downloading a file via URL

Example:

```dockerfile
FROM alpine:3.20
ADD https://example.org/releases/tool-1.0.0.tar.gz /tmp/tool.tar.gz
```

This instruction fetches the URL content and places the file at the destination path. Even though the filename ends in `.tar.gz`, URL sources are not automatically extracted like local archives. Verify checksums and publisher provenance if the artifact is used in production images.

With BuildKit, you can declare a checksum for URL sources using `--checksum` in supported versions:

```dockerfile
ADD --checksum=sha256:<expected-digest> https://example.org/releases/tool-1.0.0.tar.gz /tmp/tool.tar.gz
```

Replace `<expected-digest>` with the artifact's actual SHA-256 digest. If the downloaded content does not match the checksum, the build fails. This syntax requires Dockerfile frontend/builder support; verify the version in use.

### 8.2. Fetching source code from Git

Builders supporting Git sources can use `ADD` to fetch a remote repository:

```dockerfile
FROM alpine:3.20
ADD https://github.com/example/project.git /src/
```

With a Git source, the builder clones the repository and places its contents at the destination path according to its mechanism. Specific behaviors such as revision checkout, submodules, and authentication depend on the builder and supported URL syntax. For reproducible builds, pin the source to a specific commit or revision rather than relying on a mutable branch.

Avoid relying on a constantly changing default branch for production images if build repeatability is required. Also consider repository size, Git history, and unnecessary files; if only a released artifact is needed, downloading a versioned artifact and verifying its checksum is usually cleaner.

### 8.3. When authentication or download control is needed

Never embed tokens or passwords in URLs, Dockerfiles, or standard build arguments. Those values can be persisted in command history, metadata, or layers. For private sources requiring authentication, consider:

- Downloading the artifact prior to the build in an authenticated CI step with checksum verification, then placing it in the build context.
- Using BuildKit secret mounts for credentials required during a build step.
- Using BuildKit SSH mounts when accessing Git over SSH if supported by the builder.
- Granting access to registries or artifact stores via the pipeline's authentication mechanism.

If using `RUN` to download files, ensure the secret is only mounted in that specific step and is never written to the image filesystem. Do not copy credential files into the image and delete them in a later layer, because the data may still persist in the previous layer.

## 9. Comparing COPY and ADD

| Capability | COPY | ADD |
|---|---|---|
| Copy files/directories from build context | Yes | Yes |
| Copy from a build stage via `--from` | Yes | Not the conventional choice for this |
| Auto-extract local tar archives | No | Yes |
| Download files from URL | No | Yes, with supporting builders |
| Fetch remote Git repository | No | Yes, with supporting builders |
| Set owner with `--chown` | Yes | Yes |
| Set permissions with `--chmod` | Yes in supporting builders | Yes in supporting builders |
| Clearest intent | Explicit file copying | Use extra ADD features when needed |

The table above describes common usage. Advanced options and remote sources may depend on the Dockerfile frontend, BuildKit, and builder version in use. Check environment support before adopting newer syntax.

## 10. Impact on caching and image reproducibility

`COPY` and `ADD` create layers during the build process. When source inputs change, the builder may have to re-execute the copy instruction and all subsequent layers. Thus, copy ordering affects build time.

Suboptimal example:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Whenever any file in the context changes, the `COPY . .` layer can be invalidated, forcing dependency installation steps to re-run.

Reorganized version:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
COPY public/ ./public/
RUN npm run build
```

Dependency manifest files are copied first. When only source code changes, the dependency installation layer can be reused if its inputs have not changed. Copying only required application directories also makes the build context usage clearer.

To make builds reproducible:

- Pin the base image version or digest.
- Use explicitly versioned artifacts; verify checksums for URL downloads.
- Pin Git revisions when fetching Git sources.
- Avoid depending on time-varying data or mutable default branches.
- Exclude unnecessary files with `.dockerignore`.
- Order copy instructions by dependency groups and source code.

Caching speeds up builds, but it does not prove that input artifacts are trustworthy. Provenance, checksums, versions, and access permissions still need to be managed separately.

## 11. Choosing COPY vs. ADD in practical scenarios

Apply the following guidelines when deciding:

**Use COPY when:**

- Bringing source code, config files, scripts, public certificates, or artifacts from the build context into the image.
- Copying build outputs from a build stage to a runtime image.
- You want readers to see immediately that the operation is purely a file copy.
- You need to control ownership or permissions with the corresponding flags.

**Use ADD when:**

- You need to auto-extract a local tar archive into the image filesystem.
- You have a specific reason to fetch a URL or Git source using the builder's ADD mechanism.
- The Dockerfile explicitly declares the remote source with proper integrity checks, revision pinning, or versioning.

Do not choose `ADD` merely because it has more features. Each instruction should reflect the exact intent of the Dockerfile. If the goal is to download and extract an artifact, an explicit build step with checksum verification and an extraction tool often makes every operation clearer to readers.

## 12. Combined example: multi-stage build and archive

Suppose a web application has source code, an Nginx configuration file, and an archive containing static assets. The following Dockerfile illustrates how each instruction is used:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build

FROM nginx:alpine
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist/ /usr/share/nginx/html/
ADD assets/vendor.tar.gz /usr/share/nginx/html/vendor/

EXPOSE 80
```

In this example:

- `COPY package.json package-lock.json` brings dependency manifests first to leverage caching.
- `COPY src/` and `COPY public/` bring the needed source files into the build stage.
- `COPY --from=build` transfers the built artifacts to the runtime image without carrying Node.js and build tools into the final stage.
- `COPY nginx/default.conf` adds the Nginx configuration to the image.
- `ADD assets/vendor.tar.gz` extracts the local tar archive into the assets directory.

Build the image from the project root:

```bash
docker build -t web-demo:1.0 .
```

Inspect the layers after building:

```bash
docker image history web-demo:1.0
```

To inspect filesystem contents without running the service, you can run a temporary container or use an appropriate image inspection tool. For example, run a container to check:

```bash
docker run --rm --entrypoint sh web-demo:1.0 -c 'ls -la /usr/share/nginx/html && ls -la /usr/share/nginx/html/vendor'
```

The check command overrides the default entrypoint with a shell for a temporary run. It verifies that the artifacts were copied and the archive was extracted into the expected locations.

## 13. Common errors and troubleshooting

**COPY reports source not found.** Check the path relative to the build context root, uppercase/lowercase filenames, `.dockerignore`, and the context passed to the build command. The directory containing the Dockerfile is not necessarily the build context.

**COPY cannot access files in a parent directory.** Source paths are restricted to the build context. Choose a context covering the required data or declare a named context if supported by the builder.

**Files appear in the wrong location inside the image.** Check absolute/relative destination paths and the active `WORKDIR`. When copying multiple sources, the destination must be a directory.

**Application cannot read files after copying.** Check owner and permissions. Use `--chown` or `--chmod` as appropriate, and confirm the application user has the required access.

**ADD does not extract the archive.** Verify the source is a supported local tar archive. ZIP files do not auto-extract; archives downloaded from URLs are also not auto-extracted by the local archive mechanism.

**ADD URL returns unexpected content.** Verify the URL, redirects, artifact version, and checksum. A URL might return an HTML error page instead of the expected file. For private sources, use a secure builder authentication mechanism or download the artifact prior to the build.

**Builds keep re-downloading or producing changing results.** Check remote sources, Git branches, image tags, and checksums. Pin versions or revisions to reduce reliance on external mutable state.

**Image contains unnecessary files or secrets.** Review the build context and `.dockerignore`. Never include `.env`, private keys, tokens, or local build directories in the image unless explicitly required.

## 14. Conclusion

`COPY` is the default choice for bringing files and directories from the build context or a build stage into an image. It clearly conveys copying intent, supports multi-stage builds, and works with ownership and permission options in supporting builders.

`ADD` is appropriate when you need extra features such as extracting local tar archives or fetching URL/Git sources in supporting builders. Verify integrity of remote data, pin versions, and avoid embedding credentials into images. Combining the right instruction choice with a lean build context, `.dockerignore`, and proper copy ordering produces images that are maintainable, fast to build, and reproducible.
