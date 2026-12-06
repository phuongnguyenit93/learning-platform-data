# Distinguishing Registry Tag Updates from Containers Still Running Old Versions

A Docker Compose service may declare `image: nginx:stable-alpine`. Today, this tag points to one Nginx build; next week, the publisher may push a new image to **the same tag**. However, that **does not automatically update** the Nginx container running on your machine. Even after running `docker compose pull`, the existing container can still serve old code until it is **recreated from the new image**.

This lesson belongs to the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is accurately distinguishing **the tag on a registry**, **the image on the Docker host**, **the image ID used by a container**, and **the workflow for rolling a new image into a service**. This is the foundation for safely updating multi-container stacks, verifying healthchecks, preserving volume data, managing secrets, and achieving reproducible deployments.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why a **tag is a mutable reference** while a running container remains bound to the image used when it was created.
2. Distinguish **registry tag**, **digest**, **local image ID**, and **container ID**.
3. Know exactly what `docker compose pull` does and **does not do**; choose properly among `pull`, `up`, `restart`, `build`, and `--force-recreate`.
4. Use `docker inspect` and `docker image inspect` to detect whether a container uses a different image than the current local tag.
5. Practice a scenario where **the `rolling` tag has moved to v2 while the container still runs v1** without waiting for a registry to publish a new release.
6. Design an appropriate image update workflow for Compose applications with multiple services, networks, healthchecks, and persistent data.

**Prerequisites:** Docker Engine or Docker Desktop, Docker Compose plugin, daemon access, and permission to bind TCP port `8080` on the Docker host. Initial base image downloads require network access. Do not run exercises against a production project with real data.

## 2. Four Objects Easily Conflated

Consider a simple configuration:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

One `image:` line relates to multiple objects at different points in time.

| Object | Example | What it actually is | When can it change? |
| --- | --- | --- | --- |
| **Repository + tag on registry** | `nginx:stable-alpine` | Name used by the registry to look up a manifest/image | The publisher can reassign the tag to another build |
| **Digest from registry** | `nginx@sha256:<real-digest>` | Content-addressed reference to a published manifest/image | Digest for specific content is fixed; a new manifest has a different digest |
| **Local image on Docker host** | `nginx:stable-alpine` and image ID `sha256:...` | Image layers and metadata downloaded onto the host | `pull` can update the local tag to point to a new image |
| **Running container** | Container of service `web` | An instance **created from an image at container creation time** | `up` can recreate the container using a different image; `restart` does not change the image |

Additionally, a **container ID** identifies the container, not the image ID. One image can back multiple containers; multiple tags can point to one image; and one tag can be reassigned to different images over time.

### 2.1. A Tag Is a Mutable Pointer

Names like `nginx:stable-alpine` or `mycompany/api:1.0` are **repository:tag** references. Registries usually allow publishers to push a new image version and update an existing tag, subject to registry rules and tag immutability settings.

Therefore:

- **Having a specific tag does not mean the image is immutable.** Even `1.0` can be reassigned if the registry allows it.
- `latest` **has no magical auto-sync mechanism** for running containers. It is just a tag by convention.
- If a publisher uses **immutable tags**, reassigning a tag is blocked or controlled; this improves version traceability, yet does not change the fact that containers must be recreated to adopt a different image.

### 2.2. A Digest Is a Content-Addressed Reference

An image can be referenced by a verified digest, for example illustratively:

```yaml
services:
  web:
    image: nginx@sha256:<full-digest-provided-by-registry>
```

That line **illustrates syntax only**; replace the placeholder with a real digest before running. The benefit is that builds/deployments point to exact approved content instead of trusting a tag not to move. Moving to a new image becomes an **explicit digest change** in config plus container update.

One technical note: a registry can publish a **multi-architecture manifest list / image index** (e.g., amd64 and arm64) under one tag. The index digest, per-platform manifest digest, and **local image ID** are identifiers at different layers; **do not expect them to match as identical strings**. To determine which local image a container uses on the **same Docker host**, compare the container's image ID with the image ID currently referenced by the local tag.

## 3. Timeline: Registry Changes, Container Does Not

Suppose the registry initially assigns tag `myorg/web:rolling` to image **A**. The Docker host pulls image A and creates container **C1**.

Later, the publisher reassigns tag `rolling` to image **B**:

```mermaid
sequenceDiagram
    participant Pub as Publisher
    participant Reg as Registry: rolling
    participant Host as Docker host: rolling
    participant C as Running container
    Pub->>Reg: Tag rolling points to image A
    Host->>Reg: docker pull
    Reg-->>Host: Image A
    Host->>C: Create container C1 from A
    Pub->>Reg: Reassign rolling to image B
    Note over Host,C: Host still holds image A, C1 still runs A
    Host->>Reg: docker compose pull web
    Reg-->>Host: Download/update local tag to B
    Note over Host,C: Local tag points to B, yet C1 still runs A
    Host->>C: docker compose up -d web
    Note over C: Compose recreates container when image changes
    C-->>Host: New container runs B
```

Key takeaways at **three milestones**:

1. **Registry updates tag:** The Docker host does not automatically notice or download the new build just because a remote tag changed.
2. **Host pulls image:** The local tag can update to point to B; **process C1 still runs A**.
3. **Compose recreates container:** A new container is created from image B; only then does the running software use the updated version.

Pulling and recreating can be combined in an appropriate Compose workflow, yet **fundamentally** they remain two distinct steps. If the image on the registry did not change, `pull` simply confirms you already have the current build and produces no new image ID.

## 4. Which Commands Change the Image, and Which Change the Container?

| Command or action | Downloads/selects new image? | Automatically replaces running container? | Remember |
| --- | --- | --- | --- |
| Publisher updates tag on registry | Changes referenced content **on the registry** | **No** | Host and containers do not self-update |
| `docker pull nginx:stable-alpine` | May update the **local tag** | **No** | Pure Docker command to download an image |
| `docker compose pull web` | Pulls the image referenced by service `web` | **No** | Does not start or recreate the service |
| `docker compose up -d web` | Uses image/config per active pull/build policy | **Yes if needed**; Compose normally recreates when image/config changes | Way to apply a prepared image to a service |
| `docker compose up -d --pull always web` | Requests checking/pulling image from registry before running | **Yes if needed** | Useful when forcing Compose to check remote tags |
| `docker compose up -d --force-recreate web` | **Does not guarantee pulling a new image** | **Yes**, even if no change is detected | Forcing recreate does not mean updating the tag |
| `docker compose restart web` | **No** | **Does not create a new container** | Stops/starts the same container and image |
| `docker compose stop web` then `start web` | **No** | **No** | Keeps the old container |
| `docker compose build web` | Builds image from `build:` if configured | **No** | Building differs from pulling from a registry |
| `docker compose down` then `up -d` | Depends on policy / `up` flags | **Yes**, but tears down the whole project first | Usually **unnecessary** just to update one service |

**Note on `up`:** Compose pull behavior varies with configuration and CLI flags. Never assume `docker compose up -d web` **always checks the registry for the latest tag**. The explicit workflow to fetch a new version is `docker compose pull web` followed by `docker compose up -d web`, or `docker compose up -d --pull always web` where supported by your Compose version and deployment policy.

### 4.1. Why Isn't `restart` Enough?

A container stores a reference to the image used when it was **created**. `restart` restarts the **process inside the same container** without creating a new container from the current local image.

Even if you run:

```bash
docker compose pull web
docker compose restart web
```

the second command can still leave you with the **old application**. To adopt a different image, recreate the container, typically via:

```bash
docker compose pull web
docker compose up -d web
```

Compose detects that the image changed and updates the container as needed. Use `--force-recreate` only when you genuinely want recreation even though Compose detects no change; never use it as a substitute for `pull`.

### 4.2. What About Services with Dependencies?

Suppose `api depends_on db`. When updating only `api`, you may want to avoid Compose touching the database if it is already ready:

```bash
docker compose pull api
docker compose up -d --no-deps api
```

`--no-deps` skips automatically starting dependent services. It **does not remove API's need for the database**, does not verify DB health, and does not alter DB volumes. Confirm the DB is running before choosing this scoped update.

Conversely, to sync the whole stack to a tested configuration, pull and update all relevant services. In production, multi-container updates require attention to downtime, data migrations, readiness order, and rollback mechanisms.

## 5. Inspecting a Container's Actual Image with Docker CLI

Two fields in `docker inspect` are commonly confused:

- `.Config.Image`: **the image reference string given when the container was created**, e.g., `nginx:stable-alpine`. If the local tag later points elsewhere, this string **can remain identical**.
- `.Image`: **the actual image ID** used when creating the container, usually `sha256:...`.

To compare with the local tag:

```bash
docker image inspect nginx:stable-alpine --format '{{.Id}}'
```

This shows the image ID that the **current local tag** `nginx:stable-alpine` points to. After Compose creates the container, grab its container ID:

```bash
docker compose ps -q web
```

Copy the printed container ID and substitute it for `<WEB_CONTAINER_ID>` below (**placeholder notation**, do not type `< >`):

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
docker inspect <WEB_CONTAINER_ID> --format '{{.Config.Image}}'
```

If `.Image` **differs** from the local tag's image ID, the container is still running a different image than the local tag currently points to. This typically happens after pulling or retagging locally **before recreating**.

If both image IDs **match**, the container uses the current local tag's image ID. However, that **does not prove the local tag is the newest version on the registry**: to know whether the registry changed, you must check/pull from the registry or query digests via a trusted workflow.

Never compare **container ID** against image ID, and never treat a **tag name** as an immutable content identifier.

### 5.1. Additional Inspection Commands

```bash
docker compose ps
docker compose images
docker image inspect nginx:stable-alpine --format '{{json .RepoDigests}}'
```

`docker compose images` identifies images used by containers belonging to the project. `RepoDigests` reflects digest references the Docker host knows from registry interactions; values may differ in format from local image IDs and may not always be populated in every situation. To diagnose **stale container vs. new local tag**, comparing container `.Image` with `docker image inspect TAG .Id` is direct and far less confusing.

You can see which **other containers share an image** via `docker ps -a --filter ancestor=...`, and be careful before cleaning old images: another container may still use an image, or you may need it for rollback.

## 6. Practice A: Pulling a Real Image from a Registry and Observing

This exercise illustrates the separation between `pull` and `up` using a public image. **There is no guarantee the registry publishes a new build while you study**, so seeing "nothing to recreate" when digest/tag have not changed is normal.

Create a separate directory, e.g., `registry-lab`, with `compose.yaml`:

```yaml
name: registry-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Run in that directory:

```bash
docker compose config --quiet
docker compose pull web
docker compose up -d web
docker compose ps
```

Open `http://localhost:8080` on the machine running Docker. Get the container ID:

```bash
docker compose ps -q web
```

Substitute the real ID into the placeholders:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
docker image inspect nginx:stable-alpine --format '{{.Id}}'
```

The two values should match right after creating the service from the newly pulled local tag.

Next, run:

```bash
docker compose pull web
```

If the registry returns the same content, the local image ID stays unchanged and the container needs no update. If **the registry actually published a new image**, the local tag's image ID changes, yet the running container keeps using the old ID until you run:

```bash
docker compose up -d web
```

After `up`, fetch the **new** container ID via `docker compose ps -q web`, re-check the image ID, and verify HTTP/healthcheck. Whenever the image or config changes, Compose recreates the container to apply it.

**Never use `docker compose down -v` to try updating an image.** This Nginx example has no named volume, yet in real stacks `-v` can delete persistent database data.

Clean up when finished:

```bash
docker compose down
```

## 7. Practice B: Simulating a Tag Moving to v2 While Container Still Runs v1

To **reliably** observe "tag moved while container stays old" without waiting for an upstream registry update, we simulate reassigning a tag **on the Docker host**. This exercise demonstrates the exact same reference principle; it is **not pushing to or pulling from a real registry**.

Create a new practice directory, e.g., `moving-tag-lab`:

```text
moving-tag-lab/
├── Dockerfile
└── compose.yaml
```

**`Dockerfile`:**

```dockerfile
FROM nginx:stable-alpine

ARG APP_VERSION=v1

RUN printf 'version=%s\n' "$APP_VERSION" > /usr/share/nginx/html/index.html
```

This Dockerfile creates minimal HTML content based on `APP_VERSION`. Building with different values yields images with different page content.

**`compose.yaml`:**

```yaml
name: moving-tag-lab

services:
  web:
    image: moving-tag-demo:rolling
    pull_policy: never
    ports:
      - "127.0.0.1:8080:80"
```

**Why `pull_policy: never`?** This lab uses a **local** tag not published to any registry. We tell Compose to use the image already on the host instead of trying to fetch `moving-tag-demo:rolling` from a registry. In a real **registry update workflow**, do not use `never` if you want Compose to fetch new images; change the policy or run `pull` explicitly.

### 7.1. Create Image v1 and Start

From `moving-tag-lab`, run:

```bash
docker build --build-arg APP_VERSION=v1 -t moving-tag-demo:v1 .
docker image tag moving-tag-demo:v1 moving-tag-demo:rolling

docker compose config --quiet
docker compose up -d
docker compose ps
curl http://localhost:8080
```

On older PowerShell, use `curl.exe http://localhost:8080` instead of `curl`. Expected response:

```text
version=v1
```

Inspect and record the local tag's image ID:

```bash
docker image inspect moving-tag-demo:rolling --format '{{.Id}}'
docker compose ps -q web
```

Substitute the real container ID:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
```

**Initially:** both image IDs should match, because the container was just created from `rolling` pointing to v1.

### 7.2. Build Image v2 and Move the `rolling` Tag

Leaving the v1 container **running**, run:

```bash
docker build --build-arg APP_VERSION=v2 -t moving-tag-demo:v2 .
docker image tag moving-tag-demo:v2 moving-tag-demo:rolling
```

Now `moving-tag-demo:rolling` on the host points to image v2. **Do not re-run `up` or edit Compose yet.**

Inspect:

```bash
docker image inspect moving-tag-demo:rolling --format '{{.Id}}'
docker compose ps -q web
```

Substitute the existing container ID again:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
docker inspect <WEB_CONTAINER_ID> --format '{{.Config.Image}}'
```

Expected results:

- Local `moving-tag-demo:rolling` has **image ID v2**.
- The running container still has **image ID v1**.
- `.Config.Image` may still read **`moving-tag-demo:rolling`**, even though the container's actual image is v1.
- Requesting `http://localhost:8080` still returns `version=v1`.

This is the exact state to remember. **Reassigning a tag name never mutates an already-created container's image.**

To prove it further, try:

```bash
docker compose restart web
curl http://localhost:8080
```

The output is still `version=v1`: restarting does not create a new container. Running `restart` is optional for completing the lab; it serves as an extra verification.

### 7.3. Recreate the Container to Apply Image v2

Run:

```bash
docker compose up -d web
docker compose ps
curl http://localhost:8080
```

Expected output:

```text
version=v2
```

Retrieve the **new container ID** with `docker compose ps -q web` and compare:

```bash
docker image inspect moving-tag-demo:rolling --format '{{.Id}}'
docker inspect <NEW_WEB_CONTAINER_ID> --format '{{.Image}}'
```

Now the new container's image ID matches the `rolling` tag's current image ID. Compose saw the referenced image changed and recreated the container as required.

If you still do not see the new version, check `up` output and `docker compose ps`, compare image IDs, and when demonstrating a forced operation you can run:

```bash
docker compose up -d --force-recreate web
```

`--force-recreate` forces container recreation **from the current local image**. It neither pulls from a registry nor edits the Dockerfile.

### 7.4. Rolling Back to v1 by the Same Principle

Since we still have tag `moving-tag-demo:v1` on the Docker host, we can point `rolling` back to v1:

```bash
docker image tag moving-tag-demo:v1 moving-tag-demo:rolling
docker compose up -d web
curl http://localhost:8080
```

The response reverts to `version=v1`. This is **image-level rollback in a lab environment**. In systems with databases, rolling back code **does not automatically roll back schemas or data**. Migrations, backups, and data compatibility must be planned separately.

Clean up practice resources:

```bash
docker compose down
```

You can keep the built images for comparison or intentionally remove them with Docker tools once certain no other containers use them; image cleanup commands are not required to understand this lesson.

### 7.5. Generalizing from Simulation to a Real Registry

| In the simulation | Real registry scenario |
| --- | --- |
| `docker image tag ...:v2 ...:rolling` | Publisher reassigns tag `rolling` on the registry to image v2 |
| Local tag `rolling` switches to v2 | `docker compose pull web` updates the local tag from the registry |
| Container still runs v1 | Running container stays unchanged after pulling |
| `docker compose up -d web` | Recreates the service using the new image when image change is detected |
| Switch local tag back to v1, then `up` | Roll back using verified previous image/digest, then redeploy |

Key difference: with a real registry, the host must **have access and execute `pull`** to learn what the remote tag currently points to. The simulation modifies the local tag directly, bypassing networking, authentication, and manifest downloads.

## 8. `pull_policy` and Image Update Policies

Compose supports the `pull_policy` attribute on services. Supported policies depend on Compose version; common ones include:

| Declaration | General meaning | Suitable use case |
| --- | --- | --- |
| `pull_policy: always` | Requests checking/pulling the image whenever Compose applies the pull policy | Environments checking registry changes frequently |
| `pull_policy: missing` | Uses local image if available, pulls when absent (with special rules for `latest`) | Dev environments prioritizing local images |
| `pull_policy: never` | Never pulls, requires local image | Retag simulation labs or offline hosts with pre-staged images |
| `pull_policy: daily` / `weekly` | Checks periodically if supported by your Compose version | Balancing update cadence with registry requests |
| `pull_policy: build` | Builds the image from `build:` | Services built from source rather than pulled pre-built |

Example registry-backed service:

```yaml
services:
  web:
    image: nginx:stable-alpine
    pull_policy: always
```

However, **a successful pull does not mean containers update themselves indefinitely**. Pull policies apply only when Compose runs corresponding commands; Docker Compose is not a background controller watching registries. Periodic updates require an explicit deployment workflow or automation with verification and rollback.

CLI flags can override pull behavior for a single run, for example:

```bash
docker compose up -d --pull always web
```

Using `always` helps when tags are mutable and you actively want newer builds; however, when **exact reproducibility** is required, immutable digests and controlled version promotion are easier to govern.

**Distinguish** `build:` from `image:`: when a service has both, using cached images, pulling, or building depends on pull/build policies and the invoked command. To build new code from a Dockerfile, explicitly run `docker compose build` or `docker compose up --build`; never treat `pull` as a build step.

## 9. Safe Update Workflow in a Multi-Service Stack

Suppose a stack has `api`, `db`, and `redis`. API uses a registry image; PostgreSQL uses a named volume; a healthcheck reports whether API responds. Only API needs updating—there is no need to update the database simultaneously.

### Step 1: Select Version and Verify Source

- Identify the tag/digest approved for deployment by the CI pipeline or release process.
- Check image provenance, signatures/attestations, or artifact verification policies used by your organization.
- Avoid relying on a mutable tag lacking build history or a known path back to the previous build.
- For private images, ensure the Docker host/CI runner is logged in with proper authentication. Never copy tokens or passwords into `compose.yaml` or logs.

### Step 2: Inspect Before Changing

```bash
docker compose config
docker compose ps
docker compose logs --tail=50 api
docker compose ps -q api
```

Record the container's current image ID along with the deployed tag/digest. This serves as evidence for verifying the update and investigating if rollback is needed.

### Step 3: Pull Only the Target Service

```bash
docker compose pull api
```

This pulls the image referenced by `api` from the registry. **Pulling alone** does not alter running containers. If the service uses a build context without a corresponding registry image, run the build workflow rather than assuming pull produces a new build.

### Step 4: Apply Without Unnecessarily Touching Healthy Dependencies

When database/cache are already healthy and compatible with the new API:

```bash
docker compose up -d --no-deps api
```

Compose updates the API container if its image/config changed. If you want Compose to bring up dependencies along the dependency graph, omit `--no-deps` and ensure `depends_on`/healthchecks are accurately configured.

**Note:** `--no-deps` does not guarantee API can connect to the DB; it merely skips starting dependencies during this invocation.

### Step 5: Verify After Running

```bash
docker compose ps
docker compose logs --tail=100 api
docker compose ps -q api
```

Grab the new container ID, inspect `.Image`, and verify it matches the chosen local tag's image ID or digest; test HTTP endpoints, healthcheck, database connectivity, and smoke/integration tests. **A passing healthcheck** only means the declared probe passed, not that every business flow works.

### Step 6: Prepare Controlled Rollback

To return to a known-good build:

1. Update the `image:` reference in Compose back to the **previous version's digest or immutable tag** (for mutable tags, you must know the exact underlying content).
2. Pull the older image if not already present on the host.
3. Run `docker compose up -d --no-deps api` or your standard rollout step.
4. Check healthchecks, logs, data, and migrations.

Do not rely solely on `docker compose restart api` for rollback, as it does not change the container's image ID. For deployments needing near-zero downtime or multiple replicas, standalone Compose does not replace an orchestration platform with rolling update strategies and traffic-level readiness gates.

### When Is Volume Data Affected?

Compose normally preserves mounted volumes when recreating containers due to image/config updates. For instance, if `db` uses named volume `pgdata`, recreating the API container does not delete data in `pgdata`. However:

- Upgrading a database image to a new major version may require a **planned data upgrade**.
- API startup/migration scripts can **modify schemas or data** even though the volume is not deleted.
- `docker compose down -v` can delete named volumes managed by Compose; never use it as a routine image-update step.
- For risky upgrades, maintain backups and data recovery plans independent of image rollback.

## 10. Common Errors and Verification Methods

| Symptom / misconception | Possible cause | How to resolve |
| --- | --- | --- |
| "Registry has a new tag, yet app is still old" | Host has not pulled, or pulled without recreating the container | Verify tag/digest, run `docker compose pull` then `up -d` |
| `docker compose pull web` succeeded, yet HTTP shows old version | Pull does not replace containers | Compare `docker image inspect TAG .Id` with `docker inspect CONTAINER .Image`, run `up` |
| `docker compose restart web` did not change version | Restart keeps the same container and image | Use `up -d` to apply a different image |
| `--force-recreate` still runs the old version | Local tag still points to old image or wasn't pulled | Check local image ID, pull policy, and registry |
| `docker compose up -d web` did not fetch newly pushed build | Pull policy used local image or did not force registry check | Run `pull` first, or `up --pull always` |
| Image name still reads `:rolling` after update | `.Config.Image` stores the original reference string | Compare **image IDs**, not just tag names |
| Registry digest differs from local image ID | Manifest/index and image ID are identifiers at different layers | Use digests to verify registry content; compare local image IDs when checking host containers |
| `pull` fails with `unauthorized` or `denied` | Missing registry permissions/login or wrong repository | Verify registry address, credential helper, access permissions, and token |
| `pull` fails with `manifest unknown` | Tag/digest does not exist or wrong name/architecture | Verify exact tag and platform support; avoid guessing `latest` |
| Image pulled fine, yet container crashes immediately | New image incompatible with config, command, runtime, schema, or CPU architecture | Read `logs`, check healthcheck, review release notes, try rollback |
| Identical tag runs different builds on two machines | Mutable tag pulled at different times | Pin by digest, compare platform-appropriate manifests/digests |
| API update broke database | Schema/migration change, not pull deleting volumes | Plan migrations/backups and backward-compatibility tests |
| Used `down -v` to "refresh the image" | Confused container/image lifecycle with named volumes | Never delete volumes; use scoped `pull` and `up` |

### Short Investigation Workflow

1. **Registry:** does the tag actually point to the new digest yet?
2. **Docker host:** was the local tag updated via pull?
3. **Container:** does `.Image` match the current local tag's image ID?
4. **Compose:** was the last command `restart` or `up`? Are there pull policies, `--no-deps`, or profiles to account for?
5. **Application:** is the new container healthy, with clean logs and working network/volume/secrets integration?

Separating these layers avoids fixing the wrong thing: pulling another image cannot fix missing secrets, a wrong DB hostname, or a broken migration; conversely, restarting an old container can never apply a new image.

## 11. Self-Check Questions

**Question 1.** A registry just moved tag `myorg/web:rolling` from image A to B. Do containers already running from A automatically switch to B?

**Answer:** No. Registry changes do not mutate existing containers. The host must obtain image B and the container must be recreated to use B.

**Question 2.** After `docker compose pull web`, why does the container still report the old image ID in `.Image`?

**Answer:** Pull updates only the image known to the Docker host. An already-created container keeps referencing the old content until Compose recreates it.

**Question 3.** Why is checking `.Config.Image = nginx:stable-alpine` insufficient to confirm a container was updated?

**Answer:** That field is the **reference string**. Both old and new containers can share the exact same tag string even when their image IDs differ. Compare `.Image` with the current local tag's image ID.

**Question 4.** Does `docker compose restart web` run a newly pulled image?

**Answer:** No. Restart restarts the **same container**. Use `docker compose up -d web` after pulling, or a deployment step that recreates the container.

**Question 5.** When does `docker compose up -d --force-recreate web` fail to resolve running an old version?

**Answer:** When the local tag still points to the old image. Force-recreate builds the container from the existing local image; it does not guarantee the registry was pulled.

**Question 6.** Is a `v1.2.3` tag always more immutable than `latest`?

**Answer:** Not necessarily. Both can be reassigned if the registry permits. To point to exact approved content, use a digest or enforced immutable tag policies.

**Question 7.** In the lab, local `moving-tag-demo:rolling` already points to v2, yet the browser still shows `version=v1`. Is this a browser cache or Docker build bug?

**Answer:** Neither is evident yet. The container still uses v1's image ID because it has not been recreated. Compare `docker inspect CONTAINER --format '{{.Image}}'` with `docker image inspect moving-tag-demo:rolling --format '{{.Id}}'`, then run `docker compose up -d web`.

**Question 8.** After updating an API, will PostgreSQL data in a named volume automatically roll back when reverting to the old API image?

**Answer:** No. Images and persistent data have independent lifecycles. Plan backups, compatible migrations, and data rollbacks separately when needed.

## 12. Key Takeaways

- **A tag on a registry is a reference, not a self-running upgrade.** Registries can change what a tag points to without Docker hosts auto-syncing.
- **Pull updates the local image, not already-created containers.** `docker compose pull` and `docker compose up` are two distinct steps.
- **Restart does not mean recreate.** Containers keep using the old image until recreated from a new image.
- **Compare actual image IDs**: check `docker inspect CONTAINER --format '{{.Image}}'` against `docker image inspect TAG --format '{{.Id}}'`, not just tag names or container IDs.
- **Digests preserve content-addressed references**; for mutable tags, maintain explicit pull policies and a verified rollback path.
- **Safe updates are a process:** select version → pull → recreate target service → verify healthcheck/application → roll back if needed.
- **Networks, volumes, environment variables, secrets, and dependencies have separate lifecycles**; updating an image does not guarantee compatibility across all other components.

### Official Documentation for Reference

- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Compose pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Docs — Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

Once you recognize that "tag updated" and "running container updated" are **two independent states**, you can deploy services with Compose proactively, verify exactly which version is serving traffic, and reduce the risk of data loss or unintended downtime.
