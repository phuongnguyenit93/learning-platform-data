# Build Failures Caused by Context, Paths, and File Permissions

## 1. Why Does a Docker Build Fail Even When the File Exists on Disk?

A very common group of errors when packaging applications with Dockerfile or BuildKit looks like:

```text
failed to compute cache key: failed to calculate checksum ...
"/app/package.json": not found

COPY failed: file not found in build context or excluded by .dockerignore

failed to solve: ... no such file or directory

permission denied
```

Beginners often check visually: "I can see this file in my IDE—why can't Docker see it?" Usually Docker has not "forgotten" the file; rather, **the builder operates with its own input boundary and filesystem**. A path may exist on your laptop yet sit **outside the build context**, be excluded by `.dockerignore`, differ in letter case, not yet exist in the target build stage, or be blocked by file permissions.

Five distinct layers must be separated:

1. **Client/machine launching the build:** which directory is the shell in, which Docker context is active, and what positional context argument was passed to the build command?
2. **Build context:** the set of input files the builder is allowed to read after ignore rules; this may be a local directory, Git context, tar stream, or named context.
3. **Dockerfile and build stages:** where `COPY`/`ADD` read sources from (context vs. stage), and how `WORKDIR`, `RUN`, and `COPY --from` interpret paths.
4. **Permissions:** can the source file be read; which user executes `RUN`; how do UID/GID/mode bits, symlinks, rootless/user namespaces, and bind/secret mounts apply?
5. **Builder/host:** Docker Engine, BuildKit, Buildx builder drivers, Docker Desktop, or remote builders can have a different filesystem and environment from the machine running the CLI.

```mermaid
flowchart TD
    Shell["Working directory / CLI args"] --> Context["Select build context\ndirectory / Git / tar"]
    Context --> Filter[".dockerignore and ignore rules"]
    Filter --> Builder["BuildKit / Docker builder\nreceives effective inputs"]
    Dockerfile["Dockerfile\nCOPY / ADD / RUN / --from"] --> Builder
    Builder --> Stage["Per-stage filesystem\nWORKDIR / USER / mounts"]
    Stage --> Result{"Build succeeded?"}
    Result -->|No| Diagnose["Classify failure source:\ncontext / ignore / path / permission / command"]
    Result -->|Yes| Artifact["Image created\nverify artifact and test"]
```

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It applies knowledge of Docker Engine, images/layers, Dockerfile, BuildKit, Compose, and supply-chain security controls into a repeatable workflow: **read error → scope path → inspect permissions → apply minimal fix → rebuild and verify**.

### 1.1. Learning Outcomes

After completing this lesson, you will be able to:

- Explain **build context**, Dockerfile path, current working directory, and stage filesystem accurately.
- Identify the source of `COPY` and `ADD`, and distinguish `COPY src dest` from `COPY --from=build src dest`.
- Diagnose `failed to compute cache key`, `not found`, `lstat`, `no such file or directory`, and `permission denied` without confusing layers.
- Check `.dockerignore`, Dockerfile-specific ignore files, relative paths, case sensitivity, and symlinks.
- Separate **host input** errors from errors where `RUN` executes under an unprivileged `USER` inside a **build stage**.
- Use `docker build --progress=plain`, `docker compose config`, `docker inspect`, and filesystem inspection commands to gather evidence.
- Run a lab reproducing context and ignore-rule failures and fix them properly instead of guessing with `--no-cache` or `--privileged`.
- Design a secure build workflow with `.dockerignore` excluding secrets, locked dependencies, build reproducibility, and artifact verification.

> **Scope note:** Examples target Docker Engine/BuildKit and Compose v2 on a POSIX host shell with Linux images. Docker Desktop, Windows/PowerShell, Git contexts, and remote Buildx drivers may differ in path/permission handling. Lab commands use only a dedicated authorized directory and public Alpine images.

## 2. Four Path Contexts Commonly Confused

### 2.1. Current Working Directory of the Shell

Suppose a repository has this layout:

```text
store-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── src/
    └── main/
        └── ...
```

Standing in `store-api/` and running:

```bash
pwd
docker build -t local/store-api:dev .
```

The trailing `.` is the **build context directory**; here it corresponds to `store-api/`. The dot does not mean "pick the Dockerfile" or "use container directory"; it is an argument governing which source files the builder can read.

If standing in the parent directory:

```bash
docker build -t local/store-api:dev ./store-api
```

the context is still `store-api/`. Never omit the context argument when copying commands from docs into CI/CD, as pipeline working directories often differ from local development machines.

### 2.2. `-f` Selects the Dockerfile, Not the Context

```bash
# Run from repository root:
docker build \
  -f docker/Dockerfile \
  -t local/store-api:dev \
  .
```

- `-f docker/Dockerfile` specifies **which Dockerfile to read**.
- `.` is the **build context root**, here still the repository root.
- Even though the Dockerfile lives in `docker/`, `COPY src/ /app/src/` reads `src/` from the **context root**, not `docker/src/`.
- If you change the last argument to `./docker`, the context switches to `docker/`; `COPY src/` will then fail because `src/` is not inside the new context.

Separate two questions: **Which Dockerfile runs?** and **Which files is the Dockerfile allowed to see?**

### 2.3. `WORKDIR` Lives Inside the Build Stage Filesystem

Example:

```dockerfile
FROM alpine:3.21
WORKDIR /opt/app
COPY src/config.txt ./config.txt
RUN cat ./config.txt
```

When the context contains `src/config.txt`:

- Source `src/config.txt` in `COPY` resolves relative to the **build context root**.
- Destination `./config.txt` resolves inside the container stage relative to `WORKDIR /opt/app` → `/opt/app/config.txt`.
- `RUN cat ./config.txt` is a shell/executable command running **inside the build stage**, so it reads the copied file at `/opt/app/config.txt`.

**`WORKDIR` does not change where Docker looks for `COPY` sources.** That misconception is behind many "I set `WORKDIR`, why can't `COPY` find the file?" errors.

### 2.4. `COPY --from` Reads from Another Stage or Image

```dockerfile
FROM alpine:3.21 AS builder
WORKDIR /work
RUN mkdir -p /work/out \
    && printf 'hello\n' > /work/out/message.txt

FROM alpine:3.21
COPY --from=builder /work/out/message.txt /app/message.txt
CMD ["cat", "/app/message.txt"]
```

Here `/work/out/message.txt` is a path **in the `builder` stage's filesystem**, not `/work/out/message.txt` on the host. If the first stage fails to create that file, BuildKit reports `not found`/`failed to calculate checksum` even if a file with the same name exists in your repository.

**Quick reference:**

| Path context | Example | How it resolves |
| --- | --- | --- |
| Shell filesystem | `./src` in `docker build ... .` | Relative to client working directory |
| Build context root | Source `src/config.txt` in `COPY` | Relative to context root after ignore rules |
| Dockerfile location | `docker/Dockerfile` via `-f` | Selects recipe; does not move context root |
| Stage destination | `./config.txt` after `WORKDIR /opt/app` | Relative to `WORKDIR`/stage filesystem |
| `RUN` source | `cat /opt/app/config.txt` | File existing in stage filesystem when `RUN` executes |
| `COPY --from=build` | `/out/app.jar` | Path in filesystem of stage/image/context named by `--from` |

## 3. Build Context: The Builder's Permitted Input Boundary

### 3.1. `COPY` Cannot Read Arbitrary Host Paths

Example:

```text
workspace/
├── shared-config/
│   └── app.properties
└── service/
    ├── Dockerfile
    └── src/
        └── App.java
```

Standing in `service/` and running:

```bash
docker build -f Dockerfile -t local/service:dev .
```

Dockerfile:

```dockerfile
FROM alpine:3.21
COPY ../shared-config/app.properties /app/app.properties
```

This is **not a reliable way to read files outside the context**. Docker/BuildKit evaluates `COPY` paths within the context boundary and path-normalization rules; it does not let a Dockerfile escape into parent directories to grab arbitrary host files. Thus `../shared-config/app.properties` existing on the host does not mean the builder can `COPY` it.

The proper solution is choosing an **appropriate context** containing all needed build files:

```bash
# Run from workspace; use workspace root as context.
docker build \
  -f service/Dockerfile \
  -t local/service:dev \
  .
```

In the Dockerfile used with context root `workspace/`:

```dockerfile
COPY shared-config/app.properties /app/app.properties
COPY service/src/ /app/src/
```

**Caution:** Expanding the context from `service/` to `workspace/` also widens what files can be sent to the builder. Ensure `.dockerignore` sits at the context root and audit for secrets/PII before building; **never expand the context to your entire home directory** just to `COPY` one file.

### 3.2. Build Contexts Are Not Always Local Directories

Build input types include:

- **Local directory context:** `docker build .`; file set filtered by `.dockerignore`.
- **Git context:** BuildKit/Buildx can fetch sources directly from a Git repo/tag/ref with appropriate auth; visible files follow the Git snapshot, submodules, and builder capabilities, **not uncommitted files in your local working tree**.
- **Tar context:** A tar archive or stream serves as context depending on syntax.
- **Empty/text context:** Dockerfile supplied via stdin with **no filesystem context**; local `COPY` sources are unavailable.
- **Named build contexts:** `--build-context name=...` supplies extra named contexts usable via `COPY --from=name` or build mounts.

Do not blame every `COPY` failure on "running Docker from the wrong directory"; identify **which context type** the builder is using first.

### 3.3. Dockerfile via Stdin: Two Very Different Forms

Form **with current directory context**:

```bash
docker build -f - . <<'DOCKERFILE'
FROM alpine:3.21
COPY src/ /app/src/
DOCKERFILE
```

Here `.` provides the local context while `-f -` reads the Dockerfile from stdin. Even though the Dockerfile is not on disk in that folder, `COPY src/` works if the context contains `src/`.

Form **with Dockerfile via stdin and no filesystem context**:

```bash
docker build - <<'DOCKERFILE'
FROM alpine:3.21
COPY src/ /app/src/
DOCKERFILE
```

This form passes only Dockerfile text with no filesystem build context; local `src/` is absent, so `COPY` fails. **A single dot in the command can determine whether the builder receives any input files.**

### 3.4. "Transferring Context" Logs Do Not Prove All Files Are Included

With BuildKit:

```bash
docker build \
  --progress=plain \
  -t local/service:dev \
  -f Dockerfile \
  .
```

You may see:

```text
[internal] load build context
[internal] load .dockerignore
[internal] load build definition from Dockerfile
```

BuildKit transfers files on demand, leverages caching, and optimizes data transfer. **A small context transfer size does not prove a file was ignored**, and a large transfer size does not prove the file needed by `COPY` sits at the right path. Always check actual paths, ignore rules, and the failing instruction.

### 3.5. Remote Docker Engine vs. Remote Git Context vs. Buildx Driver

Common points of confusion:

- When CLI uses a **local directory context**, the Docker client/BuildKit frontend streams required inputs from the client side per build mechanics. Running the builder on a remote host **does not turn arbitrary files on that remote host into build context**.
- With a **runtime bind mount**, paths normally resolve on the **Docker daemon host**, unlike build context packaging.
- With a **remote Git context**, the builder fetches a Git snapshot via URL/credentials in the build environment and does not see uncommitted files on the client.
- With a **Buildx `docker-container`/remote builder**, the builder has its own filesystem/cache/credential boundary. Verify which driver and build context the pipeline actually specifies.

That is why a local build can succeed while CI fails due to an uncommitted file, a case-sensitive filesystem, permissions, or a different context—not because Docker Engine "changed how it reads Dockerfiles."

## 4. `.dockerignore`: File Exists on Disk Yet Is Excluded Before `COPY`

### 4.1. Where Does `.dockerignore` Apply?

Docker looks for an ignore file at the **build context root** for local directory contexts in standard workflows. It filters paths out of the effective context sent to the builder, reducing unnecessary transfers and keeping secrets/caches from reaching the builder.

Example:

```text
app/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
└── node_modules/
```

```dockerignore
.git
node_modules
coverage
.env
.env.*
*.pem
*.key
```

When the Dockerfile has:

```dockerfile
COPY package.json package-lock.json ./
COPY src/ ./src/
```

the builder can read the two package files and `src/` if present in the context. `node_modules` is **intentionally** excluded; dependencies should be installed inside the build stage from the lockfile.

**Security note:** `.dockerignore` shrinks the sent context, yet it does not replace a secrets manager and cannot erase secrets already baked into an earlier image layer. If a build needs credentials, use BuildKit secret mounts or authorized SSH forwarding instead of `COPY .env`/`ARG TOKEN`.

### 4.2. Ignore Patterns Can Accidentally Exclude Required Files

Example:

```dockerignore
*.json
node_modules
```

Yet the Dockerfile has:

```dockerfile
COPY package.json package-lock.json ./
```

Both `.json` files get excluded, causing `COPY` to fail despite existing on the host.

Fix by **narrowing patterns**:

```dockerignore
node_modules
coverage
.git
```

or using targeted exceptions:

```dockerignore
*.json
!package.json
!package-lock.json
```

Docker ignore rules differ from `.gitignore` in certain details and support `!` negation; pattern order matters. When multiple rules match a path, the last matching rule typically wins. Never fix by writing an overly broad exception that lets secrets/configs slip into the image.

### 4.3. Dockerfile-Specific Ignore Files

Some Docker/BuildKit workflows support an ignore file next to the Dockerfile named `<Dockerfile-name>.dockerignore`, for example:

```text
repository/
├── .dockerignore
├── src/
└── docker/
    ├── build.Dockerfile
    └── build.Dockerfile.dockerignore
```

Command:

```bash
docker build -f docker/build.Dockerfile .
```

A Dockerfile-specific ignore file can take **precedence over** the root `.dockerignore` per Docker's supported behavior; inspect both rather than assuming root `.dockerignore` tells the whole story. When debugging, check which Dockerfile CLI/Compose picks and which ignore file applies for that builder version.

### 4.4. `.dockerignore` Does Not Protect Runtime Bind Mounts

A Compose dev service:

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - "./src:/app/src:ro"
```

`.dockerignore` governs the **build context**; it does not control whether `./src` gets mounted into the container at runtime. Likewise, a file ignored by Git is not automatically excluded from a local Docker build context, and vice versa.

**Four distinct ignore/visibility layers:**

| Location | Mechanism | Purpose |
| --- | --- | --- |
| Git repository | `.gitignore`, tracked/untracked | Version control |
| Docker local build context | `.dockerignore` | Filters context/inputs sent to builder |
| Build stage filesystem | `COPY`/`RUN`/mounts | Files present in image layers/stages |
| Runtime container filesystem | Bind/named volumes, tmpfs | Files readable by the process after container creation |

Never conclude "Git has the file" means Docker has it, or "the running container sees the file" means `COPY` will package it into the image.

## 5. Reading Errors: Distinguishing Context, Path, and Permissions

### 5.1. Common Error Patterns

| Message fragment | Typical error source | First question |
|---|---|---|
| `failed to calculate checksum ... not found` | BuildKit cannot find source in chosen context/stage | Which context root? Ignored? Which stage? |
| `failed to compute cache key` | BuildKit lacks input needed for cache key (missing/ignored/wrong path) | Which `COPY`/`RUN --mount` instruction reads which source? |
| `COPY failed: file not found in build context or excluded by .dockerignore` | `COPY` source was not sent | Does the file exist **in the effective context**? |
| `lstat ... no such file or directory` | Path missing where accessed | Is this a host path, stage path, or mount path? |
| `COPY --from=build ... not found` | Artifact missing in referenced build stage | Where did the build stage write its output, and which target? |
| `/bin/sh: ...: not found` in `RUN` | Command/binary missing or wrong working dir | Does the executable actually exist in the stage? |
| `Permission denied` in `RUN` | Build stage user lacks read/write/exec | Current `USER`, UID/GID, mode bits, dir traversal? |
| `failed to read ... permission denied` sending context | Client/builder cannot read input file/dir | Host filesystem ACL/permissions, file sharing, builder mode? |
| `operation not permitted` | Capability, LSM, seccomp, mount/FS policy, or userns restriction | Which privilege is needed and at what layer? |
| `no space left on device` | Builder/daemon filesystem, inodes, or quota full | Which Docker Root Dir/builder disk is full? |
| `invalid reference format` | Malformed image reference syntax | Did the error occur before `COPY`? |

Exact messages vary across Docker Engine, BuildKit, frontends, and platforms. **Do not deduce a single cause from one error string**: identify the **failing instruction** and the corresponding filesystem/actor.

### 5.2. Step-by-Step BuildKit Log Reading

```bash
docker build \
  --progress=plain \
  --pull=false \
  -t local/service:debug \
  -f Dockerfile \
  .
```

`--pull=false` here only means not forcing a fresh check for newer base images on this command; **it does not guarantee an offline build** if base images are missing or the Dockerfile fetches external dependencies. In security-sensitive environments, base image digests and registry policies must still be governed.

Check in order:

1. Did `load build definition from Dockerfile` fail due to the Dockerfile path?
2. Which rules did `load .dockerignore` apply?
3. Did `load build context` succeed?
4. Which `COPY` or `RUN --mount` step reported `not found`?
5. If `RUN` failed, which `USER` is running inside that stage?
6. If the failure is on a remote source/registry/SSH, is it a credentials/transport issue rather than a local file?
7. Are log lines interleaved from parallel stages? `--progress=plain` helps readability, yet you still must match the exact step.

Never treat `--no-cache` as a universal first step. Disabling cache cannot make a file excluded by `.dockerignore` reappear in the context.

### 5.3. Three "Not Found" Errors in Three Different Places

**Case A — Source missing from context:**

```dockerfile
COPY settings.yaml /app/settings.yaml
```

If `settings.yaml` is outside the context or ignored, the builder fails before reaching the destination path.

**Case B — File missing inside stage:**

```dockerfile
FROM alpine:3.21
WORKDIR /work
RUN cat settings.yaml
```

Even if the context has `settings.yaml`, it **has not been copied** into `/work`, so `RUN cat` fails.

**Case C — Artifact missing in previous stage:**

```dockerfile
FROM alpine:3.21 AS build
RUN mkdir -p /out && printf 'ok\n' > /out/server.bin

FROM alpine:3.21
COPY --from=build /out/app.bin /app/app.bin
```

The prior stage produced `server.bin`, not `app.bin`; fix the output path or generator command, **not `.dockerignore`**, since the source comes from a stage rather than the context.

### 5.4. Security: Error Logs Can Leak Sensitive Paths and Metadata

Build logs may expose private registry names, source paths, dependency URLs, and sometimes accidental environment variables or tokens from scripts. When sharing errors:

- Include only the failing step and relevant snippet, redacting tokens/credentials.
- Record the Dockerfile instruction, context path, builder driver, and versions.
- Never paste a full `docker build --build-arg SECRET=...` if secrets were passed improperly.
- If there are signs a secret was copied/baked into an image, prioritize incident response/rotation per policy—simply adding a line to `.dockerignore` afterward does not undo exposure.

A passing build **does not** prove the image is free of secrets or unintended paths. Review build context, Dockerfile, and artifact provenance.

## 6. Practical Path Issues: Case Sensitivity, Special Characters, and Symlinks

### 6.1. Linux Is Case-Sensitive

A repository contains:

```text
project/
├── Dockerfile
└── Config/
    └── settings.yaml
```

Yet the Dockerfile states:

```dockerfile
FROM alpine:3.21
COPY config/settings.yaml /app/settings.yaml
```

In a Linux container/builder with a case-sensitive filesystem, `Config` differs from `config`. Windows/macOS developer machines often default to case-insensitive filesystems, causing errors that only surface on Linux CI.

Reliable fixes:

- Check **exact** names in the Git repo/CI checkout, not just IDE tab labels.
- Standardize on lowercase file/folder names where the project permits.
- Align `COPY` and filenames identically, including extensions and Unicode characters.
- When renaming only letter case on a case-insensitive filesystem, use a controlled Git rename (e.g., via an intermediate name) and verify the commit holds the target case. Do not just edit the Dockerfile if repo history still stores the old case.

### 6.2. Spaces and Special Characters in Paths

Dockerfiles support JSON-array syntax for `COPY`, which represents paths with spaces cleanly:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY ["my files/message.txt", "/app/message.txt"]
```

Source `my files/message.txt` remains relative to the **context root**. JSON syntax neither expands the context nor grants permissions; it merely avoids tokenization ambiguity on spaces.

Watch out for Unicode normalization, Windows backslashes, and spaces when moving scripts between PowerShell, Bash, and CI runners. Destination paths after `WORKDIR` follow image filesystem conventions (`/` on Linux containers). Never put an absolute host path like `C:\Users\...` into `COPY` expecting the builder to fetch files outside context.

### 6.3. Symlinks Are Not a Shortcut Past the Build Context

Example:

```text
project/
├── Dockerfile
└── external -> ../outside-secrets
```

A symlink inside the context may point outside the context. Never rely on symlinks to bypass BuildKit boundaries or copy secrets from parent folders. How builders resolve, follow, or block traversal on symlinks depends on the instruction, context type, and implementation, but **context boundaries are not designed for arbitrary host filesystem traversal**.

Proper solutions:

1. If the file truly belongs in the build, place it inside a **governed context** or use a named context.
2. If it is a temporary build-time secret for `RUN`, use BuildKit `--mount=type=secret` or SSH mounts per policy—never `COPY` it into the image.
3. If generated in a prior build stage, use `COPY --from` with explicit stage paths.
4. If needed only at runtime, supply it via a least-privilege config/secret mount instead of baking it into the build artifact.

### 6.4. Shell Scripts: Executable Bit and Line Endings

Another error unrelated to missing context:

```dockerfile
FROM alpine:3.21
COPY scripts/start.sh /usr/local/bin/start.sh
RUN /usr/local/bin/start.sh
```

If `start.sh` lacks the executable bit after `COPY`, `RUN` can fail with `Permission denied`. If it starts with `#!/bin/sh` yet uses CRLF endings, Linux may try to execute `/bin/sh^M`, producing "not found" even though the script file is present. If it calls `bash` in an image that only ships `/bin/sh`, it also fails "not found" because the interpreter is missing.

Targeted fixes:

```dockerfile
FROM alpine:3.21
COPY --chmod=0755 scripts/start.sh /usr/local/bin/start.sh
RUN /usr/local/bin/start.sh
```

`COPY --chmod` is supported for Linux containers in compatible Dockerfile/BuildKit frontends; alternatively use `RUN chmod 0755 ...` once copied if the user has permissions. Use `0755` only on files **meant to be executed**; secrets should never be executable. For CRLF, configure your repo/editor to use LF on shell scripts and verify the shebang/interpreter exists in the image.

**Never fix a broken script with `chmod -R 777 /app`:** that grants overly broad read/write/exec rights and cannot fix CRLF, missing interpreters, or wrong context.

### 6.5. Dockerfile Path May Be Right While Context Is Wrong

Example:

```text
repo/
├── src/
│   └── Main.java
└── build/
    └── Dockerfile
```

From repo root:

```bash
# Context = repo, Dockerfile = repo/build/Dockerfile
docker build -f build/Dockerfile -t local/demo:ok .

# Context = repo/build, lacks repo root's src/
docker build -f build/Dockerfile -t local/demo:bad ./build
```

In the second command, `COPY src/ ...` fails if sources live in `repo/src`. Both commands read the **exact same Dockerfile**; only the positional context differs. This explains why seemingly identical Dockerfiles behave differently between local runs and CI.

## 7. Permissions: Host Input Error vs. In-Stage Build Error?

### 7.1. Identify Who Is Performing the Action

A `Permission denied` line can stem from:

- **Client/build context reader** lacking read permission on host input files/directories.
- **Builder** constrained by sandbox, rootless/user namespaces, shared-folder permissions, or source mounts.
- **Process in `RUN`** executing as a `USER` lacking read/write/exec on the stage filesystem.
- **BuildKit secret/SSH mount** provisioned with incompatible UID/GID/mode.
- **Destination stage filesystem** ownership/mode or read-only mount constraints.
- **LSM/capability/seccomp policy** blocking an operation inside the sandbox.
- **Remote Git/registry** returning unauthorized/permission error (not a local Linux `chmod` issue).

Diagnostics must pinpoint the **right actor and path**. Host `chmod` cannot fix a `RUN` failure where a build-stage user cannot write `/usr/local/lib`; conversely, `RUN chmod` inside the Dockerfile cannot make a file readable if sending the context already failed on the host.

### 7.2. Check Source Read Permissions on Host (Metadata Only)

In a POSIX shell **in the right context directory**:

```bash
pwd
ls -ld .
ls -ld src
ls -l src/config.yaml

# Checks only the current user's permissions:
test -r src/config.yaml && echo readable || echo not-readable
```

- Directories require traverse/search (`x`) permissions across path components, not just read bits on the file.
- `test -r` reflects the **current shell user**, which may differ from a CI runner or builder agent.
- File ACLs, SELinux/AppArmor, Docker Desktop file sharing, or network filesystems can deny access even when mode bits look permissive.
- If `src/config.yaml` is missing altogether, it is a path/context issue; do not jump straight to `chmod`.

If CI checkouts run under a different user than dev laptops, inspect metadata in the **actual CI workspace/runner** rather than guessing from your laptop. Never print secret contents just to "prove the file exists."

### 7.3. `USER` in a Dockerfile Affects `RUN`, Not `COPY` the Same Way

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

WORKDIR /app
COPY app/message.txt ./message.txt

USER 10001:10001
RUN cat /app/message.txt
```

In Linux images, `COPY` creates files owned by root by default unless `--chown` is passed. A `0644` file is normally readable by UID 10001; yet if the file mode is `0600` owned by UID 0, `RUN cat` fails DAC checks even though `COPY` succeeded.

Fix as needed:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY --chown=10001:10001 app/message.txt ./message.txt
USER 10001:10001
RUN cat /app/message.txt
```

`COPY --chown` sets ownership on the **destination file inside the image** at build time; it does not modify host sources, does not resurrect `.dockerignore`-excluded files, and does not automatically grant write access everywhere. `COPY --chmod` can set destination file modes as needed.

### 7.4. Directory Permissions Also Matter

Suppose `/restricted/settings.txt` has mode `0644`, yet directory `/restricted` has mode `0700` owned by root. A non-root user still cannot traverse the directory to open the file. This frequently happens when files are copied into paths that `RUN` or runtime processes access without preparing parent directory permissions.

One remediation pattern:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app/data \
    && chown -R 10001:10001 /app
WORKDIR /app
USER 10001:10001
RUN touch /app/data/check
```

Only `chown` the exact paths the app needs—never `chown -R /` or `chmod -R 777`. Numeric UIDs/GIDs do not require user/group entries in `/etc/passwd` for kernel checks, though some applications still expect valid passwd entries to run properly.

### 7.5. `RUN --mount=type=bind` and `RUN --mount=type=secret`

BuildKit can supply mounts **scoped to a single `RUN` step**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=bind,source=assets,target=/mnt/assets,ro \
    ls -la /mnt/assets
```

`source=assets` in a build-context bind mount refers to an allowed directory inside the build context, not arbitrary host paths like `/home/user/secrets`. Bind mounts in `RUN` follow read-only semantics by default per feature design; mounted data **does not persist into the image layer** after `RUN` completes. If the source is ignored or missing, the step fails at mount/solver time.

When a build temporarily needs a secret:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=example_key,target=/run/secrets/example_key \
    test -r /run/secrets/example_key
```

And illustrative CLI:

```bash
# Use only a dummy key in an authorized lab; never record real secrets in logs.
docker build \
  --secret id=example_key,src=./lab-key.txt \
  -t local/secret-read-check \
  .
```

`lab-key.txt` is a placeholder file that must exist if practicing. Secret mounts default to ownership/modes set by the frontend/engine (often root-readable during `RUN`); if `RUN` executes non-root, configure `uid`/`gid`/`mode` on the secret mount where supported—**never `chmod 777` the secret file**. Never print secret contents or bake them into layers/logs. If a BuildKit secret mount returns permission denied, it is a **permission issue inside the `RUN` sandbox**, not a missing `COPY` source.

### 7.6. Rootless Docker, User Namespaces, and File Sharing

When the builder runs under rootless/user namespaces or Docker Desktop file sharing, UID/GID mappings and filesystem translation may behave differently:

- A rootless Docker daemon cannot read host files beyond the daemon user's privileges.
- User namespace mapping can display different owner IDs between container and host.
- Buildx `docker-container`/remote drivers maintain their own builder filesystem/cache.
- CI runners have different workspace ownership/ACLs from developer laptops.
- NFS/SMB mounts, SELinux labels, or antivirus/file locks can cause read errors on some platforms.

**Never** disable rootless mode, LSMs, seccomp, or run builders privileged just to "verify permissions" without authorization. Inspect the exact error path, owner/mode, policy, and context identity, then grant **minimal** permissions.

## 8. Docker Compose: `build.context` and `dockerfile` Easily Point to the Wrong Folder

### 8.1. Where the Compose File Lives Is Not Necessarily the Dockerfile Location

Suppose:

```text
repo/
├── compose.yaml
├── services/
│   └── api/
│       ├── Dockerfile
│       ├── .dockerignore
│       └── src/
│           └── main.py
└── shared/
    └── config.yml
```

Compose:

```yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile
    image: local/api:dev
```

Here:

- `build.context` sets `repo/services/api` as the context (relative paths resolve per Compose project/file base rules).
- `build.dockerfile` resolves relative to the **build context**, pointing to `repo/services/api/Dockerfile` here.
- `COPY src/ /app/src/` locates `repo/services/api/src/`.
- `COPY shared/config.yml ...` cannot see `repo/shared/config.yml` because it lies outside the context.
- `.dockerignore` belongs at the root of context `repo/services/api`.

To include `shared/config.yml` in the build, intentionally change the context and adjust `COPY` accordingly:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: services/api/Dockerfile
```

Dockerfile:

```dockerfile
FROM alpine:3.21
COPY services/api/src/ /app/src/
COPY shared/config.yml /app/shared/config.yml
```

**Consequence:** The context is now the repository root. Review `repo/.dockerignore`, as a wider context can pull in unwanted files or secrets.

### 8.2. `docker compose config` Is the First Verification Step

```bash
docker compose config
docker compose config --services
docker compose build api
```

- `config` confirms how the Compose file parses and normalizes paths/contexts under the active environment.
- `config --services` confirms service names.
- `compose build api` builds the **`api` service** per current config.
- Passing `config` does not guarantee the build context holds every file or that the runtime app works.

**Security:** `docker compose config` output can show interpolated environment variables/secrets. Never paste full output into public tickets; redact or inspect non-sensitive keys only.

### 8.3. Merging Multiple Compose Files Obscures the Context

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

In Compose workflows, relative paths usually resolve against the **base Compose file/project directory** (the first `-f` file by default; certain options can alter the base). Merged fields follow Compose specification override/merge semantics.

Therefore:

- Inspect the **merged output** to confirm the effective `build.context` and `dockerfile`.
- Do not assume an override file shifts all relative paths to that override file's directory.
- In CI, explicitly record `-f`, `--project-directory` (if used), working dir, and service.
- Do not run commands from another directory assuming Compose selects the same project/build context.

### 8.4. A Dockerfile Outside Context Can Still Be Selected

`docker build -f path/to/Dockerfile context_dir` can use a Dockerfile located outside the context where CLI/features permit; however, **`COPY` source paths remain bounded by the context**. Compose `build.dockerfile` follows its own context resolution rules. Never fix a missing `COPY` by randomly moving the Dockerfile without checking the context.

### 8.5. Buildx Builders and Multi-Platform Targets

When pipelines run:

```bash
docker buildx ls
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --progress=plain \
  -f Dockerfile \
  .
```

`--platform` itself does not move the source context root, yet it can change:

- Base image platform and binaries used during `RUN`.
- Whether commands require native architecture or an emulator.
- Output artifacts produced by compilers, potentially landing in different paths.
- UID/GID/permissions or mount semantics per builder/OS.
- Cache/driver/remote builder identity.

A `COPY --from=build /out/app` failure on ARM that passes on AMD64 may stem from a **build step producing a different output path**, not a shifted context root. Compare stage logs and artifact paths per platform.

## 9. Lab Reproducing Three Failures: Wrong Context, Ignore File, and `RUN` Permission

### 9.1. Lab Layout and Safety Constraints

Use a **new** authorized directory, never a repository holding real secrets or data:

```text
context-troubleshooting-lab/
├── Dockerfile
├── .dockerignore
├── app/
│   └── message.txt
└── Dockerfile.permission
```

Prerequisites:

- Docker Engine/BuildKit supporting Linux images, able to pull `alpine:3.21` via an approved registry.
- POSIX shell; on PowerShell, convert redirection/heredoc syntax rather than copying verbatim.
- Local image name `local/context-troubleshooting:ok` is dedicated to this lab; if already taken, choose another name so you do not overwrite existing tags.
- All errors are **intentionally induced in the lab**; never alter permissions on real files or run `chmod 000` in shared repositories.
- Do not run `docker system prune`, `--privileged`, disable LSM/SELinux, or mount the Docker socket to complete the lab.

From a POSIX shell:

```bash
mkdir -p context-troubleshooting-lab/app
cd context-troubleshooting-lab

printf 'Hello from build context\n' > app/message.txt
printf '# Only lab files\n' > .dockerignore
```

If the directory already exists, choose a new name rather than overwriting someone else's files.

### 9.2. Standard Dockerfile: `COPY` File from the Right Context

Create `Dockerfile`:

```dockerfile
FROM alpine:3.21
WORKDIR /app

COPY --chown=10001:10001 app/message.txt ./message.txt

USER 10001:10001
CMD ["cat", "/app/message.txt"]
```

In this lab, numeric UID 10001 tests reading the file; `cat` does not require a matching username entry in `/etc/passwd`. The file is copied into the image at build time, and the runtime command reads only a public message.

Build and run cleanly:

```bash
docker build \
  --progress=plain \
  -f Dockerfile \
  -t local/context-troubleshooting:ok \
  .

docker run --rm local/context-troubleshooting:ok
```

Expected:

```text
Hello from build context
```

**Key takeaway:** Source `app/message.txt` resolves from the lab directory context `.`. `WORKDIR /app` determines destination `./message.txt`, not source resolution.

### 9.3. Failure A: Context Limited to `app/`, Dockerfile Still Expects Lab Root

To demonstrate clearly without moving files or overwriting `Dockerfile`, pass a Dockerfile via stdin with context `./app`:

```bash
docker build \
  --progress=plain \
  -f - \
  -t local/context-troubleshooting:wrong-context \
  ./app <<'DOCKERFILE'
FROM alpine:3.21
COPY app/message.txt /app/message.txt
CMD ["cat", "/app/message.txt"]
DOCKERFILE
```

**Expected build failure** on `COPY app/message.txt`: the context root is `lab/app`, which only contains `message.txt`, not `app/message.txt`.

Two independent fixes exist:

- Keep context `./app`, change Dockerfile to `COPY message.txt /app/message.txt`.
- Keep `COPY app/message.txt ...`, change context to `.` at the **lab root**.

**Never** attempt `COPY ../app/message.txt` to escape the context.

### 9.4. Failure B: `.dockerignore` Excludes the Needed `COPY` File

Inside this **new lab directory**, replace `.dockerignore` with:

```dockerignore
app/message.txt
```

Rebuild using the standard `Dockerfile`:

```bash
docker build \
  --progress=plain \
  -f Dockerfile \
  -t local/context-troubleshooting:ignored \
  .
```

**Expected failure:** the file still exists on the host yet was stripped from the effective context. Depending on BuildKit version, expect a checksum/cache-key/not-found error.

Fix `.dockerignore` to exclude only unintended paths, e.g.:

```dockerignore
.git
node_modules
.env
*.pem
*.key
```

And rebuild:

```bash
docker build \
  --progress=plain \
  -f Dockerfile \
  -t local/context-troubleshooting:fixed-ignore \
  .
```

`--no-cache` will not bring back an ignored file; you must fix the ignore rules. Use only dummy `app/message.txt`, never real `.env` files for testing.

### 9.5. Failure C: `RUN` Denied Due to Build-Stage `USER`

Create `Dockerfile.permission`:

```dockerfile
FROM alpine:3.21

RUN mkdir -p /restricted \
    && printf 'Lab-only value\n' > /restricted/info.txt \
    && chmod 0700 /restricted \
    && chmod 0600 /restricted/info.txt

USER 10001:10001
RUN cat /restricted/info.txt
```

After restoring `.dockerignore`, run:

```bash
docker build \
  --progress=plain \
  -f Dockerfile.permission \
  -t local/context-troubleshooting:permission-fail \
  .
```

**Expected `RUN cat` failure** with permission denied: `/restricted/info.txt` **exists inside the image stage**, yet directory `/restricted` only allows owner `root` to traverse. This fault has nothing to do with `COPY`, build context, or `.dockerignore`.

Fix `Dockerfile.permission` by **granting appropriate ownership before switching `USER`**, for example:

```dockerfile
FROM alpine:3.21

RUN mkdir -p /restricted \
    && printf 'Lab-only value\n' > /restricted/info.txt \
    && chown -R 10001:10001 /restricted \
    && chmod 0700 /restricted \
    && chmod 0600 /restricted/info.txt

USER 10001:10001
RUN cat /restricted/info.txt
```

Rebuild:

```bash
docker build \
  --progress=plain \
  -f Dockerfile.permission \
  -t local/context-troubleshooting:permission-fixed \
  .
```

Once owner 10001 has traverse and read rights, `RUN cat` succeeds. The runtime app does not need root; root is used solely in the **build phase** to prepare file ownership.

### 9.6. Summary Table Across the Three Tests

| Test | File exists on host? | File in target context/stage? | Cause | Fix |
| --- | --- | --- | --- | --- |
| Baseline | Yes | In context → copied to stage | No error | Keep context/ignore clean |
| Wrong context | Yes | Not at `app/message.txt` in new context | Wrong context root | Fix context or `COPY` source |
| Ignore rule | Yes | Excluded from effective context by `.dockerignore` | Overly broad ignore pattern | Narrow ignore/add proper exception |
| `RUN` permission | Host source not needed | In stage, but owner/perms block user | `USER`, directory DAC | Minimal `chown`/mode before `USER` |

**Takeaway:** All three errors could casually be described as "cannot read file," yet only one is a **`RUN` filesystem permissions** issue. Troubleshooting must locate the exact boundary.

### 9.7. Targeted Cleanup Without Broad Pruning

The created images are lab outputs. If you want to reclaim disk space later, remove only the specific lab tags **after confirming no containers still use them**; never run broad prune commands or delete shared Alpine images just because they appeared in the lab. Files in `context-troubleshooting-lab` are learner exercises and are not removed by `docker run --rm`.

This lab creates no named volumes. Builder cache maintenance follows the Docker host/Buildx builder policy and is **not required to complete the lesson**.

## 10. Multi-Stage Builds: Which Stage and Path Holds the Artifact?

### 10.1. Every `FROM` Starts a Separate Filesystem

Example Java multi-stage build:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./gradlew --no-daemon bootJar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/build/libs/app.jar ./app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**This is an illustrative template, not guaranteed to run verbatim:** the repo needs `gradlew`, Gradle wrapper files, valid source, and the output JAR might be named `myapp-0.0.1-SNAPSHOT.jar` per project config. If `COPY --from=build /src/build/libs/app.jar` reports not found, first verify **whether the build command actually produces that filename** rather than placing `app.jar` into the local build context.

Diagram:

```mermaid
flowchart LR
    Context["Local/Git context\nsource + wrapper"] --> Build["Stage build\n/src/..."]
    Build --> Artifact["/src/build/libs/...jar"]
    Artifact -->|COPY --from=build| Runtime["Stage runtime\n/app/app.jar"]
    Runtime --> Test["java -jar /app/app.jar"]
```

Notes:

- `COPY . .` in the `build` stage reads the **filtered context**, which might miss the wrapper script due to `.dockerignore`.
- `RUN ./gradlew` requires the wrapper to exist with proper executable bit/shell, dependency access, and adequate memory/disk.
- `COPY --from=build` reads **paths inside the `build` stage**. Missing, differently named, or differently located build outputs will not be found.
- A permission error executing `./gradlew` cannot be fixed via `COPY --from`; fix the executable bit/user/dependencies in the first stage.

### 10.2. Controlled Artifact Inspection in the Build Stage

While diagnosing, you can add a temporary step **inside the build stage** to list output filenames only:

```dockerfile
RUN find /src/build/libs -maxdepth 1 -type f -print
```

Or rely on build task logs if available. Never print contents of config files or secret directories. Remove or review temporary diagnostic lines before release to avoid noisy logs or metadata leakage.

In multi-stage Dockerfiles supporting target selection:

```bash
docker build \
  --progress=plain \
  --target build \
  -f Dockerfile \
  -t local/app:debug-build \
  .
```

`--target build` stops at the named `build` stage, isolating build-stage failures from runtime-stage failures. It **does not prove** the runtime stage copies the right file; you still need to build the final image and run smoke tests.

### 10.3. `ARG`/`ENV` Affecting Output Paths

If a build script chooses output paths from build args or environment variables, differences between CI and local machines can put artifacts in unexpected directories.

Conceptual example:

```dockerfile
ARG BUILD_PROFILE=release
RUN echo "Build profile: $BUILD_PROFILE"
```

This only illustrates variable behavior, not an actual compile step. Inspect Dockerfile `ARG` scoping across `FROM` boundaries, build scripts, target stages, and CI build arguments. **Never** pass secrets in `ARG` and print logs to debug; use BuildKit secrets per policy.

### 10.4. `COPY --from` Can Reference Images or Named Contexts

With supporting Dockerfile frontends, `COPY --from=name` can copy from:

- A build stage named via `FROM ... AS name`.
- A referenced image.
- A named build context supplied by BuildKit/Buildx.

Therefore `COPY --from=assets /something /out` only works if `assets` is defined in the build graph and `/something` exists in **that source**. Do not check only the local repository and assume the file exists.

### 10.5. "Not Found" Due to Platform-Specific Build Outputs

A multi-platform build may write binaries under paths keyed by `TARGETARCH`, compiler subdirectories, or conditional logic. For example:

```dockerfile
ARG TARGETARCH
RUN echo "Target architecture: $TARGETARCH"
```

When targeting `linux/amd64` and `linux/arm64`, a script branch might emit `/out/app-amd64` while the runtime stage attempts `COPY /out/app`. Inspect build logs, output paths, QEMU emulation/cross-compilation, and stage selection for both platforms.

**Never** force `--platform=linux/amd64` on ARM production just to bypass a path mismatch when the app must run natively on ARM. Fix artifact naming/target selection and test on the target platform.

## 11. When Local Builds Succeed Yet CI or Docker Desktop Fails

### 11.1. Environment Differences to Compare

| Factor | Local developer | CI / remote builder | Potential failure |
| --- | --- | --- | --- |
| Working directory | Repo root out of habit | Workspace subdirectory or job cwd | Trailing context argument differs |
| Dockerfile path | `Dockerfile` | `docker/Dockerfile.release` | Different recipe selected |
| Git snapshot | Has untracked/uncommitted files | Clean checkout of commit | `COPY` misses source |
| Git submodules/LFS | Files checked out manually | Not fetched/initialized/LFS materialized | Missing sources/assets |
| Filename case | Case-insensitive host | Case-sensitive Linux | `COPY Config` vs. `config` |
| File permissions | Local mode/ACL works | Different runner/builder user | Permission denied |
| Executable bit | Executable locally | Git index lacks expected mode bit | `RUN ./gradlew` fails |
| Line endings | LF fixed by IDE | CRLF from checkout policy | Shebang/interpreter not found |
| Ignore rules | Only root `.dockerignore` | Different Dockerfile-specific ignore | Source excluded |
| Docker version | Engine/BuildKit/Compose A | Engine/BuildKit/Compose B | Frontend/flag support differs |
| Builder driver | Local `docker` | `docker-container`/remote | Different cache, secret mounts, filesystem |
| Platform | `linux/amd64` | `linux/arm64` | Native binaries/paths differ |
| Secrets/SSH | Dev logged into private registry | CI missing secret mount/SSH agent | Unauthorized/permission failure |
| Time/disk | Low pressure | Shared runner disk/inodes full | Failed extraction/write/cache |
| Network | Dev proxy/DNS present | Locked-down egress | Dependency fetch failures |
| Context type | Local filesystem | Git context by ref | Working tree differs from checkout |

Pipeline failures must be diagnosed **against pipeline inputs**, never assuming local files exist or are readable on the runner.

### 11.2. Clean Checkouts and Untracked Files

Suppose a local Dockerfile states:

```dockerfile
COPY generated/schema.json /app/schema.json
```

On the laptop, `generated/schema.json` exists because a developer ran a script locally without committing the output. CI clones a clean commit lacking the file, so `COPY` fails.

Fixes:

1. If the artifact belongs under version control, track and commit it per policy.
2. If it is a generated artifact, generate it **before Docker build** or directly **inside a Dockerfile build stage**.
3. If produced by an earlier stage, use `COPY --from`.
4. Never commit secrets into Git/context just to make a build pass.
5. Verify required files exist in a clean checkout via `git status`/approved build inputs rather than local untracked state.

### 11.3. Git LFS or Submodules

When a Dockerfile references:

```dockerfile
COPY assets/model.bin /app/model.bin
```

and CI has not checked out Git LFS or submodules, two failure modes arise:

- The file is missing from context because the directory/submodule was never materialized.
- The file is just a small LFS pointer text file, so `COPY` **succeeds**, yet the runtime tool fails trying to parse the binary.

That is why after fixing a missing file, you must still **verify artifact contents/size/checksum against a trusted source** and run smoke tests. A passing `docker build` exit code is never enough to guarantee image quality.

### 11.4. Docker Desktop vs. Linux Host

On Windows/macOS with Docker Desktop:

- File sharing passes through a VM layer; permissions and mount semantics can differ from native Linux.
- Windows host paths like `C:\...` are client/host paths, not Linux build stage paths.
- Git permission bits, `COPY --chmod`, and directory owners should be verified inside Linux images.
- Filename case mismatches can stay hidden on developer machines.
- PowerShell does not use POSIX heredoc `<<'EOF'` like Bash; translate lab commands to your shell's syntax.
- Runtime bind mounts may expose host files, whereas Docker build context still obeys context/ignore rules.

Never work around issues by running Docker Desktop or CI runners as Administrator/root before accurately classifying the error.

### 11.5. Remote Buildx Builders and Credentials

Buildx supports multiple builder drivers:

```bash
docker context show
docker buildx ls
docker buildx inspect
```

These commands identify the selected builder (and sometimes capabilities/platforms). If a build accesses private Git/SSH dependencies, BuildKit may require proper SSH forwarding or secret mounts. **Never** copy private SSH keys into an image to "fix Permission denied." Verify:

- Private source URL/host, network policy, and CA/proxy if applicable.
- CI job and builder identities/permissions.
- Secret mount ID matching between Dockerfile and build invocation.
- Where the secret file resides and whether the `RUN` user can read the mount.
- Whether local caching masked an auth step that CI must execute fresh on a new runner.
- Whether logs inadvertently printed credentials; if so, handle per security policy.

### 11.6. Never Use Stale Cache to Claim a Build Is Reproducible

If `docker build` on a developer laptop cached a step yesterday while CI's cold build fails today, do not assume "CI's Docker is broken." The build recipe may omit declared inputs or fetch unpinned dependencies from a source no longer reachable.

You may use `--no-cache` **during controlled diagnostics**, only after recording context and isolating the error; it increases build time/network/disk and will not fix ignored files. Truly reproducible builds require governed source revisions, lockfiles, base digests, build args, dependency sources, and smoke tests on the target platform.

## 12. Repeatable Runbook for Build Failures

### 12.1. Step 1 — Capture the Exact Build Command and Failure Point

Record **credential-free** details:

- Full build command and **trailing positional context** (e.g., `.` vs. `./app`).
- Current working directory, Dockerfile `-f`, Compose file/build fields.
- Docker context, Engine/Buildx builder identity/driver.
- Commit SHA/build input revision and platform.
- Failing BuildKit step: `COPY`, `RUN`, or `COPY --from`.
- Full error text within the **relevant log slice**; redact tokens, private paths, and environment secrets.
- Presence of any Dockerfile-specific ignore file.
- Timestamp and CI/local/remote conditions.

You never need to attach the entire source repo, secrets, API keys, or `env` dumps just to prove a file error.

### 12.2. Step 2 — Verify Context, Dockerfile, and Ignore Rules

```bash
pwd
docker context show
docker buildx ls

# In the actual context root, inspect only filenames/modes:
ls -la
ls -la app

# Target the right Dockerfile; run build with readable logs:
docker build --progress=plain -f Dockerfile -t local/debug-build .
```

If invoked via Compose:

```bash
docker compose config
docker compose config --services
docker compose build api
```

Never paste unredacted `compose config` into places lacking secret access. Once context is confirmed, inspect `.dockerignore` and any Dockerfile-specific ignore rules. If `COPY` requests `a/b.txt`, **`a/b.txt` must exist inside the effective context**, not merely in a parent folder.

### 12.3. Step 3 — Pinpoint the Actor Reading the File

Ask: "Did it fail before the builder received the source file, or after it was copied into the stage?"

```mermaid
flowchart TD
    Err["Build failed: path or permission"] --> Step{"Which instruction?"}
    Step -->|COPY/ADD source| Ctx["Check context root,\nignore, filename, symlink"]
    Step -->|RUN| Stage["Check stage filesystem,\nWORKDIR, USER, owner/mode"]
    Step -->|COPY --from| From["Check source stage/image,\noutput path, and target"]
    Step -->|Secret/SSH/Git| Secret["Check mount/auth/agent,\nnetwork, UID/mode"]
    Ctx --> Fix["Apply smallest fix"]
    Stage --> Fix
    From --> Fix
    Secret --> Fix
    Fix --> Build["Rebuild with right config"]
    Build --> Verify["Inspect artifacts + smoke test"]
```

A `permission denied` inside `RUN` calls for checking stage user/owner/capabilities; `failed to compute cache key` on `COPY` calls for checking context/ignore/path. Never "fix" both with `chmod -R 777`.

### 12.4. Step 4 — Test One Hypothesis at a Time

| Hypothesis | Safe test | Appropriate adjustment |
| --- | --- | --- |
| Wrong context root | Print working dir/build command, verify relative source paths | Fix positional context or `build.context` |
| Unexpected Dockerfile | Print resolved `-f` or `build.dockerfile` | Select the right Dockerfile |
| Ignore file excludes source | Review patterns and exceptions | Narrow ignore rule minimally |
| Filename case mismatch | Compare exact Git checkout names | Standardize names/paths consistently |
| Missing in clean checkout | Check source revision, generation steps | Commit or generate properly |
| In context yet not copied | Check stage filesystem/instruction order | `COPY` into stage before `RUN` |
| `RUN` user lacks permission | Inspect `USER`, owner/mode/parent directory | Minimal `chown`/`chmod` or change output path |
| Script lacks exec bit/CRLF | Inspect mode/shebang/line endings on test file | `COPY --chmod` / normalize LF |
| Wrong `--from` path | Log artifact generation & list output path | Fix stage name/output reference |
| Unreadable secret mount | Check mount ID, UID/mode without printing secret | Grant access to target UID |
| Remote builder lacks auth | Inspect builder identity/network/credential policy | Fix approved auth/SSH forwarding |
| Builder disk/inodes full | Check metrics on the actual builder filesystem | Expand capacity or GC per owner policy |

A test resolving a hypothesis is **evidence**, unlike a build that "happened to pass." After each edit, rebuild with the right context and a dedicated image tag, verify the failing step cleared, and avoid mixing unrelated edits.

### 12.5. Step 5 — Verify the Image Artifact, Not Only Exit Code 0

After a successful build:

```bash
docker image inspect --format \
  'image_id={{.Id}} default_user={{.Config.User}}' \
  local/context-troubleshooting:ok

docker run --rm local/context-troubleshooting:ok
```

For real apps, run startup smoke tests, check health endpoints, verify output artifacts contain no secrets, and confirm OS/arch, dependencies, and runtime permissions. If Buildx builds multi-platform and pushes straight to a registry, local `docker image inspect` may not have the image; check digest/provenance from build/push/registry per workflow.

### 12.6. Step 6 — Record Reproduction and Prevention

A clear problem record:

```text
Service: api
Source commit: <revision>
Build command: docker build -f docker/Dockerfile .
Build context root: repository/
Instruction failed: COPY config/app.yaml /app/app.yaml
Symptom: file not found in build context
Evidence: config/app.yaml excluded by .dockerignore
Fix: narrow pattern + keep unrelated secrets excluded
Verification: plain build PASS, artifact file checked, startup PASS
Preventive action: CI clean-checkout build + ignore rule review
```

This is an **illustrative template**, not a real incident record. State context/limitations clearly and scrub private identifiers before sharing outside authorized teams. Never assume a fix is complete solely because a path edit compiled without running an image startup check.

## 13. Security: Fixing Build Errors Without Breaking Trust Boundaries

### 13.1. Broad Build Contexts Expose Data Before `COPY` Even Runs

A common misconception is: "If the Dockerfile doesn't `COPY .env`, host secrets never reach the builder." With a broad context, the build tool collects/sends context inputs to the builder per `.dockerignore` and BuildKit mechanics. With remote builders or CI outside the same trust boundary, **putting sensitive data into an uncontrolled context is itself a risk**, even if omitted from the final image.

Protect inputs:

1. Pick the **smallest context** that satisfies the build.
2. Use `.dockerignore` to exclude `.env`, private keys, credentials, runtime data, local caches, and unneeded backups.
3. Review Dockerfile-specific ignore files and any named build contexts.
4. Avoid blind `COPY . .` in projects holding secrets without knowing context filters.
5. Keep secrets out of source repos and build contexts; use a secret manager / BuildKit secret mounts.
6. Scan final artifacts, image layers, logs, and build provenance per supply-chain policy.

**Caution:** `.dockerignore` is not an absolute access-control boundary against someone authorized to edit the Dockerfile/ignore/context, nor does it replace a secrets manager. It is a helpful input control paired with repo permissions, build pipeline governance, and code review.

### 13.2. Never Put Secrets in `ARG`, `ENV`, or `RUN` Logs

Example **not to use**:

```dockerfile
FROM alpine:3.21
ARG TOKEN
RUN echo "$TOKEN"
```

Build args can appear in image history, provenance, or logs depending on pipeline/frontend; echoing tokens leaks them directly into build output. Also avoid:

```dockerfile
COPY private-key.pem /root/private-key.pem
RUN rm /root/private-key.pem
```

`RUN rm` only deletes the file from a newer layer; **it does not remove the secret from prior layers** or build caches. If a credential was baked into an image, run incident response/rotation, fix the build pipeline, and rebuild cleanly—do not add `RUN rm` and call it safe.

Instead, use approved BuildKit secret mounts/SSH mounts and ensure `RUN` commands never copy secrets into artifacts or logs. The `RUN` user still needs read permission on the mount, **scoped strictly to that step**.

### 13.3. Never Use `--privileged` or Disable Sandboxes for Missing Permissions

Risky "quick fixes":

- Running the Docker daemon/builder with unnecessary elevated privileges.
- Adding `privileged: true` to builders/containers for a simple file mode error.
- Disabling SELinux/AppArmor/seccomp or rootless policy without identifying what blocked it.
- Running `chmod -R 777` on source trees, build contexts, or shared volumes.
- Mounting `/var/run/docker.sock` into a build container to "debug."
- Expanding context to `/home/user` so `COPY ../config` works.
- Copying secrets into the Dockerfile/image and deleting them later.
- Running `docker system prune -a --volumes` to "refresh cache" on a `COPY not found`.
- Removing `.dockerignore` entirely to bypass one pattern and pulling in credentials/logs.

These actions might get past the error message while introducing security holes or data loss. **Fixing the exact path, permissions, or ignore rules** is smaller and reproducible.

### 13.4. Host Source Read Rights Differ from Final Image File Permissions

| Permission | Who needs it | Verification |
| --- | --- | --- |
| Read source in local context | Client/builder per build mode | Source is in context and actor can read it |
| `COPY` into image | Build frontend/layer creation | `COPY` succeeds; target file sits at expected path |
| Read artifact in `RUN` | Stage user/process | `USER`, owner, mode, parent traversal |
| Execute script in `RUN` | Stage process and executable/interpreter | Execute bit, shebang, LF, binary arch |
| Read BuildKit secret mount | Authorized `RUN` process | Secret ID + mount uid/gid/mode, never print content |
| Read file at container runtime | Runtime user, mounts, LSM | Container inspect, filesystem perms, app smoke test |

**Do not equate** host source permissions with permissions inside the final image. `COPY --chown=10001:10001` sets ownership at the **image destination**; it cannot fix a source completely outside the context or blocked by host ACLs prior to `COPY`.

### 13.5. Pre-Build Fail-Fast Checks Save Risk and Cost

Pipelines can validate explicit preconditions **before** invoking BuildKit:

- Artifact-generation steps completed with expected names/paths.
- Repository/commit checked out cleanly, with Git submodules/LFS materialized if used.
- `Dockerfile` and `.dockerignore` are present and no rule excludes mandatory inputs.
- Context excludes known credential patterns.
- Source paths have exact case and critical file modes preserved on checkout.
- Build args/target/platform are explicit, and secret mounts use secure delivery.
- Builder has sufficient disk/inodes/quota, read permissions, and network access for dependencies.

Never dump secrets into public temp files or archive unredacted context tarballs for diagnostics. You may log existence/names of **non-sensitive files**; never log keys or tokens.

### 13.6. Post-"Fix" Checks That Catch Hidden Bugs

Even after a build succeeds, subtle bugs can remain:

- `COPY . .` accidentally captured locally generated files, making CI non-reproducible.
- Wrong executable bit causes runtime failure even though build stages never ran the script.
- `.dockerignore` stripped runtime fixtures/templates needed at runtime.
- Non-root `USER` cannot read config copied with mode `0600`.
- Image built for an incompatible architecture.
- Build reused stale/untrusted dependency cache or files from the wrong commit.
- A secret landed in a layer or output artifact despite silent logs.
- Compose `build.context` was fixed yet deployment still references an old image tag.

Acceptance should require **build → artifact check → smoke/integration test → scan/provenance → deploy by digest → monitor**. Build exit code 0 is just one link in the chain.

## 14. Practice Scenarios to Analyze

### 14.1. A — `COPY package.json` Fails in CI

Repository:

```text
repo/
├── package.json
├── Dockerfile
└── .dockerignore
```

`.dockerignore` has `*.json`. Dockerfile runs `COPY package.json ./`.

**Diagnosis:** The file exists at context root yet is excluded by the ignore rule. Narrow the rule or add `!package.json`. Do not attempt `RUN cat package.json`, `chmod 777`, or `--no-cache`.

### 14.2. B — Dockerfile in Subdirectory Causes Context Mistake

`docker build -f docker/Dockerfile ./docker` fails `COPY src/ /app/src/` even though source is in `repo/src/`.

**Diagnosis:** Dockerfile path and context are independent arguments; `./docker` lacks `repo/src/`. Keep `-f docker/Dockerfile` while passing `.` at repo root as context, and check root `.dockerignore`. Do not expect `WORKDIR` to fix source paths.

### 14.3. C — Passes Locally, CI Misses Generated File

Local disk has `generated/client.py` generated by the IDE; CI clones a clean commit and `COPY generated/client.py` fails missing.

**Diagnosis:** Source is absent from clean checkout. Add a versioned generation step or generate inside the build stage. Do not commit credentials or dump the local workspace into CI.

### 14.4. D — Multi-Stage `COPY --from` Misses JAR

Stage `build` creates `/src/build/libs/api-2.0.jar`, yet the final stage runs:

```dockerfile
COPY --from=build /src/build/libs/app.jar /app/app.jar
```

**Diagnosis:** Output filename mismatch; unrelated to host build context. Inspect build task/artifact path, fix the path or stabilize output naming, verify the release artifact, and test running the app.

### 14.5. E — Script Exists Yet `RUN` Reports Permission Denied

`COPY scripts/build.sh /usr/local/bin/build.sh` succeeds, then `RUN /usr/local/bin/build.sh` fails.

**Diagnosis:** Check file mode, shebang, interpreter, and active `USER`. Use `COPY --chmod=0755` or `RUN chmod` appropriately if missing the execute bit. If CRLF, normalize to LF; never open permissions across the whole directory.

### 14.6. F — Image Sets `USER 10001` and `RUN npm ci` Fails

An image sets `USER 10001:10001` before `RUN npm ci`, yet the working directory or cache/home directory is owned by root.

**Diagnosis:** File/directory ownership inside the **build stage** prevents UID 10001 from writing. Create/`chown` the exact paths before `USER`, or install in a suitably privileged stage before dropping privileges for runtime. Never run production as root just because a build step wrote a cache.

### 14.7. G — Builds on Docker Desktop, Linux CI Reports `Config` Not Found

Actual directory is named `Config/`, Dockerfile runs `COPY config/ ...`.

**Diagnosis:** Filename case mismatch hidden by a case-insensitive dev filesystem. Align names/paths in Git and Dockerfile; verify on a clean Linux checkout.

### 14.8. H — BuildKit Secret Mount Unreadable

Dockerfile uses `RUN --mount=type=secret,id=private_npm ...` under UID 10001; the secret mount defaults to owner/mode unreadable by that user.

**Diagnosis:** Check secret ID, mount target, and `RUN` secret UID/GID/mode. Use supported mount options, never print tokens, and never `COPY` secrets into the image. Read **redacted** logs to separate missing secret, bad permissions, and registry network errors.

### 14.9. I — Build Succeeds Yet App Misses Config at Runtime

Dockerfile ran `COPY config.yaml /app/config.yaml`, yet Compose mounts `./config:/app:ro`, obscuring the image's `/app/config.yaml`.

**Diagnosis:** This is a **runtime mount** issue, not build context. Inspect `docker inspect .Mounts` and Compose config. Do not rebuild endlessly when runtime mounts mask image files.

### 14.10. J — Buildx Remote Git Context Misses Uncommitted Edits

A developer edits `src/app.js` locally, yet builds via a remote Git URL pointing to an older commit.

**Diagnosis:** The builder uses the Git snapshot, not the local working tree. Commit/push and pin the right ref per workflow, or intentionally use a local context; never pass private sources over unapproved URLs.

### 14.11. K — Build Fails with `no space left on device`

`docker system df` shows Build Cache growing rapidly; CI builder uses the `docker-container` driver whose filesystem is nearly full.

**Diagnosis:** Not a source path bug; inspect builder identity, cache/GC/disk/inode metrics on the actual host. Expand disk or run builder cleanup per owner policy—never reach for daemon-wide `docker volume prune` first.

### 14.12. L — Build Succeeds Yet Image Contains an LFS Pointer File

The pipeline skipped Git LFS download; `COPY assets/model.bin` succeeded because Git checkout held a small pointer text file.

**Diagnosis:** Verify artifact checksum/size against a trusted source; configure LFS materialization at the proper step. Add smoke tests to catch bad artifacts at build time rather than waiting for runtime.

## 15. Review Questions and Acceptance Checklists

### 15.1. Self-Check Questions

1. What does the trailing `.` mean in `docker build -f docker/Dockerfile .`?
2. Does `-f` change the Dockerfile or the build context?
3. Does `WORKDIR` affect `COPY` source paths or destination paths?
4. In `COPY app/config.yaml /app/config.yaml`, where is the source taken from?
5. Why is `COPY ../secret` not a valid way to grab files outside the context?
6. What layers should you inspect for `failed to calculate checksum ... not found`?
7. How does a file present on the host yet excluded by `.dockerignore` affect the build?
8. What role does the order of `!` rules play in `.dockerignore`?
9. Where can a Dockerfile-specific ignore file be placed?
10. Does `.gitignore` always behave identically to `.dockerignore`?
11. Does `COPY --from=build` read from the host or from the build stage's filesystem?
12. When a build stage outputs `server.jar` while the final stage runs `COPY ... app.jar`, what should you check?
13. Why can `RUN cat file` fail even when `COPY file` just succeeded?
14. Does `COPY --chown` modify host source permissions or image destination permissions?
15. When a script fails to run, how do you distinguish execute bit, shebang, CRLF, and interpreter?
16. Does `COPY --chmod` apply identically across all Dockerfile frontends and OSes?
17. Why is `chmod -R 777` an insecure remediation?
18. How does a BuildKit secret mount differ from `COPY secret` in lifecycle?
19. How does `Permission denied` while sending context differ from `Permission denied` in `RUN`?
20. Why can local Docker Desktop and Linux CI behave differently regarding filename case?
21. How does a clean Git checkout differ from a local working tree for generated/untracked files?
22. With unmaterialized Git LFS, does the error only happen at `COPY` or can it surface at runtime?
23. How do `build.context` and `build.dockerfile` resolve in Docker Compose?
24. Which command inspects final configuration when merging multiple Compose files?
25. How does the Buildx `docker-container`/remote driver affect filesystem/cache diagnostics?
26. Why doesn't `docker build --no-cache` fix ignored files?
27. Under what conditions do disk/inodes/quotas cause builder errors?
28. When a runtime bind mount masks an image file, is rebuilding the image guaranteed to fix it?
29. Why should you run a smoke test after fixing a `COPY` error?
30. Which metadata should be recorded so another team can reproduce the failure and verify the fix?

### 15.2. Preflight Checklist Before Attempting a Fix

- [ ] Confirmed exact repository revision, shell working directory, and Docker context.
- [ ] Recorded exact build command; checked the **trailing context argument**.
- [ ] Identified the actual `-f`/Dockerfile path in use.
- [ ] If using Compose, identified `build.context`, `build.dockerfile`, and final merged output.
- [ ] Distinguished local directory, Git, tar, stdin/empty, or named build context.
- [ ] Read `.dockerignore` and any Dockerfile-specific ignore file on the right builder.
- [ ] Verified source path/case/spaces/symlinks inside the effective context.
- [ ] Checked source presence in a clean checkout and ensured generated files were built.
- [ ] For multi-stage builds, verified exact stage names and artifact paths.
- [ ] For scripts, verified execute bits, LF/shebang/interpreter.
- [ ] For permission errors, identified the actor: client, builder, `RUN` process, secret/SSH mount.
- [ ] Checked UID/GID/owner/ACL/parent directory traversal, plus rootless/userns if applicable.
- [ ] Captured BuildKit logs with `--progress=plain` and shared only authorized excerpts.

### 15.3. Minimal Safe Fix Checklist

- [ ] Changed only the context, `COPY` source, or ignore rule **matching the root cause**.
- [ ] Did not expand context to directories containing unneeded secrets.
- [ ] Did not delete `.dockerignore` wholesale just to force a build through.
- [ ] Did not use `chmod -R 777` or broad privileges where `chown` on a single directory suffices.
- [ ] Did not arbitrarily add `privileged`, Docker socket, or disable LSM/seccomp/rootless.
- [ ] Delivered secrets via BuildKit mounts rather than `COPY`/`ENV`/`ARG`.
- [ ] Ensured build scripts have proper execute rights and interpreters inside the image.
- [ ] Produced generated artifacts at the right step, name, and target platform.
- [ ] Ordered Dockerfile `USER` cleanly: minimal ownership assigned before non-root `RUN`.
- [ ] Verified changes do not accidentally include private files or huge caches.

### 15.4. Post-Build Verification Checklist (After Build Passes)

- [ ] Build completed with the right context, Dockerfile, target, platform, and revision.
- [ ] Artifact actually contains required files/outputs at the exact path, case, and mode.
- [ ] Multi-stage copies the right artifact from prior stage without leaking build secrets.
- [ ] Runtime container can read files under the **actual runtime user**.
- [ ] Image does not depend on untracked files from a laptop/runner.
- [ ] Executed startup/health/application smoke tests with matching metrics/logs.
- [ ] Build is reproducible from a clean checkout or approved CI environment.
- [ ] Image scan, dependency/supply-chain checks, and artifact digest comply with policy.
- [ ] No unexpected context expansion or credential leakage in layers/logs.
- [ ] CI recorded commit, build command, environment, image digest, and test results.
- [ ] Rollback/incident record created if the failure impacted a deployment.
- [ ] Do not move to another STEP or claim academic QA completion when only content authoring finished.

### 15.5. Final Decision Matrix

| Failing step | Check first | Do NOT fix by |
| --- | --- | --- |
| `COPY` source from context | Context root, `.dockerignore`, source path/case | `RUN chmod`, `--no-cache` |
| `COPY --from` | Stage output, stage name, target build/platform | Expanding host context recklessly |
| `RUN file not found` | File copied/generated yet, `WORKDIR`, `PATH` | Unrelated ignore exceptions |
| `RUN permission denied` | `USER`, owner/mode, parent dir, mounts | `chmod -R 777`, `privileged` |
| Shell script execute failed | Exec bit, shebang, LF, interpreter | Copying secrets/changing context blindly |
| Compose build missing file | Resolved `build.context`/`dockerfile`, merge | Moving Dockerfile without checking context |
| Git/CI context differs from local | Git ref, commit, submodules/LFS/generated assets | Dumping full laptop workspace into builder |
| Secret/private source fails | ID/mount UID/mode/SSH auth/network | Baking credentials into image |
| Builder storage exhausted | Builder driver, disk/inodes/quota, GC owner | Deleting data volumes host-wide |
| Runtime missing file despite PASS | Bind mounts masking image, runtime user/config | Rebuilding endlessly without checking `.Mounts` |

**Remember:** When a Docker build fails over a file, determine **which filesystem the file is being looked up in**: local/Git **build context**, a **build stage**, or a **`RUN` process** with its own permissions. `-f` chooses the Dockerfile, while the **context argument governs `COPY` sources**; `WORKDIR` moves inside the stage without expanding the context; `.dockerignore` can filter out files present on disk; and `USER`/mode/ACLs control whether `RUN` can read/write already-copied files. Use `--progress=plain`, compare context/ignore/paths, fix the least-privileged root cause, and test **the built image and runtime application** rather than trusting exit code 0 alone.
