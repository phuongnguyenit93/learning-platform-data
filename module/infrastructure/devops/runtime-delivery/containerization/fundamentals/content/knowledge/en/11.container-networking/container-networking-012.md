# Connecting a Container to Multiple Networks to Isolate Traffic Flows

## 1. Objectives and Scope

An application running in a container often needs to communicate with multiple system groups: users or reverse proxies, internal services, databases, message brokers, monitoring systems, and external services. If all containers reside on the same network, workloads can see and connect to each other more broadly than necessary. As the number of services grows, managing addresses, access flows, and trust boundaries also becomes harder.

Docker allows a single container to connect to multiple networks simultaneously. Each network provides an isolated connectivity scope; a container attached to multiple networks gets corresponding network interfaces and can communicate with workloads belonging to each network. This layout is commonly called multi-homing.

For example, an API can join a frontend network to accept requests from a reverse proxy and a backend network to reach a database. The database joins only backend, so it does not need to appear on the frontend network. Segmenting networks limits direct reachability and clarifies communication architecture.

This lesson belongs to the **Container Networking, DNS, and Service Publishing** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. Connecting containers to multiple networks is an important technique for organizing communication flows in multi-tier applications.

After this lesson, learners will be able to:

- Explain how a container participates in multiple Docker networks.
- Design separate networks for frontend, backend, and data tiers.
- Connect or disconnect a container from a running network.
- Use DNS and network aliases scoped to each network.
- Distinguish internal inter-container connections from host port publishing.
- Identify the effects of default routes, network drivers, and security boundaries.
- Declare multiple networks in Docker Compose and understand the corresponding model in Kubernetes.

## 2. Networks and Endpoints in Docker

### 2.1. A Network Is a Connectivity Scope

A Docker network is an object that manages connectivity between endpoints. With the bridge network driver on a Linux host, Docker creates virtual network infrastructure so containers participating in the same network can communicate. Each container has a network endpoint on that network, typically represented by an interface inside the container's network namespace.

One container can participate in multiple networks. When connected to a second network, the container receives an additional endpoint and corresponding interface. All interfaces coexist inside the container's single network namespace, sharing that namespace's routing table and network configuration.

~~~mermaid
flowchart TD
    C["API container"] --> NS["API's network namespace"]
    NS --> E1["eth0: endpoint on frontend"]
    NS --> E2["eth1: endpoint on backend"]
    E1 --> F["Network frontend"]
    E2 --> B["Network backend"]
    F --> P["Reverse proxy"]
    B --> DB["Database"]
~~~

The diagram illustrates an API with two interfaces. Actual interface names depend on the runtime and environment; do not rely on fixed eth0/eth1 names in scripts. Observe actual addresses and routes inside the container.

### 2.2. Joining the Same Network Enables Direct Communication

Containers sharing a user-defined bridge network can communicate via internal IP addresses and can generally resolve container names or network aliases through Docker's embedded DNS.

Port publishing to the host is not required merely for another container on the same network to reach the service. The application simply needs to listen on an appropriate interface inside the container, with firewalls/policies permitting the traffic flow.

If two containers have no common network, they normally cannot communicate directly using the internal addresses of those user-defined networks. You can connect one container to an additional shared network or design a controlled communication point.

### 2.3. One Container, Multiple Networks

When connecting a container to multiple networks:

- Each network creates a separate endpoint for the container.
- The container can receive a separate IP address on each network.
- DNS aliases are registered within the scope of each respective network.
- The container can communicate with workloads on each network it joins.
- The routing table determines the path for IP traffic.
- Attaching an additional network does not automatically enable IP forwarding between interfaces.

A multi-homed container can become a bridge between network zones if the application acts as a proxy, router, or enables forwarding. Therefore, multi-network designs must be paired with process, privilege, and firewall controls.

## 3. Designing Frontend, Backend, and Data Segmentation

### 3.1. Three-Zone Model

A common layout consists of:

- **Frontend network:** Where a reverse proxy or gateway receives external connections and forwards requests to the application.
- **Backend network:** Where the API communicates with workers or business services.
- **Data network:** Where the API or workers access databases, caches, or message brokers.

Example:

~~~mermaid
flowchart LR
    U["Client"] --> H["Host published port"]
    H --> P["Reverse proxy"]
    subgraph F["Frontend network"]
        P
        A["API"]
    end
    subgraph B["Backend network"]
        A
        W["Worker"]
    end
    subgraph D["Data network"]
        A
        DB["Database"]
        Q["Message broker"]
    end
~~~

In the diagram, the API joins multiple networks to receive requests from the proxy and access data services. The database joins only the data network; it needs no endpoint on the frontend network. Workers can join backend and data as needed.

### 3.2. Connection Authorization Principles

When designing, build a communication-flow matrix before creating networks:

| Source | Destination | Connection needed? | Reason |
|---|---|---|---|
| Client | Reverse proxy | Yes | Receive HTTPS or public requests |
| Reverse proxy | API | Yes | Forward requests to the application |
| API | Database | Yes | Read/write business data |
| API | Message broker | As needed | Send or receive messages |
| Database | Reverse proxy | No | Database does not serve user requests directly |
| Client | Database | No | Avoid opening direct access to the data tier |
| Worker | Database | By business need | Only when the worker requires data access |
| Worker | API | By business need | Authenticated internal communication |

Each container should participate only in the networks required for its function. A service having multiple networks does not mean every network should allow every port; applications still require protocol-layer authentication and access control.

### 3.3. Multi-Homing Does Not Automatically Turn a Container into a Router

Docker attaches multiple interfaces into the same network namespace without enabling packet forwarding between interfaces by default. A typical API container simply receives requests on one interface and sends separate requests through the appropriate interface.

However, if a container runs proxy or router software, or enables IP forwarding, it can pass traffic between networks. In that case, the container becomes a junction between trust zones and must be managed like a gateway: port restrictions, route controls, authentication, logging, and system privileges.

## 4. Creating Custom Docker Networks

### 4.1. Create User-Defined Bridge Networks

Example creating three networks on a single Docker host:

~~~bash
docker network create --driver bridge frontend
docker network create --driver bridge --internal backend
docker network create --driver bridge --internal data
~~~

The frontend network permits connectivity per standard bridge settings. Backend and data are created with the internal option to restrict outbound external connections over those networks. Internal networks still allow endpoints within the same network to communicate with one another.

The internal option does not replace host firewalls, infrastructure egress policies, or application authentication. If a container joins both an internal network and another network with an external path, outbound traffic can still use the other network according to the routing table.

You can specify subnets and gateways when needed:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.10.0/24 \
  --gateway 172.30.10.1 \
  frontend
~~~

Do not choose a subnet overlapping with LANs, VPNs, cloud VPCs, or other Docker networks. Overlapping subnets can make routes ambiguous and cause hard-to-diagnose connectivity errors.

### 4.2. Inspect Networks

~~~bash
docker network ls
docker network inspect frontend
docker network inspect backend
docker network inspect data
~~~

docker network inspect shows the driver, subnet, gateway, options, and participating container endpoints. You can use the output to verify the database appears only on the data network and the API appears on its intended networks.

### 4.3. Choosing Drivers by Deployment Scope

| Driver | Scope and characteristics | Common use case |
|---|---|---|
| bridge | Virtual network on a single Docker host | Separating frontend/backend/data on one machine |
| overlay | Multi-host network in Docker Swarm | Connecting services running across multiple Swarm nodes |
| macvlan | Assigns dedicated MAC addresses so containers appear directly on Layer 2 network | Integrating workloads with physical networks having specific requirements |
| ipvlan | Shares or manages Layer 2/Layer 3 addressing by driver mode | Environments needing strict address control and infrastructure integration |
| host | Container uses the host's network namespace | Specialized workloads needing host networking; reduces network isolation |

For single-host labs, a user-defined bridge is usually appropriate. Overlay requires a matching orchestration environment; macvlan/ipvlan require understanding physical network design and infrastructure constraints.

## 5. Connecting a Container to Multiple Networks

### 5.1. Create the Container on the First Network

You can specify the initial network when running the container:

~~~bash
docker run -d \
  --name api \
  --network frontend \
  --network-alias api \
  registry.example.com/team/api:1.0
~~~

Container api joins the frontend network and has alias api within that network's scope. Depending on image config, the application must listen on an appropriate address, typically 0.0.0.0 inside the container when accepting connections from other endpoints.

### 5.2. Connect to a Second Network

Use docker network connect to attach a running container to another network:

~~~bash
docker network connect --alias api backend api
~~~

After this command, container api participates in both frontend and backend. Alias api is registered on the backend network. Containers on the backend network can resolve that alias using Docker's embedded DNS.

Multiple networks can be added sequentially:

~~~bash
docker network connect data api
~~~

If a static IP is required, the network must be created with an appropriate subnet and the address must fall within a valid range without colliding with other endpoints:

~~~bash
docker network connect --ip 172.30.30.10 data api
~~~

Static IPs couple configuration to an addressing plan and must be managed to prevent duplicates. For most applications, using stable DNS service/container names or aliases is easier to operate.

### 5.3. Disconnect from a Network

When a communication path is no longer needed, disconnect the container from the network:

~~~bash
docker network disconnect frontend api
~~~

The container keeps running if at least one network remains connected. If the last network is disconnected or the container loses its path to a required dependency, the application may lose connectivity. Update application config and check active flows before disconnecting in production.

### 5.4. Inspect Endpoints and Interfaces

~~~bash
docker network inspect frontend
docker network inspect backend
docker inspect api
~~~

If the image includes iproute2 tools, inspect inside the container:

~~~bash
docker exec api ip address
docker exec api ip route
docker exec api cat /etc/resolv.conf
~~~

Minimal images may lack a shell or the ip command. In that case, use docker inspect, docker network inspect, host observation tools, or a diagnostic container attached to the right network.

## 6. DNS and Aliases per Network

### 6.1. DNS Scope

On a user-defined bridge network, Docker provides built-in DNS so containers can locate one another by name or network alias. Resolution is meaningful only within the scope of networks that endpoints share.

For instance, the API has alias api on frontend and backend. A proxy on frontend can resolve api; the database on data cannot necessarily resolve api if they share no common network. Similarly, the API can resolve db if the database and API share the data network and the database has name or alias db on that network.

Aliases are network-scoped. You can give the same container different names on different networks to reflect connection roles, while avoiding confusing names.

### 6.2. DNS Inspection Examples

If the image includes DNS utilities such as getent or nslookup:

~~~bash
docker exec proxy getent hosts api
docker exec api getent hosts db
~~~

These commands succeed only if proxy and api share a network with alias api, or api and db share a network with alias db, and the utility exists in the image. Do not assume Docker DNS behaves identically across legacy default bridge, user-defined bridge, overlay, and other orchestration environments.

### 6.3. Do Not Use Container IPs as Long-Term Configuration

An endpoint's IP address can change when a container is recreated or reconnected. Use service names or network aliases for internal connections. Static IPs should only be used when there is a clear infrastructure requirement and address-range management.

In applications, the database hostname configuration can be db or the corresponding service name. Avoid storing ephemeral container IPs in source code or release configuration files.

## 7. Default Routes and Outbound Traffic

A container participating in multiple networks can receive multiple interfaces and multiple routes. The routing table decides which interface is used for each destination. For traffic without a specific route, the default route plays a major role.

When attaching multiple networks, check:

- Which network provides the default gateway.
- Whether subnets overlap.
- Whether the application needs Internet or external service access.
- Which DNS server is used.
- Whether specific routes exist to private networks or VPNs.
- Which network is allowed to receive traffic from the host or outside.

Do not assume the first interface is always the intended outbound path. Docker uses a gateway selection mechanism and supports gateway priority configuration in supported versions. Inspect docker inspect and the actual routing table rather than relying on the order of network connect calls.

If an API needs to access a database on an internal network while calling an external service, you can attach an additional network with a controlled outbound path. Clearly determine the egress path and prevent an auxiliary network from inadvertently opening unexpected external access.

## 8. Distinguishing Internal Networks from Port Publishing

Connecting containers to a shared network lets endpoints communicate via internal IPs/ports. Port publishing, by contrast, creates a path from the host to a container port via Docker's NAT/proxy mechanism.

Example:

~~~bash
docker run -d \
  --name proxy \
  --network frontend \
  -p 127.0.0.1:8080:80 \
  nginx:1.27-alpine
~~~

Port 8080 on the host's loopback is forwarded to port 80 of the proxy container. Restricting binding to 127.0.0.1 keeps the port listening only on host loopback in this setup; binding 0.0.0.0 may expose the port on other host interfaces depending on firewalls and infrastructure.

Points to distinguish:

- Containers on the same network can reach internal application ports without publishing.
- Publishing a port does not attach a container to a new network.
- Publish only necessary ports to the host.
- Do not publish a database port solely for an API on the same data network to reach it.
- Docker Compose ports publishes host ports; expose only documents container ports for Compose config and creates no host port mapping.

Port publishing should be treated as an intentional decision to open an access path, not a mandatory step for every service.

## 9. Complete Example Using the Docker CLI

Topology comprising a reverse proxy, API, and database:

~~~bash
# Create the networks
docker network create frontend
docker network create --internal backend
docker network create --internal data

# Start database only on the data network
docker run -d \
  --name db \
  --network data \
  --network-alias db \
  -e POSTGRES_PASSWORD=change-me \
  postgres:16

# Start API on the frontend network first
docker run -d \
  --name api \
  --network frontend \
  --network-alias api \
  -e DB_HOST=db \
  registry.example.com/team/api:1.0

# Connect API to backend and data
docker network connect backend api
docker network connect data api

# Start reverse proxy on frontend
docker run -d \
  --name proxy \
  --network frontend \
  -p 8080:80 \
  nginx:1.27-alpine
~~~

In this example, API joins frontend, backend, and data; database joins only data; proxy joins only frontend. Adjust according to real architecture. The example uses a placeholder password to explain configuration; in real environments, use appropriate secret management and avoid placing fixed credentials in command history or Dockerfiles.

Check network membership:

~~~bash
docker network inspect frontend
docker network inspect backend
docker network inspect data
docker inspect api
~~~

Clean up after practice:

~~~bash
docker rm -f proxy api db
docker network rm frontend backend data
~~~

Remove networks only after containers have left them. Never run cleanup commands on real workloads without confirming resource names and impact.

## 10. Declaring Multiple Networks in Docker Compose

Compose lets you define project-level networks and attach services to one or more networks. Example:

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    ports:
      - "8080:80"
    networks:
      - frontend

  api:
    image: registry.example.com/team/api:1.0
    environment:
      DB_HOST: db
    networks:
      - frontend
      - backend
      - data

  worker:
    image: registry.example.com/team/worker:1.0
    networks:
      - backend
      - data

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: change-me
    networks:
      - data

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
  data:
    driver: bridge
    internal: true
~~~

In this example:

- proxy and api share frontend, so proxy can resolve api.
- api and worker share backend, so they can communicate on the business network.
- api, worker, and db share data, accessing the database via db.
- db does not join frontend, so proxy has no direct path to it across that network.
- Only proxy publishes port 8080 to the host.

Start and inspect:

~~~bash
docker compose up -d
docker compose ps
docker network ls
docker compose exec api getent hosts db
~~~

Actual network names are typically generated by Compose using the project name, so they may carry a project prefix. Use docker compose config and docker network ls to inspect resolved configuration.

If a service needs Internet access, consider a dedicated egress network or suitable gateway policy. Do not remove internal solely to work around DNS or routing errors without identifying the root cause.

## 11. Differences Between Docker Networking and Kubernetes

Docker Engine allows directly attaching a container to multiple networks via docker network connect. In Kubernetes, the fundamental model differs: containers inside the same Pod share a network namespace and the Pod's IP address. Containers within a Pod communicate via localhost and share one set of Pod interfaces.

A CNI plugin provides network connectivity for Pods. In the standard model, each Pod has one primary network attachment. If a Pod needs multiple network interfaces or multiple network attachments, the cluster typically needs an add-on such as Multus CNI along with corresponding network attachment definitions and plugins.

NetworkPolicy in Kubernetes controls ingress/egress flows at the Pod level according to CNI plugin capabilities. It is not synonymous with attaching extra interfaces. Services provide stable access addresses to backend Pods; DNS service discovery is normally used instead of ephemeral Pod IPs.

| Need | Docker Engine | Kubernetes |
|---|---|---|
| Attach workload to multiple networks | docker network connect | Multi-network CNI, commonly via Multus |
| Service resolution | Built-in DNS on user-defined networks | Cluster DNS service |
| Flow segmentation | Separate Docker networks, firewalls, and host policies | NetworkPolicy and CNI capabilities |
| Share network namespace | Configurable per network mode | Containers in the same Pod share a network namespace |
| Publish services | Publish ports or internal connections | Service, Ingress/Gateway, or hostPort as needed |

Do not port a multi-network Docker Compose configuration straight to Kubernetes assuming each container in a Pod has an independent network. Design around Pod boundaries, Services, NetworkPolicies, and the cluster's multi-network capabilities.

## 12. Security When Using Multi-Homed Containers

Connecting multiple networks narrows direct reachability, yet a container participating in multiple zones also becomes an intersection point between those zones. If the container is compromised, an attacker can leverage the workload's permitted connections to reach services on the other networks.

Principles to apply:

1. **Least connectivity:** Attach containers only to the networks required for their function.
2. **Do not let containers act as unintended routers:** Do not enable IP forwarding or run proxies arbitrarily.
3. **Control application ports:** Listen on and permit only genuinely needed ports.
4. **Restrict egress:** Control paths to the Internet, cloud metadata, and internal systems.
5. **Authenticate between services:** Network membership does not replace authentication, authorization, or TLS.
6. **Do not publish data ports:** Databases and brokers should be open only on required networks unless explicitly needed.
7. **Monitor routes and DNS:** Watch for changes to networks, aliases, and the default gateway.
8. **Manage Docker permissions:** Access to the Docker daemon can equate to very high privileges on the host; grant only to necessary users and pipelines.
9. **Use appropriate network policies:** Combine host firewalls, cloud policies, and orchestration controls when deeper enforcement is needed.

A container connected to both frontend and backend can reach both networks, whereas containers only on frontend are not automatically able to reach a database residing only on backend/data. This is a useful connectivity boundary, yet authentication and traffic filtering remain necessary to protect data.

## 13. Troubleshooting Common Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| API cannot reach database | API has not joined data network or wrong DNS alias | docker network inspect data, check endpoints and DNS |
| Proxy cannot resolve API name | Two containers lack a shared network or alias missing | Check frontend membership and aliases |
| Container has IP but cannot reach Internet | Internal network, missing default route, or firewall blocking | Check ip route, network driver, and egress policy |
| Connections traverse unexpected interface | Multiple default routes or overlapping subnets | Inspect routing table and gateway config |
| Container cannot join network | Network does not exist, incompatible driver, or endpoint limit | Check docker network connect error and inspect network |
| Published port unreachable | Wrong bind address, firewall, or app not listening | Check docker port, host firewall, and listener |
| Service name resolves incorrectly | Duplicate aliases or client on different network | Check DNS scope and per-network aliases |
| Database accessed from unexpected zone | Database attached to extra network or port published | Inspect network membership and port mappings |
| Compose creates differently named network | Different project name or external network config | docker compose config and docker network ls |

An investigation workflow should move from configuration to the live path:

1. Confirm containers are running and names are correct.
2. Check which networks the container participates in via docker inspect.
3. Check endpoints, subnets, and aliases via docker network inspect.
4. Check IPs, routes, and DNS inside the network namespace if tools exist.
5. Verify the application listens on the right address and port.
6. Check firewalls, port publishing, and egress policies.
7. Test connecting from a diagnostic container on the right network.

Do not resolve connectivity errors by attaching every container to every network. That defeats segmentation and widens the access surface.

## 14. Hands-On Lab: Separating Networks for a Three-Tier Application

### Step 1: Create Three Networks

~~~bash
docker network create frontend
docker network create --internal backend
docker network create --internal data
~~~

### Step 2: Run Database on Data

~~~bash
docker run -d \
  --name lab-db \
  --network data \
  --network-alias db \
  -e POSTGRES_PASSWORD=lab-password \
  postgres:16
~~~

### Step 3: Run API on Frontend, Then Connect Backend and Data

~~~bash
docker run -d \
  --name lab-api \
  --network frontend \
  --network-alias api \
  registry.example.com/team/api:1.0

docker network connect backend lab-api
docker network connect data lab-api
~~~

### Step 4: Run Reverse Proxy on Frontend

~~~bash
docker run -d \
  --name lab-proxy \
  --network frontend \
  -p 127.0.0.1:8080:80 \
  nginx:1.27-alpine
~~~

### Step 5: Observe Membership

~~~bash
docker network inspect frontend
docker network inspect backend
docker network inspect data
docker inspect lab-api
~~~

Expected result: proxy participates only in frontend; database participates only in data; API participates in all three networks. If the API image lacks DNS tools, use a diagnostic container with appropriate tools and connect it to the network to be tested.

### Step 6: Verify and Clean Up

Verify the API can resolve the database name on the data network and the proxy can resolve the API on the frontend network. Confirm the proxy has no direct endpoint on the data network. When finished:

~~~bash
docker rm -f lab-proxy lab-api lab-db
docker network rm frontend backend data
~~~

This lab uses illustrative images; substitute appropriate application images if testing real protocol-level connectivity. Never use sample passwords in real environments.

## 15. Multi-Network Design Checklist

Before deploying, confirm:

- A list of valid communication flows between services has been documented.
- Each network has a clear purpose and trust scope.
- Containers participate only in the networks they require.
- Databases and brokers are not attached to frontend unless necessary.
- DNS aliases are clearly defined without confusing duplicates.
- Subnets do not overlap with LANs, VPNs, VPCs, or other Docker networks.
- Default routes and egress paths have been verified.
- Port publishing opens only required ports.
- Internal networks are used appropriately and not mistaken for comprehensive firewalls.
- Multi-homed containers do not inadvertently act as routers.
- Applications enforce proper authentication, authorization, and TLS.
- Compose or CNI/NetworkPolicy accurately reflects the architecture at deployment time.
- Logs, metrics, and procedures exist to inspect DNS, routes, and endpoints during incidents.

## 16. Conclusion

A single container can participate in multiple Docker networks to communicate with different workload groups. Each network creates a distinct endpoint and connectivity scope; multi-homed containers can access the networks they join. Separating frontend, backend, and data tiers prevents databases or sensitive services from needing to appear on networks handling public requests.

docker network connect and disconnect allow changing membership during a container's lifecycle; network aliases provide resolution names within shared network scopes. Port publishing exposes container ports to the host and is unnecessary for internal communication between containers on the same network. Routing tables, default gateways, DNS, and network drivers determine the actual traffic path.

Multiple networks create useful connectivity boundaries, though they do not replace firewalls, authentication, or egress policies on their own. A container joining multiple zones must be managed carefully because it can become a junction between trust zones. Good design starts from a communication-flow matrix, limits network membership, verifies routes/DNS, and confirms behavior in real deployment environments.
