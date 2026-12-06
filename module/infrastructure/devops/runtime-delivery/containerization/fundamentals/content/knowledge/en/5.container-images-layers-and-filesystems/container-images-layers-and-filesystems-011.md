# Inspecting Metadata with `docker image inspect` and History with `docker history`

When receiving a container image for deployment, checking only its name and tag is not enough to know what the image actually contains. You need to inspect its operating system, architecture, digests, default configuration, filesystem layers, and the steps that built it. Docker provides two useful commands for this purpose: **`docker image inspect`** reads image metadata, while **`docker history`** displays the recorded history of changes made during image creation.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. This lesson teaches how to interpret output from both commands to identify locally stored images, understand launch configurations, inspect layers, and pinpoint causes of oversized images or unexpected behavior.

## 1. Preparing an Image for Inspection

Both `inspect` and `history` read images from Docker Engine's local store. If the image is not yet on the machine, pull it first:

~~~bash
docker pull alpine:3.20
~~~

Verify the image is present locally:

~~~bash
docker image ls alpine
~~~

You can then query by tag, image ID, or any valid reference. Tags like **alpine:3.20** make selecting a version convenient, though tags can be updated. When recording the exact content you inspected, save both the image ID and the `RepoDigest` displayed by Docker.

## 2. Reading Overall Metadata with `docker image inspect`

Basic command:

~~~bash
docker image inspect alpine:3.20
~~~

Docker returns a JSON array where each element describes one requested image. When inspecting a single image, the output is normally a one-element array. Reading the full JSON exposes metadata omitted from compact CLI tables.

Common top-level fields to inspect:

| Field | Content | How to use |
|---|---|---|
| **Id** | Image ID, usually the digest of the image config | Identify local images and compare across builds |
| **RepoTags** | Repository/tags attached to the image in the local store | View human-readable reference names |
| **RepoDigests** | Recorded `repository@digest` references | Trace content pulled from a registry |
| **Created** | Creation timestamp recorded in metadata | Help determine image age |
| **Os** | Target operating system | Verify image matches runtime environment |
| **Architecture** | CPU architecture, e.g., `amd64` or `arm64` | Catch architecture mismatches |
| **Variant** | Architecture variant, if present | Distinguish certain ARM platforms |
| **Size** | Image size as reported by Docker | Estimate local storage usage |
| **Config** | Default image configuration | Inspect command, user, environment variables, ports, and working directory |
| **RootFS** | Information on unpacked filesystem layers | Read layer DiffIDs |
| **GraphDriver** | Metadata of the storage driver managing the image | Assist engine-level storage troubleshooting |

`inspect` output reflects the image stored locally by Docker Engine. It is not a verbatim dump of the OCI manifest on the registry. To inspect raw manifests or image indexes directly from a registry, use dedicated tools such as Skopeo or Crane.

## 3. Distinguishing Image ID, RepoDigest, and DiffID

Three identifiers are frequently confused:

- **Image ID:** the `Id` field from `inspect` is usually the SHA-256 of the config JSON. It identifies the image configuration and links to `RootFS` DiffIDs.
- **RepoDigest:** a `repository@sha256:...` reference recording the digest of content distributed by a registry. It traces the image by registry content rather than relying solely on a tag.
- **RootFS.Layers:** ordered list of DiffIDs representing layers as unpacked tar archive contents. These values describe sequential filesystem changes.

Quick lookup examples:

~~~bash
docker image inspect --format '{{.Id}}' alpine:3.20
docker image inspect --format '{{json .RepoTags}}' alpine:3.20
docker image inspect --format '{{json .RepoDigests}}' alpine:3.20
docker image inspect --format '{{json .RootFS.Layers}}' alpine:3.20
~~~

The Image ID does not always equal the RepoDigest. `RepoDigest` may be absent if an image was built locally and never pushed to or pulled from a registry by repository digest. `RootFS` DiffIDs are also not the compressed blob digests in a manifest: blob digests are computed over distributed bytes, whereas DiffIDs are computed over uncompressed layer content.

When comparing two images:

- Identical image IDs mean identical config bytes; the config also references the DiffID list.
- Identical RepoDigests mean identical manifest content per the recorded digest.
- Identical DiffIDs at the same position indicate identical unpacked layer content, even if blob compression differed.

To pin the exact deployed image version, record the digest reference and verify the platform. Do not rely on tags instead of digests in release records requiring reproducibility.

## 4. Reading Default Configuration in the `Config` Field

The **Config** section shows defaults Docker applies when creating a container. Common fields to check:

| Field | Meaning |
|---|---|
| **User** | Default user or UID/GID running the process |
| **WorkingDir** | Working directory |
| **Entrypoint** | Main program or command |
| **Cmd** | Default arguments or command combined with `Entrypoint` |
| **Env** | List of default environment variables |
| **ExposedPorts** | Ports declared in image metadata |
| **Volumes** | Paths declared as mount points |
| **Labels** | Key/value metadata |
| **Healthcheck** | Application health check configuration, if declared |

You can print specific fields instead of the full JSON:

~~~bash
docker image inspect --format \
  'OS={{.Os}} ARCH={{.Architecture}} USER={{.Config.User}} WORKDIR={{.Config.WorkingDir}}' \
  alpine:3.20
~~~

Inspect `Entrypoint` and `Cmd`:

~~~bash
docker image inspect --format \
  'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  alpine:3.20
~~~

Inspect environment variables and ports:

~~~bash
docker image inspect --format '{{json .Config.Env}}' alpine:3.20
docker image inspect --format '{{json .Config.ExposedPorts}}' alpine:3.20
~~~

Some images do not declare `User`, `WorkingDir`, `Entrypoint`, or `Healthcheck`. Empty or `null` values are not necessarily errors; understand engine defaults and the image's intent. For example, if `User` is unset, Docker typically runs the process as the image's default user, often `root`. That is why you should check and explicitly configure users for application images.

### Entrypoint and Cmd

`Entrypoint` specifies the main executable. `Cmd` usually provides default commands or arguments. When creating a container, CLI options can override `Cmd` or change the executed command. Thus, image metadata shows only defaults; the actual command of a running container may differ if the operator passes different arguments.

Dockerfile example:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["echo"]
CMD ["hello from image"]
~~~

After building the image, `inspect` shows both default fields. When running the image without a command argument, Docker combines `Entrypoint` and `Cmd` to print the default message. Passing other arguments overrides `Cmd`:

~~~bash
docker run --rm my-echo-image "hello from command line"
~~~

### ExposedPorts Does Not Mean Publishing Ports

The `ExposedPorts` field is purely metadata documenting ports the application is expected to listen on. It does not automatically create port mappings from the host into the container. To publish ports, configure mapping at runtime, for example:

~~~bash
docker run -p 8080:80 my-web-image
~~~

Similarly, the `Volumes` field in image config documents mount point paths. Actual data and storage backends are determined when the container is created.

## 5. Reading `RootFS` and the Layer List

The **RootFS** field typically contains `Type` and a list of `Layers`. Example:

~~~bash
docker image inspect --format '{{json .RootFS}}' alpine:3.20
~~~

The `RootFS.Layers` list holds DiffIDs in the order layers are applied. DiffIDs identify unpacked layer contents, not compressed blob digests or sizes downloaded from a registry.

Count the number of DiffIDs:

~~~bash
docker image inspect --format '{{len .RootFS.Layers}}' alpine:3.20
~~~

Print each DiffID on its own line:

~~~bash
docker image inspect --format '{{range .RootFS.Layers}}{{println .}}{{end}}' alpine:3.20
~~~

The DiffID count helps show how many filesystem changes the image records in metadata. Do not assume this count equals the number of rows in `docker history`: history can include steps that produce no filesystem layer, and different build tools record history differently.

## 6. Reading Image Build History with `docker history`

Basic command:

~~~bash
docker history alpine:3.20
~~~

Default output displays common columns:

| Column | Meaning |
|---|---|
| **IMAGE** | ID or ID prefix of the layer/history entry |
| **CREATED** | Relative time since the step was created |
| **CREATED BY** | Command or build info recorded for that step |
| **SIZE** | Size of filesystem changes attributed to the step |
| **COMMENT** | Comment, if any |

History is typically displayed from newest step to oldest step. Reading top-down reveals the most recent changes first, while reading bottom-up traces the build starting from the base image.

For example, if an image was built from this Dockerfile:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
WORKDIR /app
COPY healthcheck.sh /app/healthcheck.sh
ENV APP_MODE=production
USER 10001
ENTRYPOINT ["/app/healthcheck.sh"]
~~~

History may show `curl` installation and file copying with non-zero `SIZE`, while `WORKDIR`, `ENV`, `USER`, or `ENTRYPOINT` show `0B` because they primarily update configuration metadata. Exact output depends on the build tool and engine version.

## 7. Showing Full Output and Formatting `history`

Docker normally truncates `CREATED BY` and `IMAGE` values so tables stay readable. Use **`--no-trunc`** to view full details:

~~~bash
docker history --no-trunc alpine:3.20
~~~

You can disable human-friendly timestamps and sizes:

~~~bash
docker history --human=false alpine:3.20
~~~

To extract specific fields in a custom format:

~~~bash
docker history --format \
  'ID={{.ID}} CREATED={{.CreatedAt}} SIZE={{.Size}} COMMAND={{.CreatedBy}}' \
  alpine:3.20
~~~

When processing output in scripts, use per-line JSON formatting where supported by templates or pair structured output with parsing tools. Avoid parsing aligned text tables by splitting on whitespace because `CREATED BY` often contains multiple words and spaces.

## 8. Properly Understanding `CREATED BY` and `SIZE`

The `CREATED BY` field holds historical info recorded by the build tool. It may reflect `RUN`, `COPY`, or another build step, though it is not always a verbatim Dockerfile line. BuildKit, alternative builders, squashed steps, and history metadata can make displayed text differ from what the author typed.

`SIZE` represents filesystem changes attributed to that history entry. Metadata-only steps appear as `0B`. Never mechanically sum history rows and treat the result as registry transfer size or exact disk usage:

- An image can share layers with other images, so actual disk consumption depends on layers already in the image store.
- Compressed blob size in a registry differs from unpacked layer content size.
- Container writable layers are not counted as image layers.
- History entries may not map one-to-one with filesystem layers.
- Reported sizes also depend on how the engine and storage driver represent data.

To see the overall size Docker reports for an image, read `Size` from `inspect` or check the `docker image ls` table. To inspect per-step build changes, `history` is a helpful pointer for finding large layers, though you should pair it with image analysis tools when exact metrics are needed.

## 9. Combining `inspect` and `history` to Investigate Images

The two commands complement each other:

| Question | Command to use | Information to check |
|---|---|---|
| Does the image support the right OS/CPU? | **`docker image inspect`** | `Os`, `Architecture`, `Variant` |
| Which user does the image run as? | **`docker image inspect`** | `Config.User` |
| What is the default command? | **`docker image inspect`** | `Config.Entrypoint`, `Config.Cmd` |
| Which environment variables are declared? | **`docker image inspect`** | `Config.Env` |
| How many DiffIDs does the image have? | **`docker image inspect`** | `RootFS.Layers` |
| Which digests does the image have? | **`docker image inspect`** | `Id`, `RepoDigests` |
| Which build step added a lot of data? | **`docker history`** | `CreatedBy`, `Size` |
| Are there `0B` metadata steps? | **`docker history`** | `CreatedBy`, `Size` |
| Why is the image large despite deleted files? | **`docker history`** | Add/delete steps across separate layers |
| What configuration metadata does the built image have? | **`docker image inspect`** | `Config` and `RootFS` |

An investigative workflow can follow this order:

1. Identify the exact image by tag, ID, or digest.
2. Use `inspect` to check OS, architecture, `User`, `Entrypoint`, `Cmd`, `Env`, and `RootFS`.
3. Use `history` to locate build steps creating large sizes or unexpected commands.
4. Cross-check history entries against the Dockerfile structure and build pipeline.
5. If you need to verify manifests or blobs on a registry, use OCI tools or registry APIs to inspect contents by digest.
6. To understand the actual configuration of a running container, inspect the container rather than only inspecting the image.

## 10. Distinguishing Image Inspection from Container Inspection

**`docker image inspect`** reads metadata from an image. **`docker container inspect`** (or `docker inspect` with a container name) reads state and configuration of a specific container.

A container can be created with values overriding image defaults:

~~~bash
docker run -d --name web-test \
  -e APP_MODE=testing \
  --user 10002 \
  alpine:3.20 sleep 600

docker image inspect alpine:3.20
docker container inspect web-test
~~~

In this example, the image defines defaults, while the container receives runtime environment variables and user overrides. Inspecting the image reveals packaged defaults; inspecting the container shows the settings applied to that specific instance along with its state, network settings, mounts, and runtime info.

After observing, remove the test container:

~~~bash
docker rm -f web-test
~~~

When troubleshooting application errors, inspect both levels. An image may declare the right default command while the container overrides command, environment, user, mounts, or network settings.

## 11. Spotting Common Issues from `inspect` and `history` Output

| Symptom | Possible inference | Next check |
|---|---|---|
| Architecture does not match target host | Image built for another platform | Check image index or build for target platform |
| `Config.User` empty or `root` | Process may run with elevated privileges | Review privilege requirements and consider a non-privileged user |
| `Entrypoint`/`Cmd` differs from expectations | Image may launch wrong binary or arguments | Compare Dockerfile and container creation command |
| `Env` contains sensitive values | Secret may have been baked into the image | Rotate credentials, strip secrets from build, release new image |
| History shows large package install step | Package caches or dependencies inflated image | Check install command, clean cache in same step, consider multi-stage builds |
| History shows file deletion yet image stays large | Files remain in an earlier layer | Avoid adding unneeded files in early layers or rebuild cleanly |
| `RepoDigests` is empty | Image may lack a registry digest link | Verify image source or push/pull for a registry reference |
| `RootFS` has many DiffIDs | Image has many filesystem changes | Use `history` to find change sources; DiffID count alone does not identify large layers |
| History reveals unwanted commands or info | History metadata may expose build details | Review build process and inputs passed to image |

History can expose build command strings. Never embed tokens, passwords, or secrets in Dockerfile commands because they can persist in metadata, layers, or caches. Use BuildKit secret mounts or pipeline secret management for sensitive data needed during builds.

## 12. Example Pre-Release Image Verification Workflow

For a built and tagged application image:

~~~bash
# List image and digests
docker image ls --digests orders-api

# Read overall metadata
docker image inspect orders-api:1.4.2

# Check platform and default command
docker image inspect --format \
  'OS={{.Os}} ARCH={{.Architecture}} USER={{.Config.User}} ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  orders-api:1.4.2

# View filesystem DiffIDs
docker image inspect --format '{{json .RootFS.Layers}}' orders-api:1.4.2

# Read full history
docker history --no-trunc orders-api:1.4.2
~~~

After reviewing output, confirm the image targets the right platform, has the intended user and command, contains no secrets, has sensible layers, and carries a traceable digest. To validate runtime behavior, launch a test container with production-like settings, check logs, and inspect that container before releasing.

## 13. Checklist for Reading Metadata and History

Before approving an image for deployment, verify:

- The correct repository, tag, or image ID is selected.
- `RepoDigest` is recorded if the image has a registry reference.
- `Os`, `Architecture`, and `Variant` match the target environment.
- `User`, `WorkingDir`, `Entrypoint`, and `Cmd` match application intent.
- `Env`, `Labels`, `ExposedPorts`, `Volumes`, and `Healthcheck` are properly understood.
- No secrets or sensitive data appear in metadata or build history.
- `RootFS` DiffIDs are properly understood as unpacked layer identifiers.
- Full `history` has been reviewed where needed and large steps are accounted for.
- `SIZE` in `history` is not mistaken for compressed blob size or physical disk usage.
- Default image metadata is distinguished from container runtime configuration.

## Conclusion

**`docker image inspect`** reveals image metadata including `Id`, `RepoTags`, `RepoDigests`, `Os`, `Architecture`, default configuration, and `RootFS` DiffIDs. **`docker history`** shows recorded build steps along with commands and change sizes. Combining both outputs helps verify platform compatibility, user and command defaults, large layers, and unusual metadata. Always distinguish image IDs, registry digests, and DiffIDs, and remember that history is neither a literal Dockerfile copy nor a complete measure of registry storage. When you need the configuration of a running instance, inspect the container itself.
