# DNS Failures, Wrong Network, and Using localhost When Connecting to Other Services

## Context and Objectives

An application running inside a container often needs to connect to a database, cache, message broker, or another service's API. Connection failures can appear in many forms: a service name failing to resolve, a refused connection, a timed-out connection, an application calling the wrong `localhost` address, or two containers sitting on different networks.

These failures usually stem from confusing different networking scopes:

- The network namespace of each container.
- A bridge network or operator-created network in Docker.
- Docker Compose's networking and DNS service discovery.
- Pod networking in Kubernetes.
- The host's loopback address vs. the container's internal loopback address.
- The port an application listens on inside the container vs. the port published to the host.

In Linux, each network namespace has its own network interfaces, routing table, sockets, and loopback. Thus, `localhost` inside a container points to that container's own network namespace. Two independent containers normally cannot reach each other via `localhost`. In Docker, containers must share a user-defined network to use DNS by container name or network alias. In Compose, services on the same project network resolve each other by service name. In Kubernetes, containers in the same Pod share a network namespace, whereas separate Pods communicate via Pod IP or Service DNS.

This lesson belongs to the **Common Container Troubleshooting** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners will be able to:

- Explain `localhost` and loopback inside a network namespace.
- Distinguish container addresses, host addresses, and service addresses.
- Understand Docker bridge networks, user-defined networks, and embedded DNS.
- Use service names and network aliases to connect containers.
- Identify errors caused by two containers not sharing a network.
- Distinguish container ports from host-published ports.
- Check DNS, routes, listeners, and firewalls in order.
- Understand Docker Compose service discovery and isolated networks.
- Distinguish connections between containers, between Pods, and from Pods to the host.
- Use Service DNS, namespaces, and `targetPort` in Kubernetes.
- Distinguish `NXDOMAIN`, `connection refused`, and timeouts.
- Build a diagnostic workflow from DNS down to TCP and the application.

## `localhost` Always Belongs to the Current Network Namespace

### What Is Loopback?

Loopback addresses are typically `127.0.0.1` for IPv4 and `::1` for IPv6. The name `localhost` is typically mapped to these addresses in the hosts file or OS name resolution mechanism.

Loopback allows a process to connect to a socket listening inside the same network namespace without traversing a physical network interface. Each network namespace has its own loopback interface.

When running a standard container, the runtime creates or joins an isolated network namespace. Therefore:

    Container A:
      localhost -> network namespace A

    Container B:
      localhost -> network namespace B

If an app in Container A calls `localhost:5432`, it looks for a process listening on port `5432` inside Container A itself. It does not automatically reach PostgreSQL in Container B.

This is a common reason why a `localhost` database host setting works when the app runs directly on a developer's machine yet fails once containerized separately.

### Loopback Scope Diagram

    Host network namespace
      127.0.0.1
          |
          +-- Docker bridge / veth
                    |
          +---------+---------+
          |                   |
    Container A          Container B
    netns A              netns B
    127.0.0.1            127.0.0.1
    app:8080             db:5432

Loopback in A and loopback in B are independent scopes. Connecting A to B requires a routable address on a shared network or a properly published/forwarded endpoint.

### When Can `localhost` Be Used?

There are specific situations where `localhost` is valid:

- An app connecting to a sidecar or proxy inside the same container.
- Two processes running inside the same container and sharing its network namespace.
- Two containers in the same Kubernetes Pod, since containers in a Pod share a network namespace.
- A container using host networking, where its network namespace is bound to the host's network namespace; `localhost` then points to host loopback. This reduces network isolation and must be chosen intentionally.

Never generalize Kubernetes Pod behavior to Docker Compose. Two Compose services are normally separate containers with distinct network namespaces, even when defined in the same Compose file.

### Checking Loopback Addresses

Inside a container:

    ip addr show lo
    ip route
    cat /etc/hosts

Inspect listening sockets:

    ss -lntp

If the image lacks `ip` or `ss`, use an appropriate diagnostic image or inspect from the host/runtime. Avoid installing tools into production images for one-off tests when an ephemeral debug container or toolbox container suffices.

## Docker Networks and DNS Scope

### Default Bridge vs. User-Defined Bridge

Docker Engine typically provides a default bridge network named `bridge`. Containers attached to the default bridge can communicate over IP addresses if firewalls and configuration permit. However, automatic container name resolution differs from user-defined bridges; name linking on the default bridge may require legacy links or extra configuration.

User-defined bridge networks provide embedded DNS so containers on the same network can look each other up by container name or network alias.

Create a dedicated network:

    docker network create app-net

Run the database:

    docker run -d \
      --name db \
      --network app-net \
      -e POSTGRES_PASSWORD=lab-password \
      postgres:16

Run another container on the same network:

    docker run --rm \
      --network app-net \
      postgres:16 \
      pg_isready -h db -p 5432

The name `db` is resolved by Docker DNS within `app-net`. Only containers joined to `app-net` can resolve this name via embedded DNS.

### Checking Network Membership

List networks:

    docker network ls

Inspect details:

    docker network inspect app-net

In the output, inspect `Containers` to see which containers are attached, assigned `IPAddress` values, and network options.

Inspect a specific container's networks:

    docker inspect --format '{{json .NetworkSettings.Networks}}' api

If the API and database are not on the same network, the database's DNS alias will not resolve from the API. If a container attaches to multiple networks, it sees different services per network.

### Connecting or Disconnecting a Container from a Network

Attach an existing container:

    docker network connect app-net api

Detach it:

    docker network disconnect app-net api

Changing membership changes name resolution and network paths. When diagnosing, inspect actual live networks rather than assuming from intended config files.

Avoid placing every container onto a single shared network unnecessarily. Segmenting networks along trust boundaries limits unrelated services from reaching internal endpoints.

### Network Aliases

A container can hold an alias within a network:

    docker run -d \
      --name postgres-primary \
      --network app-net \
      --network-alias=db \
      postgres:16

Other services on `app-net` can reach it as `db`. Aliases help when container names vary or services need a stable name.

If multiple containers register the same alias, DNS may return multiple addresses or distribute responses depending on runtime behavior. Avoid duplicate aliases unless intentionally designing multi-replica load balancing.

## Docker Compose Service Discovery

### Service Name Is the Hostname Inside Compose Networks

Compose normally creates a default network per project. Services attached to that network resolve each other by service name.

Example:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: db
          DB_PORT: "5432"
        depends_on:
          - db

      db:
        image: postgres:16
        environment:
          POSTGRES_PASSWORD: lab-password

Here, `api` connects to the database via hostname `db` and port `5432`. Do not use `localhost:5432`, because the database runs in a separate container.

Compose creates a project-scoped network, typically suffixed with `_default`. Exact naming depends on project name and network config. DNS service discovery operates across services on the same network.

### Service Name Differs from Container Name and Project Name

A service name is the key under `services` in Compose. A container name may be auto-generated from project/service/index or pinned via `container_name`. Project name groups Compose resources.

For service-to-service communication, prefer service names or network aliases rather than hardcoding container IPs. Container IPs change when services are recreated or scaled.

Example:

    services:
      api:
        image: my-api:1.0
        networks:
          - frontend
          - backend

      db:
        image: postgres:16
        networks:
          - backend

      proxy:
        image: nginx:alpine
        networks:
          - frontend

    networks:
      frontend:
      backend:

`api` reaches `db` over `backend`, while `proxy` is not joined to `backend` and cannot resolve or reach `db` directly. This segmentation enforces functional access boundaries.

### Multiple Compose Projects or External Networks

Each Compose project normally gets its own default network. Two separate projects do not automatically resolve each other's service names merely because they run on the same Docker host.

To communicate across projects, create an external network with a stable name:

    docker network create shared-services

In project A:

    networks:
      shared-services:
        external: true
        name: shared-services

    services:
      api:
        image: my-api:1.0
        networks:
          - shared-services

In project B, declare the same external network and attach the database service to it. Once both containers join the shared network, aliases/service names registered on that network resolve.

Never treat Compose's auto-generated internal network names as stable cross-project APIs without explicitly configuring an external network.

### `depends_on` Does Not Guarantee Database Readiness

Basic `depends_on` controls creation/startup order in Compose, yet does not guarantee the database is ready for connections.

Applications need bounded connection retries with backoff, or Compose can use `healthcheck` with `service_healthy` where appropriate:

    services:
      db:
        image: postgres:16
        healthcheck:
          test: ["CMD-SHELL", "pg_isready -U postgres"]
          interval: 5s
          timeout: 3s
          retries: 10

      api:
        image: my-api:1.0
        depends_on:
          db:
            condition: service_healthy

Health checks must reflect real readiness. Even if `db` is healthy when `api` starts, connections can drop later; applications still need reconnect handling.

## Distinguishing Container Ports from Host-Published Ports

### Container-to-Container Uses the Internal Service Port

Suppose the database listens on TCP port `5432` inside its container. An API on the same network connects to:

    db:5432

You do not need to publish the database port to the host for an API on the same network to reach it.

In Docker Compose:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: db
          DB_PORT: "5432"

      db:
        image: postgres:16
        ports:
          - "15432:5432"

Here:
- `5432` is the port inside the database container.
- `15432` is the port on the host.
- `api` on the same network calls `db:5432`.
- Tools running on the host call `localhost:15432` if bound to host loopback.

Never configure `api` to call `db:15432` unless traffic genuinely routes through the host port mapping.

### `ports` and `expose` Are Different

In Compose:

    ports:
      - "127.0.0.1:8080:80"

publishes container port `80` to port `8080` on host loopback. Binding to `127.0.0.1` restricts access via host loopback according to Docker's implementation.

`expose` records or documents ports a service offers to peer services; it creates no host port mapping. On the same network, containers can reach listening ports even without `expose`.

### Applications Must Bind the Right Interface

An application inside a container binding only to `127.0.0.1:8080` accepts connections exclusively from loopback inside that container. Connections from peer containers over container IP or service DNS will never reach that listener.

To accept traffic on the container's network interface, apps usually bind `0.0.0.0` for IPv4 or an appropriate IPv6 address:

    server.listen(8080, "0.0.0.0")

In some frameworks, the default bind address is `localhost`. Check listen config and actual sockets:

    ss -lntp

If output shows only `127.0.0.1:8080`, peer containers cannot connect. Listening on `0.0.0.0:8080` accepts connections across all IPv4 interfaces in the network namespace, subject to firewalls and policies.

## Connecting from Container to Host

### Host Loopback Is Not Container Loopback

From inside a container, `localhost` is the container itself. Calling a service running on the host via `localhost` is usually wrong.

On Docker Desktop, `host.docker.internal` is commonly provided so containers can reach the host. On Linux Docker Engine, availability depends on version/config; you can declare `host-gateway`:

    docker run --add-host=host.docker.internal:host-gateway ...

The container can then reach `host.docker.internal` on the port where the host service listens on an interface reachable from the container.

A host service bound strictly to `127.0.0.1` on the host may not accept connections arriving from the container gateway address. Verify listeners and firewalls, opening only necessary interfaces.

### Containers Using Host Networking

With host networking on Linux, the container shares the host's network namespace. `localhost` inside the container then equals host loopback, and the container has no separate bridge-style network namespace.

Host networking changes isolation, port binding, and port publishing semantics. Never enable host networking just to dodge DNS or `localhost` issues without evaluating security impacts and port conflicts.

## How Does DNS Inside Containers Work?

### Docker Embedded DNS

On user-defined networks, Docker typically provides an embedded DNS resolver inside the container, commonly visible as `127.0.0.11` in `/etc/resolv.conf`. This resolver handles container names and network aliases while forwarding external queries per Docker/host DNS configuration.

Check:

    cat /etc/resolv.conf
    cat /etc/hosts

`127.0.0.11` is Docker's special container-namespace resolver. Do not overwrite it arbitrarily with a public DNS server if the container needs internal service-name resolution.

### DNS Search Domains and Fully Qualified Names

On Docker networks, a service name or network alias normally suffices within the network. In Kubernetes, DNS configures search domains for namespaces and cluster domains, allowing short names like `db` inside the same namespace.

A full Kubernetes Service hostname usually takes the form:

    service-name.namespace.svc.cluster.local

Cluster domain names are configurable, so `cluster.local` is a common default rather than a hardcoded constant.

### `NXDOMAIN`, `SERVFAIL`, and Resolution Errors

Common DNS error modes:

- `NXDOMAIN`: the resolver responds that the name does not exist in the queried DNS zone.
- `SERVFAIL`: the resolver failed to complete the query, often due to upstream DNS or config errors.
- Timeout: the client received no reply within its wait window.
- Wrong IP returned: the name resolves, yet returns an unexpected endpoint or stale record.

Not all connection errors are DNS errors. If a hostname resolves to an IP yet TCP fails with refused or timeout, pivot to inspecting listeners, routes, firewalls, and ports.

### DNS Diagnostic Tools

If available in the image:

    getent hosts db
    nslookup db
    dig db

`getent` uses the OS name-resolution pipeline (libc/NSS), closely matching how applications resolve names. `nslookup` and `dig` reveal specific DNS responses.

Minimal images may omit these tools. Run a diagnostic container on the same network:

    docker run --rm -it \
      --network app-net \
      nicolaka/netshoot \
      sh

Inside the diagnostic container:

    getent hosts db
    dig db
    cat /etc/resolv.conf
    ip route

Select diagnostic images from trusted sources and only in authorized environments. Never bundle toolboxes into production app images.

## Kubernetes: Pod Network and Service DNS

### Containers in the Same Pod Share a Network Namespace

Kubernetes assigns one network namespace per Pod. Containers in the same Pod share the Pod IP and port space, allowing them to communicate over `localhost`.

Example:

    Pod api
      shared network namespace
        127.0.0.1
          |
          +-- app container :8080
          |
          +-- sidecar proxy :15000

The app can call the sidecar at `localhost:15000` when both are in the same Pod and the sidecar listens on that port.

Containers in two different Pods cannot connect over `localhost`; they must use Pod IPs or Service DNS.

### Services Provide Stable Names

Pod IPs change when Pods are recreated. A Kubernetes Service provides a stable address and DNS name across backend endpoints.

Example Service:

    apiVersion: v1
    kind: Service
    metadata:
      name: database
      namespace: production
    spec:
      selector:
        app: database
      ports:
        - name: postgres
          port: 5432
          targetPort: 5432

Pods in namespace `production` connect using:

    database:5432

Pods in another namespace use:

    database.production:5432

The full name is typically:

    database.production.svc.cluster.local

Service DNS resolves to the Service's `ClusterIP` (for standard ClusterIP services). The cluster data plane forwards traffic to a healthy backend endpoint.

### Checking `EndpointSlice`

If DNS resolves the Service yet connections fail, confirm the Service has endpoints:

    kubectl get svc database -n production
    kubectl get endpointslice -n production \
      -l kubernetes.io/service-name=database

An empty `EndpointSlice` can mean the selector mismatches Pod labels, Pods are not `Ready`, or the controller has not updated endpoints yet.

Check:

    kubectl get pods -n production --show-labels
    kubectl describe svc database -n production

Do not blame DNS if the Service has no backend endpoints. The name can resolve properly to a `ClusterIP` while zero Pods receive traffic.

### `port` vs. `targetPort` in Kubernetes

In a Service:
- `port` is the port clients use to reach the Service.
- `targetPort` is the port on the backend Pod/container.
- `nodePort`, if configured, exposes the Service on nodes as a `NodePort`.

Example:

    ports:
      - port: 80
        targetPort: 8080

Clients call the Service on port `80`; backend Pods must listen on port `8080`. If `targetPort` is wrong, DNS still resolves while connections fail with refused or timeout.

### `NetworkPolicy`

If DNS succeeds yet connections time out, a `NetworkPolicy` may be blocking ingress or egress. Inspect policies in the namespace:

    kubectl get networkpolicy -A
    kubectl describe networkpolicy POLICY_NAME -n production

`NetworkPolicy` enforcement depends on the CNI plugin. Some clusters do not enforce `NetworkPolicy` if the CNI lacks support or has it disabled.

Policies can block:
- Egress from the client Pod to target Pods/Services.
- Ingress into backend Pods.
- DNS resolver traffic if UDP/TCP port `53` egress is omitted.

With default-deny egress policies, explicitly allow DNS and target traffic as needed. Never open all egress temporarily when narrower rules work.

## Classifying Errors by Symptom

| Symptom | Check First | Command or Evidence |
|---|---|---|
| Could not resolve host / `NXDOMAIN` | DNS name, network membership, search domain | `getent`, `nslookup`, `dig`, `resolv.conf` |
| Connection refused | No listener, wrong bind interface, wrong port | `ss -lntp`, `curl`/`nc`, `inspect` |
| Connection timed out | Route, firewall, `NetworkPolicy`, dead endpoint | `ip route`, `network inspect`, `NetworkPolicy` |
| IP connects, hostname fails | DNS resolver, alias, namespace/search path | `getent hosts`, `dig` |
| Host reaches service, container fails | Container route, DNS, membership, host interface bind | `ip route`, host gateway, firewall |
| Container calls `localhost` fine, peer fails | App binds loopback only | `ss -lntp`, listen address config |
| Compose services cannot reach each other | Different networks, wrong name/port | `docker compose config`, `network inspect` |
| Kubernetes Service DNS has IP, no traffic | `EndpointSlice`, selector, `targetPort`, policy | `kubectl get svc`/`endpointslice` |
| Only one node or Pod fails | Node-specific DNS, CNI, route, local firewall | Pod/node events, agent metrics |

### `Connection refused` Differs from `Timeout`

`Connection refused` usually means TCP packets reached the destination yet no listener accepted on that address/port (or an active reject occurred). Causes are usually wrong port, unstarted app, or `127.0.0.1` binding.

`Timeout` happens when packets are dropped, routes are wrong, firewalls/`NetworkPolicy` block traffic, endpoints hang, or the network path breaks.

`NXDOMAIN` is a name-resolution failure. If connecting directly by IP still times out, DNS is not the sole cause.

## Diagnostic Workflow from DNS to Application

Do not change DNS servers or open all ports immediately upon seeing an error. Step through layers in order to isolate the failing component.

### Step 1: Identify Client and Server Locations

Record:
- Whether the client runs on the host, a container, a Pod, or the same Pod as the server.
- Whether the server is a host process, container, Pod, or Service.
- Which network and namespace each side belongs to.
- Expected hostname, port, and protocol.
- Which environment fails and when it started.

This prevents confusing `localhost` or using addresses scoped to another namespace.

### Step 2: Verify the Server Is Listening

Inside the server container/Pod:

    ss -lntp

Confirm the exact port and interface. If the app binds only `127.0.0.1`, clients in other network namespaces cannot connect via container/Pod IP.

If the image lacks `ss`, use an equivalent diagnostic tool or inspect process/app config.

### Step 3: Check Network Membership and Addresses

Docker:

    docker network ls
    docker network inspect app-net
    docker inspect --format '{{json .NetworkSettings.Networks}}' api

Kubernetes:

    kubectl get pod -o wide -n production
    kubectl get svc -n production

Confirm client and server share a routable path. In Docker, verify both containers share a user-defined network. In Kubernetes, check Pods/Services and CNI policies.

### Step 4: Test DNS from the Client Side

Inside the client container or Pod itself:

    cat /etc/resolv.conf
    getent hosts db
    nslookup db

If resolution fails:
- Verify the exact service name or alias.
- Verify client and server share a Docker network.
- In Kubernetes, verify namespace and Service name.
- Check DNS egress, CoreDNS/`kube-dns`, and resolver config.
- Check search domains and FQDNs.

Never extrapolate host DNS results to a container; each network namespace can have its own `resolv.conf` and DNS path.

### Step 5: Test Connectivity by IP and Port

Once you have a valid IP:

    nc -vz 10.0.0.12 5432

Or:

    curl -v http://10.0.0.12:8080/health

If IP works while hostname fails, focus on DNS. If both IP and hostname fail, check listeners, ports, routes, firewalls, and policies.

Never rely solely on `ping`. ICMP may be blocked while TCP works; conversely, a passing `ping` does not prove the app listens on the target port.

### Step 6: Check Port Mappings and Host Access

If the client runs on the host, inspect published ports:

    docker port api
    docker inspect --format '{{json .HostConfig.PortBindings}}' api

If the client is a peer container on the same network, use service name and container port. Avoid routing through host port mappings needlessly.

If a container calls a host service, verify `host.docker.internal` or the gateway address and host listener. Never assume container `localhost` is host `localhost`.

### Step 7: Check Policies and Routes

Docker:
- Network driver and subnet.
- Network membership.
- Host firewall.
- DNS options and daemon configuration.

Kubernetes:
- Service selector and `EndpointSlice`.
- `NetworkPolicy` ingress/egress.
- CNI health and routes.
- CoreDNS logs/metrics and `kube-dns` Service.
- Node-specific firewall or routing.

### Step 8: Check Readiness and Retries

DNS can resolve before a backend is ready. Containers may start before the database; Pods may exist before endpoints turn `Ready`. Applications need timeouts and bounded backoff retries rather than tight retry loops.

In Compose, health checks help coordinate startup dependencies. In Kubernetes, `readinessProbe` governs endpoint eligibility, while apps must still handle transient connection drops throughout their lifetime.

### Step 9: Document Evidence

Save:
- Timestamp and timezone.
- Container ID or Pod UID.
- Network name, namespace, and IP.
- DNS query and response.
- Listener address/port.
- TCP test results.
- Relevant `NetworkPolicy`/firewall rules.
- Application and runtime logs.

Never write just `"DNS failed"`. State which name failed to resolve, from which namespace, which resolver answered, and how IP/port tests behaved.

## Practical Scenarios

### Scenario A: API Uses `localhost` to Call Database Container

Compose:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: localhost
          DB_PORT: "5432"

      db:
        image: postgres:16

The API reports `connection refused` on `localhost:5432`.

Cause: `localhost` inside `api` is the `api` container itself, not `db`.

Fix:

    services:
      api:
        image: my-api:1.0
        environment:
          DB_HOST: db
          DB_PORT: "5432"

      db:
        image: postgres:16

Both services share the default Compose network, so `api` resolves `db` and connects on port `5432`.

### Scenario B: Two Containers on Different Networks

`api` sits on `app-net`; `database` sits on `db-net`. `getent hosts db` from `api` returns nothing.

Check:

    docker network inspect app-net
    docker network inspect db-net

If the architecture intends for them to communicate, deliberately attach them to a shared network:

    docker network connect app-net db

Retest DNS and TCP. If the two networks were intentionally separated for isolation, review access requirements and policies before bridging them.

### Scenario C: Application Binds Only `127.0.0.1`

Container `web` exposes port `8080`, yet peer clients cannot connect. `inspect` confirms shared network and valid DNS IP. Inside `web`:

    ss -lntp

Output shows only:

    LISTEN 0 128 127.0.0.1:8080

The app only listens on loopback. Reconfigure it to bind `0.0.0.0:8080`, recreate the container, and retest. Port publishing does not fix an internal loopback bind.

### Scenario D: Wrong Namespace in Kubernetes

A Pod in namespace `payments` calls `db`, whereas the Service lives in namespace `data`.

`db` searches only the current namespace and fails. Use:

    db.data
    db.data.svc.cluster.local

Check the Service and `EndpointSlice` in `data`. If the FQDN resolves yet connections time out, check endpoints, `targetPort`, and `NetworkPolicy`.

### Scenario E: DNS Works Yet Port Is Wrong

Compose service `db` listens on `5432`. The API calls `db:15432`, mistaking the published host port `15432:5432` for the container port.

DNS returns the right IP, yet TCP to `15432` is refused. Update the client to `db:5432`. Host port `15432` is only for clients connecting through the host mapping.

## Useful Diagnostic Tools

| Tool | Purpose | Notes |
|---|---|---|
| `getent hosts` | Resolve names via libc/NSS | Matches application resolver path closely |
| `nslookup` | Query DNS records and answers | May not reflect all NSS rules |
| `dig` | Inspect DNS records, server, and response code | Specify resolver when comparing |
| `ip addr` | View interfaces and IPs | May be missing in minimal images |
| `ip route` | View routing table | Does not prove firewalls permit traffic |
| `ss -lntp` | View TCP listeners | May require privileges for process details |
| `nc -vz` | Test TCP connectivity | Does not validate application-layer protocol |
| `curl -v` | Test HTTP/TLS and responses | Requires valid URL, `Host` header, certificates |
| `docker network inspect` | Inspect network membership and IPs | Scoped to specified network |
| `kubectl get svc/endpointslice` | Check Services and backend endpoints | Valid DNS does not guarantee Ready endpoints |
| `kubectl describe pod/node` | Check events and conditions | Event retention is limited |

### Dedicated Debug Containers

When minimal app images lack shells or network utilities, run a diagnostic container on the same Docker network:

    docker run --rm -it \
      --network app-net \
      nicolaka/netshoot \
      sh

In Kubernetes, use an ephemeral debug container if permitted by the cluster:

    kubectl debug -it POD_NAME \
      --image=nicolaka/netshoot \
      --target=CONTAINER_NAME

Exact syntax and permissions depend on Kubernetes version, runtime, and cluster policies. A debug container inside a Pod shares the Pod's network namespace, letting it test Pod `localhost` and interfaces. A standalone debug Pod does not automatically share the target Pod's network namespace.

Only use trusted debug images permitted by registry and security policies.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `localhost` in a container is the host | `localhost` belongs to the current network namespace |
| Two containers in one Compose file call each other via `localhost` | They usually have separate network namespaces; use service names on a shared network |
| Publishing ports is required for container-to-container traffic | Peer services on the same network use container ports directly |
| `expose` opens ports on the host | `expose` creates no host port mapping |
| DNS resolution proves the service is healthy | Still verify endpoints, listeners, ports, routes, and policies |
| Ping failing means TCP will not work | ICMP may be blocked while TCP works |
| Default Docker bridge resolves names like user-defined bridges | User-defined bridges provide embedded DNS discovery; default bridge behaves differently |
| Compose service names work across all projects | Each project typically has its own network; configure a shared external network |
| `depends_on` guarantees database readiness | Startup order is not readiness without health conditions |
| Kubernetes containers in two Pods can use `localhost` | Only containers in the same Pod share a network namespace |
| Kubernetes Service DNS points straight to a fixed Pod | Services provide a stable endpoint and route across matching backends |
| `Connection refused` is a DNS error | Usually IP connected yet no listener accepted or connection was rejected |
| Timeout is always a firewall | Can be routes, endpoints, policies, hung backends, or packet drops |
| If host DNS works, container DNS works | Containers have separate resolver configs and network paths |

## Key Takeaways

`localhost` always points to the loopback interface of the current network namespace. Two independent Docker containers cannot use `localhost` to call each other; they must share a user-defined network and use service names or network aliases. Compose creates project networks where services resolve each other by service name. Separate projects need an explicitly configured external network to communicate.

Container-to-container traffic uses internal container ports, not host-published ports. Applications must bind an interface reachable over the network—typically `0.0.0.0` rather than `127.0.0.1` alone. To call the host from a container, use the host gateway or `host.docker.internal` per platform rather than container `localhost`.

In Kubernetes, containers in the same Pod share a network namespace and can reach each other over `localhost`. Separate Pods communicate via Pod IP or Service DNS; verify namespaces, Services, `EndpointSlice`, `targetPort`, and `NetworkPolicy`. Troubleshoot in order: identify client/server and namespaces, check listeners, network membership, DNS, TCP ports, routes, and policies, then check readiness and retries. Distinguish `NXDOMAIN`, `refused`, and timeouts to fix the exact failing layer.
