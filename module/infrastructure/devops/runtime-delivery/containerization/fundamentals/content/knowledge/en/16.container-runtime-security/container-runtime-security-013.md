# Reducing the Attack Surface from Published Ports, Networks, and Shared Volumes

In the **Container Runtime Security and Privilege Reduction** chapter, this lesson explains how to narrow the paths a container can use to communicate externally or access data on the host. Three areas requiring control are published ports, the networks a service joins, and volumes/bind mounts attached to the container.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Restricting ports, networks, and mounted data reduces unauthorized access, limits lateral movement, and reduces impact when a service is compromised.

## 1. Attack Surface of a Containerized Application

A container can interact with the system through several channels:

- Application ports published to host addresses, potentially reachable from the LAN or Internet.
- Other containers connecting to the service across a shared network.
- Files and directories mounted from the host or shared volumes.
- The Docker socket, host devices, or administrative endpoints if mounted/granted.
- Unexpected listeners opened by the application or outbound connections to other services.

Every additional access path expands the surface requiring protection. For example, a database that only needs to be reached by an API should not publish its database port across the entire host network; a container that only needs to read configs should not receive a read-write bind mount to the entire project directory or an operator's home directory.

```mermaid
flowchart TB
    EXT[External client]
    HOST[Host firewall / published ports]
    FRONT[Frontend network]
    API[API container]
    BACK[Backend network]
    DB[Database container]
    VOL[(Database volume)]
    SENSITIVE[Host files / credentials]
    EXT --> HOST --> FRONT --> API
    API --> BACK --> DB
    DB --> VOL
    API -. unnecessary mount .-> SENSITIVE
```

A secure design opens only genuinely necessary paths: clients into `frontend`, API into `backend`, database accepting connections only from authorized services, and data mounted with minimal permissions.

## 2. Publishing Ports: Open Only Required Ports

### 2.1. Distinguishing Container Ports and Host Ports

An application inside a container listens on a port, such as `8080`. Docker can publish that port to the host:

```bash
docker run -d \
  --name orders-api \
  -p 8080:8080 \
  example/orders-api:1.0
```

The `HOST_PORT:CONTAINER_PORT` syntax maps host port 8080 to container port 8080. When no host IP address is specified, Docker typically publishes on all applicable host addresses, including network interfaces reachable externally.

Publishing a port is not merely documenting a port. It creates a connectivity path from the host to the container and can make the service reachable from networks the host is connected to. Determine who genuinely needs access to that port.

### 2.2. Bind to Loopback When Only Local Host Access Is Needed

If only tools or clients running on the same host need access, bind the port to loopback:

```bash
docker run -d \
  --name orders-api \
  -p 127.0.0.1:8080:8080 \
  example/orders-api:1.0
```

Now the host port is bound only to IPv4 loopback `127.0.0.1`. Clients from other machines on the LAN cannot connect directly to that port via the host's LAN IP.

If the host uses IPv6, review corresponding IPv6 loopback bind settings and inspect actual sockets/firewalls. Do not assume an IPv4 loopback setting automatically covers every IPv6 path across all platforms.

### 2.3. Specifying a Concrete Interface Address

You can bind to a specific host IP address:

```bash
docker run -d \
  --name metrics \
  -p 192.0.2.10:9090:9090 \
  example/metrics:1.0
```

This example uses the illustrative address `192.0.2.10`. In a real environment, the address must belong to the host and match the intended interface. This limits which interface accepts connections, though a firewall is still needed to restrict source access.

### 2.4. Do Not Publish Ports If Unneeded

Containers participating in the same user-defined network can communicate via service addresses and container ports. A database does not need its port published to the host just so an API on the same network can reach it.

Example:

```bash
docker network create backend
docker run -d --name db --network backend postgres:16
docker run --rm --network backend alpine:3.21 \
  sh -c 'nc -z db 5432'
```

In real deployments, the API uses hostname `db` and port `5432` inside the network. `-p 5432:5432` is unnecessary if no external client needs database access.

### 2.5. `EXPOSE` and Compose `expose` Are Not Firewalls

Dockerfile `EXPOSE` documents the port the application expects to listen on. It does not automatically publish the port to the host.

Compose `expose` likewise creates no host port mapping:

```yaml
services:
  api:
    image: example/orders-api:1.0
    expose:
      - "8080"
```

Services on matching networks can still connect to the application port. `expose` is not an access control mechanism and does not replace network segmentation or firewalls.

## 3. Understanding Host Firewalls and Docker Networking

When publishing ports, Docker may configure NAT, proxies, or firewall rules depending on the platform and backend. On Linux, Docker typically manages `iptables` or `nftables` rules associated with bridges and port publishing. Packet processing may differ from a standard process binding a socket directly on the host.

Points to remember:

- Do not assume all administrator-added firewall rules evaluate in the same order as Docker-created rules.
- Do not directly edit Docker-managed chains without understanding the mechanism and host persistence workflows.
- Verify port publishing with `docker port`, `docker inspect`, socket/listener checks, and host firewall rules.
- If source IP filtering is needed, configure the firewall at a layer supported by Docker/the network backend and verify by testing from actual source machines.
- Do not rely solely on omitting ports from documentation or removing `EXPOSE` to protect a service.

Verification example:

```bash
docker port orders-api
docker inspect orders-api --format '{{json .NetworkSettings.Ports}}'
```

On a Linux host, check listeners and rules using distribution tools such as `ss`, `iptables`, or `nft`. Exact commands and output depend on the active firewall system.

## 4. Segmenting Networks by Communication Flow

### 4.1. User-Defined Networks Create Connectivity Boundaries

Docker Compose typically creates a default network for a project. Services on the same network can resolve names and connect to one another. If every service resides on the same network, one compromised service has a network path to many others.

You can divide an application into zones:

- `frontend`: where the reverse proxy or client-facing component receives traffic.
- `backend`: where the API communicates with the database and cache.
- `data`: a separate network for data components if further separation is needed.

Example:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend

  api:
    image: example/orders-api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

`proxy` and `api` join `frontend`; `api` and `db` join `backend`. `db` does not join `frontend`, so a client on `frontend` has no direct path across that network to the database.

### 4.2. Multi-Network Services Bridge Zones

`api` joins both `frontend` and `backend` so it can receive connections from `proxy` and connect to `db`. If `api` is compromised, an attacker can use the network paths `api` is allowed to use on both networks. Therefore, reduce privileges on `api` itself, restrict listening ports, and allow only required flows.

If a service does not need to connect to the database, do not add it to the `backend` network. If a worker only needs a queue and database, do not put the worker on the `frontend` network.

### 4.3. `internal` Networks

`internal: true` creates a network isolated from external connectivity according to Docker network driver behavior. This attribute is useful for data zones or backends requiring only internal communication.

However, `internal` is not a full firewall policy and does not replace access controls at the application/database layer. If a service needs both internal backend access and external egress, design separate networks and verify actual routes. Do not add an external network merely for convenience if the service does not need it.

### 4.4. Default Networks and External Networks

Compose creates a default network for a project if no custom networks are declared. This is convenient for small applications, but for systems needing clear segmentation, declaring networks explicitly makes it obvious to readers which services can communicate.

An `external` network can be shared across multiple Compose projects. This is a broader boundary than a single project; connect services to an external network only when clearly required and participating workloads are governed.

## 5. Avoid Host Networking Unless Required

With host network mode, the container uses the host's network namespace instead of an isolated bridge network namespace. This reduces network isolation and can cause the application to open listeners directly on the host network.

Compose example:

```yaml
services:
  monitor:
    image: example/monitor:1.0
    network_mode: host
```

In this mode, `ports` mappings do not operate as in standard bridge publishing. The application must pick host ports itself and may collide with other processes. Use host networking only with a specific technical requirement, after understanding the impact and controlling firewalls/listeners.

## 6. Reducing Risks from Shared Volumes and Bind Mounts

### 6.1. Mount Only the Exact Directory Needed

Bind mounts give containers direct access to a host path. Mounting an entire home directory or the host's root directory lets container processes reach far more files than required.

Avoid:

```bash
docker run -d \
  --name risky-app \
  -v /:/host \
  example/app:1.0
```

Mounting `/` exposes most of the host filesystem into the container. A compromised application can read or modify host files within permissions allowed by the mount and DAC/LSMs.

Create a dedicated directory instead:

```bash
sudo install -d -o 10001 -g 10001 -m 0750 /srv/orders/uploads
docker run -d \
  --name orders-api \
  --mount type=bind,src=/srv/orders/uploads,dst=/app/uploads \
  example/orders-api:1.0
```

Only the uploads directory is mounted into the container. Owner, group, and mode must match the UID/GID used by the application. If the application only reads data, use a read-only mount.

### 6.2. Use Read-Only Mounts for Read-Only Data

Bind mounts can be attached read-only:

```bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/app/config,readonly \
  example/orders-api:1.0
```

In Compose:

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

A read-only mount prevents the container from writing through that mount, but does not prevent reading. Do not mount secrets into containers that do not need them; read-only does not make confidential data safe if the service still has permission to read it.

### 6.3. Named Volumes Instead of Broad Host Bind Mounts

Named volumes are managed by Docker and generally suit application data that must survive container recreation:

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Named volumes decouple data from arbitrary host paths, but do not automatically create access boundaries between containers. If multiple services mount the same volume read-write, each service can read/write data within filesystem permissions. Grant volumes only to services that truly need them.

### 6.4. Do Not Share the Docker Socket

The Docker socket such as `/var/run/docker.sock` is a powerful administrative interface. A container with access to the socket can send commands to the Docker daemon; with a rootful daemon, this typically equals being able to ask the daemon to spawn containers with very high privileges on the host.

Do not mount the Docker socket into a container just for deployment or monitoring convenience. If managing Docker from a container is required, use an authorized API proxy, a socket proxy with an endpoint allowlist, or a deployment mechanism outside the container. A rootless daemon narrows socket privileges to the rootless account, yet control over that daemon remains highly sensitive.

## 7. SELinux, AppArmor, and File Permissions

Volume mounts are subject to multiple control layers:

- DAC: file UID/GID, modes, and ACLs.
- SELinux or AppArmor: host policies applied to processes and files.
- Read-only mounts: restrict writes through the mount.
- User namespace mapping: changes the UID/GID visible on the host.

If the Docker host enables SELinux, bind mounts may need appropriate relabeling with `:z` or `:Z` on supported Linux Docker Engines. `:z` is for data shared among multiple containers; `:Z` is for data private to a single container. Relabeling alters labels on the host, so apply it only to dedicated directories.

Example of a read-only config directory shared among permitted services:

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - ./shared-config:/app/config:ro,z
```

Support and relabeling behavior depend on Docker Engine, host SELinux policy, and Compose implementation. Do not treat `:z`/`:Z` as a replacement for permissions; both DAC and MAC must still allow access.

## 8. Combining Ports, Networks, and Volumes in Compose

The example below publishes only the reverse proxy on host loopback; API and database publish no ports. The API joins `frontend`/`backend`, while the database joins only `backend` and uses a dedicated named volume.

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - type: bind
        source: ./proxy/nginx.conf
        target: /etc/nginx/nginx.conf
        read_only: true
    networks:
      - frontend
    depends_on:
      - api

  api:
    image: example/orders-api:1.0
    expose:
      - "8080"
    networks:
      - frontend
      - backend
    volumes:
      - type: volume
        source: uploads
        target: /app/uploads

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db-password
    secrets:
      - db-password
    networks:
      - backend
    volumes:
      - type: volume
        source: db-data
        target: /var/lib/postgresql/data

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true

volumes:
  uploads:
  db-data:

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

In this example:

- Only `proxy` publishes a host port, and it binds only to loopback.
- `api` publishes no ports; `proxy` reaches the API across the `frontend` network.
- `db` does not join `frontend` and publishes no ports.
- The `backend` network is marked `internal`.
- The Nginx config file is mounted read-only.
- Uploads and database data use named volumes.
- The database secret is provisioned only to the database service.

If the proxy must be reachable from other machines, replace loopback with an appropriate interface address and establish explicit firewall/ingress policies. Do not open ports wider simply for quick testing.

Note: short-form `depends_on` controls startup order rather than proving the API is ready. In real environments, use healthchecks and application-level retries as needed. The example focuses on network and storage security structure; add healthchecks, TLS settings, resource limits, and non-root users per deployment requirements.

## 9. Threat Model: If a Service Is Compromised

Assume a service can be exploited due to an application, dependency, or configuration vulnerability. Then trace how far an attacker can move.

| Configuration | Capabilities After Service Compromise | Mitigation |
|---|---|---|
| Database port published to all interfaces | External clients can attempt direct database connections | Do not publish unless needed; bind loopback or restrict sources via firewall |
| All services on a single network | Compromised service can probe connections to many other services | Split `frontend`/`backend`/`data` networks per required flows |
| Home directory bind-mounted read-write | Attacker can read or modify files permitted to the host user | Do not mount home; mount dedicated subdirectories read-only where possible |
| Docker socket mounted | Attacker can control the Docker daemon and spawn other workloads | Do not mount socket; use privilege-restricted API proxies/automation |
| Every service mounts shared volume read-write | Compromised service can tamper with shared data | Grant volumes only to needed consumers; use read-only for read consumers |
| Host networking enabled | Service can open listeners directly on the host network | Use bridge networks and publish minimal ports |
| Broad config/secret mounts across all services | One compromised service can steal credentials of other services | Provision secrets per service; restrict paths and permissions |

Network and volume segmentation do not prevent every attack. They constrain the paths an attacker can traverse after compromising one component.

## 10. Inspecting Configuration and Observing Runtime

Before running Compose:

```bash
docker compose config
docker compose config --services
```

Check which services publish ports:

```bash
docker compose ps
docker port <container-name>
```

Check network membership:

```bash
docker network ls
docker network inspect <network-name>
```

Check container mounts:

```bash
docker inspect <container-name> --format '{{json .Mounts}}'
```

Check process user and capabilities when needed:

```bash
docker exec <container-name> id
docker exec <container-name> sh -c 'grep CapEff /proc/1/status'
```

Actual container and network names depend on the Compose project name. Use `docker compose ps`, `docker network ls`, and `docker inspect` to obtain exact names rather than guessing.

Output from `docker compose config` or `docker inspect` can contain environment values, mount paths, or sensitive information. Share only filtered and authorized portions publicly.

### 10.1. Testing from Outside

Test port connectivity from the host and another permitted machine on the network to confirm bind addresses and firewalls. Reachability from `localhost` does not prove a port is open to the LAN; conversely, failing from the LAN does not prove the service has no internal listener.

Test from the right network using a diagnostic container to confirm whether internal services can connect to each other. Do not use diagnostic containers with elevated privileges or broad host mounts unnecessarily.

## 11. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Service intended for local access only is reachable from other machines | Port published without host IP, binding all interfaces | Bind to `127.0.0.1` or specific interface and check IPv6/firewall |
| Database not published, yet API cannot connect | Two services lack a shared network or wrong hostname/port | Check network membership and use service name/alias |
| Thinking `expose` blocks other clients | Confusing port metadata with access control | Use network segmentation and firewalls; `expose` is not a firewall |
| Container reads unexpected host files | Overly broad bind mount or read-write mount | Narrow source path, use read-only, and remove unneeded mounts |
| API modifies host configs | Config mount is read-write | Set `read_only: true` or `:ro` |
| Compromised service reads another service's data | Overly broad shared volume or secret | Provision volumes/secrets per service with minimal permissions |
| SELinux denies bind mount | File label mismatches container policy | Check context and apply appropriate relabeling on dedicated directory |
| Port stays open after removing `EXPOSE` | Port publishing configured in runtime/Compose | Check `ports`, Docker inspect, and actual listeners |
| Compose service uses host network unexpectedly | `network_mode: host` declared or overridden | Inspect Compose model and remove host mode unless needed |

## 12. Lab: Narrowing Ports, Networks, and Volumes

### 12.1. Create the Lab Directory Structure

```bash
mkdir -p lab/proxy lab/config lab/data
```

Place reverse proxy config files without secrets in `lab/proxy`. Use test data in `lab/data`.

### 12.2. Declare the Compose File

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend
    volumes:
      - type: bind
        source: ./lab/proxy
        target: /etc/nginx/conf.d
        read_only: true

  app:
    image: nginx:alpine
    expose:
      - "80"
    networks:
      - frontend
      - backend
    volumes:
      - app-data:/usr/share/nginx/html

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep infinity"]
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true

volumes:
  app-data:
```

### 12.3. Verify the Model

```bash
docker compose config
docker compose up -d
docker compose ps
```

Confirm `proxy` publishes only on loopback and `app` publishes no host ports. Inspect network membership of each service and confirm `worker` joins only `backend`.

### 12.4. Clean Up

```bash
docker compose down
```

This command preserves named volumes by default. If you want to delete lab data, confirm the exact project and volume before using `docker compose down -v`. Do not run volume-deletion commands on data you need to keep.

## 13. Attack-Surface Reduction Checklist

- Publish only ports that clients genuinely require.
- Bind to loopback or a specific interface when access from all networks is unnecessary.
- Use firewall/ingress policies to limit source access; verify rules against Docker networking.
- Do not publish database, cache, or admin ports if only internal services need access.
- Segment networks along `frontend`, `backend`, and `data` flows.
- Do not use host networking without a specialized requirement.
- Do not treat `EXPOSE` or Compose `expose` as a protective mechanism.
- Mount only required directories; avoid mounting `/`, home, SSH keys, or the Docker socket.
- Use read-only mounts for configs and read-only data.
- Provision separate named volumes per service needing data; avoid broad read-write sharing.
- Provision secrets per service using appropriate file/secret providers.
- Verify UID/GID, DAC, and SELinux/AppArmor when bind-mounting.
- Verify actual configuration with `docker compose config`, `docker inspect`, `docker port`, and `docker network inspect`.
- Periodically re-audit ports, networks, and mounts after every deployment change.

## 14. Conclusion

Reducing container attack surface begins with opening only required ports, limiting which host addresses accept connections, segmenting networks by communication flows, and provisioning volumes/mounts under least privilege. Port publishing creates paths from the host to containers; network membership governs which services can communicate; volume mounts determine which host or persistent data enters the container.

Combining loopback binding, firewalls, user-defined network segmentation, internal networks, read-only bind mounts, dedicated named volumes, and secret controls limits lateral movement and unintended data access. Always verify actual runtime configurations rather than relying solely on Compose YAML, because Docker Engine and the host firewall govern how connectivity paths are implemented on the system.
