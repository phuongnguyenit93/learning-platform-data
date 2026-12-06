# Resolving Host Port Collisions Across Multiple Projects or Replicas

## Objectives and Context

In the **Ports and Access** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we use Docker Compose to spin up multi-container development or integration-testing stacks: `web`, `api`, Redis, databases, networks, volumes, environment variables, and healthchecks. When you need to run **two application instances on the same Docker Engine** or scale `web` to **multiple replicas**, a seemingly valid `ports:` configuration can trigger an error:

~~~text
Bind for 0.0.0.0:8080 failed: port is already allocated
~~~

The exact message varies across Docker Engine, operating systems, and Compose versions, but the root cause is usually the same: a listening endpoint on the **host** is already occupied.

A common misconception is: “Because we used two different project names, each project gets its own port 8080.” **Incorrect.** Project names help Compose namespace containers, networks, and many volumes per project, **they do not create separate TCP/UDP port spaces on the same host**.

After this lesson, you will be able to:

- Distinguish **host IP**, **host port**, **container port**, `tcp`/`udp` protocols, and project name.
- Read short and long `ports` syntax accurately, and distinguish port publishing, `expose`, and internal service-name communication.
- Identify which container or host process holds a port without hastily stopping the wrong application.
- Run two Compose projects concurrently using different host ports.
- Explain why `docker compose up --scale web=3` fails if replicas all publish one **fixed** host port.
- Solve collisions using automatic host ports, `docker compose port --index`, or a single reverse proxy/gateway architecture as the entry point.
- Practice and clean up resources intentionally without accidentally deleting named volumes holding data.

## 1. What Does a Port Mapping in Compose Mean?

Consider the configuration:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18101:80"
~~~

How to read it:

~~~text
Client on Docker host
        |
        | HTTP to 127.0.0.1:18101
        v
Host address:   127.0.0.1
Host port:      18101
Protocol:       TCP (default)
        |
        | Port publishing rule set up by Docker
        v
Container web:  port 80
        |
        v
Nginx must actually listen on port 80 inside the container
~~~

- **`127.0.0.1` on the left** is the bind address on the host. In standard Docker setups, connections to this published endpoint are for local host access.
- **`18101`** is the **host port**. It belongs to the Docker host's port space, not privately to a Compose project.
- **`80`** is the **container port**. Each container has its own network namespace in standard bridge mode, so multiple containers can all listen on port 80.
- **TCP** is the default protocol for `ports`; if the application uses UDP, specify that protocol explicitly.
- `ports` only publishes and forwards traffic: it **does not automatically start an HTTP server**. Nginx or your program must listen on the right container port and appropriate address, usually `0.0.0.0`.

### Host Port and Container Port Do Not Have to Match

Two projects can use:

~~~text
Project A: host 127.0.0.1:18101  -->  web-A:80/tcp
Project B: host 127.0.0.1:18102  -->  web-B:80/tcp
~~~

Having both containers use port 80 **internally** is completely normal. Only the published endpoints on the host must not collide.

If both projects share the configuration:

~~~yaml
ports:
  - "127.0.0.1:18101:80"
~~~

then **both containers request binding the exact same host endpoint**. When run together, one container will normally fail to publish its port.

## 2. Collision Rule: Host IP + Host Port + Protocol

In principle, Docker must create a usable listening endpoint on the host. Evaluate the tuple:

**`(protocol, bound host address, host port)`**

Examples:

| Configuration A | Configuration B | Expectation |
| --- | --- | --- |
| `127.0.0.1:18101:80/tcp` | `127.0.0.1:18101:80/tcp` | **Duplicate publish endpoint**, normally fails |
| `127.0.0.1:18101:80/tcp` | `127.0.0.1:18102:80/tcp` | Different host ports, no collision |
| `127.0.0.1:18101:80/tcp` | `127.0.0.1:18101:53/udp` | TCP and UDP are separate bind spaces; no collision merely for sharing a port number |
| `0.0.0.0:18101:80/tcp` | `127.0.0.1:18101:80/tcp` | May **collide**: `0.0.0.0` typically binds all IPv4 addresses on the host |
| `192.0.2.10:18101:80/tcp` | `192.0.2.11:18101:80/tcp` | In principle separable via two host IPs that **actually exist and are configured properly** |

`192.0.2.10` and `192.0.2.11` are **example addresses**, not suggestions to paste onto your machine. Specific Docker hosts, Docker Desktop, firewall settings, or bind rules have their own constraints. The most reproducible approach in dev/CI remains **different host ports** or **auto-assigned ports**.

### What If Host IP Is Omitted?

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18101:80"
~~~

When the host address is omitted, Docker normally binds the published port on **all interfaces** (`0.0.0.0`, and potentially IPv6 depending on configuration). That can make the application reachable from other machines, so it is **not safe by default** for databases or services under test.

In labs, prefer:

~~~yaml
ports:
  - "127.0.0.1:18101:80"
~~~

to restrict entry to the Docker host's loopback where appropriate. Even so, do not rely on loopback publishing as the sole security mechanism: Docker version, network paths, firewalls, host configuration, and Docker Engine access permissions also matter.

## 3. Project Name Isolates Containers, Not Host Ports

A project name can be set via:

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

Or via `COMPOSE_PROJECT_NAME`, the `name:` field in the Compose file, or the default directory-name rule. Project names normally give resources separate identifiers, for example:

| Resource | Project `app_alpha` | Project `app_beta` |
| --- | --- | --- |
| Auto-generated `web` container | `app_alpha-web-1` | `app_beta-web-1` |
| Default network | `app_alpha_default` | `app_beta_default` |
| Default named volume `cache_data` | `app_alpha_cache_data` | `app_beta_cache_data` |
| Host port `18101` | **Shared host port space** | **Shared host port space** |

Therefore:

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

does not automatically shift `ports: ["18101:80"]` to a different port in project B. `-p` in this position is shorthand for **`--project-name`**, not an auto-port-allocation flag.

**Watch out for a different command:** in `docker compose run -p 18101:80 ...`, `-p` is the option to **publish a port for a one-off container** because it sits under the `run` subcommand. Avoid copying commands without checking flag position and scope.

## 4. Distinguishing `ports`, `expose`, and Internal Connectivity

A common pattern:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "127.0.0.1:18110:8000"
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    networks:
      - app_net

networks:
  app_net: {}
~~~

From container `api`, Redis can be called via hostname `cache` and **container port** `6379` while both sit on `app_net`. Redis **does not need** `ports: ["6379:6379"]` for containers on the same network to communicate.

| Attribute | Purpose | Consumes a host port? |
| --- | --- | --- |
| `ports: ["18110:8000"]` | Publishes container port 8000 to host port 18110 | **Yes** |
| `ports: ["8000"]` | Publishes container port 8000 to a **Docker-chosen host port** | **Yes, though dynamically assigned** |
| `expose: ["8000"]` | Declares metadata about container ports used | **No** |
| Neither `ports` nor `expose` | Container can still listen and communicate over a shared network | **No** |
| `networks: [app_net]` | Attaches container to a network, enabling topology-based communication | **No** |

`expose` **is not a firewall** and does not make a process listen on a port. Even without `expose`, containers on a shared network can still connect to ports an application opens.

**Conclusion:** To avoid host port contention, ask first: *does this service really need to be published to the host, or only talk to other services?* Many databases, caches, and workers need no host publishing in Compose environments.

## 5. Configuring `ports` in Short and Long Syntax

### Short Syntax: Fixed Host Port

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18101:80"
      - "127.0.0.1:18443:443"
~~~

Two distinct published endpoints, typically for HTTP/HTTPS. `HOST_IP:HOST_PORT:CONTAINER_PORT` strings should **be quoted** so YAML does not misinterpret colon-containing strings.

For UDP, specify it explicitly:

~~~yaml
services:
  resolver:
    image: example/resolver:dev
    ports:
      - "127.0.0.1:18553:53/udp"
~~~

The image above **illustrates syntax only** and is not meant to be pulled in the lab. Matching port numbers for TCP and UDP do not represent the same socket.

### Short Syntax: Docker-Assigned Host Port

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "80"
~~~

Writing only `80` means publishing **container port 80** without pinning a host port. Docker picks an available host port, such as `52743`. The actual number is **not predictable** and can change when containers are recreated.

By default this form may publish on all interfaces. If loopback-only is desired, use long syntax with `host_ip`.

### Long Syntax: Explicit and Flexible

Fixed port:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18101"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

- `target`: port inside the container.
- `published`: desired host port; usually written as a string.
- `host_ip`: bind address on the host.
- `protocol`: `tcp` or `udp`; defaults to TCP.

To have Docker **pick the host port**, **omit `published`**:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

This pattern is useful for **multiple replicas** on one machine: all serve container port 80, while Docker assigns **different host ports**. Look up actual assignments with `docker compose port`; never hardcode a random port in tests.

Compose also supports a range `published: "18200-18220"` to pick a free port within an allowed window, though too narrow a range can still run out of ports. When using a range, size it for all services/replicas and other host processes.

## 6. Why Does `--scale` Fail with a Fixed Host Port?

Suppose:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18101:80"
~~~

The command:

~~~bash
docker compose up -d --scale web=3
~~~

asks to create three containers for the **same service**. Every replica receives the exact same `ports` configuration, meaning every container requests the same published endpoint `127.0.0.1:18101/tcp`.

~~~mermaid
flowchart TB
    H["Docker host<br/>127.0.0.1:18101/tcp"]
    A["web-1:80"] -->|"Requests bind 18101"| H
    B["web-2:80"] -->|"Requests bind 18101"| H
    C["web-3:80"] -->|"Requests bind 18101"| H
    H --> E["Only one valid bind point<br/>cannot grant the same port to all three"]
~~~

The command may fail on one replica after another container was already created; do not assume a failed command leaves **zero modified resources**. Always inspect `docker compose ps -a` and clean up the right project when needed.

### Two Reasonable Deployment Approaches

**Option A — One Dynamic Host Port per Replica**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

~~~bash
docker compose up -d --scale web=3
docker compose ps
docker compose port --index 1 web 80
docker compose port --index 2 web 80
docker compose port --index 3 web 80
~~~

Output looks like `127.0.0.1:52xxx`, with each replica using a **different host port**. `port` accepts `--index` to select a specific replica. This suits automation/integration tests capable of discovering dynamically assigned ports.

**Option B — One Gateway/Reverse Proxy Holding a Fixed Host Port**

~~~mermaid
flowchart LR
    CLIENT["Client / Test runner"] -->|"host:18110"| GW["gateway / reverse proxy<br/>single published port"]
    GW -->|"Docker network"| W1["web replica 1:80"]
    GW -->|"Docker network"| W2["web replica 2:80"]
    GW -->|"Docker network"| W3["web replica 3:80"]
~~~

In this approach, **only the gateway** publishes a host port. The `web` replicas declare no fixed `ports`; the gateway calls the replicas over the Docker network on their container port. This design fits when you need **one stable URL** backed by multiple replicas.

Note: **load balancing, service discovery, health checking, and updating replica addresses** must be supported and configured properly in the gateway/proxy. Simply adding a basic Nginx proxy does not guarantee it automatically refreshes replica endpoints when scaling or recreating containers.

### Do Not Use Static `container_name` When Scaling

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: fixed-web
~~~

Compose forbids scaling a service with a static `container_name` beyond one container, because every container requires a unique name in Docker Engine. Let Compose auto-generate names from project/service/index. **Fixing the host port while keeping `container_name` will still make scaling fail for another reason.**

## 7. Safe Diagnostic Procedure Before Changing Ports

Bind errors may come from another project's container, a sibling replica, a process running directly on the host, or a specialized Docker setup. Do not rush into `docker kill`, `down -v`, or stopping containers whose owner is unknown.

### Step 1: Confirm Docker Context and Project

~~~bash
docker context show
docker compose ls --all
docker compose config --quiet
docker compose config
~~~

`config` confirms what number Compose interpolated `${WEB_PORT}` to, yet **does not check all ports occupied at runtime**. Two individually valid Compose files can still contend for the same host port.

### Step 2: Check Ports of Running Containers

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

Look for mappings such as:

~~~text
127.0.0.1:18101->80/tcp
0.0.0.0:8080->80/tcp
~~~

To also inspect stopped or failed containers in a project:

~~~bash
docker compose -p app_alpha ps -a
docker compose -p app_beta ps -a
~~~

`docker ps` shows only running containers by default. `docker compose ps -a` also lists stopped containers, useful when `up` fails partway through.

### Step 3: Check the Exact Service Mapping

~~~bash
docker compose -p app_alpha port web 80
~~~

This displays the host address/port corresponding to **container port 80** of service `web` in the specified project. With multiple replicas, pass `--index`:

~~~bash
docker compose -p app_alpha port --index 1 web 80
docker compose -p app_alpha port --index 2 web 80
~~~

If the container has not started cleanly or has no published port, the command may not return the desired mapping. `docker compose port` neither creates new ports nor resolves conflicts; it simply **reports existing mappings**.

### Step 4: Check Host Processes If Docker Is Not the Culprit

On Linux, for example:

~~~bash
ss -ltnp
~~~

Filter or look for port `18101` in the output. On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 18101 -ErrorAction SilentlyContinue
~~~

On macOS or Linux with `lsof`:

~~~bash
lsof -nP -iTCP:18101 -sTCP:LISTEN
~~~

PID/socket visibility depends on administrative privileges and OS; Docker Desktop also runs its own port-forwarding layer, so the host process visible may not bear the container name. Check **both Docker and the host** rather than guessing from one tool.

### Step 5: Pick a Fix That Does Not Harm Data

- If the port belongs to a project that **still needs to run**, change the host port for the new instance instead of stopping the old project.
- If the port is held by **your own test project** that is no longer needed, run `docker compose -p PROJECT_NAME down` to clean up that exact project.
- To keep containers while temporarily freeing ports, `docker compose -p PROJECT_NAME stop` stops containers; a later `start` can still hit a conflict if the port becomes occupied again.
- If a service does not need host access, drop `ports` and use internal communication.
- If multiple replicas are needed, choose dynamic published ports or an appropriate gateway/proxy.
- **Never run `down -v` just to free a port:** `-v` also deletes managed volumes and can destroy database data.

## 8. Lab A: Run Two Projects in Parallel, Intentionally Trigger and Fix a Collision

This lab creates **the same Nginx–Redis stack** twice on the same Docker Engine. The two projects have different names, Redis has a healthcheck and its own named volume, and Nginx needs a separate host port for each instance.

**Prerequisites:** working Docker Engine/Desktop, `docker compose version` succeeds, ability to pull `nginx:alpine` and `redis:7-alpine`. Choose a dedicated lab directory. Ports `18101` and `18102` are illustrative; if already used on your machine, choose two other free ports.

### Step 1: Create `compose.yaml`

~~~yaml
name: port-collision-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT in the env file}:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

**Explanation:** `WEB_PORT` is a variable for **Compose to interpolate the host port**; it is not automatically passed into containers. Redis has no `ports` because the lab only needs Redis inside each project's own network. Default Nginx **does not actively call Redis**, so no artificial `depends_on` link is declared between the two services.

### Step 2: Create Three Environment Files

`.env.alpha`:

~~~dotenv
WEB_PORT=18101
~~~

`.env.beta`:

~~~dotenv
WEB_PORT=18102
~~~

`.env.clash`:

~~~dotenv
WEB_PORT=18101
~~~

`.env.clash` intentionally uses the **same host port** as project alpha. These files are solely for Compose interpolation and hold no secrets.

### Step 3: Validate Both Configurations Before Running

~~~bash
docker compose --env-file .env.alpha -p ports_alpha config --quiet
docker compose --env-file .env.beta -p ports_beta config --quiet

docker compose --env-file .env.alpha -p ports_alpha config
docker compose --env-file .env.beta -p ports_beta config
~~~

Confirm:

- Project alpha uses `127.0.0.1:18101:80`.
- Project beta uses `127.0.0.1:18102:80`.
- Both define services named `web` and `cache`, but belong to **different projects**.

`config --quiet` can succeed for both—even when you later pass `.env.clash`—because `config` **does not reserve host ports** ahead of execution.

### Step 4: Start Alpha and Beta

~~~bash
docker compose --env-file .env.alpha -p ports_alpha up -d
docker compose --env-file .env.beta -p ports_beta up -d

docker compose --env-file .env.alpha -p ports_alpha ps
docker compose --env-file .env.beta -p ports_beta ps

docker compose --env-file .env.alpha -p ports_alpha port web 80
docker compose --env-file .env.beta -p ports_beta port web 80
~~~

Expected result: both `web` containers run independently, publishing ports 18101 and 18102 respectively. Use a browser or:

~~~bash
curl http://127.0.0.1:18101/
curl http://127.0.0.1:18102/
~~~

Both may display the **identical** default Nginx page, despite being two separate containers. If you need per-instance content differences in a real app, each instance needs its own configuration or content.

Verify independent cache data per project:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha exec cache redis-cli SET lab_owner alpha
docker compose --env-file .env.beta -p ports_beta exec cache redis-cli SET lab_owner beta

docker compose --env-file .env.alpha -p ports_alpha exec cache redis-cli GET lab_owner
docker compose --env-file .env.beta -p ports_beta exec cache redis-cli GET lab_owner
~~~

Expected outputs are `"alpha"` and `"beta"`. Default named volumes normally receive the project prefix, so Redis data is not mixed merely because both projects use the logical volume name `cache_data`.

### Step 5: Intentionally Trigger a Collision with a Third Project

While alpha is still running on port `18101`, try:

~~~bash
docker compose --env-file .env.clash -p ports_clash config --quiet
docker compose --env-file .env.clash -p ports_clash up -d
~~~

`config` succeeds. The subsequent `up` **is expected to fail** when `ports_clash`'s `web` container tries to publish host port 18101 already held by alpha.

Inspect:

~~~bash
docker compose --env-file .env.clash -p ports_clash ps -a
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

**Important:** during the failed `up`, `ports_clash`'s Redis, network, or other containers may already have been created or started. Clean up **only the failing test project**, without stopping alpha or beta:

~~~bash
docker compose --env-file .env.clash -p ports_clash down
~~~

Leave alpha and beta running. The lesson here is that **project names do not resolve host port contention**.

### Step 6: Fix a Project Using a Conflicting Port

To run the new project, pick a free host port—such as `18103`—in that project's env file. Check:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha config
docker compose --env-file .env.beta -p ports_beta config
~~~

In practice, when changing `WEB_PORT` in the env file of an already running project, run **`docker compose up -d`** with the same project and env file to apply the change; `docker compose restart` does not alter an existing container's port mapping. Do not edit the port in an env file and only call `start` expecting Docker to rebind ports.

## 9. Lab B: Creating Multiple Replicas Without Competing for One Host Port

The next lab uses a **separate Compose file**, isolating scaling from the two running projects. You do not need to stop alpha and beta if the machine has enough resources.

### Step 1: Try Scaling with a Fixed Published Port

Using Lab A's `compose.yaml` for `ports_alpha` (currently publishing 18101), try:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha up -d --scale web=2
~~~

This command **is expected to fail because port 18101 is contested between the two replicas**, or report that the requested configuration cannot be satisfied. Do not assume the entire stack will automatically roll back.

Check status and return to one replica:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha ps -a
docker compose --env-file .env.alpha -p ports_alpha up -d --scale web=1
~~~

If state is tangled, after confirming no processes need to be kept, you can run `down` on alpha alone and then `up -d --scale web=1`; Redis's named volume is preserved when `-v` is omitted.

### Step 2: Create `compose.scale.yaml` Using Dynamic Ports

~~~yaml
name: ports-scale-lab

services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Here **`published` is omitted**. Docker will pick an available host port for each replica. All replicas still listen on port 80 inside their containers.

### Step 3: Scale and Query Each Replica's Port

~~~bash
docker compose -f compose.scale.yaml -p ports_scale config --quiet
docker compose -f compose.scale.yaml -p ports_scale up -d --scale web=3
docker compose -f compose.scale.yaml -p ports_scale ps

docker compose -f compose.scale.yaml -p ports_scale port --index 1 web 80
docker compose -f compose.scale.yaml -p ports_scale port --index 2 web 80
docker compose -f compose.scale.yaml -p ports_scale port --index 3 web 80
~~~

**Illustrative** output format:

~~~text
127.0.0.1:52131
127.0.0.1:52132
127.0.0.1:52133
~~~

The numbers `52131`, `52132`, and `52133` are examples only, **not guaranteed values**. Use the exact address and port printed by `docker compose port`, then run `curl http://127.0.0.1:<actual-port>/` or open it in a browser.

Each replica has its own published endpoint. **There is no single fixed host URL load-balancing automatically** across the three replicas in this lab. If you need a single stable URL, place a gateway/reverse proxy in front and configure traffic distribution appropriately.

### Step 4: Clean Up All Three Projects

Once finished with the experiments:

~~~bash
docker compose -f compose.scale.yaml -p ports_scale down
docker compose --env-file .env.alpha -p ports_alpha down
docker compose --env-file .env.beta -p ports_beta down
~~~

These commands stop and remove containers and networks for the **exact projects**, releasing their host ports. The Redis named volumes of `ports_alpha` and `ports_beta` **remain** by default.

**Only when you are certain lab data may be erased**, run per project:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha down -v
docker compose --env-file .env.beta -p ports_beta down -v
~~~

`-v` deletes Compose-managed named volumes and risks data loss. Never run `-v` to resolve a port error in an environment holding database data to be preserved.

## 10. Choosing a Solution by Operational Requirement

| Need | Solution to consider | Trade-off |
| --- | --- | --- |
| Two dev instances on one host, each with its own URL | Assign **distinct host ports** via `${WEB_PORT:?}` | Must track port assignments to avoid collisions |
| Multiple CI jobs on one Docker Engine | Distinct project names **and** dynamic host ports | Test runner must query actual port after `up` |
| Scale 3 replicas while reaching each replica individually | `ports` omitting `published` | Each replica gets a different host port, which can change on recreate |
| Scale 3 replicas behind one fixed host URL | Gateway/reverse proxy publishes one port; replicas publish none directly | Must design service discovery, load balancing, and healthchecks |
| Redis/DB serving only APIs on Compose network | **Do not publish** Redis/DB to host | Host debugging requires `exec`, tunnels, or temporary controlled access |
| Same host port across multiple IP addresses | Bind different **specific host IPs**, if host supports it | Requires NIC/IP and firewall management; not portable everywhere |
| Split apps onto separate Docker hosts/VMs | Each host has its own port space | Higher operational cost; no longer on one Engine |

**Note on Swarm:** Docker Swarm's ingress/routing mesh is a different deployment model. Do not assume `docker compose up --scale` on a standard Docker Engine creates a routing mesh sharing a fixed port across all replicas.

## 11. Common Errors and How to Distinguish Them

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `port is already allocated` when starting project B | B uses the same host IP/port/protocol as A | Change B's published host port; check `docker ps` |
| Scaling `web=3` fails on second replica | Fixed `ports` tries to bind the same host port for every replica | Switch to dynamic published port or a single-entry proxy |
| Scale errors even with no port conflict left | Static `container_name` is set | Remove `container_name`; use Compose-generated names |
| Port 18101 occupied even though `docker ps` shows nothing | Host process, another Docker context, or Docker Desktop forwarding | Check `docker context show`, `ss`/`lsof`/`Get-NetTCPConnection` |
| `docker compose config` succeeds yet `up` fails | `config` neither reserves ports nor runs containers | Check `ps`, Engine logs, and runtime binds |
| `curl localhost:18101` fails while container is running | App not listening on right container port/interface, not ready, or port unpublished | Check `ports`, `docker compose port`, logs, and healthcheck |
| Changed `WEB_PORT` in `.env` then `restart` keeps old port | Port mappings are fixed at container creation | Run `docker compose up -d` to recreate affected containers |
| No `ports` yet API still calls Redis | Both services share a Docker network and use container ports | Expected behavior; no need to publish Redis |
| Host exposes app to LAN unintentionally | `ports: ["18101:80"]` may bind on all interfaces | Specify `127.0.0.1` where appropriate, plus firewall |
| Project B affected when cleaning A | Wrong project name, or shared bind mounts/external resources | Verify `-p`, `config`, volumes, and networks before `down` |
| Dynamic port assigned yet tests still call 18101 | Tests hardcode a fixed host port | Query `docker compose port web 80` or `--index` on each launch |
| `docker compose run` does not publish service ports like `up` | `run` does not publish service ports by default | Use `run --service-ports` or `run --publish` when genuinely needed, watching for collisions |

### Distinguishing Three Errors with Similar Symptoms

**1. Host port bind error:** Docker cannot allocate the published endpoint because it is already owned; change `HOST_PORT` or address the application holding the port.

**2. Container running but not listening:** Port publishing was created, yet the process has not opened `CONTAINER_PORT`, or binds only `127.0.0.1` *inside the container*. Fix the **application's** listen configuration, not necessarily the host port.

**3. Inter-container connection error:** Two services may not share a network, DNS fails to resolve, or the service is not healthy yet. Adjusting host `ports` normally **will not fix** this; use the right service name, container port, network, and inspect healthchecks.

## 12. Checklist Before Running Multiple Projects or Scaling

1. Confirm the right **Docker context** and **project name**; separate instances need distinct projects for independent management.
2. Run `docker compose config` to see host IP, published port, and target port values **after interpolation**.
3. Check with `docker ps` or host network tools whether fixed ports are already in use.
4. Separate services genuinely needing host access from services only needing communication on the Docker network.
5. For multiple projects: assign **non-overlapping** published host ports or allocate dynamically.
6. For multiple replicas: avoid a single fixed published host port across all replicas; do not use static `container_name`.
7. If one shared URL is needed across replicas: use a single gateway/proxy publishing the host port, with load balancing and service discovery configured.
8. If using dynamic ports: after `up`, read the real mapping via `docker compose port`, adding `--index` for replicas; never guess ports.
9. Use `healthcheck` and real HTTP/TCP probes; an existing published port does not mean the application is healthy.
10. When cleaning labs: run `down` on **the right project**; use `down -v` only when allowed to erase named volumes/data.

## 13. Knowledge Self-Check

**Q1.** Can two projects both run Nginx listening on port 80 inside their containers?  
**Answer:** Yes. Container ports live in separate network namespaces; what must be avoided is two containers requesting the same published endpoint on the host.

**Q2.** If two projects both declare `127.0.0.1:18101:80`, does changing `-p` from `app_alpha` to `app_beta` automatically resolve the conflict?  
**Answer:** No. Project names do not create separate host port spaces.

**Q3.** How does `ports: ["80"]` differ from `ports: ["18101:80"]`?  
**Answer:** Both publish container port 80, but the first lets Docker assign a dynamic host port while the second requests fixed host port 18101.

**Q4.** Does a service declaring `expose: ["6379"]` occupy host port 6379?  
**Answer:** No. `expose` does not publish to the host.

**Q5.** Why does `docker compose up -d --scale web=3` normally fail with `18101:80`?  
**Answer:** All three replicas attempt to bind the same host port 18101, and Docker cannot grant the same bind endpoint to multiple containers in that setup.

**Q6.** Which command finds the published host port of the second replica of service `web`?  
**Answer:** `docker compose port --index 2 web 80` within the right project and Compose file context.

**Q7.** You need one stable `localhost:18110` URL backed by three `web` replicas; what should you do?  
**Answer:** Have a gateway/reverse proxy publish `18110`, while the `web` replicas serve their internal port over the network; configure the proxy for load balancing and replica tracking.

**Q8.** Does `docker compose config --quiet` succeeding guarantee port `18101` is free?  
**Answer:** No. That is a configuration check; bind conflicts occur at runtime when the Engine actually creates/starts containers.

**Q9.** If a host port is occupied, should you run `docker compose down -v` on an arbitrary project?  
**Answer:** No. First identify the port's owner; `-v` can destroy data and is unnecessary for freeing host ports.

**Q10.** Two projects both run Redis on container port 6379 without declaring `ports`. Do they collide on a host port?  
**Answer:** No. They do not publish 6379 to the host; services reach Redis on each project's own network.

**Key takeaway:** A Compose project namespaces an **application's set of resources**, whereas a published host port is a resource **of the Docker host**. When running multiple instances: **assign separate ports, assign dynamic ports, or place a single gateway in front of replicas**; always verify actual mappings before drawing conclusions.

## References

- Docker Docs — [Workload Specification: `ports` and `expose`](https://docs.docker.com/reference/compose-file/workload-spec/): short syntax, long syntax, `target`, `published`, `host_ip`, protocols, and port ranges.
- Docker Docs — [Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): host/container ports, bind IPs, and ephemeral ports.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, host port vs. container port, dynamically assigned replica ports.
- Docker Docs — [`docker compose port`](https://docs.docker.com/reference/cli/docker/compose/port/): querying published ports and selecting replicas with `--index`.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): `--scale`, creating/updating containers.
- Docker Docs — [Compose services: `container_name`](https://docs.docker.com/reference/compose-file/services/#container_name): scaling limits when setting static container names.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): validating the model and interpolated values before running.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): removing containers/networks and distinguishing `-v`.
