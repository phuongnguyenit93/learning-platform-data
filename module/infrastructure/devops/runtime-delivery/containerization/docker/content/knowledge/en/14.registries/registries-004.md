# Pushing and pulling images with docker push and docker pull

Once an application has been packaged using a Dockerfile and BuildKit, the image only exists in the **image store of the Docker Engine or builder** where you built it. For other machines, deployment servers, or CI/CD systems to use that exact image, you need to send the image to a **container registry** and pull it down in the target environment. The two fundamental commands in this workflow are **`docker push`** and **`docker pull`**.

This lesson belongs to the **Registry** chapter of the Docker module covering Docker Engine architecture, images and layers, Dockerfiles, BuildKit, Compose, deployment, and supply chain security. You will learn how to name images by registry/repository/tag, build and push images, pull images into another environment, distinguish tags from digests, verify deployed artifacts, handle authentication/TLS, and avoid actions that could lose data or release the wrong version.

## 1. Where does the registry fit in the Docker image lifecycle?

An **image** is an artifact consisting of configuration and filesystem layers used to create containers. A **registry** is a service that stores and distributes those image artifacts by repository name and tag/digest reference.

A common lifecycle:

~~~mermaid
flowchart LR
    SRC["Source code + Dockerfile"] --> BUILD["BuildKit / docker build"]
    BUILD --> LOCAL["Image in Engine/builder<br/>image store"]
    LOCAL --> TAG["docker tag<br/>attach target repository name"]
    TAG --> PUSH["docker push"]
    PUSH --> REG["Container registry<br/>manifest + config + layers"]
    REG --> PULL["docker pull"]
    PULL --> HOST["Image on target Engine"]
    HOST --> RUN["docker run / Compose<br/>create container"]
~~~

**`docker push` does not run containers**, nor does it deploy your application. It sends distributable image data to a registry. **`docker pull` does not run your application**; it fetches the image into the image store of the Engine currently connected to the Docker command. Only `docker run` or `docker compose up` creates containers from the image.

### 1.1. Distinguishing four concepts

| Concept | Example | Role |
|---|---|---|
| **Registry** | `docker.io`, `registry.example.com:5000` | Server/service that receives and distributes images |
| **Namespace / repository** | `team/order-api` | Path/group name for artifacts inside the registry |
| **Tag** | `1.4.0`, `staging`, `latest` | Convenient reference name that can be reassigned |
| **Digest** | `sha256:...` | Content-based reference to a manifest/index, used to identify an artifact immutably by digest |

A full image name generally looks like:

~~~text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
~~~

Or referenced by digest:

~~~text
REGISTRY_HOST/NAMESPACE/REPOSITORY@sha256:<manifest-or-index-digest>
~~~

`<...>` in the example is a placeholder, **not a real digest string**. With Docker Hub, a name without a registry host is usually interpreted as a repository on **Docker Hub**, e.g., `nginx:alpine` corresponds to the official namespace `docker.io/library/nginx:alpine`. For personal repositories, the form `username/image-name:tag` is commonly used.

**Remember:** the part before the first `/` is **not necessarily a registry host**. Docker applies a name-resolution rule: the first component containing a dot or colon, or equal to `localhost`, is normally treated as a registry hostname; otherwise, Docker uses the default registry.

### 1.2. Image ID, tag, and digest are not synonymous

- **Image ID**: identifies the image config by content in the local image store.
- **Tag**: a name whose target can change. `order-api:latest` today and next week can be two different images.
- **Repository digest (RepoDigest)**: a reference combining repository name and a registry-provided digest, typically formatted `repository@sha256:...`.
- **Manifest/index digest**: identifies a specific manifest or multi-platform image index; does not necessarily match the Image ID.

After building, the same image can be assigned multiple tags without **duplicating all image layers**. On push, the registry stores related blobs and manifests; on pull, the Engine selects the artifact corresponding to the reference and platform.

## 2. Understanding the `docker push` and `docker pull` flow

At a logical level, an image distributed through a registry consists of:

1. **Manifest or image index**: describes the image by platform and references config/layer blobs.
2. **Image config**: metadata such as command, entrypoint, environment, architecture, and layer info.
3. **Layer blobs**: filesystem diff contents; data on the registry may be compressed.
4. **Related artifacts** when published: e.g., provenance metadata, signatures, or SBOMs depending on release tools and workflows.

~~~mermaid
sequenceDiagram
    participant CLI as Docker CLI
    participant E as Docker Engine
    participant R as Registry
    CLI->>E: docker push registry/team/app:1.0
    E->>R: Check permissions and blobs/manifest
    E->>R: Upload missing blobs
    E->>R: Publish manifest, attach tag
    R-->>E: Return digest/status
    E-->>CLI: Display push result
    CLI->>E: docker pull registry/team/app:1.0
    E->>R: Fetch tag's manifest/index
    R-->>E: Manifest and digests
    E->>R: Download missing blobs
    R-->>E: Corresponding blobs
    E-->>CLI: Image ready on target Engine
~~~

This is a conceptual diagram; in practice, there are multiple network requests, digest checks, authentication negotiations, parallel downloads, and varying storage mechanisms depending on Engine/registry.

### 2.1. Does push upload everything on the development machine?

**No.** What `docker push` distributes is the image artifact corresponding to the selected repository/tag or target. It **does not automatically push**:

- Running or stopped containers.
- The **writable layer** created inside a container after `docker run`.
- Named volumes, bind mounts, databases, and application files stored in volumes.
- Runtime secrets, environment variables injected separately at run time, or config files outside the image.
- Any builder's build cache (unless using a dedicated cache export mechanism, separate from regular image pushes).

For example, if a container writes `/data/app.db` to a **named volume**, pushing the application image **does not include that database**. Moving data requires a separate backup/migration strategy.

### 2.2. Why can subsequent pushes be faster?

Image layers are identified by content/digest. If the registry already has a matching blob, pushing can **reuse the existing blob** rather than re-uploading all bytes. Likewise, when pulling multiple images sharing base layers, the Engine can avoid re-downloading existing content.

Thus, messages like `Layer already exists` are normal behavior. They **do not mean the push failed**. Success should be confirmed by command exit status, the returned tag/digest, and retrievability from the registry.

Bytes transferred over the network **do not necessarily equal** the `SIZE` column in `docker image ls`: layers on the registry may be compressed, the Engine may already have previously downloaded data, and storage backends have their own handling.

## 3. Core commands and order of execution

A basic release workflow:

~~~text
docker build  ->  docker tag  ->  docker login  ->  docker push
                                            |
                                     Remote registry
                                            |
                                     docker pull
                                            |
                                docker run / compose up
~~~

Syntax:

~~~bash
docker build -t local-app:1.0 .
docker tag local-app:1.0 REGISTRY/NAMESPACE/app:1.0
docker push REGISTRY/NAMESPACE/app:1.0

# On the target Engine or another Docker context:
docker pull REGISTRY/NAMESPACE/app:1.0
docker run --rm REGISTRY/NAMESPACE/app:1.0
~~~

This is an **illustrative pattern**: `REGISTRY` and `NAMESPACE` must be replaced with real addresses/names and you need push permissions. In the hands-on sections below, we will run real commands against a local registry or Docker Hub.

### 3.1. What does `docker tag` do?

~~~bash
docker tag local-app:1.0 registry.example.com/team/app:1.0
~~~

The command creates **another reference name** for the same local image. It does not connect to a registry and does not upload data. When you run `docker push registry.example.com/team/app:1.0`, the Engine locates the image by **the target name** and uploads its content to that registry.

Do not run `docker push local-app:1.0` hoping Docker will guess an internal registry repository. Without a registry host, default resolution points toward Docker Hub; without proper namespace/permissions, the push will fail or go to an unintended destination.

### 3.2. When is `docker login` used?

Private registries or repositories you need to **push** to generally require authentication. A public repository may allow unauthenticated pulls depending on registry policy and rate limits.

Docker Hub example logging in with a username:

~~~bash
docker login --username YOUR_DOCKERHUB_USER
~~~

The CLI may prompt for a password or **personal access token (PAT)** per service policy. Do not put passwords directly in the `--password` flag as they can leak in command history or process listings. When logging in without specifying a username, Docker Hub may use an interactive device/browser flow depending on the CLI version.

For a corporate registry:

~~~bash
docker login registry.example.com
~~~

**Provide the exact host (and port if needed)**, without adding a repository name to the login argument. The Docker CLI may store credentials in the OS credential helper; without a helper, credentials may sit unencrypted (Base64-encoded) in the Docker CLI config. Protect the machine, Docker config directory, and CI runner permissions.

For automation, if the environment provides a token via secret variables:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

This syntax is for Bash/WSL/macOS; `REGISTRY_TOKEN` must be supplied securely by the CI/secret manager. Do not enable shell tracing `set -x` while handling tokens, do not print tokens to logs, and only grant genuinely needed push/pull permissions.

### 3.3. `docker pull` and updating local images

~~~bash
docker pull nginx:alpine
docker image ls nginx
~~~

Pull tells the Engine to fetch the image for that tag from the registry for the matching platform. If content already exists, the Engine can reuse layers and only update necessary metadata/tags.

**Pulling does not change the image of an already created container.** Existing containers retain the image ID and config from when they were created; `docker restart` does not switch them to a newly pulled image. With Compose, the deployment process needs to pull the new image and then **recreate** containers when appropriate.

## 4. Lab A — Push/pull with a registry running on localhost

The first lab does not require creating an account on a public registry. You will run **a private registry in a container**, build a small Alpine image, tag it with the local registry name, push, pull, and run the downloaded image.

**Prerequisites:** Docker Engine running Linux containers, host TCP port 5000 unused, connectivity to pull base images the first time if not cached. Resource names starting with `registry-pushpull-lab` are reserved for this exercise; change names if your machine already has conflicting objects.

**Security boundary:** this registry is strictly for **loopback lab use** and uses unauthenticated HTTP. Never expose it to the LAN/Internet or use it in production. For real registries, use valid HTTPS, authentication, and authorization.

### 4.1. Start the local registry

~~~bash
docker run -d --rm \
  --name registry-pushpull-lab \
  -p 127.0.0.1:5000:5000 \
  registry:2
~~~

This creates a registry container and publishes its port **only on the host's loopback address**. `--rm` instructs Docker to remove the container automatically upon stopping, suitable for temporary lab data. Never store important artifacts in this lab registry.

Verify:

~~~bash
docker ps --filter name=registry-pushpull-lab
docker logs --tail 20 registry-pushpull-lab
~~~

A local registry does not necessarily have a web UI. If `curl` is available, the API endpoint can be checked simply with:

~~~bash
curl http://127.0.0.1:5000/v2/
~~~

For a registry without authentication, this endpoint typically returns a successful response (possibly `{}`). In PowerShell, use `curl.exe` if needed to avoid the alias.

If the Engine rejects HTTP connections to `localhost:5000`, inspect registry config and your Docker environment before continuing. Many Docker installations treat loopback addresses as a development exception; **do not configure broad HTTP insecure registry access for production hosts** just to make the lab work.

### 4.2. Create a Dockerfile and build the image

Create a new directory `registry-pushpull-demo` containing a `Dockerfile`:

~~~dockerfile
FROM alpine:3.21
LABEL org.opencontainers.image.title="registry-pushpull-demo"
LABEL org.opencontainers.image.description="Lab push and pull"
CMD ["sh", "-c", "echo registry-lab-version=1"]
~~~

Inside that directory, run:

~~~bash
docker build -t registry-pushpull-demo:1.0 .
docker image ls registry-pushpull-demo
docker image inspect registry-pushpull-demo:1.0 --format 'id={{.Id}}'
~~~

At this point the image sits in the local image store. It **does not yet have the full target registry name**, so we need to tag it before pushing.

### 4.3. Attach the registry name and push

~~~bash
docker tag registry-pushpull-demo:1.0 \
  localhost:5000/learning/registry-pushpull-demo:1.0

docker image ls registry-pushpull-demo
docker image ls localhost:5000/learning/registry-pushpull-demo
~~~

After tagging, you have **two local names** pointing to the same image ID—not two full filesystem copies.

Push to the local registry:

~~~bash
docker push localhost:5000/learning/registry-pushpull-demo:1.0
~~~

The output normally shows which layers were pushed, which already existed, and a **digest** of the pushed artifact. Record the push output, but do not confuse the reported digest with the Image ID. If the command fails, verify the registry container is still running and port 5000 is ready.

You can push the same tag **a second time** to observe existing layer data being reused:

~~~bash
docker push localhost:5000/learning/registry-pushpull-demo:1.0
~~~

The registry does not need to receive already stored blobs again, though metadata/manifests are still exchanged. Completion time depends on the environment; do not use lab speeds to predict production performance.

### 4.4. Pull the image and verify the result

First, pull on the same Engine:

~~~bash
docker pull localhost:5000/learning/registry-pushpull-demo:1.0
docker image inspect localhost:5000/learning/registry-pushpull-demo:1.0 \
  --format 'id={{.Id}} repodigests={{json .RepoDigests}}'
~~~

When the image already exists locally, pull may report content is up to date and **skip re-downloading layers**. To demonstrate a pull after removing the lab's local aliases, you can delete **only the two image names created by this lab** before pulling. Only do this if no other containers or projects use them:

~~~bash
docker image rm \
  registry-pushpull-demo:1.0 \
  localhost:5000/learning/registry-pushpull-demo:1.0

docker pull localhost:5000/learning/registry-pushpull-demo:1.0
~~~

Even after removing tags, **build cache or the image store may still retain certain blobs**; hence the subsequent pull might not re-download every byte. To verify in a completely independent environment, use a second Docker Engine/context or clean machine rather than running destructive prune commands on a shared host.

Finally, run the pulled image:

~~~bash
docker run --rm localhost:5000/learning/registry-pushpull-demo:1.0
~~~

Expected output:

~~~text
registry-lab-version=1
~~~

This confirms Docker Engine can create a container from the registry-named artifact. This is a smoke test, not complete proof of security or build reproducibility.

### 4.5. Clean up scoped resources

Once you are sure the demo data is no longer needed:

~~~bash
docker image rm localhost:5000/learning/registry-pushpull-demo:1.0
docker stop registry-pushpull-lab
~~~

Because the registry container runs with `--rm`, it is removed after stopping; temporary storage / anonymous volumes tied to the lab container lifecycle may also be cleaned up. **Do not use this registry to store important images.** If you need a persistent registry, use a dedicated storage backend/volume with backups and proper security policies.

Do not run `docker system prune -a --volumes` just to clean up the lab: its scope is broad and can affect other projects.

## 5. Lab B — Pushing an image to Docker Hub

The local registry lab illustrates the mechanics. To distribute to teammates on other machines, you can use Docker Hub or an organization-managed registry.

**Prerequisites:** a Docker Hub account you are authorized to use, an appropriate namespace, a repository `registry-pushpull-demo` in that namespace if the service requires pre-creation, and **push** permission. Choose **public/private** visibility deliberately; never assume artifacts may be public by default.

### 5.1. Log in and build

In a Bash/WSL/macOS shell, set the username variable:

~~~bash
export DOCKERHUB_USER=YOUR_DOCKERHUB_USER
docker login --username "$DOCKERHUB_USER"
docker build -t registry-pushpull-demo:1.0 .
~~~

Replace `YOUR_DOCKERHUB_USER` with a real account you own. After `docker login`, the CLI prompts for appropriate authentication; never write passwords/PATs in a Dockerfile or `docker build` command. In PowerShell, you can enter the username directly in the `docker login`, `docker tag`, and `docker push` commands.

### 5.2. Tag and push

~~~bash
docker tag registry-pushpull-demo:1.0 \
  "$DOCKERHUB_USER/registry-pushpull-demo:1.0"

docker push "$DOCKERHUB_USER/registry-pushpull-demo:1.0"
~~~

Because the name does not specify a registry host, Docker assumes a Docker Hub repository. If the push fails with `denied` or `unauthorized`, check **namespace/repository permissions**, login status, and token policies before retrying.

You do not need to run `docker logout` after every push on a development machine if you have ongoing work; however, on single-use CI runners or shared machines, follow your organization's credential/session cleanup and revocation policies.

### 5.3. Pull from another machine

On another Docker Engine or machine with access to the repository:

~~~bash
docker pull YOUR_DOCKERHUB_USER/registry-pushpull-demo:1.0
docker run --rm YOUR_DOCKERHUB_USER/registry-pushpull-demo:1.0
~~~

For private images, the target machine must authenticate with an account/token that has **pull permission**. Push permission is not required merely to download an image.

A complete release process should **record the digest** of the pushed image, use clear versioned artifact names, and deploy from verified artifacts rather than relying solely on mutable tags.

## 6. Tags are mutable; digests pin artifacts

A tag like `api:1.4` or `api:latest` is just a name-based reference. Anyone with push permissions can push a new artifact to the same tag. Thus:

~~~bash
docker pull example/team/api:latest
~~~

retrieves **whatever content the registry currently associates with that tag at pull time**, without guaranteeing it is the exact image you tested yesterday.

### 6.1. Referencing by digest

You can use a reference such as:

~~~text
registry.example.com/team/api@sha256:<ACTUAL_DIGEST>
~~~

Example once you have a real, verified digest:

~~~bash
docker pull registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

The command above is **only a syntax pattern**: replace the part after `sha256:` with a real hex digest from the registry/pipeline. Digest references tell the registry to supply the matching object; having a hash does not mean the artifact is trustworthy in provenance.

Comparison:

| Criterion | Tag | Digest |
|---|---|---|
| Example | `team/api:1.4.0` | `team/api@sha256:...` |
| Human-readable, easy to advertise version | Yes | Needs release metadata to interpret |
| Can be reassigned to another artifact | **Yes**, unless registry enforces tag protection | A digest computed from content does not change for the same object |
| Helps deploy the exact verified artifact | Only if tag protection is strict enough | Better when pinning the exact digest |
| Proves author or image security by itself | No | **No**; still needs trust/signatures/scanning/policy |

**A digest can belong to a multi-platform image index or a specific platform manifest.** When reporting or deploying, state clearly which object and architecture were pinned.

### 6.2. Where to view digests?

~~~bash
docker image ls --digests
docker image inspect YOUR_IMAGE:TAG --format '{{json .RepoDigests}}'
docker buildx imagetools inspect YOUR_REGISTRY/YOUR_REPOSITORY:TAG
~~~

Replace placeholders with real images. `RepoDigests` may be empty if an image was only built locally without a registry reference relationship; `imagetools inspect` requires registry connectivity and appropriate permissions.

`docker push` output usually prints the digest of the pushed object. After pushing, the pipeline can query registry metadata and record the digest in a release manifest or deployment system. Never fabricate fake digests from tag names.

### 6.3. Why is "pull then restart" not deploying a new version?

Suppose a service is running a container created from `team/api:1.0`. When the registry updates that tag to another image and you run `docker pull team/api:1.0`, the image store may update the local reference. **The running container still uses the image ID from when it was created.**

You must follow an orderly container replacement procedure with healthchecks, rollback capability, and persistent data stored in volumes/services. With Compose:

~~~bash
docker compose pull
docker compose up -d
docker compose ps
~~~

Compose compares image/config and recreates containers when needed; verify actual state with `docker compose ps`, image ID, and healthchecks. `docker compose restart` **does not recreate containers** to pick up a new image.

Avoid intentionally publishing different images under an ambiguous tag like `latest` and relying on restarts for "automatic updates."

## 7. Multi-platform images on push/pull

An image can provide multiple variants by **OS/architecture** such as `linux/amd64` and `linux/arm64`. Registries typically serve an **image index / manifest list**, from which Docker selects the manifest matching the platform upon pull.

~~~mermaid
flowchart TD
    REF["team/app:1.0"] --> INDEX["Image index / manifest list"]
    INDEX --> AMD["Manifest linux/amd64<br/>config + layer blobs"]
    INDEX --> ARM["Manifest linux/arm64<br/>config + layer blobs"]
    AMD --> A["Docker Engine on amd64 host"]
    ARM --> B["Docker Engine on arm64 host"]
~~~

The same tag can resolve to **different image IDs/layers on two architectures**, even though at release level they share one application version.

Inspect:

~~~bash
docker buildx imagetools inspect nginx:alpine
~~~

This reads metadata from the registry without running a container. If the registry/image requires login, authenticate first.

When you need to **build and push multi-architecture images**, use Buildx with a builder supporting those platforms:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t YOUR_DOCKERHUB_USER/your-app:1.0 \
  --push \
  .
~~~

This is a **template for a project already configured for multi-platform**, not a guarantee every Dockerfile works on both architectures. You need a suitable builder, emulator or native nodes, base images with matching variants, and compatible dependencies/native binaries.

Distinguish:

- `docker buildx build --push` can export/push artifacts directly from the Buildx builder to the registry; it does not have to pass through the Engine's local image store like standard `docker build`.
- `docker buildx build --load` is typically used to load a single-platform result into the local image store on supported drivers.
- `docker push` pushes images/references accessible to the Engine/local image store; **do not assume it creates a multi-platform image index merely because the Dockerfile can build for multiple platforms**.
- `docker pull --platform linux/arm64 ...` requests the arm64 variant if available on the registry; a successful pull **does not guarantee the current machine can execute arm64 binaries** without matching CPU/emulation.

## 8. Security when pushing and pulling images

### 8.1. Only push verified artifacts

Do not treat a registry as a neutral bucket for everything just built. An image can contain:

- Credentials baked in via `ARG`/`ENV` or `COPY .env`.
- Vulnerable or unknown-origin binaries/dependencies.
- Malware injected into base images, build scripts, or packages.
- Temporary/log files or personal data accidentally copied via build context.
- Improper runtime configuration fields, such as running as root or exposing unneeded services.

The release process should verify the Dockerfile, base image/dependencies, corresponding SBOM or scan reports, test results, and the principle of **never placing secrets inside images**. With BuildKit, use secret mounts for build-time secrets; for running containers, use proper runtime secrets. Pushing an image **does not transmit** temporary build secret mounts.

### 8.2. Registry communication and access control

For real registries:

1. Use **valid HTTPS/TLS** and verify certificates/trust stores.
2. Issue tokens with **least privilege**: release CI has push access to the exact repository; production nodes only need pull.
3. Choose public/private intentionally; forbid accidentally publishing internal images to public registries.
4. Manage credentials with helpers or secret stores; use short-lived/rotating tokens where possible.
5. Control who can modify tags or delete artifacts; use immutable tags/retention if supported.
6. Store digests and link images to commits/builds/tests, noting image platforms as well.
7. Verify signatures, provenance, and trusted-source policies where required by the organization; **`docker pull` by itself does not mean author signatures were verified**.

**The local registry in section 4 is a loopback learning exception**, not a public deployment template. Never disable TLS checks or add wildcard insecure registries just to work around a certificate error.

### 8.3. Push/pull in CI/CD

A simple pipeline can do:

~~~text
Source commit
    -> Test / dependency scan
    -> Build image
    -> Tag by version/commit
    -> Authenticate to registry via secret manager
    -> Push image
    -> Record digest + release metadata
    -> Deploy by digest or protected tag
    -> Healthcheck, observe, roll back on failure
~~~

When running multiple jobs concurrently:

- **Do not share the same mutable tag without locking/release rules**, as two jobs can overwrite the tag in an unexpected order.
- Restrict push permissions to release branches; never supply production registry tokens to untrusted pull request build scripts.
- Retain images needed for rollback via deliberate retention policies.
- Distinguish `docker push` success from actual rollout: having the image in the registry **does not mean** target services are already using the right digest.

## 9. Common errors with `docker push` and `docker pull`

| Symptom | Common cause | How to check/fix |
|---|---|---|
| `An image does not exist locally with the tag ...` on push | Image not tagged for target repository or wrong tag | `docker image ls`, `docker tag SOURCE DEST` then push `DEST` |
| `requested access to the resource is denied` | Missing push permission, wrong namespace, or repository does not exist per policy | Check username, project/repo, token scope, and registry permissions |
| `unauthorized: authentication required` | Not logged in, expired/wrong credentials, or registry requires auth for pull | `docker login REGISTRY`, verify exact host/port and scope |
| `repository does not exist` / `manifest unknown` | Wrong repository/tag/digest name, unpushed image, or deleted | Verify exact name and registry artifact list |
| `server gave HTTP response to HTTPS client` | Registry speaks HTTP while Docker attempts TLS | For local lab use loopback/proper config; production sets up proper HTTPS |
| `x509: certificate signed by unknown authority` | Registry CA/certificate not yet trusted | Install CA chain and configure trust properly per system, never disable TLS casually |
| `connection refused` / timeout | Registry not running, wrong host/port, DNS/proxy/firewall | Check `docker ps`, URL, connectivity from Engine host, proxy/firewall |
| `Layer already exists` mistaken for an error | Registry already holds the matching blob | Check exit status and push digest; this is usually a normal success message |
| Push slow or hangs on a layer | Network, proxy, registry storage, large blob sizes | Check bandwidth, registry quota/disk, server logs, and controlled retries |
| Pull rate limited | Registry enforces download limits by account/IP/policy | Authenticate properly, use managed internal mirror/cache, adjust pipeline |
| `no matching manifest for linux/...` | Repository/tag lacks an image for the requested platform | Check `imagetools inspect`, build/push the matching variant |
| Pull succeeds, running gives `exec format error` | Binary/image architecture mismatch or missing emulation | Check `--platform`, multi-platform builds, and native binaries |
| New tag pushed, yet another host runs the old version | Host hasn't pulled or old container hasn't been recreated | Compare digests, pull, and execute a verified rollout |
| `docker login` succeeds yet push is still denied | Token has read-only permission; pushing to unowned namespace | Verify repository scope and role; do not request admin rights by default |
| Right image pulled, app loses data on container replace | Data lived in old container's writable layer instead of a volume | Use named volumes/DBs and backup/migration procedures |

### 9.1. Sequential diagnostic workflow

For an image you are authorized to access:

~~~bash
docker context show
docker info --format '{{.Name}}'
docker image ls --digests
docker image inspect YOUR_LOCAL_IMAGE:TAG --format '{{.Id}}'
docker buildx imagetools inspect YOUR_REGISTRY/YOUR_REPOSITORY:TAG
~~~

Replace placeholders with real references. `docker context show` helps avoid confusing **local Docker Engine, Docker Desktop, a remote host, or a CI runner**. The same image name on two different Engines can point to different image IDs or not exist at all.

A sound investigation sequence:

1. **Right Engine and right registry host?** Check Docker context, namespace, and port.
2. **Does the local image exist with the tag to push?** `docker image ls` and `docker image inspect`.
3. **Logged in to the right registry?** Check read/push permissions, token scope, and expiration.
4. **What digest did the registry accept and return?** Inspect push output and manifest/index metadata if authorized.
5. **Did the target machine pull the right platform?** Use `imagetools inspect` and host architecture info.
6. **Have containers been created from the new artifact?** Compare image ID, digest reference, and rollout state.
7. **Where is runtime data stored?** Protect volumes/databases before replacing containers.

When hitting network/registry errors, **do not delete volumes or prune the whole system**. The problem scope mostly lies in image names, permissions, TLS, networking, registry storage, and artifact metadata.

## 10. Comprehensive exercise: releasing and deploying an image

**Scenario:** A DevOps team builds a `report-api` image using a multi-stage Dockerfile. CI needs to publish `1.2.0` to the company registry; staging pulls and runs before production. Meanwhile, another pipeline updates the `latest` tag, while the production service continues running containers created from the older image.

Design and verify the workflow:

| Step | Required evidence | What to explain |
|---|---|---|
| 1 | Dockerfile builds successfully and `docker image inspect` | What is Image ID? How does it differ from a tag? |
| 2 | `docker tag` with specific registry/namespace | Why is a target tag needed before pushing? |
| 3 | Push to lab registry `localhost:5000` | How does the registry receive blobs/manifest and return a digest? |
| 4 | Pull the same image name from the registry | Why can local layers be reused? |
| 5 | Run the pulled image and check logs | How do push/pull distribute artifacts without running containers? |
| 6 | Record digest and verify after pull | Why are mutable tags unsuitable for guaranteeing exact releases? |
| 7 | Log in to company registry with a scoped token | Distinguish CI push permissions from production pull permissions |
| 8 | Check image platforms via `imagetools inspect` | How can amd64/arm64 use different blobs/configs? |
| 9 | Plan rollout with Docker Compose | Why does `docker compose restart` not replace pull + recreate? |
| 10 | Verify volumes, logs, healthcheck, and rollback | What data does not travel with the image during push/pull? |

### 10.1. Self-assessment questions

- **Does `docker push` upload named volume data?** No. Push distributes image artifacts, not container runtime data.
- **Does `docker tag` automatically upload the image to a registry?** No. It creates an additional local reference; you must push to send data.
- **Why does pushing the same image a second time usually upload less?** The registry already holds the blobs by digest and can reuse them.
- **Does pulling a new image automatically update running containers?** No. Existing containers continue using the image/config from creation time.
- **Is the `latest` tag always the newest tested version?** No; a tag name does not guarantee quality or release ordering.
- **Does digest pinning prove an image was published by a trusted person?** No. Digest pins the referenced content, while trust requires source policies, signature/provenance verification, and other checks.
- **Why can Docker Hub require login to push while allowing public pulls?** Because repository read and write permissions can differ.
- **What to do when seeing `no matching manifest`?** Check the desired platform and which variants actually exist in the image index.
- **Why not expose an HTTP registry to the Internet?** Vulnerable to eavesdropping/tampering of credentials and artifacts without TLS guarantees; loopback labs are not production configurations.
- **When to use `docker buildx build --push`?** When you want Buildx to build and export images directly to a registry, especially multi-platform, with an appropriate builder and permissions.

## 11. Checklist before pushing an image to a production registry

Before releasing, review these check groups:

- **Identity:** right repository and namespace; version/commit tags follow rules; digest recorded.
- **Artifact:** image build/tests passed; runtime image does not accidentally contain compilers, source code/secrets/unneeded temp files; SBOM or scan reports comply with policy.
- **Security:** registry uses TLS, least-privilege push/pull permissions, tokens supplied via secret store/credential helper, rotation plan in place.
- **Architecture:** image supports exact CPU/OS; native dependencies verified; do not infer from a tag that every platform exists.
- **Deployment:** pull exact digest/reference; recreate containers when image/config changes; check health/logs/exit codes; rollback artifacts remain available.
- **Data:** do not treat push as a volume/database backup; verify migrations/backups before replacing containers.
- **Operations:** monitor quotas/rate limits, registry availability, retention policies, and registry garbage collection; do not delete manifests/blobs on which active releases depend.

The bottom line is that **`docker push` sends image artifacts to a registry, `docker pull` fetches artifacts to an Engine's image store, and deployment is a separate step**. When you combine proper repository naming, tags/digests, authentication, platform verification, and container replacement via Docker Compose, you distribute traceable images, reduce version mix-ups, and maintain better control over the software lifecycle in Docker infrastructure.
