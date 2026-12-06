# Copying Artifacts Between Stages and Building a Specific Target

In the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter, this lesson guides you through taking artifacts from a build stage to place into a runtime image, while selecting the exact stage to build using the `--target` option. These two operations frequently go hand in hand in multi-stage Dockerfiles: one stage produces an artifact and another receives only the needed files; additional targets serve testing, inspection, or development.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. In image building and distribution workflows, multi-stage builds separate build tools from runtime environments, shrink final image sizes, and organize testing, packaging, and release steps into independently callable targets.

## 1. Why Copy Artifacts Between Stages?

Applications usually require more tools during build time than at runtime. For example, a Java application needs Maven and a JDK to fetch dependencies, compile, and package a JAR. At runtime, it typically needs only a JRE or compatible runtime.

If a single image holds Maven, the JDK, source code, dependency caches, and the JAR, the runtime image carries many unnecessary components. This enlarges the image, increases transfer time, and can widen the attack surface.

Multi-stage builds solve this by declaring multiple stages in the same Dockerfile. The build stage generates artifacts; the runtime stage begins from a different base image and copies only required artifacts from the earlier stage.

```mermaid
flowchart LR
    SRC[Source code + dependency metadata]
    SRC --> BUILD[Build stage<br/>Maven + JDK]
    BUILD --> ART[Artifact<br/>app.jar]
    ART --> COPY[COPY --from=build]
    COPY --> RUN[Runtime stage<br/>JRE + app.jar]
    RUN --> IMG[Published image]
```

As a result, the final image needs to hold only the runtime, artifacts, configuration, and files required when running. Build tools still exist during the build process, yet are excluded from the final image unless an instruction copies them into the runtime stage.

## 2. Declaring and Naming Stages

Each `FROM` instruction begins a new stage. You can name a stage using `AS`:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
```

`build` is the stage name. Later stages can reference this stage's filesystem with `COPY --from=build`. Stage names make the Dockerfile easier to read and more resilient than referencing by index such as `--from=0`.

Example with two stages:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src/ ./src/
RUN mvn -B package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar ./app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The `build` stage uses Maven and the JDK to build the JAR. The `runtime` stage uses a JRE and receives the JAR from `/workspace/target/app.jar` inside the `build` stage.

Key points to remember:

- Stage names are declared after the base image with `AS <name>`.
- Stage names used in `COPY --from` must point to a stage present in the Dockerfile.
- Stage indices can be used, but meaningful names are usually easier to maintain.
- Each stage has its own filesystem and configuration; a previous stage's `WORKDIR` does not automatically apply to the next stage.
- The final stage is the default target if the user does not specify `--target`.

## 3. Reading COPY --from Syntax

Basic syntax:

```dockerfile
COPY --from=<source> <source-path> <destination-path>
```

Where:

- `<source>` is a stage name, stage index, or external image reference.
- `<source-path>` is the file/directory path inside the source's filesystem.
- `<destination-path>` is the path inside the current stage's filesystem.

Example:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY . .
RUN mvn -B package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar ./app.jar
```

The source path `/workspace/target/app.jar` is looked up inside the `build` stage—not on the host machine and not in the `runtime` stage. The destination `./app.jar` is resolved relative to the `runtime` stage's current `WORKDIR` (`/app`), so the resulting file lands at `/app/app.jar`.

### 3.1. Source and Destination Paths

With `COPY --from`, the source path is resolved from the root of the source stage or image filesystem. Write absolute paths to avoid confusion with the source stage's `WORKDIR`.

The destination path is interpreted within the current stage. If it is relative, Docker resolves it from the current stage's `WORKDIR`; if absolute, Docker uses that exact location.

```dockerfile
FROM alpine:3.21 AS prepare
RUN mkdir -p /out && printf 'hello\n' > /out/message.txt

FROM alpine:3.21 AS final
WORKDIR /app
COPY --from=prepare /out/message.txt ./message.txt
```

The file is copied from `/out/message.txt` in stage `prepare` to `/app/message.txt` in stage `final`.

### 3.2. Copying Directories and Multiple Artifacts

You can copy an entire directory:

```dockerfile
COPY --from=build /workspace/dist/ ./public/
```

Or copy multiple files across separate instructions:

```dockerfile
COPY --from=build /workspace/target/app.jar ./app.jar
COPY --from=build /workspace/config/default.yml ./config/default.yml
```

Standardizing an artifact output path, such as `/out`, keeps the runtime stage from relying too heavily on internal directory layouts of build tools.

### 3.3. Setting Ownership with --chown

When the runtime stage runs as a non-root user, you can set file ownership right as files are copied:

```dockerfile
COPY --from=build --chown=10001:10001 /out/app.jar ./app.jar
```

`--chown` accepts user/group names or numeric UID/GID depending on the destination image contents. Using numeric UID/GID avoids depending on whether matching user/group names already exist in the destination image. Ensure the application user has permission to read files and access needed directories.

## 4. COPY from an External Image

`COPY --from` does not only pull files from named stages. It can also pull files from an external image by passing an image reference:

```dockerfile
FROM alpine:3.21 AS runtime
COPY --from=nginx:alpine /etc/nginx/mime.types /usr/share/nginx/mime.types
```

In this example, Docker takes `mime.types` from the `nginx:alpine` image and copies it into the current stage. The source image can be pulled from a registry if not already in the local cache.

When using an external image, keep in mind:

- The image reference must resolve to a valid source image, and the file to copy must exist in that image's filesystem.
- You can pin the image by digest to guarantee stable source contents across builds.
- Multi-architecture images can supply different filesystems per platform; the builder picks the platform matching the build configuration.
- Copy only files genuinely needed, avoiding bringing extra tools or unrelated content into the final image.

Example pinning the external source by digest:

```dockerfile
COPY --from=nginx:alpine@sha256:<digest> \
  /etc/nginx/mime.types /usr/share/nginx/mime.types
```

Replace `<digest>` with a verified image digest. A digest locks the referenced content, whereas a tag like `alpine` can be updated over time.

## 5. Organizing Stages by Purpose

A Dockerfile can include stages for dependencies, testing, packaging, runtime, and debugging. Example:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS dependencies
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B dependency:go-offline

FROM dependencies AS verify
COPY src/ ./src/
RUN mvn -B test

FROM verify AS package
RUN mvn -B -DskipTests package
RUN mkdir -p /out && cp target/app.jar /out/app.jar

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=package --chown=10001:10001 /out/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

FROM package AS debug
RUN ls -lah /out /workspace/target
CMD ["sh"]
```

Stage roles:

| Stage | Responsibility | Key Contents |
|---|---|---|
| `dependencies` | Prepare dependencies | Maven, JDK, `pom.xml`, dependency cache |
| `verify` | Run tests | Source code and Maven test execution output |
| `package` | Package artifact | JAR at `/out/app.jar` |
| `runtime` | Run application | JRE and JAR copied from `package` |
| `debug` | Inspect artifacts and build filesystem | Build tools and output for verification |

Stage `verify` is an ancestor of `package`, because `package` begins with `FROM verify`. Therefore, when building target `runtime`, the test step in `verify` lies on the dependency path and runs before creating the runtime artifact. The `debug` stage is not an ancestor of `runtime` and is unnecessary for the released image.

In practice, the final debug command should suit the base image and available tools. The example above uses `sh` because the `package` stage inherits from a Maven image that includes a shell.

## 6. Building a Specific Target with --target

`--target` selects the stage to build by stage name or stage index:

```bash
docker build --target verify -t sample-api:verify .
```

This command selects the `verify` stage as the build output. It is useful when running tests or inspecting an intermediate phase without building the final runtime image.

Build the `runtime` target:

```bash
docker build --target runtime -t sample-api:1.0 .
```

Build the `debug` target:

```bash
docker build --target debug -t sample-api:debug .
```

If `--target` is omitted, Docker builds the last stage in the Dockerfile—in this example, `debug`. If you want the `runtime` image to be the default, place the `runtime` stage last or always specify `--target runtime` in pipelines.

### 6.1. --target Is Not --from

The two options serve different purposes:

| Option | Where Used | Purpose |
|---|---|---|
| `COPY --from=package` | Inside Dockerfile | Selects the source stage or image to copy files from |
| `docker build --target runtime` | In build command | Selects the stage to build as the output target |

`--from` specifies where to retrieve artifacts; `--target` specifies which stage the builder should produce. Both can be used in the same workflow: building target `runtime`, while `runtime`'s `COPY` instruction fetches the artifact from stage `package`.

### 6.2. BuildKit and Unrelated Stages

With BuildKit, the builder analyzes the target's dependency graph. Stages needed to produce the target are built; stages not on the dependency path can be skipped. For example, `debug` is not a dependency of `runtime`, so when building `--target runtime`, BuildKit does not need to execute the `debug` stage.

With the legacy builder, stages preceding the target could be processed sequentially even if the target did not depend on them. Thus, optimization behavior for unrelated stages differs between BuildKit and the legacy builder. Modern Docker typically uses BuildKit; check or enable the builder per environment configuration.

## 7. Selecting Targets in CI/CD

A pipeline can be split into steps with clear targets:

```bash
# Build verification target
docker build --target verify -t sample-api:verify .

# Once verify succeeds, build runtime image
docker build --target runtime -t sample-api:1.0 .

# Build debug target when investigation is needed
docker build --target debug -t sample-api:debug .
```

In the earlier Dockerfile example, `runtime` depends on `package`, and `package` depends on `verify`. Hence, building `runtime` still exercises `verify` steps in the dependency graph.

A pipeline can have separate targets for lint, test, package, and runtime. Crucially, ensure the release target depends on mandatory checks. If the test stage is an independent branch not referenced by `runtime`, `docker build --target runtime` with BuildKit can skip the test branch. In that case, the pipeline must run the test target separately and release only if that step passes.

### 7.1. Using Buildx

`docker buildx build` also supports `--target`:

```bash
docker buildx build \
  --target runtime \
  --tag sample-api:1.0 \
  --load \
  .
```

For a single platform, `--load` loads the build output into Docker Engine's local image store. When building multi-platform or using a builder driver that does not support direct loading, select an appropriate output, such as pushing to a registry with `--push`.

Build and push the `runtime` target:

```bash
docker buildx build \
  --target runtime \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/sample-api:1.0 \
  --push \
  .
```

This builds the `runtime` target for two platforms and pushes the result to the registry. Build stages must support the target architectures or configure cross-compilation properly.

## 8. Tracking Artifacts and Inspecting Targets

### 8.1. Verifying That Artifacts Were Created

In the build stage, place artifacts at predictable paths:

```dockerfile
RUN mkdir -p /out \
    && cp target/app.jar /out/app.jar \
    && test -s /out/app.jar
```

`test -s` fails the build if the file does not exist or has zero size. This catches missing artifacts right in the stage that creates them rather than when copying to runtime.

### 8.2. Inspecting the Target Image

After building:

```bash
docker image ls sample-api
docker image inspect sample-api:1.0 \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
```

You can view layer history:

```bash
docker history sample-api:1.0
```

If the `runtime` target is designed properly, the final image configuration should contain only the runtime and needed artifacts. Maven caches, source code, or build tools should not appear in the final image unless there is a clear reason.

### 8.3. Checking Files Inside the Image

If the runtime image includes a shell, you can launch a temporary container to inspect:

```bash
docker run --rm --entrypoint sh sample-api:1.0 \
  -c 'ls -lah /app && test -s /app/app.jar'
```

If the runtime image has no shell, do not add one just for debugging if your goal is a minimal image. Inspect artifacts inside the build stage or create a separate debug target with needed tools.

## 9. Optimizing Cache When Copying Artifacts

Instruction ordering affects cache reuse. For Maven projects, copy dependency descriptors first, download dependencies, and then copy source:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS dependencies
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B dependency:go-offline

FROM dependencies AS package
COPY src/ ./src/
RUN mvn -B package \
    && mkdir -p /out \
    && cp target/app.jar /out/app.jar
```

When only source changes, Docker can reuse the dependency download layer if `pom.xml` and related inputs have not changed. When `pom.xml` changes, the dependency download step must rerun.

Copying artifacts to runtime also draws a clear boundary: runtime receives the exact output file rather than the entire build filesystem. This helps control image contents, though it does not automatically sanitize an artifact containing sensitive data; inspect artifact contents and keep secrets out of build outputs.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `COPY --from` cannot find file | Wrong stage name or wrong artifact path | Check `AS` name, source path, and artifact creation command in the source stage |
| Build target reported nonexistent | Wrong target name or undeclared stage | Check name after `AS` and pass the exact `--target` value |
| Runtime image missing files | Artifact was not created or copied to wrong destination | Add `test -s` check, verify source/destination paths, and inspect the image |
| Building runtime skips tests | Test stage is an independent branch outside runtime's dependency graph | Run the test target separately in CI or make runtime depend on verify |
| Building debug target produces runtime | Debug is not the final target or wrong target was specified | Use `--target debug` and check stage names |
| Final image still contains Maven/JDK | Runtime stage inherited from build stage or copied too many files | Start runtime with a suitable `FROM` image and copy only needed artifacts |
| External image source lacks file | Path missing in source image or platform mismatch | Inspect source image filesystem, tag/digest, and platform |
| Artifact has wrong access permissions | File copied with inappropriate default ownership | Use `COPY --chown` and check runtime user |
| Cache not reused | Copying source early invalidated dependency cache or dependency inputs changed | Separate dependency manifest `COPY` from source `COPY` |

## 11. Comprehensive Practice

Given a multi-stage Dockerfile with targets `dependencies`, `verify`, `package`, `runtime`, and `debug`, perform the following:

1. Read the `FROM` instructions and note each stage's name, base image, and order.
2. Identify which stage creates the artifact and the artifact's path within that stage.
3. Find `COPY --from` in the `runtime` stage and record the source stage, source path, and destination path.
4. Check whether `runtime` starts from its own base image or inherits the entire build stage.
5. Build the `verify` target to run tests.
6. Build the `runtime` target and inspect the final image configuration.
7. Build the `debug` target when you need to inspect artifacts or build tools.
8. Compare the contents and size of the `runtime` image against `build`/`debug` targets; verify why `runtime` does not need build tools.

Key commands:

```bash
docker build --target verify -t sample-api:verify .
docker build --target runtime -t sample-api:1.0 .
docker build --target debug -t sample-api:debug .
docker image inspect sample-api:1.0
docker history sample-api:1.0
```

## 12. Conclusion

`COPY --from` pulls files from a named stage, an indexed stage, or an external image, placing artifacts into the current stage's filesystem. Source paths belong to the source filesystem; destination paths belong to the receiving stage and are affected by `WORKDIR`. Placing artifacts at predictable paths and validating them inside the build stage reduces errors when wiring stages together.

`--target` selects which stage Docker builds as the final output. It is useful for invoking dedicated test, package, runtime, or debug targets. `--target` and `COPY --from` solve two different tasks: one chooses the output stage, while the other chooses the artifact source. When the dependency graph is properly structured, multi-stage builds give pipelines controlled testing, lean runtime images, and reproducible release workflows.
