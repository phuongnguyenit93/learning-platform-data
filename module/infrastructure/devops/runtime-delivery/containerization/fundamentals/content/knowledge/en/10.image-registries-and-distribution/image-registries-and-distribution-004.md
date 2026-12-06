# Pulling Images by Tag and Verifying the Selected Image

## Context and Objectives

Container images are typically distributed through registries. A single image can have multiple tags to help users select versions—such as a release version tag, a stable branch tag, or the `latest` tag. During deployment, merely seeing a repository name and tag is insufficient to prove a machine downloaded the intended content, because tags can be updated to point to different images.

A reliable workflow separates into three distinct actions:

1. **Select the reference:** determine the registry, repository, tag or digest, and required CPU/OS platform.
2. **Pull the image:** download image content from the registry into the local image store.
3. **Verify:** inspect digest, image ID, OS, architecture, tag, and publishing source to confirm the actual image matches the selection.

Tags help humans pick human-readable versions, whereas digests identify specific content. When confirming the exact image selected, the digest and image metadata matter more than simply looking at the tag in the pull command.

This lesson belongs to the **Controlled Image Registries and Distribution** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners can:

- Read an image reference structure consisting of registry, namespace, repository, and tag.
- Pull images by tag using Docker or Podman.
- Understand that tags are mutable and why the `latest` tag does not guarantee the newest image at all times.
- Distinguish tag, manifest digest, platform manifest digest, and image ID.
- Inspect `RepoDigests`, image ID, OS, architecture, and metadata after pulling.
- Understand multi-platform images and how platform selection works during a pull.
- Compare local image details against manifests on the registry.
- Verify an expected digest from a trusted publishing source.
- Recognize the limitations of metadata inspection and the role of image signatures.

## Image Reference Structure

An image reference typically takes the form:

    [REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
    [REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY@sha256:DIGEST

Examples:

    nginx:1.27
    docker.io/library/nginx:1.27
    ghcr.io/acme/payments-api:2.4.1
    registry.example.com:5000/platform/worker:2026.12
    registry.example.com/platform/worker@sha256:0123456789abcdef...

Components:

- **Registry host:** registry server, e.g., `docker.io` or `ghcr.io`. If omitted, Docker generally defaults to Docker Hub.
- **Namespace:** group or account holding the repository. On Docker Hub, the `library` namespace holds official images such as `nginx`.
- **Repository:** name of the image in the registry.
- **Tag:** human-readable label attached to a version or release stream, e.g., `1.27`, `2.4.1`, `stable`, or `latest`.
- **Digest:** content hash, typically formatted with algorithm and value `sha256`. A digest identifies the referenced manifest or object, depending on digest type.

Do not confuse an image name with a container name. An image reference is used to download or create containers; a container name is assigned when creating a container, e.g., via `--name`.

### Default Tag and the `latest` Tag

If the tag is omitted from an image reference, Docker usually uses `latest` by CLI convention:

    docker pull nginx

This command is equivalent to requesting the `nginx:latest` reference on the default registry. It does not mean Docker automatically discovers the highest version number or periodically updates the image on its own.

The `latest` tag is simply a tag name managed by the publisher. A publisher may point `latest` to a new release, leave it unchanged for a long time, or not publish it at all. Never assume `latest` is always the newest for security, the newest by semantic version, or suitable for production.

For controlled deployments, pick an explicit version tag and record its corresponding digest. If policy requires high reproducibility, pin the digest directly.

## Pulling Images by Tag

### Using `docker pull`

Basic syntax:

    docker pull IMAGE[:TAG]

Example pulling an image by tag:

    docker pull nginx:1.27

Pulling from a specific registry:

    docker pull ghcr.io/acme/payments-api:2.4.1

Pulling from an internal registry with a port:

    docker pull registry.example.com:5000/platform/worker:2026.12

Docker contacts the registry, resolves the appropriate manifest, downloads the necessary layers, and saves the image to the local image store. Layers already present locally can be reused by digest, so actual downloaded bytes may be smaller than the total image size.

When a pull completes, the CLI typically prints download progress or confirms existing layers, along with the digest of the retrieved content. Save this digest info and proceed to inspect the local image.

### Using `podman pull`

Podman provides an equivalent command:

    podman pull docker.io/library/nginx:1.27

With a private registry:

    podman pull registry.example.com/platform/worker:2026.12

Podman can use user-specific storage when running rootless or system storage when running rootful. Consequently, an image pulled in a rootless session will not automatically appear in the image list of a rootful session, and vice versa.

### Authenticating with a Private Registry

A registry may require login. Use:

    docker login registry.example.com

Docker stores authentication details via a credential helper or corresponding config mechanism. Do not put passwords directly inside Dockerfiles, command history, or build scripts.

In CI, use the CI system's secret store and a secure login method. Example using a token passed via an environment variable:

    printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
      --username "$REGISTRY_USER" \
      --password-stdin

Variable names are illustrative; the token must be granted least-privilege pull access to the required repositories. Never write tokens to logs, and avoid sharing a single administrative credential across all pipelines.

With Podman:

    podman login registry.example.com

`--password-stdin` can be used in automated environments if supported by the version and configuration.

### Pulling the Same Tag Again

You can run pull again:

    docker pull nginx:1.27

If the registry updated the tag to point to a different digest, Docker downloads the new content and updates the local tag. If the tag still points to the same digest, most existing layers are reused.

A container already created from the previous image does not automatically change its filesystem when the local tag is updated. Existing containers remain bound to the image ID they were created from. To use the new content, create a new container from the newly pulled image.

## Tags Can Change, Digests Identify Content

### Why Is a Tag Not Sole Proof?

A tag is a reference name managed by a registry. A tag like `stable` or `2.4.1` can be moved to another manifest if the publisher updates the repository. Thus, two machines pulling the same tag at two different times can receive different content.

Example:

    Time A:
    acme/api:stable -> sha256:aaaa...

    Time B:
    acme/api:stable -> sha256:bbbb...

The tag name remains `stable`, but the manifest content has changed. This may be an intentional update by the publisher, yet pipelines need to record the digest to know exactly what content was received.

### What Is a Digest?

A digest is a content-based identifier. In OCI/Docker registries, manifests are typically identified by a SHA-256 digest. An image reference can use a digest:

    docker pull ghcr.io/acme/payments-api@sha256:0123456789abcdef...

A digest does not silently change when a tag is updated. If the digest was obtained from a trusted publishing source and verified for the right manifest type, it identifies the exact requested content.

Digests guarantee integrity relative to the hashed content, but a digest alone does not prove who published the image. To verify provenance, add signatures, provenance metadata, or an appropriate trust mechanism.

### Tags and Digests Can Be Used Together

Both tag and digest can appear in the same reference:

    ghcr.io/acme/payments-api:2.4.1@sha256:0123456789abcdef...

The tag provides a human-readable label; the digest specifies the exact requested content. When a digest is provided, resolution is governed by the digest regardless of where the tag points later.

A release workflow can record both tag and digest in release metadata so humans can recognize it easily while pipelines still pin the exact content.

## Distinguishing Manifest Digest and Image ID

This is an important distinction when verifying a pulled image.

### Manifest Digest

Registries distribute manifests describing an image's config and layers. The manifest digest is the hash of the manifest content. For multi-platform images, a tag can point to an image index (manifest list) containing separate manifests for each platform.

The manifest digest typically appears in pull output or in the local image's `RepoDigests`, depending on the engine and distribution path.

### Image ID

A Docker image ID is typically the digest of the image configuration object. The config object contains details such as environment variables, default command, user, working directory, and the list of layer diff IDs.

An image ID is not synonymous with a manifest digest. The same config and layer content can be packaged in different manifests or referenced across multiple repositories/tags. Therefore, do not compare an image ID against a manifest digest and conclude they must match.

### Comparison Table

| Value | What it identifies | What it is used for |
|---|---|---|
| Tag | Reference name managed by the registry | Selecting human-readable versions |
| Manifest digest | Manifest or index content | Pinning and verifying registry-distributed content |
| Platform manifest digest | Manifest for a specific OS/architecture | Identifying an image for a single platform |
| Image ID | Image config object in the local store | Identifying local images and comparing configuration |
| Layer digest | Blob/layer content | Identifying and reusing individual filesystem layers |

When verifying the exact published image, prioritize comparing the digest against a digest published through a trusted channel. Image ID is useful for confirming which local image a container uses, but it does not replace verifying the registry manifest.

## Inspecting an Image After Pulling

### Listing Images and Digests

Docker:

    docker image ls --digests

This command lists repository, tag, image ID, and digest if corresponding info exists in the local store. One image can have multiple tags pointing to the same image ID.

Podman:

    podman images --digests

The output helps check whether the image exists in the current user's or system's storage.

### Viewing Image Details

Docker:

    docker image inspect nginx:1.27

To view specific key fields:

    docker image inspect --format '{{.Id}}' nginx:1.27
    docker image inspect --format '{{.Os}}/{{.Architecture}}' nginx:1.27
    docker image inspect --format '{{json .RepoTags}}' nginx:1.27
    docker image inspect --format '{{json .RepoDigests}}' nginx:1.27

Key fields to inspect:

- `Id`: image ID of the config object.
- `RepoTags`: repository/tags currently attached to the local image.
- `RepoDigests`: repository digests recorded for the image.
- `Os`: target operating system of the image.
- `Architecture`: target CPU architecture.
- `Config.User`: default user inside the image.
- `Config.Entrypoint` and `Config.Cmd`: default startup commands.
- `Created`: creation timestamp of image metadata, not sole proof of pull time.

Podman:

    podman image inspect nginx:1.27

Output structures can vary across engines and versions. Check the corresponding fields rather than assuming every Docker template format works identically in Podman.

### Reading `RepoDigests`

`RepoDigests` shows the image digests associated with repository references in local metadata. View with:

    docker image inspect --format '{{json .RepoDigests}}' nginx:1.27

If `RepoDigests` is empty, the image may have been built locally, loaded from an archive, or saved in a way that did not preserve repository digests. That does not automatically mean the image is wrong, but this field alone is insufficient to confirm the registry source.

If the list contains multiple repository digests, identify the specific registry/repository to compare against. Do not grab an arbitrary digest from the list to compare against an expected digest from a different repository.

### Checking Which Image a Container Uses

After creating a container:

    docker create --name api-check ghcr.io/acme/payments-api:2.4.1
    docker inspect --format '{{.Image}}' api-check

The container's `Image` field indicates the image ID from which the container was created. Compare it with:

    docker image inspect --format '{{.Id}}' ghcr.io/acme/payments-api:2.4.1

If the local tag is updated afterward, the already created container retains its reference to the old image ID. That is why images should be verified before creating containers and why image ID/digest should be recorded during deployment.

Clean up the check container:

    docker rm api-check

## Inspecting Manifests on the Registry

### Using Buildx Imagetools

Docker Buildx can inspect an image's manifest directly on a registry:

    docker buildx imagetools inspect nginx:1.27

The output can show the digest and platform list such as `linux/amd64`, `linux/arm64`, or other variants. This is useful for verifying registry contents without relying solely on local metadata.

For a private registry:

    docker buildx imagetools inspect registry.example.com/platform/worker:2026.12

Manifest details help confirm which digest a tag currently points to and which platforms the publisher released.

### Using `docker manifest inspect`

Some environments use:

    docker manifest inspect nginx:1.27

This command displays the manifest or manifest list. Output may vary by Docker version and registry. For modern BuildKit workflows, Buildx `imagetools` is typically a convenient choice for inspecting manifests from a registry.

### Comparing Digests Against Release Information

A verification workflow can follow these steps:

1. Obtain the expected digest from release metadata, registry UI/API, or an authenticated publishing channel.
2. Verify the repository and tag are correct.
3. Inspect the manifest from the registry and identify the corresponding digest.
4. Pull the image.
5. Check `RepoDigests` and local image metadata.
6. Compare digests at the matching level: index digest against index digest, or platform manifest digest against platform manifest digest.
7. Record the image ID, digest, platform, and pull timestamp in the deployment record.

Do not compare a manifest list digest against a platform manifest digest and treat the difference as an error. They are two distinct objects in the multi-platform distribution chain.

## Multi-Platform Images and Platform Selection

### Manifest List or Image Index

A tag can point to an image index containing multiple manifests for different platforms. For example, a single tag can provide:

- `linux/amd64`
- `linux/arm64`
- `linux/arm/v7`
- `windows/amd64`

When pulling, the engine chooses the manifest matching the host's default platform or an explicitly specified platform. Consequently, two hosts with different architectures can pull the same tag yet receive different platform manifests.

### Specifying Platform During Pull

Docker supports specifying a platform:

    docker pull --platform linux/amd64 nginx:1.27

This example requests the image for Linux x86-64. For ARM machines, you can choose:

    docker pull --platform linux/arm64 nginx:1.27

Podman also supports platform selection in modern releases:

    podman pull --platform linux/amd64 nginx:1.27

Check the documentation and actual engine version since platform options may vary across environments.

### Verifying Platform After Pull

Docker:

    docker image inspect --format '{{.Os}}/{{.Architecture}}' nginx:1.27

The output must match the selected platform. Running an image with the wrong architecture may result in an `exec format error` or require suitable emulation.

Inspect the manifest index:

    docker buildx imagetools inspect nginx:1.27

Cross-check the platform list against the OS/architecture of the local image. Never rely solely on the tag name, because tags do not necessarily indicate platform.

### Index Digest vs. Platform Digest

For a multi-platform image:

    Tag
     |
     v
    Image index / manifest list
       |
       +--> linux/amd64 manifest
       |
       +--> linux/arm64 manifest
       |
       +--> windows/amd64 manifest

The index digest identifies the set of platform references. Each manifest digest identifies the specific image for that platform. When pinning a digest, know whether you are pinning the index or a platform manifest to ensure deployment goals are met.

## Verifying Provenance and Integrity

### Digests Confirm Content, Not Publisher Identity

If a digest matches a digest provided over a trusted channel, you can verify that the pulled content matches the expected value. However, if an attacker alters both the image and the digest string on the same untrusted channel, comparing them does not prove a valid publisher.

Therefore, digests must be retrieved from an authenticated source—such as signed release metadata, an access-controlled registry, or an internal artifact system.

### Image Signatures

Some organizations use image signing tools such as Cosign to verify publishers or release workflows. Illustrative example when a trusted public key is available:

    cosign verify --key cosign.pub \
      registry.example.com/platform/worker@sha256:...

The command requires the exact digest and a public key distributed through a trusted channel. With keyless signing, the verification policy must bind the certificate identity and OIDC issuer to the publishing organization.

Signatures verify the relationship between an artifact and a signing identity per policy. They complement digests rather than replacing selection of the right repository, tag, platform, and digest.

### Do Not Run an Image Just to Inspect Metadata

Pulling an image only downloads content to the local store; it does not start any process inside the image. You can inspect metadata without running a container:

    docker image inspect registry.example.com/platform/worker:2026.12

Only run an image after verifying its source and content per security requirements. Never use `run` as the sole means of verifying that the right image was pulled.

## Controlled Pull and Verification Workflow

A practical team workflow may include:

1. **Select source:** confirm the exact registry host and repository.
2. **Select tag:** use an explicit release tag rather than relying on `latest` when version control is required.
3. **Determine platform:** choose OS/architecture matching target deployment nodes.
4. **Obtain expected digest:** use release metadata or a trusted channel; note whether it is an index or platform manifest.
5. **Log in if needed:** use least-privilege pull credentials and avoid exposing tokens.
6. **Pull image:** specify tag or digest along with platform if needed.
7. **Inspect local image:** verify `RepoTags`, `RepoDigests`, image ID, OS, architecture, and relevant metadata.
8. **Inspect manifest:** use Buildx `imagetools inspect` to verify the tag and platforms on the registry.
9. **Verify trust:** check signature/provenance if required by policy.
10. **Record artifact:** store repository, tag, digest, image ID, platform, and pull timestamp.
11. **Create container or deploy:** reference the verified image, preferring digests in environments requiring exact pinning.

If digest or platform mismatches occur, halt deployment and investigate the image source, tag, architecture, or mirroring process. Never automatically swap to another tag merely because it pulls successfully.

## Kubernetes Integration

Kubernetes declares images in the Pod spec:

    spec:
      containers:
        - name: api
          image: ghcr.io/acme/payments-api:2.4.1
          imagePullPolicy: IfNotPresent

Common pull policies:

| Policy | General behavior |
|---|---|
| `Always` | Kubelet asks the container runtime to verify the image reference against the registry at startup; existing layers can still be reused by digest |
| `IfNotPresent` | Pulls only when the image is absent locally per runtime rules |
| `Never` | Does not pull; requires the image to already exist on the node |

Kubernetes has default rules for `imagePullPolicy` depending on how the image tag is specified when the Pod object is created. Do not rely on changing the tag in the spec later and assuming the policy automatically updated; explicitly declare the policy in the manifest when deterministic behavior is required.

For production workloads, pinning the digest ensures nodes run identical image content:

    image: ghcr.io/acme/payments-api@sha256:0123456789abcdef...

If using a private registry, configure `imagePullSecrets` or a credential provider per cluster policy. Never place registry tokens directly inside Dockerfiles or images.

Kubernetes status can display both the requested image and the `imageID` reported by the runtime. Inspect with:

    kubectl describe pod api-pod
    kubectl get pod api-pod -o jsonpath='{.status.containerStatuses[*].imageID}'

The format of `imageID` in status depends on the container runtime and registry; verify the actual digest and platform rather than assuming this string always matches Docker's local image ID.

## Comprehensive Hands-On Exercise

The objective is to pull an image by tag, inspect digest and image ID, verify platform, and compare tag against digest.

### Step 1: Pull an Image by Tag

    docker pull alpine:3.20

Observe the output, noting the digest Docker displays and which layers were downloaded or already existed.

### Step 2: Inspect Local Metadata

    docker image ls --digests alpine
    docker image inspect alpine:3.20
    docker image inspect --format '{{.Id}}' alpine:3.20
    docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:3.20
    docker image inspect --format '{{json .RepoDigests}}' alpine:3.20

Record tag, `RepoDigests`, image ID, and platform. Note why the image ID is not necessarily equal to the manifest digest.

### Step 3: Inspect the Manifest on the Registry

    docker buildx imagetools inspect alpine:3.20

Observe which digest the tag points to and the platform list. Compare against the local platform after pulling.

### Step 4: Pull by Specific Platform

    docker pull --platform linux/amd64 alpine:3.20

Inspect again:

    docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:3.20

On non-amd64 machines, pulling by platform may change which image is associated with the local tag. Record the platform before and after to see why the same tag can represent different platform manifests.

### Step 5: Pull by Digest

Retrieve the appropriate digest from the pull output or inspected manifest. Then use a reference like:

    docker pull alpine@sha256:<verified-digest>

Replace the placeholder with the actual digest from your lab environment. Check `RepoDigests` and image metadata to confirm the content pulled by digest.

### Step 6: Create a Container and Verify Image ID

    docker create --name alpine-check alpine:3.20
    docker inspect --format '{{.Image}}' alpine-check
    docker image inspect --format '{{.Id}}' alpine:3.20
    docker rm alpine-check

Compare the two image IDs. As long as the tag was not updated between the two commands, they should point to the same local image. If the tag was updated, the created container retains the image ID from creation time.

### Step 7: Optional Cleanup

If you do not need to keep the lab image:

    docker image rm alpine:3.20

Only remove images when no remaining containers or workflows need them. You do not have to delete the image solely to complete the lesson.

## Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pull returns `denied` or `unauthorized` | Not logged in, expired token, or missing repository permissions | Check registry host, login, and pull permissions |
| Tag pulls successfully but image is not as expected | Publisher moved the tag | Cross-check digest against release metadata |
| Tag missing in `RepoTags` | Image was pulled by digest or local metadata differs | Check `RepoDigests` and inspect by image ID |
| `RepoDigests` is empty | Image built/loaded locally or lacks recorded repository digest | Verify source via registry manifest and release pipeline |
| Running image fails with `exec format error` | Wrong architecture selected or incompatible binary | Check `Os/Architecture` and platform manifest |
| Two machines pull the same tag and get different images | Tag changed over time or machines selected different platforms | Pin digest and record platform |
| Digest does not match expected value | Compared index digest with platform manifest digest, wrong repository, or tag changed | Identify digest type and compare at the same level |
| Image ID differs from manifest digest | They identify two different objects | Compare `RepoDigests` against manifest digest; use `Id` for the config object |
| Pulled new image but old container runs old image | Container was created from the old image ID | Recreate container from the newly verified image |
| Kubernetes does not pull new image | `imagePullPolicy` or local cache prevents runtime check as expected | Check policy, image reference, and `imageID` in Pod status |

## Summary

A tag is a human-readable label managed by a registry and can be updated to point to different content. Pulling by tag retrieves the image referenced by that tag at registry lookup time, but reading the tag alone is insufficient to verify content. A digest identifies a specific manifest; for multi-platform images, distinguish the index digest from per-platform manifest digests.

After pulling, inspect `RepoTags`, `RepoDigests`, image ID, OS, and architecture via `docker image inspect` or `podman image inspect`. Image ID is the digest of the config object, not the manifest digest. Use Buildx `imagetools inspect` to view registry manifests and match digests for the target platform. If publisher verification is needed, supplement with signatures/provenance per trust policy; a digest alone only confirms content matches the supplied value.

In deployment pipelines, select registry/repository/tag clearly, determine platform, retrieve the digest from a trusted source, pull, inspect, verify, and then create containers. For environments requiring the exact same artifact across all nodes, pin the digest and record image ID, platform, and release details for accurate deployment traceability.
