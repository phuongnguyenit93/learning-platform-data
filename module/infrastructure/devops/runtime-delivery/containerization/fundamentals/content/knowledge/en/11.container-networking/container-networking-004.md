# Comparing Default Bridge vs. User-Defined Bridge

Docker bridge networks connect containers on the same Docker host via a virtual bridge network. Docker offers two common ways to use them: the default bridge pre-created by Docker and user-defined bridges created by operators. Both allow containers to communicate via IP addresses and publish ports to the host, yet they differ significantly in DNS, configurability, membership management, and isolation. For applications requiring multiple containers to communicate reliably by service name, a user-defined bridge is usually the better choice.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. This lesson places the two bridge types side by side to explain how Docker connects containers to networks, how name resolution works, how to configure and verify connectivity, and how to choose the right network for development and deployment environments.

## 1. How Does a Bridge Network Work?

A bridge is a virtual Layer 2 network on a single Docker host. On Linux, Docker typically creates a Linux bridge on the host, assigns IP addresses to container endpoints, and sets up forwarding/NAT rules so containers can communicate externally. Each container participating in the bridge has a network interface inside its own network namespace.

Simplified model:

~~~text
                 Docker host
  +---------------------------------------------+
  |                                             |
  |       Linux bridge                          |
  |       +----------------------+              |
  |       |                      |              |
  |   veth endpoint          veth endpoint       |
  |       |                      |              |
  |   Container A            Container B         |
  |   172.20.0.2              172.20.0.3         |
  |                                             |
  |       NAT / routing / firewall rules        |
  +---------------------|-----------------------+
                        |
                     Host NIC
                        |
                     External network
~~~

Each container has its own network namespace, including its own interfaces, IP addresses, routing table, and sockets. Docker attaches container interfaces to the bridge so endpoints on the same network can communicate.

Common characteristics of a bridge network:

- Containers on the same bridge can communicate directly via IP address and port if the application listens on the right interface and no blocking rule exists.
- Containers can normally initiate outbound connections through the host via NAT or corresponding routing mechanisms.
- Connections from outside the host to a service inside a container normally require port publishing or appropriate routing configuration.
- Containers on different bridge networks are separated at the network level by default; to communicate, they must be attached to a common network or have appropriate routing configured.
- A container's IP address can change when the container is recreated; names and aliases on a user-defined bridge help avoid depending on fixed IPs.

## 2. What Is the Default Bridge?

When Docker Engine initializes, it usually pre-creates a network named **bridge**. This is the default bridge network. If you run a container without specifying a network, Docker generally attaches the container to this default network.

Example:

~~~bash
docker run -d --name web-default nginx:alpine
~~~

Container web-default is connected to the default bridge. You can also specify it explicitly:

~~~bash
docker run -d --name web-default-2 \
  --network bridge \
  nginx:alpine
~~~

List networks:

~~~bash
docker network ls
~~~

Inspect the default bridge:

~~~bash
docker network inspect bridge
~~~

The default bridge is convenient for quick tests or simple workloads on a single host. However, it serves as a shared default network for containers that do not specify one. This makes connectivity boundaries between applications harder to manage as the number of containers grows.

## 3. What Is a User-Defined Bridge?

A user-defined bridge is a bridge network created by an operator using the Docker CLI or an orchestration tool like Docker Compose. This network has its own name, and its subnet and gateway are either managed by Docker or specified by the operator.

Create a network:

~~~bash
docker network create app-net
~~~

Create containers joining the network:

~~~bash
docker run -d --name api \
  --network app-net \
  my-api:1.0

docker run -d --name web \
  --network app-net \
  nginx:alpine
~~~

Both containers join app-net. Docker provides internal DNS so containers can locate one another by name or network alias. For instance, the web app can reach the API via the hostname **api** if that name is unique within the network scope.

Inspect the configuration:

~~~bash
docker network inspect app-net
~~~

User-defined bridges allow dividing networks by application or service group. Each network can have its own subnet, gateway, driver options, and connection policies tailored to requirements.

## 4. Quick Comparison: Default Bridge vs. User-Defined Bridge

| Criterion | Default bridge | User-defined bridge |
|---|---|---|
| Network creation | Pre-created by Docker | Created by operator |
| Default usage | Containers without a specified network are typically attached here | Containers must specify it or be attached by an orchestration tool |
| DNS by container name | No automatic container-name DNS like user-defined bridges; usually requires IPs or legacy links | Built-in DNS resolving container names and network aliases within the same network |
| Aliases | Does not support flexible DNS aliases like user-defined bridges | Supports network aliases |
| Subnet/gateway configuration | Primarily governed by daemon settings for the default bridge | Can be configured individually when creating each network |
| Application isolation | Unrelated containers may share one common network by default | Separate networks can be created per application or service group |
| Attaching running containers | Lacks the flexible connect/disconnect workflow of user-defined bridges in modern Docker versions | Supports connecting/disconnecting containers while running |
| Port publishing | Supports -p and -P | Supports -p and -P |
| Best suited for | Simple tests, legacy workload compatibility | Multi-container apps, environments needing clear DNS and network management |

The most important operational difference day-to-day is automatic DNS by name and dedicated network management. The default bridge still works and supports IP communication, but user-defined bridges reduce manual IP configuration.

## 5. DNS and Service Discovery

On a user-defined bridge, Docker provides embedded DNS for containers. A container can look up another container's name or alias within the same network. This lets applications use stable service names instead of storing changeable IP addresses.

Example:

~~~bash
docker network create backend-net

docker run -d --name database \
  --network backend-net \
  -e POSTGRES_PASSWORD=example \
  postgres:16

docker run --rm --network backend-net \
  postgres:16 pg_isready -h database
~~~

The check command uses hostname **database**. Docker DNS resolves that name to the current endpoint address on backend-net.

You can declare dedicated aliases:

~~~bash
docker run -d --name postgres-primary \
  --network backend-net \
  --network-alias db \
  postgres:16
~~~

Other containers on the same network can look up hostname **db**. Aliases are helpful when the container name itself should not become the service name the application depends on.

On the default bridge, Docker does not provide the same automatic container-name DNS. Containers typically must communicate by IP or use legacy mechanisms such as **--link**. Legacy links are deprecated and should not be used as the foundation for new designs. If you need simple service discovery on a single host, create a user-defined bridge.

User-defined bridge DNS only resolves names within the scope of the relevant network. If two containers are not on the same network and have no other DNS/routing configuration, you cannot assume one container's name will resolve from the other.

## 6. Isolation Between Networks

User-defined bridges help divide containers into separate connectivity groups. For example, a three-tier application can separate frontend and backend:

~~~text
                  Host / clients
                       |
                 publish 8080
                       |
                 frontend-net
                       |
                    web app
                       |
                  backend-net
                       |
                    api app
                       |
                  database-net
                       |
                    database
~~~

A container can join multiple networks when it needs to bridge groups. For instance, an API can attach to both frontend-net and backend-net, while the database attaches only to backend-net.

Create the networks:

~~~bash
docker network create frontend-net
docker network create backend-net
~~~

Run the API on both networks:

~~~bash
docker run -d --name api \
  --network backend-net \
  my-api:1.0

docker network connect frontend-net api
~~~

Run the database only on backend:

~~~bash
docker run -d --name db \
  --network backend-net \
  postgres:16
~~~

The web container only needs to attach to frontend-net. Because the database is not directly attached to frontend-net, containers solely on frontend-net have no direct path to the database via that Docker network.

This is a way to partition connectivity zones, not a complete application-level firewall. Containers can be attached to additional networks, the host holds network administration privileges, and published ports can expose access externally. Combine network design, Docker administrative access control, firewalls, and application-level authentication.

## 7. Subnet, Gateway, and IPAM Configuration

When creating a user-defined bridge, Docker automatically allocates a subnet and IP addresses if none are specified. You can specify a particular subnet and gateway:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.0.0/24 \
  --gateway 172.30.0.1 \
  app-net
~~~

Inspect to view IPAM:

~~~bash
docker network inspect app-net
~~~

If you need to assign a static IP to a container:

~~~bash
docker run -d --name api \
  --network app-net \
  --ip 172.30.0.10 \
  my-api:1.0
~~~

The address must belong to the subnet and not already be allocated to another endpoint. Only use static IPs when there is a clear operational reason; DNS by name or alias is usually more flexible when containers are recreated.

Choose subnets that do not collide with LANs, VPNs, cloud networks, or other Docker networks. Overlapping subnets can cause incorrect routing or prevent the host from reaching certain destinations. In multi-host environments, coordinate IP ranges with the network administration team.

## 8. Connecting and Disconnecting Containers from a User-Defined Bridge

A key advantage of user-defined bridges is the ability to attach or detach running containers:

~~~bash
docker network connect app-net api
docker network disconnect app-net api
~~~

The connect command creates an endpoint for the container on the network. Docker allocates an IP and updates DNS for names/aliases within the network scope. The disconnect command removes the endpoint from that network.

See which networks a container participates in:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

View the list of endpoints:

~~~bash
docker network inspect app-net
~~~

A container can join multiple user-defined bridges simultaneously. This helps separate communication by role, though care must be taken so a container does not inadvertently become a bridge between network zones that should not communicate.

## 9. Port Publishing and Container-to-Container Communication

Both default bridges and user-defined bridges support port publishing with the **-p** or **-P** option. EXPOSE in a Dockerfile is only metadata; it does not automatically publish a host port.

Example publishing a web service on a user-defined bridge:

~~~bash
docker run -d --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
~~~

The host accesses it via loopback port 8080. Other containers on app-net can access Nginx via the name **web** and container port 80 without looping through the published host port.

Distinguish two flows:

- **Container-to-container:** Containers on the same bridge communicate directly via container IP/port; on a user-defined bridge they can use names or aliases.
- **Host/external-to-container:** Uses port mapping, routing, or other network mechanisms. Publishing a port creates an entry point from the host on the chosen bind address.

You do not need to publish all internal ports just for containers on the same user-defined bridge to communicate. Publish only when clients from the host or external networks need to access the service via a host port.

## 10. User-Defined Bridge-Specific Configuration Options

Several properties can be configured when creating a network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.31.0.0/24 \
  --gateway 172.31.0.1 \
  --opt com.docker.network.bridge.name=br-app \
  app-net
~~~

Driver options can control the Linux bridge name and certain other network behaviors. Available options depend on Docker Engine, platform, and the bridge driver.

Commonly configured properties:

| Property | Purpose |
|---|---|
| **subnet/gateway** | Select the address range and gateway for the network |
| **--ip-range** | Restrict the IP range allocated to endpoints |
| **--aux-address** | Reserve specific addresses from automatic allocation |
| **--internal** | Create an internal network, restricting outbound connectivity per Docker behavior |
| **--ipv6** | Enable IPv6 for the network when the host is configured to support it |
| **--opt** | Pass options to the bridge driver |
| **--label** | Attach metadata to manage the network |

Example creating an internal network:

~~~bash
docker network create --driver bridge --internal backend-isolated
~~~

An internal network suits service groups that only need internal communication. Verify DNS, routing, host access requirements, and actual behavior on your platform before applying. Do not treat internal networks as a complete replacement for firewalls or security policies.

## 11. Default Bridge Configuration Differs from User-Defined Bridges

The default bridge is managed at the Docker daemon level. Settings such as the bridge interface, subnet, gateway, or default bridge options are configured through the daemon configuration. Changes can affect all containers using the default bridge and typically require restarting the daemon under administrative procedures.

In contrast, user-defined bridges are configured when creating each network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.28.0.0/24 \
  --gateway 172.28.0.1 \
  project-a

docker network create \
  --driver bridge \
  --subnet 172.29.0.0/24 \
  --gateway 172.29.0.1 \
  project-b
~~~

Two projects can have separate network settings. Changing one network does not require modifying the daemon's default bridge configuration. This isolates environments and reduces the risk of impacting other applications.

Do not manually edit bridge interfaces or iptables/nftables rules managed by Docker without understanding daemon mechanics. Manual edits may be overwritten by Docker or break container connectivity.

## 12. Docker Compose and User-Defined Bridges

Docker Compose normally creates a user-defined bridge network automatically for a project if the Compose file does not specify another network. Services within the same project can locate each other by service name via DNS.

Example:

~~~yaml
services:
  api:
    image: my-api:1.0
    networks:
      - backend
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: example
    networks:
      - backend
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    networks:
      - backend

networks:
  backend:
    driver: bridge
~~~

The web service can call api using hostname **api**, and the API can connect to the database using hostname **db** on the backend network. Compose manages network names and endpoints according to the project lifecycle.

There is no need to assign static IPs to services just so other services can locate them. When a container is replaced during an update, the DNS service name continues to point to the current endpoint.

## 13. When Should You Choose Which Bridge Type?

| Scenario | Suitable choice | Reason |
|---|---|---|
| Running a simple single test container | Default bridge may suffice | No need to create a dedicated network |
| Running multiple containers that call each other by name | User-defined bridge | Provides DNS service discovery |
| Separating frontend and backend networks | Multiple user-defined bridges | Segments connectivity zones by role |
| Needing custom subnet/gateway per project | User-defined bridge | Independent network configuration |
| Needing to connect/disconnect running containers | User-defined bridge | Supports flexible network connect/disconnect |
| Maintaining legacy workloads based on the default bridge | Default bridge during transition | Avoid sudden changes; plan migration to user-defined bridge |
| Running a multi-service stack with Compose | Compose-managed user-defined bridge | Service-name DNS and project-scoped network lifecycle |

For new applications, a user-defined bridge is usually the sensible default for inter-container communication on the same host. The default bridge remains useful for quick tests and compatibility, but is inconvenient when service discovery or clear network segmentation is required.

## 14. Diagnosing Connectivity Between Containers

When two containers cannot communicate, check in order:

1. Confirm both containers are running.
2. Check whether they are on the same network or have appropriate routing.
3. Inspect the network to confirm endpoints and IPs.
4. For user-defined bridges, check DNS names or aliases.
5. Confirm the application is listening on the right container port and bind address.
6. Check firewalls, network options, and security policies on the host.
7. Test connecting by hostname and port, then test by IP to separate DNS issues from transport issues.

Useful commands:

~~~bash
docker ps
docker network ls
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' api
docker logs api
~~~

If the image lacks tools such as ping, curl, or nc, you can run a temporary diagnostic container on the same network:

~~~bash
docker run --rm --network app-net alpine:3.20 \
  sh -c 'getent hosts api'
~~~

If the name resolves but the TCP connection fails, focus on the listener, port, bind address, and firewall. If the IP connects but the name does not resolve, check network membership, aliases, and internal DNS.

## 15. Migrating a Container from Default Bridge to User-Defined Bridge

For a container currently using the default bridge, you can create a user-defined bridge and connect the container to the new network:

~~~bash
docker network create app-net
docker network connect app-net web-default
~~~

After verifying the application communicates over app-net, you can disconnect the default bridge if the container is still attached to it:

~~~bash
docker network disconnect bridge web-default
~~~

Perform the migration step by step and verify IP dependencies, port mappings, firewalls, and application configuration. If the container was created by Compose or another management platform, update the source configuration and redeploy so the desired state is persisted.

Do not delete or alter the default bridge just to migrate one application. It is a default network managed by Docker and may be in use by multiple workloads.

## 16. Cleaning Up Networks After Practice

List networks:

~~~bash
docker network ls
~~~

Check which containers are still connected to the network:

~~~bash
docker network inspect app-net
~~~

Disconnect or remove test containers before removing the network:

~~~bash
docker rm -f web api db
docker network rm app-net
~~~

Docker will not delete a network that still has active endpoints. If a network belongs to a Compose project, use the project's down command to clean up resources according to the Compose configuration.

## 17. Bridge Network Design Checklist

When designing container networking on a single Docker host, verify:

- Whether default bridge or user-defined bridge was chosen according to service discovery needs.
- Containers that need to communicate are attached to the appropriate shared network.
- Applications use hostnames/service aliases instead of relying on changeable IPs.
- Subnets do not overlap with LANs, VPNs, cloud networks, or other Docker networks.
- Host ports are published only when clients outside the network require access.
- Host bind addresses restrict access to the intended scope.
- Frontend, backend, and database tiers are segmented as needed.
- Multi-network containers do not inadvertently become unintended bridges.
- Firewalls and Docker administrative permissions are controlled.
- Networks are created and managed through reproducible configuration such as Compose.
- Networks can be inspected, diagnosed, and cleaned up once workloads end.

## Conclusion

The default bridge is a pre-created Docker network for containers that do not specify a network. It supports IP communication and port publishing, but does not provide automatic container-name DNS like user-defined bridges. User-defined bridges provide built-in DNS, aliases, per-network subnet/gateway configuration, and flexible connect/disconnect capabilities, making them better suited for multi-container applications. When designing networks, divide networks by role, use service names instead of IPs, publish only necessary ports, and combine network controls with firewalls and application-level authentication.
