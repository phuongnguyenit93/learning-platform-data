# Cleaning Temporary Files in the Same Layer and Avoiding False Secret Deletion

A Dockerfile may download installers, generate temporary files, and delete them before the container runs. Running `ls` inside the container no longer shows those files, yet the Docker image can still **carry their raw data in an earlier layer**. Therefore, two questions must be checked separately: **is the final filesystem clean**, and **are the image artifact and build history genuinely free of leftover data or secrets**?

This is a core topic in **Build Optimization**: reducing image size, speeding up build/push/pull times, and leveraging BuildKit caches without inadvertently distributing package caches, tokens, SSH keys, or credentials. It connects Docker Engine, images/layers, Dockerfiles, BuildKit, registries, container runtimes, Docker Compose, and supply-chain security. A small image containing a secret is still dangerous; an image whose final layer deleted a file can still be bloated and leak data.

After this lesson, you will be able to:

- Explain why `RUN rm` in a later layer **does not reclaim bytes** already stored in an earlier layer.
- Distinguish image layers, builder snapshots/caches, container writable layers, volumes, and build contexts.
- Combine installation and cache cleanup inside **a single `RUN`** when appropriate.
- Use `.dockerignore`, BuildKit cache mounts, secret mounts, SSH mounts, and multi-stage builds purposefully.
- Identify leak paths via `COPY`, `ARG`, `ENV`, `RUN`, history, image config, provenance, logs, and caches.
- Inspect images with `docker history`, `docker image inspect`, and `docker image save`, while recognizing the limits of each tool.
- Outline an incident-response procedure when a secret has appeared in a published image.

## 1. Mental Model: An Image Is a Stack of Immutable Diffs

A Docker image consists of **metadata** and ordered filesystem layers. An upper layer can add files, replace files, or mark files from a lower layer as deleted. Doing so neither edits nor erases the lower layer. When creating a container, the runtime combines the image's read-only layers and adds a **writable layer** dedicated to the container.

~~~mermaid
flowchart BT
    A["L0: base image"] --> B["L1: RUN writes 12 MiB temp file"]
    B --> C["L2: RUN rm temp file"]
    C --> D["Merged filesystem: temp file hidden"]
    B --> E["12 MiB payload still resides in L1"]
    C --> F["L2 records deletion marker (whiteout)"]
    E --> G["Image/registry may still distribute L1"]
    F --> G
~~~

In the OCI image layer format, a deletion is typically represented by a **whiteout**: the new layer's diff records that an earlier entry must be hidden from the merged filesystem view. For example, `/tmp/.wh.archive.tar` can signify deleting `/tmp/archive.tar` from a lower layer. A whiteout represents a **change**, not an overwrite or physical erasure of the previous layer's bytes.

| Concept | What can it contain? | How is it cleaned? |
| --- | --- | --- |
| Image layer | Files created/modified in a committed step | Redesign the build and release an image without that layer |
| Container writable layer | Files generated while the container runs | Remove the container when data need not persist; watch mounts |
| Bind mount / named volume | Data outside image layers | Manage/back up separately per data lifecycle |
| BuildKit cache | Intermediate snapshots and cache mounts speeding up builds | Builder cache/garbage-collection policies; distinct from removing a published layer |
| Build context | Files sent from the build host to the builder | Restrict with `.dockerignore` and context selection |
| Registry artifact | Manifest, config, layer blobs, sometimes attestations | Registry tag/digest governance, retention, and garbage collection |

Note: **not every Dockerfile line creates a filesystem layer**. `ENV`, `CMD`, and `USER` typically modify image config, while `RUN` and `COPY` can produce layers with filesystem diffs. Metadata-only instructions can still leave traces in build history or config, so "0 B layer size" does not mean "contains no sensitive information."

## 2. Reproducible Experiment: Late Cleanup vs. Same-Layer Cleanup

Use only **non-sensitive random data** to observe this behavior. The experiment builds two images where `payload.bin` is absent from the final filesystem in both, yet one image still holds the file's bytes in an earlier layer.

Create the practice directory:

~~~text
cleanup-lab/
├── Dockerfile.bad
└── Dockerfile.good
~~~

### 2.1. Unoptimized Version: Two Separate RUNs

`Dockerfile.bad`:

~~~dockerfile
FROM alpine:3.21

# Create ~8 MiB of poorly compressible data in one layer.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8

# Delete in the next layer: merged filesystem no longer shows the file.
RUN rm /tmp/payload.bin

CMD ["sh"]
~~~

Build:

~~~bash
docker build -f Dockerfile.bad -t cleanup-lab:bad .
~~~

`/tmp/payload.bin` is committed into the layer after `RUN dd`. `RUN rm` in the following step records a deletion diff; it **does not go back and rewrite** the already-built layer. This holds true even though `docker run cleanup-lab:bad ls /tmp` no longer lists the file.

### 2.2. Optimized Version: Create and Delete in the Same RUN

`Dockerfile.good`:

~~~dockerfile
FROM alpine:3.21

# Temporary file exists only during execution of one RUN step.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8 \
    && rm /tmp/payload.bin

CMD ["sh"]
~~~

Build:

~~~bash
docker build -f Dockerfile.good -t cleanup-lab:good .
~~~

Within a single `RUN` step, the builder computes the snapshot/diff after the command finishes; because the file was created and deleted in the same step, it **does not appear in that step's final filesystem diff**. The good image stays much closer to the base image size.

This technique cleans up **non-sensitive temporary files** to optimize size; it must not be treated as a completely safe way to feed secrets into a build. Secrets can still leak through build inputs, command metadata, logs, intermediate caches, or other artifacts even when the file vanishes from a filesystem diff.

### 2.3. Comparing Filesystem, History, and Image Size

Run sequentially:

~~~bash
docker run --rm cleanup-lab:bad sh -c 'test ! -e /tmp/payload.bin && echo absent'
docker run --rm cleanup-lab:good sh -c 'test ! -e /tmp/payload.bin && echo absent'

docker history cleanup-lab:bad
docker history cleanup-lab:good
docker image inspect --format '{{.Size}}' cleanup-lab:bad
docker image inspect --format '{{.Size}}' cleanup-lab:good
~~~

Both containers normally print `absent`, yet `history` and `Size` for `bad` reveal a step that stored significant data. Because the content was random bytes, it compresses poorly compared to all-zero files, making archive comparisons clear. Exact sizes vary by base image version, builder, layer storage/compression, and data sharing.

| Observation | `cleanup-lab:bad` | `cleanup-lab:good` |
| --- | --- | --- |
| File inside container after build | Absent | Absent |
| `RUN` step creating the file | Layer holds 8 MiB | Step diff does not retain the file |
| File deletion step | Separate layer records deletion | Same step as creation |
| `docker history` | Shows a step adding data | No need to store temp data in final image |
| Final image size | Typically larger | Typically noticeably smaller |

### 2.4. `docker image save` Differs from Container Export

~~~bash
docker image save --output bad-image.tar cleanup-lab:bad
docker image save --output good-image.tar cleanup-lab:good
~~~

`docker image save` exports the image along with its layers, so `bad-image.tar` is typically larger. In Bash/zsh you can check with `ls -lh bad-image.tar good-image.tar`; in PowerShell use `Get-Item bad-image.tar, good-image.tar | Select-Object Name, Length`.

By contrast, `docker export` exports a container's **merged filesystem**, discarding image layer history. It may not reveal whiteout-hidden files. Therefore, **never use `export`, `ls`, or `docker run` to conclude a secret has disappeared from an image**.

Use only the test images from this section when creating archives; never export/save a real image suspected of containing secrets into unauthorized shared locations.

## 3. Cleaning Files at the Right Time: Dockerfile Patterns

Most issues arise when downloading dependencies, unpacking tools, running package managers, or copying artifacts and cleaning up in a separate layer.

### 3.1. Debian/Ubuntu: `apt-get update` and Package Lists

Pattern prone to bloated layers:

~~~dockerfile
# Unoptimized: apt lists are committed in an earlier layer.
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends ca-certificates
RUN rm -rf /var/lib/apt/lists/*
~~~

Better pattern:

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

`apt-get update` and `apt-get install` belong in the same `RUN` so stale cached package lists do not collide with installs and list files are removed before the layer commits. Use `--no-install-recommends` when the workload does not need recommended packages, and test actual dependencies.

**Distinguish two types of data:** package lists under `/var/lib/apt/lists` are distinct from `apt` download caches in `/var/cache/apt`. Base image configurations and Dockerfile frontends can affect caching; before adding extra cleanup commands, verify which paths the package manager actually writes to.

### 3.2. Alpine: Prefer `apk --no-cache`

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
~~~

`apk add --no-cache` avoids retaining apk's ordinary index cache inside the image during that install pattern. If you download temporary archives or build custom dependencies, manage any generated files separately. Do not assume `--no-cache` covers every cache type of every command.

### 3.3. pip and npm: Package-Manager Cache Differs from Runtime Dependencies

Example installing Python packages from a supplied requirements file:

~~~dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
~~~

`--no-cache-dir` keeps pip from writing unnecessary download cache for runtime, while **installed libraries must remain present**. This snippet requires the project to provide `requirements.txt` and `src/`; it will not run standalone without those files.

For npm, another pattern for a Node app with a lockfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

`npm ci` relies on the lockfile, and the dependency directory must stay for runtime; package download cache under `/root/.npm` goes into a **BuildKit cache mount** instead of a committed layer. This pattern assumes appropriate runtime permissions, a `package-lock.json`, and `src/server.js`. If switching to a non-root user for later `RUN` steps, configure matching `uid/gid` on the cache mount and writable paths.

### 3.4. Downloading, Unpacking, and Deleting Archives

Poor pattern:

~~~dockerfile
RUN curl -fsSL https://example.invalid/tool.tar.gz -o /tmp/tool.tar.gz
RUN tar -xzf /tmp/tool.tar.gz -C /opt/tool
RUN rm /tmp/tool.tar.gz
~~~

Sound pattern for **grouping operations**:

~~~dockerfile
RUN curl -fsSL https://example.invalid/tool.tar.gz -o /tmp/tool.tar.gz \
    && tar -xzf /tmp/tool.tar.gz -C /opt/tool \
    && rm /tmp/tool.tar.gz
~~~

The `.invalid` domain is an illustrative placeholder, **cannot be downloaded**, and is not a runnable lab command. Real Dockerfiles require trusted sources, checksum/signature verification, and proper failure handling/cleanup. Simply grouping steps into one `RUN` does not verify the safety of downloaded content.

## 4. Layer Optimization Does Not Mean Merging All Commands

Each Dockerfile edit causes the builder to re-evaluate cache reuse. Merging every step into one monolithic `RUN` means a small edit invalidates too much work and makes logs hard to diagnose.

A generally sensible order:

1. Select a suitable, maintained base image.
2. Install relatively stable system dependencies, cleaning temporary files of **that exact install step**.
3. Copy manifests/lockfiles first and install application dependencies; use cache mounts where suitable.
4. Copy frequently changing source code afterward.
5. Build/test artifacts; split into stages if heavy build tools are needed.
6. Carry only runtime artifacts, configure a non-privileged user, and set required metadata in the final image.

~~~mermaid
flowchart TD
    A["Dockerfile or build context change"] --> B["BuildKit checks step cache"]
    B --> C{"Do step inputs still match cache?"}
    C -->|Yes| D["Reuse cache"]
    C -->|No| E["Run new build step"]
    D --> F["Produce final artifact"]
    E --> F
    F --> G["Inspect image size, history, and contents"]
~~~

Before/after example:

~~~dockerfile
# Poor for cache: source changes break dependency-install cache.
COPY . .
RUN npm ci --omit=dev
~~~

~~~dockerfile
# Better with a lockfile:
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
~~~

**Dual goal:** keep extraneous files out of the image **and** reduce how often dependencies must be redownloaded/reinstalled. There is no fixed target layer count for every project; effectiveness must be measured by build time, cache hit rate, image size, maintainability, and security requirements.

## 5. Block Data Early from Build Context with .dockerignore

A dangerous anti-pattern:

~~~dockerfile
FROM alpine:3.21
COPY . /app
RUN rm -f /app/.env /app/id_rsa
~~~

If both files sit in the build context without being ignored, the `COPY` step **already saved them into the earlier layer**. `RUN rm` merely hides them from the final filesystem; their bytes can still be extracted from the image.

Create `.dockerignore` before building:

~~~dockerignore
.git
.env
.env.*
**/.env
**/.env.*
*.pem
*.key
id_rsa
**/id_rsa
lab-token.txt
node_modules
__pycache__
coverage
tmp
*.log
~~~

Adapt the list to your project and real build context. Do not exclude a build output directory if your workflow needs to copy it, yet **never let credentials or private keys enter the context simply because `COPY . .` is convenient**. With multiple Dockerfiles or named build contexts, verify the semantics and precedence of each applicable ignore file.

**Two key limits:** `.dockerignore` filters only files in the build context sent to the builder; it **does not stop** a `RUN` command from downloading a file from the Internet, cloning authenticated source, or reading a secret from `ARG`. Nor does adding a file to `.dockerignore` **erase secrets already committed into a previously published image**.

## 6. Where Else Can Secrets Persist Outside the Final Filesystem?

The security problem goes beyond bytes hidden by whiteouts.

| Leak vector | Unsafe example | Why `rm` fails to solve it |
| --- | --- | --- |
| Committed layer | `COPY .env /app/.env` then delete in later `RUN` | Copy layer still holds the payload |
| Image config | `ENV API_TOKEN=...` | Environment variables can live in image metadata |
| Build arguments | `ARG TOKEN` used in a build command | Build args are not a secret channel; may appear in history/metadata/provenance depending on build |
| Command history | `RUN echo "token-value" ...` | Command/value can appear in build history, logs, or metadata |
| Build logs | Printing tokens while debugging, `set -x`, verbose tools | Logs exist independently of filesystem layers |
| BuildKit cache | Intermediate steps or exported caches containing sensitive data | Deleting a file in the final stage does not revoke all caches/snapshots |
| Provenance/attestations | Some modes record build arguments/source info | Artifact metadata has a lifecycle separate from container files |
| Registry and replicas | Images pushed and pulled across hosts | Moving a tag does not erase all blobs/copies of old digests |

### 6.1. `ENV` and `ARG` Are Not Secret Vaults

Two patterns **never to use with real credentials**:

~~~dockerfile
# UNSAFE PATTERN — illustrative only; never build with real tokens.
FROM alpine:3.21
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
RUN rm /tmp/token
~~~

~~~dockerfile
# UNSAFE PATTERN — ENV values can persist in config.
FROM alpine:3.21
ENV PRIVATE_TOKEN=do-not-store-credentials-here
~~~

`ARG` is for ordinary build parameters (e.g., dependency versions or targets), not secrets. `ENV` writes variables into the image config; even if a later command attempts to overwrite the variable with an empty string, earlier values may remain in history/metadata or caches. Never use `ENV SECRET=...` to pass keys to production apps.

When diagnosing an image, commands like:

~~~bash
docker history --no-trunc cleanup-lab:bad
docker image inspect --format '{{json .Config.Env}}' cleanup-lab:bad
~~~

should only be run and shared for **non-sensitive experimental images**. For real images, history and environment outputs can expose internal details; scrub outputs before pasting into CI logs, tickets, or chat.

### 6.2. What Multi-Stage Builds Help With—and What They Do Not

Multi-stage builds let the runtime stage receive only runnable artifacts:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN mkdir -p /out \
    && printf 'ready\n' > /out/app.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=build /out/app.txt ./app.txt
USER 10001:10001
CMD ["cat", "/app/app.txt"]
~~~

The final image need not inherit tools and temporary files from `build`. This shrinks image size and runtime footprint. However, **intermediate stages and builder caches can still exist or be exported**. Multi-stage builds do not make it safe to drop secrets into a build stage. Secrets must flow through proper channels and never be written to files, logs, or artifacts.

### 6.3. BuildKit Secret Mount: Temporary Use Without COPY

Create a separate `Dockerfile.secret`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# File is mounted only for the RUN step declaring it.
RUN --mount=type=secret,id=lab_token,required=true \
    sh -c 'test -s /run/secrets/lab_token && echo "secret mount available"'

# Subsequent steps no longer have that secret mount.
RUN test ! -e /run/secrets/lab_token
CMD ["sh", "-c", "echo build completed"]
~~~

For this lab—**using only a synthetic string**—create `lab-token.txt` on the host containing `synthetic-lab-value`, ensuring `.dockerignore` excludes it from the build context. Then build:

~~~bash
docker build --secret id=lab_token,src=lab-token.txt -f Dockerfile.secret -t cleanup-lab:secret .
docker run --rm cleanup-lab:secret
~~~

In the first step, BuildKit mounts the file at `(default) /run/secrets/lab_token` strictly while that command runs. The next step verifies the path is no longer mounted. Nothing in this example prints the file's **contents**; it prints a message only confirming presence.

Secret mounts are designed to keep secret values out of final filesystem layers. Still, **commands consuming the secret** can accidentally write its content to artifacts, stdout, or logs, so code review and output checks remain essential. Without `required=true`, omitting a secret may not immediately fail at mount time; for mandatory secrets, specify `required=true` to fail fast.

**Typing note:** trailing `\` line continuations inside Dockerfile blocks follow Dockerfile syntax, not PowerShell line-continuation syntax. Host `docker build` commands here are written as single lines so they work across Bash, zsh, and PowerShell with Docker CLI.

### 6.4. BuildKit SSH Mount: Instead of Copying Private Keys

When accessing a Git repository over SSH during a build, BuildKit can forward an authorized SSH agent/key with `--mount=type=ssh`, for example:

~~~dockerfile
# Illustrative syntax; requires git/ssh client and proper known_hosts.
RUN --mount=type=ssh git clone git@github.com:example/private-repo.git /src
~~~

At build time you can pass `--ssh default` when the environment has a suitable SSH agent. This is illustrative syntax, **not a complete runnable command** without a client, agent, and `known_hosts`, and you should never disable host key verification just to make it pass. Never `COPY` a private key into an image and delete it after cloning. Consider fetching dependencies in CI or using an organization-managed credential mechanism.

## 7. Distinguishing Three Types of Cache

The word "cache" causes confusion because multiple layers serve different roles.

| Cache | Example | Ends up in final image? | How to manage |
| --- | --- | --- | --- |
| Package-manager cache **written into a layer** | `/root/.npm` created by `RUN npm ci` | **Possibly yes** unless cleaned in the same step or mounted | Avoid committing to image; clean in same `RUN` or use cache mount |
| BuildKit **cache mount** | `RUN --mount=type=cache,target=/root/.npm` | Cache mount data is not automatically committed as an image layer | Builder cache policy, sharing/access permissions |
| BuildKit **layer/snapshot cache** | Intermediate build outputs reused across builds | Not all intermediate caches are layers of the final artifact | Builder GC, controlled cache export/import |

Running `docker builder prune` or `docker buildx prune` frees builder caches, yet **neither revokes secrets pushed to a registry** nor leaves subsequent builds as fast. Before pruning caches on shared runners, verify ownership, retention policies, and impact on other projects.

For cache mounts accessed by non-root users, BuildKit supports `uid`, `gid`, and `mode` when creating the cache directory. Those flags do not automatically re-own pre-existing files from an older cache. Nor should caches holding credentials be shared across jobs or teams with different trust levels.

## 8. Inspecting Images Before Release

A pre-release verification flow must answer **three distinct questions**: (1) does the final image run properly, (2) is it free of unnecessary data, and (3) are there no credentials or sensitive data in the artifact or build system?

~~~mermaid
flowchart TD
    A["Dockerfile + context"] --> B["Review .dockerignore and inputs"]
    B --> C["Build/test with BuildKit"]
    C --> D["Verify runtime and functionality"]
    D --> E["Inspect history, size, config, layers"]
    E --> F["Scan image, dependencies, and secrets"]
    F --> G{"Risks or extra files found?"}
    G -->|Yes| H["Fix build source; clean rebuild"]
    H --> C
    G -->|No| I["Release image by digest"]
~~~

For the lab images:

~~~bash
docker image inspect --format '{{.Id}} {{.Size}}' cleanup-lab:bad
docker image inspect --format '{{.Id}} {{.Size}}' cleanup-lab:good
docker history --no-trunc cleanup-lab:bad
docker history --no-trunc cleanup-lab:good
docker system df
docker system df -v
~~~

When comparing, note that `docker image inspect .Size` is one metadata-based size metric; registry transfer size can differ due to **compression**, layer sharing, and multi-platform manifests. `docker system df` reports local Engine disk usage, not copies stored in registries or on other hosts.

**Inspection commands are not absolute proof:** an image with "clean" history can hold secrets in files; an image without `.env` in its final filesystem can hold it in an earlier layer; a scanner may miss custom secret formats. Combine Dockerfile review, context checks, provenance/attestations, layer-content inspection when authorized, and appropriate security scans.

### 8.1. Controlling Build Context and Artifacts in CI

Useful pipeline review checklist:

1. Build context contains only files serving the build; `.dockerignore` is reviewed.
2. Tokens are supplied only to steps needing them via secret/SSH mounts or an equivalent platform mechanism.
3. No `ARG`/`ENV` carries secrets; verbose logging that prints credentials is disabled.
4. Build and test the exact release candidate image, recording the published artifact digest.
5. Inspect `history`, config, layers, and dependency manifests with appropriate tools; avoid printing sensitive results to public logs.
6. Enforce retention and access controls on build caches, SBOMs/provenance, registries, and CI artifacts.
7. During deployment, reference images by digest when guaranteeing staging and production run the exact tested artifact.

### 8.2. `--no-cache` Does Not Make a Secret "Never Have Existed"

`docker build --no-cache` forces build steps to re-execute instead of reusing layer caches, yet it does not erase prior builds, other tags, registry blobs, logs, or externally exported caches. If the Dockerfile still runs `COPY .env`, rebuilding without cache **still produces an unsafe image**. Fix the leak source first, then rebuild and replace artifacts.

## 9. Secret Accidentally Committed to a Layer: Incident-Response Workflow

Suppose an image contained:

~~~dockerfile
# DANGEROUS PATTERN — never use with real data.
COPY .env /app/.env
RUN rm /app/.env
~~~

Fixing the Dockerfile is necessary yet **insufficient** if the old image was saved or published. Handle in priority order:

1. **Revoke or rotate affected credentials** per incident-response procedures. Assume a secret was exposed if the layer was distributed; do not wait for proof of extraction.
2. **Determine scope:** image tags/digests, registry repositories, CI pipelines, cache exports, developer workstations, runners, deployed hosts that pulled the image, and related backups.
3. **Fix the source:** exclude files from context via ignore rules and selective copy; replace `ARG`/`ENV` with secret mounts; ensure `RUN` steps neither copy nor print secrets.
4. **Build and verify the clean image**, including history, config, layers, and scans; never reuse a digest suspected of holding a secret.
5. **Deploy the clean build**, update image references across environments, and confirm running container image IDs/digests.
6. **Clean up old artifacts** per registry policies, retention, garbage collection, and organizational authority; credential revocation remains the primary control because deleting every copy cannot be guaranteed.
7. **Audit CI and Git history:** prevent recurrence, check logs and artifacts; if the secret was also committed to Git, remediate repository history according to change-control policy in coordination with security teams.

Running `docker rmi` or retagging on a laptop changes only local state and does not remove copies on registries or other machines. Similarly, deleting a tag on a registry does not immediately purge associated digests or blobs, as retention and garbage collection may keep them around.

## 10. Common Errors and Misconceptions

| Symptom | Cause / misconception | Fix |
| --- | --- | --- |
| Image remains large after `RUN rm -rf /tmp/...` | Files were added in an earlier layer | Create/clean temp files in the same `RUN` or use multi-stage; inspect history |
| File missing from `ls`, assumed safe | Merged filesystem hides lower layers | Inspect artifacts/layers; never infer safety solely from runtime `ls` |
| `docker image save` archive larger than expected | Archive contains all image layers, including whiteout-hidden data | Compare bad/good builds, examine diffs and file origins |
| `docker export` lacks the old file | Export flattens the merged filesystem and drops layer history | Never use `export` to verify an image contains no secrets |
| Merging into one giant `RUN` slowed builds | Cache invalidates across too many steps at once | Keep stable steps separate; group only paired create/cleanup work |
| npm/pip cache still visible in image | Package manager wrote cache to a committed layer | Use `--no-cache-dir`, cache mount, or clean in the same `RUN` |
| `RUN --mount=type=secret` fails with missing file | Secret was not supplied or wrong `id` | Verify `--secret`, `required=true`, and mount read permissions |
| Secret mount works as root, fails as non-root | Incompatible `uid/gid/mode` on mount | Grant proper UID/GID/mode only for the `RUN` step needing it |
| `.dockerignore` set yet file still in image | File was downloaded/created by `RUN` or came via another context/stage | Check every source and `COPY`/`RUN` step |
| Final image lacks secret, yet history exposes it | `ARG`/`ENV`/`RUN`/metadata recorded the value | Rotate secret, fix source, rebuild, audit registry/logs/caches |
| `docker builder prune` did not shrink pushed image | Local build cache differs from registry artifact | Check image size, caches, layer sharing, and retention separately |
| `docker build --no-cache` yet issue persists | Dockerfile/inputs remain unsafe | Fix build contents, not just cache flags |
| Multi-stage still leaks information | Intermediate stage or cache export held sensitive data | Keep secrets out of stages; use mounts and govern caches |
| Build passes locally, fails permissions in CI | Cache mount or backend runs with different UID/GID | Check `RUN` user and mount/cache permissions |

## 11. End-of-Lesson Practice

### Exercise A — Prove Late Cleanup Fails to Free Layer Bytes

1. Create `Dockerfile.bad` and `Dockerfile.good` from section 2 with random data—no real secrets.
2. Build `cleanup-lab:bad` and `cleanup-lab:good`.
3. Run `test ! -e /tmp/payload.bin` in both containers to verify the file is absent in both.
4. Use `docker history` and `docker image inspect .Size` to compare sizes; explain why they differ.
5. Use `docker image save` to export both **test-data-only** images and compare archive sizes.

### Exercise B — Fix a Dockerfile with Cache and Leftover Files

Evaluate this example:

~~~dockerfile
FROM python:3.13-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends build-essential
COPY . /app
RUN pip install -r /app/requirements.txt
RUN rm -rf /var/lib/apt/lists/* /app/.env /root/.cache/pip
CMD ["python", "/app/main.py"]
~~~

Present a revised version following these principles:

- Never `COPY` `.env` into the image; filter at the build context and copy selectively.
- Place `apt-get update`, `install`, and apt list cleanup inside **a single `RUN`**.
- Use `pip install --no-cache-dir` or a BuildKit cache mount appropriately.
- Consider multi-stage builds if the compiler is needed only to build dependencies, not at runtime.
- Ensure runtime runs under a suitable user/permissions while keeping all required dependencies.

### Exercise C — Synthetic Secret with BuildKit Mount

1. Create `Dockerfile.secret` from section 6.3; use only a `lab-token.txt` containing a **synthetic** value, not a live credential.
2. Ensure `.dockerignore` excludes this file from the build context.
3. Build with `--secret id=lab_token,src=lab-token.txt`; verify `test -s` succeeds in the mounted step.
4. Verify the following `RUN` step no longer sees `/run/secrets/lab_token`.
5. Explain why this differs from `COPY`ing a token and running `RUN rm`, and name at least two other ways a careless command could still leak the secret.

### Exercise D — CI/CD Decision Making

Operations discovers a token previously passed via `ARG` in a pushed image. State the priority order of response: revoking the token, identifying digests and distribution scope, fixing the build, publishing a clean image, replacing deployments, and auditing logs/caches/registries. Explain why running `docker system prune` alone is insufficient.

### Clean Up Lab Data

Only after confirming these are strictly your lab images with no dependent containers:

~~~bash
docker image rm cleanup-lab:bad cleanup-lab:good cleanup-lab:secret
~~~

If you skipped Exercise C, tag `cleanup-lab:secret` will not exist and Docker will report it not found: remove only the images you actually built. Any tar archives exported to the host must be removed separately when no longer needed. Never run prune commands on a shared builder without authorization and clear understanding of the impact.

**Completion criteria:** you can explain immutable layers and whiteouts, demonstrate why deleting in a later `RUN` fails to remove bytes from an image, structure caches and package managers cleanly, use BuildKit secret mounts instead of `ARG`/`ENV`/`COPY` secrets, and describe the response workflow when an artifact leaks. These skills help produce smaller, faster builds with stronger security evidence before deploying via Docker Engine, Compose, or registries.

### Official References

- [Docker: Understanding image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/)
- [Docker: Dockerfile best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Optimize cache usage](https://docs.docker.com/build/cache/optimize/)
- [Docker: Build cache mounts](https://docs.docker.com/build/cache/optimize/#use-cache-mounts)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files)
- [Docker: Build attestations](https://docs.docker.com/build/metadata/attestations/)
- [Docker CLI: docker image history](https://docs.docker.com/reference/cli/docker/image/history/)
- [Docker CLI: docker image save](https://docs.docker.com/reference/cli/docker/image/save/)
- [OCI image specification: layer filesystem changes](https://github.com/opencontainers/image-spec/blob/main/layer.md)
