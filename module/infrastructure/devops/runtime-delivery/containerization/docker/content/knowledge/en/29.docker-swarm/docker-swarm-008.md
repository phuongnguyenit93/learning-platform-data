# Stack Deployment and Compose Compatibility Limits

An application running smoothly via `docker compose up -d` on a laptop **does not automatically mean** you can pass that exact `compose.yaml` to `docker stack deploy` and expect Docker Swarm to recreate everything identically. Some YAML keys supported by Compose CLI are **not executed by Swarm stacks**, some concepts require fundamentally different operational models, and some values change meaning when moving from local containers to **distributed services and tasks**.

A familiar example: a project defines `build: .`, `depends_on: db: condition: service_healthy`, `container_name: my-app`, and `ports: ["127.0.0.1:8080:80"]`. Locally in Compose, developers expect the image to build, wait for a healthy database, hold a fixed container name, and bind solely on loopback. Moving to Swarm invalidates each assumption: `docker stack deploy` does not build images, Swarm does not enforce startup health ordering via `depends_on`, the orchestrator manages task names, and **published service ports via the routing mesh** can accept traffic across all nodes rather than only localhost.

Within the **Docker Swarm** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, this lesson walks through **preparing, deploying, updating, inspecting, and removing a stack**, while dissecting compatibility boundaries with Compose files. It connects Docker Engine, image registries, overlay networking, volumes, resources, secrets/configs, healthchecks, and troubleshooting so learners never confuse “YAML parsed cleanly” with “services converged properly on the cluster.”

**Core principle:** `docker compose` and `docker stack` are **two distinct deployment workflows**. Sharing a Compose-like YAML syntax does not give them the same schema, builder, scheduler, networking, or lifecycle.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **Compose containers on one Engine** from a **Swarm stack of scheduler-managed services and tasks**.
2. Verify prerequisites for `docker stack deploy`: Docker Engine in swarm mode, **manager node** access, networks, and images.
3. Understand **legacy Compose file v3** used by `docker stack deploy` and why the modern Compose Specification is not drop-in compatible.
4. List keys that commonly fail or are ignored: `build`, `depends_on`, `container_name`, `profiles`, `develop`, and Compose CLI helpers.
5. Deploy a stack from a dedicated file using `image`, `deploy.replicas`, `deploy.update_config`, `deploy.restart_policy`, overlay networks, and service-level ports.
6. Use `docker stack ls`, `stack services`, `stack ps`, `service ps`, `service inspect`, and `service logs` to compare desired vs. actual state.
7. Separate local images on managers from images **worker nodes must pull** from registries; understand tags, digests, registry auth, and multi-platform manifests.
8. Contrast published ports via the **ingress routing mesh** vs. `mode: host`, along with exposure risks.
9. Recognize data hazards when using **local volumes/bind mounts** for stateful services able to reschedule across nodes.
10. Perform controlled rolling updates/rollbacks, inspect task errors, and run cleanup without wiping persistent data.
11. Draft a Compose-to-Swarm migration checklist backed by official references and realistic failure scenarios.

## 1. Two tools with different deployment models

### 1.1. Docker Compose: managing containers of a project on one Engine

~~~bash
docker compose -f compose.yaml -p localapp up -d
docker compose -f compose.yaml -p localapp ps
docker compose -f compose.yaml -p localapp down
~~~

Compose CLI reads the project model, can `build` images, and creates containers/networks/volumes on the **currently connected Docker Engine**. Even if that Engine has swarm mode active, `docker compose up` does not orchestrate distributed service tasks across all Swarm nodes.

Compose provides developer ergonomics such as `profiles`, `develop.watch`, project bind mounts, health-conditioned `depends_on`, `docker compose run`, `exec`, `build`, and automatic `.env` interpolation.

### 1.2. Docker Stack: creating Swarm services

~~~bash
docker stack deploy --compose-file stack.yml mystack
docker stack services mystack
docker stack ps mystack
docker stack rm mystack
~~~

`docker stack deploy` must run against a **Swarm manager**. It translates the stack definition into Docker **services** with desired states. The Swarm scheduler assigns **tasks** to eligible nodes, each task normally running one managed container instance. On node or task failure, the orchestrator spawns replacement tasks to match replica policy.

~~~mermaid
flowchart TB
    U["Operator / CI"] -->|"docker stack deploy -c stack.yml demo"| M["Swarm manager\nservice spec + scheduling"]
    M -->|"desired replicas / tasks"| W1["Node A\nDocker Engine"]
    M -->|"desired replicas / tasks"| W2["Node B\nDocker Engine"]
    M -->|"desired replicas / tasks"| W3["Node C\nDocker Engine"]
    R[("Container registry\nimages + digests")] --> W1
    R --> W2
    R --> W3
    W1 -.-> O["Overlay network / service discovery"]
    W2 -.-> O
    W3 -.-> O
~~~

This diagram assumes a multi-node Swarm. In a **single-node** lab, the manager can also run tasks; that lets you practice CLI workflows yet **does not prove high availability**.

### 1.3. Quick comparison

| Criterion | `docker compose up` | `docker stack deploy` |
| --- | --- | --- |
| Deployment unit | Project containers on one Engine | Swarm stack of services/tasks |
| Multi-node orchestrator | No | Yes, via Swarm scheduler |
| Where command runs | Engine supporting Compose | **Swarm manager** |
| Input format | Modern **Compose Specification** | **Legacy Compose v3** per Docker docs |
| `build:` at deploy | Compose CLI can build | **Does not build**; warns ignored |
| Images | May reside solely locally | All nodes must pull exact image, usually from registry |
| Scaling | `docker compose up --scale web=3` | `deploy.replicas` / `docker service scale` |
| Desired state | Container-oriented | Service-oriented; scheduler reconciles tasks |
| Service access | DNS on project networks | Swarm service discovery via overlay/VIP/DNSRR |
| Port publishing | Host mapping for Compose containers | Service port, defaulting to **ingress routing mesh** |
| Rolling updates | Compose recreate/up workflows | Swarm `deploy.update_config` and rollback |
| Secrets/configs | Compose mechanism per platform | Swarm objects distributed by managers to tasks |
| Logs | `docker compose logs` | `docker service logs` (log-driver dependent) |
| Removal | `docker compose down` | `docker stack rm` |

**Remember:** Docker CLI and the Compose plugin evolve across versions. Check which schema/flags your exact Docker Engine and Compose versions support; never infer from local YAML execution that Swarm honors every field.

## 2. Prerequisites for deploying a stack

### 2.1. Confirm Docker context and Swarm state

Before running cluster-mutating commands:

~~~bash
docker context show
docker version
docker info --format '{{.Name}} {{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'
docker node ls
~~~

`docker node ls` works only when targeting an authorized manager. If context points to a remote production Engine, **never** run `docker swarm init` to start a lab. Use a dedicated lab Engine or follow admin guidance.

On a fresh Docker Engine **strictly dedicated to lab use**, initialize a single-node swarm:

~~~bash
# ONLY run on a fresh lab Engine not in a Swarm; never on production clusters.
docker swarm init
~~~

Then verify:

~~~bash
docker node ls
docker info --format '{{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'
~~~

In a single-node swarm, this node acts as manager and runs tasks. Multi-NIC hosts or real clusters require configuring advertise/listen/data-path addresses per network design—never guess interfaces.

### 2.2. Managers, workers, and quorum

Manager nodes maintain service specs, consensus, and scheduling; worker nodes execute tasks and run containers. `docker stack` and `docker service` management commands go to a manager.

Production clusters require a **quorum** plan for Raft managers (typically odd counts matching HA needs), backups/restore, and protected join tokens. Losing quorum blocks administrative updates even while running tasks keep serving.

**Never host all secrets, private keys, and Swarm management on a single laptop while claiming production HA.** Single-node Swarms fit labs or low-availability risk profiles only.

### 2.3. Networking required for multi-node stacks

Per Docker's Swarm/overlay docs, default ports between **member Docker hosts** include:

| Protocol/port | Purpose | Security note |
| --- | --- | --- |
| TCP 2377 | Swarm management/control plane | Open strictly between authorized nodes/management paths |
| TCP/UDP 7946 | Node discovery/gossip | Restrict to cluster network |
| UDP 4789 | Overlay/VXLAN data path | Never expose to public Internet |
| Service published port | Application client ingress | Open strictly per threat model |

An overlay can fail due to firewalls or MTU even when tasks report `Running`. Test real node-to-node connectivity rather than disabling host firewalls.

### 2.4. Images must run on every eligible node

When mixing `linux/amd64` and `linux/arm64` nodes, registry references must publish multi-arch manifests, or placement/platform constraints must restrict tasks to compatible nodes. Passing `docker build` locally on a manager is never enough.

**Typical error clues:** service stuck at `0/3`, `docker service ps --no-trunc` reporting pull errors, manifest mismatches, or tasks crashing with `exec format error`.

## 3. Core insight: `docker stack deploy` uses legacy Compose v3

Per official Docker documentation, `docker stack deploy` accepts **legacy Compose file version 3** (Compose V1), whereas the modern **Compose Specification** is not fully compatible. This is a structural parser difference—**not merely missing a `version:` line**.

For Swarm stack files, you can write:

~~~yaml
version: "3.8" # Legacy Compose v3 for docker stack deploy
services:
  web:
    image: nginx:stable-alpine
    deploy:
      replicas: 2
~~~

In modern `docker compose` V2, top-level `version` is treated as **obsolete/informational** (often emitting warnings) while parsing against the Compose Specification. Changing `version: "3.8"` to `version: "3.9"` **does not convert** Compose-only fields into supported Swarm features.

### 3.1. Distinguishing parsed, warned, ignored, and applied

A YAML field may be:

1. **Applied** to the Swarm service spec.
2. **Accepted yet ignored**, printing `Ignoring unsupported options: ...`.
3. **Rejected** on parse due to unsupported schema/values.
4. **Applied with different semantics** than `docker compose up`, such as published ports.
5. **Applied yet environment-dependent** (node-local paths, registry auth, available platforms).

Never treat a zero exit code from `docker stack deploy` or `Creating service` output as proof all YAML fields took effect. **Inspect service specs and verify live tasks.**

### 3.2. One completely shared file rarely works cleanly

A local development Compose file might look like:

~~~yaml
services:
  api:
    build: .
    profiles: ["dev"]
    container_name: fixed-api
    volumes:
      - ./src:/app/src
    depends_on:
      db:
        condition: service_healthy
~~~

This describes a **local dev workflow**, not a valid Swarm production stack. Issues: no image build occurs; `profiles` does not gate stack services; fixed container names clash with task replicas; relative bind mounts point to local paths absent on scheduled worker nodes; and health-conditioned `depends_on` does not enforce Swarm gates.

**Recommendation:** keep local dev Compose files separate from **dedicated stack files** specifying runtime images, deploy policies, overlays, secrets/configs, and multi-node storage/placement. If sharing base files with overrides, inspect **merged results with `docker stack config`** and never push modern Compose V2 files directly to Swarm without auditing.

## 4. Compatibility matrix: what works and what causes confusion?

This table highlights the **most impactful differences**—not an exhaustive list across every Docker Engine/CLI release. Always verify with `docker stack deploy --help`, `docker stack config`, deploy warnings, and `docker service inspect`.

| Field / mechanism | `docker compose up` | `docker stack deploy` | How to design for Swarm |
| --- | --- | --- | --- |
| `services.*.image` | Uses image, may pull | **Supported**; task nodes must pull it | Push to registry, pin digests |
| `services.*.build` | **Builds** from Dockerfile | **Ignored / does not build** | Build and push **before** deploy |
| `services.*.depends_on` | Compose startup order/health gates | **Not a stack dependency gate**; won't wait for healthy | App retries/backoff, separate migration jobs |
| `services.*.container_name` | Fixed Compose container name | **Unsuitable** for Swarm-named task containers | Use **service DNS**, labels, service/task IDs |
| `services.*.profiles` | Filters services via Compose CLI | No equivalent profile activation | Separate stack/override files |
| `services.*.develop`/`watch` | Local dev sync loop via Compose CLI | Not a Swarm deployment mechanism | Build images in CI, deploy immutable artifacts |
| `services.*.restart` | Single-container restart policy | Do not rely on this for Swarm tasks | Use `deploy.restart_policy` |
| `services.*.deploy.replicas` | Partially handled by Compose V2 | **Swarm service replicas** | Desired replicas in stack |
| `deploy.mode` | No Swarm scheduler | `replicated`/`global` | Choose appropriate mode |
| `deploy.placement` | Single-host only | **Swarm placement constraints/preferences** | Labels, node roles, capacity |
| `deploy.resources` | Compose-supported subset | CPU/memory reservations and limits for Swarm | Set budgets, verify service spec |
| `deploy.update_config` | Not Swarm rolling update | **Swarm rolling update** | Parallelism, delay, monitor, failure_action |
| `deploy.rollback_config` | No Swarm rollback workflow | **Swarm rollback policy** | Retain old images and test rollback |
| `ports` | Host port mapping on current Engine | **Service publish**, defaulting to ingress mesh | Distinguish `ingress` vs. `host` |
| `ports` with `127.0.0.1` IP | Binds host loopback on Compose container | Never rely on this to lock down Swarm ingress | Firewalls/LBs/network policy; check `mode` |
| `networks` | Local bridge/user-defined networks | Multi-node overlay networks | Design overlays, DNS, MTU |
| `volumes` | Local Engine named/bind volumes | Mounts work, **yet node moves break local data** | Shared/replicated storage, placement, backups |
| `secrets` | Compose file/local delivery | **Swarm secrets** | Create/scope properly; version/rotate |
| `configs` | Compose/platform dependent | **Swarm configs** | Non-sensitive only; version to update |
| `environment` | Env vars passed to process | Env vars passed to service tasks | Keep passwords out of YAML and specs |
| Auto-load `.env` | **Yes**, Compose CLI feature | **No** automatic `.env` loading | Export vars in CI or render safely |
| `healthcheck` | Container health, feeds `depends_on` | Task health signal; **does not gate `depends_on`** | Meaningful probes, app reconnect/retries |
| `labels` vs. `deploy.labels` | Multi-level labels | **Service labels and task container labels differ** | Verify which layer integrations read |
| `scale`/`docker compose up --scale` | Scales Compose containers | Not stack deploy syntax | `deploy.replicas` or `docker service scale` |
| `docker compose run/exec` | Interacts with project containers | No direct stack equivalent | Use `docker service`, task logs, job services |

### 4.1. Why ignored `build` directives are easy to miss

Suppose:

~~~yaml
version: "3.8"
services:
  api:
    build: .
    image: local-api:dev
~~~

`docker compose up --build` builds `local-api:dev` from the current directory. With `docker stack deploy -c stack.yml mystack`, Swarm **never runs the Dockerfile**, even with `build: .` present. Docker docs explicitly highlight the warning:

~~~text
Ignoring unsupported options: build
~~~

If `local-api:dev` exists only on your laptop/manager, workers cannot pull from the manager's local image store, leaving tasks `Rejected`, `Preparing`, or looping on pull failures.

**Proper pipeline:** `docker buildx build` → push artifact to registry → verify digest/platform → `docker stack deploy` referencing `registry/...@sha256:...` or strictly controlled tags.

### 4.2. Why never use `depends_on` to ensure migrations or DB readiness

Local Compose V2 example:

~~~yaml
services:
  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy
~~~

This is local Compose syntax, creating no equivalent dependency graph or health gate in Swarm. In Swarm, `api` tasks can schedule and start while `db` is still unready—or `db` can reschedule onto another node later.

Resilient designs need:

- **Startup validation:** fail clearly on permanent misconfiguration.
- **Bounded retries/backoff:** retry transient DNS/TCP/503 errors cleanly.
- **Reconnect logic** if dependencies drop after startup.
- **Dedicated schema migration jobs** with locking, idempotency, and pipeline gates.
- **Healthchecks** reporting the app's own health rather than masking missing dependencies.

### 4.3. Why `container_name` is never reliable

In Swarm, service `mystack_api` may run three tasks across two nodes; the scheduler spawns replacement containers across scales, updates, and failures. Task containers receive orchestrator-managed names/IDs rather than sharing one fixed `container_name: api-fixed`.

Use:

~~~bash
docker service ls
docker service ps mystack_api
docker service inspect mystack_api
~~~

For communication **within a shared overlay network**, use service DNS (`api` or stack-scoped name) instead of physical container names. To identify specific tasks, check service/task IDs and node placement.

### 4.4. Restart policy uses different keys

Single-Engine Compose:

~~~yaml
restart: unless-stopped
~~~

In Swarm services, declare policy under `deploy`:

~~~yaml
deploy:
  restart_policy:
    condition: on-failure
    delay: 5s
    max_attempts: 3
    window: 60s
~~~

`condition` accepts `none`, `on-failure`, or `any` per service semantics. Never rely on top-level `restart: unless-stopped` in stacks expecting Compose-identical behavior.

**Note:** restart caps do not fix root causes. A broken `ENTRYPOINT` or missing secret still fails every task replacement, keeping replicas short.

### 4.5. Service labels vs. task container labels

~~~yaml
services:
  api:
    image: example/api:1
    labels:
      com.example.component: api-task
    deploy:
      labels:
        com.example.component: api-service
~~~

These two label scopes serve **different targets**: container metadata vs. service metadata. Reverse proxies and service discovery tools often read **service labels**, not container labels—verify which scope your tooling expects.

### 4.6. Keep `profiles`, `watch`, and dev-only configs out of stacks

Teams sometimes write:

~~~yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
  debug:
    image: alpine:3.21
    profiles: ["debug"]
~~~

These belong to **local Compose plugin workflows**, not Swarm orchestration. Production stack files should declare only deployable services with prebuilt artifacts. If a debug service is occasionally needed, use a reviewed override file or one-off procedure—never rely on `profiles` to stop Swarm from launching an unwanted service.

**Avoid:** hiding Compose-only keys inside `x-` extensions or YAML anchors assuming Swarm honors them. Anchors only reuse YAML text; they never make unsupported fields work.

## 5. Image registry: from Dockerfile to pullable images across every node

### 5.1. Why local images on the manager aren't enough

~~~mermaid
flowchart LR
    S["Source + Dockerfile"] --> B["Buildx build"]
    B -->|"push"| R[("Registry\nrepository:version/digest")]
    M["Swarm manager\nstack deploy"] -->|"service spec / image ref"| N1["Node A"]
    M -->|"service spec / image ref"| N2["Node B"]
    R -->|"pull"| N1
    R -->|"pull"| N2
~~~

Managers store service specs and orchestrate placement; they **never copy local image filesystems to workers** during `stack deploy`. In multi-node Swarms, **every node eligible for tasks** needs network, auth, TLS, and CA trust to reach the registry.

### 5.2. Illustrative pipeline

~~~bash
# Run on an authorized build/CI runner, not arbitrary workers.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

`registry.example.com` and tags are illustrative. Multi-platform builds require compatible Buildx builders, emulation, or native builders—**never claim the command passes blindly on any laptop**. Registries need push permissions and artifact retention policies.

After pushing, verify:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.2.3
~~~

Confirm the manifest/index digest and supported platforms. Pin the real digest in the stack:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
    deploy:
      replicas: 3
~~~

`REPLACE_WITH_REAL_DIGEST` is a **placeholder**, not a deployable hash. Pin verified published digests; for multi-platform indexes, each node's runtime selects the matching platform manifest.

### 5.3. Tags drift; digests keep artifacts immutable

`image: registry.example.com/team/api:latest` leaves services exposed to mutable registry tags. Stack deploy's `--resolve-image always` (default per CLI docs) queries the registry to resolve digests/platforms, yet permissions or registry errors can warn or fail resolution.

**Pin immutable tags and/or digests** in deployment pipelines, log build provenance, and audit running task digests. Never treat `docker stack deploy` alone as supply-chain verification without scanning and signature checks.

### 5.4. Private registries and `--with-registry-auth`

For private registries:

~~~bash
# Run only after logging in securely with appropriately scoped credentials.
docker stack deploy \
  --with-registry-auth \
  --compose-file stack.yml \
  mystack
~~~

`--with-registry-auth` forwards current registry credentials to Swarm agents per Engine support, enabling workers to pull private images. It **does not** replace secret/credential rotation, configure registry CA trust on nodes, or override organizational credential policies.

**Never pass registry passwords via CLI arguments or committed stack files.** Use CI secret stores, `docker login --password-stdin` where appropriate, read-only worker tokens, and rotation policies.

### 5.5. Image pull failures surface mainly in task history

A stack deploy can succeed immediately while the service sits at `0/3`:

~~~bash
docker stack services mystack
docker stack ps mystack --no-trunc
docker service ps --no-trunc mystack_api
~~~

Messages such as `No such image`, `pull access denied`, `manifest unknown`, `no matching manifest`, and TLS/x509 errors point to **registry/digest/credentials/platform**, not app code bugs.

## 6. Networking in stacks: overlays, service DNS, and routing mesh

Single-Engine Compose defaults to user-defined bridge networks. Swarm stacks require **overlay networks** spanning multiple nodes.

### 6.1. Overlay networks connect tasks across hosts

~~~yaml
version: "3.8"
services:
  api:
    image: registry.example.com/team/api:1.2.3
    networks:
      - backend
    deploy:
      replicas: 3

  worker:
    image: registry.example.com/team/worker:1.2.3
    networks:
      - backend
    deploy:
      replicas: 2

networks:
  backend:
    driver: overlay
~~~

Illustrative config, **no real registry**. When deployed as stack `shop`, the network is created with stack scope (usually `shop_backend`), and services are named `shop_api`, etc.; inside that shared network, services resolve each other using appropriate DNS aliases.

Applications must never hardcode task/container IPs—replacement tasks receive different IPs. Rely on **service discovery** with proper DNS refresh and reconnect logic.

### 6.2. VIP and DNS round-robin are two distinct modes

Swarm defaults to **virtual IP (VIP)** for internal service discovery:

~~~text
client task
   |
   +--> DNS: api -> VIP
                        |
                     load balancing
                        |
             +----------+----------+
             |          |          |
           task A     task B     task C
~~~

With `endpoint_mode: dnsrr`, DNS returns multiple task IPs instead of routing through a VIP load balancer. This choice affects connection pooling, DNS caching, client behavior, external LBs, and failover.

Example:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    deploy:
      endpoint_mode: vip
~~~

**Important restriction:** combining `endpoint_mode: dnsrr` with **ingress-mode published ports** is unsupported under Swarm rules. For DNSRR services needing external traffic, use an external load balancer or host-mode publishing and verify behavior.

### 6.3. Swarm published ports are not `127.0.0.1:host:container`

In local Compose:

~~~yaml
ports:
  - "127.0.0.1:18088:80"
~~~

binds the container port to loopback on the current Engine. In Swarm, published service ports default to the **ingress routing mesh**, accepting requests arriving on **any Swarm node** at that port and routing them to tasks on other nodes.

~~~mermaid
flowchart LR
    U["Client"] -->|"Node B:18088"| B["Node B\ningress routing mesh"]
    B --> N["Ingress overlay"]
    N --> A["Node A\nweb task 1:80"]
    N --> C["Node C\nweb task 2:80"]
~~~

**Never assume a host IP string in Compose syntax locks Swarm ingress down to `127.0.0.1`.** In stacks, use long port syntax and enforce firewalls, load balancers, and network policies to control exposure.

### 6.4. Long port syntax for ingress and host modes

Ingress routing mesh example:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18088
        protocol: tcp
        mode: ingress
    deploy:
      replicas: 3
~~~

In Swarm `ingress` mode, connections arrive across **nodes**—even taskless nodes—provided firewalls and routing permit. This is a **cluster-wide service endpoint**, not merely “host port on container 1.”

`mode: host` example:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18089
        protocol: tcp
        mode: host
    deploy:
      replicas: 1
~~~

In `mode: host`, published ports bind directly on nodes **running tasks**, bypassing the ingress routing mesh. With a fixed `published` port, multiple tasks of that service **cannot bind that port on the same node**, constraining scaling and placement unless enough nodes or an external LB exist.

**Do not confuse:** `mode: host` on a service port **is not** `network_mode: host` for container networking. Their config boundaries and consequences differ.

### 6.5. A free port on the manager doesn't guarantee deployability

In a single-node lab, port `18088` might already be bound by another container or host process. In multi-node clusters, ingress firewalls and routing mesh rules also apply. Check beforehand:

~~~bash
docker ps --format '{{.Names}} {{.Ports}}'
docker service ls
docker service inspect --format '{{json .Endpoint.Ports}}' SERVICE_NAME
~~~

`SERVICE_NAME` is a placeholder. If nonexistent, `docker service inspect` errors; use this when inspecting existing services.

**Safety:** the later lab publishes demo Nginx on `18088`. Run only on an isolated lab host authorized for that port. On hosts with public IPs, block untrusted clients via firewall—never mistake this demo for an authenticated/TLS production endpoint.

### 6.6. Overlays do not automatically encrypt all data flows

Swarm secures control-plane traffic, yet **application overlay traffic** must be assessed independently. For high-sensitivity workloads, evaluate Docker's overlay encryption option, application-level TLS, and network segmentation.

Never expose `2377/tcp`, `7946/tcp+udp`, or `4789/udp` to the public Internet. Cluster nodes need those ports open strictly among trusted cluster members.

### 6.7. Healthchecks do not replace external traffic policies

A `healthy` task can still sit behind a misconfigured external load balancer, and `2/2` tasks never prove user traffic crosses TLS/ACLs cleanly. Test from **real client locations** and separate:

- Does the service spec publish the port?
- Do node firewalls/cloud security groups permit connections?
- Is the ingress overlay healthy?
- Does the process listen on `0.0.0.0:target` inside the container?
- Does the reverse proxy target the right service DNS, protocol, and TLS?

## 7. Persistent storage in Swarm: which node holds the data?

This is the biggest difference when moving **stateful** stacks from one Engine to multiple nodes.

### 7.1. Local-driver named volumes stay per node

Example:

~~~yaml
version: "3.8"
services:
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data
    deploy:
      replicas: 1

volumes:
  db-data:
    driver: local
~~~

This is an **illustrative structure, not a production DB deployment**: PostgreSQL still needs secrets, initialization, backups, memory tuning, and consistency policies. With Docker's `local` driver, `db-data` is **storage local to whichever node currently runs the task**, not a shared disk magically present across all nodes.

If Swarm reschedules `db` from Node A to Node B, B creates an **empty local volume of the same name**, causing PostgreSQL to bootstrap a brand-new database—an effective data outage even while `docker stack services` displays `1/1`.

**Rule:** The Swarm scheduler orchestrates tasks, **never automatic volume data replication**.

### 7.2. Strategies for stateful services

| Strategy | When suitable | Limitations |
| --- | --- | --- |
| **Pin to node via placement constraint** | Lab or single-node instance bound to local disk | Losing that node makes the service unavailable |
| **Shared storage/volume plugin** | Multi-node driver with matching semantics | Verify consistency, fencing, and permissions |
| **External managed database** | Decouple DB availability from Swarm tasks | Requires separate networking, auth, backups, HA |
| **Database replication cluster** | DB natively designed for quorum/replication | High complexity; must handle split-brain/backups |
| **Stateless app + object storage** | Uploads/artifacts offloaded to durable object store | Requires transactional/access design |

Placement constraint example:

~~~bash
# Run only on an authorized Swarm with a real lab node; hostname must exist.
docker node update --label-add storage=lab-node NODE_NAME
~~~

In stack YAML:

~~~yaml
deploy:
  placement:
    constraints:
      - node.labels.storage == lab-node
~~~

**Warning:** placement merely tells the scheduler to pick a labeled node—it never protects against disk failure or replicates data. Missing nodes or typos leave tasks `Pending` indefinitely. Manage labels via managers rather than guessing hostnames.

### 7.3. Bind mounts across nodes are not portable either

Local Compose:

~~~yaml
volumes:
  - ./data:/var/lib/app
~~~

refers to a project-relative directory on **one host**. Swarm may place tasks on nodes lacking `./data` or holding completely different files. Legacy stack parsers/Engines often require absolute paths as well—**never rely on relative bind mounts as a portable cluster pattern**.

If bind mounts are unavoidable in Swarm, guarantee:

- Matching absolute paths pre-exist on **every eligible node**.
- Correct permissions, SELinux/AppArmor labels, and UID/GID.
- Consistent content across nodes as required.
- Explicit placement, routing, and backup design.

For small static configs, **Swarm configs** beat host bind mounts; for sensitive values, use **Swarm secrets** or a secret manager.

### 7.4. `docker stack rm` is not a “delete all data” button

~~~bash
docker stack rm mystack
~~~

This removes stack services and stack-owned resources (such as stack networks/configs/secrets per semantics), yet **does not delete volume data by default**. Swarm does not back up volumes, and volumes persist on nodes after services disappear.

Never equate `stack rm` with `docker compose down -v`. Nor should you run `docker volume prune --all` to “finish cleaning a stack” if unbacked-up databases or uploads remain—it can destroy data from other projects or unattached volumes.

### 7.5. Practice backups and restore drills

A solid stateful stack workflow:

1. Identify the volume backend/driver and which node holds live bytes.
2. Run DB-consistent backups (logical dumps, snapshots/WAL/replication).
3. Test restores in an isolated environment.
4. Define failover/fencing steps when nodes disconnect.
5. Test task rescheduling to prove storage identity stays intact.
6. Monitor volume capacity, quotas, IO, and permissions.

**Academic warning:** single-node Swarm demos never prove volume HA. Across multiple nodes, storage requires a **dedicated architecture**, never just a YAML `volumes:` key.

## 8. Swarm secrets and configs: supported, yet distinct from local lifecycles

### 8.1. Secrets and configs are Swarm objects

Swarm manages secrets/configs centrally on managers and distributes them to authorized tasks. **Secrets** protect sensitive payloads; **configs** distribute non-sensitive files like server configs.

| Type | Examples | Proper usage |
| --- | --- | --- |
| `secret` | DB passwords, TLS private keys | Restrict access; mount as secret files |
| `config` | Nginx configs, non-sensitive app settings | Mount config files; version changes |
| `environment` | Ports, log levels, non-sensitive flags | Visible in service/container inspect |
| Registry auth | Private image pull tokens | Manage separately with `--with-registry-auth` |

Never treat `environment: DB_PASSWORD=...` as a secure secret merely because it runs in Swarm. Env vars and specs leak via inspect, diagnostics, and unredacted logs.

### 8.2. Creating external secrets/configs via admin CLI

Pattern:

~~~bash
# After preparing source secret/config files on an authorized admin machine:
docker secret create app_db_password_v1 ./db-password.txt
docker config create app_nginx_conf_v1 ./nginx.conf
~~~

**Paths are illustrative; never commit real passwords to repos, command lines, logs, or study notes.** These commands create cluster-wide Swarm objects requiring admin permissions and naming/ownership/rotation policies.

Stacks can **reference external objects**:

~~~yaml
version: "3.8"
services:
  api:
    image: registry.example.com/team/api:1.2.3
    secrets:
      - app_db_password
    configs:
      - source: app_config
        target: /etc/myapp/app.conf

secrets:
  app_db_password:
    external: true
    name: app_db_password_v1

configs:
  app_config:
    external: true
    name: app_nginx_conf_v1
~~~

Using `app_nginx_conf_v1` for `/etc/myapp/app.conf` is just a naming example; in real projects, keep names consistent to avoid confusion.

### 8.3. Never update secrets/configs in place

Swarm secrets and configs are **immutable objects**. To change contents, create a new versioned object, update the stack reference, verify rollout, and remove the old object only once unreferenced.

Lifecycle flow:

~~~text
app_db_password_v1 -> tasks of service A
create app_db_password_v2
update service spec -> new tasks mount v2
verify app access and graceful rollback
remove v1 only after no service references it
~~~

Never print secret values into logs or inspect outputs to “check if rotation worked”—verify the referenced object version/name and confirm the app authenticates cleanly.

### 8.4. Local Compose secrets vs. Swarm secrets

Local Compose may bind-mount secret files directly, whereas Swarm manages secrets as **Swarm cluster objects**. Do not assume permissions, UID/GID, or rotation behavior from local Compose matches Swarm tasks—verify on the target platform and user.

When using `secrets: file: ./...` in a stack, protect source files **on the manager running deploy** and never commit credentials to Git. Enterprise workflows often prefer `external: true` with separate audited create/rotation steps.

## 9. Self-contained lab: deploying a two-service stack on a single-node Swarm

This lab uses **two public images** with **zero source builds**, focusing squarely on `docker stack deploy` and Swarm scheduling:

- `web`: Nginx serving HTTP on container port 80, two replicas, ingress published port `18088`.
- `worker`: Alpine shell running in foreground, printing a heartbeat roughly every 15 seconds, one replica.
- `app_net`: dedicated overlay network for the stack.

**No databases, named volumes, private registries, or secrets**, avoiding persistent data and extra credentials. This lab **never** uses `docker compose up` and **does not** demonstrate production HA: losing the sole node stops all tasks.

**Safety prerequisites:** run only on a Swarm-enabled lab Docker Engine you administer, able to pull public images, with port `18088` free. **Swarm ingress ports can open across all interfaces/nodes**; run only on an isolated host or behind client-restricting firewalls. On public Internet servers, **never deploy published ports without controlling exposure**.

### 9.1. Create a dedicated lab directory

~~~text
swarm-stack-lab/
└── stack.yml
~~~

Run all read/deploy commands from inside the directory containing `stack.yml`. Never create test files inside the learning-content repository; this is solely a learner guide.

Before starting:

~~~bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'
docker stack ls
docker service ls
docker ps --format '{{.Names}} {{.Ports}}'
~~~

If `swlab` already exists or port `18088` is occupied by another workload, **do not delete it**. Pick another stack name/port and substitute consistently. If Swarm is inactive, run `docker swarm init` only on a **dedicated lab Engine** as covered in Section 2.

### 9.2. Complete `stack.yml`

~~~yaml
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18088
        protocol: tcp
        mode: ingress
    networks:
      - app_net
    deploy:
      mode: replicated
      replicas: 2
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: pause
        order: stop-first
      rollback_config:
        parallelism: 1
        order: stop-first
      resources:
        limits:
          cpus: "0.50"
          memory: 128M
        reservations:
          cpus: "0.05"
          memory: 32M

  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "while :; do echo worker-alive; sleep 15; done"
    networks:
      - app_net
    deploy:
      mode: replicated
      replicas: 1
      restart_policy:
        condition: on-failure
        delay: 5s
      resources:
        limits:
          memory: 64M

networks:
  app_net:
    driver: overlay
~~~

**Why is this file well-suited for stacks?**

- Both services use **public registry images**, avoiding `build:`.
- `deploy.replicas` defines desired tasks without `container_name`.
- `deploy.restart_policy` and `deploy.update_config` express Swarm behavior.
- Overlay network connects service tasks without relative bind directories.
- Omits `depends_on`, `profiles`, `develop.watch`, and local `.env`.
- Port `18088` publishes as **service-level ingress**, not a loopback-only claim.

**Image tag note:** `nginx:stable-alpine` is a **mutable tag**, and `alpine:3.21` can also receive patch rebuilds. These keep the lab simple without pretending to be immutable. In CI/production, scan CVEs/SBOMs/provenance and pin digests per policy.

**Security note:** `worker` prints a fixed string without touching real apps or sensitive data. Production workers need `SIGTERM` handling, ACK/retry/idempotency, and secrets.

### 9.3. Validate configuration with `docker stack config`

~~~bash
docker stack config --compose-file stack.yml
~~~

This parses/merges/interpolates using the stack parser and prints the effective config. Verify:

- Exactly two services (`web`, `worker`)?
- `web.deploy.replicas` = `2`, `worker` = `1`?
- Port `target: 80` / `published: 18088`, `mode: ingress`?
- Network `app_net` uses `driver: overlay`?
- Any warnings or unsupported options?

**Never** rely solely on `docker compose config`, as Compose V2's parser differs from legacy stacks. A file valid under Compose V2 can fail or behave differently in Swarm.

**Note:** `docker stack config` prints interpolated environment values. With sensitive registry URLs or secrets, run only in controlled environments and never paste full outputs publicly.

### 9.4. Deploy the stack from the manager

~~~bash
docker stack deploy --compose-file stack.yml swlab
~~~

Illustrative output:

~~~text
Creating network swlab_app_net
Creating service swlab_worker
Creating service swlab_web
~~~

This is **not** live captured output; order and exact lines vary by Docker version and scheduler. `deploy` returns immediately after submitting the spec—**never equate “Creating service” with Running/healthy replicas**.

### 9.5. Verify task convergence

~~~bash
docker stack ls
docker stack services swlab
docker stack ps swlab --no-trunc
docker service ls
docker service ps --no-trunc swlab_web
docker service ps --no-trunc swlab_worker
~~~

Expected once image pulls and scheduling finish:

~~~text
NAME           MODE          REPLICAS
swlab_web      replicated    2/2
swlab_worker   replicated    1/1
~~~

Above lines highlight key columns; real CLI output also shows `IMAGE`, `PORTS`, and `ID`s. If stuck at `0/2` or `1/2`, read **task history and errors** rather than waiting indefinitely or re-running deploy blindly.

In a single-node Swarm, both web tasks and the worker task run on the manager node—this **does not demonstrate** multi-host HA.

### 9.6. Inspect service specs and logs

~~~bash
docker service inspect --pretty swlab_web
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Image}}' swlab_web
docker service inspect --format '{{json .Endpoint.Ports}}' swlab_web
docker service ps --no-trunc swlab_web
docker service logs --timestamps --tail 30 swlab_worker
~~~

`docker service logs` aggregates task logs when supported by the logging driver and Engine setup. Per Docker CLI docs, `service logs` supports `json-file` and `journald` in supported configurations; other drivers require reading from the configured logging backend.

### 9.7. Test the published port via the routing mesh

On the firewall-controlled lab host:

~~~bash
curl --connect-timeout 2 --max-time 8 http://127.0.0.1:18088/
~~~

Expect Nginx's default HTML. `curl` runs from the **host/shell**, not inside containers. If using a remote Docker context, `127.0.0.1` on your laptop is **not** the manager node's address; use an authorized routable node IP.

In multi-node Swarms, published ingress ports answer across nodes via the routing mesh unless blocked by firewalls, LBs, NAT, cloud security groups, or OS network configs. **Never open public firewalls just for a simple lab.**

### 9.8. Scaling via `service` vs. reconciling with the stack file

To observe desired-state reconciliation on the **verified lab stack**:

~~~bash
docker service scale swlab_web=3
docker stack services swlab
docker stack ps swlab --no-trunc
~~~

After scaling, the service reaches `3/3` with capacity. Yet `stack.yml` still specifies `replicas: 2`. Re-deploying from the file:

~~~bash
docker stack deploy --compose-file stack.yml swlab
docker stack services swlab
~~~

reconciles desired state back to **2 replicas** if the file spec remains unchanged. That is why manual `service scale` tweaks without updating source config drift and revert.

**Source of truth:** keep Git-reviewed stack manifests, CI release versions, or a dedicated state controller aligned—manual `docker service update/scale` edits are overwritten on the next `stack deploy`.

### 9.9. Adjust replicas via the file

In `stack.yml`, change `web` to:

~~~yaml
deploy:
  mode: replicated
  replicas: 3
~~~

(preserving other fields) and re-deploy:

~~~bash
docker stack config -c stack.yml
docker stack deploy -c stack.yml swlab
docker stack services swlab
~~~

Set `replicas: 2` and re-deploy to restore baseline. In multi-node Swarms, tasks distribute per constraints, resources, and available nodes.

### 9.10. Lab cleanup: remove only your own stack

After verifying the stack name and confirming tasks are no longer needed:

~~~bash
docker stack services swlab
docker stack rm swlab
~~~

Swarm removes stack services, tasks, and stack-managed networks asynchronously—verify completion with:

~~~bash
docker stack ls
docker service ls
docker network ls
~~~

Never run `docker system prune -a --volumes` to clean a lab stack. **Never run `docker swarm leave --force`** if the Engine hosts other clusters, data, or workloads; this lab never requires leaving Swarm mode. On stateful production stacks, volumes persist after stack removal.

### 9.11. If lab prerequisites aren't met

If the Docker Engine is not a Swarm manager, targets production/remote hosts, or cannot open port `18088` per policy, **study the examples and run config-validation commands only in permitted environments**. Never initialize a new Swarm on an active cluster, delete existing services, or open public firewalls just to run a lab command.

## 10. Stack update lifecycle: re-deploy, rolling updates, and rollback

Running `docker stack deploy -c stack.yml swlab` a second time **updates** the existing stack's service specs in place rather than launching new local Compose containers. Changing image references, env vars, resources, or task templates triggers Swarm task replacements.

### 10.1. Service-level rolling updates

Example:

~~~yaml
deploy:
  replicas: 4
  update_config:
    parallelism: 1
    delay: 10s
    monitor: 30s
    max_failure_ratio: 0
    failure_action: rollback
    order: stop-first
  rollback_config:
    parallelism: 1
    delay: 10s
    order: stop-first
~~~

This illustrates update policy fields placed inside a valid **service** definition. `parallelism: 1` replaces one task per batch, `delay` spaces batches, `monitor` watches for crashes, and `failure_action` sets the reaction to update failures.

**Important:** Swarm rolling updates only protect reliably when apps have proper health/readiness, graceful shutdown, and compatible data/API schemas. The scheduler never verifies whether a `Running` task executes business logic cleanly.

### 10.2. `stop-first` vs. `start-first`

| Order | General behavior | Trade-off |
| --- | --- | --- |
| `stop-first` | Stops old task before starting replacement in batch | Can reduce capacity temporarily |
| `start-first` | Starts new task first, then stops old task | Needs spare capacity; beware host-bound ports and stateful locks |

With `mode: host` and a fixed published port on a single-port node, `start-first` collides because old and new tasks fight for the port. Ingress mode avoids that port collision, yet still requires headroom and readiness.

### 10.3. Updating images via stack file rather than manual service updates

When CI releases a new version:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.4
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: rollback
~~~

After verifying the registry image/digest, apply:

~~~bash
docker stack config -c stack.yml
docker stack deploy -c stack.yml mystack
docker stack ps mystack --no-trunc
docker service inspect --pretty mystack_api
~~~

Image and stack names are placeholders. Never roll untested tags straight to production `api`; ensure backward-compatible DB migrations, secret/config versioning, and rollback plans.

### 10.4. `docker service update` and rollback

For an existing service, inspect or act via:

~~~bash
docker service inspect --pretty swlab_web
docker service ps --no-trunc swlab_web
~~~

When an update fails, Swarm rolls back per `update_config.failure_action: rollback`, or an operator can run:

~~~bash
# ONLY run when authorized to roll back this service after verifying update history.
docker service rollback swlab_web
~~~

Service-spec rollback **never reverses database schemas, data migrations, external side effects, externally rotated secrets, or purged registry images**. Pair stack manifests with compatible data-recovery procedures.

### 10.5. Scope of `docker stack deploy --prune`

~~~bash
# WARNING: removes existing stack services absent from the current manifest.
docker stack deploy --compose-file stack.yml --prune swlab
~~~

`--prune` on `docker stack deploy` removes **services belonging to that stack that are no longer declared in the manifest**. It is **not** `docker system prune` and does not delete unrelated images, volumes, or caches.

**Trap:** if CI accidentally passes the **wrong Compose file, missing override, or profile**, an active production service missing from the merged manifest gets deleted by `--prune`. Audit merged manifests, service inventories, and ownership before enabling `--prune` in production.

### 10.6. `--detach` does not mean the rollout succeeded

`docker stack deploy` by default can **return before services converge** (with `--detach` options varying by Docker version to wait/not wait for convergence); even when waiting, latent bugs can surface afterward.

CI/CD pipelines should verify at least:

1. `docker stack services` → desired vs. running replicas.
2. `docker stack ps --no-trunc` → task failures/rejections.
3. `docker service inspect` → image digest, update status, endpoints, resources.
4. `docker service logs`/centralized logs → app startup/health.
5. **Real client smoke tests** and business transaction checks.

**Never treat `docker stack deploy` exiting 0 as “release succeeded.”**

## 11. `docker stack config`, environment variables, and multiple config files

### 11.1. `docker stack config` is the stack parser/renderer

~~~bash
docker stack config --compose-file stack.yml
~~~

Reads, merges, and interpolates supported values, printing the final rendered stack model. This is an **essential validation step**, though it never pulls images, mounts volumes, or schedules tasks.

Multiple files:

~~~bash
docker stack config \
  --compose-file stack-base.yml \
  --compose-file stack-prod.yml
~~~

File order and merge rules determine final values via the **legacy stack parser**. Inspect the merged image, replicas, networks, ports, volumes, and secrets for each service—never read individual files in isolation.

### 11.2. Does not auto-load `.env` like `docker compose`

Docker docs specify that automatic variable substitution from `.env` files is a **Docker Compose CLI feature**, not automatically supported by `docker stack deploy`.

Example:

~~~yaml
version: "3.8"
services:
  web:
    image: "nginx:${NGINX_TAG}"
    deploy:
      replicas: 2
~~~

If a local `.env` defines `NGINX_TAG=stable-alpine` yet the variable **was not exported into the process environment**, stack deploy substitutes an empty string or fails/uses the wrong tag.

In POSIX shells, for **non-sensitive** values:

~~~bash
export NGINX_TAG=stable-alpine
docker stack config -c stack.yml
docker stack deploy -c stack.yml swlab
~~~

In PowerShell, set environment variables appropriately (`$env:NGINX_TAG = "stable-alpine"`). Never inject real secrets into interpolated variables and print `stack config` into public logs. In CI, manage and validate variables **before** submitting the stack spec.

### 11.3. YAML interpolation vs. container environment variables

A file containing:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    environment:
      APP_MODE: "production"
      SERVICE_PORT: "8080"
~~~

passes those runtime env vars into task containers—distinct from `${IMAGE_TAG}` interpolated by the stack CLI when reading YAML.

For passwords/tokens, prefer **Swarm secrets** read by the app from `/run/secrets/...` or configured paths rather than baking plaintext secrets into images, command args, or env vars.

### 11.4. Avoid double interpolation when piping

Docker CLI supports reading stack manifests from stdin:

~~~bash
docker stack deploy --compose-file - mystack
~~~

When piping `docker stack config | docker stack deploy -c -`, interpolation can run **twice**, mangling literal `$` patterns (such as regexes or app variables). Docker docs recommend `--skip-interpolation` appropriately when piping:

~~~bash
docker stack config -c stack.yml --skip-interpolation |
  docker stack deploy --compose-file - mystack
~~~

**Do not skip validation with this pattern:** un-interpolated variables survive until the deploy step, so inspect expected output and test `$` escaping in a lab. When rendering YAML with external tools, avoid accidental second-pass interpolation.

### 11.5. `docker compose config` does not replace `docker stack config`

~~~bash
docker compose -f compose.yaml config
docker stack config -c stack.yml
~~~

The two commands can:

- Validate against **different schemas**.
- Apply **different `.env` loading rules**.
- Normalize `ports`, `depends_on`, and `deploy` differently.
- Warn on or reject different keys.

**Capture and inspect `stack deploy` warnings**, especially `Ignoring unsupported options`. Treat ignored security, health, or storage options as defects to fix—never accept exit 0 as approval.

## 12. Diagnosing non-converging stacks and services

### 12.1. Start inspection from services, not random containers

~~~bash
docker stack services STACK_NAME
docker stack ps STACK_NAME --no-trunc
docker service ps --no-trunc STACK_NAME_SERVICE
docker service inspect --pretty STACK_NAME_SERVICE
docker node ls
~~~

In Swarm, services hold desired state while tasks hold current state and errors. If a service shows `0/3`, inspect **Pending / Rejected / Failed / Starting / Shutdown** tasks and node assignments. `docker ps` on a manager lists only **containers on that manager**, missing containers running on worker nodes.

**Never declare “no tasks exist” just because `docker ps` on the manager is empty.**

### 12.2. Root-cause matrix and first evidence

| Symptom | First hypothesis | Evidence |
| --- | --- | --- |
| `This node is not a swarm manager` | Targeting worker or non-Swarm Engine | `docker info`, context, role |
| `No such stack` | Wrong stack name or context | `docker stack ls` |
| `Ignoring unsupported options: build` | Stack relies on Compose `build` | Build/push CI artifact; inspect service image |
| `No such image` | Worker cannot pull artifact | `service ps --no-trunc`, registry access |
| `pull access denied` | Private registry auth missing/under-scoped | Agent access, `--with-registry-auth` |
| `no matching manifest` | Image lacks node's platform | Image index, architecture |
| `0/3` tasks, no suitable node | Placement constraints or resource reservations | `node ls`, `service inspect` |
| `0/3` with port conflict | Host-mode fixed port contention | Endpoint port spec, node ports |
| `2/3` steady, one task `Restarting` | App crash, healthcheck failure, or resource limit | Task history, app logs, node metrics |
| Stack deploys OK yet HTTP unreachable | Ingress/firewall/listener/port mismatch | Published port, network, `curl` from node |
| Service DNS won't resolve | Tasks not sharing overlay, or wrong name/alias | Networks/service spec |
| Database data “vanishes” after node move | Local volume not replicated | Node placement, driver/volume inventory |
| Secret file missing | Swarm secret not granted to service | Service spec, secret inventory/permissions |
| Config edited yet service sees old file | Configs are immutable; reference unchanged | Config name/version, service update |
| Update `paused` | `failure_action`, healthcheck, or task error | Service update status, task history |
| Rollback doesn't restore DB | Swarm rolls back service spec only | Migration/backup/restore plan |
| `stack rm` done yet disk retains data | Volumes/images/registries not auto-deleted | Docker volume/node inventories |

### 12.3. Node readiness, drain, and placement constraints

~~~bash
docker node ls
docker node inspect --pretty NODE_NAME
docker service inspect --pretty SERVICE_NAME
~~~

When a node is `Drain`, the scheduler places no new tasks on it. When resource reservations exceed schedulable capacity, tasks stay `Pending`; when a constraint requires `node.labels.storage == fast` and no node carries it, zero eligible nodes exist.

**Never delete placement constraints or bump replicas indefinitely just to hit desired counts**, especially on stateful services. Understand **why constraints exist** (data locality, CPU architecture, security zones, hardware).

### 12.4. Tasks failing due to image pull errors

Example:

~~~text
swlab_web.2   Rejected   "No such image: example/api:dev"
~~~

Check:

1. Does the image reference point to a valid registry?
2. Did CI push it, and does the tag exist?
3. Do scheduled nodes have network, TLS, and CA trust to the registry?
4. For private images, are auth tokens valid and read-scoped?
5. Does the image index include the node's OS/architecture?
6. Did the deploy pipeline pass the intended image ID/digest?

**Never run `docker build` manually on one worker as a cluster “fix.”** Publish pullable artifacts consistently across releases.

### 12.5. Reading logs from tasks on remote nodes

~~~bash
docker service logs --timestamps --tail 100 swlab_web
docker service ps --no-trunc swlab_web
~~~

If `service logs` is unavailable due to the logging driver, query centralized logs or access the specific node via admin procedures to inspect the task container. Never open root SSH across all nodes or mount the Docker socket into a task just to read logs.

**Recommended fields:** service ID, task ID, node ID, image digest, and deployment version in logs/monitoring. Because tasks are replaceable, relying solely on auto-generated container names impedes tracing.

### 12.6. Debugging overlays when services report `Running` yet requests fail

Logical trace order:

~~~text
service spec target/published/mode?
  -> app container listening on right interface?
  -> overlay endpoint / service DNS?
  -> ingress routing mesh?
  -> firewalls/security groups/NAT across nodes?
  -> TLS/LB/proxy/HTTP app behavior?
~~~

For cross-node traffic, check cluster ports (`2377`, `7946`, `4789`) **solely within trusted networks**, plus MTU/VXLAN behavior if large packets time out. Never disable iptables or open UDP 4789 Internet-wide to debug.

### 12.7. “Service Running” does not prove business-ready

An HTTP server can bind its port yet return `503` while DB migrations finish. A worker can print “started” without consuming queue messages. The Swarm scheduler monitors task lifecycles per signals/health policies, not business correctness.

Post-deploy verification needs:

- Meaningful app health/readiness probes.
- Request smoke tests or test queue job processing.
- Logs, errors, latency, and circuit-breaker metrics.
- Verification of DB schemas, configs, and secrets.
- End-to-end checks along real user traffic paths, not just manager loopback.

## 13. What actually applies from `deploy:` in a stack?

### 13.1. `replicas` and `mode`

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    deploy:
      mode: replicated
      replicas: 3
~~~

In `replicated`, Swarm maintains the requested task count subject to constraints and resources. In `global`, Swarm runs **one task per eligible node**, suited for agents/collectors. Never combine `replicas` with `mode: global` expecting a fixed count; those modes conflict in meaning.

### 13.2. `placement`: constraints and preferences

Example:

~~~yaml
deploy:
  placement:
    constraints:
      - node.role == worker
      - node.labels.zone == internal
    preferences:
      - spread: node.labels.rack
~~~

`constraints` filter eligible nodes; `preferences` guide spread within eligible nodes/capacity. On a single-node lab where the sole node acts as manager and runs tasks, `node.role == worker` leaves the service **unscheduled** because the node's role is `manager`, even though it can execute tasks.

In production, manage labels via audited Swarm administration rather than unverified hostnames. When zero nodes match constraints, `Pending`/0 replicas is correct scheduler behavior, not a YAML bug.

### 13.3. Resource reservations vs. limits

~~~yaml
deploy:
  resources:
    reservations:
      cpus: "0.25"
      memory: 128M
    limits:
      cpus: "1.00"
      memory: 512M
~~~

**Reservations** guide scheduler capacity accounting; **limits** enforce runtime ceilings. Even if a node has free physical RAM, exceeding schedulable reservations keeps tasks `Pending`. Exceeding runtime memory limits triggers kernel OOM kills and task replacements.

Do not use Compose V2's top-level `mem_limit`/`cpus` keys as substitutes for `deploy.resources` without checking the resulting Swarm service spec. Account for CPU/memory capacity across every node in multi-node clusters.

### 13.4. Restart policy and healthcheck

~~~yaml
deploy:
  restart_policy:
    condition: on-failure
    delay: 5s
    max_attempts: 5
    window: 60s
~~~

Swarm spawns replacement tasks on failure per policy. Yet a bad secret, entrypoint, or schema fails **systematically** across every node. Restarts never fix root causes—they fill logs, burn registry quotas, and flood DB connections.

**Healthchecks must test real functionality.** Checking `true` misses app deadlocks; probing with `curl` inside a distroless image lacking `curl` falsely fails every check. Failed healthchecks can trigger Swarm task replacement; test exact behavior against your service spec/version rather than staring only at `docker ps`.

### 13.5. Updates, rollback, and application compatibility

Swarm supports rolling updates/rollbacks, yet **cannot automatically revert**:

- Breaking database migrations.
- Side effects from already-processed jobs.
- Externally rotated secrets/credentials.
- New queue payload formats unreadable by old workers.
- User files written to local volumes on other nodes.
- Image artifacts garbage-collected from registries.

Design **expand–migrate–contract** or backward-compatible schemas/payloads, maintain backups, and retain old artifacts per policy.

## 14. From dev Compose to Swarm stack: a controlled migration workflow

Never merely swap `docker compose up -d` for `docker stack deploy`. Migrate layer by layer:

### Step 1 — Inventory current Compose setup

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml images
docker compose -f compose.yaml ps -a
~~~

Catalog:

- Services, image/build contexts, commands/entrypoints.
- Networks, host bindings, DNS, ports.
- Named/bind/anonymous volumes and data criticality.
- `depends_on`/healthchecks/readiness.
- Environments, `.env`, secrets/configs.
- Profiles, dev watch, bind-mounted source code.
- Restart/scale/resources/placement settings.
- External integrations, log pipelines, and backup procedures.

**Never paste full `docker compose config` outputs into public tickets if they contain secrets.**

### Step 2 — Classify fields into three buckets

| Bucket | Examples | Action |
| --- | --- | --- |
| **Keep in stack** | `image`, `deploy`, overlay `networks`, supported `ports`, secrets/configs | Convert to legacy v3 syntax and validate |
| **Move to CI/build** | `build`, `develop.watch`, dev source bind mounts | Build/push immutable images pre-deploy |
| **Redesign** | `depends_on`, fixed `container_name`, local volumes, localhost binds, `profiles` | Startup retries, service discovery, storage strategy, security policy |

**Example:** “the app depends on the DB” must not stay as `depends_on` in a stack—it becomes retry/reconnect logic, liveness/readiness checks, migration gates, and DB storage HA/backups.

### Step 3 — Design image and registry pipeline

1. Build final runtime images with Dockerfile/BuildKit/multi-stage.
2. Run tests/smoke tests, CVE/SBOM scans, and user/permission checks.
3. Publish images to a registry reachable by cluster nodes.
4. Record image digests, platforms, provenance, and credential scopes.
5. Verify pulls from representative nodes or CI matching target networks/OS.

### Step 4 — Design networking and access

1. Separate overlay networks for frontend/backend.
2. Decide which ports publish via ingress vs. host mode.
3. Configure firewalls, cloud security groups, and load balancers.
4. Define DNS/service discovery and TLS/egress restrictions.
5. Test from both external clients and internal cluster containers.

### Step 5 — Design state and secrets

1. Inventory data inside existing named/bind volumes.
2. Choose HA storage, managed DBs, or explicit placement policies.
3. Back up and rehearse restores **before cutover**.
4. Provision/rotate Swarm secrets/configs with versioning and access controls.
5. Verify non-root execution, mount permissions, and read-only paths.

### Step 6 — Author a dedicated stack file

Use legacy Compose v3 syntax accepted by the Docker stack parser, named clearly like `stack.yml`. Remove `build`, `profiles`, `container_name`, and Compose-only health gates that mislead readers.

### Step 7 — Validate, deploy to staging, and run fault tests

~~~bash
docker stack config -c stack.yml
docker stack deploy -c stack.yml stagingapp
docker stack services stagingapp
docker stack ps stagingapp --no-trunc
~~~

In an authorized staging/lab environment, test:

- Scaling, placement, and node failures per test plan.
- Secret/config rotation.
- Registry outages and pull failures.
- App startup retries when dependencies are unavailable.
- Routing mesh, published ports, and failover.
- Storage data consistency and backup/restore.
- Updates, rollbacks, traffic handling, and graceful shutdown.

### Step 8 — Deploy to production by digest and monitor

Require approvals, maintenance/rollback plans, and observability. Never stop testing just because `docker stack deploy` succeeded. Verify images/specs, desired/running replicas, app readiness, logs, data integrity, metrics, and real user paths.

### Step 9 — Document non-equivalent Compose behaviors

Sample cutover record:

~~~text
Compose field / local behavior:
Stack replacement / omission:
Reason:
Verification evidence:
Operational owner:
Rollback path:
Remaining risk:
~~~

Whenever a field is ignored (especially affecting security, health, or storage), track and resolve it—never declare migration finished just because the stack is “up.”

## 15. Common failure cases when moving from Compose to Stack

### Case 1 — Deploy shows no error yet image was never built

**Initial config:**

~~~yaml
services:
  api:
    build: .
    image: myapi:dev
~~~

**Symptom:** `docker compose up --build` works on a laptop; `docker stack deploy` prints `Ignoring unsupported options: build`, service sits at `0/1`, and tasks fail to pull `myapi:dev`.

**Cause:** `stack deploy` **does not build**, and worker nodes do not share local image stores.

**Fix:** build in CI, push `registry.example.com/team/myapi:<version>`, pin digest/version, and ensure workers have pull auth and matching architecture. Never copy tarballs manually to every node as a release policy.

### Case 2 — API starts before DB despite `depends_on`

**Symptom:** API tasks repeatedly end up `Rejected/Failed` or exit with `Connection refused`. Stack file still has:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

**Cause:** local Compose V2 health-conditioned `depends_on` is not an enforceable Swarm stack contract.

**Fix:** separate migration/init jobs from web replicas, add bounded retries/backoff and reconnects, and keep healthchecks focused on own health. Stateful DBs need storage/backup/leader-election architecture, not just TCP port checks.

### Case 3 — Fixed `container_name` breaks automation

**Symptom:** CI script runs `docker exec fixed-api ...` after `docker stack deploy` and fails with no such container.

**Cause:** Swarm assigns orchestrator-managed IDs/names to task containers rather than sharing one fixed name across replicas.

**Fix:** use service/task inventories, controlled exec on the task's node for debugging, or one-off job services; apps should communicate via DNS service names.

### Case 4 — Writing `127.0.0.1:18088` in Compose while stack opens service ports

**Symptom:** engineers expect the published port to bind only manager localhost, yet external nodes accept requests via the routing mesh.

**Cause:** applying Compose single-host IP binding assumptions to **Swarm published service ports**.

**Fix:** specify ingress/host modes explicitly, enforce firewalls and external LBs at trust boundaries, and test from untrusted clients rather than relying on `127.0.0.1` strings.

### Case 5 — Replica moves to another node and database “loses data”

**Symptom:** stack DB service shows `1/1 Running`, yet tables are empty after node maintenance.

**Possible cause:** service used a `driver: local` volume and rescheduled to another node; the new node created a **separate local volume** with the same logical name and zero old data.

**Fix:** halt further writes if split-brain/inconsistency is suspected, locate the original node/volume, and recover from durable storage. Design managed DBs, shared storage, replication, or pinned placement with backup/restore drills.

**Never** run `docker volume prune -a` to “clean old volumes” mid-investigation.

### Case 6 — `0/3` tasks due to constraints

**Config:**

~~~yaml
deploy:
  replicas: 3
  placement:
    constraints:
      - node.labels.zone == eu-west
~~~

**Symptom:** Swarm scheduler reports no suitable node despite multiple healthy cluster nodes.

**Cause:** zero nodes carry `zone=eu-west`, or capacity/availability fails.

**Fix:** inspect `docker node ls`, `docker node inspect`, labels, reservations/limits, and security/data locality. If the constraint enforces data residency, **never drop it** just to turn replicas green.

### Case 7 — Fixed host-mode port blocks scaling on one node

**Config:**

~~~yaml
ports:
  - target: 80
    published: 18089
    mode: host
deploy:
  replicas: 3
~~~

**Symptom:** on a single-node Swarm, only one task binds port 18089; the rest stay Pending/Rejected.

**Cause:** fixed host-mode ports conflict directly on the same node.

**Fix:** switch to ingress routing mesh if suitable, or spread across enough nodes with compatible bindings/external LBs rather than scaling blindly on one host.

### Case 8 — New secret doesn't appear because object name stayed the same

**Symptom:** `db-password.txt` was updated on the manager and `docker stack deploy` re-ran, yet tasks still see the old credential or fail on object conflicts.

**Cause:** Swarm secret/config objects are immutable; editing source files **never updates** existing Swarm objects mounted into tasks.

**Fix:** create `app_db_password_v2`, update stack references to v2, roll out and verify app connectivity, then revoke v1 after rotation completes. Never log credentials to verify.

### Case 9 — Image tag pushed again yet tasks run old build

**Symptom:** developer overwrites an existing tag and deploys, yet app behavior matches the previous build.

**Possible causes:** tag mutation, digest resolution/caching, registry propagation lag, wrong architecture push, or task rollback.

**Fix:** pin explicit digests in manifests, check `docker service inspect`, live task images, and registry indexes; enforce immutable release artifacts and audit trails. Never just `docker restart` a task container—the scheduler keeps the old spec until desired image updates.

### Case 10 — Service `2/2` yet HTTP 502

**Symptom:** Nginx/ingress proxy returns 502 despite `docker stack services` reporting full replicas.

**Possible causes:** app bound only loopback, wrong target port, overlay DNS failure, TLS/hostname mismatch, backend not yet ready, or misconfigured external LB routing.

**Fix:** inspect endpoint specs, task logs, healthchecks, service DNS/networks, test HTTP/TCP from right vantage points, and check firewalls/overlay/MTU. Never expose DB or metrics ports to the Internet just to test reachability.

### Case 11 — `docker compose config` passes yet stack parser drops fields

**Symptom:** local Compose validates cleanly, yet Swarm deployment behaves unexpectedly.

**Cause:** Compose Specification V2 and legacy stack v3 differ in supported features; `docker compose config` **is not** final stack validation.

**Fix:** validate with `docker stack config`, watch deploy warnings, compare against `docker service inspect`, test functionally, and maintain separate audited stack files.

### Case 12 — Running tasks diverge after manual CLI scale

**Symptom:** `docker service scale mystack_api=5` reached `5/5`, then reverted to `3/3` after the next CI stack deploy.

**Cause:** stack manifest still specifies `deploy.replicas: 3`, so re-deploy reconciles desired state back to 3.

**Fix:** track desired replicas in the Git/CI source of truth and integrate autoscaling workflows properly—never treat manual CLI scales as permanent while CI keeps deploying manifests.

### Case 13 — `docker stack rm` finished yet volumes still hold data

**Symptom:** services and networks are gone, yet nodes retain named volumes and files.

**Cause:** stack removal never auto-deletes persistent volumes; volumes—especially local ones—have independent lifecycles per node.

**Fix:** inventory volumes by node/driver/owner, back up, and decommission with approval. Never run `docker system prune -a --volumes` or `docker volume prune --all` to “finish cleaning” a shared cluster.

### Case 14 — Update paused because new tasks repeatedly fail

**Symptom:** rollout stops short of replicas, `docker service inspect` shows update status `paused`, and new tasks report `exec format error` or OOM.

**Cause:** `failure_action` paused rollout to contain blast radius. Pause works as designed; the bug lies in the artifact, platform, resources, or new code.

**Fix:** check `docker service ps --no-trunc`, image digest/platform, memory/health logs, roll back if needed, and fix CI/tests before re-deploying. Never switch `failure_action` to `continue` just to clear red alerts.

## 16. Security and operational guardrails for stack deployments

### 16.1. Manager privileges and Docker API

Anyone with Swarm manager privileges can launch services, mount volumes, and grant secrets per configured permissions—power spanning the entire cluster.

- Never mount `/var/run/docker.sock` into app containers just to run `docker stack deploy` from inside a workload.
- Use controlled CI runners/identities with scoped, audited credentials.
- Never paste manager join tokens or `docker swarm join-token manager` output into public tickets or logs.
- Protect Swarm CA/certificates with scheduled rotation and backups per official guidance.

### 16.2. Overlays aren't automatically secure

Overlay service DNS solves connectivity, never replacing:

- Network segmentation between frontend and backend.
- TLS across trust boundaries.
- Firewalls restricting management, gossip, and VXLAN ports.
- Per-node audits of published service ports.
- Ingress/egress policies for secrets, DBs, and admin APIs.

In particular, the **ingress routing mesh** makes published ports reachable across nodes, creating **broader exposure** than expected for engineers used to Compose's `127.0.0.1:...`.

### 16.3. Secrets, configs, and image chain of trust

- Grant secrets only to services needing them; never bake them into Dockerfiles or image layers.
- Keep configs non-sensitive—never use them as password stores.
- Distribute private registry auth through controlled channels and rotate when needed.
- Scan images, track SBOMs/provenance, pin digests, and verify target architectures.
- Never treat `--with-registry-auth` as image signature or integrity verification.

### 16.4. Least privilege and resource limits

Swarm passes supported user/capability/runtime flags in service specs, yet **never assume every local Compose privilege or kernel setting is honored by the stack parser**. Where policies mandate non-root execution, read-only filesystems, dropped capabilities, or seccomp, verify **both the service spec and running task containers**, backed by secure base images.

Resource reservations prevent nominal oversubscription during scheduling; limits bound runtime usage. Neither replaces measuring peak load, OOM behavior, and storage/network throughput.

### 16.5. Single-node labs are not production HA clusters

One manager offers zero quorum redundancy. Two replicas on the same host die together on host loss. Local volumes provide zero replication. Treat Swarm labs strictly as **orchestrator semantics practice**, never as proof of production RTO/RPO or SLO compliance.

### 16.6. Logging, metrics, and incident response

Monitor together:

- Desired/running replicas and task restarts/failures.
- Node availability, manager quorum, and resource capacity.
- Container/service health and application responses.
- Registry pull errors and digest/platform mismatches.
- Overlay connectivity, ingress requests, and LB health.
- Secret/config versions and deployment update status.
- DB/storage integrity, backups/restores, and replica state.

During incidents, preserve task history, sanitized `service inspect` outputs, and deployment change logs. **Never run `stack rm` or `system prune` before collecting evidence** unless executing an approved incident/rollback step.

## 17. Practice exercises and design scenarios

### Exercise A — Distinguishing Compose and Stack commands

A developer runs:

~~~bash
docker compose -f compose.yaml up --build -d
~~~

on a manager of a three-node Swarm, then claims the app scaled across all three nodes.

Answer:

1. Why is that claim **false** even though Docker Engine runs in swarm mode?
2. Which node actually hosts those Compose containers?
3. Which command deploys Swarm services/tasks from a legacy v3 stack file?
4. What privileges and node role are required to run it?
5. After deploy, which commands show replica counts and which nodes run each task?

### Exercise B — Fixing a Compose file with five Swarm incompatibilities

Local file:

~~~yaml
services:
  api:
    build: .
    container_name: my-api
    profiles: ["prod"]
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:17
    volumes:
      - ./pgdata:/var/lib/postgresql/data
~~~

**Task:** do not deploy this as-is. Describe at least **six changes** required before multi-node Swarm operation:

1. Move build/push to CI and pin image digests.
2. Replace `container_name` with service discovery and task identity.
3. Design explicit ingress exposure, port publishing, and firewalls.
4. Replace `depends_on` with readiness, retries, and migration strategies.
5. Switch to `deploy.restart_policy`, `deploy.replicas`, and resources.
6. Design multi-node volume/database storage, backups, and placement.
7. Remove reliance on `profiles` activation for production services.
8. Use secret management instead of plaintext DB passwords.

Build a “Compose behavior → Swarm replacement → verification evidence” table for each choice.

### Exercise C — Hands-on two-service stack on a single-node Swarm

Following Section 9 on an **isolated lab Engine**:

1. Verify context, manager role, and permission for port 18088.
2. Create `stack.yml` with 2-replica Nginx `web` and 1-replica Alpine `worker`.
3. Run `docker stack config -c stack.yml` and inspect output.
4. Run `docker stack deploy -c stack.yml swlab`.
5. Use `stack services`/`stack ps`/`service inspect`/`service logs` to verify `2/2`, `1/1`, and task placement.
6. If ingress testing is permitted by policy, verify HTTP on the published port.
7. Scale `web` to 3, re-deploy from the `replicas: 2` manifest, and explain why state reverts to 2.
8. Clean up with `docker stack rm swlab` and verify services/networks disappear.

**Never** remove or leave a Swarm used by other apps; never run global prunes.

### Exercise D — Calculating port publishing scope accurately

Suppose a Swarm has three nodes A, B, C; two `web` tasks run on A and C. Stack declares:

~~~yaml
ports:
  - target: 80
    published: 18088
    protocol: tcp
    mode: ingress
~~~

Answer:

- Can a client sending requests to `B:18088` be served, and why?
- Which network/firewall rules does the routing mesh require?
- What changes if switched to `mode: host`?
- With a fixed published host port, can three replicas bind on one node?
- Why is Compose's `127.0.0.1` binding insufficient to describe Swarm exposure?
- Describe ingress/egress tests that avoid exposing lab services to the Internet.

### Exercise E — Single-replica database rescheduled

Swarm runs a 1-replica DB service with a `local` named volume. The old task ran on Node A; after failure, the scheduler spawns a replacement on Node B.

1. Does Swarm copy volume data to B automatically?
2. Why can a `1/1 Running` service still lack old data?
3. When detected, what should you do to **stop writes into an empty DB** if inconsistency threatens?
4. What do placement constraints help with, and what do they **not** solve?
5. Choose among managed DB, shared volume plugin, or replication cluster for a given RPO/RTO.
6. Outline backup/restore drills and split-brain safeguards.

### Exercise F — Image registries and platforms

An image built on an Arm laptop is tagged `myapp:dev`. The Swarm has three `linux/amd64` workers.

1. Why can `docker stack deploy` on a manager create the service while failing to run tasks?
2. Distinguish `No such image`, `no matching manifest`, and `exec format error`.
3. How do Buildx `--platform` and OCI manifest indexes solve this?
4. Why must images live in a registry reachable by workers?
5. With private registries, what does `--with-registry-auth` solve, and what else still needs checking?
6. Why pin digests rather than relying on mutable tags?

### Exercise G — Secrets and configs don't auto-update

Secret `db_password_v1` is used by a stack; an operator edits `db-password.txt` and re-deploys, yet the app still reads the old value.

1. Can Swarm secrets be edited in place?
2. Outline the safe steps to create `db_password_v2`, swap references, and roll out.
3. When is it safe to delete secret v1?
4. Why never verify by running `cat /run/secrets/...` into CI logs?
5. Contrast secrets and configs regarding sensitivity and storage semantics.
6. With a non-root UID, how do you verify mount file permissions?

### Exercise H — Rolling update failed

A 4-replica service declares:

~~~yaml
deploy:
  update_config:
    parallelism: 1
    delay: 5s
    monitor: 20s
    failure_action: pause
~~~

The new image fails entrypoint execution with `permission denied`:

1. How many tasks can Swarm replace per batch?
2. Why does the rollout enter `paused`?
3. Which commands show exact task failures and image digests?
4. When do you roll back vs. fix the artifact and re-deploy?
5. Does switching `failure_action: continue` fix the root cause?
6. Does rolling back the service image roll back database migrations?

### Exercise I — Auditing Compose V2 files before stack deploy

A pipeline runs:

~~~bash
docker compose -f compose.yaml config
docker stack deploy --compose-file compose.yaml prod
~~~

and checks only the last exit code.

1. Why is valid `docker compose config` insufficient?
2. How should `docker stack config` be integrated instead/alongside?
3. How should `Ignoring unsupported options` warnings be handled?
4. How can `--prune` delete live services if an override file is omitted?
5. Why compare `service inspect` specs against live task state?
6. When piping `docker stack config | docker stack deploy -c -`, what is the double-interpolation risk?

### Exercise J — Writing a low-downtime migration plan

An app consists of `api` (public), `worker` (queue consumer), and `db` (stateful), currently running via local Compose with bind-mounted files.

Draft a plan covering:

- Building/pushing immutable multi-platform images.
- Legacy v3 stack configs and validation commands.
- Moving DB/volume data to durable storage with backup/restore drills.
- Swarm secrets/configs design and rotation.
- Ingress, internal overlay networks, load balancers, and firewalls.
- CPU/RAM reservations, replicas, and placement.
- Startup/reconnect/queue idempotency across task replacements.
- Rolling updates, health/readiness, rollbacks, and cutover.
- Monitoring image digests, task errors, readiness, and data integrity.
- Explicit **no-go criteria** blocking traffic cutover.

**Criterion:** clearly separate **Swarm scheduler process/task orchestration** from **storage/app mechanisms ensuring business data correctness**.

### Exercise K — Security review for a multi-node cluster

A team wants to “ship fast” by:

~~~text
Opening 2377/7946/4789 to the Internet
Publishing PostgreSQL 5432 on all nodes
Using :latest image tags
Mounting the Docker socket into the API container
Storing DB_PASSWORD in environment variables
Running local volumes with no backups
~~~

Classify each proposal as **unacceptable** or requiring redesign, explaining technical risks and safe alternatives:

1. Cluster control/overlay port scope.
2. Database network exposure.
3. Immutable images/digests and registry auth.
4. Docker API admin privileges.
5. Secret injection.
6. Storage replication, backup/restore, and placement.

### Exercise L — Production incident after deployment

Hypothetical timeline:

~~~text
10:00  CI builds v2 image on amd64; pushes tag v2
10:03  stack deploy v2 exits 0
10:04  api service shows 2/3 tasks
10:05  3rd task on arm64 node fails: no matching manifest
10:08  External LB API returns intermittent 502s
10:10  CI marks release successful
~~~

Write an incident note answering:

1. Which check did CI skip?
2. Did the image cover all scheduler-eligible platforms?
3. What do task history and service inspect reveal?
4. At what thresholds should the release halt or roll back?
5. After fixing, what must be tested for arm64 images and ingress paths?
6. How do you stop CI from trusting `stack deploy` exit code alone?
7. What evidence proves all replicas run the intended digest and serve cleanly?

## 18. Pre-, mid-, and post-stack-deployment checklist

| Item | Question to answer | Evidence |
| --- | --- | --- |
| Docker context | Which Engine/cluster does CLI target? | `docker context show` |
| Manager | Is the deployer connected to a valid manager? | `docker info`/`docker node ls` |
| Quorum | Are manager health/backups/consensus sound? | Cluster operations runbook |
| Schema | Does the file conform to legacy Compose v3? | `docker stack config` |
| Unsupported keys | Are `build`/`depends_on`/`profiles` ignored? | Parser/deploy warnings reviewed |
| Images | Built and pushed before deploy? | CI build/push receipt |
| Digest/platform | Can every eligible node pull the manifest? | Registry index/digest/platform check |
| Registry auth | Private registry creds/CA/TLS sound? | Pull test, secret/access audit |
| Source of truth | Manifest stores version/replicas/constraints? | Git review, release artifact |
| Service mode | `replicated`/`global` fits workload? | Service spec |
| Placement | Labels, node roles, and constraints valid? | `node ls`/`node inspect` |
| Resources | Reservations/limits fit capacity? | Node capacity/service inspect |
| Ports | Ingress/host mode and exposure intentional? | Ports spec/firewall/LB test |
| Overlay | Nodes communicate on cluster ports securely? | Network/security policy test |
| DNS | App uses service discovery over hardcoded IPs? | App config/connection tests |
| Dependencies | Not relying on Compose `depends_on` as a gate? | Retry/readiness design |
| Health | Healthcheck meaningful for workload? | Probe logs/smoke tests |
| Volumes | Not misusing local volumes across reschedules? | Storage architecture review |
| Backups | Database/queue/uploads restore-drilled? | Restore report |
| Secrets | Zero plaintext creds in images/specs/logs? | Secret manager/Swarm secret inventory |
| Configs | Immutability and versioning handled? | Config reference/rotation plan |
| Updates | Parallelism/delay/failure_action/rollback valid? | `deploy.update_config` |
| Application | App handles task replacement/`SIGTERM`? | Shutdown and retry tests |
| Convergence | Verified tasks converged beyond exit 0? | `stack services`/`stack ps` |
| Logging | Task logs accessible via driver/collector? | Central logs/`service logs` |
| Endpoints | Smoke-tested along real user paths? | HTTP/queue transaction checks |
| Data correctness | Business data and DB schemas intact? | DB integrity checks |
| Rollback | Old artifacts and compatible schemas ready? | Registry/backup/rollback drill |
| Cleanup | `stack rm` won't silently wipe stateful data? | Decommission/backup approval |
| Audit | Clear owner and release evidence recorded? | Change record |

## 19. Quick reference table

| Statement | True or false? | Explanation |
| --- | --- | --- |
| `docker compose up` on a Swarm manager spreads containers across cluster | **False** | Compose operates on the connected Engine, not Swarm scheduling |
| `docker stack deploy` can run from an ordinary worker node | **False** | Stack commands require cluster manager access |
| `docker stack deploy` builds Dockerfiles when `build: .` is present | **False** | Must build/push beforehand; `build` is ignored |
| Compose Specification V2 is 100% compatible with legacy stack v3 | **False** | Parsers and supported features differ |
| Adding `version: "3.8"` turns Compose V2 features into Swarm features | **False** | Unsupported fields must be removed or redesigned |
| `depends_on: condition: service_healthy` acts as a Swarm startup gate | **False** | Not equivalent; apps need readiness/retries |
| A Swarm service can run multiple tasks across nodes | **True** | Scheduler reconciles desired state |
| Fixed `container_name` works well for multi-replica services | **False** | Use service DNS and task identities |
| Swarm ingress published ports can accept traffic on taskless nodes | **True** | Routing mesh forwards per network/firewall |
| Fixed host-mode ports do not constrain scaling | **False** | Port collisions block multiple tasks per node |
| Swarm automatically replicates local named volumes across nodes | **False** | Local volumes remain node-scoped |
| `docker stack rm` automatically deletes all DB volumes | **False** | Persistent volumes retain independent lifecycles |
| Swarm secrets/configs can be updated in place | **False** | Create versioned objects and roll out |
| `.env` auto-loads in `docker stack deploy` like Compose CLI | **False** | Must inject/render explicitly |
| `docker stack config` validates against the stack parser | **True** | Yet never replaces runtime verification |
| `docker stack deploy` exiting 0 means all tasks are healthy | **False** | Must inspect replicas, task logs, and smoke tests |
| `docker service scale` updates `stack.yml` in Git | **False** | Next re-deploy reverts manual CLI changes |
| Swarm rollback automatically reverts DB migrations and external creds | **False** | Only the service spec reverts; manage data separately |

**Conclusion:** Deploying a Docker Swarm stack is never just **swapping one Compose command**. You must shift mental models from **local containers** to **service desired states and task scheduling**, from `build: .` to **registry image digests**, from local bridge ports to **overlays and ingress**, and from single-host bind/named volumes to **multi-node storage strategies**. Use legacy stack v3, validate with `docker stack config`, inspect `docker stack services`/`stack ps`, and rehearse updates/rollbacks, secrets, ingress, and real data in controlled environments. **Unsupported-option warnings are never minor**: an ignored field can cause services to boot prematurely, miss images, or expose ports wider than intended.

### Official references

- [Docker: Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Docker CLI: docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/)
- [Docker CLI: docker stack config](https://docs.docker.com/reference/cli/docker/stack/config/)
- [Docker CLI: docker stack services](https://docs.docker.com/reference/cli/docker/stack/services/)
- [Docker CLI: docker stack ps](https://docs.docker.com/reference/cli/docker/stack/ps/)
- [Docker CLI: docker stack rm](https://docs.docker.com/reference/cli/docker/stack/rm/)
- [Docker CLI: docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/)
- [Docker CLI: docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/)
- [Docker CLI: docker service logs](https://docs.docker.com/reference/cli/docker/service/logs/)
- [Docker CLI: docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/)
- [Docker: Swarm mode key concepts](https://docs.docker.com/engine/swarm/key-concepts/)
- [Docker: Run Docker Engine in swarm mode](https://docs.docker.com/engine/swarm/swarm-mode/)
- [Docker: Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/)
- [Docker: Manage swarm service networks](https://docs.docker.com/engine/swarm/networking/)
- [Docker: Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/)
- [Docker: Store sensitive data using Swarm secrets](https://docs.docker.com/engine/swarm/secrets/)
- [Docker: Store configuration data using Swarm configs](https://docs.docker.com/engine/swarm/configs/)
- [Docker: Compose Specification reference](https://docs.docker.com/reference/compose-file/)
- [Docker: Environment variable interpolation in Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker: Compose deployment specification](https://docs.docker.com/reference/compose-file/deploy/)
- [Docker: Build multi-platform images](https://docs.docker.com/build/building/multi-platform/)
- [Docker: Volumes and persistent data](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
