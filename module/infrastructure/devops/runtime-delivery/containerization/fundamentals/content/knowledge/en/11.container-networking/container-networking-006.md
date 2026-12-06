# Resolving Container Names and Network Aliases in DNS-Enabled Networks

In the **Container Networking, DNS, and Service Publishing** chapter, this lesson explains how containers locate each other by name on Docker networks that support DNS. The content focuses on container names, service names, network aliases, alias scoping, and how to troubleshoot when name resolution fails.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as distinguish containers from virtual machines. When deploying multiple services, internal DNS enables applications to connect using stable names rather than depending on IP addresses that can change when containers are recreated.

## 1. Why Is Container Name Resolution Needed?

An application often consists of multiple components, such as an API, database, cache, and message broker. These components need to communicate over the network. If an application is configured with a container's IP address, that configuration can quickly become stale because IP addresses are typically assigned dynamically when containers join a network.

For example, an API needs to connect to a database. If `172.20.0.4` is configured directly, when the database is recreated and receives a different IP, the API keeps trying to connect to the old address. Using a name such as `database` allows Docker to resolve the name to the current address within the appropriate network.

Internal DNS provides several benefits:

- Services can locate each other using memorable names.
- Containers can be replaced and receive new IPs while application configuration remains unchanged.
- A service can be called by its service name or a declared alias.
- Networks establish connectivity boundaries; only containers participating in the relevant network can use that network's internal DNS.
- Applications decouple service address configuration from the lifecycle of individual container instances.

A DNS name is a logical access point. It does not guarantee the IP address stays fixed, nor does it replace application retry logic, health checks, or connection management.

## 2. Internal DNS on Docker Networks

Docker provides DNS service discovery for user-defined networks. On Linux Docker Engine, containers connected to a user-defined bridge network can resolve container names and network aliases through Docker's embedded DNS. Overlay networks also support service discovery in applicable deployment modes.

For Linux containers connected to a user-defined network, Docker typically configures an internal resolver at `127.0.0.11`. This resolver handles container, service, or alias names within the network scope and forwards external DNS queries according to host configuration.

```mermaid
flowchart LR
    API[API container]
    DNS[Docker embedded DNS]
    DB[Database container]
    CACHE[Cache container]
    EXT[External DNS]
    API -->|Lookup database| DNS
    DNS -->|Address on network| DB
    API -->|Lookup cache| DNS
    DNS -->|Address on network| CACHE
    API -->|Internet domain| DNS
    DNS -->|Forward query| EXT
```

When the API queries `database`, the Docker resolver finds the matching endpoint on the network the API participates in. When the API queries an external domain, Docker can forward the query to configured upstream DNS servers.

### 2.1. User-Defined Bridge Networks vs. the Default Bridge

Not all Docker networks share the same DNS behavior.

| Network type | Container name resolution |
|---|---|
| User-defined bridge | Supports resolving container names and network aliases among containers on the same network |
| Default `bridge` | Does not provide automatic container-name DNS like user-defined bridges; legacy `--link` should not be used for new designs |
| User-defined overlay | Supports service discovery among workloads joining the overlay per Docker Swarm configuration |
| Host network | Container uses the host's network namespace; lacks the dedicated DNS service discovery of a bridge network |

For new applications, create user-defined networks rather than relying on the default bridge. User-created networks make it easier to manage connectivity boundaries and DNS by service group.

## 3. Container Names and Network Aliases

### 3.1. Container Names

When creating a container, you can set its name with `--name`:

```bash
docker run -d --name orders-db --network app-net postgres:16
```

The name `orders-db` is the container identifier in Docker Engine. On the user-defined network `app-net`, other containers on the same network can use this name to resolve the container's address.

Container names must be unique within a Docker daemon. If you create a new container with the same name while the old container still exists, Docker reports a name conflict. After removing the old container, you can create a new container with the same name.

### 3.2. Network Aliases

A network alias is an additional name attached to a container's endpoint on a specific network. Aliases decouple the service name clients use from the instance name or container name.

Example:

```bash
docker run -d \
  --name orders-db-instance-1 \
  --network app-net \
  --network-alias database \
  postgres:16
```

The container is named `orders-db-instance-1`, while on `app-net` other containers can look up `database`. The alias `database` does not rename the container in Docker Engine; it is an additional DNS name on the network where the alias is attached.

A single container can have multiple aliases on the same network:

```bash
docker run -d \
  --name orders-db-instance-1 \
  --network app-net \
  --network-alias database \
  --network-alias orders-store \
  postgres:16
```

Clients on `app-net` can use either `database` or `orders-store` to reach that endpoint. Aliases are valid only within the scope of the declared network; containers on other networks do not automatically resolve these names.

### 3.3. Attaching Aliases After a Container Is Running

You can connect a container to a network and set an alias using `docker network connect`:

```bash
docker network connect \
  --alias database \
  app-net \
  orders-db-instance-1
```

This command connects the container to `app-net` and registers the alias `database` on that network. If the container is already in the network, you cannot re-add the same connection as if it were an independent update operation; inspect the state with `docker network inspect` and adjust according to the connection lifecycle.

To remove the connection from the network:

```bash
docker network disconnect app-net orders-db-instance-1
```

When an endpoint is disconnected from a network or the container is removed, the corresponding DNS record is no longer served as an active endpoint on that network. Clients may still hold stale results in a DNS cache or connection pool for a period, so applications must handle connection errors and re-resolve names.

## 4. Scope of a Network Alias

An alias is tied to an endpoint on a specific network, not a global name across the Docker host. If a container participates in two networks, it can have different aliases on each network.

```bash
docker network create frontend-net
docker network create backend-net

docker run -d --name api \
  --network frontend-net \
  --network-alias public-api \
  example/api:1.0

docker network connect \
  --alias orders-api \
  backend-net api
```

In this example, container `api` has alias `public-api` on `frontend-net` and alias `orders-api` on `backend-net`. A container participating only in `frontend-net` cannot use the `backend-net` alias `orders-api` to locate `api`.

Sharing a network is also part of the security boundary. Do not connect all containers to a single network if service groups need isolation. Create networks based on communication needs, such as frontend and backend, and connect containers only to the networks they require.

## 5. Name Resolution in Docker Compose

Docker Compose creates networks for an application and provides DNS service discovery based on service names. Services on the same network can communicate using the names declared under `services`.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    networks:
      - backend

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    networks:
      backend:
        aliases:
          - database

networks:
  backend:
    driver: bridge
```

In this example:

- Compose creates the user-defined network `backend`.
- Services `api` and `db` both connect to this network.
- Service name `db` serves as an internal DNS name.
- The additional alias `database` also points to the `db` service's endpoint on the `backend` network.
- The API uses `DB_HOST=database` without needing to know the database container's IP.

In Compose, service names are usually the right choice for services to call each other. Avoid setting `container_name` solely to get a friendly DNS name; `container_name` can restrict scaling a service to multiple containers. When an alternative compatibility name is needed, declare network aliases explicitly.

### 5.1. Aliases Across Multiple Networks

A service can participate in multiple networks with distinct aliases per network:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      frontend:
        aliases:
          - orders-api
      backend:
        aliases:
          - api-internal

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    networks:
      - backend

networks:
  frontend:
  backend:
```

Containers belonging to service `api` have alias `orders-api` on network `frontend` and `api-internal` on network `backend`. Service `db` joins only `backend`; therefore, containers on `frontend` cannot automatically reach the database via DNS or that network.

### 5.2. Service Names Remain Stable When Containers Are Recreated

Compose may replace containers when configuration or images change. The new container may receive a different IP, yet the service name remains unchanged in the configuration. Clients continue using the service name, and DNS returns the current endpoint address.

This does not mean open TCP connections automatically migrate to the new container. When a database or API is recreated, old connections can be reset. Applications need reconnect logic, backoff retries, and handling for temporarily unavailable services.

## 6. Hands-On: Creating a Network and Resolving Aliases

This lab uses two simple containers to observe DNS on a user-defined bridge network.

### 6.1. Create the Network

```bash
docker network create demo-net
```

Inspect the network:

```bash
docker network inspect demo-net
```

### 6.2. Run a Container with an Alias

```bash
docker run -d \
  --name web-one \
  --network demo-net \
  --network-alias frontend \
  nginx:alpine
```

The container has name `web-one` and alias `frontend` on `demo-net`.

### 6.3. Look Up Names from Another Container

Run BusyBox on the same network and look up both the container name and the alias:

```bash
docker run --rm \
  --network demo-net \
  busybox:1.36 nslookup web-one

docker run --rm \
  --network demo-net \
  busybox:1.36 nslookup frontend
```

Both queries return the IP address of `web-one`'s endpoint on `demo-net`. The BusyBox image is used because `nslookup` is built into it in this example; other minimal application images may not include DNS tools.

### 6.4. Test Name Resolution from Another Network

Create a second network:

```bash
docker network create isolated-net
```

Look up the alias from a container participating only in `isolated-net`:

```bash
docker run --rm \
  --network isolated-net \
  busybox:1.36 nslookup frontend
```

This query fails to find `web-one`'s alias `frontend` because the lookup container does not participate in `demo-net`. This demonstrates the network scope of DNS aliases.

### 6.5. Clean Up

```bash
docker rm -f web-one
docker network rm demo-net isolated-net
```

Remove networks only after containers are no longer connected to them.

## 7. Multiple Containers Sharing One Alias

Docker allows multiple endpoints on the same network to share the same alias. This can be useful when one logical name represents multiple instances of the same component.

Example:

```bash
docker run -d --name web-a \
  --network demo-net \
  --network-alias web \
  nginx:alpine

docker run -d --name web-b \
  --network demo-net \
  --network-alias web \
  nginx:alpine
```

Other containers on `demo-net` can look up the alias `web`. When an alias is shared by multiple endpoints, Docker does not guarantee clients always receive a specific container. Do not rely on return ordering or treat duplicate aliases as a full load-balancing solution.

If load distribution and instance health checks are needed, use a reverse proxy, load balancer, or an orchestration platform with proper service discovery. A network alias only provides a name to locate endpoints; it does not perform health checks, stateful load balancing, or session management.

## 8. Distinguishing DNS Aliases from Other Mechanisms

| Mechanism | Function | Characteristics |
|---|---|---|
| Container name | Identifies a container in Docker and can be used as a name on a user-defined network | Tied to the instance lifecycle |
| Network alias | Additional name for an endpoint on a network | Scoped to the network; can change with connections |
| Compose service name | Service name provided by Compose via DNS on shared networks | More stable than individual container instance names/IPs |
| `extra_hosts` | Adds static name-to-IP mappings to the container's hosts file | Does not update automatically when endpoint IPs change |
| `ports` / port publishing | Exposes a container port on the host or a host address | Does not create an internal DNS alias |
| `host.docker.internal` | Special name commonly used from Docker Desktop containers to reach the host | Not an alias for another container |

### 8.1. `extra_hosts` Is Not Dynamic Service Discovery

Compose supports `extra_hosts` to add static mappings to the hosts file:

```yaml
services:
  api:
    image: example/orders-api:1.0
    extra_hosts:
      - "legacy-db=192.0.2.20"
```

This is a static configuration mapping that does not track IP changes when a target container is recreated. For containerized services on the same user-defined network, use service names or network aliases instead of hardcoding IPs in `extra_hosts`.

### 8.2. Port Publishing Is Unnecessary for Same-Network Internal Communication

Two containers on the same network can communicate directly via the address and port the application listens on inside the container. You do not need to publish ports to the host just so other containers can reach the service.

For instance, the API connects to the database via `database:5432` on a shared network. Publishing `-p 5432:5432` is only needed if a client outside the network, such as a tool on the host, needs to access the database through a host port and deployment policy allows it.

## 9. DNS Scope, Caching, and Reachability

### 9.1. Names Resolve Only Within Applicable Networks

A container must join the network that holds the corresponding endpoint or alias. If two containers do not share a network, knowing each other's name does not establish connectivity. Check both DNS and network membership.

A container participating in multiple networks can have multiple IP addresses, one per network. Names are resolved within the client's network to the endpoint matching that network; do not assume every client always receives the same IP.

### 9.2. DNS Caching and IP Changes

Applications, runtimes, or DNS libraries can cache resolution results. When a container is recreated, internal DNS may update the endpoint while a client retains the old IP until the cache expires or the application re-queries.

Therefore:

- Use service names or aliases rather than persisting container IPs long-term.
- Design clients to reconnect when connections reset.
- Do not assume a DNS lookup happens only once at process startup.
- Choose timeouts and retries with backoff to avoid overwhelming services that are not ready yet.
- Distinguish DNS errors (name cannot be found) from TCP errors (IP resolved, but port cannot be reached).

### 9.3. DNS Does Not Prove Service Readiness

A successful name resolution only indicates a matching endpoint record exists. It does not prove the application has finished starting, the database is accepting connections, or health checks are passing.

Compose can use healthchecks and dependency conditions to coordinate startup order as appropriate, but applications should still retry connections. Services may restart or become temporarily unavailable after initial startup.

## 10. Inspecting Network and DNS Configuration

The following commands help identify which networks a container participates in and which aliases are declared.

List networks:

```bash
docker network ls
```

Inspect network details:

```bash
docker network inspect app-net
```

Inspect a container's network configuration:

```bash
docker inspect orders-api \
  --format '{{json .NetworkSettings.Networks}}'
```

View the DNS resolver inside a container if the image has a shell:

```bash
docker exec orders-api cat /etc/resolv.conf
```

Test name resolution:

```bash
docker exec orders-api getent hosts database
```

If the image lacks `getent`, `nslookup`, `dig`, or a shell, run a temporary diagnostic container on the same network:

```bash
docker run --rm --network app-net busybox:1.36 nslookup database
```

The diagnostic container must join the exact network being tested. Running it on a different network will not reflect the application network's DNS.

## 11. Troubleshooting Common Errors

| Symptom | Possible cause | What to check |
|---|---|---|
| Cannot resolve container name | Containers not on the same user-defined network or using default bridge | Check `docker network inspect` and network membership of both containers |
| Container name resolves, but alias does not | Alias not attached to the network the client uses | Check `--network-alias`, `docker network connect --alias`, and network scope |
| Alias works on one network, fails on another | Aliases are valid only on the network where declared | Connect client to the right network or declare the alias on the needed network |
| Name resolves to old IP after recreate | Client or DNS library cached stale result | Check DNS cache, reconnect, and re-query the name |
| DNS resolves, but connection is refused | Application not yet listening, wrong port, or bound to wrong interface | Check logs, health, listening ports, and application config |
| Container calls `localhost` and cannot reach other service | `localhost` points to the current container itself | Use the target container's service name or network alias |
| Two endpoints share an alias, client hits unintended instance | Shared alias and DNS does not guarantee a specific endpoint | Use appropriate service discovery/load balancer or distinct aliases |
| Compose services cannot find each other | Two services not on the same network or wrong service/alias name | Check `networks` in Compose and names declared under `services` |
| `extra_hosts` still points to old IP | Hosts mapping is static | Switch to DNS service discovery on a user-defined network |

When diagnosing, proceed in order: verify containers are running, confirm both endpoints share a network, check names/aliases, run a DNS query from the right network, and only then inspect ports and application state. This separates name-resolution failures from connectivity or application failures.

## 12. Service Naming Design Principles

- Choose short, clear, role-based names such as `database`, `cache`, and `orders-api`.
- Use Compose service names as the default when components are managed by Compose.
- Add network aliases only when compatibility names or logical names distinct from the service/container name are needed.
- Keep aliases scoped to the necessary networks; do not attach every alias to every network.
- Avoid depending on container IPs since IPs can change after recreation or reconnection.
- Do not use `extra_hosts` for dynamic addresses if internal DNS can be used.
- Do not treat aliases as load balancers or health checks.
- Design applications with retries, timeouts, and reconnect handling when DNS or endpoints change.
- Do not publish ports if only internal communication between containers on the same network is required.

## 13. Conclusion

On DNS-enabled user-defined networks, Docker lets containers locate each other using container names and network aliases. An alias is an additional name attached to an endpoint on a specific network; one container can have different aliases across multiple networks. Docker Compose also provides DNS service discovery by service name, letting clients continue using stable names when container instances are replaced.

For name resolution to work properly, containers must join the appropriate networks, aliases must be declared with the right scope, and applications must handle IP or endpoint changes. DNS locates service addresses; network membership controls connectivity boundaries; health checks, retries, and load balancing remain separate responsibilities in operational design.
