# Controlled Image Registries and Distribution

## Image Naming Structure: Registry, Namespace, Repository, and Tag

An image name is the reference that the Docker client uses to locate, pull, tag, and push images to a registry. A full reference can specify the registry host, namespace or project group, repository, and tag; additionally, a digest can be attached to identify the exact artifact content. Understanding each component helps prevent pulling the wrong image, distribute images to the right registry, organize repositories by team, and deploy the correct version.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Image naming structure is the foundation of the distribution workflow: the same image can be assigned multiple tags, pushed across multiple registries, and deployed by tag or digest depending on control requirements.

### 1. General Form of an Image Reference

An image reference typically takes the form:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG][@DIGEST]
```

Examples:

```text
nginx
nginx:1.27
docker.io/library/nginx:1.27
ghcr.io/example-org/payments-api:2.4.0
registry.example.com:5000/platform/orders/api:2026.12
registry.example.com/platform/orders/api:2026.12@sha256:0123...cdef
```

Key components:

| Component | Role | Example |
|---|---|---|
| Registry host | Server providing the Docker/OCI Registry API | `docker.io`, `ghcr.io`, `registry.example.com` |
| Port | Registry port if not using the default port | `5000`, `5443` |
| Namespace/project | Group or space owning the repository | `library`, `example-org`, `platform` |
| Repository | Image name within the namespace | `nginx`, `payments-api`, `orders/api` |
| Tag | Human-readable version label or release channel | `1.27`, `2.4.0`, `stable`, `latest` |
| Digest | Content hash of the manifest or image index | `sha256:...` |

Not every registry uses strictly one namespace level. Some registries support nested project paths, such as `platform/team/service`. Syntactically, the path portion can have multiple components; how the registry interprets namespace, project, and repository depends on the platform. In common Docker Hub examples, the path usually takes the form `NAMESPACE/REPOSITORY`.

### 2. Registry Host: Where Is the Image Stored?

A registry is a service that stores and distributes image manifests, configs, and layers. The registry host identifies the endpoint the Docker client contacts to pull or push an image.

Common registry hosts:

| Registry | Host in image reference | Example |
|---|---|---|
| Docker Hub | `docker.io` | `docker.io/library/nginx:1.27` |
| GitHub Container Registry | `ghcr.io` | `ghcr.io/example-org/api:2.0` |
| Google Artifact Registry | `<region>-docker.pkg.dev` | `asia-southeast1-docker.pkg.dev/project/repo/api:1.0` |
| Amazon Elastic Container Registry | `<account>.dkr.ecr.<region>.amazonaws.com` | `123456789012.dkr.ecr.ap-southeast-1.amazonaws.com/api:1.0` |
| Azure Container Registry | `<name>.azurecr.io` | `contoso.azurecr.io/team/api:1.0` |
| Self-managed registry | hostname or IP with port | `registry.example.com:5000/team/api:1.0` |

The registry host is typically distinct from the namespace. For example, in `ghcr.io/example-org/payments-api:2.4.0`, `ghcr.io` is the registry host, `example-org` is the namespace/owner, and `payments-api` is the repository.

If the registry runs on a non-default port, place the port immediately after the hostname:

```text
registry.example.com:5000/platform/api:1.0
```

Do not place the port after the repository or tag. The structure `registry.example.com/platform/api:1.0` means the registry is at host `registry.example.com`; `platform` is a path component, and `1.0` is the tag.

### 3. Docker Rules for Recognizing a Registry Host

In image reference syntax, the first path component is treated as a registry host when it contains a dot (`.`), a colon (`:`), or equals `localhost`. Without these indicators, Docker assumes the reference uses the default registry and the first component is a namespace/path.

Examples:

| Image reference | How Docker interprets it |
|---|---|
| `nginx` | Default registry, repository `library/nginx` on Docker Hub |
| `team/api:1.0` | Default registry, namespace `team`, repository `api` |
| `localhost:5000/api:1.0` | Registry host `localhost`, port `5000`, repository path `api` |
| `registry.example.com/team/api:1.0` | Registry host `registry.example.com`, path `team/api` |
| `my-registry/team/api:1.0` | No `.` or `:` in the first component, so it is not automatically treated as a host; it is a path on the default registry |

Therefore, when using a private registry, specify a clearly distinguishable hostname like `registry.example.com` or `localhost:5000`. A plain name like `my-registry` may be interpreted by Docker as a namespace on the default registry instead of a hostname.

### 4. Default Registry and the `library` Namespace on Docker Hub

When the registry host is omitted, Docker usually uses Docker Hub (`docker.io`) as the default registry. For official images written as a single component such as `nginx`, Docker Hub uses the `library` namespace.

The following notations are equivalent in terms of the referenced image:

```text
nginx
nginx:latest
docker.io/library/nginx:latest
```

`ubuntu:24.04` is also interpreted as the `ubuntu` image in the `library` namespace on Docker Hub with tag `24.04`. For images published by users or organizations, the namespace is normally written explicitly:

```text
docker.io/example-org/backend:2.1.0
```

When deployment documentation needs to clearly state the image source, write out the full registry and namespace rather than relying on implicit defaults. This is especially useful when an organization uses multiple registries or mirrors.

### 5. Namespace and Repository

A namespace groups repositories by user, organization, project, or release team. A repository is the logical image name within a registry; a repository can contain multiple tags and multiple digests corresponding to different releases.

Examples:

```text
ghcr.io/example-org/payments-api:2.4.0
ghcr.io/example-org/payments-worker:2.4.0
ghcr.io/example-org/platform/base-java:21
```

In the references above:

- `example-org` is the namespace/owner.
- `payments-api`, `payments-worker`, and `platform/base-java` are repository paths according to the registry's conventions.
- `2.4.0` or `21` is the tag.

Namespaces help organize push/pull permissions, ownership, and storage rules. A repository is the unit typically used to manage images for an application or component. Exact permission granularity depends on the registry: some grant permissions per namespace/project, while others do so per repository, team, or policy.

Choose repository names that describe the component and remain stable over the application lifecycle. Avoid creating a new repository just because each environment has a different configuration; typically you should use the same image artifact and supply environment-specific configuration when the container runs.

### 6. Repository and Tag Naming Rules

Docker Distribution repository paths generally use lowercase letters, digits, and allowed separators such as `.`, `_`, `-`, and `/` between components. Repository names must not contain uppercase letters or spaces. Tags follow different rules: tags can contain uppercase letters, lowercase letters, digits, underscores, periods, and hyphens; a tag can be up to 128 characters long and must begin with a letter, digit, or underscore according to the Docker reference grammar.

Common valid examples:

```text
team/api:1.2.3
team/api:release_candidate-2
team/api:Build2026.12
```

Invalid examples:

```text
Team/API:1.2.3       # repository path contains uppercase letters
team/api name:1.0    # contains a space
team/api:            # empty tag
```

Use readable, stable tags following a release convention, such as semantic versions (`2.4.0`), release candidates (`2.5.0-rc.1`), or commit identifiers (`git-a1b2c3d`). Avoid cramming environment details, timestamps, and inconsistent attributes into a single tag if doing so makes searching and automation difficult.

### 7. Tag: Human-Readable Label for an Image Reference

The tag is the portion after the final `:` in a repository reference. If neither a tag nor a digest is specified, Docker typically defaults the tag to `latest`.

Examples:

```bash
# No tag specified: Docker uses latest
docker pull nginx

# Specify a concrete tag
docker pull nginx:1.27

# Tags can be versions, release channels, or commits
docker pull ghcr.io/example-org/api:2.4.0
docker pull ghcr.io/example-org/api:stable
docker pull ghcr.io/example-org/api:git-a1b2c3d
```

`latest` does not mean the newest version by SemVer or the absolute latest build. It is just an ordinary tag named `latest`; the publisher decides which image that tag points to. The `latest` tag might point to an older version, an experimental build, or not exist at all.

Tags can be moved: the same tag name can point to a different digest after a new push. Therefore, tags are suited for human-readable naming and release channels, but they are not immutable identifiers if the registry allows tag updates.

### 8. Digest: Content Identifier for an Image

A digest is a hash of the referenced descriptor's content, usually formatted as an algorithm and a hex value:

```text
sha256:0123456789abcdef...<64 hex characters>...
```

In an image reference, the digest is placed after the `@` character:

```text
ghcr.io/example-org/payments-api@sha256:0123456789abcdef...
```

Tag and digest can be combined:

```text
ghcr.io/example-org/payments-api:2.4.0@sha256:0123456789abcdef...
```

When a digest is present, the digest determines the content that is pulled; the tag in the same reference provides human-readable context. Even if the tag is later updated to point to another digest, a reference with a digest still points to the content with the specified digest.

Digests are commonly used to pin artifacts in production or in pipelines requiring reproducibility. However, a digest only identifies descriptor content; it does not by itself prove a trusted publisher. To verify provenance and integrity according to organizational policy, combine signatures, provenance/attestation, and an appropriate trust policy.

### 9. Distinguishing Tag, Digest, Image ID, and Container ID

The following identifiers are frequently confused:

| Concept | What it identifies | Characteristics |
|---|---|---|
| Image reference (`repo:tag`) | Reference name pointing to an image in a registry or local image store | Human-readable; tag is mutable |
| Digest (`@sha256:...`) | Content of the referenced manifest/index | Content-addressable; suitable for pinning artifacts |
| Image ID | Image configuration/content identity in the local engine | Docker usually displays IDs as `sha256:...`; not identical to the registry manifest digest |
| Container ID | A container instance created from an image | Each created container gets its own ID |

One image can have multiple tags. One tag can be moved to a new digest. Multiple containers can be created from the same image while having different container IDs and different runtime states and configurations.

When verifying a deployed image, record both the registry reference and actual digest, and inspect the container to see the image ID the container is using. Do not compare the image ID with the manifest digest assuming they must match; they represent different identifier layers in the image structure.

### 10. Tagging a Local Image

After building a local image, use `docker image tag` (or `docker tag`) to create a new reference pointing to the same image content in the local image store:

```bash
# Build local image
docker build -t payments-api:dev .

# Create reference with registry and namespace for pushing
docker tag payments-api:dev \
  registry.example.com/platform/payments-api:2.4.0

# View local tags
docker image ls
```

`docker tag` does not recompile the application or modify layer contents; it adds another reference name for an existing image. After tagging, the same image ID can appear under multiple `repository:tag` entries.

If tagged by mistake, you can remove a local reference with `docker image rm repository:tag`; this removes the local reference name and only deletes image data when no remaining references or containers need it. Do not confuse removing a local tag with deleting a repository on a remote registry.

### 11. Pulling an Image from a Registry

`docker pull` downloads an image from a registry into the local image store:

```bash
# Pull from Docker Hub
docker pull nginx:1.27

# Pull from a private registry
docker pull registry.example.com:5000/platform/api:2.4.0

# Pull by digest
docker pull registry.example.com/platform/api@sha256:0123456789abcdef...
```

If no registry host is specified, Docker uses the default registry. If the repository is private, the client must authenticate and have pull permissions. On a successful pull, Docker fetches the manifest/config and any missing layers; layers already present in the local cache can be reused.

You can inspect local references and digests:

```bash
docker image ls --digests
docker image inspect registry.example.com/platform/api:2.4.0
```

### 12. Logging In and Pushing Images to a Registry

Before pushing to a private repository, a user or pipeline must authenticate with the registry:

```bash
docker login registry.example.com
```

For automation, avoid placing passwords directly on the command line or in source code. You can use stdin:

```bash
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

The token must have appropriate permissions, such as push access to the designated namespace/repository. After authenticating, tag the local image with its full name and push:

```bash
docker tag payments-api:dev \
  registry.example.com/platform/payments-api:2.4.0

docker push registry.example.com/platform/payments-api:2.4.0
```

For registries with a custom hostname and port, use the exact same reference across login, tag, pull, and push. Push permissions are typically controlled per namespace/project/repository depending on the platform.

The Docker CLI can store login details via a credential helper or Docker client configuration. On shared CI machines, use appropriate secrets and credential stores, remove credentials after the job when necessary, and never print authentication config file contents into logs.

### 13. Image Names in Private Registries and Internal Environments

An organization can use a private registry to control access, store tested images, mirror upstream images, and enforce vulnerability scanning policies.

Examples:

```text
registry.example.com:5000/platform/base/java:21
registry.example.com:5000/payments/api:2.4.0
registry.example.com:5000/payments/worker:2.4.0
```

In this structure:

- `registry.example.com:5000` is the registry endpoint.
- `platform` and `payments` are namespaces or project paths per registry conventions.
- `base/java`, `api`, and `worker` are repository paths.
- `21` and `2.4.0` are tags.

Standardize path naming by owning team or business domain, for example `team/service` or `project/component`. If the registry enforces its own project concept, follow the platform's conventions and permissions rather than guessing from path names.

### 14. Multi-Platform Images and Tags

A tag can point to a manifest list/image index containing multiple manifests for different platforms, such as `linux/amd64` and `linux/arm64`. When pulling that tag, Docker selects the manifest matching the target machine's platform.

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/api:2.4.0 \
  --push .
```

Tag `2.4.0` can reference an OCI image index or Docker manifest list. Each platform entry in turn references a separate image manifest. The digest of the index and the digest of each platform manifest differ because they identify different descriptors.

When pinning a digest for a multi-platform workload, know whether the pinned digest is the index digest or a specific platform manifest digest. Pinning the index digest preserves the same set of platform mappings; pinning a manifest digest locks onto a specific platform. The choice depends on deployment requirements and how the platform handles image references.

### 15. Common Mistakes When Reading or Creating Image References

| Symptom | Possible cause | Resolution |
|---|---|---|
| Docker pulls from Docker Hub by mistake | Registry host omitted or first component lacks `.`, `:`, or `localhost` | Specify the full registry FQDN, plus port if needed |
| `repository does not exist` | Wrong namespace or repository path | Verify spelling, project path, and access permissions |
| `manifest unknown` | Tag or digest does not exist in the repository | Check whether the tag was pushed and verify the target registry |
| `unauthorized` or `denied` | Not logged in, expired token, or missing pull/push permissions | Authenticate to the right registry and check permission scopes |
| Push reports wrong repository/path | Local tag lacks the correct registry/namespace | Use `docker tag` with the full reference before pushing |
| `latest` tag pulls an unexpected build | `latest` is just an ordinary tag and can be moved | Use a version tag or a verified digest |
| Invalid repository name | Path contains uppercase letters, spaces, or disallowed characters | Normalize repository path per Docker reference rules |
| Tag not found even though local image exists | Local image only has a different tag | Tag with the exact reference, then push |
| Digest differs between index and platform image | Comparing digests of different descriptors | Clarify whether comparing the index digest or manifest digest |
| Registry login fails | Wrong host/port or credentials do not match the endpoint | Log in to the right registry host using a token with required scopes |

### 16. Standardizing Image Naming in CI/CD

An image distribution pipeline can follow this workflow:

1. **Select target registry:** identify registry host, port, project/namespace, and repository according to ownership.
2. **Determine version:** use semantic version, release channel, or commit identifier per convention.
3. **Build image:** create the image with an internal tag or the full tag from the start.
4. **Inspect artifact:** verify architecture, labels, scan results, and image configuration.
5. **Push image:** authenticate with a least-privilege token and push the exact reference.
6. **Record digest:** capture the digest after pushing and store it alongside release metadata.
7. **Deploy:** prefer references with a digest when immutability is needed; keep the tag so operators can recognize it easily.
8. **Manage lifecycle:** enforce retention, clean up old tags, and manage repository access permissions.

Example convention:

```text
registry.example.com/payments/orders-api:2.4.0
registry.example.com/payments/orders-api:git-a1b2c3d
registry.example.com/payments/orders-api:2.4.0@sha256:<digest>
```

Version tags serve communication and release lookup. Commit tags trace back to source. Digests are used to deploy the exact tested artifact. Pipelines should store all three pieces of information when strict release control is required.

### 17. Key Principles to Remember

- The registry host specifies where images are stored and distributed; the port immediately follows the hostname.
- Namespace/project organizes ownership; repository identifies the logical image in the registry.
- A tag is a human-readable, mutable name; if omitted, Docker usually defaults to `latest`.
- A digest identifies descriptor content and is suited for pinning artifacts; it does not by itself prove a trusted publisher.
- Docker Hub is the default registry when no host is specified; single-component official images usually reside in the `library` namespace.
- The first component is only interpreted as a registry host when it contains `.`, `:`, or equals `localhost`.
- Repository paths should use lowercase letters and valid characters; tags have a separate grammar and may contain uppercase letters.
- `docker tag` creates a local reference; `docker push` distributes an image to a registry; `docker pull` downloads an image.
- Distinguish between image reference, image digest, image ID, and container ID.
- For multi-platform images, distinguish the index digest from per-platform manifest digests.
- Use least-privilege credentials and never expose tokens in logs or source code.

An image name combines registry, namespace, repository, and tag to indicate storage location, owning team, artifact, and human-readable version. Digests add the ability to reference exact content more reliably than tags. By standardizing naming, authenticating to the right registry, recording digests, and deploying tested artifacts, teams can distribute images consistently across environments and reduce the risk of pulling or deploying the wrong version.
