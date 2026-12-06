# Creating Custom Networks and Connecting or Disconnecting Containers

## Context and Objectives

Containers frequently need to exchange data with other containers: a web server calls an API, an API accesses a database, a worker pulls jobs from a message broker, or a testing tool calls an internal service. If all containers use the default network without a clear structure, segmenting communication scopes, naming services, and controlling access become difficult to manage.

Docker and Podman allow creating **user-defined networks**, then attaching containers to a network at creation time or connecting/disconnecting an existing container. With a Docker user-defined bridge network, containers on the same network can resolve container names or network aliases via the engine's embedded DNS and communicate over internal container service ports.

A custom network establishes a communication boundary at the network layer. A container only participates in the networks attached to it; two containers on separate networks generally cannot communicate directly via the internal addresses of the other network unless a connection path is configured. A single container can join multiple networks—for example, an API attached to both a frontend network and a backend network to bridge the web tier and the database.

This lesson belongs to the **Container Networking, DNS, and Service Publishing** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners will be able to:

- Explain the roles of user-defined networks and network namespaces.
- Create, inspect, and remove custom networks using Docker or Podman.
- Distinguish the default bridge from a user-defined bridge network.
- Attach a new container to a network at creation time.
- Connect or disconnect a running container without recreating the container.
- Use container names and network aliases for DNS resolution within a network.
- Understand subnets, gateways, IPAM, dynamic addresses, and static addresses.
- Separate frontend and backend networks to restrict communication scope.
- Distinguish container-to-container communication from publishing ports to the host.
- Diagnose DNS, routing, bind address, and network membership errors.

## Custom Networks and Network Namespaces

### A Network Namespace Is a Container's Network Boundary

On Linux, a network namespace provides an isolated network view for processes. A network namespace can have:

- Its own network interfaces, such as loopback and the Ethernet interface eth0.
- Its own IPv4/IPv6 addresses and routing table.
- Its own neighbor/ARP table and network settings.
- Its own socket and port namespace.
- Its own firewall rules and certain network parameters.

A container is typically launched inside a network namespace prepared by the runtime. The container's interfaces are connected to a network driver, such as a bridge on the host. The container engine manages endpoints and address configuration so containers on the same network can exchange data.

Simplified model:

    Host
    |
    +-- Bridge network: app-net
    |      |
    |      +-- veth <--> eth0 [Container API]
    |      |
    |      +-- veth <--> eth0 [Container Worker]
    |
    +-- Bridge network: data-net
           |
           +-- veth <--> eth0 [Container Database]

Each container has its own network namespace, while the namespaces are linked through bridge networks managed by the engine. Participating in the same bridge allows endpoints to communicate according to that network's policies and configuration.

### What Is a User-Defined Network?

A user-defined network is a network created and named by the operator rather than relying solely on the default network pre-created by the engine. With Docker, the bridge driver is a common choice for containers running on the same Docker host:

    docker network create app-net

This network is named app-net. When creating a container with the network option app-net, the engine attaches the container's endpoint to that network.

User-defined networks help to:

- Group containers belonging to the same application or environment.
- Resolve container names and aliases via embedded DNS on the user-defined network.
- Isolate groups of containers from unnecessary networks.
- Manage subnets, gateways, IP ranges, and selected network options.
- Connect or disconnect containers across their lifecycle without recreating them.

A bridge network created by Docker on a host normally has scope limited to that daemon/host. To connect workloads across multiple Docker hosts, a different mechanism such as an overlay network in Swarm or an orchestration platform's networking is needed. Creating bridge networks with the same name on two hosts does not automatically join them into one shared network.

## Default Bridge vs. User-Defined Bridge

Docker typically includes a default bridge network named bridge. Containers created without specifying a network are usually attached to this default network, depending on daemon configuration and runtime flags.

User-defined bridges offer several important advantages:

| Capability | Default bridge | User-defined bridge |
|---|---|---|
| Pre-created | Yes | User-created |
| DNS by container name | Limited legacy mechanism; usually requires extra configuration | Built-in DNS for names and aliases on the network |
| Application grouping | Less flexible | Multiple networks can be created by function |
| Subnet/gateway config | Relies on default daemon settings | Can be declared individually at creation time |
| Attaching running containers | Can manipulate network if applicable | Explicit connect/disconnect support |
| Service group isolation | Hard to manage per application | Easy to separate frontend, backend, and data |

For multi-container applications, create user-defined networks for name-based service discovery and clear communication boundaries.

Do not confuse the default bridge with the host network. Bridge creates a separate virtual network and connects containers via a bridge on the host. Host network places the container in the host's network namespace on Linux, changing isolation levels and port handling.

## Creating Custom Networks with Docker

### Create a Basic Bridge Network

Syntax:

    docker network create [OPTIONS] NETWORK

Create a network:

    docker network create app-net

If no driver is specified, Docker typically uses bridge for local networks on Linux. Check the list:

    docker network ls

Inspect details:

    docker network inspect app-net

The inspect output shows the driver, scope, subnet, gateway, IPAM options, and the list of container endpoints currently attached to the network.

### Specify Subnet and Gateway

You can specify an address range:

    docker network create \
      --driver bridge \
      --subnet 172.28.0.0/16 \
      --gateway 172.28.0.1 \
      app-net

Docker IPAM allocates addresses for container endpoints from this subnet. The gateway is typically the bridge address the container uses to send traffic outside the subnet, per the driver configuration.

When choosing a subnet, avoid overlapping with:

- The host's LAN.
- Active VPNs.
- Other Docker or Podman networks.
- Cloud/VPC address ranges.
- Kubernetes networks or other lab environments.

If subnets overlap, routes can become ambiguous or traffic may take the wrong path. Do not copy an example IP range into a real environment without checking existing routes first.

### Restrict the Allocated IP Range

You can create a large subnet while restricting the IP pool assigned to containers:

    docker network create \
      --driver bridge \
      --subnet 172.28.0.0/16 \
      --ip-range 172.28.5.0/24 \
      --gateway 172.28.0.1 \
      app-net

The IP range is the IPAM pool used for endpoint allocation as configured. Any static IP specified for a container must lie within a valid subnet and not conflict with another endpoint.

### Internal Networks

You can create an internal network:

    docker network create --internal backend-net

The internal option restricts external connectivity outside the network according to driver behavior, making it suitable for backend networks that only require internal communication. It does not replace firewalls, application-layer authentication, or system-wide security policies.

If a container needs both to join an internal network to access a database and to join another network to receive traffic from the frontend, that container can be attached to both networks. Routing and communication permissions must be designed intentionally.

## Connecting Containers to a Network at Creation Time

### Select a Network During docker run

Create an API on a custom network:

    docker run -d \
      --name api \
      --network app-net \
      nginx:alpine

Container api is attached to app-net upon creation. If the image runs a web server on port 80, other containers on the same network can reach http://api:80 provided the server listens on the appropriate address.

There is no need to publish a host port solely for other containers on the same network to communicate with the API.

### Set a Network Alias

You can add an alias to an endpoint:

    docker run -d \
      --name api-v2 \
      --network app-net \
      --network-alias api \
      nginx:alpine

Within app-net, the alias api can be used to resolve to the container's endpoint. Aliases are scoped to a network; a single container can have different aliases on different networks.

Container names and aliases provide convenient service discovery, not fixed IP addresses. If a container is replaced or its endpoint changes, DNS updates according to the engine's network state. Client applications should handle reconnects and DNS refreshes appropriately rather than assuming IPs never change.

### Connect a Client Container

Run a client container on the same network:

    docker run --rm \
      --network app-net \
      alpine:3.20 \
      wget -qO- http://api

The wget command calls the service by the name api. Alpine includes BusyBox wget in the base image; if another image or version lacks this utility, use a client image with curl/wget available.

If the client container resolves the name and receives a response, that confirms container-to-container communication on the network is working at the time of the test.

## Connecting a Running Container with docker network connect

You do not always need to delete and recreate a container to attach it to another network. Docker allows connecting an existing container's endpoint:

    docker network connect NETWORK CONTAINER

Example:

    docker run -d --name worker alpine:3.20 sleep 3600

Container worker is created on Docker's default network. Then attach worker to app-net:

    docker network connect app-net worker

Container worker now participates in app-net while retaining its connection to the previous network unless that network was disconnected.

Inspect:

    docker network inspect app-net
    docker inspect worker

In the container's inspect output, the NetworkSettings.Networks section shows which networks the container participates in, endpoint addresses, and alias details.

### Connect with an Alias

You can specify an alias when connecting:

    docker network connect \
      --alias background-worker \
      app-net \
      worker

Other containers on app-net can resolve the alias background-worker via the network's DNS. The alias applies only to the attached network; it does not automatically appear on every network worker participates in.

### Assign a Static IP When Connecting

If the network has a suitable subnet, you can request a specific IP:

    docker network connect \
      --ip 172.28.5.10 \
      app-net \
      worker

Use only an IP within the valid subnet and allocation range that is not already used by another endpoint. Static IPs can help with legacy systems requiring stable addresses, though DNS names/aliases are usually preferred to avoid address coupling.

### One Container Participating in Multiple Networks

Example architecture:

    frontend-net
       |
       +-- web
       |
       +-- api
              |
              +-- backend-net
                       |
                       +-- database

API participates in both frontend-net and backend-net. Web participates only in frontend-net; database participates only in backend-net. This segmentation reduces direct connectivity scope: web does not need to join the database network if only the API accesses data.

A container with multiple interfaces needs appropriate route and bind address configuration. Do not assume all traffic will flow through the interface the application expects; check routes inside the network namespace when attached to multiple networks.

## Disconnecting a Container from a Network

### Using docker network disconnect

Syntax:

    docker network disconnect NETWORK CONTAINER

Example disconnecting worker from app-net:

    docker network disconnect app-net worker

The container remains present and internal processes keep running if it still has another network or does not depend on the disconnected network. The network endpoint, IP, and name resolution on app-net are removed.

Disconnecting from a network is not the same as stopping a container. It does not require the main process to exit and does not delete the filesystem or container.

The -f option can be used to force disconnection in certain cases:

    docker network disconnect -f app-net worker

Only use force when you understand the endpoint state and why a normal disconnect cannot proceed.

### What Happens to Open Connections?

When an endpoint is disconnected from a network, network connections over that endpoint are interrupted. Applications may receive socket errors, timeouts, or connection reset events depending on state and driver. New connections to that endpoint over the disconnected network can no longer be established.

If the container still participates in another network, it can continue communicating over the remaining networks. Applications need to handle connection errors and restore sessions if required by the workload.

### Removing a Network After Disconnecting Endpoints

A network can only be deleted when no container endpoints remain attached to it. Typical sequence:

    docker network disconnect app-net api
    docker network disconnect app-net worker
    docker network rm app-net

If endpoints still exist, docker network rm may report that the network is in use. You do not need to delete containers solely to remove a network; disconnect each endpoint first.

docker network prune deletes unused networks according to engine conditions. This is a broad cleanup operation, so use it only after verifying which networks will be removed.

## DNS and Service Discovery in User-Defined Networks

Docker provides built-in DNS for user-defined networks. Containers can use container names or aliases to connect instead of storing dynamic IPs.

Example:

    docker network create app-net

    docker run -d \
      --name database \
      --network app-net \
      --network-alias db \
      postgres:16

    docker run --rm \
      --network app-net \
      alpine:3.20 \
      sh -c 'getent hosts database; getent hosts db'

Resolution results depend on DNS and the tools installed in the image. Some minimal images do not include getent; you can check with nslookup if suitable DNS tools are installed or test the application connection directly.

DNS names in a network are not an authentication mechanism. Any container permitted to join the network may be able to connect to ports a service listens on. Authentication, TLS, firewalls, and application-layer access policies are still required when data needs protection.

### Aliases Are Scoped to the Network

A service can have the alias api on frontend-net and the alias internal-api on backend-net. Clients resolve aliases only within the networks they share.

If multiple endpoints share the same alias on the same network, resolution may return multiple addresses or vary with endpoint state. Do not reuse duplicate aliases if the application expects a single unique address.

### Client-Side DNS Caching

Client runtimes may cache DNS results according to TTL or implementation details. When a container is recreated or an endpoint changes IP, a client holding stale cached results may keep connecting to the old address. Applications should implement appropriate DNS refresh policies, retries with backoff, and connection pool recycling when needed.

## Distinguishing network connect from Port Publishing

Connecting containers to the same network does not automatically publish ports to the host. The two operations address two different traffic flows.

| Need | How to accomplish |
|---|---|
| Container A calls container B on the same user-defined network | Attach both to the network and call by name/alias and container port |
| Host calls a service in a container | Publish the port using -p HOST_PORT:CONTAINER_PORT or equivalent |
| Container only needs to access an internal backend | Attach container to backend network, typically without publishing host ports |
| Allow host access only via loopback | Publish host port on 127.0.0.1 |
| Allow services on multiple networks to communicate intentionally | Attach endpoints to multiple networks and configure routes/services appropriately |

For example, an API and database on backend-net can communicate via database:5432. If only the API needs database access, there is no need to publish 5432 to the host. Publishing the database port widens the exposure surface and should be weighed against operational requirements.

Applications must listen on the right address inside the container. If the database binds only to 127.0.0.1 inside its own network namespace, an API in another container cannot connect to that loopback socket even when both containers share a network.

## Segmenting Networks to Limit Communication

Multiple networks can be used to separate functional groups:

    Internet / Host
         |
       -p 8080
         |
       frontend-net
         |
         +-- web
         |
         +-- api
                |
             backend-net
                |
                +-- database
                +-- cache

In the diagram, web and api share frontend-net. API and database/cache share backend-net. The database does not need to join frontend-net unless specifically required.

Example creating two networks:

    docker network create frontend-net
    docker network create --internal backend-net

Create the database on backend:

    docker run -d \
      --name database \
      --network backend-net \
      postgres:16

Create the API on backend first:

    docker run -d \
      --name api \
      --network backend-net \
      my-api:1.0

Then connect the API to frontend:

    docker network connect frontend-net api

Web joins only frontend:

    docker run -d \
      --name web \
      --network frontend-net \
      -p 8080:80 \
      nginx:alpine

This model shows the API having two network endpoints while the database has only a backend endpoint. Real configurations need additional environment variables, secrets, health checks, persistent volumes, and appropriate access policies per service.

### Internal Networks

backend-net is created with the internal option, restricting external connectivity per the driver's mechanism. This is useful for databases or services that only need to communicate with containers on the same network. However, verify the exact engine and host behavior; an internal network is not a substitute for firewalls or database authentication.

## Managing Networks with Podman

Podman provides similar commands:

    podman network create app-net
    podman network ls
    podman network inspect app-net

Create a container on a network:

    podman run -d \
      --name api \
      --network app-net \
      docker.io/library/nginx:alpine

Connect a running container:

    podman network connect app-net worker

Disconnect:

    podman network disconnect app-net worker

Remove a network when no endpoints remain:

    podman network rm app-net

Podman supports multiple backends as well as rootless and rootful modes. Bridge, DNS, port forwarding, and attachment behavior can differ by version, operating system, and network backend such as Netavark. Use podman network inspect and documentation for your installed version to confirm actual drivers, subnets, DNS, and endpoints.

In rootless environments, users can have separate network stacks and storage. Networks created by a rootless user are not necessarily identical to networks managed by rootful Podman.

## Docker Compose and Network Declarations

With Docker Compose, networks can be declared at the project level:

    services:
      web:
        image: nginx:alpine
        ports:
          - "8080:80"
        networks:
          - frontend

      api:
        image: my-api:1.0
        networks:
          - frontend
          - backend

      database:
        image: postgres:16
        networks:
          - backend

    networks:
      frontend:
        driver: bridge
      backend:
        driver: bridge
        internal: true

Compose creates project-scoped networks and attaches services to their listed networks. Services can resolve each other by service name on shared networks. In the example, api is present on both frontend and backend; database is only on backend.

Static IPs are unnecessary in Compose for normal services. Service-name DNS allows Compose to replace container endpoints while clients keep using stable names.

When running:

    docker compose up -d
    docker compose ps
    docker compose down

Compose creates, inspects, and cleans up project resources per configuration. docker compose down can remove networks created by Compose if they are not marked external and are no longer used under Compose rules. Review the configuration before cleaning up in shared environments.

## Driver Choices and Network Scope

### Bridge

Bridge suits containers on the same Docker host. It connects container endpoints via a virtual bridge on the host and can provide NAT/port publishing for outbound traffic or inbound traffic from the host as configured.

A user-defined bridge is usually a good default for multi-container applications running on one host.

### Overlay

Overlay networks connect containers across multiple Docker hosts in supported environments such as Swarm. They require an appropriate control plane and data path configuration. Creating local bridge networks with the same name on each host does not provide equivalent multi-host connectivity.

### Host

Host networking gives the container the host's network namespace on Linux. This bypasses part of container network isolation and generally does not use -p in the bridge manner. Choose it only when a workload has a clear need for host networking.

### None

Network mode none does not attach the container to regular networks; loopback can still exist, but there is no default bridge endpoint. Suitable for workloads needing no network or needing connectivity controlled differently.

Driver selection should be based on topology, host scope, security requirements, platform capabilities, and operations. Do not choose overlay or host simply because the driver name sounds appropriate; identify actual communication needs.

## Diagnosing Connectivity and DNS Errors

### Check That the Network Exists

    docker network ls
    docker network inspect app-net

Confirm the network has the expected name, driver, subnet, and endpoints. If the network does not exist, the container may have been created on a different network or the connect command failed.

### Check Whether Containers Participate in the Network

    docker inspect api
    docker inspect worker

Find the NetworkSettings.Networks section and verify both containers have endpoints on the same network. A container can participate in multiple networks; check the right network name.

### Check DNS

From a client container on the same network:

    docker exec worker getent hosts api

If the image lacks getent, use available DNS tools or run a debug container on the same network. Verify aliases, container names, and network membership. Embedded DNS of user-defined bridges does not behave identically on the legacy default bridge.

### Check Ports and Bind Addresses

Successful DNS resolution alone does not prove an application is listening. Inspect sockets inside the server container:

    docker exec api ss -lntp

Verify the port, protocol, and bind address. If the service binds only to 127.0.0.1, another container cannot connect to that service's endpoint IP.

### Check Routes and Subnets

    docker exec worker ip addr
    docker exec worker ip route

If the image lacks iproute2, use a suitable debug container or inspect endpoints from the host. Ensure subnets do not overlap other routes and that the gateway is correct.

### Check Logs and Application State

    docker ps
    docker logs api
    docker inspect api

A container may be running while the application is not yet ready, crash-looping, or listening on a different port. Check logs and health status if a health check is configured.

### Common Errors Table

| Symptom | Possible cause | How to check |
|---|---|---|
| Container cannot resolve service name | Not on same user-defined network, wrong alias, or DNS/backend issue | docker network inspect, check DNS |
| Name resolves but connection refused | Service not listening, wrong port, or bound to loopback | ss -lntp, application logs |
| Container A reaches B, but host cannot | Port not published or incompatible host binding/firewall | docker port, docker inspect, firewall |
| Connect reports network does not exist | Wrong network name or network not yet created | docker network ls |
| Disconnect reports endpoint not in network | Wrong container or network | docker inspect, docker network inspect |
| Cannot delete network | Container endpoints are still attached | List endpoints, disconnect or remove containers |
| Container IP changes after recreate | IPAM assigns dynamic addresses | Use DNS names/aliases instead of fixed IPs |
| Two hosts cannot communicate over identically named bridges | Bridge networks are scoped to a single host/daemon | Use overlay or an appropriate multi-host solution |

## Comprehensive Hands-On Lab

The goal is to create a custom network, run an API and a client, connect a running container to the network, then disconnect it and observe the changes.

### Step 1: Create a Custom Network

    docker network create \
      --driver bridge \
      --subnet 172.29.0.0/16 \
      --gateway 172.29.0.1 \
      app-lab

Inspect:

    docker network inspect app-lab

If range 172.29.0.0/16 conflicts with an existing network on the machine, pick a different private subnet before running the lab.

### Step 2: Run the API on the Custom Network

    docker run -d \
      --name api-lab \
      --network app-lab \
      --network-alias api \
      nginx:alpine

The API is attached to app-lab and given the alias api. Nginx listens on port 80 inside the container.

### Step 3: Test from a Client on the Same Network

    docker run --rm \
      --network app-lab \
      alpine:3.20 \
      wget -qO- http://api

The client resolves api using the user-defined network's DNS and sends a request to Nginx's port 80. Publishing a host port is not needed for this test.

### Step 4: Create a Worker on the Default Network

    docker run -d \
      --name worker-lab \
      alpine:3.20 \
      sleep 3600

The worker is created without specifying app-lab, so it initially uses Docker's default network according to configuration.

Inspect networks:

    docker inspect worker-lab

### Step 5: Connect the Worker to app-lab

    docker network connect \
      --alias worker \
      app-lab \
      worker-lab

Inspect endpoints:

    docker network inspect app-lab
    docker inspect worker-lab

Try reaching the API from the worker:

    docker exec worker-lab wget -qO- http://api

The worker can now resolve api and connect to Nginx over app-lab.

### Step 6: Disconnect the Worker from app-lab

    docker network disconnect app-lab worker-lab

Check again:

    docker inspect worker-lab
    docker network inspect app-lab

The worker continues running, but its endpoint on app-lab has been removed. It no longer has access to app-lab's DNS and connectivity path. If the worker still participates in another network, it retains connectivity over that network.

### Step 7: Clean Up

    docker rm -f worker-lab
    docker rm -f api-lab
    docker network rm app-lab

Remove containers first to release endpoints, then remove the network. If a network is still in use, the engine refuses to delete it.

## Container Network Design Principles

- Create dedicated user-defined networks for each application or group of services sharing communication needs.
- Attach containers only to the networks they require.
- Use service names or network aliases instead of dynamic IPs.
- Use static IPs only when explicitly required and with managed IPAM.
- Do not publish ports solely for containers on the same network to communicate with each other.
- Restrict host bindings and firewalls to the required access scope.
- Separate frontend, backend, and data networks when reducing communication scope is needed.
- Do not treat DNS names as an authentication mechanism; authentication and TLS are still required.
- Verify subnets to avoid conflicts with LANs, VPNs, cloud networks, and other networks.
- Use overlay or multi-host solutions when connectivity across multiple hosts is required.
- When disconnecting endpoints, ensure applications implement appropriate retry/reconnect logic.
- Before deleting a network, confirm no endpoints or workloads still depend on it.

## Key Takeaways

User-defined networks provide named and explicitly configured communication scopes for containers. On a Docker user-defined bridge, built-in DNS lets containers on the same network connect using names or aliases. A container can be attached to a network at creation time via the network option or added to an existing network using docker network connect.

docker network disconnect removes an endpoint from a network without stopping the container. A network can only be removed when no endpoints remain attached. A container participating in multiple networks can connect service groups in a frontend/backend architecture, so membership must be controlled to limit communication scope.

Container-to-container connectivity uses names/aliases and container ports; publishing ports with -p is a separate requirement for host or external client access. When diagnosing issues, check networks, endpoints, DNS, bind addresses, ports, routes, and application status. Design networks on the principle of connecting only the services that need it and avoiding dynamic IPs whenever DNS names can serve the purpose.
