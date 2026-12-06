# Scaling Replicas with --scale and Constraints of Fixed Ports or Names

An HTTP application can handle more requests if it runs **multiple independent containers** implementing the same service. In Docker Compose, `docker compose up -d --scale web=3` requests creating and maintaining **three replicas** of the `web` service. However, if Compose specifies `container_name: my-web` or publishes a fixed host port like `8080:80`, scaling to multiple replicas may be rejected or fail with `port is already allocated`.

The problem is not three containers listening on **internal port 80**: each container has its own network namespace. Conflicts arise when multiple containers claim **the same container identity** or **the same host IP, host port, and protocol**. Moreover, even when all three replicas start, Docker Compose **does not automatically create an external HTTP load balancer** and does not guarantee even traffic distribution or connection updates as replicas change.

This lesson belongs to the **Compose Operations** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It connects Docker Engine, images/containers, bridge networking, volumes, Dockerfiles, BuildKit, and Compose to operational decisions including capacity scaling, resource limits, network isolation, security hardening, logging, and deployment troubleshooting.

**Core focus:** learn how to scale replicas up and down properly, understand **why fixed names and fixed host ports block scaling**, and design safe traffic-serving architectures rather than merely silencing CLI errors.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **service**, **project**, **container replica**, image, network, and endpoint in Compose.
2. Practice `docker compose up -d --scale SERVICE=N`; scale up, scale down, and observe actual replica counts.
3. Explain why `container_name:` is incompatible with multi-replica services.
4. Distinguish **container ports** from **published host ports**, diagnose `8080:80` conflicts, and apply proper fixes.
5. Use service names/DNS on a user-defined bridge to discover multiple endpoints without hardcoding IPs.
6. Know when **`ports:` is unnecessary**, when dynamic host ports make sense, and when a reverse proxy/load balancer is required.
7. Use `docker compose ps`, `exec --index`, `logs --index`, `port --index`, `docker network inspect`, and `docker inspect` for diagnostics.
8. Distinguish scaling replicas on **one Docker Engine** from autoscaling, HA, and cluster orchestration.
9. Assess implications for volumes, application state, databases, migrations, CPU/RAM, healthchecks, and security.
10. Complete labs with Nginx and Alpine, then clean up only the target project without broad pruning.

## 1. What Does Scaling in Docker Compose Actually Change?

Compose describes an application made of **services** in `compose.yaml`. Each service serves as a container template specifying image, command, environment, networks, mounts, resource limits, and restart policies. **Scaling** means requesting multiple containers from that same service template.

Example:

~~~bash
docker compose -p scale-lab up -d --scale web=3
~~~

Here:

- `docker compose`: Compose V2 CLI.
- `-p scale-lab`: sets an explicit project name, avoiding collisions with projects in other directories.
- `up`: creates or updates and starts services.
- `-d`: runs detached, returning terminal control to the operator.
- `--scale web=3`: sets the **desired replica count** of `web` to 3.

Compose creates **multiple containers**, not one container running three app processes managed by Docker Engine. Each container has its own lifecycle, writable filesystem layer, hostname, IP address, and logs.

~~~mermaid
flowchart TD
    P["Compose project: scale-lab"] --> S["Service: web\nimage nginx:alpine"]
    S --> A["Replica web-1\nseparate container"]
    S --> B["Replica web-2\nseparate container"]
    S --> C["Replica web-3\nseparate container"]
    A --> N["Compose default network"]
    B --> N
    C --> N
    X["Client service"] --> N
    N --> D["Service DNS name: web\nmultiple endpoints per config"]
~~~

This is a logical diagram; actual container names may follow patterns like `scale-lab-web-1`, `scale-lab-web-2`, `scale-lab-web-3`, though generated names should never be hardcoded as business identifiers. Use the **service name** or suitable network aliases when applications locate backends.

### 1.1. Compose Replicas Are Multiple Instances of the Same Service

| Component | With `--scale web=3` | Characteristics |
| --- | --- | --- |
| Service definition | One `services.web` block | Template config shared across replicas |
| Image | Typically same image reference/digest | Not three different images |
| Container | Three separate containers | Separate PID 1, writable layer, and state |
| Hostname/ID | Unique per container | Can change on recreation |
| Network endpoint | Each replica gets an endpoint/IP | IPs can change on scale/recreate |
| Service DNS | `web` name on the network | Helps clients discover endpoints |
| Host port | Depends on `ports:` | Cannot collide on identical host bindings |
| Mounts | Depends on volume/bind config | Can inadvertently share data |
| CPU/RAM | Consumed per container | Three replicas do not magically add host hardware |

### 1.2. Horizontal Scaling Is Not Vertical Scaling

**Horizontal scaling:** increasing container count, e.g., from 1 to 3 replicas; typically aimed at handling more concurrent requests/connections or surviving single-process failures.

**Vertical scaling:** increasing CPU/RAM available to a single instance/container without changing replica count. If an app is bottlenecked by a single database lock or shared resource, adding containers may not improve throughput.

**Autoscaling:** an external controller watching metrics and adjusting replica counts by policy. Running `--scale web=3` is a **manual decision**; it will not automatically scale to 5 under high CPU or down to 1 during idle hours.

### 1.3. Default Scope Is One Docker Engine

In standard Compose usage, project replicas are created on the **single Docker Engine controlled by the CLI**. `docker compose up --scale` is not a cluster scheduler distributing workloads across multiple nodes, nor does it provide failover if the entire host dies.

If you need multi-machine scheduling, cluster rolling updates, readiness-aware routing, and autoscaling, choose an orchestration architecture such as Swarm, Kubernetes, or another management platform. `docker service scale` belongs to **Swarm**, and is not synonymous with `docker compose up --scale`.

## 2. Scaling Commands and Verifying Results

Standard practice:

~~~bash
docker compose -p scale-lab config
docker compose -p scale-lab up -d --scale web=3
docker compose -p scale-lab ps
~~~

`docker compose config` validates the Compose model after merging/interpolation; it **creates no containers** and does not verify whether the host has enough resources or conflict-free published ports.

To scale up from 3 to 5:

~~~bash
docker compose -p scale-lab up -d --scale web=5
docker compose -p scale-lab ps
~~~

To scale down from 5 to 2:

~~~bash
docker compose -p scale-lab up -d --scale web=2
docker compose -p scale-lab ps -a
~~~

Compose reconciles against the desired count and creates or removes surplus/missing containers. **Scaling down stops and removes replicas**, dropping active connections and losing any data stored solely in their writable layers. Never treat scaling down as harmless for stateful services.

### 2.1. Do Not Confuse `up` with `restart`, `start`, or `run`

| Command | Purpose | Directly Sets Replica Count? |
| --- | --- | --- |
| `docker compose up -d --scale web=3` | Brings service up with 3 replicas | **Yes** |
| `docker compose up -d` | Reconciles service against current config | No new CLI scale override |
| `docker compose restart web` | Restarts existing `web` containers | **Does not** increase count |
| `docker compose start web` | Starts already-created containers | **Does not** create more replicas |
| `docker compose run --rm web ...` | Creates a one-off container for a task | **Not** a service scaling operation |
| `docker compose down` | Stops/removes project containers and networks | Tears down project, not normal scale-down |

In operations, never treat `docker compose run` as a way to add long-lived web replicas. It is built for one-off commands; containers created by `run` do not act as regular service replicas managed by `up`.

### 2.2. Desired State vs. Actual State

Suppose you request 3 replicas yet only 2 are `running` because the third hit a port conflict, lacked RAM, had a bad mount, or crashed. `docker compose up` may error out or leave some containers in unintended states.

~~~bash
docker compose -p scale-lab ps -a
docker compose -p scale-lab logs --tail 100 web
docker compose -p scale-lab images
~~~

Never declare scaling successful merely because the CLI finished or the YAML contains `3`. **Count actual running instances, check health, and test requests** from a client on the right network.

### 2.3. Addressing Individual Replicas by Index

When multiple replicas exist, Compose provides `--index` on several commands:

~~~bash
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab exec --index 2 -T web hostname
docker compose -p scale-lab exec --index 3 -T web hostname
docker compose -p scale-lab logs --index 2 --tail 30 web
~~~

`-T` disables pseudo-TTY allocation for `exec`, useful in scripts/CI. `--index` addresses a replica by its Compose index at that point in time; across scale-downs/scale-ups or recreations, **do not rely on index as a stable identifier** for users, orders, or dedicated data.

These commands only succeed when those replicas actually exist and are running. If a service scaled down to 2, `--index 3` will fail; inspect `docker compose ps -a` first.

## 3. Why Does `container_name` Block Scaling?

In Compose, declaring:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: fixed-web-container
~~~

assigns a **specific Docker container name** `fixed-web-container`. On a single Docker Engine, two containers cannot own the same name. Therefore, Compose **refuses to scale any service declaring `container_name` beyond one container**.

~~~bash
docker compose -p scale-names-lab up -d --scale web=3
~~~

With the file above, Compose is expected to fail with a config/replica error because the service sets `container_name`. Exact wording varies by version, yet this is a **documented structural constraint**, not a DNS or port-calculation bug.

### 3.1. Correct Fix: Remove `container_name`

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

After removing `container_name`, Compose auto-generates unique names per **project + service + index**, allowing multiple independent replicas:

~~~text
scale-names-lab-web-1
scale-names-lab-web-2
scale-names-lab-web-3
~~~

These are **illustrative names**; exact formatting can differ by Compose CLI/compatibility mode. Applications must never hardcode internal generated container names; use the `web` service name for DNS on the Compose network.

### 3.2. Variable Interpolation in `container_name` Does Not Create Per-Replica Indexes

A seemingly clever workaround that fails:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: "my-web-${INDEX}"
~~~

Compose **does not generate a distinct `INDEX` per replica** in that interpolation expression. Interpolation runs when building the model, so a single `up --scale web=3` still evaluates to one fixed name. Remove `container_name` and manage services via Compose labels/DNS.

### 3.3. You Can Still Administer Containers Without Custom Names

You do not need custom container names to inspect logs or run commands:

~~~bash
docker compose -p scale-lab ps
docker compose -p scale-lab logs --tail 100 web
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab ps -q web
~~~

`docker compose ps -q web` outputs container IDs for pairing with `docker inspect` when needed. In dashboards, rely on labels such as `com.docker.compose.project`/`com.docker.compose.service` and telemetry labels rather than guessing container names.

**Rule of thumb:** `container_name` fits when there is a specific reason to name **a single container**, yet avoid it on any service that needs to scale replicas.

## 4. Matching Container Ports Are Not Matching Host Ports

An Nginx container listens on port `80`. All three containers can listen on port `80` **inside their respective network namespaces**.

~~~mermaid
flowchart LR
    subgraph HOST["Single Docker host"]
        C1["web-1\ncontainer port 80"]
        C2["web-2\ncontainer port 80"]
        C3["web-3\ncontainer port 80"]
        NET["Compose bridge network"]
        C1 --- NET
        C2 --- NET
        C3 --- NET
    end
    CLIENT["client container"] -->|"http://web:80"| NET
~~~

When a client on the same user-defined bridge calls `http://web:80`, **none of the three replicas need published host ports**. Compose DNS/service discovery resolves the `web` service name to its backend endpoints. Actual request distribution depends on client DNS behavior, connection pooling, proxies, and retries rather than being guaranteed by the service name alone.

### 4.1. Commonly Confused Concepts

| Configuration | Meaning | Causes Scale Conflict? |
| --- | --- | --- |
| Nginx listens on `0.0.0.0:80` **inside each container** | Each replica has its own socket | **No**, separate network namespaces |
| Dockerfile `EXPOSE 80` | Application port metadata | **No** |
| Compose `expose: ["80"]` | Internal port metadata; not published to host | **No** |
| Compose **without** `ports:` | No host port mapping configured | **No** published-port conflict |
| Compose `ports: ["8080:80"]` | Every replica claims host port 8080 | **Yes** when scaling on one host |
| Compose `ports: ["80"]` | Each replica gets an ephemeral host port | Usually **no** conflict, yet opens host ports |
| Compose `container_name: web-fixed` | Assigns unique Docker container name | **Cannot** scale > 1 |

Note: `expose` is **not** a firewall. Containers on the same network can reach listening app ports even if unlisted in `expose`, subject to policy.

### 4.2. Published Ports Map From Host to Each Replica

Short syntax:

~~~yaml
ports:
  - "127.0.0.1:18086:80"
~~~

means:

- `127.0.0.1`: requested host bind IP.
- `18086`: host port.
- `80`: Nginx container port.
- Default protocol: TCP.

Two replicas on the same host cannot claim `127.0.0.1:18086/tcp` simultaneously. Docker reports `port is already allocated`, `bind: address already in use`, or an equivalent networking error.

**Do not "fix" this by dropping `127.0.0.1`** to write `"18086:80"` without security review. That binds across host interfaces (wildcard), widening exposure **while still colliding on the port** across replicas.

### 4.3. Why a Fixed Host Port Is Not Equivalent to a Container Port

~~~mermaid
flowchart TD
    H["Host TCP 127.0.0.1:18086"] --> M["Single published port mapping"]
    M --> A["web-1:80"]
    B["web-2:80"] -.->|"Also claims 18086:80"| M
    C["web-3:80"] -.->|"Also claims 18086:80"| M
    M -.-> E["Bind/port allocated error\nwhen creating duplicate mapping"]
~~~

This diagram highlights a **host binding registration failure**. Three containers can each listen on port 80, yet a direct `127.0.0.1:18086/tcp` mapping does not magically become a multi-backend load balancer.

Using **the same host port on different host IPs** can avoid collisions if distinct host IP bindings truly exist and are permitted. However, it is not a universal scaling pattern: host IPs are scarce, proxy/firewall configs grow complex, and Docker backends vary. Prefer a well-designed proxy/ingress instead.

### 4.4. Three Design Options When a Service Must Scale

| Option | Host Binding | Communication | When to Use |
| --- | --- | --- | --- |
| **A. Do not publish replicas** | Only proxy/gateway publishes host port | Proxy calls `web:80` on Compose network | Standard pattern for multi-replica frontends/APIs |
| **B. Ephemeral host port per replica** | Docker assigns a distinct host port per replica | Client/proxy must discover each host port | Labs/testing, tools managing multiple explicit endpoints |
| **C. Distinct explicit host ports** | One dedicated port per instance | Must route and manage mappings explicitly | Small/fixed constraints; usually inflexible |

None of these options automatically provide fairness, sticky sessions, readiness-aware routing, or retries. They solve **listening and connectivity**, while traffic management must be designed intentionally.

### 4.5. `network_mode: host` Is Not a Workaround Around Conflicts

With host network mode where supported, containers share the host's network namespace. `-p` publishing becomes irrelevant, and multiple replicas of the same app trying to bind `0.0.0.0:80` **still collide on the host port**.

Switching from `bridge` to `host` just to bypass scale errors widens the attack surface, strips network isolation, and hurts portability. It is **not** a recommended fix.

## 5. Lab A — Scaling Successfully Without Publishing Host Ports

This lab uses **Nginx** and **Alpine** on one Docker Engine without building images, creating volumes, or opening host ports. Each Nginx replica writes its hostname to the default page so you can identify which instance served a response.

**Prerequisites:** Working Docker Engine and Compose V2 plugin, able to pull `nginx:alpine` and `alpine:3.21`. Create a **separate directory** such as `compose-scale-lab` for `compose.yaml`; never modify real application files.

### 5.1. Write `compose.yaml`

~~~yaml
services:
  web:
    image: nginx:alpine
    # Lab-only: write index into each replica's writable layer.
    command:
      - sh
      - -c
      - "hostname > /usr/share/nginx/html/index.html; exec nginx -g 'daemon off;'"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

Declare **no** `container_name` and **no** `ports:` on `web`. Nginx still listens on port 80 inside each container. Compose creates a default user-defined network for the project; `client` on the same network resolves service name `web`.

Explaining the Nginx command:

- `hostname` prints the replica's current hostname.
- `>` redirects output to `/usr/share/nginx/html/index.html` (**inside the container**, for the lab).
- `exec nginx -g 'daemon off;'` replaces the shell with Nginx in the foreground so PID 1 accurately reflects Nginx's lifecycle.
- This lab setup relies on the container's writable filesystem; never edit index files at runtime in production containers for persistent data.

### 5.2. Validate Configuration and Create 3 Replicas

Run inside the directory holding the file:

~~~bash
docker compose version
docker compose -p scale-lab config
docker compose -p scale-lab up -d --scale web=3
docker compose -p scale-lab ps
~~~

Compose creates three Nginx containers for `web` and one `client` container. Illustrative names might look like:

~~~text
scale-lab-web-1
scale-lab-web-2
scale-lab-web-3
scale-lab-client-1
~~~

Actual Engine-assigned names/IDs can vary; never write application config depending on that exact list.

### 5.3. Verify Each Replica Has Its Own Hostname

~~~bash
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab exec --index 2 -T web hostname
docker compose -p scale-lab exec --index 3 -T web hostname
~~~

The outputs differ because they are three independent containers. If a command fails, check `docker compose -p scale-lab ps -a` and logs before blaming the CLI.

Read the HTML page written into each replica's writable layer:

~~~bash
docker compose -p scale-lab exec --index 1 -T web cat /usr/share/nginx/html/index.html
docker compose -p scale-lab exec --index 2 -T web cat /usr/share/nginx/html/index.html
docker compose -p scale-lab exec --index 3 -T web cat /usr/share/nginx/html/index.html
~~~

This gives direct proof that each replica's file lives **inside that specific container** rather than being shared via a named volume.

### 5.4. Test Service DNS Name from the Client

~~~bash
docker compose -p scale-lab exec -T client nslookup web
docker compose -p scale-lab exec -T client wget -qO- http://web:80/
~~~

On a user-defined Compose network, `web` resolves to the service's endpoints. `nslookup` can return multiple IP addresses corresponding to the replicas. `wget` connects to one endpoint selected by the client's DNS/socket behavior.

**Do not infer that every `wget` hits a different replica.** Clients can cache DNS, select the same IP, reuse connections, or follow distinct endpoint-selection policies. Seeing only one replica's hostname across multiple requests **does not prove** the other replicas aren't running. Inspect `compose ps`, `exec --index`, and `network inspect`.

### 5.5. Inspect the Network and Multiple Endpoints

~~~bash
docker network ls
docker network inspect scale-lab_default
docker compose -p scale-lab ps -q web
~~~

`scale-lab_default` is the typical network name with `-p scale-lab` and the default network; if the Compose file overrides `networks.name`, read the **actual** name from `docker network ls`/labels.

Operational flow:

~~~text
client container --DNS query "web"--> Docker embedded DNS
      |                         |-> web replica #1 endpoint
      |                         |-> web replica #2 endpoint
      |                         '--> web replica #3 endpoint
      '--HTTP request to a client-selected address-->
~~~

Networking/DNS handles **endpoint discovery**; it does not replace all load-balancing policies required in production.

### 5.6. Scale Up to 5 Replicas

~~~bash
docker compose -p scale-lab up -d --scale web=5
docker compose -p scale-lab ps -a
docker compose -p scale-lab exec --index 5 -T web hostname
~~~

When scaling to 5, Compose creates the additional containers needed. If RAM, CPU, network IPs, or image config fail, fewer than 5 replicas may run; inspect `ps -a` and `logs`.

### 5.7. Scale Down to 2 Replicas

~~~bash
docker compose -p scale-lab up -d --scale web=2
docker compose -p scale-lab ps -a
~~~

Compose reduces the service's instance count. Removed replicas lose their private writable layers, and their `index.html` files are not preserved as durable state. That is why this lab intentionally holds no critical business data.

Avoid writing apps that assume "replica #3 always exists" or "scale-down always removes the highest index across all versions." Rely on service discovery and external state stores, not container names.

### 5.8. Inspect Logs and Resource Stats

~~~bash
docker compose -p scale-lab logs --tail 30 web
docker compose -p scale-lab logs --index 1 --tail 20 web
docker compose -p scale-lab ps
docker stats --no-stream
~~~

Logs for `web` aggregate across replicas; `--index` narrows to a single replica where supported by the CLI. `docker stats` displays total and per-container CPU/RAM usage; **more replicas do not keep total resource consumption flat**.

### 5.9. Clean Up the Lab Project

~~~bash
docker compose -p scale-lab down
~~~

`down` stops/removes the project's containers and networks. Do not pass `-v` unless deleting volumes is intended; on real apps, `down -v` can erase persistent data. **Never run `docker system prune`** just to clean up one lab.

## 6. Lab B — Scaling Fails Due to a Fixed Host Port

Create a **separate directory**, e.g., `compose-scale-fixed-port`, containing an independent `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18086:80"
~~~

Because every replica tries to bind `127.0.0.1:18086/tcp` on the host, this runs with one replica yet **cannot scale multiple containers on the same Engine** using direct port publishing.

### 6.1. Run One Replica

Before running, ensure host port `18086` **is free**; otherwise pick another high lab port. Never stop someone else's service to claim a port.

~~~bash
docker compose -p scale-fixed-port config
docker compose -p scale-fixed-port up -d --scale web=1
docker compose -p scale-fixed-port port web 80
~~~

Once Nginx is ready, from the host:

~~~bash
curl -f http://127.0.0.1:18086/
~~~

This verifies the host binding works with **one** backend container.

### 6.2. Attempt Scaling to Two Replicas and Observe the Expected Error

~~~bash
docker compose -p scale-fixed-port up -d --scale web=2
docker compose -p scale-fixed-port ps -a
~~~

Scaling is **expected to fail**, typically reporting the host port is already in use when creating the second replica. One container may remain running while the second sits in `Created`/`Exited`; do not assume a failed command automatically cleaned up partial resources.

This is distinct from port 80 colliding **inside** containers. Both containers still have isolated network namespaces and IPs; Docker hits the conflict when publishing both to **the same host port 18086**.

### 6.3. Avoid Dangerous Workarounds

Do not:

- Use `network_mode: host` to "bypass Docker NAT"; multiple processes still contend on the same listener port.
- Use `-p 18086:80` without the loopback IP; it still collides on the port while exposing to the LAN.
- Disable the host firewall or pass `--privileged`; this is not a missing-privilege issue.
- Try assigning different host ports per replica via dynamic `container_name` in one service; `--scale` provides no per-replica index interpolation that way.
- Kill arbitrary host processes holding a port without confirming ownership.

The standard fix is to **remove fixed published ports from the replicas**, and use a single proxy/gateway to publish the service or allocate distinct host ports in a controlled way.

### 6.4. Clean Up After Testing

~~~bash
docker compose -p scale-fixed-port ps -a
docker compose -p scale-fixed-port down
~~~

Clean up only the `scale-fixed-port` lab project. If the first container stayed running after the failed scale, `down` removes it within project scope. Never run broad prunes or delete all Nginx containers on a shared Docker Engine.

## 7. Lab C — Scaling Fails Due to Fixed `container_name`

In a **separate directory** `compose-scale-fixed-name`, create:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: my-fixed-web
~~~

Try:

~~~bash
docker compose -p scale-fixed-name config
docker compose -p scale-fixed-name up -d --scale web=2
~~~

Compose **refuses to scale** a service declaring `container_name` beyond one container. This is a Compose file constraint, not a random Docker host error.

To fix, **remove the `container_name` key** from the Compose file:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Then:

~~~bash
docker compose -p scale-fixed-name config
docker compose -p scale-fixed-name up -d --scale web=2
docker compose -p scale-fixed-name ps
docker compose -p scale-fixed-name down
~~~

If Compose previously created a container with the fixed name, it might linger after the edit depending on state/lifecycle. Inspect by **project** and clean up via Compose CLI before falling back to `docker rm` directly; never remove containers outside the lab.

## 8. Ephemeral Host Ports: Scalable Yet Not Load Balancing

One lab-friendly approach is letting the Engine assign **a different host port** to each replica. Using short syntax:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "80"
~~~

In Compose, `"80"` under `ports` means **publish container port 80 with a dynamically assigned host port**, **not** an internal-only port declaration. This avoids port collisions across replicas, though host bindings may open on default interfaces, which is **unsuitable for every security requirement**.

### 8.1. Use `host_ip` Loopback Where Supported by the Backend

A long-syntax variant expressing the host-local lab goal explicitly:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

This is a **replacement file** for the previous example—do not stack two `ports` lists for the same goal. When `published` is omitted, Compose/Engine allocates an available host port. Some network drivers/backends do not support every `host_ip` option; if it errors, do not strip the address restriction in a way that exposes services to the network without review.

### 8.2. Inspect Ports Assigned to Each Replica

In the Compose directory using one of the two configs:

~~~bash
docker compose -p scale-dynamic-ports up -d --scale web=3
docker compose -p scale-dynamic-ports ps
docker compose -p scale-dynamic-ports port --index 1 web 80
docker compose -p scale-dynamic-ports port --index 2 web 80
docker compose -p scale-dynamic-ports port --index 3 web 80
~~~

**Illustrative** output (not guaranteed port numbers):

~~~text
127.0.0.1:32781
127.0.0.1:32782
127.0.0.1:32783
~~~

Each replica receives its own host port. On container recreation, ephemeral ports can change; **never** hardcode them into mobile apps, browser frontends, or public DNS. If using short syntax `"80"` instead of long-form `host_ip: 127.0.0.1`, the displayed address may default to wildcard (e.g., `0.0.0.0`) rather than `127.0.0.1`.

Inspect actual host bindings:

~~~bash
docker compose -p scale-dynamic-ports ps
docker compose -p scale-dynamic-ports port --index=1 web 80
~~~

`docker compose port --index` retrieves the published endpoint of **one replica**, not a shared load-balanced port for the whole service.

### 8.3. When Are Dynamic Ports Useful?

Dynamic host ports can be helpful for:

- Testing multiple instances on a single development host.
- Automation/test harnesses reading mappings after creating containers.
- Endpoint management tools capable of registering services at assigned ports.

They should not be the default way browser/mobile clients hit three shifting port URLs directly. For web apps, a **stable reverse proxy/ingress** is easier to manage and gives a central place for TLS/authentication, request routing, rate limiting, and observability.

### 8.4. Clean Up the Lab

~~~bash
docker compose -p scale-dynamic-ports down
~~~

No need to run `docker network prune` or `docker system prune`. Run the command in the **exact directory holding `scale-dynamic-ports`'s Compose file** with the matching project name.

## 9. Proper Design with a Proxy/Ingress Having One Published Endpoint

For multi-replica web applications, an appropriate architectural pattern is:

~~~mermaid
flowchart LR
    U["Browser or API client"] -->|"https://app.example.com:443"| E["Edge proxy/ingress\nhost port 443"]
    subgraph NET["Compose backend network"]
        E -->|"http://web:80"| A["web replica #1"]
        E -->|"http://web:80"| B["web replica #2"]
        E -->|"http://web:80"| C["web replica #3"]
    end
    A --> D["External database/cache\noperated separately"]
    B --> D
    C --> D
~~~

In this model:

1. **Only the edge proxy** publishes ports on the Docker host toward clients, e.g., 443/TCP.
2. **The `web` service** runs multiple replicas on a user-defined network with no fixed host port per replica.
3. The proxy knows how to **discover and refresh backend endpoints**, check readiness, and forward requests.
4. The application stores no user sessions/data solely in writable layers when subsequent requests may land on different replicas.
5. The reverse proxy enforces TLS, request limits, auth policies, trusted headers, and logging as required.

This is a **logical architecture**, not a ready-for-production Compose file: choose a proxy/gateway with appropriate DNS/service-discovery refresh, healthchecks, timeouts, load-balancing algorithms, and dynamic reconfiguration as replicas change.

### 9.1. Why Not Simply Point `nginx:alpine` at `web` and Call It Done?

With some reverse proxies, configuring an upstream using `web` can **resolve the name only at startup or cache it**. When scaling from 3 to 5 or recreating, backend IPs change; a proxy that fails to refresh endpoints can keep routing to stale IPs.

Never assume simply writing:

~~~nginx
upstream backend_pool {
    server web:80;
}
~~~

is enough to reach all new replicas. That is merely an **illustrative snippet**; actual DNS refresh and load-balancing behavior depend on proxy version, resolver settings, connection reuse, and upstream definitions. In production, verify the **dynamic discovery mechanism** actually supported by your proxy rather than guessing defaults.

### 9.2. Service DNS Name Does Not Guarantee Balanced Requests

A user-defined bridge normally lets `web` resolve to multiple current IPs. However:

- DNS resolution does not guarantee proportional HTTP round-robin balancing.
- A single TCP connection can serve many HTTP requests via keep-alive, sticking to one backend.
- App, runtime, or proxy DNS caches can hold stale IPs after recreation.
- Unready replicas can still appear in the network; do not assume Docker DNS drops them automatically just for being `unhealthy`.
- Retrying side-effecting requests (POST payments, order creation) requires idempotency to avoid duplicates.

True load balancing needs a dedicated **load balancer** or client-aware discovery/retry configured with explicit policies. Do not see three IPs in `nslookup web` and assume traffic splits evenly.

### 9.3. Healthchecks and Readiness While Scaling

Compose supports per-container healthchecks:

~~~yaml
services:
  web:
    image: nginx:alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://127.0.0.1:80/ >/dev/null || exit 1"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 10s
~~~

This is an **illustrative snippet assuming the runtime image has `wget`** and that endpoint reflects serving readiness. Verify tool availability and test before production use. For real APIs, use a readiness endpoint reflecting initialization and critical dependencies, rather than fetching a static HTML file that says nothing about app health.

**Important:** an `unhealthy` container is not automatically restarted by standalone Docker Engine, nor does Docker Compose include full cluster-style upstream traffic draining. Proxies or routers must be configured to stop routing traffic to unready instances.

### 9.4. Avoid Publishing Extra Ports Just for Easy Debugging

Do not publish every replica onto `0.0.0.0:HOSTPORT` for convenient inspection. Doing so multiplies firewall surface, risks bypassing proxy auth/TLS, and exposes debug/admin endpoints.

For internal checks, use:

~~~bash
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab exec -T client wget -qO- http://web:80/
~~~

or use an authorized debug container attached to the right network **without publishing to the host**. Never mount the Docker socket into an application container just so a proxy can read metadata without evaluating the privileged risk of the Engine API.

## 10. Declaring Replica Count in YAML vs. CLI Precedence

Alongside `--scale`, the Compose Specification includes a service-level `scale` attribute to declare desired instance counts:

~~~yaml
services:
  web:
    image: nginx:alpine
    scale: 3
~~~

When running `docker compose up -d` in supporting environments, Compose can honor `scale: 3` to create three instances. Meanwhile, `docker compose up -d --scale web=5` **overrides the service's `scale` value for that command invocation**, per Docker CLI documentation.

### 10.1. CLI Overrides Are Not Long-Term Intent Storage

A pipeline aiming to maintain three replicas must not rely on remembering "someone ran `--scale web=3` yesterday." Store the **desired replica count** in version-controlled config/CI variables, or pass `--scale` consistently on every reconcile/deploy run.

Example explicit deployment command:

~~~bash
docker compose -p scale-app up -d --scale web=3
~~~

For per-environment counts, use environment-specific configs or validated variables. Never treat **random shell history** as the source of truth.

### 10.2. `deploy.replicas` vs. Service `scale`

The Compose Deploy Specification includes:

~~~yaml
services:
  web:
    image: nginx:alpine
    deploy:
      replicas: 3
~~~

`deploy.replicas` describes desired replicas per the deploy spec; actual support for `deploy` fields depends on runtime/CLI/target platform. For local Docker Compose, verify actual behavior in your version. If **both** `scale` and `deploy.replicas` are specified, the specification requires them to **agree**; never write `scale: 2` alongside `deploy.replicas: 5` expecting Compose to guess.

**Distinction:** `docker compose up --scale` targets Compose projects; `docker service scale` and `docker stack deploy` belong to Swarm, with a different scheduler and ingress. Kubernetes `replicas` belongs to another orchestration model. Similar field names do not mean identical implementations.

### 10.3. Combining Multiple Services in One `up`

Depending on Compose CLI, you can pass multiple `--scale` flags:

~~~bash
docker compose -p scale-app up -d --scale web=3 --scale worker=2
~~~

This illustrative command works only if the real Compose file defines both `web` and `worker`. For job workers, verify **concurrency and idempotency**; adding a second worker must not process messages twice due to flawed queue/ack design.

## 11. Persistent Data and Stateful Workloads

Scaling replicas works easily for **stateless** HTTP services, yet cannot be applied blindly to databases or workloads writing to a shared filesystem.

### 11.1. Each Container Has Its Own Writable Layer

If `web-1` writes `/tmp/session.json` inside its unmounted writable layer:

- `web-2` cannot see `web-1`'s file.
- The user's next request hitting `web-3` cannot read the earlier session.
- Scaling down or recreating `web-1` loses files stored only in that writable layer.

The standard solution is keeping services stateless, moving state to appropriate external session stores, caches, databases, or object storage, and verifying read/write semantics.

### 11.2. One Named Volume Does Not Become One Volume per Replica

Risky example if the app does not support concurrent shared writes:

~~~yaml
services:
  web:
    image: example/app:1
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

If `web` scales to 3, all three replicas can mount **the same `app-data` named volume**. That **does not** create three isolated volumes and does not guarantee file locking, isolation, or consistency across concurrent writers. For SQLite or database data directories, unsupported concurrent writers risk corruption or lock contention.

This illustrates **a risk, not advice** to share volumes for scaling stateful apps. Only share volumes when **both application and storage driver** explicitly support concurrent access with sound semantics, backed by backups and recovery plans.

### 11.3. Bind Mounts Can Also Cause Contention

A config like:

~~~yaml
volumes:
  - ./data:/var/lib/app
~~~

in a scaled service lets multiple containers read/write **the same host directory**. On Docker Desktop, paths traverse VM/backend file sharing; latency and file permissions also differ from native Linux hosts. Never treat bind mounts as cluster storage merely because replicas see the same path.

### 11.4. Never Scale Databases by Freely Adding Containers

If `db` is a standalone PostgreSQL/MySQL container, running:

~~~bash
docker compose -p scale-app up -d --scale db=3
~~~

does not create a database cluster with replication, leader election, failover, or consistency. It can cause multiple processes to collide on data directories or host ports, triggering severe errors.

Scaling databases requires **database-supported architecture and tooling**: primary/replicas, replication, WAL/backups, quorum/leader election where appropriate, client routing, and safe migrations.

### 11.5. Jobs, Cron, Migrations, and Once-Only Tasks

A web service whose `command` runs:

~~~text
migrate-schema && start-server
~~~

will execute migrations **in all three replicas** when scaled. Unless migrations are built for concurrent execution, this can cause locks, overwritten state, or DDL races.

A better pattern is separating migrations into a **one-off job** with coordinated deployment/locks/transactions running before new replicas receive traffic. Likewise, if each replica runs an embedded midnight email cron, three replicas can send three copies unless protected by distributed locks, leader election, or idempotent design.

**Scaling replicas multiplies startup behavior**, not just HTTP throughput.

## 12. Sessions, Caches, Queues, and Idempotency After Scaling

### 12.1. In-Memory Sessions per Replica

If a web app keeps sessions in container RAM, a login request can hit `web-1` while the next request hits `web-2`. The user appears logged out because the session lives only in one process.

Use a shared session store, signed stateless tokens where appropriate, or deliberate session affinity. Sticky sessions do not replace backups/state replication: if the replica holding a session crashes, that in-memory session data is lost.

### 12.2. Caches and Consistency

In-memory caches inside each replica are **isolated caches**, so data can diverge across replicas after updates. Define TTLs, invalidation, or versioning; if strict consistency is required, establish clear contracts. Never confuse "same image, same service name" with "shared memory."

### 12.3. Queue Workers and Duplicate Processing

Scaling worker replicas helps when queues support competing consumers. Yet in *at-least-once delivery* systems, a job can be redelivered if a worker crashes before ACKing. Scaling makes race conditions surface faster.

Design for:

- Controlled ACK, retry, and backoff.
- Idempotency keys for side-effecting work.
- Consumer groups / partition assignment per broker semantics.
- Bounding worker count against DB connection pools and third-party rate limits.
- Graceful shutdown to finish or release jobs when scaling down.

### 12.4. Database Connection Pools

Suppose each replica opens a pool of 20 DB connections. Scaling from 2 to 10 can multiply **total max service connections by replica count**, exhausting database connection slots. Budget total connections and concurrency limits across the entire service, rather than inspecting CPU per container alone.

For backends calling rate-limited external APIs, scaling to N replicas also multiplies outbound request rates. Track metrics and quotas **system-wide**, not merely per replica.

## 13. Host Capacity and Resource Limits When Scaling Up

Scaling from one to five replicas creates zero extra CPU or RAM. All containers share the selected Docker Engine/host/backend. If each replica needs substantial RAM, filesystem cache, connection pools, or log space, total host pressure climbs quickly.

### 13.1. Check Capacity Before Scaling

Key questions:

- Does the host have enough CPU, RAM, disk, inodes, network IPs, and file descriptors?
- Will memory limits and OOM policies cause new replicas to crash-loop?
- Do databases, Redis, queues, and backends have enough connections, IOPS, throughput, and quotas?
- Is current latency/throughput bottlenecked at the web tier or at a shared dependency?
- Can the service start multiple instances concurrently without migration/lock/cron clashes?
- Are new replicas ready before receiving traffic?

Docker CLI observation commands:

~~~bash
docker stats --no-stream
docker system df
docker compose -p scale-lab ps -a
docker compose -p scale-lab logs --tail 50 web
~~~

`docker system df` reports a slice of Docker-managed disk usage and **does not** replace full host disk, memory pressure, or filesystem quota monitoring. Never run `docker system prune` just because disk usage grew after scaling; you risk deleting images, caches, or volumes needed by other apps.

### 13.2. Example Per-Replica Resource Constraints

Compose services can declare runtime-supported limits:

~~~yaml
services:
  web:
    image: nginx:alpine
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 128
~~~

These are **illustrative constraint values**, not universal recommendations. On supporting runtimes/Compose versions, each replica receives those limits; total demand and host pressure still climb with replica count. For Java/JVM or multi-threaded workloads, evaluate heap sizing, GC, thread counts, and OOM behavior carefully.

`deploy.resources` fields follow the Compose Deploy Specification and depend on platform/CLI support. Never assume a YAML field is enforced without verifying **the runtime actually applies the limit**.

### 13.3. How Many Replicas Are Enough?

There is no universal `replicas = CPU cores` formula. Base decisions on:

1. Load tests or real traffic with latency percentiles (p50/p95/p99).
2. Per-replica throughput while healthy.
3. CPU/RAM/pool/DB metrics as N increases.
4. Startup time, cache warm-up, health readiness, and graceful shutdown time.
5. Replica redundancy needed for process/container failures versus host limits.
6. Total cost, headroom, and dependency limits.

If throughput stops rising when adding replicas, locate the bottleneck before scaling further. Adding web containers against a saturated DB can degrade the entire system.

## 14. Scaling Without Unnecessary Disruption

`docker compose up -d --scale web=N` adjusts container counts, **without guaranteeing zero-downtime deployment**. In-flight requests can drop if replicas stop/recreate, routing keeps hitting stale endpoints, or new backends aren't ready yet.

### 14.1. Pre-Scale-Up Workflow

A basic workflow:

1. **Identify the target service** and verify it supports multiple instances.
2. Check `container_name`, `ports`, mounts, one-time startup tasks, and network config.
3. Inspect currently running replicas and host/dependency headroom.
4. Verify consistent image digests/versions and env/secret configs across replicas.
5. Ensure readiness endpoints work and proxies/routers discover new backends.
6. Scale up in controlled increments; inspect `ps`, `logs`, readiness, traffic, and latency.
7. If metrics fail to improve or errors spike, prepare to scale back per recovery plan.

Lab example:

~~~bash
docker compose -p scale-lab ps -a
docker compose -p scale-lab up -d --scale web=3
docker compose -p scale-lab ps
docker compose -p scale-lab logs --tail 50 web
~~~

### 14.2. Waiting for Readiness Is Separate from Scaling

Depending on Compose CLI version, `docker compose up` can support `--wait` and `--wait-timeout` to wait for services to report running/healthy:

~~~bash
docker compose -p scale-lab up -d --scale web=3 --wait --wait-timeout 60
~~~

Waiting for `running` or `healthy` **does not prove** the load balancer is routing traffic to the right set of replicas. An internal healthcheck can pass while the app only binds loopback inside the container, leaving external callers unable to connect.

In production, test via **the real client path** through the proxy/ingress while ensuring readiness probes meaningfully test serving capability. Poorly designed healthchecks cause false positives or false negatives.

### 14.3. Scaling Down Requires Graceful Shutdown

When scaling down, an instance being removed may be:

- Serving long HTTP requests.
- Holding WebSocket or TCP keep-alive connections.
- Processing un-ACKed queue jobs.
- Writing file uploads or transactions.
- Holding in-memory user sessions/state.

Terminating too fast yields 502/503 responses or partial data. Compose allows configuring signals and grace periods per service, e.g.:

~~~yaml
services:
  web:
    image: example/web:1
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

This is a **configuration example**; `example/web:1` is not guaranteed to exist. The application must **handle `SIGTERM`**, stop accepting new requests, finish in-flight work within the grace window, and exit; the timeout is only an upper bound and does not make an uncooperative app graceful.

A proxy supporting connection draining and health-based endpoint removal must coordinate with instance shutdown. Compose alone does not supply full drain/routing coordination for every setup.

### 14.4. Recreation on Image/Config Changes Differs from Scaling

When image or Compose configuration changes, `docker compose up` stops and recreates containers to apply updates. `--force-recreate` and `--no-recreate` tune this behavior, yet **never replace** rollback plans and data migrations.

The command:

~~~bash
docker compose -p scale-app up -d --scale web=3 --force-recreate
~~~

merely shows the combination; **never run in production** without a downtime plan, because it forces recreating all matching containers, disrupting connections and wiping writable layers. For strict zero-downtime deployments, use rolling/blue-green strategies or an appropriate orchestrator with tested cutover and rollback.

### 14.5. Scaling Is Not High Availability

Three replicas on **one host** can survive a single process/container failure if a proxy routes around it. Yet if that Docker Engine, host disk, network switch, or host VM goes down, all three fail together.

Surviving host failures requires **multiple hosts**, appropriate load balancing, protected data, and disaster recovery plans. Compose `--scale` alone provides **same-Engine instance replication**, not infrastructure fault tolerance.

## 15. Diagnosing When `--scale` Fails to Create Enough Replicas

Separate issues into two buckets:

- **Containers fail to create** due to config: `container_name`, fixed ports, wrong service, missing image, bad volume path, or resource constraints.
- **Containers create yet fail to serve properly**: crash loops, unhealthy probes, wrong DNS/routing/load balancer, binding only localhost, missing dependencies, or stateful conflicts.

~~~mermaid
flowchart TD
    A["docker compose up --scale web=3"] --> B{"Did Compose report an error?"}
    B -->|Yes| C{"Config/replica error?"}
    C -->|container_name| D["Remove container_name"]
    C -->|port allocated| E["Remove fixed host port or add proxy"]
    C -->|Other| F["Check image, volumes, networks, Engine"]
    B -->|No| G["docker compose ps -a"]
    G --> H{"Are all 3 containers running?"}
    H -->|No| I["logs, inspect State, OOM, startup"]
    H -->|Yes| J{"Are clients hitting right service:port?"}
    J -->|No| K["DNS/network/target port and bind address"]
    J -->|Yes| L["Proxy readiness, latency, distribution, state"]
~~~

### 15.1. Commands to Verify Configuration and Instance Count

~~~bash
docker compose -p scale-lab config
docker compose -p scale-lab ps -a
docker compose -p scale-lab ps -q web
docker compose -p scale-lab logs --tail 100 web
docker compose -p scale-lab logs --index 1 --tail 50 web
~~~

When switching projects, update **both** `-p` and the Compose file directory together. Never pass `-p scale-lab` inside another project's directory, as Compose could apply a different config onto the old project's resources.

### 15.2. Check for Fixed Container Names

In `compose.yaml`, look for:

~~~yaml
services:
  web:
    container_name: my-fixed-web
~~~

If present and you want more than 1 replica, remove it, run `docker compose config`, and retry. Never change it to `container_name: my-fixed-web-1`—it remains one fixed name shared across all replicas.

### 15.3. Check Host Port Mappings

~~~bash
docker compose -p scale-dynamic-ports ps
docker compose -p scale-dynamic-ports port --index 1 web 80
docker compose -p scale-dynamic-ports port --index 2 web 80
~~~

On `port is already allocated`, find which container or host process holds the port using `docker ps` and OS socket tools like `ss`/`lsof` on Linux or `Get-NetTCPConnection` on Windows. **Never kill a process before confirming ownership.**

If a service omits `ports:`, `docker compose port` returns no mapping; that is **normal** for internal-only backends, not proof the container isn't listening internally.

### 15.4. Check DNS and Network Membership

In the lab with `client`:

~~~bash
docker compose -p scale-lab exec -T client nslookup web
docker compose -p scale-lab exec -T client wget -qO- http://web:80/
docker network inspect scale-lab_default
~~~

If `web` fails to resolve:

- Is `client` in the same Compose project/network?
- Did you confuse service name `web` with an auto-generated container name?
- Is `web` started with active endpoints on that network?
- Are `network_mode: host`, `network_mode: none`, external networks, or frontend/backend isolation separating them?

If DNS returns IPs yet HTTP returns connection refused, verify the app actually listens on the **container port** and right interface. An app binding only `127.0.0.1` inside its container cannot accept bridge traffic from other containers.

### 15.5. Check When Requests Hit Only One Replica

If repeated `wget http://web/` calls return only one instance's hostname:

1. Verify enough replicas exist via `compose ps`.
2. Verify DNS lists multiple endpoints on the right network.
3. Check client DNS caching and HTTP keep-alive.
4. Check how the reverse proxy selects upstreams and refreshes endpoint lists.
5. Measure per-replica metrics at the proxy/app to assess actual distribution.

Never assume three `nslookup` records mean three sequential HTTP requests **each hit a different replica**. Verify load balancing against the real protocol and client.

### 15.6. When Only One Replica Fails at Startup

Common causes:

- Startup scripts trying to claim a fixed resource, like a shared lock file or unexpected host port.
- Concurrent uncoordinated schema migrations/initialization.
- Each replica expecting a dedicated mount path yet sharing one.
- Per-replica memory overhead exceeding host limits.
- Applications rejecting multi-instance execution (licensing, single-instance lock).
- Startup ordering / dependency readiness race.

Inspect:

~~~bash
docker compose -p scale-lab ps -a
docker compose -p scale-lab logs --tail 100 web
docker stats --no-stream
~~~

For real apps, collect per-ID `docker inspect`, exit codes, `OOMKilled`, health logs, and app traces. Never slap `--restart=always` on to mask a crash loop.

## 16. Common Operational Scenarios

### Case 1 — Three Web Servers All Claiming Port 8080

**Situation:**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

**Analysis:** all three replicas claim host port 8080, and that mapping cannot auto-load-balance.

**Resolution:** remove `ports` from `web` and put a reverse proxy/edge service publishing host 8080 or 443 with backend discovery and healthchecks. In dev/test, dynamic host ports can also be read per index.

### Case 2 — Kept `container_name` for Easier Log Viewing

**Situation:**

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: app-web
~~~

**Analysis:** trying to fix one container name while needing multiple containers.

**Resolution:** remove `container_name`. Use `docker compose logs web`, `docker compose exec --index`, `docker compose ps`, and labels to identify containers. Service name `web` suffices for network discovery.

### Case 3 — Three Replicas Running, Yet Traffic Is Uneven

**Situation:** `docker compose ps` shows three running containers, yet nearly all client traffic lands on one instance.

**Analysis:** clients may cache DNS/connections, proxies may hold stale upstream lists, LB weights may differ, or one replica is unhealthy and excluded. `--scale` does not control load-balancing algorithms.

**Resolution:** measure per-replica requests, inspect proxy healthchecks and DNS refresh, tune LB policies, and ensure statelessness/retries. Never scale higher before understanding why traffic isn't distributing.

### Case 4 — Scaling Web Replicas Exhausts DB Connections

**Situation:** latency spikes after scaling from 2 to 8 web containers.

**Analysis:** each web container opens its own connection pool. Total DB connections and query concurrency surge; the database saturates even while web CPU looks idle.

**Resolution:** budget total pools, measure DB locks/IO, use connection pooling/proxies, and optimize queries. Scaling web containers will not solve a database bottleneck.

### Case 5 — Scaling Down to One Instance Logs Users Out

**Situation:** sessions are stored in container memory; some users lose sessions after `--scale web=1`.

**Analysis:** removed instances lose in-memory sessions; stale routing may also hit stopped endpoints briefly.

**Resolution:** adopt shared session storage or stateless token strategies, graceful draining, health-aware routing, and scale-down plans.

### Case 6 — Worker Service Processes the Same Job Twice

**Situation:** `--scale worker=3`, and each worker polls a pending tasks table without locking/claiming.

**Analysis:** adding replicas triggers race conditions; Docker does not partition database rows across workers.

**Resolution:** atomic queue/claim transactions, idempotency keys, proper ACK semantics, distributed locks where needed, and bounded retries. Verify duplicate handling before scaling.

### Case 7 — Image Update Wipes Local Files Across Replicas

**Situation:** a service writes uploads into the container writable layer; after `up -d --scale` or recreation, files disappear from replaced replicas.

**Analysis:** writable layers are tied to **one container's** lifecycle, not the service's. Scaling/recreation exposes poor storage placement.

**Resolution:** move uploads to suitable shared/object storage, test backups/restores, and verify permissions/concurrency; never mount one shared database directory across replicas without concurrency support.

## 17. Security and Configuration Governance When Scaling

Adding replicas multiplies **processes with access to networks, secrets, and data**. If every instance shares the same credentials, compromising one instance widens blast radius; yet consolidating everything into one overly privileged container is no answer either.

### 17.1. Never Publish Internal Services Unnecessarily

A Compose pattern to avoid:

~~~yaml
services:
  api:
    image: example/api:1
    ports:
      - "9000:9000"

  database:
    image: postgres:17
    ports:
      - "5432:5432"
~~~

This illustrates **risk analysis**, not a safe deployment: omitting host IP normally publishes across host interfaces. Publishing the database to the host is unnecessary for `api` on the same network to reach it. Scaling `api` also triggers a port conflict on fixed host port `9000`.

Safer approach:

- Only edge proxies/gateways publish ports toward required client networks.
- `api` and `database` use user-defined networks matching trust boundaries.
- Apps connect to databases via service name and **container port**.
- Databases enforce authentication, least privilege, TLS where appropriate, and backups.
- Never open debugger/admin ports to external networks just because multiple replicas make debugging harder.

### 17.2. Per-Service Secrets and Identity

Compose can grant a secret to an authorized service, yet scaling that service creates multiple instances all sharing access to that secret. Do not treat `--scale` as generating distinct per-container credentials.

When per-instance workload identity/credentials are required, use a proper workload identity mechanism. Never try interpolating a nonexistent `INDEX` variable into secret names.

Also:

- Never bake API keys into images via Dockerfile `ARG`/`ENV`.
- Restrict access to the Docker Engine API; daemon control is highly privileged.
- Never mount the Docker socket into a web container just so it can "learn its replica number."
- Scope `secrets` and `env_file` tightly per service rather than handing every secret to every replica.
- Avoid logging environment variables, tokens, or private paths.

### 17.3. Consistent Images and Provenance

All replicas in a deployment should run the **intended image version and config**. Mutable tags like `latest` can resolve to different bytes over time; uncoordinated rollouts/recreations can produce a mixed fleet.

Release pipelines should:

1. Build images via controlled Dockerfiles/BuildKit.
2. Verify dependencies, SBOM/scanning/signatures/provenance per policy.
3. Pin immutable image digests/version tags per release where appropriate.
4. Deploy with health/smoke tests and metrics monitoring.
5. Verify **all replicas** match the expected image/config.
6. Prepare rollbacks and compatible migrations.

Passing healthchecks do not prove an image is secure; conversely, passing vulnerability scans do not prove the app serves properly once scaled.

### 17.4. Review Network and Storage Alongside Replica Counts

Adding replicas increases the number of endpoints able to reach dependencies. If a `backend` network holds the DB, attach only services that genuinely need it. Never add debug containers onto production backend networks merely to run `curl`.

For bind mounts or named volumes, verify:

- Are concurrent writers permitted on those files/directories?
- Does the storage driver support concurrency semantics?
- Are file ownership/UID/GID consistent across replicas?
- Do Docker Desktop and remote Engines differ in host paths?
- Were backups/restores tested before scaling stateful services?

**Never** scale a standalone database with `--scale db=3` expecting Docker to set up replication.

## 18. Reinforcement Exercises

### Exercise A — Scaling Up, Down, and Observing Replicas

1. Use the `compose-scale-lab` setup from Section 5.
2. Confirm no `container_name` is set and `web` has no `ports`.
3. Run `docker compose -p scale-lab up -d --scale web=3`.
4. Read `docker compose ps` and record the number of `web` containers.
5. Run `docker compose exec --index 1/2/3` individually to check hostnames; explain why they differ.
6. From `client`, test `nslookup web` and `wget http://web:80/`.
7. Scale from 3 to 5, then down to 2; record changes in container instances.
8. Tear down the project and explain why files in removed replicas' writable layers are not durable.

**Question:** Why doesn't an HTTP request need a host port when the client shares the Compose network? Does a replica count in YAML or CLI guarantee all instances are healthy?

### Exercise B — Diagnosing Fixed `container_name`

Given:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: company-web
~~~

1. Predict what happens when running `docker compose up -d --scale web=4`.
2. Distinguish this error from `port is already allocated`.
3. Fix the config to run four replicas without `container_name`.
4. State the command to view logs solely for replica #2.
5. State the command to inspect the hostname of replica #3.
6. Explain why `container_name: company-web-${INDEX}` fails to create unique per-replica names.

### Exercise C — Reproducing and Fixing Fixed Host Port Errors

Given:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18086:80"
~~~

1. Verify host port `18086` is free; start one replica.
2. Try scaling to two and record the actual error.
3. Explain why both containers can still listen on container port 80.
4. Propose Option A: drop `ports` and use a proxy publishing a single host port.
5. Propose Option B: assign each replica an ephemeral host port and read it with `docker compose port --index`.
6. Evaluate the risk of removing `127.0.0.1` in `ports`.
7. Explain why `--network host` or `--privileged` is not a fix.

### Exercise D — Distinguishing DNS Discovery from HTTP Load Balancing

In a lab with three replicas:

1. Run `nslookup web` from `client` to view endpoint IPs.
2. Call `wget http://web/` repeatedly and record returned hostnames.
3. If every request lands on one replica, give at least **three hypotheses** besides "scaling failed."
4. Show how `docker compose ps` and `exec --index` prove independent containers exist.
5. Propose configuring a reverse proxy with **dynamic backend discovery** and health-aware routing.
6. Explain why a proxy that fails to refresh DNS/IPs breaks after recreation.

**Criterion:** never use a single `wget` result to claim load balancing works.

### Exercise E — Evaluating Stateless vs. Stateful Workloads

Given a system:

~~~text
web API -> database
       -> Redis session cache
       -> object storage uploads
worker  -> message queue
~~~

Decide which services can try `--scale N` directly and which need extra preconditions:

- Web API can scale once sessions/uploads don't sit solely in writable layers.
- Workers need queue semantics, idempotency, and graceful shutdown.
- Databases need replication/leader election/backup architecture; never scale by sharing a data directory.
- Redis/caches need replication/persistence models and shared-state awareness.
- Migrations/cron need single-execution coordination or distributed locks.

Outline how to set connection limits, concurrent jobs, and host resource budgets per replica count.

### Exercise F — Following a Troubleshooting Workflow

An operator runs:

~~~bash
docker compose up -d --scale api=4
~~~

yet gets:

~~~text
container api-1 running
container api-2 running
container api-3 exited
container api-4 created
~~~

This is an **illustrative state summary**, not literal CLI output. List the investigation order:

1. `docker compose config` to check image, ports, `container_name`, mounts, networks.
2. `docker compose ps -a` to verify real states.
3. `docker compose logs api` and per-replica logs if needed.
4. `docker inspect` for exit code, `OOMKilled`, health.
5. Check for host port or storage path collisions.
6. Test DNS and app connectivity from a same-network client, without confusing service name with container name.
7. Recommend rollback/scale-down if occurring in production.

Never assume four healthy replicas exist simply because `up` returned your prompt.

### Exercise G — Designing Safe Scalable Operations

Suppose you want three web replicas on one Docker host, public HTTPS for users, and an internal database accessed only by the API. Sketch the components and answer:

- Which service publishes port 443? Should `web` and `db` publish to the host?
- How does backend DNS/service discovery work?
- Does the proxy perform health-based endpoint selection and IP refresh?
- How are sessions, uploads, and DB connection pools handled?
- When scaling down from 3 to 1, how does graceful draining work?
- If the Docker host dies, does the service stay up? If not, what is needed for HA?
- Where do replica credentials come from? Should the Docker socket be mounted in `web`?

## 19. Pre- and Post-Scale Review Checklist

| Item | Question to Answer | Evidence |
| --- | --- | --- |
| Service | Right service name and project? | `docker compose config`, `-p` |
| Replica count | Desired N; how many containers actually running? | `docker compose ps -a` |
| `container_name` | Is a fixed container name declared? | Compose config |
| Host ports | Are multiple replicas claiming one fixed host port? | `ports:`, `compose port`, `docker ps` |
| Internal ports | Is the app listening on the right port/interface? | Logs, requests from same-network container |
| DNS | Does service name resolve on the network? | `nslookup`, `network inspect` |
| Load balancer | Discovers new endpoints / drops failing instances? | Proxy config, request metrics |
| Readiness | Are new instances able to serve requests? | Healthcheck, smoke test |
| Data | Are writable layers/sessions tied to specific replicas? | Storage design, tests |
| Shared volumes | Risk of concurrent writers on the same data dir? | Volume config, filesystem semantics |
| One-time tasks | Do migrations, cron, or mail jobs run N times? | Startup logic, distributed locks |
| Resources | Do host/DB/queues have headroom at N× load? | CPU/RAM, pools, DB metrics |
| Graceful drain | Does scale-down handle `SIGTERM` and active requests? | Shutdown test, proxy policies |
| Security | Were broad host ports or excessive secrets exposed? | Port/network/secret review |
| Deploy consistency | Are image digests/configs identical across replicas? | Inspect, release manifest |
| Recovery | Are rollback, backups/restores, or multi-host HA ready? | Runbooks and drills |

### Quick Decision Workflow

~~~mermaid
flowchart TD
    A["Want to scale SERVICE=N"] --> B{"Does service support multiple instances?"}
    B -->|No or unclear| C["Check stateful/sessions/cron/locks"]
    B -->|Yes| D{"Has container_name?"}
    D -->|Yes| E["Remove container_name"]
    D -->|No| F{"Has fixed host port?"}
    F -->|Yes| G["Switch to proxy or dynamic ports"]
    F -->|No| H["Confirm network/DNS, readiness, and state"]
    E --> F
    G --> H
    H --> I{"Host and dependencies have capacity?"}
    I -->|No| J["Reduce scale or add/redesign capacity"]
    I -->|Yes| K["compose up -d --scale SERVICE=N"]
    K --> L["ps, logs, health, client smoke test"]
    L --> M{"Meets performance and safety targets?"}
    M -->|No| N["Investigate, rollback/drain"]
    M -->|Yes| O["Monitor metrics and record results"]
~~~

## 20. Summary and Key Takeaways

| Statement | True or False? | Why |
| --- | --- | --- |
| `--scale web=3` runs three containers for one service | **True** when Compose/Engine can create all instances | Each container has its own lifecycle |
| Three containers listening on container port 80 collide | **False** across isolated network namespaces | Container ports are not host bindings |
| You can scale to three even with `container_name` | **False** | Compose blocks scaling > 1 with a fixed container name |
| `ports: ["8080:80"]` across three replicas on one host auto-LBs | **False** | Replicas collide over the same host port |
| `ports: ["80"]` only declares an internal port | **False** | It publishes a dynamically assigned host port |
| Removing `ports` blocks same-network containers from connecting | **False** | Use service DNS and container ports |
| Multi-IP service DNS guarantees even HTTP balancing | **False** | DNS, TCP reuse, and proxy policies behave differently |
| Increasing replicas multiplies resource/pool use and startup tasks | **True** | Requires capacity and concurrency review |
| Scaling a database sets up Docker replication automatically | **False** | Requires dedicated DB architecture |
| Three replicas on one host survive host failure (HA) | **False** | All depend on one host/Engine |

**Conclusion:** `docker compose up -d --scale web=3` is a practical way to increase container count for replicable services. To use it safely, **omit `container_name`**, avoid **fixed host ports on scaled replicas**, pair **service DNS with a proper proxy**, and verify **readiness, traffic, data, resources, and security**. Scaling does not end when the command exits cleanly; it succeeds when users get reliable service and every replica's lifecycle remains well-managed.

### References

- [Docker CLI: docker compose up, --scale option](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker CLI: docker compose scale](https://docs.docker.com/reference/cli/docker/compose/scale/)
- [Docker CLI: docker compose exec, --index option](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker CLI: docker compose logs, --index option](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker CLI: docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker CLI: docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose: Networking and service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Compose file: services, container_name, scale, ports](https://docs.docker.com/reference/compose-file/services/)
- [Compose Deploy Specification: replicas and resources](https://docs.docker.com/reference/compose-file/deploy/)
- [Docker Engine: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Publish container ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/)
- [Docker: Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker: BuildKit build secrets](https://docs.docker.com/build/building/secrets/)
