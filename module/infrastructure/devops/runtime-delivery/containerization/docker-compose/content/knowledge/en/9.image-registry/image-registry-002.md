# Distinguishing Local Image Names from Registry Image Addresses

## 1. Why Distinguish Them?

In Docker Compose, each service typically specifies the image to run via the `image:` field. For example:

```yaml
services:
  api:
    image: inventory-api:dev
  db:
    image: postgres:16
```

However, looking at an `image:` line alone is not enough to know whether that image is **already on the machine**, **which registry it was pulled from**, or **whether it has been published for other machines to pull**. An image can be built on a developer's machine with the tag `inventory-api:dev`. That same image can be given an additional tag `registry.example.com/team/inventory-api:1.4.0` locally without **ever being pushed** to the registry. Conversely, `postgres:16` is usually fetched from Docker Hub, yet after pulling, the image also resides in the Docker Engine's **local** image store.

Understanding the distinction helps you:

- Run a fast development stack using locally built images while avoiding accidentally pulling an image with the same name from a registry.
- Ensure integration test jobs use the exact image built from the commit under test.
- Deploy a server from a released image and identify its version.
- Diagnose errors such as `pull access denied`, `manifest unknown`, `no such image`, wrong registry, or missing authentication permissions.
- Manage tags/digests, secrets, and persistent data without confusing **image distribution** with **storing data in volumes**.

This lesson belongs to the **Images and Registries** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is not merely memorizing `pull` or `push`, but knowing **what an image reference points to and where Docker/Compose will look for that image**.

> **Core principle:** An *image name* is a reference; a *local image* is data already stored in a Docker Engine's image store; a *registry* is a remote place or registry service for distributing images. Having a registry in the name **does not prove** the image has been uploaded to that registry.

## 2. Three Concepts: Image, Image Reference, and Registry

### 2.1. An Image Is Executable Content; a Tag Is a Name Pointing to That Content

A Docker image consists of metadata and layers used to create containers. When building or pulling an image, Docker Engine stores the image contents in the local store of the active engine/context.

One image can be accessed via **multiple tags**:

```text
inventory-api:dev                          ─┐
inventory-api:review-42                    ─┼──> same image ID (on this Engine)
registry.example.com/team/inventory-api:v1 ─┘
```

The diagram above illustrates **one possible scenario**: three local tags pointing to the same image ID. It does not mean the registry already has version `v1`. Tags can be added with `docker image tag` without any network activity.

The image ID (`docker image inspect --format '{{.Id}}' ...`) identifies an image inside Docker Engine. A tag is a reference name and **can be reassigned** to another image. Therefore, a tag alone—especially `latest`—does not guarantee immutable content.

### 2.2. A Registry Stores and Distributes Images

A registry serves operations such as:

- **Pull:** download an image from the registry to the local image store.
- **Push:** upload image/tag contents from the local image store to the registry when authorized.
- **Resolve:** look up the manifest matching a tag or digest.
- **Authentication and authorization:** control who can read/write a repository.

Docker Hub is the default registry for many image names without an explicit host. A private registry can be an organization's internal registry or a hosted service, such as `registry.example.com` or `localhost:5000`.

**A registry is not a container volume.** A registry distributes **images**; named volumes and bind mounts manage **runtime data**. If PostgreSQL writes its database to a volume, pushing the PostgreSQL image does not carry the database data with it.

### 2.3. Local or Remote Is a State Relative to a Specific Engine and Registry

In the context of a Docker Engine:

- `docker image ls` shows the images/tags present **locally**.
- `docker pull <reference>` can bring an image from a registry into the local store.
- `docker image tag <source> <target>` adds/changes a **local reference**.
- `docker push <reference>` attempts to publish an image to the corresponding registry.

Thus, a **"local image name"** usually refers to a tag you created or use on the Engine, such as `inventory-api:dev`. A **"registry image address"** is an image reference containing enough information to locate a repository in a registry, such as `registry.example.com/team/inventory-api:1.4.0`. However, both can be used as **tags on a local image**.

## 3. Image Name Structure and How Docker Selects a Registry

Common reference pattern:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG][@DIGEST]
```

Components:

| Component | Meaning | Example |
| --- | --- | --- |
| `REGISTRY_HOST[:PORT]` | Registry address; may include a port | `registry.example.com`, `localhost:5000` |
| `NAMESPACE` | Organization, account, or path within the registry | `team`, `platform/backend` |
| `REPOSITORY` | Image repository name | `api`, `inventory-api` |
| `TAG` | Version label; target content can change over time | `dev`, `1.4.0`, `main-a12bc34` |
| `DIGEST` | Content reference by manifest digest | `sha256:<actual-digest-value>` |

Between `TAG` and `DIGEST`, use a **real digest provided by the registry** when content pinning is required. The `<actual-digest-value>` in the table is explanatory notation, not a runnable string.

### 3.1. Names Without an Explicit Registry Host

| Reference typed in command | How it is interpreted when pulling from the default registry |
| --- | --- |
| `nginx` | `docker.io/library/nginx:latest` |
| `nginx:stable-alpine` | `docker.io/library/nginx:stable-alpine` |
| `redis:7-alpine` | `docker.io/library/redis:7-alpine` |
| `team/inventory-api:1.4.0` | `docker.io/team/inventory-api:1.4.0` |
| `inventory-api:dev` | If pulling is required with no other configuration, this name is also interpreted in the context of the default registry |

**Common pitfall:** a `/` does not by itself prove the part before it is a **registry host**. `team/inventory-api` can be a repository in the `team` namespace on Docker Hub. To specify a private registry, the first segment is typically a **hostname with a dot**, a **hostname with a port**, or the special name `localhost`.

### 3.2. Names With an Explicit Registry Host

```text
registry.example.com/team/inventory-api:1.4.0
registry.example.com:5000/team/inventory-api:1.4.0
localhost:5000/demo-api:dev
127.0.0.1:5000/team/api:review
```

In these examples, the first segment is interpreted as the registry host. `registry.example.com` is only an **illustrative address** in documentation: it does not imply that such a service exists, has the image, or that you have permissions.

When declaring `image:`, use an **image reference**, not a web page URL or API endpoint:

```yaml
services:
  api:
    # CORRECT: image reference for an example registry
    image: registry.example.com/team/inventory-api:1.4.0
```

```yaml
services:
  api:
    # WRONG: image reference does not start with https://
    image: https://registry.example.com/team/inventory-api:1.4.0
```

The Docker client communicates with the registry using the appropriate protocol at the tool level; the `image:` syntax does **not** include `https://` or API paths like `/v2/`.

### 3.3. Naming Rules to Keep in Mind

Docker repository names typically use **lowercase letters**, path segments, and characters valid under image reference rules. Tags have separate rules and may contain characters different from repositories. Registry names may require appropriate TLS certificates, DNS, authentication, or network policy configuration. Being **syntactically** valid does not mean the registry will accept the **connection**.

## 4. How Do Tags, Image IDs, and Registry Digests Differ?

| Concept | Example | Key property to remember |
| --- | --- | --- |
| Local image tag | `inventory-api:dev` | Reference name in the local image store; can be reassigned |
| Registry-qualified tag | `registry.example.com/team/api:1.4.0` | Specifies where to pull/push by name; can exist locally before pushing |
| Docker image ID | `sha256:...` in `docker image inspect` | Local image identifier; not identical by default to the registry manifest digest |
| Registry digest | `repo@sha256:<manifest-digest>` | Specifies a manifest by digest; suitable when a stable reference is needed |
| `latest` | `nginx:latest` | A regular tag with a special name; **not guaranteed** to be the newest or safest version |

Example of a release:

```text
registry.example.com/team/api:1.4.0
registry.example.com/team/api@sha256:<digest-provided-by-registry>
```

When pulling by **tag**, what the tag points to can be updated on the registry, causing two machines pulling at different times to receive different content. When pulling by **digest**, the client requests a specific manifest, which improves deployment reproducibility. A digest may describe a single-platform manifest or a multi-architecture manifest index; comparing a local image ID with a registry digest requires distinguishing these two object types.

Do not invent a fake digest string and expect Docker to accept it. Obtain published digests from the registry or a reliable manifest inspection tool.

## 5. Mini Practice: One Image, Multiple Local Names

You only need a running Docker Engine able to pull the Nginx image:

```bash
# Pull an image with a full Docker Hub reference
docker pull docker.io/library/nginx:stable-alpine

# Add a tag suited for the development environment
docker image tag docker.io/library/nginx:stable-alpine demo-nginx:dev

# View both tags present on the Engine
docker image ls nginx
docker image ls demo-nginx

# Compare the IDs of both names
docker image inspect --format '{{.Id}}' docker.io/library/nginx:stable-alpine
docker image inspect --format '{{.Id}}' demo-nginx:dev
```

The last two inspect commands usually return the **same image ID**, because `docker image tag` just added another name for the downloaded Nginx image. From this, note:

1. `demo-nginx:dev` is a **locally available image name** after the tag operation.
2. You did not build a new image; `tag` does not create a new app or alter layers.
3. You have **not pushed** `demo-nginx:dev` to any registry.
4. Pulling Nginx from Docker Hub makes Nginx present **locally**; "pulled from a registry" and "present on the machine" are not mutually exclusive.

### 5.1. Tagging with a Registry Name Without Pushing

```bash
# Only creates an extra local alias that looks like a registry address
docker image tag demo-nginx:dev \
  registry.example.com/training/demo-nginx:1.0.0

docker image ls registry.example.com/training/demo-nginx
docker image inspect --format '{{.Id}}' \
  registry.example.com/training/demo-nginx:1.0.0
```

The new tag also typically points to the **same image ID**. Yet `registry.example.com` in this example has received no data: no `push` ran, and the address is illustrative only.

> **Important trap:** Seeing `registry.example.com/team/api:1.0` in `docker image ls` proves **the Engine has that tag**, not that the registry currently holds that repository/tag. Another machine will not be able to pull it merely because you tagged it on your machine.

## 6. How Compose Uses `image:` to Locate Service Images

In Compose, the configuration:

```yaml
services:
  api:
    image: demo-api:dev
```

means the `api` service needs the image referenced as `demo-api:dev`. Compose and Docker Engine will look for or prepare that image based on local state, any `build:` declaration, and the pull policy. **A short name is not a "local-only" directive**: if the image is missing and policy permits, Docker may attempt to pull that reference from the default registry.

To avoid ambiguity, understand these mechanisms:

| Attribute / command | Role | Use case |
| --- | --- | --- |
| `image:` | Sets the image name/reference needed by the service | Local alias or registry-qualified reference |
| `build:` | Describes how to build the image from source/Dockerfile | Development, building custom apps |
| `pull_policy: never` | Never pull the image for the service; requires local image | Lab/offline/pre-built local images |
| `pull_policy: missing` | Use local image if present; otherwise try pulling by reference | Cached images also hosted on a registry |
| `pull_policy: always` | Require pulling from the registry at startup per policy | Wanting to check/pull the tag from the registry on run |
| `pull_policy: build` | Require building the image; must have an appropriate `build:` | Wanting to build from changed source |
| `docker compose pull` | Pull service images from the registry per config/CLI options | Preparing images before `up` |
| `docker compose build` | Build services that define `build:` | Creating app images from source code |
| `docker compose up` | Create/start or update containers using the effective config and image | Applying the stack after pull/build |

Compose versions may support additional `pull_policy` variants, but the four values in the table are enough to distinguish local, registry, and build scenarios. **Do not add `pull_policy: build` to a service that only has `image:` without `build:`**, since there is no Dockerfile source for Compose to build from.

### 6.1. Image-Only Services

```yaml
services:
  web:
    image: demo-nginx:dev
    pull_policy: never
```

This configuration requires `demo-nginx:dev` to already exist in the current Engine's image store. On a fresh CI runner lacking that image, Compose will not try to look it up on a registry. You must build, load, or pull the image in an earlier step before running.

### 6.2. Building Locally While Naming the Image

Suppose the project has a valid Dockerfile in `./api`:

```yaml
services:
  api:
    build:
      context: ./api
    image: inventory-api:dev
    pull_policy: build
```

In this example, `image: inventory-api:dev` is the **tag name for the built image**, while `build.context` specifies the build source. `pull_policy: build` expresses the intent to prioritize building from the project's source code.

If both `build` and `image` are declared without `pull_policy`, pull vs. build selection follows the Compose Build Specification and may try looking for the image in the registry first before building if not found. When you need the build result from the current commit, use an explicit build policy or an explicit build command, then verify the image ID.

### 6.3. Images Published in a Registry

```yaml
services:
  api:
    image: registry.example.com/team/inventory-api:1.4.0
    pull_policy: missing
```

In environments distributing images across multiple hosts, a reference with an explicit registry host tells every machine where to find the image. However, `pull_policy: missing` can still use a **cached tag** on the Engine without consulting the registry, even if someone overwrote the remote tag. To deploy exact content, use controlled versions/digests, explicit pull workflows, and verify released artifacts.

### 6.4. `pull` Does Not Automatically Update Containers

Suppose the `api` service is running. You execute:

```bash
docker compose pull api
docker compose up -d api
```

`pull` prepares the image; `up` compares state and can recreate the container to apply a different image or config. Running `docker compose pull` alone **does not replace** the currently running container.

Similarly, changing an image tag in YAML and running only `docker compose restart` does not guarantee the container gets the new image; `up` is required for Compose to re-evaluate configuration.

## 7. Two-Service Compose Lab: Local Alias and Docker Hub Image

We will use the exact local alias `demo-nginx:dev` created in section 5 as the web service and a Redis image from Docker Hub as a test data service. The lab demonstrates images, services, networks, volumes, environment variables, healthchecks, and stack inspection together.

### 7.1. Prerequisites

- Docker Engine and Docker Compose V2 operational.
- Already ran `docker pull docker.io/library/nginx:stable-alpine` and `docker image tag ... demo-nginx:dev` as in section 5 **on the exact Docker Engine/context** where Compose will run.
- Host can pull `docker.io/library/redis:7-alpine`.
- Port `127.0.0.1:8088` is not used by another application.
- Create a dedicated directory, e.g., `image-registry-lab/`, and save the `compose.yaml` below.

```yaml
name: image-registry-lab

services:
  web:
    image: demo-nginx:dev
    pull_policy: never
    ports:
      - "127.0.0.1:8088:80"
    networks:
      - internal
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  cache:
    image: docker.io/library/redis:7-alpine
    pull_policy: missing
    command: ["redis-server", "--appendonly", "yes"]
    environment:
      LAB_ENV: development
    volumes:
      - cache_data:/data
    networks:
      - internal
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  internal:

volumes:
  cache_data:
```

**Key points to note:**

1. `web` uses the **local tag** `demo-nginx:dev` with `pull_policy: never`. If the tag does not exist on the Engine, `up` must fail rather than silently pulling an image of the same name from Docker Hub.
2. `cache` uses an **explicit Docker Hub reference**, and `missing` allows pulling the image if the Engine does not already have it.
3. Service names (`web`, `cache`) are independent of image names (`demo-nginx`, `redis`). The services share the `internal` network and can resolve each other by service name.
4. Redis stores data in named volume `cache_data`. Changing images or recreating containers via `up` does not automatically delete named volumes.
5. Healthchecks verify Nginx returns HTTP and Redis returns `PONG`. These two healthchecks observe basic readiness; they do not replace real application testing.
6. `LAB_ENV` is an illustrative environment variable for the Redis service. It **does not change the registry address** and does not create a new image tag.

### 7.2. Run and Inspect

```bash
# Validate interpolated YAML before running
docker compose -p image-ref-lab config --quiet

# Bring up the stack, wait until running/healthy
docker compose -p image-ref-lab up -d --wait

# View project containers and actual images
docker compose -p image-ref-lab ps
docker compose -p image-ref-lab images

# Query web on the host loopback
curl -sS http://127.0.0.1:8088/

# Write and read a test key in Redis
docker compose -p image-ref-lab exec -T cache redis-cli SET tutorial:key persisted
docker compose -p image-ref-lab exec -T cache redis-cli GET tutorial:key
```

On older Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` if you want standard curl CLI output.

Expected results: `web` returns the default Nginx page, and Redis returns `OK` then `persisted`. `docker compose images` displays images used by the project's containers; `docker image ls` lists local tags across the entire Engine. **Neither command queries the catalog of images residing on a remote registry.**

### 7.3. Switching the Local Tag to a Registry-Qualified Name Without Pushing

In section 5.1, you created the local alias:

```text
registry.example.com/training/demo-nginx:1.0.0
```

To compare, create an additional file `compose.registry-ref.yaml`:

```yaml
services:
  web:
    image: registry.example.com/training/demo-nginx:1.0.0
    pull_policy: never
```

Run with **both files**:

```bash
docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml config

docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml up -d --wait

docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml images

docker image inspect --format '{{.Id}}' demo-nginx:dev
docker image inspect --format '{{.Id}}' \
  registry.example.com/training/demo-nginx:1.0.0
```

Both references still have the same image ID in the lab. Because of `pull_policy: never`, Compose **does not need to contact** `registry.example.com` to run `web`: it simply uses the previously created local tag. Since the `image` setting on `web` changed, Compose may recreate the container even though the image content is identical. This provides experimental proof that **"an address containing a registry" does not mean "just pulled from a registry"**.

At this point the project is running with the merged configuration. When inspecting logs or running `down`, keep supplying the exact `-p` and `-f` set:

```bash
docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml ps

docker compose -p image-ref-lab \
  -f compose.yaml -f compose.registry-ref.yaml down
```

`down` preserves named volumes by default. Only if you want to **completely delete the lab data**, run `down --volumes` with the exact project and files; do not use that operation on important development or production data.

### 7.4. What If the Local Tag Is Missing?

You do not need to delete an image to understand the outcome. Imagine running `compose.yaml` on an Engine that **does not yet** have `demo-nginx:dev`:

| Configuration | Image on Engine? | Expected behavior |
| --- | --- | --- |
| `image: demo-nginx:dev`, `pull_policy: never` | Yes | Uses local image |
| `image: demo-nginx:dev`, `pull_policy: never` | No | Reports local image not found; **does not pull** |
| `image: redis:7-alpine`, `pull_policy: missing` | Yes | Typically uses cached image |
| `image: redis:7-alpine`, `pull_policy: missing` | No | Attempts to pull from Docker Hub |
| `image: registry.example.com/team/api:1.0`, `pull_policy: always` | Any | Attempts to fetch image from the specified registry; may fail if permissions/name/registry are missing |
| Has `build:` and `pull_policy: build` | No pre-existing image needed | Builds from the declared source |

Do not delete images used by other projects just to experiment. If you want to test a missing image case, use an isolated Engine or lab environment and a dedicated test image name.

## 8. From Developer Machine to Registry: Tagging Is Not Pushing

Suppose an application image is built from a Dockerfile:

```bash
# Illustrative: only run in a directory that actually has a Dockerfile
docker build -t inventory-api:dev .

# Tag for the organization's registry
docker image tag inventory-api:dev \
  registry.example.com/team/inventory-api:1.4.0

# Confirm local tags exist
docker image ls inventory-api
docker image ls registry.example.com/team/inventory-api
```

At this point the image **still exists only on the Engine where you built it**, unless you pushed it in another step. To publish, replace `registry.example.com` with a real registry that has network connectivity and appropriate write permissions:

```bash
# Example workflow with a real configured registry
docker login registry.example.com
docker push registry.example.com/team/inventory-api:1.4.0
```

**Commands using `registry.example.com` above illustrate the workflow only** and should not be run verbatim against a non-existent registry. In practice, Docker client/CI needs least-privilege credentials; prefer secure login mechanisms like tokens via secure input rather than passing passwords on the command line, in Git, or in logs.

Deployment machines can retrieve the image **after a successful push**:

```bash
docker pull registry.example.com/team/inventory-api:1.4.0
```

Distribution flow:

```mermaid
flowchart LR
    SRC["Source code + Dockerfile"] --> BUILD["docker build<br/>inventory-api:dev"]
    BUILD --> STORE["Local image store"]
    STORE --> TAG["docker image tag<br/>registry.example.com/team/api:1.4"]
    TAG --> LOCAL["New tag still local"]
    LOCAL --> PUSH["docker push"]
    PUSH --> REG["Real registry"]
    REG --> PULL["docker pull from another host"]
    PULL --> HOST["Image store on target host"]
    HOST --> UP["docker compose up"]
```

**Keep the three steps separate:** `tag` sets the target name; `push` publishes; `pull` brings content from a registry to another Engine. `docker compose up` creates/runs **containers** from the image selected by policy.

## 9. Choosing an Image Strategy by Compose Environment

| Context | Typical reference | How prepared | What to ensure |
| --- | --- | --- | --- |
| Local development | `inventory-api:dev` | `build:` or `docker compose build` | Correct source/Dockerfile, no accidental pull of a same-named image from a registry |
| CI integration testing | `registry.example.com/team/api:commit-a12bc34` or job-built image | Build from commit, test, use the exact run's image ID/tag | Reproducible results, isolated project name, isolated test database/volumes |
| Single-host deployment | `registry.example.com/team/api:1.4.0` or digest reference | Pull tested artifact, `up -d` | Rollout/rollback plan, secrets, backups, and healthchecks |
| Environments without registry network | Pre-loaded/built image, `pull_policy: never` | Prepare image on the exact Engine | No pull dependency at startup time |

### 9.1. Development

For a rapid edit-code → build → run loop, you can declare:

```yaml
services:
  api:
    build:
      context: ./api
    image: inventory-api:dev
    pull_policy: build
    environment:
      APP_ENV: development
```

The image has a clear local tag and Compose builds from source. When editing the Dockerfile or dependencies, rebuilding prevents running stale contents. Bind mounts / hot reload are development mechanisms independent of image selection, depending on the application.

### 9.2. Integration Testing

CI should preserve the **link between commit, image, and test results**. One approach is building the image from the commit, running integration tests with Compose, and only publishing the tested artifact. If another runner must pull the image, publish with an immutable tag per organization convention or a digest; do not rely solely on `latest`.

At the same time:

- Use a separate `-p` for each job to isolate containers/networks/volumes.
- Avoid fixed `container_name` and host ports when multiple jobs run concurrently.
- Wait for dependent services using healthchecks and verify test outcomes via exit codes.
- Clean up only **test** volumes after saving logs/reports; avoid sharing production data.

### 9.3. Single-Host Deployment

On a deployment host, the configuration can accept an image reference via an environment variable:

```yaml
services:
  api:
    image: ${APP_IMAGE:?Must_provide_APP_IMAGE}
    restart: unless-stopped
    environment:
      APP_ENV: production
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 5
```

This is an **illustrative template**: a real API image must contain the `/app/healthcheck` executable or you must replace the test command appropriately. `APP_IMAGE` must be supplied with a valid tag or digest of a released artifact, not a non-existent example value.

A typical deployment workflow includes:

1. Confirm the image reference, registry permissions, and release to deploy.
2. `docker compose config --quiet` to validate variable interpolation; avoid exposing full `config` output if it contains secrets.
3. `docker compose pull` if the image comes from a registry, then `docker compose up -d --wait` to apply.
4. Check logs, healthchecks, and smoke tests via real access paths.
5. Maintain volume data backups/restores, an image rollback plan, and migration compatibility checks.

Pinning an image does not by itself provide **high availability**: on a single host, a host failure can still bring down the entire stack. Images and registries solve artifact distribution; volumes, secrets, healthchecks, and recovery plans address other operational concerns.

## 10. Common Misconceptions

| Claim / symptom | Correct analysis | How to handle |
| --- | --- | --- |
| "The name `my-api:dev` is definitely local-only." | A short name may be looked up on the default registry if policy allows and the image is missing locally. | Use `pull_policy: never` when local-only is required; prepare the image beforehand. |
| "Seeing `registry.example.com/...` in `docker image ls` means it was pushed." | `docker image tag` creates a registry-named tag locally without uploading anything. | Verify a successful push and read access from another host. |
| "`docker image ls` shows all tags in the registry." | That command lists images/tags in the Docker Engine's local image store. | Use the registry API/UI/manifest tools to inspect a remote repository. |
| "Renaming a tag changes the image code." | `docker image tag` only adds a name to an existing image. | Rebuild from source when contents need to change. |
| "`latest` is always the newest." | `latest` is just a tag that can point to any version. | Use controlled versions/tags or digests for reproducible environments. |
| "Image ID and registry digest are always identical." | Image ID and manifest digest can represent different objects. | Compare matching digest/manifest types, platforms, and image metadata. |
| "Running `docker compose pull` already updated the app." | Pull only prepares the image; existing containers still run the prior image until recreated. | Use `up -d` after pulling and verify the container/application. |
| "Compose `pull access denied` means the Dockerfile is wrong." | It may be a wrong namespace, registry, credentials, or non-existent tag. | Check reference, `docker login`, repository read permissions, and pull/build policy. |
| "`docker compose build` can build every service." | Only services with an appropriate `build:` declaration have build sources. | Add a Dockerfile/context or use an image from a registry. |
| "Two images with different tags have separate database data." | Image tags do not partition runtime data; volumes are determined by configuration. | Use separate projects/volumes, back up, and control `down --volumes`. |
| "Using a registry address is enough to secure an image." | Authentication, TLS, access control, provenance/signature verification, and secret management are required as applicable. | Design registry policies; never put real credentials in YAML/Git. |

## 11. Diagnostic Workflow When Compose Cannot Find an Image

Proceed in order:

1. **Check the effective reference:** What is the `image:` value after interpolation and file merging? Is there a typo in the registry, namespace, tag, or digest?
2. **Check the Engine/context:** Did you build/pull on the same Docker Engine running Compose? Switching Docker contexts can make local images "disappear" from the command's perspective.
3. **Check local images:** Use `docker image ls` or `docker image inspect <reference>`. Does the tag actually exist?
4. **Check the policy:** `pull_policy: never` requires a pre-existing image; `missing` may pull; `always` requires registry access; `build` requires a Dockerfile/context.
5. **Check registry access:** DNS, TLS, authentication, pull permissions, and whether the tag exists.
6. **Inspect containers:** If pull/build succeeded but the service still fails, the issue may be in command, environment, healthcheck, network, secret, or volume.

Helpful commands:

```bash
# Commands run in the directory containing compose.yaml
docker compose -p image-ref-lab config
docker compose -p image-ref-lab images
docker compose -p image-ref-lab ps -a
docker compose -p image-ref-lab logs --tail=100 web

# Local image store on the current Engine
docker image ls
docker image inspect demo-nginx:dev

# See which Engine/context the Docker client targets
docker context show
```

`config` can print interpolated variable values; do not share output containing passwords or tokens. `docker compose images` is only useful once the project has containers; if an image does not appear there, do not assume the registry lacks the image.

## 12. Self-Check Exercises

### Exercise 1. Local Tag or Registry?

A developer runs:

```bash
docker build -t billing-api:dev .
docker image tag billing-api:dev registry.example.com/team/billing-api:2.0.0
```

They say: "The image is already on the registry because the name has `registry.example.com`." Is this statement accurate?

**Suggested answer:** No. Those two operations only build and tag **locally**. You need to log in to a real registry if required, run `docker push registry.example.com/team/billing-api:2.0.0`, and verify the result; other hosts can only pull once the registry holds the image and read permissions exist.

### Exercise 2. Two References, Same Image ID

`docker image inspect` on `demo-nginx:dev` and `registry.example.com/training/demo-nginx:1.0.0` returns the same image ID. What does that prove, and what does it **not prove**?

**Suggested answer:** It proves both references currently point to the same image in the **inspected local image store**. It does not prove the image has been pushed or that the two tags on a remote registry point to the same manifest.

### Exercise 3. Why Does CI Report Missing Image?

A developer's laptop has `inventory-api:dev`, so `docker compose up` succeeds. A new CI runner uses:

```yaml
services:
  api:
    image: inventory-api:dev
    pull_policy: never
```

Yet CI reports the image does not exist. Name two ways to resolve this.

**Suggested answer:** The runner is a different Engine without that local image. You can (1) build the image from the Dockerfile inside the CI job itself and use `build:`/`pull_policy: build`; or (2) pull/load a previously published or transferred image using an appropriate reference and registry credentials, then run Compose.

### Exercise 4. A Name Missing the Registry

Do `team/api:1.0` and `registry.internal.example/team/api:1.0` mean the same thing?

**Suggested answer:** No. When pulling is needed, `team/api:1.0` is typically interpreted as repository `team/api` on the default Docker Hub registry. The second reference explicitly specifies the `registry.internal.example` host. The names and distribution sources differ despite sharing the trailing repository/tag.

### Exercise 5. Tag vs. Digest

Two deployment hosts pull `registry.example.com/team/api:latest` on Monday and Friday, respectively. Are they guaranteed to receive identical content? If you need a stable artifact identifier, what should you do?

**Suggested answer:** No, the tag could be updated between the two pulls. Use strictly governed release tags or verified manifest digests; keep artifact/commit records and inspect the image after pulling.

### Exercise 6. Images and Volumes

A team updates `postgres:16` to another PostgreSQL tag in Compose, then wants to run `down --volumes` to "clean up the old image." Point out the risk.

**Suggested answer:** `down --volumes` affects **runtime data volumes**, not old images; it can cause database data loss. Upgrading PostgreSQL also requires data compatibility, migration, and backup procedures. Image cleanup and data management must remain separate decisions.

### Exercise 7. Choosing `pull_policy`

Choose a reasonable policy for each requirement:

1. An offline lab where images were created with `docker image tag` and must never contact a registry.
2. A Redis dependency service that can use a local image, pulling from Docker Hub if missing.
3. An application service with `build: ./api` that should always build from the current source code.
4. A host that should request checking/pulling an image from the registry at deployment time.

**Suggested answer:** (1) `never`; (2) `missing`; (3) `build`; (4) `always` combined with an appropriate reference/version/digest and release workflow. In every case, test directly and check the image ID/healthcheck to verify what actually ran.

## 13. Pre-Use Image Checklist in Compose

- [ ] I distinguish **local images present on an Engine** from **references to a repository in a registry**.
- [ ] I know when a reference without a host is interpreted against the default registry.
- [ ] I do not write `https://` in the `image:` field.
- [ ] I understand `docker image tag` only creates a local name; `push` publishes and `pull` fetches from a registry.
- [ ] I choose `image:`, `build:`, and `pull_policy` appropriately for development, CI, or deployment.
- [ ] I inspect the Docker context and local images/tags when Compose reports a missing image.
- [ ] I do not equate an image ID with a manifest digest or treat `latest` as immutable.
- [ ] I keep tested artifact tags/commits/digests for reproducibility and rollback.
- [ ] I protect registry credentials, environment variables, and secrets from Git, logs, and public output.
- [ ] I understand updating an image does not automatically delete or migrate volume data; backups and recovery plans are in place for critical data.
- [ ] I use the same project name and Compose file set across `up`, `ps`, `logs`, and `down` to avoid operating on the wrong stack.

**Remember:** `inventory-api:dev` and `registry.example.com/team/inventory-api:1.4.0` are both **image references**. A name containing a registry indicates where Docker will look for the repository when communicating with a registry; it **does not guarantee** the image has been pushed. To know if an image is on the machine, check the image store; to distribute it, follow proper build/tag/push/pull workflows; to make Compose run the right image, control `image`, `build`, `pull_policy`, and version/digest. These distinctions keep multi-container stacks reproducible across developer machines, CI, and deployment hosts.
