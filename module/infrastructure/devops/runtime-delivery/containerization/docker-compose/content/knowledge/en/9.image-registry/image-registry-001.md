# Choosing Images by Tag or Digest and Controlling Immutability

## Objectives and Real-World Problem

In the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you need to select images for services in a development or integration testing stack consisting of a web application, Redis, a database, networks, volumes, and healthchecks. A configuration may run fine today yet create containers with a different image version next month, even though the `compose.yaml` file has not changed at all.

For example:

~~~yaml
services:
  cache:
    image: redis:7-alpine
~~~

The string `redis:7-alpine` looks like a version, but this tag can be reassigned to a new image by the publisher. On another machine or after the next `pull`, the same configuration may run different code and libraries. For reproducible testing, this makes it difficult to determine the cause of behavioral changes.

After this lesson, you will be able to:

- Explain an image reference composed of **registry, repository, tag, and digest**.
- Distinguish between a **mutable tag** and a **content-addressed digest**, as well as the difference between **image digest**, **image ID**, and the application version.
- Choose an appropriate strategy for dev, CI, and environments requiring controlled deployment.
- Use `docker pull`, `docker image inspect`, `docker compose config`, `docker compose pull`, and `docker compose up` to verify the actual image.
- Pin a Docker Compose service by digest, record its provenance, update it intentionally, and check platform compatibility.
- Understand the limits of immutability: pinning a digest **does not guarantee** that the image is secure, that the registry will always retain the image, or that data in volumes is immutable.

**Key takeaway:** a tag helps **select a human-readable release line**, whereas a digest helps **specify a concrete image artifact**. Choosing a digest means you actively decide **when to change versions**, rather than letting a tag change on the registry make that decision implicitly.

## 1. How Is an Image Reference Structured?

Common formats:

~~~text
[registry[:port]/][namespace/]repository[:tag]
[registry[:port]/][namespace/]repository@sha256:<64-hex>
[registry[:port]/][namespace/]repository:tag@sha256:<64-hex>
~~~

Some examples:

| Image reference | Meaning |
| --- | --- |
| `nginx` | Repository `nginx` on the default registry; if no tag is specified, Docker typically defaults to `latest` |
| `nginx:alpine` | Repository `nginx`, tag `alpine` |
| `redis:7-alpine` | Repository `redis`, tag indicating release line 7 on Alpine |
| `docker.io/library/redis:7-alpine` | Same type of reference, but explicitly specifying the registry and namespace |
| `registry.example.com/team/api:1.4.2` | An organization's application image, using a human-readable tag |
| `registry.example.com/team/api@sha256:<digest>` | Selecting an image by the digest in that repository |
| `registry.example.com/team/api:1.4.2@sha256:<digest>` | Keeping the tag as human context, while the digest is the pinned content |

**Note:** `<digest>` in the examples is a placeholder to be replaced with the actual SHA-256 string provided by the registry; it is not a literal value you can run as-is.

- **Registry** stores and distributes images; for example, Docker Hub or an enterprise private registry.
- **Repository** is the image storage name within a registry; it may include a namespace/group.
- **Tag** is a human-memorable reference name managed by the publisher.
- **Digest** typically has the form `sha256:` followed by 64 hexadecimal characters, tied to the content of a manifest or image index in the registry.

When you write `nginx` without a tag, Docker defaults to `latest`; the word `latest` **does not guarantee** it is the newest by version number, the most stable, or the safest. It is merely a **tag name**, depending on how the publisher labels releases.

## 2. Why Are Tags Not Immutable?

A tag is a **reference that can be reassigned**. Today `api:1.4` may point to digest A; tomorrow the publisher fixes a bug and republishes the same tag pointing to digest B.

~~~mermaid
flowchart LR
    T["Tag api:1.4"] -->|"Day 1"| A["Manifest digest A"]
    T -->|"Day 15: tag updated"| B["Manifest digest B"]
    PA["compose.yaml<br/>image: api:1.4"] --> T
    PB["compose.yaml<br/>image: api@sha256:A"] --> A
~~~

Therefore, **putting a version number in a tag does not automatically make the tag immutable**. Providers may use different tagging strategies:

| Tag style | Advantage | What to check |
| --- | --- | --- |
| `latest` | Short, convenient for quick experiments | Does not clearly describe a version; can change unexpectedly |
| `7` | Selects a major line | May automatically shift to a new minor/patch within that line |
| `7-alpine` | Selects a major line and OS family | Base image, patches, and packages can still change |
| `7.4` | Narrows down to a minor line | Can still be reassigned to a new patch/build |
| `7.4.2` | More specific description | No universal rule forces this tag to be immutable |
| `build-4821` or commit SHA | Useful for pipeline traceability | Only immutable if the push workflow/registry genuinely forbids overwriting |
| `@sha256:...` | Pins manifest/index by content | Requires managing updates, platforms, and availability from the registry |

Some registries have **immutable tag policies** to prevent pushing over an existing tag. This is a **registry-side control mechanism**, not an inherent property of the `:tag` syntax. Such policies typically require administrator configuration and separate checks for deletion/tag retention permissions.

### The Same Tag Can Run Different Images in Two Environments

Suppose a Dev machine pulled `redis:7-alpine` last week, while a CI machine pulls today after the tag was updated. If the two use different image caches or different pull policies, the actual running versions may not match.

Conversely, merely editing `compose.yaml` without pulling the new image or recreating the container means the running container may still use the old image. To know **what is actually running**, you must inspect the actual image and container; the tag name in YAML is only the **desired input**.

## 3. Digest: Content-Addressed Reference to a Manifest or Image Index

A digest is a cryptographic fingerprint of an object in a registry: the same object content yields the same hash value. Docker allows referencing an image by digest:

~~~yaml
services:
  cache:
    # Syntax illustration: replace with an actual digest from the registry before running.
    image: redis@sha256:<actual-digest>
~~~

If the registry reassigns the `7-alpine` tag to a new Redis release, the **old digest reference does not change automatically**. Docker will request the exact artifact corresponding to the recorded digest, or fail with an error if it cannot be retrieved.

**Do not confuse these three pieces of information:**

| Information | What does it identify? | Where is it commonly seen? |
| --- | --- | --- |
| `redis:7-alpine` | A reference tag in the registry; can be updated | Compose YAML, `docker images` |
| `redis@sha256:...` | A manifest or image index in the registry by content | `docker pull` output, `RepoDigests` |
| `sha256:...` of an **image ID** | A specific image configuration in the local image store | `docker image inspect --format '{{.Id}}'` |

**An image reference digest and an image ID are not necessarily the same.** A manifest contains metadata/layers and points to an image config; the image ID is typically the digest of the image configuration. When pinning in Compose, use the **repository digest** obtained from pull/registry output, rather than taking `docker images -q` and treating it as a digest usable after `@`.

### A Digest Fixes Content, but Does Not Guarantee Everything

Pinning a digest **helps**:

- Re-run the exact referenced image artifact, rather than a new image retagged with the same tag.
- Trace builds/deployments with a concrete value in code reviews, logs, manifests, or release records.
- Reduce drift caused by unintended tag changes between Dev machines, CI, and test environments.

Pinning a digest **does not automatically guarantee**:

- That the image is free of vulnerabilities, malware, or weak configurations; you still need to trust the source, scan for vulnerabilities, and verify signatures/provenance where appropriate.
- That the registry will retain the artifact forever; access permissions, retention, repository deletion, or network errors can still cause pulls to fail.
- That the application behaves identically if environment variables, volumes, data, secrets, CPU architecture, Docker Engine, or dependent services differ.
- That the image automatically receives new security patches; to apply patches, you must **select a new digest**, test, and redeploy.

Immutability here applies to the **identified image object**; it does not make containers or runtime data immutable.

## 4. Multi-Platform: One Digest Can Select Different Images by Architecture

Many public images support `linux/amd64`, `linux/arm64`, and other platforms. A registry can store an **image index/manifest list** pointing to multiple manifests corresponding to each platform.

~~~mermaid
flowchart TB
    T["Tag redis:7-alpine"] --> IDX["Image index digest<br/>sha256:INDEX"]
    IDX --> A["linux/amd64 manifest<br/>sha256:AMD"]
    IDX --> B["linux/arm64 manifest<br/>sha256:ARM"]
    A --> LA["Layers + config amd64"]
    B --> LB["Layers + config arm64"]
~~~

If you pin the **index digest**, you have fixed the **set of platform variants** referenced by that index. When an AMD64 host and an ARM64 host pull the same index digest, Docker still selects **two different child manifests and sets of layers** suited to each architecture.

If testing requires the exact same binary/platform, record or pin `platform` where appropriate:

~~~yaml
services:
  worker:
    image: registry.example.com/team/worker@sha256:<actual-index-digest>
    platform: linux/amd64
~~~

The syntax above is illustrative only; you must replace the digest with a real value. Do not blindly force `linux/amd64` on an ARM host: it may require emulation, consume extra resources, or fail to run. Choose the platform based on the application, image, and runtime environment requirements.

You can use Buildx if installed to inspect a manifest/index on a registry:

~~~bash
docker buildx imagetools inspect redis:7-alpine
~~~

This command is useful for viewing the index-level digest, child manifests, and the `Platform` published by the registry. If only basic Docker CLI is available, you can inspect `RepoDigests` after `docker pull`, though you should not infer from it that all architectures share the same binary.

## 5. Choosing Tag or Digest by Use Case

| Need | Initial recommendation | Reason |
| --- | --- | --- |
| Quickly trying an image in a temporary environment | Semantic tag, e.g., `redis:7-alpine` | Easy to read and picks up new patch versions when intentionally updated |
| Dev team sharing a stack needing stability for days/weeks | Narrow enough tag, with the active digest recorded | Balances convenience and traceability |
| CI regression testing needing the same image across runs | **Approved digest**, or a release tag with immutability guarantees + digest evidence | Reduces drift from registry tag updates |
| Release/staging/production requiring auditability | Digest of an image that has been built, scanned, and approved | Deploys the exact artifact that passed testing |
| Need to receive security patches periodically | Scheduled update workflow, PR to update digest, testing, and approval | Avoids freezing outdated images |
| Internal registry with immutable tags | Tag by build ID/commit, while still recording digest | Immutable tags support the workflow; the digest is proof of content |

**There is no single optimal choice for every situation.** For execution environments requiring stability and traceability, a digest is a strong way to pin an artifact. For dev environments wanting frequent updates, tags can be more convenient, provided you understand pull behavior and the risk of silent changes.

## 6. `pull_policy`: When Does Compose Check the Registry?

The `pull_policy` field controls how Compose retrieves the image for a service:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    pull_policy: missing
~~~

| Policy | Main behavior | Typical use |
| --- | --- | --- |
| `missing` | Pulls when the required image is not in cache; the `latest` tag is a special case that is still checked/pulled | Dev, saving time and bandwidth |
| `always` | Instructs Compose to pull the image from the registry | Checking/getting a newer build of the current tag |
| `never` | Does not pull; requires the image in local cache, otherwise fails | Offline testing or using pre-loaded and verified images |
| `daily`, `weekly`, `every_12h` | Checks the registry at intervals supported by Compose | More controlled periodic updates |

**Setting `pull_policy: always` does not make a tag immutable.** On the contrary, if the publisher has updated the tag, `always` can pull a different image even while the Compose configuration remains unchanged.

**Setting `pull_policy: never` does not turn a tag into a digest.** It only avoids implicit pulls and uses whatever image is in the host cache; two machines with different caches can still run different images. If you need the exact same artifact, pin by digest and ensure that artifact is available across machines.

### Related CLI Commands

~~~bash
# Download/update the declared service image without starting containers
docker compose pull cache

# Request pulling all required service images before running
docker compose up -d --pull always

# Use only images already in cache; fail if missing
docker compose up -d --pull never

# View images resolved by Compose from the configuration
docker compose config --images
~~~

`docker compose pull` does not automatically replace the image inside **running** containers. When you need to deploy the new image, run `docker compose up -d` so Compose compares the model/image and recreates containers as needed. `docker compose restart` only restarts existing containers; it **does not switch them to a new image**.

If both `build:` and `image:` are declared, Compose also has build/pull precedence rules; set `pull_policy` explicitly, identify which image is actually built and pushed to the registry, and avoid assuming `up` always uses the latest local build.

## 7. Determining the Actual Digest and Creating a Pinned Reference

Suppose you need to pin the Redis currently used at `redis:7-alpine`.

### Step 1: Pull the Chosen Tag

~~~bash
docker pull redis:7-alpine
~~~

Docker typically prints a `Digest: sha256:...` line in the output. That is the value you can record for this pull; **do not copy an old digest from a tutorial** and assume it is still current.

### Step 2: Inspect Repository Digest and Image ID

~~~bash
docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' redis:7-alpine
docker image inspect --format '{{.Id}}' redis:7-alpine
docker image ls --digests redis
~~~

Example output structure (`...` values are illustrative only):

~~~text
docker.io/library/redis@sha256:...
sha256:...
~~~

Select the **full** `repository@sha256:digest` reference corresponding to the registry/repository you actually intend to deploy. A local image can have multiple `RepoDigests`; identify the right repository name instead of blindly taking the first item when multiple sources exist.

`RepoDigests` may be empty if the image was only built locally without a manifest from a registry. In that case, push the image to a registry first or use the manifest/index digest published by your pipeline.

### Step 3: Pin the Digest in Compose

~~~yaml
services:
  cache:
    # Replace placeholder with the real repository digest from inspect.
    image: docker.io/library/redis@sha256:<actual-digest>
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Once the configuration properly pins the digest, changes by the publisher to the `redis:7-alpine` tag **do not automatically change** the image requested for the `cache` service.

For readability, some projects document the tag in a comment or use `repository:tag@sha256:digest`. When both tag and digest are present, the **digest** determines the artifact to retrieve; make sure the comment/tag still accurately reflects the version to avoid misleading readers.

## 8. Reproducible Practice: Switching Redis from Tag to Digest

This lab uses two services, **Nginx** and **Redis**, running in the same Compose project. Nginx publishes host port 18080; Redis has a healthcheck and a named volume to demonstrate that changing how an image is selected **does not automatically delete runtime data**.

**Prerequisites:** Docker Engine/Desktop running, `docker compose version` succeeds, the host can pull images from the registry, and TCP port `18080` on the host is free. Create a dedicated practice directory; do not use volumes containing important data.

### Step 1: Create `compose.yaml`

~~~yaml
name: digest-choice-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: "${CACHE_IMAGE:?Set CACHE_IMAGE in the selected env file}"
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  cache_data:
~~~

Here `CACHE_IMAGE` is **interpolated** by Compose to choose the Redis image; it is not an environment variable used by Redis inside the container. `web` depends on Redis being healthy to illustrate startup orchestration; default Nginx is **not configured** to query Redis, so do not assume `depends_on` proves the app connects to the cache.

### Step 2: Create `.env.tag` and Run by Tag

~~~dotenv
CACHE_IMAGE=redis:7-alpine
~~~

Run the following commands in the directory containing `compose.yaml` and `.env.tag`:

~~~bash
docker compose --env-file .env.tag config --quiet
docker compose --env-file .env.tag config --images
docker compose --env-file .env.tag pull
docker compose --env-file .env.tag up -d
docker compose --env-file .env.tag ps

docker compose --env-file .env.tag exec cache redis-cli PING
docker compose --env-file .env.tag exec cache redis-cli SET lesson_data "data-to-keep"
docker compose --env-file .env.tag exec cache redis-cli GET lesson_data
~~~

Expected results: `PING` returns `PONG`, `SET` returns `OK`, and `GET` returns `"data-to-keep"`. Nginx serves on `http://localhost:18080` (on the machine running Docker).

### Step 3: Record the Pulled Redis Digest

~~~bash
docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' redis:7-alpine
docker image inspect --format '{{.Id}}' redis:7-alpine
~~~

Copy **one full reference** of the form:

~~~text
docker.io/library/redis@sha256:<actual-64-hex-chars>
~~~

The value returned by Docker itself is what you need. If `RepoDigests` is empty, review how the image was pulled or check the digest published by the registry. Do not turn an image ID into a repository digest.

### Step 4: Create `.env.digest` Using the Recorded Digest

~~~dotenv
# PASTE REAL DIGEST; the line below is a template only and will not run literally.
CACHE_IMAGE=docker.io/library/redis@sha256:<actual-digest>
~~~

After replacing `<actual-digest>` with the exact 64-character hex string, compare the two configurations:

~~~bash
docker compose --env-file .env.tag config --images
docker compose --env-file .env.digest config --images
docker compose --env-file .env.digest config --quiet
~~~

The difference for the `cache` service is now **how the image is identified**: tag versus digest. By itself, `docker compose config` only validates configuration and does not prove the registry can serve that digest.

### Step 5: Verify Pulling by Digest and Updating the Service

~~~bash
docker compose --env-file .env.digest pull cache
docker compose --env-file .env.digest up -d
docker compose --env-file .env.digest ps
docker compose --env-file .env.digest exec cache redis-cli GET lesson_data
~~~

Redis data is preserved thanks to `cache_data` as long as the project's volume has not been deleted and Redis still uses the `/data` path. Compose may recreate the container when the image reference/configuration changes; **replacing a container does not delete a named volume**.

Check which image the container is running from by obtaining the service's container ID:

~~~bash
docker compose --env-file .env.digest ps -q cache
~~~

With the returned ID, run:

~~~bash
docker inspect --format '{{.Image}}' <actual-container-id>
~~~

The container's `.Image` value is the image/config ID used to create the container; it can **differ from the pinned repository digest**. Record the **Compose reference**, the **repository digest**, and the **actual image ID** when auditing is required.

### Step 6: Show That Updating a Tag and Updating a Digest Are Two Different Decisions

When the publisher releases a new build for `redis:7-alpine`:

- `.env.tag` still contains only `redis:7-alpine`. If you run `docker compose pull` or `up --pull always`, that reference can shift to the new image.
- `.env.digest` contains the **old** reference `redis@sha256:...`. Even if pulled again, Docker still requests the artifact at the old digest unless you explicitly **edit the digest** in the configuration.
- If the registry no longer serves the old digest and the host lacks that image in cache, pulling can **fail**. Immutability does not mean eternal availability.

The lab does not require waiting for the Redis tag to actually change; you can compare the reference rules and record the digest to demonstrate that image selection has been pinned.

### Step 7: Clean Up the Environment

~~~bash
docker compose --env-file .env.digest down
~~~

`down` removes containers and networks managed by the project, but **keeps named volumes by default**. Only when you are certain the lab Redis data can be deleted:

~~~bash
docker compose --env-file .env.digest down -v
~~~

The `-v` flag also deletes named volumes managed by Compose; do not use it on databases whose data must be preserved.

## 9. Controlled Digest Update Strategy in CI/CD

Pinning a digest solves **silent changes**, but can cause images to **miss new patches** until updated. Therefore, a transparent digest-update workflow is needed.

~~~mermaid
flowchart LR
    A["Detect new image release<br/>from registry/publisher"]
    B["Verify tag, digest,<br/>platform, provenance"]
    C["Vulnerability scan and test<br/>on new image"]
    D["PR to update digest<br/>in Compose/lock config"]
    E["Code review and approval"]
    F["Deploy, healthcheck,<br/>monitor and rollback"]
    A --> B --> C --> D --> E --> F
~~~

A practical workflow may include:

1. **Select the source tag** according to policy: e.g., `redis:7-alpine` or a team-approved release tag.
2. **Determine the digest** after pulling/querying the registry. Record the repository, tag, digest, timestamp, and platform.
3. **Evaluate source and security**: check release notes, scan for vulnerabilities, and verify signatures/SBOM/provenance if supported. A digest only identifies *what content*, not *who trusts that content*.
4. **Run tests**: `docker compose config` syntax, healthchecks, API/integration tests, data compatibility, and migrations.
5. **Open a PR to update the digest**: clearly note old → new digest and rationale, preserving review history.
6. **Deploy with the approved configuration**: run `docker compose pull` and `docker compose up -d` with the exact project, `-f`, environment variables, and image reference.
7. **Observe and recover if needed**: retain the old digest so you can re-select the previous image. For databases, rolling back an image may **not reverse** schema/data changes; maintain a separate migration/backup plan.

For images built by your own team, CI can tag by commit/build, push to the registry, retrieve the **digest confirmed by the registry after push**, and write that value into deployment configuration. Do not compute a digest before pushing and assume it is identical to the final manifest/index on the registry.

### Pinning the Base Image in Dockerfile Also Matters

Even when Compose pins the digest of the deployed application image, **rebuilding the application** can still change if the Dockerfile uses a mutable base image tag:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

For closer build reproducibility, pin the base image using an actual digest:

~~~dockerfile
# Illustrative; replace digest with the real value of a verified image.
FROM python:3.12-alpine@sha256:<actual-digest>
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

Pinning the base image does not eliminate every source of non-determinism: `apk add`, `pip install`, `npm install`, external file downloads, and the source code itself can still vary unless versions/checksums are pinned. Combine this with lockfiles, trusted dependency sources, and build provenance when strict reproducibility is required.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| `manifest unknown` when pulling by digest | Copied wrong digest, wrong repository, or registry deleted the artifact | Verify `repository@sha256:...` against the actual manifest/index; check retention |
| `unauthorized` or `denied` | Missing pull permissions, expired credentials, or wrong registry | `docker login` to the right registry with an appropriate account/credentials; check permissions |
| `no matching manifest for linux/arm64` | Digest only has manifests for other platforms or image does not support that architecture | Check the image index, host platform, and `platform:` configuration |
| Same tag used, but CI image differs from Dev | Tag changed or cache/pull policy differs | Compare `RepoDigests`, image ID, pull policy, and pull time |
| Ran `docker compose pull` but app still runs old version | Existing container was not recreated | Check `docker compose ps`, run `docker compose up -d`, then verify the container image ID |
| `docker compose restart` does not switch to new version | Restart does not update a container from a new image | Run `docker compose up -d` after pulling/updating the reference |
| `pull_policy: never` works on machine A, fails on B | Image exists in A's cache, missing on B | Pre-load/pull the exact reference first, or choose an appropriate policy |
| Digest pinned long ago now flags new CVEs | Image does not receive patches automatically | Open a PR to bump the digest through testing and approval |
| Uses digest but behaves differently on AMD64 vs ARM64 | Pinned a multi-platform index; each host selects a different child manifest | Record or pin `platform` when the workload requires the same variant |
| Changing digest caused Redis to lose data | Possibly changed project name, volume name, mount path, or initialization/migration behavior | Check `volumes`, `docker compose config`, mounts, and backups; do not blame the digest alone |
| `docker compose config` valid, but pull fails | Config does not prove the registry can serve the reference | Run `docker compose pull`, check network, permissions, digest, and platform |

## 11. Checklist for Choosing an Image for a Compose Service

Before committing an `image:` line, answer:

- **Source:** Which registry/repository does the image come from; is it trusted and regularly updated?
- **Version selection:** Using a major/minor/patch tag or a digest? Who is allowed to update tags on the registry?
- **Artifact control:** Is the full digest published by the registry recorded? Are you confusing image ID with repository digest?
- **Platform:** Does the index support all target machines? Is locking a specific `platform` required?
- **Pull policy:** Could Dev/CI machines use different caches? Should you pull frequently or deploy via an approved digest?
- **Quality:** Has the image passed testing, CVE scanning, and provenance/signature checks where applicable?
- **Patches:** Who monitors outdated images and creates PRs to update digests? Is there a safe update cadence?
- **Runtime:** Is the new image version compatible with existing environment variables, networks, volumes, healthchecks, secrets, and data?
- **Recovery:** Was the previous reference recorded, and is there a safe rollback/migration plan?

Do not treat image selection in isolation from the Compose stack. A pinned image can still be **unhealthy** if the healthcheck is invalid, **fail to connect** to dependent services due to wrong DNS/credentials, or **fail to read old data** after a migration. When bumping a digest, test the entire multi-container system, not just whether the pull succeeds.

## 12. Knowledge Self-Check

**Question 1.** Does `image: redis:7-alpine` guarantee that two pulls three months apart produce the same image?  
**Answer:** No. The publisher can update the tag to a new digest.

**Question 2.** Are the `sha256:...` digest and the image ID from `docker images -q` always the same?  
**Answer:** No. The repository digest typically identifies a manifest/index; the image ID typically identifies the image configuration. They are not interchangeable.

**Question 3.** Does `image: redis@sha256:<digest>` automatically receive security patches when `redis:7-alpine` is updated?  
**Answer:** No. To update, you must select a new digest, test it, and update the configuration.

**Question 4.** How do `pull_policy: always` and digest pinning differ?  
**Answer:** Policy controls *when to pull*; digest controls *which artifact is requested*. With a mutable tag, `always` can fetch a new image; with a pinned digest, it requests that exact digest.

**Question 5.** Does pinning an image index digest guarantee that AMD64 and ARM64 hosts run the same bytecode/binary?  
**Answer:** Not necessarily. An index can contain multiple platform-specific manifests; Docker picks the corresponding variant.

**Question 6.** To verify which image is currently running, is reading `compose.yaml` enough?  
**Answer:** No. You need to compare the image reference/digest and the actual container's image ID after `up`.

**Question 7.** Why do you still need vulnerability scanning and source verification when using a digest?  
**Answer:** A digest fixes content identity, but the pinned content could still be insecure or published by an untrusted source.

**Question 8.** Is running `down -v` necessary to update an image?  
**Answer:** No. `-v` removes managed named/anonymous volumes and can cause data loss; changing an image does not require deleting volumes.

## References

- Docker Docs — [Pull an image by digest](https://docs.docker.com/reference/cli/docker/image/pull/): meaning of tags/digests and image reference syntax.
- Docker Docs — [Compose container specification: `image`, `pull_policy`, `platform`](https://docs.docker.com/reference/compose-file/container-spec/): controlling images in services.
- Docker Docs — [`docker compose pull`](https://docs.docker.com/reference/cli/docker/compose/pull/), [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): pulling images and recreating containers.
- Docker Docs — [Image listing and digests](https://docs.docker.com/reference/cli/docker/image/ls/): viewing digests and image IDs.
- Docker Docs — [Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): manifest lists/indexes and per-architecture images.
- Docker Docs — [Image digests and multi-platform manifests](https://docs.docker.com/dhi/explore/security-concepts/digests/): distinguishing image index digests from per-platform manifest digests.
- Docker Docs — [Building best practices: Pin base image versions](https://docs.docker.com/build/building/best-practices/): mutable tags, digest pinning, and update workflows.
- Docker Docs — [Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): interaction between `build`, `image`, and pushing application images.
