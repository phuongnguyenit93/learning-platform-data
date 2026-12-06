# Role of the Dockerfile and the Build Context Directory

To deploy the same application from a laptop to a test machine or server, a development team needs to describe **how the image is created** and **which files are allowed to participate in the build process**. Docker solves these two tasks with the **Dockerfile** and the **build context**. The Dockerfile describes the steps to create an image; the build context provides the input dataset that steps such as `COPY` or `ADD` can read. Confusing these two concepts is a common cause of "file not found" errors, slow builds, cache invalidation, and accidentally baking sensitive data into an image.

This lesson belongs to the **Dockerfile** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. A solid grasp of the relationship between the Dockerfile, the context, and Docker Engine/BuildKit is the foundation for packaging images, running containers, deploying with Compose, optimizing builds, and managing supply chain security. The examples use the Docker CLI and a Linux containers environment; on Windows, shell command entry may differ, though build context principles remain similar.

## 1. What is a Dockerfile and what problem does it solve?

A **Dockerfile** is a text file containing instructions for a build tool to create a **container image**. Instead of manually configuring a machine and remembering the steps, the development team describes inputs, build steps, and default runtime configuration in a form that can be versioned alongside source code.

Example of a very small Dockerfile:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
```

Meaning:

- `FROM` selects the base image as the starting point.
- `WORKDIR` sets the working directory for subsequent steps and the default when the container runs.
- `COPY` brings `message.txt` **from the build context** into the image filesystem.
- `CMD` sets the default command when creating/running a container from the image.

This Dockerfile does not create an image just by existing. You must instruct the builder to execute it:

```bash
docker build -t message-demo:1.0 .
```

Only then can you use the image to create a container:

```bash
docker run --rm message-demo:1.0
```

The expected output is the contents of `message.txt`, provided that the file exists in the build context and has not been excluded.

### What a Dockerfile is not

| Component | Role | Why it should not be confused with a Dockerfile |
| --- | --- | --- |
| **Dockerfile** | Recipe for building an image | Not the image itself or a running program |
| **Build context** | Set of files/data sources accessible to the builder for the build | Not the list of instructions that create the image |
| **Image** | Built artifact, containing layers and metadata | Does not change automatically when you edit the Dockerfile |
| **Container** | Instance created and run from an image | Does not automatically re-read the Dockerfile on `restart` |
| **Compose file** | Describes multiple services, build/run options, networks, and volumes | Can reference a Dockerfile, but does not replace the Dockerfile's image-building function |
| **Docker Engine** | System managing images/containers and providing the API | Can use BuildKit to build; running the image is a separate stage |

A good Dockerfile produces an image that can be managed, tested, and reproduced under controlled inputs. **A Dockerfile alone does not guarantee strictly reproducible builds**: base tags can change, dependencies fetched over the network can change, and timestamps or build scripts can be non-deterministic. Reproducibility also depends on how versions, dependencies, platforms, builders, and release workflows are pinned and controlled.

## 2. A Dockerfile describes two different groups of effects

When reading a Dockerfile, distinguish instructions that affect the **image filesystem** from instructions that mainly affect **configuration metadata**.

| Instruction | Primary meaning | When does it take effect? |
| --- | --- | --- |
| `FROM` | Selects a base image or base stage | At build time |
| `RUN` | Executes commands in the build environment and persists appropriate filesystem changes | At build time |
| `COPY` | Copies files from the context, a stage, or a builder-supported source into the image | At build time |
| `ADD` | Adds supported sources; includes capabilities such as local tar handling/URLs depending on syntax | At build time |
| `WORKDIR` | Sets the working directory; can create the directory if it does not exist | At build time and affects runtime default |
| `ENV` | Sets default environment variables in the image | At build time and when the container runs, unless overridden |
| `ARG` | Declares variables used during the build | Primarily at build time |
| `CMD` | Default command/arguments for the container | At container runtime |
| `ENTRYPOINT` | Default startup executable/command of the container | At container runtime |
| `EXPOSE` | Records metadata about ports the application expects to use | Image metadata; **does not open ports on the host** |
| `USER` | Sets the default user for applicable steps and the container | During relevant build steps and at runtime |
| `LABEL` | Attaches descriptive metadata to the image | At build time |
| `HEALTHCHECK` | Declares how to check container health | When the container runs and the Engine performs healthchecks |

Many instructions in this table are covered in depth in subsequent Dockerfile lessons. In this lesson, the key point is that **`RUN` executes in the build environment**, whereas **`CMD` and `ENTRYPOINT` determine the default command run at container runtime**. For example:

```dockerfile
FROM alpine:3.21

# Executes at build time; result is saved in the image:
RUN printf 'built\n' > /app-info.txt

# Does not run at build time; only default container configuration:
CMD ["cat", "/app-info.txt"]
```

Do not use `RUN service ... start` expecting that service to keep running when a container is created from the image. A process spawned during a build step is not a long-lived container service process.

## 3. Build context: what is the build context directory?

The **build context** is the set of input data that the client/builder supplies to the build process. When using a local directory path, the context is the **file tree starting from the specified directory**, after applying relevant exclusion rules.

Common syntax:

```bash
docker build [OPTIONS] PATH | URL | -
```

In the command:

```bash
docker build -t app:dev .
```

the trailing dot (`.`) is the **context path**, meaning the current working directory. It is neither the Dockerfile name nor a statement terminator.

Suppose the project structure is:

```text
my-app/
├── Dockerfile
├── .dockerignore
├── src/
│   └── app.py
├── requirements.txt
├── docs/
│   └── architecture.md
└── .env.local
```

If run from `my-app/`:

```bash
docker build -t my-app:dev .
```

then the **context root** is `my-app/`. `COPY src/app.py /app/app.py` reads `my-app/src/app.py`. Whether project files are sent to or requested by the builder also depends on `.dockerignore` and how BuildKit transfers data.

```mermaid
flowchart LR
    DIR["Context directory: my-app/"] --> IG["Apply .dockerignore"]
    IG --> DATA["Valid input files"]
    DF["Dockerfile: build instructions"] --> BK["BuildKit / builder"]
    DATA --> BK
    BK --> IMG["Image: layers + metadata"]
    IMG --> RUN["docker run: container"]
```

**The Dockerfile is the plan; the context is the raw material.** The same Dockerfile used with two different contexts will see different files. Conversely, one context can be built with different Dockerfiles, producing different images.

### The context is not identical to the entire host disk

Standard `COPY` commands cannot arbitrarily grab files outside the local context root. For example:

```text
workspace/
├── shared/
│   └── secret.txt
└── app/
    ├── Dockerfile
    └── src/
```

If the context is `workspace/app`, the Dockerfile cannot treat `../shared/secret.txt` as a valid local source to reach outside the context. How the builder reports errors or normalizes paths may vary, but **you must not rely on `../` to escape the context boundary**.

If you genuinely need a file from a parent directory, intentionally choose an appropriate context root (and protect it with `.dockerignore`) or use a BuildKit **named build context**. Do not widen the context to your entire home directory just as a quick fix for a `COPY` error.

## 4. Where is the Dockerfile looked up? Distinguishing `-f` from context

By convention, Docker looks for a file named `Dockerfile` at the **local context root** when running a standard command:

```bash
docker build -t demo:1.0 .
```

You can specify a different Dockerfile with `--file`/`-f`:

```bash
docker build -f docker/Dockerfile -t demo:1.0 .
```

In this example:

- `docker/Dockerfile` is the **path to the file containing build instructions**.
- `.` is the **context root path**.
- Local sources in `COPY` are resolved **from the context**, not automatically from the directory containing the Dockerfile.

Example:

```text
repo/
├── docker/
│   ├── Dockerfile
│   └── Dockerfile.dockerignore
├── src/
│   └── server.py
└── .dockerignore
```

Contents of `repo/docker/Dockerfile`:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY src/server.py ./server.py
CMD ["python", "server.py"]
```

Running from `repo/`:

```bash
docker build -f docker/Dockerfile -t repo-app:dev .
```

`COPY src/server.py ./server.py` reads `repo/src/server.py` because the context is `repo/`. If you change the command to:

```bash
docker build -f docker/Dockerfile -t repo-app:dev docker/
```

then the context becomes `repo/docker/`; at this point `src/server.py` outside the context will not be available to `COPY`, and the build may fail.

**Rule of thumb:** always read `docker build` in terms of two independent locations: **Which Dockerfile is used?** and **Which context root is provided?**

### Build context in Compose

Compose also lets you specify `build.context` and `build.dockerfile`:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile
    image: repo-app:dev
```

In Compose, a relative context path is resolved relative to the corresponding Compose/project configuration, whereas a relative Dockerfile path in the `build` block is interpreted **from the build context**. Therefore, check the resolved Compose configuration:

```bash
docker compose config
docker compose build api
```

Do not confuse `build.context` with `volumes` when the container runs: the context provides **build-time inputs**, whereas mounts provide **filesystems attached at runtime**. Editing files on the host alone does not automatically change an already-built image until you rebuild and deploy a new container if needed.

## 5. `.dockerignore`: controlling which files enter the context

A context can contain `.git`, cache files, dependency directories, logs, test data, or secrets on a developer's machine. Not all of them should participate in the build. A **`.dockerignore`** file placed at the **context root** helps exclude unnecessary paths.

Example `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
*.log
.env
.env.*
secrets
dist
```

Effects:

- Reduces the set of input files that must be inspected/sent to the builder.
- Prevents frequently changing files from invalidating cache when a Dockerfile uses `COPY . .`.
- Reduces the risk of accidentally including local credentials, logs, and unrelated artifacts in the image.
- Makes build inputs more consistent between personal machines and CI.

**Do not treat `.dockerignore` as a complete secrets management mechanism.** Anyone with permission to edit the Dockerfile or build configuration can expose data in other ways. An ignored file is not guaranteed "safe" if it is already in an old image, logs, other artifacts, or another distribution source. Build secrets should be supplied through dedicated BuildKit mechanisms.

### How patterns work

`.dockerignore` supports path patterns, `*`, `?`, `**` forms for multi-level directories, and `!` to re-include a path into the context according to matching rules. The **last matching rule** relevant to a path generally determines the outcome.

Example:

```dockerignore
*.md
!README.md
```

In a simple case, Markdown files matching the pattern are excluded, while `README.md` is included back. Patterns and paths can interact with excluded parent directories; for complex rules, verify with an actual build rather than guessing.

If a Dockerfile uses:

```dockerfile
COPY config.yaml /app/config.yaml
```

but `.dockerignore` excludes `config.yaml`, the builder cannot retrieve that file from the context as before. The error typically reports failing to calculate a checksum or failing to find the source, depending on the backend and version.

### Dockerfile-specific ignore

For projects with multiple Dockerfiles, Docker supports dedicated ignore files tied to the Dockerfile name, for example:

```text
repo/
├── .dockerignore
└── docker/
    ├── build.Dockerfile
    ├── build.Dockerfile.dockerignore
    ├── test.Dockerfile
    └── test.Dockerfile.dockerignore
```

When using `-f docker/build.Dockerfile`, the corresponding ignore file `docker/build.Dockerfile.dockerignore` takes **higher precedence** than `.dockerignore` at the context root. This is a way to narrow files for each build purpose, though you should verify the exact rules applied rather than assuming all ignore files are always merged.

Even if `.dockerignore` excludes `Dockerfile` or `.dockerignore` from the context for copying into the image, the builder still needs the files required to parse the build. That **does not mean** they are allowed to be `COPY`ed as application files if they have been excluded. Transfer details may differ between the legacy builder and BuildKit.

### Why `COPY . .` deserves careful thought

```dockerfile
WORKDIR /app
COPY . .
```

This is convenient, but it can put too many files into the image and cause a small change to invalidate the cache for subsequent steps. For well-structured applications, you can copy precisely what is needed:

```dockerfile
WORKDIR /app
COPY requirements.txt ./requirements.txt
COPY src/ ./src/
```

This is not an absolute rule: some frameworks/build tools need many files in the context. The goal is to **bring in the right inputs at the right time**, so you can control layers, caching, and sensitive data.

## 6. What happens when running `docker build`?

Modern builds are typically executed by **BuildKit** or a compatible builder. You can picture the steps as:

1. **Docker CLI identifies the sources:** the Dockerfile (default or via `-f`), the context (directory/URL/other input), tags, and build options.
2. **Applies ignore rules:** for a local context, determines which files are allowed to participate.
3. **Builder reads the Dockerfile:** parses instructions, identifies stages, required sources, variables, and dependencies.
4. **Supplies data to the builder:** BuildKit can transfer context files **on demand** without necessarily uploading every file upfront; older builders may package and send the context differently.
5. **Executes and reuses cache:** steps with valid matching cache can be reused; other steps are executed.
6. **Produces the artifact:** the image consists of layered filesystem content and configuration metadata, tagged or exported according to output settings.
7. **Consumes the image:** Docker Engine can create containers, or CI/CD can push the image to a registry.

```mermaid
sequenceDiagram
    participant Dev as User / Docker CLI
    participant Builder as BuildKit
    participant Source as Dockerfile and context
    participant Out as Image store / registry
    Dev->>Builder: docker build -f ... -t ... CONTEXT
    Builder->>Source: Read Dockerfile and required sources
    Source-->>Builder: Non-ignored files / other sources
    Builder->>Builder: Resolve dependencies, cache, RUN, COPY
    Builder->>Out: Export image layers + config
    Out-->>Dev: Image referenceable by tag/digest
```

Do not treat a build as an action that modifies an already-running container. A build can create a new image, but **the old container remains attached to the image used when it was created**. Running `docker restart` on an old container does not automatically switch it to the new image; you need an appropriate container recreation workflow or `docker compose up`.

### Where is the context sent?

The Docker CLI can run on a personal machine while the builder/daemon is on another machine (via Docker context, a Buildx builder, or a CI environment). In that case, the local context can be sent **over the network** to the builder. Treat the context file set as data that may travel to the build environment, and choose a trusted builder.

With Docker Desktop, Docker Engine/BuildKit usually runs inside a Linux environment managed by Desktop; do not assume that absolute paths in `COPY` are resolved against the macOS/Windows host filesystem. A `COPY` source from the build context is resolved within the context scope received by the builder.

## 7. Hands-on: packaging an HTTP service with a Dockerfile

This example is self-contained and uses the **Python standard library**, so it does not require installing packages over the network in the Dockerfile. The main goal is to see the Dockerfile, context, and `.dockerignore` clearly, not to build a complex web framework.

**Prerequisites:** Docker Engine/Docker Desktop running Linux containers, with permission to build and pull `python:3.12-slim`. Create a new lab directory, e.g., `dockerfile-lab/`, with the following three files.

### 7.1. Create `app.py`

```python
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"Hello from Dockerfile build context!\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

The application listens on `0.0.0.0:8080` **inside the container**, returning a text string for HTTP requests. `0.0.0.0` lets the service listen on the container's interfaces rather than only internal loopback.

### 7.2. Create `Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080

# Demo running the process under a non-root UID/GID.
USER 65532:65532

CMD ["python", "-u", "/app/app.py"]
```

Explanation:

- `FROM python:3.12-slim` uses a base image with Python; this is a mutable tag that can change with updates. Production should control versions/digests according to policy.
- `WORKDIR /app` creates/selects the working directory.
- `COPY app.py ./app.py` reads the file from the **context root** and places it at `/app/app.py` in the image.
- `ENV PYTHONDONTWRITEBYTECODE=1` avoids writing `.pyc` bytecode in the example.
- `EXPOSE 8080` is descriptive port metadata and **does not automatically publish ports to the host**.
- `USER 65532:65532` selects a non-root UID/GID; the application file must be readable by that UID.
- `CMD` uses exec form so Python is the main process, allowing cleaner signal handling than an unnecessary intermediate shell.

This is a lab service. For production use, you need to add signal/shutdown handling, healthchecks, resource controls, TLS/reverse proxy, dependency updates, observability, testing, and image policies.

### 7.3. Create `.dockerignore`

```dockerignore
.git
.venv
__pycache__
*.pyc
*.log
.env
.env.*
secrets
```

This lab does not need these files in the build context. Place `.dockerignore` **at the same level as `Dockerfile` and `app.py`** since we will use `.` as the context.

Final structure:

```text
dockerfile-lab/
├── Dockerfile
├── .dockerignore
└── app.py
```

### 7.4. Build from the context directory

Change your terminal into `dockerfile-lab/` and run:

```bash
docker build -t dockerfile-lab:v1 .
```

Depending on your CLI/builder version, you may want more detailed logs:

```bash
docker build --progress=plain -t dockerfile-lab:v1 .
```

Observe the `FROM`, `WORKDIR`, `COPY`, `ENV`, `USER`, and `CMD` steps. BuildKit may display steps as a graph, cache hits, or coalesce some operations; do not assume every Dockerfile line produces a large filesystem layer.

### 7.5. Inspect the image and run a container

```bash
docker image inspect --format \
  'id={{.Id}} user={{.Config.User}} cmd={{json .Config.Cmd}}' \
  dockerfile-lab:v1

docker run -d --rm \
  --name dockerfile-lab \
  -p 127.0.0.1:8080:8080 \
  dockerfile-lab:v1
```

From a machine accessing the Engine with the corresponding host port (in this example, a local Engine):

```bash
curl http://127.0.0.1:8080/
docker logs dockerfile-lab
```

Expected HTTP output:

```text
Hello from Dockerfile build context!
```

`-p 127.0.0.1:8080:8080` publishes the port **only to host loopback** in supported configurations, avoiding unintentionally exposing it on all interfaces. If host port 8080 is already in use, choose another host port, such as `18080:8080`, and update the test URL. If the Docker CLI is connected to a **remote** Engine, the published port belongs to the **host running the Engine**, not automatically on your laptop.

Stop the test container:

```bash
docker stop dockerfile-lab
```

Because the container was created with `--rm`, Docker automatically removes the container object when it exits normally. The `dockerfile-lab:v1` image remains until you intentionally remove it.

### 7.6. Experimenting with the wrong context and fixing it

Suppose your terminal is in the **parent directory** of `dockerfile-lab/` and you run:

```bash
docker build -f dockerfile-lab/Dockerfile \
  -t dockerfile-lab:parent .
```

Here, the context is the **parent directory**. `COPY app.py ./app.py` looks for `app.py` at the parent context root, not automatically next to the Dockerfile; the build may fail or, worse, pick up a different `app.py` that happens to exist in the parent directory.

The right way when standing in the parent directory:

```bash
docker build -f dockerfile-lab/Dockerfile \
  -t dockerfile-lab:correct dockerfile-lab/
```

Now the context root is `dockerfile-lab/`, and `COPY app.py` points to the right file. Conclusion: **`-f` selects where to read the Dockerfile; the trailing context argument selects where to read source files for `COPY`**.

To clean up the lab images when no longer needed:

```bash
docker image rm dockerfile-lab:v1 dockerfile-lab:correct
```

Only delete tags that were actually created; if a test build failed and the tag does not exist, do not force-delete.

## 8. Dockerfile, context, and BuildKit's caching mechanism

An important goal when designing a Dockerfile is to **reduce the amount of data sent** and **reduce the number of steps that must re-run** when code changes.

Suppose a Node.js application has a `package-lock.json`. The following Dockerfile is organized by how frequently inputs change:

```dockerfile
FROM node:22-alpine
WORKDIR /app

# Dependencies usually change less often than source code:
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Copy only the required application code after installing dependencies:
COPY src/ ./src/

CMD ["node", "src/server.js"]
```

If you only edit `src/server.js`, the `COPY package.json package-lock.json` and `RUN npm ci` steps can be served from cache, provided the cache key and relevant dependencies have not changed. Putting `COPY . .` before `RUN npm ci` can cause many unrelated files to re-trigger the package installation step.

`.dockerignore` helps protect the cache from clutter like `.git`, logs, test outputs, or a developer machine's `node_modules`. However, **BuildKit cache does not depend solely on line text**: the builder also considers input data and relevant build options; unstable network sources, mutable tags, or timestamp-generating scripts can still make results hard to reproduce.

### Image layers differ from the context directory

Once `COPY src/ ./src/` completes, the copied content becomes part of the image filesystem created by the builder. Files that are **not `COPY`/`ADD`ed or not used to generate outputs** do not automatically become files in the image just because they are present in the build context.

The converse is also critical: just because a file does not appear in the final filesystem does not mean it was never written to an earlier layer. For instance, creating a secret in one `RUN` and running `rm` in a subsequent `RUN` still risks leaving traces in the earlier layer. Build design must protect the **context, build commands, cache, and final artifact**, not only the directory tree of the running container.

### Build context is not build cache

| Concept | Function | Lifecycle |
| --- | --- | --- |
| **Build context** | Input data for a single build | Determined by context source and ignore rules |
| **Build cache** | Intermediate results reusable across builds | Managed by BuildKit/builder |
| **Image layers** | Filesystem changes that compose an image | Exist per artifact references in store/registry |
| **Container writable layer** | Filesystem changes of a running/stopped container | Usually deleted along with the container |
| **Named volume / bind mount** | Runtime data outside the default writable layer | Has its own lifecycle per Docker/host |

Do not use `docker builder prune` or `docker system prune` as a "quick fix" for context errors. Those commands can clear large amounts of shared cache/resources; first identify the context root, ignore rules, and source paths.

## 9. Not every context is a local directory

We commonly use `docker build .`, but Docker/BuildKit also supports other context sources depending on the builder and version.

### 9.1. Git repository as context

An example public Git URL:

```bash
docker build -t app-from-git:dev \
  https://github.com/example/example-repo.git
```

The address above is illustrative; it is not guaranteed to be an existing repository. The builder fetches Git source content as the context via supported mechanisms and can select a ref/subdirectory with compatible syntax. For private repositories, use appropriate Git authentication (typically an SSH agent/token passed via a secure mechanism), and do not put credentials in committed URLs or regular `ARG`s.

With a Git context, handling of `.git` and Git metadata may differ from a local directory context. Some BuildKit configurations do not retain `.git` in the build context by default; do not assume you can `COPY .git` into the image simply because the source is Git.

### 9.2. Remote tarball or tar from stdin

The builder can also support a tar archive from a URL as the context. In this mode, the data source may be downloaded or extracted on the **builder machine**, rather than read identically to how the CLI reads a local directory.

With a tar archive supplied via stdin, the command looks like:

```bash
docker build -t from-tar:dev - < context.tar.gz
```

The command above illustrates redirection syntax in a Bash-style shell; PowerShell 5.1 handles stdin differently. The archive must contain the Dockerfile and required sources in a structure suitable for the build. Never feed a tar from an untrusted source and blindly trust the `RUN` steps inside it.

### 9.3. Dockerfile from stdin without a filesystem context

A text Dockerfile provided via stdin can be built in **no-filesystem-context** mode:

```bash
docker build -t no-context:demo - < Dockerfile
```

When only text Dockerfile data is supplied without a directory/tar context, `COPY local-file ...` cannot read local project files. Only sources explicitly supported by the builder (such as `COPY --from` from a stage or a declared named context) can be used appropriately.

Therefore, when `COPY` fails in a build using `-` as the context, first ask: **was the builder actually given a filesystem context containing that file?**

### 9.4. Named build contexts

With supported BuildKit/Buildx, you can provide multiple named data sources:

```bash
docker buildx build \
  --build-context shared=./shared \
  -f app/Dockerfile \
  -t multi-context:dev \
  ./app
```

The Dockerfile can reference the named context, for example:

```dockerfile
FROM alpine:3.21
COPY --from=shared /config/app.conf /etc/app.conf
```

This example assumes `./shared/config/app.conf` actually exists in the `shared` named context. This is a **mechanism to explicitly declare additional build sources**, not a workaround for `COPY ../` to arbitrarily read filesystems outside the context. Design appropriate permissions and `.dockerignore`/input rules for each source.

## 10. Build context and supply chain security

Choosing a context is a **security and performance** decision, not just Docker CLI syntax.

### Do not expose sensitive information

File types that typically need to be excluded from the context or protected through other workflows:

- `.env`, configuration files containing passwords, tokens, private keys, or developer credentials.
- `.git` and history/metadata unnecessary for the artifact.
- `.ssh`, kubeconfig data, cloud credentials, or registry auth files.
- Logs, crash dumps, database exports, backups, and customer data.
- Host dependency directories or build outputs that do not belong in the image.

`.dockerignore` helps reduce risk, but is not a standalone access control mechanism. If a secret has already been `COPY`ed into an image, `RUN rm ...` in a later layer does not guarantee it disappears from previously written layers. You must **revoke/rotate** the exposed secret and release a clean image.

### Use BuildKit secrets instead of embedding tokens in the build

Example BuildKit syntax for a step that needs a secret:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

One way to pass the secret from a machine authorized to build:

```bash
docker build \
  --secret id=build_token,src=/secure/path/token.txt \
  -t secret-check:demo .
```

This is an example of the **secret-supplying mechanism**, not a recommendation to run directly with the placeholder path `/secure/path/token.txt`. A secret mount is temporarily provided to the `RUN` step and is not automatically committed into image layers; however, build commands can still leak the value if they intentionally write the secret to files, logs, or untrusted networks.

`ARG` and `ENV` are not designed as secure secret stores. Using named contexts/remote builders likewise does not replace credential controls and trust in the build machine.

### Ensure image and dependency provenance

Alongside context controls, a pipeline should:

1. Use base images from approved registries/sources, manage updates, and consider digest pinning.
2. Lock dependency versions with lockfiles or an equivalent mechanism.
3. Use `.dockerignore` and `COPY` only necessary sources.
4. Use multi-stage builds when separating toolchains from the final runtime image.
5. Scan images, generate SBOMs/provenance, and verify signatures per policy.
6. Record the Dockerfile revision, builder, platform, and published image digest.
7. Verify that the running image actually matches the approved artifact, not just a mutable tag.

This connects the Dockerfile/build context directly to the module's supply chain security goals: build outputs must have **traceable inputs**, **minimal superfluous data**, and **verifiable deployed images**.

## 11. Common errors and how to handle them

| Symptom | Likely cause | How to verify/fix |
| --- | --- | --- |
| `COPY ...` reports file not found or failed to calculate checksum | File is outside context, wrong path, or excluded by `.dockerignore` | Check trailing argument of `docker build`, `-f`, directory tree, and ignore rules |
| `COPY src/ ...` works on laptop but fails in CI | CI runs from another directory, different checkout, or missing files | Intentionally print working dir/context; check source checkout |
| `COPY ../shared/...` cannot fetch file | Source is outside the local context root | Choose a wider controlled context or a named context |
| Build is very slow at context loading step | Context is too large or has many unrelated files | Inspect build logs, add `.dockerignore`, narrow context |
| Editing a small file forces `RUN npm ci` to re-run | `COPY` order alters inputs/cache | Copy lockfile/dependencies first, code afterward |
| Unusually large image | `COPY . .` pulls junk files into image, or multiple layers contain temp data | Check `.dockerignore`, `docker history`, image contents |
| Build succeeds but application does not run | `RUN`/`CMD` timing confusion, wrong runtime command, or missing dependencies | `docker run`, `docker logs`, inspect `Config.Cmd`/`Entrypoint` |
| Edited Dockerfile but container still uses old logic | Haven't built new image or recreated container | Compare image IDs, rebuild, recreate service/container |
| Port 8080 unreachable from host | `EXPOSE` does not publish ports, wrong bind/listener, firewall, or remote Docker context | Check `-p`, `docker port`, network, endpoint |
| `.dockerignore` does not block file as expected | Pattern/negation or Dockerfile-specific ignore differs from root | Check ignore file name and active rules |
| Git context build cannot find `.git` | BuildKit may not keep Git metadata by default | Use supported revision/provenance passing mechanisms |
| Image works on this machine but has architecture error on another | Different base/build target platform or dependencies | Specify OS/architecture, use multi-platform builds when appropriate |
| Build needs token but fails or leaks secret | Embedded via `ARG`/`ENV`, `COPY`, or builder didn't receive secret | Use BuildKit secret/SSH mounts and revoke if exposed |
| `docker build -f ... .` builds wrong image | Assumed context was the directory containing Dockerfile | Confirm two separate paths: `-f` and trailing context |

### Sequential diagnostic workflow

When Docker build reports an error about source files, ask four questions:

1. **Which directory did I run the command from?** Where does `.` currently point?
2. **Where is the Dockerfile read from?** Is `-f` or Compose config used?
3. **What does the context file set contain?** Is the file to `COPY` under the context root and not ignored?
4. **Which data is the builder using?** Is it remote BuildKit, Git context, tar context, or named context?

Only after verifying all four questions should you change `COPY` paths or widen the context. Never fix errors by deleting `.dockerignore` and dumping the entire repository/home directory into the build indiscriminately.

## 12. Best practices checklist

| Check | Reason |
| --- | --- |
| Clearly define the context root for each `docker build`/Compose service | Avoids `COPY`ing the wrong sources |
| Select Dockerfile with `-f` or `build.dockerfile` when variants exist | Keeps build configuration transparent |
| Place `.dockerignore` properly and check Dockerfile-specific ignore if present | Shrinks context and avoids leaking files |
| Prefer `COPY`ing only necessary parts | Keeps images lean and cache stable |
| Distinguish build-time `RUN` from runtime `CMD`/`ENTRYPOINT` | Prevents wrong expectations about running processes |
| Do not use `ARG`, `ENV`, `COPY` to store credentials | Reduces secret exposure in layers/metadata |
| Pin/check base and dependency versions, record digest at release | Improves reproducibility and traceability |
| Build and test-run the image in an appropriate environment | Catches errors that only surface at runtime |
| Use a non-root user and appropriate runtime controls | Reduces privileges for the workload |
| Monitor cache, image size, and final artifact contents | Spots junk files or redundant build steps |
| Verify Docker context/Engine/builder when working remotely | Avoids sending data to the wrong builder or deploying to the wrong environment |
| Recreate containers after image/config changes | Old containers do not automatically adopt new images |

## 13. Self-check questions

1. What need does a Dockerfile solve, and why is it not synonymous with an image or a container?
2. What does the `.` in `docker build -t app:dev .` mean?
3. When running `docker build -f docker/Dockerfile .`, where does `COPY src/app.py /app/` read from?
4. Why is `COPY ../secret.txt /app/` not a valid way to grab arbitrary files outside the context?
5. How does `.dockerignore` help performance/caching and reduce security risk?
6. If `.dockerignore` excludes `config.yaml`, what can happen when the Dockerfile uses `COPY config.yaml`?
7. How do `RUN` and `CMD` differ in execution timing?
8. Why is `EXPOSE 8080` not enough for a browser on the host to reach the application?
9. Why might simply editing the Dockerfile and running `docker restart` on an old container fail to apply the changes?
10. How does placing the lockfile in a separate `COPY` step before copying source code help caching?
11. Does BuildKit necessarily send the entire context to the builder before every build step?
12. Do files in the context automatically appear in the final image filesystem if the Dockerfile never uses them?
13. Is `.dockerignore` sufficient for managing secrets during the build? When are BuildKit secrets needed?
14. When a Compose service uses `build.context` and `build.dockerfile`, what do these two fields mean?
15. What are Git, tar archive, or stdin build contexts? When does `COPY` of local files not work?
16. What scenario does a named build context solve without relying on `../` paths?
17. Which inputs outside the Dockerfile can cause the same recipe to yield different images?
18. Before deploying an image to production, what should be verified regarding sources, digests, platforms, and secrets?

**Remember:** **A Dockerfile describes how to create an image; the build context determines the files/data sources the builder is permitted to use.** `-f` chooses the Dockerfile, while the trailing path/URL of `docker build` chooses the context. Local `COPY` reads sources relative to the **context root**, not the Dockerfile's location; `.dockerignore` restricts input data; BuildKit can optimize data transfer and caching, but does not replace secure input design. Understanding these boundaries yields faster builds, better reproducibility, and lower risk when deploying with Docker.
