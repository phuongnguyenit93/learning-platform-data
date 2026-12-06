# Distinguishing Restarting an Old Container from Creating a Container from a New Image

A common misconception when starting with Docker is: "I already built or pulled a new image, so I just need to run `docker restart` on the running container and the app will update itself." In reality, **a container is created from a specific image at creation time**. Restarting that container only restarts the processes inside **that same old container**; to run code and configuration from the **new image**, you normally have to **create a new container**.

This lesson belongs to the **Container Lifecycle** chapter of the Docker module within application deployment and operations. It clarifies the relationships among Docker Engine, images, containers, writable layers, networks, volumes, CLI commands, and Docker Compose—helping you pick the right approach to restarting, updating, rolling back, or troubleshooting while keeping data, resources, and security risks under control.

## 1. Distinguishing Three Objects: Image, Container, and Process

An **image** is an immutable template by content for a given image ID: it comprises filesystem layers and metadata such as startup command, default environment variables, user, working directory, and so forth. A **tag** such as `demo:latest` is merely a reference name that can be reassigned to a different image after a build, pull, or retag.

A **container** is a Docker object instantiated from an image ID, together with creation-time settings: startup command, environment variables, port mappings, mounts, networks, initial resource limits, and a **writable filesystem layer**. Docker Engine stores that object's metadata; the container can start, stop, and restart while retaining its identity.

A **process** is the actual application running inside the container. Each time the container starts, the main process may receive a new PID and re-execute the startup command; this **does not change the image ID used to create the container**.

| Object | Key identifier | When does it change? |
|---|---|---|
| Image | **Image ID** like `sha256:...` | When newly built/pulled image content produces a different ID |
| Image name | **Repository:tag**, e.g., `web:dev` | Can point to a different image ID after each build/pull |
| Container | **Container ID**, optional name like `web-old` | Container ID stays fixed across start/restart; changes when deleted and recreated |
| Process inside container | PID and running state | Process can be recreated on start/restart |
| Named volume | Volume name/ID and independently managed data | Usually persists across container deletion/recreation unless explicitly deleted |

We can visualize the two branches starting from an existing container:

~~~mermaid
flowchart TD
  I1["Image ID A<br/>tag app:dev → A"] -->|"docker run/create"| C1["Container C1<br/>Image=A; writable layer C1"]
  C1 -->|"docker stop"| STOP["C1: stopped"]
  STOP -->|"docker start"| C1
  C1 -->|"docker restart"| C1
  B["Build/pull new image"] --> I2["Image ID B<br/>tag app:dev → B"]
  I2 -->|"docker run/create"| C2["Container C2<br/>Image=B; writable layer C2"]
  I1 -.->|"C1 remains bound to Image=A"| C1
  V["Named volume storing data"] --- C1
  V --- C2
~~~

In the diagram, the `app:dev` tag switches its target from image A to image B, yet **container C1 stays bound to image A**. C2 is a new container created from image B. You can attach the same named volume to C2 during an intentional migration/update; avoid letting two versions write concurrently to the same data unless the application supports it.

## 2. Same Word "Run," Completely Different Commands

| Command | Which container does it use? | Does it pick up a new image? | Writable layer and container config |
|---|---|---|---|
| `docker start <name>` | **Existing** stopped container | **No** | Preserved |
| `docker restart <name>` | **Existing** container; Docker stops then starts it | **No** | Preserved |
| `docker stop <name>` | Existing container | No | Keeps container so it can be started again |
| `docker create --name <name> image:tag` | **Creates a new container** without starting it | Picks the image ID the reference points to at creation; pulls if needed | Creates fresh writable layer and config |
| `docker run --name <name> image:tag` | **Creates a new container and starts it** | Picks the image ID at creation time; may pull per policy | Creates fresh writable layer and config |
| `docker rm <name>` | Removes a stopped container | No | Container writable layer is deleted; named volumes usually persist |
| `docker build -t image:tag .` | Does not create/run an app container | **Builds a new image**, potentially reassigning the tag | Does not update existing containers |
| `docker pull image:tag` | Does not create/run an app container | Updates local image for tag from registry if a newer version exists | Does not update existing containers |

`<name>` in these commands is a placeholder for an actual container name or ID.

### 2.1. `start` is not `run`

`docker start web` looks up a **previously created** container named `web` and runs it. If the container has been removed, the command reports that the object was not found.

`docker run --name web nginx:alpine` always **creates a new container**. If an old container also named `web` still exists, Docker reports a **name conflict**, even if that old container is stopped. You must pick a new name or intentionally remove/rename the old container after reviewing data retention needs.

`docker run` is not a "restart command" and does not automatically replace a container sharing the same name.

### 2.2. `restart` is not "redeploy"

`docker restart web` stops the old process and re-executes the startup command stored in the container. Container ID, image ID, mounts, and initial creation settings **stay unchanged**. The container's writable layer also survives a normal stop/start/restart.

Certain resource limits or restart policies can be adjusted separately with `docker update`, whereas changing the image, Dockerfile, environment variables, or port mappings specified at container creation **is not applied merely by restarting**. For application updates, the standard approach is creating a replacement container with the updated configuration.

### 2.3. Build and pull differ from running an application

- `docker build` turns source code + Dockerfile + build context into an image; BuildKit may use cache to speed it up. Completing a build **does not mean the running application has changed versions**.
- `docker pull` fetches an image from a registry. If the publisher updated `app:stable`, pulling can update the local reference to a different image ID; old containers retain their original image ID.
- `docker run` resolves the image ID from the reference at **new container creation time**. For registry images, to force checking/pulling the newest version at creation, you can pass `docker run --pull=always ...`. For reproducible deployments, prefer explicit version tags or verified digest references.

## 3. Reproducible Experiment: Build v1, Rebuild v2, and Compare

The goal is to observe five facts firsthand: **container ID does not change across restart; the old container's image ID does not change; a tag can be repointed to a different image; creating a new container picks up the new image; data written directly to a container's writable layer does not automatically carry over to a new container**.

Prerequisites: Docker Engine running in **Linux containers** mode, Docker CLI, and permission to build images. Commands work in Linux/macOS terminals or PowerShell, as Docker commands below are shell-agnostic; use your preferred editor to create/modify the Dockerfile.

### 3.1. Create image v1

Create an empty practice directory, e.g., `container-lifecycle-lab`, and create a `Dockerfile` with:

~~~dockerfile
FROM alpine:3.21
LABEL org.example.lesson-version="v1"
CMD ["sh", "-c", "echo app-version=v1; exec sleep 3600"]
~~~

`echo` prints the version to stdout for viewing via Docker logs; `exec sleep 3600` keeps the container running long enough to observe. This is purely a mock app to clarify lifecycle behavior, not a production pattern.

From the directory containing the Dockerfile:

~~~bash
docker build -t lifecycle-demo:lab .
docker image inspect lifecycle-demo:lab --format '{{.Id}}'
docker run -d --name lifecycle-old lifecycle-demo:lab
docker logs lifecycle-old
docker ps --filter name=lifecycle-old
~~~

Initial log output:

~~~text
app-version=v1
~~~

Note down both identifiers (exact values do not matter):

~~~bash
docker inspect lifecycle-old --format 'container={{.Id}} image={{.Image}}'
docker image inspect lifecycle-demo:lab --format 'image={{.Id}}'
~~~

**Verification point:** `.Image` from `docker inspect` on the container and `.Id` from the current image both point to **image v1**. The container's `.Id` is a distinct ID identifying the container itself.

### 3.2. Write data into the old container's writable layer

Create a file directly inside the container:

~~~bash
docker exec lifecycle-old sh -c 'echo "written-in-old-container" > /tmp/lesson-state.txt'
docker exec lifecycle-old cat /tmp/lesson-state.txt
~~~

This data is written to the container filesystem, **with no volume attached**. Observe it across stop/start:

~~~bash
docker stop lifecycle-old
docker ps -a --filter name=lifecycle-old
docker start lifecycle-old
docker exec lifecycle-old cat /tmp/lesson-state.txt
docker inspect lifecycle-old --format 'container={{.Id}} image={{.Image}}'
~~~

The file still holds its contents, and the container ID and image ID remain unchanged. A new process PID runs, yet Docker did not create a new container.

You can also run:

~~~bash
docker restart lifecycle-old
docker logs --tail 10 lifecycle-old
~~~

You may see multiple `app-version=v1` lines because Docker retains prior logs and appends new output when the process restarts. Check log timestamps and container state when reading logs rather than assuming multiple lines mean multiple new containers were created.

### 3.3. Rebuild with the same tag but v2 content

Edit **only the Dockerfile** to:

~~~dockerfile
FROM alpine:3.21
LABEL org.example.lesson-version="v2"
CMD ["sh", "-c", "echo app-version=v2; exec sleep 3600"]
~~~

Rebuild with the **exact same tag name**:

~~~bash
docker build -t lifecycle-demo:lab .
docker image inspect lifecycle-demo:lab --format 'current-image={{.Id}}'
docker inspect lifecycle-old --format 'old-container-image={{.Image}}'
docker image ls
~~~

`current-image` and `old-container-image` are now **different**:

- Tag `lifecycle-demo:lab` has been updated to point to image **v2**.
- Container `lifecycle-old` still references image **v1** from which it was originally created.
- The old image may appear as **untagged/dangling** (e.g., `<none>`) after the tag moved, yet it remains referenced by the old container. Never rely on the current tag name to deduce the version of a running container.

Try restarting the old container:

~~~bash
docker restart lifecycle-old
docker logs --tail 3 lifecycle-old
docker inspect lifecycle-old --format 'old-container-image={{.Image}}'
~~~

**Expected result:** startup logs still print `app-version=v1`, `lifecycle-old`'s image ID has not changed, and `/tmp/lesson-state.txt` still exists. All of this happens even though `lifecycle-demo:lab` is now v2.

This is the core demonstration: **rebuilding an image does not update an existing container; restarting does not "switch" a container to another image**.

### 3.4. Create a new container from image v2

Now run:

~~~bash
docker run -d --name lifecycle-new lifecycle-demo:lab
docker logs lifecycle-new
docker inspect lifecycle-new --format 'container={{.Id}} image={{.Image}}'
docker image inspect lifecycle-demo:lab --format 'image={{.Id}}'
~~~

Output:

~~~text
app-version=v2
~~~

`lifecycle-new`'s image ID matches the ID currently pointed to by `lifecycle-demo:lab`. `lifecycle-new`'s container ID differs from `lifecycle-old` because it is a brand-new object.

Verify that writable-layer data **did not carry over automatically**:

~~~bash
docker exec lifecycle-new sh -c 'if [ -f /tmp/lesson-state.txt ]; then cat /tmp/lesson-state.txt; else echo "no-old-file"; fi'
docker exec lifecycle-old cat /tmp/lesson-state.txt
~~~

`lifecycle-new` prints `no-old-file`, while `lifecycle-old` can still read the old file.

### 3.5. Side-by-side comparison

| Attribute | `lifecycle-old` after `restart` | `lifecycle-new` after `run` |
|---|---|---|
| Container ID | Keeps original ID | New ID |
| Actual Image ID | v1 | v2 |
| Startup log line | `app-version=v1` | `app-version=v2` |
| File `/tmp/lesson-state.txt` | Remains from before restart | Absent |
| Container creation config | Preserved from `lifecycle-old` creation | Receives config from the new `docker run` |
| Effect of changing `lifecycle-demo:lab` tag | Does not alter old container's image | New container is created from the current tag |

Clean up only the practice containers:

~~~bash
docker rm -f lifecycle-old lifecycle-new
docker image rm lifecycle-demo:lab
~~~

Removing the final tag/image may leave the untagged v1 image in cache since it was previously in use; verify old image IDs before deleting them. **Do not run `docker system prune --volumes` just to clean up an experiment**, as it can delete data from other projects.

## 4. When to Restart vs. When to Create a New Container

Choose the command based on **what changed** and **which object must be preserved**.

| Scenario | Appropriate action | Reason |
|---|---|---|
| Container is stopped; want to resume the **same version and config** | `docker start <name>` | Reuses existing container |
| Process hung; want to stop and restart the **same version** | `docker restart <name>`, paired with log/root-cause inspection | Re-creates the process inside the old container |
| Dockerfile or app code changed and a **new image was built** | Create a **new** container from the new image | Old container stays bound to its original image ID |
| Registry image has a newer release | `docker pull` then create/recreate container from the selected image | Pulling does not swap the image of running containers |
| Changing `-p`, `-e`, startup command, or container mounts | Create a new container with updated settings | Restart reuses creation-time configuration |
| Only want to read logs or run a diagnostic check | `docker logs`, `docker exec` | No need to recreate or restart |
| Need to update persistent data | Inspect mounts/volumes, backups, and migrations | Restarting or recreating does not replace data management |

**Important exception:** if you use a bind mount to attach host source code directly, or the process hot-reloads external config/code, you may see changes without rebuilding the image. Those are runtime **data/process** changes and do not cause Docker to change the container's image ID. For reproducible deployments and supply-chain control, version artifacts/images and recreate containers on release.

## 5. Data Impact: Writable Layer, Bind Mounts, and Named Volumes

A container's writable filesystem layer lives tied to its **container ID**. Stopping and restarting does not delete that layer; **removing the container deletes the writable layer**, except for data stored in separately managed mounts.

| Data location | Stop/start/restart same container | Delete container and create a new one | Best used for |
|---|---|---|---|
| Container writable layer (e.g., unmounted `/tmp/state.txt`) | **Preserved** | **Lost** | Temporary files, reproducible cache |
| Named volume (e.g., `app-data:/data`) | Preserved | **Usually preserved** and attachable to new container | Application data needing persistence across deploys |
| Bind mount (e.g., host directory to `/app/uploads`) | Preserved | Host data remains unless deleted externally | Files shared with host, development source code |
| tmpfs mount | Exists only while mounted; not for durable storage | Gone when container stops/is removed | Sensitive temporary data that should not hit disk |

Caution: **a named volume is not a backup**. Deleting the volume, disk failure, incompatible data format upgrades, or resetting the Docker environment can destroy or corrupt data. Maintain independent backups and test restore procedures.

### 5.1. Example: switching containers while preserving a volume

Using an image with `sh`, create a volume and attach it to two containers **sequentially**, not writing concurrently:

~~~bash
docker volume create lifecycle-persist
docker run --rm -v lifecycle-persist:/data alpine:3.21 sh -c 'echo 42 > /data/counter.txt'
docker run --rm -v lifecycle-persist:/data alpine:3.21 cat /data/counter.txt
~~~

Expected output:

~~~text
42
~~~

In this example, each `docker run --rm` creates a fresh container and deletes it once finished. The data persists because both containers mounted the **same named volume**, not because Docker kept an old writable layer.

Once certain you are only using a practice volume:

~~~bash
docker volume rm lifecycle-persist
~~~

When upgrading a real database service, also plan backups, write quiescing, schema migrations, and compatible rollbacks. Never mount one database volume into two containers writing simultaneously unless the storage/database engine supports it.

## 6. Changing Startup Configuration: Does Restart Apply It?

Suppose the initial container was created as follows:

~~~bash
docker run -d --name api-old -p 127.0.0.1:8080:80 -e APP_MODE=dev nginx:alpine
~~~

Later you want to move the host port to 9090, change the environment variable to `APP_MODE=prod`, or upgrade Nginx. Parameters like `-p` and `-e` are configurations passed at **container creation time**. Running:

~~~bash
docker restart api-old
~~~

will **not change port 8080 to 9090**, will not alter `APP_MODE`, and will not pull a newer Nginx image.

To recreate with new settings:

~~~bash
docker pull nginx:alpine
docker rm -f api-old
docker run -d --name api-new -p 127.0.0.1:9090:80 -e APP_MODE=prod nginx:alpine
docker inspect api-new --format '{{.Config.Image}} {{.Image}}'
~~~

In a lab you can delete the temporary container. For real applications, **do not delete the old container before checking backups and rollback plans**: you can stage the replacement container on a different port, run healthchecks/tests, and switch traffic via your approved rollout strategy.

After testing, clean up:

~~~bash
docker rm -f api-new
~~~

The `APP_MODE` variable here merely illustrates creation-time configuration; the default `nginx:alpine` image does not use it to alter Nginx behavior.

## 7. Docker Compose: How `restart` Differs from `up`

Docker Compose manages a project comprising services, images, containers, networks, and volumes. The distinctions from the Docker CLI apply equally in Compose.

Suppose a project directory contains `Dockerfile` and `compose.yaml`:

~~~yaml
services:
  app:
    build:
      context: .
    image: lifecycle-demo:lab
    restart: unless-stopped
~~~

Using Dockerfile v1 or v2 from Section 3:

~~~bash
docker compose up -d --build
docker compose ps
docker compose images
~~~

After editing the Dockerfile from v1 to v2, distinguish:

| Compose command | Effect | Uses the new image? |
|---|---|---|
| `docker compose restart app` | Stops and restarts the service's **existing container** | **No**; does not apply new image/config |
| `docker compose build app` | Builds the service image from the Dockerfile | **Build only**; does not replace running containers yet |
| `docker compose up -d --build app` | Builds the image then reconciles the service with current config and image; can **recreate containers** when image/config changes | **Yes**, when Compose detects changes and recreates |
| `docker compose up -d --force-recreate app` | Forces **recreating** the container even when config/image didn't change | Uses whichever image is currently configured at creation time; **does not auto-pull/build** unless requested |
| `docker compose pull app` | Pulls the registry image for a service | **Pull only**; does not replace running containers yet |
| `docker compose down` | Stops and removes project containers/networks | Next `up` creates new containers; named volumes are kept by default |
| `docker compose down --volumes` | Same as `down` plus deletes volumes in scope | **Risk of data loss** if volumes hold important data |

In the sample Compose file above, the service defines `build:`, so `docker compose up --build` builds before starting. If a project only specifies `image: registry/app:version` with no `build:`, the standard flow is **selecting/pulling the target image** and running `docker compose up -d` to update containers to the chosen version.

### 7.1. Difference between restart policies and version deployment

`restart: unless-stopped` in Compose is a **policy instructing Docker Engine to restart containers under certain stop conditions**, not a command to fetch a new image. For example, if a container crashes and restarts per policy, it **still uses its creation-time image ID**.

To apply security patches in libraries, base images, or application code, move the patched image through build/pull and **create/recreate containers** from the new image. A restart policy will never patch vulnerabilities inside an old image.

### 7.2. Example verified Compose update workflow

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 app
~~~

If the Dockerfile has `echo app-version=v2` from the lab, the new container's logs will print `app-version=v2`. Verify the actual container and image:

~~~bash
docker compose ps -q app
docker compose images
~~~

You can grab the container ID with `docker compose ps -q app` and run `docker inspect <id> --format '{{.Image}}'` to match it against the new image ID.

Clean up lab resources:

~~~bash
docker compose down
~~~

If volumes hold data, **do not carelessly add `--volumes`**. In production systems, workflows also require explicit artifact versioning, healthchecks, rollout/rollback procedures, and backups aligned with availability targets.

## 8. How to Tell Whether a Container Runs an Old or New Image

Looking only at `docker ps` and tag names can mislead you. The `IMAGE` column normally displays **the image name specified when the container was created**, while that same tag may already point to a different image.

Useful verification commands:

~~~bash
docker ps -a
docker inspect <container> --format 'container={{.Id}} image-id={{.Image}}'
docker inspect <container> --format 'image-ref-at-create={{.Config.Image}}'
docker image inspect <image:tag> --format 'current-image-id={{.Id}}'
docker logs --tail 50 <container>
~~~

Where:

- `.Id` in `docker inspect <container>` is the **container ID**.
- `.Image` in `docker inspect <container>` is the **actual image ID used by the container**.
- `.Config.Image` may be the **reference name** supplied at container creation, such as `lifecycle-demo:lab`; it does not guarantee the current tag still points to that same image.
- `.Id` in `docker image inspect <image:tag>` is the **image ID currently assigned to that tag**.

**How to verify:** compare the **container's image ID** against the **expected tag's image ID**. If they differ, the container was created from a different image than the one the tag currently references. That may be intentional when keeping an older instance around, yet it is an important red flag if you thought you deployed the new version.

When certainty about registry content is required, tags like `stable` or `latest` are not immutable identifiers. You can deploy by digest:

~~~text
registry.example.org/team/app@sha256:<verified-digest>
~~~

This string merely illustrates syntax and is **not a runnable digest**. Use real digests fetched from your registry and verified for your CPU architecture/environment; Docker's local image ID and the registry manifest digest are related concepts yet **are not automatically identical strings**.

## 9. Safe Operations When Replacing Containers

### 9.1. Updating does not mean stopping and deleting immediately

In development, `docker rm -f` is convenient for quick experiments. On user-facing systems, replacing containers requires considering:

1. **Release artifacts:** build/pull the new image from trusted sources, check dependencies and vulnerabilities, and record version tags/digests for rollback.
2. **Data:** identify where data lives (container, volumes, or external services); back up before potentially incompatible changes.
3. **Service availability:** stage the new container, verify healthcheck readiness, test network reachability, and shift traffic via an approved method.
4. **Resources:** define CPU/RAM limits, volume capacity, connection counts, and startup time; configure the new container appropriately.
5. **Configuration and secrets:** supply env vars, mounts, networks, and secrets through controlled deployment mechanisms; keep secrets out of Dockerfiles/images.
6. **Observability and rollback:** watch logs, health, error rates, and latency post-update; if broken, revert to the previous image/config version **if data remains compatible**.

On a single Docker host with a fixed host port, two containers cannot simultaneously bind the same host port by default. Use a reverse proxy/load balancer, alternate ports, or an orchestrator to minimize downtime. `docker compose up` on a single host manages services but **does not inherently guarantee zero downtime**.

### 9.2. Which changes persist across a restart?

- **Container ID, image ID, name, mounts, creation network/config:** normally preserved across restart.
- **Files in the container writable layer:** preserved across restart; lost when the container is removed.
- **Process environment variables:** re-supplied from the container's stored config at start; editing `.env` on the host does not automatically update an old container.
- **Processes and open connections:** terminated/reinitialized; network connections or in-memory state may be lost.
- **Volumes:** data follows the volume's lifecycle; remounting into a new container must be declared properly.
- **Logs:** may persist across restarts of the same container depending on logging driver and log policies; once a container is removed, do not assume its logs remain available for investigation.

In practice, applications must support graceful shutdown, retries/reconnects, readiness checks, and idempotency so restarts or recreates do not trigger cascading failures.

## 10. Common Errors and Verification

| Symptom | Common cause | Verification and resolution |
|---|---|---|
| Rebuilt image yet container still runs old code | Only ran `docker restart` on the old container | Compare image IDs; create a new container or run `docker compose up --build` |
| `docker run --name web ...` reports name conflict | Container named `web` still exists, even if stopped | Run `docker ps -a`; choose `start`, rename, or remove after backing up |
| `docker start web` reports no such container | Container was removed or targeting wrong Engine/context | Check `docker ps -a`, `docker context ls`; recreate from image if needed |
| `docker run` still uses an old image | Local tag was not pulled/built, or using an ambiguous tag | Run `docker image inspect`, `docker pull`/`docker build`; consider `--pull=always` and digests |
| `docker compose restart` ignores edited `.env`/`compose.yaml` | Restart does not recreate containers | Run `docker compose config` then `docker compose up -d` to sync configuration |
| Created new container yet lost data | Data was written inside the old container's writable layer | Check mounts/volumes and backups; lost files cannot be recovered by starting |
| Created new container yet old port is unreachable | New container has different `ports`, host port conflict, or app not ready | Check `docker ps`, `docker port`, logs, readiness; verify host address and container port |
| Container ID changed after Compose update | Compose recreated the service container | Expected behavior upon recreate; verify correct image and volumes |
| Container keeps exiting and restarting | Restart policy active; main process errors | Check `docker ps -a`, `docker logs`, exit code in `docker inspect`; fix app root cause |
| Rollback after new release still fails | Data/schema was altered or old artifact is missing | Need the old image by exact digest plus compatible backup/migration strategy |

When diagnosing, ask in order: **which Docker Engine am I connected to → which container ID is running → which image ID is the container using → which image does the tag currently point to → where does the data live → which operation actually ran**. This sequence cleanly separates image, container, configuration, and data issues.

## 11. Comprehensive Exercise and Completion Criteria

**Prompt:** a service built from a Dockerfile is running v1. A deployer updates the code to v2 and runs `docker restart`, yet the API still returns v1. Explain the cause, fix the deployment workflow, and prove that data needing retention is not lost.

Suggested practice sequence:

1. Use the Section 3 lab to build `lifecycle-demo:lab` v1, run `lifecycle-old`, and write a file under `/tmp`.
2. Record the container ID, image ID, and v1 log output before restarting.
3. Update the Dockerfile to v2, rebuild with the **same tag**, and compare the tag's image ID with the old container's image ID.
4. Restart the old container; confirm logs still show v1, container ID is unchanged, and the file in the writable layer remains.
5. Create `lifecycle-new` from the v2 tag; confirm v2 logs, a different container ID, and that the old writable-layer file does not appear automatically.
6. Repeat the data scenario using a **named volume**; run two sequential containers mounting the same volume to read preserved data.
7. If using Compose, try `docker compose restart` vs. `docker compose up --build`; compare container/image IDs before and after.
8. Outline an update workflow incorporating healthchecks, backups, pinned images, and compatible rollback.

Self-assessment questions:

- **Once an `app:latest` tag is updated, does a running container automatically switch to the new image?** No. The container stays bound to its creation-time image ID.
- **Why are `docker start` and `docker restart` not considered deploying a new release?** They operate on an existing container; they do not instantiate a container from a new image.
- **Why does `docker run` with the same name after `docker rm` sometimes lose application data?** Because the new container gets a fresh writable layer; unpersisted data inside the old container disappeared with it.
- **Why does `docker compose up --force-recreate` not always mean a version upgrade?** Because it only forces recreating containers; the underlying image may still be old unless rebuilt, pulled, or updated.
- **What should you inspect to confirm which version is actually running?** Container ID, `.Image` ID in `docker inspect`, the tag's image ID, and app/health/log indicators—not just the displayed tag name.
- **Why is replacing containers part of supply-chain security?** Patches in a new image do not apply to an old container via restart; deployments must select the verified new artifact and recreate the workload.

Mastering the boundary between **restarting a container object**, **creating a new container**, and **updating an image reference** leads to sound decisions in both development and operations. From there, BuildKit, Compose, volumes, resource management, and security patching all rest on a clear principle: **to change the running application image you must deploy a container from the new image, while persistent data must be managed independently of containers**.
