# The Role of BuildKit and How to Read Build Step Logs

Building a container image can involve many tasks: reading the Dockerfile, preparing the build context, pulling base images, installing dependencies, compiling the application, creating filesystem layers, and exporting the image. When a build is slow or fails, logs show which step the tool is running, which steps are taken from cache, and where errors occur. BuildKit is Docker's modern build engine, organizing build steps into a graph, executing independent tasks in parallel, reusing cache, and supporting security features such as secret mounts.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on BuildKit's role and the skill of reading build logs to understand progress, caching, stages, errors, and how to investigate a failed build.

## 1. What Is BuildKit and Where Does It Sit in the Build Workflow?

BuildKit is the system that executes image builds. The Docker CLI or Buildx sends a build request to the builder; BuildKit processes the build definition, resolves dependencies between steps, executes tasks, and exports the result as an image or another artifact format.

You can picture the basic flow as:

~~~text
Docker CLI / Buildx
        |
        | Dockerfile + build context + build options
        v
Dockerfile frontend
        |
        | converts Dockerfile into build graph (LLB)
        v
BuildKit solver
        |
        +------> check cache
        |
        +------> run required tasks
        |          | pull base images
        |          | execute RUN
        |          | handle COPY / ADD
        |          | run independent stages
        |
        v
Exporter
        |
        +------> container image / OCI image
        +------> local filesystem or other output
~~~

Key components:

- **Client:** the tool sending the build request, such as Docker CLI or Docker Buildx.
- **Builder:** the environment executing the build. A builder can run in Docker Engine, Docker Desktop, a container, or a remote environment.
- **Dockerfile frontend:** parses Dockerfile syntax and translates instructions into a build model understood by BuildKit.
- **LLB (Low-Level Build):** represents the build as a graph of operations and dependencies.
- **Solver:** determines execution order, finds matching cache entries, and coordinates tasks.
- **Worker:** performs operations such as running commands, accessing filesystem snapshots, and processing content.
- **Exporter:** packages the result into an image or exports it to a configured format/destination.

BuildKit is an image-building component, not the container runtime used to launch containers after the image is created. After the build, Docker Engine or the corresponding runtime creates and runs containers from the image.

## 2. Why Is BuildKit Used Instead of the Old Sequential Build Approach?

BuildKit improves the build workflow in several areas:

1. **Dependency graph model:** operations are represented by dependency relationships. Independent steps can run in parallel instead of always waiting in a strict sequential chain.
2. **Content- and input-based caching:** the builder can reuse a previous step's result if relevant inputs have not changed.
3. **Executes only what is needed:** stages not used as outputs and not dependencies of the target stage can be skipped.
4. **Optimized data transfer and processing:** build context, layers, and cache can be processed more efficiently.
5. **Build-time mount features:** supports cache mounts, secret mounts, SSH mounts, and bind mounts to supply data to a build step without necessarily packaging that data into the image.
6. **Multi-platform builds and multiple output types:** coordinates builders and exporters to produce images for multiple architectures or export artifacts.

BuildKit does not automatically make every build faster in all cases. Results still depend on Dockerfile structure, available cache, build context size, network speed, builder resources, and project dependencies. A Dockerfile with a heavy install step whose cache is constantly invalidated can still build slowly.

## 3. Build Graph, LLB, and Parallel Execution

A Dockerfile is usually written from top to bottom, but BuildKit analyzes the instructions and builds a dependency graph. A step can only run once the inputs it depends on are ready. Independent branches can execute in parallel.

Example multi-stage Dockerfile:

~~~dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
WORKDIR /app
COPY --from=build /out/service /app/service
ENTRYPOINT ["/app/service"]

FROM alpine:3.20 AS tools
RUN apk add --no-cache curl
~~~

If the build target is **runtime**, the **tools** stage is unreferenced and unnecessary for the result. BuildKit can skip the `tools` stage. If two independent stage branches both need resolution, the builder can execute related steps in parallel when resources allow.

LLB represents build operations and dependencies at a lower level than the Dockerfile. Thanks to this graph, BuildKit can determine what needs execution, what can come from cache, and what can run concurrently. Users rarely write LLB directly; the Dockerfile frontend generates it from the Dockerfile.

Logs may show multiple steps advancing or completing in an order different from Dockerfile line order. This is not necessarily an error. Read the dependencies and stage names in the log to understand which branch BuildKit is executing.

## 4. Enabling and Selecting a BuildKit Builder

On modern Docker versions, BuildKit is typically the default build backend. Docker Buildx provides an interface to manage builders and run advanced builds.

Check versions:

~~~bash
docker version
docker buildx version
~~~

List builders:

~~~bash
docker buildx ls
~~~

Inspect the currently selected builder:

~~~bash
docker buildx inspect
~~~

If you need to create a dedicated builder using the `docker-container` driver:

~~~bash
docker buildx create --name lab-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

This builder uses BuildKit running inside a container managed by Buildx. Depending on configuration and platform, the builder may need to pull a BuildKit image or initialize the environment on first run.

Switch back to another builder with:

~~~bash
docker buildx use default
~~~

Available builder names depend on the environment. Check `docker buildx ls` output before selecting. A remote builder or container builder has its own cache; switching builders can make previously local caches unavailable.

## 5. Running a Build and Choosing Progress Display Modes

Basic build command:

~~~bash
docker buildx build -t demo-app:1.0 .
~~~

Buildx supports these progress display modes:

| Mode | Display Behavior | When to Use |
|---|---|---|
| **auto** | Automatically picks a style suited to the terminal | General use |
| **tty** | Updates progress as a dynamic terminal interface | Live monitoring in an interactive terminal |
| **plain** | Prints sequential text logs, easy to save and search | Debugging, CI logs, or sharing errors |
| **rawjson** | Outputs progress events as JSON | Integrating with log processing tools |

To read clear logs in CI or when saving logs:

~~~bash
docker buildx build --progress=plain -t demo-app:1.0 .
~~~

You can set the progress mode via the **BUILDKIT_PROGRESS** environment variable in supported environments. However, for a reproducible and readable run, passing **--progress=plain** directly in the command is usually clearer.

TTY mode can overwrite the same line or display region continuously. When logs are captured in CI, terminal control characters can make output hard to read. Plain mode prints each event on its own line, making it ideal for finding step IDs, `CACHED` notices, and error sections.

## 6. Reading BuildKit Log Structure

A plain log snippet can look like this:

~~~text
#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 412B done
#2 [internal] load metadata for docker.io/library/alpine:3.20
#2 DONE 1.2s
#3 [internal] load .dockerignore
#3 transferring context: 88B done
#4 [1/4] FROM docker.io/library/alpine:3.20
#4 resolve docker.io/library/alpine:3.20 done
#5 [2/4] WORKDIR /app
#5 CACHED
#6 [3/4] COPY app.jar /app/app.jar
#6 DONE 0.1s
#7 [4/4] ENTRYPOINT ["java","-jar","/app/app.jar"]
#7 DONE 0.0s
#8 exporting to image
#8 naming to docker.io/library/demo-app:1.0 done
#8 DONE 0.2s
~~~

Common elements:

- **#1, #2, ...:** the ID of a vertex or task in the build graph. This is a label for correlating log lines of the same step, not a Dockerfile line number.
- **Name in square brackets:** describes the stage or operation type, such as `[internal]`, `[1/4]`, `[build 3/6]`.
- **Task description:** shows whether the builder is loading metadata, transferring build context, running a command, or exporting the image.
- **CACHED:** the step's result was retrieved from cache; the command did not need to re-execute normally.
- **DONE:** the task completed; the duration after `DONE` is the reported elapsed time for that task.
- **transferring ...:** amount of data transferred in that operation, such as the Dockerfile or build context.
- **ERROR:** the task failed; preceding lines usually show the related stage and command.

A step ID can be referenced across multiple lines. In parallel logs, lines from different steps can interleave. Group by ID to read the complete progression of a single task.

## 7. Recognizing Internal Steps vs. Dockerfile Steps

Logs do not show only `RUN`, `COPY`, or `WORKDIR` instructions. BuildKit also includes internal steps:

| Common Log Label | Meaning |
|---|---|
| **load build definition** | Reads the Dockerfile or build definition |
| **load .dockerignore** | Reads exclusion rules for the build context |
| **load metadata for ...** | Fetches base image information from registry or cache |
| **load build context** | Prepares files sent to the builder |
| **FROM ...** | Resolves the base image for a stage |
| **RUN ...** | Executes a command in the build environment |
| **COPY ...** / **ADD ...** | Places content into the stage filesystem |
| **exporting layers** | Prepares or writes image layers |
| **exporting manifest** | Exports the image manifest |
| **naming to ...** | Attaches a name/tag to the exported result |
| **unpacking to ...** | Unpacks or loads the image into the target image store |

An `[internal]` line does not mean the Dockerfile contains an instruction named `internal`. It is a step performed by the builder to prepare inputs or export outputs.

Indices like `[2/5]` typically denote a step's position within a stage as presented by BuildKit, not absolute Dockerfile line numbers. When a Dockerfile has multiple stages, stage names like **build**, **runtime**, or **test** help distinguish branches.

## 8. Understanding CACHED and Caching Behavior

When a step is marked **CACHED**, BuildKit found a reusable result for that step's inputs. This avoids re-executing the operation, such as installing dependencies or compiling.

Example:

~~~text
#4 [build 2/6] WORKDIR /src
#4 CACHED
#5 [build 3/6] COPY go.mod go.sum ./
#5 CACHED
#6 [build 4/6] RUN go mod download
#6 CACHED
#7 [build 5/6] COPY . .
#7 DONE 0.2s
#8 [build 6/6] RUN go build -o /out/service ./cmd/service
#8 DONE 4.8s
~~~

In the example, directory setup and dependency preparation steps come from cache. A change in source code causes the source `COPY` and binary build steps to rerun.

A step's cache depends on the contents and metadata of relevant inputs, command, environment, mounts, and other factors by operation type. Do not rely solely on timestamps or assume every project edit invalidates all caches. Read the first step that is no longer `CACHED` to find where cache invalidation began.

Factors that commonly cause a cache miss:

- A file used in `COPY` or `ADD` changed.
- Build context contents relevant to the step changed.
- The `RUN` command changed.
- The base image or input reference changed.
- A build argument used in the step changed.
- A mount or execution option for the step changed.
- Cache is missing in the active builder or was pruned.

A cache miss is not an error. It simply means the builder needs to re-execute the task. If a time-consuming step frequently reruns, review Dockerfile ordering and how dependencies are separated from source code.

## 9. Reading Logs When Building Multiple Stages

In a multi-stage Dockerfile, logs can show stage names inside square brackets:

~~~dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
~~~

BuildKit can display labels like `[deps 1/3]`, `[build 2/4]`, and `[runtime 1/1]`. The label identifies which stage a step belongs to. This is helpful when multiple stages execute concurrently or when one stage fails.

Building a specific target:

~~~bash
docker buildx build --progress=plain --target build -t frontend-build .
~~~

When building only target **build**, the `runtime` stage does not necessarily execute if it is not a dependency of the target. BuildKit can skip unrelated stages. Thus, not seeing a stage in the log does not automatically mean the Dockerfile was misread.

## 10. Analyzing Errors from Logs

When a build fails, look for:

1. The step ID with an `ERROR` notice or non-zero exit code.
2. The stage name and operation immediately preceding the error.
3. The full command executed by BuildKit.
4. Output from child processes, such as compilers, package managers, or shells.
5. Dependent steps canceled after the error occurred.

Example:

~~~text
#8 [build 5/6] RUN npm run build
#8 0.412 > frontend@1.0.0 build
#8 0.412 > tsc && vite build
#8 2.137 src/main.ts(18,7): error TS2322: Type 'string' is not assignable to type 'number'.
#8 ERROR: process "/bin/sh -c npm run build" did not complete successfully: exit code: 2
~~~

Here:

- Step **#8** belongs to the **build** stage.
- The failing operation is **RUN npm run build**.
- The specific error comes from the TypeScript compiler in **src/main.ts**.
- Exit code 2 indicates the build process failed.

Do not read only the final line. The final line usually summarizes the failure; root-cause details reside in the command output on preceding lines.

Common error categories and how to check them:

| Error Category | Log Symptom | Troubleshooting Action |
|---|---|---|
| Build context | File not found during `COPY` | Check build context, relative paths, and `.dockerignore` |
| Base image / registry | Resolution or metadata fetch error | Check image name, tag, authentication, and registry connectivity |
| Package manager | Failed to fetch package or repository | Check DNS, proxy, mirror, and dependency versions |
| Compiler / tests | Syntax, type, or test failure | Read compiler/test output and reproduce the command |
| Filesystem permissions | Permission denied | Check `USER`, ownership, and directory permissions |
| Resource exhaustion | OOM, killed process, or timeout | Check RAM, CPU, builder limits, and task size |
| Image export | Write error or out of disk space | Check exporter, image store, and disk space |

## 11. Using --no-cache and --pull for Their Intended Purposes

Two options are frequently confused:

- **--no-cache:** disables reusing cache for standard build steps. Useful when verifying build operations that caching might hide, though it makes builds slower.
- **--pull:** requests checking or pulling a newer version of referenced base images. It is not synonymous with dropping the entire build cache.

Example:

~~~bash
docker buildx build --progress=plain --no-cache -t demo-app:debug .
~~~

Rebuild with pull:

~~~bash
docker buildx build --progress=plain --pull -t demo-app:latest .
~~~

Combine both:

~~~bash
docker buildx build --progress=plain --pull --no-cache -t demo-app:debug .
~~~

If a base image tag changed, **--pull** can cause stage inputs to change and caches depending on that base image to become invalid. If you need reproducible builds, consider pinning base images by digest and managing digest updates deliberately.

## 12. Cache Mounts, Secret Mounts, and SSH Mounts

BuildKit supports mounting resources while running a build step. These mounts speed up builds or supply sensitive information without baking it directly into the final image filesystem.

### Cache Mounts

Example with npm:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build
~~~

A cache mount stores package manager cache data in a builder-managed cache area. It can persist across builds depending on the builder and cleanup policy, but it does not become part of the image filesystem like normal `COPY` operations.

Logs may show the `RUN` step re-executing while the package manager downloads less data thanks to the cache mount. This differs from a step showing **CACHED**: a cache mount helps the command run faster, whereas `CACHED` means the entire step result was reused.

### Secret Mounts

Example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=repo_token TOKEN="$(cat /run/secrets/repo_token)" && fetch-private-dependency "$TOKEN"
~~~

Provide the secret at build time:

~~~bash
docker buildx build --secret id=repo_token,src=./repo_token.txt --progress=plain -t private-app:1.0 .
~~~

The secret is mounted temporarily for the `RUN` step. Do not print secret values to logs and do not copy secrets into the image. BuildKit prevents a secret from becoming a layer merely by being passed via a mount, though a build command can still accidentally write secrets to files or logs if designed carelessly.

### SSH Mounts

An SSH mount can provide an SSH agent or appropriate key to a step fetching dependencies from a private repository:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh git clone git@example.com:team/private-lib.git /src/private-lib
~~~

Build with SSH agent:

~~~bash
docker buildx build --ssh default --progress=plain -t app-with-private-lib .
~~~

The SSH mount provides access only during the declared step. Do not put private keys into the build context or `COPY` them into the image.

## 13. Reading Logs During CI Builds

In CI, logs must be easy to store, search, and correlate with commits. Plain mode is usually appropriate:

~~~bash
docker buildx build --progress=plain --tag registry.example.com/team/app:$GIT_COMMIT --push .
~~~

Record:

- Source code commit or revision.
- Builder and tool versions.
- Output image reference, tag, and digest.
- Non-sensitive build arguments that affect the output.
- Step ID, stage, and failing command if the build fails.
- Build duration and steps that frequently miss cache.

Do not log tokens, passwords, or secret contents. If logs could contain sensitive data, adjust commands to mask values before printing and configure CI log access permissions.

With Buildx, you can use a metadata file option to save build result details in JSON format:

~~~bash
docker buildx build --progress=plain --metadata-file build-metadata.json --tag demo-app:1.0 .
~~~

The metadata file supplements build result details; it does not replace detailed logs and should be stored as an artifact if the workflow requires traceability. Depending on the exporter and configuration, the image can be loaded into the local image store, pushed to a registry, or exported to another destination.

## 14. BuildKit Cache on Builders and Cache Sharing

Cache can reside inside a local builder, container builder, or remote builder. If you switch builders, change CI runners, or prune a builder, previous cache may no longer be available.

Buildx supports importing and exporting cache with appropriate backends. Example using registry cache:

~~~bash
docker buildx build --progress=plain --cache-from type=registry,ref=registry.example.com/team/app:buildcache --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max --tag registry.example.com/team/app:1.0 --push .
~~~

**--cache-from** declares a cache source to import. **--cache-to** specifies where to export cache. **mode=max** can save more cache results, including intermediate stages, depending on the backend. Registry cache is a build resource, not a runtime image for deployment.

When logs suddenly lose many `CACHED` lines after switching CI runners, check the active builder, `--cache-from`/`--cache-to`, registry cache permissions, and cache compatibility. Do not rush to rewrite the Dockerfile if the cause is simply that the runner lacks prior cache.

## 15. Hands-On Log Reading Workflow

Create a small Dockerfile to observe:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
WORKDIR /app
COPY message.txt /app/message.txt
RUN cat /app/message.txt
CMD ["cat", "/app/message.txt"]
~~~

Create **message.txt** in the build context with any content, then build:

~~~bash
docker buildx build --progress=plain --load -t buildkit-lab:1.0 .
~~~

Read the log and identify:

1. Which steps load the Dockerfile, `.dockerignore`, and build context?
2. Which step resolves the base image?
3. Which steps correspond to `WORKDIR`, `COPY`, and `RUN`?
4. Which steps are marked `CACHED` when rebuilding with unchanged inputs?
5. Which steps rerun when modifying `message.txt`?
6. Is there a step exporting or loading the image into the local store?

Second build:

~~~bash
docker buildx build --progress=plain --load -t buildkit-lab:1.0 .
~~~

With unchanged inputs, many steps can come from cache. Next, edit **message.txt** and rebuild. The `COPY` step loses cache and the `RUN` step depending on the file content must also re-execute. Independent or unaffected steps can still use cache.

To observe all commands re-executing, try:

~~~bash
docker buildx build --progress=plain --no-cache --load -t buildkit-lab:debug .
~~~

After practicing, you can remove the lab images:

~~~bash
docker image rm buildkit-lab:1.0 buildkit-lab:debug
~~~

## 16. Checklist for Reading Logs and Investigating Builds

When a build is slow or fails, verify:

- Which builder is active and whether it is healthy.
- Whether the build context and `.dockerignore` have the right scope.
- Whether the base image resolves and fetches metadata successfully.
- The step ID and stage name of the running or failing step.
- Which steps are marked `CACHED` and which step is the first cache miss.
- Whether independent stages can run in parallel or are waiting on dependencies.
- Command output immediately preceding `ERROR` and the exit code.
- Whether the error stems from networking, package manager, compiler, permissions, resources, or exporter.
- Whether cache from another builder or registry cache is being used.
- Whether secrets and SSH credentials are mounted properly and not printed to logs.
- Where the output image is loaded, pushed, or exported.
- Whether CI logs include commit, builder, image digest, and reproducibility info without leaking secrets.

## Conclusion

BuildKit is the build engine that parses build definitions into an LLB graph, resolves dependencies, reuses caches, and executes required steps. BuildKit logs describe progress by step ID and stage; **CACHED** indicates reused results, **DONE** indicates completed tasks, and **ERROR** must be read alongside command output and exit codes. Using **--progress=plain** makes logs easy to search in terminals and CI. Combining log reading with an understanding of builders, caching, multi-stage builds, and mounts enables operators to pinpoint where a build is waiting, why cache missed, and which step caused a failure.
