# Service-to-Service Communication via DNS Names and Internal Ports

In the **Running Multi-Container Applications with Docker Compose** chapter, components of an application typically run in separate containers: frontend, API, database, cache, and message broker. Docker Compose creates networks for services and provides internal DNS so they can locate one another using stable names. This allows an application to connect to another service using the service name and the port on which the process inside that container is listening.

For **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, it is essential to understand the boundary between images, containers, network namespaces, and service ports so multi-container applications can be deployed and replaced independently. A service in Compose typically calls another service via its DNS name on a shared network—for example, an API connecting to a database at `database:5432`. A published port such as `15432:5432` is for clients outside Docker accessing through the host; it is not the port the API uses for internal communication.

## 1. Compose Networks Form the Foundation for Service Communication

When running a Docker Compose project, Compose typically creates a default network for the project. Services in the project attach to that network if no custom network is declared. On this network, Docker provides internal DNS so a service can resolve another service's name to the corresponding container IP address.

Example of a project with three services:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0

  api:
    image: example/api:1.0

  database:
    image: postgres:17
~~~

Compose creates the project's default network and attaches all three services to it. On this network:

- `frontend` can connect to `api` using the hostname `api`.
- `api` can connect to `database` using the hostname `database`.
- `database` can be reached from `api` on the PostgreSQL port inside the container.
- Services do not need to know the exact container IP addresses assigned.

The API application can be configured with:

~~~text
DB_HOST=database
DB_PORT=5432
~~~

or using a URL:

~~~text
jdbc:postgresql://database:5432/catalog
~~~

The service name is registered by Compose in the Docker network's internal DNS. When a container is recreated and receives a new IP, the service name remains the name used to locate the service. This keeps configuration free from ephemeral IP dependencies.

### 1.1. Service Name Is a Logical Address

The service name in the Compose file is the logical name other services use to find each other. Example:

~~~yaml
services:
  order-api:
    image: example/order-api:1.0

  order-db:
    image: postgres:17
~~~

The `order-api` service connects to the database via hostname `order-db`. This name is not the image name, the full container name, or an IP address.

Choose short, clear service names using lowercase letters, digits, and hyphens. Stable names keep configuration readable and reduce reliance on runtime details.

### 1.2. DNS Works Only Within a Shared Network

A service can resolve and connect to another service via Docker DNS only when they share a common network. If two services reside on separate networks, the other's service name is not automatically available.

Example:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    networks:
      - frontend-net

  database:
    image: postgres:17
    networks:
      - backend-net

networks:
  frontend-net:
  backend-net:
~~~

`frontend` and `database` share no common network. `frontend` cannot use the hostname `database` to connect directly. If an API needs to sit in between, place the API on both `frontend-net` and `backend-net`.

## 2. DNS Names and Internal Ports

When one service calls another, the connection address typically takes the form:

~~~text
<service-name>:<container-port>
~~~

Examples:

| Client Service | Target Service | Hostname | Internal Port |
|---|---|---|---:|
| `frontend` | `api` | `api` | `8080` |
| `api` | `database` | `database` | `5432` |
| `api` | `redis` | `redis` | `6379` |
| `worker` | `rabbitmq` | `rabbitmq` | `5672` |
| `api` | `object-store` | `object-store` | `9000` |

The address used is the target service's DNS name and the port on which the application inside the target container is listening.

Examples:

~~~text
http://api:8080
database:5432
redis:6379
rabbitmq:5672
~~~

Do not substitute `localhost` for the hostname when connecting to another service. Inside the client container, `localhost` points to the client container itself, not the target service.

### 2.1. Internal Ports Differ from Host Ports

Suppose the API listens on port `8080` inside its container and is published to the host via:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "18080:8080"
~~~

There are two access paths:

- Clients running on the host call `localhost:18080`.
- Other services on the same network call `api:8080`.

Port `18080` is the host port. Port `8080` is the container port. The frontend or other services do not call host port `18080` for internal communication.

Diagram:

~~~text
Client on host
      |
      v
localhost:18080
      |
      v
Docker port publishing
      |
      v
api container :8080
      ^
      |
      | api:8080 via Compose network
      |
frontend container
~~~

If `frontend` runs in a container and calls `api:18080`, the connection can fail because `18080` belongs to the host. Use `api:8080` to route directly over the internal network.

### 2.2. Example Database with a Separate Host Port

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"

  database:
    image: postgres:17
    ports:
      - "127.0.0.1:15432:5432"
~~~

The API connects to the database at `database:5432`. Developers on the host can use `localhost:15432` to connect with a database client tool.

Do not use `database:15432` from the API, because `15432` is the host port. And do not use `localhost:15432` from the API, because `localhost` is the API container's own loopback.

If PostgreSQL does not need to be accessed from the host, omit the `ports` section on the database. Services on the same network can still communicate via port `5432` of the database container.

## 3. Port Publishing Is Unnecessary for Internal Communication

A service can accept connections from other services on the same network without declaring `ports`.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8080"

  database:
    image: postgres:17
~~~

`api` can accept connections from other services on the shared network at port `8080`, even without `ports`. In Docker, containers on the same network can connect to any port the peer process is listening on; publishing ports to the host is unnecessary.

### 3.1. `EXPOSE` vs. `expose` in Compose

A Dockerfile may state:

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` is metadata documenting the expected port of the application inside the image. It does not create host port mappings and is not a firewall rule.

Compose can declare:

~~~yaml
services:
  api:
    expose:
      - "8080"
~~~

`expose` documents internal ports a service is expected to provide. It does not publish ports to the host. On a Docker network, `expose` is not a prerequisite for another service to connect to a listening port.

To enable host access, use `ports`:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8080"
~~~

### 3.2. Do Not Publish Every Service

Publish only services that clients outside Docker must access, such as a web frontend or API gateway. Databases, caches, and message brokers typically only need internal communication.

Omitting published ports reduces exposure from the host and external networks. However, it does not replace authentication, authorization, or network segmentation between services.

## 4. Explicit Network Configuration in Compose

For small applications, the project's default network is often enough. When an application has multiple tiers or you need to restrict which services can communicate, declare dedicated networks.

Example separating frontend and backend:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend-net

  api:
    image: example/api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    networks:
      - frontend-net
      - backend-net

  database:
    image: postgres:17
    networks:
      - backend-net

networks:
  frontend-net:
  backend-net:
~~~

Connectivity model:

~~~text
Host browser
     |
 localhost:8080
     |
     v
+------------------+
| frontend         |
| frontend-net     |
+--------+---------+
         |
         | api:8080
         v
+------------------+
| api              |
| frontend-net     |
| backend-net      |
+--------+---------+
         |
         | database:5432
         v
+------------------+
| database         |
| backend-net      |
+------------------+
~~~

In this design:

- `frontend` and `api` share `frontend-net`, so `frontend` can resolve `api`.
- `api` and `database` share `backend-net`, so `api` can resolve `database`.
- `frontend` is not on `backend-net`, so it cannot directly use `backend-net` internal DNS to reach `database`.
- `api` bridges the two tiers.

This is role-based network organization. Keep in mind that a service attached to multiple networks can communicate over every network it joins; placing the API on both networks intentionally creates a bridge between tiers.

### 4.1. Internal Networks

You can declare a backend network with no outbound connectivity:

~~~yaml
networks:
  backend-net:
    internal: true
~~~

An internal network is useful for databases or services that only need to communicate within that network. It restricts external connectivity according to Docker's network properties.

If a container simultaneously participates in another network with external connectivity, that container can still communicate through the other network. Therefore, `internal: true` is not a comprehensive firewall policy for all network paths of a container.

### 4.2. Shared External Networks Across Multiple Projects

By default, each Compose project's networks are project-scoped. Two separate Compose projects usually have separate default networks and cannot automatically resolve each other's service names.

To share a network, you can create the network beforehand:

~~~bash
docker network create shared-services
~~~

Then declare the external network in the Compose files:

~~~yaml
networks:
  shared-services:
    external: true
    name: shared-services
~~~

Services attached to `shared-services` can communicate via the shared network's internal DNS. Ensure service names or aliases do not collide and explicitly control which projects join this network.

Avoid placing every service from every project on one shared network unnecessarily. Shared networks broaden the set of reachable endpoints across workloads.

## 5. Network Aliases and Alternative Names

A service can have aliases on a network. Aliases allow clients to use a logical name different from the service name.

Example:

~~~yaml
services:
  database:
    image: postgres:17
    networks:
      backend-net:
        aliases:
          - catalog-db
          - primary-database

  api:
    image: example/api:1.0
    environment:
      DB_HOST: catalog-db
    networks:
      - backend-net

networks:
  backend-net:
~~~

On `backend-net`, the API can resolve `catalog-db` or `primary-database` to reach the `database` service.

Aliases are scoped per network. A service can have different aliases on different networks. Avoid assigning identical aliases to unrelated services on the same network because resolution results may become ambiguous.

### 5.1. Stable Aliases for Logical Endpoints

Aliases are useful when clients expect a logical name such as `primary-database` or `payments-api`. When a backend is replaced, the alias can be maintained on the replacement service within the same network.

However, aliases do not perform stateful failover or data synchronization. If promoting a database replica to primary, you must have proper promotion procedures, consistency guarantees, and logical endpoint updates matching your database architecture.

## 6. DNS Changes When Containers Are Recreated

Containers typically receive IP addresses from the Docker network at creation time. Those IPs can change after a container is removed and recreated. Therefore, never store fixed container IPs in configuration files.

Use:

~~~text
http://api:8080
database:5432
~~~

instead of:

~~~text
http://172.20.0.5:8080
172.20.0.6:5432
~~~

When a container is recreated, Docker DNS can return the new address for the service name. Applications should use DNS service names and be able to reconnect when a backend changes.

### 6.1. Connection Pools and DNS Caching

An application may resolve DNS once and keep TCP connections open in a connection pool. If the target container is replaced, existing connections may close or become unusable. Having a stable DNS name does not automatically migrate old TCP connections to the new container.

Clients should have:

- Connect and read timeouts.
- Bounded retries with backoff.
- Ability to recreate connections when existing ones close.
- DNS cache policies appropriate for the runtime.
- Health checks or readiness reflecting dependency connectivity.

Do not retry indefinitely, and do not retry write operations without knowing whether they are idempotent. For transactions the server might have processed before the connection dropped, use idempotency keys or reconciliation checks.

### 6.2. Scaling a Service

Compose can run multiple replicas of a service:

~~~bash
docker compose up -d --scale api=3
~~~

The service name `api` acts as the logical endpoint for the replica group. DNS on the network can return the addresses of the containers belonging to that service. Clients must handle connecting to multiple addresses and cases where a replica is replaced.

Do not assume DNS round-robin guarantees perfect load balancing or session persistence. When you need load balancing, health-aware routing, sticky sessions, or circuit breaking, place an appropriate reverse proxy/load balancer in front.

Avoid declaring a fixed `container_name` on services that need scaling. `container_name` enforces a specific container name and prevents running multiple replicas of one service.

## 7. Services Must Listen on the Right Interface and Port

Successful DNS resolution does not mean the application is ready to accept connections. The target service must have a process listening on the internal port and appropriate interface.

Suppose the API listens on `127.0.0.1:8080` inside the container. Another container connects to `api:8080` via the API container's IP, not via the API container's loopback. If the server binds only to loopback, connections from other containers will fail.

Services receiving connections from the network usually must bind to:

~~~text
0.0.0.0:8080
~~~

`0.0.0.0` is the wildcard IPv4 address within the container's network namespace. It allows the process to listen on the appropriate IPv4 interfaces. Access is still governed by networks, firewalls, and other policies.

### 7.1. Server Configuration Examples

Node.js:

~~~javascript
server.listen(8080, "0.0.0.0");
~~~

Spring Boot can use:

~~~properties
server.address=0.0.0.0
server.port=8080
~~~

If the framework already binds to all interfaces by default, no override is needed. Verify your specific configuration and actual listener state.

### 7.2. Service Ports Must Match

If the API listens on `8080` but the client calls `api:80`, DNS resolves properly yet the connection hits the wrong port. Check all of the following together:

- The port the server process is actually listening on.
- The container port the client should call.
- The host port published if external clients exist.
- The environment variables or config files actually loaded.

Do not mechanically copy the host port from `ports` and use it as the internal port.

## 8. Startup Ordering and Dependency Readiness

Services often depend on one another. The API needs the database; the worker needs the message broker; the frontend needs the API. Compose can control startup order with `depends_on`.

Short-form example:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - database

  database:
    image: postgres:17
~~~

The short form instructs Compose to start `database` before `api` per dependency order. However, the database process may have started without being ready to accept queries. Short-form `depends_on` does not guarantee the database is healthy before the API attempts to connect.

### 8.1. Waiting for a Health Check

Declare a healthcheck for the database and use `condition: service_healthy`:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-dev-password
      POSTGRES_DB: catalog
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Under this condition, Compose waits for `database` to report healthy before starting `api`. The example uses an illustrative lab password; real environments require proper secret mechanisms.

### 8.2. Readiness Does Not Replace Application Retries

`depends_on` solves part of initial project startup ordering. It does not guarantee a dependency will remain available throughout the container's entire lifecycle.

The database can restart, the network can blip, or a connection pool can drop connections. Applications still need:

- Connect and query timeouts.
- Bounded retries for recoverable errors.
- Backoff and jitter when multiple clients reconnect simultaneously.
- Appropriate health/readiness reporting.
- Graceful error handling when a dependency is unavailable.
- Protection against data loss or duplication when requests are retried.

Do not tie a liveness check directly to database availability in a way that restarts every API instance whenever the database experiences an outage. Readiness checks and dependency monitoring are generally better suited for this.

## 9. Complete Example: Frontend, API, PostgreSQL, and Redis

A catalog application has four services:

- `frontend` serves the web UI.
- `api` handles business logic.
- `database` stores primary data.
- `redis` serves as a cache.

Compose:

~~~yaml
services:
  frontend:
    image: example/catalog-frontend:1.0
    ports:
      - "127.0.0.1:8080:80"
    environment:
      API_BASE_URL: http://localhost:18080
    networks:
      - frontend-net
    depends_on:
      - api

  api:
    image: example/catalog-api:1.0
    ports:
      - "127.0.0.1:18080:8080"
    environment:
      HTTP_PORT: "8080"
      DB_HOST: database
      DB_PORT: "5432"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    networks:
      - frontend-net
      - backend-net
    depends_on:
      database:
        condition: service_healthy
      redis:
        condition: service_started

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-dev-password
    volumes:
      - catalog-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend-net

  redis:
    image: redis:7-alpine
    networks:
      - backend-net

volumes:
  catalog-data:

networks:
  frontend-net:
  backend-net:
    internal: true
~~~

There is an important detail in the `frontend` example: `API_BASE_URL=http://localhost:18080` is intended for JavaScript running inside a browser on the host, since the API is published on host port `18080`. This variable only has effect if the frontend image includes a mechanism to inject runtime configuration into the browser app; many static frontend apps require generating a runtime config file or baking the URL at build time. If `frontend` is a server-side application running inside the container and that process itself calls the API, it must use `http://api:8080`. Which URL applies depends on where the client process executes.

Internal connection paths:

- API calls `database:5432`.
- API calls `redis:6379`.
- The frontend container calls `api:8080` when requests originate from a frontend process inside the container.
- The browser on the host calls `localhost:8080` via the frontend port mapping; if the browser calls the API directly, it uses `localhost:18080` via the API port mapping.

Database and Redis are solely on `backend-net` and publish no host ports in this example. The API joins both networks to accept requests from `frontend` and reach backend services.

In a real environment, replace illustrative passwords with proper secrets, add a healthcheck for Redis if startup readiness matters, and verify runtime variables for frontend/API.

## 10. Communication Between Compose Projects

By default, each Compose project's networks are project-scoped. If project A has an `api` service and project B has a `database` service, the two do not automatically resolve each other's names merely because they share a Docker host.

Two common options:

1. Attach the communicating services to a shared, explicitly managed external network.
2. Place tightly coupled components in the same Compose project if they share a deployment lifecycle.

Example creating a shared network:

~~~bash
docker network create platform-net
~~~

Project A:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - platform-net

networks:
  platform-net:
    external: true
    name: platform-net
~~~

Project B:

~~~yaml
services:
  database:
    image: postgres:17
    networks:
      platform-net:
        aliases:
          - shared-database

networks:
  platform-net:
    external: true
    name: platform-net
~~~

The API can use the hostname `shared-database` if both projects attach to `platform-net`.

An external network has an independent lifecycle from the Compose projects. Compose does not create or remove it on `up`/`down` like project-managed networks. Administrators must create, authorize, and clean it up through a separate workflow.

## 11. Service DNS and Network Security

Service names help locate endpoints, but DNS is not an authentication mechanism. Knowing the database name does not mean a client is authorized to read data; however, if two services share a network and a port is open, they usually have network reachability to each other.

Key principles:

- Attach services only to networks they actually need.
- Separate frontend and backend networks when beneficial for access boundaries.
- Do not publish databases, caches, or brokers to the host unnecessarily.
- Enable application/protocol-level authentication and authorization.
- Use TLS when transport security is required, including on internal networks if the threat model calls for it.
- Limit container privileges and avoid running processes as root unnecessarily.
- Do not treat DNS names or network aliases as secrets.
- Audit multi-network services carefully since they act as bridges between network zones.

If a service is compromised, network segmentation limits how many endpoints an attacker can reach. Still, a service attached to multiple networks can communicate on each of them; design topology intentionally.

## 12. Commands to Test DNS and Connectivity

When one service cannot reach another, test from inside the client container itself.

### 12.1. Inspect Services and Container Status

~~~bash
docker compose ps
~~~

Check which services are running, exited, or unhealthy. A service that is not running cannot accept connections even if DNS is configured.

### 12.2. Inspect Networks

~~~bash
docker compose config
docker network ls
docker network inspect project_backend-net
~~~

Actual network names typically carry Compose's project prefix unless `name` or an external name is used. Use `docker network ls` to find the exact name before inspecting.

Verify that both containers belong to a common network. Without a shared network, service names do not establish connectivity between them.

### 12.3. Test DNS from the Client Container

If the image includes `getent`:

~~~bash
docker compose exec api getent hosts database
~~~

Or use a DNS utility inside a diagnostic container on the same network:

~~~bash
docker run --rm --network project_backend-net busybox:1.36 nslookup database
~~~

If the name fails to resolve, check service names, network membership, and aliases. Minimal production images may omit `nslookup`, `curl`, or `getent`; do not install them solely to run in production. You can run a temporary debug container with appropriate permissions and network attachment.

### 12.4. Test the Target Port

~~~bash
docker compose exec api sh
~~~

From the API shell, try connecting to `database:5432` or `redis:6379` using an available client. If the image lacks a shell, use a temporary diagnostic tool on the network.

Distinguish errors:

| Result | Possible Cause |
|---|---|
| DNS name not found | Services are not on the same network, or wrong name/alias |
| Connection refused | Address is reachable, but no process is listening on that port |
| Timeout | Firewall, routing, overloaded service, or packets receive no reply |
| Authentication failed | Network connected; wrong credentials or application permissions |
| HTTP 404/500 | Connection reached HTTP server; error in route or application handling |

### 12.5. Inspect Port Publishing

~~~bash
docker compose port api 8080
~~~

This command shows the host port mapped to the specified container port. It is useful when host clients need to reach a service.

For service-to-service communication, continue using service names and container ports. Never use the published host port as the internal address.

## 13. Common Configuration Mistakes

**Using `localhost` to call another service.** `localhost` points to the client container itself. Use the service name on a shared network.

**Using host port instead of container port.** Internal services call `api:8080` when the API listens on `8080` inside its container, not `api:18080` when `18080` is the host port.

**Two services share no network.** Service DNS does not work across isolated networks. Attach them intentionally to a shared network.

**DNS resolves properly yet connection refused.** The process may not be running yet, may be bound to the wrong interface, or may listen on a different port. Inspect listeners and logs.

**Application binds `127.0.0.1` inside container.** Other services cannot reach it via the container IP. Bind to a suitable interface such as `0.0.0.0` if accepting network connections.

**Hardcoding container IPs.** IPs can change upon recreation. Use DNS service names or network aliases.

**Treating `depends_on` as readiness.** Short form primarily orders startup. Use healthchecks with suitable conditions and implement retries in the application.

**Publishing the database just so the API can reach it.** An API on the same network can call `database:5432` without publishing any port to the host.

**Using `container_name` on scalable services.** Fixed names prevent running multiple replicas. Use service names and DNS.

**Two Compose projects cannot reach each other.** Each project has a separate network by default. Create a shared external network if communication is required.

**DNS cache retains old IP after recreation.** Clients or connection pools may hold stale entries. Handle reconnection and DNS caching appropriately.

**Assuming `expose` acts as a firewall.** `expose` does not replace firewalls or network policies. Control network membership and application authentication.

## 14. Workflow for Designing Service Communication

When adding a service to a Compose application, follow this order:

1. Identify which service is the client and which is the server.
2. Identify the port the server process actually listens on inside the container.
3. Place both services on the same network if communication is needed.
4. Choose a stable service name or network alias.
5. Configure the client with the hostname and container port.
6. Publish ports only if clients outside Docker require access.
7. Verify the server binds to an interface reachable from the network.
8. Declare healthchecks and startup dependencies if needed.
9. Add timeouts, retries, and reconnect logic in the application.
10. Restrict network membership according to least privilege.
11. Test DNS, routing, ports, and authentication from the client container itself.
12. Test behavior when services are recreated or scaled.

Do not hardcode runtime IPs into configuration files. Do not use host ports for internal connections. Explicitly document the service name, container port, and network each client must join.

## 15. Hands-On Lab: Testing Inter-Service DNS and API-to-Database Calls

This lab uses Docker Compose to create three services on a shared network. You need Docker Engine or Docker Desktop and an API image with an appropriate endpoint. Illustrative configurations can be adapted to your actual application.

### 15.1. Create the Compose File

~~~yaml
services:
  frontend:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - app-net

  api:
    image: example/catalog-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    networks:
      - app-net
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: lab-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - app-net

networks:
  app-net:

volumes:
  db-data:
~~~

The lab password is for local lab use only. In real environments, use a secret mechanism and never commit credentials to a repository.

### 15.2. Start the Application

~~~bash
docker compose up -d
docker compose ps
~~~

Compose creates the network and starts services according to the declared dependencies.

### 15.3. Test Database DNS from the API

If the API image has `getent`:

~~~bash
docker compose exec api getent hosts database
~~~

Otherwise, run a debug container:

~~~bash
docker run --rm --network <project>_app-net busybox:1.36 nslookup database
~~~

Replace the network name with the actual name from `docker network ls`.

### 15.4. Test Database Connectivity

From the API container, use a database client or available TCP check tool to connect to `database:5432`. Do not use `localhost:5432` or a published host port.

### 15.5. Test Host Access

From the host, request:

~~~bash
curl http://127.0.0.1:8080
~~~

This is the published frontend port. The database publishes no port, so host clients cannot use `localhost` to access the database through an undeclared mapping.

### 15.6. Test Recreating the Database

~~~bash
docker compose up -d --force-recreate database
~~~

Observe the API reconnecting to the database by service name. The container IP may change, while the `database` hostname remains stable. Inspect API logs and confirm the connection pool recovers.

### 15.7. Clean Up the Lab Environment

~~~bash
docker compose down
~~~

The named volume `db-data` is preserved by default. Run `docker compose down -v` only when you want to delete lab data and have confirmed nothing needs to be kept.

## 16. Service Communication Checklist

- [ ] Services that need to communicate share at least one network.
- [ ] Clients use service names or network aliases as hostnames.
- [ ] Clients use the container port the server process listens on.
- [ ] `localhost` is not used to call other services.
- [ ] Host ports are not used for internal communication.
- [ ] Servers bind to an appropriate interface inside their network namespace.
- [ ] Ports are published only for services requiring host or external access.
- [ ] It is understood that `EXPOSE` and `expose` do not replace `ports`.
- [ ] Networks are segmented by tier and least privilege.
- [ ] External networks are used only when cross-project sharing is needed.
- [ ] Aliases do not collide and have clear network scope.
- [ ] Applications handle reconnection when target containers are replaced.
- [ ] `depends_on` is not mistaken for a guarantee of continuous dependency readiness.
- [ ] Appropriate timeouts, retries, and health/readiness checks exist.
- [ ] Fixed `container_name` is not used on scalable services.
- [ ] DNS, ports, routing, and authentication have been verified from the client container.
- [ ] Databases and caches are not published to the host unnecessarily.

## 17. Conclusion

Docker Compose provides internal DNS for services sharing a network. Clients can use service names or network aliases as hostnames and connect to the port on which the target application listens inside its container, such as `api:8080` or `database:5432`. This mechanism keeps configuration stable across container recreations and IP changes.

Always distinguish container ports from published host ports. Internal communication normally needs no `ports`; publish ports only when clients outside Docker need access. Dedicated networks restrict which services can discover and connect to one another, while health checks, timeouts, retries, and reconnection handling enable applications to withstand container lifecycle changes. Designing explicitly around service names, container ports, and network membership makes multi-container applications easier to deploy, scale, and troubleshoot.
