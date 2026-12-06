# Avoiding Reliance on Manual Changes Inside Running Containers

## Objectives and Context

In the **Runtime Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, Docker Engine, images, containers, Dockerfile, BuildKit, and Compose help us package and run applications. A frequent post-deployment problem is an application that only works after someone runs `docker exec` to edit files, install packages, change permissions, or copy new code straight into a running container. Unless those actions are captured in official configuration or builds, the system can break on the very next deployment.

The Docker module also requires resource governance, supply chain security, and operational troubleshooting. Meeting those requirements means every container must be reproducible from **managed images, configuration, and data sources**, rather than depending on ad-hoc operational history on one particular instance.

After this lesson, learners will be able to:

1. Distinguish images, writable layers, named volumes, bind mounts, and runtime configuration.
2. Explain why editing files via `docker exec`, installing packages at runtime, or using `docker cp` causes **configuration drift**.
3. Distinguish container state after `docker restart` vs. after deleting and recreating a container.
4. Choose the right management source for application code, dependencies, runtime parameters, secrets, and persistent data.
5. Convert a manual hotfix into Dockerfile/Compose definitions that can be built, tested, redeployed, and rolled back.
6. Gather debugging evidence without turning temporary changes into operational dependencies.

> **Principle:** If deleting the current container and creating a new one from the same release artifact, declared configuration, and designated storage fails to produce equivalent behavior, the deployment workflow is missing critical state.

## 1. Why Can a Container Diverge from Its Image?

An image consists of filesystem layers created during the build. When Docker Engine starts a container, it typically provides a dedicated **writable layer** for processes inside the container to write files. Certain paths can also be mounted from outside, such as Docker volumes or host directories.

```mermaid
flowchart TB
    SRC["Git / Dockerfile / lockfile"] --> BUILD["docker build / BuildKit"]
    BUILD --> IMG["Digest-managed image"]
    IMG --> A["Container A"]
    IMG --> B["Newly created Container B"]
    A --> WA["Writable layer A<br/>contains manual edits"]
    B --> WB["Writable layer B<br/>starts clean from image"]
    CONFIG["Compose / runtime config"] --> A
    CONFIG --> B
    STORE["Named volume / external storage"] --> A
    STORE --> B
```

Directly editing `/etc/app/config.yml` or `/app/server.js` normally lands in the writable layer **when that path is not mounted**. It never updates the Dockerfile, registry image, Git, or Compose configuration.

| Operation | Container ID | Existing writable layer | Effect on manual edits |
| --- | --- | --- | --- |
| `docker stop` then `docker start` | Preserved | Preserved | Edited files usually remain |
| `docker restart` | Preserved | Preserved | Edited files usually remain |
| `docker rm` then `docker run` again | New ID | Created fresh from image | Manual edits in old writable layer are lost |
| `docker compose up` requiring recreate | New ID for recreated service | Created fresh from image | Manual edits in old writable layer are lost |
| Running a replica on another host | New instance | Lacks prior writable layer | Edits on previous container do not carry over |

Consequently, claiming "changes inside a container vanish immediately on restart" is **inaccurate**: restarting the same container generally keeps its writable layer. They vanish when the container is **deleted and recreated**. If a file lives on a volume or bind mount, changes can survive recreation; in that case, manage the external storage state carefully.

### 1.1. What is configuration drift?

**Configuration drift** occurs when an instance's live state diverges from what is described by source control, release artifacts, and managed deployment configuration. For example, two containers share the same image tag, yet the first had `curl` manually installed, a port edited in a config file, and a directory `chown`ed. The second container lacks those manual edits. The system appears to work on the first host yet cannot be reproduced on the second.

Drift harms:

- **Reproducibility:** environments cannot be rebuilt purely from images and manifests.
- **Deployments and rollbacks:** a new release silently wipes out hotfixes, or rolling back fails to restore a vetted configuration.
- **Security:** packages installed outside pipelines bypass version pinning, SBOMs, vulnerability scans, and permission reviews.
- **Incident response:** no audit trail showing who changed what, when, or why.
- **Availability:** host loss or container recreation destroys prerequisites needed for the app to run.

## 2. Experiment: Editing a File Inside a Running Container

Run on a **learning Docker Engine** capable of pulling `nginx:stable-alpine`. Container names `rc10-*` and loopback port 18080 are for this example; verify they are unused before running.

```bash
# Create container from Nginx image.
docker run -d --name rc10-drift \
  -p 127.0.0.1:18080:80 nginx:stable-alpine

# Observe default page.
curl -fsS http://127.0.0.1:18080/ | head

# Edit HTML directly inside container's writable layer.
docker exec rc10-drift sh -c \
  'printf "%s\n" "<h1>MANUAL HOTFIX</h1>" > /usr/share/nginx/html/index.html'
curl -fsS http://127.0.0.1:18080/

# Docker tracks changed files in the writable layer.
docker diff rc10-drift

# Restart the SAME container: the hotfix remains.
docker restart rc10-drift
curl -fsS http://127.0.0.1:18080/

# Remove and create a NEW container from the existing image.
docker stop rc10-drift
docker rm rc10-drift
docker run -d --name rc10-drift \
  -p 127.0.0.1:18080:80 nginx:stable-alpine
curl -fsS http://127.0.0.1:18080/ | head

# Clean up demo container afterward.
docker stop rc10-drift
docker rm rc10-drift
```

Expected behavior: after `docker exec` and `docker restart`, the page serves `MANUAL HOTFIX`. After `docker rm` and recreation, Nginx reverts to content from the image. That manual edit never became part of the image.

The `stable-alpine` tag can be updated over time. In a short exercise, both runs use the same local image; in real deployments, compare **image IDs/digests**, because the same tag can point to different contents at different times.

### 2.1. Inspecting containers without confusing them with images

```bash
docker ps -a
docker inspect --format '{{.Image}}' <container-id>
docker inspect --format '{{json .Mounts}}' <container-id>
docker diff <container-id>
docker image inspect <image:tag>
```

`docker diff` lists filesystem changes in the writable layer; it **does not report changes inside named volumes or bind mounts**. `docker image inspect` describes the image and does not prove a container's writable layer matches image contents.

Before running impactful commands, confirm your Docker context and target host:

```bash
docker context show
docker info --format '{{.Name}}'
```

Your CLI may point to a remote daemon via a context or `DOCKER_HOST`; running commands in your local terminal does not guarantee you are targeting the intended host.

## 3. Manual Edits That Commonly Create Hidden Dependencies

| Action | What might it patch temporarily? | Future risk | Where to fix properly |
| --- | --- | --- | --- |
| `apk add`/`apt install` at runtime | Adds a missing binary | New containers lack the package | Dockerfile and dependency manifests |
| Editing `/etc/app/config.yml` via shell | Changes one instance's config | Lost on next deployment | Managed config files / Compose |
| `export APP_MODE=prod` inside `docker exec` | Sets variable for debug shell | Does not change PID 1's environment | Declare env at container creation |
| `docker cp hotfix.jar container:/app/` | Quick artifact drop-in | Artifact disappears on recreate | Update source, build a new image |
| `chmod` or `chown` | One-time permission fix | Lost or accidentally alters host mounts | Dockerfile, UID/GID, and storage permissions |
| Editing Nginx config and reloading | Applies new rule to live instance | Other replicas/instances remain stale | Git/config management and rollout |
| Writing database files to writable layer | Lets app store data temporarily | Deleting container wipes the only copy | Volumes, databases, and backups |
| Saving tokens to a file inside container | App reaches upstream service | Hard to rotate, risks secret exposure | Secret provider with least privilege |

### 3.1. `docker exec` starts a new process; it does not alter the main process's environment

The command below sets the variable solely for the `env` process launched by `docker exec`:

```bash
docker exec -e APP_FEATURE=enabled <container-id> env
```

It does not inject variables into the already-running main application process. Similarly, `export APP_FEATURE=enabled` inside a debug shell does not alter PID 1's environment. To apply runtime configuration, pass variables at process/container creation and recreate the workload via supported workflows.

`docker compose restart` restarts existing containers and **does not apply edits in `compose.yaml`**, such as new environment variables. Normally run `docker compose up -d` so Compose reconciles configuration and recreates services when needed.

### 3.2. `docker commit` is a snapshot tool, not an auditable build source

```bash
# Syntax illustration only; never use as a standard release workflow.
docker commit <container-id> local/debug-snapshot:incident-123
```

`docker commit` builds an image from committable container filesystem changes, yet **excludes data inside mounted volumes**. Nor does it generate a Dockerfile explaining why packages were installed, which build commands ran, where dependencies came from, or how it was tested. Committed images can also accidentally bake in secrets written to the writable layer.

During incident investigations, a snapshot can help if handled as a time-limited sensitive artifact. Long-term, trace the change back, update source/Dockerfile/config, build through your pipeline, and deploy a verified release.

## 4. Categorizing Each Type of State Properly

Operationally, not everything belongs inside an image. Each category of information belongs in an appropriate source of truth.

| State category | Management source | Principle |
| --- | --- | --- |
| Source code, binaries, libraries | Git, Dockerfile, BuildKit, images, and registries | Packaged inside verified artifacts |
| Startup command, ports, user, CPU/RAM, networks | Dockerfile, Compose/orchestrator | Declared at container creation; changes tracked |
| Non-sensitive app configuration | Env, config files, Compose `configs` | Managed per environment and versioned |
| Passwords, tokens, private keys | Secret managers, Compose secrets with access controls | Provisioned on demand with rotation procedures |
| Databases, uploads, business data | Named volumes, external storage, databases | Backed up, restore-tested, permission-controlled |
| Temporary files, regenerable caches | Writable layer, `tmpfs`, or cache volumes | Designed to tolerate loss on recreate |
| Logs, traces, crash dumps | Log collectors, metrics, artifact storage | Shipped externally before containers are removed |

### 4.1. Dependencies belong in the build step

If a Python application genuinely needs `ffmpeg` at runtime, instead of running `docker exec apt install ffmpeg` every launch, put the dependency into the Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```

This is an illustrative example assuming the project has `requirements.txt` and `main.py`. In production, pin dependencies, verify base images, run as an unprivileged user, scan for vulnerabilities, and apply security updates. The benefit of a Dockerfile is that **every container from that build gets identical image dependencies** without operators installing anything manually at runtime.

For supply chain integrity, pin base images by verified digest, lock library versions, generate SBOMs, and record build provenance. Installing packages inside live containers bypasses most of those safeguards.

### 4.2. Runtime parameters must be declared

Example for an illustrative application image reading `APP_MODE` and listening on `8080`:

```bash
docker run -d --name api-demo \
  -e APP_MODE=production \
  --memory=512m --cpus=1 \
  -p 127.0.0.1:18080:8080 \
  example/api:1.0.0
```

Environment variables, port mappings, mounts, and many other properties are fixed at container **creation**. `docker update` allows tuning only select resource limits and policies; there is no general command to swap an existing container's image, environment variables, or port bindings. Changing those attributes normally requires recreating the container from the updated configuration.

Declare these in Compose or managed deployment manifests instead of relying on someone's terminal command history.

### 4.3. Configuration files, mounts, and application lifecycle

- **Baking files into the image:** fits configuration tightly coupled to a release and identical across all instances.
- **Read-only bind mounts:** fits host-managed configuration sources, though it ties deployment to host file existence and permissions.
- **Compose `configs`:** provides declarative service config. In local Compose, `file:` configs come from the host; it is not automatically a centralized config server.
- **Named volumes:** fits data that must outlive container deletion; not a default place to keep unversioned code patches or ad-hoc config edits.
- **`tmpfs`:** suits scratch files and transient data needing no durability.

Mounting a volume over a path that already has files in the image can mask image contents while mounted. For empty volumes, Docker applies initialization copy rules depending on mount options; never treat that behavior as a migration or versioning tool for business data.

## 5. Turning a Manual Fix into a Reproducible Build

In the Nginx experiment, instead of using `docker exec` to write HTML, manage the page content alongside the Dockerfile in a source directory.

### 5.1. Project structure

```text
runtime-config-demo/
├── Dockerfile
├── compose.yaml
└── site/
    └── index.html
```

**`site/index.html`:**

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Managed release</title></head>
  <body><h1>Trang được tạo từ source</h1></body>
</html>
```

**`Dockerfile`:**

```dockerfile
FROM nginx:stable-alpine
COPY site/index.html /usr/share/nginx/html/index.html
```

**`compose.yaml`:**

```yaml
services:
  web:
    build:
      context: .
    image: local/runtime-config-demo:1.0
    ports:
      - "127.0.0.1:18081:80"
    restart: unless-stopped
```

Here `COPY` bakes the file into **the image at build time**. `build` defines the build source, `image` names the artifact, and `ports` and `restart` declare how the container is created. In production, separate build pipelines from deployment pipelines: CI builds, tests, scans, and publishes a digest-identified image; runtime environments deploy that approved artifact.

### 5.2. Build, deploy, update, and recreate

Run from `runtime-config-demo/`:

```bash
docker compose config
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18081/
```

The output serves the page **"Trang được tạo từ source"**. When content needs updating, edit `site/index.html`, commit via Git, and run:

```bash
docker compose up -d --build --force-recreate web
curl -fsS http://127.0.0.1:18081/
```

`--build` triggers a build before starting; `--force-recreate` clearly demonstrates creating a fresh container even when Compose detects no service-spec changes. For production services, evaluate downtime and choose an appropriate rollout strategy instead of unconditionally forcing recreation.

After practice:

```bash
docker compose down
```

With this pattern, no volume is needed for HTML because content is managed inside the image. `docker compose down` removes the project's containers and networks per Compose rules; by default it preserves named volumes. Never add `-v` when tearing down a project holding important data without assessing impact.

### 5.3. Why does `restart` not apply new configuration?

Suppose Compose contains:

```yaml
services:
  worker:
    image: example/worker:1.0
    environment:
      LOG_LEVEL: info
```

Change `LOG_LEVEL: info` to `LOG_LEVEL: debug` and run:

```bash
docker compose restart worker
```

This restarts the **old container** without picking up the updated `compose.yaml` settings. The standard way to apply the new declared state is:

```bash
docker compose config
docker compose up -d worker
```

Compose inspects configuration and image to decide whether recreating the container is needed. To verify recreation explicitly in testing, use `--force-recreate`. Avoid `--no-deps` if service dependencies are not yet ready. For base application environment variables, creating a new container with the updated values is normally mandatory.

### 5.4. Releasing by digest instead of hotfixing each replica

An image can carry multiple tags, and a tag can change what it points to. Reliable releases record the **exact digest**, tied to a commit, dependency set, and deployed configuration. Across multi-host rollouts:

1. Build a single artifact from approved source.
2. Run tests and security checks; record SBOM/provenance where required.
3. Push the image to a registry with controlled access.
4. Deploy the exact same digest across all hosts/replicas.
5. Verify live health, logs, metrics, and business behavior.
6. Roll back image and config per release, with dedicated workflows for database migrations.

Never run `docker exec` and install packages manually per replica to "sync" them, because no official source of truth reflects the final state.

## 6. Per-Environment Configuration and Protecting Secrets

An application can run the same image in development, staging, and production while receiving **different configuration values** when containers are created. Given an illustrative API image reading `APP_MODE`, `LOG_LEVEL`, and `DB_PASSWORD_FILE`, Compose can declare:

```yaml
# compose.yaml - replace illustrative image with a real image
services:
  api:
    image: example/api:1.0.0
    environment:
      APP_MODE: ${APP_MODE:-production}
      LOG_LEVEL: ${LOG_LEVEL:-info}
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - appdata:/var/lib/myapp
    restart: unless-stopped

volumes:
  appdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In this example:

- `${APP_MODE:-production}` uses **Compose variable interpolation**. Values can come from shell environment or `.env` used by Compose; Compose creates the container with resolved values.
- `DB_PASSWORD_FILE` is a convention **the specific application must support**. Docker Engine does not automatically interpret every `_FILE`-suffixed variable.
- `secrets` exposes a file inside the container at `/run/secrets/db_password`; in local Compose, the source file lives on the host. This mechanism alone does not equal a centralized encrypted secret manager.
- `appdata` keeps state separate from the container's writable layer, though a volume does not provide automatic backups or replication.
- Never commit `./secrets/db_password.txt` or place raw passwords in `environment`; restrict file permissions and manage lifetimes and rotation workflows.

After updating environment values in managed configuration, validate Compose and recreate the service safely:

```bash
docker compose config
docker compose up -d api
```

**Watch out for outputs:** `docker compose config` can display sensitive environment values in some setups; never paste full outputs into public CI logs. `docker inspect` can also reveal env values to anyone allowed to query the Docker daemon. Secrets can leak via app logs, command lines, and artifacts as well, so enforce safeguards across every layer.

### 6.1. Does updating a bind mount automatically reload the application?

There is no universal guarantee. A bind-mounted file can change on the host and become visible inside the container, yet the app may read configuration **only once at startup**. Nginx supports validating config and reloading through its own mechanism; other apps may use `SIGHUP`, an HTTP management endpoint, or require a restart.

The proper workflow is **update managed config source → validate → controlled reload/rollout → verify behavior**. Being able to edit a live file does not mean anyone should bypass review and version control.

## 7. Stateful Data and Write Permissions

Do not confuse "do not edit files manually inside containers" with "applications cannot write data." Many apps must write databases, uploads, sessions, or caches. They need **proper storage** whose lifecycle is decoupled from containers.

| Write path | What happens on recreate? | Appropriate use |
| --- | --- | --- |
| Writable layer | Lost with old container | Disposable temporary files |
| Named volume | Data generally stays on that host/storage | Databases, uploads, data that must persist |
| Bind mount | Files remain on the corresponding host | Managed host config or host data |
| `tmpfs` | Temporary data lost on unmount/stop | Ephemeral scratch space or short-lived data |
| External DB/storage | Persists per that service's guarantees | Multi-instance data, RPO/RTO requirements |

Surviving recreation does not equal having backups. Define RPO/RTO, store independent backups, enforce access controls, and test restores regularly. If an operator corrupts data inside a volume, recreating the container **does not revert** that data.

### 7.1. When running with a read-only root filesystem

Settings like `--read-only` or `read_only: true` make ad-hoc file/package edits on the root filesystem fail outside explicitly mounted writable areas. This is a useful hardening layer. If the app needs temporary scratch space, mount `tmpfs` or a dedicated volume at the exact writable path rather than disabling hardening to keep installing packages manually:

```yaml
services:
  worker:
    image: example/worker:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,size=64m
```

This example works only if the `worker` image does not need to write to any other paths. Test under load and watch for permission/disk errors; not all images support read-only root filesystems.

### 7.2. Running `chown` on a volume can affect the host

If a path is a bind mount or named volume, running `chown -R` inside a rootful container can alter file ownership on external storage. **That side effect can persist even after the container is removed.** Before fixing permission errors, check the app's UID/GID, Dockerfile `USER`, host permissions, user namespace/rootless settings, and how ownership is initialized. Use a narrowly scoped permission-migration script when needed instead of `chmod 777` or running the entire application as root.

## 8. Turning an Emergency Hotfix into an Official Fix

During an active incident, operators sometimes must intervene directly to restore service temporarily. When organizational policy permits, treat it strictly as a **time-bounded** emergency mitigation, then codify it as a verifiable change.

```mermaid
flowchart TD
    A["Detect failure, apply temporary fix"] --> B["Record host/context, ID,<br/>image digest, and actions"]
    B --> C["Identify root cause"]
    C --> D["Update source, Dockerfile,<br/>Compose, or secret provider"]
    D --> E["Review, build, test,<br/>scan, and release image"]
    E --> F["Recreate container from new release"]
    F --> G{"Verify business behavior<br/>and data"}
    G -- "Pass" --> H["Close incident and monitor"]
    G -- "Fail" --> I["Controlled rollback<br/>and investigate further"]
```

Operational steps:

1. **Record current state:** timestamp, host, Docker context, container ID, image digest, mounts, reason for change, operator, and command outputs.
2. **Pinpoint exact drift:** use `docker diff` for the writable layer, compare mounted files against config sources, and inspect env/service specs and logs.
3. **Classify the change:** dependency/code → build; env/mount/resource → Compose/orchestrator; secret → secret manager; data → DB/storage and migrations.
4. **Produce a controlled fix:** add regression tests, review code/config, check security impact.
5. **Release:** create new image and configuration, recording digest and required evidence.
6. **Test clean recreation:** deploy to test/staging; run **zero** manual fix commands after the container starts.
7. **Deploy and prepare rollback:** monitor functionality, logs, metrics, errors, resources, and verify ability to revert to the prior release if needed.

**Limitation:** rolling back images/config cannot automatically undo an incompatible data migration or accidental database deletion. Data changes require dedicated migration, backup, and recovery plans.

## 9. Observing and Debugging Without Introducing New Dependencies

`docker exec` is a valid diagnostic tool. The distinction is **inspecting state** vs. **modifying state without capturing it in deployment sources**.

```bash
docker ps -a
docker logs --since=15m <container-id>
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' <container-id>
docker inspect --format '{{.Image}}' <container-id>
docker inspect --format '{{json .Mounts}}' <container-id>
docker diff <container-id>
docker stats --no-stream
docker compose ps
docker compose logs --tail=100
```

These commands are useful for observation. `docker inspect` and logs can contain sensitive values; redact secrets before sharing. A distroless image may lack a shell, `cat`, or package manager; that is an intentional image design choice, not a Docker defect.

If you need to preserve a debug file before replacing a container:

```bash
# Run only when the file actually exists and copying it is authorized.
docker cp <container-id>:/tmp/trace.txt ./trace.txt
```

The destination file lands on **the machine running the Docker CLI**. Verify read permissions, sensitive data handling, and retention for artifacts. For containers run with `--rm`, once the process exits the container may already be deleted; extract logs/artifacts **beforehand**.

Well-instrumented applications emit stdout/stderr logs, metrics, traces, and artifacts to managed sinks, enabling investigation even after containers are recreated or hosts are replaced.

## 10. Common Scenarios

| Scenario | Fragile workaround | Reproducible approach |
| --- | --- | --- |
| Production lacks a system library | `docker exec -u 0 ... apt install` on each replica | Update Dockerfile, test, build, and roll out image |
| API points to wrong database URL | Shell into container and edit config file | Update Compose/config source, recreate service |
| Replica A works, replica B fails | Copy files between containers | Compare digests/env/mounts, fix shared source of truth |
| Nginx needs a new reverse proxy rule | Edit `default.conf` directly in container | Manage file in Git/config, validate, reload/rollout |
| Cannot write to a volume | `chmod 777` or run as root | Fix UID/GID, storage permissions, and user namespace |
| Certificate expired | `docker cp` private key into one container | Issue/rotate from managed secret provider |
| Job works only after manually installing utilities | `apk add` before every run | Add genuinely required dependencies to the image |
| Investigating a hard-to-reproduce bug | Keep a hotfixed container alive forever | Collect logs/traces/artifacts, use time-boxed debug environments |

### Case study: same image tag, different behavior across two hosts

Two hosts are configured to run the same image tag for a document-processing service. On Host A, an operator previously used `docker exec` to install a PDF tool and edit a YAML file. Host B was freshly recreated and fails because that tool is missing.

To resolve properly, the team must:

1. Verify actual **image digests** on each host, since the tag may now point to different builds.
2. Compare runtime settings, networks, env, mounts, secrets, permissions, and resource limits.
3. Inspect `docker diff` and operational history on Host A to identify the drift.
4. Move the required tool into the Dockerfile and the YAML into managed configuration.
5. Build a new image, deploy the exact digest to both hosts, and run functional tests.

Only when **both run cleanly after recreation** without extra manual commands does the team have proof that hidden dependencies are gone. A container's `running` status alone never proves business functionality works.

## 11. Practice Lab with Verification Criteria

**Environment:** Learning Docker Engine and Compose V2 capable of pulling `nginx:stable-alpine`. Never run on a production daemon; check demo names and ports first.

### Part A — Demonstrate drift

1. Run `rc10-drift` as in Section 2 and record the initial HTTP response.
2. Edit the HTML file via `docker exec`, inspect `docker diff`, and verify the updated page.
3. Run `docker restart` and confirm the manual edit persists.
4. Run `docker stop`/`docker rm`/`docker run` to recreate; confirm the hotfix disappears.
5. Explain why these observations differ between `restart` and `recreate`.

### Part B — Move changes into Dockerfile and Compose

1. Create the exact three files `site/index.html`, `Dockerfile`, and `compose.yaml` from Section 5.
2. Run `docker compose config`, `docker compose up -d --build`, and query `127.0.0.1:18081`.
3. Update the HTML heading in source, then run `docker compose up -d --build --force-recreate web`.
4. Confirm the new container serves the declared content without using `docker exec` to edit files.
5. Tear down the demo project with `docker compose down`.

### Part C — Design a fix for a hypothetical production issue

A Java application needs an extra system library and currently runs only after an operator enters each container to install it manually. Answer:

- Which Dockerfile stage should install the dependency, and can build-only tools be omitted from the runtime stage?
- Which versions must be pinned to reproduce the exact artifact a month later?
- Which evidence should the pipeline store: tests, scans, digests, logs, and release timestamps?
- How should environment settings and secrets be supplied without copying them manually into containers?
- Which verification proves the new release works after all containers are recreated?

### Self-Assessment Table

| Topic | Passing evidence |
| --- | --- |
| Understand writable layer | Manual edit survives restart, vanishes on recreate |
| Detect drift | Captured `docker diff`, inspect, digest, and config source |
| Repeatable build | Fix resides in managed source/Dockerfile |
| Declarative deployment | Compose rebuilds/recreates service with no hotfix |
| Data management | Cleanly separates image, config, secrets, volumes, and backups |
| Recovery | Has test, rollout, rollback, and log/artifact collection strategy |

## 12. Practical Conclusion

Manual changes inside containers can assist incident investigation and emergency recovery, yet should never become a **required step** for a service to function. For anything meant to last, put both the cause and fix into the right source of truth: source/Dockerfile/build artifacts, Compose/runtime config, secret providers, or durable storage.

The gold standard is creating a fresh container from **published image digest, configuration, permissions, and data sources**, then verifying the application works without running a single corrective `docker exec` command. That is the foundation for repeatable deployments, resource governance, supply chain security, and reliable recovery whenever a host or container is replaced.

## References

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/) and [Volumes](https://docs.docker.com/engine/storage/volumes/): writable layers, volumes, and data lifecycle.
- [Docker Docs — `docker container exec`](https://docs.docker.com/reference/cli/docker/container/exec/): processes launched via `exec` and environment options.
- [Docker Docs — `docker container diff`](https://docs.docker.com/reference/cli/docker/container/diff/): inspecting filesystem changes in containers.
- [Docker Docs — `docker container cp`](https://docs.docker.com/reference/cli/docker/container/cp/) and [`docker container commit`](https://docs.docker.com/reference/cli/docker/container/commit/): copying, committing, and limits of debugging tools.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) and [Build best practices](https://docs.docker.com/build/building/best-practices/): declaring dependencies and building verifiable images.
- [Docker Docs — Compose `up`](https://docs.docker.com/reference/cli/docker/compose/up/) and [Compose `restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): applying configuration, recreating, and restarting.
- [Docker Docs — Environment variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/), [Compose configs](https://docs.docker.com/compose/how-tos/use-configs/), and [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): per-environment configuration and secrets.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) and [Build secrets](https://docs.docker.com/build/building/secrets/): separating build/runtime stages and protecting build-time secrets.
