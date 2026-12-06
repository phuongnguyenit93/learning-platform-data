# Practice: Reading a Dockerfile from Base Image to Startup Command

In the **Writing Dockerfiles and Startup Configuration** chapter, this lesson walks through reading a Dockerfile in the exact order Docker processes its instructions: selecting the base image, setting the working directory, copying source code, running build commands, configuring environment and permissions, and identifying the process launched when the container starts.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Knowing how to read a Dockerfile helps learners see what an image contains, which steps happen at build time versus run time, what data lives in layers, and which process governs the container lifecycle.

## 1. Reading a Dockerfile as a sequence of questions

When handed a Dockerfile, answer these questions in order:

1. **Where does it start?** `FROM` chooses the base image or an earlier stage.
2. **Where are we located?** `WORKDIR` sets the working directory for subsequent instructions.
3. **Which files are brought in?** `COPY` or `ADD` transfers content from the build context or another stage into the image.
4. **Which commands run at build time?** `RUN` executes commands during image creation and creates filesystem layers when changes occur.
5. **What configuration does the image store?** `ENV`, `USER`, `EXPOSE`, `LABEL`, and other configuration directives set metadata or environment defaults.
6. **Which command starts the container?** `ENTRYPOINT` and `CMD` determine the default process when creating a container.

Keep the boundary between build time and runtime clear in your mind. `RUN` executes while building the image. `ENTRYPOINT` and `CMD` define the command executed when a container is created. `COPY` brings files into the image; it does not run the application. `EXPOSE` documents the port the application expects to use; it does not publish the port to the host.

## 2. Sample Dockerfile used in this lab

We will read a multi-stage Dockerfile for a Java Spring Boot application. The example assumes a single-module Maven project configured to produce an artifact at `target/app.jar` (for instance, setting `finalName` to `app` in `pom.xml`).

```dockerfile
# Stage 1: build the application
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Copy dependency metadata first to leverage build cache
COPY pom.xml ./
RUN mvn -B dependency:go-offline

# Copy source and package the JAR
COPY src/ ./src/
RUN mvn -B -DskipTests package

# Stage 2: runtime image
FROM eclipse-temurin:21-jre
WORKDIR /app

# Pull only the artifact from the build stage
COPY --from=build --chown=10001:10001 /workspace/target/app.jar ./app.jar

ENV SERVER_PORT=8080
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.application.name=container-demo"]
```

This is a two-stage Dockerfile. The `build` stage includes Maven and the JDK to compile the application. The final stage uses only the JRE to run the JAR. When building the final image, build tools and source files are not copied into the runtime stage except for the artifact specified by `COPY --from`.

```mermaid
flowchart TB
    CT[Build context<br/>pom.xml and src/]
    subgraph B[Stage build]
        BM[FROM Maven + JDK]
        BW[WORKDIR /workspace]
        BP[COPY pom.xml]
        BD[RUN dependency:go-offline]
        BS[COPY src/]
        BR[RUN mvn package]
        JAR[/workspace/target/app.jar]
        BM --> BW --> BP --> BD --> BS --> BR --> JAR
    end
    subgraph R[Stage runtime - final image]
        RJ[FROM JRE]
        RW[WORKDIR /app]
        RC[COPY JAR from build]
        CFG[ENV / USER / EXPOSE]
        START[ENTRYPOINT + CMD]
        RJ --> RW --> RC --> CFG --> START
    end
    CT --> BP
    CT --> BS
    JAR --> RC
```

## 3. Reading FROM: base image and build stage

### 3.1. `FROM maven:... AS build`

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
```

`FROM` selects the base image for a stage. Here, the Maven image comes with Maven and JDK 21, suited to downloading dependencies and packaging a Java application.

`AS build` names the stage `build`. This name allows later stages to reference this stage's filesystem via `COPY --from=build`. Stage names keep the Dockerfile readable and avoid numeric stage indices.

A Dockerfile can have multiple `FROM` instructions. Each `FROM` starts a new stage with its own filesystem and base configuration. In a multi-stage build, the last stage is normally the default image built and tagged unless a different target is selected via build options.

### 3.2. `FROM eclipse-temurin:21-jre`

```dockerfile
FROM eclipse-temurin:21-jre
```

This is the second and final stage. It starts from a JRE to run the Java application. This stage does not need Maven or the JDK because the artifact was already built in the prior stage.

Choosing the base image affects:

- Operating system and system libraries present in the image.
- CPU architectures and platforms supported by the image.
- Available runtimes or tools.
- Image size, attack surface, and security update requirements.

Tags like `21-jre` identify versions, though tags can be updated according to the publisher's policy. In pipelines requiring high reproducibility, organizations may pin the base image digest and update digests through a controlled workflow.

## 4. Reading WORKDIR: where are commands running?

```dockerfile
WORKDIR /workspace
```

In the `build` stage, `WORKDIR /workspace` sets the working directory. Docker creates the directory if it does not already exist. Relative paths in subsequent instructions resolve from this directory; `RUN` commands also execute with `/workspace` as their working directory.

In the `runtime` stage:

```dockerfile
WORKDIR /app
```

Docker sets the working directory to `/app`. The `WORKDIR` from the `build` stage does not automatically carry over to the `runtime` stage because each `FROM` creates an independent stage.

When reading a Dockerfile, keep track of the active working directory after each `WORKDIR` instruction. This helps confirm the exact destination of copied files and where commands execute.

## 5. Reading COPY: where do files come from and go to?

### 5.1. `COPY pom.xml ./`

```dockerfile
COPY pom.xml ./
```

`COPY` has two parts: source path and destination path.

- The source `pom.xml` is looked up in the build context passed to `docker build`.
- The destination `./` refers to the stage's current working directory, which is `/workspace`.

Thus, the file is placed at `/workspace/pom.xml` inside the `build` stage.

### 5.2. `COPY src/ ./src/`

```dockerfile
COPY src/ ./src/
```

Docker takes the `src/` directory from the build context and copies it into `/workspace/src/`. Source paths are not resolved from `WORKDIR`. This is a frequent source of confusion: `WORKDIR` affects relative destinations and command execution directory, whereas `COPY` sources come from the build context.

### 5.3. `COPY --from=build ...`

```dockerfile
COPY --from=build --chown=10001:10001 /workspace/target/app.jar ./app.jar
```

This instruction pulls the JAR file from the stage named `build` instead of from the build context. The source `/workspace/target/app.jar` is a path inside the `build` stage's filesystem. The destination `./app.jar` resolves from the current stage's `WORKDIR`, resulting in `/app/app.jar`.

`--chown=10001:10001` sets the owning user ID and group ID for the file in the runtime image. This ensures a process running as UID/GID 10001 can read the JAR file without running the application as root.

### 5.4. Build context and `.dockerignore`

When running:

```bash
docker build -t sample-api:1.0 .
```

The trailing `.` designates the current directory as the build context. Relative sources in `COPY` are fetched from within this scope. Docker cannot `COPY` arbitrary files outside the standard build context.

Use `.dockerignore` to exclude unnecessary files, for example:

```text
.git
target/
node_modules/
*.log
.env
```

A lean build context reduces data sent to the builder, avoids accidentally packaging secrets or stale artifacts into the image, and improves build efficiency. Tailor `.dockerignore` patterns to your project layout; never exclude files that the Dockerfile actually needs.

## 6. Reading RUN: what happens at build time?

### 6.1. Downloading dependencies

```dockerfile
RUN mvn -B dependency:go-offline
```

`RUN` executes a command during image building. This command invokes Maven to download required dependencies and plugins based on `pom.xml`. Depending on the project, Maven may require extra config files or parent POMs; this example assumes `pom.xml` completely describes a single-module project.

### 6.2. Packaging the application

```dockerfile
RUN mvn -B -DskipTests package
```

This command runs Maven inside `/workspace`, compiles source code, and produces the artifact in `target/`. `-B` enables batch mode suited to CI. `-DskipTests` skips running tests in this example; real pipelines should run tests at an appropriate step before releasing images.

Two `RUN` instructions represent two distinct build steps. When the preceding step has already produced a cached layer and inputs have not changed, the builder can reuse the cache. Placing `COPY pom.xml` and dependency download before `COPY src/` prevents source-code edits from unnecessarily invalidating the dependency cache.

`RUN` is not the command that starts the application when a container runs. Once the build finishes, the Maven process has already exited; the image retains only the resulting filesystem and metadata.

## 7. Reading ENV, USER, and EXPOSE

### 7.1. `ENV SERVER_PORT=8080`

```dockerfile
ENV SERVER_PORT=8080
```

`ENV` sets an environment variable stored in the image config and present in the container process environment at runtime, unless overridden when starting the container. Spring Boot can map `SERVER_PORT` to the `server.port` property according to Spring Boot's environment variable binding rules.

You can override the variable at runtime:

```bash
docker run --rm -e SERVER_PORT=9090 sample-api:1.0
```

The runtime value takes precedence for that container. `ENV` in a Dockerfile represents a default, not a secret; never put passwords, tokens, or private keys into image `ENV`.

### 7.2. `USER 10001:10001`

```dockerfile
USER 10001:10001
```

`USER` sets the default identity for subsequent build instructions and runtime processes. Here the application runs as UID/GID 10001 rather than root.

Earlier, `COPY --chown` set ownership of the JAR file to UID/GID 10001. When designing real images, verify that this user has read permissions on application files and write permissions on any data or temp directories the application requires. Avoid granting broad write access across the entire filesystem unnecessarily.

### 7.3. `EXPOSE 8080`

```dockerfile
EXPOSE 8080
```

`EXPOSE` records metadata indicating the application expects to listen on port 8080 inside the container. It does not automatically open firewalls, create network rules, or publish ports to the host.

To reach the application from the host, publish the port when running the container:

```bash
docker run --rm -p 8080:8080 sample-api:1.0
```

The left side is the host port; the right side is the container port. The container port must match the port the application actually listens on.

## 8. Reading ENTRYPOINT and CMD: the startup command

The final two instructions determine the container's default process:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.application.name=container-demo"]
```

`ENTRYPOINT` specifies the main program. Here Docker runs Java to execute the JAR file. The JSON array syntax is exec form: Docker launches the executable directly without going through a default shell.

`CMD` supplies default flags appended to the exec-form `ENTRYPOINT`. The actual command is equivalent to:

```bash
java -jar /app/app.jar --spring.application.name=container-demo
```

When a user passes arguments after the image name in `docker run`, those arguments replace the default `CMD` and get appended to `ENTRYPOINT`:

```bash
docker run --rm -p 8080:8080 sample-api:1.0 --spring.application.name=demo-local
```

The actual command then becomes:

```bash
java -jar /app/app.jar --spring.application.name=demo-local
```

`ENTRYPOINT` stays intact; the default `CMD` is replaced by the new argument. If an image defines only `CMD` without `ENTRYPOINT`, a runtime command passed after the image name replaces the entire `CMD`.

### 8.1. Why use exec form?

Exec form such as:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

lets Java become the main process in the container and receive signals directly. With shell form:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

Docker invokes the command through a shell, which can leave the shell as PID 1 needing to forward signals to the application. If shell expansion or shell logic is genuinely needed, you can use the explicit form `ENTRYPOINT ["sh", "-c", "..."]`, keeping process and signal management in mind.

### 8.2. Startup command and container lifecycle

The container stays in the `running` state while its main process remains alive. When the Java process exits, the container transitions to `stopped` with the corresponding exit code. `docker exec` can spawn auxiliary processes for diagnostics, yet auxiliary processes do not replace `ENTRYPOINT` or govern the container's primary lifecycle.

## 9. Reading the Dockerfile along a timeline

The sample Dockerfile breaks down into two phases:

| Phase | Instruction | What happens |
|---|---|---|
| Build stage | `FROM maven... AS build` | Creates stage with Maven and JDK |
| Build stage | `WORKDIR /workspace` | Sets working directory |
| Build stage | `COPY pom.xml ./` | Copies Maven metadata from build context into stage |
| Build stage | `RUN mvn ... go-offline` | Downloads dependencies during build |
| Build stage | `COPY src/ ./src/` | Copies source code into stage |
| Build stage | `RUN mvn ... package` | Compiles and builds JAR |
| Runtime stage | `FROM eclipse-temurin:21-jre` | Starts fresh runtime filesystem from JRE |
| Runtime stage | `WORKDIR /app` | Sets application directory |
| Runtime stage | `COPY --from=build ...` | Copies only the JAR from the build stage |
| Runtime stage | `ENV`, `USER`, `EXPOSE` | Sets environment, user, and port metadata |
| Runtime stage | `ENTRYPOINT`, `CMD` | Defines runtime program and default flags |

```mermaid
flowchart TD
    A[User runs docker build] --> B[Builder reads build context]
    B --> C[Executes build instructions in Maven stage]
    C --> D[Produces JAR at target/app.jar]
    D --> E[Starts JRE stage]
    E --> F[Copies JAR to /app/app.jar]
    F --> G[Packages runtime image]
    G --> H[User runs docker run]
    H --> I[Docker creates container and runtime config]
    I --> J[Runs java -jar /app/app.jar with default CMD]
    J --> K[Java process governs container lifecycle]
```

## 10. Practice: build, inspect, and run the image

### 10.1. Prepare the project

Assume the project directory has this layout:

```text
sample-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── src/
    └── main/
        └── java/...
```

`pom.xml` must configure Maven to produce an artifact named `app.jar` in `target/`. If the actual filename differs, update the source path in `COPY --from=build` to match.

### 10.2. Build the image

Run inside the `sample-api` directory:

```bash
docker build -t sample-api:1.0 .
```

Docker uses the default `Dockerfile` in the directory and sends `.` as the build context to the builder. If the build succeeds, the final image is tagged `sample-api:1.0`.

### 10.3. Inspect image configuration

Check the image and key metadata:

```bash
docker image inspect sample-api:1.0 \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}} ExposedPorts={{json .Config.ExposedPorts}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
```

The output confirms `WORKDIR`, `USER`, port metadata, `ENTRYPOINT`, and `CMD` saved in the image config. `docker history sample-api:1.0` can be used to observe build steps/layers, although its output does not always show every metadata instruction completely.

### 10.4. Run the container with defaults

```bash
docker run --rm --name sample-api -p 8080:8080 sample-api:1.0
```

Docker creates the container, sets up environment, filesystem, user, and networking, and then runs Java with the default `CMD` flag. If the application listens on port 8080, it can be accessed via `http://localhost:8080`.

### 10.5. Override configuration at runtime

Override environment variable:

```bash
docker run --rm -e SERVER_PORT=9090 -p 9090:9090 sample-api:1.0
```

Override `CMD` flags:

```bash
docker run --rm -p 9090:9090 sample-api:1.0 --server.port=9090
```

Both methods can make the Spring Boot application listen on port 9090, using two different mechanisms: environment variables and command-line arguments. Application configuration rules determine precedence between configuration sources. The host/container port in `-p` must match the port the application actually uses.

## 11. Questions to ask when reading any other Dockerfile

When reading an unfamiliar Dockerfile, ask yourself:

1. How many `FROM` instructions exist? Which stage is final and which stages are referenced via `COPY --from`?
2. What runtime, libraries, and architecture does each base image provide?
3. What is the active `WORKDIR` in each stage?
4. Do `COPY` sources come from the build context or from another stage?
5. Which `RUN` commands download dependencies, compile, test, or produce artifacts?
6. Which layers stay cached when only source code changes?
7. Which `ENV` values are runtime defaults and can be overridden?
8. Who is the final `USER`? Does that user have permissions to read the application and write needed data?
9. Which ports does `EXPOSE` document? Does the application actually listen on those ports?
10. What executable is `ENTRYPOINT`? What arguments does `CMD` add? Which parts can `docker run` replace?
11. When the main process exits, what happens to the container's state?

A handy note-taking pattern is a table of `instruction -> effect -> timing -> path/value`. This helps prevent confusing build-time actions with runtime behavior.

## 12. Common mistakes when reading and running Dockerfiles

| Symptom | Possible cause | What to check |
|---|---|---|
| `COPY` reports file not found | Source is outside build context or path/casing is wrong | Check directory where `docker build` ran, build context, and `.dockerignore` |
| `COPY --from` cannot find artifact | Build stage did not produce file at expected path or wrong stage name | Check Maven output and source path inside build stage |
| Image builds yet container exits immediately | `ENTRYPOINT`/`CMD` exited or app failed on startup | Use `docker logs`, `docker inspect`, and check exit code |
| App unreachable from host | Port not published, wrong mapping, or app bound to another port | Check `-p`, `EXPOSE`, environment variables, and app config |
| `Permission denied` at runtime | `USER` lacks read access to files or write access to required directories | Check `COPY --chown`, directory permissions, and UID/GID |
| Arguments passed to `docker run` do not behave as expected | Confused replacing `CMD` with replacing `ENTRYPOINT`, or wrong argument order | Inspect `.Config.Entrypoint` and `.Config.Cmd` via `docker image inspect` |
| Final image is too large | Used full build image as runtime or copied unnecessary source/cache | Use multi-stage builds and `COPY` only required artifacts |
| Dependency build keeps re-running | `COPY` order copied source before dependency metadata | `COPY` manifests first, install dependencies, then `COPY` source |

## 13. Conclusion

Reading a Dockerfile effectively means tracing the flow from base image to startup process. `FROM` selects the environment per stage; `WORKDIR` sets the working directory; `COPY` brings files from the build context or another stage; `RUN` executes work during build time; instructions such as `ENV`, `USER`, and `EXPOSE` configure image settings; and `ENTRYPOINT` and `CMD` define the runtime command.

Combining sequential reading with verification of the build context, layer cache, paths, user permissions, and startup configuration enables learners to explain how an image is constructed, which process a container will execute, and where to inspect when deployments fail.
