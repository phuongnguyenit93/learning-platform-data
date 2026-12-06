# Dockerfile Structure and Relationship with Build Context

In the **Writing Dockerfiles and Startup Configuration** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. A Dockerfile is the specification of steps to create an image; the build context is the set of files that the builder is allowed to use during the build process. These two components work together to produce reproducible and distributable images.

A clear understanding of the Dockerfile and build context helps avoid common mistakes such as using `COPY` with wrong paths, accidentally including secret files in an image, invalidating build cache, or producing images containing unnecessary tools and data. This lesson covers Dockerfile structure, the role of common directives, how Docker selects the build context, and the workflow for organizing a build.

## 1. Dockerfile and build context are two distinct parts

A **Dockerfile** is a text file containing instructions for the builder to create an image. It describes the base image, working directory, installation commands, files to copy, user, and default command when the container starts.

The **build context** is the set of files and directories sent or provided to the builder to use during the build process. With the `docker build` command, the final argument usually specifies the context. When using a local directory, that directory is the root for resolving source paths in `COPY` and `ADD`.

Example project structure:

```text
orders-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
├── mvnw
├── .mvn/
│   └── wrapper/
├── src/
│   ├── main/
│   └── test/
├── README.md
└── local-data/
```

Run the command from the project directory:

```bash
docker build -t orders-api:1.0 .
```

The trailing `.` is the build context: the current directory `orders-api`. By default, the Dockerfile is looked up at `Dockerfile` inside the context. Source paths in `COPY` are resolved from the context root, not from the directory containing the `COPY` instruction in the Dockerfile.

```mermaid
flowchart TD
    A[Project directory: build context] --> B[Dockerfile]
    A --> C[Source code and dependencies]
    A --> D[.dockerignore filters content]
    B --> E[Docker builder]
    C --> E
    D --> E
    E --> F[Image with layers and metadata]
```

The Dockerfile instructs the builder on what to do; the context provides the files that instructions are allowed to reference. The Dockerfile can reside at a different path from the context if specified with `-f`, though doing so does not change the context root.

## 2. Selecting the Dockerfile and build context when running the build command

General syntax:

```bash
docker build [OPTIONS] PATH | URL | -
```

The final argument is the build context source. Common usage patterns:

```bash
# Default Dockerfile and context is the current directory
docker build -t orders-api:1.0 .

# Specify a custom Dockerfile, context remains the project directory
docker build -f docker/Dockerfile -t orders-api:1.0 .

# Context is a subdirectory; Dockerfile is specified separately
docker build -f ./build/Dockerfile -t orders-api:1.0 ./service
```

In the third command, the context is `./service`. Therefore, `COPY` must reference files inside `service`, even though the Dockerfile resides in the `build` directory. Specifying `-f` selects the Dockerfile; the final argument determines the context.

Some builders also support contexts from a Git repository, URL, or tar archive. When using a remote context, it is important to understand which revision or content the builder retrieves, especially when the URL points to a mutable branch. In basic labs, using a local directory makes it easy to see exactly which files are included in the build.

### Example illustrating the difference between Dockerfile location and context

Suppose the project has the following structure:

```text
workspace/
├── service/
│   ├── pom.xml
│   └── src/
└── build/
    └── Dockerfile
```

The command:

```bash
docker build -f build/Dockerfile -t sample-api:1.0 service
```

selects `build/Dockerfile` as the Dockerfile and `service` as the context. Inside the Dockerfile, you can use:

```dockerfile
COPY pom.xml /workspace/pom.xml
COPY src/ /workspace/src/
```

These paths are resolved from `service`, not from `workspace` or `build`. A Dockerfile cannot use `COPY ../secret.txt ...` to traverse outside the context. This restriction ensures the builder only accesses the set of files chosen as build inputs.

## 3. Basic structure of a Dockerfile

A Dockerfile consists of instructions, typically written one instruction per line. Instruction names are case-insensitive, though writing them in uppercase is the convention for readability.

A simple Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

COPY target/orders-api.jar app.jar

EXPOSE 8080

USER 10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Meaning:

1. `FROM` selects the base image.
2. `WORKDIR` sets the working directory for subsequent instructions and the default command.
3. `COPY` brings the artifact from the build context into the image.
4. `EXPOSE` documents the port the application is expected to listen on.
5. `USER` sets the identity used to run subsequent instructions and the default process.
6. `ENTRYPOINT` specifies the main program when the container runs.

A Dockerfile can contain multiple build stages (multi-stage), multiple `COPY`/`RUN` instructions, and additional configuration. Each instruction has its own semantics; it is important to distinguish instructions that create filesystem layers from those that set metadata.

### Parser directives and comments

Dockerfiles support comments starting with `#`. Certain parser directives such as `syntax` may appear at the top of the file to select a Dockerfile frontend, for example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
```

Parser directives must be placed at the very top of the file before regular instructions. Ordinary comment lines are for human readers only and do not create layers. Long instruction lines can be continued using the `\` character according to Dockerfile syntax; place the continuation character properly and avoid unintended whitespace after it.

## 4. Key Dockerfile instructions

### `FROM`: selecting the base image

`FROM` specifies the base image for a build stage. A Dockerfile can have multiple `FROM` instructions to create a multi-stage build.

```dockerfile
FROM eclipse-temurin:21-jdk AS build
```

`AS build` names the stage so another stage can reference it with `COPY --from=build`. You can use a tag or a digest for the base image; pinning a digest locks the exact image content used in the build when reproducibility is required.

A Dockerfile can declare an `ARG` before `FROM` to parameterize the base image name:

```dockerfile
ARG JDK_IMAGE=eclipse-temurin:21-jdk
FROM ${JDK_IMAGE} AS build
```

An `ARG` before `FROM` is scoped to `FROM` instructions; if you need to reuse the value inside the stage, redeclare `ARG` within that stage.

### `RUN`: executing commands during the build

`RUN` executes commands when the builder creates the image. Filesystem changes produced by the command are saved in a layer of the stage.

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Combining related steps into a single `RUN` helps clean up package caches within the same layer that created them. If you create files in one layer and delete them in a later layer, the data may still remain in the earlier layer and bloat the image.

`RUN` has a shell form and an exec form. Shell form typically runs via the image's default shell; exec form passes the executable and arguments directly:

```dockerfile
RUN ["/bin/sh", "-c", "echo building"]
```

Do not pass secrets into `RUN` commands via build arguments or environment variables if the values could be stored in metadata, logs, or layers. With BuildKit, use secret mounts for authentication credentials needed at build time.

### `COPY`: bringing files from context into the image

`COPY` copies files or directories from the build context into the filesystem of the current stage:

```dockerfile
WORKDIR /app
COPY pom.xml ./
COPY src/ ./src/
```

Source paths are resolved from the context root. Destination paths are relative to the image filesystem and can be absolute or relative to `WORKDIR`. Multiple sources can be specified if the destination is a directory.

Some useful options:

```dockerfile
COPY --chown=10001:10001 app.jar /app/app.jar
COPY --chmod=0444 config/default.yml /app/config/default.yml
```

`--chown` sets the owner/group for copied files on Linux; `--chmod` sets file modes when supported by the frontend and builder. Advanced options such as `--link` may also be supported depending on the Dockerfile frontend version.

### `ADD`: copying with additional capabilities

`ADD` is similar to `COPY` but has extra behaviors, such as automatically extracting certain local tar archives into the destination and supporting URL or Git sources in cases defined by the builder/frontend. Because the extra behavior can make builds less predictable, prefer `COPY` for ordinary file copying. Only use `ADD` when you specifically need its additional functionality and clearly understand the data source.

### `WORKDIR`: setting the working directory

`WORKDIR` sets the working directory for any relative `RUN`, `CMD`, `ENTRYPOINT`, `COPY`, and `ADD` instructions that follow:

```dockerfile
WORKDIR /app
COPY app.jar ./app.jar
```

If the directory does not exist, Docker creates it. Using explicit absolute paths makes the Dockerfile easier to read and avoids depending on an implicit working directory from the base image.

### `ARG` and `ENV`: build-time and runtime configuration

`ARG` defines a variable that can receive a value at build time. This variable can be used to customize the build, but it does not automatically become a runtime environment variable of the container.

```dockerfile
ARG APP_VERSION=1.0.0
RUN echo "Building ${APP_VERSION}"
```

Pass the value during build:

```bash
docker build --build-arg APP_VERSION=1.2.0 -t orders-api:1.2.0 .
```

`ENV` sets an environment variable stored in the image config and available when the container runs, unless overridden:

```dockerfile
ENV APP_HOME=/app
ENV APP_MODE=production
```

Do not use `ARG` or `ENV` to store secrets. Values can be exposed via metadata, build history, container configuration, or observability systems. Secrets should be supplied at runtime through a secret manager or appropriate mechanism; secrets needed during build should use BuildKit secret mounts.

### `USER`: choosing the user to run the application

`USER` sets the user and group for subsequent instructions as well as the default process when the container runs:

```dockerfile
RUN groupadd --system app && useradd --system --gid app app
WORKDIR /app
COPY --chown=app:app app.jar ./app.jar
USER app
ENTRYPOINT ["java", "-jar", "app.jar"]
```

Running the application as an unprivileged user reduces impact if the process is compromised. Ensure that application directories, configuration files, and volumes have appropriate read/write permissions for that user.

### `CMD` and `ENTRYPOINT`: startup configuration

`ENTRYPOINT` specifies the main executable of the container. `CMD` provides a default command or default arguments. When combined, `CMD` typically becomes arguments passed to `ENTRYPOINT`.

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
```

When running the container without passing new arguments, the application receives `--server.port=8080`. If arguments are passed to `docker run`, the default `CMD` content can be replaced. The exec form of `ENTRYPOINT` allows the program to become the main process and receive stop signals directly.

Shell form and exec form behave differently:

```dockerfile
# Exec form: recommended for the main application
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

# Shell form: runs through a shell, which can affect signal forwarding
# ENTRYPOINT java -jar /app/app.jar
```

If using an entrypoint script, use `exec "$@"` to replace the shell with the application once the script finishes its preparation steps. PID 1, signals, and child processes should be considered when the application spawns workers or subprocesses.

### `EXPOSE`, `VOLUME`, `HEALTHCHECK`, and `STOPSIGNAL`

| Instruction | Meaning | What it does NOT do automatically |
| --- | --- | --- |
| `EXPOSE 8080` | Records metadata that the application expects to listen on port 8080 | Does not automatically publish the port to the host |
| `VOLUME ["/data"]` | Declares a mount point for data | Does not create backups or guarantee data is stored in a desired host location |
| `HEALTHCHECK ...` | Defines a command to check container health status | Does not automatically fix application errors or replace external monitoring |
| `STOPSIGNAL SIGTERM` | Specifies the default signal sent to request process termination | Does not automatically guarantee the application handles the signal properly |

Example:

```dockerfile
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["/app/healthcheck"]
STOPSIGNAL SIGTERM
```

`EXPOSE` only documents the port. To access it from the host, port mapping is required when running the container or via `ports` in Compose. `HEALTHCHECK` requires a check program present inside the image; if the binary does not exist, the container may become unhealthy. `STOPSIGNAL` must match how the application handles shutdown.

### `SHELL` and `ONBUILD`

`SHELL` changes the shell used for shell-form instructions such as `RUN`, `CMD`, or `ENTRYPOINT` depending on the platform. It is useful when a specific shell is needed, though it ties the Dockerfile to that shell environment.

`ONBUILD` registers an instruction to be executed when the current image is used as a base image for another build. This instruction is commonly used in base images shared across project teams; document its behavior clearly because builds from the base image will execute extra steps that the child Dockerfile does not explicitly show.

## 5. Dockerfiles create image layers and impact caching

Many instructions that modify the filesystem—such as `RUN`, `COPY`, and `ADD`—create corresponding layers or snapshots in the image. Metadata instructions such as `ENV`, `USER`, `WORKDIR`, `CMD`, and `ENTRYPOINT` also affect image configuration and build cache, even though not all of them create filesystem layers in the same way.

The builder can reuse the result of a previous step if its inputs and related instructions have not changed. When a step changes, dependent subsequent steps may need to re-run. Therefore, instruction ordering significantly affects build time.

Suboptimal example:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY . .
RUN mvn -B package
```

Simply changing an unrelated README or test file can alter `COPY . .` and invalidate the cache for the subsequent build step.

A generally more efficient organization is to copy dependency declaration files first:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline

COPY src/ ./src/
RUN mvn -B package
```

When `pom.xml` has not changed, the dependency preparation step can be reused from cache even when source code changes. Actual effectiveness also depends on Maven plugins, dependencies, BuildKit, and how the build is configured.

Avoid splitting into too many layers just to reduce line count, or cramming everything into a single unreadable command. Group related operations, preserve useful caching, and clean up temporary files in the same step that creates them when appropriate.

## 6. Build context and `COPY`: path rules

With a local directory context, `COPY` and `ADD` sources must lie within the context boundary. Example:

```text
project/
├── Dockerfile
├── app.jar
└── config/
    └── app.yml
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar ./app.jar
COPY config/ ./config/
```

Build:

```bash
docker build -t sample-app:1.0 .
```

`COPY app.jar` looks for `app.jar` inside the `project` context. If you run the command from the parent directory with `project` as the context, the result is the same:

```bash
docker build -f project/Dockerfile -t sample-app:1.0 project
```

You cannot copy files from the context's parent directory by traversing upward:

```dockerfile
# Cannot be used to access files outside the build context
COPY ../shared/config.yml /app/config.yml
```

If a build genuinely needs shared files, select a context at a controlled parent directory or use a named build context if the builder supports it. Do not expand the context to an entire drive or user home directory just to resolve one path, as doing so increases the amount of data supplied to the builder and the risk of accidentally including unwanted files in the build.

### Named build context

BuildKit supports passing additional named contexts in certain build workflows:

```bash
docker buildx build \
  --build-context shared=../shared \
  -f Dockerfile \
  -t sample-app:1.0 .
```

The Dockerfile can reference the additional context in supported instructions, for example:

```dockerfile
COPY --from=shared config/default.yml /app/config/default.yml
```

Named contexts require builder/frontend support and must be declared in the build command. For basic exercises, start with a single context so file origins are easy to track.

## 7. `.dockerignore`: filtering build context content

`.dockerignore` is a file placed at the root of the build context to exclude files and directories that do not need to be included in the context. It reduces data transferred to the builder, prevents unrelated files from invalidating cache, and reduces the risk of including sensitive data in the image.

Example `.dockerignore` for a Java project:

```dockerignore
.git
.idea
.vscode
target/
build/
*.log
.env
.env.*
!.env.example
local-data/
tmp/
```

These patterns exclude Git/IDE directories, old build artifacts, logs, real environment files, local data, and temporary files. The `!.env.example` line keeps the example file after the `.env.*` pattern excludes other environment files.

### Why `.dockerignore` is needed

- **Reduces context size:** the builder does not need to receive unrelated files such as `.git`, logs, old build directories, or large test datasets.
- **Protects information:** lowers the risk of secrets, credentials, `.env` files, or private keys being copied into the image via `COPY . .`.
- **Improves cache efficiency:** changing unrelated files does not unnecessarily alter the inputs to a `COPY` step.
- **Makes builds explicit:** clearly defines what is permitted to participate in the build process.

`.dockerignore` is not a substitute for secret management. If a secret has already been copied into a layer, deleting it in a later layer does not remove the sensitive bytes from the earlier layer. Avoid placing secrets into the context in the first place and use secret mounts when builds require authentication.

### Checking ignore impact

Before building, review `.dockerignore` and verify `COPY` instructions to ensure required files are not excluded. If the Dockerfile reports a file not found, determine whether the file is inside the context or excluded by an ignore pattern. BuildKit can display information about context and file transfer steps in build logs; enable verbose progress output when investigating.

## 8. Multi-stage builds: separating build and runtime environments

A Dockerfile can use multiple `FROM` instructions to create multiple stages. The build stage contains compilers, build tools, and development dependencies; the final stage receives only the artifacts needed to run. This keeps the runtime image smaller and reduces unnecessary tools present in production environments.

Example Java application using Maven:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline
COPY src/ ./src/
RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN useradd --system --uid 10001 app
COPY --from=build /workspace/target/orders-api.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The `build` stage has Maven and the JDK for compiling. The `runtime` stage uses only the JRE, creates an unprivileged user, and copies the JAR file from the build stage. Files are retrieved via `COPY --from=build`, without bringing the entire build directory into the final image.

Build the final stage:

```bash
docker build -t orders-api:1.0 .
```

You can target an intermediate stage for debugging or testing:

```bash
docker build --target build -t orders-api-build:debug .
```

Multi-stage builds do not automatically guarantee a secure image. You still need to choose an appropriate base image, apply patches, run as a least-privilege user, keep secrets out, and verify artifacts copied to the final stage.

## 9. Secrets and sensitive data during the build

Do not pass credentials into a Dockerfile using `ARG` or `ENV`:

```dockerfile
# Do not do this: secrets may appear in metadata or build history
ARG REPOSITORY_PASSWORD
RUN download-private-dependency --password "$REPOSITORY_PASSWORD"
```

With BuildKit, you can temporarily mount a secret for a single `RUN` step:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=repo_token \
    token="$(cat /run/secrets/repo_token)" \
    && ./fetch-private-dependency "$token"
```

Pass the secret during build:

```bash
docker build \
  --secret id=repo_token,src=./repo-token.txt \
  -t private-app:1.0 .
```

A secret mount only provides the file while that specific build step runs and does not automatically commit the secret into the resulting layer. Even so, the build command must still avoid printing secrets to logs or copying them into the filesystem. The `repo-token.txt` file should also be kept outside the context or excluded via `.dockerignore`, with appropriate access permissions.

## 10. A complete Dockerfile and how to build it

The example below illustrates a Java project that already has a JAR artifact in the `target/` directory:

```text
orders-api/
├── Dockerfile
├── .dockerignore
└── target/
    └── orders-api.jar
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

RUN useradd --system --uid 10001 app

COPY --chown=app:app target/orders-api.jar /app/app.jar

ENV JAVA_OPTS=""
EXPOSE 8080
USER app

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
```

`.dockerignore`:

```dockerignore
.git
.idea
*.log
.env
local-data/
```

Build:

```bash
docker build -t orders-api:1.0 .
```

Test run:

```bash
docker run --rm \
  --name orders-api-lab \
  -p 127.0.0.1:8080:8080 \
  orders-api:1.0
```

The `-p` flag maps host port 8080 to port 8080 inside the container. `EXPOSE` does not automatically open ports; the application must also listen on the appropriate address inside the container. In the example, `ENTRYPOINT` uses a shell invocation to expand `JAVA_OPTS`, while using `exec` to replace the shell with the Java process so Java receives stop signals directly. In production applications, consider appropriate ways to pass JVM options and avoid unnecessary shell variable expansion.

## 11. Build workflow and troubleshooting

A build workflow can follow these steps:

1. Identify the project root directory and required build context.
2. Select the Dockerfile using the default or the `-f` option.
3. Write `.dockerignore` to exclude unnecessary files and sensitive data.
4. Verify all source paths in `COPY`/`ADD` exist within the context and are not ignored.
5. Order instructions to leverage caching, separating stable dependencies from frequently changing source files.
6. Build the image with a clear tag and monitor the logs.
7. Inspect the image, configuration, and size; test-run the container with the expected runtime settings.

Useful commands:

```bash
# View files in the build context directory
find . -maxdepth 3 -type f -print

# Build with detailed progress logs
docker build --progress=plain -t orders-api:1.0 .

# Inspect image details after build
docker image inspect orders-api:1.0
docker image history orders-api:1.0

# Test run and view logs
docker run --rm -p 127.0.0.1:8080:8080 orders-api:1.0
```

If `COPY` reports a file not found, check the context at the end of the build command, Dockerfile location, relative paths, and `.dockerignore`. If builds always run from scratch, check which instruction changed before the cache miss; running `COPY . .` too early often hurts cache efficiency. If the image is too large, check the base image, build tool packages, log files, leftover artifacts, and whether multi-stage builds are used.

## 12. Common misconceptions

**"The build context is the directory containing the Dockerfile."** Not necessarily. The context is determined by the final argument of the build command; the Dockerfile can be specified separately with `-f`.

**"`COPY ../file` can pull files from the parent directory."** With a local directory context, `COPY` sources must belong to the context. Choose a deliberate context or use a named context when appropriate.

**"`.dockerignore` only makes builds faster."** It also restricts which files are supplied to the builder and reduces the risk of leaking secrets or local data into the image.

**"Deleting a secret in a later layer is secure enough."** Secret bytes can remain in earlier layers. Do not include secrets in the context or layers; use secret mounts when builds need credentials.

**"`EXPOSE` automatically opens ports to the host."** `EXPOSE` is metadata. Port mapping at container runtime or `ports` configuration in Compose is required.

**"`CMD` and `ENTRYPOINT` have the same role."** `ENTRYPOINT` specifies the main program; `CMD` provides the default command or arguments and can be overridden when running the container.

**"Multi-stage builds automatically produce secure images."** They separate build tools from runtime, but you still must manage base images, users, secrets, dependencies, and security settings.

## Conclusion

A Dockerfile describes how to create an image through instructions like `FROM`, `RUN`, `COPY`, `WORKDIR`, `ARG`, `ENV`, `USER`, `CMD`, and `ENTRYPOINT`. The build context defines the set of files the builder can access; the context argument in the build command is the root for resolving `COPY` and `ADD` sources, whereas `-f` only selects the Dockerfile location. `.dockerignore` filters out unnecessary files and reduces the risk of exposing sensitive data during builds.

A maintainable Dockerfile organizes instructions to leverage caching, separates build stages from runtime when appropriate, runs the application as a least-privilege user, and configures commands clearly. Before building, verify the context, source paths, and ignore rules; afterward, inspect the image and test it under realistic configurations. Proper coordination between the Dockerfile and build context forms the foundation for lean, reproducible, and operationally sound images.
