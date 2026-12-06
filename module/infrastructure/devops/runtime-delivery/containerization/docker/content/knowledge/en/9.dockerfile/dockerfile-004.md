# COPY, ADD, and Differences When Putting Files into an Image

## Learning Objectives

After this lesson, you will be able to:

- Explain how `COPY` and `ADD` place data into the filesystem of the **image being built**, distinguishing this from bind mounts and volumes when **running a container**.
- Write correct source/destination syntax, handling files, directories, absolute/relative paths, and filenames containing spaces.
- Clearly distinguish the three special capabilities of `ADD`: **extracting local tar archives**, **downloading URLs**, and **fetching Git repository contents**, as well as the limitations of each.
- Use `COPY --from` to transfer artifacts between stages when building multi-stage images; set UID/GID and permissions using appropriate flags.
- Combine **build context**, `.dockerignore`, BuildKit, caching, and secret-protection practices to build smaller, reproducible, and safer images.
- Read common build error messages, choose the right troubleshooting approach, and verify the differences hands-on.

## 1. The problem: putting source code, config, and artifacts into an image

A Dockerfile describes how to build an image: selecting a base image, declaring build steps, and setting default startup configuration. A common task is **putting files into the image**. For example, in a web application:

- Source code needs to be copied for compilation.
- Non-sensitive configuration files need to be available at fixed paths.
- Build artifacts need to be placed into the runtime image.
- A set of static assets might be packaged as a `.tar.gz` file.

Docker has two instructions that look similar on the surface but are not completely equivalent:

~~~dockerfile
COPY ./app /opt/app
ADD  ./assets.tar.gz /opt/assets/
~~~

In this example, `COPY` puts the source files/directories into the image; whereas `ADD` can **automatically extract** a local tar file that Docker recognizes as an archive. Both operations happen **during image build**, not while a container is handling requests.

### Data flow model

~~~mermaid
flowchart LR
    A["Build context<br/>files allowed to be sent to builder"] --> C["COPY / ADD"]
    B["Previous stage / another image<br/>via COPY --from"] --> C
    D["HTTP(S) / Git source<br/>via ADD"] --> C
    C --> E["Filesystem and metadata<br/>of image being built"]
    E --> F["docker run: container<br/>image layers + writable layer"]
    G["Bind mount / volume<br/>attached at container run"] -. "Not COPY/ADD" .-> F
~~~

Key point: **`COPY` and `ADD` are not commands to copy into a running container**. If you want to transfer files to an existing container, the Docker CLI has `docker cp`; if you want data updated independently of the image, bind mounts or volumes are typically used depending on requirements.

## 2. Quick comparison of COPY and ADD

| Criterion | `COPY` | `ADD` |
| --- | --- | --- |
| Files/directories from build context | **Yes** | **Yes** |
| Files/directories from another stage, image, or named context | **Yes**, via `--from` | Not an equivalent feature of `ADD` |
| Auto-extracts recognized **local tar archives** | **No** | **Yes**, when source is a supported local tar |
| Downloads files from HTTP(S) URLs | **No** | **Yes** |
| Fetches contents from a Git repository using supported syntax | **Not directly** | **Yes**, with supporting builder and syntax |
| Adjusts ownership and mode | `--chown`, `--chmod` where supported | `--chown`, `--chmod` where supported |
| Predictability for regular files | Very clear: copies exact files/directories | Must check whether source is tar, URL, or Git |
| Default choice when just copying files | **Preferred** | Choose only when genuinely using a special feature |

**Rule of thumb:** If the goal is "take existing files/directories from the context or another stage," start with **`COPY`**. Choose **`ADD`** when you intentionally want one of its dedicated capabilities, such as auto-extracting a local tar archive; for remote sources, you must also evaluate reproducibility, checksums, and source trust.

This is a **design recommendation**, not a rule that `ADD` is always wrong. Both instructions are valid as long as you understand source behavior and control what data enters the image.

## 3. Syntax of COPY and ADD

Both instructions have a shell-like form and a JSON array form:

~~~dockerfile
# Standard form
COPY [--chown=<user>:<group>] <src> ... <dest>
ADD  [--chown=<user>:<group>] <src> ... <dest>

# JSON form
COPY ["<src>", "...", "<dest>"]
ADD  ["<src>", "...", "<dest>"]
~~~

Lines containing `<...>` in the block above are **syntax templates**, not a runnable Dockerfile. For paths containing spaces or complex quoting, the JSON form is easier to control:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY ["my config.json", "/app/my config.json"]
~~~

This example builds successfully only when the build context contains `my config.json`.

### 3.1. Where is the source read from?

In the standard case, the source is a **path inside the build context**, not an arbitrary path on the machine running `docker build`.

~~~text
project/
├── Dockerfile
├── src/
│   └── app.js
├── public/
│   └── logo.svg
└── .dockerignore
~~~

If running:

~~~bash
cd project
docker build -t demo-copy:1.0 .
~~~

The trailing `.` is the **build context**. The builder can access `src/app.js` and `public/logo.svg` if not excluded by `.dockerignore`.

In the Dockerfile:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY src/ ./src/
COPY public/logo.svg ./public/logo.svg
~~~

**`COPY src/ ...` does not search relative to the Dockerfile's directory by an independent rule; it searches inside the build context.** When using `docker build -f path/to/Dockerfile CONTEXT`, the Dockerfile and context can reside in different places.

### 3.2. Destination is a path in the image filesystem

~~~dockerfile
FROM alpine:3.21
WORKDIR /srv/app
COPY hello.txt ./hello.txt
COPY config.json /etc/myapp/config.json
~~~

Where:

- `./hello.txt` is a relative destination based on the active `WORKDIR`, i.e., `/srv/app/hello.txt`.
- `/etc/myapp/config.json` is an absolute path in the image filesystem.
- Needed target directories may be created by the builder per instruction semantics, with appropriate default permissions.

**A trailing `/` on the destination matters**:

~~~dockerfile
COPY notes.txt /opt/notes
COPY notes.txt /opt/notes-dir/
~~~

The first command puts the file content at **`/opt/notes`**; the second places a file named **`notes.txt`** inside the directory **`/opt/notes-dir/`**.

If there are **multiple sources**, the destination must be a directory, typically written with a trailing `/`:

~~~dockerfile
COPY app.js package.json /app/
~~~

### 3.3. When the source is a directory

~~~dockerfile
COPY ./static/ /usr/share/app/static/
~~~

Docker copies the **contents inside the source directory** into the target directory, including non-excluded files/subdirectories. An empty directory or differing destination paths can yield a filesystem layout different from what you expected; inspect the result with `RUN ls -la ...` or a test container run.

If a file with the same name already exists at the destination, copying may overwrite/merge according to applicable rules; if a file and directory collide, the build may fail. Do not guess that every case will automatically wrap "one extra parent folder."

## 4. Build context and .dockerignore: deciding which files enter the image

The builder can only use sources inside the context (or specially designated sources). This isolates the build from external paths outside the context.

For example, do not expect permission to read files located outside:

~~~dockerfile
# If ../private.env is outside the build context, COPY cannot grab it as intended
COPY ../private.env /app/private.env
~~~

Modern builders may **normalize or strip parent-traversal components** in paths; the result does not allow arbitrarily escaping outside the context. The proper way is to design a context containing **only the valid files needed for the build**, rather than trying to use `../` to expand read access.

### 4.1. Using .dockerignore to shrink context and avoid accidental packaging

A `.dockerignore` file placed at the root of the build context might contain:

~~~dockerignore
.git
node_modules
dist
*.log
.env
.env.*
secrets/
~~~

These patterns are illustrative; if you intend to **COPY a prebuilt `dist` directory**, you cannot ignore it and still expect the builder to read it. Adjust to match your build strategy.

Benefits of `.dockerignore`:

- Reduces data entering the context and transfer overhead to the builder.
- Reduces accidental inclusion of dev files, logs, and credentials in the build.
- Reduces the chance of unrelated file changes invalidating caches.

However, **`.dockerignore` is not a secure secret vault** and does not replace reviewing image contents. Do not put secrets into the image via `COPY`, `ADD`, `ARG`, or build env values hoping `RUN rm` will scrub layer history.

If a source is ignored, a `COPY` or `ADD` referencing it will fail because the builder **cannot see that file**. Special cases like the Dockerfile and ignore files have rules for passing them to the builder to process build config; being available for processing does not mean they are allowed to be arbitrarily copied into the image.

### 4.2. Contexts do not have to be local directories

Docker/BuildKit also supports contexts from Git URLs, tarball URLs, or named contexts in some workflows. The principle of `COPY` remains **reading from the context provided to the builder**, while `COPY --from` lets you select another stage/image/context. With Git contexts, `.git` metadata and permission handling can differ from a local directory; do not assume every hidden repository file is present.

## 5. COPY: putting files/directories into an image cleanly

Example Node.js application structure:

~~~text
node-app/
├── Dockerfile
├── package.json
├── package-lock.json
└── src/
    └── server.js
~~~

An illustrative Dockerfile separating dependencies from application code:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

# Copy manifests first so the dependency install step caches more effectively
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Then copy application source code
COPY src/ ./src/

CMD ["node", "src/server.js"]
~~~

This example assumes a valid `package-lock.json` and a runnable `src/server.js`. Adjust base image versions, support lifecycles, and digest-pinning policies to your organization's workflow.

**Why split the two COPY steps?**

When only `src/server.js` changes, the manifest files remain unchanged; BuildKit can reuse the cache for `npm ci` if related inputs are unchanged. When the lockfile changes, the dependency install step is re-evaluated.

There is no single universal cache recipe: projects with workspaces, other package managers, build secrets, or native dependencies will have different input files and build orderings.

### COPY does not replace a package manager

`COPY package.json ...` only places files in the image; it does not install dependencies. Installation happens at `RUN npm ci` (or the equivalent tool). Distinguish:

- `COPY`, `ADD`: provide files to the build stage.
- `RUN`: executes programs inside the build environment.
- `CMD`, `ENTRYPOINT`: sets default commands when the container runs.

## 6. First special feature of ADD: auto-extracting local tar archives

This is the most commonly encountered difference.

Suppose the context contains a valid tar archive `assets.tar.gz`, containing:

~~~text
assets/
└── readme.txt
~~~

Compare:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app

COPY assets.tar.gz /app/assets.tar.gz
ADD assets.tar.gz /opt/unpacked/
~~~

Expected result:

- `COPY` keeps the compressed archive intact at **`/app/assets.tar.gz`**.
- `ADD` recognizes a supported **local tar archive** and extracts its contents into **`/opt/unpacked/`**, so `/opt/unpacked/assets/readme.txt` can appear.

Docker supports recognizing various local tar archive formats, such as uncompressed tar or tar compressed with gzip, bzip2, or xz. Extraction is decided by **content format**, not just file extension. A standard `.zip` file is **not automatically extracted by `ADD` like a tar**.

> **Especially important:** A tar archive downloaded from an **HTTP(S) URL** via `ADD` is **not automatically extracted** under the local-tar rule. For URLs, `ADD` downloads the file contents; if extraction is needed, you must add an explicit step and verify the source.

### When should you use COPY + extraction in RUN?

You may need tighter control over file permissions, paths, extraction order, and checksum verification:

~~~dockerfile
FROM alpine:3.21
COPY assets.tar.gz /tmp/assets.tar.gz
RUN mkdir -p /opt/assets \
    && tar -xzf /tmp/assets.tar.gz -C /opt/assets \
    && rm /tmp/assets.tar.gz
~~~

This example lets you inspect archive contents before extracting. However, because the archive was `COPY`ed into a layer prior to `RUN`, deleting the file in a later layer **does not necessarily reclaim bytes from the previous layer**. If size optimization is a priority, consider local tar auto-extraction via `ADD`, restructuring the build flow, or using multi-stage builds to transfer only the final artifact.

Additionally, **untrusted archives can contain unexpected paths, symlinks, permissions, or unwanted files**. Never auto-extract unverified data into sensitive system directories.

## 7. Second special feature of ADD: downloading files from HTTP(S) URLs

`ADD` can take a URL as its source:

~~~dockerfile
# Illustrative syntax; URL must exist and its content must be approved
FROM alpine:3.21
ADD https://downloads.example.org/tool/release.bin /opt/tool/release.bin
~~~

Unlike `COPY`, `ADD` asks the builder to download the content from the URL and write it into the image. This is convenient, but introduces variables:

1. The URL's content may change over time.
2. The server may stop serving the file or return an error code.
3. Network paths and proxy/TLS policies of the build environment affect the outcome.
4. Downloaded files are not automatically signature-verified merely because HTTPS was used.
5. Tar archives fetched via URL do not auto-extract like context tar archives.

### 7.1. Using checksums when fetching URLs

The Dockerfile frontend supports `ADD --checksum` for HTTP(S) sources in compatible versions. Idea:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
# Replace placeholder with an actual SHA-256 verified from a trusted source.
ADD --checksum=sha256:<actual-sha256-hex> \
    https://downloads.example.org/tool/release.bin \
    /opt/tool/release.bin
~~~

This is an **illustrative template and cannot run verbatim**. The checksum must be a real SHA-256 hex digest; if the downloaded bytes differ, the build fails instead of silently accepting new bytes.

**`--checksum` does not verify local tar archives or Git sources via this same mechanism.** It targets HTTP(S) sources per supported Dockerfile frontend syntax.

### 7.2. Downloading in RUN when complex verification is needed

If your workflow requires signature verification, SBOM checks, selective extraction, or special proxies/credentials, download explicitly inside `RUN`. With BuildKit, some cases benefit from cache mounts and secret mounts rather than embedding tokens in the Dockerfile.

Note: `RUN curl ...` **is not automatically safer or more optimal than `ADD URL`**. You still must pin versions/checksums, manage CA/TLS, check HTTP errors, and clean intermediate files in the **same build step** where appropriate.

## 8. Third special feature of ADD: content from a Git repository

BuildKit/Dockerfiles support using a Git repository as the source for `ADD` on compatible builders. Illustrative syntax example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ADD https://github.com/example-org/example-repo.git#main /opt/source/
~~~

The path above is a placeholder for an authorized repository; **it is not a recommendation to fetch a moving branch for production**.

With a Git source, the builder fetches repository/path contents at the specified ref. Refs like branch names or tags can move over time; for reproducibility, prefer verified commit refs and an appropriate pinning policy. Advanced flags like `ADD --keep-git-dir=true` control retaining Git metadata when supported by the frontend; by default, do not assume `.git` will be present in the image.

### ADD from Git vs. COPY --from

- `ADD <git-url> /dest/`: builder **fetches Git source content from a remote source** per supported ADD syntax.
- `COPY --from=build /out/app /usr/local/bin/app`: builder **copies files from the filesystem of another build stage or image**, without cloning a repository.

For primary application source code, a well-controlled workflow is typically checking out code in CI at a fixed commit and building from a verified context. For private Git repositories, use the builder's SSH/secret mechanisms, avoiding putting tokens or private keys in Dockerfiles, layers, or build logs.

## 9. COPY --from: transferring artifacts between build stages

Multi-stage builds separate the **compilation** environment from the **application runtime** environment. You can install compilers/dependencies in early stages, then move only the output files into the final stage via `COPY --from`.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder
RUN mkdir -p /out \
    && printf '#!/bin/sh\necho hello-from-artifact\n' > /out/hello \
    && chmod 0755 /out/hello

FROM alpine:3.21 AS runtime
COPY --from=builder /out/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
~~~

This is a self-contained example: `builder` creates a small shell script, and `runtime` copies that script and sets it as the entrypoint. It demonstrates stage-to-stage transfer without needing an external compiler.

Build and run:

~~~bash
docker build -t multistage-copy-lab:1.0 .
docker run --rm multistage-copy-lab:1.0
~~~

Expected output is `hello-from-artifact`.

**Key characteristics of `COPY --from`:**

- The source is read from the **specified stage's filesystem** (`builder` here), not from the initial build context.
- Source paths for a stage resolve from the **stage's root filesystem**, independent of the final stage's `WORKDIR`.
- The source can be a **stage name**, **image name**, or **named build context** depending on Dockerfile/BuildKit capabilities.
- Another stage can use a different image/architecture; you must still ensure the final artifact runs on the target platform.
- `COPY --from` does not automatically copy all runtime dependencies of an application. If a binary needs shared libraries or config files beyond the artifact, include them or pick a suitable base image.

Example pulling from an existing image:

~~~dockerfile
FROM alpine:3.21
# Illustrative only: path must exist in the source image
COPY --from=some-image:tag /some/path /usr/local/share/data/
~~~

When reproducibility matters, external images should also be version/digest pinned, just like `FROM`.

## 10. Ownership and permissions: --chown, --chmod

On Linux, files copied into an image carry UID/GID and access permissions. If the app runs as non-root while files belong to root and writable directories aren't prepared, `Permission denied` errors can occur.

### 10.1. Setting ownership with --chown

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app
COPY --chown=10001:10001 ./app/ /app/
USER 10001:10001
CMD ["sh"]
~~~

`--chown` supports context sources with `COPY` and with `ADD` where applicable on Linux. Using numeric UID/GID avoids relying on usernames/group names existing in `/etc/passwd` and `/etc/group`. If using `--chown=appuser:appgroup`, the names must resolve within the image/stage filesystem.

**Setting ownership does not grant write access everywhere**: permission bits, read-only mounts, user namespaces, AppArmor/SELinux, and runtime policies can still apply.

### 10.2. Setting mode with --chmod

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
COPY --chmod=0755 ./scripts/start.sh /usr/local/bin/start.sh
COPY --chmod=0644 ./config/app.conf /etc/myapp/app.conf
ENTRYPOINT ["/usr/local/bin/start.sh"]
~~~

This example assumes matching sources exist in the build context. When using `--chmod`, ensure your Dockerfile frontend and backend support the flag. Mode uses standard **octal** notation; e.g., `0755` for executables, `0644` for config files readable by non-owners.

**Do not default to `chmod 777` to fix build errors.** Broad permissions allow other processes to modify executables or config files. If the goal is simply letting a user write data, configure proper ownership and a data directory, or use an appropriate runtime volume.

### 10.3. COPY --link and caching properties

With supporting BuildKit/frontends, `COPY --link` puts copied content into an independent layer mechanism that enables reuse even when preceding layers change in certain scenarios:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
COPY --link ./static/ /opt/static/
~~~

This is an advanced option, not a reason to add `--link` to every COPY instruction. Scenarios where destination paths involve symlinks or depend on state from earlier layers have semantic differences. Use it only after measuring cache benefits and verifying functional correctness.

## 11. Layers, caching, and image size

`COPY`/`ADD` steps modify a stage's filesystem contents; the builder tracks them in the build/cache graph and corresponding filesystem layers. However, **you cannot claim "every Dockerfile line always creates an independent filesystem layer"**: metadata instructions create no filesystem content, BuildKit applies optimizations, and history output may vary.

### 11.1. Why does COPY . . hurt caching?

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
~~~

With this order, modifying source code or unrelated documentation alters the inputs to COPY and prevents reusing the expected cache for dependency installation.

A usually better arrangement:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
~~~

This example requires source and lockfile layout as specified. Alongside Dockerfile ordering, `.dockerignore` and build-tool cache mounts (when appropriate) further improve efficiency.

### 11.2. Inspecting images after building

~~~bash
docker image ls
docker image inspect --format 'Size={{.Size}} Layers={{json .RootFS.Layers}}' image-name:tag
docker image history image-name:tag
docker system df
~~~

`image-name:tag` is a placeholder. Metrics vary by Docker Engine and image store. Multiple images can share layers, so **do not sum each image's SIZE** to infer actual disk usage.

### 11.3. Does deleting a secret file from an image make it disappear?

Suppose:

~~~dockerfile
FROM alpine:3.21
COPY secret.txt /tmp/secret.txt
RUN rm /tmp/secret.txt
~~~

The file is no longer visible in the final merged filesystem, yet **data from the layer containing the file can remain inside the image**, exposed by inspecting layers or build history. This is why you must never use `COPY`/`ADD` to place passwords, API tokens, private keys, or sensitive personal data into an image.

If a build needs temporary credentials, use **BuildKit secret mounts** or SSH mounts appropriately:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
# Syntax sample: secret supplied by builder at build time, not copied into layers
RUN --mount=type=secret,id=build_token \
    test -f /run/secrets/build_token
~~~

This Dockerfile builds successfully only when the client supplies the secret with matching ID via the proper build option; it demonstrates structure, not a reason to read an arbitrary secret and print it to logs. Secret mounts prevent writing secrets into layers like `COPY` does, though build scripts must still ensure **secret values are not intentionally written to artifacts, stdout, or final files**.

## 12. Hands-on: same tar file, how does COPY differ from ADD?

This lab creates a small context, builds an image, and inspects results; it works on **Linux/macOS with a Bash shell** having `tar`, or WSL/Linux terminal on Windows. On PowerShell, adapt file-creation syntax accordingly or create the directory tree manually.

### Step 1 — Prepare lab data

Run in a directory where you have permission to create files:

~~~bash
mkdir -p copy-add-lab/assets
printf 'hello from COPY\n' > copy-add-lab/message.txt
printf 'asset inside archive\n' > copy-add-lab/assets/readme.txt
tar -czf copy-add-lab/assets.tgz -C copy-add-lab assets
~~~

After this step:

~~~text
copy-add-lab/
├── assets/
│   └── readme.txt
├── assets.tgz
└── message.txt
~~~

### Step 2 — Create Dockerfile inside copy-add-lab

Contents of `copy-add-lab/Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app

# COPY does not auto-extract archives
COPY message.txt ./message.txt
COPY assets.tgz ./archive-still-compressed.tgz

# ADD recognizes local tar and extracts into /demo/
ADD assets.tgz /demo/

# Verify results during build time
RUN test -f /app/message.txt \
    && test -f /app/archive-still-compressed.tgz \
    && test -f /demo/assets/readme.txt

CMD ["sh", "-c", "echo '--- COPY ---'; cat /app/message.txt; ls -l /app/*.tgz; echo '--- ADD ---'; cat /demo/assets/readme.txt"]
~~~

### Step 3 — Build and run

In the parent directory of `copy-add-lab/`:

~~~bash
docker build -t copy-add-lab:1.0 ./copy-add-lab
docker run --rm copy-add-lab:1.0
~~~

Expected output includes `hello from COPY`, the filename `archive-still-compressed.tgz`, and the text `asset inside archive`. This lab proves:

- `COPY` preserves the archive file intact.
- `ADD` extracts local tar archives.
- One image can contain both compressed and extracted forms if the Dockerfile asks for both; that setup is not size-optimal for real apps.

### Step 4 — Inspect layers and clean up lab data

~~~bash
docker image history copy-add-lab:1.0
docker image inspect --format '{{json .RootFS.Layers}}' copy-add-lab:1.0

# Remove only the lab image once finished inspecting
docker image rm copy-add-lab:1.0
~~~

No `docker system prune` is needed. The `copy-add-lab/` directory created on your machine is **not automatically removed** when deleting the image; delete it manually only when no longer needed for practice.

### Try a variant

Replace:

~~~dockerfile
ADD assets.tgz /demo/
~~~

with:

~~~dockerfile
COPY assets.tgz /demo/assets.tgz
~~~

Update the checks in `RUN` and `CMD` accordingly if you rebuild. You will no longer have `/demo/assets/readme.txt`: confirming auto-extraction is **ADD's behavior for local tar archives**, not an implicit builder task on every `.tgz` file.

## 13. Using COPY/ADD with Docker Compose and BuildKit

Docker Compose can specify build context and Dockerfile; which sources `COPY`/`ADD` can access still depends on the context of **each build**:

~~~yaml
services:
  app:
    build:
      context: ./app
      dockerfile: Dockerfile
    image: example/app:local
~~~

With this config, `COPY src/ /app/src/` inside `./app/Dockerfile` looks for `src/` **inside `./app`**. Even if the Dockerfile resides in a different location from the context, source lookups still follow the specified context.

Run once files and directories are in place:

~~~bash
docker compose config
docker compose build app
docker image inspect example/app:local
~~~

`docker compose config` only validates the resolved Compose config; it does not prove every `COPY` source exists. Source errors appear only when the builder performs the build or when appropriate build-validation tools run.

### How does BuildKit affect things?

BuildKit is the modern build backend managing context, cache, snapshots, and the build step graph. For Git/URL sources, caching and reproducibility depend on content-check policies, metadata, and retrieval mechanisms. Depending on the Dockerfile frontend version, flags such as `--checksum`, `--link`, and `--chmod` require backend support.

To observe detailed build logs in a suitable environment:

~~~bash
docker build --progress=plain -t copy-add-lab:1.0 ./copy-add-lab
~~~

Do not conclude "it used cache" or "it re-downloaded the file" from a single logless build; inspect BuildKit output and change one input type at a time.

## 14. Common errors and fixes

| Error / symptom | Common cause | How to check and fix |
| --- | --- | --- |
| `COPY failed`, `not found`, `failed to calculate checksum` | Source outside context, wrong name, or excluded by `.dockerignore`. | Check trailing context arg in `docker build`, relative paths, and ignore patterns. |
| Copying from `../config` fails to grab external file | Builder disallows arbitrarily reading outside context. | Redesign context, named context, or stage; do not try to bypass path boundaries. |
| `COPY foo.txt /app/foo` produces unexpected filename | Destination lacks trailing `/`, treated as target filename. | Distinguish `/app/foo` from `/app/foo/`. |
| Multiple sources but destination lacks trailing `/` | Build requires destination to be a directory when copying multiple sources. | Write `COPY a b /dest/`. |
| `ADD archive.zip /data/` does not extract | `ADD` auto-extracts supported local tar formats, not regular zip files. | Use an unzip tool with input checks or prepare a tar archive. |
| `ADD https://.../file.tar.gz /data/` only downloads file | Tar fetched over HTTP(S) does not auto-extract like local tar. | Add extraction step after verifying checksum/contents. |
| Files in image have wrong UID/GID | Default ownership or runtime user differs from expectations. | Use `--chown`, set intentional permissions, and verify `USER`. |
| `Permission denied` running a COPYed script | Missing execute bit, bad shebang, or wrong file format/architecture. | Use `--chmod=0755` where appropriate; verify contents and runtime. |
| `COPY --from=builder` reports file not found | Stage didn't write artifact at expected path, or wrong stage name. | Verify stage ordering, absolute paths, and artifact-producing commands. |
| Dependencies rebuild when only source code changed | `COPY . .` too early or context contains frequently changing files. | Separate manifest COPY from source COPY, optimize `.dockerignore`. |
| Huge image despite `RUN rm` | File remains in previous layer, only whited out in later layer. | Never put temp/secret files in earlier layers; use multi-stage or clean up in same step. |
| Remote ADD yields different content than yesterday | URL, Git branch/tag changed, or remote dependency shifted. | Pin commit/digest/checksum and store provenance per workflow. |
| `ADD --checksum`/`COPY --link` reports unknown flag | Dockerfile frontend or builder too old/unsupported. | Check Docker/BuildKit version and syntax directive; use compatible alternatives if needed. |
| Compose build cannot find sources | `build.context` does not point to the data directory. | Inspect `docker compose config` and project paths. |

### Short diagnostic workflow

1. **Identify target Docker Engine and builder**: right context, right host, right build backend.
2. **Identify the build context**: which directory/URL is specified, what does `.dockerignore` filter?
3. **Read the failing instruction**: `COPY`, `ADD`, or `RUN`; local source, URL, or Git.
4. **Verify actual source**: does it exist in context/stage with the exact name and permissions?
5. **Verify destination/data type**: file, directory, local tar, remote tar, or Git repository.
6. **Make one deliberate fix**, rebuild with `--progress=plain`, and watch cache/logs.

Never fix missing-file errors by running `COPY . /` or expanding context to the whole home directory: that pulls sensitive data into the build without fixing the root cause.

## 15. Security and reproducibility when adding files to an image

A well-designed Dockerfile accounts for **data origin**, **version**, **paths**, **permissions**, and **verification mechanisms**:

| Risk | Priority mitigation |
| --- | --- |
| Secret files copied into layers | Keep secrets out of context/image; use BuildKit secrets/SSH mounts, review `.dockerignore` and artifact contents. |
| URL/Git branch changes | Pin versions/commits/checksums and keep source provenance. |
| Builder fetches untrusted sources | Use approved sources, HTTPS with CA validation, checksums/signatures when available, scan artifacts. |
| Overly permissive scripts/binaries | Use `--chown`, `--chmod` as needed and run containers as non-root. |
| Incompatible base image or artifact | Pin base image/platform, check runtime dependencies, test on target architecture. |
| Bloated image with extraneous files | Use multi-stage builds, `.dockerignore`, minimal artifacts, inspect image history and size. |
| Non-reproducible builds | Manage Dockerfile frontend, lockfiles, remote sources, timestamps/metadata, and build pipelines. |

Security principles to remember:

- **`COPY` is not automatically safe**, if used to pull secrets, inappropriate host files, or unchecked directories into the image.
- **`ADD` is not inherently dangerous in every case**; especially with verified local tar archives, it can offer a clean, minimal-step workflow.
- **Checksums do not replace signatures and provenance evaluation**: a checksum confirms bytes match an expected hash, not who published them.
- **Immutable image layers do not mean deleted files cannot be recovered**. Never put secrets into layers in the first place.
- **Build-time filesystem permissions are not all runtime controls**: at container runtime, `--user`, read-only mounts, volumes, capabilities, seccomp, and namespaces also apply.

## 16. Self-check questions

**Question 1.** Why doesn't `COPY file.zip /data/` extract, whereas `ADD file.tar.gz /data/` can extract?

*Hint:* `COPY` only copies files; `ADD` recognizes **local tar archives**. `.zip` is not part of that auto-extraction behavior.

**Question 2.** You run `docker build -f docker/Dockerfile .`. The Dockerfile contains `COPY config.json /app/config.json`. Is `config.json` looked up in `docker/` or in context `.`?

*Hint:* Sources are looked up in the build context `.`, not automatically relative to the Dockerfile's location.

**Question 3.** Does `ADD https://example.org/releases/data.tar.gz /opt/data/` guarantee that files inside the tar appear unpacked under `/opt/data/`?

*Hint:* No. A tar from a URL is downloaded as a file, unlike a local tar that ADD auto-extracts.

**Question 4.** An image contains a secret in the first layer, and the second layer deletes it. Why can't the image be considered safe?

*Hint:* Bytes from the earlier layer can still exist and be extracted from the image/layers; prevent secrets from entering the image altogether.

**Question 5.** Why can `COPY --from=builder /out/app /usr/local/bin/app` reduce the final image size?

*Hint:* It transfers only the required artifact without carrying compilers, source code, and build-only dependencies into the runtime stage.

**Question 6.** A file exists in the context, yet `COPY` still reports it missing. What do you check?

*Hint:* `.dockerignore`, actual build context, letter casing, path relative to context, and exact filename.

**Question 7.** In a Dockerfile, should you pick `ADD` or `COPY` to put `src/server.js` from context into the image if no special handling is required?

*Hint:* `COPY` is the clearer choice because you only need to copy files.

**Question 8.** A Dockerfile uses `ADD --checksum=sha256:...` with an HTTP(S) file. Does that guarantee the artifact has no CVEs or malware?

*Hint:* No. A checksum verifies integrity against the chosen hash; you still need source verification, signatures, and security scanning.

## 17. Summary

**`COPY` is the default choice for placing files/directories from the build context or another stage into an image.** **`ADD` extends capabilities to local tar archives, HTTP(S) URLs, and Git sources**, though those features should be chosen deliberately. Sources are bounded by the build context, destinations live in the image filesystem, and both file permissions and caching affect the final outcome.

When building Dockerfiles for real systems, apply the chain: **where does the file come from → can the builder access it → copy, extract, or fetch remotely → which UID/GID and mode are needed → how does it affect layers/cache → could data leak or reproducibility break**. Combining `COPY --from`, `.dockerignore`, BuildKit, and post-build image verification produces leaner, easier-to-diagnose, and safer application images on Docker Engine.

## Official References

- [Docker Docs — Dockerfile reference: COPY](https://docs.docker.com/reference/dockerfile/#copy): sources, destinations, and COPY flags.
- [Docker Docs — Dockerfile reference: ADD](https://docs.docker.com/reference/dockerfile/#add): local tar, URL, Git repository, and checksum.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): files visible to the builder and `.dockerignore`.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `COPY --from` and separating build/runtime.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): COPY ordering, caching, and reducing unnecessary rebuilds.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts and SSH mounts in BuildKit.
- [Docker Docs — Docker Compose build specification](https://docs.docker.com/reference/compose-file/build/): declaring `build.context` and Dockerfile.
