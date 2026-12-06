# Scaling Service Containers and Handling Host Port Conflicts

> **Chapter:** Running Multi-Container Applications with Docker Compose

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. When an application needs to serve more requests or process more concurrent jobs, you can run multiple containers from the same service to increase throughput and maintain availability if one instance fails.

Docker Compose supports scaling a service's container count using `--scale`. However, each replica is an independent container with its own network address and lifecycle. If every replica tries to bind a fixed host port, Docker cannot attach multiple containers to the same host IP, port, and protocol endpoint. Therefore, you must design suitable access paths: internal communication by service name, dynamic host ports when individual replica access is truly required, or placing a reverse proxy/load balancer in front.

## 1. What Is a Replica and When Should You Scale?

A Compose service describes how to create containers: image or build context, command, environment, networks, volumes, health checks, and other runtime properties. When scaling a service to multiple replicas, Compose creates multiple containers from that same service definition.

For example, service `api` might have three containers:

```mermaid
flowchart TB
    C["Docker Compose project"] --> S["Service: api"]
    S --> A["api-1"]
    S --> B["api-2"]
    S --> D["api-3"]
    A --> N["Docker network"]
    B --> N
    D --> N
    N --> DB["Service: db"]
```

Replicas share the service configuration, yet each container has its own:

- Container ID and name.
- Network endpoint and IP address.
- Process tree and writable filesystem layer.
- Logs and runtime status.
- Volumes mounted per service definition.
- Same image and declared configuration values, apart from instance-specific metadata provided by the platform or app.

Scaling suits stateless services or services engineered for multi-instance execution—such as stateless APIs, web frontends, independent message-processing workers, file-conversion tasks, or consumers with work-distribution mechanisms.

Do not scale a service solely because CPU is high without diagnosing the bottleneck. The constraint may lie in the database, connection limits, locks, storage, external APIs, or resource settings. Adding replicas can increase load on dependencies and destabilize the system further.

## 2. Scaling Services with Docker Compose

### 2.1. Using `--scale`

Common command:

```bash
docker compose up -d --scale api=3
```

This instructs Compose to bring service `api` to three containers. If the project is not running, Compose creates and starts required services. If the service currently has one or two containers, Compose adjusts the count to reach three replicas.

You can scale multiple services in one command:

```bash
docker compose up -d \
  --scale api=3 \
  --scale worker=4
```

The name after `--scale` is the service name in the Compose file, not a container name. The number is the desired total replica count, not an increment. For instance, going from three to five uses `--scale api=5`.

### 2.2. Scaling Up and Scaling Down

Scale up:

```bash
docker compose up -d --scale api=5
```

Compose creates additional containers to reach five replicas.

Scale down:

```bash
docker compose up -d --scale api=2
```

Compose removes excess containers down to two replicas. Scaling down can terminate processes currently handling requests or jobs on removed containers. Applications must support graceful shutdown, request draining, message ack/requeue, and durable job state storage.

Do not rely on replica naming order to predict which container will be removed. If a replica keeps local data inside its writable layer, that data is lost when the container is deleted. Durable data must live in databases, object storage, or volumes designed for multi-instance access.

### 2.3. Checking Replica Counts

Inspect services and container status:

```bash
docker compose ps
docker compose ps api
```

Include stopped containers:

```bash
docker compose ps --all
```

You can verify container counts for a service in the project's container list. Container names typically combine project, service, and replica index, such as `orders-api-1`, `orders-api-2`, `orders-api-3`. Never hardcode container names into application configs because containers can be recreated and names/IDs can change across the project lifecycle.

View logs across all replicas of a service:

```bash
docker compose logs --tail=100 api
```

Follow live logs:

```bash
docker compose logs -f api
```

Compose aggregates logs by container and prefixes each line with the service/container name so you can identify which replica emitted each message.

## 3. Configuring a Scalable Service

A basic stateless service:

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      APP_ENV: production
      HTTP_PORT: "8080"
    expose:
      - "8080"
    networks:
      - app-net

networks:
  app-net:
```

Scale the service:

```bash
docker compose up -d --scale api=3
```

In this example, `api` declares no fixed host port. Containers join the shared network and can communicate with other services in the project through Docker service discovery.

### 3.1. Do Not Set a Fixed `container_name`

Do not declare a fixed `container_name` on a service that needs multiple replicas:

```yaml
services:
  api:
    image: orders-api:2.4
    container_name: orders-api
```

A fixed container name can belong to only one container at a time. Compose cannot create multiple replicas sharing that name. Scaling a service with `container_name` will fail or be unable to create additional replicas.

Let Compose generate container names automatically. If an identifier is needed for logs or telemetry, use hostname/container metadata or platform-supplied environment variables; never tie business logic to replica index numbers.

### 3.2. Services Must Support Concurrent Execution

Before scaling, confirm the application can safely run multiple instances:

- Do requests depend on in-memory sessions inside a single process?
- Can two workers pick up the same job simultaneously?
- Are local files used to store shared state?
- Do replicas write to the same volume or file without locking?
- Are there connection limits to databases or external APIs?
- Do idempotency, retry, and duplicate-handling mechanisms exist?

For APIs with sessions, move session state to a shared store or adopt stateless authentication. For workers, use queues with clear delivery semantics and design safe handling for redelivery. For stateful tasks, persist state in a shared dependency and control concurrent operations.

## 4. Why Do Fixed Host Ports Cause Conflicts?

Consider:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "8080:8080"
```

This mapping requests each container to bind host port `8080` and forward traffic to container port `8080`. When scaling to three replicas:

```bash
docker compose up -d --scale api=3
```

All three containers attempt to claim the same host endpoint `0.0.0.0:8080/tcp`. A single host endpoint cannot be exclusively bound by multiple identical container mappings. Docker may create the first container and then fail creating subsequent replicas with an error stating the port is already allocated or in use.

Conflict diagram:

```text
Host 0.0.0.0:8080/TCP
        |
        +----> api-1:8080
        |
        +----> api-2:8080   Conflict on the same host endpoint
        |
        +----> api-3:8080   Conflict on the same host endpoint
```

Conflicts are evaluated by the combination of host bind address, port, and protocol. The same port number can be used separately for TCP and UDP, yet two containers cannot both bind the same host IP/port/protocol with standard independent mappings.

The container port itself does not cause the conflict. Multiple containers can all listen on `8080` inside their own network namespaces. The conflict arises on the host port when multiple replicas request the same host endpoint.

## 5. Distinguishing Container Ports and Host Ports

Container ports belong to each container's network namespace. Thus, all replicas can listen on the same port:

| Replica | Container Address | Listener |
|---|---|---|
| `api-1` | `172.20.0.2` | `0.0.0.0:8080/TCP` |
| `api-2` | `172.20.0.3` | `0.0.0.0:8080/TCP` |
| `api-3` | `172.20.0.4` | `0.0.0.0:8080/TCP` |

Addresses above are illustrative; actual IPs are assigned by the Docker network.

Host ports belong to the host machine's network namespace. To publish each replica to the host, each replica must receive a non-conflicting host endpoint, or an intermediary component must accept traffic on a stable host port and distribute it across replicas.

Applications inside containers must also bind to the right address. For services receiving traffic from a Docker network, listeners usually must bind `0.0.0.0:8080` inside the container. Binding only to `127.0.0.1:8080` prevents requests arriving at the container's IP from reaching the listener.

## 6. Approach 1: Omit Host Ports and Use Internal Service Discovery

This is usually the simplest approach when services only need to communicate with one another inside a Docker network.

Example:

```yaml
services:
  api:
    image: orders-api:2.4
    expose:
      - "8080"
    networks:
      - backend

  worker:
    image: orders-worker:2.4
    environment:
      API_URL: http://api:8080
    networks:
      - backend

networks:
  backend:
```

Scale the API:

```bash
docker compose up -d --scale api=3
```

`worker` uses service hostname `api` and container port `8080`. Docker provides internal DNS for services on the network. Each replica gets its own endpoint while participating in service discovery under the service name.

`expose` documents internal ports the service intends to serve; it publishes no host ports. On user-defined networks, containers on the same network can connect to each other's listeners even without `expose`. Declaring it mainly clarifies the configuration.

Never place fixed container IPs in client config. IPs change when containers are recreated or scaled. Use service names to avoid relying on ephemeral addresses.

Service discovery locates endpoints; it does not mean the application automatically balances requests perfectly across every replica. Clients or proxies must handle multiple endpoints, retries, and health checks. DNS caching and address selection depend on the client runtime.

## 7. Approach 2: Publish Dynamic Host Ports per Replica

If you need direct host access to individual containers for debugging or testing, omit the host port so Docker allocates an available host port for each container.

Compose example:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "8080"
```

Scale:

```bash
docker compose up -d --scale api=3
```

Each replica listens on container port `8080`, while Docker assigns a separate dynamic host port to each container. Assigned ports may change across recreations.

View mappings:

```bash
docker compose ps
```

Or check a service mapping:

```bash
docker compose port api 8080
```

With multiple replicas, inspect the container list and each container's mapping; never assume one host port represents all replicas. Dynamic host ports are useful for labs and diagnostics, not as stable endpoints for production clients.

If external machines need access, inspect Docker's bind address, firewalls, and routing. Never hardcode dynamic host ports into long-lived client configs because ports change when containers recreate.

## 8. Approach 3: Place a Reverse Proxy or Load Balancer in Front

In web application deployments, the standard pattern is publishing only a reverse proxy or load balancer port. API replicas publish no host ports; the proxy connects to the service over the Docker network.

Diagram:

```mermaid
flowchart TB
    U["Client"] --> P["Reverse proxy :80/:443"]
    P --> N["Docker network"]
    N --> A["api replica 1 :8080"]
    N --> B["api replica 2 :8080"]
    N --> C["api replica 3 :8080"]
```

Illustrative Compose:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "80:80"
    networks:
      - frontend
      - backend
    depends_on:
      - api

  api:
    image: orders-api:2.4
    expose:
      - "8080"
    networks:
      - backend

networks:
  frontend:
  backend:
```

Scale the API:

```bash
docker compose up -d --scale api=3
```

The proxy claims only host port `80` (and optionally `443` for TLS). API replicas share container port `8080` on the private network. The proxy's upstream configuration must discover active replicas and distribute requests per your desired policy.

The example above shows network topology only; the proxy image must be supplied with matching upstream configuration. Do not assume every proxy automatically discovers new replicas merely because a service name exists. Choose a suitable discovery mechanism such as dynamic DNS resolution, config/template reloading, a Docker provider, or a load balancer control plane.

### 8.1. Choosing a Load-Balancing Algorithm

A load balancer can distribute requests using:

- **Round robin:** cycles sequentially across backends.
- **Least connections:** prefers the backend with fewest open connections.
- **Weighted balancing:** distributes according to capacity weights.
- **Hash or affinity:** pins a client/session to a backend by key.

Not every algorithm fits every workload. For stateless APIs, round robin often suffices for simple traffic. For long-lived connections, WebSockets, or varied request durations, consider least connections or another fitting policy. Use session affinity only when genuinely required and after understanding the impact when a replica is replaced.

### 8.2. Health Checks and Removing Unhealthy Backends

The load balancer should stop routing requests to unhealthy replicas. You can use a healthcheck in Compose to observe container status:

```yaml
services:
  api:
    image: orders-api:2.4
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 10s
      timeout: 3s
      retries: 3
```

This example requires `curl` in the image; if absent, use a health check command suited to the application's runtime. Docker's health status does not automatically configure every reverse proxy. The proxy must be wired to an appropriate backend health-checking mechanism.

`depends_on` can order startup and, with suitable health conditions, wait for dependencies to turn healthy within Compose's scope. It does not replace health checks and retry logic inside applications when dependencies change state later.

## 9. Approach 4: Assign Different Host Ports to Separate Services

You can assign distinct host ports by defining each instance as its own service:

```yaml
services:
  api-a:
    image: orders-api:2.4
    ports:
      - "18081:8080"

  api-b:
    image: orders-api:2.4
    ports:
      - "18082:8080"

  api-c:
    image: orders-api:2.4
    ports:
      - "18083:8080"
```

This gives each instance a fixed host endpoint, suited for labs or small setups requiring direct access to specific nodes. However, the instances are three distinct services requiring duplicated config, scaling, and separate updates. This is not scaling a single service with `--scale`.

For a scaled service, you cannot assign different fixed host ports per replica via one mapping in the service definition. Use dynamic host ports or a reverse proxy/load balancer for flexible scaling.

## 10. Host Ports, Bind Addresses, and Protocols

Port conflicts depend on more than port numbers. Docker binds an endpoint consisting of host address, port, and protocol.

For example, two mappings can use port `8080` if bound to two different host IP addresses:

```bash
docker run -d --name api-local \
  -p 127.0.0.1:8080:8080/tcp \
  orders-api:2.4

docker run -d --name api-lan \
  -p 192.0.2.20:8080:8080/tcp \
  orders-api:2.4
```

`192.0.2.20` is an illustrative documentation address. Any bind address must actually exist on the host. This technique does not solve scaling multiple replicas that share a specific host address and port.

TCP and UDP are distinct protocols. One application can publish both on the same port number:

```yaml
services:
  dns:
    image: dns-image:1.0
    ports:
      - "127.0.0.1:1053:53/udp"
      - "127.0.0.1:1053:53/tcp"
```

Here a single service publishes two protocols. If scaled to multiple replicas, each replica still requires its own host endpoint per protocol or a front-end architecture that distributes traffic.

### 10.1. Binding to Loopback Does Not Resolve Replica Conflicts

Example:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "127.0.0.1:8080:8080"
```

Binding `127.0.0.1` restricts reachability to the host, yet when scaling to three replicas, all three still request `127.0.0.1:8080/tcp`. Replacing `0.0.0.0` with `127.0.0.1` does not make the endpoint shareable.

To keep loopback access while scaling replicas, use dynamic host ports or publish a single proxy on loopback that forwards to API replicas over the Docker network.

## 11. Volume and Data Considerations When Scaling

Compose applies the same volume declarations to all replicas of a service. If multiple replicas mount the same named volume in write mode, they can read and write to the same storage area concurrently.

This works when the application is designed for shared filesystem access and safe concurrency. It is dangerous if each replica assumes files or directories are private with no concurrent writers.

Scenarios to evaluate:

- Uploaded files with colliding filenames across requests.
- Temp files or local caches treated as business state.
- SQLite or file-based databases accessed by multiple processes.
- Job workers editing the same state file simultaneously.
- Log files written concurrently by multiple processes.
- Volume backends lacking required locking or sharing semantics.

For stateless APIs, store uploads in object storage or a shared storage service engineered for concurrent access. For databases, use a dedicated database service with its own replication/clustering rather than scaling a database container like a stateless web API.

Per-replica private state demands an explicit storage identity and lifecycle strategy. Local Compose does not automatically turn a shared volume into partitioned, synchronized stateful storage.

## 12. Resource Limits and the Real Capacity of Scaling

Scaling increases container/process counts without increasing the host's physical hardware. Three replicas still compete for CPU, memory, file descriptors, network bandwidth, and connection pools.

Before increasing replicas, inspect:

- Available host CPU and memory.
- CPU/memory requests or limits if supported.
- Database maximum connection limits.
- External API rate limits.
- Worker thread/process counts per container.
- Processing latency and queue depth.
- Load balancer and network capacity.

If each API replica opens 30 database connections, scaling from 2 to 10 replicas raises connections from 60 to 300. The database can bottleneck even while the API has plenty of spare CPU.

Scale based on metrics: latency, throughput, error rate, queue depth, CPU, memory, and dependency saturation. Scale incrementally, observe impact, and scale back down when load subsides.

## 13. Scaling Workers and Parallel Job Processing

Workers are usually easier to scale than APIs because they publish no host ports. Replicas connect to a broker or queue and pull jobs according to system semantics.

Example:

```yaml
services:
  worker:
    image: orders-worker:2.4
    environment:
      QUEUE_NAME: orders
    networks:
      - backend
    restart: unless-stopped

networks:
  backend:
```

Run four workers:

```bash
docker compose up -d --scale worker=4
```

Each worker pulls jobs from the queue. The broker determines message distribution; Compose simply creates the requested number of containers. Ensure:

- Jobs can be retried safely.
- Handlers are idempotent or deduplicated against duplicate delivery.
- Messages are acknowledged only after work completes per broker semantics.
- Workers handle `SIGTERM`, stop claiming new jobs, and drain active jobs.
- Long-running jobs checkpoint or support resumption if a worker is replaced.
- Worker count stays within broker and dependency capacity.

Scaling workers down terminates some containers. Without graceful shutdown, in-flight jobs can be interrupted and requeued according to queue settings.

## 14. Scaling Services via `deploy.replicas`

Compose files can declare desired replica counts using `deploy.replicas` on supporting setups:

```yaml
services:
  api:
    image: orders-api:2.4
    deploy:
      replicas: 3
```

You can override the count directly from the CLI:

```bash
docker compose up -d --scale api=5
```

`--scale` overrides `deploy.replicas` for that invocation. Pick one primary source of configuration to avoid confusion when file replica counts differ from deployment commands.

Compose CLI and orchestration platforms vary in how completely they support `deploy` attributes. If portability matters, test against your Compose version and deployment target. Do not confuse Compose `deploy.replicas` with metric-based cluster autoscaling; local Compose provides no automatic scaling based on CPU or traffic.

## 15. Observing Replicas and Diagnosing Port Conflicts

### 15.1. Check Container Status and Names

```bash
docker compose ps --all
```

The output shows which containers are running, stopped, or errored. If only one replica is running when three were requested, inspect errors from the failed container creation attempts.

### 15.2. View Logs by Service and Container

```bash
docker compose logs --tail=100 api
docker compose logs -f api
```

If multi-replica logs interleave, identify the container name in each line's prefix. View logs for a single container using the Docker CLI:

```bash
docker logs --tail=100 orders-api-2
```

Replace the example container name with the actual name from `docker compose ps`.

### 15.3. Inspect Port Mappings

```bash
docker compose ps
docker compose port api 8080
docker ps --format "table {{.Names}}\t{{.Ports}}"
```

`docker compose port` shows the host mapping for a service port. With multiple replicas using dynamic host ports, cross-check individual containers in `docker compose ps` and the `PORTS` column of `docker ps`.

### 15.4. Check Which Host Ports Are Already Bound

On Linux:

```bash
sudo ss -lntup
docker ps --format "table {{.Names}}\t{{.Ports}}"
```

On Windows, you can use:

```powershell
Get-NetTCPConnection -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 8080
```

Docker may use NAT rules instead of user-space host listeners. Therefore, seeing no process in `ss` or `Get-NetTCPConnection` does not prove a port is unused by Docker. Inspect both Docker container mappings and firewall/NAT rules.

### 15.5. Recognizing Port-Already-Allocated Errors

Error messages may state that the port is already allocated, address already in use, or endpoint binding failed. Resolution sequence:

1. Identify which service publishes the conflicting host port.
2. Check for leftover containers or old projects.
3. Check for host processes holding the port.
4. Confirm the mapping's host IP and protocol.
5. Pick another host port, drop the host port for dynamic allocation, or remove publishing from replicas.
6. Rerun `docker compose up -d --scale ...`.
7. Verify replica count and port mappings after startup.

Never delete containers or kill host processes belonging to another project just to free a port before confirming ownership.

## 16. Hands-On Workflow: Scaling an API and Resolving Port Conflicts

This lab uses a sample API listening on container TCP port `8080`. Substitute your own test image if desired.

### Step 1: Create a Configuration with a Fixed Host Port

```yaml
services:
  api:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=hello"]
    ports:
      - "18080:8080"
```

This configuration intentionally illustrates host port conflict. The image must listen on port `8080` as specified in `command`.

### Step 2: Start One Replica

```bash
docker compose up -d --scale api=1
docker compose ps
```

Confirm one container is running and host port `18080` is published.

### Step 3: Attempt to Scale to Three

```bash
docker compose up -d --scale api=3
```

Because every replica requests the same host endpoint `18080/tcp`, Compose cannot bind that mapping for all containers. Observe the error and project status; never assume scaling succeeded just because one container remains up.

### Step 4: Remove the Fixed Host Port

Edit the service to omit `ports`:

```yaml
services:
  api:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=hello"]
    expose:
      - "8080"
```

Restart:

```bash
docker compose up -d --scale api=3
docker compose ps
```

All replicas can now listen on container port `8080` within the private network. Other services in the project connect using hostname `api` and port `8080`.

### Step 5: If Host Access to Individual Replicas Is Needed

Use a single container-port mapping so Docker allocates dynamic host ports:

```yaml
services:
  api:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=hello"]
    ports:
      - "8080"
```

Recreate three replicas and inspect assigned host ports:

```bash
docker compose up -d --scale api=3
docker compose ps
```

Host ports can change on recreation. Use this only for debugging or clients supporting dynamic endpoints. For production apps, placing a reverse proxy/load balancer in front is usually better.

### Step 6: Clean Up

```bash
docker compose down
```

This stops and removes project-managed containers and networks. Named volumes are kept by default; omit `-v` unless intentionally deleting data.

## 17. Common Errors and Resolutions

**Scaled up yet only one replica runs.** Inspect container creation errors in `docker compose up` output—specifically fixed host ports, `container_name`, volume mounts, or image startup failures.

**Port already allocated error.** Multiple replicas request the same host IP/port/protocol. Remove fixed host ports, switch to dynamic ports, or place a load balancer in front.

**Removed `ports` and now other services cannot connect.** Check whether both services share a Docker network, whether the app binds `0.0.0.0` inside the container, and whether clients use the right service name and container port.

**Host reaches one replica but cannot locate the others.** Use `docker compose ps` to check each container's mapping. If a stable endpoint is needed, use a reverse proxy rather than tracking dynamic host ports.

**Scaling workers causes jobs to run twice.** Check ack/retry logic, visibility timeouts, locks, idempotency, and graceful shutdown. Compose only spawns replicas; it does not enforce queue semantics.

**Replicas overwrite each other's files.** Multiple containers may mount the same volume. Partition data by key/namespace, use concurrency-safe storage, or move state to a proper data service.

**Scaling replicas overloads the database.** Compute total connection pool size, query load, and throughput. Reduce replica count or cap pool size per container, then scale guided by metrics.

**Proxy routes all requests to a single replica.** Check how the proxy resolves service names, caches DNS, tracks upstreams, and checks health. Do not assume service discovery automatically balances traffic as desired.

**New replica starts receiving traffic before it is ready.** Implement proper health/readiness checks, retry unready dependencies, and configure the load balancer to route only to healthy backends.

**Cannot scale a service with `container_name`.** Remove the fixed container name so Compose can generate unique names per replica.

## 18. Pre-Scaling Checklist

Before scaling a service up or down, confirm:

- [ ] The service supports running multiple instances concurrently.
- [ ] No fixed `container_name` is declared.
- [ ] No fixed host port is shared across replicas.
- [ ] Service-to-service traffic uses Docker networks and service names.
- [ ] A reverse proxy/load balancer is present if a stable host endpoint is needed.
- [ ] If using dynamic host ports, clients handle changing endpoints.
- [ ] Applications bind the right interface and container port.
- [ ] Shared volumes have safe multi-instance read/write semantics.
- [ ] Sessions, caches, locks, and job states do not live solely in local memory.
- [ ] Database connection pools and dependency limits accommodate total replica count.
- [ ] Health checks and graceful shutdown function properly.
- [ ] You know how to inspect logs, status, and port mappings for each replica.
- [ ] Metrics exist to evaluate scale-up/scale-down impact.
- [ ] Impact of scaling down and terminating active work has been tested.

## 19. Conclusion

Docker Compose scales a service's container count via `docker compose up -d --scale SERVICE=N`. Replicas share a service definition while maintaining independent container IDs, network endpoints, and lifecycles. Stateless services or workers designed for parallel execution suit scaling well; stateful services require explicit data and synchronization strategies.

Host port conflicts happen when multiple replicas try to bind the same host IP, port, and protocol. Container ports can match across replicas because each container has an isolated network namespace. For internal traffic, use service names on a Docker network without publishing host ports. For direct host access, dynamic host ports can be used; for stable client endpoints, place a reverse proxy or load balancer in front of replicas. Always inspect container counts, health, logs, mappings, and dependency capacity after scaling.
