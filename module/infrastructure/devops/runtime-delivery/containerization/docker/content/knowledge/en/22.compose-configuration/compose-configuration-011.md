# Attribute Support Depends on the Execution Platform

## Learning Objectives

After this lesson, you can:

- Explain why a `compose.yaml` file conforming to the **Compose Specification** can still trigger warnings, be rejected, or fail to produce the expected behavior on a specific execution platform.
- Distinguish between the **specification**, **Docker Compose CLI version**, **Docker Engine/daemon**, **operating system and CPU architecture**, **drivers/plugins**, and **deployment backends** such as local Docker Engine or Docker Swarm.
- Recognize attribute groups that commonly vary across environments: `build`, `deploy`, `develop`/Compose Watch, `platform`, `gpus`, `devices`, `network_mode`, `volumes`, `secrets`, `configs`, `sysctls`, and resource limits.
- Explain why `version: "3.8"` in modern Compose files **does not lock the feature set** and does not guarantee runtime support for the attributes described in the file.
- Use `docker compose version`, `docker version`, `docker info`, `docker context show`, `docker compose config`, and `docker inspect` to evaluate configurations **on the exact target environment**.
- Design a minimal shared configuration, platform-specific overrides, `profiles`, and pre-deployment difference checks.
- Practice validating a safe Linux-container Compose project, comparing accepted configuration against real runtime state, and testing an attribute supported only when specific hardware/resources exist.
- Distinguish **parse/schema errors**, **unsupported attribute errors**, **missing daemon/host capability errors**, and **cases where the app runs yet the configuration has no effect**.

## 1. Core Question: Does Valid YAML Mean It Runs Everywhere?

A Compose file might contain:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    deploy:
      replicas: 4
      placement:
        constraints:
          - node.labels.zone == west
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

Syntactically, these are attributes defined in the Compose/Deploy ecosystem. Yet the file **does not prove** that the learner's machine has:

- A cluster with nodes and a `zone=west` label to enforce placement.
- Four replicas that can be scheduled as desired.
- NVIDIA GPUs recognized by the daemon, configured drivers/runtimes, and hardware quotas per instance.
- A deployment backend supporting all `deploy` attributes with identical semantics.

On an ordinary local Docker Engine, **node-based cluster placement constraints** are not the same as a Swarm scheduler. While certain `deploy.resources` options can be mapped by modern Docker Compose into runtime limits, do not assume every `deploy` setting takes effect.

**First conclusion:** A Compose file is a **desired model**; enforcement must be verified against the **actual implementation and platform**.

~~~mermaid
flowchart TD
    A["Compose Specification<br/>desired syntax/semantics"] --> B["Compose CLI / implementation<br/>version and features"]
    B --> C["Deployment backend<br/>local Engine / Swarm / other platform"]
    C --> D["Host OS / kernel / architecture / hardware"]
    D --> E["Drivers / network / storage / runtime"]
    E --> F["Running container<br/>actual behavior and metadata"]
    F --> G["Does the application truly meet requirements?"]
~~~

The diagram illustrates **layers to verify**, not implying each layer is always a separate process. Key point: successful parsing at an upper layer **does not automatically guarantee** behavior at lower layers.

## 2. The Compose Specification Is Not a 100% Support Guarantee

The **Compose Specification** describes the syntax and behavior of a multi-container application model, covering local runtime factors, Linux/Windows-specific settings, and cluster-deployment metadata.

Per the **Status of this document** section of the Compose Specification, no implementation is expected to support every attribute; some can only be verified at runtime. The specification also outlines approaches for handling unsupported attributes:

| Implementation mode per Specification | When encountering an unsupported attribute |
| --- | --- |
| **Default** | Warns and ignores the attribute, if the implementation uses this mode. |
| **Strict** | Warns and rejects the file. |
| **Loose** | May ignore both unsupported and unknown attributes. |

These describe **implementation compatibility modes**, not a guarantee that every `docker compose` CLI version offers matching CLI flags for each mode.

### Three Different Questions

1. **Is the attribute defined by the Specification?** For example, `deploy.resources` is defined in the Compose Deploy Specification.
2. **Does the Compose CLI/implementation understand that attribute?** If not, it may error, warn, or ignore depending on the implementation.
3. **Can the real platform fulfill the request?** For instance, it cannot attach an NVIDIA GPU if the host lacks a GPU or the runtime/driver is unconfigured.

A "yes" at step 1 does not imply the next two steps.

**Official source:** [Compose Specification — Status](https://compose-spec.github.io/compose-spec/01-status.html).

## 3. Five Layers That Determine Whether an Attribute Takes Effect

| Layer | Examples | How to check |
| --- | --- | --- |
| **Specification definition** | `build.platforms`, `deploy.placement`, `depends_on`. | Compose Specification and corresponding reference pages. |
| **CLI/implementation** | Newer/older Docker Compose plugin; support for `develop`, `include`, or `gpus`. | `docker compose version`, release notes, `docker compose config`. |
| **Docker daemon/backend** | Local Docker Engine, remote context, Swarm manager, rootless Engine. | `docker context show`, `docker version`, `docker info`. |
| **Kernel/OS/hardware** | Linux cgroups, Windows isolation, ARM64, NVIDIA GPU, mount behavior. | OS/Arch in `docker info`, actual capabilities on target host. |
| **Drivers and environment** | Volume plugins, network drivers, BuildKit/Buildx, GPU runtime, host filesystem. | `docker inspect`, plugin/driver commands, and runtime tests. |

### Example: Same YAML, Different Results

~~~yaml
services:
  app:
    image: example/app:1.0
    shm_size: "256m"
~~~

With Linux containers supporting tmpfs `/dev/shm`, `shm_size` can resize that mount. Yet if you switch to Windows containers or an environment lacking the same IPC/kernel mechanism, do not assume equivalent behavior.

**Lesson:** Always record the environment metadata alongside test results. Saving only `compose.yaml` is insufficient to reproduce full behavior on another platform.

## 4. `version` in Modern Compose Files Does Not Lock Features

In older documentation, you may see:

~~~yaml
version: "3.8"
services:
  web:
    image: nginx:alpine
~~~

In modern Docker Compose following the Compose Specification, top-level `version` is kept for backward compatibility yet is **obsolete**, typically informational only and prone to triggering warnings. Modern Docker Compose uses the latest schema supported by the implementation to parse files, **rather than selecting an exact feature set based on `3.8`**.

Recommended configuration:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

**Do not:** Add `version: "3.9"` trying to "enable" a new attribute, or downgrade to `"2.4"` to force Swarm/runtime features to work. To know whether an attribute is supported, inspect **Compose CLI version + backend/platform**.

Source: [Docker Docs — Version and name](https://docs.docker.com/reference/compose-file/version-and-name/).

## 5. `docker compose` Is Not `docker stack deploy`

Two workflows can accept Compose-looking documents, yet **do not share the same implementation or the exact same attribute set**:

| Workflow | Primary target | Notes |
| --- | --- | --- |
| `docker compose up` | Compose project on the selected Docker Engine. | Creates and manages containers, networks, and volumes per Compose CLI. |
| `docker compose build` | Builds images per Compose Build Specification where supported. | Requires build backend/BuildKit/Buildx; not a Swarm scheduler function. |
| `docker stack deploy` | Deploys stacks onto Docker Swarm. | Uses Swarm capabilities and legacy/subset Compose format; does not implement all modern Compose attributes. |
| Compose-to-other-platform converters | Separate implementation/conversion tool. | Consult its feature matrix; never assume full parity with Docker Compose. |

For example, running `docker stack deploy -c compose.yaml stackname` **does not mean** Swarm will build images from `services.web.build`. In standard Swarm workflows, images must be built and pushed beforehand to a registry reachable by nodes.

**Notably:** Development-oriented attributes like `develop.watch` are not Swarm stack features; conversely, `deploy.placement.constraints` target environments with node-level scheduling. Success of one group on a local Docker Engine proves nothing about the other environment.

## 6. `build`: Build Support Is Conditional

The Compose Build Specification is an **optional** part of the Compose Specification. A platform may accept a service model without performing image build steps.

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: registry.example.org/team/api:1.2.0
~~~

On local Docker Compose with a suitable build backend, `docker compose build api` or `docker compose up --build` can build an image from the project directory. On a pull/deploy-only system, the image artifact must come from an earlier build pipeline.

### Resilient Build–Push–Deploy Chain

~~~text
Source code + Dockerfile
  -> CI build + test
  -> push image to registry
  -> verify digest / SBOM / provenance per policy
  -> target environment pulls image by approved tag/digest
  -> deploy and healthcheck
~~~

Separating build from deploy frees production environments from needing source code, build secrets, or toolchain access.

### Do Not Infer an Image Has Been Built

`docker compose config` parses the `build` section yet does not prove the Dockerfile is valid, network access can pull base images, `buildx` supports it, or the artifact succeeded. Run **builds in an appropriate test environment** and verify the resulting image.

## 7. `build.platforms` and `services.platform` Are Not the Same

~~~yaml
services:
  api:
    platform: linux/amd64
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
~~~

**Two different meanings:**

- `services.api.platform`: requests the platform of the image/container the service uses when running, e.g., `linux/amd64`.
- `services.api.build.platforms`: list of platforms **to build**. This may require a builder and image store supporting multi-platform images.

The Compose Build Specification notes failure cases such as:

- The platform list includes an unsupported platform.
- A multi-platform build is requested, yet the implementation/image store cannot handle the output.
- `build.platforms` is declared without including the `services.platform` selected for runtime.

On an ARM64 host, specifying `linux/amd64` does not automatically guarantee AMD64 binaries will run; emulation or corresponding runtime support is required. Conversely, a multi-platform image works only if the registry/image index actually holds a manifest for the target platform.

~~~bash
docker info --format 'OS={{.OSType}} Architecture={{.Architecture}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

These commands **inspect capability**, without proving every Dockerfile cross-compiles cleanly. Check image manifests with `docker buildx imagetools inspect IMAGE:TAG` once pushed, and test on the target platform when permitted.

## 8. `deploy` Is an Optional Part of the Specification

The Compose Deploy Specification covers capabilities such as:

- `deploy.mode` / `replicas`.
- `deploy.endpoint_mode`, e.g., VIP or DNS round-robin.
- `deploy.placement.constraints` and `preferences`.
- `deploy.update_config` / `rollback_config`.
- `deploy.resources.limits` / `reservations`.
- Device reservations such as GPUs.

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.2.0
    deploy:
      mode: replicated
      replicas: 3
      placement:
        constraints:
          - node.labels.role == app
      update_config:
        parallelism: 1
        order: start-first
~~~

**Do not treat this YAML as a promise that local Docker Compose provides node-level scheduling, VIPs, or Swarm-style rolling updates.** Deploy attributes carry semantics when supported by the platform; being accepted during parsing does not prove the platform implements all of those mechanisms.

### An Important Nuance: Never Say "All of `deploy` Is Ignored"

Modern Docker Compose can enforce **certain** `deploy` constraints/options on a local Engine, such as parts mapped to runtime limits or GPU reservations in supported environments.

Hence both absolute statements are false:

- "If `deploy` is present, local Docker Compose definitely enforces all of it."
- "`deploy` is always ignored by local Docker Compose."

**More accurately:** Read the reference, check the implementation/version, and observe each attribute in the actual container/host or orchestrator.

Source: [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/).

## 9. `deploy.resources`: Requesting a Limit Is Not Guaranteeing a Reservation

Example:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 256M
        reservations:
          cpus: "0.25"
          memory: 128M
~~~

| Type | Intended meaning | What must be verified |
| --- | --- | --- |
| `limits.memory` | Caps maximum memory per runtime mechanism. | Cgroups/HostConfig and real memory pressure. |
| `limits.cpus` | Caps CPU usage for the container. | CPU quota/period and runtime stats. |
| `reservations.memory` | Minimum memory demand for scheduler placement/priority. | Does the backend implement scheduler reservations or map only partially? |
| `reservations.cpus` | Desired CPU demand for scheduling. | Is that CPU share genuinely reserved? |

**Limits** and **reservations** are not identical. In cgroups/local runtimes, a "reservation" value—if mapped—can have different semantics than a cluster scheduler reserving capacity across nodes. Never promise QoS/SLAs solely because YAML contains `reservations`.

### How to Inspect on Linux Docker Engine

~~~bash
docker compose -p cf011lab config
docker compose -p cf011lab up -d
docker compose -p cf011lab ps

# After obtaining the exact container ID:
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}' CONTAINER_ID
docker stats --no-stream CONTAINER_ID
~~~

This is an **illustrative** workflow using a suitable test service; do not run verbatim in production. `docker inspect` shows runtime configuration, while `docker stats` shows point-in-time usage. Never use `docker compose config` alone as proof of enforced limits.

## 10. GPU and Device Reservations: YAML Cannot Conjure Missing Hardware

Docker Compose supports GPU configurations on systems with matching drivers/runtimes/hosts:

~~~yaml
services:
  ml:
    image: nvidia/cuda:12.6.3-base-ubuntu24.04
    profiles: ["gpu"]
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

A mandatory element in this device reservation example is `capabilities: [gpu]`. `count` and `device_ids` are two device-selection methods that **cannot be used together** in the same reservation per Docker rules.

**Environmental prerequisites:**

- Host has a compatible GPU and installed drivers.
- Docker Engine supports GPU access via the right runtime/toolkit.
- Docker Desktop/WSL/backend, if used, is configured accordingly.
- Image/app matches GPU/CUDA/driver versions.
- Operators intentionally want to grant device access to the workload.

~~~bash
docker compose --profile gpu config
~~~

This command validates only the profile configuration; **it does not prove a GPU attaches successfully**. In an authorized GPU lab environment, run the container and test with tools such as `nvidia-smi`/framework device detection to confirm.

### What Not to Do

Never add `privileged: true` or mount all of `/dev` merely because a GPU reservation fails. That grants sweeping privileges without substituting for compatible drivers/runtimes.

Source: [Docker Docs — Compose GPU support](https://docs.docker.com/compose/how-tos/gpu-support/).

## 11. Differences Across Native Linux, Docker Desktop, and Windows Containers

Docker Desktop on macOS/Windows runs Linux containers via a VM/backend. Windows also offers a Windows containers mode with different kernel and filesystem semantics.

| Attribute/scenario | Linux Engine (Linux containers) | Docker Desktop Linux containers | Windows containers |
| --- | --- | --- | --- |
| `tmpfs` / `/dev/shm` | Relies on Linux kernel mechanisms. | Runs inside the Linux VM/backend. | Do not assume Linux `tmpfs` support. |
| `ulimits`/`sysctls` | Depends on kernel/user namespaces and privileges. | Depends on Linux VM/backend kernel, not macOS/Windows host kernel. | Do not extrapolate Linux resource limits to Windows kernel. |
| Bind mount source path | Path on the host running the daemon. | Desktop uses host↔VM file sharing. | Windows paths, different mount/ACL rules. |
| `network_mode: host` | Linux host network namespace. | Supported only on matching Desktop versions/settings, with limits. | Not automatically equivalent to Linux host networking. |
| `isolation` | Not used like Windows Hyper-V/process isolation. | Typically not an attribute for Linux workloads. | Can govern Windows process/Hyper-V isolation. |
| GPU access | Depends on host driver/toolkit. | Depends on Desktop GPU/backend capabilities. | Different Windows device/runtime mechanisms. |

**Do not use the word "Windows" ambiguously.** Running a **Linux container on Windows Docker Desktop** differs from running a **Windows container image**. A Compose file specifying `image: alpine:3.21` requires a Linux container runtime and cannot run as a native Windows process container.

### Checking the Runtime OS

~~~bash
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}}'
docker version
~~~

If `OSType=linux`, the daemon controls Linux containers. That alone does not tell whether the host is native Linux or Desktop; check Docker Desktop/backend/context as well to explain paths and limitations.

## 12. `network_mode: host` Depends on Platform

~~~yaml
services:
  monitor:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    network_mode: host
~~~

With Linux Engine host networking, the container shares the host's network stack rather than the default bridge network; port publishing no longer works like standard `ports`.

On Docker Desktop, Docker Docs describe host networking as an opt-in feature on supported versions (from **Docker Desktop 4.34**), with TCP/UDP layer caveats. Do not assume interfaces and behavior match native Linux host networking on macOS/Windows hosts.

**Do not combine:**

~~~yaml
# Semantically invalid configuration; avoid.
services:
  api:
    image: nginx:alpine
    network_mode: host
    ports:
      - "8080:80"
~~~

With host networking, `ports` does not apply as in bridge mode; Compose/Engine may reject the conflicting configuration. If you need to expose a service on a host port, consider a bridge network and explicit, narrower `ports`.

Source: [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/).

## 13. `sysctls`: An Example Depending on Kernel/Namespaces

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    sysctls:
      net.core.somaxconn: "1024"
~~~

Not every host `sysctl` can be set from inside a container. Only parameters supported within the relevant namespace and permitted by the daemon/runtime can be applied. Kernel-wide sysctls affecting the host or exceeding privileges are typically rejected.

**Verify:**

- Does the kernel/daemon support that key inside the container namespace?
- Do rootless/user namespace policies and security profiles permit it?
- Did the runtime actually set that value on the container?
- Does the application use that parameter to affect the intended workload?

Never add `privileged: true` or modify host-wide sysctls just to make a Compose file pass. If the system genuinely needs host-wide kernel tuning, manage it via host administration after assessing impact across all containers.

## 14. `secrets`/`configs`: Same Declaration, Different Semantics

Compose example:

~~~yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token

secrets:
  app_token:
    file: ./secrets/app-token.txt
~~~

On local Docker Compose with Linux containers, file-based secrets are typically delivered into containers as file mounts (e.g., `/run/secrets/app_token`). Distribution, ownership, lifecycle, and protection **are not automatically identical** to secret stores managed by Swarm/orchestrators.

### Two Easily Misunderstood Points

1. **`uid`, `gid`, and `mode` attributes do not always take effect the same way.** For file-based secrets in Docker Compose, bind-mount implementations may not support UID/GID remapping; Docker Docs state that for file-sourced secrets, those attributes may be ignored depending on implementation. Inspect actual permissions inside the container.
2. **Windows containers have different file-mount limits than Linux.** Never copy Linux `/run/secrets` or single-file bind-mount expectations onto Windows containers without checking support docs and runtime results.

Never place real credentials into demo files or print secret contents via `docker compose config`, logs, or screenshots. `config` validates the model, **not as a secret-auditing tool**.

### `configs` Also Depends on the Backend

`configs` declares configuration files distributed to services, yet file/external config sources, access permissions, and live-update support during runtime can differ between local Compose and orchestrators. Never assume external config objects exist on every Docker Engine or update live without recreation.

## 15. Named Volumes and Bind Mounts Do Not Share the Same Portability

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true

volumes:
  data:
~~~

**Bind mounts** depend on paths on the Docker daemon's host or paths shared by Docker Desktop. A `./site` folder may exist on your laptop yet **not exist on a remote daemon**. Compose can parse the path cleanly, yet the runtime mount fails or attaches the wrong source.

**Named volumes** depend on the volume driver and Docker Engine scope. A volume named `data` on host A does not automatically share data with a volume named `data` on host B. Switching contexts or moving images does not move data.

| Aspect | Bind mount | Named volume |
| --- | --- | --- |
| Source path/name | Host path, OS/sharing-mechanism dependent. | Volume name managed by Engine/driver. |
| Remote daemon | Source is resolved on the daemon side. | Volume belongs to the remote host's daemon/driver. |
| When container recreates | Host files remain unless deleted. | Named volume usually persists unless deleted. |
| Moving to a new host | Must copy files and permissions to new host. | Backup/restore or use an appropriate shared volume plugin. |
| Performance on Desktop | Can incur file-sharing overhead. | Can favor heavy small-file I/O inside the VM. |

This directly impacts designing Compose for laptops, CI, and servers: **identical YAML does not guarantee identical filesystems**.

## 16. `develop` and Compose Watch: Development-Oriented Features

In supported Docker Compose versions, `develop.watch` can sync files or rebuild images when sources change:

~~~yaml
services:
  app:
    image: example/dev-app:1.0
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./package.json
~~~

This is a **configuration template** for an app with a real Dockerfile and paths, not a runnable verbatim lab. Docker Docs note `develop` belongs to the Compose Develop Specification and requires a supporting Compose CLI version (e.g., implemented from Docker Compose 2.22+).

### Not Equivalent to Deploy

- `docker compose watch` or `docker compose up --watch` targets supported development workflows.
- Do not assume `docker stack deploy` or cloud backends will watch files on a developer's machine.
- Do not assume the watcher works smoothly across every filesystem/macOS/Windows/remote context; test file sharing, permissions, ignore rules, and resource usage.
- Never embed source-code bind mounts or watchers into default production files when production expects immutable images.

## 17. `profiles` Select Services—They Do Not Create New Capabilities

Example:

~~~yaml
services:
  api:
    image: nginx:alpine

  debug:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    profiles:
      - debug

  gpu-job:
    image: nvidia/cuda:12.6.3-base-ubuntu24.04
    profiles:
      - gpu
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

Commands:

~~~bash
docker compose config --services
docker compose --profile debug config --services
docker compose --profile gpu config --services
~~~

`profiles` enables building **different service subsets** from one project. Yet enabling `--profile gpu` **does not conjure a GPU** if the host lacks hardware/drivers. Enabling `--profile debug` does not automatically grant `--privileged` or tools missing from the image.

### A Dependency Pitfall

If a profile-less service `api` has `depends_on` pointing to a service in the `gpu` profile without an activation path or matching relationship, the filtered project config can become invalid. Validate `docker compose config`/`--profile` against the **exact service combination** being deployed.

Profiles are a workload-selection mechanism, not a substitute for feature detection.

## 18. Merging Compose Files per Environment: What to Know

A common technique:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Compose merges according to Specification rules, not a uniform generic YAML deep merge across all fields:

- Mappings generally merge by key, with later file values overriding.
- Sequences generally append, with **exceptions**.
- `command`, `entrypoint`, and `healthcheck.test` use override rules rather than concatenating two commands.
- `ports`, `volumes`, `secrets`, and `configs` use unique-key rules to merge/replace appropriately.

**Dangerous example:** You expect a production `ports` override to remove a `0.0.0.0` debug port from base, yet if the two entries have different unique keys they can **coexist** after merging. Always inspect the final `docker compose config`, never guess intuitively.

Source: [Docker Docs — Merge Compose files](https://docs.docker.com/reference/compose-file/merge/).

### Overrides Do Not Cure Missing Runtime Capabilities

A Linux-specific file may use `sysctls`/`tmpfs`, while a Windows-container file may need a completely different mechanism. Never try to "translate" Linux kernel features merely by renaming YAML fields; sometimes the image or runtime architecture itself must change.

## 19. `include` and Newer Features Also Depend on Compose Version

Compose can use top-level `include` in supporting implementations to reuse configuration from other files:

~~~yaml
include:
  - ./components/metrics/compose.yaml

services:
  api:
    image: example/api:1.0
~~~

Do not assume older Docker Compose versions or `docker stack deploy` understand `include`. When a file is included, relative paths may resolve against the **included model's project directory**, differing from `-f` file merging in several scenarios.

**Rule:** If a project requires `include`, `develop`, `models`, or other newer features, document the **minimum supported Compose version** in docs/deployment pipelines, and verify CLI versions in CI and production. Never use top-level `version` to pretend to lock CLI versions.

## 20. Environment Variables: Host Interpolation Does Not Equal Container Injection

Example:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-18088}:80"
~~~

`${WEB_PORT:-18088}` is **interpolated by Compose when reading configuration** from the environment/`--env-file`/`.env` per CLI rules. It determines the **host port**, without creating a `WEB_PORT` environment variable inside the Nginx container.

### To Pass Variables Into the Application

~~~yaml
services:
  worker:
    image: alpine:3.21
    environment:
      APP_MODE: "development"
~~~

Now `APP_MODE` is passed into the container's runtime process environment.

### To Keep Literal `$` for the Container Shell to Expand

~~~yaml
services:
  worker:
    image: alpine:3.21
    environment:
      APP_MODE: "development"
    command: ["sh", "-c", "echo $$APP_MODE"]
~~~

In Compose files, `$$` prevents Compose from interpolating and lets the shell inside the container expand `APP_MODE`. Avoid writing one string expecting identical handling across Bash, PowerShell, CI, and the container.

### Use Required Variables to Fail Early

~~~yaml
services:
  app:
    image: "registry.example.org/team/app:${IMAGE_TAG:?IMAGE_TAG is required}"
~~~

If `IMAGE_TAG` is missing/empty, Compose fails with an error rather than defaulting to an unexpected tag. Great for **non-sensitive** build/deploy parameters; for secrets, use secret stores/CI secret inputs without printing values in `config` or logs.

Source: [Docker Docs — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/).

## 21. Six-Level Verification Framework

Use a progressive chain of evidence:

**Level 1 — Does the file parse?**

~~~bash
docker compose -f compose.yaml config --quiet
~~~

Value: catches many YAML/schema/interpolation errors. **Does not prove** daemon/runtime support or image existence.

**Level 2 — What is the post-merge/interpolation model?**

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --images
~~~

Value: shows final services, images, ports/mounts/env. **Does not prove** features are enforced.

**Level 3 — Which Docker CLI/Engine versions are running?**

~~~bash
docker compose version
docker version
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

Value: identifies current implementation/backend; cross-check against feature docs.

**Level 4 — Does Docker create resources properly?**

~~~bash
docker compose -p cf011lab up -d
docker compose -p cf011lab ps -a
docker compose -p cf011lab logs --tail 50
~~~

Value: checks containers/images/networks/volumes and runtime errors. **Run only in authorized lab environments.**

**Level 5 — Do attributes appear in real HostConfig/networks/mounts?**

~~~bash
docker inspect --format '{{json .HostConfig}}' CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
~~~

Value: cross-checks runtime settings. Never post full production `inspect` output to public tickets if sensitive env/metadata exist.

**Level 6 — Does application behavior work properly?**

Test services from actual client networks, measure resource limits, read/write permissions, healthchecks, GPU workloads, consistency, and persistence. An attribute appearing in `inspect` does not prove **all business requirements** are met.

## 22. Main Lab: Base Configuration Running Linux Containers

This lab demonstrates **separating baseline features from platform-dependent options**. It uses official Nginx and Alpine images and requires no custom Dockerfile.

**Prerequisites:**

- Local/lab Docker Engine running **Linux containers**.
- Docker Compose plugin capable of running `docker compose`.
- Ability to pull `nginx:stable-alpine` and `alpine:3.21` if uncached.
- Host TCP port **18088** is free and no real project shares the name.
- Never run create/cleanup commands against a remote production context.

### Directory Structure

~~~text
cf011-lab/
├── compose.yaml
├── compose.linux.yaml
├── compose.dev.yaml
└── compose.gpu.yaml
~~~

Create files only in a **dedicated lab directory**. These files exist only when you perform the lab, not inside the lesson workspace.

### Contents of `compose.yaml`

~~~yaml
name: cf011lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-18088}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

  tools:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    profiles:
      - tools
~~~

**Why is this pattern relatively portable for Linux containers?**

- Requires no GPU, host networking, sysctls, Windows/macOS bind mounts, Swarm scheduler, or volume plugins.
- `web` uses a Linux Nginx image and publishes ports solely on host IPv4 loopback.
- `healthcheck` uses `wget` included in standard Nginx Alpine images; verify the real runtime image before asserting.
- `tools` does not run by default because it belongs to a profile; enabled only when debugging.
- `${WEB_PORT:-18088}` has a clear default, reducing host port collisions when adjustments are needed.

**Still verify:** the image tag remains available on the registry, host architecture is supported, the health binary actually exists, the host port is free, and firewall/daemon allow publishing.

## 23. Lab: Inspect Base Configuration Before Creating Containers

In `cf011-lab`:

~~~bash
docker context show
docker compose version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
docker compose -f compose.yaml config --services
~~~

Conclusions you should draw:

1. You know the **exact Docker Engine** the CLI is targeting.
2. Post-interpolation config defaults host port to 18088 unless `WEB_PORT` is set.
3. `web` is in the default project.
4. `tools` is an optional/profiled service, appearing in the active set only when its profile is enabled.

### Try Enabling the Profile

~~~bash
docker compose --profile tools -f compose.yaml config --services
~~~

This shows both `web` and `tools` in the model once the profile is active. Even though `tools` specifies Alpine, profile selection alone does not prove the image is pulled or containers are running.

### Selecting a Different Host Port

In Bash:

~~~bash
WEB_PORT=18089 docker compose -f compose.yaml config
~~~

In Windows PowerShell:

~~~powershell
$env:WEB_PORT = "18089"
docker compose -f compose.yaml config
Remove-Item Env:WEB_PORT
~~~

This step tests **interpolation mechanics** and shell differences without needing containers. In PowerShell, session environment variables persist until removed/overwritten; do not accidentally carry test ports into later steps.

## 24. Lab: Run the Basic Service and Inspect Real State

Execute only on a local/lab Engine after confirming project name and port:

~~~bash
docker ps -a --filter label=com.docker.compose.project=cf011lab
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail 30 web
~~~

On a Linux/macOS host with `curl`:

~~~bash
curl -i http://127.0.0.1:18088/
~~~

On Windows PowerShell:

~~~powershell
curl.exe -i http://127.0.0.1:18088/
~~~

HTTP status 200 or Nginx's response proves the **host port works and Nginx serves real responses**. `docker compose ps` also reflects health status once the Nginx healthcheck runs and succeeds.

**Read additional runtime config:**

~~~bash
docker compose -f compose.yaml ps -q web
~~~

With Bash:

~~~bash
cid=$(docker compose -f compose.yaml ps -q web)
docker inspect --format 'PortBindings={{json .HostConfig.PortBindings}}' "$cid"
docker inspect --format 'Health={{json .State.Health}}' "$cid"
~~~

With PowerShell:

~~~powershell
$cid = docker compose -f compose.yaml ps -q web
docker inspect --format 'PortBindings={{json .HostConfig.PortBindings}}' $cid
docker inspect --format 'Health={{json .State.Health}}' $cid
~~~

If the request fails, do not conclude Nginx/the image is unsupported. The port might be busy, the container exited, a different proxy/daemon active, or host publishing misconfigured; check logs, status, and context.

## 25. Lab: Add `compose.linux.yaml` Override and Compare

This override applies only to **Linux container environments** supporting these limits:

~~~yaml
services:
  web:
    shm_size: "128m"
    ulimits:
      nofile:
        soft: 1024
        hard: 4096
~~~

**Do not confuse:**

- `shm_size` adjusts `/dev/shm` tmpfs quota in supporting Linux runtimes; it does not raise cgroup `--memory`.
- `ulimits.nofile` is the process file-descriptor limit, not the count of currently open FDs.
- Both attributes depend on Engine/kernel/OS/permissions; Docker Compose parses them, yet some runtime modes may not enforce them.

### View Post-Merge Model

~~~bash
docker compose -f compose.yaml -f compose.linux.yaml config
~~~

Confirm `web` shows `shm_size` and `ulimits`. This requires no runtime execution.

### Apply on the Lab Linux Engine

~~~bash
docker compose -f compose.yaml -f compose.linux.yaml up -d
docker compose -f compose.yaml -f compose.linux.yaml ps -a
~~~

With Bash/Zsh:

~~~bash
cid=$(docker compose -f compose.yaml -f compose.linux.yaml ps -q web)
docker inspect --format 'ShmSize={{.HostConfig.ShmSize}} Ulimits={{json .HostConfig.Ulimits}}' "$cid"
docker exec "$cid" sh -c 'df -h /dev/shm; cat /proc/1/limits'
~~~

Expected on supported environments: `/dev/shm` near 128 MiB and `Max open files` configured to 1024/4096 inside the process.

**If mismatched:** verify the container was recreated after config changes, check driver/daemon version, Windows/Linux mode, and runtime privileges. Never reflexively tweak host sysctls or give containers `--privileged`.

## 26. Lab: Development Override File May Be Unsuitable for Production

Contents of `compose.dev.yaml`:

~~~yaml
services:
  tools:
    profiles:
      - tools
    environment:
      APP_MODE: development

  web:
    environment:
      LAB_ENVIRONMENT: "development"
~~~

Run:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose --profile tools -f compose.yaml -f compose.dev.yaml config
~~~

When you want to run `tools` as well:

~~~bash
docker compose --profile tools -f compose.yaml -f compose.dev.yaml up -d
docker compose --profile tools -f compose.yaml -f compose.dev.yaml ps
~~~

**Key observation:** Setting `environment` proves the variable reaches the process, **not that Nginx alters how it serves content** because `LAB_ENVIRONMENT` exists. A property present in `HostConfig` can have **zero business impact** if the application never reads it.

In real projects, development files may contain bind mounts, source watchers, or debug tools; never let host-writable mounts or debug ports leak into production merges.

## 27. Lab: GPU Override Solely for Checking Supportability

Contents of `compose.gpu.yaml`:

~~~yaml
services:
  gpu-check:
    image: nvidia/cuda:12.6.3-base-ubuntu24.04
    command: ["nvidia-smi"]
    profiles:
      - gpu
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

### Step 1 — Parse Only, No GPU Required Yet

~~~bash
docker compose -f compose.yaml -f compose.gpu.yaml --profile gpu config
~~~

**If parsing succeeds:** You know only that the implementation understands the syntax. You have not proven the host has a GPU, matching drivers, or that the CUDA image can run.

### Step 2 — Runtime Test Only on an Authorized GPU Machine

If a GPU and supporting runtime genuinely exist and you intend to test:

~~~bash
docker compose -f compose.yaml -f compose.gpu.yaml \
  --profile gpu run --rm gpu-check
~~~

When configured properly, `nvidia-smi` inside the container detects the allocated GPU. Failures can stem from missing GPUs, drivers/toolkits, device permissions, image/platform mismatches, or unsupported Compose/Engine configurations.

**Never test on GPU-less production/CI machines** expecting Compose to supply hardware. When production needs GPUs, specify that capability as an infrastructure prerequisite rather than "tweaking YAML" until errors vanish.

## 28. Clean Up the Lab Without Deleting Unrelated Data

Once finished experimenting with project `cf011lab`:

~~~bash
docker compose -f compose.yaml -f compose.linux.yaml down
~~~

Standard `down` stops/removes project containers and networks per configuration and **does not delete named volumes** by default. This lab needs no named volumes or production data, yet cleanup discipline matters.

If you used other override files, check `docker compose -p cf011lab ps -a` and pass the **exact project/file set** to remove lab resources. Avoid broad name patterns when other projects may share the Engine.

Never run:

~~~text
docker system prune -a --volumes
docker compose down -v
docker rm -f <unverified-container-id>
~~~

These commands can destroy data/resources outside the practice scope. Do not remove base images `nginx:stable-alpine` or `alpine:3.21` since other workloads may share them.

## 29. Decision Flowchart When Adding a New Attribute

~~~mermaid
flowchart TD
    A["Want to add a Compose attribute"] --> B{"Defined in Specification?"}
    B -->|"Unclear / no"| C["Check docs / avoid unknown keys"]
    B -->|"Yes"| D{"Supported by implementation & version?"}
    D -->|"No"| E["Upgrade cleanly or choose alternative"]
    D -->|"Yes"| F{"Does runtime/platform have capability?"}
    F -->|"No"| G["Change design, infrastructure, or profile"]
    F -->|"Yes"| H["config + runtime inspect + behavior test"]
    H --> I{"Result correct?"}
    I -->|"Yes"| J["Add to CI feature matrix / ops docs"]
    I -->|"No"| K["Analyze parse, daemon, driver, app"]
~~~

Crucially, **never skip the runtime test**. For attributes involving security, resources, volumes, and networking, actual runtime behavior matters far more than "valid file" status.

## 30. Building a Support Matrix per Target Environment

Suppose an organization has three environments:

| Attribute | Laptop Docker Desktop | CI Linux Engine | Production Swarm |
| --- | --- | --- | --- |
| `services.image` | Check image manifest/arch. | Check pull/auth. | Image must sit in registry reachable by nodes. |
| `services.build` | Can build with local toolchain. | Builds if CI has builder. | Never rely on `stack deploy` to build source. |
| `develop.watch` | Only if Compose version/workflow supports it. | Usually unnecessary. | Never use as deployment feature. |
| `deploy.placement` | No Swarm-style cluster scheduler. | None if standalone Engine. | Applies when node labels/constraints are valid. |
| `deploy.resources` | Check exact mappings. | Check inspect/cgroups. | Check scheduler/runtime and node limits. |
| `gpus` | Depends on GPU passthrough/driver. | CI runner must have GPU. | Nodes must attach devices and supporting runtime. |
| `network_mode: host` | Depends on Desktop version/settings. | Depends on Linux host/runtime. | Check Swarm host-mode semantics. |
| Bind mounts | Host file sharing + paths. | Paths on runner/daemon. | Every node needs matching source if tasks reschedule. |
| Secrets/configs | Check local mount behavior and ownership. | Check sources/permissions. | Check Swarm's dedicated secret/config backend. |

**This is a matrix of verification questions, not fixed conclusions for all versions.** Operations teams should record **PASS/FAIL/NOT APPLICABLE**, test methods, logs, and verified versions for each specific environment.

## 31. Distinguishing Four Deployment Error Categories

| Category | Symptoms | How to handle |
| --- | --- | --- |
| **Structure/parse errors** | Invalid YAML, unknown field, interpolation missing required var. | `docker compose config`, check schema and version. |
| **Unsupported attributes** | CLI warns/ignores or rejects feature; backend lacks semantics. | Consult implementation feature matrix; redesign or upgrade cleanly. |
| **Missing runtime capability** | No GPU/driver, missing mount path, kernel rejects sysctl, wrong OS/arch image. | Check Engine/OS/hardware/drivers and host permissions. |
| **Config applied yet app still fails** | HostConfig shows limit yet app has no metrics; healthy locally yet client unreachable. | Test from exact client, measure app behavior/health/SLOs. |

### Typical Examples

**Case A:** `docker compose config` accepts `deploy.placement.constraints` on a laptop. That does not create a multi-node cluster with labels.

**Case B:** `docker compose config` accepts `gpus`, yet `up` reports no device found. Inspect GPU/runtime rather than randomly editing YAML.

**Case C:** A bind mount source has a valid Windows path from PowerShell, yet a remote Linux Docker Engine cannot open that directory. Locate the **daemon**, not just the shell.

**Case D:** `mem_limit` shows up in `inspect`, yet the container OOMs. That does not mean the limit is "unsupported"; the application may genuinely exceed its budget.

## 32. Troubleshooting: Attribute by Attribute, Layer by Layer

| Symptom | Causes to examine | Appropriate verification |
| --- | --- | --- |
| `version: "3.8"` emits obsolete warning | Modern Compose does not use `version` to pick schema. | Remove old field and check actual CLI/version. |
| New attribute fails in CI yet works locally | CI runs an older Compose plugin or different implementation. | `docker compose version` on both environments. |
| `deploy.placement` does not schedule by node on laptop | Local Engine lacks Swarm cluster scheduler. | Identify backend; test on matching orchestrator. |
| `deploy.resources` in YAML has unclear effect | Mapping depends on implementation/field. | Inspect HostConfig/cgroups and actual limits. |
| `build.platforms` fails to save multi-platform image | Builder/image store lacks required output support. | `docker buildx ls/inspect`, check builder driver and docs. |
| ARM64 container fails with exec format error | Image/binary wrong architecture or lacks emulation. | Inspect manifest, `platform`, binary, and runtime. |
| Compose parses GPU reservation yet run fails missing driver/device | Host lacks GPU or runtime/toolkit unready. | Docker GPU prerequisites and device runtime tests. |
| `network_mode: host` on Desktop acts differently from native Linux | Feature unsupported/disabled or Desktop L4 limits. | Desktop version/settings, network mode, and tests. |
| Combining `network_mode: host` and `ports` errors | Host network does not use bridge port publishing. | Remove invalid combo, pick proper network design. |
| `sysctls` rejected by daemon | Non-namespaced kernel key or insufficient privileges. | Linux kernel/daemon policy; never add `--privileged` blindly. |
| `tmpfs` fails on Windows containers | No equivalent Linux `tmpfs` mechanism. | OS mode and Windows container backend docs. |
| File-based Compose secret has `uid` yet stays root-owned | File-based bind mount does not remap ownership as expected. | Check actual permissions, secret source, and implementation. |
| Bind mount source empty on remote Engine | Source path resolves on remote daemon, not laptop. | `docker context show` and mount inspect. |
| Volumes with same name hold different data | Different daemons/drivers/hosts. | Inspect volumes per context; backup/restore. |
| `develop.watch` unrecognized | Older Compose version or unsupported workflow. | CLI version and Compose Develop docs. |
| `include` behaves differently from `-f` | `include` handles project directories/conflicts differently from merge. | `docker compose config` and `include` docs. |
| Overlay file still publishes debug port | List/unique-key merge rules keep earlier entry. | Print full final `docker compose config`. |
| `profiles` enabled yet GPU still missing | Profiles only select services. | Check actual drivers/capabilities. |
| `docker stack deploy` rejects modern Compose | Stack parser is a separate workflow/format. | Swarm/stack docs; maintain suitable deploy file. |
| `docker compose config` PASSES yet `up` FAILS | `config` neither pulls images, creates mounts, nor claims GPUs. | Read runtime error, image/driver/permissions/backend. |
| `docker compose down -v` wiped state | Deletes project-managed volumes. | Backup/restore; avoid unreviewed `-v` cleanup. |

## 33. Case Study: Cluster Config Parses on Laptop Yet Deploys Unexpectedly

A team writes a Compose file:

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.2.0
    deploy:
      replicas: 5
      placement:
        constraints:
          - node.labels.region == sg
~~~

The developer sees `docker compose config` report zero errors and assumes production will place five instances on nodes labeled `region=sg`. However, the target environment has only **a single Docker Engine** and no Swarm node scheduler.

**Mistake:** Equating successful file parsing with deployed cluster capabilities.

**Solution:**

1. Determine whether production uses local Compose, Swarm, or another orchestrator.
2. Choose files/formats compatible with the deployment backend.
3. For Swarm, verify node labels, image registry, placement constraints, and actual replica states.
4. For local Compose, do not model placement as if a node scheduler existed; if scaling, check host limits and ports/`container_name`.
5. Record evidence at the runtime/scheduler layer after rollout, never stopping at `config`.

## 34. Case Study: GPU Compose Works on Developer Workstation Yet Fails in CI

A file:

~~~yaml
services:
  training:
    image: example/ml-training:1.0
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

The developer has a workstation with a GPU and drivers. The CI runner is a CPU-only VM. `docker compose config` may succeed on both, yet in CI the container fails when allocating the GPU device.

**Proper handling:**

- Classify tests: CPU-only unit/integration tests can run on ordinary CI; GPU tests belong on runners equipped with matching GPUs.
- Use profiles/overrides or separate pipeline jobs to pick appropriate workloads; never enable the GPU profile on CPU-only runners.
- Verify images and drivers before running, using daemon and framework logs.
- Never strip GPU requirements from production training just to turn CI "green" if the real model requires GPUs.

**Lesson:** A valid attribute can describe **an unprovisioned infrastructure requirement**, not a YAML syntax bug.

## 35. Case Study: File Secret Permissions Differ From Expectations

A non-root application runs as UID 10001. The team declares:

~~~yaml
services:
  app:
    image: example/app:1.0
    user: "10001:10001"
    secrets:
      - source: api_token
        target: api_token
        uid: "10001"
        gid: "10001"
        mode: 0o400

secrets:
  api_token:
    file: ./secrets/token.txt
~~~

**Situation:** Compose parses cleanly, yet when running the Linux container on local Compose, the secret file ownership is not remapped as intended. The application may hit permission denied.

**Cause:** File-based secrets on local Docker Compose are implemented as bind mounts and have documented limits on `uid`/`gid`/`mode` enforcement. Portability of secret attributes depends on the backend and secret source.

**Approach:**

- Check the Compose version, secret source, and backend documentation.
- Verify actual file permissions, running process user, and mount inside the container.
- Use an appropriate secret source/delivery mechanism without loosening host permissions carelessly.
- Never put real tokens into logs or example files; protect and revoke credentials if exposed.

## 36. Self-Check Exercises

**Question 1.** A Compose file has a field defined by the Specification. Is local Docker Compose guaranteed to enforce it accurately?

*Hint:* No. Verify implementation, backend, OS/capabilities, and runtime behavior.

**Question 2.** Does `version: "3.8"` force modern Docker Compose to use the exact Compose 3.8 schema?

*Hint:* No. `version` is obsolete and does not lock the feature set.

**Question 3.** Does a passing `docker compose config` prove a GPU was allocated to the container?

*Hint:* No. Parsing/interpolation differs from device runtime tests.

**Question 4.** Why might `deploy.placement.constraints` not take effect as expected on a local Docker Engine?

*Hint:* There is no Swarm multi-node scheduler; that is a platform capability.

**Question 5.** Is it true that **every** `deploy` attribute is ignored by local Docker Compose?

*Hint:* No. Several can be mapped/enforced; verify each field, version, and backend.

**Question 6.** Do `services.platform` and `build.platforms` both specify which platform an image runs on?

*Hint:* Not quite; one is runtime selection, the other is a build target list.

**Question 7.** A Compose script runs on local Desktop yet fails bind mounting on a remote daemon. What cause should you suspect first?

*Hint:* Bind source paths resolve on the daemon host, not automatically on the laptop.

**Question 8.** Does enabling `--profile gpu` provide a GPU to a CPU-only CI runner?

*Hint:* No. Profiles only select services.

**Question 9.** Does `network_mode: host` always share identical semantics on Docker Desktop and native Linux Engine?

*Hint:* No. Desktop has version/setting conditions and limitations.

**Question 10.** Does `docker stack deploy` automatically build `services.build` like `docker compose build`?

*Hint:* Do not assume so; Swarm normally expects prebuilt/pushed images.

**Question 11.** Why might `docker compose config` still show two host ports after applying an overlay file intended to override?

*Hint:* `ports` merging uses unique-key rules rather than replacing all list items.

**Question 12.** Do file-based Compose secrets always apply UID/GID/mode identically to Swarm secrets?

*Hint:* No. Bind-mount backends and secret sources have their own limits.

**Question 13.** Does `mem_limit` appearing in `inspect` guarantee a workload can never OOM?

*Hint:* No. It is a ceiling; the workload can still exceed it.

**Question 14.** When adding `develop.watch` to a project, what besides YAML must be updated/verified?

*Hint:* Minimum Compose version, file sharing/source paths, development workflow, and runtime watcher checks.

## 37. Multi-Environment Compose Deployment Checklist

- [ ] Identify **Compose implementation/version** on laptops, CI, and production.
- [ ] Record Docker Engine version, context/daemon, host OS, container OS, and architecture.
- [ ] Never use top-level `version` as a compatibility lock.
- [ ] Separate base configuration from sections valid only on Linux/Windows/Desktop/GPU/Swarm.
- [ ] Choose `build` vs. prebuilt images per release pipeline; never force production to build locally.
- [ ] Verify `services.platform` and `build.platforms` against image manifests and builder capabilities.
- [ ] Evaluate **each** `deploy` attribute individually rather than claiming "all supported" or "all ignored."
- [ ] Request GPUs/devices only when hosts have authorized hardware/drivers/runtimes.
- [ ] Verify `sysctls`, `tmpfs`, `ulimits`, network mode, namespaces, and resource limits on the exact OS/kernel.
- [ ] Check bind sources on the Docker daemon host, volume drivers, and data needing backups.
- [ ] Verify secrets/configs/UID/GID/ACL semantics per backend; never use real secrets in lab files.
- [ ] Check `develop`, `include`, `profiles`, and newer features against minimum CLI versions.
- [ ] Verify merge ordering and variable interpolation with `docker compose config` on every file set.
- [ ] Run containers in a production-like test environment, using `inspect` to verify key settings.
- [ ] Test **application behavior**, not merely YAML parsing or `Up` status.
- [ ] Treat warnings/ignored fields as release defects to investigate if tied to security/availability.
- [ ] Maintain a PASS/FAIL/N/A matrix, version evidence, approvers, and rollback plans.
- [ ] Never run `down -v` or `system prune --volumes` without checking data first.

## 38. Summary

**The Compose Specification is an application description language, not a guarantee that every platform executes identically.** An attribute may be defined by the specification yet supported only in certain implementations/versions, require specific kernel/driver/hardware support, or carry different semantics between a local Docker Engine and a cluster orchestrator.

Pay special attention to `build`, `deploy`, `develop`, GPUs, `platform`, host networking, Windows/Linux containers, bind mounts, secrets/configs, and resource limits. In modern Docker Compose, top-level `version` does not lock the feature set; to verify support, know your actual CLI version and backend, use `docker compose config` to inspect the model, run containers in a lab, inspect HostConfig/cgroups/mounts, and test **real behavior**.

Safe workflow: **read spec → identify implementation → verify runtime capabilities → separate configs per platform → verify parse/merge → run environment-specific smoke tests → observe and record evidence**. That way Dockerfile, BuildKit, Docker Engine, and Compose support consistent delivery without equating valid YAML with a trustworthy deployment.

## Official References

- [Compose Specification — Status of this document](https://compose-spec.github.io/compose-spec/01-status.html): optionality and handling modes for unsupported attributes.
- [Docker Docs — Compose Specification](https://docs.docker.com/reference/compose-file/): overview of the Compose model and attribute groups.
- [Docker Docs — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/): obsolete `version` and project name.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): service attributes and deployment caveats.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): optional deployment metadata, placement, resources, and devices.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `build`, `platforms`, and builder support.
- [Docker Docs — Compose GPU support](https://docs.docker.com/compose/how-tos/gpu-support/): GPU device reservations and runtime prerequisites.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): host networking on Linux and Docker Desktop.
- [Docker Docs — Compose file container spec](https://docs.docker.com/reference/compose-file/container-spec/): `secrets`, `configs`, mount/UID/GID, and container settings.
- [Docker Docs — Compose Develop Specification](https://docs.docker.com/reference/compose-file/develop/): `develop` and watch.
- [Docker Docs — Compose profiles](https://docs.docker.com/reference/compose-file/profiles/): selecting service groups by profile.
- [Docker Docs — Compose merge rules](https://docs.docker.com/reference/compose-file/merge/): merging mappings, sequences, and special fields.
- [Docker Docs — Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/): `${VAR}` variables, defaults, and `$$` escaping.
- [Docker Docs — Compose include](https://docs.docker.com/reference/compose-file/include/): `include` and relative project directories.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): Swarm stack workflow vs. local Compose.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): inspecting merged/interpolated YAML.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): verifying runtime HostConfig, Mounts, and Networks.
