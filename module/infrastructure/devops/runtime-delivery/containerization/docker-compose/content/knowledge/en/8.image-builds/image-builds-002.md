# Distinguishing the Dockerfile Path from the Scope of Files Sent to the Build

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish the **Dockerfile path** from the **build context** when Docker Compose builds an image.
- Explain accurately how Compose interprets `build.context`, `build.dockerfile`, and the short syntax `build: ./path`.
- Predict which files are permitted in `COPY`/`ADD`, even when the Dockerfile resides outside the build context directory.
- Use `.dockerignore` and Dockerfile-specific ignore files to restrict build inputs and avoid sending redundant or sensitive data.
- Create two successful build configurations and one intentional failure scenario, then diagnose them using `docker compose config`, `docker compose build`, and BuildKit logs.
- Apply the same principles across multi-service projects, developer machines, CI, and builds from Git repositories.

This lesson belongs to the **Image Builds** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module uses Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration testing stacks; and manage dependencies, secrets, persistent data, and operational errors. To make a stack reproducible, you must know **which files Docker used to create the image**. This is the bridge between source code and running containers.

## 1. Two Non-Interchangeable Concepts

When building an image, Docker requires two inputs with distinct roles:

1. **Dockerfile**: text file containing image creation instructions such as `FROM`, `RUN`, `COPY`, `WORKDIR`, and `CMD`. It specifies **what to do**.
2. **Build context**: the set of files and directories the builder is permitted to reference when performing filesystem source operations such as `COPY` and `ADD`. It defines **where data can be taken from**.

A simple diagram:

```text
Repository directory
|
+-- compose.yaml  ------> build.context: .
|                          |          |
+-- docker/                |          +--> Set of files the builder can use from context
|   +-- app.Dockerfile ----+----> build.dockerfile: docker/app.Dockerfile
|
+-- app/
    +-- message.txt ------> COPY app/message.txt /opt/demo/message.txt
```

Key point: **The Dockerfile can reside in a subdirectory or even outside the build context**, yet source paths for `COPY`/`ADD` are still resolved from the **build context root**, not from the directory containing the Dockerfile.

| Question | Responsible Component | Example |
| --- | --- | --- |
| Which file supplies `FROM`, `COPY`, `RUN` instructions? | `build.dockerfile` | `docker/app.Dockerfile` |
| Which local files can be referenced during the build? | `build.context` | `.`, i.e., the project directory |
| Where does `COPY app/message.txt ...` look for its source? | Build context root | `<context>/app/message.txt` |
| Which files are excluded from the context? | Active `.dockerignore` | `**/node_modules`, `**/.env` |
| Which directory inside the image do `RUN` or `COPY` write to? | `WORKDIR` and destination path in the Dockerfile | `/opt/demo` |

**Core misconception:** assuming "the Dockerfile is in `docker/`, so `COPY ./app` will look in `docker/app`." That is wrong if `build.context` is the repository root; `COPY` will look in `<repository>/app`.

## 2. `build` Syntax in Docker Compose

The Compose Build Specification supports both short and long forms.

### 2.1. Short Form: `build: ./app`

```yaml
services:
  api:
    build: ./app
    image: local/api:dev
```

Here:

- `./app` is the **build context**, resolved relative to the directory containing the Compose file in a standard single-file setup.
- Because no other Dockerfile is specified, the builder looks for a file with the default name `Dockerfile` at the **context root** `./app/Dockerfile`.
- `image: local/api:dev` is the name/tag assigned to the built image; it **does not** determine the scope of files available to `COPY`.

If `./app/Dockerfile` does not exist, the build command will fail even if a Dockerfile exists elsewhere in the repository.

### 2.2. Long Form: Selecting Context and Dockerfile Independently

```yaml
services:
  api:
    image: local/api:dev
    build:
      context: .
      dockerfile: docker/api.Dockerfile
```

Assuming `compose.yaml` is at the repository root:

- `context: .` sets the entire repository directory as the **context root**.
- `dockerfile: docker/api.Dockerfile` selects the file at `<repository>/docker/api.Dockerfile`.
- Inside the Dockerfile, `COPY app/src/ /opt/app/src/` reads `<repository>/app/src`, **not** `<repository>/docker/app/src`.

Another valid form:

```yaml
services:
  api:
    build:
      context: ./app
      dockerfile: ../docker/api.Dockerfile
```

In this example:

- The context has been narrowed to `<repository>/app`.
- `../docker/api.Dockerfile` is resolved **relative to the context** (`<repository>/app`), allowing it to point to the Dockerfile in `<repository>/docker`.
- `COPY src/ /opt/app/src/` now reads `<repository>/app/src`.
- `COPY app/src/ /opt/app/src/` would now usually be wrong because it looks for `<repository>/app/app/src`.

**No contradiction:** The Dockerfile is supplied separately as the build definition even when outside the context. That **does not grant `COPY` permission** to access all directories surrounding the Dockerfile.

Reference: [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/).

### 2.3. Relative Path Rules

| Field or Command | Where Is the Relative Path Resolved From? |
| --- | --- |
| `build: ./app` | The directory containing the Compose file, or the project base directory according to merge options. |
| `build.context: ./app` | The corresponding Compose/project directory. |
| `build.dockerfile: ../docker/api.Dockerfile` | **The build context directory**, not by default from the directory containing `compose.yaml`. |
| `COPY src/file.txt /app/file.txt` in Dockerfile | **The build context root**, not the directory containing the Dockerfile. |
| `RUN cd /app && ...` | Filesystem **inside the build step**, governed by `WORKDIR`/shell; does not change how `COPY` locates host sources. |
| `docker build -f docker/api.Dockerfile .` | `-f` selects the Dockerfile; the trailing `.` selects the context. |

When Compose uses **multiple files via `-f`**, relative paths in the merged model are resolved relative to the **first Compose file** (unless the project directory is explicitly overridden). Placing an override file in a `deploy/` directory does not cause `build.context: ./app` to switch to `deploy/app`.

Example:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

With the base file at the repository root, `build.context: ./app` in the override still resolves relative to the repository root in the merged model. Use `docker compose ... config` to verify the effective paths.

Documentation: [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/).

## 3. What Do `COPY` and `ADD` See?

### 3.1. Dockerfile Sources Are Resolved from the Context

Suppose:

```text
demo/
├── compose.yaml
├── docker/
│   └── Dockerfile
└── app/
    ├── main.py
    └── requirements.txt
```

Compose:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile
```

Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /opt/app
COPY app/requirements.txt ./requirements.txt
COPY app/main.py ./main.py
CMD ["python", "main.py"]
```

Because the context is `demo/`, `COPY app/main.py` references `demo/app/main.py` even though the Dockerfile lives in `demo/docker/`. `WORKDIR /opt/app` only sets the **destination path** inside the image for instructions using relative destinations.

### 3.2. You Cannot Use `COPY ../` to Access Files Outside the Context

Consider:

```text
workspace/
├── shared/
│   └── settings.json
└── api/
    ├── Dockerfile
    └── main.py
```

If the context is `workspace/api` and the Dockerfile specifies:

```dockerfile
COPY ../shared/settings.json /opt/app/settings.json
```

using `../` **does not grant permission to escape the context**. With modern BuildKit, `../` segments going above the context root may be stripped during source path normalization; it will attempt to locate the remaining path **inside the context** and typically report a missing file. Legacy builders may report `forbidden path outside the build context`. In neither case can the builder read `workspace/shared/settings.json`.

The fix depends on your project architecture:

- **Expand the context** to `workspace/` and use `COPY shared/settings.json ...`, paired with a proper `.dockerignore`.
- Or use a **named additional build context** to expose `shared/` separately to a builder that supports that feature, without widening the entire primary context.
- If the data is a secret, **do not** bake secrets into the image via `COPY`; use BuildKit build secrets/secret mounts when sensitive data is required during the build.

### 3.3. Do Not Confuse `COPY --from` with Sources in the Primary Context

In a multi-stage Dockerfile:

```dockerfile
FROM alpine:3.20 AS prepare
RUN mkdir -p /artifact && echo ready > /artifact/status.txt

FROM alpine:3.20
COPY --from=prepare /artifact/status.txt /status.txt
CMD ["cat", "/status.txt"]
```

`COPY --from=prepare` copies from the **`prepare` stage** (the filesystem of that build stage), not from a host directory inside the primary context. With named additional contexts, `COPY --from=<name>` can copy from the supplied additional context; both must be distinguished from a normal `COPY source ...`.

## 4. `.dockerignore`: Limiting Context Contents

If the build context is the repository root, the directory may contain source code, dependency caches, logs, `.env` files, or data that must not enter the image. **`.dockerignore`** is the mechanism that excludes matching paths from the **build context sent to or used by the builder**.

An example placed at the **build context root**:

```text
repo/
├── .dockerignore
├── compose.yaml
├── docker/
│   └── api.Dockerfile
├── app/
│   └── src/
├── .git/
└── tmp/
```

Contents of `.dockerignore`:

```dockerignore
# Repository metadata, caches, and generated files
.git
**/node_modules
**/__pycache__
**/*.pyc
**/*.log
tmp/

# Keep secret sources out of the build context
**/.env
**/.env.*
**/secrets/
```

Effects:

- Reduces the set of files sent to or exposed to the builder, especially helpful with remote builders and large repositories.
- Prevents `COPY . .` from accidentally embedding caches, development files, or sensitive data into image layers.
- Keeps build caches and results less affected by unrelated file changes.

**However, `.dockerignore` does not make an already exposed secret safe.** If a secret has ever been added to an image layer or build log, handle that secret exposure separately. For sensitive data needed at build time, prefer secret mounts; for data needed when containers run, use Compose `secrets` or an appropriate secret management system.

### 4.1. `.dockerignore` Is Located Relative to the Context, Not the Compose File

If you switch from:

```yaml
build:
  context: .
  dockerfile: docker/api.Dockerfile
```

to:

```yaml
build:
  context: ./app
  dockerfile: ../docker/api.Dockerfile
```

then the default ignore file is looked up at **`app/.dockerignore`**, no longer defaulting to `repo/.dockerignore`. Changing the context can alter both the set of files accessible to `COPY` **and** the active exclusion rules. Therefore, always check the ignore file location before narrowing or expanding the context.

### 4.2. Dockerfile-Specific Ignore Files

Docker supports an ignore file **in the same directory as the Dockerfile**, named by convention:

```text
repo/
├── .dockerignore
└── docker/
    ├── api.Dockerfile
    ├── api.Dockerfile.dockerignore
    ├── test.Dockerfile
    └── test.Dockerfile.dockerignore
```

If the build uses `docker/api.Dockerfile`, the dedicated ignore file is `docker/api.Dockerfile.dockerignore`. **When both a Dockerfile-specific ignore file and a `.dockerignore` at the context root exist, the Dockerfile-specific file takes precedence.** Do not assume the two rule sets are merged additively: repeat any necessary protective patterns in the dedicated file.

Example `docker/api.Dockerfile.dockerignore`:

```dockerignore
.git
**/node_modules
**/.env
**/.env.*
**/secrets/
**/*.log
```

This is especially useful when sharing the same repository context to build separate Dockerfiles for development, testing, and production, each needing its own file subset.

### 4.3. `.dockerignore` Is Not `.gitignore`

- `.gitignore` determines which files Git ignores by default when tracking changes; it **does not automatically** exclude those files from the Docker build context.
- `.dockerignore` determines which paths are excluded from the Docker build inputs; it **does not automatically** cause Git to ignore those files.
- Configure **both** appropriately for your workflow. Do not commit secrets, and do not let them enter the build context.

Patterns in `.dockerignore` can use wildcards `*`, `**`, and negation rules starting with `!`. Rule order matters: the last line matching a path determines whether that path is kept or excluded. For example:

```dockerignore
**/*.md
!README.md
```

excludes Markdown files matching the pattern while retaining `README.md` via the exception rule. When using complex patterns, verify with an actual build to ensure essential files are not inadvertently excluded.

Reference: [Docker Docs — Build context, .dockerignore section](https://docs.docker.com/build/concepts/context/#dockerignore-files).

## 5. Lab Exercise: Dockerfile Elsewhere While `COPY` Still Follows the Context

This lab builds a tiny image that only reads a text file. You can run it in a separate directory with no network or database required when the container runs; the first build may need to pull the Alpine base image from the registry.

### 5.1. Prepare the Directory Structure

Create the `compose-context-lab` directory:

```text
compose-context-lab/
├── compose.yaml
├── .dockerignore
├── app/
│   └── message.txt
└── docker/
    └── demo.Dockerfile
```

File `app/message.txt`:

```text
Hello from the build context!
```

File `docker/demo.Dockerfile`:

```dockerfile
FROM alpine:3.20
WORKDIR /opt/demo
COPY app/message.txt ./message.txt
CMD ["cat", "/opt/demo/message.txt"]
```

File `.dockerignore` at the **repository root**:

```dockerignore
.git
**/.env
**/.env.*
**/node_modules
**/*.log
```

File `compose.yaml`:

```yaml
name: context-lab

services:
  demo:
    image: local/context-lab:dev
    build:
      context: .
      dockerfile: docker/demo.Dockerfile
```

**Reading the configuration:**

- `build.context: .` = `compose-context-lab/`, so `app/message.txt` is inside the context.
- `build.dockerfile: docker/demo.Dockerfile` specifies the Dockerfile location.
- `COPY app/message.txt` resolves to `compose-context-lab/app/message.txt` and succeeds.
- `WORKDIR /opt/demo` is the location inside the image; it does not make Docker look for `COPY` sources in `docker/` or `/opt/demo` on the host.

### 5.2. Verify Before Building

Open a terminal in the `compose-context-lab` directory:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config
```

`config --quiet` only validates syntax and whether Compose can resolve the model; **it does not verify every file required by `COPY` instructions**, because Dockerfile instructions are only executed during the build step. `config` lets you inspect the normalized build context path; avoid posting output containing interpolated secret variables to public logs.

### 5.3. Build and Run Successfully

```bash
docker compose build demo
docker compose run --rm demo
```

Expected container output:

```text
Hello from the build context!
```

`docker compose build demo` uses the build configuration of service `demo` and creates an image tagged `local/context-lab:dev`. `docker compose run --rm demo` creates a container to execute `CMD` and removes that container when finished; the built image remains on the machine.

Depending on your Compose version, to see detailed BuildKit steps you can run:

```bash
docker compose --progress plain build demo
```

You will observe reading the Dockerfile, applying ignore rules, pulling the base image, and executing `COPY`. Build logs across different BuildKit versions may report transferred context sizes with different optimizations; **do not rely solely on the byte count in logs as complete proof of every file eligible for `COPY`**.

### 5.4. Intentionally Narrow the Context to Observe the Error

Keep `docker/demo.Dockerfile` unchanged and modify only `compose.yaml`:

```yaml
name: context-lab

services:
  demo:
    image: local/context-lab:dev
    build:
      context: ./app
      dockerfile: ../docker/demo.Dockerfile
```

Now:

- The context root is `compose-context-lab/app/`.
- The Dockerfile is still `compose-context-lab/docker/demo.Dockerfile` because `../docker/demo.Dockerfile` is resolved **from the context root**.
- However, `COPY app/message.txt ...` looks for **`app/app/message.txt`** under the new context, where no such file exists.

Run:

```bash
docker compose config --quiet
docker compose build demo
```

Expect `config --quiet` to still succeed because the YAML is valid, while **`build` fails** at the `COPY` step. The exact error message varies by Docker/BuildKit version and may mention `not found`, `failed to compute cache key`, or `failed to calculate checksum`.

**Takeaway:** The Dockerfile is still read despite being outside the context, yet the file to `COPY` does not exist at the path requested by the Dockerfile inside the current context. This is a **source scope** error, not a "Dockerfile not found" error.

### 5.5. Fix the Error While Keeping the Context Narrow

Add a new Dockerfile: `docker/demo-from-app.Dockerfile`.

```dockerfile
FROM alpine:3.20
WORKDIR /opt/demo
COPY message.txt ./message.txt
CMD ["cat", "/opt/demo/message.txt"]
```

Update `compose.yaml`:

```yaml
name: context-lab

services:
  demo:
    image: local/context-lab:dev
    build:
      context: ./app
      dockerfile: ../docker/demo-from-app.Dockerfile
```

Run:

```bash
docker compose build demo
docker compose run --rm demo
```

This time `COPY message.txt` finds **`compose-context-lab/app/message.txt`** and succeeds because that file is **at the root of the `./app` context**.

After narrowing the context, if you need to exclude sensitive files or caches inside `app/`, create `app/.dockerignore` with appropriate rules; the `.dockerignore` at the root of `compose-context-lab` is no longer the default ignore file for this context.

### 5.6. Extra Check: File Exists in Directory but Is Ignored

Revert to the initial configuration (`context: .`, `dockerfile: docker/demo.Dockerfile`). Add a file `app/debug.log` and ensure `**/*.log` is in `.dockerignore`.

If you temporarily add the line:

```dockerfile
COPY app/debug.log /opt/demo/debug.log
```

to `docker/demo.Dockerfile`, the build may fail at `COPY` even though `app/debug.log` **exists on disk**. The reason is that `.dockerignore` excluded it from the context.

Restore the Dockerfile after the test. Conclusion: **a file is permitted in `COPY` only when it is within the context scope and not excluded by the active ignore rules**.

### 5.7. Clean Up Lab Resources

```bash
docker compose down
```

This command cleans up containers and networks belonging to the active project, while typically **keeping the built images**. `docker compose run --rm` already removed the one-off container. This lab declares no named volumes, so there is no persistent data requiring `down -v`. If you want to delete the test image, verify it is not used by another project before intentionally removing it.

## 6. Using Direct `docker build` Commands for Comparison

Compose still relies on Docker's core build concepts. Inside `compose-context-lab` **before narrowing the context**, the equivalent command for the two main inputs is:

```bash
docker build -f docker/demo.Dockerfile -t local/context-lab:dev .
```

Breakdown:

- `-f docker/demo.Dockerfile` specifies the Dockerfile path.
- `-t local/context-lab:dev` sets the image tag without changing the context.
- The **trailing `.`** specifies the build context location.

Another example:

```bash
docker build \
  -f docker/demo-from-app.Dockerfile \
  -t local/context-lab:app \
  ./app
```

The context is now `./app`, so the new Dockerfile uses `COPY message.txt ...`.

**Note on `-f` path differences vs. Compose `build.dockerfile`:** When running `docker build -f ... ./app`, the `-f` path is interpreted by the Docker CLI relative to the working directory; by contrast, Compose's `build.dockerfile` is resolved **relative to the build context** per the Compose Build Specification. Do not copy a `../docker/...` value from YAML straight to the `-f` flag assuming they resolve identically.

The `./app` path in the example is a **filesystem build context**. Docker can also accept a Git URL, an archive, or stdin as a context; each type has a different accessible file scope. Do not assume that passing a Dockerfile via stdin automatically grants access to all local files.

## 7. Advanced: Sharing Code Without Expanding the Entire Context

In multi-service projects, backend and frontend sometimes share a `shared/` directory:

```text
repo/
├── compose.yaml
├── api/
│   └── Dockerfile
├── web/
│   └── Dockerfile
└── shared/
    └── build-info.txt
```

There are two common approaches:

**Approach 1: Use the repository root as the context.**

```yaml
services:
  api:
    build:
      context: .
      dockerfile: api/Dockerfile

  web:
    build:
      context: .
      dockerfile: web/Dockerfile
```

Inside each Dockerfile, `COPY shared/build-info.txt ...` can access the shared resource. The trade-off is a broader context; proper `.dockerignore` rules are needed, and unnecessary sensitive resources must be kept out of the build inputs.

**Approach 2: Use `additional_contexts` with a supporting builder.**

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      additional_contexts:
        common: ./shared
```

The `api/Dockerfile` can use:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
COPY --from=common /build-info.txt /etc/app/build-info.txt
CMD ["cat", "/etc/app/build-info.txt"]
```

`common` is a **named build context**, separate from `./api`. `COPY --from=common` reads from the designated context rather than `../shared` inside the primary context. Docker Compose supports declaring `additional_contexts`, though exact handling depends on the builder/BuildKit version; verify `docker compose build` in your actual environment. If the builder does not support it, Compose may warn that additional contexts are unused.

Do not use `additional_contexts` as a way to pass passwords, tokens, or private keys into an image. When a build needs credentials to access a private registry or fetch dependencies, refer to [Build secrets](https://docs.docker.com/build/building/secrets/) and your CI security policies.

Reference: [Compose Build Specification — additional_contexts](https://docs.docker.com/reference/compose-file/build/#additional_contexts).

## 8. Security, Performance, and Reproducibility Considerations

### 8.1. Larger Contexts Are Harder to Control

A repository may contain `.git`, dependency caches, test fixtures, build outputs, reports, `.env` files, and data not needed for the image. Choosing `context: .` is simple, yet it widens the set of files accessible to the builder, slows things down, and increases the risk of accidentally copying sensitive files into the image via `COPY . .`.

Better practices:

1. Choose the **smallest context** that still contains every file needed for the build.
2. Separate Dockerfiles by purpose when building multiple image types.
3. Explicitly define `.dockerignore` or Dockerfile-specific ignore files.
4. Only `COPY` the required paths instead of always using `COPY . .`.
5. Inspect the resulting image and build logs before releasing.

BuildKit can optimize data transfer and caching; the byte count shown in logs does not always reflect a full copy of every host file, yet the **access boundary** is still governed by the active context and ignore rules.

### 8.2. Do Not Put Secrets Into Images via `COPY`

Anti-pattern to avoid:

```dockerfile
FROM alpine:3.20
COPY .env /app/.env
```

If `.env` contains credentials, those values risk persisting in image layers, registries, or caches. Deleting the file in a subsequent Dockerfile layer does not guarantee the secret is purged from image history.

Distinguish:

- **Build time**: if a secret is required to fetch dependencies or access a private registry, use a supported build secret mechanism rather than hardcoding via `ARG`/`ENV`.
- **Runtime**: if a service needs a database password or API token, consider Compose `secrets` or the deployment environment's secret store.
- **Source repository**: never commit real secrets; `.gitignore` and `.dockerignore` are two separate input-filtering layers and do not replace secret management.

### 8.3. Context and Caching

When `COPY` targets a large set of files, modifying any file in that set can invalidate the cache for that `COPY` step and subsequent dependent steps. A solid Python/Node pattern separates copying the dependency manifest and installing dependencies from copying the rest of the source code.

```dockerfile
# Illustrative example; requires requirements.txt in the context
FROM python:3.13-slim
WORKDIR /opt/app
COPY app/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
```

With `context: .`, all sources in the `COPY` instructions above are resolved from the repository root. If `context: ./app`, those two `COPY` lines must be adjusted accordingly. Splitting build steps keeps the cache stable when only application code changes without dependency updates.

### 8.4. CI and Compose Override Files

With:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml build api
```

verify the **working directory**, the **first Compose file**, the final merged `build.context`, and the effective `dockerfile`. When running on runners with different OS/architectures, also check the target image platform and builder tools. The same Dockerfile with a different context or ignore file can produce different build results.

A common static check:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config --quiet
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

`config` displays the merged configuration, yet **only an actual build** catches missing `COPY` sources, ignored files, case-sensitivity mismatches, or errors inside Dockerfile instructions.

## 9. Common Troubleshooting Table

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| `failed to read dockerfile` / `no such file or directory` | `build.dockerfile` points to the wrong file or uses the wrong base path. | Resolve Dockerfile path **from the context**; check file existence and casing. |
| `failed to compute cache key` or `failed to calculate checksum` for `COPY` | Source file is outside the context, does not exist, or is excluded by `.dockerignore`. | Identify actual context, locate source from context root, check active ignore rules. |
| `COPY ../shared/...` fails | Source is outside the context; `../` does not grant boundary bypass. | Expand context reasonably or use `additional_contexts` if supported by builder. |
| `COPY src/ ...` only works on the author's machine | Different working directory/Compose base/context path across environments, or case-sensitivity mismatch. | Specify `-f` and project directory explicitly; verify exact filename spelling and run builds in CI. |
| `docker compose config` succeeds but `build` fails | Compose config is valid, but Dockerfile/source path or build permissions are wrong. | Read BuildKit logs at the failing Dockerfile step; `config` does not replace `build`. |
| Moving Dockerfile to `docker/` breaks `COPY` | Author assumed `COPY` is relative to the Dockerfile location. | Keep `COPY` unchanged if context did not change; if context changed, update source paths. |
| `.dockerignore` seems ignored | Ignore file placed in Compose/Dockerfile folder instead of context root; or a Dockerfile-specific ignore file takes precedence. | Identify the context, check `<context>/.dockerignore` and `<Dockerfile>.dockerignore`. |
| Dockerfile misses a file that exists on host | File is ignored, has a case mismatch, or actual source is outside the context. | Check all three conditions before editing the Dockerfile. |
| Build is slow with `context: .` | Context includes many dependency caches, logs, build outputs, or unneeded files. | Narrow the context and add ignore rules; refine `COPY`/caching strategy. |
| Secret appears in image or logs | Used `COPY`, `ARG`, or `ENV` unsafely to supply secrets to the build. | Remove secret from build steps, rotate exposed credentials, switch to build secrets. |
| `docker compose build` does not reflect new edits | Edited a file outside the context or an ignored file; unexpected cache/build target. | Verify context, Dockerfile, ignore rules, and source files; test cache intentionally if needed. |

## 10. Self-Assessment Exercises

### Question 1 — Locate the Copied File

Repository:

```text
workspace/
├── compose.yaml
├── deploy/
│   └── Dockerfile
└── backend/
    ├── requirements.txt
    └── app.py
```

Compose:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: deploy/Dockerfile
```

The Dockerfile contains `COPY backend/app.py /opt/app/app.py`.

**Question:** Where is the Dockerfile read from? Where is `app.py` copied from?

**Answer:** The Dockerfile is at `workspace/deploy/Dockerfile`. `COPY` reads `workspace/backend/app.py` because `context: .` sets the context root to `workspace/`.

### Question 2 — Change Context and Fix `COPY`

Keeping the repository above, change to:

```yaml
build:
  context: ./backend
  dockerfile: ../deploy/Dockerfile
```

**Question:** Can the Dockerfile still be read? Is `COPY backend/app.py ...` still valid?

**Answer:** The Dockerfile can still be read because `../deploy/Dockerfile` is resolved from `workspace/backend`. However, the `backend/app.py` source in `COPY` is no longer valid: the new context is `backend`, so it must be `COPY app.py /opt/app/app.py`.

### Question 3 — Ignored File

The context contains `backend/app.py` and `backend/debug.log`; `.dockerignore` includes `**/*.log`. The Dockerfile writes `COPY backend/debug.log /opt/log/debug.log`.

**Question:** Why does the build fail even though the file is on the host?

**Answer:** The file was excluded from the build context by `.dockerignore`. To include it in the image, either intentionally adjust the ignore policy or redesign the build not to require that file; moving the Dockerfile to another directory will not resolve this.

### Question 4 — Two Dockerfiles Sharing One Context

Both use `context: .`, with `docker/api.Dockerfile` and `docker/test.Dockerfile`. Only the test Dockerfile should see certain test fixtures.

**Question:** How can you apply different ignore rules?

**Answer:** Create `docker/api.Dockerfile.dockerignore` and `docker/test.Dockerfile.dockerignore`. Each takes precedence over the root `.dockerignore` when its corresponding Dockerfile is selected; remember to include shared protective rules in both files as needed.

### Question 5 — Design a Reproducible Stack

You have `services.api.build.context: ./api` and `services.worker.build.context: ./worker`, and both need a file at `shared/build-info.txt`. CI should not build using all unrelated data outside `api`/`worker`.

**Prompt:** Propose two ways to organize this, listing pros/cons and verification steps.

**Hint:** (1) Use the repository root as the context with dedicated Dockerfiles and careful ignore rules; (2) use narrow contexts and named `additional_contexts` if supported by the builder. Both require checking `docker compose config --quiet`, running an actual build, and keeping secrets out of images.

### Completion Checklist

- I do not confuse the **Dockerfile path** with the **build context scope**.
- I know that `build.dockerfile` is resolved from the context, while `COPY`/`ADD` sources are resolved from the context root.
- I have verified that a Dockerfile outside the context is still read, yet files outside the context cannot arbitrarily be copied with `COPY`.
- I know to place `.dockerignore` at the context root, check Dockerfile-specific ignore files, and distinguish them from `.gitignore`.
- I distinguish `docker compose config` success from `docker compose build` success.
- I can choose a sufficiently narrow context to reduce redundant data, protect sensitive files, and keep builds consistent between dev and CI.

## References

- [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/) — `build.context`, `build.dockerfile`, `additional_contexts`, and build attributes.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/) — context scope, local/remote contexts, `.dockerignore`, and Dockerfile-specific ignore files.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `COPY`, `ADD`, `WORKDIR`, `COPY --from`, and source resolution.
- [docker image build](https://docs.docker.com/reference/cli/docker/image/build/) — `docker build`, selecting a Dockerfile with `-f`, and build context.
- [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — relative path handling when Compose uses multiple `-f` files.
- [docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/) and [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — validating builds and configuration.
- [Build secrets](https://docs.docker.com/build/building/secrets/) — providing secrets to BuildKit without baking them into image layers.
