# Images and Registries

## Managing Local Image Cache and Intentional Image Cleanup

When working with Docker Compose, developer machines or CI runners accumulate many images: images pulled from registries, images built from source, older versions of the same tag, and build layers cached to speed up subsequent builds. Disk usage grows over time, yet **accidentally deleting a needed image** can slow down the next startup, cause failures when offline, or remove the ability to re-run an old artifact while investigating an incident.

In the **DEVOPS_DOCKER_COMPOSE** module, learners declare and operate multi-container stacks with services, networks, volumes, environment variables, healthchecks, and dependencies for reproducible development or integration testing environments. This lesson focuses on an essential operational skill: **inspecting the image cache on a Docker Engine, identifying which images are still in use, and cleaning up within the right scope**. This mindset is especially vital when stacks include databases, secrets, and persistent data: image cleanup is separate from removing containers or volumes.

The goal is not to delete as much as possible. The goal is to **know clearly what you are deleting, why that image can be rebuilt or re-pulled, which containers are affected, and how to verify the result**.

### 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **local image**, **tag**, **image ID**, **shared layer**, **build cache**, **container**, and **volume**.
2. List images, images belonging to a Compose project, and Docker disk usage.
3. Identify which images are referenced by containers, including **stopped** containers.
4. Understand **dangling images**, **unused images**, and the limitations of the **RECLAIMABLE** metric.
5. Choose among **docker image rm**, **docker image prune**, **docker image prune -a**, and **docker builder prune** based on blast radius.
6. Avoid running **docker system prune**, **docker compose down -v**, or **--force** just to solve minor disk space issues.
7. Practice a pull–build–rebuild–inspect–cleanup cycle that can be explained and verified.

### 2. What Actually Makes Up the Local Image Cache?

When you run:

~~~bash
docker compose pull
docker compose build
docker compose up -d
~~~

Docker Engine and the builder may store several different kinds of data locally:

| Component | Example | Role | Persistent application data? |
|---|---|---|---|
| **Image in local image store** | **redis:7-alpine**, **local-cache-lab-api:dev** | Set of filesystem layers and metadata to create containers | No |
| **Image tag/reference** | **local-cache-lab-api:dev** | Name that can point to a specific image | No |
| **Image ID** | **sha256:...** | Identifies image content inside Docker Engine | No |
| **Shared image layers** | Common base image layers | Multiple images can share layer data to save disk space | No |
| **Build cache** | Cached results of **RUN**, **COPY** steps stored by builder | Speeds up future builds when corresponding inputs are unchanged | No |
| **Container writable layer** | Temporary files written inside a container | Write state of a specific container | Usually no; lost on recreate |
| **Named volume** | **redis_data** | Preserves data across container lifecycles per volume config | Potentially yes; needs separate backup/restore |
| **Remote registry** | Docker Hub or internal registry | Distributes/stores published images | Not part of the host's local cache |

A container is created **from an image**, but once the container exists, updating that tag does not alter the image the running container uses. Similarly, deleting a tag may only remove a reference; shared layers or layers needed by other resources can remain.

**"Image cache"** in casual speech often covers both pulled/built images and builder cache. Operationally, separate the two concepts:

- **Image store** holds images referenceable for creating containers. Inspect with **docker image ls** and **docker image inspect**.
- **Build cache** holds data the builder reuses across builds. Inspect overall disk usage with **docker system df -v**; clean unused builder cache with **docker builder prune** (or the tool matching your active builder).

Clearing build cache can make the next build slower without **necessarily deleting tagged images**. Conversely, deleting an image does not guarantee all build cache or layers shared with other images disappear.

### 3. Read-Only Inspection Commands Before Cleanup

Start with **read-only** commands that do not alter images or containers:

~~~bash
docker image ls
docker image ls -a
docker image ls --filter dangling=true
docker ps -a
docker system df
docker system df -v
~~~

| Command | What to inspect |
|---|---|
| **docker image ls** | Repository, tag, image ID, creation time, and displayed size |
| **docker image ls -a** | Broader list in the local image store; useful when analyzing untagged images |
| **docker image ls --filter dangling=true** | Dangling images: no longer carrying a normal reference tag |
| **docker ps -a** | Running **and** stopped containers, plus the image each container was created from |
| **docker system df** | Total space across Images, Containers, Local Volumes, and Build Cache |
| **docker system df -v** | Detailed sizes, shared/unique size, container counts, or cache info depending on object type |

**Do not simply add up every SIZE column in `docker image ls`** and conclude that is unique disk space per image. Multiple images share layers; the same layer can count toward the logical size of multiple images. Reported sizes also depend on the storage driver and backend.

For a Compose project, add:

~~~bash
docker compose config --services
docker compose ps -a
docker compose images
~~~

- **config --services** confirms service names in the effective configuration.
- **compose ps -a** lists project containers, including stopped ones.
- **compose images** displays images attached to **project containers** once containers exist. If you only built an image without creating a container, do not expect it in this table.

If multiple projects share the same Docker Engine, **docker image ls** and **docker image prune** operate **Engine-wide**, not scoped to your current Compose directory. That is why checking **docker ps -a** before deleting is essential.

### 4. Distinguishing Dangling vs. Unused

Suppose you build twice under the same tag **local-cache-lab-api:dev**:

~~~text
Before: local-cache-lab-api:dev --> Image A
After:  local-cache-lab-api:dev --> Image B
                                      |
                                      +--> New container
        Image A --> may lose its tag (dangling)
~~~

If Image A no longer has any referencing tag, it may appear as **<none>:<none>** and count as **dangling**. However:

- A **dangling** image can still be referenced by an old container; in that case, do not assume it can be deleted immediately.
- An **unused** image is one not currently referenced by any container under the command's check; it may **still have an explicit repository/tag**.
- **docker image prune** by default targets **dangling images not used by any container**.
- **docker image prune -a** expands to **all images not referenced by any container**, including tagged images, subject to applied filters.

**Stopped containers still count as containers referencing an image.** Thus an image attached to a stopped container may be protected from pruning, whereas an image pre-pulled for tomorrow's work with no container yet created can be wiped by **prune -a**.

The **RECLAIMABLE** figure is Docker's estimate of recoverable space under its rules, not a promise that a given prune command will free that exact byte count. Filters, container references, and shared layers affect actual freed space.

### 5. Cleanup Decision Model

~~~mermaid
flowchart TD
    A["Need to free disk space?"] --> B["docker system df -v + image ls + ps -a"]
    B --> C{"What do you want to clean?"}
    C -->|"Specific image/tag"| D["Check image ID, containers, and re-pull/rebuild ability"]
    D --> E["docker image rm <image:tag>"]
    C -->|"Dangling images"| F["Review dangling list and container references"]
    F --> G["docker image prune (with confirmation)"]
    C -->|"Broader unused images"| H["Assess Engine-wide impact and images to keep"]
    H --> I["docker image prune -a (only after confirming scope)"]
    C -->|"Build cache"| J["Assess cache vs rebuild speed"]
    J --> K["docker builder prune"]
    E --> L["docker system df -v + verify stacks"]
    G --> L
    I --> L
    K --> L
~~~

To decide whether to clean up, answer four questions: **which project owns the image**, **is any container using it**, **can it be re-pulled/rebuilt when needed**, and **is the target tags/images or build cache**. If any answer is unclear, keep inspecting instead of running broad deletion commands.

### 6. Lab: Self-Built API and Registry-Pulled Redis

This lab uses two services on the default network:

- **api:** builds an image from a Dockerfile tagged **local-cache-lab-api:dev**. The API uses Python's standard library to send a **PING** command to Redis.
- **redis:** uses the existing **redis:7-alpine** image, with a healthcheck and named volume **redis_data**.

We will observe images after **pull**, **build**, **up**, and **rebuild**; finally, we clean up **one identified local image tag** without deleting volumes.

#### 6.1. Prerequisites

You need a running Docker Engine, Docker Compose v2, a terminal, a UTF-8 editor, network connectivity to pull initial images, and host port **8080** free.

~~~bash
docker version
docker compose version
docker info
~~~

Create the directory layout:

~~~text
local-image-cache-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Run all Compose commands inside **local-image-cache-lab**.

#### 6.2. Write the Redis-Checking API

Contents of **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REVISION = "v1"


def redis_ping():
    host = os.environ.get("REDIS_HOST", "redis")
    with socket.create_connection((host, 6379), timeout=2) as conn:
        conn.settimeout(2)
        # PING command using the Redis RESP protocol.
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        reply = conn.recv(64)
        return reply.startswith(b"+PONG\r\n")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        try:
            ok = redis_ping()
        except OSError as exc:
            self.log_error("Redis unavailable: %s", exc)
            ok = False

        status = 200 if ok else 503
        if self.path == "/health":
            payload = {"status": "ok" if ok else "unhealthy"}
        else:
            payload = {"revision": REVISION, "redis_ping": ok}

        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API **needs no external libraries**; the **PING** snippet is strictly for this lab, not a full-featured production Redis client.

Contents of **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Contents of **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

#### 6.3. Compose Declaration

Contents of **compose.yaml**:

~~~yaml
name: local-image-cache-lab

services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    image: local-cache-lab-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    pull_policy: build
    environment:
      REDIS_HOST: redis
    depends_on:
      redis:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  redis_data:
~~~

Points directly tied to image management:

1. **redis** has **image** without **build**: retrieves the image from the registry/local store per pull policy.
2. **api** has both **build** and **image**: the builder creates the image from source and tags it locally as **local-cache-lab-api:dev**.
3. **pull_policy: build** explicitly declares build intent in Compose v2 versions supporting this value. If your Compose lacks support, check the plugin version; do not remove the option arbitrarily without reviewing pull/build behavior.
4. **redis_data** is a **named volume** preserving Redis data when containers change. Cleaning images does not delete volumes.
5. The API reaches Redis via service name **redis** on the Compose-created network. The API publishes host port **8080** for HTTP verification; Redis does not publish port 6379 to the host.

#### 6.4. Pull, Build, Run, and Record Disk Usage

Run in order:

~~~bash
docker compose config --quiet
docker compose pull redis
docker compose build api
docker image ls redis
docker image ls local-cache-lab-api
docker system df -v
docker compose up -d
docker compose ps
docker compose images
~~~

**Expected:** Docker holds images for Redis and API; **docker compose images** after **up** shows the images bound to the two services' containers. API passes its healthcheck once Redis replies to **PING**.

Verify:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

On Windows PowerShell, use **curl.exe** if **curl** aliases another command. Expected **/** response:

~~~json
{"revision": "v1", "redis_ping": true}
~~~

On **/health**, expected output is **{"status":"ok"}**. On HTTP 503, inspect **docker compose ps** and **docker compose logs --tail=60 redis api**; a Redis connectivity issue is a runtime error, not a missing image.

#### 6.5. Inspect Images and Containers in Use

~~~bash
docker compose ps -a
docker compose images
docker image ls --filter reference=local-cache-lab-api
docker image inspect local-cache-lab-api:dev
docker system df -v
~~~

Read the details:

- **docker image inspect** reveals image metadata, including **Id** and configuration.
- **docker compose images** links project containers to actual images used.
- **docker compose ps -a** shows whether services have running or stopped containers.
- **docker system df -v** evaluates total size and shared data, avoiding confusing total SIZE with actually reclaimable disk space.

**Never delete an in-use API image just because it carries a `dev` tag.** For a running stack, plan stopping/replacing containers first. Even though flags can override some checks, do not run **docker image rm -f** to bypass reference conflicts without understanding the consequences.

### 7. Rebuilding with the Same Tag and Observing the Old Image

Open **api/app.py** and change:

~~~python
REVISION = "v1"
~~~

to:

~~~python
REVISION = "v2"
~~~

Then run:

~~~bash
docker compose up -d --build api
curl http://127.0.0.1:8080/
docker compose images
docker image ls local-cache-lab-api
docker image ls --filter dangling=true
docker system df -v
~~~

**Expected:** API returns **"revision": "v2"**, while the tag in Compose remains **local-cache-lab-api:dev**. The new image has a different image ID because the **COPY**ed source changed. The old image may become untagged and appear as **<none>**, provided no other reference exists and depending on how the engine/builder manages images.

**Seeing a dangling image is not mandatory across all environments.** Engines may store cache, references, or garbage-collect differently. An empty dangling list does not mean the build failed; confirm via HTTP output, **compose images**, and build logs.

If you run only **docker compose build api**, the image is rebuilt/updated, yet **the old container does not change automatically**. **docker compose up -d api** or **up -d --build api** updates the container with the new image/config. **docker compose restart api** does not apply a newly built image to a previously created container.

### 8. Removing One Known Image/Tag Intentionally

This is the easiest scope to control once you are sure an image belongs to the lab and can be rebuilt.

First, tear down containers of **only the lab project**:

~~~bash
docker compose down
docker compose ps -a
docker image ls local-cache-lab-api
~~~

**docker compose down** removes containers and networks created by the project, while **preserving named volume `redis_data` by default** and leaving pulled/built images intact.

After confirming the tag points to the lab's API image, you can delete that reference:

~~~bash
docker image rm local-cache-lab-api:dev
docker image ls local-cache-lab-api
docker system df -v
~~~

If no container references the image, Docker removes the tag and unneeded image data. If other tags exist or layers are shared, removing one tag **does not necessarily free the full displayed SIZE**.

**If you encounter a conflict message:** pause and inspect **docker ps -a**, **docker image inspect**, and any containers using the image. Do not add **-f** reflexively. If you still need offline rebuild/rollback capability, keeping the image is a reasonable choice.

To bring the lab back up after deleting the API image:

~~~bash
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/
~~~

API rebuilds from current source; Redis can reuse the locally cached image. Tear down again with **docker compose down** if you do not need containers left running.

### 9. Cleanup Levels and Blast Radius

These commands **differ substantially**. Choose one only after reviewing **docker image ls**, **docker ps -a**, and **docker system df -v**.

| Command | Cleanup scope | Risks / impacts to understand |
|---|---|---|
| **docker image rm IMAGE:TAG** | Specified image reference or image ID | May be rejected if containers still reference it; untagging may not free all layers |
| **docker image prune** | Dangling images **not used by any container** on the Engine | May remove older images useful for comparison; prompts for confirmation by default |
| **docker image prune -a** | Expands to images **not referenced by any container**, including tagged images | Can remove pre-staged images, build/rollback images, or projects without created containers yet |
| **docker image prune --filter "until=168h"** | Dangling images matching creation-time filter per Docker rules | Creation time **differs from last-used time**; not a safety guarantee |
| **docker builder prune** | Build cache no longer used by the builder per prune policy | Next build may be slower and re-download dependencies; does not target named volumes |
| **docker system prune** | Cleans multiple unused resource types: stopped containers, networks, dangling images, and build cache per flags | Broad scope; may delete stopped containers needed for investigation; overkill when only cleaning images |
| **docker system prune -a** | Expands to unused images along with other resource types per policy | High impact on shared Docker Engines |
| **docker compose down --rmi local** | Tears down stack and removes local-only service images without custom tags | Scoped to project teardown; does not replace Engine-wide image inspection |
| **docker compose down -v** | Tears down stack and deletes scoped volumes | **Can cause persistent data loss**; not an image cleanup command |

**docker image prune** asks for confirmation by default. Do not add **-f/--force** in the lab: manual confirmation is a valuable safety check. **docker image prune -a** still respects container references per Docker rules; **stopped** containers usually protect their referenced images from pruning. However, pre-pulled images **with no container** can be deleted.

With **docker system prune --volumes**, scope can expand to unused volumes depending on Docker version. Never use that flag in this exercise because the focus is solely image/build cache management.

### 10. Pruning Dangling Images With Confirmation

If dangling images actually exist, start with observation:

~~~bash
docker image ls --filter dangling=true
docker ps -a
docker system df -v
~~~

Once sure no dangling image needs keeping and container references are checked, run **with interactive confirmation**:

~~~bash
docker image prune
~~~

Docker reports the planned scope and prompts for confirmation. Read carefully before answering. Afterward, verify:

~~~bash
docker image ls --filter dangling=true
docker system df -v
docker compose ps -a
~~~

**Limitation note:** **docker image prune** lacks a uniform **--dry-run** flag across versions. Listing via **image ls** previews candidates, yet does not replace reading the prune prompt. On multi-user or multi-project Docker Engines, state can change between listing and pruning; coordinate schedules and access permissions accordingly.

To filter by **image creation time**, you can use:

~~~bash
docker image prune --filter "until=168h"
~~~

**until=168h** selects based on image age supported by Docker; it is **not "unused for 7 days."** An older image may still be needed for tomorrow's rollback; image age does not replace checking actual usage.

### 11. Cleaning Build Cache When Images Are Not the Main Culprit

On a long-running dev project, **docker system df -v** may reveal **Build Cache** consuming substantial disk space. This is data retained by the builder to avoid re-running every Dockerfile **RUN**, **COPY**, or dependency download step.

Inspect:

~~~bash
docker system df
docker system df -v
~~~

If you confirm build cache should be trimmed and accept slower next builds:

~~~bash
docker builder prune
docker system df -v
~~~

**docker builder prune** targets **unused build cache** as tracked by the builder. With Buildx and multiple builders, each builder has its own store/cache and policy; inspect active builders before pruning and use tools matching your deployed version. Never assume pruning one builder clears all builders' caches.

**Do not confuse these two operations:**

- **docker compose build --no-cache api**: tells **this build** not to use build cache for controlled steps; it is not a global cache cleanup command.
- **docker builder prune**: deletes reclaimable cache; **the next build** may need to recompute or re-download layers.

If your goal is simply getting new source code into an image, normally run **docker compose up -d --build** and let the builder reuse valid cache. Do not wipe cache just because an app runs stale code; first check Dockerfile **COPY**, build context, and container recreation.

### 12. Image Cache and Registry Pulls

In Compose, a service can reference a registry image:

~~~yaml
services:
  redis:
    image: redis:7-alpine
~~~

After the first pull, image/layers reside in the local store. Subsequent runs may reuse local data depending on **pull_policy**, invoked commands, and tag state. However, **tags can be updated by the registry**, so having a local tag does not prove its contents match the newest image on the registry.

To pull a newer registry image and apply it to the container:

~~~bash
docker compose pull redis
docker compose up -d redis
~~~

If the new image differs from the container's current image, **up** recreates the container as needed. **docker compose pull** does not automatically replace running containers. For stacks with databases/volumes, verify version compatibility, take backups, and prepare rollback; never bump database images by mutable tag lightly on critical data.

**For stricter reproducibility:** in CI, govern release tags and pin images by real digests, e.g., **repository@sha256:...** obtained from a valid source. Never put a literal **...** placeholder expecting it to run. Digest pinning locks the deployed artifact while still requiring security updates and testing workflows.

Cleaning local images can prevent **offline** environments from running a deleted image until network access or rebuilds are available. Therefore, evaluate images needed for rollback, testing, or paused projects before Engine-wide pruning.

### 13. Why Does Cleaning Images Not Delete Redis Data?

In the lab, Redis mounts:

~~~yaml
volumes:
  - redis_data:/data
~~~

and runs with:

~~~yaml
command: ["redis-server", "--appendonly", "yes"]
~~~

This lets Redis persist AOF data into the mounted volume. The **redis:7-alpine image** only holds the binaries/files needed to run Redis; application records live inside the volume, not inside the Redis image. Cleaning images does not delete volumes; conversely, deleting volumes is not how you clean image cache.

Comparison table:

| Action | Container | Image | Named volume |
|---|---|---|---|
| **docker compose stop** | Stopped, still exists | Preserved | Preserved |
| **docker compose down** | Project containers/networks removed | Normally preserved | Preserved by default |
| **docker compose down --rmi local** | Containers/networks and selected local project images removed | Matching images may be removed | Preserved by default |
| **docker image rm IMAGE:TAG** | Does not alter container lifecycle | Removes target image/tag if allowed | Preserved |
| **docker image prune** | Does not intend to remove containers | Cleans eligible dangling images | Preserved |
| **docker builder prune** | Preserved | Does not remove tagged images | Preserved |
| **docker compose down -v** | Containers/networks removed | Normally preserved | **Deletes scoped volumes** |

On systems with real data, maintain tested **backups/restores** before upgrading database images or modifying volumes. Never use **down -v** to reclaim image disk space; they are completely different resource classes.

### 14. Common Image Management Issues

| Symptom | Common cause | Remediation |
|---|---|---|
| **No space left on device** during build/pull | Docker data-root or host storage nearly full | Inspect **docker system df -v** and disk usage; pick precise cleanup scope |
| **docker image ls** shows many tags for one repository | Repeated builds/pulls or retained releases | Identify which tags are needed for projects, rollback, CI before **image rm** |
| Removing a tag frees very little disk space | Layers are shared by other images or retained in cache | Check **system df -v** and build cache; do not rely on displayed SIZE |
| **image is being used by ... container** | A running or stopped container references the image | Run **docker ps -a**, verify safe container removal; avoid forced deletion |
| **docker image prune** leaves many images behind | Default prune removes only eligible dangling images | Distinguish dangling vs unused; do not blindly escalate to **-a** without auditing |
| **prune -a** forces re-pulls on next run | Tagged images without containers were deleted | Re-pull/rebuild when network/permissions allow; adjust cleanup policy |
| Rebuilt image, yet API still returns old version | Container was not recreated from the new image | Run **docker compose up -d --build api**, inspect active image/container |
| Offline run fails after cleanup | Deleted image cannot be re-fetched offline | Preserve or back up needed artifacts before cleanup; prepare local registry/mirror |
| **docker compose images** hides a built image | No container created for the service yet, or wrong project name | Check **docker image ls** and **docker compose ps -a**; confirm active project |
| **builder prune** frees less space than expected | Cache sits in another builder, shared layers, or active references | Check builder info, **system df -v**, actual storage; avoid reckless system prune |
| **down -v** wiped application data | Deleted associated named/anonymous volumes | Restore from backup if available; never use volume-removal flags for image cleanup |

When facing disk pressure, avoid putting **docker system prune -a --volumes** into automation scripts. Its scope goes far beyond image cache, deleting stopped containers, pre-staged images, and eligible volume data. Any automated cleanup policy must explicitly define retention lists, permissions, frequency, age thresholds, and artifact recovery.

### 15. Operational Procedure for Multi-Project Hosts

An auditable, reviewable image cleanup procedure typically follows:

1. **Quantify the issue.** Record host disk usage and run **docker system df -v**.
2. **List candidates.** Run **docker image ls -a** and **docker image ls --filter dangling=true**, spotting large or stale images.
3. **Check references.** Inspect **docker ps -a**; for active projects, run **docker compose ps -a** and **docker compose images**.
4. **Classify.** Tagged images for rollback/testing differ from dangling images; build cache differs from image store; data volumes differ from both.
5. **Choose narrow scope.** When a specific tag is known, prefer **docker image rm TAG** after stopping related containers. For Engine-wide dangling cleanup, consider interactive **docker image prune**.
6. **Verify recovery.** Ensure needed images can be re-pulled/rebuilt from trusted sources, or keep artifacts when offline.
7. **Execute deliberately.** Read confirmation prompts; avoid force flags when uncertain.
8. **Verify afterward.** Run **docker system df -v**, check critical stacks, and confirm volumes/healthchecks behave as expected.

In a DevOps team, recording **before/after** numbers, cleaned tags/IDs, and actual reclaimed space in maintenance logs separates controlled cleanup from trial-and-error deletion.

### 16. Exercises and Self-Assessment

**Exercise 1 – Resource classification.** In the lab's API + Redis stack, identify **api** as using a source-built image, **redis** as using a registry-pulled image, and **redis_data** as a named volume. Explain why deleting the Redis image is not equivalent to deleting volume data.

**Exercise 2 – Predicting prune impact.** A host holds three images:

| Image | Reference state | Default **docker image prune** | **docker image prune -a** |
|---|---|---|---|
| Image A dangling, no container references | Dangling + unused | Eligible for removal | Eligible for removal |
| Image B tagged, no container using it yet | Tagged + unused | Normally kept | Eligible for removal |
| Image C referenced by a stopped container | Container reference exists | Kept | Kept under Docker usage rules |

Explain why **image B** can be critical for an offline deployment even though Docker treats it as unused.

**Exercise 3 – Intentional tag removal.** Tear down the lab project with **docker compose down**, list the API image, and run **docker image rm local-cache-lab-api:dev**. Inspect **docker system df -v**. Explain why reclaimed space may be smaller than the previously displayed SIZE.

**Exercise 4 – Rebuilding under the same tag.** Change **REVISION** from **v1** to **v2**, and run **docker compose up -d --build api**. Check the response and **docker compose images**. Why can the tag stay the same while the image ID changes? Why is **docker compose restart api** insufficient to pick up unbuilt source changes?

**Exercise 5 – Distinguishing caches.** If a project has few images yet huge **Build Cache**, should you evaluate **docker builder prune** or **docker image prune -a** first? Explain based on target and blast radius.

**Exercise 6 – Choosing the right command.** A multi-project dev host has an image pre-pulled for an offline demo. You want to clean only reviewed dangling images. Pick the appropriately scoped command and explain why not to run **docker image prune -a** or **docker system prune -a --volumes**.

**Completion checklist:**

- [ ] I distinguish local image, tag, image ID, shared layer, build cache, and volume.
- [ ] I know how to investigate with **docker image ls**, **docker compose images**, **docker ps -a**, and **docker system df -v**.
- [ ] I understand a dangling image is not guaranteed to be safe to delete.
- [ ] I know **docker image prune -a** can delete tagged images not yet used by containers.
- [ ] I know **docker image rm** affects only the specified image/tag, subject to active references.
- [ ] I know **docker builder prune** serves a different target than **docker image prune**.
- [ ] I can pull, build, rebuild the same tag, and verify the API runs the new image.
- [ ] I do not use **down -v** or volume deletion to solve image cache problems.
- [ ] I account for offline environments, rollbacks, registries, and other projects before cleanup.

**Expected outcome:** You can manage the local image cache of a Docker Compose stack using an evidence-based workflow: measure space, identify images and container references, choose narrowly scoped cleanup commands, and verify the system remains healthy. This frees resources when needed while preserving reproducibility for development or integration testing and avoiding unintended impact on persistent data.
