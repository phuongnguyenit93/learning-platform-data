# Naming Built Images for Pushing and Sharing

When Docker Compose builds a service, the output is a **Docker image** that can be used to create multiple containers. If you want another team, a CI machine, or an integration testing environment to use that **exact build**, you must assign an image name that can be referenced from a registry, tag it appropriately, and push the image to the registry. Having only a Dockerfile and `docker compose up` is not enough to share an image built on your machine.

This lesson belongs to the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We will distinguish image name, repository, tag, and digest; learn how to combine `build:` with `image:` in Compose; practice building and inspecting image names locally; and then walk through authenticating, pushing, pulling, and verifying so multiple environments can share the same artifact. This approach enables releasing a multi-service stack with networks, volumes, environment variables, secrets, and healthchecks without rebuilding the application on each deployment host.

## 1. What Are Image, Repository, Tag, and Registry?

A full image reference typically looks like:

```text
registry.example.com:5000/team/catalog-api:1.4.2
│                         │             │
│                         │             └── tag: version/release name
│                         └──────────────── repository: namespace + image
└────────────────────────────────────────── registry host and port (if any)
```

In practice, common forms include:

| Reference | Explanation |
| --- | --- |
| `nginx:stable-alpine` | Short name; Docker defaults to resolving the image on Docker Hub under the appropriate namespace. |
| `docker.io/acme-team/catalog-api:1.4.2` | Repository `acme-team/catalog-api` on Docker Hub, tag `1.4.2`. |
| `ghcr.io/acme-team/catalog-api:1.4.2` | Image on GitHub Container Registry (GHCR). |
| `registry.example.com:5000/team/catalog-api:1.4.2` | Self-managed registry, potentially running on a custom port. |
| `docker.io/acme-team/catalog-api@sha256:<digest>` | Reference by manifest content digest, used to identify an exact artifact. |

Names such as `acme-team` and `registry.example.com` are illustrative only, not accounts or registries available for you to push to.

A **repository** is the location storing image versions on a registry. A **tag** is a readable name pointing to an image manifest; tags may describe a version such as `1.4.2`, a commit such as `sha-a1b2c3d`, or an environment such as `staging`. A **digest** (e.g., starting with `sha256:`) identifies manifest content by cryptographic hash. For multi-architecture images, the manifest list/index digest may differ from each per-platform manifest digest.

Do not confuse Docker image tags with Git tags: the two exist in independent systems. Image tags **can be overwritten** on a registry if registry policy permits. Therefore `myapp:latest` or `myapp:staging` is not proof of an immutable build. For environments requiring exact reproducibility, use a unique tag per build and reference by digest during deployment.

## 2. Two Important Keys in Compose: `build` and `image`

Example of a self-built service with an explicit image name:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: "docker.io/acme-team/catalog-api:1.4.2"
```

The two keys have distinct responsibilities:

- `build:` specifies the **source to build the image**: build context, Dockerfile, build args, build secrets, and options supported by the Compose CLI.
- `image:` sets the **reference for the resulting image**. When building this service, Compose tags it with the `image:` value so the image can be located and pushed to the corresponding registry.

If a service defines only `build:` without `image:`, Compose can still build and run locally and usually names the image after the project/service. However, that is not an explicit publish repository name for other environments; `docker compose push` typically warns or skips services lacking `image:`. To push and share intentionally, **declare `image:` explicitly**.

If a service defines only `image:` without `build:`, Compose can pull the image from a registry and run containers, which suits staging/production hosts without source code or Dockerfiles.

| Service configuration | Desired behavior | Use case |
| --- | --- | --- |
| `build:` only | Build image from source on current machine for internal use | Local development; no explicit publish workflow yet. |
| `build:` and `image:` | Build from source and assign the exact name/tag for pushing | CI builds, creating release artifacts, or shared images. |
| `image:` only | Pull and run an existing image | Deploying or running tests from a published artifact. |

**Do not assume `docker compose up` always rebuilds.** For a service with both `build` and `image`, whether Compose prefers pulling or building is influenced by `pull_policy`, cache, and CLI version. When you need to ensure a fresh build from source, run an explicit `docker compose build` or `docker compose up --build`. When you need to ensure running a published artifact, deployment config should use a pinned `image:`, followed by `docker compose pull` and tag/digest verification.

## 3. Lab: Building a Named and Tagged Image Locally

This lab requires no registry account. You only need Docker Engine or Docker Desktop running, Docker Compose V2, and internet connectivity to pull the base image if not already cached. Create a new practice directory and place the **two files** below inside it.

File `Dockerfile`:

```dockerfile
FROM alpine:3.20

ARG BUILD_REVISION=local
RUN printf '%s\n' "$BUILD_REVISION" > /opt/build-revision

CMD ["sh", "-c", "printf 'Image revision: '; cat /opt/build-revision"]
```

File `compose.yaml`:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        BUILD_REVISION: "demo-001"
    image: "compose-tag-lab/api:${IMAGE_TAG:-dev}"
```

`compose-tag-lab/api` here is a **local repository name**; the default tag `dev` comes from `${IMAGE_TAG:-dev}` interpolation. This reference is not a repository you have permission to push to on a public registry. `BUILD_REVISION` is written to a file inside the image so we can inspect artifact contents; do not pass secrets in build args as done in this illustration.

### Step 1 — Inspect Effective Configuration Before Building

Run from the directory containing the two files:

```bash
docker compose version
docker context show
docker compose -p image-tag-lab -f compose.yaml config --quiet
docker compose -p image-tag-lab -f compose.yaml config --images
```

Expected: `config --images` displays `compose-tag-lab/api:dev`. It shows the **image name Compose will use**, not that the image has already been built. If an older Compose plugin lacks a `config` option, check the CLI version and view the full resolved config with `docker compose ... config`.

### Step 2 — Build and Inspect the Image Tag

```bash
docker compose -p image-tag-lab -f compose.yaml build api
docker image ls compose-tag-lab/api
docker image inspect compose-tag-lab/api:dev --format '{{.Id}}'
```

Expected: `docker image ls` shows repository `compose-tag-lab/api` with tag `dev`; `inspect` prints the local image ID. That ID identifies the image within the Docker Engine; it is **not** a registry path or a manifest digest used for pulling on another machine.

Run a temporary container from the image:

```bash
docker compose -p image-tag-lab -f compose.yaml run --rm api
```

Expected output:

```text
Image revision: demo-001
```

The `/opt/build-revision` file was packaged into the image at build time. `run --rm` creates a temporary container and removes that container when it exits; it **does not** remove the image.

### Step 3 — Change the Tag Without Changing Source Code

You can add another tag to the **same built image**:

```bash
docker image tag compose-tag-lab/api:dev compose-tag-lab/api:0.1.0
docker image inspect compose-tag-lab/api:dev --format '{{.Id}}'
docker image inspect compose-tag-lab/api:0.1.0 --format '{{.Id}}'
```

Both `inspect` commands usually print the **same image ID**, because `docker image tag` creates a new name/tag reference to an existing image without re-running the Dockerfile. This is useful when CI decides the release name after building and testing an artifact.

If you change `BUILD_REVISION` in the Compose file and want `/opt/build-revision` to change, you must **rebuild**; renaming/retagging will not alter layers. If you set `IMAGE_TAG` to a new value and run `docker compose build`, Compose tags the image with the new interpolated value. Evaluate **changing the image name** and **changing the image content** separately.

## 4. From a Local Image to a Pushable Name

For others to pull it, the image name must point to a registry and repository where you have write permission. For example, on Docker Hub:

```text
docker.io/<dockerhub-user>/compose-tag-lab-api:0.1.0
```

Replace `<dockerhub-user>` with a real namespace you manage. For other registries, use the corresponding hostname and namespace, such as `ghcr.io/<organization>/compose-tag-lab-api:0.1.0` or `registry.company.example/team/compose-tag-lab-api:0.1.0` per the registry's documentation.

There are two valid ways to set a publish name for an image:

**Option A — Tag from a local image:**

```bash
# Illustrative syntax only: replace YOUR_USER with your real namespace
docker image tag compose-tag-lab/api:dev docker.io/YOUR_USER/compose-tag-lab-api:0.1.0
docker image ls docker.io/YOUR_USER/compose-tag-lab-api
```

After this step, the local image has an additional reference `docker.io/YOUR_USER/compose-tag-lab-api:0.1.0`. Once authenticated to Docker Hub with push permissions, run `docker push docker.io/YOUR_USER/compose-tag-lab-api:0.1.0` to upload that reference. `docker image tag` **does not** upload anything over the network.

**Option B — Declare the publish name in Compose (recommended for pipelines):**

Keep the lab's `compose.yaml` and create an additional `compose.publish.yaml`:

```yaml
services:
  api:
    image: "${PUBLISH_IMAGE:?Set PUBLISH_IMAGE to a full registry/repository:tag}"
```

The publish file overrides only the `image` field; `build` and `build.args` from the base file remain effective. Use the **same `-f` order** for building and pushing:

```bash
# Bash / Zsh: replace YOUR_USER with your real Docker Hub namespace
export PUBLISH_IMAGE="docker.io/YOUR_USER/compose-tag-lab-api:0.1.0"

docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --quiet
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --images
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml build api
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

On Windows PowerShell, set the equivalent variable:

```powershell
$env:PUBLISH_IMAGE = "docker.io/YOUR_USER/compose-tag-lab-api:0.1.0"
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --images
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml build api
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

**Only run `push` after replacing the example namespace, verifying the registry, logging in, and confirming publish permissions.** If you do not have a registry yet, you can run through `config` and `build` to see how the image gets named, then skip the push step. `build` can reuse cache when build inputs have not changed; the publish name is still applied to the resulting image.

### Why Must You Use the Same Configuration for Build and Push?

`docker compose push` takes the image name from the service's **effective configuration**. If you built with `compose.yaml` (image `compose-tag-lab/api:dev`) but push with `compose.publish.yaml` pointing to `docker.io/YOUR_USER/...` when no corresponding publish tag exists on the daemon, the push command can fail because that local image is not found. Therefore:

- Build with the **exact same `-f` set and interpolated variables** that will be used for pushing; or
- Explicitly attach the publish tag with `docker image tag`, then run `docker push`.

In particular, avoid accidentally changing `-p`, `PUBLISH_IMAGE`, or the Docker context between steps; doing so can cause inspection and push commands to operate on a different image than expected. With a remote Docker daemon, the cache/images live on the daemon the CLI talks to, not necessarily on the terminal host.

## 5. Logging In to a Registry and Pushing Images

Registries typically require authentication and write permission on the repository. For Docker Hub, run `docker login` and follow the CLI login prompt. For a private registry, use `docker login registry.company.example` or the specific hostname. Successful login **does not imply permission to push to every repository**; access is typically restricted by namespace and token scope.

```bash
# Docker Hub: interactive login following Docker CLI instructions
docker login

# After building and applying the correct publish tag
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

`docker compose push api` pushes the `api` service's image according to its `image:` property in the effective configuration. If multiple services are built, each can have its own `image:`, e.g., `api` and `worker`, and you can push the specific services to publish. Services referencing third-party images or omitting `image:` should not be pushed the same way. Normal `docker compose up` **does not automatically push** local builds to a registry.

In CI, use a least-privilege token and log in via standard input instead of placing passwords directly on the command line:

```bash
# REGISTRY_USER and REGISTRY_TOKEN supplied by CI secret store
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.company.example \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Do not put tokens in `image:`, `build.args`, or `environment` of shared Compose files, do not print tokens to logs, and do not commit Docker authentication files to Git. The Docker CLI may store credentials via a credential helper or user config; protect the runner environment and run `docker logout` on ephemeral runners when policy requires.

After a push, the registry stores the image layers and manifest needed for other clients to pull. It **does not** receive data from named volumes, bind-mount directories, local `.env` files, or running container databases. Those components have separate lifecycles, backups, and distribution mechanisms.

## 6. Verifying the Image on the Registry and Running from Another Machine

After a successful push, do not rely solely on command output to conclude other teams can run the exact artifact. From **another Docker daemon/context** granted read access to the registry, try pulling the image by the exact publish reference:

```bash
# Replace YOUR_USER with a real namespace, and ensure pull access if repository is private
docker pull docker.io/YOUR_USER/compose-tag-lab-api:0.1.0
docker run --rm docker.io/YOUR_USER/compose-tag-lab-api:0.1.0
```

Expected container output:

```text
Image revision: demo-001
```

That is the output of the lab Dockerfile. If built with a different `BUILD_REVISION`, the output will vary accordingly. Testing on **another daemon or a clean environment** is more reliable than re-running an image sitting in the build machine's cache.

On a deployment host, you can use a Compose configuration containing only `image:`:

```yaml
services:
  api:
    image: "${PUBLISH_IMAGE:?Set PUBLISH_IMAGE before deployment}"
```

Assuming this is saved as `compose.deploy.yaml`, set `PUBLISH_IMAGE` to the same pushed name:

```bash
docker compose -p image-deploy-lab -f compose.deploy.yaml config --images
docker compose -p image-deploy-lab -f compose.deploy.yaml pull api
docker compose -p image-deploy-lab -f compose.deploy.yaml run --rm api
```

Because there is no `build:`, Compose does not need source code or a Dockerfile to run the published artifact. A real stack still needs networks, volumes, environment variables, runtime secrets, healthchecks, and companion services supplied by deployment config; **an image does not package the entire state of a Compose project**.

### Inspecting Digests After Publishing

On a host that pulled from the registry, you can inspect:

```bash
docker image inspect docker.io/YOUR_USER/compose-tag-lab-api:0.1.0 \
  --format '{{json .RepoDigests}}'
```

`RepoDigests` reports the digest references associated with the image in Docker Engine state. For a freshly built local image never pulled/pushed through a registry, this field may be empty; do not conclude the image is broken. If Docker Buildx is available, `docker buildx imagetools inspect docker.io/YOUR_USER/compose-tag-lab-api:0.1.0` lets you view the manifest directly from the registry, including platforms if it is multi-architecture.

When you need to deploy an exact artifact, save the **registry digest** after pushing and verify it at deployment time. Example pinned reference:

```yaml
services:
  api:
    image: "docker.io/acme-team/catalog-api@sha256:<actual-digest>"
```

This syntax is illustrative: replace `<actual-digest>` with a valid digest returned by the registry. Do not enter the literal placeholder string. Even if tag `1.4.2` is later reassigned to a new image, the old artifact's digest still allows referencing the exact verified content (provided the registry still retains the manifest and corresponding layers).

## 7. Naming and Tagging Conventions for Dev, CI, and Releases

A repository can hold many tags for the same artifact or across different artifacts. Naming should distinguish the **service**, **build source**, and **release**:

| Context | Example | Purpose |
| --- | --- | --- |
| Unpushed local | `compose-tag-lab/api:dev` | Easy to run and test on the build machine. |
| CI commit | `docker.io/acme-team/catalog-api:sha-a1b2c3d` | Links the image to a tested commit/build. |
| Release | `docker.io/acme-team/catalog-api:1.4.2` | Communicates the version clearly to deployers. |
| Development branch | `docker.io/acme-team/catalog-api:main` | Convenient for tracking the latest build of a branch; tag is mutable. |
| Pinned artifact | `docker.io/acme-team/catalog-api@sha256:<digest>` | Deploys the exact chosen manifest. |

**CI recommendation:** create a unique tag from the full commit SHA or a non-colliding build ID; build, test, and push **that exact artifact**. If you need human-friendly tags such as `1.4.2` or `stable`, ensure they point to the same tested artifact. Avoid having two concurrent jobs overwrite a shared `latest` tag and cause test environments to pull the wrong build.

Do not rely on `:latest` to mean "newest." When omitting a tag in standard Docker references, the client may default to `latest`, which provides no guarantee that the image is up to date or suitable for your target. `docker compose pull` requests pulling by reference; with mutable tags, the result can vary over time.

### Multi-Platform Requires Dedicated Verification

An image built on a `linux/amd64` machine does not automatically include a `linux/arm64` variant. If your team uses multiple architectures, verify `platforms` requirements, Buildx builders, and multi-architecture manifest push support in your CLI/daemon and registry. For example, the Compose Build Specification includes `build.platforms` when supported by your CLI version:

```yaml
services:
  api:
    image: "docker.io/acme-team/catalog-api:1.4.2"
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
```

This is a configuration template, **not a guarantee that every Docker Engine can build/push multi-architecture images out of the box**. Multi-platform builds require an appropriate builder and export/push setup; inspect the manifest on the registry and test pulling from the target architecture before announcing a shared release.

## 8. Common Errors When Building, Tagging, and Pushing

| Symptom | Common cause | How to check and resolve |
| --- | --- | --- |
| `docker compose push` reports service has no image to push | Service only declares `build:`, lacking a publishable `image:` | Add `image: registry/namespace/repository:tag`, check `docker compose config --images`, build, then push. |
| `image does not exist locally` on push | Built under a different name, different `-f` override, never built, or different context | Match `config --images` against `docker image ls`; build with the same config or retag properly. |
| `denied`, `unauthorized`, `insufficient_scope` | Not logged in, token lacks scope, namespace not owned by account | Check registry host, `docker login`, and repository push permissions; do not log credentials. |
| `repository does not exist` or `name unknown` | Wrong namespace/repository path or registry disables automatic repo creation | Check registry policy and exact repository name. |
| `x509`/TLS or registry connection error | Certificate, proxy, DNS, HTTPS, or network issue | Confirm endpoint and TLS configuration with administrators; do not disable TLS verification arbitrarily. |
| Push succeeded, yet another host runs an old version | Using mutable/cached tag, wrong registry, or forgot to pull again | Compare digests and referenced images; test `pull` on another daemon. |
| Service runs locally, fails to pull on arm64 | Registry only holds a single-platform manifest | Check manifest list, target architecture, and multi-platform build pipeline. |
| Only pushed image, database/secrets missing | Images do not contain volume state or runtime secrets | Distribute Compose config and runtime setup separately; prepare volumes/backups/secret stores. |
| Changed `image:tag` yet database volume still holds old data | Images and volumes have independent lifecycles | Evaluate data migrations; do not delete volumes to "sync" with an image. |

Additional note: if a service has both `image:` and `build:`, `up` may behave differently depending on `pull_policy`. When debugging publishing pipelines, separate the three steps—**build source → verify local image/tag → push to registry**—so registry errors are not confused with Dockerfile errors.

## 9. Concise Publish Workflow for a Multi-Service Pipeline

In CI, you usually publish team-built images (e.g., `api`, `worker`) while reusing third-party images like `postgres` and `redis` by chosen references. A practical workflow:

1. **Lock repositories and tags:** each self-built service gets its own `image:`; tags derive from verified commits or release IDs with no invalid characters.
2. **Lock build inputs:** Dockerfile, context, public build args, base image/tag/digest, and required Compose/Buildx/Engine versions. Never pass secrets via `build.args`.
3. **Inspect effective config:** run `docker compose ... config --quiet` and `config --images` to catch wrong namespaces, tags, or override files.
4. **Build images:** `docker compose ... build <service>` or your standardized builder pipeline. Record the image ID/tag and run required tests on the built image.
5. **Authenticate to registry:** use least-privilege credentials, preferably short-lived tokens from CI's secret store, never hard-coded into YAML.
6. **Push the exact artifacts:** run `docker compose ... push <service>` with the identical configuration/tag set; verify the artifact appears on the registry and capture the actual digest.
7. **Deploy with published images:** Compose files in runtime environments need only each service's `image:`; networks, dependencies, healthchecks, runtime secrets, and volumes are managed separately.
8. **Verify and support rollback:** verify pull by digest/tag, `docker compose ps`, logs, and healthchecks; retain the previous release's digest for image rollback while noting that database schema changes may require a separate data rollback plan.

Example build/publish commands assuming `PUBLISH_IMAGE` is properly set by the pipeline and registry login has completed:

```bash
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --quiet
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --images
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml build api
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

This example covers a single lab service; with multiple services, extend configuration and testing to every project-owned image. Do not push third-party images under your team's namespace without an explicit need and appropriate distribution rights.

## 10. Checklist and Self-Check Questions

- [ ] Can distinguish repository, registry host, tag, digest, and local image ID.
- [ ] Understands `build:` describes how to create an image, while `image:` names the resulting image.
- [ ] Knows why services intended for `docker compose push` should explicitly declare `image:`.
- [ ] Can inspect references via `docker compose config --images` and local tags via `docker image ls`.
- [ ] Knows `docker image tag` only adds a reference without rebuilding or pushing.
- [ ] Uses consistent Compose configuration and interpolated variables between build and push steps.
- [ ] Distinguishes `docker compose push` from `docker compose pull` and `docker compose up`.
- [ ] Knows how to authenticate safely to a registry using tokens/credential helpers without putting secrets in Dockerfile `ARG` or Compose.
- [ ] Understands tags can change and digests are better suited for pinning exact artifacts.
- [ ] Knows pushed images do not contain named volumes, bind mounts, runtime secrets, or database state.
- [ ] Verifies platforms and manifests when sharing images across machines with different architectures.

**Question 1:** A Compose service has `build: .` without `image:`. Can it run locally, and why might `docker compose push` skip the service? **It can build/run locally**, because local execution does not need an explicit publish repository/tag reference, whereas pushing requires one.

**Question 2:** You built `compose-tag-lab/api:dev`. After running `docker image tag ...:dev ...:0.1.0`, does the Dockerfile run again? **No.** Both tags can point to the same image ID; changing image contents requires rebuilding.

**Question 3:** Two machines pull `catalog-api:latest` at different times—are they guaranteed to receive the same image? **No**, because the tag can be updated. To ensure the exact release, compare or pin the manifest digest provided by the registry.

**Question 4:** A team pushed their PostgreSQL service image while test data sat in a named volume on a laptop. Will a CI machine pulling that image automatically get the database and volume data? **No.** Images and named volumes have separate lifecycles; data must be initialized/restored through its own process.

Explicitly naming images with `image:` in Compose links **build → test → push → pull → operate** into a verifiable chain. Repository/tag lets environments locate images consistently; digests verify exact artifacts; and runtime configuration, secrets, and persistent data must be managed independently of the released image.
