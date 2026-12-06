# Reading Layer History with `docker history`

## 1. Why Read the History of a Docker Image?

A Docker image is not just a directory containing a program. An image also contains **filesystem layers** and **metadata** describing how to run the application: default program, environment variables, working directory, user, and other configuration details. When building an image from a Dockerfile, the builder records part of the history of operations that produced the image.

The **`docker history`** command reads this history to answer practical questions:

- What steps created the image, and which step added significant data?
- Did a `RUN` command create a file that was deleted in a later step, leaving the image holding unnecessary size?
- Does the image have configuration records such as `ENV`, `CMD`, or `ENTRYPOINT`?
- What build traces does the current image have that need checking during debugging or security review?
- Why does the number of rows in history not equal the number of filesystem layers the image actually contains?

This is a foundational skill for optimizing Dockerfiles, analyzing BuildKit builds, evaluating images before pushing to a registry, and investigating operational issues. However, **`docker history` is not a complete build log, does not reveal every file inside a layer, and does not replace security scanning tools**.

```mermaid
flowchart TD
    A["Dockerfile + build context"] --> B["Docker builder (usually BuildKit)"]
    B --> C["Image: config + filesystem layers"]
    C --> D["docker history IMAGE"]
    C --> E["docker image inspect IMAGE"]
    C --> F["docker run IMAGE"]
    D --> G["Step history / created by / size"]
    E --> H["Metadata, RootFS diff IDs, config"]
    F --> I["Container with processes and writable layer"]
```

## 2. Distinguishing History Entries from Filesystem Layers

Before reading the output, you must understand two related but distinct concepts.

A **filesystem layer** is a set of filesystem changes in an image: files added, replaced, or marked deleted relative to earlier layers. Layers are typically used read-only when creating containers. A container may also have its own writable layer; this writable layer **does not become part of the original image's history**.

A **history entry** is a record of an operation or instruction during image creation. Some instructions modify the filesystem; others only record metadata. For example:

| Dockerfile Instruction | Typical Impact | Can Appear in History? |
|---|---|---|
| `RUN apk add ...` | Installs packages, changes filesystem | Yes, usually creates a filesystem layer with data |
| `COPY app /app` | Adds files to image | Yes, usually creates a filesystem layer |
| `ENV APP_MODE=prod` | Changes default environment config | Yes, usually shows `SIZE=0B` |
| `CMD ["app"]` | Changes default command | Yes, usually shows `SIZE=0B` |
| `ENTRYPOINT ["app"]` | Changes default startup executable | Yes, usually shows `SIZE=0B` |
| `WORKDIR /app` | Sets working directory; may need to create directory | Yes; size depends on filesystem effect |

**Do not apply a rule of "one Dockerfile line = one data-bearing filesystem layer."** BuildKit, Dockerfile frontends, image export methods, and step contents can cause many history entries to report size 0 or not correspond to an independent filesystem diff. A `RUN` step can also report a tiny size if the end of the step leaves no significant changes.

OCI/Docker image history can also include records from the **base image**. Therefore, when viewing an application image's history, you will see base-image build steps that you did not write in your current Dockerfile.

## 3. Syntax and Important Options

```text
docker history [OPTIONS] IMAGE
```

Common full commands:

```bash
docker history alpine:3.20
docker image history alpine:3.20
```

`docker image history` is the invocation under the image management subcommand group. `IMAGE` can be a name/tag, image ID, or valid image reference recognized by the current Docker daemon. If the image is not yet in the connected daemon's image store, pull or build it first.

| Option | Effect | When Useful? |
|---|---|---|
| `--no-trunc` | Does not truncate long displayed values, especially `CREATED BY` | Reading full build commands during investigation |
| `--human=false` | Displays sizes in machine-readable format instead of human-friendly units | Comparing or parsing sizes programmatically |
| `--format` | Customizes columns and output format using Go templates | Filtering specific information for reports |
| `--quiet` or `-q` | Prints only abbreviated history IDs | Filtering/scripting tasks; note IDs may be `<missing>` |
| `--help` | Displays Docker CLI flags supported on your version | Checking your local version |

Examples:

```bash
docker history --no-trunc alpine:3.20
docker history --human=false alpine:3.20
docker history --format '{{.ID}} | {{.CreatedBy}} | {{.Size}}' alpine:3.20
```

`--format` output depends on the template fields supported by your Docker CLI version. Commonly used fields are `.ID`, `.CreatedBy`, `.CreatedSince`, `.CreatedAt`, `.Size`, and `.Comment`.

**Note:** Do not copy an `IMAGE` value from the `docker history` output column and assume it is the **digest of an individual filesystem layer**. The history command is designed to read history entries; RootFS diff IDs must be checked in image metadata.

## 4. Reading Each Column in `docker history` Output

An **illustrative** example output, not executed output:

```text
IMAGE          CREATED         CREATED BY                         SIZE      COMMENT
ab12cd34ef56   2 minutes ago   CMD ["cat" "/demo/message.txt"]      0B        buildkit.dockerfile.v0
<missing>      2 minutes ago   ENV APP_NAME=history-lab            0B        buildkit.dockerfile.v0
<missing>      2 minutes ago   RUN /bin/sh -c rm /demo/temp.dat    120B      buildkit.dockerfile.v0
<missing>      2 minutes ago   RUN /bin/sh -c dd if=...            1.05MB    buildkit.dockerfile.v0
<missing>      2 minutes ago   COPY message.txt /demo/...         31B       buildkit.dockerfile.v0
...
```

Not every Docker Engine/BuildKit version prints the exact same text, sizes, intermediate step ordering, or `COMMENT` as this example. The meaning of each column is:

### 4.1. `IMAGE`

Displays an ID associated with the history entry. Many rows may show `<missing>` because modern image formats and build mechanisms do not necessarily store a **referenceable intermediate image** for every step. `<missing>` **does not by itself mean a broken image, missing layer, or build failure**.

IDs shown in this column are **not** the list of `sha256` digests of filesystem diff layers. To view the diff IDs list, use `docker image inspect` later in this lesson.

### 4.2. `CREATED`

Creation timestamp of the entry, usually printed relatively such as `2 minutes ago` or `3 weeks ago`. This is metadata about building the image or base image; it does not prove source code was committed or released at that exact time. For reproducible images or images with clamped timestamps, do not rely on this column as your sole audit timestamp source.

### 4.3. `CREATED BY`

The most diagnostically valuable column: shows a representation of the command/instruction that produced the history entry.

Examples you may see:

```text
RUN /bin/sh -c apk add --no-cache ca-certificates # buildkit
COPY ./app /app # buildkit
CMD ["/app/server"]
ENV APP_ENV=production
```

The displayed string is info stored by the builder in history, **not a guaranteed verbatim copy of the Dockerfile**. The legacy builder may use `/bin/sh -c #(nop) ...` prefixes, whereas BuildKit may show different suffixes or comments. Commands are truncated by default, so always use `--no-trunc` when investigating before drawing conclusions.

### 4.4. `SIZE`

Estimated amount of filesystem data associated with the history step as displayed by Docker. Metadata instructions like `ENV` and `CMD` typically show `0B`. A `RUN` that creates or copies data can show a larger size.

Do not **sum `SIZE` across all rows and treat that as the actual bytes the image occupies on disk or downloads from a registry**, because data can be compressed during distribution, shared across images, and stored by Docker in its own structure. To see shared and reclaimable space, use `docker system df -v`.

### 4.5. `COMMENT`

Additional information provided by the build mechanism or image author, if present. Values such as `buildkit.dockerfile.v0` merely reflect builder/frontend metadata; they do not guarantee that the build process or image origin is safe.

## 5. Hands-On: Building an Image to Read History

This lab intentionally creates and then deletes a large file to observe the effect of **multiple filesystem layers**. Use only illustrative dummy data; never place tokens, passwords, or secret data into the build context.

Ensure a working Docker Engine/CLI and the ability to pull `alpine:3.20` if not already cached. Create a `history-lab` directory with two files:

```text
history-lab/
├── Dockerfile
└── message.txt
```

Contents of `message.txt`:

```text
Hello from Docker image layers
```

Contents of `Dockerfile`:

```dockerfile
FROM alpine:3.20

WORKDIR /demo
COPY message.txt /demo/message.txt

# Create roughly 1 MiB of temporary data in one layer.
RUN dd if=/dev/urandom of=/demo/temp.dat bs=1M count=1

# Delete that file in the next filesystem layer.
RUN rm /demo/temp.dat

ENV APP_NAME=history-lab
CMD ["cat", "/demo/message.txt"]
```

Run these commands inside the directory containing the Dockerfile:

```bash
docker build -t demo/history-lab:1 .
docker run --rm demo/history-lab:1
docker history demo/history-lab:1
```

Expected output of `docker run`:

```text
Hello from Docker image layers
```

After building, inspect the history from **top to bottom**, generally from newest entries down to older entries from the base image:

1. `CMD` and `ENV` lines near the top, mainly metadata, usually `SIZE=0B`.
2. `RUN rm /demo/temp.dat`, possibly with a small filesystem change due to deletion markers.
3. `RUN dd ...`, showing a filesystem change around 1 MiB from creating the file.
4. `COPY message.txt ...`, adding the message content with a small size.
5. `WORKDIR` and remaining steps from `alpine:3.20` lower down; creating a directory may affect the filesystem.

Exact placement and wording can vary by Dockerfile frontend, BuildKit, and base image. Look for **meaningful information** rather than trying to match illustrative output character for character.

### 5.1. Using `--no-trunc` to See Full Commands

```bash
docker history --no-trunc demo/history-lab:1
```

By default, the history table may truncate `CREATED BY` with `...`. `--no-trunc` lets you see actual commands more clearly, especially for long `RUN` steps or commands chained with `&&`.

This **does not recover** Dockerfile sections normalized away by the builder or lost during image creation. For full auditing, combine the source Dockerfile, CI logs, and independently stored build provenance.

### 5.2. Displaying Only Needed Fields

```bash
docker history \
  --format '{{.CreatedSince}} | {{.Size}} | {{.CreatedBy}}' \
  demo/history-lab:1
```

This formatting is convenient when you quickly want to see which operations have a large `SIZE`. If parsing by script, pick stable formatting for your needs, but do not rely on special characters inside `CREATED BY` to infer layer types.

In PowerShell, you can run it on **a single line**:

```powershell
docker history --format '{{.CreatedSince}} | {{.Size}} | {{.CreatedBy}}' demo/history-lab:1
```

Line-continuation examples using `\` follow POSIX shell syntax; PowerShell does not treat backslash identically.

### 5.3. Observing Size Two Ways

```bash
docker image ls demo/history-lab
docker image inspect demo/history-lab:1 \
  --format 'ImageID={{.Id}} Size={{.Size}}'
docker system df -v
```

Read `docker image ls`/`image inspect` for overall image info; read `docker system df -v` when you need **shared**, **unique**, or reclaimable metrics as reported by Docker. `docker history` sizes help trace individual steps, but are not an independent disk usage meter for all layers.

## 6. Creating a File and Deleting It in a Later Layer: What Actually Happens?

In the example, `RUN dd ...` adds a data file to one layer. `RUN rm ...` in the next step marks the file as no longer visible in the final filesystem view. However, **the data written in the earlier layer remains part of the image**.

```mermaid
flowchart TB
    B["Base image"]
    C["Layer COPY: message.txt"]
    A["Layer RUN dd: temp.dat (~1 MiB)"]
    D["Layer RUN rm: marks temp.dat deleted"]
    F["Merged filesystem: temp.dat not visible"]
    B --> C --> A --> D --> F
```

From the container's perspective, `/demo/temp.dat` has disappeared:

```bash
docker run --rm demo/history-lab:1 sh -c \
  'test ! -e /demo/temp.dat && echo "temp.dat is hidden"'
```

Because the image still contains the layer that created the file earlier, deleting in a later layer **does not reclaim the bytes of the old layer**. An overlay/union filesystem creates the merged view by applying a deletion marker (whiteout) or corresponding metadata. In an exported image, the earlier layer's contents can still be inspected by tools with access to image layers.

Important consequences:

- **Size optimization:** Downloaded or temporary files must be removed **within the same `RUN` step that created them**, if they are not needed in the final image.
- **Security:** Putting a secret into an image and running `RUN rm` in a later layer **does not ensure the secret is removed from the image**. Never copy secrets into build context/layers; if a build needs a secret, use BuildKit secret mounts along with proper key management.
- **Reading history:** The deletion row's size can be tiny while the file-creation row's size remains large. This is a clue to investigate when an image grows unexpectedly.

### 6.1. Redesigning the Build Step

You can rewrite the Dockerfile to create and delete the temporary file in **the same `RUN` instruction**:

```dockerfile
FROM alpine:3.20

WORKDIR /demo
COPY message.txt /demo/message.txt

# Create and delete in the same step, leaving no temporary file in the step's output.
RUN dd if=/dev/urandom of=/demo/temp.dat bs=1M count=1 \
    && rm /demo/temp.dat

ENV APP_NAME=history-lab
CMD ["cat", "/demo/message.txt"]
```

Save this as `Dockerfile.small` in your lab directory and build:

```bash
docker build -f Dockerfile.small -t demo/history-lab:small .
docker history demo/history-lab:small
docker image ls demo/history-lab
```

In this `RUN` step, the filesystem at the end of the step no longer contains `temp.dat`, so the builder normally does not produce a layer carrying 1 MiB of temporary data. The resulting image can be noticeably smaller than `:1`, though total size still depends on base image, metadata, and builder behavior.

For real projects, collapsing every `RUN` step into one giant line is not a default optimization strategy: you must also weigh **caching**, debuggability, and dependency separation. The key rule here is simply **do not create unnecessary data in one layer only to delete it in a later layer**.

## 7. Why Does History Have Many Rows While RootFS Has Fewer Layers?

`docker history` lists **history records**, including metadata instructions. Meanwhile, the image configuration provides **the list of filesystem layer diff IDs** under `RootFS.Layers`.

Try:

```bash
docker image inspect demo/history-lab:1 \
  --format 'ImageID={{.Id}}'

docker image inspect demo/history-lab:1 \
  --format 'RootFS layers={{len .RootFS.Layers}}'

docker image inspect demo/history-lab:1 \
  --format '{{json .RootFS.Layers}}'
```

Each `sha256:...` value in `RootFS.Layers` is the **diff ID of the uncompressed layer content** per image metadata—not the `IMAGE` ID in each `docker history` row, and not necessarily equal to the compressed blob digest pulled from a registry.

Conceptual example (not your running machine's output):

```text
History entries:  CMD, ENV, RUN rm, RUN dd, COPY, WORKDIR, base...
RootFS diff IDs:  sha256:AAA..., sha256:BBB..., sha256:CCC..., ...
```

There is no mandatory one-to-one mapping between every `history` row and `RootFS.Layers`. In OCI/Docker metadata, a history entry can be marked as an **empty layer** (producing no filesystem diff), so it adds no new entry to RootFS layers. `ENV` and `CMD` are common examples.

### 7.1. Types of IDs/Digests to Distinguish

| Value | Meaning | What Is It Used For? |
|---|---|---|
| Tag `demo/history-lab:1` | Local reference name that can be repointed to another image | Convenient building/running/testing |
| Image ID from `docker image inspect` | ID identifying the current image configuration | Identifying a specific image on the local daemon |
| `RootFS.Layers` / diff IDs | Digests of **uncompressed** filesystem layers | Analyzing filesystem contents by layer |
| Registry digest `repo@sha256:...` | Digest referencing a manifest or image index, depending on reference | Pinning a distributed artifact from a registry |
| `IMAGE` in `docker history` | Value displayed by Docker for the history record; may be `<missing>` | Identifying/reading history; do not substitute for diff IDs |

With multi-platform images, a tag can point to an image index containing per-architecture manifests. The history you read depends on the **image/variant selected or stored by the daemon**. Therefore, when comparing outputs across Linux amd64 and arm64, verify platform and digest before concluding two builds differ.

## 8. Reading History to Investigate Builds and Caching

Suppose a Dockerfile installs dependencies before copying the rest of the application:

```dockerfile
FROM python:3.13-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "app.py"]
```

`docker history --no-trunc IMAGE` can reveal the `COPY` and `RUN` steps in the final image. From this, you can identify which step increased image size or installed unwanted packages.

However, **history does not prove whether a step was cached or re-executed during a specific build**. It describes how the exported image was constructed; to inspect cache hits/misses, read the build log (for example, BuildKit displays `CACHED` in its output).

```bash
docker build --progress=plain -t demo/history-lab:again .
docker history --no-trunc demo/history-lab:again
```

If `message.txt` is edited, the corresponding `COPY` step can change and subsequent dependent steps must be re-evaluated by the builder. Depending on existing cache, content, metadata, and BuildKit, the new history may differ or show identical `CREATED BY` commands while having different layer data. Do not rely on `CREATED BY` alone to verify two images have identical contents.

### 8.1. Comparing Two Image Versions

```bash
docker history --no-trunc demo/history-lab:1
docker history --no-trunc demo/history-lab:small
docker image inspect --format '{{.Id}}' demo/history-lab:1
docker image inspect --format '{{.Id}}' demo/history-lab:small
```

Compare the steps involving the temporary file and `SIZE` to locate the source of the difference. If you need to see exact file differences between layers, use an image filesystem inspection tool or examine structured artifacts; `docker history` does not list every filename inside a diff layer.

## 9. Security Limitations of `docker history`

In supply-chain controls, history helps spot **red flags worth checking**, such as commands downloading scripts directly, installing unpinned packages, or setting environment variables with sensitive names.

For example, writing:

```dockerfile
# Pattern to avoid: putting sensitive values into image metadata.
ENV API_TOKEN=example-do-not-use
```

can expose both the variable name and value in the image configuration and tools like `docker image inspect`, while traces can also appear in `docker history --no-trunc`. That is why **secrets must not be placed into `ENV`/`ARG` in ways that leak values, nor into build step contents**.

When a build requires a secret, use BuildKit's secret mount mechanism and do not write secret contents into image layers, stdout, or logs. A syntactic example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

In this case, the secret must be supplied to the builder in accordance with CI/CD policy, and the command only checks that the secret file exists and is non-empty. Secret mounts are designed **not to persist secret content as an image layer**, though the build command, secret source, or logs intentionally printed by an application must still be controlled.

Do not over-infer from a history command:

- Seeing no dangerous commands **does not prove** the image is safe.
- Seeing no secrets in `docker history` **does not prove** no layer contains secrets.
- Seeing no package manager **does not prove** the image has no vulnerable dependencies; dependencies could have been copied into the image.
- A `CREATED BY` string is insufficient evidence to verify who built the image, from which commit, on which CI runner, or with which artifacts.

Release evaluation requires combining source Dockerfile review, dependencies/SBOM, vulnerability scanning, provenance/attestation where available, signing policies and digest pinning, plus container runtime checks.

## 10. Multi-Stage Builds

Multi-stage builds separate the **build** environment from the **runtime** environment. Example:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server .

FROM alpine:3.20
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

When viewing `docker history` of the **final image**, you typically see the history of the final stage and the final stage's base image, including the `COPY --from=build` step; you do not see every individual step from the `build` stage in the final image's history. Intermediate stages/cache may still exist in the builder environment depending on configuration, so the absence of build-stage steps from final history must not be taken as proof that all temporary data was wiped from the build machine.

This example only illustrates the relationship between history and the final stage. In real environments, choose appropriate base images, pin versions, and verify binary executability in the final image (dynamic linking, system libraries, and CPU architecture).

## 11. Troubleshooting Confusing History Output

| Sign | Possible Explanation | Next Verification Step |
|---|---|---|
| Many `IMAGE=<missing>` rows | Builder/image format does not save referenceable intermediate image IDs | Read `CREATED BY`, compare `RootFS.Layers`; do not conclude the image is broken |
| Many `SIZE=0B` rows | Metadata-only steps or empty/tiny filesystem diff | Identify instruction type; cross-check `image inspect` |
| Very large `RUN` row | Package installs, data downloads, or artifacts created in filesystem layer | Use `--no-trunc`, inspect Dockerfile and build outputs |
| `RUN rm` present yet size stays large | File already existed in an earlier layer and was deleted in a later layer | Check the step that created the file; create/delete in one `RUN` or use multi-stage |
| `CREATED BY` truncated with `...` | Default table display truncates long commands | Run `docker history --no-trunc IMAGE` |
| Rows not present in the application Dockerfile | Inherited history from the base image | Check `FROM` and the selected base image |
| Rebuilt yet metrics barely changed | Equivalent config/build commands or cache reused | Check build logs, image ID/digest, and artifact output |
| `docker history` cannot find image | Wrong name/tag, wrong Docker context/daemon, or image not pulled | `docker image ls`, `docker context show`, pull/build on the right endpoint |
| Two machines see different history for same tag | Tag updated or two machines pulled different platform variants | Compare digest, platform, base image, and pull timing |
| `history` does not show all CI steps | CI built and exported final image without storing all build metadata | Check CI/provenance logs and build source; history is only one source of evidence |

### 11.1. Common Diagnostic Command Set

```bash
docker context show
docker image ls
docker history --no-trunc demo/history-lab:1
docker image inspect demo/history-lab:1 \
  --format 'ImageID={{.Id}} Size={{.Size}}'
docker image inspect demo/history-lab:1 \
  --format '{{json .RootFS.Layers}}'
docker system df -v
```

When using Docker Desktop, these commands query the image store of the **currently selected Docker Engine/context**, which may differ from another Docker daemon on the machine. Confirming the right endpoint is a prerequisite before comparing outputs or proposing image/cache cleanup.

## 12. Self-Check Questions

1. What information does `docker history IMAGE` provide? Why should it not be treated as a complete copy of the Dockerfile or CI build log?
2. Why can an `ENV` or `CMD` instruction have `SIZE=0B` yet still appear in history?
3. Does `IMAGE=<missing>` in a history entry confirm a layer was lost or the image is corrupted?
4. Which flag must be used to view a truncated `CREATED BY` line in full?
5. If one `RUN` downloads a 100 MiB file and a later `RUN` deletes it, why can the image still retain that data?
6. When observing `RootFS.Layers` in `docker image inspect`, how do these `sha256` values differ from the image ID and the registry manifest digest?
7. Why does summing `SIZE` values in history not necessarily equal the unique disk space occupied by the image on a Docker host?
8. Is `docker history` sufficient to verify that an image contains no secrets or vulnerable dependencies?
9. With a multi-stage Dockerfile, why might `docker history` of the final image not show `RUN` steps from the build stage?
10. To know whether a BuildKit step was a cache hit, what information should you inspect besides history?

### Reference Answers

- **Questions 1–2:** History reflects operations/metadata stored by the builder; some rows only alter configuration and produce no filesystem diff.
- **Questions 3–4:** `<missing>` can be normal in modern images. `--no-trunc` displays long commands without truncation.
- **Questions 5–6:** Deleting in a later layer does not reclaim earlier layer contents. Diff IDs identify uncompressed filesystem layer contents; image ID and registry digests have different scopes.
- **Questions 7–8:** Layer data can be shared and compressed depending on context; history does not replace scanners, source checks, or provenance.
- **Questions 9–10:** The final image keeps history for the final stage and related base; build logs/BuildKit progress are the source for identifying cached steps.

Knowing how to read `docker history` helps learners explain Docker image structure and size, spot inefficient build steps, and ask the right questions during supply-chain checks. Combining history with `docker image inspect`, build logs, and `docker system df -v` yields far more reliable conclusions about layers, caching, and disk usage.
